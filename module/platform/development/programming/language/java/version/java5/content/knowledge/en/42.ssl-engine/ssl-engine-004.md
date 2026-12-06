# wrap, unwrap, and SSLEngineResult

## 1. What problem does SSLEngine solve?

`javax.net.ssl.SSLEngine` is a JSSE API that allows applications to process the TLS protocol without tightly coupling encryption to a specific socket. The API accepts application data, produces or consumes TLS records, and reports the status of the handshake, data transfer, or connection closure.

`SSLEngine` was introduced in Java 5 and remains a standard API in modern JDKs. It is especially useful when building non-blocking servers/clients with NIO, event loops, or custom transports.

The important point is that `SSLEngine` does not read or write sockets itself. The application must manage network I/O, `ByteBuffer`s, when to call `wrap()` and `unwrap()`, as well as handshake tasks delegated by the engine.

In module `JAVA_VERSION_JAVA5`, the lesson focuses on three components:

- `wrap()` converts application data into TLS data to send over the network.
- `unwrap()` decrypts TLS data received from the network into application data.
- `SSLEngineResult` reports the outcome of each call, including status, handshake status, and the number of bytes consumed/produced.

After this lesson, you can:

1. Describe the data direction of wrap and unwrap.
2. Correctly read `Status`, `HandshakeStatus`, `bytesConsumed()`, and `bytesProduced()`.
3. Manage ByteBuffers by read mode/write mode and handle partial I/O.
4. Distinguish `BUFFER_UNDERFLOW`, `BUFFER_OVERFLOW`, `CLOSED`, and `OK`.
5. Drive the TLS handshake, including delegated tasks and states requiring further wrap/unwrap.
6. Handle TLS shutdown using `close_notify`.
7. Configure modern TLS, validate certificates, and verify hostnames properly.
8. Organize an event loop without busy-spinning, without losing data, and without calling the engine concurrently.

## 2. Position of SSLEngine in the TLS flow

A TLS connection has two sides: client and server. Each side owns an `SSLEngine` along with that connection's buffers. The application transports TLS bytes between the two sides using a socket, channel, or other transport.

```mermaid
flowchart LR
    A["Ứng dụng gửi plaintext"] --> B["ByteBuffer nguồn"]
    B --> C["SSLEngine.wrap()"]
    C --> D["Network ByteBuffer"]
    D --> E["Socket / Channel"]
    E --> F["Network ByteBuffer phía nhận"]
    F --> G["SSLEngine.unwrap()"]
    G --> H["Plaintext ByteBuffer"]
    H --> I["Ứng dụng nhận dữ liệu"]
```

Data direction:

| API | Source buffer | Destination buffer | Meaning |
| --- | --- | --- | --- |
| `wrap(src, dst)` | Application plaintext | TLS record to send | Encrypts and packages application data |
| `unwrap(src, dst)` | TLS record received from network | Application plaintext | Parses record, decrypts, and returns application data |

During the handshake, the engine also uses `wrap()` and `unwrap()` to produce/consume TLS control messages. Therefore, not every byte produced by `wrap()` is application data; it may be a handshake message or alert.

`SSLEngine` does not manage the TCP connection, does not flush the channel itself, and does not decide which thread reads the socket. That is the responsibility of the transport layer.

## 3. What does SSLEngineResult contain?

Each call to `wrap()` or `unwrap()` returns an `SSLEngineResult`. The result has four main pieces of information:

| Method | Meaning |
| --- | --- |
| `getStatus()` | Data processing status of the call |
| `getHandshakeStatus()` | Handshake status after the call |
| `bytesConsumed()` | Number of bytes consumed from the source buffer |
| `bytesProduced()` | Number of bytes written to the destination buffer |

Example:

```java
SSLEngineResult result = engine.wrap(applicationData, networkOut);

System.out.println("status = " + result.getStatus());
System.out.println("handshake = " + result.getHandshakeStatus());
System.out.println("consumed = " + result.bytesConsumed());
System.out.println("produced = " + result.bytesProduced());
```

