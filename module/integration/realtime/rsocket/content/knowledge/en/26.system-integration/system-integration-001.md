# Choosing RSocket Boundaries in a Multi-Service Architecture

In a multi-service architecture, RSocket fits boundaries that require real-time communication, bidirectional interaction, or streaming data with backpressure. However, you should not choose RSocket simply because a system uses Spring Boot or because an interaction has high frequency. Service boundaries must first reflect business and data ownership; only then should you choose the protocol that matches requirements for latency, streaming, message durability, resilience, and operations.

RSocket provides request-response, fire-and-forget, request-stream, and request-channel over a connection that can multiplex many streams. This is useful for real-time interactions between services, but RSocket does not automatically turn a request into a durable message, provide cross-service transactions, or replace an event broker when storage, replay, or independent consumers are needed. Good designs often combine RSocket with HTTP/gRPC and message brokers, placing each technology at the boundary where it works best.

## 1. Start from Business Boundaries, Not the Protocol

A service should own a clear business capability, along with the data and rules over which it has authority. Other services interact through a public contract instead of directly accessing the database or depending on internal classes.

For example, in a device management system:

- **Device Service** owns device registration, state, and control commands.
- **Telemetry Service** owns measurement data, time windows, and telemetry streams.
- **Alert Service** owns alert rules and alert state.
- **Notification Service** owns sending emails, push notifications, or real-time notifications.
- **Identity Service** issues identity and access permissions.

Device Service can expose status-read routes and control routes. Telemetry Service can provide data streams. Alert Service consumes device events to evaluate alerts. Each service retains ownership of its own data; communicating over RSocket does not mean services may share repositories or database schemas.

```mermaid
flowchart LR
    App[Mobile / Web Client] --> Gateway[Realtime Gateway]
    Gateway --> Device[Device Service]
    Gateway --> Telemetry[Telemetry Service]
    Device -->|Device events| Broker[(Event Broker)]
    Telemetry -->|Telemetry events| Broker
    Broker --> Alert[Alert Service]
    Alert -->|Alert command / stream| Notify[Notification Service]
    Identity[Identity Service] -. identity and policy .-> Gateway
    Identity -. identity and policy .-> Device
```

The diagram illustrates logical boundaries. Each connection path can use RSocket, HTTP/gRPC, or a broker depending on semantics; not every arrow has to use the same protocol.

## 2. Questions to Answer Before Choosing RSocket

Identify the interaction requirements before choosing a technology:

| Question | Design Implication |
|---|---|
| Is an immediate response needed within the same interaction? | Request-response or an RPC protocol may fit |
| Is data emitted continuously? | Request-stream may fit |
| Do both sides send data within one session? | Request-channel may fit |
| Does the caller need to send without waiting for a response? | Fire-and-forget only fits when synchronous result confirmation is not required |
| Must messages be stored when a consumer is offline? | A broker or durable store is required; do not rely on a single RSocket connection |
| Does the consumer need to replay from an offset? | An event log/checkpoint or a broker supporting retention/replay is required |
| How many concurrent callers and streams are expected? | Connection count, multiplexing, quotas, backpressure, and buffers must be sized |
| Do clients outside the internal network need access? | WebSocket, gateway, TLS, auth, and network policies must be considered |
| Can the team operate long-lived connections? | Readiness, reconnect, keepalive, metrics, and graceful shutdown are needed |

If it is unclear whether messages must be stored and processed while the receiver is offline, clarify the durability requirement first. This is usually a more important architectural decision than choosing between TCP and WebSocket.

## 3. When Is RSocket the Right Choice?

RSocket is usually worth considering when one or more of the following characteristics hold:

- A service needs to continuously stream data to a client or another service.
- Both sides need to exchange multiple payloads within the same interaction, such as commands and continuous responses.
- Multiple streams can share a single connection and require multiplexing.
- The consumer needs backpressure to regulate how many payloads it receives.
- The interaction requires low latency and can maintain long-lived connections.
- Both sides can implement the same RSocket contract and manage connection lifecycles.

