# Sensitive Data in Events

An application event is a data contract passed from a publishing module to interested listeners. When an event contains personal information, financial data, authentication secrets, or restricted business information, the payload can become a leakage vector across listeners, the Event Publication Registry, logs, brokers, dead-letter queues, backups, and observability tools.

In Spring Modulith, events help modules communicate through explicit contracts and reduce coupling to each other's implementations. However, module boundaries are not automatically security boundaries. Every consumer that can receive an event must be treated as a party capable of accessing the data in the payload. Secure design starts with putting only necessary data into the event, then controlling how that data is stored, transmitted, read, logged, retried, and deleted.

## 1. Why Does an Event Payload Need Protection?

An event can pass through many components during its lifecycle:

1. A use case creates the event in the source module.
2. Spring dispatches the event to internal listeners.
3. The Event Publication Registry stores the publication state; the storage adapter may serialize the event content.
4. An externalization adapter may convert the event into a message sent to a broker.
5. Consumers, retry handlers, and dead-letter queues may retain the message for a long time.
6. Logs, traces, metrics, dashboards, and backups may persist part of the data.

Therefore, a sensitive field added to an event may appear in more places than expected. Deleting that field from the source business table does not automatically remove copies in the publication store, broker retention, DLQ, logs, or backups.

```mermaid
flowchart TD
    A[Source module creates event] --> B[Spring application event]
    B --> C[Internal listener]
    B --> D[Event Publication Registry]
    B --> E[Externalization adapter]
    E --> F[Message broker]
    F --> G[Consumer]
    F --> H[Retry / DLQ]
    C --> I[Log / Trace]
    D --> J[Database / Backup]
    E --> I
    G --> I
    H --> J
```

The diagram shows the places to examine in a threat model. Not every application uses all of these components; inventory the exact adapters, brokers, log pipelines, and retention policies currently deployed.

## 2. Classify Data Before Designing Events

Before creating an event, identify the data category and the impact if unauthorized parties read the payload. A simple classification:

| Category | Examples | Typically Appropriate Handling |
| --- | --- | --- |
| Public | Event type code, public status, publication timestamp | May be passed in the event if needed by consumers. |
| Internal | Order ID, workflow status, aggregated quantities | Share only with modules/consumers that have a clear purpose. |
| Confidential | Contact information, shipping address, contract price, customer data | Minimize; restrict consumers; consider field encryption or protected references. |
| Highly Sensitive / Secret | Passwords, access tokens, refresh tokens, private keys, CVV, authentication data | Do not put in events; use dedicated secret flows if the business genuinely requires it. |

Classification must be context-dependent. A customer code may not be sensitive on its own but can identify an individual when combined with other data. An order amount may be internal data in one system but confidential information in a contracting workflow.

Do not include authentication data such as passwords, session cookies, bearer tokens, API keys, private keys, or recovery codes in events. Consumers do not need to hold user login credentials to perform business logic. If you need to know who initiated an operation, pass an appropriate actor ID or service identity, not credentials.

## 3. Minimize Data in Events

The most important principle is to publish only the fields required for the consumer's purpose. Do not copy an entire entity or whole request into an event merely for convenience.

Unsafe example:

```java
public record OrderPlaced(
        UUID orderId,
        String customerName,
        String email,
        String phone,
        String fullAddress,
        String accessToken,
        String cardNumber,
        String cvv,
        BigDecimal totalAmount
) {}
```

This event bundles identifying, contact, payment, and authentication secret data into a single payload. Many listeners might only need `orderId` and order status, yet are granted access to read every field.

