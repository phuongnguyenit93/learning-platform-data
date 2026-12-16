# Consistency Across Backed-Up Data in Multiple Components

## Lesson Objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), an application typically stores state across multiple components: transactional databases, object storage, message brokers, search systems, caches, and external services. Backing up each component successfully in isolation does not guarantee a consistent application can be restored. If backups reflect different points in time, data may reference files not yet saved, messages may be marked processed while transactions were not persisted, or business state may mismatch across services.

This lesson guides how to identify data groups that must be recovered together, establish cross-component consistency points, record checkpoints and watermarks, coordinate snapshots with transaction logs and queues, and verify through a restore procedure. The focus is proving post-recovery data forms a valid business state capable of resuming processing, meeting RPO/RTO requirements without missing, duplicate, or conflicting transactions.

After completing this lesson, you will be able to:

- Explain why backing up components individually can produce inconsistent state.
- Distinguish crash-consistent, application-consistent, and transaction-consistent backups.
- Identify components, reference relationships, and event flows belonging in the same recovery set.
- Design checkpoints or consistency points across databases, object storage, and message brokers.
- Coordinate snapshots, transaction logs, queue offsets, and watermarks to create verifiable recovery points.
- Build restore scenarios and post-recovery data reconciliation workflows.
- Collect evidence regarding consistency, RPO, RTO, and resumption capability.

## 1. Why Must Consistency Across Multiple Components Be Guaranteed?

Modern systems rarely store all state inside a single database. For example, an order management service might store:

- Order details, payment status, and customer IDs in a relational database.
- Invoices, product images, or attachments in object storage.
- Pending order events in a message broker.
- Searchable copies of data in a search index.
- Session state or acceleration data in a cache.
- Reconciliation records or transaction details at an external payment provider.

These components are typically updated by different mechanisms at different times. A business transaction may write metadata first, upload a file next, and then publish an event to a queue. If backups run between steps, each component's backup may be technically valid yet impossible to combine into a valid business state.

For example, the database is backed up after the order records an invoice reference, while object storage was backed up before the invoice file finished uploading. Upon restore, the order record exists, but its referenced file is missing. The reverse can also occur: object storage contains the new file while the database restores to before the owning record was created, producing orphaned data.

Another example involves message brokers: a worker read and processed an event and updated the database, yet the consumer offset was not captured in the corresponding backup. Post-restore, the event may be re-read. If processing is not idempotent, an order or payment could be applied twice. If the offset restores ahead of the database state, an unapplied event may be skipped.

Therefore, the goal is not merely saving each component's bytes. The goal is restoring a set of states with valid mutual relationships.

## 2. Defining the Recovery Set and Data Relationships

A recovery set is the collection of components and data that must be restored in coordination for a business process to function properly. Not every component needs the same backup method or timing. Identify primary data sources, derived data, reproducible data, and external system data.

### 2.1 Mapping Data Sources

For each component, specify:

| Component | Data Type | Role | Relationships to Preserve |
|---|---|---|---|
| Transaction database | Orders, payments, customers | Source of truth for transactions | Primary keys, foreign keys, transaction status |
| Object storage | Invoices, attachments, images | Content referenced by database | Object keys, versions, checksums, metadata |
| Message broker | Events and unprocessed messages | Asynchronous state transitions | Partitions, offsets, event IDs, ordering |
| Search index | Data copy for querying | Derived data | Version or watermark relative to source |
| Cache | Temporary or acceleration data | Reproducible in many cases | TTL, key version, refresh rules |
| Analytics store | Aggregated and historical analytical data | Reporting, analytics | Batch watermarks, source, and data version |
| External provider | Payment, shipping, or identity state | State outside backup control | External transaction IDs, reconciliation status |

For each dataset, answer:

- Which component is the source of truth?
- Which components are copies or derived data?
- Are there cross-references between components?
- Is data updated synchronously or asynchronously?
- Can it be regenerated from another source, or must it be backed up?
- If two components reflect different timestamps, what is the business consequence?

A search index or cache can be rebuilt from databases and events, though rebuilding takes time and affects RTO. Conversely, customer-uploaded files may be irreplaceable, so object storage must be protected alongside its referencing metadata in the database.

### 2.2 Classifying Relationships

Cross-component relationships can be grouped as:

