# Rolling Deployments and Compatibility Between Two Application Versions

Rolling deployment replaces batches of old-version instances with new-version instances while the system keeps receiving traffic. For a period, multiple clients and servers of different versions operate concurrently. With RSocket, this must be accounted for across payload contracts, routes, metadata, long-lived connections, and data stored in the database.

A safe release must ensure versions can communicate throughout the transition period. New servers typically need to continue serving old clients; new clients must be capable of calling old servers until the entire fleet is upgraded. Only after no legacy component relies on the old contract should the engineering team remove legacy routes, fields, or data structures.

## 1. Why Do Rolling Deployments Create Compatibility Problems?

Suppose the Order system has client C1 and server S1. A new release adds a `deliveryWindow` field to the order creation request and changes how status is computed:

- C1 sends payloads matching the old schema.
- C2 sends payloads matching the new schema.
- S1 only understands the old schema.
- S2 understands the new schema and still supports the old schema during the transition window.

While the rollout progresses, C1, C2, S1, and S2 may all exist simultaneously. A request may travel from C2 to S1 if the load balancer picks an old instance. An event emitted by S2 may reach an un-upgraded consumer C1.

With RSocket, load balancers typically choose a backend when establishing the transport connection. Subsequent interactions on the same connection continue to the instance that accepted the connection. Therefore, C2 might open a new connection to S1 during rollout, or hold an already-opened connection to S1; do not picture the load balancer re-selecting a Pod per route on the same socket.

| Sender | Receiver | What Must Be Guaranteed |
| --- | --- | --- |
| Old client | Old server | Existing behavior continues working. |
| Old client | New server | New server still reads old routes and payloads. |
| New client | Old server | New client still uses the old contract or knows how to fall back. |
| New client | New server | Can use the new contract after confirming capabilities. |
| Old producer | New consumer | New consumer continues reading old events. |
| New producer | Old consumer | Producer does not emit the new schema until old consumers receive no traffic, or the payload remains compatible. |

You cannot assume every instance upgrades at the exact same instant. Kubernetes creates new Pods, waits for readiness, and only then scales down old Pods; during that window both versions can accept connections.

## 2. Distinguishing RSocket Protocol Version from Application API Version

RSocket has a major/minor version at the protocol layer. The client sends the protocol version it supports in SETUP; the server decides whether to accept the client's version. Under the current protocol specification, changes to RSocket's major or minor protocol version are considered backward-incompatible. This mechanism is independent of the Java library version, Spring Boot version, and business API version.

At the application layer, the system defines its own components:

- Routes, such as `orders.v1.create` and `orders.v2.create`.
- Data payload schemas, such as `CreateOrderV1` and `CreateOrderV2`.
- Metadata schemas, such as authentication, tenant context, or capabilities.
- Event types and event schema versions.
- Business rules, permissions, and field semantics.

Do not use upgrading the RSocket library version as a substitute for versioning business payloads. An application can keep the exact same RSocket wire protocol while evolving routes or DTOs across many releases.

### MIME Types in SETUP Are Connection-Scoped

SETUP declares the data MIME type and metadata MIME type for the connection. These MIME types apply to requests on that connection. Therefore, do not assume you can freely switch data MIME types per request to solve compatibility over a shared connection.

For applications needing multiple schemas over the same connection, you can:

- Keep the MIME type stable, such as JSON, and carry the schema version in the route or payload envelope.
- Use a metadata entry with its own MIME type for an extension agreed upon by both sides.
- Open a separate connection if two client/server groups genuinely require different encoding contracts.

Composite Metadata allows routes and multiple metadata entries to coexist. However, it does not automatically version DTOs or verify that the responder understands the data schema.

## 3. Backward and Forward Compatibility Principles

A backward-compatible change lets a new server version continue serving old clients. A forward-compatible change lets a new client communicate with an old server within the contract the old server understands.

Payload changes are generally safer when:

- Adding optional fields with clear defaults.
- Preserving names, types, and meanings of existing fields.
- Consumers ignore unknown fields when the serializer is configured to allow it.
- Producers send new fields only when consumers are known to support them.
- Keeping legacy routes intact throughout the transition period.

Changes likely to break compatibility:

- Removing or renaming fields used by consumers.
- Changing data types, such as number to string.
- Changing a field's meaning without changing the schema version.
- Changing an optional field to required.
- Adding an enum value when old consumers handle enums exhaustively and fail on unknown values.
- Changing stream ordering or semantics.
- Deleting old routes immediately when deploying the new server.

For example, adding `deliveryWindow` as optional is usually far less risky than changing `deliveryDate` from expected delivery date to actual delivery date. Changing a field's meaning is a breaking change even if the Java type remains unchanged.

## 4. Versioning RSocket Routes and Payloads

Routes are per-request metadata, so route versions can keep multiple contracts active in parallel:

~~~java
public record CreateOrderV1(
    UUID customerId,
    List<OrderLine> lines
) {}

public record CreateOrderV2(
    UUID customerId,
    List<OrderLine> lines,
    String deliveryWindow,
    String salesChannel
) {}

public record OrderViewV1(UUID orderId, String status) {}

public record OrderViewV2(
    UUID orderId,
    String status,
    String deliveryWindow
) {}
~~~

The server keeps both handlers:

~~~java
@Controller
public class OrderRSocketController {

    private final OrderApplicationService orders;

    public OrderRSocketController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @MessageMapping("orders.v1.create")
    Mono<OrderViewV1> createV1(CreateOrderV1 request) {
        return orders.create(
            request.customerId(),
            request.lines(),
            null,
            "legacy"
        ).map(order -> new OrderViewV1(
            order.id(),
            order.status()
        ));
    }

    @MessageMapping("orders.v2.create")
    Mono<OrderViewV2> createV2(CreateOrderV2 request) {
        return orders.create(
            request.customerId(),
            request.lines(),
            request.deliveryWindow(),
            request.salesChannel()
        ).map(order -> new OrderViewV2(
            order.id(),
            order.status(),
            order.deliveryWindow()
        ));
    }
}
~~~

Both handlers call the same application service and share the internal domain model. Route versions only represent contracts at the network boundary; two independent sets of business logic are not required.

On the client:

~~~java
Mono<OrderViewV1> createOrderV1(
        RSocketRequester requester,
        CreateOrderV1 command) {

    return requester
        .route("orders.v1.create")
        .data(command)
        .retrieveMono(OrderViewV1.class);
}
~~~

Upon releasing V2, new clients can invoke route V2 after confirming server support. Keep route V1 in S2 so C1 keeps working during the rollout and rollback window.

### Using Schema Versions in an Envelope

If multiple events share one route, place the version in an envelope:

~~~java
public record EventEnvelope(
    UUID eventId,
    String eventType,
    int schemaVersion,
    JsonNode payload
) {}
~~~

The consumer checks `schemaVersion` and chooses the matching decoder/handler:

~~~java
Mono<Void> consume(EventEnvelope event) {
    return switch (event.schemaVersion()) {
        case 1 -> handleV1(decodeV1(event.payload()));
        case 2 -> handleV2(decodeV2(event.payload()));
        default -> Mono.error(new UnsupportedSchemaVersionException(
            event.schemaVersion()
        ));
    };
}
~~~

This example uses a JSON tree to illustrate version-based decoder selection. When using another serializer, explicitly define the corresponding schema registry or decoders. Never deserialize directly into a new DTO assuming all legacy payloads are automatically compatible.

## 5. Capability Negotiation Between Client and Server

New clients should not send route V2 to old servers based solely on the client version. A clean approach is exposing a capability route:

~~~java
public record ApiCapabilities(
    Set<Integer> orderCreateVersions,
    Set<Integer> eventSchemaVersions
) {}

@Controller
public class CapabilityController {

    @MessageMapping("system.capabilities")
    Mono<ApiCapabilities> capabilities() {
        return Mono.just(new ApiCapabilities(
            Set.of(1, 2),
            Set.of(1, 2)
        ));
    }
}
~~~

The client calls `system.capabilities`, then selects the highest version in the intersection between client-supported versions and server-advertised versions:

~~~text
client supports: {1, 2}
server supports: {1}
intersection:    {1}
selected route: orders.v1.create
~~~

Capability negotiation is an application contract built by your system; RSocket does not automatically negotiate DTO or business route versions.

