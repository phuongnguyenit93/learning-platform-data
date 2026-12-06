# Leasing and the purpose of limiting new requests

## Lesson objectives

RSocket has a *leasing* mechanism so the receiver can proactively grant a peer permission to initiate a number of new requests within a time window. This mechanism helps the server control the admission of new interactions when resources are limited or load changes over time.

After this lesson, you can:

- Explain the LEASE frame and its two main pieces of information: the number of allowed requests and the validity duration.
- Identify how leasing limits new requests on a per-connection basis.
- Distinguish leasing from backpressure, limits on concurrent in-flight requests, and business quotas.
- Design a lease-granting policy based on load, queue capacity, and remaining resources.
- Handle cases when a lease expires or runs out of granted requests.
- Test and observe leasing in a Java/Spring Boot application.

## What problem does leasing solve?

A server can maintain many concurrent RSocket connections. If every client is free to initiate new requests at any time, incoming request volume can grow faster than admission capacity. As a result, queues grow, latency rises, memory is consumed, and important requests are also affected.

Leasing provides a protocol-level admission control mechanism. Instead of letting the requester arbitrarily decide the number of new requests, the responder grants the requester a bounded sending allowance. This permission is transmitted using a **LEASE frame**.

A lease carries two key pieces of information:

- **Request count:** the maximum number of new requests the requester is allowed to initiate under that lease.
- **TTL (time to live):** the duration for which the lease remains valid, typically represented in milliseconds in the frame.

For example, the server grants a lease of 20 requests for 5 seconds. The client is allowed to initiate at most 20 requests within that validity period. Once all 20 credits are used or the lease expires, the client must wait for a new lease before initiating the next request.

Leasing helps the server regulate the rate of admitting new requests based on current capacity. It is neither a guarantee that requests have been processed successfully nor a queue for storing requests.

## Which direction does the LEASE frame travel?

The peer receiving requests decides to grant leases to the peer sending requests. In a typical client-server model:

1. The client establishes an RSocket connection.
2. Both sides configure and negotiate the use of leasing according to the implementation's capabilities.
3. The server sends a LEASE frame to the client.
4. The client uses the granted permission to initiate request interactions.
5. When the permission is exhausted or the TTL expires, the client needs a new lease to send more requests.

```mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    C->>S: SETUP (leasing enabled by configuration)
    S-->>C: LEASE (20 requests, TTL 5s)
    C->>S: REQUEST_RESPONSE
    C->>S: REQUEST_FNF
    C->>S: REQUEST_STREAM
    Note over C,S: Each new interaction consumes one credit
    C->>S: REQUEST_CHANNEL
    Note over C,S: 4 of 20 credits used
    S-->>C: New LEASE when policy allows
```

In a bidirectional connection, each peer can act as a requester for interactions it initiates itself and as a responder for interactions initiated by the other peer. Therefore, request-sending permission must be considered per direction and per peer's configuration.

Leasing is an optional mechanism that can be enabled or disabled depending on configuration. Ensure both ends and the library version in use support this mode properly. Do not assume that merely declaring any arbitrary Spring property will automatically protect every RSocket connection with leases.

## Leases count new requests, not individual payloads

Request count is used to limit how many times the requester initiates a new RSocket interaction. Interaction types such as request-response, fire-and-forget, request-stream, and request-channel all count as a new request when opened.

A request-stream may emit thousands of payloads after being initiated. Subsequent payloads within the same stream are not thousands of new requests and do not consume thousands of additional lease credits. Similarly, subsequent payloads in a request-channel still belong to the same channel interaction.

| Activity | Consumes one request credit in the lease? | Explanation |
|---|---:|---|
| Opening a request-response | Yes | Initiates a new interaction |
| Sending a fire-and-forget | Yes | Initiates a new request |
| Opening a request-stream | Yes | The entire stream is one interaction |
| Opening a request-channel | Yes | Both data streams belong to one interaction |
| Sending additional payloads in an open stream | No | Continuation of the current interaction |
| Receiving responses from the server | No | This is data in the response direction |

This distinction is critical when choosing leasing. If the goal is to limit the number of new interactions, leasing fits. If the goal is to limit the number of items in a stream, use backpressure, application-layer quotas, or separate data limits.

## What do running out of credits and expiring mean?

A lease can lose validity in two ways:

- **Request count exhausted:** the requester has used all granted credits, even though the TTL still remains.
- **TTL expired:** the lease duration has ended, even though the requester has not used all credits.

When either condition occurs, the requester must not unilaterally initiate additional requests based on the old lease. It must wait for a new lease or apply client-side policies such as bounded queuing, fast rejection, or returning a retry-later signal.

