# Routing application events by tenant

In a multi-tenant application, the same event type can be produced by multiple tenants. For instance, two customers can complete an order and both emit `OrderCompleted`. The integration system may share a single broker, yet each message must still be tagged with the right tenant, delivered to the right consumer group, and never leak data belonging to another tenant.

Spring Modulith provides application events and an externalization mechanism to structure event publishing. Selecting the target tenant, enforcing access control, and mapping a tenant to a destination are the responsibility of application design and the integration layer. `@Externalized` can mark an event for externalization and specify a logical target; the annotation by itself does not replace routing policies, tenant verification, or data isolation.

## 1. The tenant-based routing problem

Suppose an order management platform serves multiple businesses. Each tenant has its own data, users, and integration settings. When tenant A completes an order, the event must reach the fulfillment system configured for A. When tenant B emits the same event type, the message must be handled according to B's configuration.

If routing relies solely on event type, every `OrderCompleted` event may go to the same destination. That approach works when all consumers are authorized to receive data for all tenants and filter by tenant ID themselves. If each tenant has a dedicated receiving system or distinct access controls, the adapter must choose the destination per tenant in a controlled manner.

A high-level flow:

```mermaid
flowchart TD
    A[Tenant-authenticated request] --> B[Business transaction]
    B --> C[Application event with tenantId]
    C --> D[Event Publication Registry]
    D --> E[Externalization adapter]
    E --> F[Verify tenant and policy]
    F --> G[Resolve destination]
    G --> H[Broker or endpoint]
    H --> I[Consumer verifies tenant and processes]
```

This flow must preserve tenant identity from the moment the business operation produces the event until the consumer processes it. Because publications may be handled asynchronously or after an application restart, you cannot rely solely on tenant information residing on the request thread.

## 2. Establishing tenant identity at the business boundary

The tenant ID must originate from an authenticated source, such as a security principal, an authorization-checked tenant resolver, or an aggregate queried within tenant scope. Never take an arbitrary tenant ID from a request body and use it directly as routing authority.

Before publishing an event, the application must ensure:

- The caller is authorized to act on behalf of that tenant.
- The aggregate is read and updated within the proper tenant scope.
- The tenant ID attached to the event matches the tenant owning the aggregate.
- The tenant ID is stored as an immutable value inside the event.
- Changing the tenant context on another thread cannot alter the tenant of an already published event.