- **Ownership/reference relationships:** the database stores object keys or IDs of resources residing elsewhere.
- **Event relationships:** one component emits events for others to update state.
- **Replica relationships:** search indexes or analytics stores reflect data from primary sources.
- **Ordering relationships:** an event is valid only after a prior transaction or checkpoint completes.
- **External relationships:** internal systems hold reference IDs pointing to transactions at another provider.

From this map, determine which components must restore to the same consistency point, which can restore later and rebuild, and which require reconciliation with external systems.

## 3. Backup Consistency Levels

Backups can guarantee different levels of consistency. Know exactly what the backup technology provides and what the application must supplement.

### 3.1 Crash-Consistent

A crash-consistent backup resembles data state after a sudden system halt at a point in time. Blocks or files are captured consistently at the storage layer, though the application may not have finished in-flight transactions.

Databases can self-recover via transaction logs or write-ahead logs (WAL) on startup. However, if multiple volumes or services are snapshotted independently, they may reflect different points in time. Per-volume crash consistency does not automatically create cross-application consistency.

### 3.2 Application-Consistent

An application-consistent backup coordinates with the application to bring data into a backup-ready state. The application may flush buffers, pause writes, complete or mark in-flight transactions, create a checkpoint, and confirm readiness before snapshotting.

This reduces incomplete state within a component. However, if an application comprises multiple independent services, a coordination protocol is needed so all involved components participate in the checkpoint together.

### 3.3 Transaction-Consistent

A transaction-consistent backup guarantees the recovery point aligns with committed transaction boundaries as defined by the system. Changes belonging to one transaction must either persist completely or not appear partially completed.

For a single database, transaction logs and snapshot mechanisms can support recovery to a transactional boundary. Across multiple databases or services, cross-component transaction consistency usually requires application checkpoints, event logs, versions, or supplemental reconciliation rules.

| Level | Primary Guarantee | Limitations to Note |
|---|---|---|
| Crash-consistent | Storage data is readable after sudden halt scenarios | May contain in-flight transactions; volumes may differ in time |
| Application-consistent | Application prepared state prior to capture | Requires all related components to participate or a resync path |
| Transaction-consistent | Restored state respects transaction boundaries | Distributed transactions require dedicated coordination or reconciliation |

Never use the word "consistent" in a report without specifying at what level, across which components, and with what confirming evidence.

## 4. Creating Cross-Component Consistency Points

A consistency point is a logical mark components can use to identify data belonging to the same recovery state. It does not necessarily correspond to a single physical wall-clock timestamp. In asynchronous systems, timestamps may be insufficient to express ordering and completion; sequences, transaction IDs, log positions, or watermarks are required.

### 4.1 Application Checkpoints

A coordinated checkpoint workflow may include:

1. Generate a unique checkpoint ID.
2. Instruct relevant components to prepare state.
3. Pause or hold new changes within the defined scope, if needed.
4. Complete in-flight transactions or accurately record incomplete state.
5. Flush required data and logs.
6. Record database transaction positions, queue offsets, object versions, and replica watermarks.
7. Take snapshots or backups for each component.
8. Verify every component produced a backup belonging to the same checkpoint.
9. Write a consolidated manifest and mark the checkpoint complete.
10. Resume write flows if paused.

Imagine checkpoint C-104 linking a database snapshot at log position L, an object manifest at version set V, broker offsets O, and search watermark W. The consolidated manifest confirms these components belong to the same checkpoint.

The manifest should store ID, timestamp, components, backup identifiers, versions or log positions, verification status, and checksums. If one component fails to produce a backup, mark the checkpoint incomplete or provide an explicit alternative recovery rule. Never combine backups from different checkpoints and label them a consistency set without proving compatibility.

### 4.2 Quiescing and Write Barriers

Quiescing temporarily places an application into a low-change or write-paused state for the required window. A write barrier is a mark at which new changes are blocked, classified, or routed to a staging area to create a snapshot point.

This can be applied at several levels:

- Pause all writes briefly.
- Pause a specific transaction type or tenant.
- Allow writes to continue while tagging post-checkpoint changes for replay.
- Take consistent snapshots per source and record log/event positions for coordinated recovery.

Pausing all writes is straightforward but impacts availability. Scoped write barriers reduce disruption but require accurate application logic. If transactions span multiple services in flight, define how to complete, roll back, or record intermediate states before capture.

### 4.3 Do Not Rely Solely on Timestamps

