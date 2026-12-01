# Logical Expiration Time and Physical Data Reclamation Time in NoSQL

## 1. Does an "expired" record actually vanish immediately?

Suppose a login system generates a one-time password (OTP) valid for **5 minutes**. The code is issued at 10:00:00 and expires at 10:05:00. A user enters the code at 10:05:02. The application must reject it, even if the code record still exists in the database.

This leads to two **different** questions:

1. **When is the data no longer usable by business rules?** This is the **logical expiration** time.
2. **When are the record, index, or storage regions actually cleaned up?** This is the **physical deletion/reclamation** process.

A NoSQL system may mark data as expired and hide it from queries while keeping the bytes in memory or on disk for some time, waiting for background scans, asynchronous deletion, or compaction.

```text
10:00:00                     10:05:00
   |                            |
   v                            v
OTP created                Logical expiration
   |                            |
   +---- permitted for use -----+
                                |
                                +--- no longer valid by business rules ---+
                                                                          |
                                                           background cleanup may run
                                                                          |
                                                                          v
                                                             removed from storage structures
                                                                          |
                                                                          v
                                                              space reclaimed afterward
```

**Never design OTP security on the assumption that a deletion job will run at the exact second of 10:05:00.** Validation logic must check the deadline and state right when processing the request. A database's TTL mechanism is a lifecycle and capacity management layer, not implicitly a business deadline SLA.

In NoSQL, this distinction is especially important because many systems rely on distributed storage, replicas, caches, write-ahead logs (WAL/commit log), LSM structures, and background sweeps.

## 2. Time model: multiple milestones, not just one TTL

When describing a record's lifecycle, distinguish:

| Symbol | Milestone | Meaning |
|---|---|---|
| \(t_w\) | Data written | Record is created/committed |
| \(t_e\) | Logical expiration | From this moment on, the record is no longer eligible for use |
| \(t_h\) | Hidden from read path | Application or datastore stops returning the record as valid data |
| \(t_d\) | Deleted from active dataset | A delete/expiry cleanup operation has been applied |
| \(t_r\) | Space reclaimed | Memory, disk pages, or storage files become reusable |
| \(t_b\) | Expired across other copies | Backups, snapshots, exports, or related stores have expired/been handled per policy |

For example, **one** possible sequence could look like:

```text
tw            te = th             td                  tr               tb
|---------------|-------------------|-------------------|----------------|
 write       expire             cleanup/delete     compaction/GC    backup expires
             + hide reads
```

This is merely an **illustrative timeline**, not a mandatory ordering across all datastores:

- A system using lazy expiration may only delete a key when accessed after \(t_e\).
- With a MongoDB TTL index, a document may still appear in normal queries **after \(t_e\)** until the background sweeper actually removes it. In that case, the application must filter by deadline itself to achieve \(t_h \approx t_e\).
- Manual deletion or permission revocation can invalidate data **before the expected TTL**.
- Replicas, caches, snapshots, and backups have their own milestones; no single \(t_d\) or \(t_r\) represents the entire system.

If the lifetime is \(T\) seconds from write time, the simple expression is:

\[
t_e = t_w + T
\]

For instance, \(T=300\) seconds for an OTP issued at 10:00:00 yields \(t_e=10{:}05{:}00\). This formula says nothing about when memory or disk space is reclaimed.

### The "still valid" condition should be stated explicitly

For a login session with `expiresAt` and `status`, the rule is typically:

\[
\operatorname{usable}(x,t)
= (\operatorname{status}(x)=\text{ACTIVE})
\land (t < \operatorname{expiresAt}(x))
\land \neg \operatorname{revoked}(x)
\]

Using the boundary above, **at the exact timestamp `expiresAt` the record is already invalid**. Standardize the `<` vs `<=` comparison operator and time representation across all services so two components do not behave differently at the boundary.

## 3. Terms commonly conflated

### TTL — Time to Live

**TTL** is typically the duration a key, item, or value is allowed to live, such as 300 seconds. In some APIs, TTL configures an **automatic deletion mechanism**. In others, a TTL attribute is merely data inspected by a background worker.

TTL alone does not answer "when must access be blocked" if the engine does not guarantee hiding data immediately upon expiration.

### `expiresAt` — Absolute expiration timestamp

`expiresAt` is a timestamp, such as `2026-11-14T10:05:00Z`. It lets applications compare directly against current time and is easier to synchronize across services than having each component compute TTL relative to request arrival.

### Retention period

**Retention** is the policy dictating how long data is kept for product, operational, or regulatory reasons. An event might stop being displayed after 30 days while audit logs must be kept for 180 days. Access lifetimes and retention periods can therefore differ.

### Tombstone

In certain distributed/LSM storage engines, deletes or TTL expirations are represented by **tombstones** to prevent stale data from reappearing during record reconciliation. A tombstone does not necessarily reduce disk usage immediately.

### Compaction, garbage collection, vacuum

These are cleanup/restructuring processes that purge dead values and/or reclaim storage space. **Names, timing, and reclamation behavior vary by datastore**. Never equate "`DELETE` succeeded" with "every byte on the device has been overwritten."