Leases only control starting new requests. A request-stream or request-channel that was validly opened is not automatically canceled merely because the lease used to open it has reached its TTL expiration. The lifecycle of an in-flight interaction is managed by complete, cancel, error, timeout, and separate resource policies.

Do not treat TTL as a request timeout. TTL refers to the validity period of the permission to initiate new requests, not the maximum time for a request to complete.

## How does leasing differ from backpressure and concurrency limits?

These mechanisms solve related but distinct problems.

| Mechanism | What does it control? | Example |
|---|---|---|
| Leasing | Number of new requests the requester is allowed to open within a time window | Allow at most 50 new requests in 10 seconds |
| Backpressure | Number of items a consumer requests from a publisher in a stream | Consumer requests 8 more items |
| Concurrency limit | Number of requests or tasks allowed to run simultaneously | At most 30 executing tasks |
| Application-layer rate limiter | Request rate per client, user, or tenant | At most 10 requests/second for one tenant |
| Queue limit | Number of jobs allowed to wait for processing | Queue holds at most 500 commands |

Leasing does not replace the other mechanisms. For example, the server grants 100 requests in 10 seconds. The client can initiate all 100 requests nearly simultaneously, creating a large burst. Leasing caps the total number of requests allowed during the validity period, but does not force them to be evenly distributed per second.

A long-lived request-stream can also consume one lease credit when opened, then remain active for a long time. Relying solely on lease count can still leave the server with too many concurrent streams. Therefore, you also need concurrency limits, timeouts, payload limits, and appropriate backpressure policies.

## Designing a lease-granting policy

The server should grant leases based on actual admission capacity. Signals that can be used include:

- Number of active requests or streams.
- Queue depth and queue growth rate.
- Number of available workers.
- CPU, memory, and connection pool utilization.
- Recent processing latency and error/overload rate.
- Limits per tenant or client group.

A basic policy can be divided into three tiers:

| Server state | Suggested policy | Purpose |
|---|---|---|
| Low load, ample resources remaining | Grant more requests with a moderate TTL | Utilize processing capacity |
| Medium load | Reduce request count or shorten TTL | Throttle admission rate |
| High load or queue nearly full | Grant few credits or temporarily pause issuing new leases | Give the system time to recover |

There is no single optimal request count and TTL for every system. Measure real load, test under different load levels, and tune the policy according to request characteristics.

### Example policy model in Java

The following code describes the application decision logic. This is an illustrative policy model, not a fixed RSocket Java lease configuration API signature. Actual integration needs to connect this result to the leasing API of the implementation and library version in use.

```java
import java.time.Duration;
import java.util.Optional;

record LoadSnapshot(
    int activeInteractions,
    int queuedJobs,
    double cpuUsage
) {}

record LeaseGrant(
    int requestCount,
    Duration ttl
) {}

class LeasePolicy {

    Optional<LeaseGrant> decide(LoadSnapshot load) {
        if (load.queuedJobs() >= 500 || load.cpuUsage() >= 0.90) {
            return Optional.empty();
        }

        if (load.activeInteractions() >= 200) {
            return Optional.of(
                new LeaseGrant(5, Duration.ofSeconds(2))
            );
        }

        if (load.activeInteractions() >= 100) {
            return Optional.of(
                new LeaseGrant(15, Duration.ofSeconds(3))
            );
        }

        return Optional.of(
            new LeaseGrant(40, Duration.ofSeconds(5))
        );
    }
}
```

This example illustrates three decisions:

- When the queue or CPU hits a high threshold, temporarily stop issuing new leases.
- When the number of active interactions rises, reduce the number of granted requests and shorten the TTL.
- When load is low, allow more new requests.

In a real deployment, avoid letting every connection receive a large quota without considering total server-wide load. You can combine a global limit with per-connection or per-tenant allocation. The policy also needs hysteresis or recovery thresholds to avoid oscillating continuously between granting and pausing leases when load fluctuates around a threshold.

## What should the requester do when no lease remains?

The requester needs a clear policy when it no longer has permission to open new requests. Common options:

1. **Wait for a new lease:** suitable when the operation can wait and latency allows.
2. **Bounded local queuing:** suitable when absorbing short bursts. Queue size and wait duration must be bounded.
3. **Reject early:** return an error or busy status to the caller when the operation needs a fast response.
4. **Controlled retry:** use backoff and jitter to avoid many clients retrying simultaneously as soon as a new lease arrives.

Do not create an unbounded queue on the client. When the server has already limited new requests, holding unbounded work on the client merely shifts the overload problem elsewhere.

For business operations, if the client must retry after waiting, use an idempotency key or equivalent mechanism to prevent duplicate execution. Leasing does not guarantee exactly-once delivery and does not replace deduplication.

### Example admission gate at the application layer

