# LineBasedFrameDecoder and Line-Oriented Protocols

## 1. TCP Does Not Send Each Line as a Complete Message

A TCP client sends three commands in succession:

```text
PING\r\n
ECHO hello\r\n
QUIT\r\n
```

On the server side, Netty can receive the data split in any way. One read may hold only `PI`, the next `NG\r`, and the following `\nECHO hello\r\nQUIT\r\n`. Or all three lines might arrive in a single read.

If a handler treats each `channelRead()` as one line, the program will sometimes process incomplete commands and sometimes merge multiple commands into one. This is a framing error: TCP provides an **ordered byte stream** without preserving the boundaries of the sender's `write()` calls.

`LineBasedFrameDecoder` solves a common framing format: each message ends with an LF character (`\n`), optionally preceded by CR (`\r\n`). The decoder cumulates incomplete line bytes, emits each frame once the delimiter is found, and enforces a maximum length.

This lesson, **"LineBasedFrameDecoder and Line-Oriented Protocols"**, belongs to the **Codecs and Framing** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The content ties into building asynchronous clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP, managing `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing.

**Principle:** decouple message boundaries from TCP read boundaries. Framing decoders accept a byte stream; business handlers only process complete frames.

## 2. How Does a Line-Based Protocol Work?

A line-based protocol defines a delimiter marking the end of each message. With `LineBasedFrameDecoder`, the delimiter is LF or CRLF.

```text
Received byte stream:
  P I N G \r \n E C H O   h e l l o \n Q U I T \r \n

Logical frames:
  [P I N G] [E C H O   h e l l o] [Q U I T]

Delimiters:
  [\r\n]    [\n]                 [\r\n]
```

The decoder searches for LF. If the byte immediately preceding LF is CR, the CRLF pair is treated as the line's delimiter. Depending on configuration, the delimiter is either stripped from the frame or kept.

### 2.1. One Read Can Produce Multiple Frames

```mermaid
flowchart LR
    A["One TCP read<br/>PING\\nECHO hi\\nQUIT\\n"]
    B["LineBasedFrameDecoder"]
    C["Frame 1<br/>PING"]
    D["Frame 2<br/>ECHO hi"]
    E["Frame 3<br/>QUIT"]
    A --> B
    B --> C
    B --> D
    B --> E
```

The decoder can emit inbound multiple times within the same decode cycle. The business handler receives each frame separately in order.

### 2.2. One Frame Can Span Multiple Reads

```mermaid
flowchart TB
    A["TCP read #1: PI"]
    B["TCP read #2: NG\\r"]
    C["TCP read #3: \\n"]
    D["ByteToMessageDecoder cumulation"]
    E["Complete frame: PING"]
    A --> D
    B --> D
    C --> D
    D --> E
```

Until LF is seen, `LineBasedFrameDecoder` emits no frame. Incomplete bytes are kept in cumulation managed by `ByteToMessageDecoder`. When the delimiter arrives, the decoder emits the line data.

### 2.3. There Is No One-to-One Relationship Between write, read, and frame

| Sender Side | Receiver Side May Observe |
| --- | --- |
| One write containing three lines | One read containing three lines |
| One write containing three lines | Multiple reads, each containing a fragment |
| Three writes, one line each | One read containing all three lines |
| One write containing half a line | One read producing zero frames |

Never rely on receive buffer sizes or `channelRead()` counts to determine the number of application messages.

## 3. Configuring LineBasedFrameDecoder

The class belongs to package `io.netty.handler.codec`:

```java
import io.netty.handler.codec.LineBasedFrameDecoder;

LineBasedFrameDecoder decoder =
    new LineBasedFrameDecoder(4096);
