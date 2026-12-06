# Registering Leasing and Resumption During Setup

## Lesson Objectives

After this lesson, you can:

- Explain the role of the `LEASE` and `RESUME` flags in the RSocket `SETUP` frame.
- Describe how a peer grants a lease with a duration and permitted request count.
- Explain how a resume token and frame position info help restore a session after transport interruption.
- Distinguish leasing, backpressure, and resumption to choose the right mechanism.
- Identify configuration requirements, operational limits, and test cases when using these two features in Java/Spring Boot.

## Why Register Features in the SETUP Step?

When a new RSocket connection is created, the initiating peer sends a `SETUP` frame to start a communication session. This frame carries the protocol version, keepalive parameters, metadata and data MIME types, plus an initialization payload if the application needs to pass initial data.

`SETUP` also has optional flags to announce the capability or desire to use certain protocol extensions. In this lesson, the two key flags are:

- **LEASE:** the peer sending `SETUP` wants to receive request-sending permission granted by the other peer. The granting peer will send `LEASE` frames specifying duration and allowed request count.
- **RESUME:** the peer sending `SETUP` wants to support continuing the session if the transport connection is lost. The `SETUP` frame then includes a resume token to identify the recoverable session.

These two features are independent. An application can use leasing without resumption, resumption without leasing, or enable both if the library and deployment architecture support them.

Overview diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SETUP (LEASE, RESUME, resume token)
    S-->>C: LEASE (TTL, request count)
    C->>S: REQUEST_* within lease limit
    Note over C,S: Session continues exchanging streams
    Note over C,S: If transport drops, client tries RESUME
    C->>S: RESUME (token, frame position)
    S-->>C: RESUME_OK or RESUME_REJECTED
```

The flags in `SETUP` only express registration to use the extensions. The application still must configure the lease-granting policy, session retention period, buffers, and corresponding reconnect behavior.

## Leasing: Granting Request Initiation Quotas

### How Does Lease Work?

Leasing is a connection-level admission control mechanism. A peer receiving a lease may initiate at most a specified number of requests within a time window defined by the lease-granting peer.

A `LEASE` frame carries two primary pieces of information:

- **TTL (time to live):** how long the lease remains valid.
- **Request count:** maximum number of requests the lease-receiving peer is permitted to initiate within that duration.

For example, the server grants the client a lease with a TTL of 10 seconds and a request count of 20. Within this window, the client can initiate up to 20 requests across interaction types counted as requests. Once the count is exhausted or the lease expires, the client must wait for the next lease before sending more requests if the session uses leasing.

Request count counts interaction initiations, not the number of payloads returned in a stream. For instance, a request-stream may produce hundreds of response items yet still counts as one initiated request.

Basic flow:

1. The client sends `SETUP` with the `LEASE` flag to indicate it wants to receive leases.
2. The server decides whether to grant a lease and sends a `LEASE` frame containing TTL and request count.
3. The client tracks the remaining request count and expiration timestamp.
4. When no request allowance remains, the client waits for a new lease or applies an application-level wait/reject policy.

If the client has registered for leasing, it must not unilaterally send requests beyond the quota or when the lease is no longer valid. Queuing requests, bounding wait times, or returning an error to the user is an application decision.

### Example of a Lease-Granting Policy

Suppose an order-processing service has capacity that varies with load. The server can grant small leases when the system is near overload and larger leases when plenty of resources are available.

| Server State | TTL | Request Count | Meaning |
|---|---:|---:|---|
| High load | 5 seconds | 5 | Throttle request initiation rate |
| Steady load | 10 seconds | 20 | Allow moderate request volume |
| Plenty of capacity | 10 seconds | 50 | Temporarily raise quota |

The numbers only illustrate policy. In a real system, determine quotas based on processing capacity, target latency, concurrent client count, and resource consumption.

### What Does Leasing Control?

Leasing limits the number of new request initiations within a time window. It is useful for controlling the rate of incoming new interactions to a peer, especially when many clients connect to a single service.

Leasing does not directly limit payload byte size, the emission rate of individual items in a stream, or the volume of data a subscriber demands. Therefore, an allowed request-stream can still emit large amounts of data. Applications need to combine payload size limits, timeouts, resource limits, and backpressure mechanisms.

## Resumption: Continuing a Session After Disconnect

### The Problem When Transport Is Interrupted

A TCP or WebSocket connection can drop due to flaky networks, device network handoffs, proxy disconnects, or an instance redeployment. If you simply establish a new session, the state of running streams and unacknowledged frames may be lost.

Resumption allows two peers to continue a previously registered RSocket session, provided session state is still retained and both sides accept recovery.

### Resume Token and Recovery Process

During initial setup, the client sets the `RESUME` flag and supplies a resume token. The token is an opaque identifier enabling both sides to look up session state. When transport is lost, the client establishes a new transport connection and sends a `RESUME` frame with the token and frame position info exchanged by both sides.

The server checks the token, session state, and retained frame data. If continuation is possible, the server returns `RESUME_OK`; both sides synchronize positions and retransmit needed frames. If recovery is not possible, the server returns `RESUME_REJECTED`.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SETUP (RESUME, token T)
    S-->>C: SETUP accepted
    C->>S: REQUEST / PAYLOAD
    S-->>C: PAYLOAD
    Note over C,S: Transport interrupted
    C->>S: New transport connection
    C->>S: RESUME (token T, received position)
    alt Session state still valid
        S-->>C: RESUME_OK
        Note over C,S: Continue streams and retransmit needed frames
    else Cannot recover
        S-->>C: RESUME_REJECTED
        Note over C,S: Application must open new session or perform business recovery
    end
```

