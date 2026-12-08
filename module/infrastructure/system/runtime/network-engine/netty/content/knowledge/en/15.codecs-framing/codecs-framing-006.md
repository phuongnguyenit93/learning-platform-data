# DelimiterBasedFrameDecoder and Delimiter Bounds

> **Chapter:** Codecs and Framing  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, TLS, testing with EmbeddedChannel, and avoiding blocking the EventLoop.

TCP provides only **an ordered byte stream**. A single socket read does not correspond to a single message: one command may be split across multiple `channelRead` calls, or multiple commands may arrive together in one read. If a business handler treats each received buffer as a complete message, the protocol will fail under load or when the network fragments data.

`DelimiterBasedFrameDecoder` handles protocols that use a **delimiter** to mark the end of a frame, such as a newline character `\n`, a `\r\n` pair, or a NUL byte `0x00`. The decoder cumulates TCP data, scans for the delimiter, emits individual frames, and enforces a maximum size. This lesson focuses on configuring `maxFrameLength`, `stripDelimiter`, and `failFast` properly, handling multiple delimiters, recovering after oversized frames, and understanding the security limitations of delimiter-based protocols.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why TCP needs framing and how delimiter framing differs from packet boundaries.
2. Configure `DelimiterBasedFrameDecoder` with one or more delimiters.
3. Understand `maxFrameLength`, `stripDelimiter`, `failFast`, and `TooLongFrameException`.
4. Explain how the decoder handles delimiters split across multiple reads, multiple frames in one buffer, and frames missing a delimiter.
5. Understand the delimiter selection rule when multiple delimiters match.
6. Place the decoder, `StringDecoder`, encoder, and business handler in the proper order in `ChannelPipeline`.
7. Manage the lifecycle of delimiter `ByteBuf`s, cumulation, and output frames under reference counting.
8. Identify parser differentials, delimiter injection, oversized frames, and unbounded connection-retention risks.
9. Test fragmentation, coalescing, frame limits, and discard behavior with `EmbeddedChannel`.

## 2. Why Does TCP Need Framing?

Suppose an application sends two commands:

~~~text
PING\n
HELLO\n
~~~

TCP may deliver them in several ways:

~~~text
Case A — single read:
  "PING\nHELLO\n"

Case B — fragmented:
  read #1: "PI"
  read #2: "NG\nHE"
  read #3: "LLO\n"

Case C — delimiter itself is split:
  read #1: "PING\r"
  read #2: "\nHELLO\r"
  read #3: "\n"
~~~

There is no way to infer the number of commands from the number of `channelRead` calls. The decoder must retain incomplete bytes, wait for the delimiter, and only then emit a complete message.

~~~mermaid
flowchart LR
    TCP["TCP byte stream"] --> C["ByteToMessageDecoder<br/>cumulation"]
    C --> D["Find delimiter"]
    D -->|Incomplete frame| C
    D -->|Complete frame| F["Frame ByteBuf"]
    F --> S["StringDecoder / codec"]
    S --> B["Business handler"]
~~~

`DelimiterBasedFrameDecoder` extends `ByteToMessageDecoder`. The parent class cumulates `ByteBuf`s received from the transport; the child decoder decides when a frame is complete. A frame can be a retained view of cumulation, so downstream handlers must follow the reference-counting contract.

### A Delimiter Is a Frame Terminator, Not a Packet Separator

| Concept | Example | Meaning |
| --- | --- | --- |
| TCP read | A buffer holding 20 bytes | Result of a single read; does not represent a message. |
| TCP segment | A segment on the wire | Transport detail; applications must not rely on its boundary. |
| Frame | `PING` | Application protocol message unit. |
| Delimiter | `\n` or `\r\n` | Byte sequence marking end of frame. |

If the delimiter can also appear inside payloads, the protocol needs **escaping**, quoting, or another framing scheme like a length prefix. Otherwise, the decoder may split messages earlier than intended semantically.

## 3. What Does DelimiterBasedFrameDecoder Do?

Common constructor:

~~~java
new DelimiterBasedFrameDecoder(
    maxFrameLength,
    stripDelimiter,
    failFast,
    delimiter
);
~~~

| Parameter | Meaning | Decision Required |
| --- | --- | --- |
| `maxFrameLength` | Maximum length of the decoded frame portion. | Pick limit per protocol and memory budget. |
| `stripDelimiter` | Whether to strip the delimiter from the output frame. | `true` is usually convenient for text/business payloads. |
| `failFast` | When exceeding the limit, whether to fail immediately or wait until discarding to the delimiter. | Choose based on error policy and protocol continuation capability. |
| `delimiter(s)` | One or more `ByteBuf`s representing delimiters. | Must match wire bytes exactly and have a stable lifetime. |

Shorthand overloads:

~~~java
// stripDelimiter=true, failFast=true:
new DelimiterBasedFrameDecoder(MAX_FRAME, delimiter);

// Choose whether to keep delimiter:
new DelimiterBasedFrameDecoder(MAX_FRAME, false, delimiter);

// Choose strip and failFast:
new DelimiterBasedFrameDecoder(MAX_FRAME, true, false, delimiter);

// Multiple delimiters:
new DelimiterBasedFrameDecoder(MAX_FRAME, true, true, delimiterA, delimiterB);
~~~

