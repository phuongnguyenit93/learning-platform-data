# Message flow

A message flow is the path of a message or event from its originating component to one or more receiving components, covering creation, serialization, transmission, routing, buffering, queuing, validation, processing, retries, storage, and deletion. Messages may be synchronous requests, asynchronous events, commands, webhooks, notifications, stream records, queued messages, or inter-service exchanges.

In data flows and trust, a message flow reveals which boundaries business data and instructions cross, who can send or receive them, which brokers intermediate them, which consumers act on them, and how long messages persist. An internal queue is not automatically a trusted zone. If a producer is compromised, messages can carry forged data, dangerous commands, or malicious payloads to many consumers. If a broker or consumer is misconfigured, sensitive data can be read, replayed, routed across tenants, or retained beyond its original purpose.

The objective is to map producers, brokers, topics/queues, routing, consumers, schemas, identities, permissions, trust boundaries, and message lifecycles. Define which messages may traverse each channel, who can publish/subscribe, what data payloads contain, how integrity and confidentiality are protected, delivery semantics, retry/replay behavior, retention, and audit evidence. This lesson applies to both synchronous and asynchronous architectures, from API requests to event streaming.

## 1. What Is a Message Flow?

A message flow describes how information or instructions move between components in a system. Messages may be sent directly to an endpoint, accepted and distributed by a broker, or appended to a stream for multiple consumers to read.

A flow should answer:

- **Producer:** which component creates the message and owns its content?
- **Channel:** does the message travel over an API, queue, topic, stream, webhook, or another protocol?
- **Broker/router:** which component receives, stores, filters, and routes the message?
- **Consumer:** which component reads and executes the message?
- **Identity:** how do producers and consumers prove their identity?
- **Authorization:** who can publish, consume, acknowledge, purge, or replay?
- **Payload/schema:** what data does the message carry and what format does it follow?
- **Delivery:** is the message delivered at-most-once, at-least-once, or under other semantics?
- **Lifecycle:** how is the message retried, retained, replayed, dead-lettered, and deleted?
- **Trust boundary:** which administrative domains or trust levels does the message cross?

Message flows encompass both the data plane and the control plane. The data plane carries actual payloads; the control plane governs topic creation, schema changes, routing rules, consumer groups, retention, connectors, and subscriptions. Anyone permitted to alter the control plane can redirect or expose data without directly reading messages.

## 2. Distinguishing Requests, Commands, Events, and Notifications

Different message types carry distinct business semantics:

| Type | Meaning | Example |
|---|---|---|
| Request | Request to process and usually await a response | API call, RPC |
| Command | Instruction telling a consumer to execute an action | `CreateInvoice`, `DisableAccount` |
| Event | Notification of a fact that already happened | `PaymentSettled`, `UserCreated` |
| Query | Request to read data | `GetOrderStatus` |
| Notification | Alert delivered to a person or system | Email, SMS, push event |
| Stream record | Record in a continuous sequence of events | Telemetry, audit event |
| Webhook | HTTP callback sent when an event occurs | Payment provider callback |

Commands trigger side effects; events describe facts that occurred. Avoid letting unauthenticated events masquerade as commands causing consumers to perform sensitive operations without authorization and validation. Consumers must understand the message type semantics rather than inferring actions solely from topic names.

## 3. Components in a Message Flow

| Component | Responsibility | Security Questions |
|---|---|---|
| Producer | Creates payloads and emits messages | Who can spoof or emit invalid data? |
| Serializer | Converts objects to bytes/strings | Are schemas and types handled safely? |
| Gateway/edge | Receives requests or webhooks | Are senders verified, rate-limited, and validated? |
| Broker | Stores, routes, and delivers messages | How are ACLs, encryption, retention, and isolation configured? |
| Topic/queue | Categorizes and distributes messages | Who publishes/subscribes and manages configs? |
| Consumer | Reads and processes payloads | Are sources verified and replays prevented? |
| Schema registry | Manages schemas/versions | Who can register or modify schemas? |
| Connector/bridge | Moves messages across systems | How are credentials and trust mapped? |
| DLQ/retry store | Holds failed messages | How are sensitive payloads protected and deleted? |
| Observability | Captures logs, metrics, and traces | Are payloads or credentials exposed? |

A single message may traverse multiple brokers or connectors. Every hop requires clear ownership, protocol, identity, authorization, encryption, and retention.

## 4. Message Flow Diagrams and Trust Boundaries

Example of a simple event-driven architecture:

```mermaid
flowchart LR
    P[Producer service] --> V[Validation and schema]
    V --> B[Message broker]
    B --> T[Topic / queue]
    T --> C1[Consumer A]
    T --> C2[Consumer B]
    C1 --> R1[Business resource A]
    C2 --> R2[Business resource B]
    B --> D[Dead-letter queue]
    P -. identity .-> I[Identity and policy]
    C1 -. identity .-> I
    C2 -. identity .-> I
    B --> O[Audit and observability]
```