Example of an event carrying an explicit tenant ID:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderCompleted(
    UUID eventId,
    String tenantId,
    UUID orderId,
    Instant occurredAt,
    int schemaVersion
) {}
```

`tenantId` in this example is an internal tenant identifier that has already been authenticated and authorized. `orders` is the logical target used for externalization; how that target maps to a concrete destination depends on the adapter. The event stores the tenant ID so the adapter can resolve routing even if the publication is processed after the original request finishes.

Avoid placing an entire `TenantContext`, security principal, or request object into the event. Those objects often hold thread-bound state, credentials, or unserializable references. Copy only the required immutable values into a controlled payload or metadata structure.

## 3. Publishing events within a transaction

An application service can read the tenant from an authenticated context, verify the aggregate, and publish the event in the same business transaction:

```java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final TenantContext tenantContext;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
        OrderRepository orders,
        TenantContext tenantContext,
        ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.tenantContext = tenantContext;
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId) {
        String tenantId = tenantContext.requireTenantId();
        var order = orders.findByTenantIdAndId(tenantId, orderId)
            .orElseThrow();

        order.complete();
        events.publishEvent(new OrderCompleted(
            UUID.randomUUID(),
            tenantId,
            order.getId(),
            Instant.now(),
            1
        ));
    }
}
```

`TenantContext` and the repository method here are illustrative components defined by the application. The essential point is that the service verifies the tenant before loading the aggregate and writes the tenant ID into the event within the same transaction. The repository must also ensure queries apply a tenant predicate or use the corresponding tenant isolation mechanism.

Publishing the event inside the transaction coordinates event publication with the business state change according to persistence configuration. If the transaction rolls back, the system must not externalize an event describing an uncommitted change. Transaction management and the Event Publication Registry must be configured appropriately for the Spring Modulith version and persistence stack in use.

## 4. Do not depend on ThreadLocal after publishing

Many applications store the current tenant in a `ThreadLocal` during synchronous requests. This works while handling the request, but externalization commonly executes asynchronously, after commit, or when the application recovers unfinished publications.

At that point:

- The original request thread may have already finished.
- The worker handling the publication may run on a different thread.
- A thread pool may have reused the original thread for another tenant.
- The application may have restarted and read the publication from the database.
- There is no original HTTP request or security context to restore.

Therefore, do not rely on `ThreadLocal` as the sole source of tenant identity for routing. The tenant ID must be persisted in the event or durable metadata attached to the publication. If a worker sets a tenant context to invoke shared code, set and clear the context in a `try/finally` block, and ensure it is populated from the event's persisted data.

```java
try {
    tenantContext.set(event.tenantId());
    dispatcher.dispatch(event);
} finally {
    tenantContext.clear();
}
```

This is only an example of context lifecycle inside a worker. A cleaner architecture still passes the tenant ID explicitly to components that need it, making execution flows easier to test and preventing context leaks across pooled tasks.

## 5. Choosing a destination strategy

No single destination partitioning scheme fits every system. The choice depends on data isolation requirements, tenant count, traffic volume, operational needs, and broker capabilities.

| Strategy | How it works | When appropriate | Trade-offs |
|---|---|---|---|
| Shared destination | All tenants publish to the same topic/queue; messages carry tenant ID | Many tenants, consumers allowed to read a shared stream | Consumers must filter and verify tenant; requires proper ACLs and partitioning |
| Partitioned by tenant | Uses tenant ID as partition/routing key on a shared destination | Per-tenant ordering or load distribution is needed | Ordering usually holds within one partition; large tenants can cause skew |
| Dedicated destination per tenant | Each tenant has its own topic/queue/exchange | Strict access isolation or per-tenant integration settings needed | Many destinations increase operational overhead and resource limits |
| Dedicated endpoint per tenant | Adapter calls the endpoint registered for the tenant | Tenants integrate via HTTP or custom services | Requires managing per-tenant timeouts, credentials, rate limits, and retries |

### 5.1. Shared destination

With a shared destination, messages carry the tenant ID in the payload or headers. Consumers read messages and validate the tenant before accessing data. This scales easily when tenant counts are high and consumers are permitted to read a shared stream.

Do not treat a tenant ID in a header as proof of authentication. The producer must attach the ID from a trusted source; the consumer must still verify that the message originated from an authorized producer and that the tenant falls within the consumer's allowed scope.

### 5.2. Partitioning by tenant

If the broker supports partition keys, you can use the tenant ID so events for the same tenant land on the same partition. This helps maintain relative order within a partition according to broker semantics. It does not automatically guarantee order across multiple partitions or multiple destinations.

A tenant with very high traffic can create a hot partition. Measure traffic distribution and consider a different partitioning approach if one tenant degrades throughput for the rest.

### 5.3. Dedicated destinations

Dedicated destinations allow independent permissions and settings per tenant, but you should never construct a destination from an arbitrary tenant ID string. Maintain a governed tenant configuration registry, enforce destination limits, establish creation/deletion workflows, enforce ACLs, and handle suspended tenants.

## 6. Separating logical targets from physical destinations

In Spring Modulith, `@Externalized("orders")` expresses the event's logical target. This target should not embed broker hostnames, credentials, or environment details. An integration adapter can receive the externalized event, read the tenant ID, and resolve the logical target to the appropriate destination.

An internal application port can model the resolution step:

```java
public interface TenantDestinationResolver {
    Destination resolve(String target, String tenantId);
}
```

This is an illustrative application-defined interface, not a standard Spring Modulith API. A resolver can look up governed configuration:

```java
public class ConfiguredTenantDestinationResolver
        implements TenantDestinationResolver {

    private final TenantIntegrationRegistry registry;

    @Override
    public Destination resolve(String target, String tenantId) {
        var integration = registry.requireActiveIntegration(tenantId);
        return integration.destinationFor(target);
    }
}
```

`TenantIntegrationRegistry` and `Destination` are also illustrative types. In a real implementation, the registry may read configuration from a database or configuration service, cache entries with explicit TTLs, and provide a refresh workflow when tenant settings change.

Crucially, the resolver must verify that the tenant exists, is active, is permitted to use the target, and has a configured destination. If no mapping exists, surface an observable error and route the publication into an appropriate error-handling flow. Never auto-provision destinations from unvalidated input.

## 7. Routing and sending adapter

The adapter brings together the event contract, logical target, tenant mapping, and transport. The following pseudocode illustrates the sequence of responsibilities; actual message-sending APIs depend on the chosen broker and integration module:

```java
public class TenantAwareOrderEventDispatcher {

    private final TenantDestinationResolver destinations;
    private final MessageTransport transport;

