# Per-connection protection scope of leasing

RSocket supports **leasing** so a responder can control the number of requests a requester is allowed to initiate over a time period. A lease grant carries two pieces of information: validity duration (TTL) and granted request count. This mechanism helps the server regulate request admission per connection when load rises, queues fill up, or backend resources are constrained.

The scope of a lease is crucial. A lease is sent over an RSocket connection and protects requests initiated on that exact connection. If the same user opens multiple connections, each connection can receive its own grant. Therefore, per-connection leasing does not automatically become a global quota per user, tenant, or service. To protect those broader scopes, the server must coordinate leases with a shared quota allocator.

This lesson explains the lease lifecycle, request-counting scope, differences from backpressure and concurrency limits, and how to design leasing policies in Java and Spring RSocket.

## Learning objectives

After this lesson, you can:

- Explain a lease grant consisting of TTL and allowed request count.
- Identify how leasing protects requests on a single connection.
- Distinguish initiated requests from subsequent payloads of a stream.
- Understand the limitation of leasing when a client opens multiple connections.
- Combine per-connection leases with user, tenant, and service-wide quotas.
- Distinguish leasing from Reactive Streams demand, byte rate limits, and concurrent request limits.
- Design lease issuance, renewal, and monitoring based on actual load.

## 1. What is leasing?

Leasing is an admission control mechanism at the RSocket protocol layer. The responder grants the requester an allowance to initiate requests over a period of time. The requester must respect the granted permission and send new requests only while a valid lease remains.

A lease grant has two components:

- **TTL (time to live)**: duration for which the grant remains valid.
- **Allowed requests**: number of requests the requester is allowed to initiate during that time.

For example, the responder grants a lease with a 10-second TTL and 40 requests. The requester can initiate at most 40 requests while the grant remains valid. If all 40 credits are used before 10 seconds elapse, the requester must wait for the next grant. If the TTL expires before all credits are used, the unused credits also expire.

~~~text
Lease grant:
    TTL              = 10 seconds
    Allowed requests = 40

Requester:
    Initiate request 1  -> 39 remaining
    Initiate request 2  -> 38 remaining
    ...
    Initiate request 40 -> 0 remaining

No permission left to initiate new requests until the next grant.
~~~

Leasing is a policy for granting request-sending permissions over a time window. It is not an authentication message and does not prove the requester is authorized to access business data.

### 1.1. Lease frame

RSocket represents lease grants using the **LEASE** frame. This frame carries the TTL and the allowed request count. The requester receives the grant and tracks remaining permissions throughout the connection lifecycle.

When using leasing, the requester signals lease support during SETUP. The responder sends LEASE frames to issue or renew permissions. Both sides must enable and implement compatible leasing mechanisms; applications should not assume the server will automatically send leases if the requester does not participate in the mechanism.

~~~mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: SETUP (lease support)
    S-->>C: LEASE (TTL = 10s, requests = 40)
    C->>S: REQUEST_RESPONSE
    C->>S: REQUEST_STREAM
    C->>S: REQUEST_FNF
    Note over C: Request-initiation credits decrease per grant
    S-->>C: LEASE (next grant)
    C->>S: REQUEST_CHANNEL
~~~

The diagram depicts the conceptual flow. Exact configuration depends on the rsocket-java or Spring RSocket version in use.

### 1.2. Which requests consume a lease?

Leases limit the number of request interactions initiated by the requester. These request types include:

| Interaction | Consumes one initiation credit? | Explanation |
|---|---:|---|
| Request-response | Yes | One request creates one interaction and awaits one response |
| Fire-and-forget | Yes | One request is sent even without a response stream |
| Request-stream | Yes | One request initiates a response stream |
| Request-channel | Yes | The first request initiates a bidirectional channel |

Subsequent PAYLOAD frames within an existing request-stream or request-channel are not new initiated requests. They belong to the already opened interaction. Similarly, REQUEST_N is a signal granting additional demand for stream items, not a new request consuming a lease.

This point helps distinguish leases from flow control: leases count interaction initiations, while demand regulates how many payloads a subscriber can receive within a stream.

## 2. A lease's scope is each individual RSocket connection

RSocket can multiplex many interactions over a single connection. A lease is granted over that connection and limits the total number of requests the requester can initiate on that same connection while the grant remains valid.

For example, a client opens one TCP connection to the server and uses it for multiple routes:

- orders.find uses request-response.
- notifications.live uses request-stream.
- audit.record uses fire-and-forget.

Requests initiated on the same connection share the connection's lease budget. The lease does not automatically allocate 40 separate credits per route.

