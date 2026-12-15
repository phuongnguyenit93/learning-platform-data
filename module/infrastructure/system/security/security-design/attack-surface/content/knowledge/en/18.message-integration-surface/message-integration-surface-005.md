# Queue

A queue is a mechanism for buffering messages or tasks so producers can submit data and consumers can process it at an appropriate time. Queues decouple components, absorb traffic bursts, coordinate background tasks, and enable retries when a service is temporarily unavailable. Queues can be implemented in self-managed message brokers, cloud managed queue services, streaming systems, or integration platforms.

A queue is a substantial part of the message and integration attack surface because messages can carry business data, personal data, processing commands, or references to internal resources. Producers may send malicious payloads; consumers may process messages with elevated privileges; brokers may be reachable from external networks; and retries, replays, or dead-letter queues may retain data longer than intended. If ACLs, tenant boundaries, or schema validation are weak, a principal can read another system's queue, spoof messages, trigger poison messages, exhaust resources, or invoke repeated side effects.

Within attack surface management, a queue is not merely a broker name or a port. You must inventory producers, consumers, queues/topics, routing keys, subscriptions, credentials, message schemas, data classification, retention, retry policies, dead-letter paths, network routes, and administrative rights. You must understand who can publish, who can consume, who can view metadata, who can purge or replay, and which systems messages can reach.

This lesson explains how to design secure queues, protect brokers and control planes, authenticate producers/consumers, enforce authorization per queue and tenant, protect message contents, handle serialization and schema evolution, design retry/DLQ/idempotency mechanisms, govern replays and ordering, monitor backlogs, and test within an approved scope.

## Learning objectives

After this lesson, you will be able to:

- Explain the role of queues in message integration architectures and attack surfaces.
- Distinguish queues, topics, pub/sub, streams, and work queues.
- Inventory producers, consumers, brokers, queues, subscriptions, and routing.
- Design dedicated authentication and authorization per producer/consumer.
- Restrict publish, consume, browse, purge, configure, and administer permissions.
- Protect message confidentiality, integrity, and tenant isolation.
- Validate schemas, content types, and payloads prior to processing.
- Design retries, visibility timeouts, dead-letter queues, and poison-message handling.
- Apply idempotency, deduplication, and ordering appropriate for business needs.
- Control replay, retention, message sizes, and resource exhaustion.
- Monitor brokers, queue depth, consumer lag, and configuration changes.
- Test queue security using test data and test identities within an approved scope.

## 1. Queues in message integration architectures

Queues store messages until consumers receive or process them according to platform semantics. Producers and consumers do not need to operate concurrently. The broker or queue service is responsible for storing, routing, delivering, and enforcing policies such as retention, acknowledgment, visibility timeouts, or delivery retries.

Reference flow:

~~~mermaid
flowchart LR
    P[Producer service] -->|Publish message| B[Broker / Queue]
    B -->|Deliver / poll| C[Consumer worker]
    C -->|Acknowledge| B
    C --> D[Business service / data store]
    B --> DLQ[Dead-letter queue]
    DLQ --> R[Restricted review and replay]
    I[Identity and policy] --> P
    I --> B
    I --> C
    O[Logs, metrics and audit] <-->|Events and telemetry| B
~~~

A queue may be a logical resource inside a broker or a cloud service. In distributed systems, a message may traverse multiple queues, topics, streams, connectors, or dead-letter paths before completion. Each hop introduces another data storage point, identity, and trust boundary.

### 1.1. A queue is not just transport

A message typically represents a business request: generate an invoice, send an email, process a file, update inventory, emit an event, or synchronize data. Consumers can execute actions with real-world impact. Therefore, messages must be treated as untrusted input until origin, schema, permissions, and business state are verified.

Never assume a message arriving from a broker is safe. The broker protects transport and delivery per configuration; a producer may be compromised, a payload may have been modified before publishing, or a consumer may receive messages from an unauthorized source.

### 1.2. Questions to answer

- Which producers are authorized to send to the queue?
- Which consumers are authorized to receive or read messages?
- Who can view, create, edit, or delete the queue?
- What categories of data do messages contain and how are they classified?
- How long does the broker retain messages and in which region?
- Are messages encrypted in transit and at rest?
- Can messages be replayed or redriven; who holds those permissions?
- Which side effects can consumers trigger?
- How do retry and dead-letter policies handle failing messages?
- Can one tenant read or affect another tenant's messages?
- Does the queue have public access paths or network routes outside the inventory?

## 2. Queues, topics, pub/sub, and streams

Platforms use different terminology. Determine the broker's actual semantics rather than inferring from resource names.

| Model | Common distribution behavior | Control points |
|---|---|---|
| Work queue | One message is processed by one consumer in a group | Consumer ownership, acknowledgment, and retry |
| Competing consumers | Multiple workers pull tasks from one queue | Concurrency, duplicate delivery, and fairness |
| Pub/sub topic | One message fans out to multiple subscriptions | Subscription ACLs and data duplication |
| Event stream | Consumers read by offset or position | Offset access, retention, and replay |
| Request/reply | Request and response messages linked by correlation ID | Spoofing, reply queues, and correlation |
| Delayed/scheduled queue | Messages delivered after a specified time | Schedule privileges and retention |
| Priority queue | Messages processed by priority level | Starvation and priority abuse |

