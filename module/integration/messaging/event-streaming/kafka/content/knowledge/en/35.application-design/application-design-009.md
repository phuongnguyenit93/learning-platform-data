# Managing Topic, Schema, and Consumer Group Ownership

In a Kafka system spanning multiple domains and engineering teams, topics, schemas, and consumer groups require clear owners. Lacking ownership often leads to duplicate topic names, schema changes breaking older consumers, unrelated applications accidentally sharing a consumer group, or no one being accountable when data is retained too long or consumer lag climbs.

Ownership means operational and governance accountability for a resource—not exclusive read rights. The domain team emitting events is responsible for meaning, quality, and data contracts. The Kafka platform team is responsible for cluster health, availability, security, and shared policies. Each consumer application team is responsible for its consumer group, processing progress, offsets, and side effects. One topic can be read independently by many consumer groups.

## 1. Defining Ownership Boundaries

### 1.1. Three Layers of Responsibility

| Resource | Primary Owner | Responsibilities |
|---|---|---|
| Topic and event contract | Event-producing domain/team | Defining name, key, event semantics, schema, business-driven retention, and compatible changes |
| Kafka cluster and policies | Platform/data infrastructure | Brokers, KRaft, replication, ACL framework, quotas, capacity, monitoring, backup/restore, and upgrades |
| Consumer group | Team owning the consuming application | `group.id`, record processing, offsets, retry/DLQ, lag, scaling, idempotency, and access permissions |
| Schema Registry subject | Producer domain with dependent consumers; platform operates Registry | Registration workflow, compatibility checks, versioning, and schema change permissions |

A single team may wear multiple hats in smaller systems, yet responsibilities should still be documented separately. For example, the Orders team owns `commerce.orders.events`; the Payments team can read it with its own group, but cannot unilaterally alter the topic's schema or retention.

### 1.2. Topic Ownership Does Not Mean Consumer Ownership

The producer/domain defines the event contract and keeps event semantics stable. Consumers choose their own subscriptions and manage their own offsets. Never place multiple independent services into one shared consumer group merely because they read the same topic: members of a group split partitions, so each record is normally processed by only one member. If Payments and Analytics both need every event, they need two distinct groups.

```mermaid
flowchart LR
    P[Orders producer<br/>Domain owner] --> T[(commerce.orders.events)]
    T --> G1[payments-service<br/>group: payments-v1]
    T --> G2[analytics-pipeline<br/>group: analytics-v1]
    T --> G3[search-indexer<br/>group: search-v1]
    R[Schema Registry<br/>subject + versions] --- P
    R --- G1
    R --- G2
```

In this diagram, the topic has one domain owner and multiple consumer groups. Each group tracks its own offsets; Payments finishing a record never removes it from Analytics.

## 2. Designing and Registering Topics

### 2.1. Traceable Naming Conventions

Topic names should identify the domain, entity or stream, and purpose. A common convention is:

```text
<domain>.<entity>.<event-or-purpose>

commerce.orders.events
commerce.payments.events
identity.users.changes
logistics.shipments.commands
```

Standardize one convention organization-wide. Avoid putting personal names, pod names, temporary environments, or sensitive data into topic names. If one cluster spans environments, isolate via clusters or namespaces; if environment prefixes are used in topic names, enforce one consistent pattern.

Distinguish events from commands. Events describe what happened (`orders.created`), whereas commands request an action (`orders.create`). Never mix events and commands in the same topic, as consumers cannot cleanly reason about semantics and retry policies.

Do not create a new topic for every small schema tweak. Compatible changes can stay on the same topic while bumping the schema version. Create a new versioned topic only when semantics, key/partitioning, retention, security boundaries, or incompatible migrations require separation—and pair it with a dual-publish/bridge plan and retirement date for the old topic.

### 2.2. Ownership Registry per Topic

Every topic needs a record maintained alongside infrastructure code or a data catalog, capturing at minimum:

| Field | Example | Purpose |
|---|---|---|
| Topic | `commerce.orders.events` | Resource identifier |
| Owner team | `commerce-orders` | Team accountable for contract and producer operations |
| Contact/on-call | Team rotation or support channel | Escalation point during data issues or incidents |
| Purpose | Order lifecycle events | Prevents unintended reuse |
| Key | `orderId` | Defines partitioning and ordering |
| Schema subjects | `commerce.orders.events-value` | Links contract to the Registry |
| Data classification | Internal / Confidential / PII | Drives ACLs, masking, and retention |
| Retention/cleanup | 7 days, `delete` | Retention duration and delete/compact policy |
| Replication/availability | RF, min ISR, SLA | Durability and availability targets |
| Consumers | Service names and group IDs | Tracks downstream dependencies |
| Lifecycle | Active, deprecated, sunset date | Governs changes and retirement |

A catalog does not replace ACLs or broker configuration. It tells operators who approves changes and which consumers must be notified.

### 2.3. Controlled Topic Provisioning

In production, provision topics through IaC, pipelines, or platform provisioning workflows. Never rely on `auto.create.topics.enable` to let applications create topics implicitly on first access, as defaults may yield inappropriate partition counts, replication factors, or retention.

Example topic creation via CLI:

```bash
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --create \
  --topic commerce.orders.events \
  --partitions 12 \
  --replication-factor 3 \
  --config cleanup.policy=delete \
  --config retention.ms=604800000 \
  --config min.insync.replicas=2
```

These values are illustrative: 12 partitions, replication factor 3, and 7-day retention. Size partitions for throughput, consumer parallelism, ordering keys, and growth. Replication factor must fit broker count; `min.insync.replicas` must be less than or equal to replication factor and paired with `acks=all` when producers require in-sync replica acknowledgements.

Verification command:

```bash
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --topic commerce.orders.events
```

Inspect partition leaders, replicas, ISR, and topic configs after provisioning. `--partitions` sets initial partition count; increasing partitions later can change key-to-partition mappings and disrupt key ordering, so never treat partition expansion as a harmless change.

### 2.4. Selecting Partition Keys and Retention by Contract

When events for an order must stay ordered, use `orderId` as the key so matching keys route to the same partition. Kafka guarantees order within a partition, not across an entire topic. Skewed key distributions can create hot partitions; measure real key distributions and throughput.

Cleanup policies depend on data semantics:

- `cleanup.policy=delete`: retains logs by time or size and deletes older segments; fits bounded event histories.
- `cleanup.policy=compact`: keeps the latest value per key across compaction runs; fits changelogs/state snapshots, not complete event histories.
- `cleanup.policy=compact,delete`: combines compaction with time/size retention limits per policy.

Retention must account for replay, consumer recovery, incident investigation, compliance rules, and personal data. If a consumer can be down for days, retention shorter than the outage causes the consumer to miss data. Compacted topics require careful key, tombstone, and tombstone-retention design.

## 3. Governing Schemas as Data Contracts

### 3.1. Schemas Define Structure and Semantics

A schema defines field names, types, required/optional status, defaults, and serialization rules. Kafka stores raw bytes; producers and consumers must agree on serializers and deserializers. Schema Registry versions schemas for Avro, Protobuf, or JSON Schema and enforces compatibility before accepting new versions.

