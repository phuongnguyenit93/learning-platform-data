# PII in queues: Minimizing and protecting personal data in messaging systems

A scheduling system built with Spring Boot publishes an `AppointmentConfirmed` event to a message broker so notification, analytics, and customer support services can process it asynchronously. “Just in case,” the producer serializes the entire `CustomerDTO` including full name, email, phone number, address, support notes, identifiers, and other fields. Messages persist on a long-retention topic; consumer failures push payloads into a **dead-letter queue (DLQ)**, APM captures a request sample in error logs, and a BI pipeline syncs all events into a warehouse. Later, the customer updates their email or requests deletion of a field, yet stale values reappear when operators replay failed messages.

The root flaw is not using a message broker. The flaw is **feeding out-of-purpose personal data into a mechanism built for storage, replay, and replication**, while governing permissions only at the producer and forgetting payloads, metadata, consumers, retries, DLQs, logs, snapshots, and downstream copies.

**PII in queues** addresses identifying, minimizing, and protecting **personal/identifying information and individual-linkable data** passing through queues, event buses, topics, streams, and surrounding components. Risk lives beyond the body: message keys, headers, partition keys, correlation IDs, error details, trace baggage, retry payloads, offset logs, and test environments can all hold PII.

This lesson belongs to the **APIs and messaging** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, targeting inventory, data classification, sensitivity labeling, purpose/sharing limits, masking, retention, deletion, log protection, copies, and test data protection across the full lifecycle. Concepts apply across event-driven systems and major message brokers; Kafka, RabbitMQ, SQS, and Spring Boot examples are illustrative and must be verified against real runtime configurations. No extra academic constraints appear in `SPECIAL_NOTE`.

After this lesson, learners can:

- Locate PII across **values/payloads, message keys, headers, attributes, trace context, and error/DLQ envelopes**.
- Distinguish **event notifications, event-carried state transfer, commands, tasks/work items, and CDC/changelogs** along with data transfer purposes.
- Design minimal message contracts keyed by **purpose, classification, field allowlist, tenant/record scope, recipient, and retention**.
- Weigh **sending IDs for current-permission lookups** against **sending minimal self-contained state for decoupled processing**.
- Understand limits of **Kafka retention/compaction/tombstones, RabbitMQ ACKs/TTLs/DLX, SQS visibility/retention/DLQs, and broker replicas/backups**.
- Govern **retries, poison messages, DLQs, replays, consumer lag, stale PII, consent/purpose changes, and deletion propagation**.
- Separate **transport confidentiality, field-level encryption, pseudonymization, hashing, anonymization, and deletion evidence**.
- Design **schema governance, broker ACLs, least privilege, tenant isolation, minimal observability, and vendor/region reviews**.
- Build examples in **JSON schemas, SQL outbox/inbox, Spring Boot Java, YAML policies, and Mermaid**.
- Produce **threat models, a 100-scenario test matrix, incident runbooks, KPIs, exercises, and sign-off checklists**.

> **Scope note:** “PII” is a common engineering shorthand; exact scopes of personal/sensitive data and obligations for deletion, retention, or sharing depend on applicable laws, contracts, and policies. No single TTL, encryption scheme, or deletion mechanism fits every queue. Identifiers, addresses, policies, and records in examples are synthetic.

## 1. A queue is not merely a pipe: it is also a data store

Many architects picture messages as transient packets that “pass through and vanish.” In reality, a broker may:

- Persist payloads to disk, memory, segments, or managed service storage.
- Replicate data across replicas and availability zones/regions.
- Serve multiple independent consumer groups.
- Retain messages for replays or lagging consumers.
- Spawn retry topics, delay queues, DLQs, or parking-lot queues.
- Retain metadata in logs, traces, metrics, and dashboards.
- Copy streams via mirrors/connectors/CDC into analytics, search, or SaaS.
- Create snapshots, backups, archives, or exported test fixtures.

Thus, when a producer puts an email onto a topic, the question is not just “which consumer reads it today?”, but also **who might read it tomorrow and where copies persist**.

### 1.1. Common misconceptions

| Claim | Reality to understand |
|---|---|
| “Consumer ACKed so the data is deleted” | ACKs/offsets reflect processing or broker progress; they do not prove all copies are erased |
| “Queues are memory-only” | Depends on broker and config; often persistent, replicated, and archived |
| “Message is encrypted so send the full DTO” | Encryption does not solve purpose/field minimization or consumer access rights |
| “No name/email in body means anonymous” | Keys, headers, and quasi-identifiers still link back to individuals |
| “24-hour TTL guarantees immediate deletion at 24h” | TTLs/retention have conditions, cleanup lag, and separate replicas/backups |
| “DLQs are for debugging so no policy needed” | DLQs often hold the same or more PII than the original message |
| “Read-only consumers cannot leak” | Consumers can export entire messages to files or external vendors |
| “Deleting the DB row deletes old messages” | Brokers, histories, and consumers follow independent lifecycles |
| “Tombstones equal secure erasure” | Tombstones follow logical/compaction semantics; physical bytes may remain |

### 1.2. Data minimization starts before calling publish

If notifications only need to know that **an appointment changed**, emit an event carrying a scoped reference and version; authorized consumers then read current state from the source. When an email and template must accompany dispatch immediately, justify **every field** for that specific purpose, timing, and recipient rather than serializing the full customer object.

## 2. Classifying message types and data requirements

| Message type | Meaning | PII risks |
|---|---|---|
| **Domain event / notification** | Signals a domain occurrence | Tempting to ship full snapshots when consumers only need a change signal |
| **Event-carried state transfer** | Ships data so downstream maintains state | PII spreads widely; corrections/deletions are hard to propagate |
| **Command** | Requests an authorized action | Payloads may include unneeded contacts or secrets |
| **Work item/job** | Deferred background task | Retries/DLQs retain data whenever jobs fail |
| **CDC/changelog** | Streams database mutations | Before/after images, row keys, tombstones, snapshots |
| **Integration/webhook** | Sends events to third parties | Recipients, regions, subprocessors, contracts, replays |
| **Audit/security event** | Records security actions | May expose identifiers, actor metadata, raw errors |
| **Analytics event** | Measures activity | Cross-context tracking and high-cardinality IDs |
| **AI/RAG processing job** | OCR, embeddings, inference | Raw notes, files, prompts, model/provider copies |

### 2.1. Event notification vs. state transfer trade-offs

**Notification:** Sends `appointmentRef`, `eventType`, `version`. Consumers query the current source, undergo permission checks, and skip stale data when policies change. Trade-off: requires source lookups, introduces latency/availability coupling, and current state may differ from event time, making it unsuitable for all historical audit workflows.

**State transfer:** Ships minimal data so consumers operate autonomously or maintain projections. However, emitted data forms a governed copy requiring its own classification, version, recipients, retention, correction/deletion handling, and evidence.

There is no universal “ID-only everywhere” rule. **Decide based on purpose, consistency, autonomy, sensitivity, and ability to control copies**.

### 2.2. Commands require current authorization

A `SendReminderCommand` should never carry just `email` and `sendNow=true` from an untrusted source, leaving consumers blind to who approved dispatch. Commands require workflow identity, purpose, and permission references; consumers recheck current conditions whenever state may have shifted.

### 2.3. CDC access is not blanket license to use data

Access to database CDC streams does not authorize every subscriber to consume full before/after customer records. CDC connectors, publications/filters, schema registries, topic ACLs, and recipient contracts must still enforce purpose boundaries.

## 3. Where can PII hide in a message?

An actual message spans multiple parts:

~~~text
topic/queue name
partition / shard
key / routing key / group ID
headers / attributes / trace baggage
payload / envelope / nested JSON
timestamps / offsets / delivery metadata
error / retry / dead-letter details
audit, logs, backups, metrics, exports
~~~

### 3.1. Payload

Bodies can contain names, emails, phones, addresses, accounts, notes, attachments, financial details, sensitive attributes, or inferred traits. With nested JSON, policies must inspect **every path**, not solely top-level keys.

### 3.2. Message keys and partition keys

Keys containing emails or phone numbers linger in logs, partition metadata, and topics even when bodies are masked. Use **controlled opaque internal references** when partition ordering is genuinely needed; recognize such references remain linkable personal data, not anonymous.

### 3.3. Headers and attributes

Headers can carry `tenantId`, `userId`, `Authorization`, cookies, session tokens, trace IDs, request paths, or original destinations. Never place secrets or raw identities into headers just for debugging. Message attributes can also be persisted or forwarded by brokers, logs, and monitors.

### 3.4. Trace context and baggage

Standard trace IDs support correlation, yet application-attached **`baggage`** often carries emails or account IDs and propagates automatically across many services. Tracing never justifies broadcasting business attributes everywhere.

### 3.5. Error envelopes and DLQ metadata

Exceptions can capture whole malformed JSON payloads, raw customer rows, or API responses. DLQs frequently store **original message + stack trace + raw payload copy**, making them more sensitive than the main topic. Enforce safe error codes, metadata refs, access controls, and retention.

### 3.6. Topic/queue names and resource labels

Topic names like `contact-email-jane...` or cloud paths embedding user IDs leak identities via the control plane. Name resources by service/domain rather than individual subjects, and protect ACLs and audit metadata.

## 4. Decision process for minimal message payloads

Before defining an event, ask:

1. **Purpose:** Which business workflow requires this message?
2. **Owner:** Who owns the source, producer, broker, consumer, and recipient?
3. **Recipients:** Which consumer groups, tenants, or vendors may read it?
4. **Data categories:** Does the payload contain direct PII, quasi-identifiers, free text, secrets, or inferred data?
5. **Field necessity:** Does each consumer genuinely use every field?
6. **Timing:** Does the consumer need an event-time snapshot or the latest state?
7. **Authorization:** Could permissions or purpose be revoked prior to processing?
8. **Retention:** How long are messages, retries, DLQs, archives, replays, and downstream copies retained?
9. **Deletion/correction:** How are older messages constrained or reconciled when data changes?
10. **Alternatives:** Can references, safe categories, or aggregates replace raw values?
11. **Failure handling:** What happens on source outages, job failures, replays, or vendor timeouts?
12. **Evidence:** How do you verify fields, recipients, and retention at actual brokers and downstream sinks?

### 4.1. Purpose-driven message contract

| Attribute | Meaning |
|---|---|
| `event_ref`/version | Event type and schema version |
| `purpose_ref` | Approved processing purpose |
| `producer_ref` | Producer workload identity |
| `allowed_consumers` | Approved consumer groups/workloads |
| `source_asset_refs` | Data lineage |
| `payload_field_allowlist` | Permitted JSON/schema paths |
| `key`/`header_allowlist` | Permitted metadata |
| `classification` | Sensitivity tier post-transformation |
| `tenant`/record scope | Access scope |
| `event_time` + `source_version` | Temporal/version semantics |
| `retention_policy_refs` | Topic/retry/DLQ/backup lifespans |
| `correction`/`delete` behavior | Propagation and replay guards |
| `external_recipient_refs` | Vendors, regions, contracts |
| `approval`/version | Governance sign-off |
| `audit_evidence_ref` | Minimal evidence handle |

### 4.2. New consumers do not inherit access to old topics

A topic built for notifications is not automatically valid for marketing or AI training. **Granting a consumer subscription is a data-sharing decision**: review purpose, field categories, retention, and processing regions before issuing ACLs.

## 5. Payload design: raw DTO vs. minimal event

### 5.1. Counterexample: full customer profile

~~~json
{
  "eventType": "AppointmentConfirmed",
  "tenantId": "tenant-demo-a",
  "customer": {
    "customerRef": "customer-demo-11",
    "fullName": "Synthetic Customer",
    "email": "contact.demo@example.test",
    "phone": "000-000-0000",
    "postalAddress": "fictional-test-address",
    "supportNotes": "synthetic notes",
    "marketingProfile": "demo"
  },
  "appointment": {
    "appointmentRef": "appointment-demo-72",
    "startAt": "2026-12-01T09:00:00Z",
    "status": "CONFIRMED"
  }
}
~~~

If a consumer only triggers a reminder job, most fields above lack necessity. Yet brokers, DLQs, consumer logs, and connectors retain them all.

### 5.2. Option A: minimal notification event

~~~json
{
  "eventType": "AppointmentConfirmed",
  "eventVersion": 2,
  "eventRef": "event-demo-009",
  "appointmentRef": "appointment-demo-72",
  "sourceVersion": 19,
  "occurredAt": "2026-12-01T08:00:00Z"
}
~~~

`appointmentRef` remains an internal identifier **needing protection**; consumers use trusted identities and tenant scopes to fetch source data and recheck rights/purpose. Never treat this message as anonymous.

### 5.3. Option B: command with strictly minimal execution context

In some workflows, a notification worker must resolve an approved contact handle at dispatch time without full source access. Use a dedicated **delivery-purpose** message with explicit encryption, access/retention bounds, and permission rechecks—never promote it to a broad public domain event.

~~~json
{
  "commandType": "DispatchApprovedReminder",
  "commandVersion": 1,
  "jobRef": "reminder-job-demo-18",
  "appointmentRef": "appointment-demo-72",
  "purposeRef": "APPROVED_BOOKING_REMINDER",
  "recipientHandleRef": "managed-contact-handle-demo",
  "sourceVersion": 19
}
~~~

The handle resolves through an authorized vault/service with expiry; **it is not a magic deletion trick**, because handles, lookups, and delivery logs are still copies/access paths requiring governance.

### 5.4. Choosing the right option

| Criterion | Reference-only | State inside message |
|---|---|---|
| PII on broker | Significantly reduced | Scales with emitted fields |
| Source lookup | Usually needed | May be avoided |
| Historical snapshot accuracy | Depends on source/version handling | Self-contained, yet retains stale PII |
| Pre-processing revocation/correction | Easy current-state rechecks | Requires replay guards and revalidation |
| Offline consumer autonomy | More constrained | Potentially higher |
| Retention/deletion burden | Less payload, still refs/logs | More stores requiring targeted cleanup |
| Recipient sharing | Still must evaluate | Demands tighter consumer ACLs |
| Data residency | Topic metadata still processed | Raw fields may cross extra regions |

## 6. Data classification and derived/correlated identifiers

Identifying data extends beyond emails and national IDs. Queues frequently hold:

- Direct identifiers: emails, phone numbers, names, account IDs.
- Stable pseudonyms: hashed customer IDs, UUIDs mappable back to individuals.
- Quasi-identifiers: exact timestamps, coordinates, rare devices, locations.
- Sensitive content: free-text support notes, uploaded files, health/payment details when present.
- Inferred labels: scores, preferences, segments, risk flags.
- Secrets/credentials: tokens, session IDs, API keys.
- Metadata: message keys, partitioning, correlation, routing, and traces.
- Aggregates: small groups or combinations enabling re-identification.

### 6.1. Hashing does not make data anonymous

Unsalted/unkeyed email hashes fall easily to dictionary attacks. Stable hashed IDs enable cross-topic linkage. When using pseudonymization, govern **mapping/key access, permitted joins, purposes, and deletion**; assess anonymity against real threat models.

