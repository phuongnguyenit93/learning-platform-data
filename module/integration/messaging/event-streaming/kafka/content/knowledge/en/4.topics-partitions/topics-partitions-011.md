# Splitting Topics by Event Type, Security Level, and Data Lifecycle

In Kafka, a topic is the boundary of storage and record distribution. Deciding whether to share one topic across multiple event types or split them into separate topics directly affects consumers, ordering, authorization, retention, compaction, and cluster operations. Good design weighs three questions together: **what kind of data is this, who is allowed to read/write it, and how long must the data persist?**

There is no rule that every event must have its own topic. Events can share a topic when they share security boundaries, storage lifecycles, and operational profiles, especially when they need ordering under the same key. Split topics whenever one of those boundaries diverges significantly or when producer/consumer teams need to deploy, scale, and govern streams independently.

## 1. A Topic Is the Design Boundary of an Event Stream

A topic defines a named stream of records divided into partitions. Each partition is an independently ordered log replicated according to topic configuration. Consumer groups read partitions to process data. Topic names are the primary target for ACLs, retention rules, replication, quotas, monitoring, and deployment pipelines.

Consequently, a topic is not merely a folder for messages. When two types of data share a topic, they generally share:

- The same topic-level retention and cleanup policy.
- The same topic access permissions; standard ACLs do not filter records by event type or payload field.
- The same partition count and replication configuration.
- The same per-partition offset space, consumer subscription unit, and related operational requirements.

Conversely, separate topics can have separate ACLs, retention, cleanup policies, partition counts, and consumer groups. In exchange, when two related events are split into two topics, Kafka provides no total order between them.

```mermaid
flowchart TD
    E["Event emitted"] --> T{"Shared contract, security, and lifecycle?"}
    T -->|Yes, and shared order needed| S["Can share a topic, distinguished by eventType"]
    T -->|No| D["Split into topics aligned with each boundary"]
    D --> A["Business events topic"]
    D --> B["Sensitive data topic"]
    D --> C["Audit / long-retention topic"]
    S --> P["Partition by key to preserve order within key scope"]
    A --> P
    B --> P
    C --> P
```

Start from data boundaries and access permissions, then decide topic names, partition counts, and storage settings.

## 2. Splitting by Event Type and Event Contract

### Grouping Events by Domain and Purpose

Organize topics by domain or stable business stream. For example, in an e-commerce platform:

| Example Topic | Data Type | Typical Producer | Typical Consumers |
|---|---|---|---|
| `commerce.orders.events.v1` | Order lifecycle events | Order Service | Fulfillment, notification, analytics |
| `commerce.payments.events.v1` | Payment events | Payment Service | Order Service, reconciliation |
| `commerce.inventory.events.v1` | Inventory stock changes | Inventory Service | Catalog, reservation |
| `commerce.customer-state.v1` | Latest customer state | Customer Service / CDC | Search index, cache, projection |

Topic names should tell operators the domain, data nature, and contract version at a glance. One convention could be:

```text
<organization>.<domain>.<data-purpose>.v<major>

commerce.orders.events.v1
commerce.customer-state.v1
security.audit-events.v1
```

This is an organizational convention, not mandatory Kafka syntax. Standardize lowercase naming, separators, environment representation, and versioning across the platform. When each environment uses a separate cluster, topic names need not repeat the environment; when multiple environments share a cluster, add namespaces like `dev`, `staging`, or `prod` to prevent cross-environment writes.

### One Topic for Many Event Types vs. One Topic per Type

Multiple event types can share a topic when the record types:

- Belong to the same domain and share the same authorized producers and consumers.
- Share retention, cleanup, replication, and data classification requirements.
- Need ordering across those event types under the same key.
- Can be safely distinguished by consumers via an envelope or schema.

For example, `commerce.orders.events.v1` can carry `OrderCreated`, `OrderConfirmed`, `OrderCancelled`, and `OrderShipped`. Each record carries `eventType`, `eventId`, `aggregateId`, `occurredAt`, and `schemaVersion`. Consumers filter by `eventType` in application code.