The resume token must remain stable across resume attempts for the same session. Do not generate a new token on every reconnect if the goal is to recover the old session. When starting an entirely new session, the application uses a new token according to the implementation's mechanism.

### What Must Resumption Store?

To recover, both peers must retain protocol state and necessary frame data for a period of time. Components that typically must be accounted for include:

- Resume token and corresponding session state.
- Positions of frames sent, received, or acknowledged in each direction.
- Frames sent but not yet acknowledged by the peer so they can be retransmitted.
- Session retention duration and buffer capacity limits.
- Reconnect policy and when to stop attempting resume.

Retaining frames and session state consumes memory. If the client stays disconnected too long, the session expires, the token becomes invalid, or the buffer lacks the required data, the resume request may be rejected.

Resumption is a protocol-session capability, not a durable business storage mechanism. If the application needs to recover order state, event history, or data after an entire server process dies, store that data in a database, event log, or appropriate message broker.

## Leasing and Resumption Can Be Used Together

The two mechanisms solve two different problems:

| Mechanism | Question Solved | Key Data / Policy |
|---|---|---|
| Leasing | How many requests is the peer allowed to initiate within what time window? | TTL and request count |
| Resumption | Can the old session continue after transport interruption? | Resume token, frame position, session state, and buffer |
| Backpressure | How many additional items does the subscriber want in a stream? | Per-stream demand |

When used together, the client can receive server leases to control new request volume while using resumption to continue running streams across network interruptions. After a successful resume, the application must still respect the remaining valid lease quota according to the session's protocol state and implementation in use; do not assume reconnecting automatically grants fresh quota.

Be careful to distinguish the three concepts:

- **Leasing** throttles the number of newly initiated interactions.
- **Backpressure** throttles the number of items requested within a stream.
- **Resumption** restores session frame-exchange state after an interruption.

None of the three completely replaces the other two.

## Designing in Java and Spring Boot Applications

In Java applications, configuration for leasing and resumption usually lives at the RSocket connection-creation layer or server/client configuration, alongside transport and keepalive settings. `RSocketRequester` helps send requests by route; registering extensions and session policies must be configured on the corresponding connector/server.

Specific APIs vary across versions of `rsocket-java`, Spring Framework, and Spring Boot. When implementing, check your actual dependency versions to confirm how to enable lease, how the server grants leases, how resume tokens are generated, buffer settings, and reconnect strategies. Do not copy configuration from another version without verifying.

The configuration flow can be described conceptually as follows:

```text
Create RSocket client
  ├─ Choose transport: TCP or WebSocket
  ├─ Configure keepalive and timeouts
  ├─ Register to receive LEASE if client needs quotas from server
  ├─ Register RESUME and provide resume token
  ├─ Configure session retention time and resume buffer limits
  └─ Configure reconnect/resume strategy

Create RSocket server
  ├─ Choose transport and endpoint
  ├─ Define LEASE granting policy
  ├─ Configure resumption support and session state retention
  └─ Monitor load, buffers, and connection lifecycle
```