    public void dispatch(OrderCompleted event) {
        var destination = destinations.resolve(
            "orders",
            event.tenantId()
        );

        var message = new IntegrationMessage(
            event.eventId(),
            "order.completed",
            event.tenantId(),
            event.occurredAt(),
            event.schemaVersion(),
            event
        );

        transport.send(destination, message);
    }
}
```

`MessageTransport` and `IntegrationMessage` are illustrative abstractions. When wiring into Spring Modulith, use the extension points or externalization integrations supported by the exact version you are running; do not assume the interface names in this example exist in the framework.

The adapter must preserve these properties:

- The tenant ID comes from the persisted event, not from the current request or thread.
- The event ID stays identical across retries and replays.
- The logical target is validated before resolving a destination.
- The destination comes from a validated configuration registry.
- Tenant metadata is passed to consumers under a consistent contract.
- Sending enforces timeouts with clear success/failure outcomes.
- Credentials and full sensitive payloads are never logged.

## 8. Tenant context and the Event Publication Registry

Spring Modulith's Event Publication Registry tracks publications of application events to listeners. With persistent storage configured, the registry helps the application tell which publications are complete or still incomplete so they can be recovered via the provided mechanisms.

The registry does not automatically act as a multi-tenant router. It does not replace tenant authorization, tenant-to-destination mapping, or broker ACLs. The application must ensure all data required for externalization, especially the tenant ID, can be reconstructed when a publication is reprocessed.

When designing persistence, answer:

- Does the tenant ID live in the event payload or in persisted metadata?
- Does the serializer preserve the tenant ID accurately when reading the publication back?
- Can a recovery worker resolve the right tenant without needing a request context?
- If a tenant is suspended after an event is created, is the policy to continue sending, hold it, or move it to an intervention state?
- If destination mappings change between event creation and retry, which point-in-time mapping applies?

For mappings that evolve over time, define clear semantics. Some events should use the destination active at send time; some integrations require keeping the endpoint approved at publish time. If history must be preserved, store a configuration version or integration key in event metadata. Avoid storing credentials or secrets directly in events.

## 9. Data isolation and tenant security

Routing to the right destination alone is not enough to protect data. Controls are needed across producer, broker, and consumer:

1. **Producer:** authenticate the tenant, verify the aggregate belongs to the tenant, and only publish events with a valid tenant ID.
2. **Adapter:** verify the tenant is active, the target is allowed, and the destination belongs to the tenant's configuration.
3. **Broker:** use TLS, service identities, and ACLs restricting publish/consume access by destination or tenant group.
4. **Consumer:** verify the producer, tenant metadata, and data scope before processing.
5. **Persistence:** every business query applies a tenant predicate or appropriate partitioning isolation.

Do not trust a tenant ID merely because it appears in a message. If a consumer reads from a shared broker, it must verify the sender and apply tenant scoping when querying data. A message with a forged tenant ID can cause cross-tenant access if the consumer relies solely on the payload to select a database schema or repository.

When using dedicated destinations, ACLs must prevent tenant A's producer from publishing to tenant B's destination and prevent consumer A from reading B's data. When using shared destinations, consumers need reliable tenant filtering and validation. Transport encryption does not replace message-level access control.

## 10. Idempotency and per-tenant deduplication keys

External events can be redelivered during broker timeouts, worker restarts, or publication recovery. Consumers require idempotency so the same event does not apply business effects multiple times.

An Inbox table can use a unique key combining consumer, tenant, and event ID:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(200) NOT NULL,
    tenant_id VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, tenant_id, event_id)
);
```

Inside the processing transaction, the consumer inserts into the Inbox table and updates business data atomically. If the key already exists, that message has already been processed for that consumer and tenant. Including `tenant_id` in the key makes the identifier scope explicit, though `event_id` must still be unique and stable per producer conventions.

If event IDs are guaranteed globally unique, `(consumer_name, event_id)` may also suffice. Pick one consistent convention between producers and consumers; never allow the same event to be treated as two distinct events simply because tenant metadata was normalized differently.

For side effects outside the database, pass an idempotency key to the target system if supported. Otherwise, track request state and provide reconciliation or compensation workflows. Accurate tenant routing does not prevent a payment capture or notification from executing twice.

## 11. Event ordering within tenant scope

A tenant may emit multiple events for the same aggregate. When consumers require ordering, define a clear ordering scope, such as `tenantId + aggregateId`.

Options include:

- Using a broker partition key combining tenant ID and aggregate ID so related events land in the same partition.
- Attaching a monotonically increasing sequence per aggregate and having consumers check the next expected sequence.
- Claiming or processing sequentially per aggregate when managing custom workers.
- Detecting out-of-order events and holding them for later handling instead of applying them blindly.

Never assume publishing order on a single thread is preserved across multiple workers, partitions, or destinations. If a tenant has many independent aggregate streams, aggregates can still be processed concurrently to avoid serializing an entire tenant.

## 12. Retries, failing tenants, and fairness

A configuration error for one tenant must not halt the entire externalization pipeline while other tenants are healthy. Classify errors by tenant and destination, and apply bounded retries.

