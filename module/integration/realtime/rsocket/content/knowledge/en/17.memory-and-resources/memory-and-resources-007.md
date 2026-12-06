# Detecting ByteBuf Leaks and IllegalReferenceCountException

RSocket running on Netty commonly uses buffers managed by reference counting. This management style enables reusing heap or direct memory regions without waiting for the garbage collector to collect individual objects. In return, code must obey buffer lifecycles: every created ownership must be released exactly once, and a buffer must not be read after its final ownership has been released.

Two frequent issues are **memory leaks** and `IllegalReferenceCountException`. A leak happens when a buffer still has a reference count greater than 0 while no code path remains responsible for releasing it. `IllegalReferenceCountException` usually occurs when code accesses a buffer already released to 0 or releases more times than the held references. Both can stem from mismanaged ownership, though they are distinct symptoms.

This article explains Netty `ByteBuf` reference counts, how ownership flows through pipelines and Reactor, common RSocket pitfalls, enabling the leak detector, reading stack traces, and production troubleshooting procedures in Java/Spring Boot.

## 1. Why Does ByteBuf Need Reference Counting?

Netty provides `ByteBuf` for reading and writing network data. Buffers can be allocated from heap or direct memory; allocators can use pools to reuse memory regions. Releasing a `ByteBuf` does not necessarily return all memory immediately to the operating system: a pooled allocator may hold memory for reuse. However, the reference count must reach the right state so the buffer is returned to the allocator and no longer accessed.

Unlike regular Java objects, the resource lifecycle of a `ByteBuf` does not depend solely on whether the wrapper object remains reachable by the GC. Code must call `release()` once it finishes using the reference it owns.

### 1.1. Basic Rules

A newly allocated buffer typically has `refCnt() == 1`:

```java
ByteBuf buffer = ByteBufAllocator.DEFAULT.buffer();
System.out.println(buffer.refCnt()); // 1
```

Key operations:

| Operation | Effect |
|---|---|
| `retain()` | Increments the reference count, creating an additional hold on the buffer that must be released accordingly. |
| `release()` | Decrements the reference count; at 0, the memory may be freed or returned to the pool. |
| `refCnt()` | Reads the current reference count for diagnostics. |
| `touch(hint)` | Records an additional hint about where the buffer is used, assisting the leak detector. |
| `copy()` | Creates a new buffer with independent memory and copied contents. |
| `duplicate()` | Creates a view sharing memory without incrementing the reference count. |
| `retainedDuplicate()` | Creates a view sharing memory and increments the reference count. |
| `slice()` | Creates a view over a slice of memory without incrementing the reference count. |
| `retainedSlice()` | Creates a view over a slice of memory and increments the reference count. |

`retain()` and `release()` must balance by ownership. If a buffer starts at count 1 and code calls `retain()` once more, there are two holds; each hold must be released once. Once count reaches 0, do not continue reading, writing, slicing, or retaining that buffer.

### 1.2. Proper Lifecycle Example

```java
ByteBuf buffer = allocator.buffer();
try {
    buffer.writeBytes(input);
    decode(buffer);
} finally {
    buffer.release();
}
```

This example assumes the current method owns the allocated reference and `decode` only reads data synchronously without keeping the buffer after returning. `finally` ensures release even if `writeBytes` or `decode` throws an exception.

If `decode` retains the buffer for asynchronous processing, ownership must be transferred or the reference count incremented before the current method returns. Do not release the buffer in `finally` and leave another callback continuing to use the same memory.

## 2. Ownership: Who Must Release?

The hardest part of debugging ByteBufs is not remembering method names, but identifying **who owns each reference**. A clear practice is to document the ownership contract at each API boundary.

Three common models:

1. **Own:** code receives ownership of a reference and must release it when finished.
2. **Borrow:** code only borrows the buffer for the duration of the call; it must not release the lender's reference.
3. **Transfer:** code transfers ownership to the next component; the receiver becomes responsible for releasing.

When needing to keep a buffer past the end of the current callback, code can `retain()` or create `retainedSlice()`/`retainedDuplicate()` to obtain a separate reference. Code must then release the newly created reference on completion, error, and cancellation branches.