During a rolling deployment, each RSocket connection typically pins to the backend instance that accepted SETUP. Capabilities received on that connection reflect the server at the other end of that connection. Do not cache capabilities from one connection and reuse them for another connection that may route to a different instance.

If an old server lacks `system.capabilities`, the new client must fall back to V1 according to a clear policy. An alternative is having the client stay on V1 until a feature flag enables V2 once the server fleet is upgraded.

## 6. Server-Before-Client Rollout Order

For changes adding new routes or fields, the safe sequence is typically:

1. Prepare the database schema using expand-contract if the change involves persistence.
2. Deploy the new server supporting both V1 and V2.
3. Verify all new server instances are ready and route V1 still works.
4. Deploy new clients while continuing to call V1 by default.
5. Enable V2 for a canary group or small percentage of clients.
6. Monitor decode errors, route-not-found errors, latency, and fallback rates.
7. Gradually increase V2 traffic once metrics stabilize.
8. Wait for old clients, old connections, and old events to age out.
9. Ship a separate release removing V1 after confirming zero remaining consumer usage.

If clients deploy before servers, clients must keep calling V1 while old instances remain in the server fleet. Do not enable V2 merely because a few new Pods are ready.

### Compatibility Matrix Example

Suppose:

- C1 supports only V1.
- C2 supports V1 and V2.
- S1 provides only V1.
- S2 provides V1 and V2.

| Client / Server | S1 | S2 |
| --- | --- | --- |
| C1 | V1 | V1 |
| C2 before enabling V2 | V1 | V1 |
| C2 after capability negotiation | V1 | V1 or V2 depending on capability |

This matrix lets C2 exist in the fleet before every server is upgraded. S2 does not delete V1 in the same release that introduces V2.

## 7. Rolling Deployments on Kubernetes

Kubernetes Deployments support the `RollingUpdate` strategy. Two key parameters:

- `maxUnavailable`: maximum number of Pods allowed to be unavailable during the update.
- `maxSurge`: maximum extra Pods allowed above the desired replica count.

Example with four replicas, allowing one extra Pod to be created without reducing available Pods during rollout:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-rsocket
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: order-rsocket
  template:
    metadata:
      labels:
        app: order-rsocket
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: order-rsocket
          image: example/order-rsocket:2.0.0
          ports:
            - name: rsocket
              containerPort: 7000
            - name: management
              containerPort: 8081
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 5
            failureThreshold: 2
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 5
            failureThreshold: 30
~~~

To serve probes on a dedicated management port, configure the application accordingly:

~~~yaml
management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
~~~

This manifest is illustrative; adjust images, ports, probes, and resources for your application. `maxUnavailable: 0` requires the cluster to have enough capacity to schedule the surge Pod. If nodes lack resources or quotas prohibit extra Pods, the rollout may stall waiting rather than terminating old Pods.

Readiness probes help Kubernetes stop choosing unready Pods for new endpoints. They do not automatically close previously established RSocket TCP connections.

## 8. Long-Lived RSocket Connections and Pod Draining

HTTP requests normally end after one response. RSocket connections can live long and carry many interactions on the same transport. Load balancers or Kubernetes Services typically select a backend when the connection is created; subsequent requests on that connection continue over the same socket.

This creates a specific scenario during rolling deployments:

1. The old Pod is marked unready.
2. Kubernetes stops routing new connections to that Pod once endpoints update.
3. Clients holding connections to the old Pod can still send requests over their open connections.
4. When the old Pod terminates, existing connections close.
5. Clients must reconnect or resume per configuration, then continue interactions per application policy.

Thus, readiness only solves endpoint selection for new connections. It is not a complete draining mechanism for RSocket.

### Suggested Drain Workflow

1. Transition the Pod to `REFUSING_TRAFFIC` so readiness fails.
2. Wait for the endpoint controller and load balancer to update.
3. Stop accepting new RSocket connections at the listener or gateway.
4. Give in-flight interactions a grace period to finish.
5. Notify or close remaining connections per client/server policy.
6. Wait for clients to reconnect to healthy instances.
7. Close server transports and exit the process before the termination grace period expires.

The application must manage draining for RSocket TCP/WebSocket itself. Graceful shutdown of Spring Boot's embedded HTTP server should not be assumed to drain every standalone RSocket server transport.

