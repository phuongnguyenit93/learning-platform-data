# WebSocket Compression and Memory Cost

A WebSocket connection can stay open for hours carrying thousands of small messages: chat events, stock quotes, IoT telemetry, dashboards, JSON APIs, or binary payloads. When data contains repeated characters, **WebSocket compression** reduces bytes over the network, but it is not free: compressors/decompressors require state, buffers, and CPU, and each connection can hold contexts for the entire lifetime of the socket. Scaled across tens of thousands of Channels, a seemingly simple compression setting can markedly increase heap/direct/native memory, EventLoop latency, and queue backlogs.

The standard extension is **`permessage-deflate`** (RFC 7692). Both endpoints negotiate the extension during the HTTP/1.1 Upgrade handshake via `Sec-WebSocket-Extensions`. Only after accepting the extension may codecs flag and decompress messages under WebSocket rules. The application **must not** attempt to decompress frames without knowing the negotiation outcome, nor treat `maxFramePayloadLength` as a hard limit on post-decompression data.

This lesson belongs to the **WebSocket** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module teaches building asynchronous network clients/servers with Netty, `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP, alongside `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel`. This lesson's topic is **WebSocket compression and memory cost**: understanding the wire format, negotiation terms, context-takeover trade-offs, decompression limits, Netty 4.x pipeline design, operational strategy, and testing.

## 1. What Problem Does WebSocket Compression Solve?

Standard WebSocket framing transmits messages as `TextWebSocketFrame`, `BinaryWebSocketFrame`, or continuation frames. JSON messages often have repetitive structure:

~~~json
{"type":"sensor","device":"s-42","temperature":24.1}
{"type":"sensor","device":"s-42","temperature":24.2}
{"type":"sensor","device":"s-42","temperature":24.3}
~~~

DEFLATE leverages repeated character sequences to shrink size. Gains are clear when sending many messages with redundancy; gains are minimal for JPEGs, video, ZIPs, or already-compressed data.

~~~text
Sending application                  Receiving application
        |                                    ^
        v                                    |
  text / binary                        text / binary
        |                                    ^
        v                                    |
  Compression encoder                  Decompression decoder
  (when negotiated)                    (when negotiated)
        |                                    ^
        v                                    |
  WebSocket framing ----------------> WebSocket framing
        |                                    ^
        v                                    |
  TLS (if wss://) ===================> TLS (if wss://)
        |                                    ^
        v                                    |
              TCP connection
~~~

Compression has two sides:

| Potential benefit | Cost / risk |
|---|---|
| Fewer payload bytes on the network | CPU running DEFLATE/inflate |
| Lower bandwidth for repetitive messages | Memory for contexts, zlib, and output buffers |
| Can shorten transfer time on slow links | Higher latency for short messages / busy CPUs |
| Fewer bytes written to the socket | Compressed messages can expand massively when decoded |
| Context takeover improves cross-message ratio | Retains history longer, increasing per-connection state and side-channel risk |
| Suits repetitive text data | Little or negative benefit on high-entropy data |

**Enabling compression does not automatically optimize performance.** The objective is lowering total system cost on real workloads, not chasing the highest compression ratio at any expense.

## 2. Distinguishing WebSocket Frames, Messages, and Compressed Content

The WebSocket protocol allows a single **message** to be fragmented into multiple frames. `permessage-deflate` is an extension defining **whole-message** compression, not making each frame an independent gzip file.

~~~text
Message M: "abcdef ... xyz"

Unfragmented:
  [TEXT FIN=1] payload = compressed bytes

Fragmented:
  [TEXT FIN=0 RSV1=1] compressed bytes part 1
  [CONT FIN=0 RSV1=0] compressed bytes part 2
  [CONT FIN=1 RSV1=0] compressed bytes part 3

Control frames can interleave:
  [PING FIN=1 RSV1=0] uncompressed
~~~

In a compressed message:

- The **`RSV1`** bit signals the message uses the compression extension, normally set on the **first data frame** of the message.
- Continuation frames of the same message do not re-enable `RSV1`.
- Control frames (`Ping`, `Pong`, `Close`) **are not compressed** by permessage-deflate.
- WebSocket opcode, FIN, masking, and payload length fields must still be valid.
- Never send a frame with `RSV1=1` to a peer that **did not negotiate** compression.

Inspecting one continuation frame and feeding its payload into a fresh `Inflater` will fail because context and message boundaries are wrong. Netty's extension decoder must manage framing state across fragments.

### Raw DEFLATE Is Not ZIP or gzip

`permessage-deflate` relies on DEFLATE with extension-specific rules for message boundaries and trailers. It **does not** wrap messages in a ZIP archive container or gzip header/trailer. Never feed `GZIPOutputStream` output, set `RSV1`, and call it valid permessage-deflate.

Handling DEFLATE stream trailers, context resets, and flush modes is the responsibility of an RFC 7692 compression implementation; let Netty codecs handle it rather than manually appending/stripping magic bytes by guesswork.

### Both Text and Binary Can Be Compressed

Compression is not exclusive to text. `BinaryWebSocketFrame` can also be compressed when data benefits. Conversely, many short text frames can **grow larger** after compression due to overhead. Base compression policies on measurements rather than merely checking `TextWebSocketFrame`.

## 3. Negotiating Sec-WebSocket-Extensions in HTTP Upgrade

The client offers extensions in the request, and the server returns the configuration actually accepted:

~~~http
GET /ws HTTP/1.1
Host: example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Sec-WebSocket-Extensions: permessage-deflate; client_no_context_takeover; server_no_context_takeover

~~~

Server acceptance response:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
Sec-WebSocket-Extensions: permessage-deflate; client_no_context_takeover; server_no_context_takeover

~~~

This is an **example negotiation outcome**, not a guarantee that the server must pick these exact parameters for every client. Actual outcomes depend on valid offers, server policy, and codec capabilities.

If declining compression, the server can complete the WebSocket handshake **without** returning `permessage-deflate`. Messages then flow through standard WebSocket framing, and RSV bits must be validated as having no extension.

**Never reply accepting an invalid extension/parameter or one incompatible with the offer.** RFC 7692 specifies strict rules for which parameters clients/servers may offer and confirm. With Netty WebSocket clients/servers, let the extension handler perform negotiation rather than concatenating response header strings arbitrarily.

### Key Parameters

| Parameter | Applies to which direction? | Effect |
|---|---|---|
| `server_no_context_takeover` | Server → client | Server does not reuse compression history from prior messages |
| `client_no_context_takeover` | Client → server | Client does not reuse compression history from prior messages |
| `server_max_window_bits=N` | Server → client | Negotiates sliding-window bit limit per RFC rules |
| `client_max_window_bits=N` | Client → server | Negotiates sliding-window bit limit per RFC rules |
| No `no_context_takeover` | Per direction | Allows context reuse when negotiation is valid |

For `window_bits`, protocol values range from **8–15**, though actual support depends on the codec/underlying zlib implementation and Netty version. Do not assume every value is supported or that handlers accept arbitrary client extension strings. `client_max_window_bits` in a client offer can also omit a value per RFC; the response must satisfy the corresponding negotiation syntax and rules.

### Never Infer Authorization from the Extension Header

`Sec-WebSocket-Extensions` is **transport encoding** negotiation, not authentication:

- Sending the header does not prove the user is logged in.
- `permessage-deflate` is not encryption.
- The server still needs Origin validation, cookies/tokens/sessions, and proper authorization.
- `wss://` protects the transport with TLS, yet payloads after decrypt/decompress must still be authenticated and validated.

