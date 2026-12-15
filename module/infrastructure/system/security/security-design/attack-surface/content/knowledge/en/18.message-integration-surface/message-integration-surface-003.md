# Message broker

## Learning objectives

After this lesson, you will be able to:

- Explain the role of a message broker in asynchronous integration architectures.
- Identify brokers, clusters, listeners, topics, queues, exchanges, subscriptions, and connectors.
- Map producer, broker, and consumer flows along with trust boundaries.
- Evaluate authentication, authorization, ACLs, and tenant isolation for each operation.
- Design TLS, certificates, secrets, and workload identities for broker connections.
- Recognize risks of message injection, schema abuse, replay, duplicates, poison messages, and resource exhaustion.
- Protect persistence, retention, replication, dead-letter queues, and admin interfaces.
- Monitor message flows, access permissions, configuration changes, and anomalous behavior.
- Test a message broker within an approved scope using test accounts and fixture data.

## 1. What is a message broker?

A **message broker** is an intermediary component that receives, stores, or routes messages between applications and services. A broker lets producers send data without needing to know where consumers are running or when they will process it.

Message brokers typically support:
- Asynchronous communication between services.
- Work queues and load distribution.
- Publish/subscribe by topic or routing key.
- Buffering when consumers are slow or temporarily unavailable.
- Retries, acknowledgements, and dead-letter handling.
- Event streaming, event log storage, and replay.
- Integration across internal systems, partners, and cloud platforms.

Common systems include Apache Kafka, RabbitMQ, ActiveMQ, Apache Pulsar, NATS, Redis Streams, and managed messaging services from cloud providers. Each product has its own queue, topic, partition, acknowledgement, retention, authorization, and clustering model.

A broker does not automatically make messages trustworthy. Messages can originate from compromised clients, buggy producers, external partners, or overly privileged connectors. Consumers must verify provenance, schema, content, and business permissions before taking action.

## 2. Why is a message broker part of the attack surface?

A broker often connects many systems and can hold business data, processing commands, identity information, or security events. Broad publish permission can allow an attacker to inject forged messages into processing pipelines. Overly broad consume permission can expose data across multiple services or tenants.

Components to inventory:
- Broker nodes, clusters, and listeners.
- Producers, consumers, and service identities.
- Topics, queues, exchanges, routing keys, and subscriptions.
- Schema registries and message converters.
- Connectors, bridges, stream processors, and integration runtimes.
- Admin APIs, management UIs, and metrics endpoints.
- Replication, persistence, backups, and storage.
- Dead-letter queues, retry queues, and replay tools.
- Certificates, secrets, tokens, and KMS integrations.
- Network routes, firewalls, DNS, and load balancers.

### 2.1. Minimum inventory

| Field | Content |
|---|---|
| Broker ID | Broker or cluster identifier |
| Product/version | Product, version, and runtime |
| Environment | Production, staging, development, or DR |
| Owner | Operations team and application team |
| Listener | Hostname, port, and protocol |
| Network zone | Public, private, management, or isolated |
| Authentication | SASL, certificate, token, identity provider, or other mechanism |
| Authorization | ACL, role, policy, and resource scope |
| Topics/queues | Names, purpose, owner, and classification |
| Producers/consumers | Workload identities and dependencies |
| Data classification | Sensitivity level of messages |
| Retention | Retention duration and deletion policy |
| Persistence/replication | Durability, replicas, and backups |
| Integrations | Connectors, bridges, schema registry, and webhooks |
| Monitoring | Audit logs, message metrics, and alerts |
| Review | Evidence, exceptions, and review date |

The inventory must cover production brokers, integration brokers, temporary clusters, test environments, and administrative endpoints.

## 3. Message flow architecture and trust boundaries

A basic messaging flow consists of a producer sending a message, the broker authenticating and checking permissions, the broker storing or routing the message, and a consumer receiving and processing it.

~~~mermaid
flowchart LR
    A[Producer workload] --> B[Authentication and TLS]
    B --> C[Broker listener]
    C --> D[Authorization and routing]
    D --> E[(Topic / Queue)]
    E --> F[Consumer identity]
    F --> G[Schema and message validation]
    G --> H[Business processing]
    E --> I[Retry / Dead-letter queue]
    C --> J[Audit and metrics]
    K[Admin / connector] --> L[Management plane]
    L --> C
~~~

The diagram is a conceptual model. Some brokers separate the control plane, data plane, metadata service, schema registry, and storage nodes. Identify precisely which components accept client connections and which hold cluster administration privileges.

### 3.1. Boundaries to map

- Internal producers and external producers.
- Broker listeners and network ingress.
- Inter-broker nodes within a cluster.
- Consumer groups or subscriptions.
- Schema registries and message converters.
- Connectors accessing databases, object storage, or SaaS.
- Admin interfaces and the control plane.
- Persistence volumes, replicas, and backups.
- Dead-letter queues and replay tools.
- Monitoring agents and audit pipelines.