```mermaid
flowchart TD
    A[Receive ByteBuf, refCnt = 1] --> B{Finished synchronously?}
    B -->|Yes| C[Read/write within current scope]
    C --> D[release exactly once]
    B -->|No, needed asynchronously| E[retain or retainedDuplicate]
    E --> F[Pass reference to async task]
    F --> G{Complete / Error / Cancel}
    G --> H[release retained reference]
```

Do not guess ownership solely from variable names or from code running inside a callback. Check the contracts of the buffer-allocating API, Netty handlers, Reactor operators, and RSocket APIs in use.

## 3. Common Ownership Bugs in Netty

### 3.1. Forgetting to release

```java
void handle(ByteBuf inbound) {
    String text = inbound.toString(StandardCharsets.UTF_8);
    log.info("received {}", text);
    // Wrong if this method receives ownership: inbound is never released.
}
```

If the handler is responsible for freeing the inbound buffer and does not call `release()`, the reference count remains positive. Once the object is no longer used, the leak detector may flag the abandoned memory.

### 3.2. Double release

```java
void handle(ByteBuf inbound) {
    try {
        process(inbound);
    } finally {
        inbound.release();
    }

    // Wrong if another branch also releases the same reference.
    inbound.release();
}
```

The first release can bring the count to 0. The second tries to drop below 0 or throws `IllegalReferenceCountException`. This error often appears in duplicated cleanup logic where both caller and callee believe they own the same reference.

### 3.3. Use after release

```java
ByteBuf buffer = allocator.buffer();
buffer.writeByte(42);
buffer.release();

byte value = buffer.readByte(); // Invalid: refCnt is already 0.
```

After the final release, the buffer may have been returned to the pool and its memory reused for other data. Never use `refCnt()` as a way to justify reading an already-released buffer.

### 3.4. Passing buffer to an async callback without retaining

```java
void onMessage(ByteBuf inbound) {
    executor.execute(() -> process(inbound));
    // Current handler returns and the framework may release inbound.
}
```

The callback running later may read an already-released buffer. This is a common cause of `IllegalReferenceCountException` in asynchronous code. If a buffer must be passed to another task, retain before leaving the callback and ensure the task releases that reference along every termination path.

## 4. View APIs: copy, duplicate, and slice

Not every method returning a new buffer creates independent memory.

| API | Memory | Reference Count |
|---|---|---|
| `copy()` | New memory, copied contents | New buffer has its own ownership |
| `duplicate()` | Shares original memory | Does not auto-retain |
| `retainedDuplicate()` | Shares original memory | Increments reference count |
| `slice()` | Shares a sub-range of original memory | Does not auto-retain |
| `retainedSlice()` | Shares a sub-range of original memory | Increments reference count |

Example:

```java
ByteBuf original = allocator.buffer();
original.writeBytes(payloadBytes);

ByteBuf view = original.slice(0, 8);
ByteBuf ownedView = original.retainedSlice(0, 8);

// view depends on original's lifetime; has no separate reference.
// ownedView holds an extra reference and must be released separately.
ownedView.release();
original.release();
```

If `original` is released to 0, `view` is no longer valid even though the `view` object still exists on the heap. `retainedSlice()` fits when keeping a subset of data past the original reference's lifetime; `copy()` fits when independent data is required and copy cost is acceptable.

## 5. Auto-Release in the Netty Pipeline

Some Netty handlers automatically release inbound messages after their callback finishes; others do not. Know the exact base class and behavior of the handlers you use.

| Handler / API | Typical Rule |
|---|---|
| `SimpleChannelInboundHandler<T>` | Auto-releases accepted messages after `channelRead0` finishes, unless code retains to keep them. |
| `ChannelInboundHandlerAdapter` | Does not auto-release messages; handler must release if consuming and not forwarding. |
| `MessageToMessageDecoder<I>` | Decoder manages release of inbound message after decoding; output is forwarded down the pipeline. |
| `ctx.fireChannelRead(msg)` | Forwards message to the next handler; ownership is transferred, so do not also release the same reference in the current handler. |

Example with `SimpleChannelInboundHandler`:

```java
final class TextHandler extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        String text = msg.toString(StandardCharsets.UTF_8);
        processText(text);
        // msg will be auto-released when channelRead0 finishes.
    }
}
```

If `msg` must be used after the callback, retain before storing or handing it to an asynchronous task. If only text data is needed, it is usually better to decode/copy to an immutable Java type inside the callback and let the framework release the buffer.

