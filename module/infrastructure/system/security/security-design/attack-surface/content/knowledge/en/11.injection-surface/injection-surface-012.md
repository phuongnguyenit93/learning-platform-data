# Injection through message broker

A message broker is an intermediary component that receives, buffers, routes, and delivers messages between producers and consumers. Systems commonly use brokers to decouple services, process background jobs, synchronize data, and integrate with partners. Examples include Kafka, RabbitMQ, ActiveMQ, AMQP platforms, MQTT brokers, and cloud-managed queueing services.

Injection through a message broker refers to a class of risks arising when untrusted data passes through a broker and is subsequently interpreted as syntax, commands, filters, or control structures by the broker or a receiving system. Brokers themselves typically transport payloads according to protocol and configuration; many real-world injection flaws happen when producers construct unsafe routing metadata, brokers apply selectors or plugins, or consumers use message contents to concatenate queries, commands, paths, or templates.

A message may originate from internal applications, IoT devices, partners, webhook gateways, data import jobs, or another consumer. Residing in an internal queue does not prove data is trustworthy. If a producer is compromised or an account holds overly broad publish permissions, malicious payloads can be delivered to many consumers and propagate across the system.

This lesson explains how to identify the injection surface in message broker flows, distinguish routing and selector flaws from consumer flaws, design safe message contracts, authenticate producers, control publish/subscribe permissions, handle serialization, protect downstream sinks, and conduct approved testing.

## Learning objectives

After this lesson, you can:

- Describe dataflows across producers, brokers, topics/queues, and consumers.
- Distinguish injection into routing metadata, selectors, headers, payloads, and downstream systems.
- Identify untrusted data in events, message keys, topics, routing keys, and reply-to fields.
- Design message schemas with explicit data types, versions, and validation rules.
- Authenticate producers, restrict publish/subscribe permissions, and isolate tenants.
- Prevent payloads from controlling SQL/NoSQL queries, OS commands, templates, LDAP, or paths.
- Reduce risks from unsafe deserialization and dynamic type resolution.
- Handle retries, duplicate delivery, dead-letter queues, and idempotency.
- Establish logging, monitoring, and controlled testing for message broker injection.

## 1. Message brokers in application architecture

Message brokers receive messages from producers and route them to consumers via queue, topic, exchange, or subscription models. Brokers decouple services in time and load, yet also introduce additional trust boundaries and data ingestion points.

A typical processing flow:

1. Producer receives an event from a user, API, device, or source system.
2. Producer validates data and constructs a message per contract.
3. Producer authenticates with the broker using credentials or workload identity.
4. Broker checks publish rights and stores or routes the message.
5. Authorized subscribed consumers receive the message.
6. Consumer parses, validates, and applies business rules.
7. Consumer calls databases, filesystems, APIs, template engines, or other systems.
8. Consumer acknowledges processing or routes the message to retry/dead-letter flows.
9. System records audits and metrics across the entire flow.

~~~mermaid
flowchart LR
    U[User, API, device, partner] --> P[Producer service]
    P --> V[Schema and semantic validation]
    V -->|Valid message| B[Message broker]
    V -->|Invalid| R[Reject and audit]
    B --> Q[Topic, queue or exchange]
    Q --> C[Consumer]
    C --> D[Parse and validate again]
    D -->|Valid| S[Business logic and safe sinks]
    D -->|Invalid| DLQ[Quarantine or dead-letter]
    S --> DB[(Database)]
    S --> API[Downstream API]
    S --> FS[File or object storage]
    B --> M[Broker audit and metrics]
    C --> M
~~~

Producer validation catches malformed data early, yet consumers must still re-validate because brokers can receive messages from multiple producers, data can be replayed or altered in an intermediary system, and contracts can evolve over time.

### 1.1. Components and trust boundaries

| Component | Role | Security questions |
|---|---|---|
| Producer | Creates and publishes messages | Is producer identity verified and publish scope restricted? |
| Broker listener/endpoint | Accepts connections and protocols | Are TLS, authentication, and quotas enforced? |
| Topic/queue/exchange | Partitions and routes messages | Who may publish, subscribe, bind, or create resources? |
| Routing layer | Selects destinations by topic, key, or binding | Can input route messages to unintended consumers? |
| Header/metadata | Carries message type, tenant, correlation, and delivery info | Does the consumer trust producer-asserted metadata? |
| Schema/serialization | Encodes and parses payloads | Can arbitrary types or classes be instantiated? |
| Consumer | Executes business logic | Are payloads validated and encoded per sink? |
| Retry/DLQ | Handles errors and poison messages | Can messages loop indefinitely or expose data? |
| Broker admin plane | Manages users, policies, plugins, and bindings | Are admin privileges segregated and audited? |