Suitable examples include Telemetry Service streaming sensor data to Realtime Gateway; Device Service streaming control progress updates; or a bidirectional device control session that needs to receive commands and send telemetry within the same interaction.

RSocket is not automatically faster than every other protocol. Actual performance depends on payload, codec, message size, stream count, network, runtime, TLS, schedulers, and implementation details. Benchmark with realistic workloads instead of choosing solely based on labels like “reactive” or “low latency”.

## 4. Comparing RSocket with HTTP/gRPC and Message Brokers

These technologies solve different needs and can coexist:

| Criterion | RSocket | HTTP/REST or gRPC | Message Broker |
|---|---|---|---|
| Request-response | Yes | Yes | Can be simulated via request/reply, though not always necessary |
| Server stream | Request-stream | gRPC streaming; HTTP streaming depending on stack | Consumer receives messages continuously |
| Bidirectional in one interaction | Request-channel | gRPC bidirectional streaming | Bidirectional flows are usually independent channels/topics |
| Fire-and-forget | Dedicated interaction | Can return `202 Accepted` or not wait for result by design | Publish message |
| Flow control | Reactive Streams demand within an interaction | Depends on protocol and client/server API | Prefetch, credits, or consumer flow control depending on broker |
| Message storage and replay | Does not provide a durable log by itself | Does not provide a durable log by itself | Often a core capability |
| Offline consumer | Requires application recovery or another data source | Caller must retry/re-query | Can retain messages per retention and subscription policy |
| Connection | Typically long-lived, multiplexed connections | HTTP request/response; HTTP/2 can multiplex | Producers/consumers connect to the broker |
| Best fit | Real-time interactions and interactive streams | Ubiquitous APIs, broad integration, synchronous RPC | Events/tasks needing durability, replay, and producer-consumer decoupling |

Do not treat this table as a ranking. For instance, gRPC bidirectional streaming also fits two-way streams; HTTP/2 has multiplexing; brokers can support low latency. Choose based on contract, client ecosystem, operational requirements, and required guarantees.

## 5. Choosing an Interaction Model by Business Semantics

An RSocket route must have a contract that clearly defines the interaction type. Do not let the same route arbitrarily change semantics without the caller knowing.

| Interaction | Use when | Example routes |
|---|---|---|
| Request-response | One request needs at most one result | `devices.status`, `orders.quote` |
| Fire-and-forget | The caller sends a message and needs no response payload | `telemetry.ingest` for best-effort data |
| Request-stream | One request opens a multi-element result stream from the server | `telemetry.watch`, `orders.track` |
| Request-channel | Both sides send/receive multiple payloads in one interaction | `devices.control-session`, `collaboration.sync` |

The choice should be based on semantics, not raw byte count alone. A large file should not necessarily be sent as a request-stream of arbitrary payloads; it is usually better split into business chunks with sequence numbers, checksums, and a transfer ID. A command requiring commit confirmation should not be turned into fire-and-forget just to reduce latency.

## 6. Request-Response for Queries and Commands with Results

Request-response fits when the caller needs a clear result for an operation. For example, Gateway queries Device Service for device status:

```java
Mono<DeviceStatus> status = requester
    .route("devices.status")
    .data(new DeviceQuery(deviceId))
    .retrieveMono(DeviceStatus.class);
```

The receiving service validates authorization, reads the data it owns, and returns a DTO. The caller can apply timeouts and handle errors according to the contract.

For commands with side effects, the response should at least distinguish whether the command was accepted, completed, or rejected. For long-running work, return an `operationId` so the caller can query status rather than keeping the request open too long.

A timeout does not prove the command was not executed. If the server commits and the response is lost, a retry may duplicate side effects. Use a stable idempotency key and operation state so the caller can safely retry or look up status.

## 7. Request-Stream for Real-Time Data

Request-stream fits when the caller opens a subscription and the server emits multiple payloads:

```java
Flux<TelemetryPoint> telemetry = requester
    .route("telemetry.watch")
    .data(new TelemetryQuery(deviceId, Duration.ofSeconds(1)))
    .retrieveFlux(TelemetryPoint.class);
```