~~~mermaid
flowchart TD
    C["One RSocket connection"]
    C --> L["One lease grant: 40 requests / 10 seconds"]
    L --> A["orders.find"]
    L --> B["notifications.live"]
    L --> D["audit.record"]
    A --> R["Share the connection's budget"]
    B --> R
    D --> R
~~~

This means leasing acts as a protection layer at the connection boundary. The responder can lower the grant for a connection without changing payloads or per-route logic.

### 2.1. Multiple connections create multiple separate budgets

Suppose one user opens three RSocket connections to the same service. If each connection receives 40 requests per 10 seconds, total initiation rights can reach:

**3 × 40 = 120 requests in 10 seconds**

If the user opens more connections, the total per-connection budget can grow accordingly. Hence, leasing alone does not prevent a user from consuming excessive resources by opening multiple connections.

| Scope | Connections | Grant per connection | Total maximum allowance per grant |
|---|---:|---:|---:|
| One client | 1 | 40 requests/10 seconds | 40 requests/10 seconds |
| One client | 3 | 40 requests/10 seconds | 120 requests/10 seconds |
| One client | 5 | 40 requests/10 seconds | 200 requests/10 seconds |

These numbers assume every connection receives the same grant and no broader-scope quota is in place. In production, the responder should allocate grants based on identity and total budget so multiple connections do not stack into an overload loophole.

### 2.2. New connections have a new lease lifecycle

When a client reconnects, it creates a new RSocket connection. The new connection must rejoin the leasing process and receive its own grant. Unused credits on the old connection must not be treated as automatically transferring to the new connection.

Likewise, closing a connection ends the scope of the grant tied to that connection. In-flight requests must be managed via interaction lifecycles, timeouts, and cancellation; closing a connection does not turn a lease into a quota pool transferable across connections.

## 3. TTL and request count jointly limit initiation

A grant has two independent stopping conditions:

1. The granted request count is exhausted.
2. The TTL duration has expired.

Whichever condition occurs first prevents the requester from initiating new requests under that grant.

~~~mermaid
flowchart TD
    A["Requester receives lease"] --> B{"Request budget left?"}
    B -- No --> E["Wait for new lease"]
    B -- Yes --> C{"TTL still valid?"}
    C -- No --> E
    C -- Yes --> D["Allow initiating request"]
    D --> F["Decrement request budget"]
    F --> B
~~~

### 3.1. TTL is not a request timeout

A lease's TTL specifies how long the requester is still allowed to start new requests under that grant. It is not the maximum time for a request to finish.

For example:

- A request-stream is initiated while the lease is valid.
- Later, the lease's TTL expires.
- The initiated stream can continue running until completion, cancellation, timeout, or connection closure.
- The requester must not use the expired grant to initiate new interactions.

If you need to limit processing time per request, use application-layer timeouts or deadlines. If you need to limit active streams, use separate concurrency/admission limits.

### 3.2. Request count is not concurrent request count

A lease allowing 40 requests in 10 seconds does not mean at most 40 requests are running concurrently, nor does it mean at most 4 requests per second.

The requester can initiate many requests close together in a burst and exhaust the budget before the TTL ends. A long-lived request-stream can remain active after the requester has consumed all initiation credits. Therefore, additional limits are needed for:

- Concurrent request-response operations in progress.
- Active streams on a connection.
- Open channels.
- Pending downstream work.

Leases control request acceptance rate per grant; concurrency limits control how many jobs coexist simultaneously.

## 4. How does leasing differ from other throttling mechanisms?

Several mechanisms work together to protect the server, each controlling a different quantity:

| Mechanism | Controls | Typical scope |
|---|---|---|
| Leasing | Number of request interactions initiated within TTL | One RSocket connection |
| Reactive Streams demand / REQUEST_N | Number of stream items allowed to emit | One subscription/stream |
| Concurrency limit | Number of jobs running simultaneously | Route, service, tenant, or instance |
| Rate limiter | Number of requests in a time window or average rate | User, tenant, route, or service |
| Byte rate limiter | Bytes transmitted per unit time | Stream, connection, tenant, or service |
| Message size limit | Size of a single payload or frame | Message/connection |
| Circuit breaker | Prevents further calls to a failing dependency | Dependency or route |

### 4.1. Leasing and backpressure

Backpressure regulates item transmission speed after a stream has been created. Leasing regulates creating new interactions before a request is accepted.

For example:

- The client already has a request-stream and receives data slowly. REQUEST_N adjusts how many payloads the server may emit.
- The client wants to open another request-stream. The lease decides whether the connection still has permission to initiate a new request.