### Eviction differs from expiration

**Eviction** drops data due to memory/capacity management policies and can happen **before TTL**. **Expiration** is data reaching the end of its time-based validity rule. For example, a cache may evict a non-expired key when RAM runs low; that is not proof the key expired in business terms.

## 4. Separating two roles of TTL: storage management and business enforcement

In design, keep two layers distinct:

**Business layer:** checks whether the record is still usable—e.g., verifying OTPs, permitting session reads, enforcing access control, consuming tokens, or accepting reservations.

**Storage layer:** cleans up records no longer needed in hot read/write paths, reducing disk and index pressure. This process may be asynchronous.

```text
Incoming request
     |
     v
Read record
     |
     v
Check status, expiresAt, revokedAt, owner
     |
     +-- invalid --> reject immediately, even if record still exists
     |
     +-- valid ----> execute conditional operation

In parallel:
TTL monitor / expire cycle / sweeper / compaction
     |
     v
Clean up data and reclaim resources per policy
```

Some datastores hide keys past TTL directly on the read path, yet that never removes the need to check **additional rules** such as revocation, owner, single-use consumption, order state, or legal hold.

## 5. MongoDB: TTL index deletes in the background, without hiding automatically at the deadline

MongoDB provides **TTL indexes** to automatically delete documents based on a timestamp field. Typically, a TTL index on a BSON Date field lets the engine periodically locate and remove expired documents.

### 5.1. Storing an absolute expiration timestamp

Example creating an authentication sessions collection:

```javascript
db.sessions.insertOne({
  _id: "SID-1001",
  userId: "U01",
  status: "ACTIVE",
  createdAt: new Date(),
  expiresAt: new Date(Date.now() + 5 * 60 * 1000),
  version: 1
});
```

Adding the TTL index:

```javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
```

Here, `expireAfterSeconds: 0` means `expiresAt` itself serves as the **deadline timestamp**, rather than creation time plus a shared TTL duration. MongoDB's TTL index uses the timestamp in the indexed field to identify deletion candidates.

**Crucial point:** TTL scanning and deletion happen asynchronously in the background. It is not a timer guaranteeing deletion at the exact millisecond `expiresAt` arrives. Under high server load or large expired document backlogs, delay can exceed one scan cycle.

### 5.2. Authentication paths must filter logical expiration explicitly

Do not write:

```javascript
// NOT sufficient to prove the session is still valid.
db.sessions.findOne({ _id: "SID-1001" });
```

Because the document may remain in the database past its expiration timestamp. Instead:

```javascript
const now = new Date();

db.sessions.findOne({
  _id: "SID-1001",
  status: "ACTIVE",
  expiresAt: { $gt: now }
});
```

This query returns the session only if its status is `ACTIVE` and its deadline is after `now`. In production applications, obtain `now` from a controlled time source and ensure services synchronize clocks.

**Read-then-act still has a race:** a record valid at query time can expire before the subsequent write commits. For critical decisions, enforce deadline and status conditions directly inside an atomic write or appropriate transaction.

### 5.3. Single-use token consumption example

Suppose a token is single-use and records `consumedAt` once used:

```javascript
const now = new Date();

const consumed = db.sessions.findOneAndUpdate(
  {
    _id: "SID-1001",
    status: "ACTIVE",
    expiresAt: { $gt: now },
    consumedAt: { $exists: false }
  },
  {
    $set: {
      status: "USED",
      consumedAt: now
    },
    $inc: { version: 1 }
  },
  { returnDocument: "after" }
);
```

Both the condition and update occur in **a single atomic operation on the document**. If no match occurs, the token is expired, already used, revoked, or nonexistent. The application should not treat "not found" as sole proof that the TTL worker deleted it.

Timing note: `now` is captured when constructing the command. In systems needing strict deadlines, consider elapsed time between capturing `now` and database evaluation, client/server clock differences, and business commit boundaries. Server-side time mechanisms or tighter time protocols can be used if stricter accuracy is needed.

### 5.4. Limitations when using TTL indexes

- MongoDB TTL indexes normally rely on **a single timestamp field**; do not assume arbitrary compound indexes can express custom TTL rules.
- Having an expiration date field on a document **does not mean** `status`, `revokedAt`, or `legalHold` are checked by the TTL monitor.
- If a record must be retained under a legal hold, never leave it eligible for deletion by the TTL index; update the retention/deadline design or move it to an appropriate hold store.
- Expired documents **may still appear in queries** until TTL cleanup runs. Always filter on `expiresAt` in mandatory read paths.
- Sweeping very large batches of documents can add delete load, oplog writes, replication traffic, and index maintenance overhead.
- TTL removing a document from the active dataset does not mean backups or snapshots holding that document are immediately deleted.

## 6. Redis: keys expire logically, while RAM reclamation can lag

Redis supports attaching lifetimes directly to keys, for example:

```redis
SET otp:U01:request42 "hashed-value" EX 300 NX
TTL otp:U01:request42
```

In this example:

- `EX 300` sets a 300-second TTL.
- `NX` sets the key only if it does not already exist, useful for certain request-creation rules.
- `TTL` returns remaining seconds under Redis rules.

Past the deadline, reads against an expired key will not return the stale value as live data; Redis uses **passive expiration** on access and **active expiration** to clean up expired keys in the background.

### 6.1. "Unreadable" differs from "all memory reclaimed"

An expired key not yet scanned or accessed may still occupy memory briefly. That does not mean the application should be allowed to use it. Redis TTL primarily manages key lifecycles in the datastore, yet full memory reclamation timing is not a clock-accurate business SLA.

### 6.2. Checking TTL status

```redis
TTL otp:U01:request42
PTTL otp:U01:request42
EXISTS otp:U01:request42
```

In Redis:

- `TTL` returns remaining time in seconds if the key has an expiration.
- `-1` means the key exists **without a TTL**.
- `-2` means the key **does not exist** (or is no longer considered present because it expired).
- `PTTL` returns millisecond resolution.

**Warning:** applications must distinguish keys missing because they were never created, explicitly deleted, expired by TTL, or evicted. Looking only at `GET`/`EXISTS` usually hides the underlying cause.

### 6.3. Updating keys can alter their TTL

```redis
SET session:U01 "state-v1" EX 900
SET session:U01 "state-v2"
TTL session:U01
```

A standard overwriting `SET` **can clear any previously attached TTL**, unless you pass a preserve option or explicitly reset the expiration. This can cause a session meant to expire to survive far longer than intended.

When updating caches or sessions, choose explicitly between two policies:

- **Sliding expiration:** valid activity extends the deadline.
- **Absolute expiration:** fixed expiration time; value updates must never shift it.

Never accidentally turn an absolute TTL into a sliding or infinite one because of an update command.

### 6.4. Read-then-delete does not prevent races automatically

For a single-use token, the sequence:

```text
GET token
if present:
    do something
    DEL token
```

races when two workers read before deletion completes. Redis offers atomic operations like `GETDEL` (in supported versions) to **fetch and delete a key in one atomic command**. However, when "do something" involves external systems like writing to a database or calling payments, `GETDEL` atomicity **does not create a cross-system transaction**. Idempotency and proper error handling remain essential.

## 7. DynamoDB: TTL expiration is a background cleanup request, not a read filter

In Amazon DynamoDB, TTL typically relies on **a numeric attribute holding Unix epoch time in seconds**. An item might contain:

```json
{
  "pk": { "S": "SESSION#U01" },
  "sk": { "S": "SID#1001" },
  "expiresAt": { "N": "1794650700" },
  "status": { "S": "ACTIVE" }
}
```

In this example, `expiresAt` is an illustrative timestamp in seconds, not milliseconds. Once TTL is enabled on this attribute, DynamoDB can automatically delete expired items in the background.

**Key contrast with thinking "TTL is a filter":** expired items **can continue to exist and be returned by queries/reads** before background deletion completes. Sweeping runs asynchronously with no guarantee of removal at the exact Unix timestamp.

Therefore, valid session read paths must check:

```text
status == ACTIVE
AND expiresAt > currentEpochSeconds
AND not revoked
```

Pseudocode example:

```python
import time

def is_usable_session(item):
    if item is None:
        return False
    return (
        item.get("status") == "ACTIVE"
        and isinstance(item.get("expiresAt"), int)
        and item["expiresAt"] > int(time.time())
        and not item.get("revoked", False)
    )
```

In DynamoDB, conditional writes like `ConditionExpression` help protect session mutations on the write path. Relying solely on `FilterExpression` after a query does not automatically prevent reading capacity consumption and **does not replace** business checks at the decision point.

### TTL in seconds, not milliseconds

This is a frequent bug:

```python
import time

expire_in_5_minutes = int(time.time()) + 300  # seconds, matches epoch-seconds TTL
wrong_units = int(time.time() * 1000) + 300000 # milliseconds, NOT epoch seconds
```

Writing a millisecond timestamp into a TTL field expecting seconds can prevent data from expiring as planned. Conversely, misconverting a seconds timestamp into another unit can trigger premature deletion.

### Background deletion and the surrounding ecosystem

When DynamoDB sweeps TTL items, execution and timing differ from synchronous application deletes. If using DynamoDB Streams or Global Tables, understand how deletion events and replication behave in your topology. **Never assume every consumer and replica stops returning the item at the exact TTL second.**

## 8. Cassandra and LSM engines: TTL expiration, tombstones, compaction

In Apache Cassandra, data can be written with a TTL. For example, an inbox notification with a 24-hour lifetime:

```sql
CREATE TABLE notification_by_user (
    user_id text,
    notification_id timeuuid,
    body text,
    PRIMARY KEY ((user_id), notification_id)
);

INSERT INTO notification_by_user (user_id, notification_id, body)
VALUES ('U01', now(), 'Test notification')
USING TTL 86400;
```

Once TTL expires, expired cells are no longer considered "live" values on the read path per Cassandra's semantics. However, in an **LSM-tree** storage engine, on-disk data sits in immutable SSTables. Expiration or deletion is not simply locating a byte and erasing it in place.