Trust boundaries do not end at the broker. Every consumer establishes a new boundary when interpreting payloads or passing data to external systems. A schema-valid event can still carry hazardous values if a consumer places them into syntactic contexts without proper handling.

## 2. What is injection through a message broker?

This refers to a class of flaws sharing a common trait: data traversing a messaging flow is interpreted as syntax or execution control by a downstream component. It is not a single protocol vulnerability, nor does one universal payload apply across all brokers.

It can be categorized into groups:

| Category | Where it occurs | Risk examples |
|---|---|---|
| Routing/topic injection | Topic, routing key, queue name, or subscription filter | Messages routed to unintended consumers |
| Selector/filter injection | Message selector, broker rule, or plugin filter | Input alters message selection criteria |
| Header/metadata injection | Type, tenant, reply-to, content-type, or custom headers | Consumer picks wrong handler, tenant, or reply destination |
| Payload-to-sink injection | Consumer uses payload inside queries or commands | SQL, NoSQL, shell, LDAP, template, or path injection |
| Deserialization injection | Parser instantiates objects or types from message data | Instantiating non-allowlisted classes or executing gadget chains |
| Protocol/parser abuse | Invalid protocol data or framing | Parser errors, resource exhaustion, or boundary confusion |
| Admin/configuration injection | Management APIs, plugins, bindings, or policies | Dynamic configuration modified outside intended rights |

Pinpoint exactly which component interprets the data. A broker may merely forward opaque payloads while the consumer concatenates payloads into SQL or shell commands. Conversely, a broker with selectors, rule engines, or plugins can interpret metadata directly at the routing layer.

## 3. Threat model and untrusted data sources

Never assume internal messages are inherently trustworthy. Data can originate from:

- Users via APIs or UIs.
- Partners sending webhooks or events.
- IoT devices and external clients.
- CSV imports, files, or SaaS data ingestion jobs.
- Buggy or compromised internal producers.
- Other consumers forwarding messages without preserving provenance.
- Retries, replays, or dead-letter redrives.
- Service accounts holding overly broad publish permissions.
- Admin tools or deployment pipelines.

### 3.1. Assets to protect

- Message contents, personal data, and business records.
- Topics, queues, exchanges, subscriptions, and bindings.
- Producer/consumer identities and connection credentials.
- Schema registries, serializers, deserializers, and plugins.
- Databases, filesystems, APIs, and receiving systems.
- Tenant isolation, roles, and business state.
- Message ordering, delivery guarantees, and event integrity.
- Audit logs, DLQs, and buffered data.

### 3.2. Threat modeling questions

For each flow, determine:

1. Who can publish messages?
2. Which topics, queues, or exchanges is a producer permitted to publish to?
3. Who can subscribe or bind to that data source?
4. Can topics, queues, bindings, or selectors be created dynamically?
5. Which headers are broker-generated versus producer-supplied?
6. In which format or language do consumers interpret payloads?
7. Which sinks receive payloads, and what side effects can occur?
8. Can messages be retried, replayed, redriven, or processed concurrently?
9. Where are tenant and principal derived from?
10. Can messages be traced from producer to every consumer?

## 4. Routing key, topic, and queue injection

Routing metadata dictates which consumers receive a message. If producers let clients freely control topics, routing keys, queue names, or subscription filters, inputs can alter distribution scope.

### 4.1. RabbitMQ and AMQP topic exchanges

In RabbitMQ topic exchanges, routing keys typically consist of dot-separated words. Binding patterns can use `*` to match one word and `#` to match zero or more words. If producers can emit arbitrary routing keys and bindings are overly permissive, messages can reach more queues than intended.

Illustrative examples:

~~~text
orders.created
orders.eu.created
orders.internal.audit
~~~

Do not use raw request values as routing keys without mapping through permitted event lists. Producers should select only predefined event types and namespaces. Review bindings to prevent inadvertently subscribing to sensitive namespaces.

### 4.2. Kafka topics and message keys

In Kafka, producers send records to designated topics; record keys typically govern partitioning and key-level ordering rather than selecting the target topic. Therefore, distinguish topic-selection rights from key data.

