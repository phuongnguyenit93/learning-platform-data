# Buffer capacity limits and session retention duration

RSocket Resume enables two peers to continue a logical connection after a TCP or WebSocket transport is briefly interrupted. To do so, each side must retain session state and store frames it has sent that the peer has not yet acknowledged receiving. Once a new transport is established, both sides exchange received positions and replay missing data.

Recovery capability depends on two operational bounds: **resume buffer capacity** and **session retention duration**. The buffer must be large enough to hold data across the disconnection period; the session must still exist when the peer returns. If either limit is exceeded, the old session may fail to resume and the application must open a new connection, then recover business state on its own.

## 1. What does Resume retain when the transport is interrupted?

When Resume is enabled and both peers support it, the RSocket connection has a resume token identifying the session. Each side retains unacknowledged outbound frames along with the send/receive positions needed to continue the frame stream after reconnecting.

General sequence:

1. Client and server establish an RSocket session with Resume enabled.
2. During operation, each side sends frames and keeps outbound data in the resume buffer until it learns the peer has received up to that position.
3. The transport breaks. The logical session and buffer are retained for the configured duration.
4. The client opens a new transport and sends `RESUME` with the token and the send/receive positions it knows.
5. The server checks the token, verifies the session is still valid, and confirms the needed replay data remains in the buffer.
6. If continuation is possible, the server returns `RESUME_OK`; both sides synchronize positions and replay unacknowledged frames.
7. Active streams continue on the restored logical connection.

```text
Client                                      Server
  |                                            |
  |------ SETUP (Resume enabled, token) ------>|
  |<------------- SETUP response --------------|
  |                                            |
  |------ PAYLOAD ---------------------------->|
  |<----- PAYLOAD -----------------------------|
  |                                            |
  |         transport interrupted              |
  X                                            X
  |                                            |
  |------ RESUME (token, positions) ---------->|
  |<----- RESUME_OK (peer position) -----------|
  |                                            |
  |------ replay missing frames -------------->|
  |<----- replay missing frames ---------------|
  |                                            |
  |          streams continue                  |
```

Resume restores an existing logical connection, including its streams. This differs from opening a completely new RSocket connection via `SETUP`. If the old session has expired or the buffer no longer holds the frames needing replay, the peer cannot continue that session.

## 2. What data does the resume buffer store?

Each peer must retain frames it has sent that have not yet been acknowledged as received by the peer. Upon receiving received-position updates from the peer, the sender can discard buffer segments older than that position. If the transport breaks, unacknowledged frames remain available for replay after resume.

Points to keep in mind:

- The buffer is measured in **bytes**, not Java object count or business payload count.
- Sizing must include frame headers, metadata, and data stored in the implementation's internal representation.
- Both sides retain their own outbound data; client and server buffers may require different capacities.
- Multiple streams share one logical connection. A single high-throughput stream emitting large payloads can consume most of the session's buffer and affect the resumability of other streams.
- The buffer must preserve frame order so data can be replayed by transmission position.

During normal connectivity, received-position info is updated via the protocol's Resume mechanism, including the position field in `KEEPALIVE`. When the transport drops, the sender receives no new acknowledgements and may have to hold more frames than usual; therefore, budget a safety margin.

The resume buffer is a retransmission buffer for protocol replay. It is not a durable message queue replacing a broker, database, or transactional outbox. Do not treat an in-memory buffer as long-term event storage.

## 3. Sizing the buffer by throughput and outage duration

Required buffer capacity depends on outbound byte rate and how long the peer might fail to receive or acknowledge data. A practical estimation formula:

\[
B_{required} = (R_{peak} \times T_{outage} + B_{burst}) \times S
\]

Where:

- `R_peak`: peak outbound data rate, in bytes/second.
- `T_outage`: duration to tolerate while the transport is interrupted or frames cannot be acknowledged.
- `B_burst`: headroom reserved for short data bursts.
- `S`: safety factor to cover overhead, traffic variance, and measurement error.

Measure in actual frame bytes retained by the resume store whenever possible. If only application-level payload metrics are available, add frame/metadata overhead and use a sufficiently large safety factor. Calculate separately for client → server and server → client; the higher-rate direction typically requires a larger buffer.

### 3.1. Estimation example

Suppose a session has a peak outbound rate of `1.5 MiB/s`, needs to tolerate a `20-second` outage, budgets `10 MiB` for bursts, and uses a safety factor of `1.5`:

\[
B = (1.5 \times 20 + 10) \times 1.5 = 60\ MiB
\]

Thus, roughly `60 MiB` of buffer is needed for that outbound direction of a single session. With 100 concurrent sessions at a similar usage level, this buffer alone can require around `6,000 MiB` (approximately `5.9 GiB`) on each side holding those outbound frames—excluding object overhead, session metadata, and application memory.

This example is a capacity estimate, not an RSocket default. Measure high-percentile throughput per actual connection type; relying on system-wide averages can underestimate high-volume sessions.

