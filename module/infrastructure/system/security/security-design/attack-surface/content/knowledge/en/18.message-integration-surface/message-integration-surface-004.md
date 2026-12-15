# Topic

A topic is a logical routing and storage point in a publish/subscribe messaging system. Producers send messages to a topic; the broker accepts, stores, or distributes messages; consumers register to receive messages via subscriptions or consumer groups. Topics help services exchange data asynchronously and reduce direct coupling, but they also introduce a new attack surface: who can publish, who can subscribe, how long data is retained, which consumers can replay, how messages are authenticated, and whether a topic is improperly shared across tenants or environments.

A **topic** is a logical name or resource representing a message stream in a pub/sub system. Depending on the platform, a topic may have dedicated partitions, subscriptions, retention, compaction, schemas, policies, and ACLs. In some brokers, the term topic carries different semantics; for instance, RabbitMQ uses a topic exchange that accepts routing keys and routes messages to queues, whereas Kafka uses a topic as a partitioned log read by consumers by offset. When inventorying, record the broker's actual semantics rather than assuming all platforms operate identically.

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, topic inventorying identifies what data traverses the messaging system, which producers and consumers hold permissions, where messages are routed, which subscriptions store or replay data, and who can modify configurations. The goal is to preserve data boundaries, prevent unauthorized publish/subscribe, reduce message spoofing or replay risks, and govern the data lifecycle across the broker and integrated systems.

## 1. Where does a topic sit in a messaging architecture?

A messaging system typically includes producers, brokers, topics, subscriptions or consumer groups, and consumers. There may also be multiple broker nodes, partitions, replication, schema registries, connectors, stream processors, and dead-letter topics.

Common components:

- **Producer:** an application or service that creates and publishes messages.
- **Broker:** receives, authenticates, stores, and distributes messages.
- **Topic:** a logical message stream written to by producers and read by consumers per policy.
- **Partition:** a division of a topic to increase throughput and parallelism; on some platforms, ordering is guaranteed only within each partition.
- **Subscription:** the message-receiving configuration for a consumer or consumer group in a pub/sub service.
- **Consumer group:** a group of consumers coordinating to read a topic; distribution and offset mechanics depend on the broker.
- **Offset/cursor:** the position a consumer has read or acknowledged in the stream.
- **Schema registry:** the service managing message schemas and compatibility.
- **Connector/bridge:** a component moving messages between brokers, databases, cloud services, or external systems.
- **Dead-letter topic/queue:** the destination for messages that cannot be processed after retries per policy.
- **Control plane:** the API or console for creating topics, subscriptions, ACLs, retention, and broker configuration.

### Conceptual flow

~~~~mermaid
flowchart LR
    P["Producer"] --> A["Authentication / ACL"]
    A --> T["Topic / partitions"]
    T --> S["Subscription / consumer group"]
    S --> C["Consumer"]
    C --> D["Database / downstream service"]
    T --> R["Retention / replay"]
    C --> X["Retry / dead-letter topic"]
    G["Admin / IaC / control plane"] --> T
    G --> S
    SR["Schema registry"] -. "schema validation" .-> P
    SR -. "schema lookup" .-> C
    classDef identity fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef messaging fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef data fill:#eaf7ef,stroke:#43845a,color:#17452a
    class P,A,G identity
    class T,S,R,X,SR messaging
    class C,D data
~~~~

This is a conceptual diagram. Real platforms may combine brokers and topics, use queues instead of subscriptions, or manage schemas differently. The inventory must document the message path, storage locations, permission enforcement points, and systems receiving copies.

## 2. Topic vs. queue: distinguishing them for accurate inventory

Topics and queues are both messaging constructs, yet their semantics can differ:

| Model | Common distribution behavior | Security questions |
|---|---|---|
| Pub/sub topic | One message can be distributed to multiple subscriptions | Who can create subscriptions and receive copies? |
| Work queue | A message is typically processed by one consumer in a group | Who can read, acknowledge, retry, or delete messages? |
| Kafka-style topic | Messages are written to a partitioned log and consumers read by offset | Who can read from old offsets, alter retention, or reset offsets? |
| RabbitMQ topic exchange | Exchange matches routing keys against binding patterns and routes to queues | Who can publish to the exchange and create broad binding patterns? |
| Cloud Pub/Sub topic | Topic fans out messages to configured subscriptions | Who can publish, subscribe, attach subscriptions, or export? |

Do not rely solely on resource names. In RabbitMQ, a topic exchange is not a Kafka-style log topic; data is persisted in target queues according to queue policies. In cloud services, topics and subscriptions are often distinct IAM resources. This distinction directly affects retention, replay, read permissions, and data deletion.

## 3. A topic as a trust boundary

Topics frequently connect applications that do not share lifecycles, owners, or trust levels. One producer can emit messages to many consumers without knowing every receiving system. A consumer might process data generated by another service, or a connector might forward messages to an external environment.