In real deployments, clearly configure who grants leases, who receives leases, request count/TTL limits, session retention time, buffer capacity, and behavior when resume fails. These values must fit the system's load and resources.

### Handling Missing Leases

If the client requested leasing but has not received a valid lease, the request-sending layer needs a clear policy:

- Wait for the next lease within a bounded duration.
- Place requests in a bounded queue and process them when a lease is granted.
- Reject early when the queue is full or the wait timeout expires.

Do not let the queue grow unbounded, because that merely shifts overload from the server into the client's memory.

### Handling Rejected Resume

Upon receiving `RESUME_REJECTED`, the client must treat the old session as unrecoverable at the protocol level. Depending on business needs, the application can:

- Establish a new RSocket session.
- Re-subscribe to necessary streams.
- Re-read current state from an API or database.
- Use offsets, event IDs, or business sequences to continue from a safe point.
- Skip or reprocess operations in an uncertain state according to idempotency policy.

Do not automatically replay every business command without evaluating side effects. Resumption does not guarantee end-to-end business exactly-once semantics.

## Security and Operations

A resume token is session-identifying information. Do not log full tokens, do not put tokens into public telemetry, and protect the transport with TLS or WSS over untrusted networks. Nor does a token replace authentication and authorization: after a connection is restored, the application must still enforce proper identity and access permissions.

For leasing, monitor granted lease counts, TTL, remaining request counts, requests blocked due to exhausted quota, and lease-wait queue depth.

For resumption, monitor resume attempts, success/rejection rates, reconnect duration, resume buffer usage, retransmitted frame counts, and expired session counts. These metrics help spot undersized buffers, inappropriate session retention times, or frequent network disruptions.

Keepalive detects when a connection is no longer active on the configured cadence. Keepalive helps detect failures to kick off recovery, but does not by itself guarantee a session will resume successfully.

## Scenarios to Test

| Scenario | What to Verify |
|---|---|
| Client enables LEASE and server grants lease | Client initiates requests only within TTL and request count limits |
| Lease exhausts request count before TTL | New requests wait or reject per policy |
| Lease TTL expires | Client does not use expired quota |
| Server grants next lease | Client updates sending permission to the new lease |
| Client enables RESUME, connection drops briefly | Session is restored while token and buffer remain valid |
| Session exceeds retention duration | Server rejects resume and client falls back to business recovery |
| Resume buffer insufficient | Rejection / new-session initialization behavior is handled cleanly |
| Client does not enable RESUME | Do not assume the old session can continue after reconnect |
| LEASE and RESUME enabled together | After resume, lease state and streams are handled consistently |

Also test intentional network faults, such as dropping the socket mid-stream, delaying reconnect, filling buffers, and letting leases expire while the application has pending requests.

## Pre-Production Checklist

- [ ] Both sides use library versions supporting the required extensions.
- [ ] Client sets the `LEASE` flag properly if it needs to receive leases from the server.
- [ ] Lease-granting policy has appropriate TTL and request count.
- [ ] Application has a bounded queue when leases are exhausted.
- [ ] RESUME is registered from the initial session and the token stays stable for recovery attempts.
- [ ] Session retention duration and resume buffer are sized for expected outage durations.
- [ ] A policy exists for `RESUME_REJECTED` or expired sessions.
- [ ] Business logic has state recovery and idempotency mechanisms where needed.
- [ ] TLS/WSS, authentication, authorization, and token protection are configured.
- [ ] Metrics and logs are sufficient to track leases, reconnects, and resumption.

## Conclusion

Leasing helps a peer control the volume of new requests initiated within a time window. Resumption helps two peers continue an RSocket session when transport is interrupted and session state remains available. Both must be registered right at initial setup, configured alongside operational policies, and tested against real overload or disconnect scenarios.

When designing Java or Spring Boot clients/servers, treat leasing as an admission-control quota, resumption as a protocol session-recovery capability, and backpressure as per-stream data throttling. Properly distinguishing these three mechanisms makes realtime applications far more predictable under changing load or unstable connectivity.
