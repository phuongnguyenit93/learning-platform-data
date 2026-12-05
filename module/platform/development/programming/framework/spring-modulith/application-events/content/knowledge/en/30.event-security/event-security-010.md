# Retention and Data Deletion

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events allow modules to exchange business information and support processing recovery on failure. To achieve this, systems often store events in many places: the Event Publication Registry, transactional outboxes, inboxes or deduplication stores, brokers, dead-letter queues, logs, traces, read models, and backups. Each copy has a different purpose, retention period, and deletion mechanism.

**Retention** is the policy defining which data is kept, for how long, where, and when it is deleted or anonymized. **Data deletion** is the process of removing data from places where it is stored or processed, per business, privacy, contractual, and regulatory requirements. Both must be designed together: retain events long enough for reliable delivery and recovery while avoiding storing payloads containing personal data longer than necessary.

A solid policy does more than set a broker TTL. It tracks the data lifecycle from event creation, through publication, transport, and consumers, down to copies in projections, logs, archives, and backups. The policy must also address pending messages, retries, replays, and old events arriving after data has already been deleted.

## 1. Why Do Events Need a Retention Policy?

Events are often viewed as records of what happened. However, events can contain personal details, financial data, shipping addresses, device details, or sensitive business data. A single event can be copied across multiple systems and outlive the original business record.

Reasons for explicit retention:

- **Recovery:** keep publications and messages long enough to retry after outages or restarts.
- **Reconciliation:** retain necessary audit trails to explain business decisions.
- **Replay:** allow rebuilding projections or reprocessing events within a controlled window.
- **Operations:** bound storage growth of brokers, registries, inboxes, logs, and archives.
- **Privacy:** shorten personal data retention and support justified deletion requests.
- **Security:** reduce the volume of data exposed if a store or account is compromised.

Retaining data indefinitely increases storage costs, attack surface, and incident blast radius. Deleting too early can break retry, investigation, or rebuild capabilities. Therefore, retention periods must derive from the specific purpose and risk profile of each data category.

## 2. Classify Data Before Setting Retention Periods

Not everything associated with an event carries the same sensitivity or retention requirement. Classify payloads, metadata, processing states, and telemetry separately.

| Data Category | Examples | Retention Considerations |
|---|---|---|
| Business payload | Name, address, amount, order contents | Retain only as long as needed for the defined purpose |
| Event metadata | `eventId`, `eventType`, `occurredAt`, `schemaVersion` | May be retained longer than payloads if non-identifying |
| Publication state | Listener, completed/incomplete status, timestamps | Retain per retry, operational, and audit needs |
| Outbox/inbox | Message ID, send/receive status, attempts | Retain across the retry/replay horizon and reconciliation window |
| Broker message | Body, headers, routing metadata | Depends on queue/topic retention, TTL, and DLQ policy |
| Logs and traces | Exceptions, correlation IDs, span attributes | Bound duration, contents, and access rights |
| Projections/caches | Copies serving queries | Must support updates and deletions matching the source |
| Backups/archives | Database or event store copies | Have expiration schedules and workflows for deletion requests |

Classification must also distinguish data that directly identifies a person, data linkable via another key, and truly anonymous data. A random identifier is not automatically anonymous if a mapping table back to the subject still exists.

Maintain a data inventory per event type: producer, consumers, published fields, storage locations, purpose, owner, retention duration, and deletion method. This serves as the foundation for impact analysis during schema changes or data deletion requests.

## 3. Data Minimization at Event Design Time

The most effective way to reduce retention burden is to keep unnecessary data out of events. Integration events should contain only fields consumers need for defined use cases.

For example, `OrderConfirmed` can carry `orderId`, `eventId`, `occurredAt`, and aggregated values required by consumers. If a consumer only needs an address to print a shipping label, consider sending a reference to the delivery profile or an appropriately scoped snapshot instead of embedding the entire customer profile in every event.

Key principles:

- Never put passwords, access tokens, secrets, or credentials into events.
- Never copy entire entities or object graphs into payloads.
- Separate identifying details from business data whenever possible.
- Use controlled references when consumers can fetch required details from the owning module.
- Document purpose and retention for sensitive fields directly in the contract.
- Avoid putting payloads into logs, traces, metric labels, or exception messages.
- Version schemas with an eye toward removing sensitive fields in later versions.

