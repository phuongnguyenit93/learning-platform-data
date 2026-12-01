# Recovering from Accidental Deletion and Minimizing Overwrites of Valid Data

An erroneous delete command in a NoSQL database can finish in milliseconds yet wipe out millions of documents, items, keys, or rows. When an incident is discovered, the common reflex is to take the latest snapshot and restore it directly into production. This approach may bring back the recently deleted records, **but at the same time it overwrites valid changes that users made after the snapshot timestamp**.

In a rental application, at 10:05 a batch job accidentally deletes bookings in the `CONFIRMED` state. At 10:12 other bookings are still being validly updated by customers. If you restore the entire database from a 10:00 copy, the system may recover the deleted bookings, yet lose payment details, stay-date changes, or valid cancellations from 10:00 onward. An accidental-deletion incident has turned into an **overwriting-valid-data** incident.

This lesson belongs to the **Backup and Recovery** chapter in the **Database No SQL** module. It focuses on how to identify the scope of an accidental deletion, preserve evidence, use backups/point-in-time recovery (PITR) to build an **isolated recovery data source**, reconcile by key and version, apply conditional changes, protect newer updates, restore CDC/search/cache in the proper order, verify business invariants, and rehearse the procedure. Examples relate to MongoDB, Cassandra, DynamoDB, Redis, derived data, and Java applications.

> **Core principle:** **Restore does not equal overwrite.** For an accidental-deletion incident with subsequent valid updates, default to **restoring into a separate environment, compiling the list of records that truly need rescuing, and then merging conditionally**. Only choose to replace all of production when there is an explicit business decision to discard post-recovery-point changes or a mechanism to replay/reconcile them.

## 1. Learning Objectives

After this lesson, learners should be able to:

1. Distinguish accidental deletion from legitimate deletion, TTL expiration, tombstones, read errors, and index errors.
2. Build an incident timeline based on commit/event positions rather than inferring solely from wall clocks.
3. Choose a recovery source: snapshot, PITR, backup, audit log, change stream, or another source of truth.
4. Distinguish full restore, selective restore, event replay, and projection rebuild.
5. Preserve legitimate writes that occurred after the recovery point.
6. Use unique constraints, conditional writes, optimistic concurrency, and version guards to prevent overwrites.
7. Create a dry-run plan and inspect changes before applying them.
8. Design verification procedures for data and business invariants.
9. Write runbooks for MongoDB, Cassandra, DynamoDB, Redis, and derived systems.
10. Measure RPO/RTO and recovery duration, and organize safe drills.

## 2. "Missing Data" Does Not Necessarily Mean Physically Deleted

A document failing to appear in query results can be caused by:

| Scenario | Symptom | How to Investigate |
| --- | --- | --- |
| Erroneous `deleteOne/deleteMany` | Delete events/audit entries exist | Identify IDs and timestamps |
| TTL/expiration | Records expired per policy | Check TTL field, clock, expiry policy |
| Soft delete | `deletedAt`/`isDeleted=true` | Check query filter |
| Tombstone in LSM | Row marked as deleted | Check timestamp/compaction semantics |
| Wrong partition key | Query targets the wrong shard/tenant | Check key and routing |
| Replica lag | A replica has not caught up yet | Check consistency/replication |
| Search/CDC lag | Index does not reflect the data yet | Read from source authority |
| Access control | Principal no longer has read permission | Check IAM/roles/tenant |
| Schema/query regression | Query does not match new field | Inspect query shape/index |
| Faulty restore or import | Data altered/missing after a job | Check job history and manifest |

**The first step is to prove data was lost at the authoritative source**, rather than rushing to restore. A search index returning incomplete results might only need a rebuild from the source.

## 3. Identifying the Authoritative Source

A distributed system may have:

~~~text
Booking Authority (NoSQL)
    |
    +--> CDC → Search index
    |
    +--> Redis cache
    |
    +--> Analytics projection
    |
    +--> Outbox/event stream
~~~

For each entity, ask:

- Where does the **authoritative record** live?
- Are search/cache disposable copies allowed to be rebuilt, or do they hold unique data?
- Is there an independent event ledger/audit log?
- Can state be reconstructed from committed events?
- If the source is restored, which projections need to be replayed or rebuilt?

If cache is merely a copy, do not use cache as the recovery source when a database authority already exists. If Redis is truly the primary store, it must have durability/backup policies like a primary database system.

## 4. Timeline of Accidental Deletion and Valid Updates

Consider an illustrative scenario:

~~~text
09:55  Snapshot S0 completes
10:04  User creates booking A, version 7
10:05  Batch job accidentally deletes A (delete version 8)
10:08  User updates booking B, version 13
10:12  User creates brand-new booking C
10:20  Operations team detects the error
10:22  Stop batch job, protect retention/logs
10:30  Restore PITR into isolated cluster R
10:50  Create and approve recovery plan
11:10  Selectively merge into production
~~~

If you restore all of production back to 10:04:59:

- A can be recovered.
- B gets rolled back to an older version.
- C can disappear.
- Sessions, events, and external effects after 10:04:59 are not automatically rolled back synchronously.

**A recovery point is a point from which to retrieve data for rescue, not automatically the timestamp to which the entire business must revert.**

## 5. Two Problems That Must Be Solved Together

### Problem A — Recover All Lost Data Completely

Do not miss records within the **accidental-deletion scope**, while preserving the proper fields, types, references, and required business relationships.

### Problem B — Do Not Corrupt Valid Data

Do not overwrite:

- Records validly updated by users after the backup timestamp.
- Records validly recreated.
- Records intentionally deleted after the incident.
- Other valid changes involving payments, inventory, status, or audit trails.

Success must satisfy **both**, not merely seeing the post-restore document count go back up.

## 6. Invariants to Write Down Before Acting

For example, with a booking authority:

~~~text
Invariant I1:
  Each reservationId has at most one authoritative record.

Invariant I2:
  A recovery request may produce its effect at most once.

Invariant I3:
  Never downgrade the aggregate version of a live booking.

Invariant I4:
  Never restore a booking validly deleted by a user.

Invariant I5:
  Inventory/money/loyalty points must not be credited again simply
  because a historical record was brought back.

Invariant I6:
  Every data-rescue action has evidence, approval, and an audit trail.
~~~

A restore operation can break I1, I3, or I5 even when the backup file is completely intact. **Business invariants must be treated on par with bit-level recovery.**

## 7. "Correctness" Is Determined by History, Not Just the Current Value

Suppose:

~~~text
10:04 A = CONFIRMED, version 7
10:05 A = DELETED, version 8 (due to incident)
10:09 A = RECREATED, version 9 (valid)
~~~

At recovery time, A currently exists at version 9. Taking A version 7 from backup and blindly upserting it will **overwrite the valid newer record**. Simply seeing an ID in backup and concluding "needs recovery" is also wrong.

A trustworthy decision requires:

- Stable business key/aggregate identity.
- Event or state version with clear semantics.
- Provenance: who and which operation modified the record?
- Deletion reason/source and incident evidence.
- Traces of valid updates after deletion.

**A record in a backup represents the past; current state may contain newer valid information.**

## 8. Emergency Step: Containment Before Recovery

When an accidental deletion is detected:

1. Open an incident according to severity/impact.
2. Identify the job, credential, and query/filter causing the deletion.
3. Stop or isolate the **source of further deletion**, following the approved procedure.
4. Restrict related mutations, but **do not blindly freeze all of production**.
5. Save job logs, command IDs, query shapes, and deploy/config versions.
6. Protect backup/PITR retention and CDC/change-log expiry.
7. Record detection time, blast radius, and affected key ranges.
8. Assign an incident commander, database owner, and business approver.

### Why Not Immediately "Freeze All Writes"?

A broad write freeze can disrupt valid bookings, payments, and ongoing customer operations. You should evaluate **freezing by specific tenant, collection, partition, job, or action**, along with SLO/correctness impact.

## 9. Protecting Evidence from Overwrite or Expiration

Evidence sources have different lifecycles:

| Source | Risk When Delayed |
| --- | --- |
| PITR log window | Recovery point ages out of retention |
| CDC/change stream | Resume position expires |
| Audit logs | Rotation/retention purges them |
| Backup snapshots | Lifecycle policy deletes older copies |
| Application traces | Sampling and short retention |
| Object store exports | Cleanup jobs purge temporary files |
| Tombstones/MVCC history | Compaction/garbage collection |
| User-facing evidence | May lack timestamps/IDs |

Prefer **protecting data using official provider/DB features**, rather than manually copying secrets or dumping PII to personal machines. When extending retention or creating extra snapshots, weigh capacity/cost and safety.

## 10. Recovery Point Objective and Recovery Time Objective

- **RPO:** the maximum amount of data an organization tolerates losing in a recovery scenario, usually expressed in time.
- **RTO:** the target time for a service to be restored to a usable state.

For accidental deletion, also track:

- **Affected record recovery completeness:** percentage of verified records requiring rescue that were recovered.
- **Legitimate write preservation:** number of valid post-recovery-point updates preserved.
- **Reconciliation lag:** how long it takes for projections/cache/events to become accurate again.
- **Data correctness:** number of invariants violated after recovery.

A restore that finishes in 5 minutes while wiping out valid writes from the past 30 minutes is **not a successful recovery**.

## 11. Full Restore vs. Selective Recovery

| Approach | Benefit | Risk |
| --- | --- | --- |
| Restore over all of production | Looks fast and simple | Overwrites valid updates after the recovery point |
| Restore into an isolated cluster/table | Does not touch initial production | Requires extra storage/time |
| Selective copy by IDs | More precise scope | Must accurately determine affected set |
| PITR + CDC replay | Can reconstruct state at multiple points | Ordering, duplicates, gaps |
| Field-level patch | Preserves valid current fields | Hard to resolve conflicts |
| Event-sourced recomputation | Preserves history if log is complete | Depends on event fidelity |
| Rebuild search/cache | Suitable for derived stores | Cannot rescue a lost authority |

**The safest default is isolated restore + selective reconciliation**, though you must assess RTO, data size, supported features, and consistency of the recovery point.

## 12. Why Is Isolated Restore Important?

~~~text
          Production Authority
                 |
         (do not overwrite)
                 |
                 +----------------------+
                                        |
      PITR/Snapshot                     |
           |                            |
           v                            |
    Isolated Recovery DB                |
           |                            |
           v                            |
       Compare / Diff <-----------------+
           |
           v
     Approved Recovery Plan
           |
           v
    Conditional Merge into Production
~~~

Advantages:

- Lets you verify the backup source, schema, and indexes before touching production.
- Lets you run diffs, sampling, and business checks.
- Lets you change the recovery point if the initial point turns out to be wrong.
- Reduces the risk of accidental overwrites.
- Lets you build a manifest and calculate the required write volume in advance.

### What Does True Isolation Mean?

The recovery cluster needs distinct identity/network isolation from production per policy, least-privilege ACLs, separate secrets, and must not automatically trigger consumers/webhooks/jobs that send emails or payments. A restore whose triggers/workers auto-run and emit side effects can cause a **second incident**.

## 13. What Are the Limitations of Snapshots and PITR?

### Snapshot

A point-in-time image of data at a single timestamp or supported set of checkpoints. Cross-shard/cross-collection/cross-table consistency depends on the engine and snapshot tool.

### Point-in-Time Recovery

Restoring state to a timestamp/position within the recovery window using snapshots and logs according to the service's semantics.

### What Must Be Verified

1. What precision and time zone does the PITR point use?
2. Can it restore to a **new cluster/table**?
3. Is data across shards a consistent cut?
4. How are roles, indexes, TTL, streams, and network settings restored?
5. Does it include writes ACKed before that timestamp per the durability contract?
6. How much time remains in the backup/PITR window?
7. How much disk, network bandwidth, and time does the restore require?
8. Do source and target differ in version or feature flags?

**The feature name "PITR" does not prove that every write across multiple databases is restored atomically to one absolute instant.**

## 14. Choosing a Recovery Point Before the Deletion Incident

Suppose the log shows:

~~~text
10:04:56Z good update
10:04:59Z good insert
10:05:00Z destructive job begins
10:05:07Z multiple deletes
~~~

The recovery source timestamp can be chosen **right before the first committed bad delete**, at the granularity supported by the DB/PITR system.

### Watch Out For

- A job may delete in batches over several minutes.
- Multiple source partitions/shards have independent log ordering.
- Application and DB clocks can skew.
- Commit time differs from when the request started.
- A batch of good writes may commit interleaved with bad deletes.

Therefore, "10:05" is only a preliminary marker; rely on database commit positions, operation IDs, or audit evidence whenever possible.

## 15. Compiling an Accurate List of Affected Keys

An affected-set manifest might look like:

~~~json
{
  "incidentId": "INC-518",
  "source": "booking.reservations",
  "deleteJobId": "job-20261114-42",
  "recoveryPoint": "before-first-bad-delete",
  "expectedAffectedCount": 3,
  "keys": [
    "reservation:R101",
    "reservation:R102",
    "reservation:R103"
  ],
  "evidence": [
    "approved-audit-reference",
    "change-log-position"
  ]
}
~~~

Do not trust this list solely because a script generated it. Cross-check against:

- Delete events that actually committed.
- The job's query filter/tenant/range.
- Audit/operation counts.
- Keys recovered from backup/PITR.
- Cases where users legitimately deleted records around the same time.

When the key set is very large, the manifest can be sharded into partitions with hashes/checksums; always record an owner and provenance.

## 16. Classifying Each Record Before Merging

| Recovery Copy | Current Production | Interpretation | Default Action |
| --- | --- | --- | --- |
| Old copy exists | Incident tombstone unchanged | Likely needs recovery | Candidate |
| Old copy exists | Newer valid higher version | Must not overwrite | Skip/reconcile |
| Old copy exists | Validly deleted after incident | Must not auto-resurrect | Skip/manual review |
| Old copy exists | Current differs from old data | Conflict | Manual/domain merge |
| Absent in recovery copy | Present in current | Created after snapshot | Keep as is |
| Old copy exists | No record/tombstone evidence | Outcome uncertain | Quarantine/review |
| Old copy exists | Only one field missing | Possible field patch | Conditional field repair |

**Absence in current does not automatically prove "accidentally deleted."** It may be due to TTL expiration, legitimate deletion, tenant migration, key rename, or the app never having written that record to the authority.

## 17. Why Do Versions and Tombstones Make Recovery Safer?

A model might store:

~~~json
{
  "id": "R101",
  "version": 8,
  "state": "DELETED",
  "deletion": {
    "operationId": "job-20261114-42",
    "reason": "incident"
  }
}
~~~

At recovery time, the candidate from the recovery DB is at version 7. If current is still the incident tombstone at version 8, you can apply **a new transition**:

~~~text
R101 v7 ACTIVE
    → R101 v8 DELETED (accidental)
    → R101 v9 RESTORED (compensating action)
~~~

Do not overwrite with the old document keeping `version=7`. Version should continue advancing per the application's protocol so downstream consumers recognize this as a new event and do not confuse it with the past.

## 18. Compare-and-Set (CAS) Prevents Races with User Updates

A race condition:

~~~text
Recovery worker reads current version 8 (deleted).
User re-creates booking, current version becomes 9.
Recovery worker blindly puts backup version 7.
~~~

Result: the user's new record is overwritten.

CAS/conditional update:

~~~text
UPDATE only if:
  id=R101
  AND current.version=8
  AND current.state=DELETED
  AND current.deletion.operationId=incident-job

SET:
  state=RESTORED
  selected recovered fields
  version=9
  restorationId=INC-518:R101
~~~

If the user has already created version 9, the condition does not match and recovery **cannot overwrite**. The worker must record a conflict for review or rebuild the plan from the new state.

## 19. Unique Insert for Currently Absent Records

Many systems perform hard deletes that completely remove the record without keeping an application-level tombstone.

