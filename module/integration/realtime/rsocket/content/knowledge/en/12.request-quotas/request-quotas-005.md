# Behavior when quota is exhausted or a lease expires

RSocket has a **leasing** mechanism to limit the number of requests a peer is allowed to initiate over a time period. The responder sends a `LEASE` frame to grant the requester a number of request credits along with a validity duration. Once credits are exhausted or the lease expires, the requester must not open new requests until it receives the next lease.

Leasing is a connection-level mechanism controlling permission to **start interactions**. It differs from request-stream backpressure: leases limit the number of new requests, whereas `REQUEST_N` limits the number of payloads the responder is allowed to emit on an already opened stream. Distinguishing these two quota types helps avoid confusion when handling rejected requests, active streams, and granting additional demand.

## 1. What is a lease?

A lease is sent by the Responder to the Requester via a `LEASE` frame. It carries two primary pieces of information:

| Field | Meaning | Unit |
|---|---|---|
| `Time-To-Live` (TTL) | Duration the lease remains valid, measured from when the requester receives the frame. | Milliseconds |
| `Number of Requests` | Maximum number of new requests the requester is allowed to send during that period. | Request credits |

A `LEASE` frame always has `streamId = 0` because it applies to the entire connection rather than an individual request stream. Metadata can accompany it if the application needs to convey extra lease information; the protocol does not dictate the content of such custom metadata.

For example, the responder grants:

```text
LEASE
  streamId         = 0
  timeToLive       = 5000 ms
  numberOfRequests = 100
```

The requester has at most 100 credits to open requests within 5 seconds of receiving the lease. If all 100 credits are used after 2 seconds, the requester must wait for the next lease even if the old TTL remains. If only 20 credits are used before the TTL ends, the remaining 80 credits also expire.

## 2. Leases are negotiated during connection establishment

Leasing applies only when both sides enable the leasing mechanism. In the `SETUP` frame, the `L` flag indicates that the requester sending `SETUP` commits to honoring leases granted by the peer.

In a typical client-server connection:

1. The client sends `SETUP` with the `L` flag if requests sent from the client to the server are to be limited.
2. If the server accepts a `SETUP` with the `L` flag, the server must send a `LEASE` frame before the client may send requests.
3. The client starts sending requests only after receiving a valid lease.
4. If the client does not enable the `L` flag, the client requester can send requests immediately after connection setup without waiting for a lease from the server.

RSocket supports initiating requests in both directions. If the server also wants to send requests to the client, the server-side requester must obey leases granted by the client-side responder. When the client enables `L`, the client-side responder must also send leases to allow the server to initiate requests in the reverse direction.

```text
Client (Requester)                         Server (Responder)
       |                                           |
       | SETUP, L=1, streamId=0                    |
       |------------------------------------------>|
       |                                           |
       | LEASE, streamId=0, TTL=5000, N=100        |
       |<------------------------------------------|
       |                                           |
       | REQUEST_RESPONSE, streamId=1              |
       |------------------------------------------>|
       |                                           |
       |<---------------- PAYLOAD -----------------|
```

If `SETUP` has the `L` flag set but the peer does not support or accept the configuration, the connection may be rejected during setup. Applications must configure leasing consistently on both sides rather than assuming the server automatically limits requests.

## 3. Which requests consume quota?

Leases count **each new request across all interaction types**. Each frame opening an interaction consumes one credit:

| Opening frame | Consumes one lease credit? | Explanation |
|---|---:|---|
| `REQUEST_RESPONSE` | Yes | Opens a request-response. |
| `REQUEST_FNF` | Yes | Opens a fire-and-forget. |
| `REQUEST_STREAM` | Yes | Opens a request-stream, even if the stream emits many payloads afterward. |
| `REQUEST_CHANNEL` | Yes | Opens a bidirectional request-channel. |

Frames continuing an already opened interaction do not consume additional lease quota:

- `PAYLOAD` sending responses or subsequent data on the current stream.
- `REQUEST_N` granting additional demand for the current stream.
- `CANCEL`, `COMPLETE`, and `ERROR` terminating or controlling stream lifecycle.
- A request fragmented into multiple frames still counts as a single request.

For instance, a `REQUEST_STREAM` consumes one lease credit whether the responder returns 10 or 10,000 `PAYLOAD` frames. Similarly, a `REQUEST_CHANNEL` consumes one credit when opened; subsequent `PAYLOAD` frames on the channel are not new requests.

## 4. Two ways a lease loses usage permission

Lease quota can run out before the TTL, or the TTL can expire before the quota is fully used.