Some brokers implement queues and topics within one abstraction; some cloud services offer queues and pub/sub as separate products. What matters is identifying how many consumers can receive a message, whether it is retained for replay, and who can reread the data.

### 2.1. Queues vs. event streams

Work queues generally aim for single processing per delivery semantics, though duplicates can still occur. Event streams retain a log for a retention period and let multiple consumers read independently by offset. If using a stream as a queue, understand consumer group and offset semantics. If using a queue as an event log, verify replay, retention, and ordering capabilities.

### 2.2. Delivery semantics

Common terms:

- At-most-once: messages may be lost, but they are not redelivered under that semantic.
- At-least-once: messages are redelivered if unacknowledged; duplicates can occur.
- Exactly-once: platforms may provide guarantees within a bounded scope, but they do not automatically guarantee end-to-end single execution of side effects in databases or external systems.

Consumer designs should tolerate duplicates even when the broker offers an exactly-once mechanism within a given scope. Database transactions, API calls, or outbound emails may fall outside the broker's transaction.

## 3. Queue inventory and data flows

A complete inventory must connect logical resources to producers, consumers, and transmitted data.

Fields to record:

| Group | Information |
|---|---|
| Asset | Broker/queue service, account/project, region, environment |
| Resource | Queue/topic/subscription, namespace/vhost, partition |
| Owner | Business owner, platform owner, on-call team |
| Producer | Service, workload identity, publish route |
| Consumer | Service, group, subscription, service account |
| Endpoint | DNS, IP, port, protocol, private/public exposure |
| Authorization | Publish, consume, browse, purge, configure, admin |
| Message | Schema, content type, classification, maximum size |
| Delivery | Ack mode, visibility timeout, retry, ordering |
| Failure path | DLQ, redrive, quarantine, replay |
| Retention | TTL, retention period, message expiration |
| Encryption | TLS, broker at-rest key, application-level encryption |
| Network | VPC/VNet, subnet, firewall, private endpoint, egress |
| Operations | Metrics, audits, backups, restores, change history |

Never store credentials or real message contents in the inventory. Use principal IDs, secret references, schema versions, and minimized metadata.

### 3.1. Discovering uninventoried queues

Queues may be created by applications, IaC, operators, cloud consoles, deployment scripts, or developers in test environments. Inventorying should reconcile:

- Broker resource catalogs and queue/topic listings.
- Cloud account/project inventories.
- Broker ACLs, vhosts, namespaces, and subscriptions.
- Application configurations and environment variables.
- IaC repositories, Helm charts, and deployment manifests.
- Producer/consumer connection logs.
- Network flow logs and DNS.
- Dead-letter resources, retry queues, and scheduled queues.
- Audit events and resource creation history.

An ownerless or low-traffic queue cannot automatically be deleted immediately; it may hold pending messages or serve recovery workflows. Verify backlogs, retention, consumers, and business dependencies prior to decommissioning.

### 3.2. Mapping message flows

For each flow, document the producer, queue, consumer, data classification, side effects, retry paths, and downstream destinations. If messages traverse multiple queues, record each hop to determine where data is replicated and which identities have access.

## 4. Brokers and network exposure

A broker is a high-impact asset because it stores messages for multiple services and acts as a hub to many backends. Do not expose management ports or protocol listeners to the Internet without an explicit use case.

### 4.1. Listeners and protocols

Common protocols include AMQP, AMQP over TLS, MQTT, Kafka protocol, STOMP, JMS provider protocols, and HTTPS APIs of managed queues. Each listener has its own port, authentication mechanism, and semantics.

Inventory:

- Listener address/interface.
- Protocol and version.
- TLS mode and certificate.
- Authentication mechanism.
- Management/admin ports.
- Public/private endpoints.
- Source networks and firewall rules.
- Client connection policies.
- Broker cluster nodes and inter-broker communication.

Never assume a broker listens on only one port. Management UIs, metrics endpoints, inter-broker listeners, and client listeners may have different exposure profiles.

### 4.2. Private networking

Prefer private endpoints, private subnets, VPC/VNet integration, or restricted network peering. Allow only required producers/consumers to connect to appropriate listeners. Limit egress from workloads to the broker and from the broker to external integrations.

Private networking does not replace authentication. A compromised internal workload can still attempt to connect to the broker if network policies allow it.

### 4.3. Broker management plane

Management UIs/APIs can create queues, alter ACLs, inspect payloads, purge messages, or modify cluster configurations. These are privileged capabilities.

- Never expose the management plane via public ingress.
- Use SSO/MFA or strong authentication when supported by the platform.
- Separate read-only monitoring from broker administration.
- Restrict source networks.
- Audit logins, ACL changes, queue deletions, and purges.
- Never use shared admin accounts for applications.
- Manage break-glass access and credential rotation.

### 4.4. Inter-broker and cluster traffic

Broker clusters may expose dedicated listeners for replication, quorum, metadata, or controller traffic. These flows require dedicated network segmentation and authentication. Never open inter-broker ports to client networks or the Internet.

## 5. Producer identity and publish authorization

Producers are the source of messages. When a producer is compromised, an attacker can emit forged payloads, trigger business actions, fill queues, or send malicious messages to highly privileged consumers.

