# Message consumer

A message consumer is an application or worker that receives messages from a queue, topic, stream, or subscription to process an asynchronous event or request. A consumer can read messages from a message broker, verify content, execute business logic, write data, call other services, and acknowledge that the message has been processed. Common systems include Kafka consumers, RabbitMQ consumers, cloud-queue workers, publish/subscribe subscribers, and event streaming platform consumers.

Within the message and integration attack surface, the consumer is a critical trust boundary because messages can arrive from multiple producers, tenants, applications, or external systems. Just because a message was delivered by the broker to the right queue does not mean its contents are trustworthy. If a consumer processes data without validation, performs unsafe deserialization, fetches URLs supplied by the message, executes commands, or writes data without authorization checks, an attacker can turn a message into a path for code execution, data access, state corruption, or resource exhaustion.

Protecting consumers requires managing broker connection identities, per-queue/topic read permissions, message provenance and schema verification, safe data handling, retry and dead-letter queue controls, idempotency design, concurrency limits, secret protection, and behavioral monitoring. Messages must be treated as untrusted input even when sent through an internal broker or by a producer within the same organization.

## 1. Role of the consumer in a message flow

A message flow typically involves a producer, a broker, and a consumer:

1. The producer creates an event or command from a business activity.
2. The producer validates data, attaches metadata, and sends the message to the broker.
3. The broker authenticates the producer, enforces publish permissions, and routes the message.
4. The consumer authenticates with the broker and receives the message from a queue, topic, or subscription.
5. The consumer validates the envelope, schema, origin, and business conditions.
6. The consumer executes business logic, potentially calling databases or other services.
7. The consumer acknowledges the message or lets the broker retry according to the chosen mechanism.
8. Repeatedly failing messages may be moved to a dead-letter queue for investigation.

Each step introduces a trust boundary. The broker transports and stores messages; it does not automatically ensure the consumer executes business logic safely. Even legitimate producers can be compromised or emit malformed data. Consumers must independently validate inputs and permissions before performing side effects.

Distinguish between events and commands. An event describes something that has happened; a command requests an action to be performed. Commands typically require stricter authorization because they can directly trigger state changes. Never rely on a self-asserted event in a payload as proof that the caller had permission to perform the action.

## 2. Consumer types and delivery models

Consumers can operate under several models:

| Model | How it works | Control points |
|---|---|---|
| Queue worker | Receives messages from a queue and processes per broker semantics | Visibility timeout, acknowledgment, retry, and DLQ |
| Pub/sub subscriber | Receives copies of messages from a topic via a subscription | Subscribe permissions, fan-out, and tenant isolation |
| Stream consumer | Reads data by partition and offset | Consumer group, offset commit, ordering, and replay |
| Competing consumers | Multiple workers read concurrently from the same queue | Concurrency, duplicate delivery, and idempotency |
| Scheduled/delayed consumer | Receives messages after a delay period | Message expiration, retry schedule, and replay |
| Push subscription | Broker invokes the consumer's HTTP endpoint | Request authentication, anti-spoofing, and rate limiting |
| Pull subscription | Consumer actively pulls messages | Credentials, polling, and batch limits |

Identify the platform's delivery semantics. At-most-once can lose messages if processed or acknowledged at the wrong time; at-least-once can deliver duplicates; exactly-once typically applies only within specific system boundaries and conditions and does not automatically guarantee single execution of side effects in external databases or services.

Consumer design must assume messages can be redelivered, processed slowly, arrive out of order, or be replayed. Document actual semantics rather than relying on broker feature names.

## 3. Consumer inventory and trust boundaries

Each consumer needs an inventory entry linking the application, broker, data, and execution permissions.

| Field | Required information |
|---|---|
| Consumer ID | Service or worker identifier |
| Owner | Responsible team and operations contact |
| Environment | Development, staging, production, or recovery |
| Broker/cluster | Platform and endpoint used |
| Queue/topic/subscription | Resource name and namespace |
| Consumer group | Group ID or subscription identity |
| Identity | Service account, workload identity, or certificate |
| Permissions | Read, consume, acknowledge, seek, replay, or manage |
| Message types | Schema, version, and event/command types |
| Data classification | Personal, internal, confidential, or public data |
| Downstream dependencies | Databases, APIs, storage, and services invoked |
| Processing behavior | Concurrency, retry, timeout, and side effects |
| Failure handling | DLQ, quarantine, and alerts |
| Evidence | Config, policy, tests, and review timestamp |

