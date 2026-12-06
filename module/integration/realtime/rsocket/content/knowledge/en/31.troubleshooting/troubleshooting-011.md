# Reading io.rsocket.FrameLogger Logs and Reconstructing Exchange Sequences

When an RSocket request hangs, errors, or terminates early, application logs often show only that a handler threw an exception or a publisher terminated. To see what actually happened on the wire, you need to inspect the frames sent and received by both peers. RSocket Java provides the `io.rsocket.FrameLogger` logger category; setting it to `DEBUG` prints frames by send/receive direction along with stream ID, frame type, flags, length, and metadata/data dumps.

`FrameLogger` helps reconstruct protocol-level exchanges: whether the client sent `SETUP`, whether the server returned a connection-level `ERROR`, which stream a request belongs to, whether the consumer granted `REQUEST_N`, or whether a peer sent `CANCEL` or `KEEPALIVE`. When reading logs, correlate by connection, direction, and stream ID. A stream ID is unique only within a single connection; identical IDs on two different connections do not represent the same request.

This guide explains how to enable `FrameLogger`, understand log structure, interpret key frames, reconstruct timelines for request-response/stream/channel interactions, and distinguish setup, stream, backpressure, and transport errors. It also covers safe log handling since frame dumps can expose sensitive payloads and metadata.

## 1. What Is `io.rsocket.FrameLogger`?

In RSocket Java, `io.rsocket.FrameLogger` is the logger category used internally by the implementation to record frames. You enable `DEBUG` level for this category; you do not instantiate `FrameLogger` yourself or attach a Java handler just to turn logging on.

A frame log entry typically has two parts:

- A logger line showing timestamp, level, thread, category, and direction `sending` or `receiving`.
- A frame description showing `Stream ID`, `Type`, `Flags`, `Length`, followed optionally by hex/ASCII dumps of `Metadata` and `Data`.

Typical log format example:

```text
2026-11-22 10:15:01.120 DEBUG ... io.rsocket.FrameLogger : sending ->
Frame => Stream ID: 0 Type: SETUP Flags: 0b0 Length: 75
Data:

2026-11-22 10:15:01.125 DEBUG ... io.rsocket.FrameLogger : receiving ->
Frame => Stream ID: 0 Type: ERROR Flags: 0b0 Length: 24
Data:
...
```

Exact formatting, flag rendering, and payload dumps vary across RSocket Java versions and logging backends. Interpret `Type`, `Stream ID`, and frame contents according to protocol semantics rather than depending strictly on one log string format.

### 1.1. Enabling Logging in Spring Boot

In `application.properties`:

```properties
logging.level.io.rsocket.FrameLogger=DEBUG
```

Or `application.yml`:

```yaml
logging:
  level:
    io.rsocket.FrameLogger: DEBUG
```

If configuring Logback directly:

```xml
<configuration>
    <logger name="io.rsocket.FrameLogger" level="DEBUG"/>
</configuration>
```

Verify that your log appender accepts `DEBUG` messages; setting the logger level while an appender filters at `INFO` still suppresses frame logs. In multi-instance deployments, enable logging on both sides or at least on the peer under investigation.

### 1.2. Distinguish FrameLogger, Reactor log(), and Netty Wiretap

| Tool | Observation layer | Primary information |
|---|---|---|
| `io.rsocket.FrameLogger` | RSocket protocol frames | Stream ID, frame type, flags, metadata/data |
| Reactor `log()` | Reactive Streams publisher/subscriber | `onSubscribe`, `request(n)`, `onNext`, `onError`, `onComplete`, cancel |
| Netty wiretap | I/O and transport | Netty-level events/bytes depending on config and transport |
| Application logs | Business logic | Route, command ID, handler result, handled exceptions |

`FrameLogger` answers "which frames crossed the connection?" Reactor `log()` answers "which signals and demand did publishers/subscribers emit?" Both complement each other without replacing one another. Likewise, a single Reactor `request(n)` call should not be assumed to emit exactly one `REQUEST_N` frame on the wire, as runtimes and operators can coalesce demand.

## 2. Reading Fields in Frame Logs

A frame entry usually contains the following fields:

| Field | Meaning | Diagnostic use |
|---|---|---|
| `sending` / `receiving` | Direction relative to the logging process | Identifies whether the local peer sent or received the frame |
| `Stream ID` | Interaction ID or `0` for connection | Groups frames belonging to the same stream |
| `Type` | Frame type such as `SETUP`, `REQUEST_RESPONSE`, `PAYLOAD`, `ERROR` | Identifies protocol step |
| `Flags` | Bit flags whose meaning depends on frame type | Indicates metadata, next, complete, follows, respond, etc. |
| `Length` | Frame length printed by the logger | Spots abnormal frames or large payloads |
| `Metadata` | Frame metadata if present | Inspects route, MIME extensions, authentication/context |
| `Data` | Data payload or setup/error data | Inspects schema, error details, and payload |

### 2.1. Send and Receive Directions Are Relative to the Process

In client logs:

- `sending ->` means the client sent the frame to the server.
- `receiving ->` means the client received the frame from the server.

In server logs, the exact same frame has the opposite direction:

- `receiving ->` means the server received the frame from the client.
- `sending ->` means the server sent the frame back to the client.

Therefore, one frame appears twice in centralized logs: once as `sending` on the client and once as `receiving` on the server. That is not two separate requests. When merging logs from both sides, use timestamps, connection identity, and direction to avoid double-counting.

### 2.2. Stream ID and Uniqueness Scope

Stream ID `0` is reserved for connection-level activity such as `SETUP`, `KEEPALIVE`, `LEASE`, `METADATA_PUSH`, `RESUME`, and connection errors. Stream IDs greater than `0` belong to specific interactions.

Per protocol ID allocation rules:

- Clients initiate streams using odd IDs: `1`, `3`, `5`, ...
- Servers initiate streams using even IDs: `2`, `4`, `6`, ...
- IDs must be unique per initiating requester within a connection.

Consequently, ID `1` on connection A is unrelated to ID `1` on connection B. If the logger omits a connection ID prefix, include a correlation/connection identity in application or lifecycle logs so frames can be attributed to the right socket.

RSocket is bidirectional: once a connection is established, either client or server can initiate requests. Thus even stream IDs in server logs may represent server-initiated requests to the client; never assume the server only replies to odd stream IDs.

### 2.3. Flags Depend on Frame Type

Do not interpret a flag bit identically across every frame type. Common flags include:

| Flag | Meaning on the applicable frame |
|---|---|
| `M` | Frame carries metadata |
| `F` | Current fragment has additional fragments following |
| `N` | `PAYLOAD` carries an `onNext` element |
| `C` | `PAYLOAD` signals stream completion |
| `R` | `KEEPALIVE` requests a response from the peer |
| `I` | Ignore flag for unrecognized extensions/frames |

`PAYLOAD` can carry `N`, `C`, or both. Loggers may print `NEXT`, `COMPLETE`, or `NEXT_COMPLETE`; these are interpretations of payload frame flags rather than distinct wire frame types. An empty data payload can still be a valid `NEXT`.

## 3. Frames You Need to Recognize

| Frame | Stream ID | Role |
|---|---:|---|
| `SETUP` | 0 | Client starts protocol processing and sends connection parameters |
| `LEASE` | 0 | Responder grants request quota and validity TTL |
| `KEEPALIVE` | 0 | Checks peer/connection liveness |
| `REQUEST_RESPONSE` | > 0 | Opens a single-request, single-response interaction |
| `REQUEST_FNF` | > 0 | Sends one-way request without waiting for response |
| `REQUEST_STREAM` | > 0 | Opens a response stream and sends initial request N |
| `REQUEST_CHANNEL` | > 0 | Opens a bidirectional interaction with streams in both directions |
| `REQUEST_N` | > 0 | Consumer requests N additional payloads |
| `CANCEL` | > 0 | Cancels an active interaction |
| `PAYLOAD` | > 0 | Delivers a payload or completion signal on a stream |
| `ERROR` | 0 or > 0 | Connection-level error or single-stream error |
| `METADATA_PUSH` | 0 | Sends asynchronous connection-level metadata |
| `RESUME` / `RESUME_OK` | 0 | Initiates and accepts session resumption if supported |

### 3.1. What Information Does SETUP Carry?

`SETUP` is sent by the client with Stream ID `0`. It carries key connection parameters:

- Major/minor protocol version.
- `KEEPALIVE` interval and `Max Lifetime`.
- Resume token if the client requests resumption.
- Data MIME type and Metadata MIME type.
- Setup metadata and setup data if provided.
- Flags for metadata, resume, and lease.

Data and metadata MIME types are declared separately. The protocol transports these strings without interpreting business schemas or semantics; both applications and codecs must agree on the formats.

