# Topic Naming Conventions, Ownership, and Domain Partitioning

## Objectives

A topic is the boundary of storage and record distribution in Kafka. As the number of producers, consumers, and business domains grows, inconsistent topic names or topics without clear ownership make systems difficult to operate: engineering teams do not know who owns the data, consumers misunderstand contracts, access control becomes hard to govern, and obsolete topics are never retired on time.

This lesson guides you through designing topic names, assigning owners, separating topics by bounded context, and managing topic lifecycles. After this lesson, you will be able to:

- Name topics concisely and stably to convey the business domain and stream purpose.
- Define topic boundaries based on ownership, event contracts, partition keys, retention, and access permissions.
- Distinguish responsibilities among data owners, producer owners, consumer owners, and the Kafka platform team.
- Maintain a topic metadata catalog, configure ACLs, and manage deprecation.
- Recognize anti-patterns such as shared unowned topics, per-consumer topics, or topics mixing unrelated domains.

## 1. A Topic Is the Boundary of a Data Stream

A topic is a log composed of partitions. Producers write records to the topic; consumers read records by offset. A topic typically represents a data stream with stable business meaning, such as an order lifecycle or payment transactions.

A topic should not be treated merely as the name of a database table, a service, or a consumer. It is a data distribution contract between the domain emitting events and the systems consuming them.

```mermaid
flowchart LR
    subgraph Commerce[Commerce Domain]
      Order[Order Service]
      OrdersTopic[(commerce.orders.events.v1)]
      Order -->|publish| OrdersTopic
    end
    OrdersTopic --> Analytics[Analytics]
    OrdersTopic --> Fulfillment[Fulfillment]
    OrdersTopic --> Notification[Notification]
```

In this example, Order Service is the primary producer and the Commerce domain owns the meaning of order events. Analytics, Fulfillment, and Notification are independent consumers. Having three consumers does not require creating three identical topics; each consumer uses its own consumer group to read the same stream for its purpose.

A topic should have clear enough boundaries to answer: which domain owns the data, who defines its semantics, which key partitions records, how long records are retained, who may read/write, and who coordinates contract changes.

## 2. Topic Naming Rules

Kafka topic names have length and character restrictions. Under Kafka naming rules, a name must be non-empty, must not exceed 249 characters, and must not be `.` or `..`; allowed characters are ASCII letters, digits, periods (`.`), underscores (`_`), and hyphens (`-`). Names are technically case-sensitive, though lowercase should be standardized for readability and to avoid confusion.

Kafka also warns that mixing periods and underscores in topic names can cause JMX metric name collisions because certain metrics represent dots and underscores indistinguishably. Pick one separator style and apply it consistently; the convention in this lesson uses periods.

### 2.1. Recommended Naming Template

A practical template is:

```text
[<environment>.]<domain>.<entity>.<stream-kind>[.v<major>]
```

Where:

- `environment`: include only when multiple environments share one Kafka cluster. If dev, staging, and production run separate clusters, do not repeat environment in the name.
- `domain`: business domain owning data semantics, e.g., `commerce`, `payments`, `inventory`, `shipping`.
- `entity`: main aggregate or business object, e.g., `orders`, `payments`, `shipments`.
- `stream-kind`: purpose of the stream, e.g., `events`, `commands`, `cdc`, `snapshots`, or `compacted` if agreed internally.
- `v<major>`: contract/topic version when introducing stream-level breaking changes.

Examples:

| Topic | Meaning |
|---|---|
| `commerce.orders.events.v1` | Order lifecycle events owned by Commerce |
| `payments.transactions.events.v1` | Payment transaction events |
| `inventory.stock.events.v1` | Inventory stock changes |
| `shipping.shipments.events.v1` | Shipping and delivery events |
| `integration.erp.orders.cdc.v1` | Order CDC data captured from ERP |
| `analytics.orders.daily.v1` | Daily aggregated data published by Analytics |
| `prod.commerce.orders.events.v1` | Variant with environment prefix when sharing a cluster |

Topic names should express stable meaning rather than volatile implementation details. For example, `commerce.orders.events.v1` is more stable than `order-service-db-orders-table-stream`, because services or table names may be refactored while stream semantics stay unchanged.