Machine clocks drift, events arrive late, and a single transaction may write to multiple places in varying orders. Two snapshots with close timestamps do not necessarily reflect the same logical state.

Also capture markers such as:

- database commit sequence or WAL/LSN position;
- transaction ID or commit ID;
- broker partition offset;
- object version ID or manifest version;
- event sequence number;
- application checkpoint ID;
- batch or derived-data watermarks.

Timestamps remain helpful for timeline reconstruction, but logical markers determine which changes were committed and must be replayed.

## 5. Coordinating Databases, Object Storage, and Message Brokers

These three component types frequently appear together and carry distinct consistency challenges.

### 5.1 Databases and Transaction Logs

Database snapshots usually require accompanying transaction logs to recover to a specific point. When backing up, save information identifying the log position matching the snapshot. During restore, apply the baseline snapshot and replay logs up to the chosen recovery point.

Verify:

- whether the snapshot is complete and readable;
- whether transaction logs are continuous from the snapshot point to the recovery point;
- whether logs are missing, corrupted, or past retention;
- whether the recovery point falls within the data scope needing recovery;
- whether transactions committed prior to the checkpoint appear completely.

If the database backup was created at checkpoint C while the object manifest belongs to an earlier checkpoint, determine whether newer objects can be replayed or regenerated. If not, the recovery set is not yet consistent.

### 5.2 Object Storage and Metadata

Object storage typically stores content, while the database stores metadata and references. Both parts must be linked by object key, version ID, and checksum.

A safe write workflow may upload the object first, verify its checksum, and then commit the referencing metadata. Or, if metadata is written first, the application needs a pending state and a completion/rollback mechanism. During backup, ensure all objects referenced by the database at the checkpoint are included in the backup or retrievable via stored versions.

Upon restore, verify:

- every database reference has a corresponding object;
- objects match expected versions and checksums;
- no critical objects are missing;
- orphaned objects are retained, relinked, or cleaned up per policy;
- metadata and access permissions are fully restored.

Do not check file counts alone. An object set with the right count can still contain wrong versions or wrong checksums.

### 5.3 Message Brokers and Consumer Offsets

Message brokers store unprocessed events or events retained within retention. When restoring databases and brokers, coordinate offsets with consumer state and committed transactions.

Several approaches:

- Restore the broker at offsets compatible with the database checkpoint.
- Restore the database to an earlier point and replay events from recorded positions.
- Use event IDs and idempotent processing to allow safe replay.
- Use transactional outbox/inbox patterns to link database changes with emitted events.
- Reconcile emitted events not yet applied by consumers.

If consumer offsets are newer than the database state, required events may be skipped. If offsets are older, events may be replayed. Replaying is not necessarily an error if consumers are idempotent and business state can be reconciled.

### 5.4 Search Indexes, Caches, and Derived Data

Search indexes and caches can usually be rebuilt from primary sources, yet watermarks are needed to know how far they reflect. If a database restores to checkpoint C while the search index reflects a newer timestamp, search results may return records absent from the restored database.

Options include:

- backing up the search index at the same checkpoint if low RTO is needed;
- restoring the index, then clearing and rebuilding from the primary source;
- replaying events from a recorded watermark;
- invalidating caches and warming them up after database recovery.

For derived data, record the source, schema version, checkpoint or watermark, and rebuild procedure. If rebuilding takes too long, this data can impact RTO even though it is not the source of truth.

## 6. Handling Distributed Transactions and Intermediate States

In microservices architectures, a user journey may span multiple local transactions. A single ACID transaction across all services is not always present. A workflow such as placing an order may create an order, reserve inventory, request payment, and emit events. If backup occurs mid-flow, intermediate states must be handled according to business logic.

### 6.1 Sagas and Incomplete States

With sagas, each step commits locally and triggers the next via events. Upon restore, determine which sagas completed, which are pending, and which require compensation.

Recovery records should include:

- saga ID or business transaction ID;
- committed step statuses;
- emitted and received events;
- next step to execute;
- whether compensation has executed;
- external references needing reconciliation.

Never automatically mark all in-flight sagas as failed or succeeded upon restore. Base decisions on stored state and verification results with related systems.

### 6.2 Outbox and Inbox

A transactional outbox stores events to be published within the same database transaction as business changes. A publisher reads the outbox and sends events to the broker. Upon restore, ensure the database and outbox share the same checkpoint or can replay safely.

