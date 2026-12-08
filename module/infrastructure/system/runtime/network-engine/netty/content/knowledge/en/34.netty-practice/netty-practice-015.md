# Reviewing Protocols, Resources, and Writing an Operations Runbook

A Netty client/server that works on the happy path can still fail when receiving malformed frames, hitting slow-reading clients, losing connections mid-request, or shutting down during reconnects. This practice elevates a design from "works in a test" to explainable, verifiable, and operable: the protocol is clearly specified, resources have explicit owners, failures have defined policies, and on-call engineers have a runbook for evidence-based action.

The three required deliverables are:

1. **Protocol contract:** both sides agree on wire bytes, state ordering, and outcome semantics.
2. **Resource inventory:** identifies scope, limits, ownership, and cleanup paths for every resource type.
3. **Operations runbook:** guides detection, isolation, mitigation, and recovery verification for plausible incidents.

The exercise uses an asynchronous TCP service with optional TLS as its example. The principles apply to other Netty systems, though delivery and error handling must adapt if using UDP or a standard protocol like HTTP. Never inject a custom length prefix into a standard protocol unless that protocol's specification itself calls for one.

## 1. Defining the Scope Under Review

Before reading individual handlers, document the system picture clearly enough for another engineer to trace where requests travel:

```mermaid
flowchart LR
    C[Client and pending request table] --> NET[TCP network]
    NET --> TLS[TLS if enabled]
    TLS --> FRAME[Bounded frame decoder]
    FRAME --> PROTO[Protocol validation and decoding]
    PROTO --> ADMIT[Admission and bounding]
    ADMIT --> WORK[Business execution]
    WORK --> OUT[Encoding and write throttling]
    OUT --> NET
```

Questions that must have concrete answers:

- Who is the client, who is the server, and who initiates connections?
- How many concurrent connections and in-flight requests are permitted?
- Can one connection carry multiple concurrent requests or must it process sequentially?
- Does TLS terminate in Netty or in an upstream component?
- Which handlers run on the event loop, and which run on separate executors?
- Which external services can slow down or fail the processing path?
- Does stopping one instance affect shared event loop groups or shared executors?

Draw the happy path, error paths, and connection-closing paths. Diagrams containing only forward arrows without timeouts, rejections, or cleanup usually omit the exact paths causing real incidents.

### Locking Down Versions and Effective Configuration

Record application version, JDK, Netty, transport, TLS provider, and deployment settings. Distinguish defaults, intended settings, and actually applied values.

For instance, documentation stating a 1 MiB frame limit while the decoder initializes with 8 MiB is a discrepancy that must be resolved. A runbook must never assume on-call engineers know running values just by looking at one config snippet in the repository.

## 2. Writing the Protocol Contract Before Auditing Code

A protocol is a contract between two peers. Java class names or handler signatures are insufficient to describe that contract.

A minimal protocol table should specify:

| Item | Details to Lock Down |
|---|---|
| Transport | TCP or UDP; addresses, ports, and connection setup |
| Framing | How one message is delimited, byte order, maximum size |
| Versioning | How versions are identified and unsupported versions handled |
| Message types | Request, response, error, heartbeat, and permitted types |
| Identifier fields | Type, uniqueness scope, and when request IDs may be reused |
| Body encoding | Binary, UTF-8, or specific format; rules for invalid content |
| Connection states | Pre/post handshake, authentication, draining state |
| Ordering | Ordered responses or out-of-order across requests |
| Timeouts | Start point, deadline, and meaning upon expiry |
| Retries | Eligible cases, limits, and idempotency requirements |
| Limits | Size, in-flight requests, rates, and queues |
| Errors | Error response vs closing connection; whether frame boundaries stay intact |

### Example TCP Contract for the Exercise

Use a small binary protocol where each frame consists of:

```text
[length: uint32, big-endian][payload: length bytes]

payload:
[version: uint8]
[opcode: uint8]
[flags: uint16, big-endian]
[requestId: uint64, big-endian]
[body: remaining bytes]
```

Conventions for the example:

- `length` counts only the payload, excluding the four prefix bytes.
- Payload has a minimum of 12 bytes and a maximum of 1,048,576 bytes, equal to 1 MiB.
- Maximum total frame size at the protocol layer is 1,048,580 bytes.
- `version = 1` is the supported version.
- `opcode` has three values in the exercise: `0x01` ECHO request, `0x02` ECHO response, `0x7F` error response.
- `flags = 0` in this version; undefined bits must not be speculatively interpreted.
- `requestId = 0` is reserved; valid requests must carry a non-zero ID that does not collide with another pending request on the same connection.
- ECHO response preserves the request's ID and body.
- Responses across requests may arrive out of order; clients pair by ID.
- ECHO body is arbitrary bytes, not automatically decoded as a string.
- Error body follows an agreed schema, e.g., numeric error code plus bounded UTF-8 message; never return internal stack traces.

`uint64` describes the wire representation. Java uses signed `long` to hold the same 64 bits; if displaying unsigned values is required, format accordingly. Another simple option is constraining client ID space to positive numbers and stating this explicitly in the specification.

You do not need this exact protocol for real production products. The table's purpose is turning implicit assumptions into auditable, testable assertions.

## 3. Auditing Framing, Parsers, and Connection State

TCP preserves byte ordering, not per-`write()` boundaries. One frame may arrive across multiple reads, and multiple frames may arrive in a single read. Parsers must handle both cases.

With the contract above, frame splitting can be configured as:

```java
static final int MAX_PAYLOAD = 1024 * 1024;
static final int LENGTH_BYTES = 4;

// length = payload byte count; output strips the 4-byte prefix.
new LengthFieldBasedFrameDecoder(
    MAX_PAYLOAD + LENGTH_BYTES,
    0,
    LENGTH_BYTES,
    0,
    LENGTH_BYTES,
    true
);
```

In this configuration, `maxFrameLength` counts the whole frame per the decoder's math, so it includes the four prefix bytes. The final parameter enables failing fast when an oversized frame is detected. Exception handlers must still define an explicit policy, such as incrementing a metric and closing the connection on `TooLongFrameException`.

After framing, the protocol parser must still check the 12-byte minimum, version, opcode, flags, request ID, and any body-specific bounds. A length decoder cannot tell whether a body is valid JSON or a meaningful business message.

### Cases That Must Be Verified with Concrete Bytes

| Input | What to Verify |
|---|---|
| Fewer than four length bytes | Waits for more bytes, does not over-read |
| Valid length but incomplete payload | Does not emit a complete message yet |
| Two adjacent frames | Emits two distinct messages without mixing request IDs |
| `length < 12` | Parser rejects per contract |
| `length` exceeds limit | Never allocates a huge body from untrusted input |
| Unsupported version/opcode | Fails consistently; never proceeds under wrong assumptions |
| Flags with undefined bits | Applies the policy documented in the specification |
| Connection closes mid-frame | Cleans up accumulated bytes and classifies affected requests |

Once frame boundary synchronization is lost, continuing to read as if nothing happened is generally unsafe. For the example protocol, you may choose to close the connection on framing or invalid-header errors. For business errors on a valid frame, you may return an error response and keep the connection open. Policy must be unified rather than depending on which handler catches the exception first.

### State and Pipeline Ordering

A connection may transition through the following states:

```text
CONNECTING -> TLS_HANDSHAKE -> READY -> DRAINING -> CLOSED
                     \-> FAILED
```

If application-layer authentication exists, add an authentication state before `READY`. Only admit business requests in permitted states. `channelActive` indicates the channel is active; when using TLS, it does not prove the TLS handshake and peer identity check succeeded.

The pipeline must follow logical order by data direction:

```text
inbound:  TLS -> frame decoder -> message decoder -> admission -> business
outbound: business -> message encoder -> length encoder -> TLS
```

Inbound and outbound traverse the pipeline in opposite directions. Beyond handler registration order, calling `ctx.write()` vs `channel.write()` determines where outbound traversal starts. Trace actual paths to verify neither length encoders nor TLS are bypassed.

Handlers holding accumulation state, authentication state, or session metadata must be instantiated per channel. `@Sharable` is a design contract for the handler, not an automatic synchronization mechanism.

## 4. Auditing Requests, Timeouts, and Retries

An outgoing request can end in success, error response, timeout, write failure, disconnect, or cancellation. Every request must resolve to exactly one terminal outcome in the client API.

### Minimal State Transition Table

| Event | Client Action |
|---|---|
| Valid response received for pending ID | Remove from pending table, cancel timeout, complete result |
| Error response received for pending ID | Remove pending, cancel timeout, complete with application error |
| Deadline expires | Remove pending and report timeout exactly once |
| Write fails | Fail the associated request if still pending |
| Channel closes | Fail all pending requests on that channel |
| Response arrives after timeout | Record late response, do not complete successfully again |
| Unknown ID or duplicate response | Apply defined protocol policy and metrics |