### 3.2. Mapping questions

- Who is allowed to publish to a topic or queue?
- Who is allowed to consume, browse, list, or replay messages?
- Can a producer arbitrarily choose a topic or routing key?
- Can a consumer read another tenant's messages?
- Are messages verified for origin or validated against schemas?
- Does the broker retain sensitive messages longer than required?
- Who can create topics, modify ACLs, or delete queues?
- Which credentials do connectors use and how broad are their permissions?
- Can retries and dead-lettering create infinite loops?
- Where are messages encrypted and do logs capture message contents?

## 4. Messaging models and security focus areas

### 4.1. Queue

A queue stores messages for one or more consumers to process. Depending on the system, a message is typically delivered to one consumer and acknowledgement confirms completion.

Risks include unauthorized queue access, consumers receiving duplicate messages, messages being retained too long, or queues filling up. Enforce limits on permissions, queue depth, message size, retention, and consumer concurrency.

### 4.2. Publish/subscribe

Producers publish messages to a topic; multiple subscribers can receive the same event. Topics typically represent event types or business domains.

An overly broad topic ACL can let producers forge events or consumers read out-of-scope data. Separate publish and subscribe permissions by service identity.

### 4.3. Event streaming

Streaming systems can store messages across partitions with retention, allowing consumers to read back from an offset. Replay is useful for recovery and analytics, but it can also cause a business event to be processed multiple times.

Control permissions for reading offsets, resetting consumer positions, retention, compacted topics, and replay rights.

### 4.4. Exchanges and routing keys

Some brokers route messages through exchanges, routing keys, bindings, or headers. If a producer can choose arbitrary routing keys, it may send messages to unintended queues if policies do not constrain them.

Inspect both exchange publish permissions and the ability to create bindings, queues, or routing patterns.

### 4.5. Consumer groups and subscriptions

Consumer groups distribute load and track progress. Permissions to join groups, read partitions, create subscriptions, or alter offsets must be restricted to prevent spoofed consumers or unauthorized data replay.

## 5. Listeners, protocols, and network exposure

A broker can expose multiple listeners for clients, clustering, replication, management, metrics, or compatibility protocols.

Examples of common ports, for reference only:

| System/protocol | Common port |
|---|---:|
| Kafka plaintext or TLS listener | 9092 or custom configured |
| Kafka controller/quorum | 9093 or custom configured |
| RabbitMQ AMQP | 5672 |
| RabbitMQ AMQP over TLS | 5671 |
| RabbitMQ management UI/API | 15672 |
| RabbitMQ management over TLS | 15671 |
| MQTT | 1883 |
| MQTT over TLS | 8883 |
| NATS client | 4222 |
| NATS monitoring | 8222 |
| Redis | 6379 |
| Pulsar broker binary protocol | 6650 |
| Pulsar HTTP service | 8080 |

Default ports vary by version and deployment. Never rely on port numbers alone to conclude the service type or security posture.

### 5.1. Binding and interfaces

Determine whether listeners bind to loopback, private interfaces, wildcards, or public interfaces. Wildcard binding can cause listeners to accept traffic on unintended interfaces; firewalls and network policies must restrict sources.

Inspect IPv4 and IPv6 separately. Never assume an IPv4 firewall rule automatically protects an IPv6 endpoint.

### 5.2. Network segmentation

Separate client traffic, cluster traffic, management traffic, and replication traffic where the architecture supports it. Allow only identified source workloads or subnets.

### 5.3. Do not expose management ports to the Internet

Management UIs/APIs can create users, change ACLs, create queues, or alter configuration. Permit access only from a management network or privileged access gateway.

### 5.4. Egress control

Brokers and connectors rarely require unrestricted outbound Internet access. Limit egress to DNS, identity providers, schema registries, storage, and required integration endpoints.

## 6. Authentication for producers, consumers, and administrators

Authentication identifies the principal connecting to the broker. Mechanisms may include:
- SASL/SCRAM or challenge-response mechanisms.
- SASL/OAUTHBEARER or token-based authentication.
- TLS client certificates.
- Kerberos or integrated identity.
- Username/password managed via a secret manager.
- Cloud IAM or workload identity.
- Credentials issued by a managed messaging service.

### 6.1. Dedicated identity per workload

Every producer, consumer, connector, and admin tool should use its own identity. Do not share a single cluster-wide credential across multiple services because doing so impedes least privilege and attribution.

### 6.2. Short-lived credentials

Prefer automatically issued tokens or credentials with expiration and rotation. If static passwords or keys are used, enforce secret managers, rotation, auditing, and revocation procedures.

### 6.3. Authentication is not authorization

Successful authentication only identifies the principal. The broker must still check whether the principal is authorized to publish, consume, create, describe, alter, or delete the specific resource.

### 6.4. Anonymous access

