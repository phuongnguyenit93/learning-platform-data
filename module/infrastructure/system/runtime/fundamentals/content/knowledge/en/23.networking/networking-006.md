# Half-Close, Full Shutdown, and Detecting Lost Connections

## 1. Why Distinguish Half-Close from Closing the Entire Connection?

TCP is a bidirectional data transfer protocol. Both ends can send data independently: one side sends requests, the other sends responses; within an interactive session, both can continue sending data until one direction or the entire connection is closed.

Therefore, when one end stops sending data, it does not necessarily mean it no longer wants to receive data. For example, a client finishes sending a request body and signals it will send no more bytes, yet still wants to receive the processing result from the server. This is a **half-close** scenario.

If both send and receive directions end, the connection is completely closed according to the proper procedure. If the connection is reset or the link drops abruptly, that is a different situation from an orderly close.

This lesson belongs to the **Networking** chapter of **RUNTIME_FUNDAMENTALS** — understanding language-independent runtimes. Runtime in this lesson refers to the runtime of **programs and software in general**, not belonging to any single programming language. The principles apply to sockets, TCP, TLS, native runtimes, virtual machines, servers, clients, and networked communication systems.

**Main idea:** half-close terminates one transmission direction while keeping the other direction active; full shutdown terminates both directions locally; FIN represents an orderly one-way TCP close; RST represents a reset/abort; and detecting a lost connection relies on EOF, I/O errors, timeouts, keepalives, or heartbeats depending on the failure mode.

## 2. TCP Is Two Independent Bidirectional Streams

TCP provides a full-duplex byte stream: each endpoint can send and receive data. The two data directions have separate close states:

- **Direction A → B:** A sends, B receives.
- **Direction B → A:** B sends, A receives.

An endpoint can stop sending in its direction while continuing to receive data in the opposite direction.

```text
Endpoint A                         Endpoint B
    |                                  |
    |---------- data A → B ---------->|
    |<--------- data B → A -----------|
    |                                  |
    |--- FIN: A will send no more ---->|
    |                                  |
    |<--------- response B → A -------|
    |                                  |
    |<--------------- FIN -------------|
    |                                  |
```

FIN from A only ends the A → B byte stream. B can still send data B → A until that direction is also closed.

## 3. What Is Half-Close?

**Half-close** is the state in which one endpoint ends its ability to send data in one direction of a connection while retaining the ability to receive data in the other direction.

Common scenario:

1. Client sends the entire request body.
2. Client signals that no more request bytes remain.
3. Server receives the end-of-stream indicator for the client's send direction.
4. Server finishes processing and continues sending the response.
5. Client still reads the response despite having closed its own send direction.

Half-close is especially useful when a protocol uses EOF in one direction to signify «all data has been sent», yet still needs a response in the opposite direction.

### Half-Close Does Not Mean a Dead Connection

After one side half-closes its send direction, the TCP connection can still remain active in the other direction. The application should not release all connection state or stop reading the response merely because it stopped sending the request.

## 4. FIN: TCP's Orderly Close Signal

In TCP, **FIN (finish)** is a flag in a segment indicating the sender has finished its data stream. FIN is ordered together with TCP data in that direction.

When B receives FIN from A:

- B receives bytes sent before FIN in TCP order.
- Once all data before FIN has been read, receive operations at B may report EOF (commonly `read` returning 0 bytes in stream APIs).
- B knows A will send no further TCP bytes in direction A → B.
- B can still send data back to A if direction B → A has not closed.

FIN is an orderly close of **one send direction**. It does not mean both endpoints have freed their sockets, nor does it prove the peer application has processed every byte at the business layer.

## 5. RST: Resetting or Aborting a Connection

**RST (reset)** is a TCP signal used to reset a connection in situations such as a segment not belonging to a valid connection or an endpoint aborting the connection.

RST differs from FIN:

| FIN | RST |
| --- | --- |
| Orderly close of one send direction | Reset/abort of the connection |
| Data before FIN is ordered before the end marker in that direction | Can cause unprocessed/unread data to be lost from the application's view |
| Peer can continue sending in the opposite direction | Connection is typically treated as errored/reset across the whole TCP session |
| Receiver typically sees EOF after reading all data received before FIN | Receiver typically sees an error such as connection reset |