If both sides did not agree on the extension, **do not accept frames with `RSV1` set** for "compatibility." Relaxing protocol validation leaves frame decoders and security boundaries inconsistent.

## 4. What Is Context Takeover?

DEFLATE uses dictionary/sliding-window history to match repeated sequences. When **context takeover** is enabled, the compressor can reuse history from prior messages in the same direction to compress the next message; the matching decompressor must retain state accordingly.

~~~text
WITH context takeover (server -> client direction):

Message 1: {"type":"sensor","device":"alpha",...}
         |
         v
History H1 is retained
         |
         v
Message 2: {"type":"sensor","device":"alpha",...}
         |
         +--> leverages similarities with H1
              -> can compress smaller

WITHOUT context takeover:

Message 1 -> compress -> reset context for next message
Message 2 -> compress with fresh history -> reset again
~~~

**Context takeover is directional.** Server and client may agree on different settings for each direction. `server_no_context_takeover` does not force the client into no-context-takeover; `client_no_context_takeover` does not force the server into no-context-takeover.

### Trade-Offs

| Configuration | Benefits | Costs |
|---|---|---|
| Allow context takeover | Better compression across similar messages | Long-lived codec state/history and higher cross-message ratio leakage risk |
| No context takeover | Isolates history between messages, easier memory/lifetime analysis | May reduce compression efficiency, requires frequent context resets |
| Smaller sliding window | Lower history footprint in some implementations | Misses distant patterns, depends on codec support |
| Lower compression level | Less CPU in many workloads | Lower compression ratio |
| Disable compression | Simple, low CPU/codec state, eliminates that compression side-channel | More bandwidth on compressible payloads |

**No context takeover does not mean compression memory is zero.** Codecs still allocate objects, working buffers, and bookkeeping, and may retain allocations between messages. Measure actual figures on your target Netty/zlib version and allocator.

## 5. Memory Cost Is Not Just a 32 KiB Sliding Window

A rough breakdown:

~~~text
One WebSocket connection with compression enabled:

Channel / pipeline / session state
   |
   +-- WebSocket decoder/encoder
   |
   +-- Deflate compressor state (outbound)
   |      +-- history, tables, working buffers
   |
   +-- Inflate decompressor state (inbound)
   |      +-- history, internal buffers
   |
   +-- Compressed inbound ByteBuf(s)
   +-- Expanded/decompressed ByteBuf(s)
   +-- Fragment aggregator buffers
   +-- Business DTOs/caches/queues
   +-- Pending outbound WebSocket frames
   +-- TLS buffers (if WSS)
~~~

Even though the maximum DEFLATE dictionary window is often cited as `2^15 = 32 KiB`, **total native/heap memory for a compressor and decompressor is never just 32 KiB**. Zlib maintains hash tables, state, input/output buffers, and overhead; codec versions, compression levels, window bits, context takeover, allocators, and how Netty splits frames all change the measurement.

Suppose a hypothetical load of **20,000 WebSocket connections**, each adding an average of **100 KiB** of memory due to compression state plus resulting buffers/queues:

\[
20\,000 \times 100\ \mathrm{KiB}
  = 1\,953.125\ \mathrm{MiB}
  \approx 1.91\ \mathrm{GiB}
\]

100 KiB **is purely an illustrative figure to show scale**, not a Netty specification. Whether each Channel adds 30, 100, or 250 KiB changes the total budget dramatically. Measure the real delta with compression on vs. off under the same workload.

### Properly Scoped Capacity Estimation

A budget model:

\[
M_{\mathrm{process}} \approx
N \times
  (M_{\mathrm{channel}} +
   M_{\mathrm{compression}} +
   M_{\mathrm{application}} +
   M_{\mathrm{queued}})
+ M_{\mathrm{shared}}
\]

Where:

- `N`: number of live concurrent Channels.
- `M_channel`: Channel objects, pipeline, TLS state, handler/session metadata.
- `M_compression`: codec state + working buffers and history.
- `M_application`: business state, subscriptions, message processing.
- `M_queued`: inbound aggregation, outbound pending, executor/task buffers.
- `M_shared`: allocator arenas, thread stacks, event loops, and shared pools.

Do not treat `M_queued` as a constant. It spikes when clients read slowly, during heavy fan-out, or when the backend slows down—often dwarfing codec state costs.

### Heap, Direct, and Native Memory

In Netty:

- Java objects and `byte[]` reside on the heap.
- Pooled/unpooled `ByteBuf`s may use heap or direct memory.
- JDK/zlib native implementations allocate native resources outside the Java heap.
- TLS adds working buffers and handshake/session state.
- Temporary copies/aggregation can keep both compressed and decompressed payloads alive simultaneously.

Therefore, JVM `-Xmx` is not a hard cap on total process RSS. Monitor heap, direct memory, JVM native memory, buffer allocators, GC, and OS/container RSS together.

## 6. Wire Size Differs from Decompressed Size

A message can compress tightly when containing repetitive data. Example:

~~~text
Input before compression:  1 MiB repeated characters
WebSocket compressed:      4 KiB (illustrative)
After decompression:       1 MiB

Example expansion ratio:
  1 MiB / 4 KiB = 256x
~~~

The ratio can be even higher on crafted attacker payloads. **Compression bombs** exploit this: sending a tiny frame (easily passing max compressed frame checks) that causes the decoder to allocate massive output or burn CPU.

Distinguish clearly:

| Limit | Unit controlled | Where placed? |
|---|---|---|
| Max inbound WebSocket **frame payload** | Wire-framed bytes | Frame decoder / `WebSocketServerProtocolHandler` |
| Max **expanded message** | Bytes after extension decompression and reassembly | After decompression, before business allocations |
| Max **fragment count** | Number of continuation frames | Protocol/business state if needed |
| Max **compression ratio** | Expanded bytes / compressed bytes | Observing logic/component at codec boundary |
| Max **CPU/time** | Inflate/deflate duration | Circuit breakers, profiling, protocol design |
| Max **concurrent inflations** | Active tasks/states | Admission/worker model |
| Max **outbound queue bytes** | Bytes waiting ahead of socket/codec | Per-Channel bounded producer |

`WebSocketFrameAggregator(maxContentLength)` bounds the assembled message it sees. However, if the decompressor already inflated a huge frame **before** the aggregator checked the limit, the peak allocation may still occur. Thus **verify the actual pipeline ordering of extension decoder and aggregator**; for untrusted workloads, bound expansion inside or ahead of the inflater when supported by the library rather than checking length only after decoding.

### Why Is maxFramePayloadLength Not the Max File Size?

`maxFramePayloadLength` bounds one frame, not the total number of frames in a message or messages on a connection. A client can send many small fragments for one huge message. Compression widens the gap between wire size and decoded size even further.

Proper protection requires enforcing:

1. Wire-level max frame.
2. Post-inflate max message.
3. Business-level max request.
4. Total in-flight bytes and messages/connection.
5. Timeouts and rate limits.
6. Behavior when exceeding limits (typically Close 1009 or policy reset/close).

