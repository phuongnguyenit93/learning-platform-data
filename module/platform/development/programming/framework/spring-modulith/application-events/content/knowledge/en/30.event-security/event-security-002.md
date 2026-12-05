# Hiding Personal Information in Application Events

Application events help modules exchange information without directly calling each other's services. However, an event can be received by multiple listeners, serialized into the Event Publication Registry, forwarded to a message broker, stored in queues, written to dead-letter queues, or appear in logs and traces. If the payload contains an email, phone number, address, or identifying information, that data can spread across many systems and persist longer than expected.

**Hiding personal information** in event flows starts with publishing only the data genuinely needed for processing. When a consumer needs to identify a customer, the event can carry a pseudonymous reference scoped to each integration. When a consumer needs contact data, it can retrieve it via an authorized API instead of receiving copies of personal data in every message. In Spring Modulith, apply this principle right when designing events, before they are serialized or externalized.

## 1. Why Can Application Events Expose Personal Information?

An event published once can travel through many places:

1. The publisher creates the event in a business transaction.
2. Spring Modulith records the publication for listeners; a persistent Event Publication Registry may store the serialized payload.
3. Internal listeners receive the event and may log it or emit other events.
4. Events marked for externalization may be sent to Kafka, RabbitMQ, or integration systems.
5. The broker stores messages in queues/topics, replicas, dead-letter queues, or backups.
6. Consumers may write messages to logs, traces, analytics stores, or other systems.

If an event contains `fullName`, `email`, `phoneNumber`, and `address`, every component authorized to read the payload can access those fields. Protecting only the source API or database is insufficient if the data has already been copied to the publication registry, broker, logs, and downstream systems.

```mermaid
flowchart TD
    A[Business module] --> B[Application event]
    B --> C[Event Publication Registry]
    B --> D[Internal listener]
    B --> E[Externalization adapter]
    E --> F[Broker / queue / dead-letter]
    F --> G[External consumer]
    C --> H[Publication storage database]
    D --> I[Log / trace]
    G --> J[Read model / log / backup]
```

Each branch has its own access control, retention, and data deletion policies. Therefore, the most effective approach is to reduce personal information directly in the event contract; downstream protection layers will then have less sensitive data to manage.

## 2. Identifying Personal Data in Events

Personal information is not limited to names or ID numbers. A data field can identify someone directly or become identifying data when combined with other fields.

| Data Category | Examples | How to Evaluate |
| --- | --- | --- |
| Direct identifiers | Full name, email, phone number, government ID | Avoid placing in events if consumers do not need the raw value |
| Address and location | Home address, exact coordinates, workplace | Share only the level of granularity required for processing |
| Account identifiers | Username, customer number, account ID | Can be linked to an individual; requires authorization and scoping |
| Financial data | Account number, card details, transactions | Never emit credentials or full payment details |
| Context-sensitive data | Health, biometrics, family details, or other private data | Process only with a clear purpose and explicit access control |
| Combinable data | Date of birth, small geographic area, job title, transaction timestamp | Multiple low-sensitivity fields can combine to identify a person |
| Free-form text | Customer notes, support content, incident descriptions | May contain unexpected personal data; do not put verbatim in shared events |

A UUID `customerId` is not necessarily anonymous data. If the system can look up that UUID to resolve a customer, it remains a linkable pseudonymous identifier. Classify fields by actual linkability and access rights, not merely by whether the value looks human-readable.

## 3. Start with Data Minimization

Before choosing masking or encryption techniques, ask what the consumer needs to know to fulfill its responsibility. An event should carry information about the business occurrence that happened, not the subject's entire profile.

For example, an analytics consumer may only need to know that a customer profile changed and which attribute group changed. It typically does not need the customer's email, phone number, address, or date of birth.

**Payload to avoid:**

```json
{
  "eventType": "CustomerProfileChanged",
  "customerId": "C-1042",
  "fullName": "Nguyen Van A",
  "email": "customer@example.com",
  "phoneNumber": "+84901234567",
  "dateOfBirth": "1992-04-17",
  "homeAddress": "12 Example Street, Ho Chi Minh City",
  "changedAt": "2026-11-25T09:30:00Z"
}
```

**More minimal payload:**