RST can appear when an application closes a socket abortively, sends to a port with no listener, or when the network stack detects invalid state. Do not infer that every RST has the same business cause.

## 6. How Do `shutdown` and `close` Differ?

These two operations are often confused:

- **shutdown:** alters the socket's send/receive capabilities in the selected direction(s). It can disable sending, receiving, or both.
- **close:** releases the local handle/descriptor owned by the application. When no references/descriptors hold the socket, the TCP stack can initiate the closing sequence per socket state and options.

Common mode names on POSIX-like systems:

| Mode | General Meaning |
| --- | --- |
| SHUT_RD | Disables receiving on the local side |
| SHUT_WR | Disables sending on the local side; TCP can send FIN after queued data |
| SHUT_RDWR | Disables both sending and receiving on the local side |

On Windows, the Winsock API uses corresponding values such as `SD_RECEIVE`, `SD_SEND`, and `SD_BOTH`. Exact names and behavior details depend on the platform.

### Shutdown of Send Direction Is Commonly Used for Half-Close

After calling shutdown on the send direction:

- The application sends no more data through that direction.
- Previously queued data can continue being transmitted.
- TCP sends FIN when appropriate in stream order.
- The application can still read data from the peer if the receive direction remains open.

### `close` Does Not Always Mean «Immediate FIN»

A socket may have multiple referencing descriptors/handles, such as after duplication or sharing across components. Closing one descriptor may simply decrement a reference count; the underlying socket may still be held by another descriptor. Close behavior is also affected by socket state and options such as linger.

Therefore, distinguish «closing my handle» from «TCP has completed closing at both ends».

## 7. Common Half-Close Workflow

A client sending a request might perform:

1. Connect to the server.
2. Send headers and body.
3. Flush any application-buffered data if present.
4. Call shutdown on the send direction (e.g., `SHUT_WR`).
5. Continue reading the response until EOF, error, or deadline.
6. Close the remaining handle and release resources.

Pseudocode:

```text
socket = connect(server)
send_all(socket, request)
flush_application_buffer_if_needed(socket)
shutdown(socket, SHUT_WR)

while true:
    data = receive(socket)
    if data == EOF:
        break
    append_response(data)

close(socket)
```

Pseudocode illustrates the concept. Specific APIs may use shutdown, send, recv, stream wrappers, or completion events. Partial writes, errors, and timeouts must be handled at each step.

## 8. Full Shutdown (Both Directions)

Full shutdown terminates both the send and receive capabilities of the endpoint. In TCP, the two directions have separate FINs and close states; closing typically proceeds through a sequence of TCP exchanges rather than a single bit saying «the whole connection is closed».

A graceful close procedure might be:

1. Application stops generating new messages.
2. Complete or cancel outbound messages in progress per protocol.
3. Flush application buffers.
4. Shut down the send direction and emit FIN.
5. Read remaining data/final response if required by the protocol.
6. Receive FIN from the peer or finish per deadline/policy.
7. Release the socket handle.

If the application does not need to read further data, it can disable both directions or close per appropriate semantics. However, closing both directions too early can drop responses or data the peer is still sending.

## 9. Conceptual TCP Close Handshake

A TCP connection typically terminates orderly via FIN and ACK exchanges. Because each direction is independent, termination can occur at staggered times:

```text
Endpoint A                              Endpoint B
    |                                       |
    |---------------- FIN ---------------->|
    |<--------------- ACK -----------------|
    |                                       |
    |  A sends no more; can still receive  |
    |<--------------- data ----------------|
    |<--------------- FIN -----------------|
    |---------------- ACK ---------------->|
    |                                       |
```

This is a simple example of active close from A followed by close from B. Actual ordering can differ depending on which endpoint initiates closing, remaining data, and protocol state.

### Related TCP States