The counters provide concrete evidence of how far the engine has progressed. Do not assume a single call processes the entire source buffer. Remaining data must be retained to continue next time.

`SSLEngineResult` is the outcome of a single operation, not a long-lived connection state. After each call, read the result and update the event loop state.

## 4. Status: buffer processing outcome

`SSLEngineResult.Status` has four values:

| Status | Meaning | Common handling |
| --- | --- | --- |
| `OK` | Operation completed under current state | Check bytes consumed/produced and handshake status |
| `BUFFER_UNDERFLOW` | Source data is insufficient to process a complete required unit | Retain remaining bytes and read more network data |
| `BUFFER_OVERFLOW` | Destination buffer does not have enough space | Increase destination buffer capacity then continue trying the remaining data |
| `CLOSED` | Engine has closed the corresponding direction or the operation encountered a closed state | Handle final data, alerts, and connection closing lifecycle |

`BUFFER_UNDERFLOW` typically appears when `unwrap()` receives a partial TLS record. This is not necessarily a protocol error; data may simply be arriving across multiple socket reads.

`BUFFER_OVERFLOW` can happen when `wrap()` needs more room for a TLS packet or `unwrap()` needs more room for plaintext. Initial buffer capacity should be based on `SSLSession.getPacketBufferSize()` and `getApplicationBufferSize()`, while still having a mechanism to grow buffers when needed.

`CLOSED` does not mean the application may ignore bytes produced in the same result. Check `bytesProduced()` and flush final TLS data before closing the transport.

## 5. HandshakeStatus: what does the engine want the application to do next?

`SSLEngineResult.HandshakeStatus` describes the next step of the handshake:

| Value | Meaning | Application action |
| --- | --- | --- |
| `NEED_WRAP` | Engine needs to generate TLS data to send out | Call `wrap()`, then write bytes to the network |
| `NEED_UNWRAP` | Engine needs to receive TLS data from the peer | Read from network then call `unwrap()` |
| `NEED_TASK` | Engine has delegated tasks to run | Retrieve tasks via `getDelegatedTask()` and execute them |
| `FINISHED` | Handshake just completed in the current operation | Transition connection to data-ready state when result confirms |
| `NOT_HANDSHAKING` | Currently no handshake to process | Can process application data, while still monitoring status after each operation |

There is an important API detail: `FINISHED` is reported in `SSLEngineResult.getHandshakeStatus()` of the operation that completes the handshake; it is not returned by `SSLEngine.getHandshakeStatus()`. When calling the getter on the engine afterward, the status is typically `NOT_HANDSHAKING`.

On JDK 9 and later, `NEED_UNWRAP_AGAIN` is added. This status means the engine needs to continue unwrapping data already in its internal state without waiting for more bytes from the socket. The event loop must call `unwrap()` again instead of registering to wait for a new read.

Do not infer that the handshake is complete solely from `Status.OK`. A wrap call can return `OK` while the handshake still needs tasks, unwrap, or another wrap.

## 6. wrap(): encrypting plaintext into TLS records

`wrap()` takes plaintext in the source buffer and writes generated TLS data into the destination buffer:

```java
ByteBuffer applicationOut = ByteBuffer.wrap(
        "hello".getBytes("UTF-8"));

ByteBuffer networkOut =
        ByteBuffer.allocate(engine.getSession().getPacketBufferSize());

SSLEngineResult result = engine.wrap(applicationOut, networkOut);

System.out.println("consumed = " + result.bytesConsumed());
System.out.println("produced = " + result.bytesProduced());
```

After the call:

- Source position advances by the number of bytes the engine consumed.
- Destination position advances by the number of TLS bytes produced.
- Destination is in write mode and must be flipped before writing to the channel.
- Source may still have unconsumed data.