Risks:

- Unauthorized producers publishing to sensitive topics.
- Consumers registering out-of-scope subscriptions or consumer groups.
- A shared topic mixing data across multiple tenants.
- Consumers trusting payloads or headers without verification.
- Messages containing credentials, personal data, or business details beyond necessity.
- Retention or replay keeping data on the broker after it was deleted from the database.
- Modified consumer groups or offsets causing messages to be reprocessed.
- Dead-letter topics becoming unprotected stores of sensitive data.
- Connectors or bridges transferring data to systems lacking equivalent policies.
- Admins holding permissions to change ACLs, retention, or schemas without review.

A topic must be treated as both a data asset and an application entry point. The fact that the broker authenticated a producer does not mean consumers can trust every field in a message; source authentication and content verification are distinct controls.

## 4. Topic naming design and data classification

Topic names should convey domain, application, environment, data tier, and purpose without leaking secrets. Naming conventions do not replace ACLs, but they help catch mistakes and manage inventories.

Example convention:

~~~~text
prod.billing.invoice-events.v1
staging.identity.audit-events.v2
prod.catalog.product-updates.v3
~~~~

These names illustrate structure only. Avoid putting emails, customer IDs, tokens, or personal data in topic names.

### Information to record per topic

- Owning domain or bounded context.
- Environment: development, test, staging, or production.
- Data classification: public, internal, confidential, restricted.
- Intended producers and consumers.
- Schema and version.
- Retention, compaction, or expiry policy.
- Associated subscriptions, consumer groups, and DLQs.
- Tenant scope and partition key rules.
- Owner, purpose, and expiration if it is a temporary topic.

### Classifying before creating a topic

Determine whether messages contain personal data, payment details, credentials, audit events, identity records, internal data, or public content. Classify headers, keys, metadata, schema fields, and payloads alike. A message might hold no sensitive data in its body yet reveal tenants, users, or transaction types via its key and headers.

## 5. Publish and subscribe permissions

The two core actions are publish/write and subscribe/read. Separate data usage permissions from resource administration permissions.

### Producer

A producer typically needs:

- Connection access to approved brokers or endpoints.
- Authentication with a dedicated identity.
- Permission to publish to the exact topic or exchange.
- Permission to use necessary schemas if a schema registry exists.
- Permission to emit messages within quotas and policies.

Regular producers do not need permissions to create/delete topics, alter retention, read messages, or administer the broker.

### Consumer

A consumer typically needs:

- Read access to the exact topic or subscription.
- Permission to use the corresponding consumer group/subscription.
- Permission to acknowledge or commit offsets per broker semantics.
- Permission to read necessary schemas.
- Permission to write to DLQs or retry destinations if designed that way.

Consumers should not by default have permission to publish to all topics or alter ACLs.

### Separation of duties

| Role | Expected minimum permissions | Permissions to avoid unless needed |
|---|---|---|
| Producer service | Write to designated topics | Cluster-wide read, create/delete topics |
| Consumer service | Read required topics/subscriptions and groups | Write to other topics, alter retention |
| Schema client | Read schemas; register schemas if delegated | Delete schemas or edit registry-wide policies |
| Connector | Read/write exact sources and sinks | Cluster-wide broker and topic admin |
| Operator | Administer within assigned scope | Using application identities with admin rights |
| Auditor | Read metadata, ACLs, and audit logs | Reading sensitive payloads unless required |

## 6. Broker-specific ACLs and permission scope

Each broker has a distinct authorization model. Inventories must capture principal, resource, operation, pattern, and scope.

### Kafka-style brokers

Common permissions include Read, Write, Describe, Create, Delete, Alter, AlterConfigs, and cluster or transactional ID administration rights. Consumers also require permissions on the consumer group; topic Read permission alone may not allow a consumer to operate if group permission is missing.

Points to review:

- Are ACLs bound to specific topics or broad patterns?
- Do principals have wildcard resources or prefix matches?
- Are consumer groups scoped per application?
- Who can create topics or change configurations?
- Who can reset offsets or delete topics?
- Are transactional ID and idempotent producer permissions restricted?
- Are there overly broad cluster resource or delegation token ACLs?

### RabbitMQ

RabbitMQ typically uses virtual hosts, user permissions, and topic permissions. Permissions can distinguish configure, write, and read on resources; topic permissions can also constrain routing keys or binding keys by pattern.

Points to review:

- Users access only required virtual hosts.
- Configure permission is not granted broadly to regular producers.
- Write permission is limited to exchanges needed for publishing.
- Read permission is limited to queues needed for consuming.
- Topic permissions do not use overly broad patterns.
- The management plugin/API is closed to regular applications.
- Federation, shovel, and plugins run with dedicated, controlled permissions.

### Cloud pub/sub services