If topic names come straight from input, producers may write to out-of-scope topics if ACLs allow. If message keys are client-controlled, inputs can affect partitioning, ordering, or load distribution. Consumers must not treat keys as proof of identity or tenant unless verified.

### 4.3. MQTT topics and subscription filters

In MQTT, publish topic names contain no wildcards; wildcards `+` and `#` appear in subscription topic filters. Overly broad subscription filters allow clients to receive messages from multiple topic branches. Never construct subscription filters from untrusted input without checking namespaces and permissions.

ACLs must bind client identities to permitted publish or subscribe topic prefixes. Never rely on clients putting a tenant name inside a topic to enforce tenant access.

### 4.4. Queue names and namespaces

Queue names are typically managed configuration or resources. If an API lets users create queues or choose queues via arbitrary strings, they may access other data streams or spawn excessive resources.

Measures:

- Use allowlists for event types, topics, and queues.
- Separate namespaces by application, environment, and tenant where appropriate.
- Never allow clients to pick arbitrary broker resources.
- Restrict permissions to create, delete, bind, and configure queues.
- Enforce quotas on queue, binding, and subscription counts.
- Verify live routing using non-sensitive test messages.

## 5. Selector and filter injection

Some platforms allow selecting messages via selectors or filter expressions. If selectors are built via string concatenation from user data, input can alter the expression.

### 5.1. JMS message selectors

JMS selectors use expressions resembling a subset of SQL-92 conditionals to select messages based on headers and properties. Selectors are typically configured when a consumer creates a consumer or subscription.

Never concatenate user values directly into selectors. Standard selector APIs lack universal parameter binding analogous to SQL prepared statements. Prefer fixed selectors in code or dedicated builders that handle literals per selector grammar. If dynamic filtering is needed, consider consuming via a narrow subscription and evaluating business conditions inside the consumer.

### 5.2. Broker rules and plugin filters

Some brokers or managed services support rules, transformations, header matching, SQL-like filters, or plugins. Clearly distinguish administrative expressions from request-derived expressions.

- Only authorized administrators or pipelines may modify rules.
- Never insert user input into expressions or scripts.
- Use field and operator allowlists.
- Verify plugin versions, permissions, and deployment sources.
- Audit changes to selectors, bindings, policies, and routing rules.
- Restrict execution privileges of plugins and script runtimes.

Not all brokers share the same selector language. Verify product-specific grammar and behavior before designing encoders.

## 6. Header and metadata injection

Message headers can influence how consumers process data. Some fields are managed by the broker or protocol, while others are set by producers. Never assume all headers are trustworthy merely because they reside in the message envelope.

Fields to examine:

| Header/metadata | Potential impact | Control |
|---|---|---|
| `Content-Type` | Selects parser or deserializer | Allowlist supported MIME/types |
| `Message-Type` | Selects handler or class | Map enums to fixed handlers |
| `Tenant-ID` | Selects data scope | Verify against producer identity or trusted signature |
| `Reply-To` | Selects response destination | Allowlist endpoints/queues and prevent SSRF |
| `Correlation-ID` | Links logs and traces | Limit length, normalize, and prevent log injection |
| `Priority` | Affects processing schedule | Bound value ranges and setting permissions |
| `Expiration`/`TTL` | Controls message lifetime | Enforce server-side bounds |
| `Delivery mode` | Affects persistence | Allow only appropriate settings |
| Custom properties | Can steer business branches | Schema, allowlists, and validation |

### 6.1. Never trust headers for authorization

A message carrying `tenant_id` or `user_role` does not prove the producer is authorized to act on behalf of that tenant or role. Consumers must obtain producer identity from the broker authentication context or a trusted message authentication mechanism, then verify publish rights on the event and tenant.

If a broker or gateway injects identity headers, ensure producers cannot overwrite them. Use protected header namespaces or signed envelopes; never treat a client-set header as sole authority.

### 6.2. Reply-To and forwarding risks

If a consumer sends responses to a message-supplied `reply-to` address, senders can trick consumers into sending data to unwanted hosts, queues, or endpoints. This can cause data leakage, SSRF, or out-of-scope resource access.

Map correlation/request IDs to server-registered response destinations. If dynamic `reply-to` is mandatory, validate scheme, host, namespace, permissions, and tenant prior to sending; disallow arbitrary endpoints.

## 7. Payload injection at the consumer

Brokers generally do not understand business payload semantics. The consumer is where messages are parsed and translated into actions. Accordingly, payloads must be treated as untrusted data until schema, provenance, and semantics are verified.