There is no mandatory `SETUP_ACK` frame signaling setup success. If the server accepts setup, the connection stays open and requests can flow. If the server rejects setup, you typically see an `ERROR` frame on Stream ID `0` followed by connection termination.

### 3.2. ERROR: Distinguish Connection Errors from Stream Errors

This is a critical rule when reading logs:

- `ERROR` with Stream ID `0`: connection-level error, including errors during setup or resume.
- `ERROR` with Stream ID greater than `0`: error belonging to a specific interaction/stream; the connection itself may remain healthy.

Standard error codes include:

| Error code | Value | Meaning |
|---|---:|---|
| `INVALID_SETUP` | `0x00000001` | SETUP is invalid according to the server |
| `UNSUPPORTED_SETUP` | `0x00000002` | One or more SETUP parameters are unsupported |
| `REJECTED_SETUP` | `0x00000003` | Server actively rejected setup; error data may give the reason |
| `REJECTED_RESUME` | `0x00000004` | Server rejected session resumption |
| `CONNECTION_ERROR` | `0x00000101` | Connection is terminating; may close immediately |
| `CONNECTION_CLOSE` | `0x00000102` | Graceful connection shutdown after active streams finish per semantics |
| `APPLICATION_ERROR` | `0x00000201` | Handler/application emitted an error on the stream |
| `REJECTED` | `0x00000202` | Responder rejected a valid request and guarantees it was not processed |
| `CANCELED` | `0x00000203` | Responder canceled the request; side effects may already have started |
| `INVALID` | `0x00000204` | Request is invalid |

Error data is usually a UTF-8 string, though frame dumps may render bytes in hex. Decode the contents using the implementation's encoding before drawing conclusions.

## 4. Enable Logging and Scope Collection Safely

In Spring Boot, you can enable the logger temporarily via configuration:

```properties
logging.level.io.rsocket.FrameLogger=DEBUG
```

Once finished investigating, revert the level to `INFO` or default. On busy systems with many connections, avoid leaving global frame logging at `DEBUG` for long periods because log volume scales rapidly with streams and payloads.

FrameLogger can dump both metadata and data payloads. Those regions may contain:

- Access tokens or authentication metadata.
- User IDs, device IDs, tenant IDs.
- Command bodies, events, PII, or business secrets.
- Setup data and error messages with internal details.

Enable it only in test/staging environments or during brief controlled diagnostic windows. Enforce proper log access controls, cap retention, avoid shipping raw logs externally, and obey masking/redaction policies. Never assume the logger automatically masks tokens or sensitive data.

## 5. Procedure for Reconstructing Exchange Sequences

A disciplined workflow prevents mixing up frames across connections:

1. **Pick the time window:** start before the client connects and end after the error/timeout/disconnect.
2. **Identify peers:** separate client, server, gateway, and transport proxy logs.
3. **Identify connections:** use connection keys, remote endpoints, or correlation context if available. Never use stream ID alone as a global key.
4. **Separate directions:** mark `sending` and `receiving` per process.
5. **Extract connection-level frames:** inspect Stream ID `0` frames first for setup, keepalive, lease, resume, and connection errors.
6. **Group by stream ID:** pair request frames, payloads, request N, cancel, complete, and error for each stream.
7. **Decode metadata/data:** identify routes, MIME types, setup metadata, and error payloads where safe to decode.
8. **Mark terminal events:** `PAYLOAD` with `C`, `ERROR`, or `CANCEL` shows how the stream ended.
9. **Correlate application logs:** match routes, command IDs, trace IDs, handler start/end, and downstream latencies.
10. **Write a timeline:** record timestamp, peer, direction, stream ID, frame, and interpretation; clearly distinguish direct observations from hypotheses.

Frames from the same sender preserve ordering over the transport. When merging client and server logs, timestamps can skew across clocks; synchronize clocks and avoid inferring causality from millisecond differences alone. In tricky cases, treat one peer's log as the primary timeline and use the other peer's log for corroboration.

## 6. Timeline Example: Successful Request-Response

Suppose a client opens a connection and sends one `device.status` request:

```text
Client sending:   SETUP              stream=0
Server receiving: SETUP              stream=0
Client sending:   REQUEST_RESPONSE   stream=1
Server receiving: REQUEST_RESPONSE   stream=1
Server sending:   NEXT_COMPLETE      stream=1
Client receiving: NEXT_COMPLETE      stream=1
```

Interpretation:

1. Client sends connection-level `SETUP`.
2. Server receives setup; there is no separate `SETUP_ACK` in the normal sequence.
3. Client initiates request-response with odd Stream ID `1`.
4. Server handles the request and returns a payload carrying both `NEXT` and `COMPLETE`.
5. Client receives the response; the stream finishes while the connection stays open for further requests.

In real logs, `REQUEST_RESPONSE` metadata may be composite metadata carrying a routing extension. FrameLogger may only dump raw bytes without printing the route string directly. Decode metadata using the matching MIME type/codec or correlate with application logs.

## 7. Timeline Example: SETUP Rejected

A rejected setup sequence can look like this:

```text
Client sending:   SETUP   stream=0  version=major.minor  dataMime=... metadataMime=...
Server receiving: SETUP   stream=0
Server sending:   ERROR   stream=0  code=UNSUPPORTED_SETUP
Client receiving: ERROR   stream=0  code=UNSUPPORTED_SETUP
Transport:        closed
```

This is a connection-level failure, not a per-route request failure. Check:

- Major/minor protocol version sent by client vs. supported by server.
- Whether Data MIME type and Metadata MIME type are supported by the server.
- Compatibility of setup parameters like keepalive/lifetime, lease, or resume.
- Whether setup metadata uses valid encoding/extensions and passes policy checks.
- Whether authentication/authorization failed at setup time.

`UNSUPPORTED_SETUP` indicates one or more setup parameters are unsupported. `INVALID_SETUP` indicates malformed frames/parameters. `REJECTED_SETUP` usually reflects an active server rejection; error data may cite policy or authentication reasons. Exact error codes depend on server classification and implementation.

If client logs show `SETUP` sent while the server never logs receiving it, do not jump to MIME-type conclusions: the failure may lie beneath RSocket, such as DNS, TCP connect, TLS handshake, WebSocket upgrade, proxy, or firewall. FrameLogger only sees frames once the transport delivers bytes to the RSocket layer.

## 8. MIME Type and Metadata: Read the Right Layer

SETUP declares two separate MIME types:

- **Data MIME type:** format of payload data, such as JSON or CBOR.
- **Metadata MIME type:** format of metadata, potentially composite metadata carrying routing/authentication extensions.

Common scenarios:

| Log symptom | Possibility to check |
|---|---|
| `ERROR` stream 0 + `UNSUPPORTED_SETUP` | Server does not support a setup parameter, possibly MIME type or feature |
| `ERROR` stream 0 + `REJECTED_SETUP` | Server rejected setup by policy; read error data and auth logs |
| Setup accepted, yet request gets `ERROR` stream > 0 | Codec, route, metadata extension, or handler may be failing at stream level |
| Request has metadata flag, yet bytes fail to decode | Metadata MIME type/codec or composite metadata format mismatch |
| Route missing in dump | FrameLogger may be printing raw bytes; decode metadata rather than assuming empty route |

The protocol carries MIME type strings without validating application schemas. A protocol-valid MIME type can still lack a matching decoder in Spring/service codecs. When setup passes yet the first request fails codec decoding, the error surfaces as a stream-level `ERROR`, not `UNSUPPORTED_SETUP`.

## 9. Reconstructing Request-Stream and Flow Control

Example where a client opens request-stream with initial demand `2`:

```text
Client sending:   REQUEST_STREAM  stream=3  initialRequestN=2
Server receiving: REQUEST_STREAM  stream=3
Server sending:   PAYLOAD         stream=3  NEXT
Server sending:   PAYLOAD         stream=3  NEXT
Client receiving: PAYLOAD         stream=3  NEXT
Client receiving: PAYLOAD         stream=3  NEXT
Client sending:   REQUEST_N       stream=3  n=2
Server receiving: REQUEST_N       stream=3  n=2
Server sending:   PAYLOAD         stream=3  NEXT
Server sending:   PAYLOAD         stream=3  COMPLETE
```

Interpretation:

- `REQUEST_STREAM` opens the stream and grants initial request N.
- Server can emit only within granted demand.
- Once the client consumes items and wants more, it sends `REQUEST_N`.
- `PAYLOAD` with `NEXT` delivers an item; `COMPLETE` ends the stream.

If the producer stops emitting after exhausting initial demand and no new `REQUEST_N` appears in logs, that can be normal backpressure in action. Check whether the subscriber is processing slowly, buffering, or has stopped requesting. Never treat missing `PAYLOAD` frames as a bug without checking demand and the data source.

