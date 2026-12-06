# Connection Setup and Management Frames

RSocket uses a group of connection-level frames to initialize a communication session, maintain dead-peer detection, limit permission to send requests, and resume a session after transport interruption. These frames form the foundation for request-response, fire-and-forget, request-stream, and request-channel streams running on top.

The key frames to recognize are **SETUP**, **KEEPALIVE**, **LEASE**, **RESUME**, and **RESUME_OK**. Additionally, **ERROR** with stream ID 0 can report an error that prevents the entire RSocket connection from continuing. Understanding each frame's role helps distinguish transport errors, RSocket session errors, and individual application stream errors.

## Learning Objectives

After this lesson, you will be able to:

- Describe the sequence for establishing an RSocket session after TCP or WebSocket has connected.
- Recognize the information exchanged in a SETUP frame and the meaning of connection parameters.
- Explain how KEEPALIVE detects an unresponsive peer.
- Distinguish LEASE from backpressure on a request-stream.
- Describe the conditions and procedure for resuming a session using RESUME and RESUME_OK.
- Read stream IDs to distinguish connection-control frames from frames belonging to an application stream.

## 1. Where Do Connection-Control Frames Live?

RSocket can run over TCP or WebSocket. The transport establishes the channel between two processes; once the channel is ready, RSocket exchanges frames to establish and manage the session. Therefore, a successful TCP connection does not mean the RSocket session has been established successfully.

An RSocket frame has a header containing stream ID, frame type, and flags. Stream ID **0** is dedicated to connection-level control frames. Application frames such as REQUEST_RESPONSE, REQUEST_STREAM, REQUEST_CHANNEL, REQUEST_FNF, and PAYLOAD are typically associated with a non-zero stream ID.

On a TCP transport, frames are also delimited by the transport's length prefix. This framing delimiter is neither the stream ID nor the frame type. When reading logs or packet captures, separate three concepts: frame boundary, RSocket header, and frame payload.

| Component | Role |
|---|---|
| Transport connection | The TCP or WebSocket channel between two peers |
| RSocket session | Protocol state established by SETUP and managed throughout the connection lifecycle |
| Connection-level frame | Controls the session; uses stream ID 0 |
| Application stream | A specific RSocket interaction, identified by a non-zero stream ID |

Control frames are not business requests. For example, KEEPALIVE does not ask the server to return price data; it checks peer reachability. LEASE does not throttle items inside a Flux; it limits the ability to initiate requests over a time window.

## 2. SETUP: Establishing an RSocket Session

### 2.1. When Is SETUP Sent?

After the client and server have an active transport connection, the RSocket initiator sends a **SETUP** frame to begin a protocol session. SETUP is the first frame required to initialize a new RSocket session. This frame uses stream ID 0.

SETUP informs both sides how to interpret data and basic timing limits. Key fields include:

- **Protocol version**: major and minor version of the RSocket protocol used by the initiator.
- **Keepalive interval**: expected interval between keepalive transmissions.
- **Maximum lifetime**: maximum time a peer can go without demonstrating valid activity before the connection is considered dead.
- **Data MIME type**: content type of the data portion in payloads.
- **Metadata MIME type**: content type of metadata if used.
- **Flags**: requested capabilities or modes, such as resume and lease.
- **Setup payload**: optional initial metadata and data depending on application needs.
- **Resume token**: session identifier used for resumption if enabled.

Field names and their encoding are specified by the protocol. Timing values in SETUP are transmitted in protocol-defined units; at the application layer, configure them using `Duration` types to avoid unit confusion.

### 2.2. MIME Types and Setup Payload

Data MIME type specifies how to decode the data section, such as JSON or a binary format. Metadata MIME type specifies how to decode metadata, such as composite metadata or a specific text format. Both sides must agree on MIME types to prevent one side from sending data that the other decodes incorrectly.

The setup payload is data accompanying session opening. Applications can use initial metadata to send information needed for initialization, such as authentication credentials or client context. The setup payload is not a separate request-response and does not create an application stream.

Authentication info in setup metadata must still be verified on the server side. Sending a token in SETUP does not automatically authorize all routes; the server must validate the token, check access scopes, and continue enforcing authorization on appropriate requests.

### 2.3. Key Flags

Certain flags in SETUP change how both sides manage the session:

| Flag | Meaning |
|---|---|
| RESUME | Initiator requests session resumption capability; SETUP carries the corresponding resume token |
| LEASE | Enables the lease-based request-granting mechanism |
| METADATA | Indicates the setup payload contains metadata |

The presence of a flag does not mean the feature is fully implemented on both sides. Resume also requires session state and replay data to be retained; lease requires the grantor to issue valid grants and the requester to obey the limits.

### 2.4. Server Handling of SETUP

The server validates the protocol version, MIME types, flags, and initialization data. If accepted, the server proceeds to handle session frames. The protocol does not use a separate SETUP_OK frame to confirm success. If setup is rejected, the server can send a connection-level ERROR frame (stream ID 0) and close or terminate the session.

Common reasons setup fails:

- Unsupported protocol version.
- Unsupported MIME types or flag combinations.
- Invalid setup payload.
- Authentication failure or server policy rejecting the connection.
- Keepalive parameters unacceptable under implementation policy.

Do not confuse SETUP with a TLS handshake. TLS authenticates the server, encrypts, and secures the channel before RSocket SETUP is sent. SETUP negotiates RSocket session details at the application layer.

## 3. KEEPALIVE: Monitoring Peer Liveness

### 3.1. Purpose

A transport connection may remain open while the peer has stopped processing, the process is hung, or the link has broken without the OS detecting it yet. **KEEPALIVE** helps both sides know whether the peer can still communicate.

Keepalive parameters are exchanged in SETUP:

- Keepalive interval determines the expected keepalive sending cadence.
- Maximum lifetime sets the timeout waiting for peer activity.

Both sides rely on these parameters to detect an unresponsive connection. When the allowed duration elapses without receiving appropriate activity, the implementation can terminate the session and signal errors to running streams.

### 3.2. Respond Flag

KEEPALIVE has a **Respond** flag. When a peer sends KEEPALIVE with Respond enabled, the other peer must reply with a KEEPALIVE that does not request a further response. This lets the sender confirm that the peer is still receiving and processing frames.

KEEPALIVE also carries last-received position information in the session's frame stream. This position information is especially useful when resume is enabled, because both sides need to know what data the peer has received to determine what must be replayed.

### 3.3. KEEPALIVE Does Not Replace Business Timeouts

KEEPALIVE answers the question: can the peer still communicate at the connection level? It does not prove that a specific query will complete on time or that business data is fresh.

For example, the client may still receive KEEPALIVE frames regularly while a search request hangs due to a slow database. Applications still need per-request timeouts, processing time limits, and per-route latency monitoring.

Do not set the keepalive interval too short. Excessive frequency increases control traffic and can cause false disconnect alerts during network jitter. Choose interval and maximum lifetime based on network latency, infrastructure idle timeout policies, and failure-detection targets.

## 4. LEASE: Limiting Request Initiation Rights

### 4.1. What Problem Does LEASE Solve?

In a multi-client system, a server may need to limit how many new requests a client can send within a time window. **LEASE** provides a mechanism to grant request-sending rights with time and count limits.

In the common model, the server sends LEASE to the client. The frame contains:

- **Time-to-live (TTL)**: how long the lease remains valid.
- **Number of requests**: maximum number of new requests allowed to be initiated during the lease window.
- Optional metadata if the application needs to pass extra lease context.

The client should only initiate requests within the granted count and time limits. When TTL expires or the request count is exhausted, the client must wait for the next lease before sending new requests.

LEASE is only used when lease mode was enabled during setup. If lease was not negotiated, do not assume the server is enforcing request limits via this frame.

### 4.2. How Does LEASE Differ from Backpressure?

The two mechanisms control two different types of resources:

| Mechanism | Controls | Example |
|---|---|---|
| LEASE | Number of new requests initiated within a time window | Client is allowed to start at most 50 requests in 10 seconds |
| Reactive Streams demand / REQUEST_N | Number of items a subscriber is ready to receive in a stream | Subscriber requests 20 more items |
| Timeout | Time allowed for an operation to complete | Request must complete within 2 seconds |

LEASE does not directly limit how many items a request-stream emits. Conversely, REQUEST_N is not a quota mechanism for the number of new requests. A system may need lease, backpressure, and timeouts together to protect different resource layers.

### 4.3. Example Lease Usage Flow