Split into a separate topic when an event type has different access permissions, more sensitive payloads, different retention, vastly different emission rates, or independent operational needs. For instance, `PaymentCardAuthorized` containing sensitive card data should not be mixed into a general orders topic readable by order consumers that lack authorization to handle payment details.

| Criterion | Shared Topic | Separate Topics |
|---|---|---|
| Per-key order across event types | Can be preserved in the same partition if key/partitioner align | No global order across topics |
| ACLs | Authorized topic consumers can read every event type in the topic | Permissions can be granted per stream |
| Retention/cleanup | Shared topic configuration | Configured independently |
| Consumers | May need to filter event types | Subscribe only to needed data types |
| Operations | Fewer topics and metadata resources | More topics, partitions, and configs to manage |

Never create a new topic simply because a new consumer arrives. Independent consumers should normally use distinct consumer groups on the same topic; each group reads the stream independently. Creating a topic per consumer inflates operational cost and duplicates data unnecessarily, unless a transformed stream with a distinct contract or lifecycle is genuinely needed.

### Designing the Event Envelope and Schema

When multiple event types share a topic, consumers need a clear way to distinguish them. A JSON envelope might look like:

```json
{
  "eventId": "evt-01JQ8M4Z",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "order-7842",
  "occurredAt": "2026-11-20T10:15:30Z",
  "data": {
    "orderId": "order-7842",
    "customerId": "customer-42",
    "total": 1250000
  }
}
```

This envelope is illustrative; define exact serializers, schemas, and compatibility rules for production systems. Do not infer event type from the topic name if the topic carries multiple event types. When using Schema Registry, choose a subject naming strategy and compatibility policy matching your topic layout; Kafka brokers themselves do not validate payload schemas.

Payload changes should follow agreed compatibility rules, such as adding optional fields with sensible defaults. Topic versioning in the name is helpful for major contract changes or running dual streams during migration; do not spin up a new topic version for every minor backward-compatible change.

## 3. Splitting by Security Level and Access Permissions

### Topics as ACL Boundaries

Kafka ACLs grant permissions to principals on topics and consumer groups. For example, Order Service has write access to the orders topic; Fulfillment has read access using its own group. Payment Service has write access, while designated payment services have read access to the payments topic. Unauthorized consumers cannot read restricted topics when cluster authorization and authentication are properly enabled.

Conceptual permission matrix:

| Principal | Resource | Typical Permissions | Rationale |
|---|---|---|---|
| `User:order-service` | `commerce.orders.events.v1` | Write, Describe | Emit order events |
| `User:fulfillment-service` | `commerce.orders.events.v1` | Read, Describe | Read and fulfill orders |
| `User:payment-service` | `commerce.payments.events.v1` | Write, Describe | Emit payment events |
| `User:reconciliation-service` | `commerce.payments.events.v1` | Read, Describe | Reconcile payments |
| `User:analytics-service` | Approved topics | Read, Describe | Analytics within granted scope |

Consumers also require permissions on their consumer group per the configured authorizer. Holding `Read` on a topic does not automatically grant access to use any group. Grant exact topic and group permissions needed, avoiding broad wildcards like `*` for service accounts without clear operational justification.

Illustrative ACL commands using `kafka-acls.sh` (syntax and authorizer must match your cluster version):

```bash
# Allow order-service to write to the orders topic.
kafka-acls.sh --bootstrap-server broker:9092 \
  --add --allow-principal 'User:order-service' \
  --operation Write --operation Describe \
  --topic commerce.orders.events.v1

# Allow fulfillment-service to read the topic using a specific consumer group.
kafka-acls.sh --bootstrap-server broker:9092 \
  --add --allow-principal 'User:fulfillment-service' \
  --operation Read --operation Describe \
  --topic commerce.orders.events.v1

kafka-acls.sh --bootstrap-server broker:9092 \
  --add --allow-principal 'User:fulfillment-service' \
  --operation Read --group fulfillment-v1
```