### 5.1. Dedicated identity per producer

Use dedicated workload identities or service accounts per application, environment, and data domain. Avoid sharing one broker credential across all microservices.

Identities should link to:

- Specific service/workload.
- Environment and namespace.
- Authorized queues/topics for publishing.
- Protocol and listener.
- Credential source and rotation.
- Owner and business purpose.

### 5.2. Publish-only permissions

Producers typically need only to publish to a set of queues/topics. Do not grant consume, browse, purge, configure, or admin permissions unless needed.

Example permission matrix:

| Principal | Publish | Consume | Browse | Purge/configure |
|---|---:|---:|---:|---:|
| order-api-producer | Yes, queue `orders.created` | No | No | No |
| invoice-worker | No or per workflow | Yes, queue `invoice.jobs` | No | No |
| monitoring-agent | No | No | Metrics/read-only status | No |
| broker-admin | Per admin duties | Per duties | Controlled | Privileged, audited |

Exact permission names depend on the broker. Map provider permissions to equivalent actions and check inheritance across vhosts, namespaces, projects, or accounts.

### 5.3. Verifying message provenance

Do not use a `producer_name` field inside the payload as proof of identity. Broker authentication verifies the client connection; if end-to-end event origin verification across multiple brokers is required, consider signed messages or protected provenance metadata.

Message signing requires proper key management, key IDs, rotation, and anti-replay controls. Never roll your own cryptographic algorithms; use vetted libraries and formats.

## 6. Consumer identity and consume authorization

Consumers can execute critical actions such as updating databases, transferring funds, granting privileges, sending emails, or processing files. Consumer identities must be constrained across both the broker and downstream systems.

### 6.1. Consume-only permissions

Consumers should read only necessary queues/topics. Do not allow consumers by default to publish to every queue, create new queues, or view the entire broker. If a consumer must emit responses or retries, grant dedicated permissions for the exact destination.

### 6.2. Downstream privileges

A message must never escalate a consumer's privileges. For instance, a consumer with permission to write orders must not accept an arbitrary message and use a producer-supplied `tenant_id` or `account_id` field to write into another tenant.

Consumers must:

1. Authenticate the message against contract and provenance.
2. Validate schema and version.
3. Resolve the tenant/resource from a trusted data source or signed context.
4. Check business authorization for the action.
5. Enforce validation and idempotency.
6. Record audit events.
7. Acknowledge only when processing reaches the defined condition.

### 6.3. Separating consumers by trust level

Do not use a single worker holding read access to all queues and all downstream systems when it only needs to handle one domain. Isolate consumers by queue, data classification, and downstream privileges to bound blast radius.

## 7. Queue ACLs and tenant isolation

Queue naming conventions are not security boundaries. A queue named `tenant-A` does not automatically stop `tenant-B` from accessing it. Enforce broker authorization and application-level tenant checks.

Isolation models:

- Separate broker/vhost/namespace per tenant.
- Separate queue/topic with per-tenant ACLs.
- Shared queue with verified tenant context and consumer-side policies.
- Dedicated account/project for high-sensitivity workloads.

The right model depends on tenant count, throughput, operational cost, and broker capabilities. Regardless of model, test cross-tenant access.

### 7.1. Avoid trusting tenant IDs inside messages

Producers can put `tenant_id` in bodies or headers. Consumers must not rely on that value as sole authority. Bind tenants to producer identities, resource records, or signed event contexts. If one producer can publish for multiple tenants, verify authorization to emit messages for that specific tenant.

### 7.2. Cross-tenant fan-out

A topic can deliver messages to multiple subscriptions. Audit subscription filters and ACLs to ensure tenant A's consumer never receives tenant B's messages. Broker-side filters must be evaluated for semantics and bypass risks; consumers must still verify the tenant.

### 7.3. Queue creation and resource naming

Allow only services or platform roles to create queues within assigned namespaces/prefixes. Restrict wildcard ACLs such as read/write access to all queues. Check default permissions of newly created queues and policy inheritance.

## 8. Message confidentiality and integrity

Messages can contain personal data, financial details, tokens, identity information, or internal payloads. Protection must cover producer-to-broker, broker storage, broker-to-consumer, DLQs, backups, and logs.

### 8.1. Encryption in transit

- Use TLS for client-broker connections.
- Verify certificate chains and hostnames.
- Use mTLS when workload connection-layer authentication is needed.
- Manage CAs and certificate rotation.
- Never disable certificate verification to bypass errors.
- Protect inter-broker traffic.
- Verify TLS to downstream connectors and cloud services.

### 8.2. Encryption at rest

Managed or self-managed brokers can encrypt disks, volumes, or message storage using provider-managed or customer-managed keys. Verify encryption scope, key policies, rotation, snapshots, and backups.

Encryption at rest does not stop principals holding consume permission from reading messages. Enforce ACLs and audits.

### 8.3. Application-level encryption

For sensitive payloads, part or all of the content can be encrypted at the producer prior to publishing. Only authorized consumers hold decryption keys. This reduces the number of components able to read plaintext, though it complicates searching, filtering, schema validation, and key rotation.

Avoid blindly encrypting metadata needed for routing. Distinguish minimal routing metadata from business payloads; keep PII and secrets out of routing keys unless necessary.

