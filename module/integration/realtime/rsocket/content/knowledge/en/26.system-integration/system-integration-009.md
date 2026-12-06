# Choosing a Protocol by Real-Time Needs, Durability, and Ecosystem

No single protocol fits every real-time connection. A collaborative UI needs two-way communication and fast responses; a payment system needs durable event storage and reconciliation; a sensor network needs a lightweight protocol for resource-constrained devices; an external partner may support only webhooks or HTTP APIs. Selecting a protocol solely by latency overlooks critical requirements such as replay, processing acknowledgements, interoperability, and operational cost.

Within the `INTEGRATION_REALTIME_RSOCKET` module, RSocket is one option for reactive bidirectional communication between client and server over TCP or WebSocket. This article places RSocket alongside WebSocket, SSE, HTTP/webhooks, gRPC, Kafka, AMQP, and MQTT to clarify each technology's role, when to combine them, and how to decide based on real requirements.

## 1. Start from Business Requirements

Before picking a protocol, describe the data flow through concrete questions:

1. **Who sends to whom?** Does one client call one server, does a server push to many clients, or do many producers send into a consuming system?
2. **Is two-way communication required?** Does the client only receive updates, only send commands, or continuously send and receive?
3. **What is the target latency?** Do you need interactive responses in tens of milliseconds, updates in a few seconds, or background processing in minutes?
4. **Is data loss acceptable?** Can a telemetry sample be dropped, or must a business command be persisted and processed?
5. **Is replay needed?** Does a reconnecting client need to read events missed while offline?
6. **Do you need fan-out or competing consumers?** Does every subscriber get a copy, or do workers split the processing load?
7. **Who controls both ends?** Are both services managed by your organization, or is one end a browser, IoT device, or external partner?
8. **What is the existing ecosystem?** What languages, brokers, gateways, tracing, schema registries, operations tooling, and team expertise are already supported?

A protocol may answer some questions well without answering all of them. For instance, RSocket provides request-response, streams, channels, and flow control, yet does not provide a durable event log so a client offline for hours can replay history. Kafka offers retention and replay, yet is not a direct drop-in replacement for an interactive request-response call to a service.

## 2. Distinguishing Application Protocols, Transports, and Brokers

Technologies that are often compared operate at different layers:

| Layer | Examples | Primary responsibility |
|---|---|---|
| Interaction protocol | RSocket, gRPC | Defines how two applications exchange requests, responses, streams, and flow control. |
| Transport/framing | TCP, WebSocket, HTTP/2 | Moves bytes across the network and manages lower-level connections/framing. |
| Event-driven web protocol | SSE, webhooks | Pushes updates from server to client or delivers notifications to an HTTP endpoint. |
| Message broker/protocol | Kafka, AMQP, MQTT | Accepts, routes, retains, or distributes messages between producers and consumers. |

WebSocket is primarily a bidirectional transport; it does not inherently define business routes, retries, replay, or processing acknowledgements. RSocket can run over WebSocket while adding interaction models, stream IDs, demand, and cancellation. Kafka and RabbitMQ are broker platforms that retain/route messages according to configuration; MQTT is a publish/subscribe protocol typically used via a broker for IoT devices and networks.

Do not compare technologies purely by protocol name. Compare at the right layer against the contract the application needs.

## 3. RSocket: Reactive Bidirectional Communication Between Applications

RSocket fits when both ends need a richer interaction protocol than raw WebSocket, especially in Java/Spring systems or with clients that support RSocket.

RSocket has four interaction models:

| Model | Data flow | Typical use cases |
|---|---|---|
| Request-Response | One request, at most one response | Reading status, checking permissions, querying a single result. |
| Fire-and-Forget | One-way, no response payload | Sending best-effort telemetry or signals. |
| Request-Stream | One initial request, many responses | Watching sensor values or state changes. |
| Request-Channel | Multiple payloads in both directions | Control sessions, collaboration, or continuous interaction. |

Strengths:

- Demand-based flow control/backpressure, letting consumers regulate how many payloads they receive.
- Stream-level cancellation to stop work that is no longer needed.
- Metadata and routing supporting handler integration per application contracts.
- Runs over TCP or WebSocket, fitting both service-to-service calls and browser clients using RSocket JS.
- Resume can recover a logical connection after brief interruptions while session state and buffers remain valid.

Limitations to understand:

- RSocket does not maintain a durable business event log and does not replace a broker.
- The resume buffer holds unacknowledged frames within a recovery window; it is not a replay store for long-term offline clients.
- Fire-and-Forget provides no business acknowledgement that the server committed side effects.
- Both sides must support RSocket and agree on serialization, metadata, authentication, and versioning.
- For browsers, you must also handle WSS, Origin checks, proxy Upgrades, CSP, and Browser WebSocket API limitations.

Choose RSocket when you need real-time interactions with streams/channels and backpressure between applications whose contracts you control. When the primary requirement is storing events for consumers to read hours or days later, add a broker or event store.

## 4. WebSocket: Flexible Bidirectional Channel

WebSocket provides a long-lived bidirectional connection between browsers/native clients and servers. It suits applications needing fast pushes that want to define their own message format or already use an existing WebSocket ecosystem.

Advantages:

- Native browser support via the WebSocket API.
- Full-duplex connection over a single socket.
- Can carry JSON, binary frames, or another application protocol.
- Traverses HTTP infrastructure easily when proxies support Upgrade.

Limitations:

- WebSocket does not define request-response, request-channel, routing, demand, or business acknowledgements by itself.
- No built-in durable replay/history.
- Applications must build their own message IDs, correlation, sequencing, retries, deduplication, and schema evolution.
- The Browser WebSocket API does not provide custom Authorization handshake headers or a demand-based receive API.

If simple raw push/pull suffices, WebSocket may be enough. If standardized flow control and interaction models are needed, running RSocket over WebSocket reduces the amount of custom application-layer protocol code you have to build. Both options still require handling authentication, Origin checks, buffering, heartbeats, and reconnects.

## 5. Server-Sent Events: One-Way Updates to Browsers

SSE uses HTTP for the server to stream text-based events to a browser. It is a straightforward choice when the browser only needs updates from the server; the client sends commands via separate HTTP requests.

Advantages:

- Built on HTTP and works well across many common proxies/CDNs.
- Browsers have the built-in `EventSource` API with basic automatic reconnection.
- Supports event `id`; browsers send `Last-Event-ID` on reconnect if the server/client path supports it.
- Fits dashboards, notification feeds, or status flowing strictly server-to-browser.

Limitations:

- The event channel is unidirectional server → client; client-to-server requires separate HTTP requests.
- Standard EventSource primarily receives text; binary payloads require encoding or another API.
- No per-event demand/backpressure like Reactive Streams.
- Replay works only if the server retains history and implements `Last-Event-ID` logic; the header itself creates no durability.

Choose SSE when the requirement is simple server push without needing two-way exchange in the same session. If the browser must send commands continuously and receive responses within one session, WebSocket/RSocket fits better.

## 6. HTTP APIs and Webhooks: Request-Based Interaction or Notifications

### 6.1. HTTP Request-Response

HTTP APIs fit operations with clear start and end points, easy caching, straightforward observability, and universal ecosystem support. REST/JSON or other HTTP APIs are usually a strong default for queries, resource updates, and partner integrations.

HTTP does not become real-time merely by enabling keep-alive. Long polling or streaming responses can reduce update latency, yet require evaluating proxy timeouts, connection consumption, and infrastructure limits.

### 6.2. Webhooks

Webhooks deliver notifications from one system to another system's HTTP endpoint. They fit asynchronous partner integrations, such as a payment provider reporting transaction status.

Webhooks typically have these characteristics:

- Producer sends an HTTP request when an event occurs.
- Receiver returns an HTTP status confirming endpoint-level receipt.
- Provider may retry on timeouts or error statuses; retry count and intervals depend on the provider.
- Events can arrive duplicated or out of order.
- Receiver must verify signatures, guard against replay attacks, store event IDs, and process idempotently.

An HTTP `2xx` usually confirms only that the endpoint received the request per the provider's contract; it does not necessarily mean the entire business workflow finished. The receiver can store the event in an inbox/outbox, return `2xx`, and process in the background.

Choose webhooks when integrating across organizational boundaries and partners already support HTTP callbacks. Do not use webhooks as a continuous bidirectional stream.

## 7. gRPC: Schema-First RPC and Streaming Over HTTP/2

gRPC fits service-to-service communication needing strict contracts, code generation, and multi-language support. Protocol Buffers define services and messages; gRPC supports unary RPC, server streaming, client streaming, and bidirectional streaming.

Advantages:

- Schema-driven contracts and generated client/server stubs.
- HTTP/2 multiplexing and flow control for streaming.
- Built-in support for deadlines, cancellation, metadata, and status codes.
- Rich multi-language ecosystem and tooling.

Limitations:

- gRPC streams have no built-in durable history or replay after a client goes offline.
- Browsers usually need gRPC-Web or a gateway; browser bidirectional streaming is not equivalent to native gRPC in all setups.
- Requires managing schema compatibility, deadlines, load balancing, and HTTP/2 infrastructure.

Choose gRPC when your organization already uses protobuf/gRPC broadly, wants explicit RPC contracts, and has compatible clients/servers. Choose RSocket when interaction models, bidirectional channels, and reactive integration are central to the system. Both support streaming, yet neither replaces durable messaging.

## 8. Kafka: Durable Event Log and Replay

Kafka fits high-throughput event streams, multiple independent consumers, retention, and offset-based replay. Producers append events to topics/partitions; consumers read by offset and can rewind to re-read history within the retention window.

Advantages:

- Events are stored durably per replication and retention configuration.
- Consumers can replay from offsets or catch up on backlogs after downtime.
- Consumer groups distribute partitions across workers; separate consumer groups read the same event log independently.
- Strong ecosystem for stream processing, CDC, schema registries, and data integration.

Limitations:

- Kafka is not direct request-response to a service; a separate correlation topic or RPC is needed if an immediate answer is required.
- Ordering is guaranteed per partition, not automatically across an entire topic.
- Consumers may reprocess events after crashes/rebalances; side effects outside Kafka require idempotency.
- Requires operating brokers, partitions, replication, retention, ACLs, schemas, and consumer lag.

Kafka can provide exactly-once semantics within Kafka operations coordinated via transactions and idempotent producers. That does not automatically extend to exactly-once across external databases, HTTP services, or devices. For side effects outside Kafka, you still need idempotency, outbox/inbox, or appropriate transaction boundaries.

Choose Kafka when you need a durable event backbone, replay, multiple consumer groups, and stream processing. Do not pick it merely to send a small low-latency request to a single service.

## 9. AMQP/RabbitMQ: Queues, Routing, and Acknowledgements

AMQP, commonly encountered via RabbitMQ, fits message-oriented integration between services. Producers publish messages to exchanges; exchanges route them to queues; consumers receive and ack/nack based on processing outcomes.

Advantages:

- Queues and exchanges support flexible routing, fan-out, topics, and competing consumers.
- Message acknowledgements let the broker know consumers confirmed receipt/processing per configured semantics.
- Durable queues, persistent messages, publisher confirms, and dead-letter exchanges support durability and error handling.
- Fits background jobs, system integration, and workloads needing producer-consumer decoupling.

Limitations:

- Durability depends on queue/message settings, replication, confirms, and broker topology; it is not automatic merely from using AMQP.
- Messages can be redelivered after crashes or ack timeouts; consumers must be idempotent.
- Ordering and fairness depend on queues, prefetch, concurrency, and topology.
- Not a real-time bidirectional interactive protocol between one client and server like an RSocket channel.

Choose AMQP/RabbitMQ when you need queue routing, worker pools, acknowledgements, and dead-letter handling. Choose Kafka when you need an event log, retention, and multi-consumer replay; the two systems can complement each other, though their semantics differ.

## 10. MQTT: Lightweight Publish/Subscribe for IoT

MQTT is designed for devices and networks with constrained bandwidth or resources. Clients connect to a broker, publish to topics, and subscribe to topics. The broker distributes messages based on subscriptions.

MQTT has three QoS levels:

| QoS | Delivery contract at the MQTT layer | Characteristics |
|---|---|---|
| 0 | At most once | No delivery acknowledgement; messages may be lost. |
| 1 | At least once | Acknowledged; messages may be delivered more than once. |
| 2 | Exactly once within MQTT QoS 2 exchange | Multi-step handshake to avoid protocol-level duplicates. |

MQTT also provides retained messages and persistent sessions depending on broker version/configuration, helping new subscribers get the retained state or receive queued messages on reconnect. However, these features do not automatically make every business side effect exactly-once. Broker retention, session expiry, message expiry, QoS, and client storage must all be configured explicitly.

Choose MQTT for sensors, IoT devices, gateways, and unstable networks. Never treat MQTT QoS 2 as proof that a database transaction or actuator command ran only once; applications still need command IDs and idempotency.