Disable anonymous or guest access unless backed by an approved requirement. If a public endpoint exists, enforce very explicit policies covering resources, actions, rates, and permitted data.

### 6.5. Administrator identity

Separate administrative accounts from application identities. Require MFA or privileged access workflows, auditing, and approvals for modifying ACLs, listeners, replication, or retention.

## 7. Authorization, ACLs, and resource scope

Authorization determines which actions a principal can execute on which resources.

Common actions:
- Connect: open a connection to the broker.
- Publish/Write: send messages.
- Consume/Read: receive messages.
- Describe/List: inspect metadata or list resources.
- Create: create topics, queues, exchanges, or subscriptions.
- Alter: change configurations, bindings, retention, or policies.
- Delete: delete resources or messages as supported by the broker.
- Manage/ClusterAdmin: broad administrative operations.

### 7.1. Scoping permissions by topic and queue

Grant producers write access only to required topics; grant consumers read access only to required topics and groups/subscriptions. Never grant cluster-wide wildcard permissions if a workload needs only a subset of resources.

### 7.2. Separating publish and consume

A service that only emits events does not need read access to every topic. Likewise, a consumer that only processes events does not need permission to create or delete topics.

### 7.3. Separating administrative and operational permissions

Creating topics, changing retention, modifying ACLs, and deleting resources have broad impact. Separate these privileges from day-to-day publish/consume permissions.

### 7.4. Conceptual policy example

~~~yaml
principal: billing-event-producer
resources:
  topics:
    - billing.invoice-created
actions:
  - connect
  - publish
deny:
  - consume
  - topic_create
  - topic_delete
  - cluster_admin
owner: billing-platform
review: approved
~~~

This is a pseudo-policy to illustrate the concept. It is not direct implementation syntax for Kafka, RabbitMQ, Pulsar, or NATS. Use the broker's official ACL model and verify effective policy outcomes.

### 7.5. Auditing wildcards and inheritance

A pattern such as a billing wildcard might match more topics than intended. Audit wildcards, inherited roles, default permissions, and permissions granted via group or organization policies.

## 8. Tenant isolation and data separation

In multi-tenant environments, a broker may share a cluster across multiple customers or business domains. Ensure one tenant cannot publish to or consume messages belonging to another tenant.

Models may include:
- Dedicated clusters per tenant or data classification tier.
- Dedicated namespaces/virtual hosts.
- Tenant-prefixed topics or queues.
- Principal- and resource-scoped ACLs.
- Separate schemas and encryption keys where needed.
- Consumer identities bound to tenant context.

### 8.1. Do not trust the tenant ID inside a message

A producer-supplied tenant ID is only input data. Consumers must verify that it matches the authenticated identity, routing context, or verified permissions.

### 8.2. Do not rely solely on topic names

Topic naming prefixes help organization, but they do not create a security boundary if ACLs allow wildcard reads or writes.

### 8.3. Cross-tenant events

Some events legitimately serve multiple tenants or aggregation systems. They must have clear ownership, purpose, data minimization, and explicit policies; never use admin privileges to bypass isolation.

## 9. TLS, certificates, and transport protection

Messages may contain personal data, transactions, tokens, processing commands, or internal events. Use TLS for client-to-broker and cluster/replication links when required by the threat model.

### 9.1. Client-to-broker TLS

Clients verify the broker's certificate chain and hostname. Never enable encryption while skipping certificate verification.

### 9.2. Broker-to-broker TLS

Cluster communication and replication must also be protected. A spoofed node or peer can corrupt metadata, partitions, or message flows.

### 9.3. mTLS

mTLS lets the broker verify client certificates and clients verify the broker. Certificate identities must map to appropriate principals and ACLs.

### 9.4. Certificate lifecycle

Manage issuance, SANs, expiry, renewal, rotation, and revocation. Avoid sharing a single private key across all workloads when separation is feasible.

### 9.5. TLS termination at proxies

If a proxy terminates TLS and forwards plaintext to the broker, the proxy-to-broker segment must be evaluated separately. Consider re-encryption and backend certificate verification.

## 10. Message formats, schemas, and validation

Brokers generally transport messages without fully understanding business semantics. The consumer is responsible for checking schema, types, sizes, and business conditions before executing side effects.

### 10.1. Schema registry

A schema registry manages versions and compatibility of message formats. Control who can register schemas, change compatibility modes, or delete versions.

### 10.2. Validation at the consumer

Consumers should verify:
- Supported schema and version.
- Required fields and data types.
- Structural size and nesting depth.
- Enums and values within valid domains.
- Timestamps, expiry, and event types.
- Tenant context and authorization.
- Idempotency key or event ID.
- Contents within business bounds.

### 10.3. Do not trust the producer

Producers can have bugs or be compromised. Never skip validation simply because a message originates from an internal topic or valid service account.

### 10.4. Schema evolution

Schema changes can cause older consumers to misinterpret data or ignore critical fields. Use compatibility policies, versioning, and contract tests.