The server can emit new data over time. Demand from the consumer regulates how many payloads are emitted; when the client processes slowly, the pipeline can slow down or stop requesting more items.

Clearly define:

- How long the subscription lasts and who is authorized to open it.
- Whether there is a limit on streams per caller/tenant.
- Whether events missed during disconnect are replayed or only latest data is sent.
- Which cursor/checkpoint is used if business resume is required.
- When data arrives faster than the consumer, whether the system buffers, drops, coalesces, or rejects by policy.
- How the client cancels and how the server releases resources.

If data must be stored so offline consumers can receive it later, use an event log/broker or business storage as the replay source. A `Flux` living on a connection does not automatically become a durable subscription.

## 8. Request-Channel for Bidirectional Interaction

Request-channel fits when both client and server need to send sequences of payloads in the same interaction. For example, a device control session: the client sends commands or configuration changes, and the server sends telemetry and acknowledgements.

```java
Flux<ControlReply> replies = requester
    .route("devices.control-session")
    .data(commands)
    .retrieveFlux(ControlReply.class);
```

On the server side, the handler can accept `Flux<ControlCommand>` and return `Flux<ControlReply>`. You need to define sequence numbers, command IDs, acknowledgements, per-command permissions, and behavior when either side completes or cancels.

Request-channel does not automatically provide durability for sent messages. If the client needs to recover unacknowledged commands after a session loss, store them in a durable outbox and resend them with the same command ID/idempotency key when creating a new channel. The server should deduplicate and return the stored result.

## 9. Fire-and-Forget Only for Messages Requiring No Confirmation

Fire-and-forget is useful when the caller does not need a response payload per message, such as best-effort telemetry or non-critical update signals. However, the name does not mean the message is durably recorded or guaranteed to be processed after connection loss.

```java
Mono<Void> sent = requester
    .route("telemetry.ingest")
    .data(point)
    .send();
```

The publisher completes according to the requester's send semantics; it is not proof that the data was committed to a database or that downstream consumers finished processing it. If the caller needs confirmation that the server accepted it, use request-response and return `Accepted`/`operationId`. If the message must survive receiver downtime, use a broker or durable inbox/outbox.

Do not use fire-and-forget for payments, order creation, permission updates, or safety-critical device commands without separate durable acceptance and reconciliation.

## 10. Choosing TCP or WebSocket Transport

RSocket can run over TCP or WebSocket. Transport does not change the business meaning of a route, but it affects how the service is exposed and operated.

| Criterion | TCP | WebSocket |
|---|---|---|
| Environment | Service-to-service communication in networks allowing TCP ports | Browsers, networks allowing only HTTP(S), gateways/proxies supporting WebSocket |
| Client | Java/services or clients with RSocket TCP | Browsers and clients supporting WebSocket |
| Network path | Requires firewalls, load balancers, and service discovery supporting TCP | Requires proxies/load balancers supporting WebSocket upgrade and appropriate timeouts |
| TLS | Secure transport/TLS can be used per implementation | Usually uses `wss://` over untrusted networks |
| Operations | Monitor TCP connections and idle timeouts | Monitor upgrades, proxy idle timeouts, and sticky/session routing if needed |

If only internal services communicate with each other and the network platform supports TCP, TCP is usually the simpler choice. If browsers need to connect directly or the system only exposes HTTP(S), WebSocket may fit better. A gateway can still terminate WebSocket and call internal RSocket TCP.

## 11. One Service or One Connection per Service?

RSocket supports multiplexing multiple streams over one connection. For outbound service calls, it is usually best to manage a small connection pool or a connection lifecycle owner per remote service/identity/configuration, and reuse it across multiple requests.

Do not open a new connection for every request unless there is a specific isolation requirement. Doing so increases handshakes, sockets, event loop registrations, and server load. Conversely, do not use a single connection for all downstream calls if services have different identity, timeout, security, or failure isolation requirements.

When deciding connection scope, consider:

- Remote service and target endpoint/cluster.
- Principal/service identity used in setup.
- Credentials and rotation schedule.
- Timeout, keepalive, and resume policies.
- Stream count limits and caller load level.
- Failure domain: should a single failed connection affect every feature?
- Lifecycle during deployment, draining, and shutdown.

A multiplexed connection reduces overhead but introduces shared resources. Per-route/per-tenant quotas and bulkheads are needed so a slow stream or overloaded caller does not exhaust the connection's capacity.

## 12. Fan-Out to Multiple Services

A gateway may need to aggregate data from multiple services—for instance, a device screen needing current status, latest telemetry, and active alerts. Services can be called in parallel and aggregated:

```java
Mono<DeviceOverview> overview(String deviceId) {
    Mono<DeviceStatus> status = deviceClient.status(deviceId);
    Mono<TelemetrySummary> telemetry = telemetryClient.latest(deviceId);
    Mono<List<AlertSummary>> alerts = alertClient.activeFor(deviceId)
        .collectList();

    return Mono.zip(status, telemetry, alerts)
        .map(tuple -> new DeviceOverview(
            tuple.getT1(), tuple.getT2(), tuple.getT3()));
}
```

`Mono.zip` waits for all sources to complete. If one dependency errors, the combined result may also error; if one source completes empty, you must define how missing data is represented. In practice, set individual timeouts, limit concurrency, and decide which sources are required and which can degrade gracefully.

Do not perform unbounded fan-out to hundreds of services or thousands of resources. If calling across many items, use `flatMap` with bounded concurrency and set an overall deadline. For data that does not need to be instantaneous, consider an asynchronously updated projection/read model to avoid per-request fan-out.

## 13. Synchronous Requests and Asynchronous Events

Not every service-to-service interaction needs a real-time connection. You can separate them as follows:

- **Synchronous query:** the caller needs an immediate result; RSocket request-response, HTTP, or gRPC can be used.
- **Real-time subscription:** the caller needs continuous data; RSocket request-stream or a broker subscription can be used depending on durability requirements.
- **Command requiring a result:** request-response returns acceptance/operation ID or the final result.
- **Durable command:** write the command to a broker/outbox so it is processed even if the consumer is temporarily offline.
- **Domain event:** publish to a broker so multiple independent consumers process it under their own lifecycles.

RSocket and a broker complement each other: a service uses RSocket for direct interaction with the gateway; when business state commits, the service writes an outbox event and the broker distributes it to Alert/Notification/Analytics. This separates the real-time request path from the durable event path.

```mermaid
flowchart TD
    C[Realtime Gateway] -->|RSocket request-response| D[Device Service]
    D --> DB[(Device Database)]
    D -->|same transaction| O[(Outbox)]
    O --> P[Outbox Publisher]
    P --> B[(Durable Broker)]
    B --> A[Alert Service]
    B --> N[Notification Service]
    B --> X[Analytics Service]
```

The outbox publisher may replay events after failures, so consumers still need idempotency/deduplication. Using RSocket for requests does not replace business transactions and the outbox.

## 14. Avoiding Distributed Transactions Across Services

An RSocket request can call multiple services, yet it does not create an ACID transaction across all of them. If Device Service has committed a command and Notification Service then fails, the caller cannot roll back Device Service's database merely by closing the stream.

For multi-step workflows, design a saga or workflow:

1. Each service commits changes in the database it owns.
2. The service emits a domain event or returns operation state.
3. The orchestrator/participant tracks progress and triggers the next step.
4. If a later step fails, run compensating actions where business rules permit.
5. Persist operation state so execution can resume after restarts.

RSocket can transport commands, responses, or real-time saga progress. A broker/outbox fits events that must be stored and replayed. Do not assume that keeping a request-response open throughout a long workflow provides higher reliability.

## 15. Error Management and Failure Isolation

When a downstream service is slow or disconnected, the caller must limit the blast radius:

- Per-route connection and request timeouts.
- Retries only for transient errors and safe/idempotent operations.
- Idempotency keys for commands with side effects.
- Circuit breakers to avoid repeatedly calling a failing dependency.
- Bulkheads or quotas to cap concurrent streams/requests.
- Fallbacks only when meaningful to the business; do not return fake data that the caller mistakes for real data.
- Cancel subscriptions and release resources when the caller leaves.
- Distinguish a single-stream error from a connection-wide failure.

For long-lived request-streams, define reconnect and business resume rules in case events are missed while offline. For request-channel, persist outbox/inbox records if both sides must recover unacknowledged messages. For fire-and-forget, monitor server-side acceptance and do not assume the caller will know if a message was rejected.

## 16. Security and Trust Boundaries

In a multi-service system, not every service is permitted to call every route. Design permissions by service identity, user identity, and interaction type:

- Authenticate services at connection setup where appropriate.
- Propagate user context per request if a gateway acts on behalf of many users.
- Authorize by route and interaction type.
- Enforce tenant/resource ownership checks inside the service that owns the data.
- Use TLS on untrusted networks and protect credentials/metadata.
- Enforce limits on payload size, metadata size, stream count, and request rate.
- Do not trust a tenant ID or role simply because the client sent it in metadata.

The gateway should not be the sole authorization decision point for every resource. The resource-owning service must enforce authorization at its domain boundary to protect data even if another caller bypasses the gateway.

## 17. Service Discovery, Load Balancing, and Connection Lifecycle

Long-lived connections change how load balancing behaves. A load balancer typically selects a backend when the connection opens; subsequent streams on that connection continue going to the chosen backend. This can cause uneven load distribution if some clients hold connections longer or open more streams than others.

Consider:

- Using stable DNS/service discovery rather than hardcoded pod IPs.
- Verifying that the load balancer properly supports TCP or WebSocket.
- Setting idle timeouts larger than the keepalive interval and stream characteristics.
- Using readiness probes to stop accepting new connections before shutdown.
- Draining active requests/streams within a bounded grace period.
- Reconnecting with jitter and backoff to prevent a thundering herd when many clients disconnect together.
- If session resumption across replicas is needed, ensuring nodes have appropriate session state/buffers or sticky routing per implementation.
- Business resume via cursors when the protocol session is no longer available.

Do not assume a DNS change will migrate an already-open TCP connection to a new pod. Clients must detect closed connections and establish new ones according to lifecycle policy.

## 18. Contracts, Versioning, and Compatibility

Routes, DTOs, MIME types, and metadata form the contract between services. Manage them like APIs:

- Name routes clearly after capabilities and actions.
- Use dedicated request/response DTOs; do not share database entities.
- Add optional fields in a backward-compatible way; define defaults and units.
- Do not change the meaning of an existing field without versioning.
- Version routes or MIME types on breaking schema changes.
- Define semantics for empty, not-found, denied, accepted, and failed.
- Cap payload/metadata sizes and check version during setup if needed.
- Maintain contract tests between client/server and test rolling deployments.

Do not let consumer services depend directly on the producer's internal Java packages. Sharing a DTO artifact can be convenient but easily creates version coupling; prefer independent contracts and wire-compatibility checks.

## 19. Cross-Service Observability

A real-time request may traverse Gateway, Device Service, and Telemetry Service. Traces must be linked across connections and streams:

- Propagate trace ID/correlation ID via metadata according to contract.
- Log route, interaction type, target service, and outcome.
- Measure connection count, stream count, request rate, and p50/p95/p99 latency.
- Monitor backpressure, payload size, buffers, queues, and cancellations.
- Track reconnects, resume successes/failures, and business replays.
- Monitor auth failures, timeouts, circuit breakers, and downstream saturation.
- Never log access tokens, secrets, or sensitive payloads.

For long-lived streams, avoid creating one giant span lasting hours if the tracing backend is ill-suited for it. Use a span for stream establishment, metrics for lifetime/throughput, and spans/events per batch or significant message.

## 20. Decision Matrix for Service Boundaries