In real diagrams, mark trust boundaries between producer and broker, broker and consumer, tenants, network zones, cloud accounts, regions, organizations, or vendors. Include secondary paths such as retry queues, DLQs, replay tools, backups, archives, connectors, and data lakes.

Do not map only the happy path. Error and operational paths frequently retain payloads longer or expose them to broader operator access than the primary path.

## 5. Synchronous vs. Asynchronous

**Synchronous** flows typically keep request and response within one interaction, where the caller waits for a result or timeout—for example HTTP APIs, RPCs, and database queries.

**Asynchronous** flows decouple when a producer sends from when a consumer processes. A broker may persist messages and deliver them when consumers are ready—for example queues, pub/sub, event streams, and retried webhooks.

| Characteristic | Synchronous | Asynchronous |
|---|---|---|
| Response timing | Usually within the same request | Potentially later |
| Coupling | Caller depends on callee availability | Producer decoupled from consumer |
| Intermediate storage | Typically not required | Typically uses queues/streams |
| Retries | Caller or proxy retries | Broker/producer/consumer retries |
| Duplicates | Possible on request retries | Common under redelivery |
| Observability | Request traces | Correlation across multiple services |
| Specific risks | Timeouts, request smuggling, proxy trust | Replay, poison messages, retention, DLQ |

Synchronous does not imply safer, and asynchronous does not imply more reliable. Choose based on business semantics, fault tolerance, and security requirements.

## 6. Producer Identity and Message Origin

Consumers need to know which producer—or at least which trust domain—originated a message. Broker authentication verifies only the connecting principal; it does not prove every field in the payload is valid.

Controls:

- Assign dedicated identities per producer or producer group sharing a trust boundary.
- Authenticate producers via workload identity, certificates, SASL, or equivalent mechanisms.
- Restrict publish permissions to specific topics/queues.
- Never let producers assert fields like `trusted=true` or `approvedBy` in place of server-side proof.
- Record the producer principal and channel in audit metadata.
- Verify webhook senders using provider-published signatures or authentication schemes.
- Separate event-publishing identities from broker-administration identities.

If a broker allows multiple producers to publish to one topic, consumers must not trust payloads based solely on the topic name. Determine each producer's trust level and validate data by source.

## 7. Consumer Identity and Subscription Authorization

Consumers need dedicated identities so brokers and resource servers can restrict privileges. A consumer that only reads one topic must not hold permissions to read the entire cluster or administer ACLs.

Review:

- Does the consumer have its own principal or share credentials?
- Which topics can it subscribe to?
- Does it have read, acknowledge, commit-offset, purge, or replay rights?
- Can another principal hijack or modify its consumer group?
- Can the consumer create topics or change retention?
- Can it access DLQs or archives unnecessarily?
- When a consumer is decommissioned, are subscriptions and credentials revoked?

Separate publish, consume, topology management, and broker administration permissions. Producers generally do not need consume access to their own messages; consumers generally do not need rights to create users or alter policies.

## 8. Brokers, Topics, Queues, and Streams

Brokers intermediate and manage messages. Queues usually deliver each message to one consumer or worker in a group; pub/sub topics fan out across multiple subscriptions; streams persist records sequentially by partition and let consumers replay within a retention window. Exact semantics depend on the platform.

Review:

- Do topics/queues have owners and purposes?
- Does naming indicate environment, domain, and classification?
- Are dev/test/prod and tenants separated?
- Are ACLs enforced at cluster, namespace, topic, subscription, or consumer-group level?
- How are retention, compaction, TTL, and maximum message size configured?
- Who can create, delete, re-partition, route, or bind?
- Does replication or cross-region mirroring expand trust boundaries?

Never treat an internal broker as a default trusted zone. A broker is a high-value asset authorized to read, retain, copy, and distribute many types of data.

## 9. Topic and Queue Naming and Ownership

Channel names should support classification, ownership tracking, and policy enforcement without leaking sensitive information unnecessarily.

A naming convention might look like:

```text
<organization>.<domain>.<environment>.<event-or-command>
```

Illustrative examples:

- `commerce.orders.prod.order-created`
- `finance.billing.staging.invoice-requested`
- `platform.identity.prod.account-disabled`

Each channel needs an owner, purpose, data classification, producer list, consumer list, schema, retention, and support contact. Avoid vague names like `events`, `misc`, `temp`, or `all-services`, which obscure permission scope and incident impact.

## 10. Message Schemas and Contracts

Schemas define structure, data types, required fields, constraints, and message semantics. Producer-consumer contracts must specify how schemas evolve without causing legacy consumers to misinterpret data.

Controls:

- Use versioned, owned schemas.
- Validate messages at both producer and consumer.
- Define required/optional fields, enums, and size limits.
- Prevent fields of unknown origin from driving authorization decisions.
- Maintain controlled compatibility policies.
- Review changes to sensitive fields and routing fields.
- Block malicious or overly deep schemas that exhaust resources.
- Audit the schema registry and separate read/write permissions.

Schema validation verifies structure, not business truth. Consumers still must verify ownership, tenant, state transitions, and producer authorization.