### 8.4. Integrity and provenance

TLS protects connections, but it does not prove an event remained intact across every hop after storage or forwarding. For workflows requiring provenance, use signed events or integrity tags following a reviewed design. Bind signatures to message ID, event type, schema version, issuer, and timestamps; enforce anti-replay policies.

## 9. Message schemas and input validation

Messages are untrusted input. Consumers must verify schemas, fields, types, sizes, encodings, and business invariants before performing side effects.

### 9.1. Schema contracts

Every event should carry a managed contract:

- Event type/name.
- Schema version.
- Message ID.
- Producer/service identity reference.
- Created timestamp.
- Correlation/causation IDs if needed.
- Tenant/resource reference per policy.
- Payload schema.
- Content type/encoding.
- Idempotency key if required by business logic.

Do not rely on timestamps or `producer_name` in the body to verify identity. Those are metadata aiding processing and tracing and must be bound to broker identity or signatures.

### 9.2. Validation

Consumers must:

- Reject unsupported schemas.
- Cap message sizes and nesting depth.
- Validate types, ranges, required fields, and enums.
- Normalize encoding.
- Validate identifiers and references against allowlists.
- Never execute expressions, templates, or code inside payloads.
- Validate URLs/paths if messages contain destinations.
- Enforce business validation before writing data.
- Avoid logging full payloads when validation fails.

### 9.3. Deserialization risks

Never deserialize object formats capable of instantiating arbitrary classes or executing gadget chains from untrusted data. Prefer explicit-schema data formats like validated JSON, Avro/Protobuf, or controlled formats. If native object serialization is used, thoroughly evaluate type allowlists and gadget risks.

A schema registry manages versions and compatibility, but it does not authenticate producers or guarantee payload safety. Consumers must still validate and authorize.

## 10. Routing keys, headers, and metadata

Routing keys, topic names, partition keys, and message headers can steer where messages go. If clients can set arbitrary values, messages can route to unintended queues or create hot partitions.

Requirements:

- Use allowlisted routing keys or server-side mappings.
- Disallow payloads from selecting arbitrary broker hostnames or queues.
- Normalize duplicate headers and bound lengths.
- Keep tokens, passwords, and PII out of headers.
- Audit partition keys to prevent hot partitions or tenant starvation.
- Constrain `reply-to` destinations to permitted lists.
- Never trust correlation IDs as authorization mechanisms.
- Audit changes to exchanges, bindings, subscriptions, and routes.

With request/reply patterns, reply queues can become data-ingestion endpoints. Ensure callers consume replies only for authorized requests/sessions and cannot set `reply-to` to arbitrary endpoints.

## 11. Retries, acknowledgments, and delivery

Queues typically provide acknowledgment or delete/visibility semantics to track message completion. Misconfigurations can lose messages, duplicate processing, or trigger infinite retry loops.

### 11.1. Acknowledgments

With explicit acks, consumers acknowledge only after processing satisfies defined conditions. Acking before committing data risks message loss on crashes. Committing before a failing ack allows redelivery and duplicates.

Establish the sequence:

1. Receive message.
2. Validate and authorize.
3. Check idempotency.
4. Execute transaction or side effect.
5. Record processing result.
6. Acknowledge per broker semantics.

If the database and broker do not share a transaction, use the inbox/outbox pattern or idempotent processing to handle the failure window.

### 11.2. Visibility timeouts and leases

Some managed queues use visibility timeouts: once a consumer pulls a message, it becomes temporarily invisible to other consumers. If processing exceeds the timeout, the message reappears and can be processed concurrently.

Set timeouts based on processing duration, implement heartbeats/extensions when supported by the provider, and ensure idempotent consumers. Do not inflate timeouts excessively to mask hung workers; monitor processing age.

### 11.3. Retry policies

Retries apply only to transient errors. Classify:

- Transient network/service errors.
- Throttling/rate limits.
- Unavailable dependencies.
- Validation/schema errors.
- Authorization failures.
- Permanent business rejections.
- Poison messages or unprocessable payloads.

Use exponential backoff with jitter, capping retry attempts and total duration. Never infinitely retry validation or authorization failures.

### 11.4. Retry amplification

When downstream dependencies fail, multiple consumers retrying concurrently can amplify load. Apply backoff, concurrency limits, circuit breakers, queue depth alerts, and load shedding. Define behavior when retry queues fill up or brokers refuse new messages.

## 12. Dead-letter queues and poison messages

A dead-letter queue (DLQ) holds messages that fail processing after retry limits or per policy. DLQs isolate broken messages from the main flow, yet they can become sensitive data stores and risky replay sources.

### 12.1. DLQ security

- Apply dedicated ACLs; allow only investigation/repair roles to read.
- Encrypt at rest and in transit.
- Set retention and purge policies.
- Mask payloads in dashboards and logs.
- Record dead-letter reasons and delivery counts.
- Restrict exports/downloads.
- Audit reads, deletes, redrives, and replays.
- Prevent regular producers from publishing directly to the DLQ unless needed.

### 12.2. Poison messages

A poison message repeatedly causes a consumer to error or crash. A single message can cause CPU/memory exhaustion, parser crashes, transaction rollbacks, or retry loops.

Handling:

1. Cap payload size and complexity.
2. Validate schemas prior to business logic.
3. Distinguish transient vs. permanent errors.
4. Cap delivery counts.
5. Move failing messages into quarantine/DLQ.
6. Save minimized investigative metadata.
7. Fix producer/schema/consumer before executing controlled redrives.

Never automatically replay an entire DLQ to production without classifying root causes. One malicious message can repeatedly crash consumers or duplicate side effects.

## 13. Idempotency and duplicate processing

At-least-once delivery can produce duplicates. Consumers require idempotency when actions have side effects like payments, order creation, privilege grants, or notifications.

Techniques:

- Unique, stable message IDs.
- Idempotency keys per business operation.
- Inbox tables or processed-message ledgers.
- Database unique constraints.
- Transactional outbox/inbox patterns.
- Conditional upserts or guarded state transitions.
- Deduplication windows matched to business requirements.

Never use standalone timestamps as idempotency keys. Keys must bind to business operations and persist long enough to span retries and replays.

If a consumer calls an external API, check whether that API supports idempotency keys. If not, add reconciliation workflows to detect side effects that completed even when responses dropped.

## 14. Ordering, partitioning, and fairness

Some systems guarantee ordering only within one queue, partition, message group, or session key. Never assume global ordering unless the broker explicitly guarantees it.

Determine:

- Ordering scope: queue, partition, key, or session.
- Producer concurrency and sequencing.
- Consumer parallelism.
- Whether redeliveries and retries break ordering.
- Whether attackers can control partition keys.
- Whether one tenant can create hot partitions or monopolize resources.
- Whether priority queues can cause starvation.

When business logic depends on order, store sequences/versions on domain objects and check them at the consumer. Do not rely solely on broker ordering for critical business invariants.

## 15. Replays, redrives, and message retention

Replays can recover data or reprocess events after consumer fixes. However, replays can also duplicate side effects, re-trigger old workflows, or send data to consumers that are no longer authorized.

Control:

- Who holds replay/redrive permissions.
- Permitted message sources and time windows for replays.
- Ability to target subsets by event ID/time range.
- Whether consumers are idempotent.
- Whether messages use deprecated schemas or expired sensitive data.
- Whether downstream destinations remain valid.
- Approval and auditing requirements for large replays.
- Limits on replay rate/concurrency.

Retention must match business purpose, legal obligations, and data classification. TTL is not merely a storage cost concern; it dictates replayability and how much data could be exposed if the broker is compromised.

## 16. Message sizes and resource exhaustion

Attackers can send oversized messages, deeply nested structures, high volumes, or payloads triggering heavy CPU/memory usage. Queue backlogs increase disk usage, storage costs, and recovery time.

Controls:

- Cap message sizes at the broker and producer.
- Cap batch sizes and publish rates.
- Cap consumer concurrency and prefetch counts.
- Cap nesting depth and decompressed sizes.
- Disallow unbounded archive or payload decompression.
- Enforce quotas per principal, tenant, and queue.
- Monitor queue depth, oldest message age, and storage consumption.
- Design backpressure and load shedding.
- Alert when producer rates exceed baselines.
- Define policies when queues reach capacity.

For large payloads, consider storing objects in object storage with separate access controls and sending verified references via the queue. References must be checked for ownership, tenant, expiry, and download permissions; never embed long-lived signed URLs or credentials inside messages.

## 17. Queues and consumer SSRF/command injection

Consumers may use message data to invoke URLs, read files, run commands, or select integrations. If payloads control destinations or commands, consumers can become confused deputies wielding broad network and system privileges.

Risks:

- URLs/callback targets supplied by messages.
- Unvalidated file paths or object keys.
- Shell commands concatenated from payloads.
- Templates/expressions evaluated from messages.
- Routing to private IPs or cloud metadata endpoints.
- Dynamic plugins/integrations selected from messages.
- Upstream redirects leading to out-of-allowlist destinations.

Mitigations:

- Use server-side destination registries/allowlists.
- Avoid shelling out with message data; if unavoidable, use safe APIs and argument binding.
- Canonicalize paths and block traversal.
- Restrict consumer network egress.
- Block metadata endpoints and unauthorized private ranges.
- Verify object ownership before downloading files.
- Cap redirects, timeouts, and response sizes.
- Prevent messages from modifying consumer credentials or identity.

## 18. Queue administration and configuration security

The control plane manages queues, bindings, subscriptions, retention, encryption, ACLs, and broker clusters. Administrators can read data, purge messages, alter routing, or open listeners.

### 18.1. RBAC and privileged access

- Separate broker admins, queue owners, operators, monitoring roles, and application roles.
- Enforce SSO/MFA for the management plane when supported.
- Scope create/delete/purge/configure permissions by namespace/vhost/project.
- Use just-in-time privileges for sensitive operations.
- Audit role assignments and permission changes.
- Govern break-glass access with post-use reviews.
- Never use admin credentials inside applications.

### 18.2. Infrastructure as Code

Managing queues, ACLs, retention, DLQs, and network policies via IaC supports code review and drift detection. Pipelines should hold permissions only for assigned resources/environments.

Review changes to:

- Public/private endpoints.
- Queue/topic creations and deletions.
- Producer/consumer ACLs.
- DLQ/redrive policies.
- Retention, encryption, and keys.
- Broker versions and listeners.
- Cross-account subscriptions.
- IAM roles and secret references.

Never allow pull requests from untrusted sources to execute pipelines holding production privileges.

### 18.3. Default configurations

Disable anonymous access, guest/default credentials, and unneeded management listeners. Verify default permissions on newly created queues, policy inheritance, and behavior during dynamic queue creation. Never assume new resources automatically inherit secure policies.

## 19. Cloud managed queues and integrations

Managed queues offload broker operations, yet they do not remove responsibility for identities, data scopes, networking, retention, and consumer logic.

Inspect:

- Resource policies and IAM roles.
- Public or private endpoints.
- Queue URLs/ARNs/resource identifiers.
- Server-side encryption and KMS key policies.
- Producer send permissions and consumer receive/delete permissions.
- Visibility timeouts, retention, and redrive policies.
- Cross-account access and subscription policies.
- Dead-letter queue ACLs.
- Cloud audit trails and data event logging.
- VPC endpoint policies and DNS.
- Service quotas and throttling behavior.

Never grant wildcard permissions across all queues if a workload needs only one queue. In cloud queues, receive and delete permissions are often distinct; resource administration permissions also differ from send/receive permissions.

### 19.1. Cross-account and cross-project

Cross-account subscriptions or queue policies must constrain sending principals, receiving principals, and resource owners. Audit trust policies, external IDs where applicable, resource policies, and risks of unintended cross-account publishing or consuming.

### 19.2. KMS and encryption

When using customer-managed keys, producers/consumers or service principals may need encrypt/decrypt rights per provider semantics. Scope key policies by resource and service. Never grant broad decrypt permissions merely to silence permission errors; pinpoint exact principals and operations required.

## 20. Kubernetes and containerized consumers

Producers/consumers may run in Deployments, StatefulSets, Jobs, or serverless workers. Queue credentials and network egress must tie to workload identities.

Controls:

- Dedicated ServiceAccounts per workload.
- Workload identity instead of long-lived access keys when supported.
- Mount secrets only into containers that need them.
- RBAC restricting Secret reads and ConfigMap edits.
- NetworkPolicies restricting egress to the broker and dependencies.
- Non-root containers and read-only root filesystems where appropriate.
- Resource requests/limits and concurrency caps.
- Graceful shutdown to avoid losing in-flight messages.
- Protected checkpoints and local spools.
- Images scanned, pinned, and updated per policy.
- Auditing changes to queue names, endpoints, credentials, and consumer groups.

Avoid writing message payloads or credentials to stdout/stderr when log collectors ship logs externally. If a worker is compromised, constrained broker and downstream privileges prevent lateral movement to other queues.

## 21. Message schema registries and software supply chain

Schema registries, serializers, deserializers, connector plugins, and broker extensions belong to the integration attack surface.

Requirements:

- Trust only configured schema registry endpoints.
- Authenticate clients accessing schemas.
- Restrict permissions to publish new schemas.
- Review compatibility and data classification.
- Pin serializer/deserializer and connector versions.
- Scan dependencies and images.
- Control plugins installed in brokers/workers.
- Never load plugins or schemas from URLs specified inside messages.
- Audit schema deletions, compatibility overrides, and version rollbacks.
- Test consumers with old, new, and malformed schemas.

Schema compatibility does not equal security compatibility. A newly added field can leak data or trigger dangerous logic despite remaining technically compatible.

## 22. Logging, auditing, and monitoring

Queue observability should reveal where messages flow, who publishes/consumes, and how consumers handle them without storing sensitive payloads unnecessarily.

Log:

- Broker, queue/topic, subscription, and environment.
- Producer/consumer principal references.
- Message ID, correlation ID, and schema version.
- Publish/delivery/ack/retry/dead-letter outcomes.
- Queue depth and oldest message age.
- Consumer lag, processing duration, and error categories.
- ACL/configuration changes.
- Purges, replays, redrives, and retention changes.
- TLS/authentication failures.
- Resource creations/deletions and admin activity.

Do not log by default:

- Passwords, tokens, API keys, or private keys.
- Full message bodies.
- PII, payment data, or secrets.
- Signed URLs/callback credentials.
- Sensitive payloads inside exceptions or DLQ dashboards.

Use masking, sampling, structured logging, and access control. If retaining payloads for investigation is necessary, enforce dedicated policies, encryption, retention, and access controls.

### 22.1. Useful metrics

| Metric | Meaning |
|---|---|
| Queue depth | Pending message count |
| Oldest message age | Age of the oldest unprocessed message |
| Publish rate | Producer message submission rate |
| Delivery/consume rate | Consumer receive and processing rate |
| Consumer lag | Gap between produced and processed messages |
| Redelivery count | How many times messages are redelivered |
| DLQ ingress rate | Rate of messages entering the DLQ |
| Processing error rate | Failure rate per consumer/event type |
| Ack latency | Time from receipt to acknowledgment |
| Broker storage usage | Message storage consumption |
| Connection/auth failures | Failed connections or authentications |
| Quota/throttle events | Rate-limited requests |
| Replay/redrive volume | Volume of reprocessed messages |
| ACL/config drift | Policy changes outside baseline |