`maxFrameLength` must be positive; delimiters must be non-empty. Passing an empty delimiter causes the constructor to throw `IllegalArgumentException`. Simpler constructors default to `stripDelimiter=true` and `failFast=true`.

### How Is Frame Length Calculated?

`maxFrameLength` bounds **the payload portion before the delimiter**. If `stripDelimiter=false`, the output frame can be longer than `maxFrameLength` because it includes the delimiter; the delimiter itself does not count toward the frame content limit.

Example with `maxFrameLength=4`, delimiter `\n`:

| Received Data | Payload Length | Result |
| --- | ---: | --- |
| `AB\n` | 2 | Valid |
| `ABCD\n` | 4 | Valid |
| `ABCDE\n` | 5 | Exceeds limit |
| `\n` | 0 | Empty frame, valid if protocol permits |

If `stripDelimiter=true`, `ABCD\n` emits a frame containing `ABCD`. If `stripDelimiter=false`, the output contains `ABCD\n`, while the payload is still only 4 bytes.

**Do not confuse this limit with total TCP buffer size:** a single read may hold many valid frames whose combined byte length exceeds `maxFrameLength`. The decoder evaluates each frame up to its delimiter, not the entire read buffer as one frame.

## 4. Choosing Delimiters: LF, CRLF, NUL, and Custom Sequences

A delimiter is a **byte sequence**, not a post-decode Java character. Common choices:

| Delimiter | Bytes | Use Case |
| --- | --- | --- |
| LF | `0x0A` | Text protocols specifying line-feed line endings. |
| CRLF | `0x0D 0x0A` | Protocols requiring carriage-return + line-feed. |
| NUL | `0x00` | Some legacy binary/text protocols reserving NUL as message terminator. |
| Custom token | e.g., `0x1E 0x1F` | Custom protocol specifying an ending byte sequence. |

Netty provides `Delimiters.lineDelimiter()`, returning two common delimiters: `\r\n` and `\n`. `Delimiters.nulDelimiter()` returns the NUL delimiter. These helpers are convenient for matching protocols, yet **do not automatically mean your application protocol permits every line ending style**.

### UTF-8 and ASCII Delimiters

If the payload is UTF-8, the LF delimiter `0x0A` can still be scanned at the byte level before decoding: UTF-8 continuation bytes fall in `0x80..0xBF`, so they never collide with the LF byte. After frames are split, `StringDecoder(StandardCharsets.UTF_8)` decodes the payload.

For multi-byte custom delimiters, encode the delimiter using the **exact protocol charset/encoding** and pass those bytes to the decoder. Never convert each raw socket read into a String and search for the delimiter on Strings; multi-byte characters can be split across reads.

### When Should You Avoid Delimiter Framing?

- Payloads naturally contain the delimiter and the protocol has no escaping.
- Binary payloads can contain arbitrary bytes, including NUL/LF.
- Frames are large or need streaming without buffering the entire frame up to a delimiter.
- The protocol already has an explicit length field; `LengthFieldBasedFrameDecoder` fits better.
- The protocol strictly requires CRLF, yet the decoder is configured to also accept bare LF.

## 5. stripDelimiter: Keep or Remove the Terminator?

`stripDelimiter=true` (default) returns the frame without the delimiter:

~~~java
ByteBuf delimiter = Unpooled.unreleasableBuffer(
    Unpooled.wrappedBuffer(new byte[] { '\n' }));

DelimiterBasedFrameDecoder decoder =
    new DelimiterBasedFrameDecoder(1024, true, true, delimiter);
~~~

With input `HELLO\n`, downstream receives `HELLO`. This suits cases where the delimiter serves only for framing.

`stripDelimiter=false` keeps the delimiter in the output frame:

~~~java
DelimiterBasedFrameDecoder decoder =
    new DelimiterBasedFrameDecoder(1024, false, true, delimiter);
~~~

With input `HELLO\n`, downstream receives `HELLO\n`. This can be useful when a downstream parser needs to inspect the line ending or preserve the raw wire payload. However, keeping the delimiter does not replace validation: the protocol must still enforce which delimiters are accepted.

| Setting | Output for `HELLO\r\n` | When to Use |
| --- | --- | --- |
| `stripDelimiter=true` | `HELLO` | Business logic only needs content. |
| `stripDelimiter=false` | `HELLO\r\n` | Downstream parser needs to verify/preserve line endings. |

**Note:** retaining the delimiter makes the output frame longer than the payload by the delimiter's byte length. `maxFrameLength` still limits the portion before the delimiter.

## 6. failFast: Fail Immediately or After Discarding?

When a frame exceeds `maxFrameLength`, the decoder must **discard the rest of that frame up to its delimiter** so it can find the start of the next frame. `failFast` determines when `TooLongFrameException` is fired:

| `failFast` | When Error Is Fired | Discard State |
| --- | --- | --- |
| `true` | Immediately upon detecting payload exceeds limit, even before delimiter arrives. | Continues discarding bytes of the overlong frame until delimiter. |
| `false` | After reaching the delimiter and finishing discarding the overlong frame. | Discards bytes up to the delimiter, then raises error. |