### Spring Boot Graceful Shutdown

Spring Boot supports graceful shutdown for embedded web servers:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

This setting makes the web server reject new requests and let in-flight requests finish during shutdown. For a standalone RSocket TCP server, add lifecycle management for the listener, active connections, and an appropriate drain timeout.

Never set the drain timeout longer than `terminationGracePeriodSeconds`. If Pod termination is shorter than the application's grace period, Kubernetes may send SIGKILL before connections close cleanly.

## 9. Client Recovery When Server Instances Are Replaced

RSocket clients must define clear behavior when the transport closes:

- If resume is enabled and the server still holds session state, the client can resume old interactions.
- If resume is rejected or the new server instance lacks session state, the client must perform a fresh SETUP.
- For Request-Stream or Request-Channel, the client can open a new interaction from a business cursor/sequence.
- For commands with side effects, the client needs an idempotency key before retrying.

A reconnect strategy should include:

- Exponential backoff and jitter.
- Retry duration or attempt limits.
- Distinguishing transient errors from authentication or protocol incompatibility errors.
- Refreshing authentication metadata if tokens expired.
- Resubscribing streams by cursor after creating a new connection.
- Metrics for reconnects, resumes, resume rejections, and recovery time.

Do not infinitely retry a nonexistent route or a payload rejected due to schema mismatch. Those are compatibility failures requiring fallback or rollback.

## 10. Expand-Contract for Database Schemas

Rolling deployments do not affect RSocket routes alone. Many API changes accompany database changes. During rollout, old code and new code may access the same database schema concurrently.

Expand-contract splits a breaking change into small releases:

### Phase 1 — Expand

Add new structures without deleting old ones. For example, add a nullable `delivery_window` column:

~~~sql
ALTER TABLE orders
ADD COLUMN delivery_window VARCHAR(80);
~~~

Old code continues reading and writing existing columns. The new column is optional in this initial phase.

### Phase 2 — Migrate Behavior

Deploy code that writes both old and new columns within the same transaction. Backfill historical rows in bounded batches. Once data is migrated, new code starts reading from the new column while falling back to the old column if needed.

If code dual-writes both columns, perform both writes in the same database transaction. Monitor un-backfilled row counts and discrepancies between the two columns before switching the read path.

~~~sql
UPDATE orders
SET delivery_window = legacy_delivery_slot
WHERE delivery_window IS NULL;
~~~

Real backfill commands must run in batches on large tables while monitoring locks, replication lag, and database load.

### Phase 3 — Contract

Only after all old instances have stopped running, all consumers have migrated to the new structure, and the rollback window has closed should you drop the old column:

~~~sql
ALTER TABLE orders
DROP COLUMN legacy_delivery_slot;
~~~

Never combine expand and contract in the same release. If the application rolls back to an old version, a contracted schema can prevent the old version from starting or writing data.

## 11. Event and Consumer Compatibility

RSocket can stream events via Request-Stream or Request-Channel. When producers and consumers deploy independently, event lifetimes can exceed rollout durations.

Example event envelope:

~~~json
{
  "eventId": "8baf5f56-1dd8-4c9e-a5de-7c6b9f6d2a10",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "payload": {
    "orderId": "ORD-42",
    "customerId": "CUS-7",
    "deliveryWindow": "09:00-12:00"
  }
}
~~~

New consumers should read schema versions still emitted during the transition. New producers should emit a new schema version only once all receiving consumers support it or capability-based routing separates them.

If events are stored in an outbox or broker, keep old decoders at least longer than retention and replay windows. Old events may be replayed days later during operational recovery or projection rebuilds.

Useful rules:

- Add optional fields before producers start populating them.
- Consumers support new schemas before producers emit them.
- Never alter the meaning of an existing event type.
- Introduce a new event type when business semantics change.
- Keep event IDs stable across retries.
- Make consumers idempotent to handle event replays.
- Monitor how many consumers still read old schemas before removing old decoders.

## 12. Metadata and Authentication Changes

Metadata is also a contract. A new server version might add tenant context, correlation IDs, or authentication claims. During rollout:

- Keep legacy metadata entries still sent by old clients.
- New servers can accept both old and new metadata during transition.
- Do not change an in-use MIME type or entry structure without a compatibility plan.
- Do not require a new metadata entry before all clients send it.
- Do not treat missing authorization-related metadata as valid; define safe fallbacks.
- Never move credentials into the data payload just to avoid changing metadata.

Data and metadata MIME types are declared in SETUP for the connection. Per-request metadata entries can carry route, tracing, or authentication context, yet must be supported by the receiver's decoders. Test both old and new clients against both old and new servers.

## 13. Canaries and Feature Flags

Canary releases roll out a new version to a small slice of traffic before expanding. With RSocket, canaries can target by:

- Client group or tenant.
- Client application version.
- V2 route enabled for a subset of callers.
- Connections routed to a canary server pool.
- Feature flags at the gateway or client service.

Do not rely solely on new Pod percentage to estimate V2 traffic percentage. One RSocket connection can stay open long and keep sending interactions to the same Pod. Measure actual connection counts and request counts by version.

Feature flags should have safe defaults. If decode errors or latency spikes appear, disable V2 so clients revert to V1 while servers retain both routes.

## 14. Rollbacks and Data Compatibility

Rolling back the application does not roll back every data change. If the new version wrote V2 payloads or new database columns, the old version must still read that data or the system needs a safe conversion step.

Before rolling out, verify:

1. How long can you revert to the old image?
2. Can the old version read the database schema after expand?
3. Does the new server keep old routes if clients roll back?
4. Does the new producer emit events that old consumers cannot parse?
5. Can V2 be disabled via a feature flag?
6. What data replay or backfill is needed on rollback?

Never delete V1 routes, old columns, or old decoders in the same release that ships V2 to production. Contracting is a separate change after the rollback window closes and metrics confirm zero legacy traffic.

## 15. Compatibility Testing Before Rollout

Test suites should verify the version matrix instead of testing only the latest version:

| Client | Server | Payload | Outcome |
| --- | --- | --- | --- |
| C1 | S1 | V1 | Succeeds. |
| C1 | S2 | V1 | Succeeds. |
| C2 | S1 | V1 fallback | Succeeds. |
| C2 | S2 | V1 | Succeeds. |
| C2 | S2 | V2 | Succeeds when capabilities permit. |
| C1 consumer | New producer | Old event | Consumer continues processing. |
| New consumer | Old producer | Old event | New consumer parses old schema. |
| Old consumer | New producer | New event | Allowed only if the new schema is proven compatible; otherwise, producer must keep V1. |

Critical tests:

- Route and DTO contract tests for every version.
- Serialization/deserialization tests against saved payload fixtures from prior releases.
- Tests for unknown enum values and missing optional fields.
- Tests for new server accepting old clients.
- Tests for new client falling back when the server lacks route V2.
- Tests with mixed old/new Pods after load balancer connection establishment.
- Reconnect tests when a Pod drains.
- Stream resubscribe by cursor after connection closure.
- Database rollback tests after the expand phase.
- Event replay tests after consumer upgrades.

Archive payload fixtures from released versions to verify compatibility over time. Testing that a new DTO serializes and deserializes itself is insufficient.

## 16. Monitoring Rollouts

During rollouts, track metrics by application version, route version, and instance:

| Metric / Log Field | Purpose |
| --- | --- |
| `active_connections` | RSocket connections per Pod and version. |
| `active_interactions` | Running requests/streams/channels. |
| `requests_by_route_version` | V1 and V2 traffic split. |
| `decode_errors` | Incompatible payloads or invalid schemas. |
| `route_not_found` | Client called a route unsupported by the server. |
| `reconnect_total` | Client connection recreations. |
| `resume_success` / `resume_rejected` | Connection recovery outcomes. |
| `stream_resubscribe_total` | Application-layer stream recreations. |
| `event_schema_version` | Event volume by schema version. |
| `pod_ready_duration` | Time for a new Pod to become Ready. |

Do not use customer IDs, connection tokens, or request IDs as high-cardinality metric labels. Those values belong in logs or traces.

Set rollout stop thresholds before releasing, such as decode error rates, route-not-found counts, request failure rates, and p95 latency. If thresholds breach, pause the rollout or toggle off the V2 feature flag to investigate.

## 17. Example V1-to-V2 Release Sequence

Suppose V2 adds `deliveryWindow` and updates the response:

~~~text
Time       | Server fleet        | Client fleet        | Database
-----------|---------------------|---------------------|----------------
T0         | S1 (V1)             | C1 (V1)             | old schema
T1         | S1 + S2 (V1,V2)     | C1 (V1)             | expand
T2         | S2 (V1,V2)          | C1 + C2 (V1)        | dual write
T3         | S2 (V1,V2)          | C2 canary (V2)      | backfill
T4         | S2 (V1,V2)          | C2 (V2)             | read new
T5         | S2 (V2, V1 retained)| C2 (V2)             | contract after rollback window
T6         | S3 (V2 only)        | C2 (V2)             | new schema
~~~

At T5, route V1 is removed only when no old clients or old events within the replay window remain. Database contraction can happen later than client migration to V2 to keep rollbacks safe.

## 18. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| New client intermittently gets route not found | Some old server Pods lack route V2. | Keep client on V1 until the fleet supports V2, or use capability negotiation/fallback. |
| New server errors on old payloads | New handler only deserializes the new DTO. | Retain V1 decoders and handlers. |
| Old consumer errors on new events | Producer switched schemas before consumers. | Upgrade consumers first and enable new producer schemas afterward. |
| Application rollback fails | New release removed old fields/routes or contracted DB too early. | Separate expand and contract into distinct releases. |
| Readiness passes yet requests hit old Pods | Existing RSocket connections remain open. | Drain connections, do not rely solely on marking Pods unready. |
| Rollout finishes yet V1 traffic persists | Old clients or connections stay open long. | Measure active connections and client lifetimes; keep V1 until traffic drains. |
| Capability negotiation picks wrong version | Capabilities cached across connections or not reflecting actual instance. | Query capabilities per connection and fall back safely. |
| Event replay fails | Old decoder removed before retention expired. | Retain decoders through the full replay and event history window. |

## 19. Rolling Deployment Checklist

- [ ] Separate RSocket wire protocol version from application API/payload versions.
- [ ] Keep SETUP MIME types stable during rollouts.
- [ ] Explicitly define route versions or payload schema versions.
- [ ] Ensure new servers support legacy contracts.
- [ ] Ensure new clients fall back when servers do not support new contracts.
- [ ] Deploy consumers before producers when changing event schemas.
- [ ] Use expand-contract for database migrations.
- [ ] Deploy new servers first, then enable V2 on clients.
- [ ] Canary V2 and monitor routes, decode errors, latency, and reconnects.
- [ ] Use readiness and `maxSurge`/`maxUnavailable` to pace Pod rollouts.
- [ ] Drain long-lived RSocket connections before terminating Pods.
- [ ] Configure reconnect/resume and application-level cursors/idempotency.
- [ ] Retain old routes, decoders, and columns throughout the rollback window.
- [ ] Contract only after no old clients, consumers, or events remain.
- [ ] Archive payload fixtures and run cross-version contract tests.

## 20. Key Takeaways

- Rolling deployments create a mixed-version phase; different client and server versions must coexist safely.
- The RSocket protocol version in SETUP differs from application-defined route and payload schema versions.
- Data MIME type and metadata MIME type are declared in SETUP per connection; do not treat them as per-request DTO versioning.
- V1/V2 routes or envelope schema versions allow multiple contracts to run side by side during transitions.
- Deploy servers supporting both V1 and V2 before clients start sending V2.
- Capability negotiation is an application contract; RSocket does not choose business payload versions automatically.
- Expand-contract keeps database schemas compatible while old and new code run simultaneously.
- Readiness stops new connections from hitting unready Pods but does not close existing RSocket connections.
- Long-lived RSocket connections require draining and reconnect/resume or cursor-based resubscription.
- Remove legacy routes, fields, and decoders only after old clients, old events, and the rollback window have passed.

## References

- [RSocket Protocol — Versioning, SETUP, Data and Metadata](https://rsocket.io/about/protocol/)
- [Kubernetes — Deployments and Rolling Updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Update a Deployment Without Downtime](https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Boot — Actuator Readiness and Liveness Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Flyway — Expand and Contract Database Changes](https://documentation.red-gate.com/flyway/deploying-database-changes-using-flyway/rolling-out-updates-from-a-single-schema-to-multiple-production-databases)
