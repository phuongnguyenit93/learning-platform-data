# ReferenceCountUtil and Handling Generic Message Types

In the **Reference Management** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, many handlers do not receive only a single fixed message type. A `ChannelInboundHandlerAdapter` may receive an `Object msg` parameter that is a `ByteBuf`, `ByteBufHolder`, `DatagramPacket`, a decoded `String`, or a custom business object. For types with **reference counting**, the handler must explicitly decide whether to **retain, forward, or release**. For plain non-reference-counted types, mistakenly calling `release()` via a cast will throw an error.

`ReferenceCountUtil` provides generic operations such as `retain(Object)`, `release(Object)`, and `touch(Object)`, enabling code to handle multiple message types **without casting every object to `ByteBuf`**. However, this utility does not replace ownership design: **who currently holds usage rights to the message, when those rights transfer, and who is responsible for the final release** remain governed by application logic and handler contracts.

> **Golden rule:** If a handler **consumes** a reference-counted message without transferring ownership, it must release it. If a handler **forwards** it, it must not release that same reference itself. If it needs to **keep it past the callback**, create an additional reference with `retain()` or make a copy, and guarantee cleanup on every branch, including cancel/error/Channel close.

This lesson connects directly with `ChannelPipeline`, `EventLoop`, codecs, TCP/UDP, backpressure, `ByteBuf`, TLS, and `EmbeddedChannel` testing. The goal is not to call `release` everywhere, but to achieve **zero leaks, zero double-releases, and zero use-after-release** as messages pass through multiple layers.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish `ReferenceCounted` messages from plain Java messages inside a callback receiving `Object`.
2. Understand the exact behavior of `ReferenceCountUtil.release`, `retain`, `touch`, and `safeRelease`.
3. Establish ownership rules for three actions: **consume**, **forward**, and **async retain**.
4. Know why `ByteBufHolder` and many envelopes/packets also require reference management like `ByteBuf`.
5. Avoid bugs when using `SimpleChannelInboundHandler<Object>` with auto-release and then forwarding messages.
6. Write a TCP server with handlers processing `Object msg`, forwarding and releasing at the right layers.
7. Manage messages during outbound writes, work offloading, task cancellation, and Channel closure.
8. Test `refCnt`, release paths, mixed message types, errors, cancellation, and leak detection.

## 2. ReferenceCounted is a contract, not a data type name

Netty uses the `io.netty.util.ReferenceCounted` interface for objects with a reference counter. Typical APIs of the interface include:

- `refCnt()`: reads the current reference count.
- `retain()` and `retain(int)`: increments the reference count when additional retention rights are needed.
- `release()` and `release(int)`: decrements the reference count; the resource may be deallocated when the count reaches 0.
- `touch()` and `touch(Object hint)`: aids attaching trace markers for the leak diagnostic tool when enabled.

A newly allocated `ByteBuf` normally starts with a count of 1. When the final release brings `refCnt()` to 0, the data may no longer be validly used through that reference. For pooled buffers, the memory region may be reused by Netty.

```text
New ByteBuf:         refCnt = 1
       │
       ├── retain()  refCnt = 2
       │
       ├── release() refCnt = 1
       │
       └── release() refCnt = 0  → deallocate / recycle
                                          │
                                          └── Must not continue reading/writing
```

**The reference count is not the number of Java variables pointing to the object.** Assigning `ByteBuf b = a` does not automatically increment `refCnt()`. A plain `slice()` or `duplicate()` can share the ref-count with the source buffer **without incrementing** the counter; by contrast, `retainedSlice()` or `retainedDuplicate()` indicates retaining an additional reference per the Netty API.

### 2.1. Common message types

| Inbound message type | Typically uses `ReferenceCounted`? | Ownership note |
| --- | --- | --- |
| `ByteBuf` | Yes | Common when reading TCP byte streams, binary framing, decoders |
| `ByteBufHolder` / `DefaultByteBufHolder` | Yes | Holder manages `content()`; release the **holder**, not both holder and content again |
| `HttpContent`, `FullHttpRequest` / `FullHttpResponse` | Yes in standard Netty implementations | HTTP payload may reside in a reference-counted `ByteBuf` |
| `DatagramPacket` (Netty) | Yes in the envelope-wrapping-`ByteBuf` model | UDP message has content and address info; release packet per ownership |
| `WebSocketFrame` | Yes via holder structure | Frame payload is reference-counted |
| `String`, `Integer`, ordinary immutable DTOs | No | Do not cast to call `ByteBuf.release()`; `ReferenceCountUtil.release(obj)` is a no-op |
| Custom message | Depends on design | May implement `ReferenceCounted` itself or hold a `ByteBuf` with a custom cleanup contract |

**Note:** A POJO that *contains a `ByteBuf` field* yet **does not implement `ReferenceCounted`** will not be automatically scanned and released by `ReferenceCountUtil.release(pojo)`. Release responsibility must be handled by the wrapper or handler per its explicit contract.

### 2.2. Ownership follows the message, not handler names

Suppose the pipeline is:

```mermaid
flowchart LR
    A["Inbound socket"] --> B["FrameDecoder"]
    B --> C["AuditHandler"]
    C --> D["BusinessHandler"]
    D --> E["TAIL"]
    C -. "forward: transfer rights" .-> D
    D -. "consume: release" .-> F["refCnt → 0"]
```

- The decoder creates/passes the message into the pipeline with defined ownership responsibility.
- Handler C only observes and **forwards** the message to D; C does not release the transferred reference.
- Handler D finishes processing and **does not forward**, so D releases if the message is reference-counted.
- If D keeps the message for another task, it must establish explicit ownership before the callback completes.

You cannot decide "whether to release" solely from `msg instanceof ByteBuf`: the **consume vs. forward** condition matters just as much as the message type.

## 3. ReferenceCountUtil APIs

`io.netty.util.ReferenceCountUtil` operates on a generic `Object` parameter. Main methods:

| Method | On objects implementing `ReferenceCounted` | On ordinary objects | Practical meaning |
| --- | --- | --- | --- |
| `ReferenceCountUtil.retain(msg)` | Calls `retain()`, increments counter | Returns object unchanged | Creates an extra reference-holding right when needed |
| `ReferenceCountUtil.retain(msg, n)` | Increments counter by `n` | Does nothing | Only use with a plan to return all `n` references |
| `ReferenceCountUtil.release(msg)` | Calls `release()` | Returns `false`, does nothing | Returns one ownership |
| `ReferenceCountUtil.release(msg, n)` | Decrements reference count by `n` | Returns `false` | For explicitly counted ownerships |
| `ReferenceCountUtil.touch(msg)` | Records diagnostic marker if object supports it | Does nothing | Traces message path |
| `ReferenceCountUtil.touch(msg, hint)` | Attaches hint when leak detector supports it | Does nothing | Adds context for buffer operations |
| `ReferenceCountUtil.safeRelease(msg)` | Attempts release, catches/logs errors thrown | Does nothing | Best-effort cleanup; does not replace proper ownership |

**Easily confused detail:** `release(msg)` returns `true` **when the decrement actually causes the object to be deallocated**. It returns `false` when `msg` is not reference-counted **or** when released once while the counter remains above 0. Therefore `false` **does not mean "release did nothing."**

Example:

```java
ByteBuf buf = Unpooled.buffer(8);  // refCnt = 1
buf.retain();                      // refCnt = 2

boolean first = ReferenceCountUtil.release(buf);  // false; refCnt = 1
boolean second = ReferenceCountUtil.release(buf); // true;  refCnt = 0
boolean third = ReferenceCountUtil.release("text"); // false; no-op

// Do not use buf after refCnt has reached 0.
```

This is a state example. Import `io.netty.buffer.ByteBuf`, `Unpooled`, and `io.netty.util.ReferenceCountUtil` when running.

### 3.1. Why not write `((ByteBuf) msg).release()` in a generic handler?