~~~mermaid
sequenceDiagram
    participant Peer
    participant Decoder
    participant Handler as Error handler
    Peer->>Decoder: "ABCDE" (max=4)
    alt failFast=true
        Decoder->>Handler: TooLongFrameException immediately
        Note over Decoder: Continue discarding frame
        Peer->>Decoder: "\n"
        Note over Decoder: Strip delimiter, exit discard
    else failFast=false
        Note over Decoder: Discard bytes, no error yet
        Peer->>Decoder: "\n"
        Decoder->>Handler: TooLongFrameException after discard
    end
    Peer->>Decoder: "OK\n"
    Decoder-->>Handler: Frame "OK"
~~~

**Both modes discard overlong frames.** `failFast=true` does not mean the decoder stops reading or closes the Channel automatically. Closing the Channel, logging, incrementing metrics, or continuing to read subsequent frames is the policy of the application error handler.

### Choosing failFast per Protocol

- **Fail fast + close:** suitable when oversized frames are severe violations or indicate client attacks. Report early to reduce detection latency, then close the Channel per policy.
- **Fail fast + continue discarding:** can fit protocols that drop a bad message and continue, provided the error handler understands the decoder is still discarding the old frame.
- **Fail after discard:** suitable when you only want to report errors once frame alignment is restored, though resource limits and timeouts are needed so peers cannot keep sending delimiter-less frames forever.

If the error handler closes the Channel immediately upon catching the exception, `failFast=false` can still work for a close policy; the difference is that the decoder finishes discarding the bad frame before reporting.

## 7. Multiple Delimiters: Decoder Picks the One Yielding the Shortest Frame

`DelimiterBasedFrameDecoder` accepts multiple delimiters. If multiple delimiters appear in the buffer, the decoder chooses the one producing the **shortest frame** (the delimiter starting earliest from the reader index).

Example configuring two line endings `\r\n` and `\n`:

~~~text
Input: ABC\nDEF\r\n

Frame 1: ABC       delimiter: \n
Frame 2: DEF       delimiter: \r\n
~~~

If the decoder picked `\r\n` first simply because it is a longer delimiter, it would treat `ABC\nDEF` as one frame and misalign boundaries. Choosing the shortest frame prevents a later longer delimiter from masking an earlier shorter delimiter.

### Delimiters.lineDelimiter()

~~~java
ByteBuf[] lineEndings = Delimiters.lineDelimiter(); // CRLF and LF

DelimiterBasedFrameDecoder decoder =
    new DelimiterBasedFrameDecoder(
        4096,
        true,  // stripDelimiter
        true,  // failFast
        lineEndings
    );
~~~

This is convenient when the protocol **permits both LF and CRLF**. Do not use it merely because "text usually has newlines": a protocol might mandate CRLF strictly.

`Delimiters.lineDelimiter()` allocates new delimiter `ByteBuf`s. The decoder holds slices without retaining additional references, so never release or mutate delimiters while the decoder is still in use. The creator of the delimiters must release them only after **every decoder referencing them has been removed**. For pipelines instantiated across many Channels, use constant delimiters with explicit lifetimes like `ProtocolDelimiters` below.

### When Strict CRLF Is Required

~~~java
DelimiterBasedFrameDecoder strictCrLfDecoder =
    new DelimiterBasedFrameDecoder(
        4096, true, true, ProtocolDelimiters.CRLF);
~~~

With a single CRLF delimiter, a bare LF **does not terminate a frame**. If a peer sends only LF, the decoder keeps waiting for CRLF or hits the frame limit. For protocols requiring CRLF, enforce this policy consistently across all parsers and gateways.

Additional note: a CRLF decoder only uses CRLF as the **terminator**; it does not automatically reject a bare LF byte inside the payload before the next CRLF. If the protocol forbids CR/LF inside line contents, validate the decoded frame afterward:

~~~java
import io.netty.handler.codec.CorruptedFrameException;

static void validateStrictLine(String line) {
    if (line.indexOf('\r') >= 0 || line.indexOf('\n') >= 0) {
        throw new CorruptedFrameException(
            "CR/LF are not allowed inside a frame");
    }
}
~~~

This validation targets line protocols forbidding CR/LF in payloads; if a protocol uses escaping or multiline fields, parse according to those rules instead of applying this blanket check.

### Parser Differential and Delimiter Smuggling Risks

If a front-end proxy accepts LF while a backend accepts only CRLF (or vice versa), the same byte stream can be split into **different frames** at the two tiers. Attackers can exploit that discrepancy to make the proxy and backend see different request counts, akin to request smuggling.

Therefore:

- Explicitly document whether the protocol accepts `\n`, `\r\n`, or strictly one form.
- Enforce the exact same framing policy at proxies, load balancers, gateways, and services.
- When using multiple delimiters, understand the shortest-frame rule.
- For SMTP or protocols requiring CRLF, do not rely on a lenient line decoder hoping a downstream parser will reject bare LFs properly.
- Test inputs containing bare `\n`, `\r\n`, bare `\r`, consecutive delimiters, and delimiters embedded inside payloads.

Netty notes that `LineBasedFrameDecoder` treats bare LF leniently; for protocols requiring CRLF like SMTP, strict line-ending validation is required to prevent parser differentials. `DelimiterBasedFrameDecoder` with a **single CRLF delimiter** is one framing option; full protocol syntax validation downstream is still necessary.