Both mechanisms complement each other. Do not use leasing to replace stream flow control.

### 4.2. Leasing and rate limiting

A lease granting N requests in a TTL can cap request count over that interval, yet the grant structure permits bursts. If you need an even time-based limit—such as at most 5 requests per second with a burst of at most 2—use a rate limiter with an appropriate algorithm and window.

Leasing is particularly useful when the responder wants to proactively grant or revoke admission capacity per connection. Rate limiters are particularly useful when applying business quotas by user, tenant, or route regardless of connection count.

### 4.3. Leasing and byte quotas

Leases count initiated requests, not bytes. A tiny request-response and a request-stream producing huge payloads both consume initiation credit per interaction, despite vastly different resource costs.

To protect bandwidth or memory, combine leasing with max payload size, byte rate limiters, and byte-bounded queues.

## 5. Designing per-connection lease policies

The responder should issue leases based on current admission capacity and the connection's authenticated identity. A policy can evaluate:

- Instance CPU and memory pressure.
- Processing queue depth.
- Active requests and streams.
- Health of dependencies such as databases or message brokers.
- Remaining user or tenant quota.
- Client type and granted service tier.

Avoid issuing a large fixed grant to every connection when system load fluctuates. A new connection does not necessarily mean the service has enough resources to accept more requests.

### 5.1. Allocating budget from a total quota

One design pattern is hierarchical budget allocation:

1. A global admission controller determines the total number of new requests the service can accept over a time window.
2. A quota manager divides the budget across tenants or users by policy.
3. A lease allocator assigns a portion of the tenant budget to each active connection.
4. The RSocket responder sends corresponding lease grants on each connection.

~~~mermaid
flowchart TD
    G["Global capacity / quota"] --> T["Quota by tenant"]
    T --> U["Quota by user"]
    U --> C1["Lease allocator: connection A"]
    U --> C2["Lease allocator: connection B"]
    C1 --> L1["LEASE A"]
    C2 --> L2["LEASE B"]
~~~

Allocation must ensure total active grants do not exceed the parent scope's reserved budget, or else explicitly accept a designed overcommit factor. If each connection calculates grants independently without sharing quota state, multiple connections can together issue beyond the tenant's budget.

### 5.2. Balancing TTL and request budget

Short TTLs let the responder adjust grants frequently as load shifts, but increase lease frame frequency and require the requester to refresh permissions continually. Long TTLs reduce management overhead but make already issued grants slow to reflect changed conditions.

Large request budgets allow higher bursts. Small budgets tighten admission but can force clients to wait frequently for grants.

Choose TTL and budget based on:

- Load volatility.
- Client response expectations.
- Burst level the server can tolerate.
- Cost of an average request and the most expensive request.
- Quota update latency across instances.

A request budget does not replace cost estimation. If one route triggers very heavy queries, you may need route-specific quotas or cost weights rather than treating all requests identically.

## 6. Java example: creating a lease grant

In rsocket-java, a lease is represented by a **Lease** object with a TTL and allowed request count. Example creating a grant:

~~~java
import io.rsocket.lease.Lease;
import java.time.Duration;

Lease grant = Lease.create(
        Duration.ofSeconds(10),
        40
);
~~~

The grant above allows at most 40 requests within 10 seconds on the connection over which the responder sends it.

### 6.1. Separating quota decisions from transport

Place budget calculation logic in a separate component:

~~~java
public record LeaseBudget(
        Duration ttl,
        int allowedRequests) {
}

public interface LeaseBudgetAllocator {
    Mono<LeaseBudget> allocate(ConnectionIdentity connection);
}
~~~

**ConnectionIdentity** is an internal context created by the application after authenticating the connection. The allocator can query the quota manager for tenant budget, check instance load, and decide how many requests to grant to the connection.

A grant publisher can be created from the allocator's result:

~~~java
Flux<Lease> grantsFor(ConnectionIdentity connection) {
    return leaseBudgetAllocator.allocate(connection)
            .flux()
            .map(budget -> Lease.create(
                    budget.ttl(),
                    budget.allowedRequests()));
}
~~~

This is an illustrative logic layer. How the lease publisher is wired into RSocketServer depends on the rsocket-java version: configure the lease supplier/lease publisher on the server and ensure the publisher is bound to the proper connection. Do not use a single shared publisher or counter if the goal is managing separate per-connection budgets without an explicit allocation mechanism.

### 6.2. Issuing grants based on load

For example, the allocator can reduce request counts when the queue grows:

~~~java
Mono<LeaseBudget> allocate(ConnectionIdentity connection) {
    return loadMonitor.currentSnapshot()
            .flatMap(load -> {
                int base = connectionQuota(connection);

                int allowed;
                if (load.queueDepth() > 5_000
                        || load.cpuPercent() > 90) {
                    allowed = 0;
                } else if (load.queueDepth() > 2_000
                        || load.cpuPercent() > 75) {
                    allowed = Math.max(1, base / 4);
                } else {
                    allowed = base;
                }

                if (allowed == 0) {
                    return Mono.empty();
                }

                return Mono.just(new LeaseBudget(
                        Duration.ofSeconds(5),
                        allowed));
            });
}
~~~

The thresholds in this example are purely illustrative and must be calibrated through load testing and system SLOs. When the allocator emits no new grant, the requester has no permission to initiate new requests until receiving the next valid lease. The application should have a recovery mechanism to issue new leases when load drops.

### 6.3. Enabling leasing on the requester

The requester must participate in the leasing mechanism and obey grants sent by the responder. With rsocket-java, configure leasing on RSocketConnector using the API of the version in use. Once leasing is enabled, do not send requests exceeding remaining credits or after TTL expiration.

The client-side configuration flow looks like:

~~~text
RSocketConnector builder
    -> enable lease handling
    -> connect transport
    -> receive and track LEASE frames
    -> initiate requests only while a valid grant remains
~~~

Method names and overloads for enabling lease handling may vary between rsocket-java versions. Check the exact API for your dependency; do not replace it with a custom client counter assuming it stays synchronized with protocol leases.

## 7. Per-connection protection limits in Spring RSocket

Spring RSocket provides handlers such as **@MessageMapping**, yet leasing belongs to the RSocket protocol layer. Having a handler return **Mono** or **Flux** does not automatically enable leasing. You must configure the RSocket server/connector to exchange lease frames at the protocol layer.

In a Spring Boot application, responsibilities can be organized as follows:

| Component | Responsibility |
|---|---|
| Authentication/security | Verify credentials and build connection identity |
| Connection registry | Track connection ID, Principal, and tenant |
| Global quota manager | Maintain total budget per service, tenant, or user |
| Per-connection lease allocator | Divide budget into TTL and request count per connection |
| RSocket server lease configuration | Emit LEASE frames on the corresponding connection |
| Request handler | Verify business authorization and process requests |
| Concurrency limiter | Limit number of running tasks |
| Stream flow control | Regulate payloads in request-stream/channel |

### 7.1. Do not keep tenant-wide quotas only inside a single connection's handler

Suppose a tenant has 10 connections to the same service. If each handler or connection keeps its own counter of 100 requests, the tenant can generate 1,000 requests total within the same time scope.

Per-tenant quotas must reside in a component sharing state across connections, or be pre-allocated into shares that do not exceed the total budget. The lease allocator issues grants only within the budget slice allocated to that connection.

### 7.2. Long-lived request-streams

A request-stream consumes one initiation credit when opened. Afterward, the stream can emit many payloads and outlive the initial lease's TTL.

Therefore, if the server needs to limit concurrent streams, it needs a stream registry or concurrency limiter. For example:

~~~java
return streamConcurrencyLimiter.acquire(principal.getName())
        .flatMapMany(permit ->
                telemetryService.streamFor(principal.getName())
                        .doFinally(signal -> permit.release()));
~~~

This is illustrative code for an application-layer admission permit. The permit must be released when the stream completes, errors, or is canceled. Do not treat the lease's request budget as the count of open streams.

## 8. Handling lease exhaustion or expiration

A requester can encounter these situations:

- Has not received the first lease yet.
- Has exhausted allowed requests.
- Current grant's TTL has expired.
- Connection disconnected before receiving the next grant.
- Responder temporarily stops issuing new grants due to overload.

The application must define appropriate behavior:

1. Never initiate new requests without valid lease permission.
2. Wait for a new grant or report a temporary status to the calling layer.
3. Apply a timeout to lease wait time so callers do not wait indefinitely.
4. Apply retries with backoff and jitter when business logic permits.
5. Do not create continuous reconnect loops just to obtain a new lease.

Lease expiration does not automatically mean active requests are canceled. Already initiated interactions still require their own timeouts, cancellation, and resource management.

### 8.1. Retries and idempotency

If a client cannot send a request because the lease ran out, the request was never initiated on that connection. When a new grant arrives, the client can retry according to policy.