A payload can be valid JSON yet contain hazardous strings when fed into SQL, shells, HTML, templates, LDAP filters, or paths. Schema validation verifies data shape; it does not automatically make data safe across all sinks.

### 7.1. SQL injection

Never concatenate message values into SQL strings. Use parameterized queries or ORM binding. Table names, column names, and sort directions generally cannot be bound as values; when dynamic selection is needed, map from allowlist enums to fixed identifiers.

Design example:

~~~sql
SELECT id, status
FROM orders
WHERE external_reference = ?
~~~

Message values are passed via parameter binding. Never build SQL statements by concatenating payload strings.

### 7.2. NoSQL injection

A JSON message can hold objects instead of simple strings. If a consumer passes objects directly into MongoDB queries or filters, data can be interpreted as operators or query structures.

- Enforce data types for every field.
- Accept only scalar values where business logic expects scalars.
- Construct queries with typed APIs.
- Never allow payloads to define operators or query expressions.
- Allowlist filterable and sortable fields.
- Validate schemas and semantics inside the consumer.

### 7.3. Command and shell injection

Never pass message data into shell commands via string concatenation. If invoking OS programs is necessary, use process-creation APIs with a fixed executable and a separate argument list; validate each argument per business rules. Prefer dedicated libraries over shells.

Never let messages choose arbitrary executables, script paths, shell flags, or environment variables. Restrict process and filesystem permissions.

### 7.4. LDAP, XPath, and other query languages

If payloads are used to construct LDAP filters, DNs, XPath, or similar expressions, use context-appropriate builders/encoders. Never reuse a single generic escape function across languages. Keep query structures server-side and pass only processed values into assertion values.

### 7.5. Template and HTML injection

Consumers may generate emails, PDFs, reports, or admin pages from messages. Data must be encoded for the output context: HTML text, HTML attributes, URLs, JavaScript, or CSS. When using template engines, enable auto-escaping and never mark message data as trusted HTML.

Never let messages choose arbitrary template files or expression engines. When template selection is needed, use allowlisted template IDs.

### 7.6. Path and object key injection

If payloads contain filenames, directories, or object keys, never concatenate them directly into filesystem paths. Use internal IDs mapped to storage locations, normalize paths, and verify containment within the permitted root. For object storage, restrict buckets/prefixes and workload permissions.

## 8. Serialization and deserialization

Message brokers commonly transport bytes or serialized payloads. Deserialization becomes an injection surface when data controls instantiated types, classes, or object graphs.

### 8.1. Risks of dynamic type resolution

Some formats or libraries support type metadata to instantiate classes from input data. If consumers permit arbitrary type names, messages can request instantiation of unintended classes. In ecosystems with gadget chains, deserialization can trigger severe side effects.

Principles:

- Prefer plain, explicitly schema-backed formats such as JSON with fixed type mapping, Avro, or Protocol Buffers.
- Never enable global polymorphic deserialization for untrusted data.
- Never use Java native serialization for messages from untrusted sources.
- Never use Python `pickle` for messages from untrusted producers.
- Avoid `BinaryFormatter` and similar unsafe mechanisms; use supported serializers with allowlists.
- Map event types strictly to registered handlers or classes.
- Bound object depth, collection sizes, and total payload size.
- Update serializers and parsers per security advisories.

JSON does not automatically stop injection at downstream sinks. Avro or Protobuf also do not inherently verify producer identity. Schemas control structure; authorization and sink-safe handling remain separately necessary.

### 8.2. Schema registry

Schema registries can govern versioning and compatibility of message contracts. Requirements:

- Authenticate clients accessing the registry.
- Restrict permissions to create, modify, or delete schemas.
- Check compatibility when publishing new versions.
- Never treat schema IDs as proof of a trusted producer.
- Prevent producers from selecting schemas outside assigned subjects or namespaces.
- Review field changes, default values, and logical types.
- Verify consumers fail closed on unknown fields and unsupported versions.

### 8.3. Content-Type and parser confusion

Never let an arbitrary `Content-Type` header choose high-privilege parsers. Map content types to a supported parser allowlist; reject unexpected types. Never fall through multiple parsers until one succeeds if that behavior creates ambiguity or control bypasses.

## 9. Message contracts and data validation

A sound message contract defines both event structure and meaning. Producers and consumers must agree on schema version, field types, required/optional flags, limits, and business rules.

Reference envelope:

~~~json
{
  "event_id": "evt-01HXYZ",
  "event_type": "order.created",
  "schema_version": 2,
  "occurred_at": "2026-11-28T10:00:00Z",
  "producer": "order-api",
  "tenant_ref": "tenant-123",
  "correlation_id": "req-456",
  "payload": {
    "order_id": "ord-789",
    "amount_minor": 125000,
    "currency": "VND"
  }
}
~~~

This is strictly a structural example. The `producer` or `tenant_ref` fields inside a payload do not authenticate identity. Consumers must cross-check the producer against the broker principal, publish rights, and permitted tenant. For end-to-end integrity requirements, apply message signatures or MACs using securely managed keys.

### 9.1. Layered validation

- **Transport validation:** bound frames, payload size, encoding, and content type.
- **Schema validation:** fields, types, required flags, enums, versions, and structure.
- **Semantic validation:** values fall within business domains and inter-field relationships hold.
- **Authorization validation:** producer is authorized to emit the event and affect the corresponding resource/tenant.
- **Sink validation:** data is bound or encoded per context when calling downstream systems.

Validation must align between producer and consumer. Consumers must still validate because they may receive messages from multiple sources, queue replays, DLQ redrives, or older producers not yet updated to newer contracts.

### 9.2. Canonicalization

Data normalization requires clear rules for Unicode, casing, whitespace, timestamps, decimals, and ID formats. Never arbitrarily normalize after signature verification, as doing so can invalidate signed content. For signed messages, verify using the specified canonicalization prior to processing.

## 10. Producer authentication and broker access control

Brokers must know which client is connecting and what it is allowed to do. Relying solely on topic names or producer-claimed metadata is insufficient.

### 10.1. Authentication

Use platform-appropriate mechanisms: TLS client certificates, SASL, OAuth/OIDC integration, workload identities, or managed credentials. Avoid shared accounts across applications, as they hinder traceability and scoped revocation.

### 10.2. Authorization

Grant least privilege by action and resource:

- Producers publish only to required topics/queues/exchanges.
- Consumers subscribe only to data sources they need to process.
- Separate configure, bind, create, delete, and manage privileges.
- Separate message-reading rights from broker administration rights.
- Segregate dev, test, and production environments.
- Scope namespaces and tenants.
- Audit privileges periodically and when workloads change.

If a producer publishes to a topic shared by multiple consumers, define which event types and tenants the producer may emit. Consumers must enforce business-level authorization rather than relying solely on topic ACLs.

### 10.3. Connection and secret protection

- Mandate TLS per platform security baselines.
- Verify server and client certificates when using mTLS.
- Store credentials in a secret manager.
- Rotate and revoke credentials when workloads are replaced or compromised.
- Never embed secrets in images, source code, or messages.
- Restrict network access to listeners and management endpoints.
- Monitor anomalous connections and authentication failures.

## 11. Tenant isolation and message provenance

In multi-tenant systems, messages require clear data boundaries. One tenant must never publish or subscribe to another tenant's messages simply by altering a payload field.

Principles:

- Separate topics/queues or namespaces per tenant where appropriate.
- Use broker ACLs to bind principals to namespaces.
- Derive tenant from server-side identity or mappings.
- Enforce tenant ownership per resource at the consumer.
- Never trust producer-sent tenant IDs without an authenticated binding.
- Preserve producer identity and event provenance across forwarding hops.
- Never allow consumers to elevate privileges simply because a message arrived from an internal topic.

If an aggregator service is authorized to handle multiple tenants, grant and audit that privilege explicitly. When forwarding messages to another topic, preserve provenance and verify delegation rights.

## 12. Retries, duplicate delivery, and dead-letter queues

Brokers may provide at-most-once, at-least-once, or other delivery semantics depending on the platform. With at-least-once delivery, messages can arrive multiple times. Designs must handle this operational behavior.

### 12.1. Idempotent consumers

Consumers should process identical event IDs multiple times without duplicating side effects. Store event IDs alongside processing state and update business state inside appropriate transactions. If processing fails mid-way, use inbox/outbox patterns or recoverable workflows.

Idempotency does not substitute for authentication or authorization. Duplicate messages must still have provenance and permissions verified; idempotency only controls repeated effects.

### 12.2. Retry policies

- Cap retry attempts and total retry duration.
- Use exponential backoff and jitter where appropriate.
- Distinguish transient errors from invalid data errors.
- Never retry poison messages indefinitely.
- Preserve correlation IDs and event IDs across retries.
- Avoid immediate retries that create load storms.
- Never turn authorization failures into endless retries.