```

Common constructors in Netty 4.x:

```java
new LineBasedFrameDecoder(maxLength);
new LineBasedFrameDecoder(maxLength, stripDelimiter, failFast);
```

| Parameter | Meaning |
| --- | --- |
| `maxLength` | Maximum frame length in bytes allowed by the decoder |
| `stripDelimiter` | `true` to strip LF/CRLF from the frame; `false` to retain the delimiter in output |
| `failFast` | `true` to raise `TooLongFrameException` as soon as an overlong line is detected; `false` to raise after skipping the remainder until the delimiter |

The single-argument constructor corresponds to the common default configuration: strip delimiters and non-fail-fast.

**The unit is bytes, not Java characters.** With UTF-8, a single character can take multiple bytes. Line limits must be calculated according to the actual encoding.

### 3.1. Notes on CRLF and How maxLength Is Computed

The decoder searches for the LF position. In common Netty 4.x implementations, length comparison runs from `readerIndex` up to the LF position; with CRLF, the CR byte precedes LF and may be counted in the checked length, whereas LF is not included in that slice. The decoder then computes the delimiter length to extract the frame.

Because this boundary detail easily causes an off-by-one discrepancy between protocols:

- Choose a limit with headroom appropriate for the delimiter.
- Write dedicated tests for exact-threshold lines with both LF and CRLF.
- Consult the docs/source of your exact Netty version if the protocol requires a strict byte-exact boundary.

Do not set `maxLength` to the exact payload byte count based on an untested assumption.

### 3.2. stripDelimiter=true

```java
new LineBasedFrameDecoder(4096, true, true);
```

Input:

```text
PING\r\n
```

Frame received downstream:

```text
PING
```

This is usually the convenient choice when the business handler wants command contents without handling CRLF.

### 3.3. stripDelimiter=false

```java
new LineBasedFrameDecoder(4096, false, true);
```

Input:

```text
PING\r\n
```

Downstream frame retains the delimiter:

```text
PING\r\n
```

The application must parse consistently to avoid accidentally treating `\r` as part of the command text. If `StringDecoder` is used, the output String also contains the delimiter.

## 4. Limiting Line Length and Handling TooLongFrameException

Line-based protocols must cap line lengths. If a server waits for a newline while a client continuously sends hundreds of megabytes without a delimiter, the decoder must not buffer all data indefinitely.

`LineBasedFrameDecoder` takes `maxLength`. When a line exceeds the limit, the decoder switches to a discarding state to drop the rest of the line until it encounters the delimiter. The exception is raised according to the `failFast` policy.

### 4.1. failFast=true

```java
new LineBasedFrameDecoder(1024, true, true);
```

As soon as the decoder sees the line has exceeded the limit, it raises `TooLongFrameException` early. The decoder still must discard the rest of the overlong line up to LF so it can resynchronize if the channel remains open.

### 4.2. failFast=false

```java
new LineBasedFrameDecoder(1024, true, false);
```

The decoder still discards the overlong line's data, but only raises the exception once the terminating delimiter of that line is found. If the client never sends LF, the application may not receive the exception immediately, even though the decoder is discarding data.

### 4.3. The Decoder Does Not Close the Channel Automatically

`TooLongFrameException` travels through the pipeline's `exceptionCaught` path. The application decides whether to:

- Close the channel immediately.
- Send a limit-error response then close.
- Record a metric and continue if the protocol allows resynchronization after an invalid line.

For control protocols or command servers, closing the connection after an overlong line is usually the easiest policy to reason about. If continuing, ensure the decoder has finished discarding the entire bad line before accepting the next command.

```java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    if (cause instanceof TooLongFrameException) {
        ctx.writeAndFlush("ERR line too long\r\n")
           .addListener(ChannelFutureListener.CLOSE);
        return;
    }

    ctx.fireExceptionCaught(cause);
}
```

If this handler is the final error sink, it can log and call `ctx.close()`. If forwarding the exception, ensure a downstream handler takes final responsibility; never let exceptions get swallowed silently.

## 5. Missing Delimiter at Connection End

A line is considered complete only when the delimiter appears. For instance, if the peer sends:

```text
PING
```

and closes TCP without sending LF, per line-framing semantics those bytes are not a properly terminated frame. `LineBasedFrameDecoder` should not be assumed to automatically append a newline at end-of-stream.

The application must decide whether the protocol accepts **EOF as terminating the last line**. If required, use a custom decoder or handle EOF deliberately; do not rely on TCP connection closure to treat arbitrary leftover bytes as a valid command.

Cases to test:

- Client sends an empty line with LF.
- Client sends data without LF and closes the channel.
- Client sends a long line without LF and closes the channel.
- Client sends CR without LF yet, then continues or closes.
- Client sends LF immediately after CR to form CRLF.

For protocols requiring data integrity, only process messages terminated by the specified delimiter.

## 6. Pipeline Order: Framing Before StringDecoder

A pipeline for a UTF-8 line protocol usually looks like:

```java
ch.pipeline().addLast(
    new LineBasedFrameDecoder(4096, true, true),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new CommandHandler()
);
```

Inbound flows from HEAD to TAIL:

1. `LineBasedFrameDecoder` receives `ByteBuf` from TCP and splits lines.
2. `StringDecoder` converts each frame `ByteBuf` into a `String`.
3. `CommandHandler` processes commands.

**Placing `StringDecoder` before `LineBasedFrameDecoder` is wrong** because the line decoder needs a `ByteBuf` to locate delimiters. Once converted into a String, the framing decoder no longer receives the expected input type.

### 6.1. Why Does StringEncoder Sit Before the Business Handler?

Outbound from `ctx.writeAndFlush(...)` starts at the current context and moves backward toward HEAD. Therefore, the encoder must sit ahead of the business handler to convert `String` into bytes before the transport writes.

Diagram:

```mermaid
flowchart LR
    H["HEAD / TCP"]
    F["LineBasedFrameDecoder<br/>inbound"]
    D["StringDecoder<br/>inbound"]
    E["StringEncoder<br/>outbound"]
    B["CommandHandler"]
    T["TAIL"]
    H --> F --> D --> E --> B --> T
    T -. "outbound" .-> B
    B -.-> E
    E -.-> H
