# Payload Leaks, Premature Releases, and Reference-Counting Errors

RSocket Java running on Netty can use reference-counted buffers to reduce allocations and reuse direct memory. When an application enables zero-copy or works directly with `Payload`/`ByteBuf`, every receive, retain, handoff, and release of a buffer must follow clear ownership rules. A single missed `release()` can hold off-heap memory indefinitely; a single extra `release()` can corrupt data another stream is still reading.

Three common mistakes are **leaks** (failing to release a reference), **premature releases** (releasing while another component still reads), and **double releases** (releasing the same reference twice). This article explains how to read `refCnt`, understand `Payload` ownership, distinguish `slice` from `retainedSlice`, handle cancellation/discards, and use Netty's leak detector to pinpoint bugs in RSocket applications.

## 1. Why Does Payload Need Reference Counting?

An RSocket `Payload` holds data and metadata. On Netty transports, that content may reside in a `ByteBuf` allocated from heap or direct memory pools. Instead of waiting for the Garbage Collector to determine an object is unreachable, Netty uses reference counting to know immediately when memory can be freed or returned to the pool.

This cuts allocation and copy overhead, yet the JVM does not understand Netty reference counts automatically. A `ByteBuf` can have zero Java references left while `refCnt` stays above 0; that memory never returns to the allocator and becomes a leak. Conversely, if `refCnt` hits 0 while code still holds a view into that memory, subsequent reads can throw `IllegalReferenceCountException` or observe corrupted bytes.

In RSocket, risk increases when enabling `PayloadDecoder.ZERO_COPY`: received payloads are retained slices of the underlying frame buffer. That optimization avoids copying, yet requires the application to release payloads after use. `PayloadDecoder.DEFAULT` creates independent copies of data and metadata; per RSocket Java's contract, payloads decoded in default mode do not need manual tracking and release by the application.

## 2. Basic Reference-Counting Rules

For a newly allocated reference-counted object, the initial value is typically `refCnt() == 1`.

| Operation | Change | Meaning |
| --- | --- | --- |
| `retain()` | +1 | Acquires an additional hold on the memory region. |
| `release()` | -1 | Returns one hold on the memory region. |
| `refCnt() == 0` | No holds remaining | Buffer is freed or returned to the pool. |
| `release()` when count is already 0 | Invalid | May throw `IllegalReferenceCountException`. |

Example:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;

ByteBuf buffer = ByteBufAllocator.DEFAULT.directBuffer();
assert buffer.refCnt() == 1;

buffer.retain();
assert buffer.refCnt() == 2;

buffer.release();
assert buffer.refCnt() == 1;

buffer.release();
assert buffer.refCnt() == 0;
~~~

Every `retain()` must be paired with exactly one matching `release()`. Never rely on the Garbage Collector to return pooled direct memory. `refCnt()` is helpful during debugging or tests, yet should never be used as a synchronization mechanism in production because another thread may change the count right after you read it.

## 3. Ownership: Who Is Responsible for Releasing?

Before calling `retain()` or `release()`, establish who currently owns the reference. A practical rule is: whoever allocates or receives the buffer owns the initial reference; when transferring ownership to another component, the API contract must state clearly that the receiver releases it; if two components both need to retain access, create another reference with `retain()`.

| Situation | Responsibility to verify |
| --- | --- |
| Application allocates `Payload`/`ByteBuf` | Application owns the initial reference until transferred per API. |
| RSocket receives payload from transport with `ZERO_COPY` | Payload holds retained slices; raw receiving code must release when finished. |
| RSocket receives payload with `PayloadDecoder.DEFAULT` | Data/metadata are copies; no manual release needed for that decoded payload. |
| `RSocket` emits response `Payload` to subscriber | Subscriber consuming the payload must release once read if decoder uses zero-copy. |
| An async task needs payload after current handler returns | Task must acquire its own reference via `retain()` and release when the task ends. |
| An API takes ownership of payload to send | Caller must not release afterward unless the API contract explicitly requires it. |

Do not guess ownership from Java types alone. Check the contract for your exact RSocket Java/Netty version, especially in adapters, interceptors, and custom `RSocket` implementations. Avoid wrapping arbitrary calls in `finally { payload.release(); }` if ownership was already handed off to the RSocket stack; doing so causes double releases.

## 4. PayloadDecoder.DEFAULT and ZERO_COPY

RSocket Java provides two common payload decoding modes:

