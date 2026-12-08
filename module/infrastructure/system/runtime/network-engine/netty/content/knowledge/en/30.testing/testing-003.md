# Writing Outbound Data and Verifying Encoded Bytes

## 1. Why verify bytes on the wire?

In Netty, applications usually write a domain-meaningful object such as a `String`, command, or DTO:

```java
ctx.writeAndFlush("PING");
```

A `String` object is not yet the data sent by a TCP socket. Outbound handlers in `ChannelPipeline` may convert it into a `ByteBuf`, prepend a length header, encode the protocol structure, and pass the data down to the transport. A small mismatch in encoder order, charset, length field, or write call site can prevent client and server from understanding the same message even when application logs look completely normal.

Therefore, outbound testing must verify the **actual bytes produced by the pipeline**. For a protocol with a 4-byte big-endian length frame, the request `PING` must be encoded as:

```text
00 00 00 04 50 49 4E 47
| length  |  P  I  N  G
```

The `00 00 00 04` part is the 4-byte payload length; `50 49 4E 47` is the ASCII/UTF-8 representation of `PING`. Checking the object before the encoder only verifies application content. Checking the `ByteBuf` after the encoder verifies the wire format at the codec layer.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, this lesson helps you understand outbound traversal, organizing encoders in the pipeline, checking bytes with `EmbeddedChannel`, managing reference counts when reading output, and distinguishing protocol encoding from TLS cryptographic encryption.

## 2. Outbound events traverse the pipeline in reverse

Inbound events flow from head to tail; outbound operations such as `write`, `flush`, `bind`, `connect`, and `close` flow in the opposite direction, from tail to head. Hence, the order in which handlers are added directly affects data type conversions.

Example pipeline:

```java
ChannelPipeline p = ch.pipeline();
p.addLast("lengthPrepender", new LengthFieldPrepender(4));
p.addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
```

When `BusinessHandler` calls `ctx.writeAndFlush("PING")`, the outbound operation travels from the business handler's context toward the head of the pipeline:

1. `StringEncoder` receives `String` and converts it into a UTF-8 `ByteBuf`.
2. `LengthFieldPrepender` receives the `ByteBuf` and prepends a 4-byte length.
3. The transport receives the framed `ByteBuf` to write to the socket.

```mermaid
flowchart RL
    A["BusinessHandler<br/>String: PING"] --> B["StringEncoder<br/>String → ByteBuf"]
    B --> C["LengthFieldPrepender<br/>prepend 4-byte length"]
    C --> D["Transport / socket<br/>ByteBuf"]
```

The diagram shows outbound processing from right to left in the logical pipeline; the actual call order is `BusinessHandler` → `StringEncoder` → `LengthFieldPrepender` → transport.

If you swap the two encoders:

```java
p.addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("lengthPrepender", new LengthFieldPrepender(4));
```

then outbound traversal hits `LengthFieldPrepender` before `StringEncoder` converts `String` to `ByteBuf`. The framing handler expects `ByteBuf` data, so the pipeline cannot process the input type properly. When testing, verify **the message type at each boundary**, not just the handler name order.

Another detail: `ctx.write(msg)` starts searching for outbound handlers **preceding the current context**; `ctx.channel().write(msg)` starts from the tail of the pipeline. When a handler wants to send a response through the pipeline, `ctx.writeAndFlush(...)` usually avoids looping back into the current handler. Understand context positioning so you do not accidentally create an outbound loop.

## 3. Encoding vs. encryption

Both concepts are sometimes loosely called "encoding/encryption", yet their purposes and testing approaches differ:

| Operation | Netty example | Outcome |
| --- | --- | --- |
| Character encoding | `StringEncoder(UTF_8)` | Converts characters into bytes using a charset |
| Serialization/protocol encoding | `LengthFieldPrepender`, `MessageToByteEncoder` | Converts messages into byte frames per wire format |
| Compression | `JdkZlibEncoder`, `ZlibEncoder` | Transforms payload using a compression algorithm |
| Cryptographic encryption | `SslHandler` | Encrypts TLS records and protects integrity/authenticity per TLS config |