```

`LineBasedFrameDecoder` and `StringDecoder` handle inbound. `StringEncoder` handles outbound. When the business handler calls `ctx.writeAndFlush(String)`, outbound moves from that handler toward HEAD and hits `StringEncoder`.

If `channel.writeAndFlush(...)` is used, the outbound starting point differs, normally starting from tail. Even so, understand pipeline direction instead of relying on a write call style to mask misconfiguration.

### 6.2. StringEncoder Does Not Add Newlines Automatically

This is a very common mistake:

```java
ctx.writeAndFlush("PONG");
```

`StringEncoder` only encodes a string into bytes per the charset. It does not append LF or CRLF. If the protocol requires CRLF, send:

```java
ctx.writeAndFlush("PONG\r\n");
```

Or build a dedicated encoder responsible for appending the delimiter. Pick only one place responsible for the delimiter to avoid sending double newlines.

## 7. Complete Line-Based TCP Server Example

The example below implements a small command server:

- `PING` → `PONG`
- `ECHO <text>` → echoes the text back
- `QUIT` → replies `BYE`, then closes the channel
- Empty line → replies with a simple error
- Overlong line → sends error and closes the connection

The protocol uses UTF-8, with each command ending in LF or CRLF. The decoder strips the delimiter before the business handler receives the string.

### 7.1. CommandHandler

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.TooLongFrameException;

public final class CommandHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        if (line.isEmpty()) {
            ctx.writeAndFlush("ERR empty command\r\n");
            return;
        }

        if ("PING".equals(line)) {
            ctx.writeAndFlush("PONG\r\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (line.startsWith("ECHO ")) {
            String value = line.substring(5);

            // Production needs newline-injection protection
            // and response size limits.
            ctx.writeAndFlush("ECHO " + value + "\r\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if ("QUIT".equals(line)) {
            ctx.writeAndFlush("BYE\r\n")
               .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        ctx.writeAndFlush("ERR unknown command\r\n")
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        if (cause instanceof TooLongFrameException) {
            ctx.writeAndFlush("ERR line too long\r\n")
               .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        // This is the final error-handling handler in the example.
        System.err.println("Connection error: " + cause);
        ctx.close();
    }
}
```

`SimpleChannelInboundHandler<String>` fits because `String` is not `ReferenceCounted`; no release is needed for strings. If a handler receives `ByteBuf` directly and consumes it, it must follow the reference-counting contract.

### 7.2. Per-Channel Pipeline Initialization

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LineServerInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int MAX_LINE_BYTES = 4096;

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            "lineFrameDecoder",
            new LineBasedFrameDecoder(
                MAX_LINE_BYTES,
                true,  // stripDelimiter
                true   // failFast
            )
        );

        ch.pipeline().addLast(
            "stringDecoder",
            new StringDecoder(StandardCharsets.UTF_8)
        );

        ch.pipeline().addLast(
            "stringEncoder",
            new StringEncoder(StandardCharsets.UTF_8)
        );

        ch.pipeline().addLast(
            "commandHandler",
            new CommandHandler()
        );
    }
}
```

Create a new `LineBasedFrameDecoder` for every child channel. This decoder holds per-connection cumulation/discarding state, so never share one instance across pipelines.

### 7.3. ServerBootstrap

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class LineProtocolServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new LineServerInitializer());

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Line server listening on port 9000");

            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

`sync()` in the example runs on the `main` thread to wait for bind and server shutdown. Do not copy this blocking wait into `channelRead()` or EventLoop callbacks; handlers should handle Futures via listeners if needed.

### 7.4. Testing With a Command-Line Client

Example input sent:

```text
PING\r\n
ECHO hello netty\n
QUIT\r\n
```

Expected responses:

```text
PONG\r\n
ECHO hello netty\r\n
BYE\r\n
```

Sending multiple lines at once still yields three logical messages. If the client sends `PING` without a delimiter, the server does not process that command yet.

## 8. UTF-8: maxLength Measures Bytes, Not Characters

A Java String can have a different character count than its UTF-8 byte count. For example, `é` takes two UTF-8 bytes, and some characters take three or four bytes.

```java
String text = "ééé";