Suppose the server grants a lease with a 10-second TTL and a maximum of 50 requests. The client can start up to 50 requests in that validity window. After the 50th request, the client must wait for the next lease or apply an appropriate wait policy. If the lease expires before the client uses all quota, unused quota does not carry over to the next lease.

Applications should handle lease exhaustion explicitly: bounded queuing, early rejection at the business layer, or retrying after a new lease arrives. Do not retry continuously without permission to send requests, as that adds load and defeats the purpose of leasing.

## 5. RESUME and RESUME_OK: Resuming a Session After Interruption

### 5.1. Why Is Resume Needed?

A TCP or WebSocket connection can be interrupted by network switches, Wi-Fi drops, proxy connection closures, or temporary process unreachability. If a new RSocket session is created, active streams from the old session do not continue automatically.

Resume allows two peers to attempt continuing an existing RSocket session over a new transport connection. This is useful for long-lived streams, but only works when both sides support resume and still retain the required state.

### 5.2. Conditions for Successful Resume

A session can be resumed when the following key conditions are met:

1. Resume capability was enabled in SETUP and both sides implement the mechanism.
2. The client has the resume token from the previous session.
3. The server still retains session state and the data needed for replay.
4. Frame positions reported by both sides fall within the recoverable data window.
5. The token and session information pass server validation.

The resume token is an opaque identifier to the application. Do not parse the token or use it as a business identifier. Protect the token like session credentials, because anyone holding the token can attempt to resume that session.

### 5.3. RESUME Sequence

When an old transport drop is detected, the client opens a new transport connection to the server and sends **RESUME** instead of SETUP to request continuing the old session. RESUME carries the protocol version, resume token, and received-position info for both transmission directions.

The server looks up the session by token, checks replay availability, and compares positions. If accepted, the server sends **RESUME_OK** to confirm the session can continue. Both sides use the position information to determine which frames were received and which frames need to be replayed. Active streams can then continue from the recovered state.

If the token is invalid, session state has expired, or required replay data is gone, the server rejects resume with a connection-level ERROR. The client must then treat it as a new session: re-establish with SETUP and let the application decide whether to re-issue requests.

### 5.4. Resume Is Not Durable Storage

Resume relies on surviving session state and replay buffers. If the server restarts and loses that state, or the outage exceeds the retention window, resume can fail.

Resume also does not replace idempotency at the business layer. When an application performs an operation with side effects, such as creating an order or debiting funds, it needs a business identifier and deduplication mechanism. Recovering a frame stream does not itself prove that a side effect was committed exactly once in a downstream system.

Therefore, treat resume as session recovery within configured limits, not an indefinite data durability guarantee or business exactly-once guarantee.

## 6. Connection-Level ERROR

An ERROR frame can report an error for a single stream or for the entire connection. The stream ID indicates the scope:

- Stream ID 0: RSocket connection-level error. The session cannot continue normally; for example, setup was rejected or resume failed.
- Non-zero stream ID: error belonging to a specific application stream. Other streams may keep running depending on the error type and connection state.

When receiving a connection-level ERROR, the application should stop issuing requests on that session, release related resources, and apply an appropriate reconnect policy. If an error belongs to a single stream, do not close the entire connection by default.

Logs should record the error scope, frame type, stream ID, error code, and identifiable cause. Avoid logging resume tokens, access tokens, or sensitive metadata.

## 7. Connection Lifecycle Diagram

The diagram below illustrates a session with lease and resume enabled. Lease is optional; KEEPALIVE frames continue appearing while the session is active.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: Transport connect (TCP or WebSocket)
    C->>S: SETUP (version, MIME types, keepalive, flags)
    alt Server accepts
        Note over C,S: RSocket session established
        loop While session is active
            C->>S: KEEPALIVE
            S-->>C: KEEPALIVE response if requested
            S-->>C: LEASE (if lease enabled)
        end
        Note over C,S: Transport interrupted
        C->>S: New transport connect
        C->>S: RESUME (token and positions)
        alt Session still recoverable
            S-->>C: RESUME_OK
            Note over C,S: Replay missing frames and continue streams
        else Cannot recover
            S-->>C: ERROR (stream ID = 0)
            Note over C,S: Client considers creating new session via SETUP
        end
    else Server rejects
        S-->>C: ERROR (stream ID = 0)
        Note over C,S: No active RSocket session
    end