Simple Avro event example:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.commerce.events",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "createdAt", "type": "string"},
    {"name": "currency", "type": ["null", "string"], "default": null}
  ]
}
```

A schema cannot capture all business meaning on its own. Contracts must also document timestamp timezones/formats, currency units, null semantics, event ID rules, key semantics, and emission triggers. Two structurally compatible schemas can still break consumers if the producer silently changes a field's meaning without changing its name or type.

### 3.2. Subjects and Naming Strategies

Schema Registry organizes schemas under subjects. Under the common default `TopicNameStrategy`, value subjects follow `<topic>-value` and key subjects follow `<topic>-key`. Thus `commerce.orders.events` uses `commerce.orders.events-value` and `commerce.orders.events-key`.

Other naming strategies group schemas by record name or topic/record name. This choice defines compatibility scope: topic-scoped subjects bind the contract to one topic, whereas record-name subjects let schemas span multiple topics while requiring tighter version coordination across consumers. Choose a strategy before production launch; switching strategies later creates new subjects and bypasses prior compatibility history.

### 3.3. Compatibility Modes and Change Rules

Common compatibility modes:

| Mode | General Meaning | When Used |
|---|---|---|
| `BACKWARD` | New schema can read data written with the previous schema | Consumers upgrade before producers |
| `BACKWARD_TRANSITIVE` | New schema is backward-compatible with all prior versions | Old data must be replayed through new consumers |
| `FORWARD` | Older consumers/schemas can read data written with the new schema per format rules | Producers upgrade before consumers |
| `FULL` | Both backward- and forward-compatible with the previous version | Producers and consumers deploy out of sync |
| `FULL_TRANSITIVE` | Compatible in both directions across all prior versions | Guarantees needed across entire schema history |
| `NONE` | No compatibility checks enforced | Only during tightly controlled migrations |

Exact compatibility rules depend on serialization format and serializer/deserializer behavior. In Avro, adding a field with a default usually preserves backward compatibility; deleting fields or changing types requires careful reader/writer resolution checks. Never assume optional fields are automatically safe under every JSON Schema or Protobuf rule.

Changes that are usually safer:

- Adding fields with format-appropriate defaults/optionality.
- Preserving existing field names and meanings.
- Configuring consumers to ignore unknown fields where supported.

Changes that risk breaking contracts:

- Removing or renaming fields consumers rely on.
- Changing data types or making incompatible nullability changes.
- Altering unit, currency, timestamp, or status semantics while keeping the same field name.
- Changing keys or partitioning strategies without a migration plan.

In CI pipelines, test registering candidate schemas against Registry compatibility checks before deploying producers. Run contract tests against fixtures of old and new versions, and deploy consumers capable of reading new schemas first when rollout relies on backward compatibility.

### 3.4. Pre-Registering Schemas Before Publishing

In production, schemas can be managed through a migration pipeline: lint/compatibility check, schema registration, subject/version verification, and only then producer deployment. Once pre-registered, disable implicit registration in serializers:

```yaml
spring:
  kafka:
    properties:
      schema.registry.url: https://schema-registry.example.internal
    producer:
      properties:
        auto.register.schemas: false
```

Place properties on the serializer/producer settings appropriate to your library; the snippet illustrates Spring Boot configuration. Ensure required schemas are registered under the exact expected subject before producers start. Leaving `auto.register.schemas=true` allows the first message sent to register an unreviewed schema version.

Restrict schema registration/modification permissions to approved pipelines or service owners. Runtime consumers normally need only schema read access. Configure subject-level or global compatibility policies and document who can approve exceptions.

## 4. Managing Consumer Groups by Application

### 4.1. group.id Represents a Logical Subscription

`group.id` identifies a consumer group and its offset namespace. Multiple instances of the same application share one `group.id` to split partitions and scale throughput. Two independent applications need distinct group IDs so each receives every record at its own pace.

```yaml
spring:
  kafka:
    consumer:
      group-id: payments-service-v1
      enable-auto-commit: false
      auto-offset-reset: earliest
```

Here, `payments-service-v1` is the Payments logical subscription. Four replicas of that service all use this group ID so Kafka distributes partitions across them. Analytics must use `analytics-pipeline-v1`, never `payments-service-v1`.

Never embed pod names in `group.id` for a load-sharing consumer group, as every pod would form its own group and read the entire topic. Conversely, never share one group ID across distinct applications that each need every record.

### 4.2. Group Naming and Lifecycle Management

Group IDs should identify a stable application or subscription rather than an operator name or ephemeral hostname. You may version a group ID when launching a new logical subscription for independent replay, understanding that a new group starts with fresh offsets and may re-read all retained data.

Before changing `group.id`, clarify your goal:

- Scaling the same consumer application: keep the group ID and adjust replica count.
- Onboarding a new application that needs all events independently: create a new group ID with an explicit offset reset policy.
- Replacing a consumer while preserving progress: reuse the group ID after stopping the old consumer and verifying assignments/offsets.
- Replaying data: create a new group or run a controlled offset reset after confirming side effects and idempotency.

`auto.offset.reset` applies only when a group has no valid committed offset or its offset falls out of log bounds. Setting `earliest` does not rewind a group that already has committed offsets. To replay an existing group, stop the consumer group and run an explicit offset reset workflow.

Never delete a consumer group merely to clear lag alerts on a dashboard. Before deleting or resetting a group, confirm the service is stopped, current offsets are recorded/reconciled, and the business owner approves skipping or replaying records.

### 4.3. Partitions, Concurrency, and Ordering

Within a consumer group, each partition is assigned to at most one consumer member at a time. Useful active consumers generally cannot exceed the subscribed partition count. Raising concurrency beyond partition count leaves extra consumers idle.

Spring Kafka configures listener container concurrency like this:

```yaml
spring:
  kafka:
    listener:
      concurrency: 4
