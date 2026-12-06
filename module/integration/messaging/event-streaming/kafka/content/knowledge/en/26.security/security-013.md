# Encryption at Rest and Kafka's Limitations for Personal Data Erasure

Kafka is a distributed commit log: records are appended sequentially to partitions, replicated across brokers, and retained according to retention or cleanup policies. This design suits event streaming and replay, yet poses challenges when a system must erase personal data upon a data subject's request.

Two distinct goals must be separated:

- **Encryption at rest:** protecting data while stored on disks, volumes, snapshots, or backups.
- **Data erasure:** making an individual's personal data inaccessible or unrecoverable in accordance with committed policies.

Disk encryption does not automatically erase a record. Tombstones in compacted topics are not instantaneous physical deletion either. Fulfilling erasure requests requires tracking data across topics, replicas, backups, state stores, dead-letter topics, and every downstream system.

Kafka provides retention, compaction, tombstones, and an API to delete log records up to an offset. These mechanisms have specific scopes; they are not an arbitrary delete-anywhere API for a single event. Architectures must combine data minimization, encryption, key management, data identification, and cross-system deletion workflows.

## 1. Where Does Kafka Data Live?

Once a producer sends an event into Kafka, copies can reside in many places:

- Log segments and indexes on the leader broker.
- Partition replicas on follower brokers.
- Page cache, filesystem cache, and storage devices.
- Volume/broker snapshots or backups.
- Retry topics and dead-letter topics (DLTs).
- Kafka Streams repartition/changelog topics.
- Local state stores on disk inside Streams applications.
- Kafka Connect sinks and target systems.
- Consumer databases, search indexes, data lakes, caches, or object storage.
- Application logs, tracing, audits, and support exports.

~~~mermaid
flowchart TD
    P["Producer"] --> T["Kafka topic / partition"]
    T --> R["Broker replicas"]
    T --> C["Consumer"]
    C --> D["Database / Search / Data lake"]
    T --> X["Kafka Connect"]
    X --> E["External systems"]
    T --> S["Kafka Streams"]
    S --> L["Local state store"]
    S --> H["Changelog / repartition topics"]
    T --> B["Backup / snapshot / archive"]
    T --> Q["Retry / DLT"]
~~~

Deleting records from one topic does not erase copies already written by consumers to databases, exported files, or data lakes. A complete erasure process must identify every location where data is replicated and the owner responsible for deleting each copy.

## 2. TLS in Transit vs. Encryption at Rest

TLS protects data while clients and brokers communicate across the network. It does not automatically encrypt log segments written to disk.

| Mechanism | Protects | Does NOT solve on its own |
|---|---|---|
| TLS / SSL | Data in transit | Stored log segments, backups, or local state |
| `SASL_SSL` | TLS transport and SASL authentication | Encryption at rest |
| Disk/volume encryption | Data on storage media when the volume is protected | Users permitted to access a mounted volume or the broker process |
| Object storage encryption | Objects/backups in the storage service | Plaintext copies in consumers or applications |
| Application-level encryption | Fields/payloads encrypted before sending to Kafka | Unencrypted metadata, key management, and plaintext at decryption sites |

Never assume `security.protocol=SSL` turns on log encryption on brokers. Kafka brokers write records to logs in Kafka's log format; encryption at rest is typically supplied by the storage infrastructure or the application encryption layer.

## 3. Infrastructure-Layer Encryption at Rest

A common approach is encrypting the volumes or disks holding Kafka data directories using operating system, storage platform, or cloud provider features.

Examples of scope needing encryption:

- Volumes storing broker `log.dirs`.
- Volumes holding KRaft metadata/log data if stored separately.
- Local state directories of Kafka Streams.
- Disks holding Kafka Connect logs or temporary files containing payloads.
- Snapshots, backups, archives, and disaster recovery replicas.
- Volumes storing config files with secrets if secrets cannot be isolated in a secret manager.