Conceptual flow:

```text
WRITE with TTL
      |
      v
Memtable / commit log --> SSTables
                              |
                              v
                        TTL expires
                              |
                              v
                     Data no longer live
                     / tombstone semantics
                              |
                              v
                   Compaction + GC conditions
                              |
                              v
                   Old files can be replaced,
                   disk space can be reclaimed
```

### Why can't tombstones be dropped immediately?

In distributed storage, deletions/expirations must propagate to replicas. If a replica temporarily missed a delete, purging the deletion marker too early can cause stale data to **reappear** during synchronization. Thus, mechanisms such as **grace period**, repair, and compaction are tightly coupled.

Details like `gc_grace_seconds`, compaction strategies, purge timing, and repair responsibilities depend on Cassandra version and configuration. **Never lower the grace period just to reclaim disk space immediately** without understanding the impact on repairs and deleted data across replicas.

### Why does dense TTL usage consume extra resources?

If all records are written together and expire simultaneously, the cluster must process huge numbers of tombstones and heavy compaction work. Queries scanning across many expired cells also incur tombstone-reading/filtering overhead. That is why partitions, TTLs, compaction strategies, and load distribution must match business patterns rather than setting TTL and expecting disk usage to drop smoothly.

## 9. Comparing how NoSQL systems handle TTL

| System | Typical expiration config | Past deadline, what might reads see? | Common cleanup mechanism |
|---|---|---|---|
| **Redis** | TTL on key (`EX`, `EXPIRE`) | Keys past TTL are no longer treated as live on access; expiry mechanism handles them | Passive + active expiration |
| **MongoDB** | TTL index on timestamp field | Documents **may still be returned** until swept; app must filter | TTL monitor / background deletes |
| **DynamoDB** | Unix epoch-seconds attribute, TTL enabled | Expired items **may still be read** before background delete | Asynchronous TTL deletion |
| **Cassandra** | TTL on data/cells | Values past TTL are no longer live under read semantics; bytes may remain in SSTables | Tombstones + compaction/purge |
| **Application-side cache** | Memory cache/library TTL | Depends on implementation; may be expired-on-read or background eviction | Local cleanup/eviction |

This table compares **key concepts and behaviors**; it does not replace version or deployment documentation. Each engine also differs in replication, backups, snapshots, indexes, and write semantics.

Takeaway from the table: **never build a security API assuming "once TTL is set, no query can ever return an expired record."** Define validity conditions in the business layer, then implement them appropriately per datastore.

## 10. Physical reclamation timing also depends on storage layout

### 10.1. In-memory key–value stores

In an in-memory cache, when a key is swept, its memory may be returned to the allocator for reuse. However, **process/OS RAM usage** does not necessarily drop by the exact size of the deleted key: allocators, fragmentation, and memory management routines may retain pages for future allocations.

Therefore, "key expired" and "RSS dropped immediately" are two distinct concepts.

### 10.2. LSM-trees and immutable files

Many NoSQL engines use a **write-ahead log/commit log**, memtables, and SSTables or similar structures:

```text
WRITE new value
   |
   v
WAL / commit log
   |
   v
Memtable --> immutable SSTable A
                           |
DELETE / EXPIRE ----> tombstone / newer version
                           |
                           v
                   Compaction later
                           |
                           v
                  SSTable B / old file cleanup
```

Old values and tombstones can coexist physically until compaction/garbage collection eligibility is met. Reduction in **logical dataset size** often happens earlier than reduction in physical disk usage.

### 10.3. Indexes and derived data

Deleting a document can require deleting or updating:

- Secondary indexes.
- Materialized views / search indexes.
- Multi-tier caches.
- Aggregated rows when business rules require it.

You cannot conclude all data has been purged merely because querying the primary collection returns nothing. If an external index updates from events, monitor versions, retries, tombstones, and sync lag.

### 10.4. Snapshots, backups, and object versions

A record deleted from the live database can still exist inside:

- Periodic backups not yet past retention.
- Storage volume snapshots.
- Analytics exports.
- Disaster recovery replicas.
- Independently managed application and error logs.

Hence there are at least two separate goals:

1. **No longer visible/accessible through business paths.**
2. **No longer stored in locations covered by the deletion scope.**

The second goal requires retention policies, backup lifecycles, scheduled purges, and protections while backups still exist. Logical deletion or compaction alone never proves bytes were **securely erased** from all physical media.

## 11. Expiration, active deletion, permission revocation, and legal hold

Not every dataset follows "live for exactly T seconds, then delete."

| Data | When business utility ends | Reclamation policy to consider |
|---|---|---|
| OTP | After a few minutes or once consumed | Reject immediately; sweep key/token via TTL |
| Session | Expiry, logout, or revocation | Invalidate immediately even before TTL arrives |
| Temporary cart | After inactivity period | Clean up asynchronously; recover per business rules if needed |
| Search cache data | At TTL or when source changes | Invalidation and rebuild |
| Operational logs | End of defined retention | Purge storage and copies per policy |
| Profiles with deletion requests | When policy/rights require | Delete/anonymize data and verify linked systems |
| Records under legal hold | Per preservation order | **Must NOT be deleted by TTL** while hold is active |
| Historical orders/invoices | Transaction end does not end retention duty | Dedicated archival, protection, and purge policy |