```json
{
  "eventId": "8b2f8c2a-efb0-4e89-9f2b-6d4b3f8b2c10",
  "eventType": "CustomerProfileChanged",
  "schemaVersion": 1,
  "customerReference": "cust-ref-7Q4M",
  "changedAttributes": ["EMAIL"],
  "occurredAt": "2026-11-25T09:30:00Z"
}
```

The second example does not contain the new email. The consumer knows the email attribute changed and can take the next step via a controlled API if it genuinely needs the new value. `customerReference` may still be pseudonymous personal data if a mapping system exists; protect it as a linkable identifier.

### Define Purpose and Recipients

For each field in an event, document:

- Which consumer needs this field?
- What action does the consumer perform with this field?
- Can the field be replaced by a status, category, flag, or reference?
- Is the field sent to all consumers on the exchange/topic or only a specific consumer?
- How long must the data persist in the registry, broker, logs, and backups?

If no specific consumer and purpose can be identified, do not include that field in a shared event contract.

## 4. Distinguish Internal Events from Integration Events

Internal events and events published to external systems have different recipient scopes. A module may need to process contact data to complete a business workflow, while analytics consumers or external partners do not need to receive that data.

| Event Type | Data to Carry | Scope |
| --- | --- | --- |
| Internal event | Minimal fields needed by internal listeners responsible for handling it | Within the designed application context/module boundaries |
| Integration event | Public contract with minimized data and a stable schema | Broker or external systems |
| Notification event | Reference to recipient and notification type; contact data retrieved with access controls when needed | Authorized notification service |

Do not treat module boundaries as absolute security boundaries. Listeners within the same application can still log, store, or forward events. If an internal event contains personal data, restrict listeners, avoid direct externalization, and govern every downstream processing branch.

One design pattern is using a minimal internal event to signal changes, then producing a separate integration event for external consumers. Do not reuse a DTO packed with full personal information for every kind of listener merely because it already exists.

## 5. Choosing the Appropriate Hiding Technique

No single technique fits every situation. Choose based on whether the consumer needs the original value, needs deterministic matching, or only needs to distinguish entities.

| Technique | What the Consumer Sees | Suitable When | Limitations |
| --- | --- | --- | --- |
| Field removal | Does not receive that data | Consumer does not need the value | Best protection when the field has no purpose |
| Pseudonymous reference | Substitute code such as `customerReference` | Need to correlate events for the same subject within an allowed scope | Still linkable back to an individual if a mapping table exists |
| Tokenization | Token replacing the original value | An authorized service can exchange the token for the original data | Requires protecting the token vault and restricting detokenize permissions |
| Masking | Partial value, e.g., `***@example.com` | Operational UI needs limited recognition | Unsuitable as payload protection if consumers might still need the original value |
| HMAC/pseudonymous digest | Deterministic value not directly reversible | Need to match the same value across events without publishing the original | Enables correlation across occurrences; HMAC secret must be protected |
| Encryption | Ciphertext decryptable with a key | An authorized consumer must recover the original value | Key holders can still read it; encryption does not replace data minimization |

Prefer removing fields or replacing them with statuses/references. Use transformation techniques only when there is a specific business requirement.

## 6. Pseudonymous References and Tokenization

Instead of putting an email or phone number into an event, the publisher can provide a random reference managed by the service that owns customer data. For example, `customerReference` can be a token meaningful only within a specific integration.

A token mapping table might look like:

```text
integration_name | customer_reference | customer_id
-----------------+--------------------+------------
shipping         | ship-7Q4M          | 9d...
analytics        | ana-3P8X           | 9d...
```

Per-consumer tokens reduce the ability of two systems to correlate data about the same person without proper authorization. The data-owning service holds the mapping table and only permits detokenization through an authenticated, authorized, and audited API.

Do not place the mapping table on the broker or share it alongside events. Do not grant consumers arbitrary token-lookup permissions if they only need to count, group, or update projections. If a consumer only needs to distinguish events for a customer within its own system, issue a dedicated reference rather than an organization-wide internal ID.

A random token does not automatically render data anonymous. Whenever a service or authorized party can link the token back to a customer profile, the data remains pseudonymous and must be protected under the corresponding policy.

## 7. Hashing, HMAC, and Guessing Risks

Do not use `SHA-256(email)` or `SHA-256(phoneNumber)` as a default anonymization technique. Emails and phone numbers have relatively predictable value spaces. Someone with a candidate list can compute hashes in bulk and compare them to deduce original values.