Map trust boundaries across producers, brokers, consumers, databases, and downstream services. Know which tenants messages can originate from, which systems can publish, whether the broker verifies publishers, and what the consumer can do upon receiving a message.

Do not use queue or topic names as proof of trust level. A topic named `internal` may receive messages from multiple producers or accounts if ACLs allow it.

## 4. Consumer identity and broker access permissions

Consumers need dedicated identities to connect to the broker. That identity should represent a specific workload rather than sharing credentials across applications or environments.

Least-privilege principles:

- Grant read access only to required queues/topics/subscriptions.
- Separate consume permissions from publish permissions if the consumer does not need to emit messages.
- Do not grant create/delete queue, topic, subscription, or ACL modification permissions to runtime workers.
- Separate acknowledge/commit permissions from broker administration permissions when supported by the platform.
- Restrict seek, offset reset, purge, or replay permissions because these operations can trigger mass data reprocessing.
- Isolate identities by application, environment, and tenant boundary where needed.
- Use workload identity or short-lived credentials if the platform supports them.
- Revoke identities when services are decommissioned or show signs of compromise.

A consumer that only needs to read a single subscription must not have read access to every topic in the cluster. Overly broad permissions expand the scope of exposed data if credentials are stolen and can allow attackers to consume or disrupt another service's messages.

## 5. Authentication, TLS, and broker connections

Broker connections require client authentication and transport protection. Specific mechanisms depend on the platform and may include SASL, OAuth/OIDC, client certificates, workload identity, IAM-based authentication, or broker-supported tokens.

Verify:

- Broker endpoints use TLS and clients verify certificates/hostnames.
- Certificate validation is never disabled in production.
- Credentials have appropriate scope and expiration.
- Tokens have verified audience, issuer, and expiry.
- Client certificates have issuance, rotation, and revocation processes.
- Brokers disallow unintended anonymous access.
- Secrets do not appear in source code, images, logs, or command lines.
- Inter-broker, proxy, and replication endpoints are also protected.
- DNS and endpoint discovery cannot be altered outside controlled processes.

Private networks do not replace TLS or authentication. Messages can traverse multiple nodes, overlay networks, proxies, or cross-account links. Protect both consumer-to-broker connections and broker-to-consumer connections when using push delivery.

## 6. Read, subscribe, and tenant isolation permissions

Message read permissions must be scoped by resource and data boundary. A consumer should not subscribe to a topic containing other tenants' data unless required by business logic.

Questions to answer:

- Which queues/topics can the consumer read?
- Can it read all partitions or subscriptions?
- Can it inspect metadata, headers, and message bodies of other tenants?
- Are consumer groups shared across environments or applications?
- Can it create new subscriptions or modify filters?
- Can it read previously stored messages or replay history?
- Does the broker support policies by principal, namespace, or resource tags?
- Is the tenant ID inside a message checked against identity and subscription?

Do not rely solely on a message's tenant ID for authorization. A producer-supplied tenant value can be forged if unverified. Consumers must determine tenant context from a trusted source or verify message metadata against managed policies.

Separating queues/topics or subscriptions per tenant can reduce cross-tenant risk, though cost and operational overhead must be balanced. Even in shared models, consumers must still enforce per-tenant authorization at the business layer.

## 7. Treating messages as untrusted input

Consumers must treat the message body, headers, keys, attributes, and metadata as input that may be forged, malformed, or contain malicious content.

Message sources can include:

- Compromised internal producers.
- Partner integrations or webhook bridges.
- User actions converted into events.
- Import jobs or batch processes.
- Dead-letter replays and operational tools.
- Topics shared across multiple applications.
- Old messages retained before schema or policy changes.

Do not trust a message solely because the broker authenticated the publisher. A producer may contain bugs, be compromised, or hold overly broad publish permissions. Consumers must verify schema, data scope, business state, and authorization before executing side effects.

Headers may also carry correlation IDs, tenant IDs, routing keys, trace contexts, or caller-controlled data. Never use arbitrary headers as privileges or privileged control directives.