A handler like `channelRead(ctx, Object msg)` might receive a `String` after `StringDecoder`, an HTTP `ByteBufHolder`, or a custom DTO. Casting to `ByteBuf` will throw `ClassCastException` on those other types.

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        consumeMessage(msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
```

The pattern above fits when the handler **bears final responsibility** for the message and `consumeMessage` only borrows contents within the callback scope. `ReferenceCountUtil.release` properly releases `ReferenceCounted` instances, while for `String`, `Integer`, or plain objects it does nothing.

**Do not copy this pattern into a handler that forwards messages.** If `consumeMessage` already transferred ownership elsewhere, `finally release(msg)` can cause double-release or use-after-release.

### 3.2. `retain(Object)` does not make an object thread-safe

`ReferenceCountUtil.retain(msg)` only increments the ref-count (if the object supports it). It **does not**:

- Copy data.
- Lock contents against modification.
- Guarantee another decoder/handler won't advance `readerIndex`.
- Stop an in-flight task when a request is cancelled.
- Retain the entire Java object graph of a POJO that does not implement `ReferenceCounted`.

If you need **independent** data across threads or unrelated lifetimes, consider `ByteBuf.copy()`, a `byte[]` snapshot, or an immutable DTO, and set quotas on copied volume.

### 3.3. What is `touch(Object, hint)` for?

`touch` does not increment or decrement `refCnt`; it leaves a trace so Netty's leak detection tool can help follow an tracked object's path.

```java
ReferenceCountUtil.touch(msg, "after frame decoder");
ctx.fireChannelRead(msg);
```

Useful hints include `"decoded"`, `"queued-business-task"`, and `"handed-to-outbound"`. Never put passwords, tokens, PII, or full payloads into hints. Hints are only useful when the corresponding tracking mechanism is active; calling `touch` **does not guarantee** a leak log will appear.

### 3.4. `safeRelease` does not mean "safe to call arbitrarily many times"

`safeRelease(msg)` tries to catch/log exceptions if release fails, often useful on best-effort cleanup branches. However:

- It does not automatically identify the true owner.
- It does not turn a duplicate release into valid behavior.
- It can obscure ownership bugs if used indiscriminately.
- It does not solve use-after-release on the buffer.

On main handling paths and in unit tests, prefer `release(msg)` with clear owner rules so bugs surface; use `safeRelease` intentionally when attempting cleanup along another error path, while still monitoring logs/metrics.

## 4. Three distinct actions: consume, forward, and keep extra

For every inbound `msg`, the handler must choose an action.

```mermaid
flowchart TD
    IN["channelRead(ctx, Object msg)"] --> DEC{"What does handler do?"}
    DEC -->|"Consume, ends here"| CON["Process inside callback"]
    CON --> REL["ReferenceCountUtil.release(msg)"]
    DEC -->|"Forward to next handler"| FOR["ctx.fireChannelRead(msg)"]
    FOR --> NEXT["Downstream receives ownership"]
    DEC -->|"Use after callback"| RET["retain/copy and create separate owner"]
    RET --> TASK["Later task / callback"]
    TASK --> FIN["Release extra reference when done"]
    RET --> OWN["Original inbound ref: forward or release"]
```

### 4.1. Consume: release exactly once

```java
public final class DropHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(
            ChannelHandlerContext ctx, Object msg) {
        try {
            // Handler intentionally blocks and does not forward message.
            System.out.println("Dropped: " + msg.getClass().getSimpleName());
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

`DropHandler` is the **final consumption point** for the message and does not call `ctx.fireChannelRead(msg)`. It works for `ByteBuf` and other object types. However, dropping messages is an **application policy**; do not install this handler ahead of codecs/business handlers unless you genuinely intend to discard data.

### 4.2. Forward: transfer ownership, do not release afterward

```java
public final class PassThroughHandler
        extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(
            ChannelHandlerContext ctx, Object msg) {
        ReferenceCountUtil.touch(msg, "pass-through");
        ctx.fireChannelRead(msg); // Downstream receives message.
        // DO NOT call release(msg) here.
    }
}
```

**Why?** If downstream is an auto-releasing `SimpleChannelInboundHandler<ByteBuf>`, it will free the message after handling it. If upstream also calls `release` after `ctx.fireChannelRead`, a buffer may be freed **twice** or freed while the downstream handler still needs it.

On the forward path, any changes to read/write indices before forwarding must be intentional. If a handler only needs to inspect a few bytes, use `getByte(index)` instead of `readByte()` when you do not want to consume data meant for the next handler.

### 4.3. Conditionally choosing consume or forward

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    boolean transferred = false;
    try {
        if (shouldForward(msg)) {
            // Mark transferred BEFORE calling downstream:
            // if downstream fails, message owner is already downstream.
            transferred = true;
            ctx.fireChannelRead(msg);
            return;
        }
        handleLocally(msg);
    } finally {
        if (!transferred) {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

This is an **illustrative skeleton**, assuming `shouldForward` and `handleLocally` are application-defined. Ensure `handleLocally` does not itself retain/transfer ownership; if it does, add the corresponding ownership branch. The `transferred` flag matters because an exception after forwarding **does not** grant the upstream handler the right to release the message again.

### 4.4. Keep extra: two independent ownerships

Example of a handler wanting both to **forward a ByteBuf** downstream and keep it for an asynchronous task:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Create an extra reference for the async branch.
    ReferenceCountUtil.retain(msg);

    try {
        enqueueAsyncAudit(msg); // Must take ownership of the extra reference.
    } catch (RuntimeException e) {
        // Could not hand off the async reference.
        ReferenceCountUtil.release(msg);
        throw e;
    }

    // Hand off the original inbound reference to the rest of the pipeline.
    ctx.fireChannelRead(msg);
}
```

The snippet above **is strictly an ownership skeleton**. `enqueueAsyncAudit` must define proper cleanup for success, failure, rejection, and tasks cancelled **before running**; otherwise the extra retain creates a memory leak. If `msg` is a `String`, `retain`/`release` are no-ops. If `msg` is a mutable `ByteBuf`, the async branch and downstream may **concurrently** touch the same data; prefer an immutable snapshot when processing on another executor.

## 5. Generic handlers versus SimpleChannelInboundHandler

Two commonly used inbound handler classes have **different ownership contracts**.

| Class | Commonly overridden callback | Default release handling |
| --- | --- | --- |
| `ChannelInboundHandlerAdapter` | `channelRead(ctx, Object msg)` | Does not auto-release inbound messages you consume |
| `SimpleChannelInboundHandler<I>` | `channelRead0(ctx, I msg)` | For messages **matching type `I`** with `autoRelease=true`, releases after `channelRead0` |
| `SimpleChannelInboundHandler<I>` with `autoRelease=false` | `channelRead0(...)` | Does not auto-release; application is responsible |
| `ByteToMessageDecoder` / `MessageToMessageDecoder` | `decode(...)` | Have specific input/output contracts; read their APIs rather than mechanically applying generic rules |

In `SimpleChannelInboundHandler<I>`, messages **not matching type `I`** are normally forwarded down the pipeline. By contrast, with `SimpleChannelInboundHandler<Object>`, **every message matches** `Object`, so by default it auto-releases all messages handled by the callback, including `ByteBuf`, `ByteBufHolder`, and custom `ReferenceCounted` objects.

### 5.1. Trap: forwarding inside `SimpleChannelInboundHandler<Object>`

```java
// WRONG: handler auto-releases msg after channelRead0.
public final class BrokenForwarder
        extends SimpleChannelInboundHandler<Object> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Object msg) {
        ctx.fireChannelRead(msg); // Downstream may have already released.
        // After callback, base class auto-releases msg again.
    }
}
```

This bug may stay hidden with `String` since Strings are not reference-counted. Yet when receiving a `ByteBuf`, downstream may hit use-after-release or double-release.

**Preferred approach** for a handler forwarding multiple message types: use `ChannelInboundHandlerAdapter` and do not release once ownership has been transferred.

If forced to use `SimpleChannelInboundHandler<Object>`, one option is to **retain before forwarding** to balance the current handler's auto-release:

```java
// Illustrates balancing references when autoRelease=true.
// Downstream must still ensure it releases the forwarded reference.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(ReferenceCountUtil.retain(msg));
}
```

With an initial buffer `refCnt=1`, `retain` raises it to 2, the base class auto-releases once down to 1, and downstream takes responsibility for the remaining reference. Still, this is harder to read than a pass-through adapter; **never retain merely "just to be safe"** without a matching owner.

### 5.2. What is wrong with manually releasing in `SimpleChannelInboundHandler<ByteBuf>`?

```java
// WRONG if autoRelease=true (the default).
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf buf) {
    try {
        process(buf);
    } finally {
        buf.release();
    }
}
// Base class also auto-releases, leading to double-release.
```

If choosing to manage releases manually in `channelRead0`, use constructor `super(false)` (auto-release off) or design the handler with `ChannelInboundHandlerAdapter`. Do not mix mechanisms without an explicit contract.

## 6. ReferenceCountUtil with ByteBufHolder and message wrappers

`ByteBufHolder` wraps an inner `ByteBuf`, such as HTTP content or a WebSocket frame. Netty normally provides implementations where the holder itself also participates in reference counting.

```java
ByteBuf payload = Unpooled.copiedBuffer(
    "example", StandardCharsets.UTF_8);
ByteBufHolder holder = new DefaultByteBufHolder(payload);

System.out.println(holder.refCnt()); // Usually 1.
ReferenceCountUtil.release(holder);  // Releases holder's ownership.