## 7. Where Does DEFLATE CPU Run in Netty?

WebSocket compression handlers live inside `ChannelPipeline`. As inbound/outbound WebSocket frames traverse the codec, compression/decompression work normally executes on the **Channel's EventLoop** in standard pipelines.

~~~text
NioEventLoop thread
      |
      +--> Read TCP bytes
      +--> TLS decrypt (if any)
      +--> WebSocket frame decode
      +--> Inflate compressed message
      +--> WebSocket business handler
      +--> Encode/deflate outbound frames
      +--> Flush socket
      |
      +--> Other Channels on the same EventLoop also need CPU time
~~~

If one client forces the server to inflate high-expansion messages, the EventLoop gets tied up and slows down **unrelated** Channels sharing that loop. Likewise, the server can stall the EventLoop when compressing thousands of large responses inside one callback.

Never use `Thread.sleep()`, JDBC, `Future.get()`, `CompletableFuture.join()`, or blocking file I/O in a handler to "wait for compression." If offloading heavy custom compression to an executor, preserve frame/message ordering, `ByteBuf` ownership, deadlines, bounded queues, and dispatch callbacks back to the owning EventLoop; never mutate protocol codec state casually from worker threads.

### Why Might Compression Not Reduce Latency?

Overall latency can be modeled as:

\[
T_{\mathrm{total}} =
T_{\mathrm{encode}} +
T_{\mathrm{network}} +
T_{\mathrm{decode}} +
T_{\mathrm{application}}
\]

For very small payloads, reducing `T_network` does not offset `T_encode` and `T_decode`, especially on a LAN. On slow links with large JSON, compression can yield clearer wins. Benchmark **uncompressed / context takeover / no-context takeover** across realistic loads, sizes, and payload entropy.

## 8. Compression Security: Side Channels and Secrets

CRIME/BREACH-style attacks exploit how compressed ciphertext/packet lengths leak partial information about structured plaintext. Similarly, if an attacker can control part of the data compressed alongside a **secret** (tokens, CSRF tokens, private account data), variations in message size can form a side channel under certain threat models.

Example:

~~~text
Message payload before compression:
  session_secret = [SECRET]
  attacker_echo = [ATTACKER_CONTROLLED_TEXT]

Same compression context:
  compressed size can depend on
  overlap between attacker data and the secret.
~~~

Mitigations:

- **Do not compress messages carrying sensitive secrets** when attacker-controlled data shares the same compression context.
- Avoid echoing untrusted input alongside secrets/credentials.
- Isolate sessions/connections/streams along security boundaries if needed.
- Consider disabling compression on authentication channels or sensitive data flows.
- `server_no_context_takeover`/`client_no_context_takeover` curbs cross-message history reuse, yet **does not eliminate risk within a single message**.
- Do not treat TLS as a cure for compression side channels; attackers can observe encrypted payload sizes in several attack models.
- Enforce Origin/authentication/authorization and avoid exposing secret-dependent response sizes in APIs.

**Compression does not replace TLS**; TLS does not replace input validation; a `101` WebSocket handshake does not replace application authentication. These are distinct defensive layers.

## 9. Policy Selection Table by Workload

| Workload | Characteristics | Suggested policy |
|---|---|---|
| Repetitive text/JSON chat | Medium/small messages, repeated patterns | Try `permessage-deflate`; measure CPU/RSS and p99 |
| Tiny high-frequency telemetry | Many tiny frames, CPU-sensitive | Consider disabling compression to avoid overhead |
| Dashboards sending large JSON | Repeated field names, costly bandwidth | Try compression with expanded-byte quotas |
| JPEG/MP4/ZIP transfers | Already compressed | Typically disable WebSocket compression |
| Messages mixing tokens/secrets with user input | Side-channel sensitive | Prefer disabling compression or separating streams |
| 50,000–100,000 active sockets | Per-connection state multiplies heavily | Measure memory before/after; consider no-context or no-compression |
| CPU-bound backend | High EventLoop latency | Do not enable compression by default; benchmark isolation |
| High-RTT, low-bandwidth mobile | Significant network cost | Consider compression after measuring bandwidth/CPU |
| Clients without compression support | No extension offer | WebSocket operates uncompressed |

Do not decide based solely on "text vs. binary." Base decisions on **payload size, entropy, message rate, connection count, client devices, security, and resource limits**.

## 10. Installing Compression into Netty 4.x ServerBootstrap

Netty 4.x provides `WebSocketServerCompressionHandler` in package `io.netty.handler.codec.http.websocketx.extensions.compression`. This handler participates in `permessage-deflate` negotiation and installs the corresponding extension codecs. `WebSocketServerProtocolHandler` must be configured with **`allowExtensions = true`** to permit negotiated RSV bits.

Sample HTTP/1.1 → WebSocket pipeline:

~~~text
[Socket/TLS]
      |
      v
HttpServerCodec
      |
      v
HttpObjectAggregator (bounded HTTP handshake body)
      |
      v
Origin/Auth/RateLimit HTTP guard (if present)
      |
      v
WebSocketServerCompressionHandler   <- negotiation
      |
      v
WebSocketServerProtocolHandler      <- Upgrade + WebSocket codec
      |
      v
WebSocketFrameAggregator            <- bounded fragmented message
      |
      v
BoundedWebSocketHandler             <- post-decode app payload
~~~

**Ordering matters:** the extension negotiation handler must see the HTTP Upgrade handshake at the right position. Never insert a `Deflater`/`Inflater` or `WebSocketDeflateDecoder` at an arbitrary spot expecting it to discover `Sec-WebSocket-Extensions` results automatically. Netty's handshaker/extension handler mutates the pipeline according to version and handshake outcome.

### Java 17: Starting a Server with permessage-deflate

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.codec.http.websocketx.extensions.compression.WebSocketServerCompressionHandler;

public final class CompressedWebSocketServer {
    private CompressedWebSocketServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel server = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.TCP_NODELAY, true)
                    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ChannelPipeline p = ch.pipeline();

                            // Demo ws:// loopback. For wss://, SslHandler
                            // must sit before the HTTP codec.
                            p.addLast("httpCodec",
                                    new HttpServerCodec(4096, 8192, 8192));
                            p.addLast("httpAggregate",
                                    new HttpObjectAggregator(8192));

                            // Production: place HTTP Origin/auth guard
                            // before accepting the 101 handshake.

                            p.addLast("compression",
                                    new WebSocketServerCompressionHandler());

                            p.addLast("wsProtocol",
                                    new WebSocketServerProtocolHandler(
                                            "/ws",
                                            null,        // No subprotocol selected
                                            true,        // allowExtensions
                                            16 * 1024)); // max frame payload

                            p.addLast("wsAggregate",
                                    new WebSocketFrameAggregator(
                                            64 * 1024)); // message cap

                            p.addLast("app",
                                    new BoundedWebSocketHandler());
                        }
                    })
                    .bind("127.0.0.1", 8080)
                    .sync() // Wait only on the startup thread.
                    .channel();

            System.out.println("ws://127.0.0.1:8080/ws");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

This demo binds strictly to **loopback**. It lacks authentication, per-principal quotas, global connection caps, compression-disable policies for sensitive routes, and workload circuit breakers. **Do not expose it publicly merely by changing bind to `0.0.0.0`.**