```

This sets the number of consumer threads/containers for the listener; it does not guarantee four active threads will process records if the topic only has two partitions. Balance concurrency against partition counts, CPU, database pools, and downstream limits. If one application declares multiple listeners in the same group, review subscriptions carefully to avoid unintended partition assignments.

Ordering is guaranteed only within a partition. When consumers process asynchronously, track and commit completion order per partition; never commit a higher offset while an earlier record is still running. Changing partition counts can remap keys to different partitions for new records, so do not assume lifetime per-key ordering survives partition resizing.

## 5. Enforcing Ownership with ACLs and Quotas

### 5.1. Separate Principals per Service

Assign each producer and consumer service its own principal, such as `User:orders-producer` and `User:payments-consumer`. Grant least-privilege permissions by role:

- Producers need `Write` and usually `Describe` on topics; topic creation/alteration belongs to provisioning identities.
- Consumers need `Read` and `Describe` on topics, plus `Read` on their own consumer groups to manage offsets and group membership.
- Schema registration pipelines need write permissions on subjects/schemas per Registry policy.
- Runtime consumers typically need only schema read access.

Illustrative ACL commands for producer and consumer:

```bash
# Allow producer to write to Orders topic
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --add --allow-principal User:orders-producer \
  --operation Write --operation Describe \
  --topic commerce.orders.events

# Allow consumer to read Orders topic
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --add --allow-principal User:payments-consumer \
  --operation Read --operation Describe \
  --topic commerce.orders.events

# Restrict consumer to Payments group
kafka-acls.sh --bootstrap-server kafka-1:9092 \
  --add --allow-principal User:payments-consumer \
  --operation Read \
  --group payments-service-v1