### Exhausting credits before TTL expires

Suppose a lease allows 3 requests for 10 seconds:

```text
Time lease received:  t=0s
TTL:                  10s
Number of Requests:   3

t=1s  REQUEST_RESPONSE  -> 2 credits left
t=2s  REQUEST_STREAM    -> 1 credit left
t=3s  REQUEST_FNF       -> 0 credits left
t=4s  new request       -> must wait for a new lease
t=10s old lease TTL expires
```

Once the quota hits 0, the requester cannot open a fourth request. Having 7 seconds left on the TTL does not create extra credits. The requester must wait for the responder to send a new lease or apply application-layer wait/rejection policies.

### TTL expiring before credits are exhausted

Suppose a lease allows 10 requests for 2 seconds, but the requester has used only 4 credits:

```text
Time lease received:   t=0s
TTL:                   2s
Number of Requests:    10

t=0.5s REQUEST_RESPONSE -> 9 credits left
t=0.8s REQUEST_STREAM   -> 8 credits left
t=1.2s REQUEST_FNF      -> 7 credits left
t=1.8s REQUEST_CHANNEL  -> 6 credits left
t=2.0s TTL expires      -> effective quota = 0
t=2.1s new request      -> must wait for a new lease
```

When a lease's TTL expires, the remaining credits automatically become 0. The requester cannot carry over unused quota into the next lease.

## 5. Behavior when quota is exhausted or a lease expires

The requester must obey the lease itself. When remaining credits equal 0 or TTL has expired, the requester must not send additional frames that open new requests. Application-layer behaviors typically include:

- Holding requests temporarily in a queue waiting for a new lease.
- Returning a temporary limit error to the caller if waiting is not possible.
- Applying a timeout to the lease wait time to prevent holding requests indefinitely.
- Adjusting request generation rate or shedding load upstream.

The protocol does not automatically generate new leases, nor does it require closing the connection when a lease expires. Issuing new leases is the responsibility of the responder/application. If the responder stops sending leases, the requester has no permission to open new requests in the controlled direction; handling waiting or error reporting is an application policy.

Leases control only new requests. Streams validly opened before quota depletion or TTL expiration can still continue returning `PAYLOAD` frames, completing, or erroring under their own lifecycles. Lease expiration does not automatically cancel in-flight requests and does not revoke `REQUEST_N` demand already granted to a stream.

## 6. If a requester sends a request exceeding the lease: ERROR[REJECTED]

A protocol-compliant requester must not intentionally send requests when the lease no longer has permission. However, if a responder receives a request it cannot accept due to lease restrictions, the responder must return an `ERROR` frame with the `REJECTED` code on that request's stream ID.

```text
Requester                                  Responder
    |                                          |
    | LEASE (streamId=0, TTL=3000, N=1)        |
    |<-----------------------------------------|
    |                                          |
    | REQUEST_RESPONSE (streamId=1)            |
    |----------------------------------------->|
    |                                          |
    | REQUEST_STREAM (streamId=3)              |
    |----------------------------------------->|  exceeds quota
    |                                          |
    | ERROR (streamId=3, code=REJECTED)        |
    |<-----------------------------------------|
```

`REJECTED` carries an important guarantee: the responder guarantees the rejected request has not been processed. The caller can wait for a new lease and consider resending the request. This differs from a timeout or connection error, where the client might not know whether the server already executed side effects.

Do not treat `REJECTED` as an error that breaks the entire connection. It is a stream-scoped error; other requests running on the connection can proceed normally. When handled in Reactor, the requester receives the corresponding error on the rejected request's publisher.

## 7. A new lease replaces the old lease

When the requester receives a new `LEASE` frame, the latest values **overwrite** the previous lease values. New quota does not accumulate onto remaining credits from the old lease.

Example:

| Event | TTL | New quota | Interpretation |
|---|---:|---:|---|
| Receive lease A | 10 seconds | 100 | Starts with 100 credits for 10 seconds. |
| Used 30 credits | 7 seconds left | 70 left | Lease A has 70 credits remaining. |
| Receive lease B | 5 seconds | 20 | Lease B replaces lease A; current quota is 20 for 5 seconds. |
| Use 20 credits | 3 seconds left | 0 | Out of quota; wait for next lease. |

The responder can send new leases periodically to renew or adjust quotas according to system load. Because a new lease replaces the old lease, the lease issuer should choose TTL and quota with a clear policy. If maintaining a continuous request window, the timing of the next lease emission must account for transmission and processing latency.

