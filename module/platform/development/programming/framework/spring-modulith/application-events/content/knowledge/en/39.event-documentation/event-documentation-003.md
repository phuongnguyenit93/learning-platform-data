# Consumer Catalog

In an event-driven system, a single event can be consumed by multiple listeners within the application or multiple external services. As the number of modules, topics, and consumers grows, development teams need to know who is receiving which event, through which mechanism, with which contract version, and who is responsible when errors occur. A **consumer catalog** is a structured inventory of event subscribers that helps manage dependencies, contract changes, operations, and incident investigation.

This catalog should cover both internal Spring Modulith consumers and broker-based consumers such as Kafka. An in-application listener can be identified by module and bean/method; an external consumer is typically identified by service, topic, and consumer group. The two types differ in implementation, yet both require a clear owner, purpose, contract, delivery semantics, and lifecycle.

## 1. Why a consumer catalog is needed

When a producer changes an event, the first question is usually who is using that event. Without an inventory, development teams might only know about consumers active in the current environment while missing monthly batch jobs, replay workers, data pipelines, or temporarily paused partner applications.

A consumer catalog helps to:

- Assess impact before changing an event schema or deprecating a field.
- Know which modules or services depend on an event.
- Find the owner responsible for handling errors and approving changes.
- Govern consumer groups, topics, partitions, and access permissions.
- Evaluate version compatibility and rollout plans.
- Monitor retries, dead-letter queues, lag, and processing SLAs.
- Identify stale, duplicate, or unused consumers.
- Support replays, migrations, and data audits.

The catalog is not just a list of topics. One topic can be read independently by multiple consumer groups; one logical consumer can read multiple topics; one module can have multiple listeners for the same event. Therefore, document the relationships among event, subscription, and consumer explicitly rather than collapsing everything into a single line with a topic name.

## 2. Distinguishing producer, event, subscription, and consumer

The following entities should be distinguished:

| Entity | Meaning | Example |
|---|---|---|
| Producer | Component that emits the event | Orders module |
| Event contract | Data contract and business meaning | OrderPaid v2 |
| Destination | Where the event is published | Logical target or Kafka topic |
| Subscription | Registration to receive an event/destination | Listener OrdersProjection receiving OrderPaid |
| Consumer | Component performing the processing | Listener bean or Inventory service |
| Consumer group | Group of instances sharing the load of a Kafka subscription | inventory-projection |
| Owner | Responsible team or role | Team Inventory |

In Spring Modulith, an internal consumer can be a method annotated with `@ApplicationModuleListener` or another suitable listener. Publications are tracked per listener, so two different listeners in the same module can act as two independent subscribers.

With Kafka, a consumer group represents a logical subscription whose instances share partitions. Instances in the same group generally do not each receive every record once per instance; they divide the work. Two different groups can independently read the same topic.

Do not treat the event class name, logical target, topic, and consumer group as the same identifier. They sit at different layers and have different lifecycles.

## 3. Scope to inventory

A complete catalog should include the following consumer types:

- Internal listeners within the same Spring Modulith application.
- Consumer services reading from Kafka or another broker.
- Workers processing events from an inbox or staging database.
- Batch jobs, scheduled jobs, and replay tools reading historical events.
- Data warehouses, analytics pipelines, and search indexers.
- Integration adapters for partner systems.
- Temporary consumers supporting migrations, backfills, or reconciliations.
- Operational consumers such as audit, notification, or monitoring.

Do not inventory only currently running consumers. A scheduled job might not appear in telemetry for weeks yet still be a valid subscriber. Combine source code, deployment configurations, topic ACLs, schema registries, integration documentation, and owner confirmation.

Explicitly record the consumer's state: `planned`, `active`, `deprecated`, `paused`, or `retired`. A paused consumer may still need to read backlog data when resumed; this state affects retention and replay plans.

## 4. Minimum required fields

Each consumer should have a record with the following fields:

| Group | Field | Purpose |
|---|---|---|
| Identity | Consumer ID | Stable identifier in the catalog |
| Identity | Name | Human-readable subscriber name |
| Ownership | Owner team/contact | Responsible team |
| Ownership | Business purpose | Reason the consumer needs the event |
| Source | Producer/module | Module emitting the event |
| Contract | Event type and version | Event type and supported schema/contract version |
| Subscription | Logical target/topic | Destination from which the consumer reads |
| Subscription | Consumer group | Group ID if using a broker |
| Implementation | Module/service and handler | Code location performing processing |
| Processing | Delivery semantics | At-least-once, retries, idempotency |
| Processing | Ordering/key | Key or sequence requiring ordering |
| Operations | Retry/DLT policy | Failure and poison-event handling |
| Operations | SLA/lag target | Processing time and backlog thresholds |
| Security | Data classification/access | Data classification and read permissions |
| Lifecycle | Status/deprecation date | State and retirement plan |
| Governance | Last reviewed | Most recent time the owner confirmed the entry |