If timeouts and responses can be handled on two threads, contention for terminal completion must be thread-safe. A simple approach coordinates request state on the channel's event loop. If impossible, use concurrent structures and an atomic terminal-state transition.

The pending table must be bounded. No bound means a slow-responding peer can retain unbounded futures, timeout tasks, and application payloads.

### Timeout Does Not Prove a Request Was Not Executed

If a client expires after sending, the server may have already received and completed the work while the response was delayed or lost on close. Blindly retrying a transaction-creating operation can execute its side effects twice.

The runbook must distinguish:

- Request was never admitted at the client.
- Write failed with known local information.
- Unknown whether the server executed it.
- Server returned a deterministic error.
- Server returned a successful outcome.

Request IDs used for pairing responses on a connection do not provide idempotency across reconnects. When business logic needs safe retries, design an idempotency key, uniqueness scope, result store, and appropriate retention TTL. Document behavior when retention expires.

### Defining Timeouts by Stage

Never lump everything under one generic timeout and blame "slow network." Separate connect, TLS handshake, authentication, request deadline, idle, and shutdown drain timeouts. For elapsed durations inside one JVM, use a monotonic clock; never subtract monotonic timestamps across two machines.

Heartbeats also require clear rules. Receiving no application data for an interval does not always mean a peer is dead; the protocol may allow idle connections. If sending heartbeats, define what counts as a valid reply and when to close/reconnect.

## 5. Inventorying Resources and Ownership

A useful inventory lists both "large" resources like thread pools and indirect resources like promises, timeout tasks, and queued buffers.

| Resource | Example Owner | Limit or Policy | Cleanup |
|---|---|---|---|
| Listener channel | Server instance | Port and bind address | Close when stopping acceptance |
| Accepted channel | Server instance or session manager | Total and per-tenant connections | Close on session end or server stop |
| Client channel/connect attempt | Client instance | Connection and concurrent connect caps | Close or cancel on stop |
| `EventLoopGroup` | Application runtime | Thread budget and compatible transport | Owner shuts down after borrowers finish |
| Business executor | Application runtime or isolation domain | Workers, queue, rejection policy | Stop after dependent work ends |
| `ByteBuf` | Component holding reference | Size, buffer count, retention duration | Release per reference |
| Pending request | Client instance | Total count and deadline | Remove, cancel timer, complete once |
| Reconnect/heartbeat task | Instance or channel | At most one active schedule per policy | Cancel and block re-scheduling callbacks |
| `SslContext` | TLS config owner | Certificate/trust policy | Per provider API and runtime lifecycle |
| `SslHandler`/engine | One connection | One state instance per connection | Along pipeline/connection |
| Session/cache data | Session or cache owner | TTL, size, eviction | Remove and release inner resources |

An object passed via a constructor may be a borrowed resource. Document that contract. A client borrowing a shared group must never shut down that group when the individual client stops or errors.

### ByteBuf: Tracing Every Branch of Data Flow

Map a buffer's lifecycle:

```text
allocate/read -> parse -> forward or retain -> process -> write/release
                         \-> error/reject/cancel -> cleanup
```

For each retention point, answer:

1. Is it kept past the current callback?
2. Is another reference owner created?
3. Does the recipient auto-release per handler/pipeline contract?
4. Where do executor rejection, request timeout, and channel close branches release it?
5. Could double release occur because both callback and `finally` release the same reference?

`SimpleChannelInboundHandler` auto-releases handled inbound messages by default. If keeping a buffer past the callback, establish valid additional ownership. `ChannelInboundHandlerAdapter` does not auto-release; a consuming handler must manage its own release obligation or forward the message per contract.

When passing an outbound message to the pipeline, do not release that transferred reference again simply because the write future completed. If keeping it for another purpose, that holder must own a separate reference.

`retain()` solves reference lifetime, not concurrent thread mutation. Slices and duplicates can share backing memory; retained variants still share data despite keeping an extra reference. When independent data is required, consider copying and account for memory/CPU cost.

### Offloading to an Executor Does Not End Lifecycle Responsibility

Moving blocking logic off the event loop is required when operations block, yet executors require bounds and cleanup:

- Is a queued task still useful once its deadline expires?
- When the queue is full, return an error, close the connection, or throttle?
- Which buffers does the task hold and who releases them on rejection?
- When a task completes after the channel closed, how are results discarded or released?
- If posting back to the event loop fails during shutdown, who completes the promise?

Never place synchronous database calls, `sleep`, future waits, or slow file writes on an event loop. One event loop usually serves multiple channels, so one blocked handler stalls many connections.

## 6. Checking Limits and Backpressure

`WRITE_BUFFER_WATER_MARK` toggles writable state based on pending write bytes. It is not a hard limit automatically rejecting writes past the threshold. If a producer ignores the signal and keeps creating messages, memory continues growing.

The review should establish a policy for every layer:

| Layer | Example Limit | Reaction When Reached |
|---|---|---|
| Connections | Global and per-source/tenant | Reject new connections per policy |
| Frames | Max payload | Close or error per protocol |
| Client pending | In-flight request count | Fail fast or bounded queue |
| Business | Workers and queued tasks | Return overload error, reduce intake |
| Outbound writes | App queue and writable state | Pause producer, throttle, or disconnect slow clients |
| Reconnect | Backoff, jitter, concurrency caps | Avoid connection storms when service recovers |
| Process-wide | Direct memory, heap, CPU, file descriptors | Alert, shed load, or scale per plan |

`AUTO_READ = false` can be part of inbound throttling. It does not directly bound outbound writes and does not reclaim already-queued data. If used, identify who re-enables reading and verify the protocol cannot deadlock waiting on a control message.

Per-channel limits alone are insufficient. Many channels each holding a moderate amount can still exceed process-wide budgets. Both local and global limits are required.

## 7. Auditing TLS and Operational Data

If TLS terminates in Netty, check:

- Who supplies and rotates certificates, private keys, and trust material?
- Does the client verify peer identity as required, beyond checking the certificate chain?
- If using mTLS, what are client identification and authorization rules?
- Are handshake timeouts and handshake outcome metrics configured?
- Does every channel get its own `SslHandler`/engine?
- How do certificate updates affect new versus existing connections?
- When using reference-counted native TLS resources, who owns and releases them?

Never fix TLS failures by disabling certificate or hostname verification in production configs. Runbooks must point to trust chains, identities, validity windows, system clocks, and effective configs.

Logs must never contain private keys, tokens, passwords, or sensitive bodies. For binary payloads, logging opcode, size, request ID, and error code is usually more useful than full dumps. Request IDs are correlation tools; still review data policies if IDs link to users or transactions.

Rate-limit logs for rapid repeating errors. If every malformed frame logs a huge stack trace, one broken connection can fill disks or spike I/O while the system is overloaded.

## 8. Auditing Startup and Shutdown Lifecycle

A "bound" server is not automatically ready to serve business logic. Readiness must reflect defined minimum conditions, such as valid configuration, ready pipeline, and healthy required dependencies.

Distinguish:

- **Liveness:** process is alive per monitoring definitions.
- **Readiness:** whether new work should be routed to this instance.
- **Drain:** instance stops admitting new work and finishes remaining work within a time limit.
- **Termination:** channels, tasks, and instance-owned resources are cleaned up per contract.

### Baseline Shutdown Sequence

1. Transition state to stopping to block new connects/reconnects and requests.
2. Drop readiness or stop routing new load per deployment mechanism.
3. Close listeners and emit protocol stop notices if supported.
4. Drain requests within the deadline; on expiry, fail remaining requests deterministically at the app layer.
5. Close channels owned by the instance, including connecting channels.
6. Cancel obsolete timers and tasks; release retained data.
7. Stop executors and groups owned by this component in dependency order.
8. Await completion futures on an appropriate coordinator thread and log shutdown outcome.

Never call `sync()` or wait for termination directly on an event loop needed to perform cleanup. Use async callback coordination or wait on an independent management thread.

`shutdownGracefully()` on an event loop group does not know business completion criteria and does not replace stopping group borrowers. If a group is shared, shut it down only after all borrowing instances have stopped.

### Races to Audit

- Stop occurs between creating a channel and registering it in the tracking set.
- Reconnect callback already started before its timer was cancelled.
- Response arrives simultaneously with deadline expiry.
- Business task finishes after the channel closed.
- Initializing a second resource fails after the first resource already started.

Checking `stopping` once and then performing uncoordinated steps can still admit new work. Pick one consistent mechanism, such as coordinating lifecycle on one executor or synchronizing atomic create/register/stop steps.