| Decoder | How payload is created | Does application need to release received payload? |
| --- | --- | --- |
| `PayloadDecoder.DEFAULT` | Copies data and metadata into independent buffers. | No manual reference-count management required for decoded payloads by default. |
| `PayloadDecoder.ZERO_COPY` | Creates retained slices from the underlying frame `ByteBuf`. | Yes. Release the payload when no longer used. |

Configuring zero-copy on the server:

~~~java
import io.rsocket.core.RSocketServer;
import io.rsocket.frame.decoder.PayloadDecoder;
import io.rsocket.transport.netty.server.TcpServerTransport;

RSocketServer.create(socketAcceptor)
    .payloadDecoder(PayloadDecoder.ZERO_COPY)
    .bind(TcpServerTransport.create("localhost", 9898))
    .block();
~~~

Clients must also configure the matching decoder to optimize their receiving path:

~~~java
import io.rsocket.core.RSocketConnector;
import io.rsocket.frame.decoder.PayloadDecoder;
import io.rsocket.transport.netty.client.TcpClientTransport;

RSocketConnector.create()
    .payloadDecoder(PayloadDecoder.ZERO_COPY)
    .connect(TcpClientTransport.create("localhost", 9898))
    .block();
~~~

Do not enable zero-copy merely hoping to cut latency. Measure allocation, GC, and throughput first. If most handlers immediately convert payloads to Strings or DTOs and discard buffers, default copying can be simpler and safer. Enable zero-copy only when the application has clear ownership rules and leak tests.

## 5. Releasing Payloads in Raw RSocket Handlers

When implementing `RSocket` or `SocketAcceptor` directly and receiving raw `Payload` instances under `PayloadDecoder.ZERO_COPY`, read the content and release the payload exactly once:

~~~java
import io.rsocket.Payload;

String readData(Payload payload) {
    try {
        return payload.getDataUtf8();
    } finally {
        payload.release();
    }
}
~~~

`getDataUtf8()` produces a `String` independent of the buffer, so the string remains safe after the payload is released. If you need to hold onto a `ByteBuf`, `ByteBuffer`, or a view pointing into underlying memory, do not release the payload until usage of the view finishes; either copy the bytes or retain a separate reference.

Never release `payload.getData()` separately and then also release `payload`. Data and metadata share payload ownership; release the owner per contract to avoid decrementing the reference count twice for the same region.

## 6. Consuming Payloads from Flux and Handling Cancellation

When calling raw `RSocket.requestStream`, subscribers receive each `Payload`. Under zero-copy, release every payload after converting data to an independent type:

~~~java
import io.rsocket.Payload;
import io.rsocket.RSocket;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux<String> readEvents(RSocket socket) {
    return socket.requestStream(DefaultPayload.create("events"))
        .publishOn(Schedulers.parallel())
        .doOnDiscard(Payload.class, Payload::release)
        .map(payload -> {
            try {
                return payload.getDataUtf8();
            } finally {
                payload.release();
            }
        });
}
~~~

`map` releases the payload even if reading/decoding throws an exception. `doOnDiscard` adds extra protection for operators supporting discard, such as queued items dropped on cancel or items rejected by filters. Place the hook after operators that can discard and check the behavior of your Reactor version.

`doOnDiscard` does not replace releasing items delivered to `map`, nor does it automatically clean every external library queue. Each payload delivered to a callback still requires an explicit release path. On cancellation, audit operator queues, publishers, and custom adapters to ensure undelivered items are discarded cleanly.

## 7. Premature Release: Use-After-Release

Premature release happens when code releases a payload while another component is still reading its memory. Wrong example:

~~~java
import io.netty.buffer.ByteBuf;
import io.rsocket.Payload;
import reactor.core.publisher.Mono;

ByteBuf data = payload.getData().slice();
payload.release();
return Mono.fromCallable(() -> decode(data));
~~~

This snippet captures a view into the underlying memory and releases the owner before `decode` ever runs. By the time the task executes, the buffer may already be back in the pool or at `refCnt == 0`.

For small payloads, the safest fix is copying into an independent type before releasing:

~~~java
String text;
try {
    text = payload.getDataUtf8();
} finally {
    payload.release();
}

return Mono.fromCallable(() -> decodeText(text));
~~~

If zero-copy must span an asynchronous boundary, retain an extra reference for the task and release that reference when the task finishes. Never keep an unretained view past the owner's release.

## 8. Retaining When Handing Off to Another Task

The example below illustrates handing a payload from a raw handler to an executor. The handler holds the initial reference; the task takes an additional reference and releases it upon completion:

~~~java
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import io.rsocket.Payload;