int javaChars = text.length();
int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length;

System.out.println(javaChars); // 3
System.out.println(utf8Bytes); // 6
```

If `maxLength` is 5, a line containing three `é` characters will exceed the limit even though `String.length()` is only 3.

**Enforce limits at the byte layer before decoding Strings.** That is a major benefit of placing `LineBasedFrameDecoder` before `StringDecoder`.

### 8.1. UTF-8 Characters Split Across TCP Reads

A multi-byte character can be split between two socket reads. When the line decoder waits for LF and then emits the entire frame, `StringDecoder` receives all bytes of the line to decode. Never convert individual TCP chunks into Strings before framing because a chunk may end mid-way through a UTF-8 byte sequence.

### 8.2. Invalid UTF-8

`StringDecoder` is a utility that converts bytes to Strings using a charset; do not assume it enforces every strict validation policy a protocol requires. If your protocol must reject malformed UTF-8 strings, use a decoder configured with `CharsetDecoder` and `CodingErrorAction.REPORT` or a dedicated validation step.

Never silently substitute invalid bytes with replacement characters and then use that string as a username, command, or identifier when byte accuracy is a security requirement.

## 9. Line Protocols and Newline Injection

Because LF terminates a message, a payload containing a newline can inject unintended commands.

For example, if the application accepts user input:

```text
ECHO hello
QUIT
```

If concatenated directly into a line-based response without escaping, a string containing a newline can cause the peer to interpret it as multiple responses or commands.

Design options:

- Forbid LF/CR in simple data fields.
- Escape newlines according to an explicit protocol rule.
- Use Base64 or a safe encoding for binary payloads.
- Switch to length-prefix framing if arbitrary payloads can contain any byte.
- Separate headers and payloads with explicitly specified lengths.

**Do not arbitrarily strip all CR/LF** if the protocol needs to preserve content. Sender and receiver must agree on escaping/unescaping rules.

### 9.1. Empty Lines

Given input:

```text
\n
```

the decoder can emit a zero-length frame. The application must specify whether an empty line is:

- An invalid command.
- A keepalive/no-op.
- Meaningful empty data.
- An extra delimiter sent by a buggy client.

Do not leave behavior dependent on the handler accidentally ignoring empty strings.

## 10. Line Protocols Can Receive Pipelined Requests

A client may send:

```text
PING\nPING\nPING\n
```

The server receives three frames and invokes the business handler three times. This is simple pipelining. When processed synchronously, responses normally go out in callback order. However, if each command is offloaded to a worker pool and completes asynchronously, responses can return out of order.

Example:

```text
Request #1: slow lookup
Request #2: fast lookup

Response #2 may complete before response #1.
```

If the protocol requires ordering, you must:

- Process sequentially per channel.
- Attach request IDs and permit out-of-order responses by contract.
- Maintain sequence numbers and reorder responses before writing.
- Limit pending requests per channel.

`LineBasedFrameDecoder` only guarantees frame splitting in byte-stream order. It **does not guarantee** asynchronous business work finishes in the original order.

## 11. When to Use DelimiterBasedFrameDecoder Instead of LineBasedFrameDecoder?

`LineBasedFrameDecoder` fits when the delimiter is LF or CRLF. If the protocol uses another delimiter, multiple delimiters, or needs custom delimiter configuration, consider `DelimiterBasedFrameDecoder`.

Example protocol ending with `;`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;

ByteBuf delimiter = Unpooled.wrappedBuffer(
    new byte[] {';'});

ch.pipeline().addLast(
    new DelimiterBasedFrameDecoder(
        4096,
        true,
        delimiter
    )
);
```

Manage the delimiter buffer properly per the API/version in use and avoid sharing buffers with improper mutable ownership. Use Netty-provided delimiter constants if suitable.

Do not force `LineBasedFrameDecoder` onto an arbitrary delimiter protocol by rewriting byte contents or treating standalone CR as a newline. Pick a decoder matching the wire format.

### Quick Comparison

| Decoder | When to Use |
| --- | --- |
| `LineBasedFrameDecoder` | Lines ending in LF or CRLF |
| `DelimiterBasedFrameDecoder` | Custom delimiter or multiple delimiters |
| `LengthFieldBasedFrameDecoder` | Frames with a length-prefix field |
| `FixedLengthFrameDecoder` | All frames have the same length |
| Custom `ByteToMessageDecoder` | Custom protocol not covered by built-in decoders |