~~~mermaid
flowchart TB
    K["Kafka broker process"] --> V["Encrypted volume"]
    V --> D["Log segments / indexes"]
    V --> M["KRaft metadata / local files"]
    V --> S["Snapshots / backups"]
    KM["KMS / key service"] --> V
~~~

This protects physical media or snapshots if taken outside the live environment. It usually requires minimal application changes and encrypts all files created by brokers.

### 3.1. Limits of Disk Encryption

Once a volume is mounted and the broker process has read access, data is decrypted transparently during use. Consequently, disk encryption does not prevent:

- Users with root or broker host access from reading logs.
- Applications with file read access from retrieving data.
- Consumers permitted to read topics from fetching payloads.
- Admins or malware accessing active processes/volumes.
- Payloads written as plaintext into application logs.

Combine IAM, OS permissions, Kafka ACLs, network isolation, secret management, auditing, and payload encryption where required by your threat model.

### 3.2. Key Management for Volumes

When using cloud KMS or HSMs, separate key administration permissions from Kafka administration permissions:

- Broker workloads only get permissions to use the required keys.
- Kafka operators cannot export raw key material by default.
- Audit key creation, rotation, disabling, and destruction.
- Maintain a key backup/recovery plan if data recoverability must be preserved.
- Test the impact if KMS becomes unreachable or a key is disabled.

Losing a key can render data unreadable even when disks remain intact. This is an availability failure mode, not merely a security control.

## 4. Application-Level and Field-Level Encryption

If PII must remain protected even from brokers, operators, or unauthorized consumers, encrypt payloads in the producer before sending to Kafka.

Example event with standard data and personal data:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "CustomerRegistered",
  "customerRef": "cust-token-7f2a",
  "occurredAt": "2026-11-20T10:30:00Z",
  "personalData": {
    "algorithm": "AES-256-GCM",
    "keyId": "customer-data-key-v4",
    "nonce": "base64-encoded-nonce",
    "ciphertext": "base64-encoded-ciphertext"
  }
}
~~~

Non-sensitive fields remain usable by consumers for routing, correlation, or stream processing. Sensitive contents can be decrypted only by workloads authorized to access the key.

### 4.1. Envelope Encryption

Envelope encryption uses two key tiers:

- **DEK (Data Encryption Key):** encrypts the payload or data fields.
- **KEK (Key Encryption Key):** managed by KMS/HSM, used to wrap (encrypt) the DEK.

High-level flow:

~~~mermaid
flowchart TD
    A["Plaintext PII"] --> B["Generate DEK"]
    B --> C["AEAD encrypt data with DEK"]
    B --> D["KMS wraps DEK with KEK"]
    C --> E["Ciphertext + nonce + metadata"]
    D --> F["Wrapped DEK"]
    E --> G["Kafka record"]
    F --> G
    G --> H["Authorized consumer"]
    H --> I["KMS unwrap DEK"]
    I --> J["Decrypt ciphertext"]
~~~

Brokers store the ciphertext and wrapped DEK. Only authorized consumers can ask KMS to unwrap the DEK and decrypt the payload.

Use vetted cryptographic libraries and authenticated encryption such as AES-GCM or ChaCha20-Poly1305. With AES-GCM, never reuse a nonce under the same key. Never invent custom algorithms, nonce formats, or key derivations.

### 4.2. Metadata Can Also Be Personal Data

Encrypting only a `personalData` field does not protect everything that can identify a person. These fields can also be sensitive:

- Kafka keys containing emails, phone numbers, or customer IDs.
- Headers containing names, IP addresses, or tokens.
- Topic names or routing keys revealing identity.
- Timestamps combined with public data.
- Correlation IDs traceable back to a person.
- Error messages or stack traces containing payloads.

Event designs should use pseudonymous references or tokens instead of direct PII when consumers do not need real identities. Pseudonymization is not anonymization: if a mapping table can resolve back to the person, the data remains personal data.

### 4.3. Encrypt the Entire Payload or Only PII Fields?