- **FIN-WAIT-1:** endpoint sent FIN and awaits corresponding ACK/FIN.
- **FIN-WAIT-2:** FIN was ACKed; endpoint awaits peer ending the remaining send direction.
- **CLOSE-WAIT:** endpoint received FIN and awaits the local application closing its send direction.
- **LAST-ACK:** endpoint sent FIN after receiving FIN and awaits the final ACK.
- **TIME-WAIT:** an endpoint retains state for a period per TCP rules to handle delayed segments and ensure protocol-compliant closure.

State names are TCP stack states, not application business states. Applications should not rely on a single TCP state while ignoring I/O outcomes and API contracts.

## 10. Why Can Prolonged CLOSE-WAIT Indicate a Bug?

When the local endpoint receives FIN, TCP can transition to CLOSE-WAIT. This indicates the peer closed its send direction; the local application still has the opportunity to read remaining data and decide when to close its own send direction.

If a socket stays in CLOSE-WAIT for too long, the application might:

- Fail to detect or handle EOF.
- Keep the socket in a pool even though the session ended in one direction.
- Be waiting on work that never completes.
- Have forgotten to close the socket after finishing processing.
- Have a state machine bug preventing requests from reaching cleanup.

Many long-lived CLOSE-WAIT sockets often suggest a resource leak or missing EOF handling in the application. However, consider the protocol and expected socket retention before concluding.

## 11. What Does EOF Mean?

With a TCP stream, when the peer sends FIN and all bytes before FIN have been read, receive operations typically report **EOF**. EOF means the peer has ended its send direction.

EOF does not necessarily mean:

- The peer shut down its process.
- The peer can no longer receive data.
- The entire bidirectional connection has closed.
- The peer application finished processing the last message.
- Data has been persisted durably on the peer side.

The application must interpret EOF according to the protocol. If the protocol uses EOF to terminate a message/body, EOF can be a valid delimiter. If the protocol requires an additional response or acknowledgment, the local side still needs to continue the proper processing flow.

## 12. EOF Differs from Connection Errors

| Observation in Application | Common Meaning |
| --- | --- |
| Read returns data | Bytes received; may be only part of a message |
| Read returns 0 bytes on TCP stream | Peer orderly closed its send direction and all data before FIN was read |
| Read reports connection reset | Connection was reset; not a graceful EOF |
| Read times out | No data within deadline; does not prove peer is dead |
| Read interrupted/cancelled | Operation interrupted per API; check cause |
| Write reports broken pipe/reset | Send direction is no longer usable or peer/stack closed/reset |

Exact error codes differ by OS/runtime. Do not lump EOF, timeouts, and resets into a single «disconnected» state.

## 13. Detecting Lost Connections: What Can Be Known Immediately?

A TCP connection can be lost in multiple ways:

- Peer closes orderly and sends FIN.
- Peer resets the connection and sends RST.
- Peer process crashes or machine powers off abruptly.
- Network breaks, route disappears, or firewall drops packets.
- Peer is alive, yet the application stops responding.
- Network device evicts connection state.

FIN and RST typically produce observable signals when segments reach the local host. However, if packets are dropped or the path goes silent, the local host may not immediately know the peer is gone.

**No single TCP check reliably proves the peer is alive at the application level at every moment.** Detection is typically an inference based on I/O, timers, keepalives, or heartbeats.

## 14. Detection via Read/Write Errors

Applications can detect connection status through:

- EOF when the peer orderly closes its send direction.
- Connection reset upon receiving RST.
- Broken pipe or connection aborted when writing on an invalid connection.
- Network unreachable/host unreachable when the stack receives corresponding errors.
- Timeout when an operation fails to complete within the deadline.

### A Successful Write Does Not Prove the Peer Received Data

A successful send/write call usually only proves data was accepted into the local buffer or stack per API contract. It does not by itself prove:

- Data reached the peer.
- Peer read the data.
- Peer processed the message.
- Business side effects were committed.

If the application needs processing confirmation, there must be a protocol/application-layer acknowledgment, usually paired with a message ID or transaction ID.

## 15. TCP Keepalive

**TCP keepalive** is a TCP-layer mechanism that sends probes after a connection has been idle for a period of time, aiming to detect certain cases where the peer or path is no longer responding.

Keepalive can help detect:

- A peer host powered off or disconnected.
- Certain silently broken network paths.
- Lost connection state at the network layer.

However, keepalive has limitations:

- May be disabled by default or configured with very long intervals.
- May be handled differently by firewalls/NATs.
- Does not prove the peer application is healthy; the peer's kernel can still reply even if the process is hung.
- Does not replace business timeouts or application heartbeats.

Parameters such as idle time, probe interval, and probe count depend on the OS/runtime and socket configuration.

## 16. Application Heartbeats and Health Checks

A protocol can periodically exchange **heartbeats** or ping/pong messages at the application layer:

1. Client sends a heartbeat or ping.
2. Server responds with pong/ack within the deadline.
3. Client records the timestamp of the last response.
4. If no response arrives after a deadline or a given number of attempts, the client marks the peer unresponsive and runs recovery.

Heartbeats can detect when an application is slow or no longer processing messages even while the TCP connection remains alive. However, heartbeats can also fail temporarily under high load or network delay.

### Heartbeat Design

- Choose intervals and timeouts based on normal latency and SLA.
- Use sequences/nonces to match pings with pongs.
- Limit the number of outstanding probes.
- Avoid overly frequent heartbeats that add load.
- Use hysteresis or multiple consecutive failures before marking unhealthy if business rules allow.
- Separate liveness (still responding) from readiness (able to accept new work).

## 17. Timeouts and Lost Connection Detection

A timeout is a time limit for waiting on an operation or response. When a timeout occurs, the application knows **no result was received within the deadline**, though it does not always know the cause:

- Peer died.
- Network partitioned or packets were dropped.
- Peer is overloaded.
- Request was processed, yet the response was lost.
- Local thread/scheduler was not scheduled in time.
- Configured deadline was too short.

Therefore, a timeout is a signal to handle, not absolute proof that the peer is dead.

### Distinguishing Timeouts by Layer

| Timeout Type | What Is Bounded |
| --- | --- |
| Connect timeout | Time to establish a connection |
| Read timeout | Time waiting for next data or a read operation |
| Write timeout | Time waiting to send/push data per API semantics |
| Request deadline | Total time to process a request at the application layer |
| Idle timeout | Time with no activity before closing a session |
| Heartbeat timeout | Time waiting for a heartbeat response |

A socket-level timeout does not necessarily limit the total duration of a multi-step request. Propagate deadlines across dependencies.

## 18. Silent Networks (Blackholes) and Half-Open Connections

One difficult scenario occurs when a path drops packets in both directions without sending RST or ICMP errors. Both endpoints can retain local TCP state and remain unaware that the peer is no longer receiving data.

This is commonly called a **half-open connection** or stale connection in operations: one side believes the connection still exists, while the other side or network path has lost state.

Signals may only appear when:

- Data is sent and retransmissions fail.
- TCP keepalive runs and probes receive no reply.
- Application heartbeats go unanswered.
- Request deadlines expire.

If a connection stays idle for a long time without probes, the application may remain unaware of the lost connection for an extended period.

## 19. FIN, RST, and Network Timeouts in Practice

| Scenario | Observable Signal | How Application Should Handle |
| --- | --- | --- |
| Peer orderly closes write side | FIN, then read may report EOF | Finish reading remaining data; decide whether a response is needed |
| Peer orderly closes entire session | FIN in each direction, ACK, and close state | Clean up after protocol completes |
| Peer resets | RST and I/O errors | Mark session failed; do not assume trailing data was processed |
| Peer crashes or powers off | May see RST, FIN, or silence depending on context | Rely on errors/timeouts/keepalive; reconnect per policy |
| Network partition/blackhole | May have no immediate signal | Deadlines, retransmissions, keepalive, or heartbeats |
| Peer app hung while kernel runs | TCP may still ACK | Application heartbeat/request timeout |
| Local process delayed by scheduler | May fail to send/read in time | Check local saturation before concluding peer died |

A single observation cannot always pinpoint the root cause. Combine socket errors, packet/connection metrics, heartbeats, and application state.

## 20. Graceful Shutdown at the Application Layer

An orderly TCP close does not necessarily mean the application protocol finished cleanly. A server may need to finish processing requests, send responses, flush data, and confirm transactions before ending the session.