~~~text
Recovery sees key R101 missing.
Another service creates R101.
Recovery attempts unconditional put R101.
~~~

If you use a default put with upsert/replace semantics, the new record gets overwritten. You need an **insert-if-not-exists** via an appropriate unique key/conditional write to prevent overwrites.

### However, Missing Tombstones Create Another Problem

Insert-if-not-exists only guards against colliding **with an existing record**; it does not prove that absence was caused by the incident. You need logs/evidence proving the key belonged to the incident and was not legitimately deleted afterward. If evidence is lacking, route it to manual review.

## 20. Comparing Versions: Do Not Infer from Timestamps Alone

Suppose two writers have:

~~~text
Writer A clock = 10:05:10
Writer B clock = 10:05:03 (skew 7 seconds)
~~~

Choosing the "newer" record by client-side wall-clock timestamps can pick the wrong winner.

Prefer:

- Monotonic aggregate version managed by the authority.
- Database ETag/revision/CAS token.
- Commit sequence/stream offset within a guaranteed scope.
- Causal metadata/event ordering per aggregate.

If the DB uses timestamp-based LWW, understand the exact clock/timestamp semantics of **that specific engine**. Never assume a larger timestamp always means a more valid business change.

## 21. Distinguish Update, Delete, and Restore as Events

~~~text
Event E1: BookingCreated(R101,v7)
Event E2: BookingDeleted(R101,v8,reason=INC)
Event E3: BookingRestored(R101,v9,reason=INC-518)
~~~

A valid restoration is **a new change with a reason and audit trail**, not silently reverting state to the past while downstream consumers remain unaware.

### What a Restore Event Should Record

- Stable `restorationId` for idempotency.
- Aggregate ID and expected previous version.
- Reason/incident/approver.
- Restored fields/state source.
- New version/commit position.
- How consumers avoid duplicate side effects.

A `BookingRestored` event should not automatically trigger payment again if payment was already captured before the incident.

## 22. Improper Recovery Can Cause Duplicate Side Effects

A restored booking document might be misinterpreted downstream as a "newly created booking":

~~~text
Recovery inserts booking R101
    |
    +→ Outbox/CDC
    +→ Loyalty worker: award points again?
    +→ Email worker: send confirmation again?
    +→ Inventory worker: reserve one more slot?
~~~

The system must distinguish **compensating restore** from **new booking intent**, backed by idempotency/business event identity.

### Solutions

- A dedicated event type such as `BookingRestored`.
- Explicit consumer contracts when observing a restoration.
- A ledger keyed by business key to prevent double awarding/capture.
- Quarantining or gating side-effect consumers in the isolated recovery environment.
- Reconciling with payment/inventory/notifications before re-enabling normal traffic.

## 23. Full Restore: When Might It Still Be Appropriate?

There are cases where a full restore can be chosen:

- All data after a given recovery point is known to be invalid.
- The system has halted writes and the business **accepts** losing the calculated interval.
- Event replay is available to recreate valid writes after the restore point.
- Restoring to a secondary, syncing, and executing a controlled cutover.

### Never Do This

~~~text
Restore old backup OVER production
without identifying valid post-backup writes
and without rollback/reconciliation plan
~~~

A restore tool offering `--drop`, `overwrite`, `replace`, or deleting the target before copying can destroy current state. Always understand flag semantics before running.

## 24. The Affected Interval Does Not Mean All That Time Is Lost

In the example:

~~~text
09:55 Snapshot exists
10:05 Accident happens
10:20 Detection
10:50 Recovered copy ready
~~~

A cluster-wide restore back to 09:55 loses all legitimate changes from 09:55 to 10:50. By contrast, selective recovery only patches **the keys deleted by the incident**, leaving other writes intact.

This shows why traditional full-restore RPO does not capture **logical data correction**. You must add **record-level recovery scope and legitimacy checks**.

## 25. Schema Changes Between the Snapshot and Present

An old backup has:

~~~json
{
  "reservationId": "R101",
  "totalPrice": 250000
}
~~~

The new schema uses:

~~~json
{
  "reservationId": "R101",
  "amountMinor": 250000,
  "currency": "VND",
  "schemaVersion": 3
}
~~~

Blindly copying the old document can render it unreadable to the current application or alter monetary meaning.

### What Recovery Must Handle

1. Know the `schemaVersion` at the recovery point.
2. Migrate/normalize to the current schema.
3. Preserve types, precision, nulls, and missing fields.
4. Avoid accidentally resetting newer metadata.
5. Run domain validation tests before merging.
6. Perform checksum/record-level comparisons after conversion.

**Restoring data from the right point in time with the wrong schema is still a broken recovery.**

## 26. Field-Level Patch: Saving the Deleted Field While Keeping Newer Fields

An update bug deletes only the `deliveryAddress` field:

~~~text
Backup v10:
  address = "Old address"
  phone   = "123"

Current v12:
  address = missing (accidental)
  phone   = "456" (legitimate user update)
~~~

If you replace the whole document with v10, phone number `456` gets overwritten back to `123`.

A better option can be to **patch only the `address` field** and guard it with a condition on the current revision, after verifying no legitimate address change occurred after the incident.

### Caveat

A field-level patch can still be wrong if the user intentionally deleted the address or updated that same field concurrently. **Field selection and business authorization** matter just as much as version guards.

## 27. Conflict Types During Merge

| Conflict | Example | How to Handle |
| --- | --- | --- |
| Re-created record | Old backup R101; new current R101 | Skip and review |
| Legitimate update | Current version higher than backup | Keep current; apply conditional patch if needed |
| Legitimate delete | User canceled booking after incident | Do not resurrect |
| Concurrent edit | User updates while recovery worker runs | CAS conflict, retry re-evaluation |
| Schema conflict | Old backup field layout | Migrate before merge |
| External side effect | Payment already captured | Do not replay capture |
| Cross-record invariant | Inventory needs synchronization | Transaction/compensation per authority |
| Missing provenance | Reason for absence unknown | Quarantine, do not auto-fill |

**Do not default to last-write-wins as business conflict resolution** when correctness cannot be determined by arrival order.

## 28. Designing a Dry-Run Manifest

Each candidate should record:

~~~json
{
  "incidentId": "INC-518",
  "businessKey": "reservation:R101",
  "recoverySource": "PITR-copy-before-delete",
  "backupVersion": 7,
  "currentVersion": 8,
  "currentState": "DELETED",
  "deleteOperationId": "job-20261114-42",
  "plannedAction": "CONDITIONAL_RESTORE",
  "expectedCondition": {
    "version": 8,
    "state": "DELETED"
  },
  "newVersion": 9,
  "restorationId": "INC-518:R101",
  "approval": "review-required"
}
~~~

The manifest set should be an **immutable, controlled artifact with hashes/provenance**. Do not put secrets or full PII into orchestration files unnecessarily. Document hashes pointing to a protected recovery source can be stored instead.

## 29. What Must a Dry Run Check?

Before merging:

1. Total candidate IDs and distribution across tenants/collections.
2. How many keys are genuinely missing due to the incident?
3. How many keys were updated/re-created after deletion?
4. How many legitimate deletes risk being resurrected?
5. How many records have schema/type incompatibilities?
6. How many reference/invariant violations would recovery trigger?
7. How many writes and IOPS/throughput are needed for apply?
8. Who approves, and what stop threshold triggers if conflicts spike?

Example dry-run report:

~~~text
Manifest candidates:     50,000
Safe conditional restore:47,200
Current version changed:  1,900
Legitimate delete:          500
Missing provenance:         400
Total:                    50,000
~~~

**47,200 is the candidate count at dry-run time**, not a guarantee of 47,200 successful writes. A user may modify a record before actual apply; CAS will need to re-evaluate it.

## 30. Applying in Small Batches with Pause Capability

~~~text
Approved recovery plan
     |
     v
Canary 10 records
     |
     v
Check CAS results + invariants + CDC
     |
     v
Batch 100–1000 records
     |
     v
Monitor errors/throughput/conflicts
     |
     v
Continue or pause
~~~

Batch size must fit capacity, blast radius, and backend limits; these numbers are only experimental starting points.