Data minimization does not mean every consumer must call back to the producer for every field. Balance runtime coupling, independent availability, and duplicated data volume. When a snapshot is required for accurate point-in-time processing, restrict the snapshot to genuinely needed data and manage retention across all copies.

## 4. Retention by Data Store

An event can pass through multiple stores with distinct lifecycles. The table below provides a design framework; concrete durations must be set according to SLOs, retry horizons, business needs, and applicable regulations rather than a single universal number.

| Store | Data Retained | Lifecycle End Condition |
|---|---|---|
| Event Publication Registry | Event publications and listener states | Publication completed, recovery window elapsed, and required audit period passed |
| Transactional outbox | Pending events/commands and delivery status | Dispatched/reconciled and operational retention elapsed |
| Consumer inbox/dedup | Message identity and processing status | Retry/replay horizon elapsed and deduplication no longer required |
| Broker queue/topic | Message body, headers, and offsets | Retention expired or consumed per policy |
| Retry queue/DLQ | Failed messages and investigative metadata | Resolved, replayed, or error-retention period expired |
| Logs/traces | Operational events and processing traces | Monitoring/investigation window elapsed |
| Read models/caches | Query-serving copies | Updated, invalidated, or deleted per source |
| Backups/archives | Recovery or archival copies | Backup/archive schedule expired and deletion policies satisfied |

Do not delete a publication simply because it is old. An incomplete publication may signal a failing listener or adapter. Before purging, determine whether the event was processed, whether it can be safely resubmitted, and whether reconciliation obligations remain. Completed publications can be cleaned up per defined retention once no longer operationally needed.

For outboxes, dispatched records are often kept briefly for reconciliation and troubleshooting. For inboxes, deduplication markers must survive at least as long as messages can be redelivered or replayed. If a broker permits very long replays, use a business ledger or more durable idempotency keys rather than relying on short inbox TTLs.

## 5. Deriving Retention Windows from Purpose

Every data category should have a retention window justified by purpose, not an arbitrary config value.

Answer these questions:

1. For which business or legal purpose is the data needed?
2. What is the maximum expected consumer processing delay?
3. How long can retries, DLQs, and replays extend?
4. How much history is needed for incident investigation or reconciliation?
5. Does the payload contain personal data or secrets?
6. Who owns the data and who approves deletion?
7. When deleting the primary record, which copies must be updated or deleted?
8. Do backups expire on their own schedule?
9. Do legal holds or mandatory retention obligations apply?

Inbox retention windows usually correlate with the maximum time a broker can redeliver or an operator can replay. Log retention can be shorter because logs primarily serve monitoring and finite investigation windows. Transaction data may require longer retention under accounting or contractual obligations, yet that does not automatically justify keeping every event payload containing personal data intact for the same duration.

Policies must state the owner, starting trigger for the clock, timezone, expiration action, and exceptions. For example, retention might start when the event is created, when the publication completes, when an account closes, or when the processing purpose ends. Different starting points yield different deletion outcomes.

## 6. Event Publication Registry and Publication Retention

The Spring Modulith Event Publication Registry tracks publications of application events to transactional listeners. Depending on persistence configuration, publication rows may contain or reference the event needed for listener recovery. Consequently, the registry can store business payloads rather than just a status flag.

Design a dedicated lifecycle for the registry:

- Retain incomplete publications for investigation and recovery.
- Monitor publication age, associated listeners, and last failure.
- After publications complete, purge them only after the required operational/audit window elapses.
- Never bulk-delete incomplete publications with an unchecked cleanup job.
- Review whether event data persisted in the registry contains personal information.
- When handling deletion requests, check for remaining publications in the registry and the risk of post-deletion resubmission.

If an event's data was deleted upon request while an old publication can still be resubmitted, deleted data could reappear in consumers. Implement mechanisms to block replaying revoked events or ensure payloads are redacted prior to resubmission, depending on requirements and architecture.

Exact APIs, management endpoints, and cleanup mechanisms depend on your Spring Modulith version and persistence implementation. Inspect your application's actual configuration before choosing a purge approach; never assume the registry automatically purges all completed publications or handles personal data deletion requests on its own.

## 7. Outbox, Inbox, and Deduplication Retention