### 6.2. Lowering precision can still leave PII behind

Replacing per-second timestamps with date buckets, dropping fine IPs, or capping counts reduces exposure. Yet if message keys retain durable `customerRef`s, outputs remain linkable. Re-assess classification after transforms rather than auto-downgrading.

### 6.3. Classification propagation

If a source is `CONFIDENTIAL_PERSONAL`, emitting its raw fields onto a broker never makes it `INTERNAL`. Transforms producing derived fields or embeddings also need content and inference classification.

### 6.4. Mixed topics widen read access

Mixing public operational events with sensitive support notes on one topic forces consumers needing only public events to hold access to a PII-bearing channel. **Split topics by data class, purpose, and recipient scope** where fitting to avoid broad grants—without naming topics after individuals.

## 7. Queue data flows and copies

~~~mermaid
flowchart TD
    A["Trusted source + purpose/classification"] --> B["Producer projection + authz"]
    B --> C["Outbox/CDC/producer retry"]
    C --> D["Broker topic/queue"]
    D --> E["Partition/replica/segment"]
    D --> F["Consumer A: notification"]
    D --> G["Consumer B: analytics"]
    D --> H["Consumer C: integration"]
    F --> I["Recipient provider + logs"]
    G --> J["Warehouse/feature store/BI"]
    H --> K["SaaS/vendor region"]
    D --> L["Retry/delay queue"]
    L --> M["Dead-letter/parking-lot queue"]
    M --> N["Ops inspection/replay tools"]
    D --> O["Audit/APM/trace/cache"]
    E --> P["Snapshots/backups/mirror"]
    Q["Correction/deletion/authorization change"] --> R["Current-state replay guards"]
    R --> F
    R --> G
    R --> H
    R --> M
    R --> J
    R --> K
~~~

### 7.1. Source → outbox is already a copy

A transactional outbox coordinates DB writes with event publishing, yet the outbox table stores payloads and metadata. Placing full `CustomerDTO` JSON in an outbox leaves excess data sitting in the DB before reaching the broker. **Outboxes also need field minimization and retention/cleanup**.

### 7.2. Producer retry buffers

Producer SDKs buffer messages in memory or local disk during retries. Process crashes can emit diagnostic dumps. Inspect real SDK behavior and avoid logging raw messages on send failures.

### 7.3. Replication and broker persistence

With replication factor > 1 or multi-copy managed queues, **one publish creates multiple physical copies**. Deleting a record from one consumer's view never proves replicas are gone.

### 7.4. Replays reopen historical reads

Consumer groups resetting offsets or restored topics expose old events. Granting a new consumer group topic access can expose **historical backlogs**, not solely future messages. Sharing reviews must include backlog and historical data sensitivity.

## 8. Tenant isolation and consumer authorization

### 8.1. Producers must verify scope before emitting

An API accepting client-provided `tenantId` and `customerRef` must never use them directly to publish another tenant's records. Backends authenticate actor, tenant/record ownership, purpose, and consumer destination, building messages solely from verified sources.

### 8.2. Topic ACLs rarely isolate per tenant

Brokers enforce permissions per cluster, topic, queue, or consumer group—they **cannot inspect which tenant owns a record inside the payload**. When multiple tenants share a topic, define clear trust boundaries and consumer tenant enforcement. For high-risk workloads, split channels/accounts and lower data classes per recipient rather than trusting overly broad credentials.

### 8.3. Message `tenantRef`s can still be forged

If consumers treat header `tenantId` as authority, untrusted producers can trigger cross-tenant commands. Consumers must authenticate producer identities and integrity, reconciling source, tenant, and version via trusted workflows. **Message metadata never substitutes for authorization**.

### 8.4. Consumer group access and replays

Engineers authorized to view consumer lag metrics should not automatically gain DLQ payload browsing rights. Operators restarting consumers should not gain bulk PII export rights. Separate **operate, view metadata, approved payload inspection, replay, delete, and audit**.

### 8.5. Shared DLQs cross tenant boundaries

When multiple tenants or sensitivity tiers share one DLQ, support consoles can expose tenant A's raw message to tenant B's operator. Scope queue access by purpose, sanitize UI views, segregate DLQs where needed, and audit backlog lineage before granting access.

## 9. Broker authorization, networking, and secret handling

Combine technical layers:

| Layer | Objective | Limitation |
|---|---|---|
| Broker identity | Separate producers, consumers, admins | Identity does not verify business purpose |
| ACLs/IAM | Restrict topics, queues, groups, ops | Often broader than record/field scopes |
| Network segmentation | Limit reachable endpoints | Cannot stop authorized bulk exports |
| TLS and peer verification | Protect data in transit | Does not stop plaintext logging at consumers |
| At-rest encryption | Mitigate storage exposure | Does not replace payload minimization |
| Producer/schema policy gate | Block out-of-scope fields pre-publish | Requires runtime enforcement/coverage |
| Consumer current-state checks | Block stale/unauthorized usage | Demands availability/freshness design |
| DLP/content validation | Spot sensitive payloads | Suffers false positives/negatives |
| Auditing | Trace principals and actions | Must exclude raw PII/secrets |
| Retention/DLQ policies | Govern copy lifespans | Does not auto-delete downstream copies |

### 9.1. Per-workload credentials

Never let every service share a `broker-admin` account. Producers publish solely to approved topics; consumers read only approved subscriptions; monitors view metadata without payload reads; ops replays sit behind scoped grants and risk-based approvals.

### 9.2. Keep secrets out of headers

Putting `Authorization: Bearer ...` or session cookies into messages turns queues into credential leak vectors. When consumers must call downstream APIs, use **workload identities or short-lived scoped tokens obtained at call time**, never carrying client credentials through queues.

### 9.3. Limits of payload encryption

Field/payload encryption helps when brokers or ops should not see plaintext, yet demands key management, rotation, decrypt scopes, recipient controls, and safe error handling. **Never treat encrypted PII as anonymous or shareable with arbitrary tenants/vendors**.

### 9.4. Producer/consumer plugins and middleware

Framework serializers, interceptors, schema registry clients, exception handlers, and telemetry agents can silently copy headers or bodies. When introducing middleware or SDKs, verify actual wire payloads, retention, and egress rather than reading producer code alone.

## 10. Kafka: retention, compaction, consumer offsets, and PII

Apache Kafka is a distributed log; records persist after consumers read them. Topic retention is a **log management control**, not business event acknowledgment or per-subject erasure.

### 10.1. Time and size retention

Kafka configures time/bytes retention, cleanup policies, and segments. Deletion runs asynchronously per segment; **it never guarantees a record vanishes at the exact expiry millisecond or from mirrors/backups**.

### 10.2. Consumer offsets do not delete records

Committing an offset records consumer group progress; other consumer groups can still read or replay the record inside the retention window. Never equate “processed” with “PII purged.”

### 10.3. Log compaction is not instant secure erasure

Compacted topics keep the latest record per key, while older versions persist until compaction runs. **Tombstones** express logical key deletion with dedicated retention/compaction rules, yet older records, backups, caches, and downstream stores may survive. Never cite tombstones as proof all raw bytes are gone.

### 10.4. Record keys can be personal data

Using emails or stable customer IDs as keys spreads them across partitions and compacted histories. Consider opaque per-purpose keys while managing linkability and mapping/deletion lifecycles.

### 10.5. Topic partitions, replicas, and mirroring

Records live on broker replicas and may mirror cross-cluster or cross-region/vendor. Every topology hop requires inventory, ACLs/retention, region approval, restore controls, and deletion evidence.

### 10.6. Retention is per topic, not per individual

In multi-customer shared topics, there is no simple equivalent to deleting one SQL row while preserving everyone else's semantics. **Design minimization upfront**: strip PII, split topics by purpose/risk, use versioned lookups, or run short-lived channels. Strict per-subject deletion demands tailored architectures acknowledging broker limits.

### 10.7. Exactly-once does not solve privacy

Kafka transactions and idempotence deliver processing guarantees within scoped boundaries; they never strip excess fields, prevent raw logs, or make external API/email actions globally exactly-once. Retention and privacy compliance remain separate problems.

## 11. RabbitMQ: ACK/NACK, TTL, and dead-lettering

RabbitMQ relies on queues, exchanges, bindings, and consumer acknowledgments. Storage and expiration vary with queue types, durability/persistence, and policies.

### 11.1. ACKs only confirm queue processing

Once ACKed, a message normally leaves the pending queue per broker semantics, yet copies can remain across **quorum replicas, backups, retries, DLQs, logs, and consumer databases**. Never claim physical erasure from an ACK.

### 11.2. TTL/expiry differs from full copy disposal

Message TTLs, queue TTLs, and dead-letter exchanges (DLXs) steer lifecycles. Expired messages are discarded or dead-lettered per config, with cleanup timing varying by queue type and position. **Moving to a DLQ does not remove PII**.

### 11.3. NACK/requeue infinite loops

Poison messages holding PII can spin in requeue loops, burning CPU and extending exposure. Configure retry budgets, backoff, poison handling, and per-stage retention/owners—never log raw payloads on every retry.

### 11.4. Delivery payloads with contact info

If only one notification worker needs email, never route full contact events through a fanout exchange feeding analytics and support queues. Routing topologies must mirror **approved recipients and data classes**.

### 11.5. Quorum replicas are data copies too

Replicated queues boost availability while multiplying storage locations. Enforce ACLs, disk encryption, backups, disposal, region controls, and keys aligned with classification; read-only ops tools are not harmless.

## 12. SQS and cloud-managed queues: visibility, retention, DLQs

Managed queues like Amazon SQS differ operationally from Kafka and RabbitMQ yet carry parallel privacy risks.

### 12.1. Visibility timeout does not delete messages

Receiving a message hides it temporarily from other consumers. On failure or missing delete calls, the message reappears once visibility expires. **Receive != delete**.

### 12.2. Delete API success still needs scoping

Calling delete removes the message from the active queue per provider semantics, without proving backups, debug logs, downstream stores, or vendor copies are gone. Never claim “PII erased globally” just because `DeleteMessage` succeeded.

### 12.3. DLQs follow independent lifecycles

SQS DLQs govern separate retention, access, and redrive controls; message age/expiration behaviors vary by queue type when moved from source queues. **Verify exact provider docs/configs per queue type** rather than assuming uniform expiry resets.

### 12.4. Resource-level IAM/queue policies

Cloud IAM controls send, receive, delete, redrive, and attribute reads, not per-field record authorization inside payloads. Producers and consumers must enforce business-purpose scopes. Restrict `PurgeQueue` and DLQ redrive strictly away from metrics-only roles.

### 12.5. Cross-account and cross-region DLQs

Dead-letter queues may sit in separate accounts or regions. This constitutes a **data sharing/location boundary** requiring owners, recipient checks, encryption, retention, and reviews—never assume managed cloud queues handle compliance automatically.

## 13. Retries, delay queues, DLQs, and parking lots: forgotten PII stores

One message workflow spawns multiple tiers of copies:

~~~mermaid
flowchart TD
    A["Producer: approved minimal event"] --> B["Main topic/queue"]
    B --> C["Consumer: authenticate + current policy"]
    C --> D{"Processing result"}
    D -- "Success" --> E["Commit/ACK + safe metadata"]
    D -- "Transient failure" --> F["Bounded retry/backoff"]
    F --> C
    D -- "Permanent/unknown" --> G["Quarantine / restricted DLQ"]
    G --> H["Triage by authorized operators"]
    H --> I{"Safe reprocess?"}
    I -- "Yes, policy current" --> J["Revalidate + replay scoped event"]
    J --> C
    I -- "No" --> K["Dispose/retain under approved policy"]
    B --> L["Broker replicas/backups"]
    F --> M["Retry copies"]
    G --> N["DLQ copies/logs"]
~~~

### 13.1. DLQs must never have lower classification than sources

On serialization errors, DLQs often hold the original payload plus stack traces or raw requests, **raising sensitivity**. Enforce allowlisted error envelopes, restrict browse/redrive grants, and define dedicated retention and audits—never mark DLQs INTERNAL by default.

### 13.2. Originals and retries can coexist

Depending on brokers and frameworks, retries publish to retry topics before committing source offsets or retain parallel copies. Counting ACKed messages misses concurrent copies.

### 13.3. Never log payloads on every retry failure

A message failing 100 times creates 100 payload copies in APM if exception handlers print `record.value()`. Log **safe `eventRef`, `schemaVersion`, `errorCode`, `attemptCount`, and `consumerRef`** with bounded retention.

### 13.4. Retry policies bounded by purpose and risk

Transient network blips justify retries. Yet once a message's purpose expires or recipient access is revoked, retrying **becomes invalid even while sitting in a queue**. Re-check authorization, retention, and `sourceVersion` before execution; never stretch PII lifespan via infinite exponential backoff.

### 13.5. Poison messages and manual inspection

If malformed payloads hold PII, never paste raw JSON into Slack or tickets. Ops UIs should present metadata or minimized previews; raw inspection requires break-glass approval, time limits, audits, and isolated workspaces.

### 13.6. DLQs are not default archives

DLQs assist failure triage, not indefinite storage “just in case.” Every DLQ needs an owner, policy-backed max retention, triage cadence, disposition rules, hold semantics, and closed-loop monitoring.

## 14. Replay: restoring history without re-exposing stale PII

Replays support consumer recovery, projection rebuilds, and bug fixes. Historical events, however, may carry:

- Emails or phone numbers prior to updates.
- Identities of deleted or restricted individuals.
- Expired processing purposes.
- Outdated consent or notification preferences.
- Reassigned tenant ownership or revoked account permissions.
- Superseded schemas/classifications no longer permitted.
- Decommissioned vendor endpoints or revoked credentials.

### 14.1. Event time vs. processing time

Events created on day A are replayed on day B. Decisions on using PII must balance **historically meaningful facts** against **current purpose and authorization**. Legal ledger rebuilds may legitimately process anchored history; replaying marketing blasts or stale customer emails rarely qualifies. Set per-use-case policies rather than one global rule.

### 14.2. Idempotency does not equal permission

Deduplicating via `eventRef` avoids sending two emails; yet if purpose or recipient changed, even one email is wrong. **Verify current state before firing side effects**, then apply idempotency to block duplicates.

### 14.3. Scope every replay

Operators must not arbitrarily reset offsets on sensitive topics for every service to re-consume. Replay requests need:

- Business/incident purpose and approver.
- Source topic, partitions, offset/time bounds, and `sourceVersion`.
- Target consumer identity, tenant/cohort/field scope.
- Destination, region, deadline, and quotas.
- Current deletion/revocation policy gates.
- Output/audit minimization.
- Owner and closure evidence.

### 14.4. Restores from backups must prevent recontamination

Broker or DB restores reintroduce legacy events. Before opening consumers, reapply current deletion, retention, and recipient rules and block disallowed events. Never let historical replays recreate deleted records in warehouses, caches, AI indexes, or SaaS tools.