## 8. Frame Limits and Guarding Against Unbounded Input

Never set `maxFrameLength` overly large just to "avoid errors on long requests". The decoder must hold incomplete bytes in cumulation until a delimiter is found or it enters discard mode. A malicious peer can send huge amounts of bytes with no delimiter.

~~~text
maxFrameLength = 1024

Peer sends: AAAAAAAAA... (no delimiter)
           |
           +--> Decoder cumulates up to the limit
           |
           +--> Fires TooLongFrameException per failFast
           |
           +--> Discards subsequent bytes until delimiter
           |
           +--> Only after delimiter can the next frame be received
~~~

### Setting Limits per Protocol

| Message Kind | Example Design Limit | How to Choose |
| --- | --- | --- |
| Small control commands | Few hundred bytes to a few KiB | Allow only required fields, forbid arbitrary payloads. |
| Parameterized text lines | Few KiB or per spec | Account for encoding, escaping, and metadata. |
| Record exchange protocols | Per schema/record size | Consider length-field framing for large/binary payloads. |
| Large uploads or streaming | Never buffer entire body as one giant frame | Design chunked/streaming framing with per-chunk and total limits. |

These figures are **sizing examples**, not Netty defaults. Limits must derive from the spec and application memory budget.

### failFast Does Not Replace Timeouts

With `failFast=true`, the decoder reports an error immediately when exceeding max, yet if the error handler keeps the Channel open, the decoder still has to discard until the delimiter to restore alignment. A peer can trickle one byte slowly and pin the connection in discard state. Combine with:

- Appropriate read/idle timeouts or deadlines.
- Limits on connection counts and concurrent requests.
- The smallest frame length limit that satisfies the protocol.
- A policy to close the Channel on frame-size violations when recovery is unnecessary.
- Metrics on `TooLongFrameException` counts and time spent in discard state.

**Do not treat discard mode as free:** the decoder may stop holding all oversized bytes in cumulation, yet the Channel still occupies a socket, an EventLoop slot, and operational resources until the delimiter arrives or the connection closes.

## 9. TCP Fragmentation, Split Delimiters, and Multiple Frames per Read

`ByteToMessageDecoder` manages cumulation so decoders do not have to hold fragments manually. When a delimiter is split across two reads, the decoder retains any suffix that could be a prefix of the delimiter for matching on the next read.

Example with CRLF delimiter:

~~~text
read #1: "HELLO\r"
                    ^ potential start of delimiter
read #2: "\nWORLD\r\n"

Result:
  frame 1 = "HELLO"
  frame 2 = "WORLD"
~~~

Likewise, a single read may hold multiple frames:

~~~text
read #1: "ONE\nTWO\nTHREE\n"

Decoded results:
  "ONE"
  "TWO"
  "THREE"
~~~

Do not write code assuming one `channelRead` produces only one frame. `ByteToMessageDecoder` calls decode repeatedly while input has bytes and the decoder keeps consuming data.

### When the Stream Ends Without a Delimiter

If the peer closes TCP while the buffer still contains `PARTIAL` with no delimiter, the decoder must not treat those bytes as a complete frame. End-of-stream handling depends on the decoder/protocol contract; standard delimiter-based framing requires a delimiter to terminate a frame. The application must decide whether to close the Channel, report an incomplete request, or log a premature close.

Never append a synthetic delimiter at end-of-stream just to make the parser "work": that turns truncated data into an apparently valid message.

## 10. Delimiter ByteBufs and Reference Counting Lifecycle

Delimiters are passed as `ByteBuf`s. `DelimiterBasedFrameDecoder` retains views of the delimiters for matching; Netty's implementation creates a `slice` of the delimiter's readable bytes **without retaining an independent reference**. Therefore, delimiter backing memory must stay valid and immutable for the entire lifetime of the decoder.

### Stable Delimiter Pattern Across Multiple Channels

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

final class ProtocolDelimiters {
    private ProtocolDelimiters() { }

    // Small, immutable buffers living for the application lifetime.
    static final ByteBuf LF = Unpooled.unreleasableBuffer(
        Unpooled.wrappedBuffer(new byte[] { '\n' }));

    static final ByteBuf CRLF = Unpooled.unreleasableBuffer(
        Unpooled.wrappedBuffer(new byte[] { '\r', '\n' }));

    static ByteBuf[] lineEndings() {
        return new ByteBuf[] { CRLF, LF };
    }
}
~~~

`unreleasableBuffer` fits small constant delimiters with application-wide lifetime. Each Channel must still create **a new decoder**, while decoders can share immutable delimiter bytes. Never write to delimiters and never release these constants in each Channel's `channelInactive`.

### Avoid Temporary Pooled Buffers as Delimiters

~~~java
ByteBuf delimiter = ctx.alloc().buffer(1);
delimiter.writeByte('\n');
DelimiterBasedFrameDecoder decoder =
    new DelimiterBasedFrameDecoder(1024, delimiter);
delimiter.release(); // WRONG: decoder holds a slice of this backing memory.
~~~

Because the decoder does not retain an extra reference for its delimiter view, releasing the original delimiter down to 0 leaves the decoder referencing invalid memory. If delimiters must be created dynamically, ensure an owner outlives the decoders and releases only after all referencing decoders are removed; in practice, protocol delimiters are constants, so use immutable buffers with explicit lifetimes.