### Do not use TTL as the sole compliance mechanism

A personal data erasure request may require blocking access immediately, deleting the source, and handling projections, caches, logs, and backups per applicable policy. **A TTL expiring days later** may fail requirements to stop using the data right away.

Conversely, legal obligations may require **retaining** data beyond default TTL. If a MongoDB TTL index targets `expiresAt`, placing a `legalHold: true` field beside it **does not automatically stop the TTL monitor from deleting it**. Design the system to actively remove the record from TTL eligibility or move it to an approved hold store, accounting for race conditions when enabling holds.

## 12. Record lifecycles should be modeled with states

A design with only `expiresAt` is sometimes insufficient to express business behavior.

Example session state machine:

```text
               +---------+
               | ACTIVE  |
               +----+----+
                    |
          +---------+----------+
          |                    |
      expired             logout/revoke
          |                    |
          v                    v
     +---------+         +----------+
     | EXPIRED |         | REVOKED  |
     +----+----+         +----+-----+
          |                    |
          +---------+----------+
                    |
                    v
             CLEANUP_PENDING
                    |
                    v
              PHYSICALLY
                REMOVED
```

This diagram is a **business model**; not every state must be persisted as a document field. An expired Redis key might never exist with `status: "EXPIRED"`: its state is inferred from time and the key is swept in the background. Still, when auditing, notifications, orchestration, or conditional deletes are needed, an explicit state machine prevents ambiguity.

A record can be revoked **before its deadline**. Therefore, usability checks rarely test only `now < expiresAt`; they also check `status`, `revokedAt`, `consumedAt`, tenant, permissions, or other conditions.

## 13. Clocks, timezones, and time precision

### 13.1. Use UTC and standardize units

For absolute deadlines, store explicit UTC timestamps or Unix epochs with standardized units:

```json
{
  "sessionId": "SID-1001",
  "issuedAt": "2026-11-14T10:00:00Z",
  "expiresAt": "2026-11-14T10:05:00Z"
}
```

Common mistakes:

- Clients sending local times without timezone offsets.
- Service A using **seconds**, Service B using **milliseconds**.
- Comparing deadlines against the user's phone clock.
- Daylight saving transitions or timezone shifts when calculating "end of day."
- Comparing date strings lexicographically without guaranteed consistent formatting.

Example rule: session deadlines are UTC instants, expired when `now >= expiresAt`. Data expiring at "end of day local time" must specify **whose regional calendar day** and convert it to a UTC instant.

### 13.2. Clock skew across services

In distributed systems, clocks drift. If an app server reads 10:05:02 while the database server reads 10:04:58, two checks can disagree.

Mitigations:

- Synchronize system clocks via an appropriate time service.
- Designate an authoritative clock for sensitive decisions.
- Never trust client clocks for granting access.
- Define clear time boundaries and acceptable skew tolerances.
- For security TTLs, prefer rejecting expired tokens upfront rather than relying on background cleanup.

Never claim every component shares the exact same "millisecond-accurate" timestamp merely because all store UTC timestamps.

### 13.3. Wall-clock time versus monotonic time

Wall-clock time serves absolute deadlines and logs, and can jump backward or forward under clock sync. Within a single process, measuring intervals or timeouts can use a **monotonic** clock to prevent time jumps from distorting elapsed duration. However, a process's monotonic value is not an absolute timestamp shareable across machines.

## 14. Races between lifetime extension and data cleanup

Suppose cart `CART-42` has `expiresAt = 10:00`. At 09:59:59, the user adds an item and the app wants to extend it to 10:30. Simultaneously, a cleanup worker is purging expired carts.

If the worker does:

```text
1. Read cart: expiresAt = 10:00
2. Wait in queue
3. DELETE cart by ID without rechecking deadline
```

then after the user extends to 10:30, the worker can still delete the valid cart.

### Conditional deletion at execution time

In MongoDB, a cleanup worker can filter on deadline and version:

```javascript
const observedVersion = 7;
const cutoff = new Date();

db.carts.deleteOne({
  _id: "CART-42",
  version: observedVersion,
  expiresAt: { $lte: cutoff },
  legalHold: { $ne: true }
});
```

If the user extended the cart and incremented `version` to 8, `deleteOne` matches nothing. The worker must inspect `deletedCount` and never assume finding an ID earlier guarantees it can still be deleted now.

**Limitation:** this illustrative command protects **a single document** against application-layer races. If the datastore has a built-in TTL index auto-deleting via `expiresAt`, the engine follows its own background rules; a `legalHold` field inside custom cleanup queries does not control the TTL monitor. When combining both, ensure all deletion paths respect policy.

### Session extensions should have explicit semantics

