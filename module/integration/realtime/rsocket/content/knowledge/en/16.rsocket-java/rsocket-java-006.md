# Creating and Reading Payloads with DefaultPayload or ByteBufPayload

In RSocket Java, `Payload` is the object carrying the content of a message. A payload has two parts: **data**, which holds the primary application data, and **metadata**, which holds auxiliary information such as routing, authentication, or tracing context. Metadata may be absent; it is not mandatory on every request.

RSocket Java provides two commonly used implementations: `DefaultPayload` and `ByteBufPayload`. Both create objects implementing the `io.rsocket.Payload` interface, but they differ in how data is stored and how memory is managed. Choosing the right implementation keeps code readable in typical flows and gives finer resource control in flows using Netty `ByteBuf`.

## 1. Payload Structure

A payload can be visualized as follows:

```text
Payload
├── data      : byte[] / ByteBuffer / ByteBuf
└── metadata  : byte[] / ByteBuffer / ByteBuf (optional)
```

Both parts are transmitted as bytes. The application decides how to encode and interpret them. For example, data might be UTF-8 JSON, protobuf, or binary content; metadata might be composite metadata containing a route and authentication credentials. MIME type names are declared during `SETUP` so both peers know how to decode data and metadata.

Key methods of `Payload`:

| Method | Purpose |
|---|---|
| `getDataUtf8()` | Reads data as a UTF-8 string |
| `getMetadataUtf8()` | Reads metadata as a UTF-8 string |
| `hasMetadata()` | Checks whether metadata was provided |
| `sliceData()` | Gets a `ByteBuf` view of data |
| `sliceMetadata()` | Gets a `ByteBuf` view of metadata |
| `data()` / `metadata()` | Accesses the underlying `ByteBuf` directly if available |
| `retain()` / `release()` | Manages the reference-counting lifecycle of the payload |

`sliceData()` and `sliceMetadata()` always return a buffer, even when the corresponding part is empty. Use `hasMetadata()` to distinguish absent metadata from metadata that is present but empty. Do not directly mutate buffers returned from `data()` or `metadata()`, as doing so may alter content managed by the payload.

## 2. Creating Simple Payloads with DefaultPayload

`DefaultPayload` fits application code that needs to construct payloads from strings, byte arrays, or `ByteBuffer` without manipulating Netty directly. Its factory methods return the `Payload` interface type, so the rest of the program does not depend on a concrete implementation.

### Creating String Data

```java
import io.rsocket.Payload;
import io.rsocket.util.DefaultPayload;

Payload payload = DefaultPayload.create("Hello RSocket");
```

Factory methods accepting `CharSequence` encode content as UTF-8. If you need both data and metadata as strings:

```java
Payload payload = DefaultPayload.create(
    "Find order ORD-1001",
    "route=orders.find"
);
```

This example only illustrates two byte regions. The string `route=orders.find` does not automatically become standard RSocket routing metadata. If you want to use the routing extension, metadata must be encoded in the proper format and corresponding MIME type, such as composite metadata.

### Creating Payloads from Binary Data

```java
byte[] data = new byte[] { 0x01, 0x02, 0x03, 0x04 };
byte[] metadata = new byte[] { 0x10, 0x20 };

Payload payload = DefaultPayload.create(data, metadata);
```

`DefaultPayload.create(byte[])` and the `ByteBuffer` overloads retain a view of the input data region. Treat the supplied byte array or `ByteBuffer` as immutable while the payload is in use; do not modify its contents elsewhere after creating the payload.

### Specifying a Charset

If the content does not use UTF-8, you can specify the charset explicitly:

```java
Payload payload = DefaultPayload.create(
    "Hello",
    StandardCharsets.UTF_16LE,
    "lang=en",
    StandardCharsets.UTF_8
);
```

Data and metadata can use different charsets. Both peers must agree on the MIME types and corresponding encoding conventions; otherwise, bytes still transfer, but the receiver may decode characters incorrectly.

## 3. Creating Payloads from Netty ByteBuf with DefaultPayload

`DefaultPayload` also provides overloads accepting `ByteBuf`:

```java
ByteBuf data = Unpooled.buffer();
data.writeInt(42).writeCharSequence("RSocket", StandardCharsets.UTF_8);

Payload payload = DefaultPayload.create(data);
```

Important point: the `DefaultPayload.create(ByteBuf)` overload copies the readable bytes into `DefaultPayload`'s backing storage and then releases the input `ByteBuf`. After calling the factory, do not continue using or releasing `data` again. If you need to keep the original buffer for use elsewhere, make a separate copy before passing it to the factory.

With metadata:

```java
ByteBuf data = Unpooled.copiedBuffer("hello", StandardCharsets.UTF_8);
ByteBuf metadata = Unpooled.copiedBuffer("trace=abc-123", StandardCharsets.UTF_8);

Payload payload = DefaultPayload.create(data, metadata);
```

The factory copies the contents of both buffers and releases both input buffers. This is a straightforward option when you want a payload independent of the original `ByteBuf` lifecycles.

## 4. Creating Payloads with ByteBufPayload

`ByteBufPayload` stores data and metadata as Netty `ByteBuf` instances. This implementation is useful when the application already works with Netty buffers and wants to avoid unnecessary copying. It uses true reference counting; when the reference count drops to 0, the payload releases its underlying buffers.

Creating a payload from strings is also concise:

```java
import io.rsocket.Payload;
import io.rsocket.util.ByteBufPayload;

Payload payload = ByteBufPayload.create("Hello RSocket");
Payload withMetadata = ByteBufPayload.create(
    "Find order ORD-1001",
    "route=orders.find"
);
```

`ByteBufPayload` has overloads for `String`, `CharSequence` with charset, `byte[]`, `ByteBuffer`, and `ByteBuf`. For string data, the factory defaults to UTF-8. For `ByteBuf`, the payload retains the passed-in buffer directly instead of copying its contents.

### Transferring ByteBuf Ownership

When calling `ByteBufPayload.create(data, metadata)`, ownership of both buffers is transferred to the payload. The payload will call `release()` on them when the payload itself is released. Therefore, after creating the payload, do not use or release the two original buffers again.

```java
ByteBuf data = Unpooled.buffer();
data.writeInt(1001);

ByteBuf metadata = Unpooled.buffer();
metadata.writeCharSequence("application=orders", StandardCharsets.UTF_8);

Payload payload = ByteBufPayload.create(data, metadata);
// From here on, payload owns data and metadata.
// Do not call data.release() or metadata.release() here.
```

If you need to keep an independent reference to a buffer after transferring ownership, increment the reference count before creating the payload:

```java
ByteBuf data = Unpooled.copiedBuffer("shared", StandardCharsets.UTF_8);
data.retain(); // Keep an extra reference for the caller.

Payload payload = ByteBufPayload.create(data);

// When payload is released, one reference is released.
// The caller must still release the reference it holds when finished.
```

Only use `retain()` when there truly are two owners with independent lifecycles. Holding unnecessary references prevents memory from being reclaimed.

## 5. Comparing DefaultPayload and ByteBufPayload

| Criterion | `DefaultPayload` | `ByteBufPayload` |
|---|---|---|
| Internal storage | `ByteBuffer` | Netty `ByteBuf` |
| Creation from string | UTF-8 default | UTF-8 default |
| Creation from `byte[]` / `ByteBuffer` | Holds a view of the input region | Wraps data in a `ByteBuf` |
| Creation from `ByteBuf` | Copies bytes and releases input buffer | Holds buffer directly and takes ownership |
| Reference counting | `retain()` / `release()` do not manage real lifecycle; `refCnt()` is always 1 | True reference counting; `release()` frees buffers when 0 |
| Thread safety | Not thread-safe | Underlying `ByteBuf` should also not be accessed concurrently without synchronization |
| Best suited for | Examples, small payloads, simple operations | Netty pipelines, binary data, and cases requiring buffer control |

Do not choose `ByteBufPayload` simply because its name sounds more optimal. The copying and memory management benefits only matter when the application properly manages ownership and reference counts. If you have no need to interact directly with Netty buffers, `DefaultPayload` usually keeps code easier to read.

## 6. Reading Data and Metadata as Strings

When data and metadata are UTF-8, convenience methods allow reading them directly:

```java
void printPayload(Payload payload) {
    String data = payload.getDataUtf8();

    String metadata = payload.hasMetadata()
        ? payload.getMetadataUtf8()
        : "<no metadata>";

    System.out.println("data = " + data);
    System.out.println("metadata = " + metadata);
}
```

`hasMetadata()` distinguishes metadata that was not sent from metadata that was sent with length 0. If metadata uses composite metadata, you cannot convert the entire byte region into a single UTF-8 string and expect to retrieve separated routes or tokens. In that case, use a decoder matching the metadata format.

Reading strings does not advance the reader index of the underlying `ByteBuf` used for manual reads. For binary data, explicitly check read positions and sizes before decoding.

## 7. Reading Binary Data with ByteBuf

`sliceData()` returns a view of the readable data portion. The view has its own reader index and writer index while sharing memory with the underlying buffer. The snippet below reads an integer and the remaining bytes:

```java
void readBinaryPayload(Payload payload) {
    ByteBuf data = payload.sliceData();

    if (data.readableBytes() < Integer.BYTES) {
        throw new IllegalArgumentException("Payload missing integer field");
    }

    int orderId = data.readInt();
    byte[] remaining = new byte[data.readableBytes()];
    data.readBytes(remaining);

    System.out.println("orderId = " + orderId);
    System.out.println("remaining bytes = " + remaining.length);
}
```

`sliceData()` does not increment the reference count. Therefore, only use the view while the original payload remains valid. If you need to pass data to an asynchronous flow or retain it after the payload is released, make a copy with `copy()` or take a retained slice and ensure you release it upon completion.

Example of keeping independent data by copying:

```java
byte[] copyData(Payload payload) {
    ByteBuf view = payload.sliceData();
    byte[] copy = new byte[view.readableBytes()];
    view.getBytes(view.readerIndex(), copy);
    return copy;
}
```

`getBytes(index, destination)` does not advance the view's reader index. If you use `readBytes(...)`, the view's reader index will advance. Use `copy()` when you need an independent `ByteBuf` instead of a byte array.

## 8. Lifecycle and Reference Counting

Netty's `ByteBuf` and `ByteBufPayload` use reference counts to determine when memory can be reclaimed. When a new `ByteBuf` is created, its reference count normally starts at 1. `retain()` increments the reference count; `release()` decrements it. When it reaches 0, the buffer is freed or returned to its allocator/pool.

```java
ByteBuf buffer = Unpooled.buffer();
buffer.writeInt(7);

assert buffer.refCnt() == 1;
buffer.retain();
assert buffer.refCnt() == 2;

buffer.release();
assert buffer.refCnt() == 1;

buffer.release();
assert buffer.refCnt() == 0;
```

With `ByteBufPayload`, the payload manages the data and metadata buffers. `payload.release()` decrements the payload's reference count; when it reaches 0, `ByteBufPayload` releases both internal buffers. Do not release the same reference twice. Accessing a buffer after its reference count reaches 0 can throw `IllegalReferenceCountException`.

`DefaultPayload` differs in that `refCnt()` returns 1 and `retain()`/`release()` do not alter memory lifecycle. Its content is stored in `ByteBuffer` and reclaimed via garbage collection. Therefore, calling `release()` on a `DefaultPayload` is no substitute for managing `ByteBuf` instances you allocated externally.

## 9. PayloadDecoder.DEFAULT and ZERO_COPY When Reading Incoming Payloads

RSocket Java lets you configure how incoming frames are turned into `Payload` instances:

| Decoder | Behavior | Application responsibility |
|---|---|---|
| `PayloadDecoder.DEFAULT` | Copies data and metadata out of the frame buffer | No need to track/release the frame buffer of incoming payloads |
| `PayloadDecoder.ZERO_COPY` | Data and metadata are retained slices of the frame buffer | Must release payloads once processing finishes |

`DEFAULT` is the default on `RSocketConnector` and `RSocketServer` in RSocket Java. `ZERO_COPY` can reduce copying and latency, but in exchange the application must precisely manage payload lifecycles. If you hold a payload in a cache, put it in a queue, or pass it to another scheduler, retain/copy appropriately and release exactly once.

Configuring the decoder on client and server:

```java
RSocketConnector connector = RSocketConnector.create()
    .payloadDecoder(PayloadDecoder.ZERO_COPY);

RSocketServer server = RSocketServer.create(acceptor)
    .payloadDecoder(PayloadDecoder.ZERO_COPY);
```

Enable `ZERO_COPY` only after all incoming payload processing paths have been audited for ownership. If a handler retains a `Payload` after its callback finishes without retaining or copying it, the buffer may already be freed when the handler accesses it later.

Example handling a response in zero-copy mode:

```java
Mono<String> readResponse(RSocket socket) {
    Payload request = DefaultPayload.create("hello");

    return socket.requestResponse(request)
        .map(response -> {
            try {
                return response.getDataUtf8();
            }
            finally {
                response.release();
            }
        });
}
```

When using `PayloadDecoder.DEFAULT`, calling `release()` on the received payload is unnecessary for reclaiming the frame buffer because data was already copied. Code can still safely call `release()` on `DefaultPayload`, since its `release()` does not decrement any reference count. When using `ZERO_COPY`, `finally` ensures the payload is released even if reading data throws an exception.

With `Flux<Payload>`, release each payload after processing:

```java
Flux<String> messages = socket.requestStream(
        DefaultPayload.create("start"))
    .map(payload -> {
        try {
            return payload.getDataUtf8();
        }
        finally {
            payload.release();
        }
    });
```