### 14.5. Never trust event headers as replay authorization

An old `policyApproved=true` flag inside a legacy message does not prove current processing permission. Consult trusted current policy registries and verify signatures/provenance where needed—never let payloads self-authorize.

## 15. Transactional outbox and personal data

Transactional outboxes prevent **DB commit succeeding while message publish fails** by recording domain mutations and outbox rows in one DB transaction before a relay publishes them.

~~~mermaid
sequenceDiagram
    participant API as Spring API
    participant DB as Business DB + Outbox
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Consumer as Approved Consumer
    API->>DB: Transaction: business change + minimal outbox event
    DB-->>API: Commit
    Relay->>DB: Fetch pending scoped events
    DB-->>Relay: Minimal event payload
    Relay->>Broker: Publish with stable eventRef
    Broker-->>Relay: Broker acknowledgment
    Relay->>DB: Mark delivery/attempt state
    Broker->>Consumer: Deliver event
    Consumer->>Consumer: Current authorization + version + idempotency
~~~

### 15.1. Outboxes are not automatically privacy-safe

An outbox row holding full `CustomerDTO` is still a PII copy. Outbox tables, indexes, CDC feeds, audit logs, and backups require classification, owners, TTLs/retention, ACLs, and cleanup. Build **minimal events inside the initial transaction**.

### 15.2. Do not delete outboxes prematurely or retain infinitely

Deleting rows before confirmed delivery drops critical events; keeping them forever leaves excess PII behind. Govern **delivery states, idempotency, retries, `sourceVersion`, and retention** per purpose—never mark `SENT` solely upon firing an async API call.

### 15.3. Transactional outboxes are normally at-least-once

If a relay crashes after broker acknowledgment yet before marking `SENT`, it re-emits duplicates. Consumers need scoped idempotency/dedup, while email/payment/vendor calls need external reconciliation. **Never claim end-to-end exactly-once** across unproven boundaries.

### 15.4. Reference-only messages can shift meaning over time

A producer commits at `sourceVersion` 19, while the consumer reads `sourceVersion` 21; live state differs from event time. Define explicit semantics: does the consumer need **latest authorized state**, **state as-of version**, or **immutable historical fact**? ID lookups shrink payloads without solving ordering or correctness alone.

## 16. CDC / Change Data Capture: before/after images and tombstones

CDC producers stream raw database logs carrying old/new row images and replication metadata.

### 16.1. Exposure vectors

- `before` images carrying old updated emails.
- `after` images automatically exporting newly added schema columns.
- Primary keys containing customer or account identifiers.
- Schema/DDL metadata exposing internal names.
- Bootstrap snapshots dumping entire source tables.
- CDC connector retries/DLQs holding raw change records.
- Compacted Kafka topics persisting latest row state.
- Warehouse consumers reading CDC outside approved scopes.

### 16.2. Filter fields at the right layer

If analytics only needs `status`, `monthBucket`, and `count`, build an **approved projection before publishing to broad channels**. Downstream SMT transforms do not keep raw CDC out of upstream brokers, connector buffers, or logs. Verify the exact filtering boundary.

### 16.3. DELETE/tombstone is insufficient for every sink

Source deletes emit tombstones so downstream drops keys, yet systems retain retry backlogs, snapshots, historical versions, or ML artifacts. Coordinate lineage, policy, and deletion workflows—never equate tombstones with physical erasure.

### 16.4. Coordinate snapshots and incremental streams

Bootstrap snapshots may read records before permission/retention changes; incremental updates must align cleanly by order/version. Prevent corrections or deletes from slipping between snapshots and streams, and keep raw snapshots away from unauthorized consumers.

### 16.5. PII in database replication logs

Even when output topics filter fields, DB WALs/changelogs hold raw source data. Where residency or restrictions bar raw data from target zones, inspect **connector placement and source transport**, not just post-transform payloads.

## 17. Ordering, duplicates, stale events, and identity changes

Messaging commonly delivers at-least-once with partitioned ordering. Ordering holds per partition or message group, not system-wide.

### 17.1. Out-of-order contact updates

~~~text
event-18: contact changed to A (sourceVersion 18)
event-19: contact changed to B (sourceVersion 19)
consumer receives event-19 first
consumer receives event-18 afterward
~~~

Overwriting B with A resurrects stale contact info. **Version checks or authoritative lookups** prevent stale regressions; never rely solely on client-supplied timestamps.

### 17.2. Deletion state must beat stale upserts

A `sourceVersion` 21 delete/tombstone must not be resurrected by a late version 19 upsert. Consumers can keep a **minimal deletion/version ledger** to reject stale writes, applying dedicated retention and access controls to the ledger itself.

### 17.3. Keep raw identities out of idempotency keys

Use server-issued random `eventRef`/`jobRef`s. Using `email+timestamp` leaks PII into caches, logs, and DLQs. Even opaque keys remain linkable to records and need access and expiry controls.

### 17.4. Sequence ordering never creates usage rights

A newer event routed to the wrong tenant or an unapproved consumer must still be blocked. **Version validity** and **authorization validity** are independent gates.

### 17.5. Policies can change mid-processing

A job starts under valid permissions, runs long, and permissions are revoked mid-flight. Recheck current permissions right before sensitive side effects rather than letting a broker ACK substitute for business authorization.

## 18. Retention across topics, retries, DLQs, logs, and backups

Separate lifecycles per copy:

| Copy/location | Purpose | End trigger & evidence to check |
|---|---|---|
| Source business row | Primary business operations | Business retention/correction/delete policy |
| Outbox row | Reliable publication | Publish/dedup + outbox retention |
| Main topic/queue | Routing & delivery | Broker policy, segment/queue cleanup |
| Retry topic | Transient failure backoff | Attempt cap, deadline/expiry |
| DLQ/parking lot | Bounded error triage | Owner resolution, approved disposal |
| Consumer cache/state | Business projection | Source-version guards, expiry |
| Analytics/warehouse | Approved reporting | Dataset-specific retention |
| Search/AI/embeddings | Retrieval/inference | Source ACLs, lineage, deletion |
| Application logs/APM | Debugging/monitoring | Metadata minimization, retention |
| Broker snapshots/backups | Recovery | Restore policies/versions |
| Vendor/SaaS copies | External processing | Data agreements/attestations |
| Test fixtures | QA | Synthetic origins, CI artifact lifecycles |

### 18.1. Avoid one rigid TTL across the entire pipeline

Main topics, retries, DLQs, and backups serve different purposes and lifespans. Base retention on **purpose, risk, operational needs, contracts, hold obligations, and recoverability**—never treat 24 hours or 7 days as universal law.

### 18.2. Broker TTL does not replace user deletion workflows

Valid deletion or correction requests may require stopping processing long before broker segments age out. Pair waiting on retention with **read/replay suppression, downstream propagation, and evidence**.

### 18.3. Backups and immutable storage

Backups rarely support instant per-message deletion. Document backup retention, access controls, restore guards, and constraints; never break active legal holds, and never claim physical erasure across backups simply from a queue purge.

### 18.4. DLQs can outlive source events

If retries or DLQs have longer retention than the main topic, personal data persists longer than intended. Reviews must evaluate the **longest-lived copy**, including vendor and analytics copies, not just main topic retention.

### 18.5. Expiry does not equal immediate byte destruction

Brokers delete asynchronously by segments while replicas and storage snapshots persist. Report **disposal method, verification scope, and uncertainty**—never promise beyond what you can verify.

## 19. Deleting, correcting, and restricting PII while messages remain

Source actions may include:

- Updating an email or phone number.
- Deleting records/fields past their purpose.
- Blocking contact use for notifications.
- Revoking subscriptions or consent where applicable.
- Moving records to retention-only/legal hold.
- Restricting sharing with external consumers.
- Purging caches, indexes, and analytics derivatives.

### 19.1. Before processing sensitive messages

Consumers should verify per policy:

1. Are producer and event trusted and schema-valid?
2. Do actor, workload, and consumer hold rights for this purpose?
3. Do tenant and record scopes match?
4. Is `sourceVersion` still valid?
5. Do current deletions, preferences, or holds block the action?
6. Is the message within the approved processing window?
7. Does output contain only strictly needed fields?
8. Are side effects idempotent and destinations approved?

**Never** accept `allowed=true` in the payload as sufficient proof.

### 19.2. Data deletion ledger

A minimal ledger stores `recordRef`, `policyDecisionVersion`, `effectiveAt`, `scopedDisposition`, and evidence to block stale replays. Because the ledger remains linkable to individuals, classify, restrict, and expire it properly—never store raw deleted records inside it.

### 19.3. Preserving historical facts under legal obligations

Audit or legal workflows may require retaining certain historical events under scoped controls. That **never authorizes** marketing or analytics consumers to reuse old events. Separate preservation stores, permissions, and out-of-purpose restrictions.

### 19.4. Per-message erasure is hard in shared append-only logs

Log-based brokers generally cannot surgically wipe arbitrary messages across all copies immediately. **Minimize payloads from day one**, use short-lived domain channels, enforce tight ACLs, and guard replays; where strict per-subject erasure is required, pick architectures designed within broker constraints.

### 19.5. Distinguish suppression from erasure

Blocking consumers from acting on stale PII meets part of **stopping misuse**, yet raw bytes may remain until retention/disposal finishes. Report states independently: **`USE_RESTRICTED`**, **`SOURCE_DELETED`**, **`BROKER_COPY_DISPOSAL_PENDING`**, **`DOWNSTREAM_PARTIAL`**.

## 20. Data residency and SaaS/vendor messaging

Messages often traverse:

- Producers in region A.
- Broker clusters or managed queues in region B.
- Mirrors/replicas in region C.
- Consumer microservices in region D.
- Vendor notification/analytics/SaaS services.
- Support dashboards in another region.
- Backups, archives, and model training datasets.

### 20.1. Broker region does not bound the full path

A topic may reside in region A while producers ship payloads to observability SaaS in region B or DLQs sit in account/region C. Map **clients, brokers, logs, backups, and vendors**.

### 20.2. Subprocessors and external consumers

Issuing consumer credentials to partners or mirroring topics cross-cluster constitutes data sharing requiring **purpose, data categories, processors/subprocessors, destination, encryption, retention, incident duties, return/deletion, and evidence**.

### 20.3. Region changes trigger reviews

Before moving managed queues or adding cross-region mirrors for PII topics, run data transfer, contract, and security reviews. Never assume cross-border flows are universally permitted or banned—consult legal/policy owners for concrete obligations.

### 20.4. Vendors cannot undo receipt via local broker ACKs

An email or AI vendor that received a payload retains copies under its own contracts. Kafka commits, RabbitMQ ACKs, and SQS `DeleteMessage` never delete third-party copies. Manage recipient processes and attestations independently.

## 21. Observability and error handling without leaking bodies

### 21.1. Log metadata instead of raw content

Safe audit/error log example:

~~~json
{
  "eventType": "queue_consumer_error",
  "eventTime": "2026-11-30T08:20:00Z",
  "messageRef": "event-demo-009",
  "topicRef": "approved-reminder-events",
  "consumerRef": "reminder-worker",
  "purposeRef": "APPROVED_BOOKING_REMINDER",
  "schemaVersion": 2,
  "policyVersion": 4,
  "attemptNumber": 3,
  "errorCode": "UPSTREAM_TEMPORARILY_UNAVAILABLE",
  "payloadLogged": false,
  "tenantScopeRef": "authorized-scope-demo",
  "disposition": "RETRY_SCHEDULED"
}
~~~

`messageRef` and `tenantScopeRef` stay linkable, not public. Audit logs require their own owners, ACLs, and retention.

### 21.2. Practices to avoid

- Logging `ConsumerRecord.toString()` or raw `record.value()`.
- Dumping `Message<?> payload` inside exception handlers.
- Writing emails/phones to MDC, OpenTelemetry `baggage`, or span attributes.
- Letting APM auto-ingest request/message bodies and headers.
- Writing `Authorization`, cookies, or webhook secrets into error envelopes.
- Using customer emails as correlation or idempotency keys.
- Pasting raw DLQ messages into issue trackers or chat.
- Shipping PII-laden request/response samples to unapproved monitoring vendors.

### 21.3. Structured errors suffice for debugging

Log error categories, safe stack frames, topic/partition/offset where needed, schema/policy versions, retry counts, broker locations, app versions, and safe `eventRef`s. When raw inspection is mandatory for incident resolution, use **case-scoped break-glass approvals and restricted workspaces**.

### 21.4. Encrypting APM logs does not replace minimization

Encrypted log platforms can still be readable by wide staff groups or vendors. Apply data labels, field masking, sampling limits, retention, access reviews, and output redaction.

### 21.5. Metric cardinality and privacy

Never use emails or customer IDs as metric labels; it causes cardinality explosions and injects PII into time-series DBs. Use service, topic, schema, disposition, error class, or approved cohorts.

## 22. Schema evolution: prevent new PII fields from leaking to consumers

Message schemas need versioning and validation like API contracts. Newer versions may introduce `customerEmail`, `supportNote`, or nested objects that consumers do not need.

### 22.1. Enforce allowlists at producer boundaries

Serializers must never take raw domain entities and emit all properties automatically. Use explicit event DTOs, nested field allowlists, and test **rejection/quarantine of unknown fields**—do not settle for “consumers ignore extra fields.”

### 22.2. Backward/forward compatibility differs from privacy compatibility

Avro, JSON, or Protobuf schemas can stay structurally backward-compatible while **injecting out-of-purpose personal data**. Schema registry compatibility checks never replace data owner approvals and field classification.

### 22.3. Sensitive schema fields require dedicated metadata

Data contracts should attach annotations/registry entries tracking data class, purpose, consumer allowlists, retention, masking, source lineage, and change approval. Never scan only for field names containing `email`; free text, nested JSON, and inferred traits carry risks too.

### 22.4. Enums and categories can disclose sensitive traits

An enum like `supportReason` may reveal rare or sensitive personal issues. Never assume numbers or enums are automatically safe; check linkage, inference, and consumer purpose.

### 22.5. Contract tests must inspect actual serialized bytes

A clean 3-field Java DTO can still ship PII if framework middleware injects `traceBaggage` or extra envelope fields. Test **value, key, headers, and DLT output** in broker integration tests rather than unit-testing mappers alone.

## 23. Architecture: enforce before publishing and before side effects

Reducing PII in queues requires layered enforcement gates beyond producer mappers.