`REQUEST_N` counts payloads, not bytes. A small request N can still permit huge payloads; diagnosing memory pressure also requires checking payload lengths and queue/buffer metrics.

## 10. Reconstructing Bidirectional Request-Channel

`REQUEST_CHANNEL` opens an interaction carrying data in both directions. After the channel-opening frame, subsequent payloads in each direction travel as `PAYLOAD` frames. Each consumer grants demand to the producer in its direction via `REQUEST_N`.

| Direction | Producer | Consumer | Log evidence |
|---|---|---|---|
| Client → Server | Client | Server | Client sends `PAYLOAD`; server sends `REQUEST_N` to grant credit |
| Server → Client | Server | Client | Server sends `PAYLOAD`; client sends `REQUEST_N` to grant credit |

When constructing a channel timeline, do not collapse both directions into a simple "request/response" sequence. Group by the same stream ID while clearly marking peer and direction. One side may keep sending while the other pauses for lack of granted demand.

## 11. CANCEL, FNF, and Connection-Level Frames

### 11.1. CANCEL

`CANCEL` carries a Stream ID greater than `0` and requests aborting an active interaction. It can appear when:

- The client uses `take(n)` or a user leaves a screen.
- A timeout cancels upstream.
- A service no longer needs results.
- Connection lifecycle cancels dependent streams.

When seeing `CANCEL`, inspect application logs to identify who initiated cancellation and whether the server stopped work and cleaned up resources. `CANCEL` is a normal reactive control signal, not automatically a request error.

### 11.2. FIRE-AND-FORGET

`REQUEST_FNF` is a one-way request. No response payload is expected on that stream. Therefore, seeing no `PAYLOAD` returned after `REQUEST_FNF` is normal behavior. If business logic requires confirmation that a command was processed, use an application-level acknowledgement or switch to request-response.

### 11.3. KEEPALIVE

`KEEPALIVE` always uses Stream ID `0`. Clients usually send it periodically with the `R` flag requesting a reply; peers respond with `KEEPALIVE` with the respond flag cleared and echoing data per protocol. If keepalives go out without replies within the configured lifetime, compare:

- Keepalive interval and max lifetime in SETUP.
- Receiving peer logs and intermediate network/proxies.
- Event-loop lag or CPU starvation.
- Connection close/error immediately following the timeout window.

Keepalive only proves the peer is exchanging protocol frames; it does not prove business handlers or databases are healthy.

### 11.4. LEASE, METADATA_PUSH, and RESUME

- `LEASE` uses Stream ID `0`, granting an allowed request quota for a TTL window. If a lease expires or quota hits 0, the requester may be disallowed from opening new requests until the next lease.
- `METADATA_PUSH` uses Stream ID `0`, sending asynchronous connection-level metadata.
- `RESUME` and `RESUME_OK` use Stream ID `0`. If the server returns `ERROR[REJECTED_RESUME]`, the session cannot resume; the client must perform a full reconnect/resync per application design.

## 12. Distinguish SETUP Errors, Stream Errors, and Transport Errors

| Log symptom | Scope | Investigation path |
|---|---|---|
| No `SETUP` frame on client | Before or during RSocket connection creation | Check client lifecycle, logger level, and transport connect |
| Client sends `SETUP`, server never receives | Likely failed beneath RSocket layer | DNS, TCP, TLS, WebSocket upgrade, proxy/firewall |
| Server receives `SETUP`, sends `ERROR` stream 0 | Connection establishment | Version, MIME type, setup metadata, auth/policy, resume/lease support |
| SETUP accepted, later request errors stream > 0 | Specific interaction | Route, codec, metadata decode, handler, and downstream |
| `REQUEST_STREAM` then no payloads after demand exhausted | Flow control | Was a new `REQUEST_N` sent, does source have data, is consumer still processing |
| `REQUEST_FNF` has no response | Normal for interaction type | Verify side effects via separate application logs/ACKs |
| `CANCEL` before response completes | Stream cancelled | Look for timeouts, `take`, client disconnects, or cancel logic |
| `KEEPALIVE` not echoed and connection closes | Connection liveness | Timeouts, event loop, network, proxy idle timeout |
| `ERROR` stream 0 after running fine | Connection terminated | Close reason, protocol/transport error, and shutdown |

A Stream ID `0` `ERROR` is a major indicator of a connection-level failure. An `ERROR` on stream ID `1`, `3`, `2`, etc. usually terminates only that interaction; other streams on the connection can continue.

## 13. Practical Investigation Timeline Template