| Scenario | Typical Fit | Rationale and Notes |
|---|---|---|
| Gateway needs current state from a service | RSocket request-response or HTTP/gRPC | Choose by ecosystem, latency, contract, and operations |
| Gateway needs continuous telemetry | RSocket request-stream or broker subscription | RSocket for real-time interaction; broker if durable replay/independent consumers are needed |
| Device and server exchange continuously in both directions | RSocket request-channel | Requires sequencing, auth, backpressure, and business recovery |
| Sending business events that must be stored while consumer is offline | Durable broker + outbox | Do not rely on fire-and-forget over a connection |
| Calling public APIs from external partners | HTTP/REST or gRPC depending on partner | Ecosystem and interoperability usually outweigh multiplexing |
| Sending best-effort telemetry with no response needed | RSocket fire-and-forget or UDP/collector as required | Must tolerate data loss and emit metrics; never use for critical commands |
| Fan-out reads across multiple services | Gateway aggregation or read model | Bound concurrency/deadlines; consider projections if data need not be instantaneous |
| Multi-step workflow with compensation | Saga/workflow + broker; RSocket for real-time progress | No distributed transaction exists merely by using a single request |

The matrix is a starting point. Confirm delivery semantics, security, client support, operational capacity, and actual load before finalizing.

## 21. Anti-Patterns to Avoid

- Using RSocket for every interaction just to standardize on one protocol.
- Splitting services too finely and creating long synchronous request chains across many hops.
- Querying another service's database directly.
- Using fire-and-forget for commands that require confirmation or durable storage.
- Using an RSocket stream instead of an event log when replay is needed hours or days later.
- Opening a new connection per request without managing lifecycles.
- Sharing a single connection across all identities despite differing security contexts.
- Unbounded fan-out or keeping infinite streams without quotas.
- Treating `REQUEST_N` as a byte limit or business acknowledgement.
- Retrying commands with side effects without idempotency.
- Holding a request open for a long saga instead of persisting operation state.
- Letting Gateway make all resource permission decisions and skipping authorization in the data-owning service.
- Lacking contract versioning or skipping rolling upgrade tests.

## 22. Process for Selecting and Implementing Boundaries

1. Identify which service owns which capabilities and data.
2. Define the contract: routes, request/response DTOs, metadata, and errors.
3. Determine semantics: whether a response, stream, channel, or durable event is needed.
4. Choose RSocket, HTTP/gRPC, or a broker based on client requirements, latency, flow control, and durability.
5. Choose TCP/WebSocket based on network path and client platform.
6. Define authentication, authority, tenant/resource ownership, and TLS.
7. Set timeouts, quotas, backpressure, payload limits, retries, and idempotency.
8. Design discovery, connection lifecycle, readiness, draining, and reconnect.
9. Add safe cross-service traces, metrics, and logs.
10. Benchmark and test network failures, slow downstreams, offline consumers, replay, and rolling deployments.

## 23. Design Rules

1. Choose boundaries by capability and data ownership, then choose the protocol.
2. Use RSocket for real-time interactions, streams, or channels when both sides control the contract and lifecycle.
3. Use HTTP/gRPC when ubiquitous RPC APIs or a broad client ecosystem are needed.
4. Use a broker/outbox for events/commands requiring durable acceptance, retention, replay, or independent consumers.
5. Choose the interaction model by business semantics; do not use fire-and-forget for commands requiring confirmation.
6. Do not treat an RSocket connection, stream, or backpressure as a durable message queue or transaction.
7. Manage connections per remote service/identity and reuse them with bounds.
8. Design idempotency, checkpoints, and business resume for commands/streams that need recovery.
9. Protect every route and resource at the service that owns the data.
10. Operate with timeouts, quotas, observability, reconnects, draining, and contract compatibility.

RSocket delivers the clearest value where a service boundary needs interactive real-time exchange, especially streams and bidirectional channels. Architectures still need brokers for durable events, HTTP/gRPC for appropriate APIs, and business mechanisms such as idempotency, checkpoints, sagas, and authorization. Choosing the right boundaries and semantics first keeps systems from over-coupling to a protocol while preserving resilience and scalability as the number of services grows.