The protocol also allows the responder to block new requests with a lease having `Number of Requests = 0` or `TTL = 0`. This is a special case to signal pausing grants. For normal leases, both TTL and Number of Requests must be greater than `0`; a value of `0` is not an empty lease that waits and later generates quota on its own.

## 8. Distinguishing lease quota from REQUEST_N

Both mechanisms have counters, yet control different things:

| Criterion | LEASE | REQUEST_N |
|---|---|---|
| Scope | Entire connection in one requester → responder direction. | One specific stream. |
| What is counted? | Number of new requests opened. | Number of response payloads allowed to emit. |
| Granting frame | `LEASE`, sent by responder, `streamId=0`. | `REQUEST_STREAM` initial N or `REQUEST_N`, sent by requester on stream ID. |
| Expiration | Has TTL; remaining quota is lost when TTL expires. | No TTL in request-N mechanism; demand decreases as payloads are emitted. |
| When count hits zero | No new requests opened until next lease. | Responder must wait for requester to grant more demand before emitting more payloads. |
| Effect on active streams | Does not automatically cancel opened streams. | Regulates subsequent payloads of the stream. |

For example, a client with a lease of 5 requests can open 5 request-streams. Each request-stream still requires separate demand via initial N and `REQUEST_N`. Having enough lease quota does not mean the responder may emit infinite payloads on each stream.

## 9. Configuring leasing in RSocket Java

In RSocket Java, leasing is not enabled by default. The client must configure `RSocketConnector.lease(...)` to signal that it will honor leases from the peer. The server configures `RSocketServer.lease(...)` and provides a lease stream to grant permissions to requesters.

### Enabling leases on the client

```java
Mono<RSocket> connection = RSocketConnector.create()
    .lease(spec -> spec.maxPendingRequests(128))
    .connect(transport);
```

`maxPendingRequests(128)` limits how many requests can wait for a lease to be granted. In RSocket Java 1.1.x, the default size of this queue is 256; setting it to `0` causes requests to terminate immediately when no lease is available rather than waiting in a queue. This is an implementation policy, not a field in the `LEASE` frame.

### Granting leases on the server

```java
RSocketServer server = RSocketServer.create(socketAcceptor)
    .lease(spec -> spec.sender(() ->
        Flux.interval(Duration.ZERO, Duration.ofSeconds(1))
            .map(tick -> Lease.create(Duration.ofSeconds(2), 100))
    ));

server.bind(transport).subscribe();
```

This example creates a new lease every second, each allowing up to 100 requests for 2 seconds. Because a new lease replaces the old lease, quotas do not accumulate. In a real system, the lease source should be based on load, available workers, downstream limits, or application admission-control policies.

Both sides must enable leasing appropriately. If the client does not request or commit to honoring leases in `SETUP`, the server cannot assume the client will wait for a lease before opening requests. Specific APIs may vary across RSocket Java versions; check the Javadoc for the exact version in use when configuring `LeaseSpec` and `LeaseSender`.

## 10. Handling requests waiting for a lease

When quota is depleted, new requests may be held at the requester until a new lease arrives, depending on implementation and configuration. This queue must be bounded to avoid uncontrolled request accumulation if the responder stops issuing leases.

An application policy should clearly define:

1. **Queue bound:** maximum number of requests allowed to wait for a lease.
2. **Wait timeout:** per-request timeout or shared deadline.
3. **When queue is full:** fail fast with an application-layer overload/throttling error.
4. **When a new lease arrives:** allow the requester to dispatch waiting requests in order or by application priority.
5. **When the connection closes:** terminate pending requests and release resources.

Never leave queues unbounded. If upstream generates requests faster than the responder grants leases over an extended period, memory can grow continuously and stale requests' latency becomes useless.

For example, with a realtime API, callers might wait for a lease for at most 500 ms. If no new lease arrives within that time, the application returns a temporary error such as `ServiceBusyException` so the caller can decide whether to retry later. This wait duration is an application policy, not the lease TTL.

## 11. Resumed or reconnected connections

Leases are tied to a connection and are not inherited intact by default when resumption recreates the transport connection. According to the protocol, leasing must be restarted on the new connection with a `LEASE` frame from the responder. The requester should not use remaining credits or validity duration from an old connection's lease to open requests on a new connection.

When using resume, the application needs to:

- Wait for resumption to complete and receive a new lease if the connection uses leasing.
- Update quota according to the latest `LEASE` frame.
- Do not add remaining credits from the old lease into the new quota.
- Handle pending requests according to connection state and application retry policy.