A transactional outbox holds events or commands to send after the business transaction commits. Unsent outbox records are critical operational state; deleting them can lose messages awaiting delivery. Sent records can be archived or purged once reconciliation and audit windows are satisfied.

An inbox or deduplication store records processed message markers. Deleting markers too soon allows redelivered or replayed messages to trigger side effects a second time. Therefore, inbox retention must cover the retry horizon, broker retention, DLQ retention, and permitted replay window.

Key principles:

- Never purge outbox entries in `PENDING` state or currently claimed by a dispatcher.
- Clean up `SENT` entries only after the defined reconciliation window passes.
- Never delete `PROCESSING` inbox entries while their lease remains active.
- For `COMPLETED` inbox entries, keep markers at least until no valid redelivery path remains.
- If unbounded replay is permitted, consider a long-lived idempotency ledger or separating replays into a new consumer generation.
- Record counts and outcomes for every cleanup batch.

Outbox and inbox cleanup should use small, bounded batches resumable after failures. Avoid single transactions deleting millions of rows that cause long locks, increase replication lag, or disrupt new event processing.

## 8. Broker Retention, Message TTL, and Dead-Letter Queues

Brokers can retain messages under several policies: message expiration, log/segment retention time, queue size limits, message counts, or dead-letter configuration. These concepts differ across RabbitMQ, Kafka, and other transports.

In RabbitMQ, queue/message TTLs and dead-letter topologies govern how long messages survive or move to a DLQ. In Kafka, time- or size-based retention applies to topic segments; consumer offsets and log compaction carry distinct semantics. No single TTL configuration applies universally across brokers.

Determine:

- Are expired messages discarded or dead-lettered?
- How long does the DLQ retain payloads?
- Over what window may operators replay from the DLQ?
- How long can messages accumulate in inactive queues or with stopped consumers?
- Do broker backups/replicas retain copies after messages expire from retention?
- Do headers contain personal information or secrets?

DLQs typically contain failing payloads, which may include sensitive data. Restrict DLQ read access, configure retention, enable encryption, and govern export workflows. Never use a DLQ as an indefinite archive. If failure samples are needed for investigation, store minimized metadata or encrypted payloads in a separately controlled store.

## 9. Cross-Consumer Data Deletion Workflows

A deletion request can affect multiple modules and systems. Producers usually cannot directly delete data inside every consumer's database, cache, or archive. Establish a coordinated workflow across published contracts.

A high-level flow:

~~~mermaid
flowchart TD
    A["Deletion request authenticated"] --> B["Identify subject and data scope"]
    B --> C["Create deletion operation"]
    C --> D["Persist deletion command/event durably"]
    D --> E["Consumer receives request"]
    E --> F["Delete or anonymize local copy"]
    F --> G["Record outcome and version"]
    G --> H["Emit deletion acknowledgement"]
    H --> I["Track all consumers"]
    I --> J["Close request or escalate exceptions"]
~~~

A deletion operation should carry a unique ID, data scope, protected subject or business key, request timestamp, status, and correlation ID. Deletion events should not carry all the personal data being deleted. Transmit only the minimal identifier needed for consumers to locate local copies, paired with access control and origin verification.

Each consumer is responsible for deleting or anonymizing data within its own scope and returning an outcome. The producer or process manager tracks which consumers acknowledged, which are retrying, and which require manual intervention. Publishing a deletion event once does not mean every copy has been deleted.

## 10. Preventing Old Events from Resurrecting Deleted Data

A major risk is deleting data while old events still linger in brokers, DLQs, archives, or the publication registry. If an event is replayed after deletion, consumers may recreate the deleted data.

Anti-resurrection mechanisms are required:

- Store deletion markers or tombstones keyed by subject/business key.
- Attach versions or deletion generations to data and events.
- Consumers check markers before applying older events.
- Reject events with versions lower than the deletion generation.
- Retain markers long enough to cover all possible retries and replays.
- When rebuilding projections, apply deletion markers upfront or in sync with event history.

For example, `CustomerDeleted` creates a tombstone for `customerId` at generation 12. An older `CustomerAddressChanged` carrying generation 11 arriving afterward must be ignored or quarantined. Simply deleting the current row without saving a marker allows old events to recreate the row.