// DO NOT call payload.release() again for the same reference.
```

**Common mistake:**

```java
// WRONG: the same ownership is released twice.
ByteBuf content = holder.content();
ReferenceCountUtil.release(content);
ReferenceCountUtil.release(holder);
```

A holder normally delegates `refCnt/release` to its content. If you grab `content()` merely to read/observe, **release the holder once** when done consuming; do not release both. If you need `content` beyond the holder's lifetime, create an explicit new reference such as `holder.content().retainedDuplicate()`, then release that new reference independently.

### 6.1. DatagramPacket and multi-type messages in Netty

Netty UDP commonly receives a `DatagramPacket` containing a `ByteBuf` content plus sender/recipient addresses. Release must follow the envelope contract; do not release the payload and then release the packet for the same ownership.

Similarly, an HTTP pipeline can emit `HttpRequest`, `HttpContent`, or `FullHttpRequest`; these types differ in payload and ownership. A generic handler can call `ReferenceCountUtil.release(msg)` at the **final consume point** to avoid casting to `ByteBuf`, yet that **does not** mean all messages are buffers or need the same parser.

### 6.2. Custom wrappers not implementing ReferenceCounted

`ReferenceCountUtil.release(myPojo)` only checks whether `myPojo` actually implements `ReferenceCounted`; it does not walk fields automatically:

```java
final class RequestEnvelope {
    final ByteBuf content;
    RequestEnvelope(ByteBuf content) {
        this.content = content;
    }
}

// Since RequestEnvelope does not implement ReferenceCounted:
RequestEnvelope req = new RequestEnvelope(
    Unpooled.buffer(16));

ReferenceCountUtil.release(req); // no-op; content still needs cleanup.
req.content.release();           // Current owner frees content.
```

When designing message types carrying reference-counted payloads, decide clearly: either the wrapper also implements `ReferenceCounted` and manages `content` properly, or owning handlers must follow an explicit content-release rule. Never rely on the generic utility to release an object graph.

## 7. Complete example: TCP server safely handling Object messages

The following Netty 4.x example uses **length-prefixed TCP**. The client sends `4-byte big-endian length + UTF-8 payload`; `LengthFieldBasedFrameDecoder` turns the byte stream into a `ByteBuf` per frame. The server has:

- `TraceAndForwardHandler`: receives `Object`, observes it, and transfers ownership to the next handler; **does not release**.
- `GenericTerminalHandler`: receives `Object`, reads by actual type, sends a text reply, and calls `ReferenceCountUtil.release(msg)` in `finally` because the handler **consumes** every message.
- `StringEncoder` ahead of both handlers to encode UTF-8 text replies on the outbound path.

This is a real TCP socket example using loopback `127.0.0.1:9098`, a 4096-byte frame cap, and no blocking work on the EventLoop. The `ByteBufHolder`/`String` branches in the terminal handler are designed for **testing with `EmbeddedChannel`**, because the example's TCP decoder normally emits `ByteBuf`.

```mermaid
flowchart LR
    W["TCP wire<br/>[length][payload]"] --> F["LengthFieldBasedFrameDecoder"]
    F --> T["TraceAndForwardHandler<br/>forward, no release"]
    T --> G["GenericTerminalHandler<br/>consume, release in finally"]
    G -->|"String response"| E["StringEncoder (outbound)"]
    E --> R["TCP peer"]
```

### 7.1. Java server code

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufHolder;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;

public final class GenericReferenceCountServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LengthFieldBasedFrameDecoder(
                                    4096, 0, 4, 0, 4))
                            // Encoder sits ahead of response-creating handler.
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("trace", new TraceAndForwardHandler())
                            .addLast("terminal", new GenericTerminalHandler());
                    }
                })
                .bind("127.0.0.1", 9098)
                .sync() // Wait only on main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9098");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    static final class TraceAndForwardHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(
                ChannelHandlerContext ctx, Object msg) {
            // Use touch only for diagnostics if leak tracking supports it.
            ReferenceCountUtil.touch(msg, "trace-before-terminal");
            ctx.fireChannelRead(msg); // Transfer ownership downstream.
        }
    }

    static final class GenericTerminalHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(
                ChannelHandlerContext ctx, Object msg) {
            try {
                String command;

                if (msg instanceof ByteBuf) {
                    ByteBuf data = (ByteBuf) msg;
                    // Do not advance readerIndex when merely converting to String.
                    command = data.toString(
                        data.readerIndex(),
                        data.readableBytes(),
                        StandardCharsets.UTF_8);
                } else if (msg instanceof ByteBufHolder) {
                    ByteBuf data = ((ByteBufHolder) msg).content();
                    command = data.toString(
                        data.readerIndex(),
                        data.readableBytes(),
                        StandardCharsets.UTF_8);
                } else if (msg instanceof String) {
                    command = (String) msg;
                } else {
                    send(ctx, "ERR unsupported message type\n");
                    return;
                }

                if ("PING".equals(command)) {
                    send(ctx, "PONG\n");
                } else if (command.startsWith("ECHO ")) {
                    send(ctx, command.substring(5) + "\n");
                } else {
                    send(ctx, "ERR unknown command\n");
                }
            } finally {
                // Terminal handler does not forward, so it owns the release.
                // String/POJOs normally do not implement ReferenceCounted:
                // ReferenceCountUtil.release() is a no-op for them.
                ReferenceCountUtil.release(msg);
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }

        private static void send(
                ChannelHandlerContext ctx, String response) {
            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
    }
}
```

**How to understand this pipeline's ownership:**

1. `LengthFieldBasedFrameDecoder` creates an inbound frame `ByteBuf`, handed into the pipeline after decoding per Netty's contract.
2. `TraceAndForwardHandler` does not use auto-releasing `SimpleChannelInboundHandler<ByteBuf>`; it only observes and calls `ctx.fireChannelRead(msg)`. Afterward it **does not release**.
3. `GenericTerminalHandler` reads the message by its actual type. If it is a `ByteBufHolder`, it reads `content()` yet **releases the holder**, not `content` separately.
4. `GenericTerminalHandler` uses `finally` to clean up even if text conversion fails. For a non-reference-counted `String`, `ReferenceCountUtil.release` does nothing.
5. The outbound response is a `String`, traveling in reverse through `StringEncoder` before going to TCP. The inbound buffer is not passed directly to outbound; thus inbound can be released after building the response.
6. `CLOSE_ON_FAILURE` closes the connection when outbound writing fails, and does not mean a successful Future confirms the application peer read the reply.
7. Frames have a 4-byte length header, and `maxFrameLength=4096` counts total frame length measured by the decoder. Valid payloads must respect this total cap, not assume all 4096 bytes are available for payload.

### 7.2. Java client testing real TCP

The Java client uses `DataOutputStream.writeInt` to send a big-endian length prefix. Because the server replies with newline-terminated text, the client reads using `BufferedReader.readLine`:

```java
import java.io.BufferedReader;
import java.io.DataOutputStream;
import java.io.InputStreamReader;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class GenericReferenceCountClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9098);
             DataOutputStream out =
                 new DataOutputStream(socket.getOutputStream());
             BufferedReader in = new BufferedReader(
                 new InputStreamReader(socket.getInputStream(),
                     StandardCharsets.UTF_8))) {

            socket.setSoTimeout(5000);
            for (String command : new String[] {
                    "PING", "ECHO hello", "UNKNOWN", "PING"}) {
                byte[] payload = command.getBytes(StandardCharsets.UTF_8);
                out.writeInt(payload.length);
                out.write(payload);
                out.flush();

                String response = in.readLine();
                System.out.println(command + " -> " + response);
            }
        }
    }
}
```

Typical output:

```text
PING -> PONG
ECHO hello -> hello
UNKNOWN -> ERR unknown command
PING -> PONG
```

An invalid-command error does not necessarily close the TCP Channel; that is merely a protocol choice in the example. If the decoder encounters an oversized frame or truncated input, exception handling and closing policy must be designed separately. This sample code prioritizes illustrating **reference counting across multiple message types** rather than serving as a full production server with TLS, authentication, and quotas.

## 8. Asynchronous handling: retain, copy, cancellation, and EventLoop

### 8.1. Why retain an extra reference?

A handler like `SimpleChannelInboundHandler<ByteBuf>` auto-releases the inbound buffer by default when `channelRead0` completes. If you pass the buffer straight into a task running later, the task may access already-released memory:

```java
// WRONG if buffer is auto-released after callback.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    ctx.executor().schedule(() -> {
        process(input); // May use ByteBuf already at refCnt=0.
    }, 1, TimeUnit.SECONDS);
}
```

If needed past the callback, you must **copy** or **retain** with matching cleanup.

### 8.2. Prefer snapshots for work on another executor

If payloads are size-bounded, an approach with clear ownership is converting to an independent `byte[]` **before the callback returns**:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    int size = input.readableBytes();
    if (size > 8192) {
        ctx.close();
        return;
    }

    byte[] snapshot = new byte[size];
    input.getBytes(input.readerIndex(), snapshot);

    try {
        boundedBusinessPool.execute(() -> {
            String result = blockingService(snapshot);
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(result + "\n");
                }
            });
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.close(); // Example rejection policy.
    }
}
```

This is a **non-standalone snippet**: `boundedBusinessPool`, `blockingService`, and outbound encoders must be configured; production must handle errors/timed-out results, response ordering, executor shutdown, per-Channel quotas, exceptions on business threads, and metrics. Still, `snapshot` is independent of `input`'s lifecycle, reducing use-after-release risk; `SimpleChannelInboundHandler` continues auto-releasing the inbound `ByteBuf`.

If slow operations can cause backpressure, only copy payloads after securing quota/in-flight capacity; do not push thousands of snapshots into an unbounded queue. For very large payloads, consider streaming/chunking and memory limits.

### 8.3. Retain does not automatically solve cancellation

Pattern for keeping an extra reference:

```java
ByteBuf owned = input.retainedDuplicate();

try {
    executor.execute(() -> {
        try {
            process(owned);
        } finally {
            owned.release();
        }
    });
} catch (RejectedExecutionException e) {
    owned.release(); // Task was not accepted by executor.
    throw e;
}
```

The code above is only correct when the executor actually runs the task **once**, the task is not cancelled before starting, and `process` does not transfer ownership. If a Future/task is cancelled **before the `Runnable` starts**, `finally` inside the `Runnable` does not run, causing a leak. If the task already started, releasing immediately on the cancelling thread can cause use-after-release.

A production solution needs an **owner state machine** managing the task and buffer, knowing when consumers no longer use the memory, and releasing **exactly once**. Never simply call `ReferenceCountUtil.safeRelease(msg)` in the callback, cancel listener, and future listener hoping double-release won't happen.

### 8.4. Concurrent retain and forward can cause races

Incrementing ref-count allows **two ownerships** to exist; it does not isolate mutations to the data:

```text
                    +--- Downstream handler: may mutate readerIndex
ByteBuf shared ------|
                    +--- Async auditor: reads same memory region
```

If the auditor reads after downstream alters `readerIndex` or overwrites bytes, results can be corrupted. To give both sides immutable data, create a snapshot or enforce that neither side mutates. For sensitive binary protocols, **intentional copying** is often easier to verify than "zero-copy" optimizations lacking lifetime contracts.

## 9. Outbound ownership: when must you not release?

Netty manages several reference-counted outbound message types, such as `ByteBuf`. When calling `ctx.writeAndFlush(buf)` and the message enters the outbound pipeline, the framework/outbound handlers assume responsibility per the operation's contract. Application code **must not release that same reference immediately afterward**.

```java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes("OK\n".getBytes(StandardCharsets.UTF_8));

// Transfer ownership to outbound pipeline.
ctx.writeAndFlush(response)
    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

// WRONG: response.release() right here if ownership was transferred.
```

**If you need to keep reading after sending**, use additional ownership before writing:

```java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes("OK\n".getBytes(StandardCharsets.UTF_8));

ByteBuf localCopy = response.copy(); // Separate snapshot for auditing.
ctx.writeAndFlush(response);         // Hand response over to Netty.