## 11. Serialization and Deserialization Safety

Messages are commonly serialized as JSON, Avro, Protobuf, XML, CBOR, or binary formats. Consumers must treat received data as untrusted input until source and semantics are verified.

Principles:

- Prefer schema-backed formats with actively maintained parsers.
- Limit payload size, nesting depth, collection lengths, and decompression ratios.
- Avoid deserialization that can instantiate arbitrary classes or trigger gadget chains.
- Never enable broad polymorphic typing on payloads from untrusted producers.
- Handle encoding, Unicode, nulls, and duplicate fields consistently.
- Reject unsupported types/versions per policy.
- Test parsers against malformed or truncated inputs.
- Never pass message values into shells, SQL, or templates without safe context handling.

Even JSON introduces risks through parser differentials, oversized payloads, huge numbers, duplicate keys, or unexpected types. Every consumer requires independent limits and validation.

## 12. Message Envelopes and Metadata

An envelope wraps the payload with metadata, which may include:

- `message_id`: unique message identifier.
- `correlation_id`: links related requests or workflows.
- `causation_id`: message or action that caused the current message.
- `producer_id`: producer or service identity.
- `tenant_id`: verified tenant boundary.
- `schema_version`: contract version.
- `created_at` and `expires_at`: creation and expiration timestamps.
- `trace_id`: observability link.
- `content_type`: payload format.
- `delivery_attempt`: attempt count, if reliably supplied by the broker.

Never trust self-asserted producer metadata when it affects authorization or tenant isolation. Brokers may attach authenticated metadata; consumers must distinguish trusted transport metadata from payload fields.

## 13. Authentication and Authorization at the Broker

Brokers must authenticate producers, consumers, and operators. Authorization must restrict actions by channel and resource.

Practices:

- Enable authentication; disable anonymous access in sensitive environments.
- Use TLS/mTLS or appropriate SASL mechanisms.
- Grant ACLs per principal and specific topic/queue.
- Separate publish, consume, create, alter, delete, and admin rights.
- Restrict wildcard ACLs and superusers.
- Protect broker credentials inside a secret manager.
- Audit ACL, user, role, listener, and network policy changes.
- Enforce authorization across every listener and protocol.

An internal listener should never skip authentication merely because it sits inside a private network. Network segmentation is a supplemental layer, not a replacement for identity and ACLs.

## 14. Producer-to-Broker and Broker-to-Consumer Encryption

TLS protects messages across network hops but does not automatically encrypt data stored by the broker or processed by consumers. Define encryption in transit, at rest, and end-to-end.

Review:

- Do producers verify broker certificates/hostnames?
- Do consumers verify the broker?
- Do all listeners, replication links, and connectors enforce TLS?
- Do broker storage, disks, backups, and archives enforce encryption at rest?
- Are keys separated by tenant or classification?
- Is end-to-end payload encryption needed when brokers must not read contents?
- Is key rotation compatible with messages still within retention?

When using end-to-end encryption, brokers still need routing metadata; keep sensitive data out of headers and topic names. Manage decryption keys at consumers under least privilege.

## 15. Payload Integrity, Signatures, and Authenticity

TLS secures a single connection, but does not always preserve message origin proof across multiple brokers, archives, or connectors. For messages crossing multiple trust boundaries, use message signatures or MACs.

Design:

- Define canonical representation prior to signing.
- Sign payload alongside critical metadata such as message ID, tenant, schema version, expiry, and audience.
- Attach a key ID and manage key rotation.
- Verify signatures at the consumer before triggering side effects.
- Prevent replay via message IDs, timestamps, nonces, or state stores.
- Restrict allowed algorithms and key sources per policy.
- Never omit metadata from signing if tampering with it alters handling undetected.

A signature proves a message was created by a key holder under the signing flow; it does not prove business validity or that the principal is authorized to execute the action. Consumers still must authorize.

## 16. Message Confidentiality and Data Minimization

Messages may carry PII, financial records, credentials, health data, trade secrets, or internal data. Each channel requires a classification and processing purpose.

Controls:

- Include only needed fields in payloads.
- Pass references instead of embedding secrets or sensitive files when appropriate.
- Mask or tokenize data when consumers do not need raw values.
- Classify topics/queues and set retention aligned with purpose.
- Encrypt payloads when brokers or operators should not read contents.
- Restrict which consumers can read full payloads.
- Never copy production data into lower environments.
- Enforce data subject deletion and legal retention per policy.

Never send passwords, access tokens, or private keys in routine events. If consumers need access rights, use workload identities or dedicated credential flows.

## 17. Tenant Isolation and Routing

In multi-tenant systems, messages must preserve tenant boundaries from producer to consumer. A misconfigured route, filter, or consumer group can deliver one tenant's data to another tenant.

Review:

- Is tenant identity derived from a trusted server-side source or client input?
- Is `tenant_id` placed inside a trusted envelope?
- Do ACLs isolate topics/subscriptions by tenant?
- Do consumers verify tenant ownership prior to side effects?
- Can partition keys or routing keys be spoofed?
- Do DLQs, replay tools, and archives preserve tenant isolation?
- Are cross-tenant fan-outs approved and audited?