An inbox or deduplication table records processed event IDs. If the broker restores to an older offset, consumers may receive duplicate events. Inbox/idempotency prevents applying effects twice.

When testing, create backup scenarios at different milestones: after database commit but before publish, after publish but before offset update, and after consumer processing but before recording the result. Restore and verify each event ultimately produces the exact expected business effect count.

### 6.3 External Systems

A payment or shipping provider may lie outside internal backup scope. Transaction state at an external system may have progressed further than internal backups.

Store external transaction IDs, last known statuses, and reconciliation timestamps. After restore, query or reconcile with the provider per supported procedures. Never resend non-idempotent operations merely because internal state is unclear; first verify whether the external transaction already occurred.

## 7. Manifests and Consistency Set Management

A consistency set is a collection of backups that can be restored together according to a defined checkpoint or replay rule. A manifest turns a backup set into an auditable unit.

A manifest may contain:

| Field | Meaning |
|---|---|
| Recovery set ID | Identifier for the recovery set |
| Checkpoint ID | Shared logical mark for the backup run |
| Created at | Manifest creation timestamp |
| Component | Name of database, bucket, topic, or index |
| Backup reference | Snapshot, object version, or log archive identifier |
| Consistency marker | LSN, offset, sequence, watermark, or version |
| Schema/version | Associated schema and application versions |
| Integrity | Checksum, size, object count, or verification result |
| Status | Pending, complete, verified, failed, or expired |
| Dependencies | Components that must be restored before or alongside this one |

Abbreviated manifest example:

~~~yaml
recovery_set_id: rs-2026-12-10-001
checkpoint_id: cp-1042
created_at: "2026-12-10T02:00:00Z"
components:
  - name: orders-db
    backup_ref: snapshot-orders-1042
    consistency_marker: "lsn:8A/42F0"
    status: verified
  - name: invoice-objects
    backup_ref: object-manifest-1042
    consistency_marker: "version-set:v1042"
    status: verified
  - name: order-events
    backup_ref: broker-export-1042
    consistency_marker: "partition-offsets:recorded-in-manifest"
    status: verified
  - name: order-search
    backup_ref: search-snapshot-1042
    consistency_marker: "watermark:event-99128"
    status: verified
~~~

This is an illustrative structure. Actual values must come from backup tools and application checkpoints. Never fabricate an offset or LSN just to make a manifest look complete.

Manifests must be stored durably, integrity-checked, and protected from modification alongside the backed-up data sources. If the manifest is lost, teams may possess many snapshots without knowing which set is compatible.

## 8. Coordinated Backup Procedure

A general workflow can proceed as follows:

1. **Define the recovery set:** list sources of truth, referenced data, event streams, and derived data.
2. **Choose the consistency model:** decide between crash-consistent, application-consistent, or transaction-consistent per business needs.
3. **Create a checkpoint ID:** issue a unique ID and begin recording logical markers.
4. **Prepare applications:** apply quiescing, write barriers, or mechanisms to track/replay new changes.
5. **Record markers:** capture database log positions, queue offsets, object versions, event sequences, and watermarks.
6. **Create backups:** take snapshots, export logs, object manifests, and required components.
7. **Verify each artifact:** check checksums, completeness, readability, and retention.
8. **Reconcile checkpoint:** confirm components belong to the same recovery set or have compatible replay rules.
9. **Finalize manifest:** mark complete only when all mandatory components satisfy conditions.
10. **Resume writes:** release write barriers or resume tasks in exact order.
11. **Post-backup check:** confirm the application continues running normally, misses no events, and does not stay quiesced.

If one component's backup fails after others snapshotted, mark the recovery set incomplete. That component may be retried if the checkpoint remains valid; otherwise, create a new checkpoint. Never stitch snapshots from different runs without proven compatibility.

## 9. Controlled Restore Procedure

Backups have value only when restorable. Restores must execute in an isolated or prepared recovery environment with clear sequencing and checkpoints.

A reference order:

1. Select a verified manifest and confirm the recovery set holds all mandatory artifacts.
2. Prepare environment, networking, secrets, access permissions, and compatible schema versions.
3. Restore database snapshots, then replay transaction logs to the recovery point.
4. Restore object storage at the matching versions and manifest.
5. Restore the broker or determine starting replay offsets.
6. Restore or rebuild search indexes, caches, and derived data per watermarks.
7. Keep consumers and publishers in a controlled state until data sources align.
8. Run integrity checks and cross-component reference reconciliation.
9. Reconcile state with external systems where needed.
10. Open publishers/consumers in defined order and process pending events.
11. Run business smoke tests, verify SLIs, and record when the service enters serving state.
12. Retain evidence, discrepancies, recovery durations, and acceptance decisions.

