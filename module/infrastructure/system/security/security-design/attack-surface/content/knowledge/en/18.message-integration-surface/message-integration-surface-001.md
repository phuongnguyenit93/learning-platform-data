# Message producer

A message producer is the component that creates and sends messages into an integration system such as a message broker, queue, topic, event bus, or streaming platform. A producer can be an API service, web application, worker, IoT device, payment system, batch job, or data synchronization connector. Messages emitted by a producer can trigger multiple other services, update business state, send notifications, or launch automated workflows.

Therefore, publish permission is an impactful privilege. A compromised or misconfigured producer can emit forged events, corrupt downstream data, trigger unintended operations, leak sensitive information, or exhaust broker and consumer resources. Risk does not reside solely at the broker; it begins where data is ingested, how the producer determines the event type, how payloads are constructed, the identity used to publish, and the retry policy.

Reviewing a message producer requires tracing the path from the data source to the broker: who or which system creates the event, what data is placed in the payload, where the producer is allowed to publish, whether messages are authenticated and schema-validated, how errors are handled, and who monitors publishing behavior. This lesson focuses on the attack surface of the message-producing component, from event contract design to operations, testing, and incident response.

## 1. What is a message producer?

A producer is an application or workload that creates messages and sends them to a configured destination. A destination can be a queue, topic, stream, exchange, event grid, or integration endpoint.

Examples:

- An order service emits an `OrderCreated` event after creating an order.
- A payment service emits `PaymentAuthorized` or `PaymentFailed`.
- An email-sending application places mail delivery requests into a queue.
- An IoT system sends telemetry to an event stream.
- An HR system emits profile-change events to related services.
- A batch job emits processing results per record.
- An API gateway forwards authenticated events to a broker.
- A connector synchronizes data from a partner system.

A producer may send directly to the broker or go through an intermediary gateway/service. Regardless of the model, it is necessary to identify the actual identity performing the publish and where policy is enforced.

### 1.1. Distinguishing producer, broker, and consumer

| Component | Responsibility | Security question |
|---|---|---|
| Producer | Create and publish messages | Who can emit which events, and is the payload trustworthy? |
| Broker | Receive, route, store, and distribute messages | Who can connect, publish, subscribe, and administer? |
| Consumer | Receive and process messages | Are messages verified and processed safely? |
| Schema registry | Manage event structure and versions | Who can register or modify schemas? |
| Gateway / connector | Forward or normalize messages | Are identity and provenance preserved accurately? |

This lesson focuses on the producer and the publish path. Consumer-side message-processing issues are relevant when assessing impact, but they do not replace controls at the emission source.

## 2. The producer in the integration attack surface

A producer often sits at the boundary between a data source and a message distribution system. It may receive data from users, partner APIs, databases, file imports, webhooks, or another service.

Risk scenarios:

- A user can cause the producer to emit an event they are not authorized to create.
- The producer trusts a client-supplied payload and uses it directly as a business event.
- A publish credential has write access to every topic.
- The destination/topic is chosen from uncontrolled input or configuration.
- Events can be sent repeatedly due to retries or timeouts.
- The producer emits messages containing tokens, passwords, personal data, or payment data.
- A compromised client can flood the broker with syntactically valid messages.
- The schema changes, yet the producer continues emitting the old or an incompatible structure.
- The broker accepts a message without clear proof of its originating source.
- Logs record raw payloads and inadvertently create additional copies of sensitive data.

A producer that is valid at the network layer can still emit data that is invalid at the business layer. TLS protects the transport channel; it does not prove that the sender is authorized to create that event type.

## 3. Publish flow and trust boundaries

A typical flow:

~~~mermaid
flowchart LR
    U[User / partner / upstream service] --> I[Input API or event source]
    I --> A[Authentication and authorization]
    A --> V[Business validation]
    V --> E[Event construction]
    E --> S[Schema and data policy]
    S --> P[Producer client]
    P --> T[TLS and broker authentication]
    T --> B[Broker topic or queue]
    P --> O[Publish result and audit]
    O --> M[Monitoring]
~~~

Boundaries must be analyzed at each step:

1. Which sources can trigger the producer?
2. Which identity authenticates the source and authorizes the action?
3. Where does the producer retrieve data, and is ownership checked?
4. Who decides the event type, topic, routing key, and tenant?
5. Where are schema and data classification enforced?
6. Which credential does the producer use to connect to the broker?
7. To which destinations do broker ACLs restrict publishing?
8. How are publish results, retries, and errors recorded?
9. Do downstream systems trust the message as a business event?

Do not treat a message accepted by the broker as an event that has been business-validated. A broker can acknowledge receipt of data without knowing whether the original data source had permission to perform that action.

## 4. Inventorying producers and event sources

An organization needs to know every workload capable of publishing, including temporary producers, scheduled jobs, connectors, and devices.

Discovery sources:

- Service catalogs and CMDBs.
- Application repositories and deployment manifests.
- Broker client configurations.
- CI/CD pipelines and scheduled jobs.
- Kubernetes Deployments, Jobs, CronJobs, and DaemonSets.
- Serverless functions and cloud event integrations.
- IoT device registries and gateways.
- Integration platforms, ETL jobs, and data pipelines.
- Broker audit logs and publish metrics.
- Network flow logs and egress inventories.
- Schema registries and event catalogs.

Inventory fields should include:

| Field | Content |
|---|---|
| Producer ID | Unique identifier |
| Workload / service | Application or job name |
| Environment | Production, staging, development, or sandbox |
| Owner | Engineering team and business owner |
| Source | API, database, partner, file, device, or upstream service |
| Trigger | Event or condition that triggers publishing |
| Identity | Principal or workload identity |
| Broker | Cluster, namespace, or endpoint |
| Destination | Topic, queue, exchange, or stream |
| Event types | Message types the producer is allowed to emit |
| Schema | Schema name and version |
| Data classification | Data categories in the payload |
| Rate / volume | Expected traffic and limits |
| Retry policy | Retry, timeout, and idempotency strategy |
| Network path | Egress, proxy, and TLS |
| Credential reference | Secret reference; do not store plaintext |
| Review / expiry | Review date or producer expiration |

Do not store broker passwords, tokens, or private keys in the inventory. Record the secret reference and responsible owner.

## 5. Defining publish permissions and destination scope

Publish permissions must be restricted by producer, destination, and event type. A producer that only sends order events should not have permission to publish to identity-administration topics or payment topics if there is no need.

Principles:

- Grant permissions to a specific principal; do not share credentials across multiple services.
- Restrict write/publish permissions to the required topic, queue, or exchange.
- Separate publish permissions from subscribe, read, delete, and administer permissions.
- Do not grant topic-creation or ACL-modification permissions to regular runtime producers.
- Use namespace or tenant boundaries to isolate destinations.
- Constrain routing keys or event types via policy when supported by the platform.
- Review ACLs and trust relationships periodically.
- Revoke permissions when a service, pipeline, or integration is decommissioned.

Effective permissions must be checked at both the broker and the cloud/IAM layer. A principal might be permitted to connect at the network layer yet still be denied by broker ACLs; conversely, overly broad ACLs can allow publishing to unintended destinations.

### 5.1. Avoiding wildcard publishing

Wildcard publish permissions or write access across an entire namespace increase the blast radius. If a producer is compromised, an attacker can forge multiple event types or send data into sensitive flows.

If a broker requires a wildcard for an integration platform, restrict the namespace, separate principals by tenant, and add gateway policies to verify the event type and destination.

## 6. Producer identity and broker authentication

A producer must authenticate using an identity bound to the workload or application. Avoid using personal accounts or a single credential shared across multiple environments.

Common methods:

- Workload identity or managed identity.
- OAuth 2.0 client credentials or token exchange.
- SASL/SCRAM or the broker's authentication mechanism.
- Mutual TLS with client certificates.
- IAM-based authentication of a cloud messaging service.
- Short-lived credentials issued by a secret manager.

Review checks:

- Which principal is recognized by the broker?
- Is the credential bound to a specific workload?
- Does the token have the appropriate audience, issuer, and expiry?
- Are certificates verified for chain, hostname, and revocation status?
- Can the credential be used in another environment?
- When a workload is deleted, are its identity and credentials revoked?
- Do audit logs link the principal to the producer inventory?

Authentication only proves that the producer possesses a valid credential. The producer still needs to perform business authorization checks before creating an event.

## 7. Protecting credentials and certificate lifecycles

Broker credentials and client certificates are sensitive assets. If exposed, an attacker can connect as a legitimate producer.

Controls:

- Store credentials in an approved secret manager or vault.
- Use workload identity or short-lived tokens whenever possible.
- Separate credentials per producer and per environment.
- Do not embed credentials in source code, images, build arguments, or logs.
- Restrict which principals can read secrets.
- Rotate credentials and verify that consumers/producers have switched to the new version.
- Revoke old credentials at the broker or identity provider.
- Manage private keys in an appropriate protected boundary.
- Monitor certificate expiry, renewal, and revocation.
- Do not reuse the same client certificate across unrelated services.

Log masking is only a supplementary control. Never write secrets to logs in the first place. When a credential is found in a repository or artifact, assume it may have been copied and execute rotation/revocation.

## 8. TLS, network egress, and broker endpoints

Producers typically initiate outbound connections to the broker. The attack surface includes DNS, endpoints, ports, proxies, egress rules, and TLS configuration.

Requirements:

- Allow connections only to registered broker endpoints.
- Use supported TLS versions and configurations.
- Verify the certificate chain and hostname.
- Do not disable certificate verification to work around environment errors.
- Protect client certificate private keys.
- Restrict egress by hostname, IP range, or appropriate service identity.
- Control DNS resolution and endpoint changes.
- Do not allow a producer to accept an arbitrary broker URL from a request.
- Account for proxies, service meshes, and TLS termination.
- Monitor connections to brokers outside the inventory.

If a producer sends messages through a proxy or gateway, identify where TLS terminates and whether the subsequent leg is protected. TLS does not replace ACLs or message-level validation.

## 9. Topics, queues, exchanges, and routing keys

The destination determines where a message is distributed. The wrong destination can send data to the wrong consumer or trigger unintended workflows.

Review checks:

- Are topics/queues/exchanges created through a controlled process?
- Do naming conventions distinguish environments and tenants?
- Can the producer freely choose its destination?
- Is the routing key constructed from untrusted input?
- Is there an overly broad default topic or fallback destination?
- Are there legacy aliases, wildcard bindings, or stale routes?
- Does the destination have an owner and data classification?
- Is there a policy preventing cross-environment publishing?
- When a destination is renamed or deleted, do old producers still send to it?

Destinations should be explicitly configured and managed through controlled deployment configuration. Do not allow clients to arbitrarily select a topic via query parameters or external headers without an allowlist and authorization.

## 10. Event contracts and schemas

A schema describes the structure and semantics of a message. The producer must generate payloads conforming to an approved schema while ensuring values comply with business rules.

An event envelope typically contains:

~~~json
{
  "event_id": "evt-unique-id",
  "event_type": "OrderCreated",
  "schema_version": 2,
  "source": "orders-service",
  "occurred_at": "2026-11-28T10:15:00Z",
  "tenant_id": "tenant-reference",
  "correlation_id": "request-reference",
  "data": {
    "order_id": "order-reference",
    "status": "created"
  }
}
~~~

This is an illustrative example. Do not place secrets in metadata fields. A schema should define:

- Required and optional fields.
- Data types, formats, and length limits.
- Enums and valid values.
- Compatibility rules between versions.
- Data classification and sensitive fields.
- Semantics of timestamps, tenant, and event ID.
- Rules for handling unknown fields.
- Permissions for registering and modifying schemas.

Schema validation catches structurally invalid payloads, but it does not replace authorization and business-logic checks. An event with a valid schema can still contain a `tenant_id` or `amount` that does not belong to the submitting actor.

## 11. Source data validation and business authorization

Producers often receive data from an API or upstream service and transform it into a message. The source and permission to create the event must be verified before publishing.