During the handshake, the application also calls `wrap()` with an empty source so the engine generates ClientHello, handshake messages, or alerts according to its state:

```java
ByteBuffer empty = ByteBuffer.allocate(0);
ByteBuffer networkOut =
        ByteBuffer.allocate(engine.getSession().getPacketBufferSize());

SSLEngineResult result = engine.wrap(empty, networkOut);
```

When `getHandshakeStatus()` is `NEED_WRAP`, generating and sending handshake bytes must usually take priority. Do not inject application plaintext into the middle of the handshake if the state machine does not yet permit it.

## 7. unwrap(): decrypting TLS records into plaintext

`unwrap()` takes TLS bytes from the network and writes plaintext into the destination buffer:

```java
ByteBuffer networkIn = ByteBuffer.wrap(receivedTlsBytes);
ByteBuffer applicationIn =
        ByteBuffer.allocate(engine.getSession().getApplicationBufferSize());

SSLEngineResult result = engine.unwrap(networkIn, applicationIn);

System.out.println("consumed = " + result.bytesConsumed());
System.out.println("produced = " + result.bytesProduced());
```

After the call:

- Network source advances by the number of TLS bytes consumed.
- Application destination advances by the number of plaintext bytes produced.
- Destination needs flipping for the application to read plaintext.
- A TLS record may be incomplete; the engine may return `BUFFER_UNDERFLOW` and leave unconsumed bytes in source.

An unwrap call may also consume a handshake message instead of returning plaintext. Always handle both `Status` and `HandshakeStatus`.

Do not pass bytes directly from the network buffer to the business layer. Only data successfully decrypted by the engine into the application buffer may be passed to the upper parser or protocol.

## 8. ByteBuffer: read mode and write mode

Most errors when integrating `SSLEngine` come from using `ByteBuffer` state incorrectly.

- **Write mode:** writing data into the buffer; position advances, limit typically equals capacity.
- **Read mode:** reading written data; call `flip()` to set limit to position and position to 0.
- **compact():** keeps the unread portion, shifts it to the start of the buffer, and switches to write mode.
- **clear():** discards the current data state and prepares to write from the start; only use when no bytes need to be kept.

The four buffers typically follow this lifecycle:

| Buffer | Data | Common lifecycle |
| --- | --- | --- |
| `applicationOut` | Plaintext waiting to be encrypted | Application writes → flip → wrap → compact |
| `networkOut` | TLS bytes waiting to be sent | wrap writes → flip → channel write → compact if remaining |
| `networkIn` | TLS bytes just received | channel read writes → flip → unwrap → compact |
| `applicationIn` | Plaintext just decrypted | unwrap writes → flip → application reads → compact/clear |

Example with a plaintext buffer waiting to be sent:

```java
applicationOut.flip();

SSLEngineResult result =
        engine.wrap(applicationOut, networkOut);

// Giữ lại plaintext chưa được wrap.
applicationOut.compact();
```

Example with a TLS buffer received from a socket:

```java
networkIn.flip();

SSLEngineResult result =
        engine.unwrap(networkIn, applicationIn);

// Giữ lại TLS bytes chưa được tiêu thụ.
networkIn.compact();
```

Do not call `clear()` on a network buffer still holding unprocessed TLS bytes or an output buffer still holding unsent bytes. Doing so silently loses data from a record or handshake.

## 9. Handling partial network I/O

A non-blocking socket channel may read or write fewer bytes than requested. A single `write()` does not guarantee sending the entire buffer; a single `read()` does not guarantee receiving a full TLS record.

For network output:

1. After wrap, call `flip()`.
2. Call channel write.
3. If bytes remain in the buffer, retain them and wait until the channel is ready to write more.
4. Only compact or clear according to the exact remaining byte count.

```java
networkOut.flip();

while (networkOut.hasRemaining()) {
    int written = socketChannel.write(networkOut);

    if (written == 0) {
        // Non-blocking channel chưa ghi thêm được.
        // Giữ buffer và chờ OP_WRITE.
        break;
    }
}

networkOut.compact();
```