### 10.5. Serialization and deserialization

Avoid mechanisms that deserialize arbitrary objects from untrusted messages. Prefer explicit-schema formats such as JSON, Avro, or Protobuf with updated parsers and size/depth limits.

Never enable polymorphic deserialization or arbitrary class loading from message data without a reviewed safe design.

## 11. Message injection and event spoofing

Message injection occurs when an unauthorized principal or compromised producer sends content causing a consumer to perform unintended actions.

Examples:
- Emitting a forged event confirming payment.
- Sending commands to create or delete accounts.
- Spoofing events that update order statuses.
- Sending events carrying another organization's tenant ID.
- Sending payloads that cause a consumer to call out-of-scope APIs or query unauthorized data.

Mitigations:
- Dedicated authentication per producer.
- Topic/resource-scoped publish ACLs.
- Verification of event origin and business authorization.
- Message signing or integrity mechanisms when provenance must hold across multiple brokers.
- Consumer-side schema and business validation.
- Idempotency and replay defenses.
- Auditing producer identity and event ID.

Message signing does not replace ACLs. Even if a producer is authorized to sign arbitrary payloads, the consumer must still verify business permissions and content.

## 12. Replay, duplicates, and ordering

### 12.1. Replay

A message can be resent via retries, consumer restarts, offset resets, or manual replay operations. Attackers may also attempt to replay old events if authentication and anti-replay controls are weak.

Use event IDs, timestamps/expiry, sequences, or nonces as needed. Consumers must track whether an event has already been processed.

### 12.2. Duplicate delivery

Some systems guarantee at-least-once delivery, meaning consumers can receive the same message repeatedly. Never assume each message is processed only once.

Design idempotent handlers so repeated processing does not create duplicate payments, state transitions, or side effects.

### 12.3. Exactly-once semantics

Some brokers support exactly-once within specific scopes and conditions. This property does not automatically guarantee single execution of side effects in external databases or services. Understand transaction boundaries, producer idempotence, consumer offsets, and integrations.

### 12.4. Ordering

Ordering is typically guaranteed only within a specific partition, queue, or key. If business logic depends on order, design partition keys, sequences, and concurrency appropriately.

### 12.5. Expiry and stale events

Old messages may no longer be valid when processed. Check event timestamps, versions, current state, and deadlines prior to performing side effects.

## 13. Poison messages, retries, and dead-letter queues

A poison message is one that repeatedly causes a consumer to fail or cannot be processed. Infinite retries can clog queues or generate massive load.

### 13.1. Retry policy

Configure retry counts, backoff, jitter, and total duration caps. Distinguish transient errors from schema or business errors that cannot self-heal.

### 13.2. Dead-letter queue (DLQ)

A DLQ stores messages that fail processing after retries or per policy. DLQs can hold sensitive payloads and malicious messages, so they require dedicated ACLs, encryption, retention, and ownership.

### 13.3. Re-drive and replay

Re-drive tools move messages from the DLQ back into processing. Require approval, schema validation, removal of malicious messages, and idempotency verification before replaying.

### 13.4. Avoiding retry storms

If a downstream system is failing, continuous retries can worsen the outage. Use exponential backoff, circuit breakers, queue limits, and monitoring.

### 13.5. DLQ limits

Set appropriate retention and capacity. Alert when DLQs spike or contain prohibited data types. Never purge a DLQ before preserving evidence during an active investigation.

## 14. Resource exhaustion and message abuse

Brokers can be overloaded by:
- Oversized messages.
- High publish rates.
- Slow consumers or missing acknowledgements.
- Excessive connections or subscriptions.
- Queues/topics lacking appropriate retention limits.
- Imbalanced partitions or routing keys.
- Continuously growing retries and DLQs.
- Compressed messages causing high CPU/memory consumption on decompression.
- Deeply nested payloads or structures incurring high parser costs.

Mitigations:
- Cap message size and batch size.
- Cap connections, producer rates, and consumer concurrency.
- Manage quotas per principal/tenant.
- Set retention, queue lengths, and disk watermarks.
- Control compression and decompression ratios.
- Monitor consumer lag and broker resources.
- Implement backpressure and admission control.
- Conduct capacity testing in approved environments and load profiles.

## 15. Persistence, retention, and storage security

Brokers can persist messages on disk, in log segments, journals, or managed storage. Stored data can remain after consumers finish processing or after messages expire semantically.

Control:
- Encryption at rest.
- Disk permissions and volume access.
- Retention and compaction.
- Snapshots, backups, and restores.
- Segment/journal cleanup.
- Data deletion and legal holds.
- Storage capacity and disk watermarks.
- Access to log files and data directories.

### 15.1. Retention

Set retention based on business purpose and classification. Do not keep messages containing sensitive data indefinitely just because the broker supports long retention.

### 15.2. Compaction