Exact ordering depends on architecture. For example, restoring the database first may be necessary to rebuild a search index, or restoring the broker first while keeping consumers paused until the database is ready. Crucially, do not let components emit or consume events before checkpoints are verified.

## 10. Post-Restore Reconciliation and Consistency Verification

A restore is technically complete when services start, but business-complete only when data and cross-component relationships are verified.

### 10.1 Per-Component Integrity Checks

- Database: check structure, constraints, record counts, foreign keys, transaction logs, and commit status.
- Object storage: check object existence, versions, checksums, metadata, and access permissions.
- Broker: check partitions, offsets, retention, event counts, and consumer status.
- Search index: check document counts, schema mappings, and watermarks.
- Cache: confirm stale caches are invalidated or appropriately versioned.
- Analytics: verify batch watermarks and input data sources.

### 10.2 Cross-Component Relationship Checks

For example, with orders and invoices:

- every order record with a mandatory invoice reference points to an existing object;
- object checksums match the manifest;
- order and payment statuses obey business rules;
- order-creation events have IDs matching committed transactions;
- the search index contains no orders newer than the recovery point;
- no critical orphaned objects exist without owning records or retention rules.

For event streams:

- all events needing processing after the checkpoint remain or can be replayed;
- already-applied events do not cause duplicate effects when re-read;
- offsets do not exceed committed database state;
- late-arriving events are handled by version or sequence rules;
- dead-letter queues are inspected with a handling workflow.

### 10.3 Business-Level Reconciliation

Reconciliation goes beyond comparing record counts. Two systems can share identical record counts while differing in values or states.

Choose business invariants, such as:

- total amounts of acknowledged transactions match payment records;
- each transaction code creates only one valid order per rules;
- total reserved stock does not exceed sellable stock;
- order, invoice, and emitted event statuses agree;
- all mandatory object references exist;
- processed events plus pending events align with input events after accounting for retries and deduplication.

Explicitly document data scope, capture timestamp, and exclusion rules. If acceptable synchronization lag exists, wait until the agreed watermark or deadline before assessing discrepancies.

## 11. Designing Consistency Test Scenarios

Test different interruption points across the transaction and backup lifecycle. Each scenario must specify the checkpoint, affected components, expected post-restore state, and reconciliation evidence.

| Scenario | Situation | Outcome to Verify |
|---|---|---|
| Skewed-time backups | Database and object storage snapshotted at two different marks | Manifest detects checkpoint mismatch or applies compatibility rules |
| Mid-upload file | Object created while metadata not yet committed | Restore creates no broken references; orphaned objects handled per policy |
| Committed metadata | Database references new object missing from object backup | Verification catches missing object; recovery set not marked verified |
| Unpublished outbox | Database committed while event not yet sent to broker | Post-restore, event publishes/replays with exactly one business effect |
| Consumer processed | Database updated while offset not yet checkpointed | Event replay creates no duplicate records or side effects |
| Offset too new | Broker offset ahead of restored database state | Procedure detects potential skipped events and picks compatible replay |
| Newer search index | Index contains data past database recovery point | Index rebuilt or brought back to matching watermark |
| Point-in-time restore | Replay logs to a chosen timestamp | All components align to the same logical mark |
| External transaction | Provider processed transaction while internal restored earlier | Reconcile external ID prior to retrying or altering state |
| Corrupted backup artifact | One snapshot or log segment unreadable | Verification detects error and fallback backup selection works |

### 11.1 Interruption Point Testing

An effective test creates test transactions with unique IDs, then triggers backups at selected points:

1. Before database write.
2. After database commit but before object upload.
3. After object upload but before metadata commit.
4. After outbox write but before event publish.
5. After event publish but before consumer processing.
6. After consumer database update but before offset checkpoint.
7. After all components complete the transaction.

Restore each recovery set and inspect each transaction's state. The goal is identifying valid states, intermediate states needing continuation or compensation, and unacceptable states like broken references or duplicated transactions.

### 11.2 Point-in-Time Recovery Testing