Do not rely merely on topic names containing tenant IDs. Verify broker authorization, trusted metadata, and consumer logic.

## 18. Routing Keys, Partition Keys, and Message Ordering

Routing keys select target queues/subscriptions or routes; partition keys determine which partition holds a message. These fields affect distribution, ordering, and load isolation.

Risks:

- Attackers choosing keys to concentrate load onto one partition.
- Unstable keys causing messages for the same entity to process out of order in parallel.
- Keys containing PII or tenant secrets leaking into metadata.
- Misconfigured routing rules sending messages to unintended consumers.
- Repartitioning breaking ordering assumptions.

Choose keys tied to the entity or aggregate needing ordering, without embedding sensitive raw data directly in keys. Validate keys, bound cardinality where needed, and audit permissions to modify bindings or routing rules.

## 19. Delivery Semantics: At-Most-Once, At-Least-Once, and Effectively-Once

Brokers offer differing delivery guarantees:

- **At-most-once:** messages may be lost, but are not redelivered by that mechanism.
- **At-least-once:** messages are redelivered until acknowledged, so duplicates can occur.
- **Exactly-once or transactional semantics:** the platform may guarantee atomicity within specific broker transactions; this does not automatically cover external side effects.
- **Effectively-once:** applications design idempotency/deduplication so business outcomes match single execution.

Never interpret "exactly once" as an end-to-end system guarantee. If a consumer calls a payment API, sends email, or updates a database outside the broker transaction, side effects can still repeat after crashes.

Designs must define exactly where acknowledgments/commits and side effects occur. Financial or critical state mutations require idempotency keys and aligned transaction boundaries.

## 20. Ordering, Concurrency, and Partitions

A message broker may preserve order within a single queue or partition, but not necessarily across an entire topic, multiple partitions, or concurrent consumers.

Review:

- Per which entity must order be preserved?
- Do producers include sequence or version numbers?
- Can consumers process the same aggregate concurrently?
- Can stale events arrive after newer events?
- Can partition rebalances cause message reprocessing?
- Do consumers check versions or state transitions before writing?

When business order matters, use stable partition keys, sequence numbers, or optimistic concurrency. Never treat timestamps as absolute ordering due to clock skew and network delays.

## 21. Acknowledgments, Offsets, and Commits

Acknowledgments or offset commits tell the broker how far processing has progressed. Committing too early risks message loss on consumer crashes; committing too late causes redeliveries and duplicates.

Design:

- Acknowledge only after side effects persist per the transaction model.
- Understand client library auto-ack/auto-commit defaults.
- Handle crashes between side effects and acknowledgments.
- Use transactions or inbox/deduplication stores where needed.
- Restrict consumer-group and offset administration permissions.
- Audit offset resets, seeks, purges, and replays.

Offset resets can cause massive reprocessing of historical messages. Restrict this privilege to approved operators with an assessment of downstream side effects.

## 22. Retries, Backoff, and Retry Storms

Retries recover from transient errors but can amplify load or duplicate side effects if unbounded.

Principles:

- Classify transient vs. permanent errors.
- Apply exponential backoff and jitter.
- Cap attempt counts, durations, and total retry budgets.
- Never retry schema or authorization failures indefinitely.
- Avoid stacked retries across producer, broker, consumer, and downstream without a shared budget.
- Preserve reliable correlation IDs and attempt counts.
- Alert on retry rates, backlogs, and oldest message age.

Retry storms can take down brokers or downstream dependencies. When dependencies fail, circuit breakers and controlled pause/resume are usually safer than continuous retrying.

## 23. Dead-Letter Queues and Poison Messages

A dead-letter queue (DLQ) holds messages that fail processing after max retries or encounter unrecoverable errors. A poison message consistently breaks consumers—such as malformed payloads, unsupported schemas, or exception-inducing inputs.

Controls:

- Give DLQs dedicated ACLs, encryption, and retention.
- Allow only approved operators/consumers to read DLQ payloads.
- Record dead-letter reasons and metadata without logging raw sensitive payloads.
- Categorize errors to avoid routing authorization rejections into retries.
- Maintain procedures to inspect, fix, replay, or purge DLQs.
- Bound DLQ message sizes and counts.
- Monitor backlog depth, message age, and poison message rates.

DLQs frequently retain data longer than primary queues and are easily overlooked in data inventories. Never bulk-replay a DLQ into production without checking schemas, tenants, side effects, and message age.

## 24. Idempotency and Duplicate Handling

Idempotency ensures processing the same message multiple times yields the same business outcome as processing it once. It is vital under at-least-once delivery, retries, or replays.

Practices:

- Producers assign a stable message ID per logical operation.
- Consumers store idempotency keys in durable storage.
- Enforce unique constraints or transactions around deduplication.
- Scope keys by tenant, operation, and resource to avoid collisions.
- Retain deduplication records at least across the retry/replay window.
- Never use timestamps alone as idempotency keys.
- Distinguish valid duplicates from conflicting messages reusing the same ID.