IAM may separate topic publish, subscription consume, attach subscription, create subscription, update policy, and project administration rights. Inspect policies at the topic, subscription, project, and organization levels; inherited permissions from higher tiers can be broader than local policies.

Do not assume role or operation names are identical across providers. Use the specific service's permission model and verify effective access after accounting for inherited policies.

## 7. Wildcards, prefixes, and broad subscription rights

Wildcards and patterns simplify operations, but they can inadvertently open permissions on newly created topics or topics in other domains.

Patterns to review:

- Publish permissions across all topics in a cluster.
- Subscribe permissions for all topics matching a shared prefix.
- RabbitMQ topic permissions using overly broad routing-key patterns.
- IAM roles allowed to consume every subscription in a project.
- Groups or service identities shared across environments.
- Create-subscription rights allowing new message copies outside the inventory.

### Mitigations

- Prefer ACLs scoped to specific topics or subscriptions.
- When using prefixes, separate prefixes by application, environment, and domain.
- Evaluate effective permissions against future topics.
- Restrict create-subscription and binding permissions.
- Never share the same principal across dev, staging, and production.
- Record wildcard exceptions with owners, rationale, and expiration dates.

Create-subscription permission can be just as consequential as read-subscription permission. In pub/sub systems, a consumer permitted to create new subscriptions can spin up an independent copy of messages and extend data retention.

## 8. Tenant isolation and partition keys

A single topic may carry messages for multiple tenants to reduce cost or simplify operations. In that case, tenant isolation must be enforced across the producer, broker, subscription, consumer, and downstream storage.

Risks:

- Producers sending arbitrary tenant IDs in payloads or headers.
- Consumers reading a shared topic without properly filtering by tenant.
- Partition keys lacking tenant context or being spoofable.
- Shared consumer groups leaking data via logs, caches, or error handling.
- One tenant generating massive message volumes affecting other tenants.
- DLQs or replay topics losing tenant boundaries.

### Controls

- Determine the tenant from the authenticated identity at the producer or gateway.
- Do not trust client-supplied tenant IDs without checking membership.
- Choose partition keys aligned with ordering, throughput, and tenant fairness.
- Consumers verify tenant ownership prior to processing or writing data.
- Use per-topic/subscription ACLs when strong isolation is required.
- Separate topics or brokers for tenants with distinct data, residency, or blast-radius requirements.
- Enforce per-tenant quotas and monitor skew/hot partitions.
- Preserve tenant context across retries, DLQs, replays, and connectors.

A partition key governs message distribution across partitions; it is not an authorization mechanism. Data sharing a partition key is not automatically protected from unauthorized consumers.

## 9. Message payloads, headers, and untrusted data sources

Brokers forward messages without necessarily understanding content or verifying every field's accuracy. Consumers must treat messages as input crossing a trust boundary, even when the producer was authenticated.

Message components:

- Key or partition key.
- Payload/body.
- Headers or attributes.
- Timestamp.
- Schema ID/version.
- Correlation ID and trace context.
- Producer metadata or identity context if supported by the broker.

### Payload controls

- Validate schema, types, lengths, ranges, and required fields.
- Enforce business invariants at the consumer.
- Never execute commands, expressions, or templates sourced from payloads.
- Do not use payloads as filenames, SQL fragments, shell arguments, or target URLs without validation.
- Bound message size and structural depth.
- Define handling for unknown fields, missing fields, and unsupported versions.
- Encode data appropriately for context when writing to downstream systems.

### Header controls

- Treat routing hints, tenant IDs, roles, source names, and correlation metadata as untrusted unless verified.
- Limit header count, length, and character set.
- Omit tokens or secrets from headers unless required.
- Do not allow clients to control internal headers used to select privileged routes.
- Record needed metadata without logging sensitive payloads.

Broker connection authentication identifies the principal authorized to publish. It does not necessarily attach an immutable signature to each message proving origin downstream. When end-to-end provenance across multiple brokers or bridges is needed, consider message signing or application-layer integrity mechanisms.

## 10. Schema registries and schema evolution

Schemas help producers and consumers agree on message structure. A schema registry can manage versions, compatibility, and schema IDs. However, a valid schema does not prove business correctness or sender authorization.

Checks:

- Who can register, update, delete, or set compatibility policies?
- How are schema subjects named and separated per topic?
- Can a newly registered schema break older consumers?
- Is compatibility configured as backward, forward, or full per policy?
- Are there sensitive schema fields or fields no longer allowed to be emitted?
- Do consumers reject unsupported schema versions?
- Do schema registry endpoints enforce authentication and TLS?
- Are schema and compatibility policy changes audited?

### Mitigations

- Allow only producer owners or approved pipelines to register schemas.
- Review schema changes like API contract changes.
- Select compatibility policies aligned with rollouts and replays.
- Version schemas and record owners.
- Do not delete schemas referenced by old messages without assessment.
- Validate business rules at the consumer, not just schemas.
- Control sensitive data in fields, examples, and documentation.