~~~mermaid
flowchart TD
    A["API/business command"] --> B["Trusted identity/tenant/purpose"]
    B --> C{"Authorized current scope?"}
    C -- "No/unknown" --> D["DENY / REVIEW"]
    C -- "Yes" --> E["Approved event DTO projection"]
    E --> F["Value + key + header schema gate"]
    F --> G["Safe transactional outbox"]
    G --> H["Broker with scoped ACL/TLS/retention"]
    H --> I["Consumer identity + purpose"]
    I --> J["Current state/deletion/version gate"]
    J --> K{"Still allowed/valid?"}
    K -- "Yes" --> L["Idempotent business action"]
    K -- "No/unknown" --> M["Suppress/restrict + safe disposition"]
    L --> N["ACK/offset by broker semantics"]
    H --> O["Bounded retry / restricted DLQ"]
    O --> J
    H --> P["Broker/backup/mirror copies"]
    L --> Q["Destination / vendor / derived data"]
    R["Data lineage/retention/holds"] --> G
    R --> H
    R --> O
    R --> Q
    S["Metadata-only evidence"] --> F
    S --> J
    S --> N
~~~

### 23.1. Producer gate

- Verified workload identity and source record authorization.
- Approved purpose and registered consumer recipients.
- Payload fields/nested paths match allowlists.
- Message keys/headers exclude unneeded secrets or direct identifiers.
- Data classification and `sourceVersion` tracked via trusted metadata.
- Valid schema/policy versions; zero raw business DTOs.
- Never write full DTOs to the outbox planning to strip fields at consumers.

### 23.2. Broker gate

- Per-workload credentials limited to approved publish/consume topics.
- Zero anonymous/public read/list/export access.
- Network segmentation, TLS, authentication, and storage encryption matched to risk.
- Retention, retries, DLQs, replication, and archives inventoried.
- Consumer groups and mirror destinations have clear owners.
- Quotas, egress anomaly detection, and safe access logs active.
- Control-plane operations (create/delete/purge/redrive) separated under tighter privileges.

### 23.3. Consumer gate

- Verify origin/schema and current purpose.
- Never derive tenant/record scope from untrusted headers.
- Check `sourceVersion` and current deletion/correction state.
- Fetch only fields needed to execute the action.
- Block duplicate and stale side effects.
- Exclude raw payloads from error logs.
- Never forward original events to broad DLQs or out-of-scope vendors.

### 23.4. Evidence must separate distinct dimensions

A single message may simultaneously be **`PUBLISHED`**, **`CONSUMER_ACKED`**, **`BROKER_DISPOSAL_PENDING`**, **`DLQ_COPY_PRESENT`**, and **`VENDOR_COPY_UNKNOWN`**. Never collapse these into one `success` boolean claiming erasure.

## 24. YAML policy: PII in queues

The schema below is **illustrative for learning**, not out-of-the-box config for Spring Kafka, RabbitMQ, SQS, or any specific engine. References and versions are examples, not live approvals.

~~~yaml
policy_id: BOOKING_QUEUE_PII_MINIMIZATION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: APIs and messaging
topic: PII in queues
policy_version: 1
state: APPROVED_EXAMPLE

governance:
  data_owner_ref: team/booking-data
  business_purpose_owner_ref: team/booking-business
  producer_owner_ref: team/booking-api
  broker_owner_ref: team/platform-messaging
  consumer_owner_ref: team/reminder-service
  privacy_retention_authority_ref: team/privacy-records
  security_reviewer_ref: team/security
  missing_owner: RESTRICT_AND_ESCALATE

source:
  source_asset_registry_ref: BOOKING_DATA_ASSETS_V3
  classification_registry_ref: BOOKING_CLASSIFICATION_V4
  require_verified_actor_and_record_scope: true
  require_current_purpose: true
  unknown_classification: RESTRICT_AND_REVIEW

messages:
  allowed_events:
    - event_type: AppointmentConfirmed
      schema_version: 2
      purpose_ref: APPROVED_BOOKING_REMINDER
      message_mode: REFERENCE_ONLY
      allowed_payload_paths:
        - eventType
        - eventVersion
        - eventRef
        - appointmentRef
        - sourceVersion
        - occurredAt
      permitted_key_ref: OPAQUE_APPOINTMENT_REF
      permitted_headers:
        - schemaRef
        - traceRef
      disallowed_payload_paths:
        - customer.email
        - customer.phone
        - customer.fullName
        - customer.freeTextNotes
        - customer.marketingProfile
        - credentials
        - accessToken
      unknown_paths: REJECT_AND_REVIEW
  reject_raw_customer_dto: true
  reject_unapproved_free_text: true
  reject_sensitive_baggage_and_headers: true
  stable_identifier_remains_linkable: true
  content_validation_before_publish: true

broker:
  approved_resource_ref: messaging/booking-reminder-events
  approved_region_ref: BROKER_REGION_APPROVAL_V2
  access_policy_ref: BROKER_LEAST_PRIVILEGE_V3
  network_policy_ref: PRIVATE_BROKER_NETWORK_V2
  transport_security_ref: BROKER_TLS_IDENTITY_V2
  storage_encryption_ref: BROKER_STORAGE_ENCRYPTION_V2
  retention_policy_ref: BOOKING_MAIN_EVENT_RETENTION_V2
  backup_and_mirror_policy_ref: BROKER_COPY_LIFECYCLE_V2
  consumer_registry_ref: APPROVED_BOOKING_CONSUMERS_V3
  new_consumer_requires_review: true

outbox:
  data_contract_ref: BOOKING_MINIMAL_OUTBOX_V2
  source_transaction_version_required: true
  payload_minimized_before_write: true
  cleanup_policy_ref: BOOKING_OUTBOX_RETENTION_V2
  idempotent_publish_required: true
  no_raw_customer_snapshot: true

retry_and_dlq:
  bounded_retry_policy_ref: BOOKING_RETRY_POLICY_V3
  dlq_resource_ref: messaging/booking-restricted-dlq
  dlq_access_policy_ref: DLQ_BREAK_GLASS_V2
  dlq_retention_ref: BOOKING_DLQ_RETENTION_V2
  safe_error_code_only: true
  no_raw_exception_message_in_metadata: true
  recheck_current_policy_before_redrive: true
  no_unbounded_requeue: true
  quarantine_unknown_schema: true

consumer:
  workload_ref: service/reminder-worker
  purpose_ref: APPROVED_BOOKING_REMINDER
  trust_current_source_authorization: true
  require_source_version_or_freshness_review: true
  require_deletion_and_consent_policy_gate: true
  enforce_tenant_and_record_scope: true
  idempotency_ref: REMINDER_DELIVERY_IDEMPOTENCY_V2
  external_destination_ref: APPROVED_NOTIFICATION_PROVIDER_V2
  raw_message_logging: false
  unapproved_consumer: DENY

lifecycle:
  correction_and_deletion_ledger_ref: BOOKING_DATA_LIFECYCLE_V3
  suppress_stale_replays: true
  retry_retention_ref: BOOKING_RETRY_RETENTION_V2
  archive_retention_ref: BROKER_ARCHIVE_RETENTION_V2
  vendor_copy_policy_ref: REMINDER_VENDOR_DATA_HANDLING_V2
  source_delete_propagation_required: true
  unknown_copy: PARTIAL_WITH_OWNER_AND_REVIEW
  legal_hold_ref: DATA_HOLD_REGISTRY_V2

observability:
  metadata_only_audit: true
  allowed_audit_fields:
    - eventRef
    - eventType
    - schemaVersion
    - consumerRef
    - topicRef
    - policyVersion
    - errorCode
    - disposition
    - attemptCount
  no_raw_payload_or_secret_logging: true
  no_customer_email_as_metric_label: true
  audit_retention_ref: MESSAGING_AUDIT_RETENTION_V2

review_triggers:
  - new_event_schema_or_field
  - new_consumer_or_recipient
  - new_broker_region_or_replica
  - new_dlq_or_retry_topic
  - new_cdc_connector_or_vendor
  - change_in_retention_or_backup_policy
  - source_data_classification_change
  - correction_or_deletion_incident
  - unexpected_raw_pii_in_trace_or_export
  - high_volume_replay_or_redrive
~~~

### 24.1. YAML never replaces enforcement

A `raw_message_logging=false` flag does not prevent framework exception handlers from printing payloads. Verify **actual serialized bytes, headers, broker ACLs, log sinks, DLQ outputs, and external deliveries**.

### 24.2. Avoid arbitrary TTLs

Retention refs must link real purpose- and obligation-backed policies. Broker time/size cleanup and backups follow separate semantics—never treat 24h or 7d as default legal requirements.

### 24.3. Avoid abusing exceptions

Temporary exceptions sending raw PII for debugging need concrete purpose, owner, recipients, duration, approvals, and audits. Unexpiring “temporary exceptions” undo the entire policy.

## 25. JSON: event contracts and DLQ metadata

### 25.1. Event contract registry

~~~json
{
  "contractRef": "appointment-confirmed-reference-v2",
  "eventType": "AppointmentConfirmed",
  "eventVersion": 2,
  "purposeRef": "APPROVED_BOOKING_REMINDER",
  "sourceAssetRef": "booking/appointments",
  "classificationRef": "LINKABLE_INTERNAL_REFERENCE",
  "allowedConsumerRefs": [
    "reminder-worker"
  ],
  "payloadFields": [
    "eventType",
    "eventVersion",
    "eventRef",
    "appointmentRef",
    "sourceVersion",
    "occurredAt"
  ],
  "allowedHeaders": [
    "schemaRef",
    "traceRef"
  ],
  "disallowedFields": [
    "customerEmail",
    "phoneNumber",
    "freeTextNotes",
    "accessToken"
  ],
  "unknownFieldBehavior": "REJECT",
  "sourceStatePolicyRef": "CURRENT_AUTHORIZATION_AND_VERSION_V2",
  "mainRetentionRef": "BOOKING_MAIN_EVENT_RETENTION_V2",
  "retryRetentionRef": "BOOKING_RETRY_RETENTION_V2",
  "dlqRetentionRef": "BOOKING_DLQ_RETENTION_V2",
  "policyVersion": 4
}
~~~

### 25.2. Safe DLQ/error metadata

~~~json
{
  "eventRef": "event-demo-009",
  "originalEventType": "AppointmentConfirmed",
  "schemaVersion": 2,
  "consumerRef": "reminder-worker",
  "safeTopicRef": "booking-events",
  "attemptNumber": 3,
  "errorCode": "CONTACT_SOURCE_TEMPORARILY_UNAVAILABLE",
  "disposition": "RESTRICTED_RETRY_PENDING",
  "payloadIncludedInErrorMetadata": false,
  "reviewOwnerRef": "team/reminder-operations",
  "policyVersion": 4
}
~~~

**Important:** Many broker/framework DLQs **preserve the full original message** by default; this JSON shows only an **application-controlled safe metadata projection**. Never cite clean error metadata as proof PII is absent from the actual DLQ if the original payload remains.

### 25.3. `eventRef` still requires access control

An `eventRef` links back to a booking/customer via internal registries. Opaque IDs avoid direct disclosure yet still require ACLs, consumer scoping, and retention.

## 26. SQL: minimal outboxes and consumer inboxes

PostgreSQL example managing approved message metadata and payloads.

~~~sql
CREATE TABLE messaging_outbox (
    event_ref TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    source_asset_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    scope_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    payload_minimal JSONB NOT NULL,
    state TEXT NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);

CREATE TABLE messaging_consumer_inbox (
    consumer_ref TEXT NOT NULL,
    event_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    disposition TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_ref, event_ref)
);