### 2.2. What Not to Put in Topic Names

- Consumer or consumer group names: topics are shared streams, not private to one consumer.
- Pod names, hostnames, IPs, deployment regions, or creation dates: operational metadata changes and belongs in config/catalogs.
- Personal names, emails, customer PII, order numbers, or sensitive data.
- Sprint names, ticket IDs, or service release versions.
- Database table names unless explicitly part of a public contract.

Avoid overly generic names like `events`, `data`, `messages`, or `topic1`, and avoid cramming full descriptions into names where they become unreadable or exceed limits. Also avoid creating separate topics solely because a new consumer was added.

## 3. Defining Topic Boundaries by Business Domain

A bounded context is a boundary within which terminology, rules, and domain models have consistent meaning. A topic should belong to one clear bounded context so producers and consumers share a unified contract.

For example, `OrderCreated`, `OrderPaid`, and `OrderCancelled` can coexist in `commerce.orders.events.v1` if they belong to the order lifecycle and share key `orderId`, retention policies, access rights, and compatible contract evolution. Consumers distinguish event types via the `eventType` field in the envelope.

Conversely, do not put `PaymentCaptured` and `StockReserved` into the orders topic just because they occur during the same checkout flow. Those two events belong to the Payments and Inventory domains, each with its own owner, access permissions, and business rules. Order Service can consume those events and emit `OrderPaid` or `OrderConfirmed` as a Commerce event once order state actually changes.

### 3.1. When Should Events Share a Topic?

Records can share a topic when most of the following hold true:

- Same business domain and single owner accountable for semantics.
- Same partition key or same record distribution rule.
- Compatible ordering and throughput needs addressable with the same partition count.
- Similar retention and compaction policies.
- Same data classification and access policies.
- Contract evolves under the same compatibility rules.
- Consumers need to read the records as one correlated stream.

For instance, `OrderCreated`, `OrderAddressChanged`, and `OrderCancelled` can share `commerce.orders.events.v1` if all use `orderId` as key and consumers need per-order change ordering.

### 3.2. When Should Topics Be Split?

Split topics when significant differences exist in:

- **Owner or bounded context:** another domain owns data semantics and quality.
- **Partition key / ordering:** record types require different keys or incompatible ordering guarantees.
- **Retention:** transactional events require longer retention than debug logs or transient state.
- **Cleanup policy:** append-only event streams using `delete` require different handling from latest-state-per-key topics using `compact`.
- **Security:** one consumer group may read payment data while being barred from customer PII.
- **Throughput and SLA:** high-volume telemetry should not disrupt low-latency order streams.
- **Contract:** schemas or semantics evolve independently without shared compatibility rules.

Do not mechanically enforce one event type per topic. Too many tiny topics inflate partition management, ACLs, monitoring, and retention overhead. Conversely, one giant topic spanning unrelated domains creates tight coupling and weakens access control. Choose boundaries based on contracts and operational needs.

## 4. Distinguishing Events, Commands, CDC, and State Data

Stream names should indicate record kind because semantics and consumption patterns differ.

| Stream Kind | Meaning | Example Name |
|---|---|---|
| Domain events | Facts that have already happened in a domain | `commerce.orders.events.v1` |
| Commands | Requests asking a component to perform an action | `commerce.orders.commands.v1` |
| CDC | Changes captured from a source database/log | `integration.erp.orders.cdc.v1` |
| Snapshot/state | Latest state per key or data snapshots | `inventory.stock.snapshot.v1` |
| Derived/analytics | Data computed from one or more source streams | `analytics.orders.daily.v1` |

A domain event describes what happened (`OrderPaid`); a command describes what is requested (`CancelOrder`). Never mix the two because commands can be rejected or fail, whereas events represent confirmed occurrences. CDC records reflect data-layer changes and often carry table names, operations, and before/after images; they are not automatically equivalent to business domain events.

Compacted topics retain the latest value per key and fit state/changelogs or lookup tables. Append-only event topics typically keep event history per retention policy. Choosing `cleanup.policy` is a data semantics and lifecycle decision, not just a technical knob.

## 5. Assigning Owners and Responsibilities