Log compaction retains the latest record per key, but compaction should not be treated as immediate secure deletion. Old segments, replicas, and backups may still persist.

### 15.3. Backups and restores

Backups require encryption, access control, and permission separation from regular workloads. Test restores to verify messages, metadata, ACLs, and schemas recover accurately.

### 15.4. Data residency

Replication and backups can move messages into other regions or accounts. Verify data locations, contractual obligations, and regulatory requirements.

## 16. Replication, clustering, and metadata plane

Clusters can comprise broker nodes, controllers, metadata services, quorums, or coordination components.

Risks:
- Exposed internal listeners.
- Rogue nodes joining the cluster.
- Unencrypted replication traffic.
- Compromised controller/admin credentials.
- Altered quorum or metadata.
- Replica lag losing latest data during failover.
- Out-of-process cluster reconfiguration.

Mitigations:
- Separate client listeners from inter-broker/controller listeners.
- Authenticate peers and encrypt internal traffic.
- Restrict source nodes via allowlists.
- Protect metadata stores and quorums.
- Audit membership and partition changes.
- Test failover and recovery.
- Protect metadata backups alongside ACLs.

## 17. Connectors, bridges, and integration runtimes

Connectors can read from databases, object storage, SaaS, or APIs and publish into a broker; or consume messages and write to external systems.

Connectors expand the attack surface because they typically hold credentials to multiple systems.

### 17.1. Credential scope

Each connector uses a dedicated identity. Grant access only to necessary topics, tables, buckets, or APIs. Never give a regular connector broker or database admin credentials.

### 17.2. Plugins and transforms

Plugins, message transforms, custom serializers, and scripts may execute code inside privileged processes. Install only from trusted sources, pin versions, review dependencies, and restrict filesystem/network permissions.

### 17.3. Data mapping

Review field mappings, masking, and classification. Connectors must not inadvertently publish secrets, passwords, tokens, or unnecessary personal data.

### 17.4. Connector retries and dead-letters

Connectors may maintain their own retries, offsets, and DLQs. Monitor both connector and broker state to prevent lost, duplicated, or looping messages.

### 17.5. Bridges and external integrations

Bridges to partner brokers or cloud services require peer verification, TLS, authentication, ACLs, and data transfer scoping. Never open broad trust between two clusters solely because network connectivity exists.

## 18. Admin interfaces, schema registries, and management APIs

The management plane can create topics/queues, alter ACLs, change retention, delete data, or configure connectors.

Points to protect:
- Web management UIs.
- Admin APIs and CLI endpoints.
- Schema registries.
- Controller/quorum interfaces.
- Metrics and diagnostic endpoints.
- Connector management APIs.
- Backup/restore interfaces.

### 18.1. Separating management networks

Permit admin access only from management subnets, VPNs, or privileged access gateways. Never share admin endpoints with client applications.

### 18.2. MFA and auditing

Use individual identities, MFA, and approvals for sensitive changes. Log who alters ACLs, listeners, retention, schema compatibility, connectors, and cluster membership.

### 18.3. Schema registry

Restrict who can register, modify, or delete schemas. Malicious or incompatible schemas can break consumers and trigger mass failures.

### 18.4. Metrics

Metrics can reveal topic names, consumer groups, tenants, message rates, and topology. Restrict scraping permissions and protect dashboards.

## 19. Webhooks, bridges, and message-to-action

Some systems convert messages into webhooks, emails, payment requests, jobs, or control commands. This is the boundary from data to action.

Verify:
- Is message origin authenticated?
- Does the consumer check authorization per action?
- Can URLs or destinations be controlled by the producer?
- Is there an SSRF risk when consumers call URLs inside payloads?
- Are destination allowlists and egress controls enforced?
- Are rate limits and idempotency enforced?
- Is there audit correlation from message to action?

Never let untrusted payloads specify arbitrary URLs, commands, file paths, or service names that consumers access. If business logic requires dynamic destinations, validate against server-side allowlists and policies.

## 20. Message confidentiality and data minimization

Messages can be stored across brokers, replicas, DLQs, logs, traces, backups, and consumer caches. Inspect the entire data lifecycle.

Mitigations:
- Include only necessary fields in messages.
- Avoid passwords, access tokens, and private keys.
- Use secret manager references rather than embedding secrets.
- Encrypt data in transit and at rest.
- Mask payloads in logs and traces.
- Restrict consumers according to data classification.
- Enforce retention and deletion policies.
- Classify DLQs and backups identically to primary data.
- Consider end-to-end payload encryption when the broker should not read plaintext.

TLS protects only data in transit. Encryption at rest protects storage per the key model; neither replaces ACLs and principal controls.

## 21. Logging, auditing, and monitoring

Combine broker audit logs, client telemetry, connector logs, and consumer processing metrics.

### 21.1. Events to collect