For network input, read more into the free space of the buffer in write mode. When data arrives, flip before unwrap; after unwrap, compact to retain the unconsumed portion.

Do not use a busy-wait loop when the channel returns 0. With non-blocking NIO, register the appropriate readiness and return control to the event loop.

## 10. BUFFER_UNDERFLOW: retaining data and reading more

`BUFFER_UNDERFLOW` indicates that the data currently in source is insufficient for the engine to complete the unwrap operation. For example, a TLS record may be split across multiple TCP segments or multiple reads.

Workflow:

1. Check `bytesConsumed()` and `bytesProduced()`.
2. Retain all unconsumed source bytes.
3. Compact network input to shift remaining bytes to the start of the buffer.
4. Read more data into the free space.
5. Flip and call unwrap again.

If the buffer is already full yet still underflows, capacity may need to be increased because the record or data to process is larger than the current free space. Use `SSLSession.getPacketBufferSize()` as a size hint, not as the sole limit for all situations.

Do not discard unconsumed bytes and continue reading the next record. The TLS record stream must be fed to the engine in exact byte order.

If the socket returns EOF before the peer sends TLS close_notify, handle it as an abnormally truncated connection per application policy; do not assume this is a clean TLS close.

## 11. BUFFER_OVERFLOW: growing the destination buffer

`BUFFER_OVERFLOW` means destination does not have enough capacity for the current operation. You must grow destination and continue with the unprocessed data.

- For `wrap()`, the destination buffer is network output; reference `session.getPacketBufferSize()`.
- For `unwrap()`, the destination buffer is application output; reference `session.getApplicationBufferSize()`.

When increasing size, data already written in the old buffer must be preserved:

```java
private static ByteBuffer growWriteBuffer(
        ByteBuffer oldBuffer,
        int minimumCapacity) {

    int newCapacity = Math.max(
            oldBuffer.capacity() * 2,
            minimumCapacity);

    ByteBuffer larger = ByteBuffer.allocate(newCapacity);

    oldBuffer.flip();
    larger.put(oldBuffer);

    return larger;
}
```

The helper above assumes the old buffer is in write mode and data from position 0 to current position needs to be preserved. If the buffer is in read mode, design a corresponding helper and retain the unread portion; do not use one helper without considering mode.

After growing, continue the operation with the remaining source portion. Always check the consumed/produced counters to avoid resending bytes already consumed by the engine or dropping produced bytes.

## 12. Handshake as a state machine

Before exchanging application data, both sides must negotiate the TLS session. It can be actively initiated via `beginHandshake()` after configuring mode and SSL parameters.

Basic state machine:

```mermaid
stateDiagram-v2
    [*] --> NEED_WRAP
    NEED_WRAP --> NEED_UNWRAP: wrap và gửi TLS bytes
    NEED_UNWRAP --> NEED_TASK: unwrap yêu cầu delegated task
    NEED_UNWRAP --> NEED_WRAP: unwrap xong, engine cần gửi tiếp
    NEED_TASK --> NEED_WRAP: task hoàn tất và engine cần wrap
    NEED_TASK --> NEED_UNWRAP: task hoàn tất và engine cần unwrap
    NEED_UNWRAP --> NOT_HANDSHAKING: handshake hoàn tất
    NEED_WRAP --> NOT_HANDSHAKING: result báo FINISHED
    NOT_HANDSHAKING --> [*]
```

The actual state depends on TLS version, client/server role, certificate authentication, provider, and the outcome of each operation. Do not hard-code a fixed sequence of steps for every handshake.

The control loop should read `engine.getHandshakeStatus()`, perform the exact requested action, and then read the status again after receiving the result. If there are asynchronous delegated tasks, only resume the engine once the tasks have finished.

## 13. Handling each HandshakeStatus

An event loop typically has corresponding handling branches:

- `NEED_WRAP`: call `wrap()` with an empty buffer to produce handshake bytes, then write out as much network output as the channel permits.
- `NEED_UNWRAP`: if no network bytes are available yet, wait to read; if available, call `unwrap()`.
- `NEED_TASK`: retrieve and run delegated tasks.
- `NEED_UNWRAP_AGAIN`: call `unwrap()` again without waiting for a new socket read.
- `NOT_HANDSHAKING`: handshake currently requires no control steps; application data can be processed while continuing to monitor the engine.
- `FINISHED`: observed only via the result of the just-completed operation, then mark handshake complete in connection state.

`NEED_UNWRAP_AGAIN` was added in Java 9. Code that must compile on older runtimes cannot reference this enum constant; when running on modern JDKs, that state must be handled to avoid waiting indefinitely for an unnecessary network event.

Do not call unwrap when there are no bytes yet just because the status is NEED_UNWRAP; wait for data. The exception is NEED_UNWRAP_AGAIN, where the engine asks to retry unwrap with existing internal state.

## 14. Delegated tasks and NEED_TASK

Some handshake steps require additional work such as verifying a certificate chain or handling cryptographic tasks. The engine reports `NEED_TASK` and supplies Runnables via `getDelegatedTask()`.

Simple example:

```java
Runnable task;
while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
```

In a server with an event loop, potentially time-consuming work should not run directly on the I/O thread. Tasks can be submitted to a bounded executor; when all tasks finish, wake up the connection/event loop to read the handshake status again.

Principles:

- Retrieve all tasks currently provided by the engine.
- Do not skip tasks and continue wrap/unwrap as if the handshake were ready.
- Do not leave the delegated task queue unbounded.
- Associate tasks with the right connection and do not concurrently run other operations on the same engine while state is being processed by a task.
- Handle exceptions from tasks according to the connection's TLS lifecycle.

Tasks may involve certificate validation and can be CPU-intensive. Concurrency must be limited so a surge of handshakes does not exhaust the worker pool.

## 15. Initializing SSLEngine and modern TLS configuration

`SSLEngine` is created from `SSLContext`. The context needs to be initialized with KeyManager and TrustManager suitable for the application's role.

Client-side example:

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;

SSLContext context = createConfiguredSslContext();

SSLEngine engine =
        context.createSSLEngine("api.example.com", 443);

engine.setUseClientMode(true);

SSLParameters parameters = engine.getSSLParameters();
parameters.setProtocols(new String[] {
        "TLSv1.3",
        "TLSv1.2"
});
parameters.setEndpointIdentificationAlgorithm("HTTPS");

