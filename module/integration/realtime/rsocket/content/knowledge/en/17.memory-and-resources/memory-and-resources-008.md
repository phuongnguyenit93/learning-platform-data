# Setting Memory Limits for Buffers, Fragmentation, and Resume

An RSocket connection can hold multiple concurrent streams, transmit large payloads across multiple frames, and store unacknowledged frames to support session resumption. Each capability consumes memory. Setting only a JVM heap limit without bounding buffers per session, payload, stream, and total connections can allow a traffic burst or a group of disconnected clients to push memory past expected bounds.

Memory management for RSocket requires looking at the entire data path: application buffers, Reactor queues, payloads being serialized, fragments being reassembled, Netty ByteBufs, replay buffers for resumption, and session metadata. These regions may live on the heap or in direct memory, and some allocators retain released regions for reuse.

This lesson guides you through budgeting memory, setting limits for each buffer type, sizing replay and reassembly buffers, coordinating payload limits with backpressure, and monitoring heap/direct memory in Java and Spring Boot.

## 1. Memory Map of an RSocket Application

An RSocket application typically has multiple layers holding data simultaneously:

```mermaid
flowchart TD
    A[Application creates payload] --> B[Application queue / Reactor operators]
    B --> C[Serialization and payload buffer]
    C --> D[Netty ByteBuf / transport buffers]
    D --> E[Network]
    E --> F[Netty inbound buffers]
    F --> G[Fragment reassembly if payload is fragmented]
    G --> H[Stream handler and application queue]
    I[Outbound replay buffer] --> D
    J[Session registry / resume metadata] --> I
    K[Flow-control demand] --> B
    K --> H
```

Key memory groups:

| Group | Example | Risk If Unbounded |
|---|---|---|
| Application buffer | Event lists, upload queues, unwritten batches | Queue grows with producer-consumer speed mismatch |
| Reactor/operator queue | `publishOn`, `flatMap` prefetch, backpressure buffers | More items retained than the application expects |
| Payload/serialization | Encoded objects, byte array copies, metadata | A single large payload may create multiple copies during encode/decode |
| Netty ByteBuf | Heap/direct buffers and pooled allocator | Direct memory growth, buffers held due to missing release |
| Fragment reassembly | Fragments of a logical payload being assembled | One large payload requires memory matching the full payload |
| Replay buffer | Outbound frames not yet acknowledged by peer | Prolonged disconnects cause replay data to accumulate |
| Session/stream state | Resume tokens, stream registries, demand, timers | Resumable sessions accumulate without bound |

Do not treat `-Xmx` as the sole memory limit. The process also uses direct memory, metaspace, thread stacks, code cache, TLS/native allocations, and networking library memory. In containers, the sum of these regions must fit inside the container memory limit with adequate headroom.

## 2. Budgeting Before Configuring

Start from the number of concurrent connections/sessions and the maximum data each session may hold. Budgets need both per-session limits and process-wide limits.

A simple estimation model:

\[
M_{total} = M_{base} + N_{sessions} \times M_{session} + M_{shared}
\]

Where:

- \(M_{base}\): baseline memory of the JVM, Spring, Netty, codecs, and services.
- \(N_{sessions}\): concurrent RSocket sessions, including connected sessions and sessions awaiting resume.
- \(M_{session}\): data/buffer/metadata budget for a single session.
- \(M_{shared}\): shared queues, caches, or buffers outside individual session scope.

Per-session budget can be broken down as:

\[
M_{session} = B_{replay} + B_{reassembly} + B_{stream} + B_{metadata}
\]

This is a planning model, not an exact allocator measurement formula. Some buffers may be shared or accounted for at the transport layer; some payloads may exist simultaneously in multiple forms during encode/decode. Measure actual peak memory and add a safety margin.

### 2.1. Capacity example

Suppose a server is expected to retain 400 sessions. Each session is allocated up to:

- 2 MiB replay buffer.
- 1 MiB for active fragment reassembly.
- 256 KiB for stream/application queues.
- 64 KiB for metadata and session state.

The raw budget per session is 3.3125 MiB. Multiplying by 400 sessions yields about 1,294 MiB, excluding baseline memory, shared buffers, serialization copies, and headroom. Adding 256 MiB baseline memory and a 30% safety margin brings the budget needed for this group to roughly 2 GiB.

These numbers catch infeasible configurations before deployment. If a container only has a 1 GiB memory limit, you cannot configure 400 sessions with those buffer levels and expect the JVM to self-regulate.

### 2.2. Separating heap and direct memory