### Metrics to Monitor

- Applied, skipped, conflicted, and failed counts.
- New vs. old versions.
- Rate and backlog.
- DB p95/p99 latency, throttling, and compaction.
- CDC/search freshness.
- Side-effect consumer activity.
- Errors per tenant/key range.

Recovery scripts should be **idempotent**: re-running the same `restorationId` must not create an additional effect.

## 31. Transaction Boundaries in Recovery

Not all NoSQL databases support multi-record transactions equally. You may encounter:

- Atomic update on a single document/item.
- Conditional put/update on a single key.
- Bounded multi-document/multi-item transactions.
- Batch APIs that do not guarantee atomicity across the whole batch.
- Eventual replication or engine-specific conflict resolution.

### Appropriate Design

If restoring a booking requires synchronizing an inventory ledger, outbox, and booking state, you must define the **atomic authority boundary** for those mutations. If a single joint transaction is impossible, design compensating workflows, idempotency, and reconciliation; never call a best-effort batch atomic.

**Recovery correctness depends on the engine's actual guarantees, not a method name like "batchWrite".**

## 32. Java 17 Example: Simulating Conditional Recovery

The program below runs standalone without connecting to a real DB. It illustrates **protecting the current record** using revision and deletion cause.

Create `SelectiveRecoveryDemo.java`:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class SelectiveRecoveryDemo {
    record Record(
            String id,
            long version,
            String value,
            boolean deleted,
            String deleteOperationId) {}

    record Candidate(String id, String recoveredValue,
                     long recoveredVersion,
                     long expectedCurrentVersion,
                     String expectedDeleteOperationId) {}

    enum Outcome {
        RESTORED, SKIPPED_CURRENT_CHANGED,
        SKIPPED_NO_MATCHING_TOMBSTONE
    }

    static Outcome restoreIfUnchanged(
            Map<String, Record> production,
            Candidate candidate) {

        Record current = production.get(candidate.id());

        if (current == null || !current.deleted()
                || !candidate.expectedDeleteOperationId()
                    .equals(current.deleteOperationId())) {
            return Outcome.SKIPPED_NO_MATCHING_TOMBSTONE;
        }
        if (current.version()
                != candidate.expectedCurrentVersion()) {
            return Outcome.SKIPPED_CURRENT_CHANGED;
        }

        production.put(
            candidate.id(),
            new Record(candidate.id(),
                current.version() + 1,
                candidate.recoveredValue(),
                false, null));
        return Outcome.RESTORED;
    }

    public static void main(String[] args) {
        Map<String, Record> production =
                new LinkedHashMap<>();

        // A: accidental delete is still present.
        production.put("A",
            new Record("A", 8, null, true, "bad-job"));

        // B: user already made a legitimate new write.
        production.put("B",
            new Record("B", 13, "new-user-value",
                false, null));

        // C: legitimate delete from another operation.
        production.put("C",
            new Record("C", 14, null, true,
                "user-cancel"));

        Candidate[] candidates = {
            new Candidate("A", "old-valid-A",
                7, 8, "bad-job"),
            new Candidate("B", "old-B",
                12, 12, "bad-job"),
            new Candidate("C", "old-C",
                13, 14, "bad-job")
        };

        for (Candidate candidate : candidates) {
            Outcome outcome =
                restoreIfUnchanged(production, candidate);
            System.out.println(
                candidate.id() + " -> " + outcome);
        }
        System.out.println(
            "A version=" + production.get("A").version());
        System.out.println(
            "B value=" + production.get("B").value());
        System.out.println(
            "C deleted=" + production.get("C").deleted());
    }
}
~~~

Run:

~~~bash
javac SelectiveRecoveryDemo.java
java SelectiveRecoveryDemo
~~~

Expected output:

~~~text
A -> RESTORED
B -> SKIPPED_NO_MATCHING_TOMBSTONE
C -> SKIPPED_NO_MATCHING_TOMBSTONE
A version=9
B value=new-user-value
C deleted=true
~~~

### Important Limitations

- An in-JVM `Map` **does not protect against concurrent writes from other processes**. In production, check + mutation must be **a single atomic conditional operation in the DB**.
- The sample code does not use `recoveredVersion` to prove history; evidence must come from audit/recovery workflows.
- It does not persist a durable restoration ID and does not cover cross-document invariants.
- There is no CDC, network, persistence, or retry logic; it demonstrates decision logic only.

## 33. The Java Demo Does Not Replace an Atomic DB Write

Concurrency-unsafe code:

~~~java
// PSEUDOCODE - NOT SAFE
Record current = db.get(id);
if (current.version() == 8) {
    db.put(recoveredRecord);
}
~~~

Between `get` and `put`, another user could write version 9. You need a database operation with semantics equivalent to:

~~~text
Compare-and-set:
  if current.id = R101 AND current.version = 8
  then set recovered fields AND version = 9
  else return conflict
~~~

If the provider/engine does not support the needed conditional update, do not simulate it with TTL-based application locks and claim absolute safety. Consider changing the workflow, isolating writes, adjusting transaction boundaries, or using append-only corrections.

## 34. MongoDB: Selective Recovery Instead of Replacing the Whole Collection

For MongoDB, a general workflow:

1. Determine the timestamp/keys and availability of backups/PITR.
2. Restore the backup to an **isolated cluster/database** using the deployment-appropriate mechanism.
3. Read recovered documents by `_id` and migrate schemas if needed.
4. Read current production state with an appropriate read concern.
5. Classify: matching incident tombstone, updated, recreated, intentionally deleted.
6. Apply conditional updates using a filter with `_id`, `version`, and `deleteOperationId`.
7. Check `matchedCount` and audit the result.
8. Reconcile change streams and projections.

A `replaceOne` filtering only on `_id` can overwrite the current record. A blind `upsert:true` can both resurrect valid deletes and create duplicate business effects.

### Hard-Delete with `deleteMany`

If MongoDB does not retain application tombstones, documents can be restored with a **unique insert** to prevent overwriting existing keys. However, you must rely on audit logs/change streams to prove the key truly belonged to the incident, and evaluate conflicts from valid deletes/recreations.

## 35. MongoDB Java: Conditional Restore with Tombstones

Example with the MongoDB Java synchronous driver, assuming each document has fields `version`, `deleted`, `deleteOperationId`; driver dependencies and version are configured separately:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;
import static com.mongodb.client.model.Updates.unset;

final class BookingRecoveryMongo {
    static boolean restoreOne(
            MongoCollection<Document> bookings,
            String id, long expectedVersion,
            String badOperationId, String recoveredStatus,
            String restorationId) {

        UpdateResult result = bookings.updateOne(
            and(
                eq("_id", id),
                eq("version", expectedVersion),
                eq("deleted", true),
                eq("deleteOperationId", badOperationId)
            ),
            combine(
                set("status", recoveredStatus),
                set("deleted", false),
                set("version", expectedVersion + 1),
                set("restorationId", restorationId),
                unset("deleteOperationId")
            )
        );
        return result.getMatchedCount() == 1;
    }
}
~~~

### Limitations of the Example

- This operation is **atomic on one document** under MongoDB update semantics; it does not guarantee atomicity across related collections.
- `id`/`recoveredStatus` must come only from an **approved manifest**, not arbitrary requests.
- The code does not validate schemas, field histories, business invariants, or idempotent event emission.
- The `version` field must be respected by all writers; if one write bypasses the version protocol, the guard is insufficient.
- Appropriate read/write concerns, TLS, authorization, logging, and retries are required for the deployment.
- Do not use `upsert:true` here: a mismatched tombstone must be treated as a conflict, not an uncontrolled insert.

## 36. MongoDB: Insert-if-Absent for Hard Deletes

If current lacks `_id=R101`, an insert with unique `_id` fails if another writer already created a record with that same ID beforehand. This provides a protective layer against overwrites.

However, you still need:

~~~text
Evidence:
  R101 was deleted by job INC-518.

Current state:
  R101 is absent at apply time.