These examples are illustrative and require proper TLS/SASL, principal mapping, and authorizer setup before use. In production, manage ACLs as controlled configuration, review changes, and test permissions using actual service accounts.

### Separating Sensitive Data

Topic ACLs apply at the resource level and do not inspect individual payload fields. If a topic mixes general internal data with sensitive personal data, any principal permitted to read the topic can read both record types. Split topics along security boundaries whenever consumer groups hold different clearance levels.

Key practices:

- Emit only fields needed for processing; avoid putting card numbers, tokens, passwords, secrets, or sensitive PII into events unnecessarily.
- Tokenize or encrypt sensitive fields at the application layer when field-level protection exceeds topic ACL granularity.
- Enable TLS for client-broker connections and replication; protect data at rest with platform-appropriate disk/storage encryption.
- Separate principals by service, environment, and role; rotate credentials and revoke access when services decommission.
- Restrict `Create`, `Alter`, `Describe`, `Read`, and `Write` strictly as needed. Do not let every producer freely auto-create arbitrary topics.
- Avoid logging sensitive payloads into application logs, dead-letter topics, or traces without masking policies.

With multi-tenant topics, decide at which layer tenants are isolated. A `tenantId` in keys or payloads aids application routing and filtering, **not security isolation**. When tenants require strict isolation, consider separate topics, principals, clusters, or storage boundaries. Creating one topic per tenant can drastically multiply partitions and metadata overhead, so evaluate operational capacity first.

## 4. Splitting by Data Lifecycle and Storage Policy

Not all data needs the same lifespan. Transactional events may only be needed for a few weeks; audit data requires long retention; state topics keep the latest version per key; ephemeral telemetry needs short retention. Divergent lifecycle requirements are a primary reason to separate topics.

### Time- or Size-Based Retention

With `cleanup.policy=delete`, Kafka deletes older segments according to retention settings. Common configurations:

| Setting | Meaning |
|---|---|
| `cleanup.policy=delete` | Use retention limits to delete old segments |
| `retention.ms` | Data age threshold in milliseconds |
| `retention.bytes` | Per-partition log size limit under delete policy |
| `segment.ms` / `segment.bytes` | Controls segment rolling and when segments become eligible for cleanup |

Retention is a segment-level storage bound, not a millisecond-exact per-record expiration timer. Records can remain longer than the threshold until their segment closes and the cleaner runs. `retention.bytes` applies per partition; total topic size depends on partition count and ingress rate.

### Compaction for Latest State

With `cleanup.policy=compact`, Kafka retains the latest record per key within the compacted portion of the log. This suits state topics, changelogs, or sync tables. Tombstones (non-null key, `null` value) represent deletions; `delete.retention.ms` controls how long delete markers remain before becoming eligible for cleaner removal.

Compaction is not an audit log. Once the cleaner runs, intermediate versions for a key disappear. If you need both latest state and full history, maintain two dedicated streams: a compacted topic for state and an append-only topic with suitable retention/archival for audit or business history.

### Illustrative Lifecycle Matrix

| Topic | Data Shape | Illustrative Cleanup/Retention | Rationale |
|---|---|---|---|
| `commerce.orders.events.v1` | Order events | `delete`, 30 days | Business processing and replay within supported window |
| `commerce.customer-state.v1` | Latest state per key | `compact` | Rapid recovery of projections/caches to current state |
| `security.audit-events.v1` | Audit events | `delete`, 365 days or policy archival | Investigation and retention compliance |
| `commerce.metrics.ephemeral.v1` | Temporary telemetry | `delete`, 3 days | Cap storage and cost |

The durations in the table are examples only. Actual retention must reflect legal, business, replay, storage, cost, and archival needs. Never leave sensitive data retention on Kafka defaults blindly.

### Creating Topics with Different Lifecycle Configurations

You can use the Admin API to declare topics together with distinct settings:

```java
Properties props = new Properties();
props.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");

NewTopic orderEvents = new NewTopic("commerce.orders.events.v1", 12, (short) 3)
        .configs(Map.of(
                TopicConfig.CLEANUP_POLICY_CONFIG, "delete",
                TopicConfig.RETENTION_MS_CONFIG, "2592000000",
                TopicConfig.MIN_IN_SYNC_REPLICAS_CONFIG, "2"));

NewTopic customerState = new NewTopic("commerce.customer-state.v1", 6, (short) 3)
        .configs(Map.of(
                TopicConfig.CLEANUP_POLICY_CONFIG, "compact",
                TopicConfig.DELETE_RETENTION_MS_CONFIG, "86400000",
                TopicConfig.MIN_IN_SYNC_REPLICAS_CONFIG, "2"));

try (AdminClient admin = AdminClient.create(props)) {
    admin.createTopics(List.of(orderEvents, customerState)).all().get();
}
```

The example uses replication factor 3 and `min.insync.replicas=2` to illustrate durability settings. The cluster must have enough brokers, and producers should set `acks=all` when enforcing that ISR acknowledgment policy. The retention numbers correspond to 30 days and 24 hours; replace them with actual requirements. Necessary Kafka Admin/`TopicConfig` and Java collection imports are required.

If a topic already exists, `createTopics` may fail with `TopicExistsException`; updating existing settings is a separate operation via `alterConfigs` or the corresponding Kafka config API. Never assume calling create again updates existing topic settings.

## 5. Partitions, Keys, and Ordering When Topics Are Split

Partitions are Kafka's unit of parallelism and ordering. Within a partition, records are read in strictly increasing offset order. Kafka does not guarantee global order across partitions or across topics.

When multiple event types share a topic, choose the key by the aggregate or entity needing order, e.g., `orderId`. Events `OrderCreated`, `OrderConfirmed`, and `OrderCancelled` for the same order route to the same partition as long as key serialization and partitioner stay consistent. Consumers observe them in append order within that partition.

If each event type is split into separate topics—e.g., `orders.created.v1` and `orders.cancelled.v1`—the same `orderId` may land in different partitions across the two topics. A consumer subscribing to both topics receives no cross-topic ordering guarantee. If business logic must handle out-of-order arrivals, you can:

- Keep event types requiring shared ordering in the same topic with the same key.
- Include `aggregateVersion` or sequence numbers so consumers detect gaps and reorder per business rules.
- Record timestamps/`occurredAt` as domain metadata, without treating timestamps as absolute ordering proof due to clock skew and late arrivals.
- Design state machines to reject or quarantine invalid state transitions.

Partition counts should reflect throughput, parallel consumers, record sizes, processing duration, and broker limits. Splitting topics means allocating additional sets of partitions and replicas. Never inflate partitions merely because event types increased; measure load and size actual capacity. Changing partition counts can remap new keys to different partitions, so weigh the impact on ordering and stateful consumers.

## 6. Reference Architecture Combining All Three Dimensions

Suppose an e-commerce platform has these requirements:

1. Order and fulfillment services must both read order lifecycle events.
2. Payment data must only be accessed by payment and reconciliation services.
3. Customer state must recover quickly by key.
4. Security audit logs require long retention and restricted read access.

The streams can be structured as:

```mermaid
flowchart LR
    O["Order Service"] --> OE[("commerce.orders.events.v1")]
    OE --> F["Fulfillment group"]
    OE --> N["Notification group"]
    P["Payment Service"] --> PE[("commerce.payments.events.v1")]
    PE --> R["Reconciliation group"]
    C["Customer Service"] --> CS[("commerce.customer-state.v1")]
    CS --> IDX["Search / Cache projection"]
    SEC["Security services"] --> AU[("security.audit-events.v1")]
    AU --> AUD["Restricted audit consumers"]
```

In this design:

- The orders topic is shared by event types with aligned permissions and lifecycle; consumer groups read independently.
- The payments topic is isolated due to sensitive payloads and distinct permissions.
- The `customer-state` topic uses compaction to retain latest state per key; tombstones signal deletion.
- The audit topic has long retention and dedicated principals; if retention exceeds practical Kafka storage, archive to appropriate long-term storage per policy.

Some consumers may still read multiple topics. In those cases, applications must handle the absence of cross-topic ordering and apply appropriate schemas, retries, and idempotency. Splitting topics establishes governance boundaries; it does not automatically create cross-topic transactions or cross-topic ordering.

## 7. Anti-Patterns When Splitting Topics

**One topic for all data.** Simple initially, but rapidly causes ACL, retention, schema, filtering, and storage headaches. Consumers granted read access can observe data outside their authorization scope.

**One topic per consumer.** Duplicates data and configuration when consumer groups already let multiple applications read independently. Only create downstream topics when a distinct contract, transformed dataset, security boundary, or lifecycle is required.

**One topic per event type without distinct boundaries.** Over-splitting explodes topic/partition counts, ACLs, dashboards, alerts, and deployments. It also forces consumers to join streams lacking shared ordering. Group related event types when contracts, security, and lifecycles align.

**Using topic names as the sole security control.** Naming a topic `private` or `internal` stops nobody from reading it. Enforce real authentication, authorization, ACLs, TLS, and secret management.

**Putting `tenantId` in payloads and calling it tenant isolation.** Consumers permitted to read the topic can read every tenant's payload. True isolation requires appropriate access boundaries.

**Using compaction on audit data.** Compaction drops older key versions and may purge tombstones. Keep full histories in append-only audit streams or archives with dedicated retention.

**Relying on default retention blindly.** Data may expire before consumers recover, or persist longer than data-protection policies allow. Size retention from replay windows, lag, legal holds, capacity, and archival needs.

## 8. Topic Design Workflow Before Implementation

For each new data stream, document these decisions:

1. **Purpose and contract:** which domain owns the events, which event types belong in the stream, who produces and consumes, and how schemas/versions evolve?
2. **Ordering and key:** which aggregate needs ordering, how is the key serialized, and are partitioners consistent across producers?
3. **Security:** does it hold sensitive data, which principals write/read, which groups are used, and is a separate topic/cluster boundary needed?
4. **Lifecycle:** how long must replay be supported, `delete` or `compact`, how long are tombstones retained, and what archival or deletion policies apply?
5. **Capacity:** expected throughput, partition count, replication factor, `min.insync.replicas`, storage, and parallel consumers?
6. **Operations:** who owns the topic, who manages ACLs, how are lag and disk monitored, and how are schema evolution and migrations handled?

### Pre-Production Topic Checklist

- [ ] Topic name reflects domain, data purpose, and contract version per shared conventions.
- [ ] Event types are grouped/split based on contract, ordering, security, and lifecycle.
- [ ] Key is stable and enforces aggregate ordering; consumers do not assume cross-topic order.
- [ ] ACLs grant least privilege to exact principals, topics, and consumer groups; auth/authz are enabled.
- [ ] Payloads include only needed fields; sensitive fields are minimized or protected at the right layer.
- [ ] `cleanup.policy`, `retention.ms`, `retention.bytes`, or `delete.retention.ms` match storage goals.
- [ ] Replication factor, `min.insync.replicas`, and producer `acks` match durability needs.
- [ ] Partition count is sized from load and processing capacity, not inflated per event type.
- [ ] Schema compatibility, migration plan, retry/DLQ, and consumer idempotency are in place.
- [ ] Ownership, dashboards, alerts, runbooks, and archival/deletion processes are documented.

Splitting topics properly lets Kafka mirror domain boundaries, access controls, and data lifecycles. Group events whose contracts, security, and retention align—especially when they share key ordering; split them when permissions, lifespans, or operational profiles diverge. Then finalize partitions, replication, ACLs, and schemas so each topic serves as a durable, operable contract.