## 12. LineBasedFrameDecoder Is a Stateful ByteToMessageDecoder

`LineBasedFrameDecoder` extends `ByteToMessageDecoder`. This kind of decoder may hold cumulation across multiple inbound reads while waiting for a complete frame.

Therefore:

- Do not mark decoder instances as `@Sharable`.
- Create a new instance per channel pipeline.
- Never share one decoder across multiple connections.
- Never manually release cumulation managed by the framework.
- Once a frame is emitted, downstream takes output ownership per the decoder contract.

An incorrect setup:

```java
private static final LineBasedFrameDecoder SHARED =
    new LineBasedFrameDecoder(4096);

// Reusing the same instance across child channels: WRONG.
```

Decoder state may hold partial bytes from one connection. Sharing it can cause registration conflicts or break data isolation between channels.

The right configuration instantiates it inside `ChannelInitializer.initChannel(...)`, as shown earlier.

## 13. ByteBuf Ownership When Frames Flow Through StringDecoder

When `LineBasedFrameDecoder` emits a `ByteBuf` frame, `StringDecoder` converts it into a `String`.

Typical ownership flow:

```text
TCP inbound bytes
  → LineBasedFrameDecoder
      holds cumulation until delimiter completes
      emits complete frame ByteBuf
  → StringDecoder
      receives ByteBuf
      creates String
      auto-releases accepted input ByteBuf
  → BusinessHandler
      receives String, no release needed
```

Do not call `frame.release()` manually in the business handler after `StringDecoder`; the business handler no longer receives a ByteBuf. Also do not manually release input in a custom `StringDecoder` subclassing `MessageToMessageDecoder` where the base class already auto-releases inputs.

If you omit `StringDecoder` and let the business handler receive `ByteBuf` directly, the handler must manage reference counting accordingly:

- `ChannelInboundHandlerAdapter`: transfer ownership when forwarding; release when consuming.
- Default `SimpleChannelInboundHandler<ByteBuf>`: auto-releases accepted input; retain/copy appropriately if forwarding or keeping beyond the callback.

### 13.1. Do Not Keep ByteBuf After Callback Without Retaining or Copying

If a handler receives a `ByteBuf` frame and pushes it onto a worker queue, ownership must be explicit. With `SimpleChannelInboundHandler`, ending the callback may auto-release the frame. Passing an immutable `String`/object to workers is usually easier to manage; if you must keep bytes, use a retained view or copy and release in the worker across all branches.

## 14. Backpressure and Protecting the Server Against Infinite-Line Clients

`maxLength` is an important safeguard, yet not a complete overload-protection policy.

One client can send short lines at a very high rate. Another can send a long line that never terminates. Another can read responses very slowly, growing the outbound queue.

Measures:

1. **Max line length:** limit bytes per frame.
2. **Read/idle timeout:** detect peers holding connections without completing messages.
3. **Rate limit:** cap lines/second per channel or principal.
4. **Pending request quota:** limit concurrently processing requests.
5. **Outbound watermark:** observe `channel.isWritable()` and `channelWritabilityChanged`.
6. **Bounded worker queue:** never enqueue unbounded work from handlers.
7. **Connection limit:** cap total connections and resources held per client.

Example reaction when a channel becomes unwritable:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeProducer(ctx.channel());
    } else {
        pauseProducer(ctx.channel());
    }

    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducer` and `pauseProducer` are application-defined functions. `isWritable()` is a status signal, not a replacement for pending-byte quotas.

**Never block the EventLoop by waiting in a loop for the channel to become writable.** Pause the producer and resume when the event fires.

### 14.1. AUTO_READ and Controlled Reading

With slow downstreams, an application may consider `ChannelConfig.setAutoRead(false)` and explicitly invoke `read()` when ready. This flow-control design must be thoroughly tested, because forgetting to request the next read can stall the connection. Never disable `AUTO_READ` merely to hide an unbounded queue.

## 15. TLS: Decrypt Before Line Framing

When a line protocol runs over TLS, the inbound pipeline must let `SslHandler` decrypt ciphertext before `LineBasedFrameDecoder` scans for LF.

```java
ch.pipeline().addLast(
    sslContext.newHandler(ch.alloc()),
    new LineBasedFrameDecoder(4096, true, true),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new CommandHandler()
);
```

Inbound:

```text
TCP ciphertext
  → SslHandler decrypts
  → plaintext byte stream
  → LineBasedFrameDecoder
  → StringDecoder
  → business