With point-in-time recovery (PITR), select a specific recovery point based on transaction logs or sequences. Determine whether other components can be brought to the same logical mark.

If the database replays to an LSN corresponding to time T while the broker only has offsets from a later checkpoint, define a clear strategy: restore the broker to a compatible offset, replay from an event archive, or regenerate derived state. Do not assume consistency from timestamp T alone.

## 12. Connecting Consistency to RPO and RTO

RPO (Recovery Point Objective) defines maximum acceptable data loss. RTO (Recovery Time Objective) defines maximum time to restore a service to a servable state.

Across multiple components, RPO must evaluate the entire recovery set. If the database can recover to 5 minutes before an incident while object storage only has a backup from 30 minutes prior, effective RPO for journeys needing both may be constrained by the slower component or the ability to replay missing data.

RTO also includes coordination time: selecting the manifest, restoring each artifact, replaying logs/events, rebuilding indexes, reconciling, and reopening processing flows. Measuring only database startup time underestimates business recovery duration.

| Component | Recovery Point | Post-Restore Work | Impact on RPO/RTO |
|---|---|---|---|
| Database | Snapshot + log position | Replay WAL, check constraints | Data loss bounded by replayable logs; replay duration affects RTO |
| Object storage | Version set/checkpoint | Verify checksums and references | Missing objects may lose non-reproducible data |
| Message broker | Offsets or event archive | Replay events and deduplicate | Wrong offsets may skip or duplicate events |
| Search index | Snapshot or watermark | Rebuild from primary source | Can increase RTO if rebuild is slow |
| Cache | Version or empty state | Invalidate and warm up | Usually reproducible, though impacts initial performance |
| External provider | External transaction reference | Reconciliation | External verification time can extend business completion |

Measure RPO by comparing the last fully restored data against transactions acknowledged prior to the incident. Measure RTO until critical business journeys satisfy defined serving criteria, including mandatory reconciliation. Record technical duration and business duration separately if they differ.

## 13. Post-Run Evidence and Manifests

A backup/restore test must leave an auditable record. Retain at a minimum:

- recovery set ID, checkpoint ID, and application/schema versions;
- artifact list, storage locations, checksums, sizes, and verification statuses;
- database LSN/transaction markers, broker offsets, object versions, and watermarks;
- backup and restore start/end timestamps per component;
- restore, log replay, and event replay sequence;
- per-component integrity verification results;
- reference reconciliation and business invariant results;
- counts of missing, duplicate, orphaned, or uncertain transactions;
- serving-state achievement timestamp and RPO/RTO results;
- observability gaps, test limitations, and remediation actions.

A per-recovery-set verification table can be used:

| Check | Evidence | Result |
|---|---|---|
| Complete artifacts | Manifest, checksums, verify logs | Pass/Fail |
| Compatible checkpoints | LSN, offsets, object versions, watermarks | Pass/Fail |
| Database integrity | Constraints, transaction state, record checks | Pass/Fail |
| Referenced objects | Keys, versions, checksums, and metadata | Pass/Fail |
| Proper event handling | Event IDs, offsets, inbox/outbox, replay logs | Pass/Fail |
| Derived data | Search watermarks, rebuild results | Pass/Fail |
| External reconciliation | External transaction IDs and statuses | Pass/Fail/Not applicable |
| RPO/RTO | Timeline and recovery points | Pass/Fail |
| Business journey | Test transactions and final outcomes | Pass/Fail |

Never record PASS if only artifact existence was checked. Evidence of readability, checkpoint compatibility, reconciliation, and post-restore business journeys is required.

## 14. Comprehensive Example: Recovering Orders, Invoices, and Events

Suppose an ordering application uses a database for orders, object storage for invoices, and a broker for events. When a user places an order:

1. Order service writes the order and invoice metadata.
2. Invoice service generates the invoice file and stores the object.
3. Outbox records an `OrderCreated` event in the database.
4. Publisher sends the event to the broker.
5. Consumers update the search index and send notifications.

The team wants to back up a consistent recovery set.

**Checkpoint design:**

- Issue checkpoint ID C-204.
- Create a barrier capturing the new transaction boundary; complete in-flight transactions or mark them pending per rules.
- Record database log position and outbox sequence.
- Record an object manifest containing object keys, version IDs, and checksums of committed invoices.
- Record broker offsets and event watermarks.
- Snapshot the database, export the object manifest, and capture broker state.
- Verify each artifact, then generate manifest C-204.
- Release the barrier and confirm publishers/consumers resume normally.