Do not apply `SimpleChannelInboundHandler` rules to every handler. A custom handler can have different ownership; verify the parent class contract and decoders/encoders on both sides.

## 6. ByteBuf in Reactor and RSocket

RSocket Java commonly runs on Netty and uses `Payload` containing data/metadata as buffers. Raw APIs can expose reference-counted objects like `Payload` or `ByteBuf` to application code. When they do, follow the ownership contract of your library version: who creates the payload, who receives it, whether the API transfers ownership or retains an extra reference, and who releases after processing.

Spring Messaging generally lets handlers work with codec-converted DTOs. For instance, `@MessageMapping` receives `DeviceCommand` or `FileChunk`; the application does not directly own internal ByteBufs used by codecs. Do not attempt to locate and release hidden buffers when the API already manages them.

### 6.1. Handling received raw Payloads

When the application works directly with a stream of raw `Payload`s, release payloads after reading if the API contract grants ownership to the subscriber:

```java
Flux<String> decodePayloads(Flux<Payload> inboundPayloads) {
    return inboundPayloads.map(payload -> {
        try {
            return payload.getDataUtf8();
        } finally {
            payload.release();
        }
    });
}
```

This example converts data into an independent `String` before releasing. Do not return a `ByteBuf` view pointing into the payload and release the payload right away, as that view may become invalid. If data/metadata must be passed to another layer as buffers, retain or copy and explicitly determine where release happens.

For outbound raw `Payload`s, follow the contract of the specific RSocket method in your version. Some APIs transfer ownership to the runtime or hold a reference while sending; do not both release on caller assumptions and let the runtime release the same reference. Consult the method's Javadoc rather than applying one blanket rule across all overloads.

### 6.2. DTOs via RSocketRequester

Spring example:

```java
@MessageMapping("device.command")
Mono<CommandResult> handle(DeviceCommand command) {
    return deviceService.execute(command);
}
```

On this DTO path, Spring codecs and the RSocket runtime are responsible for serializing/deserializing payloads. The handler works with Java objects; there is no need to call `release()` on `DeviceCommand`. If switching to raw `Payload` or Netty `ByteBuf`, ownership becomes code responsibility under the corresponding API contract.

## 7. Keeping ByteBuf Across Asynchronous Boundaries

A synchronous callback can read a buffer and finish. A reactive pipeline can pass buffers across multiple operators, switch schedulers, queue, filter, or cancel. Each boundary can extend a buffer's lifetime or drop items before downstream processing.

### 7.1. Retain before leaving the callback

The example below assumes `inbound` is valid inside the callback and `decode` reads the buffer synchronously without retaining memory:

```java
Flux<DecodedMessage> decodeAsync(Flux<ByteBuf> inbound) {
    return inbound.flatMap(buffer -> {
        ByteBuf retained = buffer.retainedDuplicate();

        return Mono.fromCallable(() -> decode(retained))
            .doFinally(signal -> retained.release());
    }, 1);
}
```

`retainedDuplicate()` creates a view with an extra reference so the async task can use it after the current callback. `doFinally` runs when the publisher terminates normally, errors, or is cancelled, ensuring the reference is released. `flatMap` subscribes to the inner publisher within the pipeline; if extracting a publisher and never subscribing, code must still manage the retained reference.

If `decode` returns an object that still holds a view of `retained`, such as returning a slice or lazy-reading wrapper, you cannot release right at `doFinally`. In that case, transfer buffer ownership to the returned object or copy data into an independent object.

### 7.2. Releasing discarded items

Some operators can discard items on filter, drop, overflow, or cancellation. If discarded items are reference-counted, cleanup is required for the discard branch.

```java
Flux<ByteBuf> accepted = inbound
    .filter(this::isValid)
    .doOnDiscard(ByteBuf.class, ReferenceCountUtil::safeRelease);
```

`doOnDiscard` registers cleanup for items discarded by discard-supporting upstream operators. Not every operator or cancellation type invokes discard hooks automatically; read the pipeline's semantics and test specific drop/overflow/cancel branches.

For operators with dedicated drop callbacks, release directly inside the callback:

```java
Flux<ByteBuf> latestOnly = inbound
    .onBackpressureDrop(ReferenceCountUtil::safeRelease);
```