- Authentication successes/failures.
- Principal connects/disconnects.
- Publish, consume, and administrative operations per policy.
- ACL, user, role, and listener changes.
- Topic/queue creations, deletions, and alterations.
- Consumer group/subscription changes.
- Offset resets or replays.
- DLQ and retry volumes.
- Connector states and credential rotations.
- Replication, leader elections, and failovers.
- Storage, disk watermarks, and retention cleanup.

### 21.2. Anomalous signals

- New producers publishing to sensitive topics.
- Unrecognized consumers reading topics or groups outside their workload.
- Spikes in message rates or sizes.
- Multiple authentication failures.
- Newly granted wildcard ACLs or admin roles.
- Unscheduled offset resets or replays.
- Rapid DLQ growth.
- Prolonged consumer lag or rising queue backlogs.
- Connectors altering destinations or credentials.
- Newly opened broker listeners or management ports.
- Disabled audit logging.

### 21.3. Protecting logs

Never record passwords, tokens, private keys, or full signed URLs. Mask payload logs according to classification. Restrict log read access because message metadata can also be sensitive.

### 21.4. Correlation

Use event IDs, trace IDs, producer identities, and consumer identities to link a message to downstream actions. Synchronize clocks across brokers, producers, consumers, and target systems.

## 22. Change management and secure configuration

Broker changes can affect the entire integration ecosystem. Every change requires an owner, rationale, scope, and rollback plan.

Sensitive changes:
- Listeners, bind addresses, and ports.
- Authentication mechanisms and certificates.
- ACLs, roles, and tenant mappings.
- Topics/queues, partitions, and routing.
- Retention, compaction, and DLQ policies.
- Replication and cluster membership.
- Schema compatibility.
- Connectors, plugins, and transforms.
- Management endpoints and audit configurations.

Use infrastructure as code or configuration management where appropriate. Track drift between baselines and running configurations. Exceptions require approvers, expiration dates, and evidence.

## 23. Message broker incident response

When unauthorized broker access, spoofed messages, or data exposure is suspected:

### Step 1: Confirm scope

Record the cluster, nodes, listeners, topics/queues, principals, producers/consumers, connectors, timestamps, and related alerts.

### Step 2: Preserve evidence

Collect broker audit logs, authentication logs, ACL snapshots, topic metadata, connector configurations, consumer offsets, DLQs, and network events. Avoid operations that destroy messages or metadata needed for investigation.

### Step 3: Containment

Per the incident commander:
- Revoke or disable compromised principals.
- Narrow ACLs or network access.
- Pause producers/connectors showing signs of abuse.
- Isolate management endpoints if needed.
- Block unauthorized outbound destinations.
- Preserve relevant messages and offsets.

### Step 4: Impact assessment

Identify which messages were published, consumed, replayed, altered, or deleted. Determine which side effects consumers executed, what data was forwarded, and which tenants were impacted.

### Step 5: Remediation

- Rotate credentials, tokens, and certificates.
- Fix ACLs, topic/queue policies, and tenant mappings.
- Verify schemas, producers, and consumers.
- Restore messages or offsets from trusted sources if necessary.
- Delete or quarantine malicious messages per procedure.
- Patch brokers, plugins, and connectors.
- Update monitoring and alerts.

### Step 6: Recovery

Reprocess verified messages according to the idempotency plan. Monitor consumer lag, DLQs, replication, and downstream consistency.

### Step 7: Lessons learned

Update inventories, trust maps, access reviews, retention, replay procedures, and policy-as-code. Add tests to prevent recurrence.

## 24. Controlled message broker testing workflow

### Step 1: Confirm scope

Record the broker/cluster, environment, listeners, topics/queues, test principals, producer/consumer fixtures, and permitted operations. Never publish destructive payloads or flood production.

### Step 2: Gather configuration

Collect listeners, TLS, authentication, ACLs, topic/queue metadata, retention, replication, connectors, and management endpoints. Prefer read-only permissions.

### Step 3: Check network exposure

Verify client listeners accept only allowed sources; management, cluster, and replication ports are not exposed beyond scope. Check both IPv4/IPv6 and private routes.

### Step 4: Check authentication

Use dedicated test principals to confirm legitimate clients connect and invalid principals are rejected. Never use another user's real credentials.

### Step 5: Check authorization

Verify producers publish only to granted resources; consumers consume only required topics/queues; admin actions are denied to application identities.

### Step 6: Check tenant isolation

Use two tenant fixtures to confirm tenant A's producer/consumer cannot read or write tenant B's resources.

### Step 7: Check TLS

Verify certificate chains, hostnames, TLS policies, and mTLS if used. Check both client-to-broker and broker-to-broker connections.

### Step 8: Check message handling

Use valid fixtures, malformed schemas, and small duplicate messages. Verify consumer validation, idempotency, and DLQ behavior per policy. Never send exploit payloads into production.

### Step 9: Check retention and replay

Verify retention, offsets, and replay permissions using test topics. Never reset offsets or delete production messages to test.

### Step 10: Check monitoring