If you need a deterministic code for matching without publishing the raw data, consider HMAC with a secret key:

```java
byte[] digest = hmacSha256(
        secretKey,
        normalizeEmail(email).getBytes(StandardCharsets.UTF_8)
);
String reference = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(digest);
```

This is illustrative pseudocode; `hmacSha256`, key management, and email normalization must be implemented using proper cryptographic libraries. The secret key must reside in a secret manager or KMS, never in source code or payloads.

HMAC still produces a deterministic value: two events with the same normalized email will produce the same digest under the same key scope. Thus, it allows event correlation. Use separate keys per integration or purpose when cross-correlation must be reduced. Key rotation also requires planning because new digests will differ from old ones.

Do not use HMAC in place of tokenization when the system needs to recover the email or phone number. HMAC is a one-way function; if original data must be retrieved, use a controlled token vault or encryption.

## 8. Masking Is Only a Presentation Layer

Masking typically obscures part of a value so operators have limited recognition, such as `n***@example.com` or `******4567`. Distinguish UI masking from reducing data inside events.

If a message carries the full email while the dashboard displays only the masked email, the payload still contains the original data. Consumers, broker administrators, or anyone with access to the publication database can still read the full email.

Generate masked values only when there is a clear operational purpose. If contact data is not needed, drop the field entirely. If partial display is needed, generate the masked value before writing to logs or views and ensure the original is not placed into other metadata.

Do not use masked strings like `***` as identifier keys or for matching. Many original values can produce the same masked string.

## 9. Encrypting Sensitive Fields When Truly Required

In some flows, consumers are permitted to handle raw values, yet only a specific set of services should have decryption rights. Field-level encryption or envelope encryption can be used to restrict who can read the data.

Core principles:

- Use modern authenticated encryption algorithms such as AES-GCM or mechanisms provided by a KMS platform.
- Use a unique nonce/IV as required by the algorithm; never reuse a nonce with the same key.
- Store ciphertext alongside necessary metadata such as key ID and format version, never the secret key in the event.
- Manage keys in a KMS/secret manager, separate decryption permissions, and audit key usage operations.
- Plan for key rotation, revocation, and handling legacy payloads.
- Avoid decrypting in consumers that only need references or statuses.

Encryption does not shrink payloads and does not remove personal data from the system. Ciphertext may still be considered data requiring protection, especially while the organization retains the decryption key. If every consumer is granted the same key, the benefit of field-level authorization diminishes significantly.

Do not invent cryptographic algorithms or treat Base64 as encryption. If payloads need protection at the broker layer, combine TLS in transit with encryption-at-rest as supported by the broker; if specific fields must be restricted to certain consumers, consider field-level encryption with separately managed keys.

## 10. Designing Integration Events Without PII

An integration event can use reference identifiers, a list of changed attributes, and technical metadata without direct contact information.

```java
import java.time.Instant;
import java.util.Set;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("customers.events::customer.profile-changed")
public record CustomerProfileChanged(
        UUID eventId,
        String customerReference,
        Set<CustomerAttribute> changedAttributes,
        Instant occurredAt,
        int schemaVersion
) {}

enum CustomerAttribute {
    EMAIL,
    PHONE,
    PREFERRED_LANGUAGE
}
```

This event notifies that certain attributes changed without carrying the new email or phone number value. `customerReference` is issued for the corresponding integration. `eventId` identifies the event publication; `schemaVersion` helps consumers manage contract evolution.

The publisher emits the event within the business transaction:

```java
@Transactional
public void updateContact(UUID customerId, ContactChange change) {
    customerProfile.updateContact(change);

    events.publishEvent(new CustomerProfileChanged(
            UUID.randomUUID(),
            customerReferences.forIntegration("analytics", customerId),
            Set.of(CustomerAttribute.EMAIL),
            Instant.now(),
            1
    ));
}
```

The `customerProfile`, `customerReferences`, and `events` services are simplified to focus on the event contract. In real implementations, create references only for consumers that need them; do not issue a single shared token across all systems if doing so enables unintended cross-system correlation.

The analytics consumer can update its projection using `customerReference` and `changedAttributes`. If a notification service needs the new email, it calls the customer profile API using an authorized service identity and retrieves only the required field. That retrieval must be audited and may be restricted by purpose.