### 12.3. Dead-letter queues

DLQs may hold sensitive or malicious payloads. Requirements:

- Restrict who can read, publish, redrive, or purge DLQ messages.
- Encrypt and set appropriate retention limits.
- Never render raw payloads in unprotected dashboards.
- Record dead-letter reason, source, and attempt count.
- Scan and re-validate messages before redriving.
- Require approval for high-impact redrives.
- Preserve original event identity and tenant during redrive.

A DLQ is not a "sanitization" step. Redriven messages remain untrusted data and must pass full validation and authorization just like initial deliveries.

## 13. Size limits and resource exhaustion

Messages with huge payloads, deep nesting, excessive field counts, or parser-expensive strings can exhaust consumer or broker resources. While not always syntactic injection, this sits on the same data-processing surface.

Limits should include:

- Maximum message size at broker and application layers.
- Maximum header/property count and length.
- Maximum nesting depth, collection size, and string length.
- Parse timeouts or runtime CPU/memory limits.
- Publish quotas by principal, topic, and tenant.
- Consumer concurrency and prefetch limits.
- Retention, queue depth, and disk usage caps.
- Rate limits for connections, subscriptions, and message rates.

Account for compressed messages too. Cap decompressed size to mitigate decompression bombs. Never log huge payloads in full on errors.

## 14. Broker admin plane, plugins, and dynamic configuration

Broker administration can alter ACLs, topics, bindings, exchanges, selectors, plugins, retention, and routing. Exposed management APIs or plugin interfaces form a distinct attack surface.

Measures:

- Separate management endpoints from data listeners.
- Permit access only from management networks and admin identities.
- Enforce MFA or strong authentication on the admin plane where supported.
- Separate read-only monitoring rights from configuration rights.
- Audit every change to policies, plugins, bindings, and schemas.
- Manage plugins like software dependencies: trusted sources, versions, signatures, and reviews.
- Never allow message payloads to invoke management APIs directly.
- Never evaluate or execute scripts from messages without sandboxing, allowlists, and dedicated architectural approval.

A broadly privileged plugin can undermine broker-level controls. Audit plugin privileges and the service accounts running plugins.

## 15. Logging, tracing, and data protection

Observability tracks messages across services, yet logs can become storage for malicious payloads or sensitive data.

Log:

- Message/event ID.
- Verified producer principal or client ID.
- Topic, queue, or exchange.
- Event type and schema version.
- Consumer group or subscription.
- Normalized correlation ID and trace ID.
- Validation, authorization, and processing outcomes.
- Retry count, DLQ reason, and processing duration.
- Message size and field counts at an appropriate level.

Do not log by default:

- Passwords, tokens, API keys, private keys, or credentials.
- Full payloads containing personal data or secrets.
- Raw DLQ message contents.
- Headers usable as credentials.
- Signed URLs or authentication data inside custom properties.

If payload samples are needed for investigation, apply masking, access restrictions, retention limits, and approval workflows. Logs must resist log injection: normalize control characters and log structured fields instead of unchecked string concatenation.

## 16. Scoped testing for injection through message brokers

Testing uses assigned brokers, producers, consumers, topics/queues, and synthetic data. Never publish payloads to production brokers or out-of-scope consumers. Never attempt to create topics, bindings, or subscriptions beyond approved test permissions.

### 16.1. Routing and ACLs

- Verify producers can publish only to assigned topics/queues.
- Test out-of-allowlist event types or routing keys in test environments.
- Verify MQTT subscription filters cannot expand outside namespaces.
- Verify Kafka producers cannot write to topics outside ACLs.
- Verify RabbitMQ binding patterns do not route messages to unintended queues.
- Verify clients cannot create or delete broker resources without permission.

### 16.2. Selectors and metadata

- Verify dynamic selectors do not directly concatenate input.
- Send unsupported `content-type` or `message-type` headers and confirm rejection.
- Test tenant IDs mismatching producer identity.
- Verify `reply-to` cannot point to endpoints or queues outside allowlists.
- Verify custom headers cannot overwrite broker- or gateway-protected metadata.

### 16.3. Payloads and consumer sinks

- Send test strings containing special characters into stored or searchable fields.
- Verify consumers use parameterized queries instead of SQL concatenation.
- Send objects instead of scalars in string-only fields and confirm schema/semantic validation rejects them.
- Verify payloads cannot pick arbitrary shell executables, templates, or paths.
- Verify outputs are encoded for HTML/template contexts.
- Verify deserializers instantiate only allowlisted types.