Not all buffer groups reside in the same memory area. Java objects, metadata, queue nodes, and many DTOs live on the heap. Netty can use direct ByteBufs for I/O; pooled allocators may retain memory for reuse.

Maintain two separate budget tables:

| Heap | Direct/Native |
|---|---|
| DTOs and object graphs | Netty direct ByteBufs |
| Reactor/application queues | Native transport allocations |
| Metadata/session registries | Part of TLS/codec buffers |
| Byte arrays and serialization copies | Direct buffer pools and socket-related buffers |

`-Xmx` bounds the heap. `-XX:MaxDirectMemorySize` can cap JVM-managed direct buffers, but does not represent all process native memory. Monitor RSS/container memory, metaspace, and thread stacks as well.

## 3. Bounding Application Buffers and Reactor Queues

Backpressure helps consumers request the exact number of payloads they can receive, yet it does not automatically bound every queue in the application. Reactor operators may prefetch; external callbacks may not pause; applications may collect events into collections.

Principles:

1. Prefer demand-aware sources such as `Flux.generate`, `Flux.fromIterable`, or demand-driven file readers.
2. Explicitly set prefetch and concurrency on `flatMap`, `concatMap`, and `publishOn` when they affect pending item counts.
3. Never use unbounded buffers on long-lived streams.
4. When a source cannot pause, use a bounded buffer and define overflow behavior.
5. Measure queue depth and total bytes, not item counts alone.

Bounded buffer example:

```java
Flux<DeviceEvent> events = externalEventSource()
    .onBackpressureBuffer(
        512,
        dropped -> metrics.increment("event_buffer_overflow")
    );
```

This example caps buffered events at 512; when full, the operator reports overflow per the selected overload. In a real application, the overflow callback should log the event ID or route at an appropriate level, increment metrics, and trigger business policy such as reject, retry, or drop. Critical commands should never be silently dropped.

With `flatMap`, limit concurrent tasks:

```java
Flux<CommandResult> results = commands.flatMap(
    commandService::execute,
    8,  // max concurrency
    1   // prefetch per inner publisher
);
```

Concurrency and prefetch affect how many items are in flight or queued. Appropriate values must be based on processing time, payload size, stream counts, and downstream capacity; do not raise concurrency solely to boost average throughput if memory and p99 latency spike sharply.

### 3.1. Demand counts payloads, not bytes

RSocket `REQUEST_N` requests the next N payloads. If payload sizes vary widely, a demand of 8 can correspond to 8 KiB or 80 MiB. Therefore, combine demand with payload size limits and in-flight byte budgets.

For example, if each chunk is at most 64 KiB and the client allows up to 16 outstanding chunks, chunk data can reach roughly 1 MiB per stream, excluding metadata, queues, and transport buffers. If a single payload is allowed up to 8 MiB, even a demand of one can hold 8 MiB after reassembly.

With request-channel, there are two independent demand directions: server requests commands from client; client requests events from server. Maintain separate byte quotas and queues per direction so one slow side does not cause buffers across the entire channel to grow unchecked.

## 4. Setting Payload and Fragment Limits

Limits to keep distinct:

- **Runtime inbound payload limit:** maximum logical payload size the RSocket runtime accepts after reassembling fragments. This setting blocks oversized payloads before delivering them to handlers; exact enforcement timing depends on the implementation.
- **Application payload limit:** maximum business-accepted size for a logical payload. Validation inside handlers typically runs after the runtime has already reassembled the payload, so checking only here is insufficient to protect reassembly memory.
- **Fragment size:** fragment size used by the RSocket runtime to split a logical payload into smaller frames.
- **Frame/transport limit:** maximum frame size accepted by the protocol implementation and transport.

Protocol fragmentation allows large logical payloads to travel across multiple frames, yet the receiver must still reassemble the payload before passing it to standard handlers. Thus, reducing fragment size does not reduce the memory required to hold the complete payload.

For example, a 32 MiB logical payload is split into 64 KiB fragments. The receiver receives many smaller frames, but if the handler needs a contiguous payload, reassembly memory must still hold roughly 32 MiB plus overhead. With 20 concurrent large requests, raw reassembly memory can reach 640 MiB.

### 4.1. Choosing fragment size

Too-large fragment sizes make each frame heavier and can exceed transport/proxy limits. Too-small fragment sizes increase frame counts, headers, scheduling, and processing overhead. Benchmark several sizes using realistic payloads and transports.

When selecting fragment size, consider:

- Frame limits of client/server and intermediary network components.
- Largest payload allowed per route.
- Number of large payloads that may reassemble concurrently.
- Direct memory and heap headroom.
- Throughput, latency, and overhead of handling many fragments.
- Ability to cancel requests and release reassembly state.