Every topic needs one clear owner ultimately accountable for its contract and data lifecycle. Multiple teams may operate or contribute, yet one single point of contact must be accountable when schemas break, data stops flowing, consumers need changes, or topics are deprecated.

| Role | Responsibilities |
|---|---|
| Domain/data owner | Defines event meaning, data quality, contract, data classification, and business retention policy |
| Producer owner | Emits records matching schema, key, timestamp, and semantics; handles publish failures; communicates contract changes |
| Consumer owner | Registers consumption purpose, manages consumer groups/offsets, handles errors, and prevents abnormal load |
| Kafka platform team | Provides clusters, quotas, replication, capacity, monitoring, backup/recovery, and operational standards |
| Security/data governance | Approves access rights, data classification, compliance requirements, and audits |

In smaller teams, one team may wear multiple hats. Even then, the metadata catalog should record who the primary owner is and how to reach them. Kafka ACLs define which principals may perform actions; ACLs do not automatically indicate business ownership.

### 5.1. Topic Metadata Catalog

Kafka has no built-in standard `owner` property across clusters and topics. Store ownership and contract metadata in a catalog, IaC repository, or metadata file managed alongside code. Example:

```yaml
topic: commerce.orders.events.v1
domain: commerce
owner: team-commerce
producer:
  service: order-service
  contact: commerce-oncall
purpose: Events describing confirmed changes in the order lifecycle
key: orderId
eventTypes:
  - OrderCreated
  - OrderAddressChanged
  - OrderPaid
  - OrderCancelled
dataClassification: internal
retention: 7d
cleanupPolicy: delete
schemaSubject: commerce.orders.events.v1-value
consumers:
  - team-fulfillment
  - team-analytics
  - team-notification
lifecycle: active
```

This is an illustrative metadata catalog entry, not a YAML configuration file Kafka reads natively. Fields like `owner`, `purpose`, `contact`, `dataClassification`, and consumer lists belong in the catalog/repository; attributes like retention and cleanup policy must stay synchronized with actual topic configuration.

At minimum, a catalog should record topic name, domain, owner, producer, purpose, key/partitioning, schema/contract, classification, retention, cleanup policy, registered consumers, SLA, and lifecycle status. You can add creation date, last review date, and deprecation plans.

## 6. Keys, Partitions, and Data Contracts

Topic names describe streams; keys govern which partition receives each record. When events of the same order must be read in sequence, producers should consistently use `orderId` as the key for every event belonging to that order.

Example envelope:

```json
{
  "eventId": "evt-2001",
  "eventType": "OrderPaid",
  "eventVersion": 1,
  "occurredAt": "2026-11-20T10:15:30Z",
  "aggregateId": "O-2001",
  "data": {
    "orderId": "O-2001",
    "paymentId": "P-9001",
    "amount": 1250000,
    "currency": "VND"
  }
}
```

This record is sent with key `O-2001`. Consumers inspect `eventType` to dispatch handlers. Avoid putting entire payloads or PII inside keys; keys should be stable, compact, and partitioning-friendly.

When increasing partition counts, key hashing may map keys to different partitions than before depending on the partitioner and partition count. Hence, increasing partitions is not harmless when applications depend on key-based ordering. Owners must assess impact, particularly for stateful or strictly ordered streams.

Schema version and topic version are distinct concepts. Compatible optional fields can be added to a schema without creating a new topic. Consider a `v2` topic only for incompatible semantics or contract changes requiring an independent migration window. Schema Registry compatibility policies (if used) must still be managed separately.

## 7. Managing Access Permissions by Ownership

Topic ownership must pair with least-privilege producer/consumer permissions. Typically:

- Producer services receive `Write` access on topics managed by their domain owner.
- Consumer services receive `Read` access once a valid consumption use case is registered.
- Consumer groups receive corresponding permissions so consumers can read/commit offsets by group.
- Only platform operators or authorized automation hold permissions to create, delete, and alter topic configurations.

Illustrative ACL examples for producers and consumers:

```bash
# Allow order-service to write to the orders topic
kafka-acls.sh --bootstrap-server localhost:9092 \
  --add --allow-principal User:order-service \
  --operation Write --topic commerce.orders.events.v1

# Allow fulfillment to read the topic and use its own consumer group
kafka-acls.sh --bootstrap-server localhost:9092 \
  --add --allow-principal User:fulfillment-service \
  --operation Read --topic commerce.orders.events.v1

kafka-acls.sh --bootstrap-server localhost:9092 \
  --add --allow-principal User:fulfillment-service \
  --operation Read --group fulfillment-orders
```

ACL syntax and principal authentication depend on cluster security settings. Run commands with an appropriately privileged admin account and verify ACLs afterward. Never grant `All` to every service merely to silence authorization errors quickly.

Kafka ACLs normally apply at the topic/group level and do not filter individual records by `tenantId` inside payloads. If tenants require strict data isolation, evaluate separate topics/clusters or an application authorization layer; do not assume using tenant ID as key creates a security boundary.

## 8. Creating and Inspecting Topics with CLI

Example creating an order events topic in a lab cluster:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create \
  --topic commerce.orders.events.v1 \
  --partitions 6 \
  --replication-factor 3 \
  --config cleanup.policy=delete \
  --config retention.ms=604800000
```

In this example, retention is seven days. Partition count and replication factor are illustrative; size them based on throughput, parallel consumers, storage, broker topology, and durability requirements. A single-broker lab cluster cannot create a topic with replication factor 3; when practicing on a single-node cluster, use `--replication-factor 1`.

Inspect topic and partitions:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic commerce.orders.events.v1
```

Inspect topic configuration:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name commerce.orders.events.v1 \
  --describe
```

To update retention, e.g., extending to 14 days:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name commerce.orders.events.v1 \
  --alter --add-config retention.ms=1209600000
```

After making changes, re-read the configuration and update the metadata catalog/IaC accordingly. Never update only the catalog while forgetting the live cluster, or tweak the cluster manually without updating declarative configuration.

## 9. Topic Lifecycle Workflow

A new topic should pass through an auditable review process:

1. **Proposal:** producer owner documents use case, bounded context, event types, key, partitioning, throughput, and planned consumers.
2. **Owner assignment:** domain/data owner accepts accountability for semantics, contract, quality, and lifecycle.
3. **Contract design:** agree on envelope, schema, compatibility, timestamps, key, and invalid-event handling.
4. **Operational approval:** finalize retention/cleanup, replication, partition count, quotas, classification, and ACLs.
5. **Provisioning:** create the topic via IaC/automation per platform standards; avoid manual ad-hoc production topic creation by developers.
6. **Catalog registration:** record owner, producer, purpose, contract, consumers, SLA, and review date.
7. **Monitoring:** track traffic, partition skew, consumer lag, storage, publish errors, access rights, and owner contacts.
8. **Periodic review:** confirm owner and consumers remain active, retention fits, and data still serves a purpose.
9. **Deprecate and delete:** announce deprecation, measure usage, give consumers migration time, verify zero remaining dependencies, then delete under change management.

Do not delete a topic solely because consumer lag is 0 or no traffic was observed briefly. A topic may serve seasonal workloads, backfills, or infrequent batch consumers. Owners must confirm with registered teams and review long-term telemetry before deprecating.

## 10. Versioning and Deprecation

Do not bump the topic version for every added field. Under backward-compatible schema evolution, producers can add optional fields while older consumers keep working. A `v2` topic is typically warranted for breaking changes such as:

- Changing an event's meaning or a field's unit of measurement.
- Changing the partition key or partitioning logic in ways that break ordering.
- Altering the envelope/serialization so older consumers can no longer decode records.
- Changing stream semantics such that consumers must process data differently.

When `v2` is necessary, follow a migration plan:

- Publish the new contract and the sunset date for `v1`.
- Create the new topic, configure retention/partitions/ACLs, and register the owner.
- Transition producers via controlled dual-publishing or an appropriate bridge/republisher.
- Let consumers migrate and validate results, guarding against duplicate side effects.
- Monitor `v1` usage, issue deprecation notices, and delete only after the owner confirms completion.

Dual-publishing can generate duplicate records downstream; consumers need idempotency on `eventId` or suitable deduplication. Do not maintain two parallel topics indefinitely without an owner and clear migration exit criteria.