If a message ID is reused with a different payload, the consumer must detect the conflict rather than treating it as a safe duplicate.

## 25. Replay, Redrive, and Backfill

Replay reprocesses historical messages through consumers; redrive moves messages from DLQ/retry stores back to main processing; backfill replays historical data to rebuild projections or recover state.

Risks:

- Side effects executing multiple times.
- Old messages evaluated against newer schemas or business rules.
- Tenants or consumers no longer authorized to process historical payloads.
- Replay overwhelming downstream systems.
- Operators reading or exporting historical data.
- Messages deleted per policy lingering in archives.

Controls:

- Require owner, justification, scope, time range, and approval for replays.
- Use dry-runs or target sandboxes where appropriate.
- Apply rate and partition limits.
- Verify consumer versions and schema compatibility.
- Protect idempotency and deduplication state.
- Audit initiator, message count, and outcome.
- Maintain stop/rollback procedures.

Replay is a privileged operation. Never grant offset-reset or DLQ-redrive rights to every consumer.

## 26. Message Expiry, Retention, and Deletion

Messages can persist across queues, streams, retry topics, DLQs, replicas, backups, and archives. Retention must match business purpose, recovery needs, and retention obligations.

Review:

- Where are TTL or retention limits configured?
- Can consumers still read expired messages?
- Does compaction retain final records or delete by key?
- Do DLQs and retry topics define separate retention?
- What policy governs backup/replica/archive deletion?
- Are there legal holds or mandatory deletion requirements?
- Who can purge messages, and where is purge evidence kept?

Never assume TTL on a primary topic deletes every copy. Map all copies and verify broker and backup behavior.

## 27. Webhooks and Inbound HTTP Messages

Webhooks are HTTP messages sent when a provider emits an event. Webhook endpoints are typically public or gateway-exposed, so payloads must be treated as untrusted input even when coming from partners.

Controls:

- Verify signatures/HMACs per provider documentation.
- Check timestamps and replay windows.
- Use constant-time comparisons for MACs where appropriate.
- Limit body size, HTTP methods, content types, and request rates.
- Verify event IDs and deduplicate.
- Respond quickly and process asynchronously when appropriate.
- Never trust IP allowlists as the sole authentication control.
- Never fetch URLs or callback targets supplied in payloads without SSRF defenses.
- Never log signing secrets or full sensitive payloads.

If a provider uses asymmetric signatures, verify key IDs and rotation against approved trust metadata. Never download public keys from arbitrary URLs inside payloads.

## 28. SSRF and Callback Destinations

Some messages carry URLs for consumers to fetch files, trigger callbacks, or chain webhooks. If a consumer fetches URLs blindly, messages become SSRF vectors.

Controls:

- Prefer host/domain and scheme allowlists.
- Block loopback, private, link-local, and metadata endpoints via network policy.
- Resolve DNS and re-check resolved addresses after redirects.
- Restrict redirects, ports, and protocols.
- Never send internal credentials to message-controlled destinations.
- Use egress proxies/policies and cap response size/duration.
- Isolate fetch workers from services holding control-plane access.
- Audit normalized destinations and policy decisions.

Do not rely on simple URL regexes. Handle DNS rebinding, IPv6, redirects, alternate encodings, and TOCTOU DNS changes between validation and connection.

## 29. Message Filtering, Routing Rules, and Content-Based Routing

Brokers or integration layers may route messages based on headers, keys, attributes, or payload fields. Routing rules are sensitive control-plane artifacts because they can divert data to different consumers.

Review:

- Who can create or modify bindings, subscription filters, and routing keys?
- Which fields drive routing?
- Can producers manipulate those fields?
- Can filters be bypassed via casing, encoding, or type mismatches?
- Do rules isolate tenants and environments?
- How does the default route handle unmatched messages?
- Are rule changes audited and reversible?

Never let client-supplied fields determine tenant or data classification without verification. Routing only delivers messages; consumers still require authorization and validation.

## 30. Schema Evolution and Backward Compatibility

Producers and consumers often deploy independently. Schema evolution must prevent older consumers from misinterpreting data or misapplying permissions.

Principles:

- Use explicit versioning and chosen compatibility modes.
- Add optional fields with semantically safe defaults.
- Never repurpose an existing field name with a new meaning.
- Never reuse retired enum values for new meanings.
- Review changes to tenant, owner, routing, amount, and authorization-related fields.
- Support dual-read/dual-write phases when necessary.
- Test both old and new consumers against new schemas.
- Plan migrations and retirement of legacy versions.

Structural backward compatibility does not guarantee business compatibility. Changing the meaning of `approved`, `account_id`, or `status` can trigger wrong consumer actions even when parsing succeeds.

## 31. Transactional Outbox and Inbox Patterns

The transactional outbox pattern writes database changes and outbox publish records inside the same transaction. A relay then publishes outbox records to the broker. This mitigates cases where a database commits but event publishing fails.