Do not use fragmentation to evade safe application payload limits. Reject payloads exceeding quota before allocating large amounts of memory.

### 4.2. When to switch to application chunking?

If data is so large that reassembling it completely in heap/direct memory is undesirable, split it at the application layer into multiple independent payloads. The server can write each chunk to storage, verify checksums, and update checkpoints before accepting more.

Chunking combined with backpressure caps in-flight data at `chunkSize × outstandingChunks`. In return, the application must manage transfer IDs, sequences, offsets, checksums, duplicates, retries, and cleaning up incomplete data.

## 5. Setting Replay Buffer Limits for Resumption

When RSocket session resumption is enabled, each side must retain unacknowledged outbound frames so they can be replayed after transport disconnection. The replay buffer grows with send rate and how long the peer goes without acknowledging frames.

An initial estimation formula:

\[
B_{replay} \approx R_{out} \times T_{outage} \times F_{burst}
\]

Where:

- \(R_{out}\): average outbound byte rate of one session.
- \(T_{outage}\): maximum outage duration the system aims to support for resume.
- \(F_{burst}\): safety factor for bursts, jitter, and traffic variance.

For example, a session sending an average of 1 MiB/sec, targeting resilience to a 20-second outage with a burst factor of 1.5:

\[
B_{replay} \approx 1 \times 20 \times 1.5 = 30\text{ MiB}
\]

This is the estimated budget for retained outbound data on one side. If a server holds 500 sessions with the same profile, replay buffers could require up to ~15 GiB before overhead. When this exceeds the budget, shorten the resume window, reduce outbound rate/data, reduce session counts, or pick a different resume policy.

### 5.1. Accounting for both directions

Each peer retains its own outbound data. In bidirectional systems, both client and server maintain separate replay buffers for frames sent but not yet acknowledged by the peer. Do not calculate only the server → client direction if the client also sends significant commands or events.

On the server, the total budget generally sums replay data across all active or resume-waiting sessions. On the client, calculate based on the number of connections/sessions managed by one client process.

### 5.2. Bounding by both bytes and time

Replay buffers should enforce both per-session byte limits and total limits. The resume window also needs a session retention time limit. Bounding only time without bounding bytes lets a high-throughput session accumulate huge replay data quickly. Bounding only bytes without bounding time lets abandoned sessions retain metadata and buffers longer than necessary.

When a buffer hits capacity before the peer resumes, the runtime can no longer hold enough frames to restore the session. The application must accept controlled resumption failure and fall back to a full reconnect + business-layer resynchronization.

## 6. Bounding Memory for Fragment Reassembly

Reassembly is temporary memory holding fragments of a logical payload until the payload is complete. Budgeting must be based on concurrent fragmented payloads, not solely on fragment size.

Estimate:

\[
B_{reassembly} \approx N_{large} \times P_{max}
\]

Where \(N_{large}\) is the number of large payloads that can be reassembled concurrently and \(P_{max}\) is the maximum logical payload size. If a route permits 16 MiB payloads and up to 10 concurrent requests, raw reassembly regions can require around 160 MiB, excluding codec copies and transport buffers.

Control measures:

- Enforce application payload limits before processing large payloads.
- Limit active large requests per connection and per tenant.
- Set timeouts on requests/streams so incomplete fragments do not linger indefinitely.
- Cancel and free reassembly state when streams error or cancel per runtime semantics.
- For very large data, move to application chunking and stream incrementally to storage.

## 7. Setting Overall Limits by Connection, Session, and Tenant

Per-session limits are insufficient if a single client can open thousands of sessions or one tenant spawns excessive streams. Quotas are needed across multiple levels:

| Level | Recommended Limits |
|---|---|
| Payload | Maximum bytes after decode/serialization |
| Stream | Concurrent stream count and outstanding payloads |
| Connection | Total buffer/replay bytes and streams per connection |
| Session | Replay capacity, reassembly capacity, session retention time |
| Client/tenant | Connections, transfers, in-flight bytes, and send rate |
| Process/server | Total direct memory, heap budget, session count, and queue capacity |

Per-tenant quotas prevent a buggy client or heavy sender from exhausting server resources. When quotas are exceeded, return explicit errors, reject new streams, or apply load shedding; avoid letting the system keep accepting payloads until running out of memory. For large logical payloads, configure inbound limits at the runtime/transport layer to block oversized data early; handler-level validation serves as a secondary business check after the runtime has already accepted/reassembled the payload.

## 8. A Limits Configuration Class in Java

Application policies can be modeled in a configuration independent of specific rsocket-java builder APIs:

```java
import java.time.Duration;

public record RSocketMemoryLimits(
    long maxPayloadBytes,
    int fragmentBytes,
    long maxReplayBytesPerSession,
    long maxReassemblyBytesPerSession,
    long maxBufferedBytesPerSession,
    int maxStreamsPerConnection,
    int maxSessions,
    Duration resumeWindow
) {
    public RSocketMemoryLimits {
        if (maxPayloadBytes <= 0 || fragmentBytes <= 0) {
            throw new IllegalArgumentException("Payload and fragment limits must be positive");
        }
        if (maxReplayBytesPerSession <= 0
                || maxReassemblyBytesPerSession <= 0
                || maxBufferedBytesPerSession <= 0) {
            throw new IllegalArgumentException("Buffer limits must be positive");
        }
        if (maxStreamsPerConnection <= 0 || maxSessions <= 0) {
            throw new IllegalArgumentException("Concurrency limits must be positive");
        }
        if (resumeWindow.isNegative() || resumeWindow.isZero()) {
            throw new IllegalArgumentException("Resume window must be positive");
        }
    }
}
```

This is an application-defined policy object. It does not automatically configure the RSocket runtime. When initializing the server/client, an adapter for the specific library version in use must map the corresponding values to fragmentation, replay stores, resume duration, connection/stream limits, and route validation. Do not assume builder method names are identical across all rsocket-java or Spring Boot versions.

### 8.1. Estimating session budgets in Java

```java
public final class MemoryBudgetEstimator {

    private MemoryBudgetEstimator() {}

    public static long estimateBytes(
            long baseBytes,
            long sessionCount,
            long replayBytesPerSession,
            long reassemblyBytesPerSession,
            long bufferedBytesPerSession,
            long metadataBytesPerSession) {

        long perSession = Math.addExact(
            Math.addExact(replayBytesPerSession, reassemblyBytesPerSession),
            Math.addExact(bufferedBytesPerSession, metadataBytesPerSession)
        );

        return Math.addExact(
            baseBytes,
            Math.multiplyExact(sessionCount, perSession)
        );
    }
}
```

Invocation example:

```java
long estimated = MemoryBudgetEstimator.estimateBytes(
    256L * 1024 * 1024, // base memory estimate
    200,                 // maximum sessions
    2L * 1024 * 1024,   // replay per session
    1L * 1024 * 1024,   // reassembly per session
    512L * 1024,        // application/stream buffers
    64L * 1024           // metadata estimate
);

log.info("Estimated RSocket memory budget: {} MiB", estimated / (1024 * 1024));
```

This estimator sums configured limits using a simplified model. In real systems, separate heap and direct memory, add shared buffers, apply a headroom multiplier, and validate with benchmarks/JFR. Never substitute this estimate for runtime metrics.

## 9. JVM and Netty Configuration

A starting JVM configuration example might look like:

```text
-Xms1g
-Xmx2g
-XX:MaxDirectMemorySize=1g
-XX:+ExitOnOutOfMemoryError
```

These numbers are illustrative only. Containers need sufficient memory for heap, direct memory, metaspace, thread stacks, code cache, TLS/native memory, and OS headroom. If combined heap + direct memory limits sit too close to the container memory limit, the process may be OOMKilled before the JVM throws `OutOfMemoryError`.

Netty's pooled allocator may hold arenas/chunks for reuse after buffers are released. Consequently, direct memory does not necessarily drop back to baseline immediately after load ends. Distinguish stable allocator pools from retained buffer references or continuously growing queues.

Do not lower `MaxDirectMemorySize` or disable pooling as a leak fix before identifying the root cause. Measure allocator metrics, outstanding buffer counts, direct memory, and RSS to understand where memory is retained.

## 10. Monitoring Memory and Buffers in Production

Track these metrics separately:

| Metric | Meaning |
|---|---|
| JVM heap used/live | Java objects and queues on the heap |
| Direct buffer used | JVM-managed ByteBufs/direct buffers |
| Netty allocator used memory | Memory regions actively managed by allocator pools/arenas |
| Process RSS/container memory | Actual total resident memory |
| Replay bytes per session | Data held for resumption |
| Reassembly bytes | Logical payloads currently being assembled from fragments |
| Application queue depth/bytes | Data waiting at the business layer |
| Active/resumable sessions | Count of running and resume-pending sessions |
| Active streams per connection | Degree of multiplexing per connection |
| Buffer overflow/reject count | Frequency of hitting limits and overload behavior |