`StringEncoder` does not keep content secret. `LengthFieldPrepender` does not protect against eavesdropping or tampering. If the pipeline includes TLS, outbound messages are encoded and framed first, and then `SslHandler` encrypts the data into TLS records.

Example TLS pipeline:

```java
ChannelPipeline p = ch.pipeline();
p.addLast("ssl", sslHandler);
p.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(64 * 1024, 0, 4, 0, 4));
p.addLast("stringDecoder", new StringDecoder(StandardCharsets.UTF_8));
p.addLast("lengthPrepender", new LengthFieldPrepender(4));
p.addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
```

Inbound: TLS decrypts first, then the decoder splits frames and converts bytes to `String`. Outbound: the business handler writes a `String`, the encoder converts it to bytes, the prepender adds the length, and finally `SslHandler` encrypts it into TLS records before sending.

When testing codecs, verify bytes **before TLS** because that is the application protocol's wire format. TLS ciphertext depends on the session, nonce/IV, keys, and record splitting; never compare ciphertext against a fixed hex string. TLS testing should verify handshakes, certificate validation, and decryption round-trips at the peer.

## 4. Testing exact bytes with EmbeddedChannel

`EmbeddedChannel` runs the pipeline in memory without opening a TCP socket. It is the right tool for verifying encoders, outbound handlers, pipeline order, and `ByteBuf` contents.

A JUnit 5 test:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class OutboundEncodingTest {
    @Test
    void writesLengthPrefixedPingBytes() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8)
        );

        try {
            assertTrue(channel.writeOutbound("PING"));

            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);
            try {
                assertEquals(8, encoded.readableBytes());
                assertEquals("0000000450494e47", ByteBufUtil.hexDump(encoded));
            } finally {
                encoded.release();
            }

            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Why does the test declare `LengthFieldPrepender` before `StringEncoder`? Because outbound traversal runs in reverse: `StringEncoder` is called first to produce a `ByteBuf`, and then `LengthFieldPrepender` can prepend the length. `channel.writeOutbound("PING")` sends the message through the outbound pipeline and flushes it; `readOutbound()` retrieves the resulting `ByteBuf`.

`ByteBufUtil.hexDump(encoded)` reads readable contents without advancing `readerIndex`. Once done reading, the test must `release()` the buffer. `finishAndReleaseAll()` frees messages remaining in `EmbeddedChannel` queues; it does not replace the responsibility to release a buffer already taken out of the queue.

## 5. Testing UTF-8 and multi-byte cases

Do not test ASCII only. ASCII often shares the same byte representation across many charsets, so a misconfiguration can go unnoticed. For example, `Xin chào` takes 9 UTF-8 bytes:

```text
58 69 6E 20 63 68 C3 A0 6F
```

You can expand the test to confirm the encoder uses UTF-8 properly:

```java
@Test
void writesUtf8BytesAndCorrectLength() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldPrepender(4),
        new StringEncoder(StandardCharsets.UTF_8)
    );

    try {
        assertTrue(channel.writeOutbound("Xin chào"));
        ByteBuf encoded = channel.readOutbound();
        assertNotNull(encoded);
        try {
            assertEquals(13, encoded.readableBytes());
            assertEquals(
                "0000000958696e206368c3a06f",
                ByteBufUtil.hexDump(encoded)
            );
        } finally {
            encoded.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

The output consists of the 4-byte length `00000009` and 9 bytes of payload. This test catches bugs such as using the machine's default charset, computing length by Java character count instead of byte count, or an encoder accidentally normalizing content.

For protocols with 2-byte, 3-byte, or 4-byte length field limits, test boundaries: empty payload if allowed, maximum payload, oversized payload, multi-byte characters, and byte-based length calculations. Do not compute length with `String.length()` when the wire format specifies UTF-8 byte count; use `getBytes(UTF_8).length` or let the encoder compute it from the `ByteBuf`.

## 6. Testing a custom encoder with MessageToByteEncoder

When a protocol includes a magic number, version, flags, or checksum, you can write a `MessageToByteEncoder<T>` to control the output bytes. For example, a command with this structure:

```text
magic: 2 bytes (CA FE)
version: 1 byte (01)
payloadLength: 2 bytes unsigned, big-endian
payload: UTF-8
```

Encoder:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;

import java.nio.charset.StandardCharsets;

final class Command {
    private final String value;

    Command(String value) {
        this.value = value;
    }

    String value() {
        return value;
    }
}

final class CommandEncoder extends MessageToByteEncoder<Command> {
    @Override
    protected void encode(
            ChannelHandlerContext ctx, Command command, ByteBuf out) {
        byte[] payload = command.value().getBytes(StandardCharsets.UTF_8);
        if (payload.length > 0xFFFF) {
            throw new IllegalArgumentException("Payload exceeds uint16");
        }

        out.writeShort(0xCAFE);
        out.writeByte(1);
        out.writeShort(payload.length);
        out.writeBytes(payload);
    }
}
```

Corresponding test:

```java
@Test
void customEncoderWritesProtocolHeaderAndPayload() {
    EmbeddedChannel channel = new EmbeddedChannel(new CommandEncoder());
    try {
        assertTrue(channel.writeOutbound(new Command("PING")));
        ByteBuf encoded = channel.readOutbound();
        assertNotNull(encoded);
        try {
            assertEquals("cafe01000450494e47", ByteBufUtil.hexDump(encoded));
        } finally {
            encoded.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

The result `cafe01000450494e47` breaks down into `CA FE` (magic), `01` (version), `00 04` (payload length), and `50 49 4E 47` (payload). `writeShort()` writes in `ByteBuf`'s default big-endian byte order; if the protocol specifies little-endian, use the corresponding little-endian API and test the exact bytes.

Encoders should reject invalid data before writing a partial frame. For complex structures, validate required fields, enum values, length limits, checksums, and versions. Do not rely on the peer to detect all invalid data.

## 7. Observing bytes after each pipeline step

When an end-to-end test fails, an outbound audit handler can help pinpoint whether the message became wrong before the encoder, after the encoder, or after adding the frame header. For example, a handler that observes `ByteBuf` **after** both encoders but **before** TLS:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

final class OutboundHexAuditHandler extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        if (msg instanceof ByteBuf) {
            ByteBuf bytes = (ByteBuf) msg;
            String hex = ByteBufUtil.hexDump(
                bytes, bytes.readerIndex(), bytes.readableBytes());
            // Replace with an appropriately configured logger in the application.
            System.out.println("outbound_hex=" + hex);
        }

        // Forward the exact message and promise; do not release here.
        ctx.write(msg, promise);
    }
}
```

To observe framed bytes before TLS encryption, place the handler in this order:

```java
p.addLast("ssl", sslHandler);
p.addLast("wireAudit", new OutboundHexAuditHandler());
p.addLast("lengthPrepender", new LengthFieldPrepender(4));
p.addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
```

Outbound traversal: `business` → `stringEncoder` → `lengthPrepender` → `wireAudit` → `ssl` → socket. The audit handler receives the length-prefixed `ByteBuf`, reads hex without moving `readerIndex`, and forwards the message and `ChannelPromise`.

The audit handler **does not own the message**. Calling `ctx.write(msg, promise)` transfers responsibility for the message onward; do not call `release()` again. If you want to retain the `ByteBuf` for analysis after the callback, call `retain()` and ensure a clear `release()` path. Logging full payloads can leak tokens, personal data, or business secrets; in production, log only metadata, lengths, message types, or approved fingerprints. Heavy synchronous logging on the EventLoop can also slow down I/O.

## 8. write, flush, and ChannelFuture

Three concepts must be kept distinct:

- `ctx.write(msg)` puts a message into the outbound path without requesting an immediate flush.
- `ctx.flush()` requests pushing pending writes down to the transport.
- `ctx.writeAndFlush(msg)` combines both operations.

If an encoder works properly but is never flushed, data may remain in the pending buffer. Testing with `EmbeddedChannel.writeOutbound(...)` typically flushes to allow reading the output; if you need to test write/flush behavior separately, use the separate write and flush APIs on the channel or test harness.

`ChannelFuture` indicates whether an asynchronous operation completed successfully or failed at the Netty/transport layer. It **does not prove** that the peer received all bytes, decoded the frame properly, or processed the business request. To confirm application-level delivery, the protocol needs a response/ACK with a correlation ID and deadline.

Do not call `future.sync()`, `await()`, or `get()` from the EventLoop to wait on a write. Register a non-blocking listener instead:

```java
ctx.writeAndFlush("PING").addListener(future -> {
    if (future.isSuccess()) {
        // Record that the write operation completed at the transport layer.
    } else {
        // Classify the error and handle the channel per policy.
    }
});
```

If the listener mutates handler state, ensure the callback runs on the executor that owns that state or marshal back to `ctx.executor()`. Never update the same mutable `HashMap` from multiple threads.

## 9. ByteBuf ownership when testing outbound

`readOutbound()` returns the object written to the outbound queue. If the object is a `ByteBuf`, the test takes responsibility for releasing it after verification:

```java
ByteBuf encoded = channel.readOutbound();
try {
    assertEquals("0000000450494e47", ByteBufUtil.hexDump(encoded));
} finally {
    if (encoded != null) {
        encoded.release();
    }
}
```

Rules:

1. Never release the same buffer twice.
2. Never use a `ByteBuf` after releasing it.
3. If the test only needs to compare bytes, do not call `retain()`; read hex directly and release.
4. If an audit handler forwards the message with `ctx.write(msg, promise)`, do not release it because ownership passed to the next handler.
5. If you create a copy to retain, determine who owns the copy and release it.
6. `finishAndReleaseAll()` frees messages still in `EmbeddedChannel` queues; buffers already retrieved must still be released by the test.

`ByteBufUtil.hexDump()` is well-suited for inspecting binary bytes. Avoid `new String(buf.array())`: a buffer may be a direct buffer, slice, composite, or have a non-zero `readerIndex`; `array()` is not always available and may include bytes outside the readable region.

## 10. Testing TLS: verify plaintext at the peer instead of comparing ciphertext

When the pipeline includes `SslHandler`, TLS bytes on the transport vary per session. Records include headers, nonces/IVs, authentication tags, and may be split or coalesced depending on write conditions. Therefore:

- Test the application encoder independently using an `EmbeddedChannel` **without `SslHandler`** to compare pre-TLS wire format.
- Run TLS integration tests with a client and server using test certificates; wait for the handshake to complete on both sides.
- Send encoded messages from the client, read messages after the server decrypts TLS, and verify the payload/frame.
- Test certificate trust, hostname verification, protocol/cipher policies, and handshake failures.
- Never hardcode ciphertext hex in tests; verify equivalence after decryption and security conditions.

Diagram:

```mermaid
flowchart LR
    A["Business String"] --> B["StringEncoder"]
    B --> C["LengthFieldPrepender"]
    C --> D["Application ByteBuf"]
    D --> E["SslHandler encrypt"]
    E --> F["TLS records / socket"]
    F --> G["Peer SslHandler decrypt"]
    G --> H["Peer frame decoder"]
    H --> I["Peer application message"]
```

These are two distinct verification layers: **codec tests** verify the application byte format; **TLS integration tests** verify those bytes are protected and restored accurately at the peer. Merely verifying a successful TLS handshake still does not confirm the encoder frames messages properly.

## 11. Common outbound testing mistakes