## 8. Schema validation and message versioning

Schema validation helps consumers verify structure, data types, required fields, size limits, and message versions. Using a schema registry assists compatibility management, but consumers must still validate data after decoding.

Define:

- Message type and schema version.
- Required, optional, and default fields.
- String length, item count, and nesting depth limits.
- Numeric types, value ranges, and allowed enums.
- Timestamp, timezone, and identifier formats.
- Rules for handling unknown fields or unsupported versions.
- Compatibility between producers and consumers.
- Sunset policy for old schemas.

Do not assume valid JSON equals valid data. A `quantity` field might be negative, a timestamp might lie in the future, an ID might belong to another tenant, or an array might be unusually large. Validation must cover both structure and business rules.

When changing schemas, favor planned compatible changes. Consumers may receive old messages for extended periods due to retention, retries, or replays. Test across active versions and avoid removing fields that older consumers still require.

## 9. Safe serialization and deserialization

Deserialization converts message bytes or strings into in-memory program objects. Some formats and libraries create risk if they allow arbitrary type instantiation, constructor execution, class resolution, or loading complex objects from untrusted input.

Principles:

- Prefer explicit-schema data formats like JSON or Protobuf in safe configurations.
- Avoid deserializing native objects or arbitrary polymorphic types from untrusted messages.
- Disable unnecessary auto-typing or class-loading mechanisms.
- Bound message size prior to parsing.
- Limit depth, item counts, and parsing time.
- Validate encoding and reject malformed data.
- Keep parser/serializer libraries updated.
- Handle decoding errors without logging entire sensitive payloads.

Even JSON parsers can be abused via oversized payloads, excessive nesting, or structures that consume excessive CPU/memory. Enforce appropriate limits and timeouts.

## 10. Injection and downstream operations

Messages often carry data used in database queries, commands, templates, file paths, or HTTP requests. If a consumer concatenates data directly into downstream operations, messages can become injection vectors.

Sinks to review:

- SQL queries or NoSQL filters built from message fields.
- Shell commands, process arguments, or script engines.
- File paths, archive extractions, and object keys.
- URLs, hostnames, or HTTP headers in outbound requests.
- Template engines, HTML renderers, or log formatters.
- Dynamic queries, expressions, or class names.
- LDAP, search queries, and broker routing expressions.

Mitigations:

- Use parameterized queries for databases.
- Avoid shell invocation; if unavoidable, pass arguments via safe APIs and allowlist executables/options.
- Canonicalize and confine file paths within target directories.
- Parse URLs with standard libraries and allowlist schemes/hosts/ports when consumers fetch URLs.
- Never evaluate expressions or deserialize arbitrary types from messages.
- Apply context-aware output encoding when data is rendered.
- Verify permissions before invoking downstream services.

A schema-valid message can still contain dangerous values in its usage context. Structural validation does not replace sink controls.

## 11. SSRF and message-supplied URLs

Some consumers receive URLs in messages to download documents, call webhooks, fetch images, or synchronize data. If the URL is controlled by a producer or user, the consumer could be tricked into sending requests to internal services, metadata endpoints, or administrative systems.

Requirements:

- Prefer mapping business IDs to preconfigured endpoints rather than accepting arbitrary URLs.
- Allowlist necessary schemes, hostnames, ports, and paths.
- Block loopback, link-local, private networks, and metadata endpoints if the use case does not require them.
- Validate DNS resolution and post-redirect addresses.
- Limit redirect counts and reject redirects to hosts outside the allowlist.
- Enforce timeouts, response size limits, and content-type validation.
- Never send internal credentials to message-supplied URLs.
- Use egress proxies or network policies to restrict outbound paths.
- Log normalized destinations while avoiding query strings containing secrets.

If the business requires accessing customer-supplied URLs, design a dedicated sandbox or fetch service with restricted network egress. Do not allow every worker access to the entire internal network.

## 12. Idempotency and duplicate delivery

At-least-once delivery can deliver the same message multiple times. Consumers must avoid repeating side effects such as double-charging, sending duplicate emails, or creating duplicate orders.

Measures:

- Use a stable message ID or business idempotency key.
- Persist processing state alongside outcomes in an appropriate transaction.
- Enforce unique constraints or deduplication records.
- Design updates as state- or version-conditioned transitions.
- Acknowledge only after side effects are durably recorded.
- Size deduplication key retention to cover message retention and replay windows.
- Ensure retries after timeouts do not create new side effects if the previous attempt succeeded.

Do not rely solely on a producer-supplied message ID if the producer is untrusted or could reuse IDs. Combine the ID with tenant, event type, and business key per system rules. Idempotency must be designed at the side-effect boundary, not just in the consumer loop.

## 13. Acknowledgment, offsets, and commit strategies

An acknowledgment or offset commit informs the broker that the consumer has processed up to a certain point. Commit timing affects both message loss and duplicate delivery.

Principles:

- Do not acknowledge before critical side effects are durably persisted.
- If processing fails, use retries or allow redelivery according to broker semantics.
- For streams, commit offsets after processing the corresponding records.
- During parallel processing, ensure commits do not advance past incomplete records.
- Handle crashes between side effects and acknowledgments using idempotency.
- Configure visibility timeouts or leases appropriate for processing duration.
- Renew leases during long-running processing when supported by the platform.
- Monitor unacknowledged messages, lag, and delivery counts.

No single acknowledgment strategy fits every system. Balance throughput, resilience, and business requirements; test crashes occurring between receive, process, persist, and commit steps.

## 14. Retries, backoff, and dead-letter queues

Retries handle transient errors such as network timeouts or unavailable dependencies. However, unbounded retries can create loops, amplify load, and delay other messages.

Retry design requirements:

- Classify transient vs. permanent errors.
- Apply exponential backoff and jitter for transient failures.
- Cap retry counts or total duration.
- Set visibility timeouts/leases long enough for processing time.
- Avoid rapid synchronous retries when downstream systems are overloaded.
- Route repeatedly failing messages to a dead-letter queue (DLQ).
- Record failure reason, attempt count, first/last failure timestamps, and consumer version.
- Assign an owner and alerts for the DLQ.
- Define procedures for fixing, replaying, or purging DLQ messages.

A DLQ is also a sensitive data store. Messages inside may contain PII, tokens, malformed payloads, or unprocessed data. Restrict read permissions, retention, encryption, and auditing. Never grant broad DLQ read access to all developers merely for debugging.

## 15. Poison messages and safe replay

A poison message is a message that consistently causes a consumer to error or behave abnormally—for example, malformed payloads, incompatible schemas, oversized data, or values triggering business bugs.

Handling steps:

1. Identify the message ID, schema, producer, and delivery count.
2. Isolate the message into a DLQ or quarantine per policy.
3. Store necessary evidence under restricted access.
4. Classify the failure as data, producer, consumer, or dependency error.
5. Fix the root cause and test using sanitized payloads.
6. Replay only after verifying schema, permissions, and side effects.
7. Monitor duplicates and backlogs during replay.

Replay can retrigger historical operations. Determine whether replay preserves the original message ID, business key, timestamp, and tenant context. It may be necessary to replay into staging first or use an approved consumer version.

Do not edit messages directly inside the broker if doing so breaks integrity or auditing. Prefer controlled replay tooling that records requester, approver, scope, and outcome.

## 16. Ordering, partitioning, and concurrency

Some business flows depend on message ordering, such as order state transitions or account updates. Brokers may guarantee ordering within a single queue or partition, but not necessarily globally across multiple partitions or consumers.

Determine:

- The broker's ordering guarantees.
- Partition keys or message grouping keys.
- Number of consumers in a group.
- Handling of slow messages or retries.
- Whether parallel processing within the same key is permissible.
- How offsets are committed across multiple workers.
- Behavior during rebalances or consumer restarts.
- Rules for late-arriving or duplicate events.

High concurrency increases throughput but can introduce race conditions, exceed downstream quotas, or break ordering. Cap concurrency based on database/API capacity and use partitioning or serialization per business key when needed.

Do not assume producer-supplied timestamps provide reliable ordering. Clocks can drift, messages can arrive late, and producers can send wrong timestamps. Use system-managed sequences or versions when business logic demands strict ordering.

## 17. Backpressure, resource limits, and denial of service

Consumers can be overwhelmed by high message rates, large payloads, retry storms, or slow dependencies. If workers pull more messages than they can handle, queue lag grows, memory fills, or downstream systems cascade into failure.