Schema evolution must account for messages lingering in long-term retention. New consumers may need to read old messages; old consumers may receive new messages. Compatibility policies must cover both directions supported by the system.

## 11. Retention, compaction, and data lifecycle

Topics can retain messages by time, size, count, or compaction policy. Processed data may persist on brokers, replicas, snapshots, backups, or independent subscriptions.

Concepts:

- **Retention by time:** retains messages for a configured duration.
- **Retention by size:** retains messages until a storage cap is reached.
- **Log compaction:** retains the latest record per key per broker semantics; does not necessarily erase all prior copies immediately.
- **Message TTL/expiry:** expires by age or policy.
- **Subscription retention:** how long messages are held for unprocessed subscriptions.
- **Archive/export:** copies moved to object storage or analytics systems.

### Risks

- Personal data persists after a user requests deletion.
- Old messages containing credentials or sensitive data remain replayable.
- Compaction is mistaken for immediate deletion of all prior versions.
- New subscriptions unexpectedly receive historical messages.
- Retention exceeds data policies or contractual terms.
- Backups/replicas retain data after a topic is deleted.

### Controls

- Classify data before configuring retention.
- Set retention per purpose and storage obligations.
- Avoid placing long-lived secrets in messages.
- Establish deletion or crypto-erasure procedures fitting the architecture.
- Identify all copies: partition replicas, subscriptions, DLQs, archives, and backups.
- Test compaction/expiry behavior on the specific broker.
- Document expirations, owners, and how end-of-lifecycle deletion is verified.

Deleting a topic does not necessarily purge every copy in backups or archives immediately. The data lifecycle must specify both retention windows and deletion procedures across every layer.

## 12. Replay, offsets, and repeated message processing

Replay is the ability to reread historical messages. In Kafka-style brokers, consumers can reset offsets or use a new consumer group to reread the log within retention. In cloud pub/sub, subscriptions may support seek or snapshot/time-based replay. In queue brokers, messages may be redelivered after timeouts or negative acknowledgements.

Risks:

- Old messages are reprocessed after permissions or business state have changed.
- Replays generate duplicate transactions, repeat notifications, or corrupt data.
- Users authorized to reset offsets can trigger mass reprocessing.
- New subscriptions can access historical messages containing sensitive data.
- Replays bypass checks enforced in earlier consumer versions.

### Controls

- Restrict offset reset, seek, or replay-subscription creation permissions.
- Tie replays to change/incident tickets and bounded time windows.
- Consumers must be idempotent or enforce deduplication for non-repeatable actions.
- Verify authorization and business state at processing time.
- Use replay topics or test environments when validating logic.
- Monitor replay rate, lag, and downstream side effects.
- Record who initiated the replay, topic, group/subscription, and offset/time range.

Idempotency keys should be generated and checked at the application layer per business event. Broker delivery semantics like at-least-once or exactly-once do not automatically guarantee single execution of external database and service side effects.

## 13. Consumer groups, subscriptions, and offsets

A consumer group or subscription is a critical boundary because it determines who receives messages, how they are distributed, and read progress.

Questions:

- Which consumer groups/subscriptions are allowed to read the topic?
- Are group IDs shared across applications or environments?
- Who can create new subscriptions?
- Who can change filters, retry policies, or ack deadlines?
- Who can reset offsets, seek, or delete subscriptions?
- For which groups can a consumer commit offsets?
- Do subscriptions retain messages independently after consumers stop?
- Are there ownerless subscriptions still accumulating data?

### Mitigations

- Use dedicated groups/subscriptions per application and environment.
- Restrict read and administrative permissions on groups/subscriptions.
- Assign owners and lifecycles to every subscription.
- Limit replay or seek permissions.
- Monitor consumer lag, unacked messages, and inactive subscriptions.
- Define behavior when consumers disconnect or exceed processing deadlines.

A shared consumer group can cause offset conflicts or unexpected message distribution. Never share a group ID between two applications that each need to process all messages independently if broker semantics deliver each message to only one consumer in the group.

## 14. Ordering, partitioning, and message routing

Some systems guarantee ordering only within a partition or queue; messages in different partitions may be processed concurrently and finish out of order. Partition keys or routing keys dictate where messages go.

Risks:

- Client-controlled partition keys skewing load or creating hot partitions.
- Concurrent consumer processing altering business ordering.
- Broad routing keys sending messages to unintended queues.
- New binding patterns introducing extra data distribution paths.
- Retries causing newer messages to be processed ahead of older ones.

Mitigations:

- Choose partition keys from verified business attributes.
- Define required ordering scope, such as per account or aggregate.
- Do not assume topic-wide ordering unless guaranteed by the broker.
- Control routing keys and binding patterns.
- Use sequences/versions or state-transition validation when order matters.
- Monitor partition skew, consumer lag, and routing fan-out.