### 3.2. Simple Java sizing calculator

You can place this calculation in application configuration to compare scenarios before choosing limits for the resume store:

```java
import java.time.Duration;

record ResumeBufferBudget(
    long peakBytesPerSecond,
    Duration outageWindow,
    long burstBytes,
    double safetyFactor
) {
    long requiredBytes() {
        if (peakBytesPerSecond < 0 || burstBytes < 0
                || outageWindow.isNegative() || safetyFactor < 1.0) {
            throw new IllegalArgumentException("Invalid resume buffer budget");
        }

        double trafficBytes = peakBytesPerSecond
            * (outageWindow.toMillis() / 1000.0);
        return (long) Math.ceil((trafficBytes + burstBytes) * safetyFactor);
    }
}

var budget = new ResumeBufferBudget(
    1_572_864L,              // 1.5 MiB/s
    Duration.ofSeconds(20),
    10L * 1024 * 1024,       // burst 10 MiB
    1.5
);

long bufferBytes = budget.requiredBytes();
```

This is an application-level capacity calculator, not a standard Spring Boot or RSocket configuration API. Pass the computed result into your implementation's resume store/buffer and verify the units expected by that API. Some libraries configure byte limits, while others accept a custom store.

## 4. Buffer limits and behavior when full

Resume succeeds only if the sender still retains data starting from the position the peer asks to replay. If old frames have been evicted or the buffer lacks space to retain new frames, the implementation no longer has enough data to continue the session properly.

Do not assume that when the buffer fills, the library will silently drop old frames and continue safely. Exact behavior depends on the implementation and resume store; it may cause send errors, close the session, or cause subsequent resume attempts to fail. Read the contract of your deployed RSocket Java version and test the overflow branch explicitly.

Control measures:

- Set per-session byte limits and an aggregate memory limit across all sessions.
- Monitor outbound rate, occupancy, high-water mark, and peer acknowledgement rate.
- Throttle producers or reduce emission frequency as the buffer approaches its threshold.
- For telemetry where sampling loss is acceptable, consider sampling, aggregation, or keeping only the latest value at the application layer before emitting frames.
- For data that cannot be lost, use a durable queue/outbox to persist events; do not grow an in-heap resume buffer indefinitely.
- When the buffer can no longer keep up, terminate the session per a clear policy and let the application recover from a checkpoint or saved state.

`REQUEST_N` regulates how many application payloads a subscriber wants to receive on a stream. It helps prevent a producer from outrunning a consumer, but it does not replace a byte limit on the resume buffer. A single payload can be very large, and multiple streams can emit concurrently on the same session.

## 5. Session retention duration

Session retention is how long a peer keeps a logical session's state after transport loss, giving the other peer an opportunity to reconnect and send `RESUME`. This is a local policy of the implementation/resume store; do not assume the two peers automatically negotiate an identical retention value via `SETUP`.

Retention must be long enough to cover the entire time needed for:

1. Detecting transport loss.
2. Waiting for network recovery or device network handoff.
3. Executing reconnect attempts with backoff.
4. Opening a new transport and completing the `RESUME` handshake.
5. Synchronizing positions and replaying missing data.

You can use a planning formula:

\[
T_{retention} \ge T_{detect} + T_{reconnect} + T_{resume} + T_{replay} + T_{margin}
\]

This is a design time budget, not a mandatory wire-protocol formula. For instance, if the application needs up to 45 seconds to detect and reconnect, 5 seconds for handshake, 10 seconds for replay, and 20 seconds of headroom, retention should be at least roughly 80 seconds. Verify this against actual outage-duration distributions afterward.

### 5.1. Retention too short

If a session expires before the client reconnects, the server may have deleted the token/session state and buffer. The client cannot resume the old session even if the new transport opens successfully. The application must create a new session, restore subscriptions, and resynchronize business state.

### 5.2. Retention too long

Keeping sessions longer increases the number of idle sessions, resume stores, and metadata that must be maintained. With many clients, frequent device disconnects, or abandoned sessions, overly long retention increases memory, file descriptors, and state-management overhead.

Choose retention based on recovery targets and disconnect duration distributions, while enforcing total session limits and an expired-session cleanup policy.

## 6. Distinguishing session retention from KEEPALIVE and other timeouts

Different timeouts in RSocket answer different questions:

| Parameter | Question answered | Effect |
|---|---|---|
| KEEPALIVE interval | How often does the client send health-check signals? | `KEEPALIVE` emission frequency and control traffic. |
| KEEPALIVE Max Lifetime | How long does the client wait for a `KEEPALIVE` response before considering the peer dead? | Time to detect an unresponsive peer per client policy. |
| Session retention | After the transport breaks, how long is Resume state retained? | Time window to recover the logical session. |
| Stream/request timeout | How long is a business interaction allowed to run? | May terminate a stream even while the connection stays active. |
| TCP/proxy idle timeout | How long does infrastructure keep an idle transport open? | May close the transport independently of session retention. |