Do not store a received `Payload` or `ByteBuf` in a variable used after the callback returns unless you retain or copy it. If you only need a string or byte array, convert to an independent type immediately while the payload is still valid.

## 10. Using Payload in Request-Response

At RSocket Java's low-level API, `RSocket` takes a `Payload` and returns `Mono<Payload>` for request-response. Client-side example:

```java
RSocket client = /* connected RSocket */;

Mono<String> response = client
    .requestResponse(DefaultPayload.create(
        "ORD-1001",
        "operation=orders.find"
    ))
    .map(payload -> {
        try {
            return payload.getDataUtf8();
        }
        finally {
            payload.release();
        }
    });
```

On the responder side, you can read the request and build a response:

```java
RSocket responder = new AbstractRSocket() {
    @Override
    public Mono<Payload> requestResponse(Payload request) {
        String orderId;
        try {
            orderId = request.getDataUtf8();
        }
        finally {
            request.release();
        }

        return Mono.just(ByteBufPayload.create(
            "Received request for order " + orderId
        ));
    }
};
```

In this example, the input payload is read and released in `finally`, which works even when the server enables `ZERO_COPY`. A new response is created and returned to the RSocket runtime to send. When passing a payload into an interaction API or returning a payload from a responder, adhere to the RSocket API's ownership contract; do not continue reading or releasing a payload whose ownership has been transferred to the runtime.

## 11. Common Mistakes When Creating and Reading Payloads

| Issue | Cause | Fix |
|---|---|---|
| Receiver reads garbled characters | Peers disagree on charset or MIME type | Use UTF-8 consistently or declare charset explicitly |
| Cannot read route from metadata | Metadata is only an arbitrary string, not encoded as routing/composite metadata | Use the corresponding metadata encoder and MIME type |
| `IllegalReferenceCountException` | Using `ByteBuf`/payload after release | Check ownership; never use buffers after release |
| Memory leak when using ZERO_COPY | Forgetting to release incoming payloads | Release in `finally` or an appropriate operator |
| Buffer freed prematurely | Passing an unretained slice to asynchronous processing | Use `retainedSlice()`/`retain()` or make an independent copy |
| Double release | Both creator and receiver think they own the same reference | Define clear ownership transfer and release points |
| Payload mutates unexpectedly | Sharing a byte array or buffer and modifying it elsewhere | Treat input data regions as immutable or make a copy |

One special note: `DefaultPayload.create(ByteBuf)` copies data and releases the input buffer; `ByteBufPayload.create(ByteBuf)` holds the buffer directly and transfers ownership to the payload. Confusing these two behaviors easily leads to double releases or accessing freed buffers.

## 12. Checklist Before Using Payload in Production

- [ ] Data and metadata have schemas, charsets, and MIME types agreed upon between both peers.
- [ ] Use `hasMetadata()` to distinguish absent metadata from empty metadata.
- [ ] Use `getDataUtf8()`/`getMetadataUtf8()` for UTF-8 content; use `ByteBuf` for binary data.
- [ ] Do not directly modify byte regions owned by a payload unless intentional.
- [ ] Know whether a factory method copies, wraps, or takes ownership of buffers.
- [ ] With `ByteBufPayload`, every `retain()` must have a matching `release()`.
- [ ] Do not pass `sliceData()` or `sliceMetadata()` to asynchronous processing without retaining or copying.
- [ ] With `PayloadDecoder.ZERO_COPY`, release incoming payloads after processing completes.
- [ ] Do not release a payload after transferring ownership to the RSocket runtime.
- [ ] Write tests covering empty data, absent metadata, empty metadata, large payloads, and decoding errors.

`DefaultPayload` makes it fast to build payloads from common Java data types. `ByteBufPayload` fits direct Netty work where lower-level memory control is required. Whichever implementation you choose, what matters is reading the data/metadata regions accurately, agreeing on encoding, and knowing clearly who owns each buffer at every point in time.

## References

- [RSocket Java 1.1.5 — DefaultPayload API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/util/DefaultPayload.html)
- [RSocket Java 1.1.5 — ByteBufPayload API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/util/ByteBufPayload.html)
- [RSocket Java — DefaultPayload source](https://github.com/rsocket/rsocket-java/blob/master/rsocket-core/src/main/java/io/rsocket/util/DefaultPayload.java)
- [RSocket Java — ByteBufPayload source](https://github.com/rsocket/rsocket-java/blob/master/rsocket-core/src/main/java/io/rsocket/util/ByteBufPayload.java)
- [RSocket Java — PayloadDecoder and RSocketConnector](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html)