Not every field applies to every consumer. For example, an internal listener has no Kafka group ID; a consumer reading a compacted topic may need to document tombstone semantics. Keep the catalog schema consistent, allowing non-applicable fields to be omitted or left blank with a reason.

## 5. Stable consumer identifiers

A Consumer ID must remain stable across deployments and not depend on instance IDs or pod names. Instances can be created and destroyed automatically; the catalog describes the logical subscription.

Examples:

~~~text
orders.order-summary-listener
inventory.stock-reservation-consumer
analytics.order-events-sink
operations.event-replay-worker
~~~

If a service has two independent subscriptions with different policies or owners, create two consumer IDs. If multiple instances in the same group merely share the load of one subscription, usually record a single consumer entry with the group ID and treat instance count as runtime information.

Do not use individual people's names as long-term owners. Record the responsible team or role and a managed operational contact channel. When staff changes, consumer ownership should not disappear.

## 6. Cataloging internal Spring Modulith consumers

For internal consumers, record the module owning the handler, the event type, the listener method, and processing semantics. Example:

~~~java
package com.example.inventory;

@Component
class StockProjectionListener {

    @ApplicationModuleListener
    void on(StockReserved event) {
        // Update Inventory's read model.
    }
}
~~~

A corresponding catalog entry might contain:

- Consumer ID: inventory.stock-projection.
- Consumer kind: modulith-listener.
- Producer module: inventory or the actual event-emitting module.
- Event type: StockReserved.
- Handler: StockProjectionListener#on.
- Transaction behavior: handled according to `ApplicationModuleListener` semantics and current configuration.
- Idempotency: event ID or aggregate version used to prevent duplicate processing.
- Owner: team owning the Inventory module.

Do not infer the producer module from the consumer's package. Record the actual event-emitting module according to the contract. If an event is emitted from another module, that is a dependency that must be reflected in the catalog.

The Spring Modulith Event Publication Registry tracks publications per listener. When an event has multiple listeners, each publication must be investigated per corresponding subscriber. The consumer catalog helps map listener IDs/handlers to owners and business purposes.

## 7. Cataloging Kafka consumers

For external consumers, additional transport details should be recorded:

- Applicable Kafka cluster or environment.
- Physical topic and event type/schema version.
- Consumer group ID.
- Owning service and deployment.
- Expected partition assignment/concurrency.
- Key strategy and ordering requirements.
- Deserializer/schema registry subject.
- Offset/acknowledgment policy.
- Retry topic or dead-letter topic.
- ACL principal and topic/group read permissions.

For instance, a consumer group can have multiple instances dividing partitions. The catalog describes the group as a logical subscription and can link to the deployment/service managing those instances.

If a service reads multiple topics within the same group, record each topic subscription or use a single consumer entry with an explicit destination list. Do not record only the group ID while omitting topics, because a group can subscribe to multiple streams with different contracts.

## 8. YAML catalog example

A structured record can be represented as follows:

~~~yaml
consumerId: inventory.stock-projection
name: Stock projection listener
kind: modulith-listener
status: active

ownership:
  team: inventory-platform
  contact: "#inventory-oncall"
  purpose: Update inventory read model after reservation is confirmed

subscription:
  producerModule: inventory
  eventType: StockReserved
  contractVersion: 1
  logicalTarget: inventory.stock-reserved.v1
  topic: null
  consumerGroup: null

implementation:
  module: inventory
  handler: StockProjectionListener#on
  processingMode: after-commit

delivery:
  semantics: at-least-once
  idempotencyKey: eventId
  orderingKey: reservationId
  retryPolicy: bounded-retry
  deadLetterDestination: inventory.stock-projection.quarantine

operations:
  ownerSla: 2m
  dashboard: inventory-event-consumer
  lastReviewed: 2026-11-25
~~~

This is an illustrative example, not a configuration automatically read by Spring Modulith. Fields such as `contact`, `dashboard`, `SLA`, and `status` are organization-managed metadata. For internal listeners, `topic` and `consumerGroup` may not apply; use `null` or omit the fields according to the agreed catalog schema.

Never store secrets, credentials, or real payloads in the catalog. Record only secret reference names or permission management systems if needed.

## 9. Linking consumers to event contracts

A consumer entry should point to a specific contract rather than simply saying "reads order events". Record:

- Stable event type.
- Supported contract/schema versions.
- Required and optional fields used by the consumer.
- Enum values or unknown-value behavior.
- Meaning of timestamps, amounts, currencies, and identifiers.
- Whether older events are supported via upcasters.
- Whether new fields can be ignored.
- Policy for handling incompatible payloads.

If a consumer only supports v1, the catalog should make this explicit so the producer knows when v1 can stop being emitted. If a consumer supports both v1 and v2 via an upcaster, document the support scope and verified code version.

Do not treat a deserializer not throwing an exception as proof that the consumer understands the contract correctly. A consumer can parse a payload yet misinterpret units or semantics. Contract tests must verify data meaning as well.

## 10. Delivery semantics and idempotency

The catalog should specify how the consumer handles redelivery:

| Semantics | Meaning to document |
|---|---|
| At-most-once | Events may be lost if acknowledged before processing completes |
| At-least-once | Events may be delivered multiple times; the handler must be idempotent |
| Exactly-once within Kafka scope | Explicitly describe transactions and Kafka-to-Kafka scope; does not include external databases by default |
| Manual acknowledgment | Commit/ack timing is controlled by the handler or container |

Document the idempotency key or deduplication mechanism. For database consumers, an inbox table unique on consumer ID and event ID can be used; for state projections, an aggregate version guard can be used.

If an event triggers external side effects such as sending emails, processing payments, or calling APIs, the catalog should state the idempotency key at the target system or the reconciliation procedure. Do not write generic "exactly once" when only producer idempotence or consumer group offsets are in place.

## 11. Ordering, partitions, and concurrency

Some consumers must process events in aggregate order; others only need the final state. The catalog should document:

- Ordering scope: global, per aggregate, per key, or none required.
- Key used for routing.
- Whether a version/sequence exists.
- Maximum concurrency or how partitions are distributed.
- Behavior when encountering a version gap or stale event.
- Whether processing can run in parallel across different aggregates.

For example, a consumer updating inventory by reservation ID may require ordering within each reservation. An analytics consumer can tolerate parallel processing if its aggregations are idempotent.

Do not infer global ordering from Kafka. Kafka guarantees ordering within a single partition; multiple partitions do not have a single global order. If the catalog states ordering is per aggregate, also document the key strategy and conditions under which it is guaranteed.

## 12. Retry, quarantine, and dead-letter ownership

Every consumer needs an owner for failed work. The catalog should record:

- Retryable error categories.
- Max attempts and backoff policy.
- Deadline or maximum time an event may wait.
- Quarantine/DLT destination.
- Owner receiving alerts.
- Investigation and replay runbook.
- Skip or compensation conditions, if applicable.

A dead-letter topic may be monitored by multiple operational groups; explicitly state who is responsible for deciding to replay, fix data, or skip. Do not treat a record landing in a DLT as business completion.

For internal Spring Modulith listeners, the Event Publication Registry can help locate incomplete publications and resubmit them. The catalog should document the handler owner and corresponding recovery procedure. The registry does not replace the application's retry policy or quarantine store.

## 13. Security and data classification

A consumer can access sensitive data even when it uses only a few fields. The catalog should specify:

- Data classification of the event.
- Sensitive fields used by the consumer.
- Processing purpose and access justification under internal policy.
- Kafka ACL/topic/group permissions or internal access rights.
- Permitted consumption environments.
- Masking and log redaction rules.
- Retention of copies or read models created by the consumer.

Apply least privilege: consumers should only be allowed to read the topics and groups they need. Do not grant cluster-wide read permissions merely for convenience. For internal listeners, controlling module dependencies and package boundaries helps restrict where a contract can be used.

Do not put payloads, tokens, customer secrets, or personal data into the catalog. When referencing schemas or data dictionaries, link to access-controlled documents.

## 14. Lifecycle: planned, active, deprecated, and retired

The consumer catalog should reflect the subscription lifecycle:

| State | Meaning | Transition condition |
|---|---|---|
| Planned | Designed but not yet receiving production events | Owner, contract, and rollout are defined |
| Active | Supported and able to receive events | Deployed with monitoring in place |
| Paused | Intentionally paused | Backlog, retention, and resume plan exist |
| Deprecated | Announced for shutdown | Replacement or migration plan exists |
| Retiring | Shifting traffic or draining backlog | Verified that new consumer has taken over |
| Retired | No longer a valid subscription | ACLs, deployments, and docs cleaned up per policy |

Do not mark a consumer retired simply because no activity was seen for a short period. A scheduled consumer might run only monthly or activate only during replays. Confirm with the owner and observe over a sufficiently long window.