## 15. Retries, poison messages, and dead-letter topics

Messages can fail due to transient errors, incompatible schemas, unavailable dependencies, or invalid data. Retries handle transient errors, but they can cause loops, increased load, or repeated processing.

Dead-letter topics/queues store messages that cannot be processed after retry limits or per policy. They still hold sensitive data and may harbor malicious payloads.

### Risks

- Infinite retries overloading consumers and downstream services.
- Repeating poison messages consuming resources.
- DLQs carrying broader ACLs than the source topic.
- Operators reading DLQs viewing data beyond their duties.
- DLQ messages replayed without undergoing new validation.
- Retry topics losing tenant context or traceability.
- Failed messages containing large payloads or sensitive data.

### Controls

- Bound retry counts, backoff, and maximum duration.
- Separate transient errors from permanent/schema-invalid errors.
- Cap DLQ size and retention.
- Enforce dedicated ACLs for DLQ producers/consumers/operators.
- Never log raw payloads on errors.
- Store minimal failure reasons and correlation IDs.
- Maintain approved review, data-fix, and replay procedures.
- Verify DLQs match the source topic's data classification and retention.

A DLQ is not a lower-sensitivity storage zone. Messages in a DLQ generally hold the same data as the original message, sometimes plus stack traces or extra diagnostic metadata.

## 16. Message size, throughput, and resource exhaustion

Brokers and consumers typically enforce limits on message size, request size, batch size, connections, partitions, subscriptions, and throughput. Overly generous settings or missing quotas can exhaust memory, disk, CPU, network, or consumer workers.

Points to check:

- Maximum message size and batch size.
- Producer request rate and byte rate.
- Consumer concurrency and prefetch.
- Partition, subscription, group, and connection counts.
- Storage retention and disk growth rates.
- Retry rates, DLQ growth, and unacked messages.
- Quotas per principal, tenant, or project.
- Compression ratios and decompression costs.
- Backpressure, timeouts, and circuit breakers.

Mitigations:

- Cap message and batch sizes per requirements.
- Enforce per-producer/tenant quotas.
- Bound connections and consumer concurrency.
- Monitor disk watermarks, memory, network, and lag.
- Implement backpressure and bounded retries.
- Disallow producers from creating unlimited topics/subscriptions.
- Conduct load tests in isolated environments with clear thresholds.

Compression reduces bandwidth, but messages with extreme compression ratios can consume excessive resources upon decompression. Limit both compressed size and expanded size where supported.

## 17. TLS, authentication, and network boundaries

Brokers concentrate many inter-service data flows. Connection security must cover client-to-broker, broker-to-broker, replication, connectors, schema registries, and management endpoints.

### TLS

- Require TLS over untrusted networks or per system policy.
- Verify certificates and hostnames; never disable validation to bypass errors.
- Manage rotation and expiry.
- Use mTLS if client certificate authentication is required.
- Protect private keys and trust stores.
- Ensure inter-broker, replication, and connector traffic are also encrypted.

### Authentication

Mechanisms may include SASL, SCRAM, OAuth/OIDC, client certificates, cloud IAM, or provider-native identities. Choose mechanisms supporting per-workload identities and revocation.

### Network

- Place brokers in private subnets or controlled network segments.
- Never expose broker listeners to the Internet without an explicit architecture and policy.
- Restrict sources by workload or gateway.
- Separate client, inter-broker, controller, and management listeners when supported.
- Control DNS, peering, VPN, and private endpoints.
- Restrict egress from brokers and connectors.
- Capture flow logs and detect new client sources.

Private networks do not replace authentication or ACLs. Workloads inside the same VPC/VNet can still be compromised or misconfigured.

## 18. Encryption at rest, key management, and backups

Messages may hold sensitive data across log segments, queue storage, snapshots, replicas, or backups. Encryption at rest mitigates unauthorized media or snapshot access, but it does not stop principals authorized to read at the application layer.

Check:

- Does the broker encrypt disks/storage?
- Are encryption keys provider-managed or customer-managed?
- Who can use, rotate, or disable keys?
- Do replicas and inter-region copies receive equivalent protection?
- In which accounts or projects are snapshots/backups stored?
- Can backups be restored without bypassing access policies?
- How does key rotation affect consumers and brokers?

When end-to-end protection against broker operators or intermediaries is required, payloads can be encrypted at the application layer. This necessitates key management, rotation, recipient authorization, metadata leakage assessment, and considerations for searching/processing ciphertext.

## 19. Connectors, bridges, mirrors, and integration accounts

Connectors extend a message's path beyond the broker. For instance, a connector can read a topic and write to a database, object storage, data warehouse, search index, or another broker.

Risks:

- Connectors holding read permissions across too many topics.
- Sinks writing data to buckets or databases with weaker policies.
- Source connectors ingesting external data into internal topics without validation.
- Mirrors/replication moving messages into different regions/accounts.
- Connector secrets stored in configs or logs.
- Connector plugins or transform code running with broad privileges.
- Connector retries/DLQs creating uninventoried copies.

Controls:

- Dedicated identity per connector.
- ACLs restricting source topics, target topics, and consumer groups.
- Credentials stored in secret managers.
- Egress allowlists and destination inventories.
- Reviews of plugins, transforms, and connector versions.
- Schema and data classification validation when crossing trust boundaries.
- Controls on data residency and cross-account transfers.
- Auditing changes to connector configs and secret references.
- Verification of deletion/retention policies at destinations.

## 20. Control plane and topic administration

Users with topic administration rights can modify retention, partitions, replication, schema associations, ACLs, subscriptions, routing, or delete resources. These privileges impact both security and availability.

Permissions to inventory:

- Create/delete topics or queues.
- Alter partitions, retention, compaction, and configs.
- Create/delete subscriptions or consumer groups.
- Reset offsets, seek, or replay.
- Modify ACLs, IAM policies, and broker users.
- Register/delete schemas or change compatibility policies.
- Manage connectors, bridges, mirrors, and plugins.
- Modify listeners, TLS, certificates, or network policies.
- Read payloads, export, or snapshot.

### Controls

- Separate read-only, publish/consume, and admin permissions.
- Use individual identities or dedicated service principals.
- Enforce least privilege and JIT for sensitive changes.
- Manage configuration via reviewed IaC/GitOps.
- Separate creator and approver for high-impact changes.
- Log before/after audit records.
- Maintain baselines, drift detection, and rollbacks.
- Restrict consoles/management APIs from unnecessary networks and principals.

## 21. Logging, monitoring, and anomaly detection

Broker telemetry should show who connects, which principals publish/consume, which topics are active, consumer lag, and configuration changes. Avoid logging raw message bodies if payloads may hold personal data or credentials.

### Metadata to record

- Timestamp, cluster, broker, and environment.
- Principal/client ID and source network.
- Topic, partition, subscription, or consumer group.
- Operation: publish, consume, create, alter, delete, replay, or admin.
- Message count/bytes and status.
- Schema ID/version if applicable.
- Consumer lag, ack/nack, retry, and DLQ counts.
- Retention, offset, and configuration changes.
- Connector source/destination and identity.
- Sanitized correlation ID or trace ID.

### Alerts

- New principals publishing or subscribing to sensitive topics.
- New consumer groups/subscriptions appearing outside change windows.
- Expanded ACLs, IAM policies, or wildcard patterns.
- Unexpected retention increases or disabled compaction.
- Anomalous offset resets, replays, or message exports.
- Sharp increases in DLQ growth, retry loops, or consumer lag.
- Producers emitting unusual message sizes/rates.
- Connectors adding destinations or enabling new egress.
- Broker listeners or management endpoints becoming public.
- Changes to schema compatibility policies or sensitive schema fields.

Prioritize metadata and access decisions in logs. If sample payloads are needed for investigation, use authorized data, masking, and short retention.

## 22. Topic and subscription inventory

A sound inventory links topics to producers, consumers, permissions, data, and downstream integrations.

| Field | Required information |
|---|---|
| Topic ID/name | Exact name and broker resource ID |
| Broker/cluster | Provider, cluster, region, and environment |
| Semantics | Log topic, pub/sub topic, exchange, or queue-backed routing |
| Owner/domain | Responsible team and bounded context |
| Data classification | Public, internal, confidential, restricted |
| Producer | Principal, service, version, and source |
| Consumer | Principal, application, group/subscription |
| ACL/IAM | Publish, read, describe, create, alter, delete, and admin scope |
| Partition/routing | Partition count, key, routing key, and ordering |
| Schema | Registry, subject, version, and compatibility |
| Retention | Time, size, compaction, expiry, and archive |
| Replay | Offset/seek/snapshot policy and authorized actors |
| Retry/DLQ | Destination, retention, ACL, and owner |
| Tenant boundary | Tenant context, key, and isolation mechanism |
| Connector | Source/destination, identity, and egress |
| Encryption | TLS, at rest, key management, and backups |
| Quota | Message size/rate, connection, disk, and subscription limits |
| Monitoring | Audit, lag, retry, DLQ, alerts, and review date |

### Discovery sources

- Broker topic/queue/subscription inventory APIs.
- ACL, IAM, principal, and service account configurations.
- Producer/consumer application configurations.
- Schema registries and compatibility policies.
- Connector, bridge, mirror, and stream processor configurations.
- Network listeners, firewalls, security groups, and flow logs.
- Retention, compaction, snapshot, and backup configurations.
- Consumer lag, offset, retry, and DLQ telemetry.
- IaC/GitOps repositories and deployment audits.
- Data catalogs, service catalogs, and owner mappings.