Policy:
  No legitimate delete/re-key after incident.
  Business invariant permits restoration.

Action:
  INSERT new restoration record with traceability
  relying on unique key constraint.
~~~

If a concurrent write wins the race, **do not fall back to replace/upsert**. Record the conflict and inspect current state.

### Change Streams

Change streams can assist in investigating delete events/resuming per product contract and retention. **Do not assume a change stream delete event alone includes the full pre-deletion document**; pre-image capability must be enabled/supported or a backup is needed.

## 37. Cassandra: Tombstones and Timestamps Matter Greatly

Cassandra/wide-column storage has deletion tombstones and timestamp semantics. A deleted record may not recover simply by putting an old SSTable back onto a live node.

Key considerations:

- Tombstones can beat older cells under timestamp/merge rules.
- If data is rewritten with an **inappropriate timestamp**, the record may remain shadowed or overwrite a newer write.
- TTL, compaction, repair, and tombstone garbage collection affect timing and safety.
- An old SSTable file is not a consistent snapshot of the entire keyspace while the app is writing.
- Restoring via bulk load/sstable tools carries specific version, topology, and operational safety requirements.

### Sound Approach in Principle

1. Restore snapshot/backup in an isolated environment per version documentation.
2. Extract affected partition keys/rows and evidence.
3. Inspect current state and application-level timestamps/versions.
4. Build compensating writes using version/CAS protocols or accepted authority logic.
5. Avoid manually forging timestamps to "force old data to win" when there is risk of overwriting legitimate writes.
6. Run repair/reconcile per cluster runbook.

**Do not arbitrarily alter `gc_grace_seconds` or load old SSTables into production** just to make deleted rows reappear; that can introduce inconsistency and break anti-entropy assumptions.

## 38. Cassandra: LWT/CAS and Limitations

If business data is protected by a table/version protocol supporting lightweight transactions (LWT), recovery can use conditional writes to guard an expected state:

~~~sql
-- Illustrative CQL: schema must actually contain the corresponding columns.
UPDATE booking_state
SET status = 'RESTORED',
    version = 9
WHERE reservation_id = 'R101'
IF version = 8;
~~~

The `[applied]=true/false` result determines whether the condition succeeded within LWT guarantees. This CQL statement **does not prove on its own** that version 8 was an accidental delete, does not synchronize all tables, and does not replace audit/business review.

### Caveat

Cassandra data modeling does not encourage cross-partition transactions by default. If recovery needs to update multiple tables or materialized views, design an idempotent workflow/reconciliation or different transaction boundary rather than assuming single-row LWT covers the whole business flow.

## 39. DynamoDB: PITR Restores to a New Table

In DynamoDB, PITR and on-demand backups have specific restore semantics that generally create a **new table** instead of rolling back over existing data. This is advantageous for comparison and selective recovery.

Workflow:

~~~text
Production table
       |
PITR before accidental deletion
       |
       v
Recovery table (separate)
       |
       v
Read affected keys / transform
       |
       v
Conditional PutItem/UpdateItem to production
       |
       v
Validate + reconcile Streams/indexes
~~~

### Things to Verify

- Post-restore table/index configuration, capacities, and encryption settings.
- IAM, tags, TTL, Streams, auto scaling, and regional replication configuration.
- Exact recovery point within the retention window.
- Cost for the restored table and reads/scans.
- Avoid automatically triggering event processors/schedulers on recovered data.

Do not assume restoring to a new table automatically copies every operational setting from the source; verify against service documentation and snapshot settings.

## 40. DynamoDB: Conditional Writes to Prevent Overwrites

If a hard-deleted item **definitely belongs to the incident** and the key is still absent, a conditional put can be used:

~~~text
PutItem recovered item
ConditionExpression:
    attribute_not_exists(pk)
~~~

With composite keys, verify uniqueness across the **full primary key** per table/condition expression semantics. If the item already exists, the condition fails and the worker must route it for review rather than switching to an unconditional update.

### AWS SDK for Java v2 Example

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model
        .ConditionalCheckFailedException;

final class DynamoRecovery {
    static boolean insertMissingOnly(
            DynamoDbClient db,
            String tableName,
            String pk, String sk,
            String recoveredStatus) {

        PutItemRequest request = PutItemRequest.builder()
            .tableName(tableName)
            .item(Map.of(
                "pk", AttributeValue.builder().s(pk).build(),
                "sk", AttributeValue.builder().s(sk).build(),
                "status", AttributeValue.builder()
                    .s(recoveredStatus).build()))
            .conditionExpression("attribute_not_exists(pk)")
            .build();

        try {
            db.putItem(request);
            return true;
        } catch (ConditionalCheckFailedException conflict) {
            return false;
        }
    }
}
~~~

This is a skeleton, not a production script: real items also carry version, owner, amounts, audit fields, restoration ID, and required attributes; the client must use least-privilege IAM, deadline/retry policies, and encryption. **Do not catch every exception and treat it as a conflict**: timeouts have unknown outcomes, and throttling/network/auth errors require separate handling. When the condition fails, inspect and reconcile against the current item.

## 41. DynamoDB: Version Guard on Existing Items

If an application tombstone exists:

~~~text
pk=RESERVATION#R101
sk=STATE
version=8
deleted=true
deleteOperationId=job-42
~~~

An `UpdateItem` with a condition checking `version=8 AND deleted=true AND deleteOperationId=job-42` protects the update just like CAS. For multi-item transactions, use the supported transactional API if the invariant truly sits within its scope.

### Streams and Global Tables

Recovery writes can appear in Streams or replicate to other regions. Define event types/idempotency and understand global replication last-writer/conflict semantics; **do not assume a write accepted in region A is automatically safe across all regions without checking service policy**.

## 42. Redis: When to Restore vs. When Only to Rebuild

Redis is commonly used as a cache:

~~~text
Authoritative Booking DB → Redis Cache
~~~

If Redis keys are deleted while the authority remains intact, normally **repopulate the cache** from the authority or let cache misses rebuild naturally, with rate limiting to prevent stampedes.

If Redis is the primary datastore, backup/persistence recovery must follow its configuration:

- RDB snapshot.
- AOF/rewrite log under appropriate configuration.
- Replication/failover history.
- TTL/expiration semantics.
- Key namespaces and types.

### Warning on Restore Commands

A bulk `FLUSHDB`, `RESTORE ... REPLACE`, or loading an old snapshot into production can overwrite valid current keys/TTLs. Prefer **restoring an isolated Redis instance**, extracting verified keys, and applying them with appropriate atomic conditional/idempotent mechanisms.

## 43. TTL and Expiration: Do Not Resurrect Intentionally Expired Data

Suppose a voucher uses TTL:

~~~text
Backup: voucher V1 expires at 10:10
Current time: 11:00
~~~

Restoring the old record with a fresh one-day TTL lets an expired voucher work again in violation of policy.

### Must Distinguish

- Accidentally deleted data.
- Data that expired legitimately.
- Data required to be deleted by retention policy.
- Data deleted at the data subject's privacy request.

**Never resurrect data under an obligation to stay deleted.** Recovery may require redaction/skipping per retention/privacy policies even if backup bytes still hold it.

## 44. Search Index and Projections: Recovering from Authority

If the MongoDB/DynamoDB/Cassandra authority is still valid, while an OpenSearch/Elasticsearch index was accidentally deleted:

~~~text
Authority → Snapshot/export → New search index
          → CDC catch-up → Validate → Alias cutover
~~~

Creating a new index/projection reduces the risk of overwriting live search traffic. Once CDC catches up and queries/freshness are verified, perform a controlled alias/routing cutover.

### Notes

- Restoring an old index snapshot while ignoring post-snapshot CDC leaves data stale.
- Document counts alone will not catch wrong contents or stale versions.
- Index build/merge consumes disk, network, and CPU.
- Valid delete events after the snapshot must be replayed; do not resurrect user-deleted documents.

**Just because a read model can be rebuilt does not mean the write authority can be rebuilt from the read model.**

## 45. CDC Replay to Preserve Legitimate Writes After the Recovery Point

One approach:

~~~text
PITR snapshot at watermark W0
        |
        v
Recovery copy
        |
        +→ Replay good events after W0
        |      (exclude/reverse bad operation carefully)
        |
        v
Reconstructed candidate state at W1
        |
        v
Compare with current authority
        |
        v
Conditional merge
~~~

### It Is Not as Simple as "Dropping the Delete Event"

If a valid update occurred after a delete event on the same aggregate, dropping the delete while keeping the update can create a history inconsistent with actual business logic. You need domain-aware event reconciliation, idempotency, version/causal ordering, and invariant verification.

**Event replay is not always reversible**: an already captured payment or sent email is not undone by replaying database events.

## 46. Deduplication and Ordering in Recovery

Suppose events are:

~~~text
E101: created R101 v7
E102: bad-deleted R101 v8
E103: user-restored R101 v9
~~~

If recovery replays E101 after E103 without a version guard, current state regresses.

Mechanisms:

- Event ID to prevent duplicate delivery.
- Aggregate version to preserve ordering.
- Gap detection if E102/E103 are missing.
- Snapshot watermark to stitch sources together.
- Consumer checkpoints after durable effects.
- Business-intent ID to prevent double charging/booking.

A Kafka/stream "exactly-once" configuration does not automatically span external NoSQL stores and side effects. You must state the **atomic transaction boundary** of each outcome.

## 47. Related Data Must Be Reconciled

Restoring a booking document can impact:

~~~text
Booking R101
    |
    +→ Inventory allocation
    +→ Payment ledger
    +→ Loyalty points
    +→ Notification history
    +→ Search projection
    +→ Analytics event
~~~

Increasing booking counts alone without synchronizing ledger/inventory can lead to overselling or double-crediting points.

### Identity-Level Reconciliation

- Reservation IDs and status.
- Inventory reserved units per listing/date.
- Payment intent IDs and captured amounts.
- Loyalty award uniqueness.
- Outbox/consumer checkpoints.
- Source-vs-projection versions.

**Comparing total counts is insufficient**: one missing record plus one duplicated record leaves the total unchanged.

## 48. Business Correctness When Recovering Financial Transactions

A customer who has already paid and received confirmation must not be charged again simply because a booking record was restored.

The protocol must:

1. Disable outbound external payment calls from recovered snapshots by default.
2. Check the payment authority/ledger before issuing compensations.
3. Use a stable business idempotency key.
4. Distinguish create, restore, refund, and chargeback.
5. Audit actor/incident and approval for compensations.
6. Reconcile amounts by currency/minor units.

If payment data is sensitive, backup/recovery must comply with security and legal policies; do not export full secrets/payment details into recovery reports.

## 49. Multi-Tenant: Recover the Right Tenant Without Mixing Data

A poorly filtered script:

~~~text
Restore all reservationId starting with "R"
~~~

In a multi-tenant system, the same display reservation ID may exist across two tenants if the true primary key is `(tenantId, reservationId)`.

### Safety Conditions

- Affected keys must use the **full authoritative key**, not just a display ID.
- Manifest must include tenant/project/partition scope.
- Execution identity may read/write only the scope being recovered.
- Queries and apply filters must enforce tenant predicates.
- Audit and business owners should inspect cross-tenant samples.
- Do not use a super-admin account for all steps when least privilege is possible.

**A recovery script can become a cross-tenant data leak** even if data is technically restored.

## 50. Securing the Recovery Environment

Recovery data often contains PII deleted from production upon request or sensitive historical content.

Required controls:

- Isolated network with no public endpoints.
- Dedicated service identity/least privilege.
- Encryption at rest and in transit.
- Access audit, approvers, and restricted exports.
- Disable auto-running scheduled jobs, CDC consumers, and notification workers.
- TTL/cleanup for recovery artifacts after the incident.
- Redact logs/diffs; use hashes where sufficient.
- Dedicated policies for retention, legal hold, and privacy deletion.

**More recovery copies mean a larger attack surface and greater data-protection obligations.**

## 51. Roles During a Recovery

| Role | Responsibility |
| --- | --- |
| Incident commander | Coordinates response, decides when to apply/cutover |
| Database/platform engineer | Backup, PITR, topology, capacity |
| Application/domain owner | Business invariants and conflict resolution |
| Security/privacy | Permissions, logs, retention, compliance |
| Data analyst/QA | Diffs, samples, reconciliation |
| SRE/on-call | SLOs, dashboards, rollback, and communication |
| Provider support | Managed-service support per contract |

A job writing tens of thousands of records should enforce **separation of duties**: plan author and approver/reviewer should not necessarily be the same person, depending on organization size and risk.

## 52. Runbook Workflow from Detection to Verification

~~~text
DETECT
  Missing records / delete audit / SLO signal
       |
       v
CONTAIN
  Stop bad writer; preserve evidence and retention
       |
       v
SCOPE
  Affected keys, tenants, delete operations, timestamps
       |
       v
RESTORE ISOLATED
  PITR/snapshot to protected recovery target
       |
       v
DIFF & REVIEW
  Backup state vs current vs later legitimate events
       |
       v
APPROVE
  Business rules, risk, data privacy, batches
       |
       v
CONDITIONAL APPLY
  Unique insert / CAS / transaction / compensation
       |
       v
RECONCILE
  Authority, ledger, inventory, CDC, search, cache
       |
       v
VERIFY & CLOSE
  SLO, completeness, audit, follow-up, cleanup
~~~

### A Runbook Is Not Just a List of Commands

It needs entry criteria, owners, decision points, pause/stop thresholds, pre/post conditions, evidence links, recovery fallbacks, and customer communication plans.

## 53. Pause and Rollback Criteria During Merge

A canary batch can expose bugs missed in a dry run.

Define stop thresholds beforehand:

- Unexpected spike in conflicts.
- Updated documents show unexpected versions.
- Payment/inventory invariants are violated.
- Sharp increase in database write latency/throttling.
- CDC backlog fails to drain.
- Restore operation triggers unintended side effects.
- Manifest/provenance mismatch or missing approval.

### Rollback Cannot Always Undo Everything

If recovery already sent emails or called payment APIs, undoing the DB write does not unsend the email or reverse the payment. That is why **prevention and canarying beat hoping for rollback**.

## 54. Proving Recovery Success

An acceptance report might include:

~~~text
Incident ID: INC-518
Affected keys verified: 50,000
Approved restores:      47,200
Conditionally applied:  47,180
Conflicts during apply:     20
Skipped intentionally:   2,800
Invariant violations:        0
Unresolved cases:           20
CDC catch-up: complete to required watermark
Search freshness SLO: recovered
Business owner signoff: pending/approved
~~~

Numbers are illustrative; unresolved cases must have a disposition and owner. Do not report "100% recovery success" while 20 unresolved conflicts remain.

### Verification Should Cover

1. IDs and values/hashes.
2. Monotonic versions and no overwritten current records.
3. Correct tenant/owner.
4. Relationship/invariant checks.
5. SLO and read/write behavior.
6. CDC/search/cache correctness.
7. Downstream ledgers and external side effects.
8. Security/audit and privacy constraints.

## 55. RPO/RTO in Selective Recovery

Suppose:

~~~text
10:05  Bad delete
10:20  Detected
10:45  Isolated restore ready
11:00  Manifest approved
11:20  Conditional merge completed
11:40  Reconciliation completed
~~~

If RTO is measured from detection until essential features and data are usable, the duration is **80 minutes** from 10:20 to 11:40. Measuring from incident start gives a different impact window.

### Do Not Count Only Restore-Job Duration

The provider may report "restore job completed" at 10:45, yet the application is not recovered until 11:40. End-to-end RTO must include scope identification, approvals, merge, validation, cutover, and business-required reconciliation.

