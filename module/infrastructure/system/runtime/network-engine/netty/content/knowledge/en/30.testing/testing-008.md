# Releasing Outputs and finishAndReleaseAll in Tests

When testing a Netty pipeline with `EmbeddedChannel`, messages do not cross a real socket, yet memory ownership rules remain identical to production code. In particular, `ByteBuf` and objects implementing `ReferenceCounted` must be released at the right time. If a test only asserts message content while ignoring lifecycle, it can introduce memory leaks or mask double-release bugs.

This lesson belongs to the `RUNTIME_NETWORK_ENGINE_NETTY` module and focuses on retrieving and releasing messages in tests, as well as the roles of `finish()` and `finishAndReleaseAll()` when closing an `EmbeddedChannel`.

## 1. Messages pass through two queues in EmbeddedChannel

`EmbeddedChannel` provides an in-memory pipeline for testing handlers, encoders, and decoders. Its two queues hold messages that have not yet been consumed by the test:

| API | Role | Ownership after call |
|---|---|---|
| `writeInbound(msg)` | Feeds a message into the start of the pipeline | The pipeline takes ownership; if the message reaches the end of the inbound pipeline, `EmbeddedChannel` keeps it in the inbound queue |
| `readInbound()` | Retrieves the next message from the inbound queue | Ownership transfers to the test code |
| `writeOutbound(msg)` | Sends a message through the outbound pipeline | The pipeline takes ownership; unread outputs remain in the outbound queue |
| `readOutbound()` | Retrieves the next message from the outbound queue | Ownership transfers to the test code |

Once `readInbound()` or `readOutbound()` returns a `ByteBuf`, that message has left the queue. `finishAndReleaseAll()` no longer sees that object, so the test must release it itself after assertions complete.

Plain types such as `String` or `Integer` are not reference-counted and do not need `release()`. For `ByteBuf`, `ByteBufHolder`, or other `ReferenceCounted` objects, explicitly track where ownership is held and where it is released.

## 2. Ownership and reference counting rules

A newly created `ByteBuf` typically starts with `refCnt() == 1`. Every extra ownership handle acquired via `retain()` must have a matching release. Once the count reaches 0, backing memory may be reclaimed and the buffer must no longer be read or written.

Key rules when writing handlers and tests:

- When a handler forwards a message to the next handler via `ctx.fireChannelRead(msg)` or writes it down the outbound pipeline, ownership transfers onward. The current handler must not arbitrarily release it again after transferring it.
- When a handler consumes or drops a message without forwarding it, the handler must release the message if it holds ownership.
- When a test retrieves a message via `readInbound()` or `readOutbound()`, the test is responsible for releasing that message.
- If you need an additional independent ownership handle, call `retain()` or use the corresponding retained API, then release each handle exactly once.
- `duplicate()` and `slice()` share the reference count with the source buffer without incrementing it. `retainedDuplicate()` and `retainedSlice()` increment the count; `copy()` creates independent memory.

`ReferenceCountUtil.release(msg)` is convenient when the message type is only known as `Object`: it releases reference-counted objects and is a no-op for plain objects. In tests, prefer `release()` so ownership errors surface immediately. `safeRelease()` should only be used for best-effort cleanup with a specific reason, since it can mask release bugs.

Some handlers have special rules. For example, `SimpleChannelInboundHandler` automatically releases accepted messages after `channelRead0` returns by default. If a handler needs to keep the message or pass it elsewhere after the callback, it must acquire another reference before auto-release occurs. Likewise, Netty codecs manage input release according to their class contract; never add a manual `release()` if the codec already handles it.

## 3. Distinguishing finish() and finishAndReleaseAll()

Both methods end an `EmbeddedChannel` by closing the channel. The difference lies in how they treat messages remaining in the two queues:

| Method | Closes channel | Handling of remaining queued messages | Purpose |
|---|---|---|---|
| `finish()` | Yes | Keeps them intact so tests can read and inspect them | Detecting or inspecting pending messages after the pipeline ends |
| `finishAndReleaseAll()` | Yes | Releases every message remaining in inbound and outbound queues | Cleaning up the channel after a test |

`finish()` returns `true` if unread messages remain in either the inbound or outbound queue. It does not release those messages. After calling `finish()`, the test can still pull pending messages via `readInbound()` and `readOutbound()` to inspect them.

`finishAndReleaseAll()` closes the channel and then releases messages still sitting in both queues. It is the right choice inside `finally` or `@AfterEach` to avoid leaving buffers behind if an assertion fails. Do not call it before reading outputs you intend to verify, as queued messages will be freed and can no longer be asserted.

Remember an important boundary: `finishAndReleaseAll()` only cleans up messages that `EmbeddedChannel` still holds in its queues. It cannot release objects the test already pulled out, buffers stored in other variables or collections, or extra references created when a handler called `retain()`. Each owner must still release its own reference.

## 4. Example: verifying and releasing encoder output

The example below uses `MessageToMessageEncoder` to turn strings into `ByteBuf` instances. The test retrieves the buffer from the outbound queue, asserts its content, and releases it in `finally`. Calling `finishAndReleaseAll()` acts as the final cleanup layer for any other messages left in the queues.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.util.CharsetUtil;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class EncoderTest {

    @Test
    void encodesAndReleasesOutboundBuffer() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new MessageToMessageEncoder<String>() {
                @Override
                protected void encode(
                    ChannelHandlerContext ctx,
                    String message,
                    List<Object> out
                ) {
                    out.add(Unpooled.copiedBuffer(message, CharsetUtil.UTF_8));
                }
            }
        );

        ByteBuf actual = null;
        try {
            assertTrue(channel.writeOutbound("netty"));

            actual = channel.readOutbound();
            assertNotNull(actual);
            assertEquals("netty", actual.toString(CharsetUtil.UTF_8));
            assertEquals(1, actual.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            ReferenceCountUtil.release(actual);
            channel.finishAndReleaseAll();
        }
    }
}
```

In this example, `readOutbound()` transfers buffer ownership from the outbound queue to the `actual` variable. Consequently, `finishAndReleaseAll()` cannot release `actual`; `ReferenceCountUtil.release(actual)` performs that release. If the encoder produced additional outputs that the test did not read, `finishAndReleaseAll()` cleans up those remaining queued messages.

`MessageToMessageEncoder` manages the lifecycle of inputs accepted by the encoder per codec contract. The example uses `String` as input, which has no reference count to release. With a `ByteBuf` input, do not release it manually again if the encoder is already responsible for releasing it.

## 5. Example: finish() keeps messages available for inspection

Sometimes a test needs to prove that a channel still holds unread messages after closing. `finish()` lets you verify that fact and then pull the messages for inspection:

```java
@Test
void finishKeepsPendingInboundMessageAvailable() {
    EmbeddedChannel channel = new EmbeddedChannel();
    ByteBuf input = Unpooled.buffer(1).writeByte(7);
    ByteBuf received = null;

    try {
        assertTrue(channel.writeInbound(input));
        assertEquals(1, input.refCnt());

        // true means unread messages remain in the queues.
        assertTrue(channel.finish());
        assertEquals(1, input.refCnt()); // finish() does not release queues.

        received = channel.readInbound();
        assertNotNull(received);
        assertEquals(7, received.readUnsignedByte());
        assertNull(channel.readInbound());
    } finally {
        // readInbound() transferred ownership to the test.
        ReferenceCountUtil.release(received);
        channel.finishAndReleaseAll();
    }
}
```

Here there are no handlers, so `input` stays untouched in the inbound queue and `received` points to the same message upon reading. `finish()` closes the channel while preserving the buffer for test verification. Once read, the test releases the buffer; the final cleanup handles any other messages if present.

If the goal is ensuring the pipeline left no unexpected outputs behind, drain both queues and assert the return value of `finish()`:

```java
assertNull(channel.readInbound());
assertNull(channel.readOutbound());
assertFalse(channel.finish(), "EmbeddedChannel still has unread messages");
```

Place these assertions before cleanup. If an assertion fails, `finally` should still call `finishAndReleaseAll()` to release any remaining messages.

## 6. Example: releasing unread messages

When a test does not need to inspect a message remaining in a queue, `finishAndReleaseAll()` can release it during cleanup:

```java
@Test
void finishAndReleaseAllReleasesQueuedInboundMessage() {
    EmbeddedChannel channel = new EmbeddedChannel();
    ByteBuf queued = Unpooled.buffer(1).writeByte(1);

    try {
        assertTrue(channel.writeInbound(queued));
        assertEquals(1, queued.refCnt());
    } finally {
        channel.finishAndReleaseAll();
    }

    assertEquals(0, queued.refCnt());
}
```

After cleanup, the buffer's `refCnt()` in this example is 0 because the queue held the sole ownership handle. If a handler had called `retain()` or created a retained view, the count could remain above 0; that extra reference must be released by its respective owner.

## 7. Test cleanup patterns

For a channel created per test, place cleanup inside `finally` so it always runs even if assertions or pipeline operations throw:

```java
EmbeddedChannel channel = new EmbeddedChannel(handler);
ByteBuf output = null;
try {
    // Send data, read output, and perform assertions.
    output = channel.readOutbound();
    // ... assertions ...
} finally {
    ReferenceCountUtil.release(output);
    channel.finishAndReleaseAll();
}
```

If the channel is a field on the test instance, you can put `finishAndReleaseAll()` in `@AfterEach`. Either way, buffers already pulled from queues must be released individually. With multiple outputs, read and release each element; do not hold onto buffers in a list after releasing them.

An easy-to-audit test sequence usually follows this order:

1. Create `EmbeddedChannel` with the handlers under test.
2. Send data using `writeInbound()` or `writeOutbound()`.
3. Pull outputs via `readInbound()` or `readOutbound()` and verify contents.
4. Release every message retrieved by the test.
5. If verifying no unexpected messages remain, call `finish()` and check its return value.
6. In all cases, call `finishAndReleaseAll()` to clean up remaining queued messages.

## 8. Common errors and diagnostics

| Symptom | Common cause | Resolution |
|---|---|---|
| Netty reports `LEAK: ByteBuf.release() was not called` | Buffer was read from queue without being released, or queue still held messages at test end | Release all read outputs and call `finishAndReleaseAll()` in cleanup |
| `IllegalReferenceCountException` with `refCnt: 0` | Used buffer after release or released the same ownership handle multiple times | Trace creation, handoff, `retain()`, and `release()` sites |
| Count stays above 0 after `finishAndReleaseAll()` | Extra reference held by a handler, retained slice/duplicate, or test code | Identify the owner of each retain and release accordingly |
| Test misses unexpected extra outputs | Cleanup released queues before the test checked them | Read and assert outputs first; use `finish()` to detect leftover messages |
| Test releases the same buffer twice | Manually released while assuming a queue or handler still owned it | Document ownership handoffs; release each handle exactly once |

Never use `finishAndReleaseAll()` as a substitute for assertions. Calling it right after sending data can silently discard wrong or unexpected outputs. Read and verify everything you need to check before cleaning up.

## 9. Self-check before finishing a test

- Every created or received `ByteBuf` has a clear owner.
- Every buffer pulled from inbound/outbound queues is released in `finally` or equivalent cleanup.
- Handlers forward, consume, or retain messages according to their exact ownership contracts.
- `finish()` is used only when inspecting queue state after closing the channel.
- `finishAndReleaseAll()` is called at the end to clean up unread messages.
- Do not expect `finishAndReleaseAll()` to release buffers already pulled from queues or references retained elsewhere.

## API references

- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 — ReferenceCountUtil](https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html)
- [Netty 4.1 — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