try {
    audit(localCopy);
} finally {
    localCopy.release(); // Only release the copy you own.
}
```

The snippet above is simple in ownership yet calls `audit` synchronously. If `audit` performs blocking I/O or heavy CPU work, offload it to a bounded executor and manage `localCopy`'s lifetime across completion/cancel. Never run blocking work on the EventLoop.

### 9.1. Care when writing custom outbound handlers

A custom `ChannelOutboundHandler` may receive `msg` as a `ByteBuf`, `ByteBufHolder`, or POJO. If the handler decides to **drop** the message, it must free the reference it owns and complete/fail the `ChannelPromise` per contract so the caller does not wait forever.

If the handler **forwards** via `ctx.write(msg, promise)`, it has transferred ownership downstream; do not release that same reference. If the handler **transforms** the old message into a new message, handle ownership of **both**: release input if consumed, transfer output per contract. Avoid both calling `ReferenceCountUtil.release(input)` and letting an encoder base class auto-release input.

### 9.2. A failed Future does not tell you who owns the buffer

A write `ChannelFuture` can fail. That does not permit arbitrarily calling `ReferenceCountUtil.release(buf)` in a listener without checking **whether the pipeline already took over the message**, because Netty releases messages along many failure paths. Double-release inside a failure listener is a common bug.

If you need to keep the buffer on write failure for retries, create a **separate reference/copy** and design retries with request IDs/idempotency; never assume the buffer was returned to the caller merely because the Future failed.

## 10. Leak detection: diagnostic tool, not a replacement for ownership tests

Netty supports `ResourceLeakDetector` to record traces for reference-counted objects dropped without release. In test environments, configure an appropriate leak detection level:

```text
-Dio.netty.leakDetection.level=advanced
```

Levels like `PARANOID` can help in small tests yet carry very high overhead; do not enable heavy levels arbitrarily in production. `ReferenceCountUtil.touch(msg, hint)` adds breadcrumbs about where messages traveled when leak tracking is active.

**Absence of leak warnings does not prove zero leaks.** Depending on configuration, the detector uses sampling and GC decides when traces may appear. **Double-release** or **use-after-release** bugs can throw `IllegalReferenceCountException` without necessarily emitting leak logs.

### 10.1. Three bug classes to distinguish

| Bug | Symptom | Common cause |
| --- | --- | --- |
| **Memory leak** | Direct memory climbs, `LEAK` logs may appear | Consumed without release; retained for async then forgot release on cancel |
| **Double-release** | `IllegalReferenceCountException`, negative/0 refCnt | Two handlers both assume ownership; releasing both content and holder |
| **Use-after-release** | Buffer inaccessible or corrupted data | Handler uses view/slice after final owner released |
| **Shared mutation** | Wrong payload despite valid refCnt | Two executors concurrently mutate data/`readerIndex` on shared buffer |
| **Erroneous outbound release** | Write failures or buffer corruption | Caller releases right after write when Netty already took ownership |

For debugging, log metadata such as Channel ID, message type, frame size, and ownership handoff steps. Never log secrets or large `ByteBuf` payloads directly into exceptions/traces. Prioritize tracing **the path from allocation to final owner**, rather than sprinkling `safeRelease` at the end of every callback.

## 11. Testing with EmbeddedChannel

`EmbeddedChannel` lets you feed multiple message types into a pipeline without real sockets. This is especially useful to prove a generic handler behaves properly with `ByteBuf`, `ByteBufHolder`, and `String`.

### 11.1. Testing consumption of multiple message types

The test uses `GenericTerminalHandler` from section 7 in a pipeline **without `StringEncoder`**, because it checks outbound `String`s directly:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufHolder;
import io.netty.buffer.DefaultByteBufHolder;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;

public final class GenericReferenceCountTest {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            new GenericReferenceCountServer.GenericTerminalHandler()
        );

        try {
            ByteBuf ping = Unpooled.copiedBuffer(
                "PING", StandardCharsets.UTF_8);
            channel.writeInbound(ping);
            expect(channel, "PONG\n");

            if (ping.refCnt() != 0) {
                throw new AssertionError("PING ByteBuf not released");
            }

            ByteBufHolder holder = new DefaultByteBufHolder(
                Unpooled.copiedBuffer(
                    "ECHO holder", StandardCharsets.UTF_8));
            channel.writeInbound(holder);
            expect(channel, "holder\n");

            if (holder.refCnt() != 0) {
                throw new AssertionError("Holder not released");
            }

            channel.writeInbound("PING");
            expect(channel, "PONG\n");

            channel.writeInbound(Integer.valueOf(42));
            expect(channel, "ERR unsupported message type\n");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static void expect(
            EmbeddedChannel ch, String expected) {
        Object response = ch.readOutbound();
        if (!expected.equals(response)) {
            throw new AssertionError(
                "Expected [" + expected + "], got [" + response + "]");
        }
    }
}
```

**Why is this test meaningful?**

- `ByteBuf ping` is consumed and released once, yielding `refCnt() == 0`.
- `DefaultByteBufHolder` is released through the holder, dropping content's counter to 0.
- `String` and `Integer` do not implement `ReferenceCounted`, so the `ReferenceCountUtil.release(msg)` branch throws no exception.
- Without an encoder installed, outbound in `EmbeddedChannel` remains a `String`, matching `expect`. If adding `StringEncoder`, outbound becomes a `ByteBuf` and the test must read contents and release it upon retrieval.

**Limitation:** This test verifies the generic terminal handler, not that a TCP socket performed proper framing or the kernel transmitted data. That is the job of integration tests with a real server.

### 11.2. Testing forward without double-release

```java
EmbeddedChannel channel = new EmbeddedChannel(
    new GenericReferenceCountServer.TraceAndForwardHandler(),
    new GenericReferenceCountServer.GenericTerminalHandler()
);

try {
    ByteBuf input = Unpooled.copiedBuffer(
        "PING", StandardCharsets.UTF_8);

    channel.writeInbound(input);
    String reply = channel.readOutbound();

    if (!"PONG\n".equals(reply)) {
        throw new AssertionError("Wrong reply");
    }
    if (input.refCnt() != 0) {
        throw new AssertionError("Input must be released by terminal");
    }
} finally {
    channel.finishAndReleaseAll();
}
```

This snippet assumes the corresponding imports. `TraceAndForwardHandler` does not release; the terminal handler releases. If you change the trace handler to `ctx.fireChannelRead(msg); ReferenceCountUtil.release(msg);`, the release path runs twice and the test catches the error.

### 11.3. Testing ReferenceCountUtil standalone without sockets