A graceful shutdown procedure can:

1. Stop accepting new requests or stop accepting new connections.
2. Mark the endpoint as draining.
3. Let in-flight requests finish within the deadline.
4. Flush final messages/responses.
5. Close the send direction or send a protocol-level close message.
6. Continue reading required acknowledgments/responses.
7. Close the socket and release resources.

If the deadline expires, the application may cancel remaining work and close under an abortive or forceful policy. Record which work did not complete.

## 21. TLS Has Its Own Close Signal: `close_notify`

TLS runs over a transport like TCP yet maintains its own state and close messages at the TLS layer. In TLS, **`close_notify`** is an alert indicating the endpoint will send no further TLS application data in that direction.

Distinctions to keep in mind:

- TCP FIN ends the TCP byte stream in one direction.
- TLS `close_notify` signals orderly termination at the TLS layer.
- A TCP FIN without a corresponding `close_notify` may be treated as an unclean/truncated TLS close depending on version, library, and verification mode.
- TLS `close_notify` from one side does not necessarily close the opposite send direction; TLS also supports one-way close per protocol semantics.

Applications using TLS should call the TLS library's shutdown/close API properly, handle alerts, and then handle the TCP socket. Do not simply send a TCP FIN and assume the TLS session ended cleanly.

## 22. Closing a Connection with Unread Data

If an application closes a socket while incoming data remains unread, the behavior observed by the peer can differ from the desired graceful close. Depending on the OS, socket options, and TCP state, closing with unread data can trigger a reset or lose unprocessed data.

Before closing:

- Read all protocol-required data.
- Or intentionally reject/abandon the session via a designed procedure.
- Use shutdown/close according to platform semantics.
- If a fast abort is required, understand the impact of RST and pending data.

Do not use «quick close» as a default substitute for completing the protocol.

## 23. `SO_LINGER` and Graceful/Abortive Closing

Some socket APIs provide the **`SO_LINGER`** option controlling how close handles pending outbound data:

- With certain configurations, close can wait for a period for outbound data to be processed.
- With an abortive configuration (typically linger enabled with timeout 0 on some systems), the stack may send RST instead of completing a normal close.
- When linger is disabled, close typically returns quickly and the TCP stack finishes closing in the background per system semantics.

Exact details vary across OSes and socket APIs. `SO_LINGER` is not a mechanism confirming the peer read or processed the data; nor does it replace application-layer acknowledgments.

## 24. Closing a Socket Does Not Confirm Side Effects Were Processed

Suppose a client sends an order creation command and then receives FIN from the server or the connection resets before the response returns. The client cannot be sure whether:

- The server never received the request.
- The server received it but did not process it.
- The server processed it and committed the order.
- The server committed, yet the response was lost.

If the client retries blindly, it can create a duplicate order. For operations with side effects, use:

- Request IDs or idempotency keys.
- Server-side deduplication mechanisms.
- Transaction status lookup APIs.
- Retry policies with deadlines and backoff.
- Separating connection errors from business outcomes.

TCP guarantees byte order within an active connection; it does not provide exactly-once processing for application operations.

## 25. Socket Lifecycle and Resource Reclamation

A socket can hold:

- File descriptor/OS handle.
- Send/receive buffers.
- TCP control block and retransmission state.
- Timers and keepalive state.
- TLS session state and encryption buffers if applicable.
- Entries in the application's connection pool or registry.

When ending a session:

- Stop creating new requests on the connection.
- Handle or cancel in-flight operations.
- Remove callbacks/heartbeats/timers.
- Free buffers once no operations are using them.
- Close the handle via the proper owner.
- Remove the connection from pools/registries.
- Record termination reason and metrics.

Do not free buffers immediately after submitting an asynchronous send if the API requires buffers to remain valid until completion.

## 26. Connection Pools and Half-Closed/Stale Connections

Connection pools reuse established sockets to reduce connect/TLS handshake overhead. However, a connection may become half-closed, reset, or stale while sitting in the pool.

Before handing a connection to a new request, the pool may need to:

- Track observed EOFs, resets, and I/O errors.
- Evict connections marked closed/invalid.
- Use appropriate idle timeouts and health checks.
- Validate the connection per protocol when needed, not solely by whether the socket handle still exists.
- Ensure one connection is not borrowed concurrently by two requests unless the protocol supports multiplexing.

A test write to «check the connection» does not guarantee the peer will receive the subsequent request; the connection can drop immediately after the check. Handle errors on the real operation and apply appropriate retries/idempotency.

## 27. Application-Level State Machine for a Connection Session

Applications should model connection lifecycles explicitly rather than using a single boolean `connected` for all states.

Example states:

```mermaid
stateDiagram-v2
    [*] --> Connecting
    Connecting --> Open: connect success
    Connecting --> Failed: connect error/timeout
    Open --> LocalWriteClosed: local half-close
    Open --> PeerWriteClosed: peer FIN / EOF
    Open --> Failed: reset/timeout
    LocalWriteClosed --> Closing: peer closes or protocol completes
    PeerWriteClosed --> Closing: local finishes sending
    LocalWriteClosed --> Failed: reset/timeout
    PeerWriteClosed --> Failed: reset/timeout
    Closing --> Closed: cleanup complete
    Failed --> Closed: cleanup complete
    Closed --> [*]
```

Real state machines may need dedicated states for TLS, authentication, draining, reconnecting, or in-flight transactions. The goal is to distinguish:

- Connection established.
- Local send direction closed.
- Peer send direction closed.
- Connection reset/errored.
- Application draining.
- Resources completely cleaned up.

## 28. Diagnostic Procedure for Lost Connections

1. **Identify the layer:** TCP socket, TLS session, application protocol, or connection pool?
2. **Check the I/O outcome:** EOF, reset, broken pipe, timeout, cancellation, or network unreachable?
3. **Determine the direction:** local write side, peer write side, or both?
4. **Check timing:** when did the peer send FIN/RST, the last heartbeat, the last request, and when did the timeout occur?
5. **Inspect TCP state:** FIN-WAIT, CLOSE-WAIT, TIME-WAIT, or other socket states if tools support them.
6. **Check resources:** were sockets/handles, in-flight operations, callbacks, timers, and pool entries freed?
7. **Cross-check network:** packet loss, routes, firewalls, NAT, proxies, load balancers, and idle timeouts.
8. **Cross-check application:** is the peer process healthy, and are event loops/workers blocked?
9. **Check protocol semantics:** is EOF a valid message terminator? Was TLS `close_notify` received?
10. **Recover appropriately:** close, reconnect, bounded retries, idempotency, or failover based on business state.

### Useful Metrics

| Metric | Used to Observe |
| --- | --- |
| Active/open connection count | Number of connections currently held by the application |
| Half-closed connection count | Number of connections with one direction closed |
| CLOSE-WAIT/TIME-WAIT count | Notable TCP states during diagnosis |
| EOF/reset/error count | How connections terminate |
| Last successful I/O time | Timestamp of most recent successful activity |
| Last heartbeat/ack time | Timestamp when peer last responded |
| Read/write timeout rate | Rate of operations exceeding deadlines |
| Reconnect/retry rate | Frequency of re-establishing connections and retrying |
| In-flight request count | Requests still awaiting results |
| Connection pool waiters | Number of requests waiting for a connection |

Do not use TIME-WAIT or any single TCP state alone to conclude an error. Consider load, endpoint role, OS, and expected closing behavior.

## 29. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| «Half-close means the connection is half broken and unusable.» | One send direction has ended; the opposite direction can still function. |
| «Receiving FIN means the peer cannot receive any more data.» | FIN ends the peer's send direction; the peer can still receive data from local. |
| «FIN and RST both just mean closing a socket.» | FIN is an orderly one-way close; RST resets/aborts the connection. |
| «EOF means the peer process died.» | EOF usually just means the peer ended its TCP send direction. |
| «Calling close means the TCP handshake finished.» | Close frees the local handle; TCP may keep closing in the background or other descriptors may hold the socket. |
| «Write succeeding means the peer processed the data.» | Write success is not a business-level acknowledgment. |
| «Timeout proves the peer is dead.» | Timeout only says no result was received within the deadline. |
| «TCP keepalive proves the peer application is healthy.» | The kernel can reply to keepalive even if the application is hung. |
| «An open socket in a pool is guaranteed to still work.» | Connections can be stale, half-closed, or dropped by the peer/network. |
| «After sending a request, you must close the entire socket.» | You can half-close the write side and continue reading the response. |
| «TCP FIN replaces TLS `close_notify`.» | The two signals belong to two different layers with different semantics. |
| «TCP guarantees exactly-once for requests.» | TCP transmits a byte stream; business processing requires IDs, acknowledgments, and idempotency. |