## 11. Preventing PII Leakage via Metadata and Logs

Even when the JSON body is minimized, personal information can still surface elsewhere:

- Routing keys or queue names constructed from emails, phone numbers, or customer names.
- Message headers containing `customer-email`, `phone`, or addresses.
- `correlationId` derived from phone numbers or lookable customer identifiers.
- Logs calling `event.toString()` and printing the entire record.
- Exception messages containing payloads or request data.
- Trace span attributes, baggage, or metric labels containing PII.
- Dashboards, dead-letter viewers, and debugging tools storing message copies.

Use random technical IDs for `eventId` and `correlationId`. Routing keys should describe the event type or bounded context, such as `customer.profile-changed`, rather than containing personal data. Headers should only carry controlled metadata for routing, versioning, or tracing.

Appropriate logging example:

```java
log.info(
        "Published customer profile event: eventId={}, customerRef={}, attributes={}",
        event.eventId(),
        event.customerReference(),
        event.changedAttributes()
);
```

Do not log emails, phone numbers, addresses, or full payloads. Also inspect logs from serializers, message converters, and exception handlers, since libraries may print message contents when deserialization or publishing fails.

## 12. Event Publication Registry, Brokers, and Dead-Letter Queues

When using a persistent Event Publication Registry, event payloads can be serialized and stored in the database to recover incomplete publications. Therefore, if an event contains personal data, the registry is also a storage location that requires protection and retention policies.

When externalized via a broker, messages may exist in:

- Queues/topics awaiting consumers.
- Retry queues or delayed queues.
- Dead-letter queues when consumers reject messages or TTL expires.
- Broker replication, snapshots, and backups.
- Consumer inboxes, outboxes, or read models.
- Producer/consumer logs and traces.

Do not assume that once a message leaves the main queue, the data has been completely deleted. Define retention policies for each location, including replicas and backups. Dead-letter queues are often kept longer for investigation; if payloads contain PII, DLQ access rights and retention periods must be tightly controlled.

The Event Publication Registry tracks event delivery, not customer profile archives. Store only the fields needed to retry listeners. If a listener genuinely needs personal values to complete business logic, separately evaluate access scope and retention duration for that publication.

## 13. Retention, Replay, and Data Deletion Requests

Events may be retained longer than source records due to broker, event store, or audit system retention. If an event directly carries an email or address, deleting the customer profile in the primary database does not automatically purge copies in the registry, broker, DLQ, logs, and backups.

A data-minimized design handles lifecycle requirements much better:

1. Events store pseudonymous identifiers and minimal business details.
2. Profiles holding contact details remain in the data-owning service.
3. Consumers fetch raw data via authorized APIs when needed.
4. When source data reaches end of retention or must be deleted under policy, the owning service handles the profile and token mapping table.
5. Remaining historical events contain no copies of email/address; however, pseudonymous references still need linkability evaluation.

If payloads must contain personal data, establish procedures to delete or render it unrecoverable across all applicable locations according to retention policies and each system's technical capabilities. Crypto-shredding can be considered when data is encrypted with revocable dedicated keys, but backups, key copies, and remaining metadata must be assessed. You cannot claim data is anonymous solely because one mapping table was deleted if other linkage paths remain.

For event sourcing or systems requiring immutable histories, separate identifying data from immutable events from the start. Events store reference IDs and business facts; personal profiles are managed in a separate store that can be updated or deleted per policy. Specific legal requirements depend on jurisdiction and data categories, so coordinate with privacy/legal teams to establish retention and deletion handling.

## 14. Least-Privilege Access Control

Hiding data in payloads must go hand-in-hand with controlling who can read and process messages.

- Create dedicated broker accounts for producers and each consumer group.
- Grant publish permissions only to necessary exchanges/topics.
- Grant consume permissions only from queues/topics the service needs.
- Separate DLQ, backup, and message browser read permissions from normal consumer execution permissions.
- Use TLS for connections and authenticate service identities.
- Protect the Event Publication Registry database and token mapping tables.
- Audit raw data reads, detokenization, and decryption operations.
- Do not share credentials across environments or unrelated applications.

If a consumer only needs `customerReference` and changed attributes, it does not need access to an API returning the entire customer profile. Design narrow, purpose-built APIs—for instance, returning only notification language or the active shipping address for a specific order.

## 15. Testing Contracts for Absence of Personal Information