void dispatch(Payload payload, Executor executor) {
    Payload retained = payload.retain();
    try {
        executor.execute(() -> {
            try {
                process(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException ex) {
        retained.release();
        throw ex;
    } finally {
        payload.release();
    }
}
~~~

Ownership flow:

1. Payload enters the handler with count 1.
2. `retain()` adds a reference for the task, bringing count to 2.
3. Handler exits and releases its initial reference, leaving count at 1.
4. Task finishes processing and releases its own reference, bringing count to 0.
5. If the executor rejects the task, the catch block releases the retained reference to avoid a leak.

This example applies to raw handlers where the application is responsible for releasing inbound payloads. Inside Spring annotated handlers receiving decoded DTOs, never apply this pattern to DTO objects; manage `Payload`/`DataBuffer` only at API layers your application truly owns.

## 9. slice, duplicate, retainedSlice, and copy

View-creation methods behave very differently:

| Method | Memory backing | Increments refCnt? | When to use |
| --- | --- | --- | --- |
| `slice()` / `readSlice()` | Shares underlying memory | No | Temporary use strictly within the owner's lifetime. |
| `duplicate()` | Shares entire underlying memory, separate indices | No | Need separate reader/writer indices within the same lifetime. |
| `retainedSlice()` / `retainedDuplicate()` | Shares underlying memory | Yes | Passing a view to another owner or extending past current owner's lifetime. |
| `copy()` | Allocates independent memory | Starts with its own initial reference | Need data whose lifecycle is completely independent of the original buffer. |

Example:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf parent = Unpooled.buffer().writeByte(7);

ByteBuf view = parent.slice();
// view and parent share refCnt; slice() does not retain.

ByteBuf retainedView = parent.retainedSlice();
// retainedView holds an additional reference.

ByteBuf independentCopy = parent.copy();
// independentCopy has its own memory and lifecycle.

retainedView.release();
independentCopy.release();
parent.release();
~~~

If you hand `view` to an asynchronous callback without retaining, the callback can read freed memory. When using `retainedSlice`, you must release the retained view separately; releasing the parent does not substitute for releasing the retained view.

## 10. Leaks from Missing Releases on Error Paths

A common bug is releasing only on the happy path:

~~~java
// Wrong: if decode() throws, payload is never released.
String value = payload.getDataUtf8();
validate(value);
payload.release();
~~~

Move release into `finally`:

~~~java
String value;
try {
    value = payload.getDataUtf8();
    validate(value);
} finally {
    payload.release();
}
~~~

When a pipeline has multiple fallible stages, wrap the entire payload-handling boundary with clear ownership rules. Completion, error, cancellation, and executor-rejection paths must all clean up. Never test only the successful response branch.

## 11. Double Release and IllegalReferenceCountException

Double releases usually occur when two components both believe they own the initial reference:

- A handler releases the payload after reading, yet a downstream adapter releases it too.
- Code calls `payload.release()` and also calls `payload.getData().release()`.
- An error branch releases the payload, and then `doFinally` releases the same reference again.
- `doOnNext` releases the payload while a helper called inside it also releases it.
- Calling `safeRelease` across multiple layers to hide unclear ownership.

Once `refCnt` reaches 0, subsequent access can throw `IllegalReferenceCountException: refCnt: 0`. Over-releasing past retained counts can drive counts negative or trigger similar exceptions.

Never rely on `ReferenceCountUtil.safeRelease()` as a default fix. It can mask exceptions on a release call without fixing broken ownership; memory can still be freed prematurely while another branch keeps reading an expired buffer.

## 12. Spring RSocket: Payload, DataBuffer, and DTOs

In Spring annotated handlers, applications typically receive DTOs, `String`, or `Flux<DTO>` via `@MessageMapping`. Spring decodes payloads via `RSocketStrategies` and codecs; application code works with decoded objects rather than managing raw transport `Payload` instances.

Therefore:

- If a handler receives decoded DTOs/Strings, never call `release()` on DTOs.
- If code handles raw `Payload` directly in custom `RSocket`/`SocketAcceptor` implementations, follow RSocket Java ownership rules, especially with zero-copy enabled.
- If code retains pooled Spring `DataBuffer` instances directly, use `DataBufferUtils.retain/release` per Spring's contract.
- Never call both `Payload.release()` and `DataBufferUtils.release()` on the same underlying memory without verifying whether the two objects share ownership.

Spring uses internal hooks to clean up discarded payloads/data buffers during encoding and decoding. When writing custom adapters, interceptors, or bridges between Reactor and external APIs, never assume the framework cleans up an extra reference retained manually by your application.

## 13. DataBufferUtils and Netty ByteBuf

A Spring `DataBuffer` can wrap a pooled Netty `ByteBuf`. When application code passes a `DataBuffer` across callbacks or queues, follow the implementation's retain/release contract:

~~~java
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;

void processLater(DataBuffer buffer, Executor executor) {
    DataBuffer retained = DataBufferUtils.retain(buffer);
    try {
        executor.execute(() -> {
            try {
                decode(retained);
            } finally {
                DataBufferUtils.release(retained);
            }
        });
    } catch (RejectedExecutionException ex) {
        DataBufferUtils.release(retained);
        throw ex;
    } finally {
        DataBufferUtils.release(buffer);
    }
}
~~~

This example assumes the method receives initial ownership of `buffer` and the task receives its own retained reference. If the buffer is unpooled or the implementation follows another contract, check exact retain/release semantics. Never apply both `Payload` and `DataBuffer` release calls to the same reference if the framework already converted or freed it.

## 14. Diagnosing Leaks with Netty ResourceLeakDetector

Netty provides `ResourceLeakDetector` to capture traces when buffers are garbage-collected before their reference count hits 0. Common levels:

| Level | Scope | Usage |
| --- | --- | --- |
| `DISABLED` | Disables detection | Do not use while investigating leaks. |
| `SIMPLE` | Samples allocations with low overhead | Safe for routine runtime environments. |
| `ADVANCED` | Reports detailed access records | Use once a leaking environment is isolated. |
| `PARANOID` | Tracks every single allocation | Use in tests or controlled repros; high overhead. |

Enable the leak detector via JVM option:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

The older property name io.netty.leakDetectionLevel may still appear in earlier Netty versions; use the property name documented for your dependency version.

In tests trying to catch elusive leaks:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

Or configure programmatically in tests:

~~~java
import io.netty.util.ResourceLeakDetector;

ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
~~~

When seeing `LEAK: ByteBuf.release() was not called before it's garbage-collected`, read the allocation and access records to trace creation and last use. Because lower levels sample allocations, seeing no logs does not prove there are no leaks. Run `PARANOID` only during tests due to its significant overhead.

## 15. Distinguish Leaks, Direct Memory Pressure, and Heap Leaks

Symptoms can look alike while having different root causes:

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| `LEAK: ByteBuf.release() was not called` log | Reference-counted buffer not released. | Enable ADVANCED/PARANOID and inspect access records. |
| `IllegalReferenceCountException` | Over-release or access after release. | Audit every retain/release and ownership handoff. |
| `OutOfDirectMemoryError` | Direct memory held long, allocator pressure, or undersized direct memory cap. | Compare Netty allocator metrics, leak logs, load, and retained payloads. |
| Heap climbs steadily | DTOs, queues, caches, or subscribers retaining object graphs. | Heap dumps, dominator trees, and queue/subscription metrics. |
| Direct memory climbs while heap stays flat | Pooled ByteBuf/DataBuffer or native allocations. | Monitor Netty allocator and native memory, not just heap dumps. |

Leak detectors do not catch every memory leak. A queue still holding reachable payloads will not trigger GC leak warnings because the objects have not been collected; yet that queue still grows memory usage. Combine leak logs with connection/stream counts, queue depths, direct memory, and heap metrics.

## 16. Incident Investigation Workflow

When production shows rising direct memory, `LEAK` warnings, or `IllegalReferenceCountException`, proceed in order:

1. Record running versions of Netty, RSocket Java, Reactor, and Spring; verify whether `PayloadDecoder.DEFAULT` or `ZERO_COPY` is active.
2. Identify whether failures occur inbound or outbound, and on which route and interaction.
3. Enable leak detection at ADVANCED on a canary instance or reproduction environment.
4. Reduce load or isolate routes to pinpoint which payload/stream grows memory.
5. Read access records and trace all complete/error/cancel paths plus handoffs to executors/queues.
6. Build an ownership ledger: who allocates, who retains, who takes ownership, who releases, and on which signal.
7. Audit `slice`, `duplicate`, `DataBuffer`, `ByteBuf`, and adapters for views outliving their owner.
8. Fix one ownership boundary, replay the same workload, and verify warnings disappear.
9. Run leak tests under PARANOID alongside cancellation/error tests before broad rollout.

If the issue only occurs with ZERO_COPY enabled, compare against DEFAULT. That quickly confirms reference-management bugs, yet turning off zero-copy should not replace fixing ownership if your workload requires zero-copy.

## 17. Testing retain/release and Termination Paths

Tests should assert reference counts across every ownership boundary:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void retainedSliceHasIndependentOwnershipReference() {
    ByteBuf parent = Unpooled.buffer().writeByte(7);
    ByteBuf child = parent.retainedSlice();

    assertEquals(2, parent.refCnt());

    child.release();
    assertEquals(1, parent.refCnt());

    parent.release();
    assertEquals(0, parent.refCnt());
}
~~~

Zero-copy pipeline tests should cover:

- Happy-path handler execution releasing exactly once.
- Decoder throwing exceptions while `finally` still releases.
- Subscriber cancelling while payloads sit in queues.
- Filter/drop/discard operators triggering cleanup.
- Executor rejecting tasks after retain.
- Async tasks finishing normally or failing while releasing their own references.
- No code reading buffers after `refCnt` reaches 0.

Never assert `refCnt()` on the happy path alone. Leaks frequently hide on rare paths like timeouts, disconnects, retries, cancellations, or decode errors.

## 18. Ownership Checklist Before Enabling ZERO_COPY

- [ ] Identify exact APIs creating or receiving `Payload`/`ByteBuf`.
- [ ] Document initial owner and every ownership transfer point.
- [ ] Pair every `retain()` with one `release()` across every termination path.
- [ ] Release every zero-copy inbound payload once consumed.
- [ ] Avoid releasing outbound payloads before the RSocket stack finishes using them.
- [ ] Never hold `slice()`/`duplicate()` past the parent's lifetime without retaining.
- [ ] Never release both `Payload` and its inner buffers simultaneously.
- [ ] Cover cleanup on errors, cancellations, timeouts, discards, and executor rejections.
- [ ] Run leak detection in integration tests and controlled load tests.
- [ ] Monitor direct memory, heap, connection, stream, and queue metrics.

## 19. Common Mistakes

**Enabling ZERO_COPY without releasing inbound payloads.** Payloads use retained slices; once read, release exactly once.

**Releasing payloads before async callbacks finish reading.** Tasks need their own reference via retain or an independent copy.

**Releasing both Payload and its data/metadata ByteBuf.** Both calls decrement the same ownership twice; release only the proper owner per contract.

**Treating slice/duplicate as retained views.** Those views share ref count without incrementing it; use retainedSlice/retainedDuplicate when extending lifetimes.

**Missing releases on exception paths.** Put cleanup in finally or equivalent lifecycle hooks.

**Forgetting payloads discarded on cancel.** Add discard hooks in the right place and verify operators support discard.

**Using safeRelease to mask double releases.** Fix the ownership boundary rather than suppressing exceptions.

**Assuming heap dumps always reveal Netty leaks.** Direct memory sits off-heap; use Netty leak detection and allocator metrics.

**Assuming zero LEAK logs means zero leaks.** SIMPLE sampling misses allocations, and reachable objects held in queues create memory pressure without triggering leak warnings.

## 20. Takeaways

- Netty reference counts start at 1; `retain()` increments and `release()` decrements; at 0, memory is freed or returned to the pool.
- `PayloadDecoder.DEFAULT` copies data/metadata; `ZERO_COPY` uses retained slices and requires releasing once used.
- Only release references your code owns; never release again after transferring ownership to another API.
- `slice()` and `duplicate()` do not retain; `retainedSlice()` and `retainedDuplicate()` acquire extra references; `copy()` allocates independent memory.
- Across async boundaries, retain before the current owner releases and release the new reference inside the task.
- Handle complete, error, cancel, timeout, discard, and executor-rejection paths.
- Spring handlers receiving decoded DTOs never release DTOs manually; raw `Payload` and pooled `DataBuffer` follow distinct rules.
- Use Netty `ResourceLeakDetector` at ADVANCED/PARANOID, inspect access records, and monitor direct memory to locate leaks.
- `IllegalReferenceCountException` typically signals over-release or use-after-release; `LEAK` warnings indicate unreleased references.
- Enable zero-copy only after ownership has been tested across both happy paths and abnormal termination paths.

## References

- [Netty — Reference counted objects](https://netty.io/wiki/reference-counted-objects.html)
- [Netty 4.1 — ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
- [RSocket Java — Zero-copy and PayloadDecoder](https://github.com/rsocket/rsocket-java)
- [RSocket Java 1.1.5 — RSocket API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/RSocket.html)
- [Spring Framework — RSocket support](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — DataBufferUtils API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html)