For example, a client must not be able to emit a `PaymentSettled` event simply by calling an endpoint that can publish messages. Payment status must be verified from an authoritative system or a validated processing outcome.

Controls:

- Authenticate the actor or upstream service at the point of ingestion.
- Enforce authorization on objects and tenants.
- Use state from an authoritative data source.
- Do not trust `role`, `tenant_id`, `owner`, or `status` fields self-asserted by the client.
- Validate legitimate business state transitions before emitting an event.
- Bind source identity from the authenticated context.
- Distinguish user-request-driven events from system-confirmed events.
- Do not allow callers to arbitrarily specify privileged event types.

The producer is where data turns into a signal for other systems. If validation is insufficient, the message bus can broadcast a false assertion to many services.

## 12. Event provenance and integrity

Provenance identifies who created an event, via which workload, and in which context. Broker authentication usually identifies the connecting principal, but it does not always prove the original data source or business actor.

Useful information:

- Producer/service identity.
- Unique event ID.
- Event type and schema version.
- Occurrence timestamp and publish timestamp.
- Verified tenant or account context.
- Correlation ID and causation ID.
- Source system or integration ID.
- Processing version or deployment reference.

For high-assurance flows, digital signatures or message authentication codes may be applied to a canonical event envelope. Clearly define what data is signed, how keys are managed, how verification works, rotation, and replay protection. Do not roll your own signature or MAC algorithm.

Do not allow clients to set `source` or `producer_id` if those values are used to make trust decisions. Assign these fields from an authenticated identity or trusted gateway.

## 13. Replay, duplicates, and idempotency

Messages can be resent when a producer times out, a broker acknowledgement is lost, or a client retries. Consequently, a single business operation can produce multiple publish attempts.

Distinguish between:

- **Duplicate publish:** the same event is sent multiple times.
- **Replay:** an old message is resent intentionally or due to credential abuse.
- **Retry:** the producer tries again after a transient failure.
- **Redelivery:** the broker delivers the message again to a consumer; this belongs to broker-side delivery behavior.

The producer should:

- Generate a stable event ID for the same business event.
- Not generate a new event ID on each retry of the same event.
- Use the outbox pattern or appropriate transactions when database state and publishing must stay synchronized.
- Distinguish retryable errors from non-retryable errors.
- Use exponential backoff and jitter.
- Cap the number of retries and total duration.
- Not infinitely retry invalid messages.
- Record publish attempts and outcomes by event ID.

Producer-side idempotency helps control duplicate generation and sending; consumers still need duplicate-handling mechanisms matching the system's semantics. Never assume the broker automatically guarantees every event is published or processed exactly once in all scenarios.

## 14. Transactional outbox and data consistency

A common bug occurs when an application updates its database successfully but fails to publish the message, or publishes the message successfully before the database transaction rolls back.

The transactional outbox is a design pattern: the application writes both the business change and an event record in the same database transaction; a separate publisher reads the outbox and sends messages to the broker.

~~~mermaid
flowchart TD
    R[Business request] --> T[Database transaction]
    T --> D[(Business tables)]
    T --> O[(Outbox table)]
    O --> W[Outbox publisher]
    W --> B[Message broker]
    W --> U[Mark published / retry]
~~~

Protecting the outbox:

- Only the service owning the data may write the corresponding events.
- Do not allow callers to arbitrarily write confirmed events.
- Outbox rows must include the event ID and schema version.
- The publisher reads only the necessary partition or table.
- Retries are bounded and idempotent.
- The outbox must not store secrets or unnecessary payloads.
- Apply retention and cleanup policies.
- Audit pending, published, and failed states.
- Verify database permissions and publish permissions of the publisher.

An outbox improves consistency, but it does not automatically solve source data validation, publish authorization, or payload integrity.

## 15. Payload validation, serialization, and injection

The producer must validate payloads before serializing and publishing. Data may contain untrusted strings, control characters, deeply nested structures, or out-of-bounds values.

Risks include:

- Malformed JSON/XML/Avro/Protobuf payloads.
- Overly long fields or excessively deep nested objects.
- Strings containing log-control data.
- Values used downstream in SQL, shell commands, templates, or URLs.
- Schema mismatches causing processing failures.
- Serialization bugs or parser incompatibilities.
- Messages containing unexpected binaries or objects.
- Forged event metadata.

Controls:

- Use maintained serializers and schema libraries.
- Validate types, lengths, enums, ranges, and required fields.
- Limit nesting depth, collection sizes, and payload bytes.
- Normalize encoding according to the contract.
- Do not serialize arbitrary runtime objects or classes that can trigger behavior upon deserialization.
- Do not concatenate strings to build payloads or destinations.
- Separate data from metadata.
- Apply context-appropriate encoding or escaping when messages are forwarded to other systems.
- Log errors using reason codes; do not log sensitive plaintext.

A producer cannot guarantee every consumer processes data safely, but it can reduce anomalous data and enforce a clear contract.

## 16. Size, rate, and resource limits

A buggy or abused producer can send high message volumes, oversized messages, or expensive-to-process events. This can drive up costs, fill broker storage, create backlogs, and impact consumers.

Set limits on:

- Payload size limits.
- Publish rate limits per producer and tenant.
- Connection limits and in-flight request limits.
- Batch size and batch time windows.
- Compression policies and decompressed size limits.
- Queue/topic quotas and retention.
- Retry budgets and timeouts.
- Circuit breakers when the broker or downstream is unhealthy.
- Backpressure when the producer exceeds permitted throughput.
- Volume/cost budgets and alerts.

IP-only rate limiting can be insufficient when multiple workloads share NAT. Prefer limiting by authenticated principal, producer ID, tenant, and event type. For batches, limit both message count and total bytes.

## 17. Retries, timeouts, and backpressure

Retries help overcome transient failures, but they can amplify incidents if all producers retry simultaneously or retry unprocessable messages.

The design must:

- Classify errors: authentication, authorization, schema, quota, network, and broker unavailable.
- Not indefinitely retry authorization or schema errors.
- Use exponential backoff with jitter.
- Set connection, publish, and acknowledgement timeouts.
- Limit the number of in-flight messages awaiting confirmation.
- Maintain a bounded in-process queue.
- Use circuit breakers or pause publishing during prolonged broker outages.
- Monitor publish latency, retry counts, and queue depth.
- Define a policy when buffers fill: reject, persist, or shed load per business requirements.

Do not silently drop messages when quotas are exceeded. If rejection is necessary, return a clear error and record audit/metrics. If buffering is required, bound buffer capacity and protect buffered data as sensitive data.

## 18. Ordering, partition keys, and tenant isolation

Some systems require per-entity message ordering, such as per order or per account. Producers often choose a partition key, message key, or routing key so the broker distributes messages accordingly.

Risks:

- Using keys from untrusted input to control partitioning or routing.
- A fixed key concentrating load onto a single partition.
- Keys containing personal data or secrets being exposed via metrics.
- Unverified tenant IDs sending messages into the wrong partition or topic.
- Changing partition keys altering observed ordering.
- A producer emitting messages for another tenant due to a mapping bug.

Principles:

- Derive keys from validated data with clear semantics.
- Do not use secrets or personal data as keys.
- Limit key length and character set.
- Evaluate load distribution and hot partitions.
- Verify tenant ownership before publishing.
- Separate destinations or principals across tenants when high isolation is required.
- Test routing and partitioning after schema or key-strategy changes.

Broker ordering usually applies within a specific scope rather than providing global ordering guarantees. Producers should document guaranteed ordering clearly in the event contract.

## 19. Sensitive data and data minimization

Messages are often stored, copied, replicated, and kept according to retention policies. A sensitive payload can outlive records in the originating application.

Do not publish:

- Passwords, API keys, refresh tokens, or session cookies.
- Private keys or bootstrap secrets.
- Full payment card data without an approved design and requirement.
- Personal data unnecessary for the consumer.
- Entire objects or database rows when only a change event is needed.
- Stack traces containing connection strings or credentials.
- Large binary files without a dedicated management mechanism.