Requirements:

- Limit message size, batch size, and prefetch counts.
- Bound concurrency to actual capacity.
- Use backpressure or pause/resume when backlogs or dependencies cross thresholds.
- Set timeouts on parsing, databases, and outbound requests.
- Use circuit breakers for dependencies prone to overload.
- Cap retries and apply jitter.
- Enforce quotas per producer, tenant, or message type if supported by the platform.
- Monitor queue depth, consumer lag, processing latency, and error rates.
- Isolate heavy workloads from real-time processing queues.
- Maintain capacity plans and conduct load tests.

Do not autoscale workers blindly without downstream bounds. Autoscaling based on queue depth can overwhelm databases or APIs if no concurrency ceiling exists.

## 18. Message confidentiality and sensitive data

Messages may contain personal data, payment details, tokens, customer records, or business content. Brokers, DLQs, logs, traces, replay tools, and backups may all retain copies of this data.

Requirements:

- Classify data by message type.
- Include only fields needed by the consumer.
- Avoid transmitting passwords, private keys, and access tokens when secure references work.
- Encrypt connections and stored data as required.
- Restrict read permissions by topic, subscription, and tenant.
- Enforce appropriate retention and delete per data obligations.
- Redact payloads in logs and traces.
- Protect DLQs, archives, exports, and replay tools.
- Consider application-level encryption for highly sensitive data.
- Never write full message bodies into error reports.

Broker encryption at rest does not prevent authorized consumers or operators from reading data. Manage identities, keys, and access permissions independently.

## 19. Multi-tenant consumers and context isolation

Shared consumers may process messages for multiple tenants. If tenant context is not verified or state is improperly shared, data can be written erroneously or leaked across tenants.

Principles:

- Verify tenant context from trusted sources or subscription bindings.
- Validate the message's tenant ID against producer and consumer permissions.
- Propagate tenant context consistently through transactions and downstream requests.
- Use queries with tenant predicates and data-layer authorization.
- Never store tenant context in global variables or mutable singletons shared across tasks.
- Isolate caches, deduplication keys, and idempotency records by tenant.
- Scope DLQs, replays, and support tooling by tenant.
- Prevent one tenant from generating a backlog that starves others when high isolation is required.
- Test cross-tenant messages and IDOR-like access via messages.

A tenant ID in a payload is not proof of authorization. The consumer must determine that the caller/producer is allowed to send messages for that tenant and that the consumer is permitted to act on behalf of that tenant.

## 20. Transactions, outbox, and side effects

A consumer frequently updates a database and then emits a subsequent message or calls another service. If side effects and acknowledgments do not share a transaction, crashes can leave inconsistent state.

Design patterns:

- **Transactional outbox:** the application writes the business change and outbox record in the same transaction; a publisher sends the record afterward.
- **Inbox/deduplication:** the consumer records the processed message in the same transaction as the business update.
- **Saga:** breaks multi-step workflows into controlled actions and compensations.
- **Idempotent API:** downstream services accept idempotency keys to avoid duplicate operations.
- **Transactional consume/process/commit:** used when the broker and datastore support compatible transactions.

Do not assume a broker transaction automatically covers external databases or HTTP APIs. Clearly define transaction boundaries and behavior during process crashes, timeouts, or retries. For irreversible operations such as payments or hardware commands, implement proper confirmation and reconciliation mechanisms.

## 21. Consumer deployment and runtime hardening

Consumers typically run as long-lived processes with broker read access and downstream access. Runtime configuration directly impacts the blast radius if a worker is compromised.

Requirements:

- Run as a non-root user whenever possible.
- Use minimal container images that are scanned and pinned by digest.
- Restrict Linux capabilities, writable filesystems, and privileges.
- Do not mount the Docker socket or unnecessary host paths.
- Use a read-only root filesystem and appropriate resource requests/limits.
- Separate service accounts and secrets per consumer.
- Apply network policies allowing only the broker and required dependencies.
- Restrict egress, DNS, and metadata endpoints.
- Keep runtimes, frameworks, and parsers updated.
- Implement distinct health checks for liveness, readiness, and consumer lag.
- Disable unnecessary debug/admin endpoints.
- Handle graceful shutdown to avoid losing in-flight messages.