```java
ByteBuf b = Unpooled.buffer(4);
try {
    if (b.refCnt() != 1) {
        throw new AssertionError("Unexpected initial refCnt");
    }

    ReferenceCountUtil.retain(b);
    if (b.refCnt() != 2) {
        throw new AssertionError("retain failed");
    }

    if (ReferenceCountUtil.release(b)) {
        throw new AssertionError("Not deallocated yet");
    }
    if (b.refCnt() != 1) {
        throw new AssertionError("Wrong refCnt");
    }
} finally {
    ReferenceCountUtil.release(b); // Close remaining ownership.
}

if (ReferenceCountUtil.release("ordinary String")) {
    throw new AssertionError("String must not be ref-counted");
}
```

In tests, only call `release` when sure a corresponding reference exists. Never write "try releasing one more time just to see" in a real pipeline where other handlers use the memory.

### 11.4. Test cases worth adding

| Test | Data path | What to assert |
| --- | --- | --- |
| Consume `ByteBuf` | Valid frame | Handler releases exactly once |
| Forward `ByteBuf` | Trace → terminal | Upstream does not release; downstream releases |
| Consume `ByteBufHolder` | Holder carrying payload | Releases holder, does not double-release content |
| Non-reference-counted | `String`, DTO | `ReferenceCountUtil.release` does not break object |
| Exception before finish consuming | Parser throws error | `finally` releases input; Channel policy handles exception |
| Async retain succeeds | Retain → task uses → releases | No leak, accurate result |
| Executor rejects | Retain/copy then task rejected | Immediate cleanup, `refCnt` does not stay elevated |
| Cancel before task runs | Task never executes `finally` | Dedicated owner still releases |
| Cancel while task is running | Consumer still reading buffer | No premature release; wait safely for completion |
| Outbound write fails | Handler creates `ByteBuf` then writes | No double-release on buffer handed to Netty |
| Mixed pipeline types | `ByteBuf`, `String`, holder, custom DTO | No bad casts; each type has a policy |
| Leak detector | Intentionally omit release in isolated test | Leak detection aids investigation; do not rely on GC as sole assertion |

## 12. ReferenceCountUtil in TCP, UDP, TLS, and codecs

### 12.1. TCP streams and decoders

TCP does not preserve message boundaries. `ByteToMessageDecoder`, `LengthFieldBasedFrameDecoder`, and other codecs turn the byte stream into application frames. A generic handler cannot simply take raw `ByteBuf`s and assume each `channelRead` corresponds to one complete request.

After decoders, messages may be `ByteBuf`, `String`, or POJOs depending on the pipeline. Ownership of each type follows handler/codec contracts. With `StringDecoder`, downstream need not release a `ByteBuf` already consumed by the decoder; downstream receives `String` and `ReferenceCountUtil.release(String)` is a no-op.

### 12.2. UDP DatagramPacket

A Netty `DatagramPacket` carries payload plus addresses. You can read `packet.content()`, `packet.sender()`, and `packet.recipient()`, yet when finished with the message, release the **packet owner**. When sending a packet outbound over a Channel, hand over the packet per the write contract; do not release both the packet and its content under the same ownership.

### 12.3. TLS and HTTP/WebSocket messages

With TLS, `SslHandler` processes encrypted records while downstream decoders see plaintext payloads as appropriate messages. Do not retain an NIO view of a pooled `ByteBuf` after its owner releases just because the data passed through TLS.

With HTTP/WebSocket, many objects are `ByteBufHolder`s, yet never assume every `HttpRequest`, `HttpContent`, or POJO is the exact same ref-counted type. Use matching handler types, understand decoder/aggregator auto-release, and avoid redundant releases. A `FullHttpRequest` with a payload may still require releasing when consumed by a handler, even if the handler only reads headers and never directly calls `content()`.

## 13. Backpressure and bounding extra retained references

Reference counting solves **lifetime**, not **unbounded data buffering**. An application can retain accurately and eventually release accurately, yet hold so many queued payloads that direct memory spikes before processing finishes.

For example, 20,000 Channels each holding 5 frames of 64 KiB need roughly the following for payloads alone:

```text
20,000 × 5 × 64 KiB = 6,400,000 KiB ≈ 6.1 GiB
```

That excludes metadata, kernel buffers, outbound queues, TLS buffers, allocator pools, and object overhead. Therefore, limit **in-flight message count and total bytes**, not just leaks.

| Bottleneck | Signal to observe | Appropriate policy |
| --- | --- | --- |
| Blocked worker/EventLoop | Event-loop lag, p99 latency | Do not block; offload to bounded executor |
| Full business pool | Task queue length, reject count | Cap in-flight, reply BUSY/close controllably |
| Outbound backlog | `isWritable()`, watermarks | Pause producer, throttle write rate |
| Too-fast inbound | Frame count/bytes per Channel | Quotas, resumable `autoRead`, framing limits |
| Many retained buffers | Active references, direct memory | Release on completion/cancel; shrink retained data |
| Early client disconnect | `channelInactive`, pending jobs | Cancel/clean up, drop late replies |
| Codec or TLS errors | Exceptions/user events | Clean up all owned buffers, close if state untrusted |

Pausing `autoRead` does not clear buffers already in the kernel or queues. `isWritable()` reflects outbound flow control, **not** whether CPU/DB work is keeping up. Business-level quotas and deadlines are always required.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Casting every `Object` to `ByteBuf` | `ClassCastException` on String/holder/DTO | Check types; use `ReferenceCountUtil` at the right spots |
| Handler consumes `ByteBuf` without releasing | Direct/heap buffer leak | `try/finally` at terminal owner |
| Handler forwards then releases same reference | Double-release/use-after-release | Transfer ownership with `ctx.fireChannelRead`, do not release upstream |
| `SimpleChannelInboundHandler<Object>` forwards without retaining | Base class auto-releases after callback | Use `ChannelInboundHandlerAdapter`, or retain/`autoRelease=false` by contract |
| `SimpleChannelInboundHandler<ByteBuf>` manually releases despite `autoRelease=true` | Double-release | Let base class release, or use `super(false)` and manage manually |
| Releasing `holder.content()` then releasing holder | Double-release payload | Release holder once |
| Calling `release(pojo)` expecting to free nested `ByteBuf` field | Leak | Custom wrapper with explicit ownership or explicit content release |
| Retaining for async yet failing to release when cancelled before running | Memory leak | Lifecycle-tracked owner, cleanup on reject/cancel/close |
| Cancelling task and releasing while task still reads buffer | Use-after-release | Wait until consumer truly stops or use independent snapshot |
| Calling `safeRelease` on every branch | Can mask ownership bugs | Pick single owner, test double-release |
| Writing outbound then releasing same buffer | Corrupted write, double-release | Hand off ownership to pipeline |
| Polling `refCnt()` for check-then-act across threads | Lifetime race | Serialize ownership or use state machine |
| Using `touch` to "retain" a buffer | Does not increment `refCnt` | Use `retain` or `copy` when needed |
| Letting queued retained buffers grow unboundedly | Memory pressure despite zero leaks | Quotas/flow control and deadlines |
| Assuming no `LEAK` log in tests means zero leaks | Misses bugs due to sampling/GC | Write ownership tests and analyze all cleanup paths |