**Restore scenario:**

- Restore the database and replay logs to marker C-204.
- Restore object versions per manifest C-204.
- Restore broker offsets or replay event archives from compatible watermarks.
- Keep consumers paused during reconciliation.
- Verify every order requiring an invoice finds an object with a matching checksum.
- Check published or pending outbox events; ensure no events are skipped.
- Start consumers with inbox/idempotency so replayed events do not create duplicate effects.
- Rebuild the search index to watermark C-204 or from post-checkpoint events.
- Execute test transactions and reconcile total orders, payment statuses, invoices, and events.

**Hypothetical failure scenario:** the restored database contains order O-501 referencing invoice V-501, yet the object manifest lacks V-501's version. Reference validation must catch the missing object before reopening the journey. The recovery set fails; the team must select a compatible backup, recover the object from a valid source, or apply an approved business procedure. Never silently create empty files just to make object counts match.

Similarly, if the broker replays `OrderCreated`, the consumer must recognize the already-applied event ID or handle it idempotently. The final evidence is an order in valid state, accurate invoice contents, no duplicate event side effects, and a search index reflecting the exact checkpoint.

## 15. Common Mistakes

- **Backing up components independently and combining arbitrarily:** snapshots may reflect different logical timestamps. Use consistency sets and manifests to prove compatibility.
- **Using timestamps as the sole marker:** clock skew and delayed events corrupt ordering. Save LSNs, offsets, versions, sequences, and checkpoint IDs.
- **Checking only backup job success:** job success does not prove data is restorable or references remain valid. Perform restores and reconciliation.
- **Ignoring object storage:** the database may reference files missing from backups. Check keys, versions, and checksums across components.
- **Restoring brokers without coordinating offsets:** events may be skipped or processed repeatedly. Tie offsets to checkpoints and enforce idempotency.
- **Starting consumers too early:** events get processed before the database or objects are ready. Keep processing controlled until consistency is verified.
- **Treating search indexes and caches as sources of truth:** derived copies may be newer or older than the database. Rebuild or align to appropriate watermarks.
- **Ignoring saga and external transaction state:** internal restores may rewind before transactions already executed at providers. Reconcile using external transaction IDs.
- **Comparing only record counts:** matching counts do not guarantee matching contents and state. Verify business invariants and references.
- **Measuring RTO until process startup:** services may not yet have reconciled or drained backlog events. Measure until journeys reach serving state.
- **Not storing manifests independently:** losing manifests leaves teams unsure which snapshots are compatible. Protect manifests and verify checksums.
- **Not testing interruption points:** restoring only final states misses mid-step bugs. Test backups at multiple transaction milestones.

## 16. Completion Checklist

Before concluding a recovery set is consistent, verify:

- [ ] Sources of truth, derived data, and cross-component reference relationships are mapped.
- [ ] Consistency model and recovery set scope are defined.
- [ ] Traceable checkpoint ID or consistency point exists.
- [ ] Database log positions, broker offsets, object versions, and watermarks are recorded where needed.
- [ ] Mandatory components belong to the same consistency set or have compatible replay rules.
- [ ] Manifest is complete, protected, and has checksum/verification status.
- [ ] Backup procedure handles in-flight transactions and concurrent changes during snapshots.
- [ ] Restore has a clear sequence and controls publishers/consumers until data is ready.
- [ ] Databases, objects, events, search indexes, and caches are verified according to their roles.
- [ ] Cross-references and business invariants are reconciled.
- [ ] Interruption points such as unpublished outboxes, uncommitted consumer offsets, and incomplete objects are tested.
- [ ] External transactions are reconciled prior to retrying non-idempotent operations.
- [ ] RPO is measured using fully restored data; RTO is measured until journeys serve traffic.
- [ ] Reports retain artifacts, markers, timelines, reconciliation results, and remaining limitations.

## Conclusion

Multi-component backup consistency depends on relationships across data, transactions, and events—not solely on each backup finishing successfully. A recovery set requires logical checkpoints or markers linking databases, object storage, message brokers, and derived data. Post-restore, teams must verify references, replays, transaction states, and business invariants before reopening processing. Only when manifests, reconciliation, and RPO/RTO measurements have supporting evidence can a team conclude the application has been restored to a consistent state ready to resume operations.