### allowExtensions=true Does Not Mean Compression Is Always Active

`allowExtensions=true` allows the protocol handler to process negotiated extensions. If the client **omits** a `permessage-deflate` offer, the connection still runs **uncompressed** WebSocket. If the client offers it yet the server declines, the response must omit the corresponding extension header.

`WebSocketServerCompressionHandler` handles offer/answer mechanics, while the application decides which endpoints enable compression. If a route carries sensitive data, **do not install the compression handler** on that route, or configure the pipeline/handshaker to reject offers. Merely "not calling Deflater in the business handler" does nothing when the codec compresses outbound WebSocket frames automatically.

### Watch Out for Library Versions and Constructors

Netty 4.x has multiple minor versions and constructor options for extension handlers/handshakers. Examples use common Netty 4.1 APIs. In real projects, verify the exact version, compression level/context takeover/window bits options, and behavior of server/client extension negotiators. Never add advanced parameters blindly just because they appear in the RFC if the underlying compressor does not support them.

## 11. Business Handler Bounding Decompressed Payloads

In the pipeline from Section 10, `BoundedWebSocketHandler` receives WebSocket frames after the appropriate extension codecs. Its goals are:

- **Never trust compressed wire size** as application size.
- Check `frame.content().readableBytes()` before decoding Strings or copying payloads.
- Permit only expected message types; do not assume every frame is JSON.
- Keep outbound queues within a budget rather than writing unboundedly.
- Never re-decompress a frame that already passed through the extension decoder.
- Release inbound references according to ownership.

This example caps business messages at 32 KiB and simplifies the response to an `ack:...` string; it **does not** place secrets inside responses. Never echo attacker data alongside secrets on a compression-enabled connection due to side-channel risk.

### 11.1. Per-Channel Outbound Budget

Netty's `WriteBufferWaterMark` signals Channel writability, yet the application should also maintain an explicit budget for **outbound data already created and awaiting completion**.

~~~java
final class PendingOutboundBudget {
    private final long maxPendingBytes;
    private long pendingBytes;

    PendingOutboundBudget(long maxPendingBytes) {
        if (maxPendingBytes <= 0) {
            throw new IllegalArgumentException("invalid outbound limit");
        }
        this.maxPendingBytes = maxPendingBytes;
    }

    // Calls run strictly on the same Channel EventLoop.
    boolean tryReserve(long bytes) {
        if (bytes < 0 || bytes > maxPendingBytes - pendingBytes) {
            return false;
        }
        pendingBytes += bytes;
        return true;
    }

    void release(long bytes) {
        if (bytes < 0 || bytes > pendingBytes) {
            throw new IllegalStateException("invalid budget release");
        }
        pendingBytes -= bytes;
    }

    long pendingBytes() {
        return pendingBytes;
    }
}
~~~

This counter tracks **application UTF-8 bytes submitted to the outbound pipeline whose futures have not yet completed**. It does not measure exact compressed bytes or bytes sitting in kernel sockets, nor does it replace `Channel.isWritable()` or a global memory quota. With concurrent writes, listeners must return budget exactly once even on write failures. If async tasks touch the budget from worker threads, dispatch to the EventLoop; this sample uses no atomics and is not thread-safe under arbitrary multi-thread access.

### 11.2. Bounded Session Handler

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;

import java.nio.charset.StandardCharsets;

public final class BoundedWebSocketHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private static final int MAX_APP_MESSAGE_BYTES = 32 * 1024;
    private final PendingOutboundBudget outbound =
            new PendingOutboundBudget(128 * 1024);

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            WebSocketFrame frame) {

        if (frame instanceof TextWebSocketFrame text) {
            // ByteBuf at the business handler is already decoded content
            // when an extension decoder ran upstream.
            int decodedBytes = text.content().readableBytes();

            if (decodedBytes > MAX_APP_MESSAGE_BYTES) {
                closeMessageTooBig(ctx);
                return;
            }

            // text.text() allocates a String; run only after size check.
            String reply = "ack:" + text.text();
            byte[] utf8 = reply.getBytes(StandardCharsets.UTF_8);

            if (!ctx.channel().isWritable()
                    || !outbound.tryReserve(utf8.length)) {
                closeSlowConsumer(ctx);
                return;
            }

            ByteBuf bytes = Unpooled.wrappedBuffer(utf8);
            TextWebSocketFrame response =
                    new TextWebSocketFrame(bytes);

            // Ownership of response/bytes moves to Netty outbound.
            ChannelFuture write = ctx.writeAndFlush(response);
            write.addListener(future -> {
                // Listener normally executes on the Channel EventLoop.
                outbound.release(utf8.length);

                if (!future.isSuccess()) {
                    ctx.close();
                }
            });
            return;
        }

        if (frame instanceof BinaryWebSocketFrame) {
            // This demo accepts text commands only.
            ctx.writeAndFlush(
                    new CloseWebSocketFrame(
                            1003, "unsupported data"))
                    .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        if (frame instanceof CloseWebSocketFrame) {
            // Usually WS protocol handler processes close ahead
            // of business handler; kept as a fallback.
            ctx.close();
            return;
        }

        // Ping/Pong are usually handled by WebSocketServerProtocolHandler
        // per config; do not reply a second time.
    }

    private static void closeMessageTooBig(
            ChannelHandlerContext ctx) {
        ctx.writeAndFlush(new CloseWebSocketFrame(
                1009, "message too big"))
                .addListener(ChannelFutureListener.CLOSE);
    }

    private static void closeSlowConsumer(
            ChannelHandlerContext ctx) {
        ctx.writeAndFlush(new CloseWebSocketFrame(
                1013, "server overloaded"))
                .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: classify decoder exceptions,
        // increment metrics, and use sampled logging.
        ctx.close();
    }
}
~~~

**Scope of this example:** this is an app-level guard; it does not enforce an inflated-byte limit **inside** `Inflater`. If the inflater allocates massive output before reaching the handler, checking `decodedBytes` here is **too late for peak memory**. Production defense requires choosing compression APIs/versions that bound decoding at the appropriate layer or disabling compression on endpoints unable to cap expansion.

### Ownership to Verify

- `SimpleChannelInboundHandler<WebSocketFrame>` auto-releases inbound frames after `channelRead0()` by default.
- Outbound `TextWebSocketFrame(bytes)` owns the `ByteBuf` and transfers it to the pipeline via `writeAndFlush`.
- Never call `bytes.release()` right after writing.
- The future listener in the example releases the **application byte budget**, **not** the outbound frame a second time.
- If constructing a response throws **before transferring ownership**, release the frame/`ByteBuf` and return the reservation; the demo assumes construction/write succeeds normally.
- `PendingOutboundBudget` measures only this producer branch; applications with multiple producers must share the same admission/session accounting.
- Even an outbound Close frame uses a small amount of memory; under severe overload you may need to close the Channel directly without queuing more data.

### Compression Should Not Create Unnecessary Extra Copies

If the application already holds a `ByteBuf`, avoid converting it to a `String`, back to `byte[]`, and into another `ByteBuf` unless the protocol truly demands it. Every copy adds to peak memory. For binary messages, prefer schema parsers reading `ByteBuf` directly under quotas, while obeying reference counting and never holding unretained slices across executors.

## 12. Fragmentation, Aggregator, and Post-Inflate Limits

A message may involve:

- A compressed Text frame.
- A compressed Binary frame.
- Multiple continuation frames of the same message.
- Interleaved Ping/Pong between data fragments.
- Inflate output many times larger than the wire payload.

Desired order of responsibilities:

~~~text
TCP + (TLS if WSS)
   |
   v
WebSocketFrameDecoder (masking, RSV/opcode, frame size)
   |
   v
Negotiated permessage-deflate decoder
   |
   v
WebSocketFrameAggregator (decoded message length cap)
   |
   v
BoundedWebSocketHandler (application decoded size cap)
~~~

This is a **logical order**, not a claim about exact Netty handler names. `WebSocketServerCompressionHandler` may insert/swap handlers automatically during upgrade. Inspect `ctx.pipeline().names()` after `HandshakeComplete` and test with **real compressed payloads** to confirm what flows into the aggregator.

### Why Is Testing Fragmented Compressed Messages Harder Than Uncompressed Ones?

The WebSocket frame decoder sees only fragments and RSV bits. The decompressor must maintain message context across fragments, know when a message ends, distinguish control frames, and not confuse a frame boundary with the end of the compressed message. `WebSocketFrameAggregator` combines messages per WebSocket semantics, yet **does not** replace DEFLATE codec functionality.

Never instantiate `new Inflater()` per continuation frame, and never sum `frame.content().readableBytes()` ahead of the inflater and call that the decoded message length.

### Limits That Must Work Together

~~~text
Wire frame limit             <= 16 KiB     (demo)
Aggregated decoded message   <= 64 KiB     (demo)
Application accepted message <= 32 KiB     (demo)
Per-session pending outbound <= 128 KiB    (demo)
Global active connections    <= per resource budget
Global direct/RSS memory     <= per container budget
~~~

Numbers are **demo-only**, not universal safe defaults. For post-inflate payloads, prove which limit executes **before** huge allocations; without that guarantee, an endpoint risks memory exhaustion even if the business handler returns 1009.

## 13. Context Takeover and Channel Lifecycle

A long-lived WebSocket connection can carry equally long-lived compressor/decompressor state. With context takeover negotiated, the codec preserves history from one message to the next; when disabled, the codec resets history between messages per contract. **Both modes still require cleanup when the Channel closes.**

~~~text
Channel active
    |
    v
HTTP Upgrade + extension negotiation
    |
    v
Install extension encoder/decoder
    |
    v
Messages #1 .. #N
    |
    +-- context/history (per negotiation)
    +-- pending outbound ByteBuf
    +-- fragmented inbound state
    |
    v
Close handshake / Channel inactive
    |
    v
Remove/close handlers, release buffers,
cancel business tasks, release connection quota
~~~

Never keep `WebSocketFrame` or `ByteBuf` in a singleton cache after the Channel closes. If an executor handles inbound data, copy DTOs or `retain()` and release on every path. Compression codecs may release native resources on handler removal/Channel close depending on implementation; verify through memory measurements rather than relying on GC promptly.

### Avoid Sharing Compression State Across Users

Never create a singleton `Deflater` shared across Channels to "save memory." DEFLATE contexts are stateful, often not thread-safe, and would mix data across security principals. Netty's extension handler scopes state per negotiated connection; never bypass it with an uncontrolled shared mutable compressor.

In multi-tenant WebSockets, avoid compressing sensitive data from two users within the same compression history. Tenant/connection isolation matters for both correctness and side channels.

## 14. Reducing CPU and Peak Memory with Conditional Policies

Effective practices:

1. **Do not compress already-compressed payloads** like JPEG/MP4/ZIP.
2. **Do not compress very short messages** when overhead exceeds savings.
3. **Disable compression on sensitive endpoints**, especially where responses mix secrets and attacker-controlled data.
4. **Consider no-context-takeover** on channels with many long-lived connections if compression ratio remains adequate.
5. **Limit the number of active sockets**, not only messages/s.
6. **Measure peak inflated bytes and queue memory**, not just compressed outbound bandwidth.
7. **Smooth fan-out bursts** to thousands of clients via bounded batching or coalescing.
8. **Allocate outbound messages only when the producer is allowed to emit more.**
9. **Never compress the same message twice** at both the business layer and WebSocket extension layer.
10. **Pick compression levels via benchmarks**, never assuming max level is optimal.

### Simple Decision Table

| Measured condition | Adjustment direction |
|---|---|
| High EventLoop CPU, plenty of bandwidth | Disable compression or lower compression level |
| Congested bandwidth, spare CPU/RSS | Try enabling compression on repetitive messages, measure p99 |
| RSS climbs sharply with connection count | Disable context takeover or disable compression on appropriate tiers |
| Low compression ratio | Disable compression for that payload type |
| GC/direct memory spikes during bursts | Bound in-flight/queued payloads, measure inflater allocations |
| Messages mix secrets with external input | Disable compression on that data path |
| Diverse client versions | Support no-extension fallback, test negotiation matrix |
| Handler blocks EventLoop compressing large data | Cap payload, cut CPU work, or redesign architecture |

Netty extension negotiation is tied primarily to the **connection handshake**. Flipping a feature flag in the server **does not dynamically change extensions on existing WebSocket connections**. When rolling out a new compression policy, apply it to new connections or perform controlled drain/close on older ones.

### Note on Per-Message Size Thresholds

A threshold such as "compress only payloads larger than X bytes" can reduce overhead. However, configuring per-message thresholds depends on your Netty codec/version and how the negotiated encoder operates. Do not bolt on a second handler to enforce thresholds without preserving `RSV1`/context takeover semantics. For complex rules, consider per-endpoint policies or custom codecs thoroughly tested for RFC 7692 compatibility.

## 15. Observing Memory and Performance in Real Environments

Measuring network bytes alone is insufficient. Compare at least three setups:

- **A:** compression disabled.
- **B:** compression enabled, context takeover as negotiated.
- **C:** compression enabled, no-context-takeover in the relevant direction(s).

Hold connection count, message mix, payload entropy, RTT, bandwidth, allocator config, TLS, and CPU limits constant. Run long enough for contexts, pools, and GC to stabilize.

| Suggested metric | Type | Meaning |
|---|---|---|
| `ws_active_connections` | Gauge | Live WebSocket Channels |
| `ws_compression_negotiated_total{mode}` | Counter | Handshakes enabling/disabling `permessage-deflate` |
| `ws_inbound_wire_payload_bytes_total` | Counter | Post-framing/pre-inflate bytes per actual instrumentation |
| `ws_inbound_decoded_bytes_total` | Counter | Post-decompression bytes |
| `ws_outbound_app_bytes_total` | Counter | Application bytes generated before compression |
| `ws_outbound_wire_payload_bytes_total` | Counter | Post-encoder bytes per instrumentation |
| `ws_compression_ratio` | Derived | App bytes / compressed payload bytes in same scope |
| `ws_inflate_duration_seconds` | Histogram | Decompression duration |
| `ws_deflate_duration_seconds` | Histogram | Compression duration |
| `ws_inflate_rejected_total{reason}` | Counter | Size, time/CPU budget, invalid stream |
| `ws_pending_outbound_bytes` | Gauge | App/Netty queues measured separately |
| `ws_eventloop_lag_seconds` | Gauge/histogram | EventLoop scheduling delay |
| `ws_messages_inflight` | Gauge | Messages still in progress |
| `ws_compression_errors_total{reason}` | Counter | Codec/protocol errors |
| `jvm_memory_used_bytes` | Gauge | Heap, non-heap per exporter |
| `netty_allocator_used_direct_bytes` | Gauge/estimate | Direct buffer usage if supported by metrics |
| `process_resident_memory_bytes` | Gauge | Actual RSS in OS/container |