| Approach | Pros | Cons |
|---|---|---|
| Encrypt entire payload | Brokers and keyless consumers see nothing | Harder to filter, transform, inspect schemas, and run analytics |
| Encrypt PII fields | Consumers still process non-sensitive parts | Easy to miss sensitive fields; more complex schemas |
| Tokenization | Consumers use stable tokens for joins/routing | Requires a protected token vault or mapping service |
| Pseudonymization | Reduces direct identifiers | Still requires protecting the mapping table and preventing re-identification |

Choose encryption scope based on data classification and processing needs. Never put plaintext in Kafka headers or keys simply because the payload is encrypted.

## 5. Key Lifecycle, Rotation, and Crypto-Erasure

Encryption is only effective when keys are managed securely. Determine:

- Who can create and use keys?
- Are keys stored in KMS/HSM or files?
- Are DEKs ever stored in plaintext anywhere?
- Can the KEK be rotated without re-encrypting every event?
- Are keys cached inside consumer processes?
- When revoking a key, how are replicas/caches/backups of that key handled?
- Must keys be retained to satisfy legal retention or investigations?

### 5.1. Rotation

With envelope encryption, you can rotate the KEK and re-wrap DEKs. Payload ciphertext does not need changing if the DEK remains the same. When rotating a DEK, decrypt and re-encrypt data or use a controlled migration mechanism.

Records should carry a key identifier/version so consumers know which key to use, never secret key material.

### 5.2. Crypto-Erasure

Crypto-erasure makes ciphertext permanently undecryptable by destroying the required key material. It can form part of an erasure workflow, though it is effective only if:

- Sensitive data was genuinely encrypted before storage.
- No plaintext copies exist elsewhere.
- No plaintext DEKs remain in caches, dumps, logs, or backups.
- No recoverable copies of the key remain in backups/replicas.
- The destroyed key is the sole key capable of decrypting the target data.
- Remaining metadata cannot itself identify the individual.

If multiple users share one KEK, destroying that KEK breaks decryption for all of them. Per-subject crypto-erasure therefore requires designing key hierarchy and key scoping from the start.

One pattern uses a per-subject or per-subject-dataset DEK managed outside Kafka. Never embed a wrapped DEK inside records if erasure requires destroying unwrap capability while the system keeps a shared KEK capable of decrypting that wrapped key. Audit every key recovery path before declaring crypto-erasure complete.

### 5.3. Key Deletion Affects Availability

Destroying the wrong key permanently destroys valid business data. Before destroying a key:

1. Verify the subject and data scope.
2. Check legal holds or retention obligations.
3. Identify all affected events and copies.
4. Confirm no consumers or services still need to decrypt the data.
5. Follow an approved, audited workflow.
6. Verify the key cannot be restored under backup policies.
7. Record outcomes and execution evidence.

Never treat temporarily disabling a key as destroying it. Some KMS platforms impose pending-deletion waiting periods; track until final destruction per policy.

## 6. Kafka Stores Records in a Log: Why Is Deleting One Event Hard?

A Kafka partition is an append-only log. Producers append new records at the tail; brokers do not support updating an arbitrary historical record at an offset in place.

An event may already have been read by many consumers and replicated across multiple systems before an erasure request arrives. Hence there is no simple `DELETE WHERE customer_id = ...` statement across all Kafka copies.

Kafka provides these cleanup mechanisms:

- `cleanup.policy=delete`: deletes segments by retention time/size.
- `cleanup.policy=compact`: keeps the latest version per key once the log cleaner runs.
- Tombstone: a record with a key and `null` value in a compacted topic, signaling that the key was deleted.
- `DeleteRecords` API: deletes log prefixes prior to a given offset per partition.
- Delete topic: requests deletion of an entire topic and its partition data.

Each mechanism has a specific scope and completion timing.

## 7. Retention with `cleanup.policy=delete`

Example topic retaining logs for 7 days:

~~~properties
cleanup.policy=delete
retention.ms=604800000
retention.bytes=-1
~~~