When reporting a bug, build a timeline table rather than pasting hundreds of raw log lines:

| Time | Peer | Direction | Stream ID | Frame | Interpretation |
|---|---|---|---:|---|---|
| 10:15:01.120 | Client | sending | 0 | SETUP | Initiate connection |
| 10:15:01.123 | Server | receiving | 0 | SETUP | Server receives setup params |
| 10:15:01.130 | Client | sending | 1 | REQUEST_RESPONSE | Open request route `device.status` |
| 10:15:01.132 | Server | receiving | 1 | REQUEST_RESPONSE | Server receives request |
| 10:15:03.131 | Server | sending | 1 | ERROR | Handler/downstream failed or request rejected |
| 10:15:03.134 | Client | receiving | 1 | ERROR | Caller receives stream error |

These are illustrative entries. In a real incident, fill in verified routes, IDs, and timestamps from logs. State clearly which items are direct observations and which are hypotheses.

A good timeline includes:

- Environment, service version, transport, and masked endpoints.
- Connection key or correlation ID to distinguish multiple connections.
- Timestamps and timezone.
- Peer and `sending`/`receiving` direction.
- Stream ID, frame type, flags, and error codes.
- Decoded route/metadata if available.
- Application handler start/end and downstream errors.
- Brief conclusion backed by the supporting frame evidence.

## 14. Common Mistakes When Reading FrameLogger

| Mistake | Why wrong | Correct reading |
|---|---|---|
| Treating `io.rsocket.FrameLogger` as a class to instantiate | It is a logger category controlled via log levels | Set `io.rsocket.FrameLogger=DEBUG` |
| Grouping stream IDs without separating connections | IDs are unique only within a connection/requester | Group by connection first, then stream ID |
| Assuming `sending` always means client-sent | Direction is relative to the logging process | Check whether the log came from client or server |
| Treating any `ERROR` as a dead connection | Errors on stream > 0 affect only that interaction | Check the Stream ID of the ERROR |
| Treating missing response after FNF as an error | FNF has no response | Use application acknowledgements if required |
| Treating missing PAYLOAD as producer failure | Consumer may not have granted demand | Inspect initial request N and REQUEST_N |
| Reading flags identically across all frame types | Flag bits depend on frame type | Interpret flags per frame type |
| Assuming hex metadata means empty route | Composite metadata may simply be unparsed | Decode using matching metadata MIME/extension |
| Assuming SETUP success needs SETUP_ACK | Protocol requires no separate ack frame | Verify connection continues and requests process |
| Leaving DEBUG enabled long-term in production | Payloads/metadata may be sensitive and logs grow huge | Enable briefly, scope tightly, and protect logs |

## 15. Quick Runbook During Failures

1. Enable `io.rsocket.FrameLogger` at `DEBUG` for a controlled investigation window.
2. Collect client and server logs over the same window; note timezones and instance IDs.
3. Identify the connection and look for Stream `0` `SETUP`/`ERROR` first.
4. If setup was rejected, read error code/data and compare versions, data/metadata MIME types, setup metadata, and auth policies.
5. If setup succeeded, pick the failing request's stream ID and trace request → payload/request N → complete/error/cancel.
6. Inspect `REQUEST_N` to confirm consumer demand; never blame the producer when credits are exhausted.
7. Decode metadata with the exact MIME type to verify route or authentication extensions.
8. Correlate application logs/traces to identify failing handlers and downstreams.
9. Mask sensitive data and save a minimal timeline containing sufficient evidence.
10. Turn off DEBUG once collected and document findings/runbook updates.

If server frame logs show nothing even though the client logged `sending`, investigate transport/TLS/proxies before touching routes. If there is a Stream ID `0` `ERROR`, focus on connection/setup. If `ERROR` hits only specific streams, keep the connection and healthy streams within scope before deciding to reconnect everything.

## 16. References

- [RSocket Java – Debugging](https://github.com/rsocket/rsocket-java#debugging): guide to enabling `io.rsocket.FrameLogger` at debug level.
- [RSocket Protocol](https://rsocket.io/about/protocol/): frame headers, stream IDs, SETUP, ERROR, request/stream/channel, flow control, and resumption.
- [RSocket Java 1.1.5 – FrameType Javadoc](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/frame/FrameType.html): frame names and descriptions in the Java API.
- [RSocket Client CLI – FrameLogger examples](https://github.com/making/rsc#log-options): example `sending`/`receiving` output, frame headers, and metadata/data dumps.