Only use cleanup callbacks when code actually owns the dropped reference. Do not release a buffer still used by another subscriber or a reference whose ownership has been transferred.

### 7.3. Schedulers and queues

Operators like `publishOn`, `flatMap`, or buffering operators can hold items in queues. When a pipeline is cancelled or errors, queued items may be discarded. Identify which operator holds references, which releases dropped items, and where `doOnDiscard` is needed.

Do not call `release()` immediately after emitting a buffer into a `sink` or queue if a consumer will read it later. Decide explicitly whether `emit` transfers ownership or the consumer only borrows the buffer; if multiple consumers retain it, each needs its own reference or a copy.

## 8. IllegalReferenceCountException: Reading Errors and Finding Root Causes

`IllegalReferenceCountException` is Netty's exception when an operation on a reference-counted object is invalid given its current reference count. The message typically states the current count or that an operation drove the count below valid bounds.

Common causes:

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| `refCnt: 0` when reading/writing | Buffer already released all references | Find prior release site and subsequent callback access path |
| `refCnt: 0` when calling `release()` | Double release or releasing unowned reference | Map ownership at every method and handler |
| Error appears only under high load | Race between consumer and cleanup, two branches both releasing | Inspect concurrency, `flatMap`, share/publish, and cancellation |
| Error after `publishOn`/async callback | Buffer released before task executes | Retain before switching schedulers and release after processing |
| Error when using `slice`/`duplicate` | Non-retained view outlived original buffer release | Use `retainedSlice`/`retainedDuplicate` or copy |
| Error when pipeline is cancelled | Cancellation cleanup and manual cleanup both release | Inspect `doFinally`, discard hooks, and handler auto-release |

This exception is not synonymous with a memory leak. A leak usually means reference counts fail to reach 0; `IllegalReferenceCountException` usually means code uses or releases an object after its reference count is no longer valid. One ownership bug can cause both: branch A forgets to release causing a leak, branch B over-releases throwing the exception.

### 8.1. Do not use `refCnt()` as a substitute for ownership

The snippet below is not a reliable fix:

```java
if (buffer.refCnt() > 0) {
    buffer.release();
}
```

The reference count can change between the check and the release if multiple threads operate concurrently. Moreover, the code still does not know whether it has the right to release that reference. `refCnt()` is useful for logging/diagnostics; ownership must be guaranteed by design and proper synchronization.

### 8.2. Use safeRelease selectively

`ReferenceCountUtil.safeRelease(value)` ignores exceptions thrown during release. It helps in defensive cleanup paths, but can mask double-release bugs. In normal business code, prefer explicit `release()` and let tests catch wrong ownership. Only use `safeRelease` when cleanup policy requires preventing release errors from hiding a primary error, while still logging/recording metrics to detect anomalies.

## 9. Enabling the Netty Leak Detector

Netty has `ResourceLeakDetector` to detect forgotten reference-counted objects. It can be configured via JVM system properties before Netty initializes:

```text
-Dio.netty.leakDetection.level=advanced
-Dio.netty.leakDetection.targetRecords=32
```

Or configured in tests before creating tracked buffers:

```java
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.ADVANCED);
```

Common levels:

| Level | Behavior | When to Use |
|---|---|---|
| `DISABLED` | Disables leak detection | Only with clear operational justification; not for debugging leaks |
| `SIMPLE` | Sampling-based detection with low overhead | Standard application runs needing minimal cost |
| `ADVANCED` | Sampling with richer access records | Staging or investigating reproducible leaks |
| `PARANOID` | Tracks every eligible allocation, high overhead | Short, controlled tests to maximize bug detection |

`PARANOID` can degrade throughput and increase allocation/CPU usage, so do not leave it enabled indefinitely in production. Use `ADVANCED` or an environment-appropriate level to gather evidence, then revert to your chosen operational setting.

### 9.1. Reading leak reports

Leak reports typically include lines like `LEAK: ByteBuf.release() was not called before it's garbage-collected`. A report can contain:

- Suspected buffer or wrapper type.
- Stack trace at allocation time.
- Access records captured by the leak detector.
- Hints from `touch(hint)` if code tagged key boundaries.

The allocation stack trace tells you where the buffer was created, not necessarily where release was missed. Trace ownership from creation through handlers/operators to the final branch. Access records help narrow down where the buffer traveled, though sampling and garbage collection mean the report's appearance time does not necessarily match when the leak began.