## 11. Summary Comparison

| Technology | Bidirectional | Streaming/fan-out | Durability/replay | Browser/IoT fit | Typical best fit |
|---|---|---|---|---|---|
| RSocket | Yes, including Request-Channel | Streams/channels, flow control | Short-term resume; not a durable event log | Browsers via WebSocket; strong Java/native support | Real-time reactive app-to-app communication |
| WebSocket | Yes | Custom-built | None by default | Excellent browser support | Custom bidirectional channels |
| SSE | Client → server is not on the same event stream | Unidirectional server → browser | Replay possible if server stores event IDs | Good browser support | One-way notifications/feeds |
| HTTP API/webhook | Request-response; webhooks are one-way callbacks | Streaming depends on API | Depends on database/queue/provider retries | Very broad | Business APIs and partner integration |
| gRPC | Bidirectional streaming | Unary and streaming RPC | No built-in durable replay by default | Strong native; browser via gRPC-Web/gateway | Schema-first RPC between services |
| Kafka | Not direct bidirectional RPC | Topics, consumer groups | Event log and retention-based replay | Backend/data platforms | Event backbone and stream processing |
| AMQP/RabbitMQ | Not a direct interactive channel by default | Queues, routing, pub/sub | Queue/message durability per config | Backend integration | Work queues and message routing |
| MQTT | Bidirectional pub/sub via broker | Topic fan-out | QoS, retained/persistent sessions per config | Excellent for IoT; browser via WebSocket if broker supports it | IoT devices and networks |

Latency evaluations must be measured against real workloads and deployments. Never assign a fixed latency number to a protocol: TLS, broker topology, payload size, serialization, network hops, queue depth, and concurrency often matter more than the protocol itself.

## 12. Durability Is a Property of the Whole Architecture

A protocol may acknowledge frames or messages at one layer, yet the business needs to know whether side effects committed. Distinguish:

- **Transport delivery:** bytes/frames were sent or received by the peer per protocol semantics.
- **Broker acknowledgement:** broker or consumer confirmed the message per the broker's contract.
- **Application acceptance:** the application validated and persisted the request to take responsibility for processing it.
- **Business completion:** final side effects completed and state was saved.

These milestones are not equivalent. For example, RSocket Fire-and-Forget has no business receipt; a Kafka consumer committing an offset does not prove an external HTTP side effect executed exactly once; a webhook returning `2xx` does not prove downstream workers have finished.

For critical commands, use:

1. Stable command ID/idempotency key.
2. Unique constraints and deduplication records on the server.
3. Transactional Outbox when emitting events to a broker after a database commit.
4. Consumer inbox/dedup to handle duplicate events safely.
5. Receipts or status query endpoints so clients can reconcile outcomes.
6. Retries with backoff, jitter, and caps; keep the same command ID across all attempts.

Do not claim end-to-end exactly-once without defining transaction and side-effect boundaries. Typically, at-least-once delivery combined with idempotent processing is simpler to build and operate.

## 13. Multi-Protocol Architectures

In large systems, different protocols sit at different boundaries. For example, a device control platform:

```mermaid
flowchart LR
    Browser[Browser dashboard] -->|WSS / RSocket| Edge[RSocket edge service]
    Device[IoT devices] -->|MQTT| Broker[MQTT broker]
    Broker --> Adapter[Device event adapter]
    Adapter -->|Durable events| Kafka[Kafka event backbone]
    Edge <-->|Request-Response / Channel| Core[Domain services]
    Core -->|Transactional outbox| Kafka
    Kafka --> Consumers[Analytics / audit / notification consumers]
    Partner[External partner] <-->|HTTPS webhook| Integration[Webhook gateway]
    Integration --> Core
```

One clean division of responsibilities:

- **Browser ↔ edge:** RSocket over WebSocket for streams/channels and backpressure; SSE can suffice if only one-way notifications are needed.
- **Device ↔ broker:** MQTT for IoT networks and constrained devices.
- **Backend event backbone:** Kafka for events requiring retention, replay, and multiple consumer groups.
- **Work queues:** RabbitMQ/AMQP for tasks needing routing, acknowledgements, and competing consumers.
- **Service RPC:** gRPC or RSocket for direct service-to-service calls depending on contracts and ecosystem.
- **Partner integration:** HTTP API/webhooks because that is usually what external partners support.