Security testing must verify that data does not appear unexpectedly in payloads, metadata, and logs. Tests can be structured across multiple layers:

| Test | What to Verify |
| --- | --- |
| Contract test | Integration events contain only approved fields |
| Serialization test | JSON/byte payloads contain no email, phone, address, or prohibited fields |
| Mapping test | Publishers do not copy entire personal entities/DTOs into events |
| Header/routing test | Routing keys and headers contain no identifying data |
| Logging test | Logs and exceptions do not print payloads or personal values |
| Authorization test | Consumers only have permissions for required destinations and APIs |
| Registry/broker test | Payloads persisted in the registry, queues, and DLQs comply with data policies |
| Retention test | Expired publications/messages are cleaned up per configuration |
| Replay test | Older events can be processed without restoring removed PII |
| Token test | Unauthorized consumers cannot reverse tokens to original profiles |

A contract test can serialize an event and assert that sensitive fields do not appear:

```java
@Test
void integrationEventDoesNotExposeContactDetails() throws Exception {
    CustomerProfileChanged event = new CustomerProfileChanged(
            UUID.randomUUID(),
            "cust-ref-7Q4M",
            Set.of(CustomerAttribute.EMAIL),
            Instant.parse("2026-11-25T09:30:00Z"),
            1
    );

    String payload = objectMapper.writeValueAsString(event);

    assertThat(payload).doesNotContain("emailAddress");
    assertThat(payload).doesNotContain("phoneNumber");
    assertThat(payload).doesNotContain("homeAddress");
    assertThat(payload).doesNotContain("customer@example.com");
}
```

This is an illustrative example. Real tests should check against a forbidden-field list derived from data classification and validate published schemas. Checking a few strings does not prove a payload is completely free of personal data; combine contract and mapping reviews with automated tests.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sending the full customer entity in an event | All listeners and brokers can receive more data than necessary | Create minimal integration DTOs |
| Masking only on the dashboard | Original payload remains in the registry, broker, and logs | Remove or transform data before serialization |
| Using SHA-256(email) as an anonymous code | Can be brute-forced using common email lists | Use random tokens or HMAC with a protected key when matching is needed |
| Sharing one customer ID across all partners | Enables cross-system data linkage | Issue per-integration or per-purpose tokens |
| Letting every consumer access the profile API | Expands PII read access beyond necessity | Narrow APIs and purpose-based authorization |
| Putting emails in routing keys/headers | Exposes data via broker management UIs and logs | Use event-type routing keys and technical metadata |
| Writing `event.toString()` to logs | Records can print all personal fields | Log an allowlist of safe fields |
| Protecting only the source database | PII remains in the registry, DLQs, backups, and traces | Map all copies and enforce retention |
| Encrypting while distributing keys to all consumers | Every consumer can still read the original data | Scope key permissions and decrypt only in required services |
| Treating tokens as anonymous data | Tokens can still be linked back to individuals | Classify as pseudonymous data and protect accordingly |
| Deleting profiles while keeping PII events indefinitely | Personal copies remain in event history | Separate profiles from events and establish retention/deletion workflows |

## 17. Module Implementation Workflow

When designing events that may involve personal information, follow this order:

1. List data fields and classify personal data, sensitive data, and linkable identifiers.
2. Identify the purpose, consumers, and fields genuinely required by each consumer.
3. Remove unneeded fields; prefer statuses, attribute groups, or references over raw values.
4. Separate internal events from integration events if the two consumer groups need different data.
5. If object correlation is needed, issue integration-scoped tokens/references and protect the mapping table.
6. Use masking, HMAC, or encryption only when specifically required and with full awareness of their limitations.
7. Inspect payloads, serializers, headers, routing keys, logs, traces, and exceptions before externalizing.
8. Protect the Event Publication Registry, brokers, queues, DLQs, backups, and APIs serving original data.
9. Define retention, replay, and deletion-request workflows across all copies.
10. Write contract tests, serialization tests, logging tests, and authorization tests for the event flow.

Hiding personal information in application events works best when unnecessary data is never placed into the payload in the first place. When events carry only minimal business information, controlled pseudonymous references, and consumers fetch original data via authorized APIs when truly necessary, Spring Modulith can maintain asynchronous communication while significantly reducing the risk of personal data spreading across listeners, the publication registry, brokers, and downstream systems.