## 56. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Restoring over production | Loses newer valid writes | Isolated restore + merge |
| Picking too old a snapshot | Missing newer records | PITR and CDC replay |
| Checking only record counts | Misses duplicate/missing IDs | Set/ledger reconciliation |
| Copying entire old document | Resets valid newer fields | Field-level conditional patch |
| Blind upsert | Overwrites current record | Unique insert/CAS |
| Treating absence as accidental delete | Resurrects valid deletes | Audit/provenance |
| Using client timestamp to pick winner | Wrong ordering due to skew | Version/commit sequence |
| Writing back old version | Downstream skips event/corrupts order | Compensating new version |
| Ignoring CDC | Search/cache stay stale | Rebuild/replay/watermark |
| Re-sending business side effects | Double charge/award/email | Stable business identity |
| Running restore directly in prod env | Unintended triggers/workers fire | Isolation/gating |
| Ignoring TTL/retention | Resurrects must-delete data | Privacy/expiry policy |
| CQL/SSTable restore ignoring tombstones | Data resurrection/suppression | Engine-specific recovery plan |
| Treating cache as source | Restores stale data | Authority-first |
| Skipping dry-run/approval | Overly broad write scope | Manifest + review + canary |
| Changing backup settings in panic | Loses recovery points | Preserve evidence safely |
| Non-idempotent retries | Multiple restoration effects | Restoration ID/CAS |

## 57. Designing to Prevent Accidental Deletion

Even good recovery is expensive. Reduce risk via:

- Least-privilege service roles: jobs delete only within needed scope.
- Separate `deleteMany`/`truncate`/`drop` from normal accounts.
- Deletion approval for broad-scope operations.
- Dry-run count/sampling before mass deletion.
- Feature flags and rate limiting for cleanup jobs.
- Appropriate soft-delete/tombstone retention.
- Backups/PITR with restore drills.
- Audited change scripts and peer review.
- Idempotency/version protocol for mutations.
- Alerts on sudden spikes in delete rate.
- Delete protection and control-plane policies.

Not all data should be soft-deleted forever: privacy/retention requirements mandate deliberate deletion limits.

## 58. Soft Delete: Benefits and Costs

A document:

~~~json
{
  "id": "R101",
  "status": "CONFIRMED",
  "deletedAt": null,
  "version": 7
}
~~~

When deleted:

~~~json
{
  "id": "R101",
  "status": "CONFIRMED",
  "deletedAt": "2026-11-14T03:05:00Z",
  "deleteOperationId": "cleanup-42",
  "version": 8
}
~~~

Benefit: preserves evidence and allows conditional undelete. However:

- Every query must handle `deletedAt` properly.
- Unique constraints/indexes may need redesign.
- TTL/compaction/storage costs increase.
- Unsuitable for long-term retention of data subject to hard-delete mandates.
- Legitimate deletes must still be distinguished from accidental ones.

**Soft delete aids recovery, but it is no substitute for backups, audits, or privacy compliance.**

## 59. Guardrails for Batch Cleanup

A delete job should follow a safe pipeline:

~~~text
SELECT candidates (read-only)
    |
    v
Count + sample + tenant/date boundaries
    |
    v
Review threshold and approval
    |
    v
Write immutable deletion manifest
    |
    v
Delete in bounded, idempotent batches
    |
    v
Audit each batch and post-delete counts
~~~

### Example Guard Condition

If a job normally deletes 100–1,000 keys/day and today estimates 50 million, **auto-halt or require approval**—do not treat huge volume as proof the job needs to run faster.

Do not rely solely on a dry run taken hours earlier if data changes rapidly; apply may require expected-version conditions.

## 60. Proper Alerts for Early Detection

| Metric/Event | Used to Detect |
| --- | --- |
| Delete operations per minute | Abnormal deletion rate |
| Delete count/estimated candidate count | Cleanup exceeding expectation |
| High-risk admin commands | Drop/truncate/index deletion |
| Backup/PITR coverage | Loss of recovery window |
| Oldest CDC position age | Recovery/replay log nearing expiry |
| Unexpected zero-result queries | Read failures/accidental deletion |
| Inventory/booking invariant mismatch | Business harm |
| Search source-vs-index count/version drift | Broken projection |
| New restore versions applied | Recovery progress |
| Conflict rate/rejected CAS | Restore colliding with concurrent writes |

Do not page on routine TTL expirations alone. Alerts should match **risk and blast radius**, include an owner/runbook, sample thresholds, and distinguish planned changes.

## 61. Recovery Drills Must Use Representative Data

A drill might:

1. Create a synthetic dataset spanning multiple tenants and versions.
2. Take a backup/PITR baseline.
3. Perform valid user writes.
4. Accidentally delete a subset via a test job.
5. Continue updating and validly deleting other records.
6. Restore to an isolated environment.
7. Generate a dry-run manifest.
8. Run conditional merge while intentionally triggering conflicts.
9. Reconcile CDC/search/ledger.
10. Measure RTO and check every invariant.

### What Must Be Proven

- Affected data is rescued.
- Unrelated data remains intact.
- Concurrent writes are not overwritten.
- TTL/privacy deletes are not resurrected.
- Recovery retries do not duplicate effects.
- Projections catch up to the source.

A drill that merely succeeds at restoring a backup and reading one record **is insufficient** to validate selective recovery safety.

## 62. Fault Matrix for Recovery

| ID | Fault | Expectation |
| --- | --- | --- |
| F1 | PITR point outside retention | Stop and report gap, do not guess |
| F2 | Snapshot restore missing indexes/roles | Detect before apply |
| F3 | User recreates record during dry run | CAS/unique condition prevents overwrite |
| F4 | User updates after plan approval | Conflict, no blind retry |
| F5 | CDC delete event arrives after snapshot | Reconcile ordering/version |
| F6 | Recovery worker crashes mid-batch | Idempotent restart |
| F7 | Duplicate restoration request | Stable restorationId prevents double effect |
| F8 | Search consumer paused | Backlog alert, catch-up |
| F9 | KMS key/secret unavailable | Fail closed with runbook |
| F10 | Record required deleted by privacy law | Skip/redact, do not resurrect |
| F11 | Business ledger already shows payment captured | Do not create new payment |
| F12 | Old schema backup | Migrate and validate |
| F13 | Cassandra tombstone beats old cells | Engine-aware restore without arbitrary timestamp overwrite |
| F14 | Redis restore with `REPLACE` | Do not overwrite existing keys |
| F15 | Throttling during apply | Bounded backoff/monitor SLO |
| F16 | Recovery target triggers webhook | Environment isolation/gating |

## 63. Practice Exercises

### Exercise 1 — Full Restore

Snapshot at 09:55, accidental deletion at 10:05, user creates a new booking at 10:12. What happens if production is restored directly to 09:55?

**Hint:** valid writes after the snapshot can be lost.

### Exercise 2 — Identifying Authority

The search index lost 1 million documents while the MongoDB authority is intact. Do you need to restore MongoDB? Sketch the rebuild pipeline.

### Exercise 3 — Timeline

A delete job runs from 10:05 to 10:08 with good writes interleaved. Why is choosing PITR "10:05" insufficient on its own to separate good and bad operations?

### Exercise 4 — Containment

A buggy cleanup job is running, yet the Booking API is still serving customers. Describe how to limit damage without freezing all writes.

### Exercise 5 — Evidence

PITR retention is 24 hours while CDC retention is 12 hours. Which sources must be protected immediately and why?

### Exercise 6 — Recovery Point

Deletion began at 10:05:00, a good write committed at 10:04:59, and the application clock has a 3-second skew. What evidence do you use to pinpoint the PITR target?

### Exercise 7 — Decision Matrix

Recovery copy has R101 version 7; current production has R101 version 9 from a user recreation. Overwrite or skip? Explain.

### Exercise 8 — Tombstone

R101 v8 is an accidental-delete tombstone; recovery holds v7. Describe the appropriate restoration event and new version.

**Hint:** compensating state v9, do not revert to v7.

### Exercise 9 — CAS Race

Recovery reads current v8; user writes v9 before recovery executes. What happens with an unconditional put? Write the expected-version condition.

### Exercise 10 — Hard Delete

Current key is absent with no audited delete reason. Why is insert-if-absent insufficient to prove the record should be resurrected?

### Exercise 11 — Legitimate Deletion