```

Outbound runs backward:

```text
business String + CRLF
  → StringEncoder
  → SslHandler encrypts TLS records
  → TCP
```

TLS record boundaries are not line boundaries. One line may span multiple TLS records; multiple lines may sit in a single plaintext segment. Framing is still required after TLS.

Never call `handshakeFuture().sync()` on the EventLoop. Use listeners to process application commands only after the handshake succeeds; verify certificates and hostnames per client policy.

## 16. Does UDP Need LineBasedFrameDecoder?

UDP already preserves datagram boundaries at the transport layer: each `DatagramPacket` is one datagram. Normally `LineBasedFrameDecoder` is not needed to reassemble a TCP-style stream.

Still, a UDP protocol may define a datagram's content as a line of text. In that case, the application can decode each datagram by its own rules, remembering that:

- One datagram does not split across multiple `channelRead` calls like a TCP stream.
- UDP can drop, duplicate, or reorder datagrams.
- Datagram payloads have practical network/path MTU limits.
- If a datagram holds multiple lines, explicitly define whether multiple messages per packet are permitted.
- `DatagramPacket`/content still have ownership and reference counting to manage.

Never use a TCP line decoder as a reliability or ordering mechanism for UDP.

## 17. Testing With EmbeddedChannel

`EmbeddedChannel` lets you verify framing without real sockets. The most important tests cover fragmentation, coalescing, CRLF/LF, delimiter stripping, empty lines, and overlong lines.

### 17.1. One Line Split Across Multiple writeInbound Calls

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LineFragmentationTest {
    @Test
    void emitsOnlyAfterLfArrives() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(32, true, true),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            assertFalse(ch.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8)));
            assertNull(ch.readInbound());

            assertFalse(ch.writeInbound(
                Unpooled.copiedBuffer("NG\r", StandardCharsets.UTF_8)));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(
                Unpooled.copiedBuffer("\n", StandardCharsets.UTF_8)));

            assertEquals("PING", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

The first two chunks lack LF, so no frame is emitted. When the LF byte arrives, the decoder emits one `PING` frame with CRLF stripped as configured.

### 17.2. Multiple Lines in One Inbound Call

```java
@Test
void splitsCoalescedLinesAndPreservesOrder() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new LineBasedFrameDecoder(64, true, true),
        new StringDecoder(StandardCharsets.UTF_8)
    );

    try {
        assertTrue(ch.writeInbound(
            Unpooled.copiedBuffer(
                "A\nB\r\n\n",
                StandardCharsets.UTF_8
            )
        ));

        assertEquals("A", ch.readInbound());
        assertEquals("B", ch.readInbound());
        assertEquals("", ch.readInbound());
        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

This test verifies three frames: `A`, `B`, and an empty line. Line `B` uses CRLF, whereas `A` uses LF.

### 17.3. Keeping Delimiters With stripDelimiter=false

```java
@Test
void keepsDelimiterWhenConfigured() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new LineBasedFrameDecoder(64, false, true),
        new StringDecoder(StandardCharsets.UTF_8)
    );

    try {
        assertTrue(ch.writeInbound(
            Unpooled.copiedBuffer("A\nB\r\n", StandardCharsets.UTF_8)));

        assertEquals("A\n", ch.readInbound());
        assertEquals("B\r\n", ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

This is an additional test method in the same test class; include the imports from the previous example.

### 17.4. Testing failFast With an Exception Handler

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class LineLengthTest {
    @Test
    void failFastReportsTooLongBeforeDelimiter() {
        AtomicReference<Throwable> failure = new AtomicReference<>();

        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(4, true, true),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    failure.set(cause);
                }
            }
        );

        try {
            ch.writeInbound(
                Unpooled.copiedBuffer("12345", StandardCharsets.UTF_8));

            assertTrue(failure.get() instanceof TooLongFrameException);
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

The trailing handler in the test catches the exception so `EmbeddedChannel` does not rethrow an unhandled exception to the caller. The test focuses on verifying the decoder emits `TooLongFrameException` upon exceeding the threshold with `failFast=true`.

### 17.5. failFast=false Waits for Delimiter Before Reporting

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class NonFailFastLineLengthTest {
    @Test
    void reportsAfterDiscardedLineEnds() {
        AtomicReference<Throwable> failure = new AtomicReference<>();

        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(4, true, false),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    failure.set(cause);
                }
            }
        );

        try {
            ch.writeInbound(
                Unpooled.copiedBuffer("12345", StandardCharsets.UTF_8));
            assertNull(failure.get());

            ch.writeInbound(
                Unpooled.copiedBuffer("\n", StandardCharsets.UTF_8));
            assertTrue(failure.get() instanceof TooLongFrameException);
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

`failFast=false` does not mean the decoder accepts overlong lines; it delays reporting the error until the discarded line terminates.

### 17.6. Testing Server Responses Through the Encoder

You can combine framing, string decoder/encoder, and handler in one `EmbeddedChannel`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CommandHandlerIntegrationTest {
    @Test
    void commandHandlerWritesTerminatedResponse() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(64, true, true),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new CommandHandler()
        );

        try {
            // Handler consumes inbound String, so writeInbound returns false.
            ch.writeInbound(
                Unpooled.copiedBuffer("PING\r\n", StandardCharsets.UTF_8));

            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("PONG\r\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test verifies both inbound framing and outbound encoding. `CommandHandler` must be the class from the server example above. When pulling a `ByteBuf` from the outbound queue, the test is the consumer and must release it.

### 17.7. Essential Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| One line split across multiple TCP chunks | Emitted only after LF |
| Multiple lines in one chunk | Emits each frame in order |
| LF | Frame split properly |
| CRLF | CRLF recognized as delimiter |
| `stripDelimiter=true` | Output omits delimiter |
| `stripDelimiter=false` | Output retains delimiter |
| Empty line | Emits empty frame per protocol |
| Exact threshold line | Accepted per tested semantics |
| Line exceeding maxLength | `TooLongFrameException` |
| `failFast=true` | Reports error as soon as threshold is exceeded |
| `failFast=false` | Reports error after discarding to delimiter |
| Overlong line followed by valid line | Decoder resynchronizes if policy continues |
| EOF before LF | Partial line not treated as complete frame |
| Multi-byte UTF-8 split across reads | Decoded properly once frame is complete |
| Payload containing newline | Escaped/rejected per protocol |
| Outbound response | Contains exactly one delimiter |
| Slow-reading client | Quotas and backpressure hold |

`EmbeddedChannel` verifies codec/pipeline logic. It does not faithfully simulate kernel TCP packet splitting, TLS handshakes over the network, or real client latencies; those require integration/load tests.

## 18. Common Mistakes

**Mistake 1 — Treating every channelRead as one line.** TCP does not preserve message boundaries. Place `LineBasedFrameDecoder` before business handlers.

**Mistake 2 — Decoding Strings before framing.** A UTF-8 character or delimiter can be split across reads. Split frames at the byte level first.

**Mistake 3 — Omitting maxLength.** A client can send an endless line. Always pick a limit per protocol and test discard behavior.

**Mistake 4 — Thinking failFast=false means no limit.** The decoder still discards the overlong line and reports an error at the delimiter; it only delays notification.

**Mistake 5 — Assuming the decoder closes the channel automatically.** `TooLongFrameException` flows through the exception pipeline; the application decides whether to close or recover.

**Mistake 6 — Forgetting StringEncoder does not add newlines.** Append `\n` or `\r\n` explicitly once.

**Mistake 7 — Using String.length() to cap UTF-8.** `maxLength` counts bytes; measure `getBytes(UTF_8).length` on the sender side.

**Mistake 8 — Sharing one LineBasedFrameDecoder instance across channels.** The decoder holds cumulation/discarding state; create a separate instance inside `ChannelInitializer`.

**Mistake 9 — Holding partial lines indefinitely.** Use maxLength, idle/read timeouts, and connection limits.

**Mistake 10 — Not defining EOF behavior.** If a peer closes before LF, explicitly decide whether a partial line is valid or discarded.

**Mistake 11 — Allowing unescaped newlines in payloads.** Can cause command/response injection.

**Mistake 12 — Offloading commands and returning responses out of order.** Design request IDs, per-channel serialization, or a reordering policy.

**Mistake 13 — Blocking the EventLoop waiting for a full line.** The decoder already cumulates and invokes again when data arrives; never use loops, sleep, or blocking waits.

**Mistake 14 — Releasing ByteBuf in the business handler after StringDecoder.** Business receives Strings; input frame ownership was already handled by the codec.

**Mistake 15 — Using a line protocol for arbitrary binary payloads.** Choose length-prefixing or another suitable framing if any byte value can appear in the payload.

## 19. Designing Line Protocols for Production

A solid line protocol should clearly specify:

| Component | Decision Needed |
| --- | --- |
| Charset | UTF-8 or another charset? Are invalid bytes rejected or replaced? |
| Delimiter | LF or CRLF? Are both accepted? |
| Max length | Maximum byte count, and how the delimiter is counted? |
| Empty line | Valid, no-op, or protocol error? |
| EOF | How is a partial line before close handled? |
| Escaping | How are CR/LF inside payloads represented? |
| Pipelining | May clients send multiple commands without waiting for responses? |
| Ordering | Must responses follow request order or use request IDs? |
| Error policy | On overlong line/bad UTF-8/bad command, close or return an error? |
| Timeout | How long without completing a line before closing? |
| Security | What are the TLS, authentication, authorization, and rate limit rules? |
| Backpressure | How are pending requests, queues, and outbound bytes bounded? |

### 19.1. When a Line Protocol Is No Longer Suitable

Line protocols are human-readable and convenient to debug, yet unsuitable for all data types:

- Payloads containing arbitrary newlines requiring complex escaping.
- Binary data that may include any byte value.
- Large messages or multi-part streams.
- Need for explicit length metadata for upfront allocation/bounds checks.
- Need for schema-driven protocols or stream multiplexing.

In such cases, length-prefix framing, TLV, or specialized codecs may be a better fit.

### 19.2. Decouple Parsers From Business Logic

Business handlers should receive a complete frame/command and handle semantics. They should not scan for newlines, merge bytes, or manipulate cumulation reader indices. Cleanly separate:

- **Transport:** TCP/UDP and channel lifecycle.
- **Framing:** identifying message boundaries.
- **Decoding:** turning bytes into objects.
- **Validation:** checking format, size, charset, and commands.
- **Business:** handling business logic.
- **Outbound encoding/framing:** producing wire messages matching the protocol.

This separation makes each layer easier to test, allows changing transports, and supports accurate error handling.

## 20. Self-Check Questions and Exercises

1. Why does a TCP `write("PING\n")` not guarantee the server gets a single `channelRead()` holding the entire line?
2. Which delimiters does `LineBasedFrameDecoder` recognize? How is CRLF handled?
3. How do `stripDelimiter=true` and `false` differ in the output frame?
4. Is `maxLength` measured in bytes or characters? Why does UTF-8 matter?
5. How do `failFast=true` and `failFast=false` differ in when `TooLongFrameException` is raised?
6. When a line is too long, why must the decoder discard up to the delimiter before continuing with the next line?
7. Does the decoder automatically close the channel when a line is overlong? How should handlers deal with the exception?
8. If a client closes the connection without sending LF, should remaining bytes automatically be treated as a complete line?
9. Why must `StringDecoder` follow `LineBasedFrameDecoder`?
10. Why does `StringEncoder` not automatically append a newline?
11. If payloads can contain `\n`, what protocol injection risks arise?
12. Why should one `LineBasedFrameDecoder` instance not be shared across multiple channels?
13. Does `LineBasedFrameDecoder` replace timeouts and rate limits?
14. When a business handler offloads commands to a worker pool, how do you preserve response ordering?
15. When should you use `DelimiterBasedFrameDecoder` or `LengthFieldBasedFrameDecoder` instead of a line decoder?
16. Are TLS record boundaries line boundaries? Where should `SslHandler` sit in the pipeline?
17. Why do UDP datagrams normally not need TCP-style line cumulation?
18. How far can `EmbeddedChannel` verify fragmentation/coalescing and line limits? What parts require socket integration tests?

**Hands-on exercise:** create an `EmbeddedChannel` containing `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, and a command handler. Test `PING\r\n` split across three chunks; test three LF/CRLF lines arriving in one buffer; try `stripDelimiter=false`; write two tests for `failFast=true/false` on overlong lines. Then run a real TCP server, send multiple consecutive commands, test lines missing LF, overlong lines, multi-byte UTF-8, slow-reading clients, and mid-line channel closures. Observe how the decoder discards, how the exception handler closes the connection, that responses include the delimiter once, and that the EventLoop is never blocked.

## 21. Takeaways

**`LineBasedFrameDecoder` turns a TCP byte stream into frames terminated by LF or CRLF.** It handles single lines split across multiple reads as well as multiple lines coalesced into one read; business handlers therefore receive complete frames one by one. Place the framing decoder before `StringDecoder`, place `StringEncoder` on the outbound path before the business handler, and explicitly append delimiters to responses. Always cap `maxLength`, understand the `failFast` policy, handle `TooLongFrameException`, and define EOF, UTF-8, and newline-injection behavior. Because the decoder retains cumulation/discard state, instantiate a separate one per channel and never block the EventLoop waiting for a newline. Use `EmbeddedChannel` to test fragmentation, coalescing, CRLF, overlong lines, and ownership, then verify further with TCP/TLS integration tests and backpressure under load.