The inbox/deduplication pattern lets consumers record processed message IDs within the same transaction as side effects, reducing duplicates on broker redelivery.

Review:

- Do outbox tables store sensitive payloads?
- Who can read, edit, or delete outbox/inbox tables?
- Which topics can the relay identity publish to?
- Can records publish multiple times after crashes?
- Do consumer side effects and deduplication records share the same transaction boundary?
- Do cleanup jobs honor appropriate retention?
- How does reconciliation detect stuck or missed records?

Outbox does not automatically guarantee end-to-end exactly-once execution; relays can still publish duplicates. Consumers need idempotency and auditing.

## 32. Broker Administration, Connectors, and Replication

Broker admins, connectors, and replication services can touch many channels. They typically represent high-blast-radius principals.

Controls:

- Separate admin identities from producer/consumer identities.
- Restrict permissions to create/delete topics, change ACLs, retention, and schemas.
- Limit connectors to reading only required sources and writing only intended destinations.
- Scope replication trust by cluster, topic, and direction.
- Protect connector secrets and private keys.
- Audit config, plugin, transform, and routing changes.
- Review plugins/extensions as software supply chain components.
- Restrict shell/debug access on broker nodes.

A connector can copy data into a new trust domain without direct consumer requests. Document data owner, destination owner, encryption, and retention at both ends.

## 33. Observability, Correlation, and Auditing

Message flows span multiple processes and timeframes. Correlation is required to link producers, brokers, consumers, retries, and side effects.

Log:

- Message ID, correlation ID, and causation ID.
- Producer/consumer principals and channels.
- Topic/queue, partition/offset, or delivery reference.
- Schema version and content type.
- Created/received/processed timestamps.
- Attempt count, ack/commit result, and DLQ reason.
- Authorization decisions and resource outcomes.
- Replay/redrive actor, scope, and approval reference.
- Processing latency, backlog, oldest message age, and error rate.

Avoid logging full payloads or credentials by default. When payload debugging is needed, use canary/synthetic data, redaction, access approvals, and short retention. Audits must be protected against tampering or deletion by the logged principals.

## 34. Message Flow Inventory

The inventory must connect producers, channels, brokers, consumers, data classification, schemas, identities, permissions, and lifecycles.

| Field Group | Suggested Fields | Purpose |
|---|---|---|
| Flow ID | ID, domain, purpose, owner | Identify the flow |
| Producer | Service, identity, environment | Origin source |
| Channel | Broker, protocol, topic/queue | Transport path |
| Consumer | Service/group, identity, environment | Receiving party |
| Payload | Schema/version, content type, classification | Transmitted data |
| Trust | Boundary, tenant, region, external party | Trust scope |
| Security | AuthN, ACL, TLS, signatures, encryption | Flow protections |
| Delivery | Semantics, ordering, ack/offset, idempotency | Delivery behavior |
| Failure | Retries, DLQ, poison handling, replay | Error paths |
| Lifecycle | Retention, TTL, archive, deletion | Lifecycle |
| Governance | Change owner, approval, exceptions | Controls |
| Monitoring | Metrics, audits, alerts, correlation | Observability |
| Evidence | Last verified, tests, `observed_at` | Verification |

Example record:

```yaml
message_flow_id: orders-order-created
purpose: notify-downstream-order-processing
producer:
  service: orders-api
  identity: orders-api-workload
  environment: production
channel:
  broker: approved-event-platform
  topic: commerce.orders.prod.order-created
  protocol: tls-protected
consumers:
  - service: fulfillment-worker
    identity: fulfillment-workload
    permission: consume
  - service: analytics-ingest
    identity: analytics-workload
    permission: consume-minimized-event
payload:
  schema: order-created
  version: 3
  classification: internal-business-data
security:
  producer_authentication: workload_identity
  topic_acl: explicit_principals
  tenant_validation: required
  sensitive_fields: minimized
delivery:
  semantics: at_least_once
  idempotency: message_id_and_order_id
  retry_limit: bounded
  dead_letter: protected-dlq
lifecycle:
  retention: approved-policy
  replay: approval-required
governance:
  owner: commerce-platform
  review_date: recorded-in-evidence
```

Values are illustrative only. Never store credentials or sensitive payloads in the inventory. For multi-tenant consumers, explicitly record how tenant context is verified and enforced.

## 35. Scoped Testing of Message Flows

Testing must define producers, brokers, topics/queues, consumers, schemas, tenants, and permitted actions. Use sandboxes, test topics, synthetic payloads, and canary principals.

The plan should specify:

- Brokers/clusters, tenants, topics/queues, and environments in scope.
- Producer/consumer principals and expected permissions.
- Schema/version and payload classification.
- Whether tests cover publish/consume, ACLs, validation, retries, replay, or DLQ.
- Caps on message counts, payload sizes, rates, and duration.
- Prohibition on unapproved production purges, offset resets, or replays.
- Prohibition on sending credentials, real PII, or dangerous commands.
- Stop conditions, owner, rollback, and contact.
- Audit references and evidence free of secret payloads.