### Output Frames and Ownership

When a delimiter is found, the decoder emits a frame based on a retained slice of cumulation. Downstream must consume/forward/release per contract:

| Next Handler | Action |
| --- | --- |
| `StringDecoder` | Converts ByteBuf to String; codec manages input reference per contract. |
| `SimpleChannelInboundHandler<ByteBuf>` | Auto-releases after callback by default. |
| `ChannelInboundHandlerAdapter` | If consuming without forwarding, release explicitly; if forwarding, do not release again. |
| Async handler | Copy or retain before callback returns; worker releases its reference on every branch. |

Never store a frame ByteBuf in a handler field and use it after downstream has released it. To keep data, copy to an immutable type or hold a retained reference with explicit cleanup.

## 11. Pipeline: Frame First, Decode Charset After

A text protocol pipeline usually follows this order:

~~~text
HEAD
  -> [SslHandler]             (if TLS)
  -> [DelimiterBasedFrameDecoder]
  -> [StringDecoder UTF-8]
  -> [StringEncoder UTF-8]
  -> [BusinessHandler]
TAIL
~~~

**Inbound:** socket bytes move HEAD to TAIL; TLS decrypts first, frame decoder splits messages, StringDecoder converts frames to Strings, and business handles them.

**Outbound:** writes from business move backward toward HEAD; StringEncoder encodes Strings to bytes, and SslHandler encrypts before writing to the socket. `DelimiterBasedFrameDecoder` is inbound-only; it **does not append delimiters to responses**.

### ChannelInitializer Example

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

final class TextProtocolInitializer extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("frame", new DelimiterBasedFrameDecoder(
                4096, true, true, ProtocolDelimiters.LF))
            .addLast("stringDecoder",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("stringEncoder",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("business", new TextBusinessHandler());
    }
}
~~~

`TextBusinessHandler` is application-implemented. When replying, business must write strings including the delimiter, e.g., `ctx.writeAndFlush("OK\n")`, or add a dedicated outbound encoder to append delimiters consistently. `StringEncoder` only encodes Strings; it does not append `\n`.

### Decoders Must Not Be Shared Across Channels

`DelimiterBasedFrameDecoder` extends `ByteToMessageDecoder`, maintaining byte cumulation, scan offsets, and discard state. **Create one decoder instance per Channel.** Never share one instance across pipelines with `@Sharable`. Immutable constant delimiters can be shared; stateful decoders cannot.

## 12. LineBasedFrameDecoder or DelimiterBasedFrameDecoder?

If the protocol only uses `\n` or `\r\n` line endings, `LineBasedFrameDecoder` is usually clearer in intent. `DelimiterBasedFrameDecoder` fits when custom delimiters or multiple delimiter options are needed.

| Criterion | `LineBasedFrameDecoder` | `DelimiterBasedFrameDecoder` |
| --- | --- | --- |
| Terminators | LF and CRLF | One or more arbitrary delimiters |
| Custom delimiter config | No | Yes |
| Max length config | Yes | Yes |
| `stripDelimiter`, `failFast` | Yes | Yes |
| Use case | Text line protocols | NUL, custom end tokens, explicit line endings |
| Parser differential risk | Accepts bare LF leniently | Accepts multiple delimiters and picks shortest frame |

When **strict CRLF** is needed, do not use the default line decoder accepting bare LF and omit validation. Configure a single CRLF delimiter or use a protocol parser with strict validation.

## 13. When to Use Length-Field Instead of Delimiter?

Delimiter framing is simple and readable for text protocols, but not suitable for all payloads:

| Protocol / Message | Appropriate Mechanism |
| --- | --- |
| Command lines ending with newline | Delimiter-based or line-based frame decoder |
| Messages ending with NUL where payloads forbid NUL | Delimiter-based |
| Binary payloads that may contain any byte | Length-field framing |
| Fixed-size records | `FixedLengthFrameDecoder` |
| HTTP | Dedicated HTTP codecs |
| UDP datagrams | Datagram boundaries already delimit packets; parse payload per protocol without using TCP stream delimiters to separate datagrams |

If delimiters can appear inside payloads, define escaping/unescaping clearly. For example, a text protocol might escape newlines inside fields; the decoder splits on raw physical newlines, then the application parser handles unescaping. If the protocol lacks escaping rules, length-prefixing is usually easier to control.

## 14. TCP Text Protocol Example: Frame, Decode, and Business

This example uses:

- LF `\n` as delimiter.
- `maxFrameLength=4096` bytes for a line's payload.
- Stripping delimiters from output frames.
- Failing fast when lines exceed the limit.
- Decoding UTF-8 **after** splitting frames.

### Pipeline Configuration

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

final class CommandInitializer extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("frameDecoder",
                new DelimiterBasedFrameDecoder(
                    4096, true, true, ProtocolDelimiters.LF))
            .addLast("stringDecoder",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("stringEncoder",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("commandHandler", new CommandHandler());
    }
}
~~~

`CommandHandler` is the application business handler. Upon receiving `String command`, the handler processes it and replies via `ctx.writeAndFlush("OK\n")`. `StringEncoder` does not append LF automatically; the delimiter must be included in the response or added by a dedicated outbound encoder.