### 16.4. Retries, DLQs, and resource limits

- Send identical event IDs repeatedly and confirm no duplicate side effects occur.
- Send schema-invalid messages and verify rejection/quarantine per policy.
- Verify retries are bounded and poison messages do not loop infinitely.
- Verify DLQs enforce appropriate ACLs, retention, and redrive approvals.
- Verify oversized or overly deep messages are rejected.
- Verify quotas and concurrency limits enforce per principal/tenant.

### 16.5. Stop conditions

Stop testing if messages reach out-of-scope consumers or tenants, cause side effects on real data, trigger abnormal broker errors/latency, populate DLQs with non-test data, or alter admin permissions unexpectedly. Record message ID, correlation ID, timestamp, and outcome; never store credentials or sensitive payloads. Notify points of contact per Rules of Engagement.

## 17. Example: order creation event

An e-commerce platform has an Order API publishing `order.created` events. A Billing consumer receives events to create receivables; a Notification consumer sends confirmation emails.

If the Order API allows clients to send arbitrary event types, topics, or tenants, messages can be misrouted. If consumers concatenate payloads into SQL or templates, even a type-valid string field can trigger sink injection.

Reference design:

| Component | Control |
|---|---|
| Producer identity | Dedicated workload identity for Order API |
| Publish permission | Publish only to `order-events` topic |
| Event type | Fixed enum `order.created` or `order.cancelled` |
| Schema | Versioned schema with field types and semantic constraints |
| Tenant | Derived from verified context; never trust client fields |
| Message key | Validated Order ID; used strictly for partitioning/ordering |
| Consumer authorization | Verify producer/event/tenant and action permissions |
| Database | Parameterized queries and transactions |
| Notification | Template ID allowlist and context-aware output encoding |
| Retry | Bounded attempts, backoff, and idempotent handling |
| DLQ | Dedicated ACLs, retention, and controlled redrives |
| Audit | Event ID, producer, tenant reference, result, and correlation ID |

Processing flow:

1. Order API authenticates the user and verifies order creation rights.
2. API builds an event matching the fixed schema, attaching event ID and tenant reference from server-side context.
3. Producer publishes to the ACL-permitted topic.
4. Billing consumer verifies schema, event type, producer provenance, and tenant.
5. Consumer checks order state, then writes records using parameterized queries inside a transaction.
6. Consumer records processed event IDs to prevent duplicate side effects.
7. Notification consumer picks an allowlisted template and encodes fields for the email context.
8. Data errors route to the DLQ; redrives occur only after investigation and re-validation.

## 18. Sample message broker control record

The YAML below illustrates how to document an event flow. Field names and values must be tailored to the actual broker and architecture.

~~~yaml
message_flow:
  id: order-created-v2
  environment: production
  producer:
    service: order-api
    identity: workload_identity
    publish_allowlist:
      - order-events
  broker:
    type: kafka
    tls_required: true
    topic: order-events
    acl:
      producer_publish: allowed
      consumer_read: scoped
      admin_configure: restricted
  message:
    event_type_allowlist:
      - order.created
      - order.cancelled
    schema_version: 2
    content_type: application/json
    max_payload_bytes: policy_defined
    dynamic_type_resolution: disabled
    client_controlled_topic: forbidden
    client_controlled_tenant: forbidden
  consumer:
    service: billing-worker
    schema_validation: required
    semantic_validation: required
    producer_authorization: required
    tenant_authorization: required
    parameterized_queries: required
    idempotency: required
  routing:
    topic_from_allowlist: true
    reply_to_from_allowlist: true
    selector_from_untrusted_input: forbidden
  retry:
    max_attempts: policy_defined
    backoff: exponential_with_jitter
    dead_letter_queue: order-events-dlq
    redrive_approval: required
  logging:
    log_event_id: true
    log_producer_identity: true
    log_full_payload: false
    log_credentials: false
  ownership:
    asset_owner: order_platform_team
    security_owner: application_security_team
    review_date: "2026-11-28"
~~~

`policy_defined` values serve as placeholders to populate after assessing throughput, latency, payload sizes, retention, and business requirements. Never copy the sample blindly as default settings for all brokers.

## 19. Monitoring metrics

Combine broker metrics with application telemetry to detect anomalies at both transport and processing layers.