Tombstones are themselves data and require dedicated retention. If event logs can be replayed indefinitely, markers must persist long enough or rebuild processes must consult a durable deletion list. Deleting tombstones too early can undo prior deletion requests.

## 11. Deletion, Anonymization, and Pseudonymization

These three actions have distinct meanings:

| Action | Outcome | Notes |
|---|---|---|
| Deletion | Removes data from storage within a defined scope | Account for copies, indexes, caches, and backups |
| Anonymization | Transforms data so it cannot reasonably be linked back to an individual | No mapping tables or re-identification keys retained |
| Pseudonymization | Replaces direct identifiers with substitute codes | Remains personal data if still linkable |

Hashing an email or encrypting an identifier does not automatically make data anonymous. While the system can still match or decrypt it, that data generally must still be governed as identifiable data.

If the business needs aggregate statistics, apply genuine anonymization or aggregation before deleting identifying data. Evaluate re-identification risks from combining multiple fields such as timestamps, locations, transaction amounts, and small cohorts.

For data retained due to legal obligations or disputes, restrict processing purposes, isolate storage, and apply legal holds under approved procedures. Never report data as deleted if it remains in an active store accessible to users or consumers.

## 12. Cryptographic Erasure and Its Limits

Cryptographic erasure renders data undecryptable by destroying required encryption keys. This helps when data is encrypted with per-subject or per-group keys, yet works only when every ciphertext copy depends on the destroyed key and no recoverable key copies remain.

Verify:

- Were payloads encrypted before storage across all relevant stores?
- Were keys isolated and managed via KMS/HSM?
- Do backups contain key copies or plaintext?
- Do logs, traces, indexes, and caches hold unencrypted data?
- Are keys shared across multiple subjects?
- Do exports or archives exist outside key-management control?

If one encryption key is shared across multiple customers, destroying it impacts every customer sharing that key. If plaintext was already written to logs or backups, destroying the database key does not erase those plaintext copies. Cryptographic erasure must be designed upfront and verified; it is not an automatic retrofit for systems that already stored unencrypted data.

## 13. Backups, Archives, and Post-Deletion Restores

Backups are frequently overlooked in deletion workflows. Data deleted from the primary database can persist in snapshots, offline backups, archives, or disaster-recovery replicas.

Policies must determine:

- Do backups expire automatically with controlled access?
- Are deletion requests applied directly to backups or satisfied via scheduled expiration?
- When restoring an older backup, how are deletion markers and post-backup deletion requests re-applied?
- How is deleted data prevented from re-entering production during restores?
- Which archives must be kept for legal obligations, and who can access them?

A common pattern keeps a deletion ledger or tombstones outside backup snapshots. During a restore, the system re-applies deletions recorded after the snapshot timestamp before exposing restored data to users or consumers. The ledger itself must be protected with appropriate retention so it is not lost alongside old backups.

Never claim total deletion the moment a primary database row is removed if backups remain and policy relies on backup cycle expiration. Report status accurately: deleted from active systems, awaiting backup expiration, or completed per defined procedure.

## 14. Legal Holds and Retention Exceptions

Data may need to be retained for accounting obligations, disputes, audits, or valid legal requests. Legal holds require validation workflows, defined scope, owner, start date, justification, approver, and release criteria.

While a legal hold is active:

- Retain strictly the data within the hold's scope.
- Restrict read and usage rights to the approved purpose.
- Prevent holds from automatically spreading to unrelated events or subjects unnecessarily.
- Audit access operations and hold state transitions minimally.
- Review periodically and release holds once the basis no longer applies.
- Once a hold ends, return data to normal retention/deletion schedules.

Never assume all transactional events must be kept forever just in case an audit happens. Establish concrete obligations by data category, jurisdiction, and organizational policy; require legal or compliance owners to approve exceptions.

## 15. Auditing Deletions Without Retaining Deleted Data

Systems often must prove that deletion requests were received and processed. Audit records should capture minimal metadata:

- `deletionOperationId`;
- data category or consumer group;
- receipt and completion timestamps;
- per-step statuses;
- outcome or reason code;
- initiating user or service via an appropriate identifier;
- exceptions, legal holds, or pending items.

Avoid recording raw payloads, emails, addresses, or sensitive contents in audits just to prove deletion occurred. Protected subject references, pseudonymous identifiers, or controlled hashes can correlate workflows if needed. Remember that hashes over small value spaces can still enable linkage or dictionary lookup, so never assume they are anonymous.