`retention.ms` and `retention.bytes` determine when segments become eligible by age or size for deletion. Kafka deletes by segment, not individual records at the exact 7-day mark.

This means:

- Active segments are not deleted even when individual records inside them are old.
- Deletion depends on segment rollover and retention check intervals.
- Retention time is a log retention policy, not an absolute physical erasure deadline per record.
- Replicas must also run cleanup per broker mechanics.
- Backups, snapshots, and consumer copies are not automatically affected.

Settings commonly reviewed together include:

| Setting | Meaning |
|---|---|
| `cleanup.policy` | Chooses `delete`, `compact`, or both |
| `retention.ms` | Time retention for the `delete` policy |
| `retention.bytes` | Log size limit for the `delete` policy |
| `segment.ms` | Time threshold to roll a segment |
| `segment.bytes` | Size threshold to roll a segment |
| `file.delete.delay.ms` | Wait period before deleting segment files once marked |

Lowering `retention.ms` makes older data eligible for cleanup sooner, yet does not guarantee immediate deletion across all storage and backups.

## 8. Compaction and Tombstones in Compacted Topics

Compaction retains the latest value per key once the log cleaner processes segments. This is typically used for current-state topics or changelogs.

Example topic containing records:

~~~text
offset 10: key=customer-7, value={email: old@example.net}
offset 18: key=customer-7, value={email: new@example.net}
offset 25: key=customer-7, value=null
~~~

The record at offset 25 is a tombstone. It indicates key `customer-7` has been deleted. Once compaction runs, older values for that key can be dropped, and the tombstone is kept for a period governed by `delete.retention.ms`.

Example configuration:

~~~properties
cleanup.policy=compact
delete.retention.ms=86400000
~~~

### 8.1. Tombstones Are Not Secure Erasure

A tombstone is a new record appended to the log, not an immediate overwrite of old record bytes.

Once a tombstone is written:

- Consumers reading the log can observe the tombstone.
- The log cleaner takes time to process eligible segments.
- Old records can remain in uncompacted segments.
- Replicas and backups may still hold old data.
- Consumers that materialized data to databases must delete their own copies.
- After `delete.retention.ms`, the tombstone itself can be purged from the compacted log.

`delete.retention.ms` is how long tombstones are retained so consumers have a window to observe deletions; it is not a promise that PII disappears from all storage at that exact time.

A consumer offline longer than tombstone retention may miss the tombstone if it resumes from an old offset after the tombstone has been purged. Maintain appropriate bootstrap/rebuild policies and avoid relying on tombstones as the sole notification mechanism if consumers can be offline indefinitely.

### 8.2. Topic Keys Determine Deletion Scope

Compaction operates on Kafka record keys. If each event uses a unique event ID as its key, a tombstone for `customer-7` will not remove older events keyed by `evt-1`, `evt-2`.

To delete data per subject in compacted topics, design keys appropriately or maintain an index mapping subjects to all affected keys/records. Never change the key of emitted events solely for deletion convenience if doing so breaks ordering, partition routing, or consumer contracts.

## 9. `DeleteRecords` Only Deletes a Partition Prefix

The Kafka Admin API can delete records before a given offset in a partition. This truncates the head of the log; it is not a conditional record search-and-delete.

Conceptual example:

~~~text
Partition 0:
offset 0  1  2  3  4  5  6  7  8  9
          ^^^^^^^^^
          Delete records before offset 3

Log start offset can advance to 3 afterward.
~~~

`DeleteRecords` fits when trimming a known prefix of a partition, such as data prior to a checkpoint. It cannot selectively delete all events of one customer when multiple customers' events interleave across offsets.

If a subject has records at offsets 3, 20, and 500, deleting before offset 500 also wipes out other subjects' records below offset 500. Never use `DeleteRecords` as a per-customer delete statement.

## 10. Deleting a Topic Does Not Delete Every Copy

Deleting a topic instructs Kafka to remove the topic and partition logs from the cluster. This is asynchronous; brokers must process metadata and log files.

Topic deletion does not automatically remove:

- Copies in MirrorMaker or other DR/replication clusters.
- Previously created snapshots or backups.
- Consumer databases, search indexes, or object storage.
- Retry/DLT topics holding copies of events.
- Kafka Streams local state or separate changelog topics.
- Export files, application logs, and traces.
- Data downloaded by users or external systems.

Never delete a shared topic just to erase one subject. If a topic holds multiple data subjects, you need per-record/key deletion mechanisms or suitable encryption/tokenization designs.

## 11. Designing Events to Support Personal Data Erasure

Deletion is far easier when events avoid unnecessary PII from the start.

Principles:

1. Use opaque subject references instead of emails/phone numbers in Kafka keys.
2. Separate identifying data from business events if consumers do not need it.
3. Put only required fields in payloads.
4. Encrypt sensitive fields using appropriate DEKs.
5. Attach event IDs, subject references, schema versions, and controlled correlation metadata.
6. Maintain an index to locate which events/keys/topics relate to a subject.
7. Set retention based on data classification and processing purpose.
8. Never write PII into logs or metric labels.

Minimal event example:

~~~json
{
  "eventId": "evt-204",
  "eventType": "OrderPlaced",
  "subjectRef": "subj-opaque-91a2",
  "aggregateId": "order-501",
  "occurredAt": "2026-11-20T11:00:00Z",
  "data": {
    "orderTotal": 850000,
    "currency": "VND"
  }
}
~~~

Details like name, email, and address can live in a separately governed customer profile service. Consumers receive only `subjectRef` and call the authorized service when identifying details are truly needed.

If `subjectRef` can map back to an individual, it must still be governed as pseudonymous data and never shared arbitrarily.

## 12. Using Tombstones and Delete Events for Projections

A consumer materializing customer state into a compacted topic or database can consume delete events to purge projections.

Kafka tombstone example:

~~~java
producer.send(
    new ProducerRecord<String, CustomerProfile>(
        "customer-profile",
        subjectRef,
        null
    )
);
~~~

This record has key `subjectRef` and value `null`. Consumers or compaction process that key under compacted topic semantics.

If projections live in a database, consumers must execute database deletion/redaction and commit Kafka offsets safely. If a process crashes after database deletion but before committing offsets, the consumer may receive the tombstone again; delete operations must be idempotent.

Across multiple topics with different keys, emit appropriate delete events to each projection or run a deletion workflow coordinating consumers. One tombstone in one topic does not automatically propagate across other topics.

## 13. Deleting Data in Kafka Streams State Stores and Changelogs

Kafka Streams can hold PII inside:

- Local RocksDB state stores.
- State store changelog topics.
- Repartition topics.
- Output topics.
- Local state backups or snapshots.

Deleting a key from a logged state store causes Kafka Streams to write a tombstone to the changelog. However, that does not immediately overwrite local disks and changelogs physically.

To handle erasure requests:

- Identify which stores contain the subject or related data.
- Implement a processor/command to delete keys or update state to a redacted form.
- Ensure changelogs receive the delete/tombstone.
- Account for standby replicas and task restores.
- Inspect local state directories, snapshots, and backups.
- If a state store lacks a subject index, redesign or perform a controlled state rebuild.

If a state store holds aggregates combined across multiple subjects, you cannot simply delete the whole key without corrupting other users' data. Keep sufficient lineage or support recomputing aggregates from valid sources.

## 14. Kafka Connect, Retry Topics, and DLTs Also Hold Data

Kafka Connect copies records to destination systems. Some connectors also log failures into dead-letter queue topics with headers carrying exceptions or metadata.

Review:

- Source topics and sink destinations.
- Retry topics and DLTs.
- Connector error contexts and logs.
- Sink databases/indexes/tables.
- Exports/archives produced by connectors.
- Connect worker internal topics and config secrets.

If payloads hold PII, never treat a DLT as harmless error storage. Apply retention, ACLs, encryption at rest, and erasure workflows equivalent to the primary topic.