| Metric | What to observe |
|---|---|
| Publish rate by principal | Publish rates per producer identity |
| Unauthorized publish attempts | Publish attempts to resources outside ACLs |
| Topic/queue creation changes | New resources or unusual namespace modifications |
| Routing fan-out | Count of queues/consumers receiving one message |
| Subscription breadth | Breadth of topic filters or bindings |
| Schema validation failures | Messages violating schema or version |
| Semantic validation failures | Type-valid fields violating business rules |
| Deserialization errors | Parser, type, or object graph errors |
| Consumer sink errors | Query, template, filesystem, or API errors |
| Retry and DLQ rate | Abnormal spikes in retries, poison messages, and DLQs |
| Duplicate event rate | Repeated event IDs or idempotency conflicts |
| Payload size distribution | Abnormal payload sizes and nesting depths |
| Broker authentication failures | Failed connections or credential guessing |
| Admin configuration changes | Changes to ACLs, plugins, bindings, selectors, or policies |

Establish baselines by producer, topic, consumer, and tenant. An approved import or replay can legitimately spike publish rates; cross-check deployment calendars and change records before concluding an attack.

## 20. Common mistakes

**Assuming internal messages are trusted data.** Producers can be compromised or messages can originate from partner systems. Consumers must validate and authorize independently.

**Letting clients pick arbitrary topics or queues.** Messages can cross into unintended data streams. Map event types to allowlisted resources and enforce broker ACLs.

**Using routing keys as tenant proof.** Routing metadata can be producer-controlled. Verify tenants from server-side identities or mappings.

**Concatenating input into JMS selectors or broker expressions.** Input can alter filter conditions. Use fixed selectors or grammar-aware builders.

**Trusting type or content-type headers.** Headers can select dangerous parsers or handlers. Use allowlists and fixed mappings.

**Letting payloads dictate classes to deserialize.** Dynamic type resolution can instantiate unintended classes. Use schemas and allowlisted type registries.

**Validating only schema and calling the message safe.** Schemas do not prevent SQL, shell, template, or path injection. Sanitize/bind per sink.

**Concatenating payloads into SQL or shell commands.** Data can become execution syntax. Use parameter binding and safe process APIs.

**Trusting tenant IDs inside payloads.** A producer could spoof another tenant. Bind producer identities to tenants and verify resource permissions.

**Omitting retry caps.** Poison messages can cause load loops or repeated consumer crashes. Enforce retry budgets, backoff, and DLQs.

**Redriving DLQs without re-checking.** Old or malicious messages re-enter processing flows. Validate, authorize, and approve redrives.

**Logging entire payloads.** Logs can leak data and carry log-injection strings. Use structured logging, masking, and appropriate retention.

## 21. Process for reviewing injection surface through message brokers

A review cycle can proceed in order:

1. Inventory brokers, listeners, topics, queues, exchanges, subscriptions, and management endpoints.
2. Identify producers, consumers, service identities, tenants, owners, and transmitted data.
3. Map message flows from input sources through brokers to every consumer and downstream sink.
4. Classify data controlling routing, selectors, headers, schemas, payloads, and reply destinations.
5. Check publish/subscribe/configure ACLs, TLS, secrets, and namespace isolation.
6. Verify topics, routing keys, queues, selectors, and reply-to fields are controlled via allowlists.
7. Review schemas, serializers, deserializers, type mappings, and payload bounds.
8. Check consumer validation, authorization, and per-sink handling.
9. Verify retries, idempotency, DLQs, redrives, and message provenance.
10. Inspect logging, tracing, quotas, alerts, and admin plane audits.
11. Execute tests with producers, consumers, and synthetic data inside approved scope.
12. Record findings, evidence, owners, priorities, and remediation timelines; update the attack surface inventory.

Every message flow needs a producer owner, consumer owner, broker resource, ACL, schema version, event type, tenant boundary, downstream sink, retry/DLQ policy, and test evidence. Maintaining these records allows organizations to pinpoint where untrusted data enters the system and govern how it is routed, interpreted, and executed.

## Conclusion

Message brokers create data transport channels across components and expand the reach of any single message. Injection can occur in topics/routing keys, selectors, headers, deserialization, or when consumers pass payloads into SQL, shells, templates, LDAP, and other sinks. Prevention requires authenticating producers, restricting ACLs, keeping routing and selectors allowlisted, enforcing versioned schemas, avoiding dynamic type resolution, validating and authorizing in consumers, handling data per target context, and governing retries and DLQs. When the full producer-broker-consumer pipeline is inventoried and tested, organizations reduce misrouting, unintended data execution, and propagation of malicious payloads across services.