### Minimal Business Handler

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class CommandHandler extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String command) {
        if ("PING".equals(command)) {
            ctx.writeAndFlush("PONG\n");
        } else {
            ctx.writeAndFlush("ERR:UNKNOWN_COMMAND\n");
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Protocol error: " + cause);
        ctx.close();
    }
}
~~~

Because the handler receives `String` rather than `ByteBuf`, it does not manually release frame buffers. `StringDecoder` handles that conversion upstream. If a handler works directly with `ByteBuf`, it must follow retained-slice ownership and release or forward per contract.

## 15. EmbeddedChannel: Testing Fragmentation and Multiple Frames

`EmbeddedChannel` tests the decoder in memory without opening TCP sockets. The tests below demonstrate:

1. A single frame arriving across two `writeInbound` calls.
2. Multiple frames arriving inside one input buffer.
3. With `stripDelimiter=false`, the delimiter remains in the output frame.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

public final class DelimiterFramingTest {
    private static final int MAX_FRAME = 32;

    static EmbeddedChannel newLineChannel(boolean stripDelimiter) {
        return new EmbeddedChannel(
            new DelimiterBasedFrameDecoder(
                MAX_FRAME, stripDelimiter, true, ProtocolDelimiters.LF),
            new StringDecoder(StandardCharsets.UTF_8)
        );
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void testFragmentedAndCoalesced() {
        EmbeddedChannel ch = newLineChannel(true);
        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "HEL", StandardCharsets.UTF_8));
            check(ch.readInbound() == null,
                "Must not emit frame before delimiter arrives");

            ch.writeInbound(Unpooled.copiedBuffer(
                "LO\nNEXT\n", StandardCharsets.UTF_8));
            check("HELLO".equals(ch.readInbound()), "Wrong first frame");
            check("NEXT".equals(ch.readInbound()), "Wrong second frame");
            check(ch.readInbound() == null, "Must not produce extra frame");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void testDelimiterSplitAcrossReads() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new DelimiterBasedFrameDecoder(
                MAX_FRAME, true, true, ProtocolDelimiters.CRLF),
            new StringDecoder(StandardCharsets.UTF_8)
        );
        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "HELLO\r", StandardCharsets.UTF_8));
            check(ch.readInbound() == null,
                "CR alone is not a complete CRLF delimiter");

            ch.writeInbound(Unpooled.copiedBuffer(
                "\n", StandardCharsets.UTF_8));
            check("HELLO".equals(ch.readInbound()),
                "Decoder must reassemble fragmented delimiter");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void testKeepDelimiter() {
        EmbeddedChannel ch = newLineChannel(false);
        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "OK\n", StandardCharsets.UTF_8));
            check("OK\n".equals(ch.readInbound()),
                "stripDelimiter=false must keep LF");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        testFragmentedAndCoalesced();
        testDelimiterSplitAcrossReads();
        testKeepDelimiter();
        System.out.println("Delimiter framing: PASS");
    }
}
~~~

`StringDecoder` returns `String`, so the test does not need to release objects from `readInbound()`. If `StringDecoder` is omitted and `ByteBuf`s are read directly, the test must release every retrieved buffer, even if an assertion fails.

## 16. EmbeddedChannel: maxFrameLength, failFast, and Discard Recovery

The next test records `TooLongFrameException` instead of closing the Channel immediately, proving the decoder can discard the bad frame and process subsequent valid frames. This tests a **recovery policy**; production may choose to close the Channel on oversized frames.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

public final class FrameLimitTest {
    static final class ErrorRecorder extends ChannelInboundHandlerAdapter {
        Throwable lastError;

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            lastError = cause; // Test keeps Channel open to verify recovery.
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void testFailFast(boolean failFast) {
        ErrorRecorder errors = new ErrorRecorder();
        EmbeddedChannel ch = new EmbeddedChannel(
            new DelimiterBasedFrameDecoder(
                4, true, failFast, ProtocolDelimiters.LF),
            new StringDecoder(StandardCharsets.UTF_8),
            errors
        );

        try {
            // 5 bytes, exceeds max=4 without delimiter yet.
            ch.writeInbound(Unpooled.copiedBuffer(
                "12345", StandardCharsets.UTF_8));

            if (failFast) {
                check(errors.lastError instanceof TooLongFrameException,
                    "failFast=true must report immediately when exceeding max");
            } else {
                check(errors.lastError == null,
                    "failFast=false must not report before frame ends");
            }

            // Delimiter ends the overlong frame; decoder discards this part.
            ch.writeInbound(Unpooled.copiedBuffer(
                "6\n", StandardCharsets.UTF_8));
            check(errors.lastError instanceof TooLongFrameException,
                "Oversized frame must raise error");

            // ErrorRecorder does not close Channel: next frame still works.
            ch.writeInbound(Unpooled.copiedBuffer(
                "OK\n", StandardCharsets.UTF_8));
            check("OK".equals(ch.readInbound()),
                "Decoder did not recover after oversized frame");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void testExactLimit() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new DelimiterBasedFrameDecoder(
                4, true, true, ProtocolDelimiters.CRLF),
            new StringDecoder(StandardCharsets.UTF_8)
        );
        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "1234\r\n", StandardCharsets.UTF_8));
            check("1234".equals(ch.readInbound()),
                "Frame matching exact maxFrameLength must be valid");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        testFailFast(true);
        testFailFast(false);
        testExactLimit();
        System.out.println("Frame length / failFast: PASS");
    }
}
~~~