Kafka Connect's internal config topic can hold connector settings and sensitive details depending on how they are declared. Use an appropriate secret/config provider, restrict REST API access, and protect internal topics.

## 15. Replicas, MirrorMaker, Backups, and Disaster Recovery

Replication improves durability while creating extra data copies. Deleting from the leader does not prove every replica has been scrubbed.

Copies to inventory:

| Storage location | Action needed on erasure |
|---|---|
| Partition replicas in the same cluster | Verify broker cleanup/compaction per policy |
| MirrorMaker or DR clusters | Send deletion workflow to target clusters or enforce retention/key strategy |
| Volume snapshots | Expire/delete per backup lifecycle and verify restore policy |
| Object storage archives | Delete objects or apply lifecycle/crypto-erasure per design |
| Consumer databases | Delete/redact projections by subject reference |
| Search indexes/caches | Delete documents/keys and cache entries |
| Local state stores | Delete keys/rebuild stores, handle changelogs and snapshots |
| Logs/tracing/analytics | Delete or redact per retention and data policy |

Backups are typically immutable for individual records. Retain backups for bounded periods, restrict restore permissions, and ensure every restore replays a deletion ledger so deleted personal data is not resurrected.

A restore procedure should reapply active erasure requests before reopening data access to users.

## 16. Personal Data Erasure Workflow

A workflow can follow these steps:

1. Verify the request and the requester's identity per organizational policy.
2. Identify subject references, customer IDs, and related aliases.
3. Consult data lineage/indexes to find topics, keys, event IDs, and downstream systems.
4. Check legal holds, statutory retention obligations, or applicable exceptions.
5. Stop emitting new events containing data to be deleted if business rules permit.
6. Delete/redact data in source databases and projections.
7. Emit tombstones/delete events for compacted topics or projections.
8. Process retry/DLT topics, changelogs, state stores, and auxiliary topics.
9. Run `DeleteRecords`/topic cleanup where offset/topic scope fits; never use for mid-log selective erasure.
10. Handle replicas, mirror clusters, archives, and backups per policy.
11. If using crypto-erasure, verify key scope and complete key destruction per workflow.
12. Check logs, traces, exports, and copies outside Kafka.
13. Record evidence, per-system status, and remaining exceptions.
14. Reapply the deletion ledger after every restore/DR event.

~~~mermaid
flowchart TD
    A["Receive erasure request"] --> B["Verify subject and scope"]
    B --> C["Consult lineage / data inventory"]
    C --> D{"Legal hold or exception?"}
    D -->|Yes| E["Route to exception handling workflow"]
    D -->|No| F["Delete or redact sources and projections"]
    F --> G["Tombstone / delete workflow"]
    G --> H["Kafka topics, DLT, Streams state"]
    H --> I["Replicas, mirrors, backups, sinks"]
    I --> J["Verify and record evidence"]
    J --> K["Update deletion ledger"]
~~~

This is a technical reference workflow. Legal obligations, deadlines, and exceptions must be determined by your organization's data protection policy and legal counsel.

## 17. Testing Erasure and Encryption at Rest

Do not check only that an API returned success. Test the post-cleanup state and ensure erased data cannot resurrect.

| Scenario | How to test | Expected outcome |
|---|---|---|
| Volume encryption | Check storage/KMS configs and snapshots | Volumes/backups encrypted per policy |
| TLS vs. at-rest | Test TLS handshake and storage encryption separately | Do not confuse the two layers |
| PII in Kafka payload | Consume record using a consumer without the key | Only ciphertext visible in encrypted fields |
| PII in keys/headers | Scan sample records and headers | No unexpected sensitive identifiers remain |
| Tombstone | Produce key with `null` value, read compacted topic | Consumers receive delete per semantics; compaction cleans later |
| Compaction | Observe log cleaner and segments | Old records cleaned by background process, not assumed instant |
| `DeleteRecords` | Delete prefix on test partition | Log start offset advances; earlier records unreadable |
| Topic deletion | Delete test topic | Topic/partition logs cleaned per broker lifecycle |
| Consumer projection | Send delete event and restart consumer | Database/index does not resurrect data |
| DLT/retry | Trigger error record with PII then run deletion | Copies in retry/DLT are also handled |
| Kafka Streams state | Delete subject state, restart task | State does not reappear from old changelog |
| Backup restore | Restore snapshot in test environment | Deletion ledger reapplied before opening access |
| Crypto-erasure | Revoke/destroy key in test workflow | Ciphertext cannot be decrypted with any remaining key |