A more minimal event:

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerReference,
        BigDecimal totalAmount,
        String currency,
        Instant occurredAt,
        int schemaVersion
) {}
```

The event above does not contain email, phone number, address, card details, or credentials. `customerReference` may still be personal data if the system can link it to a person; apply corresponding access controls and retention. A pseudonymous reference does not automatically make data anonymous.

When designing a payload, ask for each field:

- Which listener genuinely needs this field?
- Can it be replaced with a reference ID or aggregated data?
- Can the consumer fetch the data via an access-controlled API when needed?
- Does this field need to be retained during retries, replays, or rebuilds?
- If the payload appears in logs or a DLQ, what is the impact?

Do not use events as a full replica of the database. An event describes a business occurrence or purposeful snapshot, not an aggregate dump.

## 4. Choosing Between a Snapshot and a Data Reference

There are two common ways for consumers to access data that should not be published directly in an event.

| Approach | Description | Considerations |
| --- | --- | --- |
| Snapshot event (minimal) | Contains only the non-sensitive business values a consumer needs at the time of occurrence. | Preserves meaning as of the event time; requires schema and freshness management. |
| Reference event | Contains an ID or opaque reference; the consumer calls an authenticated internal API to retrieve the permitted subset of data. | Smaller payload and access can be controlled at the API; consumer depends on query availability and data may have changed. |

Example of a reference-only event:

```java
public record ShipmentRequested(
        UUID eventId,
        UUID orderId,
        UUID deliveryProfileReference,
        Instant requestedAt
) {}
```

The shipping consumer uses its own service identity to call an API to retrieve the necessary delivery information. The API must authenticate the consumer, verify purpose-based authorization, and record appropriate audit logs. Do not treat knowing `deliveryProfileReference` as sufficient authorization to access the data.

If the consumer needs the exact address at the time the shipment was created, the API must provide an appropriate snapshot/version or the event must carry an approved minimal snapshot. If only querying current state, the data may have changed since the event was published. This is a business semantics decision, not just a security choice.

## 5. Pseudonymization, Tokenization, and Hashing

Replacing names, emails, or account numbers with reference codes can reduce data exposure, though the techniques must be distinguished:

- **Pseudonymization:** replacing a direct identifier with another code; still linkable if a mapping table or key exists.
- **Tokenization:** replacing sensitive data with a token managed by a service/token vault; unauthorized consumers cannot derive the original value.
- **Hashing:** producing a one-way digest. For data with a small value space like phone numbers or emails, unkeyed hashes can be brute-forced using dictionaries.
- **HMAC:** using a secret key to produce a deterministic verification code; suitable when correlation is needed without publishing the original value, though key management and rotation remain critical.

Do not simply hash an email or phone number with SHA-256 and treat it as anonymous data. An attacker can test common values and compare hashes. If a stable code is needed to correlate events, use a random internal ID or HMAC with a securely managed key, while still classifying that code as linkable data.

## 6. Encrypting Sensitive Data When It Cannot Be Removed

If a consumer genuinely needs a sensitive field in the payload, consider encrypting it at the application layer before the event leaves the data-owning module. Transport encryption and disk encryption are still necessary, but they do not replace payload field protection.

### Layered Encryption

| Layer | Protects | Limitations |
| --- | --- | --- |
| TLS in transit | Protects messages on the wire between the application, broker, and consumers. | Authorized brokers or consumers still read the payload after transport decryption. |
| Encryption at rest | Protects data on disk, databases, broker storage, and backups as configured. | Components with normal data-read permissions can still access plaintext. |
| Field-level / application-level encryption | Encrypts specific sensitive fields before event serialization. | Requires key management, decryption permissions, versioning, and rotation procedures. |

For field-level encryption, use modern authenticated encryption algorithms such as AES-GCM or an envelope encryption mechanism supported by a KMS platform. Do not invent custom algorithms, and do not hardcode keys in source code, configuration files, or events.

Example envelope in a payload:

```java
public record EncryptedField(
        String algorithm,
        String keyId,
        String nonce,
        String ciphertext,
        String authenticationTag
) {}