**How to read the test:**

- `failFast=true`: exception is recorded when `12345` arrives, even without LF.
- `failFast=false`: no error until `6\n` finishes the frame and the decoder finishes discarding.
- Both modes discard the oversized frame; the subsequent `OK\n` is split into a new frame because the test deliberately does not close the Channel in `exceptionCaught`.
- `testExactLimit` proves a payload of exactly 4 bytes is accepted; neither CRLF byte counts toward the payload limit.

In a real server, the error handler may choose to close the Channel immediately on `TooLongFrameException`. In that case no subsequent frame is processed, even though the decoder supports discarding.

## 17. Testing Multiple Delimiters and Parser Policy

With two delimiters CRLF and LF, the decoder selects the delimiter creating the shortest frame:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

public final class MultipleDelimiterTest {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new DelimiterBasedFrameDecoder(
                64, true, true, ProtocolDelimiters.lineEndings()),
            new StringDecoder(StandardCharsets.UTF_8)
        );
        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "ABC\nDEF\r\n", StandardCharsets.UTF_8));

            if (!"ABC".equals(ch.readInbound())) {
                throw new AssertionError("Wrong frame before LF");
            }
            if (!"DEF".equals(ch.readInbound())) {
                throw new AssertionError("Wrong frame before CRLF");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This test proves the delimiter-selection mechanism; it does **not** claim accepting both LF and CRLF simultaneously is right for every protocol. Write separate tests for invalid byte sequences your protocol must reject, especially when multiple systems parse the same stream.

## 18. Common Pitfalls and How to Fix Them

| Symptom | Cause | Fix |
| --- | --- | --- |
| Business handler receives split strings | Decoded String before TCP frame completed. | Place `DelimiterBasedFrameDecoder` before `StringDecoder`. |
| One read holds multiple commands, only one processed | Assumed one `channelRead` equals one message. | Use ByteToMessageDecoder and handle multiple frames per input. |
| Frame never emitted | Peer did not send the exact delimiter byte sequence. | Check encoding, CRLF/LF/NUL, and protocol contract. |
| CRLF lines retain `\r` character | Configured only LF with `stripDelimiter=true`. | Include CRLF or configure delimiters matching the protocol. |
| Bare LF accepted unexpectedly | Used `Delimiters.lineDelimiter()` or lenient `LineBasedFrameDecoder`. | Use single CRLF delimiter and validate frames if strict. |
| `TooLongFrameException` | Payload exceeded `maxFrameLength`. | Set max per protocol, bound payloads, and handle exceptions deliberately. |
| Memory grows when peer omits delimiter | Incomplete frame or many Channels holding cumulation. | Cap max frame, timeouts, and connections; close offending peers. |
| Subsequent frames misaligned after oversize frame | Error handler didn't close Channel or decoder hadn't discarded to delimiter. | Pick explicit close/recover policy; understand `failFast`. |
| Delimiter inside payload splits frame early | Protocol lacks escaping or reserved delimiters. | Add escaping or switch to length-field framing. |
| RefCnt / leak warning in tests | Emitted retained-slice frame not consumed/released downstream. | Release when consuming or forward ownership properly. |
| Sharing one decoder across Channels breaks | `ByteToMessageDecoder` holds per-Channel cumulation/discard state. | Create a new decoder in every `ChannelInitializer.initChannel`. |
| Mutating delimiter content breaks decoder | Delimiter buffer mutated while decoder holds slice. | Use immutable delimiters with stable lifetimes. |
| Pooled delimiter released right after constructor | Decoder holds non-retained slice of delimiter. | Keep backing buffer alive for decoder's lifetime; use unpooled immutable constants. |
| Response missing delimiter | `StringEncoder` only encodes, does not append terminators. | Explicitly include `\n`/`\r\n` or add an outbound delimiter encoder. |
| UTF-8 breaks on multi-byte characters | Decoded each raw socket read before framing or mismatched charsets. | Frame at byte level first, then decode with protocol charset. |
| Decoder fails early yet Channel stays open | `failFast` only fires an exception, never auto-closes Channel. | Error handler decides whether to close or recover. |

## 19. Practice Exercises

1. **Fragmentation:** send `HELLO\n` in three chunks `HE`, `LL`, `O\n` into `EmbeddedChannel`. Verify only one `HELLO` frame is emitted.
2. **Coalescing:** send `A\nB\nC\n` in a single `writeInbound`. Read all three frames with no extras.
3. **stripDelimiter:** run tests with `stripDelimiter=true` and `false`, comparing output bytes.
4. **Exact limit:** set `maxFrameLength=8`. Verify an 8-byte payload is accepted and 9 bytes are rejected; test a multi-byte delimiter to confirm the limit excludes the delimiter.
5. **failFast:** repeat tests with `true`/`false`, recording when the exception fires and verifying the decoder discards the overlong frame properly.
6. **Recovery:** after an oversized frame, send a valid frame. Try both error policies: keeping the Channel open vs. closing the Channel.
7. **Multiple delimiters:** configure LF and CRLF, test `ABC\nDEF\r\n`, `ABC\r\nDEF\n`, and repeated consecutive delimiters.
8. **Strict CRLF:** configure only CRLF, send a bare LF, and verify the parser does not silently treat it as a valid terminator. Add a validator rejecting embedded CR/LF in payloads if the protocol forbids them.
9. **Delimiter injection:** send a payload containing a newline inside a field. Design escaping or switch to length-prefix framing so unintended frames cannot be injected.
10. **Memory ownership:** receive ByteBuf frames directly from the decoder, consume and release properly. Intentionally omit release in a test with the leak detector enabled to observe the report.
11. **Timeout:** open a Channel without sending a delimiter; close the Channel after a deadline and inspect remaining cumulated buffers.
12. **TLS:** place `SslHandler` before the frame decoder and verify delimiters are scanned on decrypted plaintext rather than TLS ciphertext.

## 20. Self-Assessment Questions

1. **Why does TCP need a frame decoder?** TCP is a byte stream and does not guarantee one read corresponds to one message.
2. **Does `DelimiterBasedFrameDecoder` handle a delimiter split across two reads?** Yes; `ByteToMessageDecoder` cumulates data and the decoder waits for the complete delimiter.
3. **Does `maxFrameLength` include the delimiter?** No; the limit applies to the payload portion preceding the delimiter.
4. **What does `stripDelimiter=true` do?** Strips the delimiter from the output frame.
5. **Does `failFast=true` automatically close the Channel?** No; it raises `TooLongFrameException` early, and the application decides whether to close or recover.
6. **Does `failFast=false` retain the entire oversized frame in memory until the delimiter?** The decoder discards bytes beyond the limit as they arrive, then raises the error once the delimiter arrives.
7. **With multiple delimiters, how does the decoder choose?** It selects the delimiter yielding the shortest frame.
8. **What does `Delimiters.lineDelimiter()` accept?** CRLF and LF; use only when the protocol accepts both.
9. **Why are parser differentials dangerous?** Proxies and backends may split the exact same byte stream into different frames.
10. **Can `DelimiterBasedFrameDecoder` be marked `@Sharable`?** No; it extends ByteToMessageDecoder, which holds per-Channel state/cumulation.
11. **Can you release the delimiter ByteBuf immediately after constructing the decoder?** No; the decoder keeps an unretained slice of the backing memory.
12. **Does `StringEncoder` automatically append newlines?** No; include the delimiter in the message or add a dedicated encoder.
13. **When should you use LengthFieldBasedFrameDecoder?** When payloads are binary/arbitrary or the protocol has a length prefix where delimiters are unsafe.
14. **Does UDP need delimiters to determine packet boundaries?** No; datagrams already carry packet boundaries, though payloads still need protocol parsing.
15. **What happens if a frame is too long but the error handler does not close the Channel?** The decoder discards up to the delimiter and can continue with subsequent frames; the policy must be explicitly designed.

**Completion Criteria:** You can configure delimiters matching the protocol, understand frame limits and failFast, handle fragmentation/coalescing properly, choose single or multiple delimiters without introducing parser differentials, place codecs correctly in the pipeline, and test oversized frames, discard/recovery, and output ByteBuf ownership.

## 21. Official References

- [Netty 4.2 — `DelimiterBasedFrameDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/DelimiterBasedFrameDecoder.html): constructors, multiple delimiters, `maxFrameLength`, `stripDelimiter`, and `failFast`.
- [Netty 4.2 — `DelimiterBasedFrameDecoder` source](https://netty.io/4.2/xref/io/netty/handler/codec/DelimiterBasedFrameDecoder.html): how the decoder holds delimiter views, discards oversized frames, and emits retained frames.
- [Netty 4.2 — `Delimiters`](https://netty.io/4.2/api/io/netty/handler/codec/Delimiters.html): built-in CRLF/LF and NUL delimiters.
- [Netty 4.2 — `LineBasedFrameDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/LineBasedFrameDecoder.html): line endings, max length, and lenient LF notes.
- [Netty 4.2 — `ByteToMessageDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/ByteToMessageDecoder.html): cumulation, decode loop, lifecycle, and non-sharability requirements.
- [Netty 4.2 — `TooLongFrameException`](https://netty.io/4.2/api/io/netty/handler/codec/TooLongFrameException.html): exception when frames exceed limits.
- [Netty 4.2 — `StringDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/string/StringDecoder.html) and [`StringEncoder`](https://netty.io/4.2/api/io/netty/handler/codec/string/StringEncoder.html): converting between ByteBuf and String.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): testing decoders/pipelines in memory.
- [Netty 4.2 — `ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html) and [`ReferenceCounted`](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html): lifetime of frames and delimiter buffers.

> **Takeaway:** `DelimiterBasedFrameDecoder` splits a TCP byte stream into frames by delimiter; `maxFrameLength` bounds payload size, `stripDelimiter` controls whether to keep the terminator, and `failFast` controls when oversized frame errors fire. Choose delimiters consistent with the protocol, watch for parser differentials, keep delimiter buffers alive and immutable, and create a dedicated decoder instance per Channel.