Never use raw `sessionId`, user IDs, IPs, or WebSocket URIs containing personal data as unbounded metric labels. Keep `reason`/`mode` labels finite. For user-specific diagnostics, use sampled structured logs/traces with access control.

### Measure Properly Before and After the Codec

To compute compression ratios, instrument both sides of the **actual compression encoder/decoder**. Placing a handler only on the business side sees inbound data already inflated and outbound data not yet deflated. Counting `frame.content().readableBytes()` there does not tell you how many bytes hit the wire.

~~~text
Inbound:
  HTTP/TCP wire bytes
        |
        v
  WS frame decoding (compressed bytes)
        |
        v
  Deflate extension decoding
        |
        v
  Business handler (expanded bytes)

Outbound:
  Business handler (uncompressed payload)
        |
        v
  Deflate extension encoding
        |
        v
  WS framing + TLS + TCP bytes
~~~

Network interface bytes also include HTTP/WS/TCP/TLS overhead; never compare raw NIC bytes to plaintext payloads and call that the `permessage-deflate` ratio. Align your measurement scopes.

### Testing the Capacity Model

Hypothetical measured figures for 10,000 connections:

| Mode | Extra memory/connection | Estimated total extra memory |
|---|---|---|
| Uncompressed | 0 KiB baseline | 0 |
| No-context takeover | 40 KiB | Roughly 391 MiB |
| Context takeover | 120 KiB | Roughly 1.14 GiB |

These **are not real benchmarks**. They illustrate multiplying per-connection cost to size capacity; Netty/zlib/allocators may behave very differently. If compression trims bandwidth by 5% while adding GiBs of RSS on a RAM-constrained host, enabling it globally may be a poor trade.

### Leak Detector and Native Memory

Netty's `ResourceLeakDetector` helps catch unreleased `ByteBuf`s. Pick an appropriate sampling level for test/staging rather than running the heaviest check forever under high production load. However, **zero leak warnings does not prove there is no memory pressure**: memory can be legitimately retained inside queues, compressor contexts, session state, or allocator pools.

Inspect JVM heap metrics, allocator metrics, RSS/container working set, EventLoop lag, and Channel counts together. Especially compare memory **after closing all WebSocket connections**, giving GC/allocators a chance to reclaim, and separate pool reuse from live retained objects.

## 16. Testing Handlers with EmbeddedChannel: ByteBuf and Quotas

`EmbeddedChannel` is well suited for testing business handler logic receiving **already-decompressed** `WebSocketFrame`s. It does not prove RFC 7692 handshake/codec wire compression unless you also install the extension codecs and simulate the handshake.