Audit logs require restricted access, integrity protection, and separate retention. Whenever audit records themselves contain personal data, include them in the data inventory and corresponding deletion policies.

## 16. Safe Retention and Cleanup Operations

Cleanup jobs must run as controlled processes. A sweeping timestamp-based delete can accidentally wipe incomplete publications, in-flight inboxes, or unsent outboxes.

A cleanup job should:

1. Select only record types and statuses eligible for purge.
2. Exclude legal holds, active claims/leases, and records undergoing recovery.
3. Delete in bounded batches to avoid long-running transactions.
4. Record counts selected, deleted, skipped, and failed.
5. Maintain checkpoints to resume after process interruptions.
6. Support dry-runs or pre-execution count reports for high-risk changes.
7. Restrict the cleanup service account's privileges strictly to target tables/stores.
8. Alert when cleanup backlogs grow or data exceeds retention limits.
9. Have recovery procedures for accidental deletions, where data nature and policy permit.

Never use creation timestamp alone as the sole condition. For instance, an outbox row with an old `createdAt` that is still `PENDING` is not eligible for deletion. An inbox row stuck in `PROCESSING` may need lease recovery before purging. Incomplete publications must be investigated before cleanup.

## 17. Testing Retention and Deletion

Tests must prove data is retained long enough for retries and deleted within the proper scope upon expiration or valid requests. Testing merely that a cleanup job runs does not prove every copy was handled.

Recommended test scenarios:

1. **Retention eligibility:** only records past retention and in eligible states are selected for purge.
2. **Incomplete publications:** incomplete publications are never accidentally deleted by cleanup.
3. **Pending outboxes:** unsent commands/events remain intact.
4. **Inbox horizon:** deduplication markers persist across the entire retry/replay horizon.
5. **Broker/DLQ:** messages expire by TTL or route to DLQ per configured rules.
6. **Deletion propagation:** all listed consumers receive and acknowledge deletion requests.
7. **Late events:** old events arriving after deletion markers do not recreate data.
8. **Projections/caches:** data is deleted or updated across read models, caches, and search indexes.
9. **Backup restores:** deletion ledgers are re-applied before restored data becomes accessible.
10. **Legal holds:** data under hold is immune to purge and access-restricted.
11. **Audit minimization:** audits prove completion without retaining unnecessary sensitive payloads.
12. **Partial failures:** disconnected consumers can retry while deletion requests stay tracked.
13. **Idempotent deletion:** receiving the same deletion operation multiple times causes no errors or unintended deletions.
14. **Cleanup recovery:** jobs interrupted mid-batch resume without skipping records or corrupting state.

With Spring Modulith, test the publication registry in both completed and incomplete states, including resubmission attempts after data deletion. Broker tests should verify retention, TTL, DLQ, and replay semantics for your specific transport. Backup tests must include actual restore rehearsals, not merely checking that backup files exist.

## 18. Event Retention and Deletion Design Workflow

When adding a new event type or consumer, follow this sequence:

1. Inventory payloads, metadata, and personally identifiable data.
2. Define business purpose and owning module for every field.
3. Minimize published data and define schema/versioning.
4. Map every storage location: registry, outbox, inbox, broker, DLQ, logs, traces, projections, caches, archives, and backups.
5. Set store-specific retention windows based on retries, replays, audits, and obligations.
6. Define deletion operations, target consumers, and acknowledgement mechanisms.
7. Design tombstones/versions to prevent old events from resurrecting deleted data.
8. Define anonymization, pseudonymization, encryption, and key lifecycles if needed.
9. Design legal holds and minimal audits.
10. Build cleanup jobs with batching, checkpoints, metrics, and least-privilege permissions.
11. Test retries, partial failures, late events, replays, backup restores, and deletion propagation.
12. Monitor data exceeding retention, pending deletion requests, and unacknowledged consumers.

Retention and data deletion are integral parts of the application event lifecycle, from payload design until every copy fulfills its storage purpose. When each store has an explicit owner and expiration period, deletions propagate with acknowledgements, tombstones prevent old events from resurrecting data, and backups and audits are handled deliberately, systems maintain recoverability while governing how much data is kept and for how long.