~~~

## 8. Configuration and Observability in Java Applications

### 8.1. Configuring Keepalive with Spring RSocketRequester

Spring lets you configure `RSocketConnector` through the `RSocketRequester` builder. The example below sets a 20-second keepalive interval and a 90-second maximum lifetime:

~~~java
import java.time.Duration;

import org.springframework.messaging.rsocket.RSocketRequester;

RSocketRequester requester = RSocketRequester.builder()
        .rsocketConnector(connector -> connector.keepAlive(
                Duration.ofSeconds(20),
                Duration.ofSeconds(90)))
        .tcp("localhost", 7000);
~~~

This example configures a TCP client. If using WebSocket, transport creation changes per endpoint and app configuration; the meaning of RSocket-level keepalive parameters still needs to be understood separately from WebSocket, proxy, or load balancer timeouts.

Specific APIs for lease and resume depend on the RSocket library version and how the application manages sessions. Check the documentation for your version before enabling these features. Configuring a resume flag without state storage and replay buffers does not provide reliable recovery.

### 8.2. Signals to Monitor

In production, monitor at least:

- Successful and failed connection establishment counts.
- Keepalive timeout counts and time to detect lost connections.
- Successful resumes, rejected resumes, and rejection reasons.
- Replay buffer capacity, data age, and overflow counts.
- Leases granted, requests permitted, and requests delayed or rejected due to lease exhaustion.
- Connection-level and stream-level ERROR counts.
- Active stream count, stream lifetime, and reconnect counts.

Do not rely solely on TCP connected state to conclude an RSocket session is healthy. A session can fail at the protocol layer or a stream can get stuck while the transport remains open.

## 9. Common Design Mistakes

### Treating TCP Connect as Successful RSocket Setup

The transport only creates the channel. The client must still send SETUP and the server must accept the session. Separate transport connection logs from RSocket session initialization logs.

### Configuring Keepalive Too Short

An overly low interval increases control traffic and causes false timeouts during network jitter. Choose interval and maximum lifetime based on real network conditions.

### Using LEASE as Backpressure

LEASE limits new requests within a time window. Backpressure throttles items within a stream. Apply each mechanism to the right kind of load.

### Enabling Resume Without Retaining State

Resume requires tokens, session state, and replay data. If this data is evicted too soon, the client cannot recover the session.

### Assuming Resume Always Succeeds

Resume can be rejected when the token expires, the server no longer holds state, or positions exceed the buffer. Applications need a fallback path to create a new session and re-issue necessary requests.

### Treating Resume as an Exactly-Once Guarantee

Resume supports continuing frame exchange within retained state limits. It does not replace idempotency, transactions, or deduplication at the business layer.

### Closing the Entire Connection When One Stream Errors

ERROR can be scoped to a single stream. Read the stream ID and error scope before deciding to close the session.

## 10. Testing Checklist

When testing connection setup and management frames, test these scenarios:

1. Client sends SETUP with supported version and MIME types; verify business requests can start after the session is accepted.
2. Send SETUP with invalid parameters; verify the server rejects with a connection-level error and the client stops sending requests on that session.
3. Keep a connection open long enough; verify KEEPALIVE frames are exchanged and timeouts are detected when the peer stops responding.
4. Enable lease; verify the client respects the request count and TTL, then resumes when a new lease is granted.
5. Enable resume and briefly drop the transport within buffer limits; verify the client sends RESUME and receives RESUME_OK.
6. Invalidate the resume token or let session state expire; verify the server rejects resume and the client can create a new session.
7. Trigger an error on one stream; verify other independent streams are not closed unexpectedly.
8. Verify logs and metrics do not leak tokens or authentication metadata.

Tests should inspect both client outcomes and server resource state: session counts, stream counts, replay buffers, and remaining subscriptions after reconnect.

## 11. Summary

SETUP initializes an RSocket session after transport connection and negotiates version, MIME types, keepalive, and optional capabilities. KEEPALIVE monitors peer reachability. LEASE limits new requests initiated within a time window. RESUME and RESUME_OK support continuing a previous session over a new transport if the token, state, and replay data are still valid. ERROR with stream ID 0 reports a connection-level error. When designing Java and Spring Boot applications, combine these frames with business timeouts, backpressure, idempotency, security, and operational observability.