Safe verification steps:

1. Reconcile producers, brokers, channels, consumers, and owners against the inventory.
2. Verify authentication and publish/subscribe/manage ACLs.
3. Verify TLS and certificate validation on all hops.
4. Send schema-valid synthetic messages and verify consumer processing.
5. Send schema-invalid, oversized, or unsupported-type payloads in a sandbox to confirm controlled rejection.
6. Confirm producers cannot publish to out-of-scope topics and consumers cannot subscribe to unrelated channels.
7. Test tenant isolation and routing using fixtures across multiple test tenants.
8. Test duplicate delivery, idempotency, and ordering per declared semantics.
9. Test retries, poison messages, and DLQs using canary payloads.
10. Test replay/redrive strictly with approval, rate limits, and auditing.
11. Confirm logs/traces contain no secrets or sensitive payloads.
12. Check retention, expiry, and deletion across queues, DLQs, and archives.
13. After remediation, re-test and update the flow inventory.

Never flood brokers, attempt to crash clusters, read out-of-scope production topics, or replay commands with live side effects. Any load test or topology change requires dedicated scope and maintenance approval.

## 36. Responding to a Compromised Message Flow

When spoofed producers, malicious messages, data leaks, compromised consumers, or broker ACL changes are detected, contain the channels and all consumers that received payloads.

Procedure:

1. Identify broker, topic/queue, producer, consumer, message ID, and timeframe.
2. Preserve audits, ACL/config history, schema versions, offsets, and delivery logs.
3. Pause producers/consumers or revoke compromised principals per runbook.
4. Block unapproved publish/consume paths and isolate affected connectors/routes.
5. Identify which consumers, DLQs, retries, archives, or replicas received the messages.
6. Halt replays/redrives and assess executed side effects.
7. Determine whether sensitive data was read, copied, or leaked across tenants.
8. Rotate broker credentials/signing keys and update ACLs/trust where needed.
9. Delete or quarantine malicious payloads per retention/legal policies.
10. Recover consumers from safe checkpoints using deduplication/idempotency.
11. Verify downstream resources and business state.
12. Update inventories, alerts, schemas, policies, and post-incident reviews.

Never just delete a message from a primary queue if it has already been copied to a DLQ, archive, replica, or consumer store. Trace the full fan-out and address side effects at every consumer.

## 37. Risk Prioritization and Governance Metrics

Prioritize by payload sensitivity, consumer count, broker privileges, replayability, tenant scope, and command impact.

| Factor | Assessment Question |
|---|---|
| Data sensitivity | Do payloads hold PII, secrets, financial data, or security events? |
| Producer trust | Is producer identity verified with narrow ACLs? |
| Consumer reach | How many consumers and trust domains receive messages? |
| Broker privilege | Who can read, purge, replay, or modify ACLs? |
| Integrity | Do messages carry signatures/MACs or trusted producer metadata? |
| Delivery | Are duplicate, ordering, and ack semantics understood? |
| Replay | Who can reset offsets/redrive, and are side effects protected? |
| Tenant | Is tenant context verified end-to-end? |
| Retention | How long do queues, DLQs, archives, and backups keep data? |
| Evidence | Can messages be traced from producer to resource? |

Typically high-priority cases:

- Sensitive-data topics with ACLs allowing broad consumers.
- Unauthenticated producers or multiple producers sharing one principal.
- Consumers executing side-effecting commands without checking origin or permissions.
- Replay/offset resets able to re-trigger payments or mutate state.
- DLQs holding sensitive payloads without owners or retention limits.
- Tenant IDs taken from untrusted payloads.
- Routing rules or connectors able to move data to external destinations.
- Messages carrying attacker-controlled URLs fetched by consumers without SSRF defense.
- Overly broad broker admin or schema-registry write roles.

Trackable metrics:

| Metric | Meaning |
|---|---|
| Percentage of flows with owner, producer, and consumer inventory | Measures coverage |
| Percentage of topics/queues with explicit ACLs | Measures access governance |
| Percentage of channels enforcing TLS and encryption at rest per policy | Measures channel protection |
| Count of consumers authorized outside owner/domain | Tracks exposure |
| Retry, duplicate, and poison message rates | Measures delivery health |
| DLQ backlog and oldest message age | Detects stalled error handling |
| Count of replays/redrives with approval and audit | Measures replay governance |
| Percentage of messages with schema validation and versioning | Measures contract safety |
| Time to detect/revoke a compromised producer | Measures containment |
| Percentage of flows with retention/deletion evidence | Measures lifecycle control |

Define scope, denominator, data source, and cadence for each metric. Never use throughput or queue depth alone as security metrics; combine identity, authorization, data classification, and replay controls.

## 38. Practical Example: Order Events Through a Broker

An Orders service publishes `OrderCreated` events to a production topic. A Fulfillment worker creates shipping requests, an Analytics consumer aggregates metrics, and a Notification worker sends emails. Initially, all three consumers shared a single broker credential permitted to read all topics. Messages carried addresses, phone numbers, and an access token for one worker to call another service. When a consumer timed out, the broker redelivered and Fulfillment created two shipping requests.