- **Absolute TTL:** fixed deadline from issuance; activity cannot extend it.
- **Sliding TTL:** each valid activity extends by duration T, usually capped by a maximum lifetime so a session cannot live forever.
- **Grace period:** an allowance to finish work started before the deadline if business rules permit; not physical cleanup lag.

Never treat "the record is still in the database" as "it can be extended anytime." For expired sessions, policy usually dictates issuing a new session rather than reviving the old one.

## 15. Soft delete is not physical reclamation

A common pattern sets:

```json
{
  "id": "DOC-88",
  "status": "DELETED",
  "deletedAt": "2026-11-14T10:05:00Z",
  "purgeAfter": "2026-12-14T10:05:00Z"
}
```

Read paths return only active-status documents; a sweeper removes records after `purgeAfter`. This helps when a recovery window is needed, to guard against accidental deletion, or to handle external dependencies.

However, soft delete does not automatically:

- Free storage bytes.
- Remove content from caches, search indexes, or replicas.
- Enforce deletion right at `purgeAfter`.
- Satisfy data-protection rules if sensitive information remains accessible through another path.

If users must not see deleted documents, enforce **`status != "DELETED"` or equivalent** on all relevant read paths. For by-ID APIs, hide them not only from lists but also block direct lookups.

### Retaining deletion markers to prevent data resurrection

In event streams, an `v9` update message can arrive after a `v10` delete message. If the projection completely erased the ID and forgot the version, the `v9` event can recreate the record.

A tombstone like:

```json
{
  "id": "DOC-88",
  "version": 10,
  "deleted": true
}
```

lets the projector reject stale events. This is a **distributed ordering and correctness** concern, distinct from whether storage-engine tombstones have compacted yet.

## 16. Backups and "permanent deletion": state claims accurately

When an account is deleted from the primary database, do not tell users "every byte has vanished from all systems" without verification backing that claim.

A deletion policy must inventory:

```text
Application database
    |
    +--> replicas
    +--> cache / search index
    +--> backups & snapshots
    +--> analytical warehouse / exports
    +--> event log / audit log
    +--> monitoring / error logs
```

Each branch has distinct mechanisms and retention windows. An organization may design:

1. Revoke read access and block usage immediately upon request.
2. Issue delete or anonymization commands at the source and derived stores.
3. Route deletion requests through a pipeline with state tracking and retries.
4. Apply retention policies to backups/snapshots and protect copies while they persist.
5. Maintain a procedure when restoring backups containing deleted data: **replay/reapply deletion requests before serving users**.
6. Keep minimal audit records proving completion without retaining unnecessary sensitive payloads.

Some architectures use **per-scope encryption keys** and key destruction (*cryptographic erasure*), yet this should only be used after designing and verifying key management, key copies, data scope, and the threat model. Never assume "deleting a key" equals erasing every plaintext copy in caches/logs or every backup scenario.

**Reclaiming disk space** is an operational goal; **inaccessible deletion** is an access/security goal; **policy-compliant deletion** also covers replicas, retention, and audits. The three goals cannot be treated as identical.

## 17. Cleanup workers: design for eventual convergence, not exact deadlines

If the datastore lacks a suitable TTL index, a **sweeper** service can locate expired records and delete them in batches.

Pseudocode:

```text
loop every configured interval:
    cutoff = trustedNow()

    candidates = queryByExpiryIndex(
        expiresAt <= cutoff,
        status allows purge,
        limit = batchSize
    )

    for candidate in candidates:
        deleteConditionally(
            id = candidate.id,
            version = candidate.version,
            expiresAt <= trustedNow(),
            no legal hold
        )

        record result and checkpoint

    throttle based on datastore latency and error rate
```

Key principles:

- **Use an index on the expiration field** where appropriate; never scan the entire collection continuously just to locate old records.
- **Bound batch size and deletion rate** to prevent CPU, I/O, compaction, or replication-lag spikes.
- **Idempotency:** rerunning the job must never mistakenly delete an extended record.
- **Retry with backoff:** transient errors must not drop checkpoints and skip records permanently.
- **Recheck conditions on delete:** guard against races with users extending deadlines or toggling legal holds.
- **Monitor backlog:** track unpurged expired record counts and the age of the oldest unpurged record.
- **Never treat the sweeper as an access-control boundary:** read paths must still filter logical expiration.

### Partitioning data by time

For large event logs with daily/monthly retention, data can be organized into **time-based partitions/buckets** to purge by range. Dropping a partition or time-bounded storage object can outperform millions of individual row deletes, depending on the engine and physical layout.

If retention requires deleting individual users independently, partitioning purely by time can make selective deletion complex. Therefore, **partition keys and retention policies must be designed together**.

## 18. Hot, cold, and long-term archival tiers

Some systems do not delete immediately after online query utility ends. Instead, data moves through tiers:

```text
HOT: online queries
   |
   | after 7 days
   v
WARM: slower queries, fewer indexes
   |
   | after 90 days
   v
COLD / ARCHIVE: retained for audit/regulations
   |
   | after valid retention
   v
PURGE per policy
```