| Mistake | Why it causes issues | How to fix |
| --- | --- | --- |
| Asserting only the input message before the encoder | Does not verify output bytes | Use `EmbeddedChannel` and read outbound `ByteBuf` |
| Adding encoders in the wrong order | Handler receives the wrong message type | Remember outbound runs tail-to-head; assert exact bytes |
| Using the default charset | Output depends on the runtime environment | Specify `StandardCharsets.UTF_8` or the protocol charset |
| Computing length by character count | UTF-8 has multi-byte characters | Compute using actual payload bytes |
| Calling `toString()` to inspect binary data | May mis-decode or hide bytes | Use `ByteBufUtil.hexDump()` |
| Not releasing buffers read from outbound queue | Leaks direct memory in tests | Release in `finally` |
| Releasing a buffer after forwarding it | Downstream reads a freed buffer | Follow ownership; do not release after `ctx.write()` |
| Comparing fixed ciphertext | TLS output varies per session | Verify plaintext round-trip at the peer |
| Assuming one write equals one TCP packet | TCP is a byte stream; transport may split/coalesce | Test framing logic and socket integration |
| Treating a successful write future as business ACK | Future does not confirm peer processing | Design response/ACK with request ID |
| Logging raw payloads in production | Can leak secrets and increase load | Redact, sample, and log metadata |

## 12. Recommended test suite cases for an encoder

An encoder should be tested against the protocol contract, not just one passing example:

| Category | Case | What to assert |
| --- | --- | --- |
| Happy path | Normal ASCII payload | Header, length, and payload bytes are exact |
| Charset | Vietnamese/Unicode characters | UTF-8 bytes and byte-based length |
| Boundaries | Minimum and maximum payloads | Length field does not overflow |
| Invalid | Oversized payload, invalid fields | Controlled rejection, no malformed frame emitted |
| Pipeline | Valid/invalid encoder order | Message passes through expected handlers with expected types |
| Multiple messages | Write two or more messages consecutively | Each frame has its own length, no merged bytes |
| Flush | `write` first, `flush` later | Do not confuse queued writes with flushed data |
| Ownership | Reading outbound `ByteBuf` | `refCnt` is properly released |
| TLS | Send via TLS client/server test | Peer decrypts the payload accurately |
| Failure | Channel closed or write fails | Listener is invoked, state is cleaned up |

When testing multiple frames:

```java
assertTrue(channel.writeOutbound("PING", "PONG"));

ByteBuf first = channel.readOutbound();
ByteBuf second = channel.readOutbound();
try {
    assertEquals("0000000450494e47", ByteBufUtil.hexDump(first));
    assertEquals("00000004504f4e47", ByteBufUtil.hexDump(second));
} finally {
    if (first != null) first.release();
    if (second != null) second.release();
}
```

This test verifies that each message produces an independent frame. It does not guarantee the two frames will travel as two separate TCP packets; TCP may coalesce or segment data depending on the transport and network.

## 13. Self-assessment questions

1. Why does outbound traversal run in reverse order of adding handlers to the pipeline?
2. With `LengthFieldPrepender` and `StringEncoder`, which handler must be invoked first when writing a `String`? What is their insertion order in the pipeline?
3. What advantages does `ByteBufUtil.hexDump()` offer over converting a `ByteBuf` to a `String` when inspecting frames?
4. Why must a `ByteBuf` retrieved from `EmbeddedChannel.readOutbound()` be released?
5. What does a successful `writeAndFlush()` prove, and what does it not prove?
6. Why should TLS ciphertext never be compared against a fixed hex string?
7. When an audit handler is placed between the encoder and `SslHandler`, what kind of bytes does it observe?
8. Why is one `writeAndFlush()` call not equivalent to one TCP packet?

**Remember:** Proper outbound testing means verifying the bytes produced after a message traverses all relevant codecs. Use `EmbeddedChannel` to check deterministic wire formats, assert hex/length/charset, manage `ByteBuf` ownership, and test TLS separately via peer round-trip. Always keep in mind that outbound traversal runs from tail to head, `write` differs from `flush`, and a write future does not replace a business ACK.