| Scenario | Suggested handling |
|---|---|
| Broker temporarily unavailable | Retry with exponential backoff and jitter |
| One tenant's dedicated endpoint fails | Retry specifically for that tenant with bounded concurrency |
| Tenant is suspended | Hold or quarantine publications per defined policy |
| Tenant lacks a destination mapping | Report configuration error; do not auto-create destinations |
| Invalid payload | Move to an intervention state; do not retry indefinitely |
| One tenant sends excessive traffic | Apply per-tenant rate limits or quotas |

If one worker pulls a batch spanning multiple tenants, repeated failures from one tenant can starve the worker or delay other tenants. You can shard queues by group, cap concurrent tasks per tenant, or use a fair scheduler. Avoid spawning a dedicated thread per tenant when tenant counts are unbounded.

Retry logs should include `eventId`, `tenantId`, target, and attempt count for tracing. If destination mappings change during retries, record the mapping version or selected destination per policy so operators know where the message was delivered.

## 13. Testing tenant-based routing

Tests should verify both routing accuracy and protection against cross-tenant access. Scenarios should cover:

| Scenario | What to verify |
|---|---|
| Tenant A emits event | Resolver selects the destination configured for A |
| Tenant B emits same event type | Event routes according to B's configuration |
| Spoofed tenant ID in request | Service rejects it or uses tenant from authenticated identity |
| Aggregate owned by another tenant | Repository/service denies cross-tenant operations |
| Worker processes after request ends | Routing still succeeds using tenant ID persisted in event |
| Publication recovered after restart | Tenant ID and required mapping are restored accurately |
| Inactive tenant or missing mapping | Does not fall back to an unintended default destination |
| Tenant A tries sending to destination B | Adapter/ACL rejects it |
| Broker delivers duplicate messages | Consumer is idempotent within the right tenant scope |
| Multiple events for same aggregate | Ordering holds when required by contract |
| One tenant overloaded | Quotas/fairness protect remaining tenants |

A unit test for the resolver can supply multiple tenants with the same logical target and verify distinct destinations per the registry. Integration tests should use a broker or adapter test harness to verify routing keys, headers, and ACLs. Asynchronous tests must confirm workers do not require a request `ThreadLocal` to determine the tenant.

For security testing, include cases that deliberately tamper with the tenant ID in payloads and cases where consumers receive messages from unauthorized producers. The expected outcome is that messages are rejected or routed to an observable quarantine flow, never silently applied to another tenant.

## 14. Multi-tenant observability and operations

Monitor externalization both globally and at the tenant level. Useful metrics include:

- Total pending, completed, and failed publications.
- Publication latency by target and tenant group.
- Retry counts, overdue publications, and destination resolution errors.
- Transport, timeout, and authentication/ACL error rates.
- Duplicate messages deduplicated by consumers.
- Traffic distribution and quota utilization per tenant.

Logs should include `eventId`, `tenantId`, event type, target, destination key, attempt count, and correlation/trace ID. Limit logging of sensitive business data. In systems with a very large number of tenants, avoid using tenant ID as an unbounded metric label since high cardinality can overload the metrics backend. Use controlled logging/tracing or per-tenant query dashboards during investigations.

Set alerts for overly aged pending publications, sudden spikes in mapping failures, a tenant exceeding quota, or consumers receiving messages with invalid tenants. Alerts should carry enough context to distinguish an isolated tenant issue from a system-wide outage.

## 15. Design checklist

Before rolling out tenant-based routing, verify:

- [ ] Tenant ID comes from an authenticated source and is authorized.
- [ ] Aggregates are accessed within the proper tenant scope.
- [ ] Events store an immutable tenant ID; workers do not depend on request `ThreadLocal`s.
- [ ] `@Externalized` and logical targets are used appropriately; physical mapping lives in adapters/configuration.
- [ ] Destination strategy (shared, partitioned, or dedicated) matches isolation and scale needs.
- [ ] Resolver only picks destinations from a governed configuration registry.
- [ ] Clear policies exist for suspended tenants or missing mappings.
- [ ] Broker ACLs and consumer authorization protect tenant boundaries.
- [ ] Payloads contain no credentials or data beyond integration needs.
- [ ] Event IDs are stable and consumers are idempotent.
- [ ] Ordering is defined per tenant/aggregate where required by the business.
- [ ] Retries, quotas, and concurrency prevent one tenant from exhausting shared resources.
- [ ] Tests cover spoofed tenants, misrouting, recovery across restarts, and duplicate messages.
- [ ] Metrics, logs, and alerts support per-tenant investigation without excessive cardinality.

Tenant-based routing starts with establishing a trusted tenant identity at the business boundary and storing that tenant identity alongside the event. Externalization adapters use that persisted data to resolve logical targets into destinations, while brokers and consumers enforce access checks. Combining routing, isolation, idempotency, retries, and observability lets a Spring Modulith application serve multiple tenants while keeping data and operational boundaries clear.