engine.setSSLParameters(parameters);
engine.beginHandshake();
```

The example uses modern JDK APIs. `setEndpointIdentificationAlgorithm("HTTPS")` tells JSSE to check the hostname according to HTTPS rules during the handshake. Checking only the certificate chain is not enough if the application connects to a specific hostname.

For a server, call `setUseClientMode(false)` before the handshake. If mutual TLS is required, configure client authentication via SSLParameters and an appropriate TrustManager. Do not enable client authentication if the contract does not require it.

Only allow TLS versions and cipher suites per the system's current security policy. TLS 1.2 and TLS 1.3 are common choices today; do not enable SSLv3 or TLS 1.0/1.1 for new systems. Specific capabilities depend on the JDK, provider, and deployment configuration.

## 16. Application data after handshake

Once the handshake completes, the application can exchange plaintext via wrap and unwrap. However, TLS 1.3 may have post-handshake activity; you should not assume all handshake statuses only appear once when the connection starts.

Before sending data:

1. Ensure the handshake has completed according to engine results.
2. Confirm network output has no old unsent TLS bytes remaining.
3. Put plaintext into the application output buffer.
4. Call wrap and retain unconsumed plaintext.
5. Send all TLS bytes using partial-write handling.

When receiving data:

1. Read bytes from the network into the network input buffer.
2. Call unwrap according to engine state.
3. Handle handshake status and any alerts.
4. Pass produced plaintext to the upper protocol layer.
5. Retain unconsumed TLS bytes for subsequent processing.

An unwrap call may produce many plaintext bytes or none if it only processed a handshake/control message. Do not treat bytesProduced equal to 0 as an error if the handshake is still making progress.

## 17. Closing TLS connections properly

Closing the TCP socket immediately can lose the TLS close alert. TLS has a clean shutdown mechanism using `close_notify`.

To initiate closing the outbound direction:

```java
engine.closeOutbound();
```

Then continue calling `wrap()` with an empty buffer when the engine needs to generate the alert, and send all network output before closing the transport. Simply calling closeOutbound without flushing the generated TLS bytes does not complete the shutdown process.

The inbound side needs to monitor for the close alert from the peer. `closeInbound()` may throw `SSLException` if the peer closes the transport without sending the close_notify expected by the engine. Distinguish a clean TLS close from an abruptly cut TCP connection; trailing data may be truncated.

Important methods:

| Method | Meaning |
| --- | --- |
| `closeOutbound()` | Initiates closing the TLS outbound direction |
| `isOutboundDone()` | Checks whether the outbound direction is finished according to the engine |
| `closeInbound()` | Marks the inbound direction closed |
| `isInboundDone()` | Checks whether the inbound direction is finished |
| `isDone()` does not exist on result; use engine state and connection lifecycle | Avoid confusing result API with engine state |

`SSLEngine` does not close the socket/channel itself. The transport layer decides when to close after TLS alerts and pending data have been processed.

## 18. Buffer sizing and memory management

`SSLSession` provides suggested sizes:

- `getPacketBufferSize()`: capacity required to hold TLS packets/records.
- `getApplicationBufferSize()`: suggested capacity for decrypted application data.

These values can be used for initial allocation:

```java
SSLSession session = engine.getSession();

ByteBuffer networkIn =
        ByteBuffer.allocate(session.getPacketBufferSize());

ByteBuffer networkOut =
        ByteBuffer.allocate(session.getPacketBufferSize());

ByteBuffer applicationIn =
        ByteBuffer.allocate(session.getApplicationBufferSize());

ByteBuffer applicationOut =
        ByteBuffer.allocate(session.getApplicationBufferSize());