Set thresholds aligned with SLOs and business workloads. High queue depth might reflect a normal batch; oldest message age and consumer lag help distinguish dangerous backlogs from controlled bursts.

## 23. Example: asynchronous order processing

An order API receives user requests, writes orders to a database, and emits `orders.created` events. An inventory worker consumes events to reserve stock; a notification worker sends emails. Each worker holds distinct permissions and retry policies.

| Component | Permissions | Controls |
|---|---|---|
| `order-api` | Publish `orders.created` | Dedicated identity, schema validation, quotas |
| `orders-created` queue/topic | Store order events | TLS, encryption at rest, retention |
| `inventory-worker` | Consume events, update inventory | Consume-only broker permission, dedicated database role |
| `notification-worker` | Consume events, send notifications | No inventory permissions |
| `inventory` DLQ | Store failing messages | Dedicated ACLs, retention, and auditing |
| `notification` DLQ | Store failing messages | Segregated permissions, payload masking |
| `replay` operator | Redrive after bug fixes | Approval, rate limits, and auditing |

Reference flow:

1. API authenticates the user and verifies order-creation authorization.
2. API writes the order and outbox event in an appropriate transaction.
3. Publisher reads the outbox and sends an event with a stable message ID.
4. Broker authenticates the producer and enforces publish permissions.
5. Inventory worker consumes, validates schema, and checks whether the event ID was already processed.
6. Worker executes idempotent stock reservation, then acknowledges.
7. Notification worker uses only required fields to send email; it lacks read access to the inventory database.
8. Messages exceeding the retry budget move to the DLQ.
9. Operators investigate via masked metadata, fix the root cause, and perform controlled redrives.

If `notification-worker` is compromised, ACLs stop it from reading other queues and downstream permissions forbid modifying inventory. If an event is redelivered, idempotency prevents double reservation.

## 24. Sample queue control profile

The YAML below illustrates an inventory record for a work queue. Replace values with verified configurations.

~~~yaml
message_queue:
  id: orders-created
  owner: commerce-platform-team
  environment: production
  broker:
    type: managed_or_self_hosted
    endpoint_ref: private-broker-endpoint
    public_access: forbidden
    tls: required
    encryption_at_rest: required
  resource:
    kind: queue_or_topic
    name: orders.created
    namespace_or_vhost: commerce
    retention: policy_defined
    max_message_size: policy_defined
    ordering_scope: policy_defined
  producers:
    - principal: order-api
      permission: publish_only
      schema: orders-created-v1
  consumers:
    - principal: inventory-worker
      permission: consume_only
      downstream_scope: inventory-reservation
    - principal: notification-worker
      permission: consume_only
      downstream_scope: notification-send
  message:
    classification: confidential
    schema_validation: required
    producer_provenance: verified
    tenant_binding: required
    log_payload: false
  delivery:
    acknowledgement: after_durable_processing
    retry_limit: policy_defined
    backoff: exponential_with_jitter
    idempotency: required
    poison_message_handling: dead_letter
  dead_letter:
    resource: orders-created-dlq
    access: restricted
    retention: policy_defined
    replay: approval_and_audit
  network:
    private_connectivity: required
    producer_allowlist: explicit
    consumer_allowlist: explicit
  administration:
    queue_admin: privileged_role_only
    purge_permission: restricted
    config_as_code: required
    audit_changes: true
  review:
    last_verified: "2026-11-28"
    test_suite: queue-security
~~~

Fields such as `endpoint_ref`, `downstream_scope`, and `producer_provenance` are reference control metadata rather than a specific broker's native schema. Map them to corresponding IAM, ACLs, resource policies, broker configs, and application logic.

## 25. Testing queues within an approved scope

Testing uses provisioned brokers, queues, producer/consumer identities, and synthetic messages. Never publish test payloads to production or partner queues without explicit scope; never purge, replay, or redrive live data without an approved plan.

### 25.1. Inventory and networking

- List broker listeners, queues/topics, subscriptions, and DLQs.
- Verify public/private exposure against baselines.
- Inspect management ports and metrics endpoints.
- Confirm producers/consumers connect exclusively via permitted network paths.
- Check TLS certificates and hostnames.
- Reconcile cloud resources, DNS, and firewalls.

### 25.2. Authentication and authorization

- Valid producers publish only to granted queues.
- Producers lack consume or purge permissions.
- Consumers read only required queues/topics.
- Consumers cannot administer the broker or read other queues.
- Expired identities or invalid certificates are rejected.
- Out-of-policy cross-account/cross-tenant access is denied.
- Verify permissions to create new queues and modify ACLs.

### 25.3. Message validation and tenant isolation

- Schema/version-invalid messages are rejected or quarantined.
- Payloads exceeding size limits are rejected.
- Invalid headers/routing keys do not route to out-of-allowlist destinations.
- Altered tenant IDs cannot access another tenant.
- URLs/paths inside payloads cannot trigger SSRF or traversal.
- Deserialization never executes unauthorized types/classes.
- Secrets/PII do not appear in logs or dashboards.

### 25.4. Delivery, retries, and DLQs

- Verify duplicate delivery and idempotency.
- Simulate consumer crashes before/after acknowledgment in a test environment.
- Verify visibility timeout and lease behavior.
- Transient failures retry with backoff and caps.
- Poison messages move to the DLQ past the threshold.
- Only authorized principals can read/redrive the DLQ.
- Replays do not generate duplicate side effects.
- Verify retention and purges per policy.