## 30. Self-Check

**Question 1.** A client finishes sending a request and shuts down its send direction. Why can the client still read the response?

**Question 2.** What does a FIN from the peer mean for the peer's send direction and for the local send direction?

**Question 3.** How does EOF differ from connection reset?

**Question 4.** How does `shutdown(SHUT_WR)` differ from `close()` in primary purpose?

**Question 5.** Why can a socket staying in CLOSE-WAIT for a long time suggest an application cleanup bug?

**Question 6.** Why is TCP keepalive insufficient to prove the peer application is processing requests?

**Question 7.** A request was sent, yet the client timed out before receiving a response. Why can retrying create duplicate side effects?

**Question 8.** At which layers do TLS `close_notify` and TCP FIN differ?

**Question 9.** Why can a network blackhole allow stale connections to linger for a long time without immediate errors?

**Question 10.** Which states should a connection pool check and evict before reusing a socket?

### Answer Hints

1. Because shutting down the send direction only ends A → B; the receive direction B → A remains active so the client can read the response.
2. FIN states the peer will send no further bytes in the peer → local direction; local can still send in the opposite direction if not yet closed.
3. EOF is the orderly end of a send stream after all data before FIN has been read; reset is an error/abort of the connection, not a graceful EOF.
4. Shutdown alters send/receive capability per direction; close releases the local handle/descriptor, and actual TCP closing still depends on references, state, and socket options.
5. The peer sent FIN, yet the local side has not finished closing its send direction/releasing the socket; the application may have missed EOF or forgotten cleanup.
6. The peer's kernel can still respond to TCP keepalive probes even if the application process is hung or not processing messages.
7. The server may have already committed the side effect while the response was lost; retrying without idempotency/deduplication can execute it a second time.
8. `close_notify` belongs to TLS and signals the end of TLS data in that direction; FIN belongs to TCP and ends the transport byte stream.
9. Packets are dropped silently with no FIN/RST/ICMP reaching local; detection only occurs when retransmissions, keepalives, heartbeats, or deadlines fail.
10. EOF/half-close incompatible with the protocol, resets/errors, idle timeouts, health states, in-flight operations, and TLS/protocol states; reuse only if the contract allows.

## 31. Key Takeaways

When ending a network session or detecting a lost peer connection, ask:

1. **Which direction closed?** Local write, local read, or both?
2. **Which signal appeared?** FIN, RST, EOF, I/O error, or timeout?
3. **Which layer is terminating?** TCP, TLS, or application protocol?
4. **Has trailing data been processed?** Do write completion, peer acknowledgment, and business commit differ?
5. **How can silent peer loss be detected?** Are keepalives, heartbeats, deadlines, and health checks appropriate?
6. **Have resources been cleaned up?** Are sockets, buffers, timers, callbacks, or pool entries still held?

Half-close ends one send direction while keeping the receive direction active; full shutdown ends both directions locally; FIN is an orderly one-way close signal, whereas RST is a reset/abort. `shutdown` controls communication directions, while `close` releases the local handle. EOF, resets, and timeouts carry different meanings; keepalive checks TCP peer responsiveness, whereas heartbeats check application-layer responsiveness. A successful write does not prove the peer processed the data, and a timeout does not prove side effects did not occur.

For **program and software runtimes in general**, properly understanding the connection closing lifecycle helps build graceful shutdown, handle requests/responses after half-close, avoid socket leaks, detect stale connections, and recover safely when the network or peer encounters failures.