## 15. Hands-on exercises

**Exercise 1 — ReferenceCountUtil API.** Allocate a `ByteBuf` with `refCnt=1`, call `retain`, then call `release` twice. Record `refCnt` and the boolean return of `release` at each step. Why can `release` return `false` even though the counter decremented?

**Exercise 2 — Mixed messages.** Write a `ChannelInboundHandlerAdapter` accepting `Object`, logging its type, and handling `ByteBuf`, `ByteBufHolder`, and `String`. Only call `ReferenceCountUtil.release(msg)` on the consume branch. Add `EmbeddedChannel` unit tests for each type.

**Exercise 3 — Forward trap.** Place a `SimpleChannelInboundHandler<Object>` ahead of `GenericTerminalHandler`, intentionally forward directly, and observe the reference-count failure. Fix it using an adapter or balanced retain, and explain how ownership changed.

**Exercise 4 — Holder and content.** Create a `DefaultByteBufHolder` from a `ByteBuf`. Read `holder.content()` only, release the holder, and inspect `refCnt`. Why is also releasing `content` wrong?

**Exercise 5 — Custom envelope.** Create a `RequestEnvelope` POJO holding a `ByteBuf` without implementing `ReferenceCounted`. Prove `ReferenceCountUtil.release(envelope)` does not release `content`. Redesign the wrapper or handler for explicit cleanup.

**Exercise 6 — Async audit.** A handler both forwards a buffer and sends a snapshot to an audit executor. Compare `retain` versus `copy`. Test executor rejection, task cancellation before running, Channel closure, and late results.

**Exercise 7 — Outbound ownership.** Allocate a `ByteBuf` response, call `writeAndFlush`, and inspect the listener. Explain why you do not call `release` right after writing. Use `EmbeddedChannel` to verify the outbound message is read and released by the test once the test becomes owner.

**Exercise 8 — ByteBuf leak detection.** In an isolated test environment, enable an appropriate leak detection level and add a branch that intentionally omits release. Observe the report and fix it. Why is seeing no `LEAK` insufficient to prove code is correct?

**Exercise 9 — Custom decoder.** Write a `ByteToMessageDecoder` classifying frames into `String` and a custom `ByteBufHolder`. Diagram ownership at each handoff, on exceptions, and when the Channel goes inactive. Do not release extra inputs already owned by the decoder when the base class handles them per contract.

**Exercise 10 — Backpressure.** Cap total retained bytes per Channel. When quota fills, pause `autoRead` controllably; once tasks finish and release, resume it. Also design a write-buffer policy for slow-reading peers.

**Exercise 11 — UDP.** Handle `DatagramPacket` received from a client: read sender/content, reply using a new outbound packet, and release the inbound packet once. Explain why you must not release both inbound content and envelope.

**Exercise 12 — Ownership state machine.** Design a `NEW → QUEUED → RUNNING → DONE/CANCELLED` state table for a buffer-holding task; state at each state who is permitted to release, and handle races when cancellation coincides with completion.

### Self-check questions

1. What does `ReferenceCountUtil.release(String)` return and why?
2. Why does `release(ByteBuf) == false` not necessarily mean no release occurred?
3. When a handler forwards a `ByteBuf`, who is the next owner?
4. Does `retain()` create an independent copy of contents?
5. Does `touch()` change the reference count?
6. Does `safeRelease()` allow releasing the same buffer an unlimited number of times?
7. How does `SimpleChannelInboundHandler<Object>` differ from a regular adapter regarding auto-release?
8. Why is releasing both `ByteBufHolder` and `holder.content()` dangerous?
9. Does `ReferenceCountUtil` recursively free a `ByteBuf` inside a POJO?
10. If an async task is cancelled before its `Runnable` runs, will `finally` inside the `Runnable` release the buffer?
11. Why isn't a failed write `ChannelFuture` sufficient grounds for the caller to release an already-handed-over buffer?
12. Can you keep both a buffer and its view across two threads using only `retain` while ignoring synchronization?
13. What must an `EmbeddedChannel` test do when `readOutbound()` returns a `ByteBuf`?
14. Why can memory still climb sharply even when every reference is eventually released?
15. If a handler receives `Object msg` after an HTTP decoder, why shouldn't you cast every message to `ByteBuf`?

**Conclusion:** `ReferenceCountUtil` helps generic code operate more safely across messages **with and without reference counting**, yet it cannot determine proper ownership on its own. Inside a `ChannelPipeline`, treat every message as a resource with one explicit handoff path: **release when consuming; do not release when forwarding; retain/copy when using past the callback and clean up across all success/error/cancel branches**. Check `ByteBufHolder`, outbound writes, executor boundaries, and leak detection before running a Netty server in production.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ReferenceCountUtil](https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html)
- [Netty 4.1 API — ReferenceCounted](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html)
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
- [Netty 4.1 API — ByteBufHolder](https://netty.io/4.1/api/io/netty/buffer/ByteBufHolder.html)
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 API — ChannelInboundHandlerAdapter](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandlerAdapter.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 API — ResourceLeakDetector](https://netty.io/4.1/api/io/netty/util/ResourceLeakDetector.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