The absence of leak reports in a single run does not prove the system is leak-free. Objects might not have been GC'd yet, error paths might not have executed, or sampling might not have picked that allocation. Combine repeated tests, memory metrics, and code ownership audits.

### 9.2. Adding hints with touch

`touch(hint)` can leave breadcrumbs as buffers cross layers:

```java
ByteBuf tracked = inbound.touch("before image decoder");
tracked = tracked.touch("queued for async storage write");
```

`touch` neither retains nor releases. It only helps the leak detector record access hints. Never use `touch()` as a fix for ownership.

## 10. Distinguishing Leaks from Retained Pooled Memory

Netty's pooled allocator may hold memory released from a `ByteBuf` for reuse. Therefore, a process's direct memory or RSS may not drop immediately after buffers are released. This is not automatically a leak.

Distinguish the signals:

- **Reference count:** are there buffers with remaining references that code failed to release?
- **Allocator metrics:** heap/direct bytes managed by the allocator and active in pools.
- **JVM heap:** live Java objects surviving GC.
- **Direct memory/RSS:** native/direct regions and total process resident memory.
- **Application queue depth:** number of payloads/chunks waiting to be processed.

If queue depth and outstanding buffers rise continuously with load, check backpressure and ownership. If the live heap set is steady and the allocator holds a large pool that stabilizes, that may be normal pooling behavior. If memory keeps rising across load cycles without returning to a steady baseline, investigate leaks, unbounded queues, or reference-retaining caches.

Inspect Netty allocator metrics when using pooled allocators, along with JMX/JFR and process memory metrics. Do not rely solely on `Runtime.freeMemory()` to conclude that direct ByteBufs were released.

## 11. Safe Resource Management Patterns

### 11.1. Retaining a buffer for an async task

```java
Mono<Integer> writeAsync(ByteBuf inbound) {
    ByteBuf owned = inbound.retainedDuplicate();

    return Mono.fromCallable(() -> storageWriter.write(owned))
        .doFinally(signal -> owned.release());
}
```

This example assumes `storageWriter.write` reads the buffer synchronously while the callable executes and does not hold the buffer after returning. `retainedDuplicate()` creates a separate reference; `doFinally` frees it after complete, error, or cancel. If `storageWriter` retains the buffer for continued processing after returning, transfer ownership explicitly to the storage writer and release where it finishes.

### 11.2. Copying when lifetimes need separation

If data is small and needs full separation from the original buffer, copy into an independent type:

```java
byte[] bytes = new byte[inbound.readableBytes()];
inbound.getBytes(inbound.readerIndex(), bytes);
return processAsync(bytes);
```

The `byte[]` array does not depend on ByteBuf reference counts. In exchange, copying adds allocations and memory usage; for large payloads or many streams, measure the cost before choosing this approach.

### 11.3. Releasing when dropping items

```java
Flux<ByteBuf> decoded = inboundBuffers
    .filter(this::isSupported)
    .doOnDiscard(ByteBuf.class, ReferenceCountUtil::safeRelease)
    .map(this::decodeAndRelease);
```

In this example, `decodeAndRelease` must have a clear contract: read the buffer, construct an independent result, and release the exact reference it owns. `doOnDiscard` acts as a safeguard for items dropped by discard-supporting operators; it does not replace releasing in the normal processing path.

## 12. Testing Leaks and Reference-Count Bugs

Useful tests force success, error, cancel, and discard paths. Testing only a successful decode method is insufficient to catch leaks on exception paths or client disconnects.

Scenarios to include:

1. Buffer allocated and processed successfully; reference count reaches 0 once ownership ends.
2. Decoder throws exception; `finally` still releases the buffer.
3. Async task is cancelled; retained reference is released.
4. Filter/drop rejects an item; discard hook frees the dropped item.
5. Buffer passed across schedulers; consumer reads data before release.
6. `slice`/`duplicate` used after original buffer releases; test verifies code chose a retained view or appropriate copy.
7. Multiple concurrent streams; outstanding buffer count does not grow unbounded after streams end.
8. Connection closed mid-transfer; buffered items and replay/transport paths are cleaned up per runtime contract.

Unit test example for synchronous ownership:

```java
@Test
void releasesBufferAfterDecode() {
    ByteBuf buffer = Unpooled.buffer();
    buffer.writeByte(7);

    try {
        assertEquals(7, decode(buffer));
    } finally {
        buffer.release();
    }

    assertEquals(0, buffer.refCnt());
}
```

This tests the lifecycle of a test-owned buffer. In real Netty pipeline tests, account for handler auto-release and ownership transferred through channels; do not release again in the test if the pipeline already took ownership.

### 12.1. Running tests with stricter leak detection

Run relevant test suites with:

```text
-Dio.netty.leakDetection.level=paranoid
```

Repeat tests multiple times and check for leak logs. Since leak reports rely on GC and the detector, controlled allocation pressure may be needed to make abandoned objects eligible for detection. Avoid calling `System.gc()` in loops or treating the absence of logs from a single run as absolute proof.

### 12.2. Testing under load

After unit tests, run integration tests featuring multiple connections/streams, large payloads, slow consumers, cancellations, and network interruptions. Monitor:

- Counts of created, retained, and released buffers if instrumented.
- Live heap set and allocation rate.
- Direct memory and Netty allocator metrics.
- Active stream counts and queue depths.
- Leak detector logs and `IllegalReferenceCountException`.
- Memory after load stops and streams are disposed.

A leak typically appears as outstanding counts rising across iterations rather than rising and plateauing after pool warm-up. Run the same workload across multiple cycles to distinguish the two phenomena.

## 13. Production Incident Investigation Procedure

When encountering leak reports or `IllegalReferenceCountException`, proceed sequentially:

1. **Collect evidence:** full stack traces, Netty/rsocket-java versions, routes, transport type, timestamps, and load levels.
2. **Identify the object:** whether it is `ByteBuf`, `Payload`, `DataBuffer`, or another wrapper; do not apply the wrong release API.
3. **Locate creation:** use the allocation stack from the leak report to find the allocator or decoder.
4. **Trace the ownership path:** from creation through handlers, operators, queues, and final callbacks.
5. **Find retain/release sites:** record every increment/decrement and identify the owner after each handoff.
6. **Inspect abnormal branches:** error, cancel, timeout, drop, overflow, and shutdown.
7. **Reproduce in test environments:** temporarily enable `ADVANCED` or `PARANOID` and add `touch()` at key boundaries.
8. **Fix the ownership contract:** designate one site responsible for releasing each reference; add retain only where an independent lifetime is needed.
9. **Retest:** run success, error, cancel, and concurrent load tests; observe memory across multiple cycles.
10. **Assess impact:** verify throughput, latency, and allocations after adding copy/retain/release changes.

Avoid quick fixes like adding `safeRelease()` to every catch/finally block. That can mask double releases or free buffers still actively used by another consumer. Identify the owner first, then place cleanup at the true termination point.

## 14. Ownership Checklist for Code Reviews

When reviewing code using ByteBuf or raw RSocket Payload, ask:

- Who allocates the buffer and what is its initial reference count?
- Does the receiving method own, borrow, or receive transferred ownership of the buffer?
- Are there any `retain()`/`retainedSlice()`/`retainedDuplicate()` calls, and where is each reference released?
- Is `slice()` or `duplicate()` ever used after the original buffer's lifetime ends?
- Does the buffer cross schedulers, queues, callbacks, or lazy publishers?
- On error/cancel/drop/overflow, which references are released?
- Does the Netty handler auto-release? Does it forward messages to the next handler?
- Does code release objects managed by the framework/runtime?
- Are there unnecessary copies increasing allocations or keeping large payloads on the heap?
- Do tests run with the leak detector and verify cleanup paths?

## 15. Conclusion

`ByteBuf` is a reference-counted resource. `retain()` adds a hold, `release()` ends a hold, and a buffer remains valid only while its reference count exceeds 0. Memory leaks occur when a reference is not released; `IllegalReferenceCountException` usually indicates code is accessing or releasing a buffer after its count is no longer valid.

In Netty, Reactor, and RSocket, bugs typically occur at ownership boundaries: handler auto-release, passing buffers to async callbacks, queues/discards during cancellation, or confusing `slice`/`duplicate` with their retained variants. Explicitly record who owns each reference, retain before outliving the current lifetime, release along all termination paths, and copy when an independent lifetime is needed. The leak detector, memory metrics, and load tests help pinpoint bugs, but clear ownership design is what keeps them from recurring.