Generate an approved test event to verify audits, metrics, alerts, and correlation IDs. Confirm logs do not store secrets or sensitive payloads.

### Step 11: Record evidence

Document the broker, test principal, resource, event ID, timestamp, outcome, and owner. Redact tokens, passwords, certificate private keys, and sensitive content.

## 25. Read-only inspection command examples

The commands below illustrate checking status and configuration in an approved environment. Exact syntax depends on version and deployment.

Check RabbitMQ node status:

~~~bash
rabbitmq-diagnostics status
~~~

List RabbitMQ listeners:

~~~bash
rabbitmq-diagnostics listeners
~~~

List RabbitMQ users:

~~~bash
rabbitmqctl list_users
~~~

List RabbitMQ vhosts and permission metadata:

~~~bash
rabbitmqctl list_vhosts
rabbitmqctl list_permissions
~~~

List Kafka topic metadata using a client tool configured for read-only access:

~~~bash
kafka-topics.sh --bootstrap-server broker.internal.example:9092 --list --command-config client.properties
~~~

List Kafka consumer groups:

~~~bash
kafka-consumer-groups.sh --bootstrap-server broker.internal.example:9092 --list --command-config client.properties
~~~

Inspect Services in an authorized Kubernetes namespace:

~~~bash
kubectl get services,endpoints,endpointslices -n messaging
~~~

Commands may require administrative privileges or reveal usernames, vhosts, topics, and topology. Use read-only principals, mask sensitive details, and avoid running mutating commands such as delete, purge, reset-offset, or policy updates during inventory steps.

## 26. Practical example: payment events via Kafka

An e-commerce platform uses Kafka to transmit events from an order service to a payment worker, notification service, and analytics.

Assessment workflow:

1. **Mapping:** identify producers, broker clusters, topics, consumer groups, schema registry, and downstream systems.
2. **Identity:** order service has a dedicated principal permitted to publish only to the order-event topic.
3. **Consumer:** payment worker reads only required topics; analytics is barred from reading topics containing sensitive payment data without a valid purpose.
4. **Network:** client listeners and inter-broker listeners are separated; management endpoints are accessible only from the management network.
5. **TLS:** clients and brokers verify certificates; broker-to-broker traffic is encrypted.
6. **Schema:** events carry versions, event IDs, order IDs, and required fields; consumers validate prior to processing.
7. **Replay:** payment worker uses an idempotency key to prevent duplicate payment processing.
8. **Retry/DLQ:** transient failures undergo bounded retries; poison messages move to a DLQ with dedicated ACLs and retention.
9. **Data minimization:** events omit card numbers and secrets; sensitive data is handled through a specialized system.
10. **Monitoring:** alerts cover unfamiliar producers, ACL changes, consumer lag, replays, and DLQ spikes.
11. **Incident response:** if a producer credential is exposed, revoke the principal, identify emitted events, and reconcile downstream transactions.
12. **Testing:** use fixture topics and accounts to verify producers/consumers cannot access out-of-scope topics.

The desired outcome is that messages are emitted and received only by authorized workloads, consumers verify data before side effects, and event flows remain traceable.

## 27. Sample message broker inventory

Illustrative metadata example:

~~~yaml
broker_id: PAYMENT-EVENTS-01
product: kafka
environment: production
owner: messaging-platform
cluster:
  nodes: managed_cluster
  client_listener: private_tls
  inter_broker_listener: private_mtls
  management_access: management_network_only
authentication:
  mechanism: workload_identity_or_sasl
  anonymous_access: disabled
authorization:
  model: topic_and_group_acl
  wildcard_permissions: prohibited_without_exception
resources:
  - name: payment.authorization-requested
    classification: confidential
    producers:
      - order-service
    consumers:
      - payment-worker
    retention: approved-policy
    schema: payment-event-v2
message_controls:
  max_size: enforced
  schema_validation: required
  idempotency: required_for_side_effects
  replay: privileged_and_audited
  dead_letter_queue: restricted
transport:
  client_tls: required
  hostname_verification: required
  broker_tls: required
storage:
  encryption_at_rest: enabled
  replication: approved
  backup: monitored
monitoring:
  auth_audit: enabled
  acl_changes: alerted
  consumer_lag: monitored
  dlq_volume: alerted
review:
  owner: messaging-platform
  date: "2027-05-01"
~~~

Values are illustrative only. Actual inventories must reflect the ACLs, identities, retention, protocols, and configurations of the live broker.

## 28. Common mistakes

**Assuming an internal broker is trustworthy:** internal workloads can still be compromised; producers and consumers require dedicated identities.

**Using a single cluster-wide credential:** hard to limit permissions and investigate message origins.

**Granting wildcard ACLs:** producers or consumers can affect more topics/queues than needed.

**Enabling TLS without certificate verification:** clients can connect to spoofed brokers.

**Trusting tenant IDs in payloads:** consumers must verify tenant context from trusted sources.