Reconcile desired state, actual broker state, and runtime traffic. A topic may have been created manually outside IaC; a consumer may be using shared credentials; an ownerless subscription may still be storing messages.

## 23. Controlled topic testing

Execute tests only on approved clusters, topics, subscriptions, identities, and environments. Use synthetic messages, test tenants, and isolated namespaces. Never publish sensitive data, reset production offsets, delete topics, or generate out-of-scope load.

Verification steps:

1. Reconcile topic, owner, classification, and producers/consumers against the inventory.
2. Verify producers publish only to granted topics.
3. Verify consumers read only authorized topics/subscriptions and groups.
4. Confirm principals lack unneeded admin or create-subscription rights.
5. Inspect wildcard ACLs, prefix patterns, and inherited policies.
6. Use two test tenants to confirm messages do not mix or misroute.
7. Send schema-valid and schema-invalid messages in the test environment to verify validation.
8. Confirm untrusted payloads/headers cannot alter privileges or routing.
9. Check TTL, retention, compaction, and replay against policy.
10. Verify retries, DLQs, and replays do not bypass validation/idempotency.
11. Reconcile TLS, authentication, ACLs, network sources, and connector destinations.
12. Test audits, alerts, and identity revocation procedures.

### Completion criteria

- Topics have owners, purposes, and data classifications.
- Producers/consumers are identified via dedicated identities.
- ACLs and IAM constrain exact resources, operations, and scopes.
- Subscriptions/groups, replays, and offsets are governed.
- Tenant context and schemas are verified.
- Retention, DLQs, archives, and backups have clear lifecycles.
- Connectors send data only to approved destinations.
- Broker endpoints and control planes are protected.
- Audits suffice to trace publishing, consuming, and configuration changes.

## 24. Common design flaws

| Flaw | Risk | Mitigation |
|---|---|---|
| All services share one broker credential | One compromised workload impacts many topics | Dedicated identity per producer/consumer |
| Cluster-wide wildcard ACLs | Reading/writing topics outside scope | Topic/group-scoped ACLs and explicit scopes |
| Multi-tenant shared topics without enforcement | Cross-tenant data leakage | Verified tenant context, ACLs, or separate topics |
| Consumers permitted to create arbitrary subscriptions | Duplicating messages and extending retention | Restrict create/attach subscription |
| Overly long retention or ownerless topics | Sensitive data persists beyond purpose | Classification-aligned TTL/retention and reviews |
| Unaudited replays/offset resets | Reprocessing events or exposing historical data | JIT, approvals, and replay audits |
| Broad DLQ access and infinite retention | Failed payloads become sensitive data stores | Dedicated ACLs, retention, and handling workflows |
| Trusting tenant IDs or routing keys in payloads | Consumers process wrong tenant or route | Verify context from trusted identity |
| Schema registry lets any producer delete/edit schemas | Incompatible consumers or malformed messages | Separate read/register/admin and compatibility review |
| Over-privileged cluster-wide connectors | Data exported to unintended destinations | Dedicated identity and source/destination allowlists |
| Unbounded message size/rate | Exhausting disk, memory, or workers | Quotas, bounded retries, and backpressure |
| Deleting topics while overlooking backups/subscriptions | Data persists | Copy inventory and data deletion workflows |

## 25. Risk prioritization

Assess based on data sensitivity, publish/subscribe reach, ACL scope, retention, and downstream effects.

| Scenario | Potential impact | Priority |
|---|---|---|
| Unauthenticated or public principal can read topic containing restricted data | Wide-scale data breach | Critical |
| Producers/consumers share an admin identity | One workload can control multiple topics | Critical |
| Multi-tenant topic lacks tenant context checks | Cross-organization data leak or corruption | High |
| Consumers hold replay/offset-reset rights on sensitive topics | Event reprocessing or historical data access | High |
| Connectors export data to unapproved accounts/regions | Violation of data boundaries and residency | High |
| DLQ retains sensitive payloads without ACLs/retention | Leakage through error pipelines | High |
| Public event topic with clear schema, ACLs, and retention | Acceptable scope per design | Monitor |
| Ownerless test topic containing no real data | Operational risk and drift | Review, decommission |

Do not rank solely by topic name or consumer count. Understand what messages contain, who can read/write, where data travels, and how long it remains replayable.

## 26. Change management and topic lifecycle

Topics evolve when adding producers/consumers or changing schemas, partitions, retention, subscriptions, ACLs, or connectors. Each change can expand recipients or retention duration.