The 7- and 90-day marks are illustrative. **Expiring from the hot tier** does not mean data must be deleted from all tiers. You must specify:

- When does a record stop being served via standard APIs?
- When does it move to archive, and who may access it?
- Is the hot copy deleted once archival is verified?
- When must data be purged from archives and backups?
- If held longer due to legal hold, how does the lifecycle adapt?

In NoSQL, data organization optimizes for access patterns; time-based retention is one of the most critical access patterns in storage design.

## 19. Observability: knowing a key "expired" is not enough

Monitoring should separate **visibility lag**, **deletion lag**, and **resource reclamation effectiveness**.

| Suggested metric | Meaning |
|---|---|
| `expired_but_readable_total` | Records past deadline slipping through business reads — must be 0 for strict rules |
| `expiry_visibility_violation_total` | Requests using expired tokens/sessions wrongly accepted |
| `expired_pending_cleanup_count` | Expired records still awaiting cleanup |
| `oldest_expired_age_seconds` | Age of the oldest uncleaned expired record |
| `ttl_delete_rate` | Deletion throughput from TTL/sweeper workers |
| `cleanup_failure_rate` | Failures in cleanup operations |
| `compaction_backlog_bytes` | Pending compaction data/work per engine |
| `storage_live_bytes_estimate` | Estimated live dataset size |
| `disk_used_bytes` | Actual disk space used, which may drop slowly |
| `replication_lag_seconds` | Sync lag of deletes/expirations across replicas |
| `cache_stale_entry_count` | Cached entries that should not have been served |
| `backup_retention_overdue_count` | Backups past policy retention, if measurable |

Define two latencies:

\[
L_{\text{cleanup}} = t_d - t_e
\]

\[
L_{\text{reclaim}} = t_r - t_e
\]

These two quantities differ and may not be directly observable per record, especially in engines with compaction and backups. When measuring, specify which **active dataset** \(t_d\) refers to, and which **storage tier** \(t_r\) refers to.

### Do not put record IDs in metric labels

For instance, never create a distinct time series per `sessionId` or `userId` in your metrics system due to cardinality explosion and data exposure risks. Aggregate metrics by data category, shard, tenant group, or latency bucket; keep record-level details in properly access-controlled audit logs.

### Illustrative service targets

A system might target:

- **Business validity:** 100% of expired OTPs rejected per defined clock/rule.
- **Cleanup:** 99% of sweep-eligible keys/records removed from the active dataset within minutes.
- **Disk reclamation:** post-compaction disk usage trends downward within acceptable operational windows.
- **Backups:** copies purged per dedicated retention policy, with delete-reapplication procedures on restore.

These are example targets, **not default guarantees from Redis, MongoDB, DynamoDB, or Cassandra**. Targets must reflect real topology, workload, regulations, and costs.

## 20. Testing lifecycles with fake clocks and failure scenarios

Avoid writing tests that only do "`sleep(301 seconds)` and check if the record is gone." That is slow, flaky, and conflates business logic with engine cleanup timing.

### 20.1. Unit tests for expiry logic

Isolate deadline checks and inject a clock:

```java
import java.time.Clock;
import java.time.Instant;

public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isUsable(Instant expiresAt, boolean revoked) {
        return !revoked
                && expiresAt != null
                && clock.instant().isBefore(expiresAt);
    }
}
```

Cases to test:

```text
now = 10:04:59, expiresAt = 10:05:00, revoked=false  -> true
now = 10:05:00, expiresAt = 10:05:00, revoked=false  -> false
now = 10:05:01, expiresAt = 10:05:00, revoked=false  -> false
now = 10:04:00, expiresAt = 10:05:00, revoked=true   -> false
expiresAt missing/null                                 -> false under this policy
```

In unit tests, use `Clock.fixed(...)` to verify exact boundary behavior without real-time waiting.

### 20.2. Integration tests for the datastore

For MongoDB, test two behaviors **separately**:

1. Read APIs checking `expiresAt` reject immediately past the deadline even while the document remains present.
2. The TTL index is actually configured and background cleanup eventually removes the document, without **using an overly tight timeout that falsely blames the TTL feature**.

For Redis, verify TTL remains intact after key updates to catch accidental TTL clearing. For Cassandra, measure tombstone/compaction impact; for DynamoDB, do not expect instantaneous background deletes inside integration tests.

### 20.3. Failure scenarios

Test the system against:

- Concurrent TTL extension and cleanup.
- Clock skew between reader and writer.
- Data revoked before `expiresAt`.
- Delayed or duplicate TTL-expired events.
- Handling keys missing due to eviction, not just expiration.
- Replicas or caches still serving stale copies.
- Restoring a backup containing deleted records and running delete reapplication.
- Retention policy changes mid-backfill or migration.
- Sudden spikes of millions of records expiring at the same timestamp.

## 21. Common mistakes and how to avoid them