| Observation | Risk | Remediation |
|---|---|---|
| Shared credential reads all topics | Compromising one consumer exposes multiple domains | Dedicated identities and per-topic ACLs |
| Payload embeds access token | Token copied into queues, DLQs, and archives | Use workload identity at the consumer |
| Unnecessary PII sent to Analytics | Data exposure and mismatched retention | Publish a minimized event projection |
| Redelivery creates duplicate shipments | Duplicate side effects | Idempotency keys and transaction/inbox pattern |
| DLQ lacks an owner | Sensitive payloads persist uncontrolled | Enforce ACLs, retention, and DLQ handling procedures |

The team separated producer/consumer identities, restricted topic permissions, removed access tokens from payloads, and switched consumers to workload identities. Analytics received events stripped of unnecessary PII. Fulfillment used message ID/order ID as an idempotency key; the DLQ was encrypted, read-restricted, and given a retention limit. Sandbox testing confirmed consumers could not read other topics, duplicate messages did not create a second shipment, and replays ran only with approval.

This example shows broker protection must align with payload design, identity, delivery semantics, and side-effect handling. A schema-valid message can still leak data or trigger duplicate actions if consumers lack safeguards.

## 39. Common Mistakes

- **Treating internal networks as sufficient trust:** brokers still require authentication and ACLs.
- **Sharing broker credentials:** blurs accountability and expands blast radius.
- **Protecting only primary queues:** overlooks retries, DLQs, archives, replicas, and backups.
- **Trusting self-asserted producer metadata:** tenant or authorization context can be forged.
- **Validating schemas alone:** structurally valid payloads can still violate ownership or business rules.
- **Granting consumers admin privileges:** compromised consumers can alter topology and ACLs.
- **Assuming exactly-once covers side effects:** databases, APIs, and emails can still be invoked twice.
- **Acknowledging before persisting side effects:** messages can be lost if consumers crash.
- **Retrying infinitely:** creates retry storms and retains poison messages.
- **Uncontrolled replays:** old commands can trigger fresh side effects.
- **Embedding tokens/passwords in messages:** credentials persist across retention and multiple consumers.
- **Not bounding payloads:** risks memory exhaustion or parser DoS.
- **Trusting URLs in messages:** consumers can become SSRF proxies.
- **Not isolating tenants in DLQs/replays:** data can cross tenant boundaries.
- **Logging full payloads:** turns observability into a sensitive data store.
- **Overlooking schema registries and connectors:** control planes can divert data.

## 40. Message Flow Management Checklist

- [ ] Producers, brokers, topics/queues, consumers, and all hops are mapped.
- [ ] Every flow has an owner, purpose, data classification, and trust boundaries.
- [ ] Requests, commands, events, and notifications have explicit semantics.
- [ ] Producers and consumers use separate identities aligned with trust boundaries.
- [ ] Broker authentication is enabled and ACLs restrict publish/consume/manage.
- [ ] Admin, connector, schema registry, and replay permissions are separated.
- [ ] TLS and certificate validation apply across all required network hops.
- [ ] Encryption at rest, backups, and archives match classification.
- [ ] Schemas are versioned with compatibility policies and consumer-side validation.
- [ ] Serialization limits size/depth and avoids unsafe deserialization.
- [ ] Envelope metadata is untrusted unless its origin is verified.
- [ ] Tenant isolation is enforced at both broker and consumer.
- [ ] Routing/partition keys do not leak data or bypass policies.
- [ ] Delivery semantics, ordering, acks/offsets, and duplicate behaviors are understood.
- [ ] Consumer side effects use idempotency or aligned transaction boundaries.
- [ ] Retries use backoff, jitter, limits, and budgets.
- [ ] DLQs have owners, ACLs, encryption, retention, and inspection/replay procedures.
- [ ] Replay/redrive/offset resets require approval, rate limits, and audits.
- [ ] Message expiry, retention, deletion, and all copies are inventoried.
- [ ] Webhooks enforce signatures, timestamp/replay defense, and size/rate limits.
- [ ] URLs/callbacks in messages enforce SSRF protection and egress controls.
- [ ] Outbox/inbox, connectors, and replication are secured and audited.
- [ ] Logs/traces carry correlation without credentials or sensitive payloads.
- [ ] Testing uses synthetic data in scope and verifies allow/deny behavior.
- [ ] Incident response covers fan-out, DLQs, archives, replays, and downstream side effects.
- [ ] Inventory tracks evidence, review dates, exceptions, and lifecycle status.

A message flow transports data and instructions between components, capable of spreading impact faster than a single request because messages can be stored, retried, replayed, and fanned out to many consumers. When an organization controls producer/consumer identities, broker ACLs, schemas, payloads, tenants, delivery semantics, retries, replays, retention, and auditing at every trust boundary, messages reach only intended components, execute with accurate semantics, and remain traceable throughout their lifecycle.