## 9. Pre-Handoff Verification Suite

Do not write redundant tests covering the same case. Pick scenarios proving fragile guarantees:

| Category | Scenario | Evidence Needed |
|---|---|---|
| Framing | Split header/payload; two frames in one read | Exact message count, intact content, no premature reads |
| Parser | Short payload, bad version/opcode/flags | Error code or connection close per contract |
| Limits | Oversized frame, full queue, too many pending | Rejects unbounded work; metrics accurate |
| Requests | Timeout racing response, late response, duplicate ID | Each request finishes once; pending cleaned up |
| Buffers | Success, error, cancel, executor rejection | References released per ownership |
| TLS | Valid/invalid identity, untrusted CA, slow handshake | Accepts/rejects properly with classified errors |
| Overload | Slow-reading client, slow business path | Bounded memory and recovery mechanism |
| Lifecycle | Stop during connect/reconnect, double stop | Zero leaked resources |
| Sharing | Stop A while B borrows the same group | B keeps operating |
| Real network | Disconnects, controlled latency variation | Request classification and reconnect follow policy |

### EmbeddedChannel Example for Fragmented Frames

Example uses JUnit 5 and Netty 4.1. It specifically tests framing: the decoder emits nothing while payload is missing, then emits the exact payload once enough bytes arrive. It does not test the full protocol parser.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class FrameDecoderTest {
    @Test
    void waitsForTheWholeFrame() {
        int maxPayload = 1024 * 1024;
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                maxPayload + 4, 0, 4, 0, 4, true));

        // 12-byte payload header and 3-byte ECHO body.
        byte[] payload = new byte[] {
            1, 1, 0, 0,
            0, 0, 0, 0, 0, 0, 0, 1,
            10, 20, 30
        };
        ByteBuf wire = Unpooled.buffer(4 + payload.length);
        ByteBuf decoded = null;
        try {
            wire.writeInt(payload.length).writeBytes(payload);

            // Feed only 4 length bytes and 1 payload byte first.
            assertFalse(channel.writeInbound(wire.readRetainedSlice(5)));
            assertNull(channel.readInbound());

            assertTrue(channel.writeInbound(
                wire.readRetainedSlice(wire.readableBytes())));
            decoded = channel.readInbound();
            assertNotNull(decoded);
            assertArrayEquals(payload, ByteBufUtil.getBytes(decoded));
            assertNull(channel.readInbound());
        } finally {
            if (decoded != null) {
                decoded.release();
            }
            wire.release();
            channel.finishAndReleaseAll();
        }
    }
}
```

Retained slices emitted to the inbound pipeline carry their own references. Buffers read out of the inbound queue are asserted and released. The original buffer still holds its own reference so it is released too; anything left inside the channel is cleaned up via `finishAndReleaseAll()`.

`EmbeddedChannel` is great for handlers/codecs and many error paths, but does not fully simulate kernel, NIC, TLS deployments, or real event loop scheduling outside integration environments. Never use its results to claim an application handles real load or stops all real threads.

For oversized frames or parser errors, write dedicated tests matching your chosen exception/close contract. Whenever an API takes ownership of a buffer, never add an unconditional release of that same reference in the sender's `finally`.

## 10. Preparing Observability So Runbooks Are Actionable

An instruction saying "check memory" is too vague for on-call action. Specify exact dashboard names or queries, metric scopes, units, and time windows. During the exercise, logical names can be used and later swapped for actual deployment links and names.

A minimum observability suite should cover:

| Area | Metrics or Events |
|---|---|
| Traffic | Active connections, connects/accepts, admitted and completed requests |
| Outcomes | Successes, timeouts, rejections, protocol errors, abnormal closes |
| Latency | End-to-end distributions and stage timings where available |
| Pending | In-flight requests, queued tasks, work age |
| Event loop | Lightweight task execution lag; thread inspection when needed |
| Outbound | Unwritable count/duration; app queue size if present |
| Memory | Heap, direct/allocator per tool, RSS, GC, and load-correlated trends |
| TLS | Handshake successes/failures, duration, and failure breakdown |
| Lifecycle | Instance state, reconnects, drain, and shutdown duration |
| System | CPU/quotas, network, socket errors, file descriptors per platform |

Metric names depend on deployment. Never call a value "system-wide outbound bytes" if it only counts one channel. Never average p99 values across multiple instances and treat it as overall p99; use proper distribution aggregation.

### Correlation and Cardinality

Event logs can carry timestamps, instance ID, channel ID, request ID, data-policy-sanitized peer, opcode, error code, and config version. These fields tie together an incident timeline.

Never use request ID or channel ID as metric labels whose combinations grow unbounded. Use logs/tracing or proper correlation tools for granular IDs; metrics should keep bounded dimensions.

### Alert Thresholds Must Match Load and Targets

Do not pick an arbitrary p99 or direct memory threshold for every service. Derive thresholds from SLOs and measured baselines. Runbooks must state environment-specific values, evaluation windows, trigger conditions, and resolution criteria.

Combine user impact with causal signals. For example, rising timeouts paired with rising pending counts and event-loop lag isolate problems better than a standalone CPU alert.

## 11. Structure of an Operable Runbook

Runbooks must be concise enough for use during incidents yet specific enough to avoid guesswork. Every section should provide an entry point, branching evidence, actions, and stop conditions.

Base template:

```text
Service name and environment scope:
Owner, on-call rotation, and escalation channel:
Applicable protocol/config version:
Dashboards, logs, and where to inspect effective config:
Service targets and trigger thresholds:

Symptom/impact:
Initial checks in order:
Root-cause branches and matching evidence:
Mitigation actions and blast radius:
How to roll back each change:
Verification criteria for recovery:
When to stop trying and escalate:
Information to preserve post-incident:
```

Items like dashboards, owning teams, and deployment commands must point to real infrastructure before handoff. An exercise cannot infer those from the Netty library.

Any config change action must specify old value, new value, target instances, timestamp, and operator. Never change multiple variables simultaneously unless facing an emergency with clear impact tracking.

## 12. Runbook: Rising Timeouts or Latency

**Entry point:** on-time completion rate drops or latency exceeds established thresholds within the service observation window.

### Initial Checks

1. Scope the issue: all instances or one, all clients or a subset, all opcodes or one operation.
2. Correlate timing with version, config, certificate, topology, or load changes.
3. Compare arrival rate, admitted rate, completion rate, pending counts, and timeouts. If clients also queue, check pre-send queuing delay.
4. Separate connect/TLS timeouts from request timeouts; confirm which timestamp boundary is reported.
5. Check whether load generators or clients themselves are saturated.

### Resolution Branches

| Evidence | Hypothesis to Test | Action per Prepared Plan |
|---|---|---|
| Event-loop lag climbs, many channels slow down together | Blocking handler, CPU starvation, GC, or scheduling | Capture thread/CPU/GC evidence; shed load or roll back related change |
| Business queue climbs, dependencies slow | Processing capacity or external services lagging | Enforce bounds, timeouts, and fail-fast per policy |
| Prolonged unwritable state, slow-reading peers | Response data piling up | Pause producers, bound queues, handle slow clients |
| Connect/TLS errors climb while handlers stay idle | Connection setup or identity issue | Switch to connect/TLS runbook |
| One client slow, server normal | Specific client, network path, or workload | Inspect corresponding client and network route |

A single stack trace at one moment does not prove an event loop is blocked long-term. Compare samples over time and correlate with impact. Event loops waiting in a selector under low load is normal.

Never raise worker counts or extend timeouts as a knee-jerk reaction. Extra workers do not fix a handler blocking one connection, while longer timeouts retain more pending state and memory. Only apply changes backed by evidence and a rollback plan.

**Recovery verification:** completion rates, latency, queue age, and pending counts return within acceptable bands under representative load; backlogs stop growing. A single successful request does not close an incident.

## 13. Runbook: Rising Direct Memory or RSS

**Entry point:** memory usage exceeds environment thresholds, climbs across multiple load cycles, or allocation errors appear.

### Distinguish Three Situations

1. **Memory actively serving load:** high connection counts, requests, or pending outbound messages.
2. **Pools retaining memory for reuse:** process memory does not drop immediately when load subsides.
3. **Unintended retention or reference leaks:** uncleaned buffers, queues, caches, or tasks.

Rising RSS alone does not confirm a `ByteBuf` leak; flat heap does not rule out off-heap issues. Correlate allocator metrics, direct memory per tooling, connection counts, pending requests, outbound queues, and task queues.

### Action Steps

1. Snapshot current metrics and effective versions/configs before making changes.
2. Check whether memory scales with load and plateaus, or keeps climbing after load drops.
3. Identify instances, channel groups, or operations holding large backlogs.
4. Audit buffer retention across executors, retries, caches, timeouts, and cancellations.
5. If enabling leak detection/profiling, use bounded scope and duration; note overhead and revert instrumentation once data is collected.
6. Mitigate with pre-designed limits: shed intake, tighten pending/queue caps, or disconnect slow clients per policy.

Never blindly call `release()` on buffers with unclear ownership for a "quick free." Doing so can turn a memory issue into use-after-free or double-release crashes.

If restarting to restore service, save needed diagnostic evidence before state vanishes when feasible, and perform controlled rolling restarts per deployment plan. Restarts mitigate symptoms; they do not prove root cause is fixed.

**Recovery verification:** memory stabilizes with load, pending counts and queues shrink within bounds, zero new reference-count errors appear, and stability holds across multiple representative load cycles.

## 14. Runbook: Protocol Errors or ByteBuf Errors

**Entry point:** rising decode errors, oversized frames, unsupported versions, `IllegalReferenceCountException`, or corrupted responses.

### Protocol Errors

1. Identify sender and protocol/config versions on both sides.
2. Compare framing, byte order, whether length includes header, and payload limits.
3. Verify recorded traffic went through the expected TLS termination and service port.
4. Check if errors happen at connection start or after several messages; check whether decoders are accidentally shared across scopes.
5. Reproduce in a codec test using a minimal sample stripped of sensitive data.

Never raise max frame limits just to make `TooLongFrameException` disappear. First determine whether it is a valid payload, protocol mismatch, wrong byte order, or unexpected data. If limits truly must change, re-evaluate memory budgets and bidirectional compatibility.

### Reference Count Errors

1. Identify where the buffer was received and last used in the stack trace.
2. Audit handler auto-release contracts and pipeline ownership transfer points.
3. Locate async processing accessing the buffer past callback return.
4. Check exception, timeout, executor rejection, and task cancellation branches.
5. Reproduce with the minimal path; never scatter `retain()` calls merely to defer the crash.

**Mitigation:** isolate incompatible client versions, roll back faulty releases, or temporarily disable affected paths using prepared controls.

**Recovery verification:** problematic samples obey contract; fragmented/coalesced frames, errors, and cleanups pass verification; error metrics stay flat under representative load.

## 15. Runbook: Connect Errors, TLS Errors, or Reconnect Storms

**Entry point:** rising connection/handshake failures, fluctuating active channels, or continuous new connection churn.

### Isolate by Stage

| Stage | Evidence to Inspect |
|---|---|
| Address resolution | Effective addresses, DNS if used, recent changes |
| TCP connect | Refused, timeout, route, firewall, listener, connection limits |
| TLS handshake | Trust, identity, certificates, validity dates, compatible protocol/cipher |
| App authentication | Credentials, permissions, protocol rules |
| Post-ready | Idle/heartbeat, parser errors, deadlines, server close policies |

Never lump all failures into "connection reset." Capture close timing, observing side, and preceding events. A client-side error may simply reflect the server proactively rejecting connections at capacity.

### When Reconnects Spike

1. Check if multiple schedulers or callbacks are scheduling concurrently for one instance.
2. Check if reconnect still fires after stop.
3. Inspect backoff, jitter, concurrent connect caps, and whether backoff resets after very short-lived connections.
4. Throttle reconnect rates per designed configuration to prevent synchronized retry waves when servers recover.
5. Verify old pending requests are classified and retry-retained data is bounded.

Never disable TLS or peer verification to restore connectivity. When suspecting a new certificate deployment broke connections, verify effective config and execute a valid environment rollback.

**Recovery verification:** connect/handshake/ready stages succeed steadily, reconnect counts drop, active channels stabilize, and no secondary load spike arises from queued retry traffic.

## 16. Runbook: Instance Fails to Stop or Shutdown Hangs

**Entry point:** instance received stop command yet retains channels/tasks, keeps reconnecting, or fails to terminate within budget.

### Check in Dependency Order

1. Confirm stopping state is set and new requests are no longer admitted.
2. Check whether listeners closed and accepted/client channels are fully tracked.
3. Inspect pending requests, request age, and drain exit conditions.
4. Check whether reconnect/heartbeat tasks were cancelled and callbacks prevented from scheduling new work.
5. Inspect blocked business tasks, uncleaned queues, or callbacks still needing the event loop.
6. Determine whether surviving groups/executors are instance-owned or shared resources that must stay alive.
7. Check if anything calls `sync()` or awaits termination from the very event loop needed for cleanup.

With shared groups, the group staying alive after one instance stops can be intentional. Conversely, process exit alone does not prove requests drained cleanly; check metrics and outcomes for in-flight requests.

**Mitigation:** when the drain deadline expires, enforce the agreed policy to fail remaining work and close channels. If deployment tooling must force-kill after timeout, document possible lost request outcomes and safe upstream reconciliation/retry steps.

**Recovery verification:** instance creates no new work, its own channels and tasks terminate, promises complete; shared resources remain healthy for other borrowers, or terminate when the full runtime stops.

## 17. Practicing Drills and Refining the Runbook

Unrehearsed runbooks often contain steps that look clear on paper yet fail in practice. Choose an appropriate test environment and inject controlled faults, one root-cause group at a time.

Suggested drills:

- Send valid fragmented frames and frames exceeding limits.
- Use a slow-reading client to observe outbound pressure and queue limits.
- Slow down the business path to observe pending counts, deadlines, and rejections.
- Break handshakes using test configs with mismatched trust/identity.
- Drop connections mid-request to observe timeouts, cleanup, and reconnects.
- Stop an instance mid-connect and right as a reconnect callback is about to run.
- Stop one client borrowing a shared group while another client continues sending/receiving.

For each drill, record:

```text
Hypothesis and injected fault:
Expected impact:
First signal to appear:
Runbook branch followed:
Time to detect, isolate, and recover:
Actions taken and config values before/after:
Evidence verifying cleanup and recovery:
Ambiguous steps or missing permissions/tools:
Changes to feed back into code, observability, or docs:
```

After each drill, fill in missing steps and assign owners for remaining gaps. Instructions referencing non-existent dashboards or untested environment commands are not ready for handoff.

### Final Handoff Exercise

The completed package must include:

1. Wire format specification and connection state machine, with easily verifiable byte/message examples.
2. Bidirectional pipeline diagram and executor handoff boundaries.
3. Failure matrix for requests, connections, and TLS, including retry/idempotency policy.
4. Resource inventory listing owners, borrowers, limits, and cleanup.
5. Verification evidence for framing, errors, backpressure, ByteBuf, and lifecycle.
6. Sufficient dashboards/logs with realistic environment thresholds.
7. Runbooks with concrete actions, rollbacks, recovery criteria, and escalation paths.
8. Results from at least one error-path drill and one shutdown-under-load drill.

Reviewers should pick an arbitrary scenario, such as "request times out right as channel closes," and trace it end-to-end across protocol, request state, buffer references, and metrics. Any segment lacking clear ownership must be clarified before going into production.

## 18. Adjustments When Using UDP

UDP changes critical runbook assumptions:

- One datagram channel can serve multiple peers; closing the socket affects all of them.
- UDP provides no built-in delivery, ordering, or deduplication guarantees.
- Timeouts cannot distinguish lost datagrams, slow peers, or lost responses.
- If the app needs retries, deduplication, sequences, or logical sessions, the application protocol itself must define them.
- Datagram sizes interact with MTU and fragmentation; never apply TCP framing mechanically.

The resource table must include per-peer logical sessions if used, along with TTLs and caps so peer state cannot grow unbounded. Observability must track sent, received, app-measured lost, duplicate, and out-of-order datagrams; never use TCP retransmission metrics to infer UDP behavior.

Never copy a TCP runbook verbatim and merely rename the channel. Re-audit success criteria, reconnect semantics, socket ownership, and overload policies for the actual transport.

## Self-Check Before Finishing

- Can two independent teams produce identical wire bytes solely from the specification?
- When the parser hits malformed data, is it unambiguous whether the connection stays open or closes?
- Does every request have a completion path on timeout, write failure, and channel close?
- Does every buffer retained past a callback have an owner and release path for cancellation/rejection too?
- Does hitting watermarks actually slow the producer rather than merely flipping a metric?
- Does stopping one instance accidentally shut down another instance's group or executor?
- Can on-call engineers distinguish connect, TLS, parser, business, and slow-reader failures?
- After mitigation actions, is there concrete evidence confirming system stability?

A trustworthy runbook starts from well-designed protocols and clear ownership in code. Operations documentation describes how to observe and control those mechanisms; gaps in limits, cleanup, or state must be fixed in the system itself so the instructions are actually executable.