Prefer events containing data references where consumers retrieve data via an authorized API when appropriate. If sensitive data must be transmitted, define classification, encryption, access policy, retention, residency, and audit controls.

Broker storage encryption does not replace data minimization. Any consumer with read permission on the topic can still view the payload after decryption.

## 20. Multi-tenancy and data separation

In multi-tenant platforms, producers must ensure messages are tagged with the correct tenant and callers cannot arbitrarily choose a tenant.

Controls:

- Derive tenant context from the verified identity or authorization context.
- Verify object ownership by the tenant before creating an event.
- Do not trust `tenant_id` from external payloads.
- Scope producer credentials to a namespace or destination where possible.
- Avoid shared topics if policy requires strong isolation.
- Do not mix tenant A's data into tenant B's events.
- Limit metrics and logs to avoid leaking tenant information.
- Test cross-tenant publishing using test principals.
- Establish a procedure for handling events published to the wrong tenant.

If shared topics are used, the schema and event envelope must include a trustworthy tenant reference; broker ACLs and consumer authorization must reinforce isolation. The producer is the first layer responsible for preventing wrong-tenant data from entering the stream.

## 21. Broker acknowledgements and publish semantics

Producers must understand what the broker confirms when returning an acknowledgement. Broker receipt does not necessarily mean a consumer has processed the message or that the business operation is complete.

Determine:

- Does acknowledgement mean the broker received, durably persisted, or replicated the message?
- Does the producer enable appropriate durability or confirmation settings?
- Can messages be lost during broker failover?
- Can timeouts occur after the broker has already accepted the message?
- Does the client library retry automatically?
- How is transactional publishing supported and configured?
- Can the producer determine whether a message was received when the response is lost?

Select durability and acknowledgement modes based on business requirements. For critical events, log event IDs and publish statuses to enable reconciliation. Do not claim exactly-once semantics if the underlying mechanism only provides bounded retries or deduplication.

## 22. Client libraries, configuration, and supply chain

Producers depend on SDKs, broker clients, serializers, compression libraries, and runtimes. A flawed or substituted dependency can impact all emitted messages.

Review checks:

- Client library versions and patch schedules.
- Package sources and lockfiles.
- TLS defaults and certificate validation.
- Authentication plugins and token refresh logic.
- Serializers/deserializers and schema integration.
- Compression codecs and decompression limits.
- Default retry and timeout settings.
- Whether debug/logging modes expose payloads or credentials.
- DNS, proxy, and endpoint overrides.
- Image provenance, SBOM, and artifact signatures.

Do not enable payload debug logging in production without evaluating the data exposure. Client library updates require testing compatibility, retry semantics, acknowledgements, and TLS.

## 23. Logging, auditing, and observability

Producers must generate enough telemetry to determine who published what, where, and with what outcome, without creating extra copies of sensitive plaintext.

Log/metric fields should include:

| Field | Purpose |
|---|---|
| Timestamp | Occurrence and publish timestamps |
| Producer ID | Emitting workload |
| Principal | Identity authenticated by the broker |
| Destination | Topic, queue, or exchange |
| Event type / schema version | Event category and version |
| Event ID | Reconciliation and idempotency |
| Tenant reference | Tenant isolation, if permitted |
| Correlation ID | Business flow tracing |
| Payload size | Limit monitoring |
| Publish result | Accepted, denied, timeout, or failed |
| Retry count | Retry tracking |
| Latency | Publish latency |
| Broker request ID | Correlation with broker logs |

Do not log full payloads, tokens, passwords, or private data. For debugging, use redacted payloads or synthetic fixtures. Restrict log access and apply retention based on classification.

Alerts should detect:

- A new producer or new principal publishing.
- Destinations outside the inventory.
- Unusual event types or schema versions.
- Sudden spikes in publish rate or payload size.
- Multiple authorization failures.
- Prolonged spikes in retries/timeouts.
- A producer emitting events for a mismatched tenant.
- Credentials or certificates nearing expiration.
- Changes to ACLs, endpoints, or TLS configurations.
- Secrets or sensitive data appearing in scans/log findings.

## 24. Scoped message producer testing