When retiring a consumer, inspect group lag, last committed offsets, retry/DLT backlogs, access permissions, dashboards, alerts, schema support, and integration docs. If the consumer might be re-enabled later, retain sufficient retention or archives for recovery.

## 15. Discovering and maintaining the catalog

An inventory can be built by combining multiple sources:

1. Source code: find `@ApplicationModuleListener`, `@EventListener`, `@KafkaListener`, and consumer adapters.
2. Configuration: topics, group IDs, deserializers, retries, and listener containers.
3. Modulith metadata: module ownership, named interfaces, and event contracts.
4. Broker metadata: topics, consumer groups, ACLs, and runtime lag.
5. Schema Registry: subjects, schema versions, and compatibility.
6. Deployment metadata: services, namespaces, owners, and schedules.
7. Runtime telemetry: active consumers, throughput, and lag.
8. Owner reviews: confirm scheduled, replay, or infrequently run consumers.

No single source is complete on its own. Source code may contain undeployed consumers; broker telemetry misses stopped consumers; ACLs may retain stale permissions after a subscriber has been retired. Cross-check sources and mark the verification level of each record.

Update the catalog in the same pull request that changes an event subscription. When adding a listener, changing a topic, updating a group ID, or retiring a consumer, require updating owner, contract version, and operational details in the same change.

## 16. Detecting undeclared or stale consumers

Warning signs that warrant investigation include:

- A consumer group appears on the broker with no catalog entry.
- The catalog lists an active consumer with no matching deployment or source code.
- A consumer reads a topic that does not belong to a registered event contract.
- A topic has a consumer with no clear owner.
- Group lag grows without a dashboard or runbook.
- A consumer retains ACLs after being retired.
- Legacy schemas remain supported without knowing which consumer still needs them.
- Multiple consumers build the same projection or perform the same side effect for no clear reason.

These signs are leads, not automatic conclusions. A consumer may run on a schedule or use environment-specific group IDs. Before deleting an entry, revoking ACLs, or retiring a topic, confirm with the owner and check the replay window.

## 17. Using the catalog when changing an event

Before changing an event schema or logical target:

1. Find all consumers subscribed to that event.
2. Identify the owner and criticality of each consumer.
3. Check supported consumer versions and whether older events still need to be read.
4. Classify backward/forward compatibility of the change.
5. Sequence the rollout of consumers and producers.
6. Plan dual-read, dual-write, upcasting, or topic versioning if required.
7. Monitor consumer lag, errors, and fallbacks during the transition period.
8. Retire the old contract only after every consumer has migrated and owners confirm.

The catalog also helps identify which consumers require testing when a producer changes. If a consumer cannot be tested in the same repository, contract fixtures or integration contract tests should be maintained across the boundary between the two systems.

## 18. Consumer entry review template

When reviewing a new or modified consumer, reviewers should confirm:

- Is the Consumer ID stable and unique?
- Are the owner and business purpose clear?
- Are the producer module, event type, and contract version accurate?
- Are the logical target/topic and consumer group correct?
- Is the handler or service implementation specified?
- Are delivery semantics and idempotency described?
- Are ordering, keys, and concurrency appropriate?
- Do retries, DLT/quarantine, and replays have an owner?
- Have data classification, ACLs, and retention been reviewed?
- Are SLAs, dashboards, alerts, and runbooks available?
- Are status and `lastReviewed` up to date?

If a field is currently unknown, explicitly record `TBD` with an owner and target completion date. Do not leave placeholders indefinitely without clear ownership to resolve them.

## 19. Consumer catalog governance checklist

A consumer catalog can be considered effective when:

- It covers internal listeners, broker consumers, batch jobs, replays, and downstream pipelines.
- Every consumer has a stable ID, owner, and business purpose.
- Event contracts, versions, and producers are accurately linked.
- Topics/logical targets and group IDs are recorded separately.
- Delivery semantics, idempotency, ordering, and retries are documented.
- Security, data classification, and retention information are included.
- Lifecycle status and deprecation plans are maintained.
- Source code, broker metadata, and owner reviews are reconciled.
- Every subscription change updates the catalog in the same review workflow.
- A process exists for handling unowned, stale, or inactive entries.
- The catalog can be used for impact analysis prior to migrations and during incident response.

A consumer catalog serves as the dependency map of event flows. By accurately documenting subscribers, owners, contracts, transports, and recovery procedures, development teams know who is affected by an event change, whom to coordinate with, and where to monitor after rollout. Keeping the catalog in sync with source code and reviewing it periodically allows a Spring Modulith system to grow without losing track of dependent event consumers.