A user intentionally canceled a booking after the accidental deletion. The recovery copy still has the old booking. How do you prevent resurrection?

### Exercise 12 — Field-Level Patch

Backup has phone=123, address=A; current has phone=456, address missing due to a bug. How do you restore A without overwriting 456?

### Exercise 13 — Schema Migration

Backup has `totalPrice`, while production uses `amountMinor`/`currency`. Propose conversion and validation tests.

### Exercise 14 — Dry Run

A manifest has 50,000 records: 47,200 safe candidates, 1,900 current updated, 500 legitimate deletes, 400 unknown. Propose batching and approvals.

### Exercise 15 — Java Demo

Run `SelectiveRecoveryDemo.java`. Why is A restored while B and C are preserved? What concurrency guarantee does the model lack?

### Exercise 16 — MongoDB

Write a filter with `_id`, `version`, `deleted`, and `deleteOperationId` for a conditional update. What should happen when `matchedCount=0`?

### Exercise 17 — MongoDB Hard Delete

Why can `replaceOne` filtered only by `_id` be dangerous? What does unique insert help with, and what conditions are still missing?

### Exercise 18 — Cassandra

Explain why placing an old SSTable onto a node with newer tombstones is not a reliable restore approach. Describe the roles of timestamps and repair.

### Exercise 19 — Cassandra LWT

A conditional update `IF version=8` fails. Should you immediately fall back to an unconditional UPDATE?

### Exercise 20 — DynamoDB

PITR creates a separate recovery table. Design a pipeline reading candidates + performing conditional `PutItem` into production while handling `ConditionalCheckFailed`.

### Exercise 21 — DynamoDB Unknown Outcome

`PutItem` times out after the server may have already committed. How should the worker retry without causing duplicate effects or overwrites?

### Exercise 22 — Redis

Cache keys were deleted in Redis while the authoritative DB remains valid. When is rebuilding cache sufficient? Why avoid restoring a snapshot with `REPLACE`?

### Exercise 23 — TTL

A backup holds a voucher that expired at 10:10; current time is 11:00. Should it be restored with a new one-day TTL?

### Exercise 24 — CDC

Snapshot W0, post-W0 CDC events contain a bad delete interleaved with good writes. Design a selective replay that preserves valid updates.

### Exercise 25 — Ordering

Events v7, v8, and v9 arrive out of order. How do you prevent event v7 from overwriting state v9?

### Exercise 26 — Downstream Side Effects

A booking restore is interpreted by a consumer as `BookingCreated` and awards loyalty points twice. Describe the fix protocol.

### Exercise 27 — Inventory

A paid booking is restored while the inventory ledger did not change. Which invariants must be checked before reopening the API?

### Exercise 28 — Multi-Tenant

Two tenants both have display `reservationId=R101`. Which key must the manifest contain to avoid restoring into the wrong tenant?

### Exercise 29 — Privacy

A user executed a legitimate deletion under retention/privacy policy, yet the record remains in backup. Why must recovery skip it?

### Exercise 30 — RTO

Detected at 10:20; restore finishes at 10:45; merge finishes at 11:20; reconciliation finishes at 11:40. What is the RTO from detection to full recovery?

**Hint:** 80 minutes per the example definition.

### Exercise 31 — Fault Injection

Simulate two recovery workers concurrently applying the same record. Design the condition/unique key to prevent duplicate restoration effects.

### Exercise 32 — Compensating Event

Compare "writing back document v7" vs. "emitting `BookingRestored` v9". Which approach gives audit/CDC clearer semantics?

### Exercise 33 — Backup/Restore Drill

Design a drill containing a snapshot, post-snapshot good writes, bad deletes, user recreation, valid deletion, restore, and reconciliation.

### Exercise 34 — Runbook

Write a 10-step runbook from containment, evidence preservation, PITR isolation, and dry run through CAS merge and business signoff.

### Exercise 35 — Capstone Exercise

A rental app uses MongoDB as the booking authority, Redis cache, CDC to search, DynamoDB for part of state, and Cassandra for event history. A job accidentally deletes 100,000 bookings:

1. Determine impact via audit/change logs.
2. Stop the job while preserving unrelated valid writes.
3. Protect PITR/backup/CDC retention.
4. Restore necessary data into an isolated environment.
5. Build a manifest keyed by full tenant/business keys.
6. Classify re-created, updated, intentionally deleted, and unknown records.
7. Apply appropriate conditional updates/unique inserts/transactions.
8. Avoid re-triggering payment/email/loyalty effects.
9. Rebuild/replay cache/search/CDC with version guards.
10. Verify RPO/RTO, business invariants, unresolved conflicts, and signoff.

**Hint:** the success criterion is not "copied 100,000 documents back", but **rescuing the right data, leaving valid changes intact, and proving the result**.

## 64. Pre-Apply Recovery Checklist

1. Has the incident been classified as genuine deletion/corruption at the source?
2. Is the source of truth known for every data type?
3. Was the offending writer stopped without unnecessary disruption?
4. Have PITR, backups, CDC, and audit evidence been preserved?
5. Was the recovery point chosen from commit evidence?
6. Was the recovery copy created in an isolated environment?
7. Does the recovery target disable workers/webhooks and enforce least privilege?
8. Does the manifest carry full primary keys, tenant, incident ID, and provenance?
9. Are intentional deletes distinguished from accidental ones?
10. Have schema/index/TTL/retention/privacy constraints been checked?
11. Are current versions of candidates known?
12. Have records created/updated after the snapshot been classified?
13. Does apply use atomic CAS/unique insert instead of blind overwrite?
14. Does recovery emit a new version/audit event matching the contract?
15. Does the script carry an idempotent restoration ID?
16. Are double payment/loyalty/email/inventory effects prevented?
17. Are legitimate writes after the recovery point preserved?
18. Does batch apply include canarying, rate limiting, and stop conditions?
19. Are metrics tracked for applied/conflict/skip/failed counts?
20. Are CDC/backlog/source-to-visible freshness verified?
21. Are per-tenant correctness and relationship constraints verified?
22. Are identities/values reconciled rather than just total counts?
23. Are unresolved conflicts assigned to concrete owners?
24. Have appropriate business/security approvals been obtained?
25. Are actual RTO, lessons learned, and recovery artifact cleanup recorded?

## 65. Summary

1. **Accidental deletion must be distinguished from TTL, soft deletes, replica lag, and projection issues.** Do not restore before confirming the source actually lost data.
2. **Restoring an old snapshot directly over production can overwrite newer valid writes.** The safe default is isolated restore, diff, approval, then conditional merge.
3. **The affected-set manifest must carry evidence and full business keys.** Current absence alone does not prove a record should be resurrected.
4. **PITR/snapshots provide a recovery source**, not a substitute for business legitimacy checks or schema conversion.
5. **Version/CAS/unique inserts guard against concurrent writes**; timestamp-based last-write-wins or unconditional upserts can corrupt current state.
6. **Recovery should be recorded as a compensating event with a new version and restoration ID**, rather than silently rewinding state/version to the past.
7. **Each NoSQL engine has distinct constraints:** MongoDB conditional document updates, Cassandra tombstones/timestamps, DynamoDB PITR/conditional writes, Redis TTL/restore semantics.
8. **CDC, search, and cache must be replayed/rebuilt by watermark/version**, while preserving valid post-recovery-point deletions.
9. **Business effects outside the database must be reconciled**: restoring a booking must not automatically capture payment or award loyalty points again.
10. **Security and privacy cannot be skipped**; backups may still hold data required to be deleted, and recovery targets must stay isolated and be cleaned up afterward.
11. **RTO is the time to restore all required functions and data**, not merely restore-job duration.
12. **Successful recovery requires evidence**: affected IDs, versions, invariant checks, unresolved conflicts, SLO/freshness, and signoff.

**Rule of practice:** When accidental deletion strikes, follow the sequence **"halt further deletion → preserve evidence → restore an isolated copy → verify what truly needs rescuing → apply conditionally → reconcile all valid changes and side effects"**. The goal is not only bringing old data back, but **preserving live valid data**.