Use synthetic test data. Never place real personal data into test logs, screenshots, command history, or uncontrolled reports.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking TLS encrypts Kafka logs on disk | Data at rest remains readable from storage | Enable volume/storage encryption or app encryption |
| Thinking `retention.ms` is an exact record-erasure deadline | Segments and copies persist beyond that timestamp | Account for segment rollover, cleanup cycles, and backup policies |
| Sending tombstones when keys are event IDs | Earlier events for the same subject stay untouched | Design subject-oriented keys/indexes or deletion workflows |
| Treating tombstones as secure erasure | Old records remain in uncompacted segments/replicas/backups | Combine compaction, storage lifecycle, and downstream deletion |
| Using `DeleteRecords` to erase a customer | Wipes entire prefix including other people's data | Use tombstones/key strategy or per-subject encryption |
| Deleting main topic while ignoring DLT/retry | PII persists in auxiliary topics | Track lineage across all topics |
| Deleting DB while forgetting Kafka Streams state | PII remains in local stores/changelogs | Purge state, handle changelogs, and restores |
| Destroying a key shared across many users | Breaks decryption of valid data for others | Isolate key scopes and control blast radius |
| Deleting active copies while ignoring backups | Data resurrects on restore | Deletion ledger and backup lifecycle |
| Logging PII to logs/traces | External copies persist outside Kafka | Mask/redact and limit log retention |

## 19. Design and Operations Checklist

- [ ] PII is classified and required event fields are explicitly scoped.
- [ ] Raw PII is omitted from Kafka keys/headers unless necessary.
- [ ] TLS in transit and encryption at rest are clearly distinguished.
- [ ] Broker data volumes, KRaft metadata, local state, and backups are encrypted per policy.
- [ ] Application-level/field-level encryption has been evaluated for sensitive data.
- [ ] AEAD and vetted cryptographic libraries are used.
- [ ] DEKs/KEKs are managed in KMS/HSM or suitable key management systems.
- [ ] Key rotation, revocation, backup, and destruction procedures exist.
- [ ] Crypto-erasure uses isolated key scopes and audits all key/plaintext copies.
- [ ] Topic retention matches purpose and segment semantics.
- [ ] Compaction, tombstones, and `delete.retention.ms` are understood.
- [ ] `DeleteRecords` is not treated as arbitrary conditional record deletion.
- [ ] Subject-to-event/key indexes or data lineage exist to locate copies.
- [ ] Retry, DLT, repartition, changelog, and output topics are in the deletion inventory.
- [ ] Consumer projections, databases, caches, search indexes, and data lakes have deletion workflows.
- [ ] Mirror clusters, snapshots, archives, and backups have defined lifecycles.
- [ ] Restore/DR reapplies the deletion ledger before opening access.
- [ ] Metrics/audits track erasure requests and per-system outcomes.
- [ ] Tested that erased data does not resurrect after restarts/restores.
- [ ] Every request has an owner, SLA, exceptions log, and completion evidence.

Kafka can encrypt connections, retain data by retention policy, compact by key, and emit tombstones to signal deletion. However, those features do not provide an arbitrary, instantaneous erasure command for PII across every copy. Combine storage-layer encryption at rest, application-level encryption for sensitive fields, controlled key management, and data lineage to locate every copy. Erasure workflows must span main topics, replicas, DLTs, state stores, consumer databases, mirror clusters, and backups; and every restore must reapply the deletion ledger so erased data never returns.