Reconnect creates a new connection and also requires renegotiating and reissuing leases. Transport recovery does not mean the old quota is restored.

## 12. Diagnosing stalled or REJECTED requests

When a client cannot send new requests or receives `REJECTED`, check in order:

1. In `SETUP`, did the requester enable the `L` flag? Have both sides configured leasing consistently?
2. After `SETUP`, has the requester received any `LEASE` frame? Record its TTL, quota, and receipt time.
3. Did the most recent `LEASE` frame replace a prior lease? Use only the latest lease's quota.
4. How many requests have been opened since the latest lease? Count `REQUEST_RESPONSE`, `REQUEST_FNF`, `REQUEST_STREAM`, and `REQUEST_CHANNEL`.
5. Is the TTL still valid? Measure from the time the lease was received, not when the server created or sent the frame.
6. Is the request waiting in the lease queue or already sent over the wire? Check the `maxPendingRequests` limit if using RSocket Java.
7. If `ERROR[REJECTED]` is received, inspect the stream ID and error data to determine whether rejection was due to quota or responder policy.
8. If the connection recently resumed/reconnected, check whether a new lease has been received on the current connection.

Log example:

```text
S -> C  LEASE            stream=0 ttl=5000ms requests=2
C -> S  REQUEST_RESPONSE stream=1 route=quotes.latest
C -> S  REQUEST_STREAM   stream=3 route=quotes.stream
C -> S  REQUEST_FNF      stream=5 route=audit.record
S -> C  ERROR            stream=5 code=REJECTED
S -> C  LEASE            stream=0 ttl=5000ms requests=10
C -> S  REQUEST_FNF      stream=7 route=audit.record
```

The client was granted only two credits and opened the first two requests. The third request exceeded the quota and was rejected. After receiving a new lease, the client could resume opening requests under the new quota.

## 13. Common mistakes

| Misconception | Consequence | Fix |
|---|---|---|
| Treating a lease as the number of payloads allowed to receive. | Limits the wrong kind of traffic. | Leases count new requests; `REQUEST_N` counts response payloads. |
| Adding a new lease's quota to the old lease. | Requester can send beyond granted credits. | The latest `LEASE` frame replaces all previous values. |
| Checking only credit count and forgetting TTL. | Requests are sent after the lease has expired. | Check both remaining quota and validity period from frame receipt time. |
| Assuming TTL expiration automatically closes the connection. | Application misclassifies quota limits as transport failures. | Lease expiration only blocks new requests; connection lifecycle is managed by separate policies. |
| Assuming active streams are canceled when a lease expires. | Loses results of validly opened requests. | Leases do not automatically cancel existing streams. |
| Assuming `REJECTED` means the server processed the request. | Retries may be skipped unnecessarily or mishandled. | By protocol semantics, the responder guarantees a `REJECTED` request was not processed. |
| Enabling leases on the client while forgetting to issue leases on the server. | Requester waits forever with no permission to open requests. | Configure a lease source and emission schedule on the responder. |
| Leaving the lease-wait queue unbounded. | Memory and latency grow when downstream is overloaded. | Bound the queue, set timeouts, and fail fast when full. |
| Using old quota after reconnect/resume. | Requester sends requests before the new connection has permission. | Wait for a new lease on the new connection. |

## References

- [RSocket Protocol — LEASE frame and Lease Semantics](https://rsocket.io/about/protocol/#lease-frame-0x02) — TTL structure, Number of Requests, lease replacement rules, and `ERROR[REJECTED]`.
- [RSocket Protocol — Connection Establishment](https://rsocket.io/about/protocol/#connection-establishment) — `L` flag in `SETUP` and connection sequence with leases.
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html) — overview of request throttling via leasing and Spring integration.
- [RSocket Java 1.1.5 — RSocketConnector](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html) — enabling leasing on the requester.
- [RSocket Java 1.1.5 — RSocketServer](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html) — issuing leases from the responder.
- [RSocket Java 1.1.5 — LeaseSpec](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/LeaseSpec.html) — configuring pending queue and lease sender.

## Conclusion

Leases limit the number of new requests a requester is allowed to open within a time period. Each `LEASE` grants a quota and TTL; either quota exhaustion or TTL expiration drops new-request permission to 0. The latest lease replaces old leases, and requests exceeding limits must be rejected by the responder with `ERROR[REJECTED]`. Already opened streams maintain their own lifecycles. When implementing, enable leasing consistently via `SETUP`, grant leases according to system load, bound the lease-wait queue, and distinguish lease quotas from `REQUEST_N` used to regulate payloads per stream.