### 16.1. Valid Text Message Produces Ack and Releases Inbound

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BoundedWebSocketHandlerTest {

    @Test
    void textMessageReceivesAckAndReleasesInbound() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new BoundedWebSocketHandler());

        TextWebSocketFrame inbound = new TextWebSocketFrame("ping");
        try {
            channel.writeInbound(inbound);

            TextWebSocketFrame outbound = channel.readOutbound();
            assertNotNull(outbound);

            try {
                assertEquals("ack:ping", outbound.text());
            } finally {
                outbound.release();
            }

            assertEquals(0, inbound.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void pendingBudgetMustNotExceedLimit() {
        PendingOutboundBudget budget =
                new PendingOutboundBudget(100);

        assertTrue(budget.tryReserve(80));
        assertFalse(budget.tryReserve(21));
        assertEquals(80L, budget.pendingBytes());

        budget.release(80);
        assertEquals(0L, budget.pendingBytes());
        assertTrue(budget.tryReserve(100));
    }
}
~~~

This test has no compressor, so outbound `TextWebSocketFrame` remains an object frame. In the production pipeline, once outbound traverses the extension encoder and WebSocket frame encoder, it becomes compressed/framed wire bytes per protocol.

### 16.2. Oversized Decoded Payload Is Rejected

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BoundedWebSocketSizeTest {

    @Test
    void expandedMessageOver32KiBIsRejected() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new BoundedWebSocketHandler());

        TextWebSocketFrame oversized =
                new TextWebSocketFrame("x".repeat(32 * 1024 + 1));

        try {
            channel.writeInbound(oversized);

            CloseWebSocketFrame closeFrame = channel.readOutbound();
            assertNotNull(closeFrame);

            try {
                assertEquals(1009, closeFrame.statusCode());
            } finally {
                closeFrame.release();
            }

            assertEquals(0, oversized.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

With `CloseWebSocketFrame`, the listener may close `EmbeddedChannel` right after flushing; the test must still release the read outbound object. If your actual implementation/version completes closure in a different order, adjust assertions to observed close-future behavior; never treat post-close Channel active state as the size-guard invariant.

### 16.3. Fragmented Messages Are Assembled Before the Handler

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class BoundedWebSocketFragmentTest {

    @Test
    void aggregatorCombinesFragmentsBeforeBusinessHandler() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new WebSocketFrameAggregator(64 * 1024),
                new BoundedWebSocketHandler());

        try {
            channel.writeInbound(new TextWebSocketFrame(
                    false, 0, Unpooled.copiedBuffer(
                            "ab", StandardCharsets.UTF_8)));

            assertNull(channel.readOutbound());

            channel.writeInbound(new ContinuationWebSocketFrame(
                    true, 0, Unpooled.copiedBuffer(
                            "cd", StandardCharsets.UTF_8)));

            TextWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);

            try {
                assertEquals("ack:abcd", response.text());
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies message aggregation of WebSocket frames delivered by the decoder. It **does not** execute `permessage-deflate`. When testing compressed fragments, run proper extension negotiation, `RSV1` bits, and RFC-compliant compressed payloads rather than flipping `RSV1` manually on plaintext frames.

## 17. Integration Testing: Verifying Real Negotiation and Inflate

To prove the pipeline supports `permessage-deflate` accurately, add HTTP handshake/wire-level tests with a **Netty client and server or compatible WebSocket client**:

1. Start the loopback server with `WebSocketServerCompressionHandler` ahead of `WebSocketServerProtocolHandler`.
2. Client sends a WebSocket HTTP/1.1 Upgrade request with `Sec-WebSocket-Extensions: permessage-deflate`.
3. Verify the `101` response carries a valid extension header, or omits it if the server declined.
4. Send a repetitive text message and verify end-to-end content after decompression matches the original.
5. Observe `RSV1` and wire payload at a probe **before the extension decoder**, not inside the business handler.
6. Send multiple consecutive messages with/without context takeover per negotiation; verify the decoder resets cleanly.
7. Send a compressed message fragmented across multiple frames with an interleaved Ping; verify final content.
8. Send a control frame with invalid `RSV1`; verify the parser closes the connection per protocol.
9. Send a frame with `RSV1=1` **when no extension was negotiated**; verify it is not decoded as a valid message.
10. Send a tiny compressed message whose inflated output exceeds the quota; verify resource budgets and close policies trigger.
11. Send malformed/truncated DEFLATE payloads; verify no leaks or unbounded CPU.
12. Disconnect a client mid-compressed-fragments; verify zero retained `ByteBuf`s, tasks, or session state remain after close.
13. Test over both `ws://` and `wss://`/ALPN matching your topology.
14. Send inbound bursts from many clients and measure EventLoop lag, RSS, and outbound queue bytes.

### Client Pipeline with Compression

Netty offers `WebSocketClientCompressionHandler` for clients, typically wired alongside the HTTP codec, aggregator, and WebSocket client handshaker/protocol handler:

~~~java
// PSEUDO-WIRING: snippet illustrating handler ordering.
// Still requires handshaker URI, ChannelInitializer,
// TLS (if wss://), and client application handler.

pipeline.addLast("httpClientCodec", new HttpClientCodec());
pipeline.addLast("httpAggregate", new HttpObjectAggregator(8192));

pipeline.addLast("compression",
        WebSocketClientCompressionHandler.INSTANCE);

pipeline.addLast("wsClientProtocol",
        new WebSocketClientProtocolHandler(handshaker));

pipeline.addLast("app", new ClientWebSocketHandler());
~~~

`WebSocketClientCompressionHandler` builds offers and manages negotiated extensions per Netty's API. Do not simultaneously install a manual `PerMessageDeflateEncoder` when the compression handler already owns extensions, unless designing a custom handshake/codec with explicit responsibilities.

**Tests must assert the selected response extension**, not merely that the client sent an offer. When the server ignores the offer, the connection stays valid WebSocket yet must never emit `RSV1=1`.

### Inspecting Handler Order After Handshake

In tests, print `ctx.pipeline().names()` before the handshake, inside the success event, and after the handshake:

~~~java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object event) throws Exception {

    if (event instanceof
            WebSocketServerProtocolHandler.HandshakeComplete) {

        // Use in tests only to see where extension handlers/WS codecs
        // actually sit on your running Netty version.
        System.out.println(ctx.pipeline().names());
    }

    ctx.fireUserEventTriggered(event);
}
~~~

`names()` shows only handler ordering, not whether frames were compressed properly or whether the extension decoder bounds output before allocation. Combine it with wire-level tests and real resource measurements.

### A Compact Test Matrix That Catches Real Bugs

| Case | What to verify |
|---|---|
| Client offers no compression | No extension, frames do not set `RSV1` |
| Client offers valid extension and server accepts | Valid extension response, payload decoded |
| Client offers unsupported parameters | Server selects valid subset or declines negotiation |
| `server_no_context_takeover` negotiated | Encoder does not reuse history across messages per contract |
| `client_no_context_takeover` negotiated | Server decoder accepts client context resets properly |
| Fragmented compressed text | Only first data frame sets `RSV1`; content reassembled cleanly |
| Ping interleaved in compressed fragments | Control frame valid and uncompressed |
| Invalid `RSV1` without negotiation | Protocol error/close |
| Invalid DEFLATE stream | EventLoop does not crash, buffers cleaned up |
| High compression ratio | Bounded at the right memory/decoded-size layer |
| Short high-frequency messages | Measure CPU/latency rather than assuming compression helps |
| Channel closes mid-message | No retained codec state or `ByteBuf` references |
| 10k concurrent connections | RSS/direct/native/GC near budget, no abnormal degradation |

## 18. Slow Clients, Fan-Out, and Outbound Compression

A WebSocket server often broadcasts the same message to many listeners. Even with identical original payloads, each connection may have negotiated:

- Compression on or off.
- Context takeover or no-context.
- Different window bits/compression parameters.
- Different subprotocols.
- Different message ordering/context histories.

Never compress a payload once and blast the raw compressed bytes to every Channel without accounting for each extension encoder's state. **Context takeover creates a dependency on a single connection's message history**, so compressed bytes from Channel A are not valid on Channel B by default.

~~~text
Business broadcast event
           |
           v
    Immutable data / DTO
           |
     +-----+------+----------------+
     |            |                |
     v            v                v
 Session A      Session B        Session C
 compress on    compress off     compress on
 context A      plain WS         context C
     |            |                |
     v            v                v
 Own bounded outbound queues & Channel futures
~~~

### Ownership During Fan-Out

- Never write the exact same mutable `ByteBuf` to multiple Channels and release arbitrarily.
- If sharing a payload, use `retainedDuplicate()`/`retainedSlice()` or copies by design, with one clear owner per reference.
- When one Channel is unwritable, do not hold messages forever for that Channel simply because other Channels read fast.
- Per-session pending queues must bound both count **and** bytes.
- When clients disconnect, cancel subscriptions/callbacks and release queued messages.
- Never run an unbounded compression loop over thousands of Channels in a single EventLoop turn; batch within a quota.

**A completed write future does not prove the peer consumed the message at the application layer.** It signals Netty outbound processing; if reliable application delivery is required, add ACKs/message IDs at the business layer.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Enabling `allowExtensions=true` without checking offer/answer | Assuming every connection is compressed | Inspect negotiated `Sec-WebSocket-Extensions` |
| Adding compression handler after handshake finishes | No valid negotiation happens | Install handler ahead of WebSocket protocol handler |
| Running raw gzip for `permessage-deflate` | Incompatible wire format | Use Netty's RFC 7692 extension codec |
| Compressing Ping/Pong/Close | Invalid control frames | Compress data messages only per extension |
| Setting `RSV1` on continuation frames | Protocol error | Set `RSV1` on first data frame only per rule |
| Setting `RSV1` when peer did not negotiate | Peer must reject frame | Use extensions only after negotiation |
| Trusting `maxFramePayloadLength` to protect decoded bytes | Inflate bombs slip through | Bound expansion in decoder and after inflate |
| Sharing context takeover across users/sessions | Data leakage and unisolated state | Per-connection codec, separate security boundaries |
| Assuming no-context takeover eliminates all side channels | Information can still leak within one message via size | Isolate secrets/attacker data or disable compression |
| Treating 32 KiB as fixed total memory/connection | Wrong RAM estimates | Benchmark heap/direct/native + allocator pools |
| Measuring only `ByteBuf` direct memory | Misses zlib native state and app heap | Measure RSS, heap, direct, CPU |
| Enabling max compression level on EventLoop | CPU spikes, EventLoop stalls | Benchmark levels/thresholds, reduce CPU |
| Queuing messages unboundedly waiting for writable | Memory grows despite compression | Bounded producers/backpressure |
| Compressing already-compressed media | Burns CPU for little gain | Disable compression for matching MIME/types |
| Echoing user text next to auth tokens in same context | Compression side channel | Do not compress sensitive data or isolate it |
| Forgetting to release retained buffers on executor reject | `ByteBuf` leak | Clean up on all branches |
| Testing only with plain `WebSocketFrame`s | Misses RFC negotiation/RSV1/DEFLATE | Run integration/wire tests |
| Reusing one compressed payload across sessions with private contexts | Decoder history mismatch | Per-session compression or stateless format |
| Treating HTTP 101 as authentication | Skips business authorization | Enforce AuthN/AuthZ and separate quotas |
| Raising outgoing compression without measuring p99 | Higher latency and memory | Canary/benchmark under real workloads |

## 20. Case Study: Gateway with 30,000 WebSocket Connections

An IoT gateway uses WebSockets to push 60-byte telemetry 5 times/second from devices. Previously, the server did not compress. A deployment enabled `permessage-deflate` for all connections because bandwidth dashboards showed sizable outbound traffic.

One week later, operators observed:

- Pod RSS grew nearly linearly with WebSocket connection count.
- EventLoop p99 latency climbed even though inbound business traffic had not changed.
- Average compression ratio was lower than expected because messages were tiny.
- When client networks slowed, queued outbound frames kept climbing.
- After a client reconnect storm, CPU spent on handshakes/codec state surged.

### Diagnosis

1. **Per-connection context:** many Channels held compressor/decompressor state for their entire lifetime.
2. **Small message size:** overhead and CPU cost outweighed bandwidth savings.
3. **No outbound quota:** compressing bytes smaller did not stop business logic from generating huge queues of pending frames.
4. **Flawed ratio tracking:** measuring bytes after the business handler missed true wire bytes.
5. **No canary:** rolling out across 30,000 Channels at once obscured the link to the new version/config.

### Remediation Plan

- Keep Group A uncompressed as a baseline.
- Move Group B to compression with no-context-takeover to measure memory/ratio.
- Measure raw payloads, wire bytes, zlib/allocator memory, RSS, CPU, and latency.
- Add per-session pending byte caps and a global outbound budget.
- Coalesce telemetry events on slow clients per policy instead of queuing infinitely.
- Reduce message rate and consider batching multiple samples into one message if latency permits.
- Skip compressing short/high-entropy messages where codec policies support it, or disable compression on that endpoint.
- Separate streams containing credentials/private data from message compression.
- Apply policy changes only to new connections, draining older ones smoothly.
- Add regression tests for negotiation, malformed compressed payloads, fragmented messages, and memory leaks into CI.

**Lesson:** the highest compression ratio rarely yields the most stable service. On workloads with tens of thousands of long-lived connections, **per-connection memory and per-message CPU** usually determine capacity far more than a few percent of saved bandwidth.

## 21. Pre-Enablement Checklist for WebSocket Compression

- Have you confirmed the endpoint uses `permessage-deflate`, not custom gzip/ZIP?
- Does the server return `Sec-WebSocket-Extensions` only on valid client offers?
- Is `WebSocketServerCompressionHandler` placed in the right order with `allowExtensions=true`?
- Is there an uncompressed fallback when the client omits the offer or the server declines?
- Have you chosen server/client context-takeover policies explicitly per direction?
- Do you understand that `window bits` does not equal total memory footprint?
- Are `RSV1`, continuation, and control-frame rules verified?
- Are both max compressed frame payload and **max expanded message** enforced?
- Are peak allocations **during** decompression protected, not only post-decode?
- Are max message rate, concurrent inflations, and in-flight business work bounded?
- Are outbound queues bounded by both message count and bytes?
- Have already-compressed payloads (images/video/ZIP) been accounted for?
- Have side-channel risks been evaluated when mixing secrets and attacker-controlled data?
- Have you avoided running heavy CPU compression on a single EventLoop?
- Is `ByteBuf` reference counting accurate across inbound, outbound, fan-out, and async?
- Are codecs, sessions, and queued messages cleaned up on Channel close?
- Are heap, direct/native, RSS, allocator pools, and EventLoop p99 measured?
- Is compression ratio measured with instrumentation on both sides of the codec?
- Are handshake offers/answers, `RSV1`, compressed fragments, and malformed DEFLATE tested?
- Have peak connections, bursts, and slow clients been stress-tested?
- Is there a canary/rollback plan separating new config from old connections?
- Are Origin/authentication, authorization, TLS, and rate limits enforced?
- Are compression policies isolated by endpoint or security boundary?
- Is returning `1009`/close specified when size policies are breached?
- Has your exact Netty minor version been verified before using advanced parameters?

### Self-Check Questions

1. **When is `permessage-deflate` negotiated?** During the HTTP/1.1 WebSocket Upgrade handshake via `Sec-WebSocket-Extensions`.
2. **If the client does not offer compression, can the server send `RSV1=1` anyway?** No.
3. **Is WebSocket compression gzip or ZIP?** No; RFC 7692 defines a distinct DEFLATE message extension.
4. **What is the difference between a frame and a message?** One message can span multiple frames; compression applies at message semantics.
5. **Where does `RSV1` normally appear in a compressed fragmented message?** On the first data frame, not re-set on continuations.
6. **Are Ping/Pong/Close control frames compressed by `permessage-deflate`?** No.
7. **What does context takeover mean?** The compressor/decompressor may preserve history across messages in the same direction.
8. **Which direction does `server_no_context_takeover` affect?** Server → client.
9. **Which direction does `client_no_context_takeover` affect?** Client → server.
10. **Does no-context make compression memory zero?** No; codecs still need working buffers/state.
11. **Why is a 32 KiB window not the real memory per connection?** Tables, native codec state, buffers, queues, and allocator overhead add up.
12. **Why can a 4 KiB frame still cause huge memory pressure?** It can decompress into a massive message.
13. **Does `maxFramePayloadLength` block all decompression bombs?** No.
14. **What does `WebSocketFrameAggregator` help with, and what are its limits?** It caps the assembled message it receives, though allocation can already happen upstream if the inflater expands output.
15. **Does enabling compression always improve p99 latency?** No; compression/decompression CPU can stall the EventLoop.
16. **Does compression replace TLS?** No.
17. **Does TLS automatically block side channels from compressed payload sizes?** Not under all threat models.
18. **When using `SimpleChannelInboundHandler<WebSocketFrame>`, is the inbound frame auto-released?** Yes, by default.
19. **Why does the write future listener release the budget rather than releasing the outbound frame again?** Frame ownership was already transferred to Netty outbound.
20. **When a client is not writable, should you keep queuing messages forever?** No; bounded queues and slow-client policies are required.
21. **Can you send a compressed byte array built with context A onto Channel B?** Not blindly; histories/negotiated parameters can differ.
22. **Is measuring `frame.content().readableBytes()` in the business handler wire size or decoded size?** Usually decoded size if the decompressor already ran upstream.
23. **Do handler unit tests with plain `WebSocketFrame`s prove compression protocol compliance?** No; negotiated wire-level tests are needed.
24. **When changing compression policy, do already-open connections renegotiate automatically?** No; extensions are tied to that connection's handshake.
25. **Why measure RSS beyond heap?** Compressor/TLS/direct/native memory may not show up in `-Xmx`.
26. **When should compression be turned off?** Short/already-compressed payloads, CPU-bound workloads, massive connection counts, or unacceptable side-channel risks.

**Takeaway:** `permessage-deflate` can save bandwidth, yet each WebSocket connection adds CPU, codec state, and buffers—especially when context takeover persists for long sessions. Compression negotiation governs `RSV1` handling and compression directions; never use the extension without mutual agreement. **A compressed frame limit does not replace a decompressed message limit**, and neither replaces global memory/CPU/queue quotas. In Netty 4.x, coordinate `WebSocketServerCompressionHandler` with `WebSocketServerProtocolHandler`, manage `ByteBuf` ownership accurately, measure heap/direct/native/RSS, guard against compression bombs and side channels, and test both `EmbeddedChannel` and real wire-level handshakes.