public record CustomerContactUpdated(
        UUID eventId,
        UUID customerReference,
        EncryptedField encryptedContact,
        Instant occurredAt
) {}
```

This is an illustrative structure. Actual encryption APIs must use vetted cryptographic libraries, generate nonces properly, and ensure nonces are never reused with the same key as required by the algorithm. `keyId` is only an identifier to look up the key in KMS; it contains no key material.

### Key Management

- Store keys in a controlled KMS/HSM or secret manager; do not store them alongside the ciphertext.
- Grant decryption permissions only to consumers with a legitimate purpose.
- Use key versions to support key rotation and reading older messages for the required duration.
- Have procedures for revocation, rotation, and compromise response.
- Do not log plaintext, keys, sensitive nonces, or decrypted contents.
- Define key retention durations aligned with message retention and data recovery requirements.

If multiple consumers need different fields, encrypting the entire payload with a single shared key may grant overly broad access. Consider encrypting individual fields or publishing dedicated events per consumer group so decryption privileges closely match purpose.

## 7. Controlling Listener and Consumer Access

Every listener that receives an event can read its payload. Simply registering a listener in a module is not data access control. It must be clear which modules/consumers are allowed to receive which event types and why.

For internal events:

- Place event contracts in an API package that consumers are permitted to use.
- Create listeners only in modules with corresponding business responsibilities.
- Do not broadcast events containing sensitive fields application-wide if only one consumer needs those fields.
- Use dedicated events or permission-enforced reference APIs if consumers have different privileges.
- Do not treat `@ApplicationModuleListener` as an authorization mechanism; the annotation describes how events and transactions are delivered, not who is permitted to read each field.

For external brokers:

- Use TLS and client authentication according to mechanisms supported by the broker.
- Grant least-privilege ACLs by topic, consumer group, producer, and read/write operations.
- Separate topics by data classification level when needed; do not let general consumers read confidential topics.
- Separate service accounts per application or workload; do not share administrative credentials.
- Control who can view messages, read DLQs, replay, or export data.
- Verify permissions at the consumer/API; do not rely on topic names or routing keys as proof of authorization.

A web request's thread-local security context does not automatically become a trusted identity in an asynchronous listener. If you need to know the actor or tenant that initiated an event, pass the authenticated actor/tenant reference as minimal business metadata. Do not pass bearer tokens or session tokens so a listener can "inherit" user privileges. Consumers should use a service identity and enforce permissions according to their own policies.

## 8. Event Publication Registry and Persisted Data

The Event Publication Registry tracks publications to transactional listeners and stores completion status so incomplete publications can be detected. When using a persistence adapter, verify exactly what data is serialized and stored, retention duration, database access permissions, backups, and data cleanup procedures.

With a JDBC publication registry, serialized event data may be stored alongside publication metadata in the database. Consequently, a sensitive field in an event can remain in the publication store even after listeners finish or while the application is retrying. Do not assume the registry only stores event IDs and statuses.

Principles:

- Keep event payloads minimal before they enter the registry.
- Protect the registry database with dedicated access controls, encryption at rest, and backup policies.
- Configure retention/cleanup aligned with retry capabilities and audit requirements.
- Do not directly query or update internal tables to extract plaintext or force publication completion.
- Use public APIs and persistence mechanisms supported by your Spring Modulith version.
- If sensitive data needs to be deleted or restricted, assess the impact on incomplete publications and recovery workflows beforehand.

The Event Publication Registry is not an indefinite historical event archive. Do not use it as an event store or the sole source for reconstructing all business data.

## 9. Externalization and Broker Adapters

When an event is externalized, data crosses process boundaries and may be retained in brokers, replicas, consumer buffers, retry topics, and DLQs. Example:

```java
@Externalized("customer-contact")
public record CustomerContactChanged(
        UUID eventId,
        UUID customerReference,
        EncryptedField encryptedContact,
        Instant occurredAt
) {}
```

A destination name is merely a routing value per adapter configuration. It does not protect the message on its own. Inspect serializers, header mappings, TLS, broker ACLs, encryption at rest, retention, and consumer authorization.

Before externalizing, determine:

1. Which events are permitted to leave the application?
2. Which fields are permitted to travel over the broker?
3. Which producers may publish and which consumers may subscribe?
4. How long are messages retained in topics, retry queues, and DLQs?
5. Who can read, export, or replay messages?
6. When schemas change or data must be deleted, how are older copies handled?

If an internal event contains sensitive data but an external integration only needs a subset, create a separate integration event with a minimal schema. Do not externalize an entire application event simply because the adapter can serialize it.

## 10. Protecting Logs, Traces, and Metrics

A payload protected in the broker can still leak via logs. Statements like `log.info("Received event: {}", event)` or logging entire requests/exceptions can write emails, addresses, tokens, or financial data into centralized logging systems.

Log minimal metadata instead:

```java
log.info(
        "Processed event type={}, eventId={}, aggregateId={}, consumer={}",
        "OrderPlaced",
        event.eventId(),
        event.orderId(),
        "billing"
);
```

Do not log `event.toString()` if a record contains sensitive fields. Avoid putting payloads into exception messages, tracing baggage, span attributes, or metric labels. Use event IDs, correlation IDs, event types, and consumer names for tracing.

If payload debugging is required, use access-controlled tooling, mask sensitive fields, limit enablement duration, and audit viewers. Do not enable full-payload logging in production as a default diagnostic measure.

A masking policy can redact emails, phone numbers, and addresses when displayed to operators. Log masking does not replace removing unnecessary data from events; it is only an additional risk-reduction layer.

## 11. Retries, DLQ, and Replay

Messages in retry queues or dead-letter queues often persist longer than normally processed messages. A DLQ can accumulate failed payloads, including sensitive data. DLQ access permissions must be as strict as or stricter than the source topic.

Operational requirements:

- Restrict who can read, download, replay, or delete messages in a DLQ.
- Do not copy full payloads into tickets, chat, or investigation logs.
- When displaying errors, mask sensitive data and retain error codes/correlation IDs.
- Set retention for retry/DLQ queues and cleanup procedures according to data policy.
- Replay using stable message IDs so idempotent consumers recognize redeliveries.
- Audit who requested a replay, the reason, timestamp, and message scope.
- Verify schemas and access permissions before returning old messages to the main flow.

If a consumer no longer has permission to read a sensitive field, do not just stop displaying the field in the UI. Update ACLs, key permissions, and consumer deployments; also review older messages sitting in the broker, DLQ, or backups.

## 12. Retention, Data Deletion, and Privacy

Events can exist in multiple copies: source databases, publication registries, brokers, DLQs, logs, traces, backups, and data lakes. Retention policies must cover all of these locations.

Design principles:

- Avoid putting personal data directly into events when a reference suffices.
- Document the purpose, data owner, and retention duration for each event type.
- Configure retention for registries, brokers, retries, DLQs, logs, and backups.
- Define procedures to handle deletion or processing-restriction requests across all accessible copies.
- For encrypted data, consider cryptographic erasure by revoking/destroying dedicated keys where appropriate; evaluate the impact on other records sharing keys and on storage obligations.
- Do not consider deleting the source record sufficient if events have been externalized or backed up.

Pseudonymization does not mean anonymization. If a reference can be joined to an individual via a mapping table, the data still requires protection. Deleting mapping keys or destroying encryption keys is only appropriate when the system no longer needs to recover the data and after evaluating all copies, key sharing, and retention obligations.

## 13. Safe Versioning and Schema Changes

An event schema is a contract between producers and consumers. When adding a sensitive field, evaluate all existing consumers, serializers, registries, brokers, logs, and replay tools. Do not add a field simply because one new consumer requests it if a dedicated event can be published instead.

Versioning principles:

- Keep event types and schema versions explicit.
- Make changes backward-compatible where possible; do not silently change the meaning of existing fields.
- Do not place secrets in headers or metadata under the assumption that headers are stored less than payloads.
- Define how older consumers handle new fields.
- Test serialization/deserialization and redaction across all adapters.
- When removing a sensitive field, account for older messages still within retention, not just new producer code.

Example versioned event contract:

```java
public record CustomerContactChangedV2(
        UUID eventId,
        UUID customerReference,
        String contactPurpose,
        EncryptedField encryptedContact,
        Instant occurredAt
) {}
```

The class name is illustrative of a new contract version. In practice, choose a versioning strategy suited to your system's serializers and schema registry.

## 14. Testing Event Data Security

Testing should verify both event contents and the places where data is written:

1. Events do not contain passwords, tokens, private keys, CVV, or unnecessary fields.
2. Event contracts contain only classified and consumer-approved fields.
3. Serializers do not accidentally include fields from entities or superclasses.
4. Logs, traces, and exceptions do not contain sensitive plaintext.
5. Consumers cannot read topics or decrypt fields beyond their intended purpose.
6. TLS, broker ACLs, and database access policies are verified in integration tests or security testing environments.
7. Ciphertext can only be decrypted by authorized consumers; keys do not appear in configs/logs/events.
8. Retries and DLQs do not expose payloads through dashboards or tickets.
9. Replays preserve event IDs, maintain full audits, and do not bypass authorization policies.
10. Retention/cleanup processes handle registries, brokers, and DLQs according to defined policies.

Serialization tests can verify field allowlists, and log-capture tests can check for synthetic sensitive strings. Broker and KMS permission tests must run with real identities in an integration environment; mocks do not prove ACLs or key policies are working.

## 15. Checklist Before Publishing Events with Sensitive Data

- [ ] Data is classified and the purpose of each field is identified.
- [ ] Payload contains only the minimal data required by consumers.
- [ ] No passwords, tokens, keys, CVV, or credentials are in the event.
- [ ] References/pseudonyms are protected as linkable data where appropriate.
- [ ] Consumers retrieve additional data via authenticated and authorized APIs.
- [ ] Sensitive fields that must be transmitted are encrypted at the appropriate layer.
- [ ] Keys reside in a KMS/HSM/secret manager with rotation/revocation procedures.
- [ ] Listeners, registries, brokers, DLQs, and logs have least-privilege access.
- [ ] Full events are not logged or placed into traces/metrics.
- [ ] Retention and deletion procedures cover all relevant copies and backups.
- [ ] Schema changes, retries, replays, and rebuilds are evaluated for security.
- [ ] Tests cover serialization, redaction, ACLs, decryption permissions, and log leakage.

Sensitive data in events must be protected throughout its lifecycle, from when the publisher creates the payload until listeners finish, messages expire from retention, and copies are handled. In Spring Modulith, minimal event contracts, properly scoped listeners, and the Event Publication Registry help organize inter-module delivery; the layers of authorization, encryption, retention, and logging determine how well the data is protected. Reduce data at the source, grant access only to necessary consumers, and govern registries, brokers, DLQs, logs, and backups alike so a convenient event never becomes a channel for leaking sensitive information.