```

Exact syntax and effective permissions depend on the authorizer, Kafka version, and cluster settings. Some operations require additional cluster or resource permissions; always verify effective ACLs after applying them. Never grant `--cluster` or `All` to runtime services simply to silence temporary authorization errors.

### 5.2. Controlled Prefix ACLs

When one domain owns multiple topics sharing a prefix, prefix ACLs can simplify grants. Keep prefixes narrow enough that a service cannot accidentally access another domain's topics. Periodically audit ACLs against the ownership and consumer catalog.

Schema Registry usually enforces its own authentication and authorization rather than inheriting Kafka topic ACLs. Secure Registry endpoints, scope subject permissions, and use proper credentials/TLS on producers and consumers. Never commit credentials into source code or repository configuration files.

### 5.3. Quotas and Resource Limits

Topic owners and consumer owners should partner with platform teams to configure quotas per principal or client ID. Quotas stop a malfunctioning or spiking service from saturating broker capacity. Monitor byte rates, request rates, throttle times, and consumer fetch throughput, scaling quotas only in line with cluster capacity.

## 6. Contract and Ownership Change Process

Any schema, topic, or group change should follow an auditable workflow:

1. **Proposal:** owner states purpose, affected topics/subjects/groups, rationale, and target date.
2. **Dependency analysis:** check the catalog to identify all consuming groups and owners impacted.
3. **Compatibility check:** run Registry compatibility checks and contract tests against prior schemas.
4. **Rollout plan:** sequence consumer/producer deployments, dual-read/dual-publish if required, and deprecation windows.
5. **Provisioning:** apply topic config, ACL, schema, or group policy updates via approved pipelines.
6. **Rollout:** deploy via canary or rolling updates while monitoring serialization errors, authorization errors, lag, and throughput.
7. **Verification:** confirm consumer groups stabilize, subjects carry expected versions, new data processes cleanly, and zero contract errors occur.
8. **Decommissioning:** remove legacy topics, subjects, ACLs, or groups only after confirming zero active dependencies and fulfilled retention/replay obligations.

### 6.1. Example Compatible Schema Migration

Suppose `OrderCreated` initially has `eventId`, `orderId`, and `createdAt`, and needs `salesChannel`:

1. Add `salesChannel` compatibly for your format with an appropriate default or optionality.
2. Register the new schema and verify compatibility in CI.
3. Deploy consumers able to read both older records without the field and newer records with it.
4. Deploy producers populating `salesChannel`.
5. Monitor deserialization errors and consumer lag.
6. Remove legacy fallback code only after retained history and all consumers meet the new contract.

Never drop an old field in the same deployment while older consumers are still running. Schema Registry checks structural compatibility, not every consumer's business logic—contract tests remain essential.

### 6.2. Example Consumer Group Change

Suppose you are replacing `payments-service-v1` with a new processing version:

- To preserve progress continuously, roll out the new version within the same group carefully after checking logic and assignment compatibility while both versions run concurrently.
- To run side-by-side for comparison, create `payments-service-shadow-v1` with read access; the shadow group tracks independent offsets, with external side effects disabled or directed to test sinks.
- To replay from the start, create a new group with `auto.offset.reset=earliest` or execute a controlled offset reset after verifying idempotency and replay capacity.

Never run two versions with incompatible business interpretations in the same group without a rollout plan. Sharing a group splits partitions; it does not broadcast records to each version.

## 7. Monitoring Ownership and System Health

| Scope | Metrics / Signals | Responsible Owner |
|---|---|---|
| Topic | Partition count, bytes in/out, retention, under-replicated partitions, disk usage | Domain with platform |
| Producer | Send errors, retries, request latency, serialization errors, unauthorized errors | Producer/domain owner |
| Schema | Compatibility failures, registrations, version drift, deserialization errors | Domain owner and Registry operator |
| Consumer group | Per-partition lag, rebalance rate, commit failures, processing latency | Consumer application owner |
| Security | ACL changes, authorization failures, credential expiry, quota throttling | Platform/security with service owner |
| Lifecycle | Ownerless topics/groups, inactive consumers, unused schema subjects | Catalog owner and platform |

Attach clear owners and runbooks to every alert. Rising lag requires checking whether producer rates jumped, consumer throughput dropped, partitions skewed, or downstream dependencies slowed. Never blame the platform team for every lag spike when the cause is a slow database query inside a consumer.

## 8. Pre-Production Ownership Checklist

- [ ] Topic follows naming conventions and has a documented domain owner in the catalog.
- [ ] Purpose, key, schema subject, data classification, retention, and lifecycle are recorded.
- [ ] Partition count, replication factor, min ISR, and cleanup policy are reviewed.
- [ ] Schema compatibility policies are set and checked in CI.
- [ ] Producers hold write access only to assigned topics; topic creation/alteration belongs to provisioning identities.
- [ ] Each logical consumer has its own `group.id`; replicas of one app share that `group.id`.
- [ ] Every consumer group has an owner, lag alerts, retry/DLQ policy, and replay procedure.
- [ ] Topic, group, and Schema Registry ACLs follow least privilege.
- [ ] Quotas and cluster capacity match projected load.
- [ ] Dependent consumers are cataloged with a notification workflow for contract changes.
- [ ] Deprecation and sunset plans exist for legacy topics, schema subjects, and groups.

Strong ownership turns Kafka into an integration platform with explicit contracts: domains own their events, platform teams protect and run clusters, and each consumer group owns its processing progress. When topics, schemas, and groups have accountable owners and transparent change workflows, teams ship independently while keeping compatibility and operations safe.