The edge service can read events from the broker and emit live feeds over RSocket. If a browser disconnects for a long period, it can fetch a snapshot/cursor from an API or event store and then resume the live stream. That way, RSocket handles real-time interaction while the broker/event store handles durability and replay.

## 14. Scenario-Based Decision Matrix

| Scenario | Starting choice | Rationale and conditions |
|---|---|---|
| Browser dashboard only receives status updates | SSE or RSocket/WebSocket | SSE is simpler for one-way; RSocket when channels/flow control are needed. |
| Browser and server continuously send/receive | RSocket over WSS or WebSocket | Choose RSocket for standardized interaction models and backpressure. |
| Java service calls another service under a protobuf contract | gRPC | Code generation, deadlines, and streaming RPC. |
| Service needs an immediate state query | HTTP API, gRPC, or RSocket Request-Response | Choose by ecosystem and reactive/session requirements. |
| Persist events for multiple groups to re-read | Kafka | Retention, offsets, and consumer groups. |
| Distribute background jobs to workers | RabbitMQ/AMQP or Kafka | RabbitMQ for queues/routing; Kafka for logs/replay and independent consumers. |
| IoT devices send telemetry | MQTT | Lightweight pub/sub, QoS, and broker sessions. |
| Partner sends transaction notifications | Webhook + durable inbox | Fits HTTP callbacks; verify signatures and idempotency. |
| Real-time command that must not be lost | RSocket/HTTP to accept command + database/outbox/broker | Real-time channels do not replace durable storage and reconciliation. |

This matrix is a starting point. Final decisions must factor in protocol versions, existing brokers, network constraints, security requirements, operational maturity, and measured load.

## 15. How to Evaluate Before Locking In a Technology

Instead of choosing by hype, run a small comparable evaluation:

1. **Define the workload:** concurrent clients, messages/second, payload sizes, consumer count, and burst ratios.
2. **Set SLOs:** p50/p95/p99 latency, allowable message loss rate, recovery time, and replay time.
3. **Measure flow control:** when producers outpace consumers, how do queues/buffers grow; does cancellation stop the source?
4. **Measure durability:** restart brokers/servers, drop networks, and reconnect; which messages survive and which require replay?
5. **Verify semantics:** duplicates, ordering, acknowledgements, timeouts, and idempotency.
6. **Check ecosystem:** browser support, language SDKs, schema tooling, tracing, security, and proxy compatibility.
7. **Measure operational cost:** broker/cluster counts, partitions/queues, connections, storage, monitoring, and on-call expertise.
8. **Test failures:** kill processes after commits, sever connections before responses, crash consumers after side effects, and fail over nodes.

A localhost throughput benchmark alone is rarely sufficient. Run over TLS, proxies, broker topologies, and production-like payloads while measuring memory, queue depth, CPU, reconnect storms, and replay cost.

## 16. Mistakes When Choosing Protocols

- **Using WebSocket for everything:** forces you to reimplement routing, acknowledgements, sequencing, retries, and backpressure in application code.
- **Using RSocket as a message broker:** Resume is not durable retention/replay for long-term offline clients.
- **Using Kafka for simple RPC:** adds unnecessary complexity when you only need a direct response and no event log.
- **Treating MQTT QoS 2 as business exactly-once:** QoS describes only the MQTT delivery handshake, not database or device side effects outside the broker.
- **Treating webhook `2xx` as business completion:** it confirms only the HTTP/provider callback contract; downstream workers may not have run yet.
- **Treating gRPC streaming as durable:** interrupted streams do not automatically carry cursors or replay.
- **Ignoring browser/proxy ecosystems:** a protocol suited to native services may not work directly in browsers.
- **Skipping idempotency:** retries after timeouts can repeat side effects on any protocol.
- **Adopting multiple brokers without clear ownership boundaries:** increases operational burden and creates hard-to-control synchronization paths.

## 17. Conclusion

Choose protocols based on interaction patterns, latency, durability/replay, flow control, client types, and operational ecosystems. RSocket fits reactive bidirectional communication; WebSocket fits custom two-way channels; SSE fits one-way server push; HTTP/webhooks fit APIs and partner integration; gRPC fits schema-first RPC; Kafka fits event logs and replay; AMQP fits queues and routing; MQTT fits IoT. For critical business flows, durability must be built with transactions, outbox/inbox, idempotency, and reconcilable state. Strong architectures often combine multiple protocols, assigning each to the boundary where it performs best.