Testing should verify sources, publish permissions, schemas, data policies, and error behavior using organization-controlled test brokers/namespaces.

### 24.1. Test matrix

| Case | Check | Expected result |
|---|---|---|
| Producer identity | Connect with intended workload identity | Broker recognizes expected principal |
| Unauthorized publish | Test principal publishes to out-of-scope destination | Denied |
| Destination selection | Input attempts to alter topic/routing key | Cannot bypass allowlist |
| Event authorization | Actor lacks permission to create event | Producer does not publish |
| Schema validation | Payload misses field or has wrong type | Rejected before publishing |
| Size limit | Payload exceeds threshold | Rejected cleanly |
| Sensitive data | Fixture contains fake secret marker | Does not appear in logs or unnecessary events |
| Duplicate retry | Simulate acknowledgement timeout | Stable event ID; behavior logged |
| Rate limit | Ramp up publishing per test profile | Quotas/backpressure activate |
| Tenant isolation | Test principal sends for another tenant | Denied |
| TLS | Verify certificate and hostname | Validated properly; no plaintext fallback |
| Credential rotation | Rotate test credential | Old credential is revoked |
| Broker unavailable | Simulate outage in test environment | Buffer/retries bounded; no silent loss |
| Audit | Publish allow/deny events | Principal, destination, and request ID recorded |
| Schema evolution | Test version compatibility | Producer adheres to compatibility policy |

### 24.2. Methodology

- Use dedicated test brokers, namespaces, or topics.
- Use synthetic principals and test secrets.
- Use event fixtures free of customer data.
- Prefer policy simulators and read-only checks first.
- Bound test rate, volume, and duration.
- Record event IDs, request IDs, schema versions, and results.
- Verify logs do not contain plaintext secrets/payloads.
- Clean up topics, credentials, and fixtures after testing.

### 24.3. Safety boundaries

- Do not flood production brokers.
- Do not publish synthetic events to topics that could trigger payments, provisioning, or real actions.
- Do not test real credentials outside scope.
- Do not alter production ACLs or schemas solely to prove a control.
- Do not send real personal data or real secrets to test topics.
- Stop immediately if events reach out-of-scope consumers or cause unintended business effects.

## 25. Responding to producer abuse or credential exposure

When unauthorized messages, wrong destinations, or compromised producer credentials are detected:

1. Identify the producer ID, principal, broker, destination, and timeframe.
2. Pause or rate-limit the producer per playbook if containment is needed.
3. Revoke compromised credentials or certificates at the broker/identity provider.
4. Inspect ACLs, roles, topic permissions, and recent configuration changes.
5. Identify affected event IDs, event types, tenants, and volumes.
6. Trace consumers and downstream systems that received the messages.
7. Classify whether messages caused side effects or remained solely in the broker.
8. Use business workflows to invalidate or compensate triggered actions.
9. Preserve audit logs and broker evidence; avoid destroying traces.
10. Search for secrets in source code, images, CI logs, memory dumps, and configurations.
11. Update credentials, policies, and producer deployments.
12. Add tests covering data sources, destinations, and rate limits.
13. Monitor the producer post-recovery and verify normal publish behavior.

If events can trigger financial operations or data modifications, coordinate with business owners to determine reconciliation and compensation steps. Deleting messages from a queue does not automatically undo side effects that have already occurred.

## 26. Common mistakes

**Treating TLS as proof of trustworthy messages.** TLS protects the channel; it does not verify business authorization or data provenance. Check identity, authorization, and event provenance.

**Sharing one credential across multiple producers.** Accountability and individual revocation become impossible. Create per-workload identities.

**Granting producers wildcard publish permissions.** A single bug can impact many streams. Restrict destinations and event types.

**Trusting client-supplied tenant IDs.** Callers can spoof tenants. Derive context from verified identity and authorization.

**Letting callers choose topics or routing keys.** Data can be routed to sensitive flows. Use allowlists and server-side mappings.

**Skipping payload validation because the broker has a schema.** Schemas do not enforce all business rules or object permissions. Validate prior to publishing.