Do not set every timeout to the same value. `KEEPALIVE` detects unresponsive peers; session retention preserves state after transport loss; business timeouts bound request processing time. When budgeting retention, account for failure-detection time per `KEEPALIVE` settings while keeping the targets distinct.

## 7. Configuration and management in Java/Spring

In RSocket Java, Resume is configured at the `RSocketConnector` layer alongside the state-storage/resume store mechanism. Spring applications can customize the connector via `RSocketRequester`'s builder or corresponding transport configuration. Exact API names and buffer configurability depend on the library version; check your specific version rather than copying a non-standardized Spring Boot property.

When deploying, explicitly decide on the following configuration items in your application:

| Configuration item | Value to decide |
|---|---|
| Resume enabled | Whether client and server support, enable, and accept Resume. |
| Resume token | How unpredictable, unique, session-bound tokens are generated. |
| Resume store | Whether unacknowledged outbound frames are stored in memory or a custom store. |
| Max buffer bytes | Byte cap per session/outbound direction per API capabilities. |
| Session retention | How long session state is kept after transport interruption. |
| Reconnect retry | Attempt count, backoff, jitter, and total reconnect window. |
| Overflow policy | Behavior when the buffer fills or the peer resumes too late. |

No single default `buffer size` and `session duration` pair fits every application. A library version's defaults are only a starting point; measure load, inspect store limits, and simulate network faults before going to production.

## 8. Security and recovery after restart

The resume token allows a peer to identify and potentially continue a session. Treat the token as sensitive data:

- Generate unpredictable tokens and never reuse them across sessions.
- Do not write full tokens to logs, traces, or metric labels.
- Protect the transport with TLS when appropriate and authenticate peers before accepting resume.
- Bind sessions to an authenticated identity/tenant; tokens do not replace authentication and authorization.
- Delete tokens and state when sessions expire or are intentionally closed.

If the resume store is purely in-memory, a process restart typically wipes buffers and session state. In that case, even if the client holds a token and reconnects within the retention window, the new server lacks sufficient data to resume. Surviving restarts or failover to another node requires a shareable/durable store and a mechanism to route sessions to where state resides. Not every implementation supports this; verify your library's capabilities and deployment architecture.

Even when Resume works, it restores the session's frame stream—it does not replace business state persistence. Committed transactions, background jobs, event logs, and checkpoints need their own storage mechanisms. If resume fails and the application opens a new session, event IDs, sequence numbers, and idempotency enable safe resynchronization.

## 9. Metrics to monitor

To tune buffers and retention, collect metrics per session and system-wide:

- Resume buffer occupancy in bytes, maximum capacity, and high-water mark.
- Outbound frame/byte rate, peer acknowledgement rate, and age of the oldest unacknowledged frame.
- Counts of transport disconnects, resume attempts, resume successes, and resume failures.
- Resume failure reasons: invalid token, expired session, buffer missing required replay position, or transport error.
- Retained session count, session age, expired sessions, and evicted sessions.
- Replayed bytes, replay duration, and time from disconnect until streams resume.
- Buffer overflow counts, application-level sampled/dropped event counts, and new-connection fallbacks.

Do not place resume tokens or sensitive identifiers in metric labels. Use a non-sensitive correlation ID to tie together logs and traces of a disconnect/reconnect event.

## 10. Testing buffer and retention

Test cases should cover both brief faults and limit-exceeding scenarios:

1. Interrupt transport briefly, reconnect before session expiration, and confirm the same logical session resumes.
2. Send bidirectional data before disconnecting; confirm unacknowledged frames replay in exact order.
3. Generate high throughput or large bursts; verify buffer occupancy rises as expected and stays within memory budgets.
4. Fill the buffer; confirm the implementation errors or rejects resume per contract rather than silently dropping unacknowledged data.
5. Reconnect after session retention expires; confirm resume fails cleanly and the application can open a new session.
6. Supply a wrong token or another principal's token; verify the server rejects resume.
7. Restart the process while using an in-memory store; confirm the old session is not assumed recoverable.
8. Run many concurrent sessions; measure total memory, session cleanup, and the impact of a high-volume stream on sibling streams sharing the connection.
9. Test `KEEPALIVE` timeout, proxy idle timeout, and retention together so reconnect intervals do not exceed the session retention window.

In integration tests, verify not only that the new transport opens, but also old streams, frame positions, replayed data, buffer cleanup, and post-resume application state.

## 11. Conclusion

The resume buffer must hold enough bytes for unacknowledged outbound frames over the expected outage duration; session retention must be long enough for the peer to detect failure, reconnect, complete `RESUME`, and receive replay data. Size the buffer from peak throughput, outage duration, and bursts; size retention from the full reconnect/replay window. Monitor occupancy and retention times, test overflow/expiry, protect resume tokens, and prepare business-level recovery when an old session can no longer continue.