Use gauges for active bytes/queues and counters for overflows, rejections, resume failures, or cleanups. Avoid using session IDs or tokens as metric labels due to high cardinality and potential sensitive data exposure. Use logs/traces with masked IDs when investigating a specific session.

### 10.1. Diagnostic signs

| Symptom | Causes to Check |
|---|---|
| Heap grows with unprocessed event count | Unbounded application/Reactor queues or slow consumers |
| Direct memory grows with large payloads | Fragment reassembly, Netty ByteBufs, or concurrent large requests |
| Replay bytes grow when clients disconnect | Long resume window, high outbound throughput, or peer not acknowledging frames |
| Resumable session count grows even when clients never return | Inadequate session retention/cleanup policy |
| Queues stable yet RSS high after load | Pooled allocator may retain memory for reuse; inspect allocator metrics and multi-cycle trends |
| Buffer overflows increase | Low capacity, producer faster than consumer, or mismatched resume window |
| OOM when opening many streams | Missing per-connection/per-session limits or total concurrency exceeding budget |

## 11. Handling Limit Exceeded Conditions

A limit is only useful if hitting the threshold triggers well-defined behavior.

| Limit Type | Possible Handling Behavior |
|---|---|
| Payload exceeds runtime inbound max | Reject/close interaction per implementation behavior when payload exceeds runtime limit; configure this layer to protect receive/reassembly |
| Payload exceeds application max | Handler rejects per business contract; payload may already have been reassembled by runtime before validation runs |
| Stream buffer full | Signal overflow, drop per policy, or reject new sources |
| Replay buffer full | Refuse to retain further frames; mark session non-resumable and require full reconnect |
| Reassembly quota full | Reject new large payloads/streams or cap concurrent large requests |
| Session quota full | Reject new setups/resumes or enforce per-tenant quotas |
| Total direct memory near threshold | Load shed, reduce concurrency, stop accepting large transfers, and alert |

Never silently drop data when business logic requires reliability. For telemetry where sampling loss is acceptable, drop/latest may make sense. For control commands or transactions, explicitly reject, persist durably, or return a retryable status for the caller to decide.

## 12. Capacity and Resumption Testing

Before production, verify:

1. One large fragmented payload; measure peak reassembly memory and verify payload limits.
2. Multiple concurrent large payloads; verify semaphores/quotas bound concurrent reassemblies.
3. Slow consumer; verify demand and bounded queues stay within capacity.
4. Non-pausable source; verify overflow/drop/reject obeys policy.
5. Disconnect transport under outbound traffic; measure replay bytes growing with send rate and outage duration.
6. Resume within window; verify replay buffer drains and memory drops/stabilizes.
7. Resume after window; verify session expires and full reconnect is triggered.
8. Buffer overflow; verify session does not falsely resume successfully with missing frames.
9. Open maximum sessions; verify total heap/direct memory stays within budget.
10. Cancel streams/close connections; verify queues, fragment state, and session metadata are cleaned up.
11. Run multiple load cycles; distinguish allocator pool retention from continuous leak growth.

Run scenarios with production-representative payload sizes and stream counts. Monitor heap, direct memory, RSS, replay bytes, reassembly bytes, queue depth, and p95/p99 latency concurrently.

## 13. Limit-Setting Workflow

A practical workflow:

1. Measure process baseline with zero RSocket sessions.
2. Measure memory per connection, per stream, and per session using small payloads.
3. Measure peak memory with large payloads and fragmentation.
4. Estimate replay buffers from outbound throughput and target outage window.
5. Set per-session, per-connection, per-tenant, and process-wide limits.
6. Set application payload limits and transport-appropriate fragment sizes.
7. Set bounded queues, prefetch, and outstanding payloads based on byte budgets.
8. Add headroom for bursts, allocator overhead, GC, and native memory.
9. Ramp load up to target concurrency and verify overflow handling.
10. Verify cleanup after cancellation, disconnect, resume, and session expiry.

## 14. Conclusion

RSocket memory management requires simultaneously bounding application queues, Reactor prefetch, payloads, fragment reassembly, replay buffers, stream counts, and session counts. Fragmentation shrinks frames without shrinking logical payloads; receivers may still need memory for the entire reassembled payload. Resumption retains unacknowledged outbound frames, making replay size dependent on send rate, outage duration, and session count.

Budget heap and direct memory separately, calculate around concurrency, set per-session and process-wide limits, and define behavior when buffers fill. Demand/backpressure bounds payload counts but not byte volume unless payloads have maximum sizes. Finally, use allocator metrics, replay bytes, reassembly bytes, queue depth, and RSS to validate configurations under realistic load; never rely on a single heap figure to declare a system safe.