You can introduce an abstraction so business logic only sends requests when permission has been granted. The interface below is an illustrative application contract; the concrete adapter must receive lease updates from the RSocket client and manage credit counts in accordance with the protocol.

```java
interface RequestAdmission {
    Mono<Void> acquirePermit();
}

Mono<JobResult> submit(
    RSocketRequester requester,
    RequestAdmission admission,
    JobCommand command
) {
    return admission.acquirePermit()
        .then(
            requester
                .route("jobs.submit")
                .data(command)
                .retrieveMono(JobResult.class)
        );
}
```

The admission gate must ensure permits are granted only when the lease is valid and has remaining request count. If no permit is available, it can wait, reject, or place the request into a bounded queue per application policy. Never issue fake permits just to avoid slowing down the calling flow.

## Leasing is not a business quota

Leases typically apply per connection and are granted by the peer receiving requests. That does not automatically create a system-wide quota per user or tenant.

For example, a user may open multiple connections. If each connection is granted 20 requests, the total number of requests that user can initiate exceeds 20. If the business requirement is that each tenant can run at most 100 tasks per minute, the server must have a shared rate limiter or quota at the application layer, potentially based on authenticated identity.

Be sure to distinguish:

- **Lease:** protocol-level permission to initiate requests on a connection.
- **Business quota:** limit per account, tenant, service tier, or operation type.
- **Authorization:** decides whether the caller has permission to perform the operation.

A request allowed by a lease can still be rejected due to insufficient permissions, exceeding a business quota, or invalid data. A lease is not an authentication token and does not replace authorization checks.

## Common implementation mistakes

### Granting overly large leases

Granting thousands of credits over a long duration reduces responsiveness when load spikes suddenly. Start with conservative limits and adjust based on metrics.

### Granting leases without tracking global load

If each connection independently receives the maximum quota, total granted quota can far exceed server capacity as client count grows. The policy must coordinate global resources with per-connection allocation.

### Thinking leases limit in-flight requests

Leases limit how many times requests are opened during the granted period. Already opened requests can continue running. Use semaphores, bulkheads, or concurrency limiters to control simultaneous tasks.

### Thinking leases limit payloads within a stream

A stream can carry many payloads after being opened. Use backpressure, size limits, and data quotas to control payload volume.

### Not handling expired leases

Clients might attempt to send requests using expired permissions or maintain unbounded wait queues. Check TTL, request count, and timeout/queue policies on the requester.

### Using leasing as a delivery guarantee

Leases only grant permission to initiate requests. They do not store requests, confirm processing, or guarantee request success. For high-reliability work, combine acknowledgments, idempotency, durable storage, and appropriate retry mechanisms.

## Testing leasing

Both the granting logic and the behavior of both peers should be tested:

1. The requester initiates requests when the lease has remaining credits and valid TTL.
2. The requester exhausts the request count before the TTL ends.
3. The TTL expires while unused request count still remains.
4. A new lease is granted and the requester resumes initiating requests.
5. Multiple concurrent requests contend for the final credit.
6. The server stops issuing leases when queue depth or load exceeds thresholds.
7. An active request-stream continues running after the lease used to open it expires.
8. When the client queue is full or wait timeout is exceeded, it rejects according to policy.
9. A tenant opening multiple connections is still bounded by the global business quota.

Use a fake clock when testing TTL policies so tests do not depend on wall-clock time. For protocol tests, verify behavior with the exact version of the RSocket implementation deployed, especially when testing how the client behaves when no lease remains.

## Observability and operations

Metrics to monitor:

- Number of LEASE frames issued and request credits in each lease.
- Used request count and remaining lease validity time.
- Number of times the requester waited, was rejected, or queued due to missing leases.
- Number of connections not receiving new leases.
- Number of active requests, queue depth, and processing duration.
- Error rate, timeouts, and CPU/memory usage.

Logs should include connection ID, authenticated peer or tenant, request route, and lease issuance timestamp. Avoid logging sensitive payloads. When investigating a blocked client, clearly identify whether the cause is exhausted request count, expired TTL, no new lease received yet, or rejection by business quota.

## Design checklist

Before enabling leasing, answer:

1. Does the server want to limit new requests per connection or per tenant?
2. What load metrics are the initial request count and TTL based on?
3. Does the server decide new lease grants based on CPU, queue, stream count, or available workers?
4. Will the requester wait, queue, or reject when no lease remains?
5. Does the client-side queue have bounded size and wait timeout?
6. Does the system have a separate concurrency limit for long-lived requests?
7. Where are business quotas and authorization checks enforced?
8. How are issued, used, and expired leases observed?

Leasing fits when the server needs to control how many new interactions a requester can open on a connection. Combined with backpressure, concurrency limits, business quotas, and load observability, it helps the system admit requests in a controlled way and respond better as processing capacity changes.