### 25.5. Resource exhaustion and operations

- Test publish rates, concurrency, and quotas within test limits.
- Verify queue depth/oldest-age alerts.
- Test backpressure when consumers slow down.
- Verify broker storage quotas and disk alerts.
- Confirm unauthorized roles cannot purge or delete queues.
- Confirm audits capture replays, redrives, ACL, and config changes.
- Verify IaC drift and pipeline permissions.

### 25.6. Stop conditions

Halt testing if messages reach out-of-scope consumers or queues, payloads contain unauthorized real data, unintended business side effects occur, queue backlogs surpass thresholds, or broker health degrades. Record broker/queue IDs, principals, test message IDs, timestamps, and outcomes; never record credentials or full payloads. Report to contacts per Rules of Engagement.

## 26. Common mistakes

**Sharing one credential across all producers and consumers.** A single compromised workload can read or publish to multiple queues. Separate identities and ACLs by function.

**Treating messages from the broker as trustworthy.** Producers can be compromised and payloads remain untrusted input. Validate, authenticate provenance, and authorize business actions.

**Treating queue names as tenant boundaries.** Queue names do not prevent access. Enforce ACLs and consumer-side tenant bindings.

**Granting admin permissions to workers.** Consumers only need to receive messages, yet broad permissions allow purging or configuring the broker. Scope privileges by action.

**Skipping schema validation or deserializing arbitrary objects.** Payloads can crash consumers or execute unwanted logic. Enforce explicit schemas and validation.

**Retrying infinitely.** Poison messages can form loops and fill the broker. Cap retries, use backoff, and route to DLQs.

**Acknowledging before committing side effects.** Process crashes can lose work. Define ack ordering and use inbox/outbox patterns where appropriate.

**Assuming end-to-end exactly-once.** Side effects in databases or external APIs can still repeat. Design idempotency and reconciliation.

**Replaying the entire DLQ without investigation.** Failing messages can re-trigger outages or repeat side effects. Classify, fix root causes, and perform controlled redrives.

**Leaving message sizes and publish rates unbounded.** Oversized payloads or floods can exhaust storage and CPU. Enforce quotas, backpressure, and size caps.

**Putting tokens or PII into message headers/logs.** Data can propagate across multiple observability tools. Mask and minimize metadata.

**Letting consumers select URLs or commands from payloads.** Workers can become SSRF or command-execution paths. Use allowlists and safe APIs.

**Neglecting DLQ protection.** DLQs can contain sensitive payloads and failing data. Enforce dedicated ACLs, retention, and audits.

**Overlooking the management plane.** Anyone with admin access can read, delete, or reroute messages. Protect SSO/MFA, RBAC, and change audits.

**Assuming managed queues are automatically secure.** IAM, resource policies, KMS, network endpoints, and consumer logic still require governance.

## 27. Queue review checklist

A review cycle can follow this sequence:

1. List brokers, queues/topics, subscriptions, DLQs, retry queues, and scheduled queues.
2. Record owners, producers, consumers, environments, regions, and business purposes.
3. Map data flows from producers to consumers and downstream side effects.
4. Classify message data, schemas, sizes, retention, and encryption.
5. Review listeners, public/private endpoints, network paths, and TLS.
6. Inspect producer/consumer identities, ACLs, resource policies, and cross-account trust.
7. Verify tenant isolation, routing keys, `reply-to`, and header trust.
8. Inspect schema validation, deserialization, URL/path handling, and payload limits.
9. Evaluate acks, visibility timeouts, retries, backoff, DLQs, idempotency, and ordering.
10. Inspect replays/redrives, retention, purges, and administrative privileges.
11. Review KMS, secrets, IaC pipelines, broker plugins, and schema registries.
12. Verify metrics, logs, audits, backlog alerts, and resource quotas.
13. Execute controlled tests using synthetic identities and messages within an approved scope.
14. Document findings, evidence, owners, priorities, and remediation deadlines.
15. Update the attack surface inventory whenever producers, consumers, queues, routes, or data scopes change.

Every queue must have an owner, purpose, producer/consumer identities, ACLs, data classification, schema, network exposure, retention, retry/DLQ policy, idempotency behavior, and test evidence. By reconciling inventories against broker configurations, cloud IAM, application code, and telemetry, organizations uncover unmanaged queues, block cross-tenant access, and contain the impact of malicious messages or abnormal backlogs.

## Conclusion

Queues enable asynchronous inter-service communication, yet they also create storage and distribution channels capable of triggering side effects at consumers. Securing queues requires inventorying producers, consumers, brokers, resources, routing, and data flows; assigning dedicated identities with minimal publish/consume privileges; constraining network exposure; protecting messages with TLS, encryption at rest, and validation; enforcing tenant isolation; designing retries, acknowledgments, DLQs, and idempotency; and governing replays, retention, message sizes, and administration rights. Messages must be treated as untrusted input even after passing through a broker. When queue inventories are maintained alongside ACLs, schemas, failure paths, and telemetry, organizations reduce data leaks, duplicate processing, poison messages, and abuse of the integration surface.