Liveness only proves the process is alive; consumer readiness must consider work-acceptance capability and dependency health. Frequent restarts can increase redeliveries or trigger retry storms without proper shutdown and acknowledgment handling.

## 22. Consumer logging, tracing, and monitoring

Observability helps detect failing messages, anomalous behavior, and downstream outages. However, message bodies and headers may contain sensitive data.

Metrics to monitor:

- Queue depth and consumer lag.
- Message receive, ack, nack, and redelivery rates.
- Processing latency by message type.
- Retry counts and DLQ depth.
- Parse/schema validation failures.
- Broker authentication and authorization failures.
- Consumer restarts, rebalances, and partition assignments.
- Downstream timeouts, circuit breakers, and error rates.
- Payload size distribution and message age.
- Replay counts and manual interventions.
- Credential rotations and policy changes.

Logs should capture consumer ID, message ID or appropriate hash, message type, schema version, verified producer identity if available, normalized tenant context, attempt count, outcome, and correlation ID. Do not log tokens, secrets, or full payloads by default.

Trace context in messages may be producer-supplied. Validate its format and constrain its values; never use trace headers as identity or authorization. Be cautious of high-cardinality labels like message IDs or tenant IDs in metrics.

## 23. Consumer security testing

Testing should verify broker permissions, validation, failure handling, and side effects within an authorized environment.

Test categories:

1. **Broker access:** consumer reads only assigned queues/topics/subscriptions.
2. **Identity isolation:** consumer A's credentials cannot read consumer B's resources.
3. **Message validation:** missing fields, wrong types, unknown versions, or invalid tenants are handled safely.
4. **Deserialization:** malformed, deeply nested, or oversized payloads do not crash or exhaust resources.
5. **Injection:** message data cannot turn into out-of-policy SQL, commands, paths, templates, or URLs.
6. **SSRF:** URLs/hostnames cannot reach metadata or unauthorized internal networks.
7. **Duplicate delivery:** side effects execute strictly according to the idempotency contract.
8. **Crash recovery:** crashes between processing and acknowledgment neither lose nor duplicate unintended impacts.
9. **Retry/DLQ:** transient and permanent failures follow the defined policies.
10. **Poison messages:** malformed messages are isolated without triggering retry storms.
11. **Ordering/concurrency:** messages per business key do not corrupt state.
12. **Tenant isolation:** messages from one tenant cannot access another tenant's data.
13. **Secret handling:** payloads and credentials do not leak in logs, traces, or DLQ tooling.
14. **Backpressure:** high load does not exhaust resources or overload dependencies.
15. **Replay:** replays enforce authorization, auditing, and idempotency controls.
16. **Runtime:** workers lack host or network privileges beyond requirements.

Record broker, resource, consumer version, message type, test conditions, outcomes, and evidence. Use synthetic or sanitized data; never send test payloads to production queues without explicit scope and approval.

## 24. Incident response for consumer or message compromise

When a compromised consumer, malicious message, or exposed broker credential is detected, determine the scope of affected queues, data, and executed side effects.

Reference workflow:

1. Identify the consumer, broker, queue/topic, consumer group, and timeframe.
2. Preserve audit logs, broker logs, deployment records, traces, and message metadata.
3. Isolate affected workers or restrict compromised identities per plan.
4. Revoke compromised credentials and issue new least-privilege identities.
5. Pause consumers or subscriptions if continued processing could cause harm.
6. Identify message IDs, producers, tenants, schema versions, and attempt histories.
7. Inspect DLQs, replays, offset commits, and acknowledged messages.
8. Assess side effects across databases, APIs, storage, and external systems.
9. Block abused message types, producers, or schemas per policy.
10. Recover from checkpoints or perform controlled replays after fixing bugs.
11. Verify idempotency and business state before reprocessing.
12. Update ACLs, schemas, validation, egress policies, and alerts.

Do not delete messages or DLQs before preserving necessary evidence. If messages contain sensitive data, assess access scope, retention, and applicable data-handling obligations.

## 25. Message consumer management metrics

Track:

- **Percentage of consumers with owners and inventory entries:** measures accountability.
- **Percentage of consumers using dedicated identities:** reduces shared credentials.
- **Percentage of queues/topics with least-privilege ACLs:** measures access control.
- **Percentage of message types with managed schemas/versions:** supports validation.
- **Percentage of consumers with idempotency protection:** reduces duplicate impacts.
- **Percentage of consumers with retry/DLQ policies:** controls repeated failures.
- **Poison message count and DLQ backlog:** detects producer/consumer bugs.
- **Consumer lag and processing latency:** measures processing health.
- **Percentage of logs/traces redacted:** reduces sensitive data leakage.
- **Number of SSRF/injection/deserialization findings:** tracks input risks.
- **Percentage of replays with approval and audit:** measures operational control.
- **Time to revoke exposed credentials:** measures response capability.

Do not optimize solely for throughput or messages processed per second. A fast consumer with overly broad permissions, no idempotency, or sensitive payload logging still poses major risk. Combine security, reliability, and business outcome metrics.

## 26. Common mistakes

- **Trusting messages because the broker is internal:** producers or credentials can be compromised.
- **Sharing credentials across consumers:** widens blast radius and hinders attribution.
- **Granting cluster-wide read access:** exposes data belonging to other applications or tenants.
- **Trusting tenant IDs inside payloads:** allows context spoofing if unverified.
- **Deserializing arbitrary objects:** can lead to code execution or unintended behavior.
- **Validating only schemas:** skips business rules and access controls.
- **Acknowledging before side effects:** risks message loss on process crash.
- **Not handling duplicates:** causes repeated transactions or actions.
- **Retrying indefinitely:** triggers retry storms and backlogs.
- **Opening broad DLQ read access:** leaks sensitive data.
- **Replaying without controls:** retriggers stale side effects.
- **Leaving concurrency unbounded:** overloads downstream systems.
- **Calling arbitrary URLs from messages:** opens SSRF and internal network access paths.
- **Logging entire payloads:** increases data exposure footprint.
- **Using message headers as identity:** metadata can be producer-controlled.
- **Assuming exactly-once is an end-to-end guarantee:** side effects outside the broker can still repeat.

## 27. Practical checklist

When designing or reviewing a message consumer, verify:

- [ ] Does the consumer have a clear owner, purpose, environment, and inventory entry?
- [ ] Are the broker, queue/topic/subscription, and consumer group identified?
- [ ] Does the consumer use a dedicated identity with minimal read/consume permissions?
- [ ] Are publish, consume, manage, purge, seek, and replay permissions separated?
- [ ] Do broker connections use TLS and verify certificates?
- [ ] Do credentials have scope, expiry, rotation, and secure storage?
- [ ] Are message bodies, headers, keys, and metadata treated as untrusted input?
- [ ] Are schema, version, size, depth, and business validations enforced?
- [ ] Does deserialization avoid arbitrary native objects or polymorphic types?
- [ ] Are database, command, path, template, and URL sinks protected from injection?
- [ ] Do message-supplied URLs have allowlists and SSRF protections?
- [ ] Is tenant context verified from trusted sources and isolated end-to-end?
- [ ] Is duplicate delivery handled via idempotency/deduplication?
- [ ] Do acknowledgments/offset commits occur only after side effects are properly persisted?
- [ ] Do retries have backoff, jitter, caps, and a DLQ?
- [ ] Does the DLQ have encryption, access control, retention, and an owner?
- [ ] Do replays enforce authorization, approval, auditing, and side-effect controls?
- [ ] Are ordering, partitioning, concurrency, and backpressure aligned with business needs?
- [ ] Are sensitive payloads minimized, encrypted, and redacted in logs/traces?
- [ ] Does the runtime enforce non-root, resource limits, image trust, and minimal network egress?
- [ ] Are lag, retries, DLQs, auth failures, and downstream errors monitored?
- [ ] Are duplicates, crashes, poison messages, tenant isolation, SSRF, and replays tested?
- [ ] Does an incident playbook exist to isolate consumers, revoke credentials, and assess side effects?

A message consumer is a point of business execution over asynchronous data, so every message must be verified as untrusted input. When consumers have dedicated identities, minimal broker permissions, safe validation and deserialization, idempotent processing, controlled retries/DLQs, tenant isolation, and appropriate observability, organizations reduce the risks of injection, replay, data leakage, and cascading impact when a producer, broker, or worker is compromised.