**Retrying infinitely.** Increases load and replays invalid events. Use retry budgets, backoff, and proper dead-letter/error handling.

**Generating a new event ID per retry.** Duplicates become hard to detect. Keep the event ID stable for the same business operation.

**Logging full payloads.** Logs become copies of sensitive data. Log metadata and reason codes.

**Embedding secrets in events for consumer convenience.** Messages may be persisted and distributed widely. Use references and access-controlled retrieval.

**Treating broker acknowledgement as completed business processing.** Broker receipt does not mean consumers have processed the message. Track publishing and downstream processing separately.

**Neglecting schema evolution management.** New producers can break old consumers. Use compatibility policies and contract tests.

**Testing producers only in unit tests.** Unit tests do not verify ACLs, TLS, broker policies, or runtime identity. Add integration tests in a controlled environment.

## 27. Message producer review checklist

- [ ] All producers, sources, owners, and destinations are inventoried.
- [ ] Every producer has a dedicated identity and managed credentials.
- [ ] Publish permissions are restricted by topic/queue and event type.
- [ ] Producers lack subscribe, administer, or destination-creation permissions unless required.
- [ ] Broker endpoints are allowlisted and connections use TLS.
- [ ] Certificates and tokens are verified, with expiry and rotation configured.
- [ ] Data sources and business permissions are verified prior to publishing.
- [ ] Event type, tenant, and source identity are not blindly taken from input.
- [ ] Schema, version, fields, types, and payload size are validated.
- [ ] Payloads do not contain secrets or unnecessary sensitive data.
- [ ] Event IDs and idempotency are designed for retries.
- [ ] Retries, timeouts, backoff, and backpressure are bounded.
- [ ] Rate limits apply per producer, tenant, and event type.
- [ ] Destinations and routing keys are controlled.
- [ ] Cross-tenant publishing is prevented and tested.
- [ ] Transactions/outbox are used where consistency is required.
- [ ] Client libraries, serializers, and artifacts are kept up to date.
- [ ] Logs do not contain plaintext payloads or credentials.
- [ ] Audits link producer, principal, destination, and event ID.
- [ ] Alerts exist for anomalous volume, destinations, schemas, and principals.
- [ ] Playbooks exist to revoke credentials, halt producers, and reconcile downstream state.
- [ ] Contract tests and integration tests run in a broker test environment.

## 28. Expected deliverables

A message producer review should produce:

1. **Producer inventory:** workload, owner, source, identity, environment, and destination.
2. **Publish data-flow map:** trigger sources, validation, event construction, broker client, and broker.
3. **Destination permission matrix:** principal, topic/queue, action, event type, and conditions.
4. **Event contract catalog:** schema, version, required fields, semantics, and compatibility.
5. **Source authorization policy:** actor, tenant, object ownership, and event creation conditions.
6. **Credential register:** secret references, certificates, expiry, rotation, and revocation.
7. **Network/TLS standard:** broker endpoints, egress allowlists, certificate validation, and proxy paths.
8. **Payload data policy:** classification, minimization, encryption, and retention.
9. **Reliability policy:** event ID, retry budget, timeout, backpressure, and outbox strategy.
10. **Rate and quota profile:** message rate, batch size, payload size, and alert thresholds.
11. **Audit and monitoring plan:** publish events, principals, destinations, volume, and anomalies.
12. **Test evidence:** test principals, destinations, schemas, event IDs, request IDs, and outcomes.
13. **Incident playbook:** credential revocation, producer containment, downstream impact, and reconciliation.
14. **Exception register:** wildcard permissions, legacy producers, schema exceptions, and remediation deadlines.

Deliverables must link producers to data sources, identities, destinations, event contracts, and owners. When adding a new producer or changing a topic, teams can determine who is allowed to emit which event types, what data is sent, which network path is used, and what evidence is needed for verification.

The message producer is the starting point for many automated processing flows. When emission sources are authenticated, publish rights are scoped, payloads follow schemas and data policies, credentials are managed, retries are controlled, and publishing behavior is monitored, organizations can reduce the risks of event spoofing, data leakage, and abuse of integration systems.