CREATE TABLE messaging_lifecycle_barrier (
    scoped_record_ref TEXT PRIMARY KEY,
    current_policy_version BIGINT NOT NULL,
    current_source_version BIGINT NOT NULL,
    current_disposition TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

**Educational schema** omitting full indexes, partitioning, tenant RLS, relay leases, retention/holds, and identity binding. References remain individual-linkable and require classification-appropriate protection.

### 26.1. Writing outbox rows inside the business transaction

~~~sql
-- Assumes application already verified identity, tenant, and record scope.
BEGIN;

UPDATE appointments
SET status = 'CONFIRMED',
    source_version = source_version + 1
WHERE appointment_id = :verified_appointment_ref
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING';

-- App must verify UPDATE affected 1 row and fetch the new version
-- within the same transaction before INSERTing outbox.
INSERT INTO messaging_outbox (
    event_ref, event_type, schema_version,
    source_asset_ref, source_version, scope_ref,
    purpose_ref, classification_ref, payload_minimal,
    state, created_at, updated_at
) VALUES (
    :server_issued_event_ref, 'AppointmentConfirmed', 2,
    :source_asset_ref, :verified_source_version, :verified_scope_ref,
    'APPROVED_BOOKING_REMINDER', 'LINKABLE_INTERNAL_REFERENCE',
    CAST(:payload_minimal_json AS JSONB),
    'PENDING', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
);

COMMIT;
~~~

This snippet alone does not guarantee consistency if `UPDATE` hits 0 rows, versions drift, or concurrent retries run. Production needs row-count checks, locking/concurrency controls, and idempotency.

### 26.2. Relay worklist

~~~sql
SELECT
    event_ref,
    event_type,
    schema_version,
    source_version,
    purpose_ref,
    payload_minimal
FROM messaging_outbox
WHERE state IN ('PENDING', 'RETRYABLE')
ORDER BY created_at
LIMIT :approved_batch_size;
~~~

**Not production-ready queue polling:** multi-worker relays need coordination/locking (e.g., `FOR UPDATE SKIP LOCKED` within transactions), leases, backoff retries, poison handling, and publish confirmation. Never mark `SENT` before verified broker acknowledgment.

### 26.3. Metadata-only outbox audit

~~~sql
SELECT
    event_ref,
    event_type,
    purpose_ref,
    state,
    attempt_count,
    created_at,
    updated_at
FROM messaging_outbox
WHERE state IN ('FAILED', 'RETRYABLE', 'PENDING')
ORDER BY created_at;
~~~

Never print `payload_minimal` on general dashboards—even minimal payloads can carry linkable IDs.

### 26.4. Inboxes alone do not provide end-to-end exactly-once

Inboxes deduplicate `eventRef`s per consumer, yet domain state must commit cleanly alongside separate idempotency/reconciliation for external side effects. Sending email before recording inbox risks duplicates on crash; recording inbox first risks silent drops if the provider fails.

### 26.5. Lifecycle barriers need their own retention

Ledgers/version guards stop stale replays, while `scoped_record_ref` stays linkable to individuals. Data owners must define retention limits, restricted access, and eventual cleanup rather than hoarding ledgers indefinitely.

## 27. Spring Boot producer: define DTOs instead of publishing `Customer`

**Java skeleton for Spring Boot**, not a standalone runnable app; domain interfaces must be implemented and integration-tested.

~~~java
public record AppointmentConfirmedEvent(
        String eventType,
        int eventVersion,
        String eventRef,
        String appointmentRef,
        long sourceVersion,
        Instant occurredAt
) {}

@Service
public final class BookingEventService {

    private final BookingAuthority bookingAuthority;
    private final BookingRepository bookingRepository;
    private final ApprovedMessageContract messageContract;
    private final MinimalOutboxRepository outbox;

    public BookingEventService(
            BookingAuthority bookingAuthority,
            BookingRepository bookingRepository,
            ApprovedMessageContract messageContract,
            MinimalOutboxRepository outbox) {
        this.bookingAuthority = bookingAuthority;
        this.bookingRepository = bookingRepository;
        this.messageContract = messageContract;
        this.outbox = outbox;
    }

    @Transactional
    @PreAuthorize("hasAuthority('booking:confirm')")
    public String confirmAppointment(
            Authentication principal,
            String appointmentRef) {

        VerifiedBookingScope scope =
                bookingAuthority.requireCurrent(
                        principal,
                        appointmentRef,
                        "APPROVED_BOOKING_REMINDER"
                );

        BookingCommitResult changed =
                bookingRepository.confirmWithinScope(scope);

        AppointmentConfirmedEvent event =
                new AppointmentConfirmedEvent(
                        "AppointmentConfirmed",
                        2,
                        changed.serverIssuedEventRef(),
                        changed.appointmentRef(),
                        changed.newSourceVersion(),
                        changed.committedEventTime()
                );

        // Contract verifies fields, schema, purpose,
        // key/header policies, and data classification.
        messageContract.requireApproved(event, scope);

        // Never write CustomerDTO/email/phone/notes into outbox.
        // Business mutation and outbox share one transaction.
        outbox.appendMinimal(event, scope.safeScopeRef());

        return event.eventRef();
    }
}
~~~

### 27.1. Mandatory components to implement

- Trusted authentication/authorization and tenant/record scoping.
- Data owner approval of purpose and consumers.
- Real DB transactions spanning business rows and outbox writes.
- Unique `eventRef`/versions with concurrency and idempotency handling.
- Contract/serializer tests inspecting real message values, keys, and headers.
- Outbox ACLs/retention and trusted relays.
- Scoped broker identities, topic/queue permissions, and network/TLS security.
- Zero raw payload logging and complete downstream copy inventories.

`@Transactional` here does not make broker publishing atomic: publishing happens **afterwards** via a separate relay.

### 27.2. Never serialize raw business DTOs

A `CustomerDTO` might gain `secondaryEmail` later. Sending the entity straight via `KafkaTemplate` lets serializers silently widen the payload. Explicit event records + strict output contracts prevent schema-drift surprises.

### 27.3. Tenant/record scope never comes from client headers

Producers emit events only after `BookingAuthority` validates actor, record, and purpose. Consumers must still recheck live state rather than treating broker arrival as complete business authorization.

## 28. Spring Boot consumer: verify prior to side effects

Consumer accepts reference-only events, checks live source/policy state, and minimizes logging.

~~~java
@Component
public final class ReminderEventConsumer {

    private final ReminderPolicyAuthority policy;
    private final ReminderIdempotencyService idempotency;
    private final AuthorizedReminderDispatcher dispatcher;
    private final SafeConsumerAudit audit;

    public ReminderEventConsumer(
            ReminderPolicyAuthority policy,
            ReminderIdempotencyService idempotency,
            AuthorizedReminderDispatcher dispatcher,
            SafeConsumerAudit audit) {
        this.policy = policy;
        this.idempotency = idempotency;
        this.dispatcher = dispatcher;
        this.audit = audit;
    }

    @KafkaListener(
        topics = "booking-reminder-events",
        groupId = "approved-reminder-worker"
    )
    public void onEvent(AppointmentConfirmedEvent event) {

        // Schema/error handlers must reject out-of-contract fields.
        policy.requireTrustedContract(event);

        CurrentReminderDecision decision =
                policy.requireCurrentPermittedReminder(
                        event.appointmentRef(),
                        event.sourceVersion(),
                        "APPROVED_BOOKING_REMINDER"
                );

        if (decision.isSuppressedOrExpired()) {
            audit.recordMetadataOnly(
                    event.eventRef(),
                    "SUPPRESSED_BY_CURRENT_POLICY"
            );
            return;
        }

        if (idempotency.alreadyCompleted(
                event.eventRef(),
                decision.actionRef())) {
            return;
        }

        // Dispatcher governs recipient/purpose and handles
        // provider-level idempotency/reconciliation.
        dispatcher.sendApprovedReminder(decision);

        idempotency.recordCompletion(
                event.eventRef(),
                decision.actionRef());
        audit.recordMetadataOnly(
                event.eventRef(),
                "ACTION_COMPLETED"
        );
    }
}
~~~

### 28.1. Does not yet guarantee exactly-once external delivery

A crash window exists between `sendApprovedReminder` and `recordCompletion`. Retries risk duplicate emails; marking completion early risks silent missed sends. Production needs state machines, provider idempotency where available, bounded retries, reconciliation, and explicit policies for duplicates/unknowns.

### 28.2. ACKs/offsets depend on container config

This example omits manual ack handling. Spring Kafka commit/ack behavior depends on listener containers, error handlers, transactions, and configs. Run integration tests covering exceptions, suppressions, timeouts, and restarts—never assume returning from the method erases broker records.

### 28.3. Dead-letter handlers often clone original payloads

Frameworks frequently write DLT records with original keys, values, and headers alongside error metadata. Test `DeadLetterPublishingRecoverer`, serializers, and header handling per version; DLQs need distinct classifications, ACLs, and retention. If a metadata-only DLQ is required, test the **actual transformation** rather than merely logging `errorCode`.

### 28.4. Stale versions and current authorization

If an event carries `sourceVersion` 19 while source is at 22, suppress, coalesce, or read current authorized state per purpose. Never use an old email from a replayed event merely because it was valid at publish time.

### 28.5. Treat DLQ content as untrusted data

Poison messages may hold malformed structures, untrusted fields, or crafted payloads trying to hijack workflows. Redrives must verify origin, schema, tenant, version, and current permissions—never execute directives straight from message strings.

## 29. Pseudocode: publish, retry, redrive, and deletion

~~~text
publishMinimalEvent(actor, recordRef, purpose):
    principal = authenticate(actor)
    source = sourceRegistry.requireAuthorized(principal, recordRef, purpose)
    contract = eventContracts.requireApproved(purpose, source.classification)

    payload = contract.projectApprovedFields(source)
    key = contract.makeApprovedOpaqueRoutingKey(source)
    headers = contract.buildSafeHeadersWithoutSecrets()

    if anyUnknownFieldOrUnauthorizedRecipient(payload, key, headers):
        return DENY("UNAPPROVED_MESSAGE_CONTENT")

    writeBusinessChangeAndMinimalOutboxInOneTransaction(
        source, payload, contract.version
    )
    return ACCEPTED_WITH_EVENT_REF

consumeMinimalEvent(event, workload):
    verifyTrustedWorkloadAndEventOrigin(workload, event)
    schema = eventContracts.requireCurrentAcceptedVersion(event)
    rights = currentAuthority.requireConsumerPurpose(workload, schema.purpose)
    state = authoritativeSource.requireCurrentScopedState(
        event.recordRef, rights
    )

    if state.deletedOrRestricted or event.sourceVersion is staleForbidden:
        auditSafeMetadata("SUPPRESSED_STALE_OR_RESTRICTED")
        return DISPOSITION_SUPPRESSED

    if state.holdOnly and businessUseNotPermitted:
        return DISPOSITION_RESTRICTED

    if inbox.seenValidAction(event.eventRef, workload):
        return ALREADY_HANDLED

    action = prepareIdempotentSideEffect(state, schema)
    result = executeWithApprovedRecipient(action)
    recordOutcomesWithoutPayload(result)
    return SUCCESS_OR_UNKNOWN_BY_PROVENANCE

handleFailure(event, failure):
    reason = sanitizeErrorToCode(failure)

    if transient and retryBudgetAvailable and purposeStillValid:
        enqueuePolicyBoundRetry(event.safeRef, reason)
    else:
        quarantineInRestrictedDeadLetterLifecycle(event, reason)

    neverPublishRawStackTraceOrSecretAsHeader()
    reportPerLocationCopyInventory()

redriveDeadLetter(caseApproval):
    requireAuthorizedOperatorAndScopedApproval(caseApproval)
    event = restrictedDlq.loadBySafeReference(caseApproval.eventRef)
    verifyActualPayloadSchemaTenantProducerAndPurpose(event)
    verifySourceVersionDeletionLedgerAndAllowedRecipient(event)
    if staleOrUnauthorized:
        suppressAndDispositionUnderRetentionPolicy(event)
    else:
        reenqueueWithBoundedIdempotencyAndAudit(event)

onCorrectionOrDeletion(recordRef, changeVersion):
    commitAuthoritativeSourceChange(changeVersion)
    updateTrustedCurrentPolicyOrDeletionLedger(changeVersion)
    blockStaleSensitiveConsumerActions()
    notifyDerivedStoresVendorsAndCacheOwnersForCleanup()
    reviewBrokerRetryDlqAndBackupCopiesUnderActualConstraints()
    recordScopedVerificationAndUnknowns()
~~~

### 29.1. Two independent permission gates

Producers govern **which fields may be emitted**; consumers govern **which actions remain permitted**. Broker ACLs never capture full business purpose.

### 29.2. Never turn DLQs into raw-data retrieval APIs

Restrict and audit `loadBySafeReference`. Normal operators need only metadata; raw inspection requires case approvals and restricted workspaces.

### 29.3. Unpurged broker logs still require suppression

While PII remains in logs within retention windows, block consumers from misusing it. Report **`USE_RESTRICTED`** rather than **`ERASED`**, tracking copies awaiting disposal separately.

## 30. Broker-specific checklists and configuration limits

### 30.1. Kafka

- Topic classifications, consumer groups, and ACLs.
- Keys/headers free of unneeded direct PII.
- Topic time/size retention and segment cleanup.
- Cleanup policies (`delete`, `compact`, or combined) aligned with design.
- Tombstones, compaction delays, and historical records.
- Producer retries, transactions, consumer offsets, and replays.
- Replication factors, mirroring, and cross-region policies.
- DLT/retry topics and error serializers.
- CDC/Connect tasks and bootstrap snapshots.
- Backups/archives, metadata-only logs, and schema versions.

### 30.2. RabbitMQ

- Exchanges, queue bindings, and consumer identities.
- Durable queues, persistent messages, and queue-type semantics.
- ACK/NACK/requeue behaviors.
- Message/queue TTLs, dead-letter policies, and expiration.
- Quorum replicas, disk persistence, and backups.
- Retry loops and poison handling.
- Monitoring/admin UI access vs. raw message browsing.

### 30.3. SQS and managed queues

- Scoped IAM roles for send, receive, delete, purge, and redrive.
- Queue encryption, KMS access, and TLS.
- Bodies, attributes, message group IDs, and deduplication IDs.
- Visibility timeouts, redelivery, and `DeleteMessage`.
- DLQ redrive and age/retention semantics per queue type.
- Account/region/cross-region policies and vendor logging.
- Retention/disposal claims aligned with real evidence and provider docs.

### 30.4. Never copy configs blindly across brokers

Kafka offset commits, RabbitMQ ACKs, and SQS `DeleteMessage` carry distinct semantics, as do TTLs, payload visibility, replays, and backups. Derive guarantees solely from **your exact broker, version, configuration, and integration tests**.

### 30.5. Managed service defaults are not valid retention policies

Owners must know live settings, limits, alternatives, backup rules, admin access, and verifiable deletion windows—never treat cloud vendor defaults as organizational policy.

## 31. Evidence: what is clean and where do copies linger?

| Location | Valid evidence | Cannot infer |
|---|---|---|
| Producer payload | Serialized contract tests | That consumers don't log payloads |
| Outbox | Scoped row cleanup/status | That WALs/backups are erased |
| Kafka topic | Scoped segment/retention evidence | ACK = deleted |
| Compacted topic | Tombstone/compaction progress | Instant secure erasure |
| RabbitMQ queue | Queue/ACK/disposal mechanics | Zero backup/log copies |
| SQS queue | API/disposition evidence | All downstream erased |
| Retry/DLQ | Per-message disposition/retention | Main topic expiry clears DLQ |
| Consumer cache | Purge/version verification | Broker data is gone too |
| Analytics/search | Dataset/index verification | ML model weights forgot data |
| Vendor | Contractual attestation | Request ACK equals verified erase |
| Backups/snapshots | Policy/restore guard tests | Immediate per-record deletion |
| Audits/APM | Metadata-only checks/expiry | Encryption permits logging raw PII |

### 31.1. Multi-dimensional status

~~~json
{
  "eventRef": "event-demo-009",
  "sourceState": "CORRECTED",
  "consumerUseState": "SUPPRESSED_STALE",
  "mainBrokerState": "RETENTION_PENDING",
  "retryQueueState": "VERIFIED_ABSENT_FOR_SCANNED_SCOPE",
  "deadLetterState": "CLEANUP_PARTIAL",
  "vendorCopyState": "UNKNOWN",
  "backupCopyState": "RETAINED_UNDER_APPROVED_BACKUP_POLICY",
  "overallDeletionClaim": "PARTIAL_WITH_LIMITATIONS",
  "policyVersion": 4
}
~~~

### 31.2. Never use “empty queue” as system-wide proof

A zero queue depth may mean messages are in-flight/invisible, routed elsewhere, or unobservable due to permissions. An empty DLQ never proves replicas, backups, or vendor copies vanished; state actor, scope, and timestamp in verification records.

### 31.3. Record disposal and usage rights are independent

A Kafka message still sitting in an un-expired segment while blocked by consumer policy gates is **protected from misuse**, yet that valuable control does not prove raw bytes are erased.

### 31.4. Evidence must never copy payloads

Store event/policy/consumer/verification references, error classes, and outcomes—never attach raw DLQ dumps as proof. Where raw inspection is strictly needed, enforce case-scoped controls and approved disposal.

## 32. Threat model: how can PII in queues leak?

Threat models must document **assets, actors, trust boundaries, data flows, purposes, threats/accidental failures, controls, and residual risks**. Look beyond attackers: an exception handler accidentally logging bodies causes exposure too.

| Scenario | Root cause | Impact | Control |
|---|---|---|---|
| Full `CustomerDTO` in domain event | Whole-entity serialization | Multiple services receive unneeded PII | Explicit minimal DTOs |
| Email in Kafka key | Address-based partitioning | Stable cross-topic identity | Opaque scoped routing keys |
| Token in message headers | Copied HTTP headers | Credential leak | Strict header allowlists |
| PII in trace baggage | Auto-propagation | Spreads to APM and vendors | Safe trace contexts |
| Cross-tenant message | Untrusted `tenantId` | Cross-tenant side effects | Trusted current scoping |
| Overbroad consumer ACL | Shared read-all credentials | Bulk topic exports | Least privilege |
| New consumer granted whole topic | Unreviewed backlog | Historical PII sharing | Consumer purpose approvals |
| Cross-region topic mirror | Unchecked DR setup | Unreviewed transfers | Region/vendor registries |
| Public broker backup | Misconfigured storage ACL | Full data copy exposure | Backup access/security |
| DLQ holding raw JSON | Default error handler | Extended PII lifespan | Restricted DLT/metadata policy |
| Exception message holds raw note | Debug formatting | Log/ticket leaks | Safe error codes |
| Infinite retries | Unbounded retry loops | Prolonged PII lifespan | Deadlines, owners, quarantine |
| Replay after deletion | Unchecked offset reset | Reappearance / wrong emails | Deletion ledger / version gates |
| Stale event overrides live data | Out-of-order delivery | Stale PII restored | Monotonic `sourceVersion` guards |
| CDC before-images | Default changelog mode | Discloses prior emails | Producer-side filtering |
| CDC bootstrap snapshot | Full-table dump | Mass exposure | Snapshot/source scope reviews |
| Stable hashed customer ID | Misunderstood pseudonym | Linkage attacks | Key/purpose scoping |
| Email in metric labels | Debug convenience | PII inside TSDB | Low-cardinality safe labels |
| Outbox stores raw entity | “Reliable publish” shortcut | Out-of-scope DB copy | Minimal outbox payloads |
| Ops UI exposes raw DLT | Over-privileged ops | Insider/accidental reads | JIT break-glass access |
| Consumer ignores unknown fields | Wide forward serializer | Schema drift leaks | Strict producer contracts |
| Compaction mistaken for deletion | Async compaction | False erasure claims | Scope-limited verification |
| Offset commit mistaken for purge | Misread offset semantics | Old data stays readable | Broker lifecycle awareness |
| SQS visibility mistaken for delete | Redelivery semantics | Duplicate processing/PII | Proper ACK/delete flows |
| RabbitMQ requeue loops | Poison messages | Long-lived copies/log spam | Bounded retries |
| Treating broker encryption as enough | Transport/disk focus | Authorized oversharing | Purpose and minimization |
| Source revoked mid-retry | Stale approval | Unauthorized actions | Pre-effect re-evaluation |
| Provider timeout post-send | Ambiguous outcome | Duplicate external dispatches | Idempotency/reconciliation |
| Restore replays pre-tombstone backup | Stale snapshot | Deleted PII resurrects | Reapply current policy ledgers |
| AI provider gets raw support notes | Purpose creep | Inferred sensitive leaks | Pre-ingest projections |
| Log retention outlives sources | Unbounded observability | Extra PII copies | Metadata-only logging |
| Queue/topic type change | Altered broker semantics | Wrong TTL/cleanup beliefs | Config regression tests |
| Purge ignores legal holds | Blanket purge jobs | Evidence destroyed | Hold-aware disposal |
| Secrets in raw DLQ payload | Default exception handling | Credential compromise | Safe DLQs + rotation runbook |
| Vendor ACK taken as deletion proof | Unverified claim | Faulty compliance evidence | Per-recipient attestations |
| Identity leaks in partition keys | User-driven routing | Metadata disclosure | Scoped opaque keys + lifecycle |
| Queue exported to test envs | Reusing production fixtures | PII in CI/dev | Synthetic test data controls |
| Unowned broker mirrors | Missing inventory | Shadow copies | Discovery/ownership workflows |

### 32.1. Risk spans each field and the entire envelope

A payload holding only `appointmentRef` reduces direct risk, yet if keys, baggage, or error envelopes carry emails, **the message is not minimized**. Inspect full envelopes plus retry/DLT variants.

### 32.2. Distinguish read capability from confirmed breach

An overly broad ACL is an exposure risk; confirming actual unauthorized reads requires log/audit/network evidence. Never claim every customer was breached—nor claim zero exposure—if logging is absent.

### 32.3. Redrives and restores are high-risk actions

Operators can pump millions of records into a new consumer. Replays require purpose, scope, owner, limits, current policy checks, and downstream monitoring—never treat “just re-running messages” as non-transfer activity.

## 33. PII in queues test suite — 100 scenarios

Test using **synthetic data, fake tenants, approved test brokers/topics, and mock providers**. Never inject raw production payloads into CI. Every PASS must specify environment and scope—avoid extrapolating sandbox results blindly to production.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Unauthenticated producer | Publish blocked |
| T02 | Actor lacks matching purpose | DENY |
| T03 | Tenant A emits tenant B record | DENY |
| T04 | Client self-asserts `tenantId` | Grants zero authority |
| T05 | New consumer lacks approved purpose | ACL denied |
| T06 | Service account uses read-all topics | Least-privilege check fails |
| T07 | Monitoring account browses raw payloads | DENY |
| T08 | Operator with restart rights requests raw DLQ | Separate approval required |
| T09 | Topic created in unapproved region | Policy gate blocks |
| T10 | New Kafka mirror missing recipient registry | Review triggered |
| T11 | Producer sends full `CustomerDTO` | Contract fails |
| T12 | Event value includes out-of-allowlist `contact_email` | Rejected |
| T13 | Payload hides phone inside nested JSON | Rejected |
| T14 | Message key is an email | Rejected |
| T15 | Partition key uses durable advertising ID | Linkability review |
| T16 | Header carries access token | Rejected / incident triggered |
| T17 | Header carries raw customer name | Rejected |
| T18 | Trace `baggage` holds email | Safe-tracing test fails |
| T19 | Topic name contains user email | Naming policy fails |
| T20 | `eventRef` resolves user via registry | Governed as linkable ref |
| T21 | Hashed email labeled anonymous | Claim rejected |
| T22 | Free-text note contains schema-unclassified PII | Restricted/reviewed |
| T23 | Producer adds `secondaryEmail` in schema change | Unknown field rejected |
| T24 | Consumer ignores unknown fields while broker stores PII | Producer gate fails |
| T25 | Serializer auto-attaches request metadata | Actual-envelope test fails |
| T26 | Legacy event schema no longer approved | Old version reviewed/restricted |
| T27 | CDC before-image carries old email | Filtering/privacy review |
| T28 | CDC source adds sensitive column | Connector schema drift alert |
| T29 | Unneeded full-customer CDC snapshot | Scope/minimization fails |
| T30 | Logical tombstone retains raw key | Key classification test catches |
| T31 | Outbox holds raw customer JSON | Fails |
| T32 | Outbox minimal while logger dumps raw payload | Logging check fails |
| T33 | Relay crashes right after publishing outbox row | Duplicates handled safely |
| T34 | Relay awaits broker ACK before marking published | Idempotent retry succeeds |
| T35 | Relay marks published before broker receives | Reliability test fails |
| T36 | Consumer receives duplicate `eventRef` | Idempotent business effect |
| T37 | External email succeeds yet client times out | UNKNOWN/reconcile; no blind resend |
| T38 | Inbox written before provider fails | Design prevents silent lost actions |
| T39 | Provider lacks idempotency | Bounded/reconciled delivery |
| T40 | Event v19 arrives after v21 | Stale event suppressed |
| T41 | Source delete v22 followed by stale upsert v20 | Zero resurrection |
| T42 | Producer `eventTime` forged by client | Trusted version/time rules enforce |
| T43 | Consumer trusts `policyApproved` header alone | Live authority check required |
| T44 | Notification preference just revoked | Zero stale reminder sent |
| T45 | Contact email updated while v19 remains on broker | Current authorized recipient used |
| T46 | Consumer source lookup hits outage | Fails safe / retries within purpose |
| T47 | Consumer runs untenant-scoped SQL | DENY / test fails |
| T48 | Multi-tenant topic with broad consumer creds | Partition/ACL review |
| T49 | Multi-tenant DLQ offers raw browse UI | Segregation/auth fails |
| T50 | Business event embeds credentials | Rejected + secret incident workflow |
| T51 | Kafka consumer offset committed | Payload never claimed deleted |
| T52 | Kafka topic retention passed while segments remain | Scoped disposal pending |
| T53 | Compacted Kafka topic still holds old record | Never claim instant erasure |
| T54 | Tombstone emitted while backups retain raw | Deletion marked PARTIAL |
| T55 | Key compacted yet analytics cache retains it | Downstream review |
| T56 | Kafka partition replicas span regions | Region/retention review |
| T57 | RabbitMQ ACK succeeds | Never claim all copies erased |
| T58 | RabbitMQ NACK requeue loop | Bounded retries/poison policy |
| T59 | RabbitMQ DLX forwards raw body | DLQ treated as sensitive |
| T60 | RabbitMQ TTL expires into DLQ keeping original | Separate retention verified |
| T61 | SQS `ReceiveMessage` without `DeleteMessage` | Message redeliverable |
| T62 | SQS visibility timeout expires mid-job | Duplicates handled cleanly |
| T63 | SQS `DeleteMessage` succeeds | Never claim vendor/log erasure |
| T64 | Wrong SQS DLQ retention assumed across queue types | Config-specific tests catch |
| T65 | Overbroad SQS redrive role | IAM denied/reviewed |
| T66 | SQS queue attributes hold raw email | Metadata minimization fails |
| T67 | Failed messages enter unowned retry topic | Restricted/escalated |
| T68 | DLQ retains PII past policy | Retention review |
| T69 | Exception handler logs raw payload in stack trace | Logging check fails |
| T70 | Retry handler logs `record.value` | Logging check fails |
| T71 | Error envelope holds original `Authorization` header | Rejected + credential rotation |
| T72 | DLT serializer clones raw headers | Restricted/dedicated controls |
| T73 | Operator pastes raw DLQ into ticket | Incident containment/training |
| T74 | Unapproved redrive of poison message | Denied |
| T75 | Full-topic offset replay post-consent revocation | Current policy suppresses |
| T76 | Historical event replayed to new consumer | Consumer purpose review |
| T77 | Kafka topic restored from legacy backup | Deletion/version policies reapplied |
| T78 | Broker archive retains deleted email | Evidence marked PARTIAL |
| T79 | Consumer cache serves stale contact | Versioning/invalidation fails |
| T80 | BI warehouse re-imports deleted records | Ledger guard blocks |
| T81 | AI/RAG index keeps chunk from old support note | Downstream deletion review |
| T82 | Embeddings assumed anonymous | Classification challenge |
| T83 | Vendor receives raw event outside schedule | Transfer policy fails |
| T84 | Cloud DLP scanner retains sample message | New processor lifecycle tracked |
| T85 | Public broker cluster endpoint | Network policy fails |
| T86 | Broker TLS lacks peer verification | Connection test fails |
| T87 | Consumer workload runs broker-admin creds | Least-privilege check fails |
| T88 | KMS key rotation claimed as secure erasure | False-claim test rejects |
| T89 | Unapproved broker snapshot shared across accounts | Storage access incident |
| T90 | Backup restore DLQ redrives every event | Policy/approval gate blocks |
| T91 | Audit uses email as metric label | Privacy/cardinality check fails |
| T92 | Tracing puts customer IDs in `baggage` | Sanitization fails |
| T93 | Debug sampling logs full request/response | Logging policy fails |
| T94 | Empty DLQ cited as proof all copies gone | Ungrounded claim rejected |
| T95 | Verifier lacks read access to protected topic | Reported UNKNOWN, not VERIFIED |
| T96 | Janitor purges during active legal hold | Hold-aware block stops purge |
| T97 | Retention-only data fed to AI consumer | Purpose gate denies |
| T98 | Tests check main Kafka topic only, skipping retries/DLQ | Coverage marked PARTIAL |
| T99 | CI tests use production PII fixtures | Synthetic policy fails |
| T100 | Consumer ACKed, archive & vendor copies remain | Multi-dimensional status PARTIAL |

### 33.1. Test layering

**Policy tests:** purpose, classification, actors, consumers, tenants, field/key/header allowlists, retention, and recipients.

**Serializer/schema tests:** real bytes, nested JSON, new fields, trace headers, error envelopes, and DLT serialization.

**Broker integration tests:** ACLs/TLS, Kafka retention/compaction/offsets, RabbitMQ ACKs/NACKs/TTLs/DLX, SQS visibility/deletes/redrives.

**Workflow tests:** outbox/relay crashes, consumer duplicates, ordering, `sourceVersion`, consent/correction/deletion, provider timeouts, and idempotency.

**Lifecycle tests:** DLQs/retries, backups/archives, vendor copies, restores, replays, holds, and data lineage.

### 33.2. Scoped test evidence example

~~~text
TEST_ID: T45
ENVIRONMENT: isolated-reminder-messaging-test
DATA: synthetic booking, contact.demo@example.test
SOURCE_VERSION: 22
STORED_EVENT_VERSION: 19
EXPECTED: outdated recipient not used after correction
OBSERVED: current-state gate suppressed stale payload
RESULT: PASS_FOR_STAGED_CONSUMER_VERSION_GATE
LIMITATIONS: production provider, broker archives and backups not inspected
~~~

Never treat a passing consumer test as proof all PII was physically wiped from topics, DLQs, logs, and vendors.

### 33.3. Negative tests need diverse actors

Test unauthorized producers, read-all consumer roles, wrong tenants, monitoring-only operators, unapproved DLQ redrive actors, and provider timeouts. Never inject real customer PII just to “prove an unauthorized user can read it.”

### 33.4. Synthetic data catches PII leaks safely

Use `.test` domain emails, fake phones/IDs, synthetic sensitive free-text patterns, v19/v22 events, and multiple synthetic tenants. Still apply retention to CI/log outputs—and never embed real secret credentials in tests.

## 34. Incident runbook: when PII lands improperly in queues

### 34.1. Incident A — Producer emits full `CustomerDTO` instead of minimal event

**Scenario:** A new release swaps `AppointmentConfirmedEvent` for serialized `CustomerDTO`; messages include emails, phones, and notes while consumers only need appointment refs.

**Containment**

1. Halt or roll back the oversharing producer path per authority and risk.
2. Never blindly wipe whole topics or DLQs if legitimate events or legal holds exist.
3. Freeze new consumer credentials and audit existing readers.
4. Keep raw events out of issue trackers and chat.
5. Preserve metadata: `eventRef`, schema version, topic, offset/range, deployments, policies, and access logs.

**Scope and impact**

1. Identify which sensitive fields serialized across **values, keys, headers, and middleware envelopes**.
2. Determine start/end timestamps, topics, partitions, replicas, and broker mirrors.
3. Check retries/DLQs, outboxes, APM, audits, ETL, BI, analytics, and vendor sinks.
4. Scope affected tenants, records, and data categories via authorized queries without making extra dumps.
5. Security, privacy, legal, and data owners evaluate obligations and real exposure.

**Remediation**

1. Restore explicit approved event schemas and source-side projections.
2. Reconcile consumers, topic/segment retention, and copies under policy, holds, and broker constraints.
3. If payloads held secrets, trigger secret rotation/incident workflows.
4. Restrict/correct downstream copies and instruct vendors per contracts.
5. Add actual serialized byte tests, schema drift gates, and strict allowed-consumer checks.
6. Record `VERIFIED_FOR_SCOPE`/`PARTIAL`/`UNKNOWN`, owners, and next actions per sink.

### 34.2. Incident B — DLQ holds PII inside stack traces and error headers

1. Restrict DLQ browse/redrive grants; review reader roles and shared dashboards.
2. Stop exception handlers from emitting further raw copies where authorized.
3. Avoid mass deletion before checking holds and recovery requirements.
4. Inventory original payloads, headers, broker replicas, logs, screenshots, and incident tickets.
5. Replace error envelopes with safe codes/metadata; decide whether to block redrives.
6. Set DLQ retention and disposal with assigned owners and policy deadlines.
7. Test poison messages, nested JSON, serializer behavior, and instrumentation.
8. Report cleanup accurately in scope—never equate “empty DLQ” with erasing all copies.

### 34.3. Incident C — Replay sends reminders to old email post-correction

1. Pause affected replays, redrives, or notification dispatches.
2. Check source correction timestamp/version and processed message versions.
3. Verify current authorization, notification preferences, and record scope.
4. Trace actual provider side effects and real recipients from evidence, not Kafka ACKs.
5. Implement `sourceVersion`/current-state gates and idempotency—never fixed `sleep` delays.
6. Test out-of-order updates, duplicates/retries, and failovers.
7. If data went to wrong recipients, engage security/privacy/incident owners per obligations.
8. Keep audit logs metadata-only rather than circulating old/new emails.

### 34.4. Incident D — Kafka retention expired while mirrors/vendors still hold messages

1. Inventory source topics, mirrors, replicas, Connect jobs, analytics sinks, and backups.
2. Map broker cleanup semantics per copy; separate segment deletion from downstream records.
3. Review regions, subprocessors, contracts, and authorized contacts.
4. Restrict access or pause external syncs if usage violates policy.
5. Submit scoped cleanup requests per sink matching retention and holds.
6. Where per-record erasure is unsupported, document compensating controls and limits.
7. Verify using target-specific methods rather than main topic offsets.
8. Mark PARTIAL while vendor or backup evidence remains incomplete.

### 34.5. Incident E — Consumer uses read-all credentials across tenants

1. Restrict or revoke compromised/overbroad consumer credentials per change process.
2. Identify consumers, topics, read histories, and potential exports.
3. Audit producer tenant scopes, consumer identities/purposes, broker ACLs, and query paths.
4. Enforce cross-tenant isolation via per-workload/topic ACLs or topology splits plus current-state auth.
5. Investigate external destinations, warehouses, and BI exports if any.
6. Test tenant A/B actors, forged headers, shared DLQs, and historical replays.
7. Rotate secrets and add detections for anomalous reads.
8. Communicate exposure risks and evidence accurately—avoid claiming either total breach or zero exposure if logs are missing.

### 34.6. Incident F — Broker restore resurrects deleted PII

1. Isolate the restored environment and pause consumers/CDC replays.
2. Load current correction, deletion, retention, and hold ledgers from trusted sources.
3. Identify snapshot timestamps, topics/partitions, subscribers, and pending retries.
4. Block old events from recreating source rows, caches, indexes, or outbound emails.
5. Apply version barriers, scoped suppression, and approved lifecycle cleanups.
6. Test using synthetic old-upsert + new-delete sequences.
7. Verify per-topic, DLQ, and downstream stores with authorized checks.
8. Resume only after security/data owner sign-off, documenting remaining unknown copies.

### 34.7. Incident G — SQS DLQ redrive triggers duplicate vendor dispatches

1. Pause duplicate-causing redrive or dispatch paths where authorized.
2. Correlate message/group/deduplication refs and provider request IDs.
3. Review visibility timeouts, consumer ACKs, and current policy.
4. Determine whether providers already processed calls; timeouts do not prove failure.
5. Add provider-side idempotency where supported, alongside reconciliation and bounded retries.
6. Strip raw recipient data from DLQs and tracing.
7. Test crash windows, repeated redrives, and updated recipients.
8. Report distinct statuses: queue disposition, external action outcomes, and PII copy handling.

### 34.8. Incident H — PII spills into OpenTelemetry/APM

1. Identify affected fields across span attributes, `baggage`, exception logs, and sampling/exporters.
2. Disable or fix injection paths without unnecessarily blinding all telemetry.
3. Inventory impacted log stores, provider regions, exports, and user access.
4. Handle stored copies per retention, privacy, incident policies, and vendor contracts.
5. Switch to safe `eventRef`, topic, schema, `errorCode`, and retry status.
6. Prohibit emails/customer IDs in metric labels.
7. Add tests covering auto-instrumentation, exception paths, and MDC propagation.
8. Document scope, evidence, and limits when providers lack per-record purge.

### 34.9. Sample closure note

> Replaced producer with the approved minimal event; tightened broker ACLs and DLQ access. Verified staging topics and restricted DLQ within declared scope, while APM vendor logs, broker backups, and events synced to BI remain under inspection. **Incident status: PARTIAL_WITH_OWNER_AND_REVIEW.** Physical erasure across all copies cannot yet be concluded.

## 35. Case study: multi-tenant booking platform with Kafka and notification vendor

**Hypothetical architecture:** Spring Boot booking API, PostgreSQL, transactional outbox, Kafka, RabbitMQ for internal jobs, SQS for cloud vendor integration, Redis, notification provider, BI data warehouse, and RAG/search. Multi-tenant schema:

~~~text
appointments(
    appointment_id,
    tenant_id,
    customer_ref,
    start_at,
    status,
    source_version,
    contact_email,
    phone_number,
    free_text_notes
)

notification_preferences(
    customer_ref,
    tenant_id,
    reminder_allowed,
    updated_at,
    policy_version
)

messaging_outbox(
    event_ref,
    purpose_ref,
    source_version,
    payload_minimal,
    state
)
~~~

### 35.1. Weaknesses in initial design

- Booking API emits `AppointmentConfirmed` carrying full `CustomerDTO`.
- Kafka keys hold `email` across multi-tenant topics.
- BI service account holds read access over all `booking.events`.
- Retry handlers route raw records + stack traces into long-retention DLQs.
- Error logs print `record.value()` while trace baggage holds `customerRef`.
- Notification worker reads contact addresses from old cached event payloads.
- Kafka Connect mirrors raw events to an analytics cluster in another region.
- Consumer rebuilds from backups replay pre-correction/pre-deletion events.
- QA downloads production DLQs to laptops to debug failures.
- No owners exist for mirrors, DLQs, APM vendors, or CDC topics.

### 35.2. Business purposes to separate

| Consumer/purpose | Strictly needed data | Unneeded |
|---|---|---|
| Booking confirmation | `eventRef`, `appointmentRef`, version | Full customer profile |
| Reminder scheduler | Authorized appointment summary, approved reminder preference | Marketing data, raw support notes |
| Notification delivery | Contact verified at dispatch time | Full history or ID documents |
| BI reporting | Aggregate status/time buckets | Raw emails and phones |
| Support case workflow | Case-specific technical fields | All customers, unrelated notes |
| AI/RAG support | Approved text context post-ACL checks | Raw all-ticket CDC streams |
| Messaging monitoring | Topic, consumer lag, safe error classes | Full payloads |
| Privacy lifecycle coordinator | Record/version/decision refs | Raw deleted personal data |

### 35.3. New payload and processing scope

Producers switch to reference-only events:

~~~json
{
  "eventType": "AppointmentConfirmed",
  "eventVersion": 2,
  "eventRef": "evt-demo-21",
  "appointmentRef": "appt-demo-44",
  "sourceVersion": 19,
  "occurredAt": "2026-11-30T08:00:00Z"
}
~~~

Broker topics allow only approved consumers. The reminder worker holds permission to look up **current `contact` and `reminderAllowed`**, without forwarding emails across public domain topics. BI subscribers consume separate curated aggregates rather than raw booking streams.

### 35.4. Contact handling at the delivery boundary

At dispatch time:

1. Worker authenticates its service identity.
2. Resolves `appointmentRef` and current tenant/record scope.
3. Reads authorized contact and preference per policy.
4. Compares `sourceVersion` against event state; suppresses stale sends when warranted.
5. Calls the approved notification provider with **strictly minimal dispatch fields**.
6. Applies idempotency/reconciliation to external dispatches.
7. Logs metadata audit: safe `eventRef`, provider request reference, outcome, and policy version.
8. Never logs raw emails/phones or full provider responses.

Email remains necessary for the **delivery purpose**, without spreading across every queue or BI/AI pipeline.

### 35.5. Message lifecycle through retries and DLQ

~~~mermaid
sequenceDiagram
    participant API as Booking API
    participant DB as DB + Minimal Outbox
    participant Relay as Event Relay
    participant K as Kafka
    participant W as Reminder Worker
    participant P as Current Policy/Source
    participant N as Approved Provider
    participant DLQ as Restricted DLQ

    API->>DB: Commit change + minimal event
    Relay->>DB: Read pending event
    Relay->>K: Publish eventRef, appointmentRef, sourceVersion
    K-->>Relay: Broker ack
    K->>W: Deliver event
    W->>P: Check current tenant, consent/purpose, version
    alt Allowed
        P-->>W: Current approved contact
        W->>N: Send minimal authorized reminder
        N-->>W: Outcome or ambiguous timeout
        W->>W: Idempotency/reconciliation decision
    else Not allowed or stale
        P-->>W: Suppress/restrict
    end
    opt Permanent processing failure
        W->>DLQ: Restricted message/error disposition
    end
    W-->>K: Commit offset per container semantics
~~~

**This diagram does not claim atomic exactly-once across Kafka and notification providers.** External timeouts yield UNKNOWN outcomes.

### 35.6. When a customer updates email after publish

Suppose version 19 sits in Kafka while live source version 22 holds an updated email. The consumer has no old email in the payload; it looks up current authorized contact and verifies whether the reminder still applies. If suppressed, it skips. Where legal workflows require historical snapshots, handle them through separate reviewed purposes and retention.

### 35.7. When a user requests deletion of certain data

Lifecycle coordinator:

1. Checks current purpose, retention, and legal holds.
2. Commits source change and trusted lifecycle version.
3. Blocks consumers from using stale PII out of scope.
4. Audits outboxes, main topics, retries/DLQs, and backup constraints.
5. Audits Redis, BI, feature stores, search, RAG, and vendor copies per lineage.
6. Executes approved cleanup/restrictions and logs per-sink evidence.
7. Verifies replays/restores cannot resurrect legacy records.
8. Keeps PARTIAL/UNKNOWN where broker backups or vendors lack full evidence.

### 35.8. Three architectural decisions to weigh

**One:** When only event notification is needed, reference-only payloads eliminate far more copies than full state transfer.

**Two:** When offline consumers genuinely need snapshots, enforce purpose-specific minimal schemas, restricted topics, and tight lifecycles—never broadcast `CustomerDTO` to every group.

**Three:** Where strict per-individual deletion rules apply, never assume a shared append-only log holding raw PII fits cleanly. Favor source lookups, scoped ephemeral channels, curated projections, and lower-sensitivity designs.

### 35.9. Honest outcome report example

~~~json
{
  "useCaseRef": "APPROVED_BOOKING_REMINDER",
  "producerContract": "VERIFIED_MINIMAL_FOR_TESTED_VERSION",
  "consumerCurrentStateGate": "PASSED_STAGED_TEST",
  "mainTopicRetention": "CONFIGURED_AND_REVIEWED",
  "restrictedDlq": "VERIFIED_FOR_TEST_SCOPE",
  "historicalRawEvents": "PARTIAL_LEGACY_BACKLOG",
  "brokerBackups": "REVIEW_PENDING",
  "notificationVendorCopies": "UNKNOWN_PENDING_OWNER",
  "overallDataProtectionStatus": "PARTIAL",
  "limitations": [
    "No claim of physical erasure across all replicas and backups",
    "No blanket assertion that external vendors deleted copies"
  ]
}
~~~

## 36. KPIs, SLOs, and operational accountability

| Metric | What to learn | Interpretation warning |
|---|---|---|
| Minimal contract coverage | Events with approved schemas/allowlists | Existing contracts don't prove serializer compliance |
| Direct PII publication count | Emails/phones/notes reaching brokers | Detectors suffer false negatives |
| Sensitive key/header incidence | PII in keys, baggage, attributes | Clean bodies alone aren't enough |
| Unknown classification events | Messages missing labels/owners | Zero may just mean missing scans |
| New consumer approval coverage | Consumer groups matching purpose | Approval doesn't replace ACLs |
| Cross-tenant negative test pass | Out-of-scope isolation enforced | Testing one path isn't enough |
| Broker ACL drift alerts | New grants / broad accounts | Do not auto-assume malicious intent |
| Unexpected topic mirroring | New regions/recipients | Hidden provider copies may remain |
| Retry backlog size/age | Delayed messages extending exposure | Look beyond main topics |
| DLQ age/owner coverage | Failure copies have lifecycles | Empty DLQ doesn't prove full purge |
| Poison replay incidents | Redrives triggering repeat failures | Never debug via raw payloads |
| Stale event suppression rate | Current-state gates blocking old actions | Does not mean broker erased bytes |
| Out-of-order correction incidents | Version handling effectiveness | Needs domain-specific semantics |
| Duplicate external action rate | Idempotency/reconciliation health | Broker ACKs don't solve timeouts |
| CDC before-image exposure | Old raw values leaking downstream | Check bootstrap snapshots too |
| Schema drift policy violations | Out-of-purpose new fields | Wire compatibility != privacy pass |
| Audit/APM raw PII rate | Logs cloning sensitive payloads | Audit metadata needs scoping too |
| Broker retention evidence | Main/retry/DLQ/backup lifecycles | Never claim per-record physical wipes |
| Deletion propagation coverage | Downstream copies addressed | Data inside trained ML models has limits |
| Restore reappearance pass | Legacy data blocked on unauthorized replay | Test production coverage separately |
| Vendor attestation backlog | Uncleared provider copies | ACK != verified erasure |
| Unknown copy backlog | Inventory blind spots | 0 unknown may reflect blind monitoring |
| Safe notification success | Workflows continue working | High delivery never excuses oversharing |
| Topic data volume reduction | Effectiveness of minimization | Tiny payloads can still hide secrets |
| Cost/latency gains | Operational efficiency | Never overrides valid purpose limits |

### 36.1. Separate operational SLOs from privacy SLOs

**Message delivery SLOs** track timely delivery; **current-policy gate SLOs** track blocking stale actions; **DLQ review SLOs** track resolving failure copies; and **cleanup evidence** tracks scoped disposal. Never drop authorization or hoard raw PII on brokers just to chase faster throughput.

### 36.2. Responsibility matrix

| Role | Responsibilities |
|---|---|
| Data owner | Classification, purpose, field necessity, lifecycle |
| Producer team | Minimal DTOs, source auth, outboxes |
| Broker/platform | ACLs/network/TLS, replication, retention, DLQs |
| Consumer owner | Current-state gates, tenant scoping, idempotency, side effects |
| SRE | Backlog/lag, restores, retries, operator access |
| Security | Access drift, threat models, DLP, incidents |
| Privacy/legal/records | Data processing grounds, holds, vendor/lifecycle reviews |
| Analytics/BI team | Data contracts, derived copies, exports |
| AI/RAG team | Text/embedding/prompt minimization, deletion |
| Vendor/integration owner | Data schedules, external recipients, attestations |
| QA | Negative tests, chaos, source-change/replay testing |
| Auditor | Accurate, scoped evidence interpretation |

### 36.3. Review triggers

Adding event fields, consumers, DLQ/retry topics, CDC connectors, schema registry policies, Kafka mirrors, SQS accounts, RabbitMQ queue types, external providers, log exporters, retention changes, or source PII classifications all require review. Never treat an approved v1 schema as perpetually valid.

## 37. Common pitfalls

1. **Serializing full `CustomerDTO` “in case future consumers need it.”**
2. **Assuming queues merely transmit and never store data.**
3. **Equating message ACKs or offset commits with broker deletion.**
4. **Treating Kafka compaction/tombstones as immediate secure wipes.**
5. **Using raw emails as Kafka keys/partition keys.**
6. **Storing tokens or cookies in message headers.**
7. **Injecting emails or customer IDs into trace `baggage`.**
8. **Skipping checks on nested payload fields and free text.**
9. **Hashing emails and declaring data anonymous.**
10. **Downgrading classification simply because data is inside an event.**
11. **Mixing multiple security tiers on one shared topic.**
12. **Granting read-all topic permissions to monitoring or BI.**
13. **Trusting `tenantId` in message headers as authority.**
14. **Skipping cross-tenant producer/consumer and replay tests.**
15. **Letting new consumers read historical backlogs unreviewed.**
16. **Running consumer apps with broker-admin accounts.**
17. **Encrypting storage without minimizing payloads.**
18. **Mirroring brokers across regions without reviews.**
19. **Ignoring producer buffers, outboxes, retries, and DLQs in inventories.**
20. **Storing raw entities in outboxes before minimal publishing.**
21. **Failing to handle relay crashes right after broker ACKs.**
22. **Claiming end-to-end exactly-once across external vendors.**
23. **Using `eventRef`/emails as unscoped, unexpiring idempotency keys.**
24. **Recording deduplication markers before external sends, losing messages.**
25. **Ignoring `sourceVersion` and out-of-order events.**
26. **Replaying old events and resurrecting deleted records.**
27. **Dispatching emails after notification preferences were revoked.**
28. **Reading stale contacts from payloads instead of live authoritative state.**
29. **Confusing legitimate historical facts with out-of-purpose side effects.**
30. **Granting unrestricted DLQ redrive rights to developer accounts.**
31. **Leaving DLQ retention infinite for debugging convenience.**
32. **Writing raw exceptions/stack traces with payloads into DLT records.**
33. **Logging full records on every retry, multiplying PII.**
34. **Forgetting APM, exporters, and metrics are data recipients.**
35. **Using emails as high-cardinality metric labels.**
36. **Testing DTOs alone instead of serialized keys, headers, and real brokers.**
37. **Equating backward schema compatibility with privacy compliance.**
38. **Leaving CDC before-images holding old emails unreviewed.**
39. **Letting full-table CDC bootstrap snapshots flow to analytics.**
40. **Failing to propagate deletions, tombstones, and retention downstream.**
41. **Treating broker TTLs as instant per-person erasure guarantees.**
42. **Ignoring DLQs, backups, and mirrors when claiming deletion.**
43. **Assuming RabbitMQ requeue loops terminate automatically.**
44. **Assuming SQS visibility timeouts delete messages.**
45. **Using SQS `DeleteMessage` success as proof vendors erased data.**
46. **Running purge/redrive cleanups across active legal holds.**
47. **Copying production DLQs into CI/test fixtures.**
48. **Skipping reviews of provider permissions, retention, and subprocessors.**
49. **Hiding UNKNOWN/PARTIAL states to report fake green compliance.**
50. **Dropping current-permission checks to optimize throughput.**

## 38. Practice exercise: protecting PII in queues

**Scenario:** A multi-tenant Spring Boot app uses PostgreSQL, Kafka for booking events, RabbitMQ for support jobs, SQS for cloud vendors, Redis, BI/warehousing, an email provider, and AI/RAG. Producers currently emit full customer data; multiple consumers share one broker credential; DLQs retain raw JSON and exception stacks; and replays occasionally email stale addresses after customer updates or deletions.

### Task 1 — Message data map

Map source → outbox → Kafka → consumers → retries/DLQ → vendor/BI/RAG → snapshots/logs. Document source, owner, classification, tenant scope, purpose, retention, and cleanup methods per copy.

### Task 2 — Classify PII across envelopes

Build a table covering bodies, keys, headers, correlation IDs, tracing, and errors. Include examples of direct PII, quasi-identifiers, tokens, free text, inferred traits, and seemingly harmless yet linkable fields.

### Task 3 — Choose event patterns

Compare reference-only notifications with event-carried state transfer and commands. Analyze trade-offs across source lookups, consistency, replays, autonomy, privacy, and data deletion.

### Task 4 — Minimal JSON event

Design an `AppointmentConfirmed` schema containing only approved `eventRef`, `appointmentRef`, version, and `occurredAt`. Explain why opaque refs still are not automatically anonymous.

### Task 5 — Producer contract

Define payload allowlists, key/header rules, permitted consumers, classifications, `sourceVersion`, schema evolution rules, and unknown-field rejection. Write a negative test catching `secondaryEmail` added to `CustomerDTO`.

### Task 6 — Tenant isolation

Design trusted producer authorization and live consumer tenant/record checks. Test forged tenant headers, shared topics, and cross-tenant DLQ operators.

### Task 7 — Kafka retention and compaction

Distinguish consumer offset commits, time-based deletes, log compaction, and tombstones. Explain why none single-handedly prove replicas/backups are erased.

### Task 8 — RabbitMQ workflow

Design exchange/queue routing per approved recipient, ACKs/NACKs, TTLs, DLX rules, retry limits, poison handling, and DLQ browsing privileges.

### Task 9 — SQS workflow

Compare visibility timeouts, `DeleteMessage`, DLQs/redrives, and retention by queue type. Design duplicate handling for slow consumers.

### Task 10 — Outboxes and inboxes

Write SQL/pseudocode for atomic business writes + minimal outbox, relay retries/idempotency, and consumer inboxes. Highlight crash windows risking duplicates or drops with external email vendors.

### Task 11 — Source corrections

A customer updates email at `sourceVersion` 22 while v19 sits on the topic. Design authoritative lookups, version gates, suppression, or live recipient resolution without logging old or new emails.

### Task 12 — Deletion and retention-only states

Design policies for deleted records, expired consumer purposes, and legal holds. Distinguish `USE_RESTRICTED`, broker retention pending, source deletion, and unverified physical erasure.

### Task 13 — DLQ runbook

A malformed payload carrying secrets and emails lands in the DLQ with stack traces. Outline containment, authorized inspection, risk-based secret rotation, cleanup/retention, vendor logs, and preventive tests.

### Task 14 — CDC filtering

Design pipelines emitting only approved fields instead of full DB before/after images. Check initial snapshots, schema drift, deletes/tombstones, out-of-order events, and cross-region mirrors.

### Task 15 — Spring Boot consumer

Implement a consumer receiving minimal DTOs and verifying current purpose, tenant/record scope, `sourceVersion`, and idempotency before dispatch. Explain why `@KafkaListener` does not automatically guarantee ACKs or exactly-once delivery.

### Task 16 — Broker ACLs and secrets

Separate producer, consumer, monitor, ops, redrive, and cluster-admin roles; enforce TLS, storage encryption, secret rotation, key/header rules, and audits.

### Task 17 — Privacy-safe metrics

Select metrics for lag, retry age, DLQ backlogs, stale suppression, schema violations, unauthorized consumers, and vendor unknowns while keeping customer emails out of labels.

### Task 18 — Vendors and subprocessors

Draft a data schedule for the notification provider covering approved fields, purpose, region, retention, ML training bans, subprocessors, incident/deletion duties, and assurance levels.

### Task 19 — Test suite

Select at least 25 scenarios from the 100-scenario suite, ensuring coverage of cross-tenant isolation, raw payloads/headers, schema drift, Kafka compaction, RabbitMQ ACKs, SQS visibility, DLQ copies, stale replays, outbox crashes, provider timeouts, legal holds, and restores.

### Task 20 — Zero-PII alternative

Propose feeding BI only daily status counts instead of raw booking events, and passing only references to reminder workers. Calculate avoided copies alongside cost, utility, and consistency trade-offs.

### Task 21 — Scoped closure report

Write a closure report listing topic/schema/policy versions, minimized fields, reviewed consumers, DLQ/provider/backup outcomes, test coverage, unknown copies, owners, and next actions. Never claim universal erasure while unverified areas remain.

### Solution hints

- **Purpose first, payload second:** transmit only fields needed by authorized consumers.
- **Values + keys + headers** all undergo classification and allowlisting.
- Reference-only flows cut copies yet demand authorization, source availability, and version rules.
- ACKs, offset commits, and consumption never erase historical broker logs.
- Retries, DLQs, CDC, APM, backups, and vendors each have distinct lifecycles.
- **Current-state guards** stop stale replayed data or revoked permissions from firing side effects.
- **PARTIAL/UNKNOWN are honest, valid statuses** whenever evidence is incomplete.

## 39. Acceptance checklist for PII in queues

### 39.1. Data inventory, purpose, and scope

- [ ] Every topic, queue, stream, retry queue, and DLQ has an owner and approved purpose.
- [ ] Data classes cover direct PII, quasi-identifiers, inferred traits, and secrets.
- [ ] Payloads, message keys, headers, attributes, and trace baggage are classified.
- [ ] Event consumer/recipient registries are up to date.
- [ ] Producers verify tenant, record, and purpose from trusted origins.
- [ ] No new consumer subscribes to sensitive backlogs without review.
- [ ] Every sharing flow, vendor, and mirror holds recipient, region, and contract approval.
- [ ] Encrypted or hashed values are never assumed anonymous.

### 39.2. Producers, brokers, and message contracts

- [ ] Explicit approved DTOs replace full business object serialization.
- [ ] Source-side field projection runs prior to outbox writes or publishing.
- [ ] Nested payload schema paths undergo inspection.
- [ ] Message keys exclude unneeded direct identifiers.
- [ ] Headers/attributes exclude access tokens, cookies, and excess raw PII.
- [ ] Trace baggage is strictly bounded and controlled.
- [ ] Unknown or newly added fields are rejected/reviewed rather than auto-forwarded.
- [ ] Payloads, keys, headers, and DLT outputs have actual serialized tests.
- [ ] Brokers enforce per-workload identities and least-privilege ACLs/IAM.
- [ ] Monitoring roles cannot browse raw message payloads.
- [ ] Networking, TLS, identity verification, and at-rest encryption match risk.
- [ ] Mixed-classification topics/queues undergo security review.
- [ ] Broker regions, replicas, mirrors, archives, and backups are inventoried.
- [ ] Topic/queue resource names never contain user emails or phone numbers.

### 39.3. Reliability, retries, replays, and DLQs

- [ ] Outbox payloads are minimized and protected by ACLs and retention.
- [ ] Consistency between business transactions and outboxes is tested.
- [ ] Relay retries, idempotency, and broker ACK semantics are clear.
- [ ] Duplicate and out-of-order consumer handling is tested.
- [ ] External side effects have dedicated idempotency and reconciliation.
- [ ] Exactly-once end-to-end is never claimed without proof.
- [ ] Retries enforce attempt caps, deadlines, backoff, and purpose rechecks.
- [ ] DLQs holding original payloads remain classified as sensitive.
- [ ] DLQs define owners, restricted permissions, retention, triage, and disposition.
- [ ] Redrives/replays require authorization and live source/purpose rechecks.
- [ ] Poison messages cannot trigger infinite requeue or log-copy storms.
- [ ] Kafka offsets, compaction, and tombstone semantics are accurately applied.
- [ ] RabbitMQ ACK/NACK/TTL/DLX behavior is tested per queue type.
- [ ] SQS visibility/delete/redrive behavior is tested per queue type.
- [ ] Provider timeouts are never treated as confirmed non-delivery.
- [ ] Raw payloads and stack traces stay out of exception logs and issue trackers.

### 39.4. Correctness and privacy lifecycle

- [ ] `sourceVersion` and ordering semantics are explicitly defined.
- [ ] Current authorization, tenant, and purpose recheck right before sensitive actions.
- [ ] Contact updates cannot be overwritten by stale events or routed to old addresses.
- [ ] Consent and preference changes apply via authoritative workflows.
- [ ] Deletes, tombstones, and retention rules propagate downstream.
- [ ] Retention-only and held records are protected from unauthorized purges.
- [ ] Main topics, retries, DLQs, outboxes, logs, and backups maintain separate policies.
- [ ] Broker disposal is never cited as physical erasure of every copy.
- [ ] Caches, BI, AI/RAG, vendors, and local exports track lineage and owners.
- [ ] Restores cannot auto-replay expired or unauthorized records.
- [ ] Per-sink evidence clearly records `VERIFIED_FOR_SCOPE`/`PARTIAL`/`UNKNOWN`.
- [ ] Empty queues, committed offsets, and ACKs are never equated with “all deleted.”

### 39.5. Observability, security testing, and governance

- [ ] Logs emit only safe `eventRef`, topic, schema, `errorCode`, and status.
- [ ] Raw bodies, secrets, contacts, and message dumps stay out of default logs.
- [ ] Tracing/APM and broker monitors do not copy out-of-purpose PII.
- [ ] Metrics avoid emails/customer IDs as high-cardinality labels.
- [ ] Synthetic multi-tenant test data is used; zero production messages enter CI.
- [ ] Negative tests cover unauthorized producers/consumers and redrives.
- [ ] Schema evolution tests catch newly added PII or nested data.
- [ ] Integration tests verify real broker and DLQ behavior.
- [ ] Chaos tests cover outbox crashes, provider timeouts, and consumer restarts.
- [ ] Retention, backup, and restore tests reflect real platform versions.
- [ ] Vendor and copied-data evidence tracks owners and review deadlines.
- [ ] KPIs measure minimization, stale suppressions, retry backlogs, and unknown copies.
- [ ] Review triggers cover consumer, schema, broker region, CDC, DLT, and vendor changes.
- [ ] Dedicated QA and legal/contractual compliance reviews occur separately.

**Remember:** *PII in queues* goes far beyond emails in JSON bodies. **Message keys, headers, trace baggage, outboxes, retries, DLQs, replays, broker replicas, backups, logs, connectors, and external consumers** all retain identifying or linkable data. Sound engineering starts with **approved purposes, field/recipient minimization, explicit message contracts, and trusted tenant/record authorization before publishing**, continuing with **current-state/version checks, idempotency, and data-sharing gates prior to side effects**. Kafka offset commits, RabbitMQ ACKs, SQS `DeleteMessage`, Kafka compaction, and tombstones each have **narrow semantics**, never guaranteeing physical erasure across every copy. Conclude **`VERIFIED_FOR_SCOPE`** only with targeted, methodical evidence; wherever DLQs, providers, mirrors, or backups remain unverified, report **`PARTIAL`/`UNKNOWN`** with owners and next steps.