| Stage | Required actions |
|---|---|
| Request | Record purpose, owner, data class, producers, consumers, and throughput |
| Design | Select topic/partitions, keys, schema, ACLs, retention, and DLQ |
| Review | Check tenant isolation, replay, downstream destinations, and data lifecycle |
| Deploy | Provision topic/subscriptions via audited IaC or control plane |
| Verify | Test publish/subscribe, ACLs, schema, retention, and routing |
| Operate | Monitor lag, quotas, retries, DLQs, retention, and ACL drift |
| Modify | Version schemas, review consumer compatibility and policies |
| Retire | Stop producers/consumers, delete subscriptions, handle copies, and revoke credentials |

Temporary topics require owners and expiration dates. Before deletion, identify dependent consumers, unprocessed messages, DLQs, archives, snapshots, and retention obligations. Resource deletion must accompany data lifecycle procedures and verification of copies.

## 27. Applied example: invoice events topic

A payment platform emits invoice events to a billing service, notification service, and data warehouse. Initially, services shared one broker principal holding publish and consume permissions across multiple topics. Messages included tenant ID, customer email, invoice amount, and payment metadata.

Reviewers found a test consumer could create new subscriptions and read message history; the DLQ also held payloads indefinitely. Another connector exported the entire topic to a shared analytics environment.

The team redesigned the architecture:

| Component | Design | Controls |
|---|---|---|
| Topic | Dedicated invoice-events topic per environment | Owner and data classification |
| Producer | Billing API with dedicated identity | Write only to the invoice topic |
| Billing consumer | Dedicated identity | Read topic and billing group |
| Notification consumer | Dedicated subscription | Receives only required fields or filtered events |
| Analytics connector | Dedicated principal | Reads only approved topic; approved destination |
| DLQ | Domain-specific DLQ | ACLs, retention, and operator workflow |
| Schema | Versioned schema and compatibility review | Separate register and admin permissions |
| Tenant context | Derived from authenticated requests | Consumer verifies tenant before writing |
| Retention/replay | Aligned with business purpose | Replay requires ticket, scope, and audit |

The team eliminated shared credentials, restricted subscription creation, and granted replay permissions to operators via JIT. The notification consumer receives a minimal representation without full invoice records. The analytics connector exports only approved fields while preserving region/data policies.

Staging tests used two simulated tenants and messages across different schema versions. The team verified unauthorized consumers could not subscribe, notifications did not receive extraneous fields, replays generated audit events, DLQs did not broaden read access, and connectors could not read other topics. They also verified retention and subscription deletion upon application retirement.

This example shows a topic is a data transit hub with multiple copies and consumers. Protecting topics requires combining identity, ACLs, schemas, data minimization, retention, replay governance, and destination controls.

## 28. Tracking metrics

Useful metrics:

- Number of topics, queues, subscriptions, and consumer groups per cluster/environment.
- Percentage of topics with owners and data classifications.
- Number of principals holding wildcard or admin permissions.
- Number of producers/consumers using shared credentials.
- Number of new subscriptions and ownerless subscriptions.
- Consumer lag, unacked messages, and offset-reset/replay events.
- Retention duration and message volume by classification.
- DLQ volume, retry rate, and failed-message resolution time.
- Message size, publish rate, connections, and partition skew.
- Number of new connectors/destinations and cross-account/region data flows.
- Number of schema changes, compatibility failures, and ACL drift events.
- Time to revoke permissions when a service is decommissioned.

Clearly define denominators and telemetry sources. High hit rates or throughput do not prove a topic is secure; track permissions, data, retention, replays, and downstream flows alongside performance.

## 29. Self-check list

Before considering a topic governed, verify:

1. Are the broker, topic semantics, partitions, subscriptions, and consumer groups identified?
2. Does each topic have an owner, purpose, environment, and data classification?
3. Do producers and consumers use dedicated identities with properly scoped permissions?
4. Do ACLs/IAM policies contain overly broad wildcards, prefixes, or create-subscription rights?
5. Are tenant context and partition/routing keys verified from trusted sources?
6. Are payloads, headers, schema versions, and business invariants validated?
7. Does the schema registry enforce authentication, compatibility policies, and auditing?
8. Do retention, compaction, subscription retention, archives, and backups have clear lifecycles?
9. Do replays, offset resets, seeks, and historical subscription creations require approval/auditing?
10. Do consumers enforce idempotency, deduplication, and appropriate ordering handling?
11. Do retries, poison messages, and DLQs have limits, dedicated ACLs, and dedicated retention?
12. Are message size, rate, quotas, partition skew, and backpressure controlled?
13. Are TLS, authentication, network segmentation, and encryption at rest appropriate?
14. Do connectors, bridges, mirrors, and downstream destinations have owners and allowlists?
15. Are control-plane changes, audit logs, alerts, and revocation procedures traceable?

If any cannot be answered, document the topic, broker, producers, consumers, data class, ACLs, retention, replay path, and owner responsible for verification. A useful topic inventory must tell you who can publish or receive messages, what data messages carry, how long they are retained and replayable, which systems receive them, and how permissions and data are revoked when integrations end.