**Letting consumers execute arbitrary message content:** messages can cause SSRF, command execution, or out-of-scope resource access.

**Deserializing arbitrary objects:** unsafe parsers or class loading can lead to code execution or resource faults.

**Failing to prevent replay and duplicates:** consumers can execute side effects multiple times.

**Retrying infinitely:** poison messages can clog queues and downstream services.

**Leaving DLQs unprotected:** DLQs can store sensitive or malicious payloads.

**Retaining messages indefinitely:** increases costs and prolongs data exposure windows.

**Leaving management interfaces exposed:** attackers can create users, alter ACLs, or delete topics.

**Neglecting connector controls:** connectors typically hold access to multiple systems and can become lateral movement paths.

**Failing to monitor offset resets and replays:** historical data can be reprocessed undetected.

**Logging entire payloads:** logs and traces become data leakage points.

## 29. Message broker review checklist

- [ ] Brokers, clusters, listeners, and versions are inventoried.
- [ ] Producers, consumers, connectors, and downstream systems are mapped.
- [ ] Client, cluster, replication, and management listeners are clearly separated.
- [ ] Network exposure is restricted by source and purpose.
- [ ] IPv4, IPv6, and DNS endpoints are reviewed.
- [ ] Management UIs/APIs are accessible only from the management network.
- [ ] Every producer, consumer, and connector has a dedicated identity.
- [ ] Anonymous access is disabled or covered by an approved exception.
- [ ] Authentication uses strong mechanisms and credentials rotate.
- [ ] ACLs restrict actions per topic, queue, exchange, group, and resource.
- [ ] Publish, consume, create, alter, and delete permissions are separated.
- [ ] Tenant isolation is tested using fixture principals.
- [ ] TLS and certificate verification are required per policy.
- [ ] Broker-to-broker and replication traffic are protected.
- [ ] Schema registry enforces access controls and compatibility policies.
- [ ] Consumers validate schema, size, type, tenant, and business rules.
- [ ] Deserialization does not load arbitrary objects/classes.
- [ ] Replay, duplicates, and idempotency are handled.
- [ ] Retries are bounded with backoff and dedicated DLQs.
- [ ] Message sizes, rates, quotas, and connections are capped.
- [ ] Retention, compaction, backups, and deletion match classification.
- [ ] Connectors/plugins are controlled by version, source, and credentials.
- [ ] Webhooks or message-to-action paths enforce destination allowlists and authorization.
- [ ] Audits log authentication, ACLs, admin actions, and appropriate message operations.
- [ ] Logs and traces do not store secrets or full sensitive payloads.
- [ ] Alerts exist for ACL changes, unfamiliar producers/consumers, replays, and DLQ spikes.
- [ ] Playbooks cover broker compromise and message injection response.
- [ ] Owners, exception expirations, and review schedules are up to date.

## 30. Conclusion

A message broker is a central integration hub linking producers, consumers, connectors, and multiple data domains. Its attack surface spans listeners, protocols, identities, ACLs, topics/queues, schema registries, message payloads, replays, retries, DLQs, persistence, replication, and the management plane. Overly broad publish or consume permissions can enable event spoofing, data leakage, or unintended business actions.

Secure design requires dedicated per-workload authentication, resource- and tenant-scoped permissions, TLS transport protection, consumer-side message validation, and idempotency alongside replay controls. Brokers, connectors, DLQs, schema registries, and management interfaces all require inventory, auditing, and owners. Fixture-based testing verifies that producers only publish, consumers only consume within scope, and untrusted messages do not trigger out-of-policy side effects.

## Key terms to remember

- **Message broker:** an intermediary component that receives, stores, or routes messages.
- **Producer:** a workload that sends messages into a broker.
- **Consumer:** a workload that receives and processes messages.
- **Topic:** a logical channel for publish/subscribe or storing events.
- **Queue:** a queue storing messages awaiting consumer processing.
- **Exchange:** a message-routing component in certain brokers.
- **Routing key:** a value used to route messages.
- **Consumer group:** a group of consumers coordinating to read messages or partitions.
- **ACL:** Access Control List, rules restricting principals and actions on resources.
- **Schema registry:** a service managing message schemas and compatibility.
- **Replay:** reading and reprocessing previously stored messages.
- **Idempotency:** the property of processing repeatedly without duplicating side effects.
- **Poison message:** a message that consistently causes errors when processed by a consumer.
- **DLQ:** Dead-letter queue, storage for messages that cannot be processed per policy.
- **Consumer lag:** the delay or backlog of messages not yet processed by a consumer.
- **Backpressure:** a mechanism regulating producers/consumers when the system is overloaded.
- **mTLS:** mutual TLS, two-way authentication using certificates.
- **Connector:** a component transferring data between a broker and another system.
- **Control plane:** the plane administering configuration and resources.
- **Data plane:** the plane transmitting and processing messages.