## 11. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| One topic named `events` for every domain | Unclear semantics, overly broad ACLs, conflicting schemas and retention | Split by bounded context and contract |
| A dedicated duplicate topic per consumer | Inflates operational overhead, duplicates data, hard to synchronize | Use one owned stream with independent consumer groups; split only for distinct retention/security/throughput |
| Unowned topic | Nobody handles broken schemas, incidents, or deprecation | Require owner/contact in catalog before production |
| Naming topics after internal tables or services | Database/service refactoring forces stream renames and creates coupling | Name after domain and public semantics |
| One topic holding events from multiple domains | Conflicting owners, keys, ACLs, retention, and contracts | Have each domain emit its own events; other domains consume and emit domain-owned outcomes |
| Embedding PII/tenant/customer info in topic names | Leaks sensitive details into logs, metrics, dashboards, and ACLs | Keep sensitive fields inside controlled payloads; isolate tenants at the security layer |
| Increasing partitions arbitrarily | Can alter key-partition mapping and disrupt ordering | Evaluate partitioning and migration before increasing |
| Deleting topics immediately when traffic is low | Loses data needed for replay/audit or seasonal consumers | Verify usage, retention, owner, and consumers before deprecation |

## 12. Pre-Creation Design Checklist

Before promoting a topic to production, confirm you can answer:

- Does the topic name follow naming grammar and avoid sensitive data?
- Which bounded context owns the topic? Who is the ultimate accountable owner?
- Which producers may write? Which consumers have valid registered use cases?
- Do included event types share key, ordering, retention, cleanup, and data classification?
- Is the key stable and aligned with required aggregate ordering?
- Are schema compatibility and versioning strategy clearly defined?
- Have partition count, replication factor, `min.insync.replicas`, throughput, and quotas been sized?
- Do retention or compaction settings match replay, audit, and storage requirements?
- Do ACLs restrict access to exact producers, consumers, and consumer groups?
- Does the catalog list purpose, contact, SLA, consumers, and lifecycle status?
- Are dashboards and alerts set up for traffic, consumer lag, partition skew, and disk usage?
- Is there a deprecation plan and designated approver for deletion?

## 13. Practice Exercises and Self-Check

### Practice A — Design Topics for an E-Commerce System

A platform has Order, Payment, Inventory, Shipping, and Analytics services. Propose topics for the following events:

- Order created, address updated, and cancelled.
- Payment confirmed or refunded.
- Inventory reserved or released.
- Order packed and delivered.
- Daily revenue reports.

For each topic, document domain, owner, producer, key, event types, retention, cleanup policy, and expected consumers. Explain why some events belong together while others should be separated.

### Practice B — Create Catalog Entry and ACLs

1. Pick one topic from your design, e.g., `commerce.orders.events.v1`.
2. Create a metadata catalog entry following Section 5.1.
3. Create the topic on a lab Kafka cluster with a replication factor matching your broker count.
4. Read back topic config with `kafka-configs.sh --describe`.
5. Grant Write permission to the producer and Read permission to a consumer group.
6. Verify an unauthorized principal is denied access.
7. Cross-check the catalog against live cluster settings and record the owner accountable for changes.

### Self-Check Questions

1. Why should a topic represent a stream with stable semantics rather than a specific consumer?
2. When can `OrderCreated`, `OrderPaid`, and `OrderCancelled` share one topic?
3. Why does `PaymentCaptured` typically belong in a Payments-owned topic rather than an orders topic?
4. Can Kafka ACLs replace metadata owner records in a catalog? Explain.
5. Why should schema version and topic version not be treated as identical?
6. What risks emerge when increasing partitions on a topic with key-based ordering?
7. Why is low traffic alone insufficient reason to delete a topic?

## Conclusion

Well-chosen topic names communicate business domain and stream purpose. Topic boundaries should reflect ownership, contracts, keys/ordering, retention, and security. Every production topic needs a clear owner, an auditable catalog entry, least-privilege ACLs, and a governed lifecycle. When applied consistently, multiple domains and consumers can share Kafka while keeping clear data accountability and independent evolution.