If the connection drops after a request has been sent, the client may not know whether the server processed it. This is a scenario where retrying risks duplicating operations. For data-creation or payment commands, use idempotency keys and server-side deduplication.

Do not retry continuously as soon as a lease-exhaustion signal arrives. Backoff avoids adding extra pressure precisely when the server is reducing admission.

## 9. Common design mistakes

### Thinking leases are user-wide quotas

A lease protects only the connection to which the grant was issued. One user opening multiple connections can hold multiple grants. Coordinate with identity-based quotas.

### Treating allowed requests as concurrent request limits

This is the number of requests initiated within a grant, not the cap on simultaneously running requests. Use a separate concurrency limiter.

### Treating TTL as a stream timeout

TTL expiration only blocks new requests using the old grant. Opened streams need their own timeouts and cancellation.

### Using leases instead of REQUEST_N

Leases do not regulate the number of payloads in a stream. Use Reactive Streams demand and RSocket flow control.

### Using leases instead of byte quotas

One request may transfer very few or very many bytes. Set max message size and byte rate limiters if bandwidth protection is needed.

### Issuing the same large grant to every connection

Multiple connections will stack budgets and can exceed service capacity. Issue grants from a global/tenant quota manager.

### Failing to bind grants to authenticated identity

If quotas apply per tenant or user, the server must authenticate the connection first and map the Principal to the quota policy. Never trust self-declared tenant IDs from clients.

### Failing to monitor lease grants and rejected requests

Without measuring issued grants, remaining credits, blocked requests, and load at grant time, it is hard to tell whether leasing is protecting the service or unnecessarily degrading throughput.

## 10. Observing and testing leasing

Collect metrics both per connection and across broader quota scopes:

| Metric | Meaning |
|---|---|
| Active RSocket connections | Number of active connections |
| Lease grants issued | Number of grants issued |
| Allowed requests per grant | Request budget of each grant |
| Lease TTL | Grant validity duration |
| Lease budget remaining | Remaining credits if exposed by the library |
| Requests admitted | Number of successfully initiated requests |
| Requests blocked by lease | Number of requests blocked or forced to wait due to leases |
| Active streams/channels | Number of long-lived interactions currently open |
| Per-tenant aggregate grants | Total grants allocated to a tenant |
| Queue depth and CPU | Load signals used to decide grants |

Avoid using high-cardinality connection IDs or user IDs as unbounded metric labels, as this can cause high cardinality. Use controlled logging or tracing to investigate individual connections.

### 10.1. Test scenarios

1. Connect a requester with leasing enabled and verify the responder sends a grant.
2. Send requests until allowed requests are exhausted; verify new requests must wait for a new grant.
3. Let TTL expire while request budget still remains; verify the old grant cannot be used to initiate new requests.
4. Open multiple request-streams on one connection; verify they share the connection's request budget.
5. Open multiple connections for the same Principal; verify global/tenant quotas are not multiplied beyond policy.
6. Keep a stream active across TTL expiration; verify lease expiry is not mistaken for a stream timeout.
7. Close the connection and reconnect; verify the new connection receives grants under the new policy.
8. Pause issuing grants when the service is overloaded; verify the requester waits or reports errors in a controlled manner.
9. Test retries of operations with side effects using an idempotency key.

## 11. Implementation checklist

Before enabling leasing in production, verify:

1. Both requester and responder support leasing and negotiate properly in SETUP.
2. Lease grants are sent on the right RSocket connection.
3. TTL and allowed requests are chosen based on real capacity.
4. All initiating request types obey leases.
5. Multiple routes multiplexed on the same connection share the connection's lease budget.
6. Multiple connections are throttled by user/tenant/service quotas when needed.
7. Concurrency limits exist for active requests and long-lived streams.
8. Separate flow control exists for request-stream and request-channel payloads.
9. Max message size and byte quotas exist if memory/bandwidth protection is required.
10. Lease expiry is not misused as a request timeout.
11. Retries use backoff and idempotency for operations with side effects.
12. Metrics exist for grants, blocked requests, connections, and system load.

## 12. Summary

Leasing lets a responder grant an allowance of request initiations within a TTL to a requester on a single RSocket connection. Request-response, fire-and-forget, request-stream, and request-channel interactions consume credits when initiated; subsequent stream payloads and REQUEST_N are not new request initiations.

Connection scope is the core boundary of leasing. Multiple connections from the same user or tenant can receive multiple grants, so broader quotas must be managed by a shared component and allocated down to individual connections. Combining leasing with concurrency limits, Reactive Streams demand, byte quotas, timeouts, and observability protects both request admission capacity and actual processing resources.