| Mistake | Consequence | Fix |
|---|---|---|
| Treating TTL deadline as an exact-second deletion schedule | Reading expired records on MongoDB/DynamoDB | Filter `expiresAt` and state in business paths |
| Treating logical deletion as freed disk space | Disk fails to shrink, bad capacity forecasts | Track compaction/GC and disk metrics |
| Skipping revoke/logout checks because key still has TTL | Revoked sessions stay usable | Check `revoked`/`status` independently |
| Passing milliseconds into DynamoDB TTL expecting seconds | Items live way too long | Standardize units and test timestamps |
| Calling Redis `SET` and forgetting to preserve/reset TTL | Keys lose their expiration | Enforce sliding vs absolute expiration rules |
| Relying on MongoDB TTL index to protect legal holds | Held records can still get deleted | Alter storage/TTL criteria before applying holds |
| Hard-deleting from stale read snapshots | Deletes newly extended records | Conditional delete on deadline + version |
| Purging tombstones too early in distributed stores | Stale records can reappear | Configure appropriate grace/repair/compaction |
| Deleting only from primary while ignoring search/cache/backups | Data stays reachable through other paths | Cross-system propagation and deletion verification |
| Using one shared TTL for every data type | Violates retention or wastes storage | Per-category business-driven policies |
| Suddenly deleting millions of records at once | High I/O, latency, tombstone/backlog spikes | Batch, throttle, and partition by time |
| Checking `GET` misses and claiming secure erasure | No proof bytes/backups are gone | Separate access revocation, reclamation, and copy handling |

## 22. Practice exercises

### Exercise 1 — Distinguishing milestones

A token is created at 09:00 with a 10-minute TTL. A user calls the API at 09:11. The cleanup job runs at 09:15 and compaction finishes at 10:00.

Determine:

- When does the token logically expire?
- Should the token be accepted at 09:11?
- When did the cleanup job run?
- Can you conclude all backups erased the token by 10:00?

*Hint:* The token expires at 09:10; 09:11 must be rejected; cleanup and compaction happen later; backup status requires its own policy.

### Exercise 2 — Querying sessions in MongoDB

Given collection:

```javascript
{
  _id: "SID-2",
  status: "ACTIVE",
  expiresAt: ISODate("2026-11-14T10:05:00Z")
}
```

Write a query returning only unexpired sessions. Explain why `findOne({_id:"SID-2"})` is insufficient and describe the role of the `{expireAfterSeconds: 0}` TTL index.

### Exercise 3 — Redis TTL lost after update

A session is written via `SET session:U01 ... EX 600`. Two minutes later, code updates it with `SET session:U01 ...` without specifying TTL. Identify the risk and describe how to define an intentional preserve-expiry or extend-expiry policy.

### Exercise 4 — Wrong unit for DynamoDB TTL

A service uses `Date.now()` in JavaScript to populate `expiresAt` for DynamoDB. Why does this fail when treated as Unix epoch seconds? Write the formula converting to seconds and adding a 5-minute lifetime.

*Hint:* `Math.floor(Date.now() / 1000) + 300`.

### Exercise 5 — Cassandra and tombstones

A notifications table sets a 24-hour TTL. Exactly 24 hours later, the API stops seeing notifications, yet disk usage has not fallen. Explain the roles of SSTables, tombstones, the grace period, and compaction. Why shouldn't you lower `gc_grace_seconds` without reviewing repair strategy?

### Exercise 6 — Extension concurrent with cleanup

Cart `CART-42` at version 7 expires at 10:00. A worker selects deletion candidates at 10:01; meanwhile the user extends it to version 8 until 10:30. Write the `deleteOne` condition preventing the worker from deleting the extended cart.

### Exercise 7 — Deleting user data

An account is deleted from the primary database, yet data remains in the search index and last month's backup. Distinguish "no longer served by APIs," "space reclaimed in primary database," and "removed from backups." Propose how to handle deletion requests when restoring backups.

### Exercise 8 — Designing retention

A system holds OTPs (5 minutes), shopping carts (7 days), access logs (90 days), and invoices needing longer retention per policy. For each category, propose:

- Logical deadline, if applicable.
- Suitable cleanup mechanism (TTL, sweeper, partition retention).
- Snapshot/backup requirements.
- Whether immediate revocation is needed on revoke events.

## 23. Conclusion

In the NoSQL data lifecycle, **logical expiration time** and **physical data reclamation time** are two separate concepts:

- **Logical expiry** governs whether data remains usable under business rules. It must be enforced on appropriate query/write paths based on deadlines, status, and permissions.
- **TTL cleanup** is a data-sweeping mechanism that may run asynchronously. MongoDB and DynamoDB can continue returning expired records until deleted; Redis enforces expiration on access and in the background; Cassandra uses tombstones and compaction.
- **Physical reclamation** depends on storage engines, allocators, compaction, replicas, indexes, and backups. Data no longer being visible **does not prove** every byte has been safely erased.
- **Retention, legal holds, permission revocation, and personal data erasure** require independent policies with protective workflows and cross-store reconciliation.

Sound design starts with three questions: **"From what moment is a record unusable?", "When and by what mechanism does the system clean it up?", and "Until when do copies and stored bytes continue to exist?"** Answering each question separately keeps a NoSQL system both business-accurate and in control of long-term capacity and data risk.