```

These are starting sizes, not a reason to omit overflow handling. Session sizes can change based on negotiated parameters or the provider. Always handle BUFFER_OVERFLOW by growing buffers while preserving data.

In a multi-connection server, direct buffers can reduce copies on some I/O paths but consume native memory and require measurement. Use pooling only with clear ownership, avoiding buffer reuse before the previous connection has finished sending/reading.

Set total buffer limits based on connection count and back-pressure. If each connection holds several large buffers, total heap/native memory can grow rapidly even if each individual buffer is valid.

## 19. Thread safety and event-loop integration

Do not share an `SSLEngine` across multiple threads calling `wrap()`/`unwrap()` concurrently. Handshake state, sequence numbers, buffers, and close state are tightly bound to each connection.

A manageable design is for each connection to have an owner event loop:

- The owner manages the engine and four buffer groups.
- I/O readiness is routed to the owner.
- Delegated tasks run on a separate executor.
- When tasks finish, the owner is woken up to resume the state machine.
- Application threads submit plaintext via a bounded queue to the owner instead of calling wrap directly.

Do not let delegated tasks hold locks while waiting for I/O or invoke callbacks back into the engine on another thread. Clearly define who owns the engine and buffers at any given time.

When a channel cannot read/write, register readiness and return to the event loop. Do not loop infinitely with bytesConsumed/bytesProduced equal to 0; if there is no progress and no tasks to run, wait for the appropriate event.

## 20. Error handling and diagnostics

Wrap/unwrap operations and handshakes can throw `SSLException` or a subtype. Distinguish protocol errors, certificate errors, I/O errors, and buffer programming errors.

Some error categories:

- `SSLHandshakeException`: handshake failed, e.g. certificate or protocol negotiation unsuccessful.
- `SSLPeerUnverifiedException`: peer identity has not been verified or authentication info cannot be retrieved.
- `SSLProtocolException`: invalid protocol data or state.
- `SSLException`: general TLS/JSSE error.

Log enough for operations without logging sensitive plaintext, private keys, session secrets, or full packets. Useful fields include internal connection ID, role, negotiated protocol/cipher after handshake, result status, handshake status, bytes consumed/produced, and exception type.

Do not downgrade TLS version or disable hostname/certificate verification just to make the handshake succeed. Find the root cause in the trust store, hostname, certificate chain, system time, protocol policy, or server configuration.

## 21. Testing wrap, unwrap, and SSLEngineResult

Both unit and integration tests should cover the state machine and buffer lifecycle.

| Scenario | What to verify |
| --- | --- |
| Successful handshake | Client/server engines reach completion state |
| Handshake requiring tasks | All delegated tasks are run before continuing |
| Fragmented network records | BUFFER_UNDERFLOW retains bytes and reads more |
| Destination too small | BUFFER_OVERFLOW grows buffer without losing data |
| Partial channel write | Remaining TLS bytes are sent on the next pass |
| Multiple records in one read | Unwrap loops until data is exhausted or more reads are needed |
| TLS 1.3 | State machine handles modern states, including NEED_UNWRAP_AGAIN when returned by provider |
| Peer sends close_notify | Inbound direction ends cleanly |
| Peer cuts TCP abruptly | Distinguish truncation from a clean TLS close |
| Certificate with wrong hostname | Handshake fails when HTTPS endpoint identification is enabled |
| Multiple concurrent connections | Engines/buffers are not cross-used between connections |

You can create two SSLEngines in tests, one in client mode and one in server mode, and pass network output bytes from one to network input of the other via in-memory buffers. This allows testing the state machine without opening network ports.

Integration tests still need test certificates and valid trust chains. Do not use a TrustManager that accepts all certificates in tests and accidentally carry that configuration into production.

When testing partial I/O, deliberately limit the number of bytes read/written per turn and split TLS records into small chunks. This catches bugs that tests transferring whole buffers often miss.

## 22. Common errors and fixes

| Error | Consequence | Fix |
| --- | --- | --- |
| Thinking SSLEngine reads/writes sockets itself | Data is not transported | Manage channels and network buffers yourself |
| Reversing wrap/unwrap directions | Data flows the wrong way | wrap: plaintext → TLS; unwrap: TLS → plaintext |
| Not flipping before reading or unwrapping | Engine sees wrong limit/position | Follow read/write mode rules |
| Clearing buffer with unprocessed bytes | Loses TLS records or plaintext | Use compact and retain the remainder |
| Assuming one write sends everything | TLS bytes get left behind | Handle partial writes and wait for OP_WRITE |
| Treating BUFFER_UNDERFLOW as a fatal error | Closes connection even though record only arrived partially | Keep bytes, read more, then unwrap again |
| Treating BUFFER_OVERFLOW as a protocol error | Discards valid data | Grow destination buffer and retry |
| Checking only Status.OK | Misses handshake needing continuation | Check HandshakeStatus as well |
| Skipping NEED_TASK | Handshake hangs or fails | Run delegated tasks |
| Waiting for socket read on NEED_UNWRAP_AGAIN | Event loop can wait forever | Unwrap again immediately per engine state |
| Sharing engine across threads | Races and corrupted TLS state | Single owner serializing operations per connection |
| Closing TCP before close_notify | Peer may see truncation | Flush TLS close alert before closing transport |
| Disabling hostname verification | Accepts wrong peer | Enable endpoint identification and proper trust |
| Using old TLS arbitrarily for compatibility | Reduces connection protection | Follow system's current TLS policy |

## 23. Self-assessment exercises

### Exercise 1. Data direction

How do `wrap()` and `unwrap()` differ?

**Answer:** wrap takes application plaintext and produces TLS bytes to send; unwrap takes TLS bytes and produces plaintext for the application.

### Exercise 2. Counters

What do `bytesConsumed()` and `bytesProduced()` indicate?

**Answer:** Number of source bytes consumed by the engine and number of destination bytes written by the engine in the current call.

### Exercise 3. Underflow

`unwrap()` returns BUFFER_UNDERFLOW when the network buffer has received only part of a record. What should the application do?

**Answer:** Retain unconsumed bytes with compact, read more into the free space, flip, then unwrap again.

### Exercise 4. Overflow

`wrap()` returns BUFFER_OVERFLOW. Which buffer needs to be handled?

**Answer:** The network destination buffer needs more capacity; preserve already produced data and continue with the unconsumed plaintext portion.

### Exercise 5. Delegated task

When handshake status is NEED_TASK, can you immediately continue calling wrap/unwrap?

**Answer:** No. Retrieve and run delegated tasks; only continue the state machine after the tasks finish.

### Exercise 6. NEED_UNWRAP_AGAIN

On JDKs supporting this status, why not wait for a socket read?

**Answer:** The engine may have internal data that needs further unwrapping without needing new bytes from the network. Call unwrap again as requested by the engine.

### Exercise 7. Hostname verification

Why is checking the certificate chain insufficient for an HTTPS client?

**Answer:** The client must also verify that the identity in the certificate matches the target hostname. Configure the HTTPS endpoint identification algorithm before the handshake.

### Exercise 8. Closing the connection

Why must close_notify be sent before cleanly closing TCP?

**Answer:** close_notify signals to the TLS peer that the outbound direction has ended intentionally. Abruptly closing TCP may be seen as truncated data.

## 24. Production checklist

1. Does SSLContext have KeyManager/TrustManager appropriate for its role?
2. Are client/server modes set before beginHandshake?
3. Do protocols and cipher suites follow current TLS policy?
4. Does the HTTPS client enable hostname verification?
5. Does each connection have its own engine and buffer state?
6. Are wrap/unwrap used in the correct data directions?
7. Are ByteBuffers flipped/compacted/cleared at the right times?
8. Are unconsumed bytes retained after partial I/O and underflow?
9. Are destination buffers safely grown on overflow?
10. Are Status, HandshakeStatus, and byte counters checked after every call?
11. Are NEED_TASK and NEED_UNWRAP_AGAIN handled on supporting JDKs?
12. Does the event loop avoid busy-spinning when a channel makes no progress?
13. Does the delegated task executor have a bounded queue?
14. Does a single owner serialize operations on each engine?
15. Is pending TLS output flushed before closing the channel?
16. Are close_notify and truncation distinguished?
17. Are buffer memory and concurrent connections bounded?
18. Do tests cover fragmented records, partial writes, overflow, underflow, handshake, and close?

## 25. References

- [Java SE 26 API — SSLEngine](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html): wrap, unwrap, handshake, delegated tasks, buffers, and lifecycle.
- [Java SE 26 API — SSLEngineResult](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngineResult.html): Status, HandshakeStatus, bytesConsumed, and bytesProduced.
- [Java SE 26 API — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): TLS protocols, client authentication, and endpoint identification.
- [Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): JSSE architecture, TLS context, certificates, and security configuration.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS 1.3 handshake, record protocol, alerts, and close_notify.

**Key takeaway:** wrap converts plaintext to TLS bytes; unwrap converts TLS bytes to plaintext. SSLEngineResult indicates how many bytes the engine consumed/produced and which handshake step is needed next. Maintain proper ByteBuffer state, handle partial I/O, underflow/overflow, delegated tasks, and close_notify; SSLEngine does not replace transport, hostname verification, or secure TLS policy.
