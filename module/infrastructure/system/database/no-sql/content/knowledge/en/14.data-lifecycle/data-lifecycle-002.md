# TTL at the Record, Field, or Collection Level According to Engine Capabilities

## 1. What problem does TTL solve in the data lifecycle?

Not all data needs to be kept indefinitely. A system may want:

- An OTP code to remain valid for only 5 minutes.
- A login session to expire after 30 minutes of inactivity.
- A query result cache to refresh after 2 minutes.
- Device events to be kept for 30 days for short-term analytics.
- Technical logs to be retained for 7 days, then moved to archival storage or deleted.
- Test/staging records to be automatically cleaned up to avoid growing costs.

**TTL (Time To Live)** is a mechanism that defines the lifetime of a data object or part of a data object. After expiration, the system can treat the data as invalid, exclude it from query results, or proceed to delete it according to each database's mechanism.

Example:

```text
10:00:00  Write session S1 with TTL = 30 minutes
    |
    |  Readable and usable if not yet expired
    v
10:30:00  Logical expiration boundary
    |
    |  Engine may not reclaim physical bytes immediately
    v
10:30:xx  Background task / access / compaction processes expired data
```

**Two events must be distinguished:**

1. **Logical expiration:** by contract, the data is no longer considered valid.
2. **Physical deletion/reclamation:** the database removes the record or reclaims space on disk or in memory.

Many NoSQL systems execute the second step **asynchronously**. Therefore, TTL is typically a lifecycle and storage-cost management mechanism, **not a timer guaranteeing physical erasure down to the millisecond**.

### 1.1. Where does TTL sit in the architecture?

```text
                        Business data
                               |
                  Define lifecycle policy
                               |
        +----------------------+----------------------+
        |                      |                      |
        v                      v                      v
  Key/item expiration    Field/cell expiration   Dataset policy
        |                      |                      |
        v                      v                      v
     Redis key             Cassandra cell        Collection/table/index
     DynamoDB item         Redis hash field       Default TTL / retention
     MongoDB document*                            per product capabilities

* MongoDB TTL index is placed on a Date field, yet deletes the entire document.
```

A requirement saying "7-day TTL" is insufficient. You must specify **which unit expires**, **from what point in time**, and **what happens when it expires**.

## 2. Foundational concepts: TTL, expireAt, and retention

### 2.1. Relative TTL

Relative TTL takes the form:

\[
expiresAt = startTime + duration
\]

For example, a cache key written at 10:00 with a 120-second TTL expires at 10:02.

`startTime` may be:

- Record creation time;
- Most recent write/update time;
- The time a specific field was written;
- The time the system confirmed a valid activity.

Which rule applies depends on the database and write API. Never assume that **every `UPDATE` operation extends the TTL**.

### 2.2. Absolute expiration timestamp

Some systems use an `expiresAt` or `expireAt` field instead of counting from write time:

```json
{
  "sessionId": "S100",
  "createdAt": "2026-11-14T08:00:00Z",
  "expiresAt": "2026-11-14T08:30:00Z"
}
```

Here, `expiresAt` is a business timestamp. In MongoDB, the actual document value should be a **BSON Date** when using a TTL index; in DynamoDB TTL, it is typically a **Number in Unix epoch seconds**. Identical field names do not mean different systems use the same data type.

### 2.3. TTL and retention period

TTL can serve as an enforcement tool for part of a **retention** policy, yet they are not synonymous:

- TTL: the expiration mechanism of a key, item, cell, or document.
- Retention: rules governing **which data category is kept for how long**, who can access it, when it is archived/deleted, and whether legal exceptions apply.
- Archiving: moving infrequently used data to another storage tier.
- Purging: deleting data from one or more systems per policy.

For example, logs may need to be kept for 90 days for investigation before deletion. Setting a 7-day TTL in the database without a valid archive copy can cause the system to **lose needed data**.

### 2.4. Absolute TTL and sliding expiration

**Absolute expiration:** a session ends at a fixed timestamp regardless of user activity.

**Sliding expiration:** a session is extended when valid activity occurs.

```text
Absolute:
10:00 session created
10:20 activity
10:30 still expires

Sliding:
10:00 session created, expires 10:30
10:20 activity -> new expiry 10:50
10:45 activity -> new expiry 11:15
```

A system can combine a **30-minute idle timeout** with a **24-hour absolute lifetime**. When extending, ensure it never exceeds the absolute cap:

\[
effectiveExpiry = \min(lastActivity + idleTimeout,\ createdAt + maxLifetime)
\]

Database-provided TTL is only part of the policy. If an absolute limit is required, the application must still store and enforce the corresponding cap.

## 3. TTL levels to distinguish

### 3.1. Key/item/document-level TTL

The entire object shares one lifecycle. Upon expiration, the key/item/document data is deleted or no longer treated as existing per product semantics.

Example:

```json
{
  "sessionId": "S100",
  "userId": "U42",
  "issuedAt": "2026-11-14T08:00:00Z",
  "expiresAt": "2026-11-14T08:30:00Z",
  "device": "mobile"
}
```

If document-level TTL applies to `S100`, the **entire session document** expires, not just the `device` field.

### 3.2. Field/column/cell-level TTL

Only a single attribute value has its own lifecycle. The rest of the record can continue to exist.

Conceptual example:

```text
user U42:
    displayName = "An"              (no TTL)
    lastOtpCode = "123456"          (5-minute TTL)
    marketingPreference = true      (no TTL)
```

If the engine natively supports field/cell TTL, `lastOtpCode` can expire while `displayName` remains. If the database **does not** support it, the application must split the OTP into a separate key/document or delete the field via a job.

### 3.3. Collection-, table-, bucket-, or index-level TTL

A default policy can be declared across a data group:

- Every document in a collection is evaluated by a timestamp field.
- Every cell written into a table receives a default TTL.
- Every item in a container has a default TTL.
- Daily data indexes are deleted per lifecycle policy.

**Important:** "Collection-level TTL" has at least two distinct meanings:

1. **A default policy applied to records inside the collection**: after the duration, individual records are removed.
2. **Dropping an entire collection/index as a unit**: suited for time-partitioned data, such as deleting a day's log index.

Do not conflate these two mechanisms simply because both are configured at the dataset-group level.

### 3.4. Quick comparison table

| System / mechanism | Commonly supported level | Key points to remember |
|---|---|---|
| Redis | Key | `EXPIRE`, `SET ... EX/PX` apply to the entire key |
| Redis versions supporting hash-field expiration | Hash field | `HEXPIRE` / `HPEXPIRE`; verify supported version |
| MongoDB | Document via TTL index on a Date field | Indexed field governs expiration; **deletes the entire document** |
| MongoDB time-series | Time-series collection / data buckets | Expiration policy based on time field; asynchronous cleanup |
| DynamoDB | Item based on an epoch-seconds attribute | TTL configured per table and one attribute; deletes the entire item |
| Cassandra / ScyllaDB | Cell/column value; table default | TTL can vary across cells; creates tombstones on expiration |
| Azure Cosmos DB for NoSQL | Item; container default | Container `defaultTtl` and per-item `_ttl` |
| Cloud Firestore | Document by timestamp field in collection group | Policy attaches to a field, yet **deletes the document** |
| Couchbase | Document; max policy at bucket/collection | Document expiry and configured default caps |
| Elasticsearch/OpenSearch | Typically index/data stream retention | Index rollover/delete policies; no native per-field TTL |

This table describes common patterns and does not replace product documentation. Versions, editions, and managed service tiers may change APIs or support scope.

## 4. Redis: key-level TTL and hash fields in supported versions

Redis is widely used for caches, sessions, rate-limit metadata, and ephemeral state. Redis has direct expiration support for **keys**.

### 4.1. Creating a key with TTL at write time

```redis
SET session:S100 "U42" EX 1800
```

This command creates/writes the key with a 1,800-second (30-minute) TTL. Millisecond precision can be set with `PX`:

```redis
SET cache:product:P100 "cached-value" PX 120000
```

Both commands express relative TTLs.

### 4.2. Setting TTL on an existing key

```redis
SET otp:U42 "934812"
EXPIRE otp:U42 300
```

`EXPIRE` uses seconds; `PEXPIRE` uses milliseconds.

Checking remaining TTL:

```redis
TTL otp:U42
PTTL otp:U42
```

In Redis, `TTL` typically returns:

- Remaining seconds when the key has an expiration;
- `-1` when the key exists without an expiration;
- `-2` when the key does not exist (including when expired under access semantics).

If a `SET` operation overwrites a key's value, the previous expiration may be cleared under the command's default semantics. Options like `KEEPTTL` exist in supported versions when you want to preserve the TTL:

```redis
SET session:S100 "U42:updated" KEEPTTL
```

**Never assume every `UPDATE` preserves or refreshes TTL**. Check each command and version.

### 4.3. Key-level TTL differs from field-level TTL

Suppose:

```redis
HSET user:U42 displayName "An" lastOtp "934812"
EXPIRE user:U42 300
```

`EXPIRE user:U42 300` applies to **the entire hash key**. After 5 minutes, both `displayName` and `lastOtp` can vanish. If only the OTP should expire, this is the wrong model.

A broadly compatible approach is separating the TTL field into its own key:

```redis
HSET user:U42 displayName "An"
SET otp:U42 "934812" EX 300
```

Then `user:U42` and `otp:U42` have independent lifecycles.

### 4.4. Hash-field expiration in newer Redis versions

Starting in Redis **7.4**, expiration for individual hash fields is supported via commands such as `HEXPIRE` and `HPEXPIRE`. Example on a version supporting this feature:

```redis
HSET session:S100 userId "U42" otp "934812"
HEXPIRE session:S100 300 FIELDS 1 otp
```

The goal is for the `otp` field to expire after 300 seconds while `userId` remains preserved.

Points to remember:

- This is **not** available in every Redis version or every Redis-compatible service.
- Field-level TTL only applies to supported structures and APIs; it does not turn arbitrary objects into per-field expiring documents.
- Check which field update operations alter or preserve the expiration.
- Querying field TTL uses dedicated APIs; do not use `TTL key` to infer individual hash field expirations.

If the environment lacks support, splitting keys remains a practical solution.

### 4.5. How does Redis expire keys?

Redis combines lazy expiration checks on access with active background key expiration. Consequently, reaching the TTL deadline does not mean every byte is reclaimed at that exact instant.

In many scenarios, accessing an expired key causes Redis to treat it as no longer usable. Yet if business logic requires an action to trigger precisely at a timestamp—such as releasing a seat and simultaneously settling payment—**simply waiting for a key to vanish is insufficient**.

### 4.6. An example where you should not rely on TTL as a transaction lock

```text
SET seat:E1:A12 booking:B1 NX EX 180
```

This creates a temporary claim in Redis, yet it **does not automatically prevent** a late payment callback for B1 from confirming after the TTL expires and B2 has already claimed the seat. You must validate owner, booking version/fencing token, and state at an authoritative source with appropriate guarantees before confirming the order.

## 5. MongoDB: TTL index on a Date field deletes the entire document

MongoDB supports **TTL indexes** to automatically remove expired documents. A common misconception is that **the index sits on one field, yet the deleted target is the entire document**.

### 5.1. Expiration after a duration from creation time

Example `sessions` collection:

```javascript
db.sessions.insertOne({
  sessionId: "S100",
  userId: "U42",
  createdAt: new Date(),
  device: "mobile"
});

db.sessions.createIndex(
  { createdAt: 1 },
  { expireAfterSeconds: 1800 }
);
```

In this design, a document with `createdAt` becomes eligible for deletion once the current time passes `createdAt + 1800 seconds`.

If the document also holds `device` or `userId`, they disappear too when the document is deleted. MongoDB **does not delete only the `createdAt` field**.

### 5.2. Expiration at an absolute timestamp

Another approach stores `expiresAt` as a BSON Date and creates an index with `expireAfterSeconds: 0`:

```javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);

db.sessions.insertOne({
  sessionId: "S101",
  userId: "U42",
  expiresAt: new Date(Date.now() + 30 * 60 * 1000)
});
```

`expireAfterSeconds: 0` means the document becomes eligible to expire once **the timestamp stored in `expiresAt`** is reached.

This is flexible when different documents have different lifetimes. One session can expire in 10 minutes and another in 60 minutes under the same TTL index.

### 5.3. A field TTL index does not mean deleting only the field

Suppose a user document contains:

```json
{
  "userId": "U42",
  "displayName": "An",
  "lastOtp": "934812",
  "otpExpiresAt": "2026-11-14T08:05:00Z"
}
```

Creating a TTL index on `otpExpiresAt` causes the database to delete **the entire user document** once that timestamp passes. That fails the requirement "the OTP expires while the profile remains."

Better designs:

1. Extract OTPs into an `otp_challenges` collection with separate documents and a TTL index.
2. Keep the OTP field, check `otpExpiresAt` on every use, and run a job clearing the field via `$unset`.
3. Use an engine supporting field/cell-level TTL if it fits the rest of the architecture.

### 5.4. TTL indexes do not promise exact-second deletion

MongoDB runs a background TTL monitor thread to check and remove expired documents. Deletion can lag depending on scan intervals, load, the backlog of expired documents, and cluster topology.

Do not write:

```javascript
// Wrong if used as the sole security condition:
const session = db.sessions.findOne({ sessionId: "S101" });
// "Document exists" does not guarantee "not business-expired."
```

Instead, a session validation path should verify the expiration timestamp:

```javascript
db.sessions.findOne({
  sessionId: "S101",
  expiresAt: { $gt: new Date() }
});
```

This remains an illustrative query pattern; a complete authentication flow also needs token verification, revocation checks, authorization, indexed queries, and other security controls.

### 5.5. Data types and indexes matter

The field used for a TTL index must have the **proper Date type**. An ISO 8601 string merely *looks like* a date:

```javascript
{ expiresAt: "2026-11-14T08:30:00Z" }
```

which is not the same as:

```javascript
{ expiresAt: ISODate("2026-11-14T08:30:00Z") }
```

In Java applications, map `Instant`/`Date` properly to BSON Date. If historical documents have another type or lack the field, verify how TTL applies to them before relying on the policy.

### 5.6. Time-series collections and retention

MongoDB supports setting an expiration policy on **time-series collections** via the time field. Conceptual example:

```javascript
db.createCollection("sensorReadings", {
  timeseries: {
    timeField: "recordedAt",
    metaField: "deviceId",
    granularity: "seconds"
  },
  expireAfterSeconds: 30 * 24 * 60 * 60
});
```

Here, retention applies to time-series data per collection semantics, and cleanup may operate on time-storage buckets. Never assume a reading is erased at the exact instant 30 days elapse.

**Standard MongoDB TTL indexes are single-field indexes**; an arbitrary compound index will not qualify as a TTL index. Options for TTL/partial TTL on time-series collections also carry version-specific conditions; verify against the exact product version.

## 6. Cassandra: cell/column-level TTL and table-level default TTL

Apache Cassandra is a clear example of the distinction between **column/cell-value TTL** and **table-wide default TTL**.

### 6.1. TTL on INSERT

Example events-by-user table:

```sql
CREATE TABLE events_by_user (
    user_id uuid,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((user_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

Insert an event with a 7-day TTL:

```sql
INSERT INTO events_by_user (
    user_id, event_time, event_id, event_type, payload
)
VALUES (?, ?, ?, ?, ?)
USING TTL 604800;
```

`604800` seconds equals 7 days. The TTL value applies under Cassandra's cell semantics, not as a job running 7 days later to wipe the whole table.

### 6.2. Per-write TTL on UPDATE

You can specify an expiration for values written by an `UPDATE` statement:

```sql
UPDATE events_by_user
USING TTL 3600
SET payload = ?
WHERE user_id = ?
  AND event_time = ?
  AND event_id = ?;
```

This example gives `payload` a one-hour lifetime for that write; other columns may have different TTLs or no TTL depending on how they were written.

Important point: **the primary key is not treated as an ordinary attribute column that expires independently**. Row existence and how rows are returned after cells expire follow the engine's row-liveness and cell semantics.

### 6.3. Checking remaining TTL of a column

Cassandra provides the CQL `TTL(column)` function for supported columns:

```sql
SELECT event_id, event_type, TTL(payload)
FROM events_by_user
WHERE user_id = ?;
```

The result tells you how many seconds remain for that cell. If the column has no TTL or has expired, interpret the result according to CQL semantics and current state.

### 6.4. Table-level default TTL

You can configure:

```sql
CREATE TABLE short_lived_events (
    stream_id text,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((stream_id), occurred_at, event_id)
) WITH default_time_to_live = 604800;
```

Meaning: data values written to the table receive a **default 7-day TTL**, unless a write operation overrides the expiration per Cassandra's rules.

**This is not a "table drop date."** The table remains intact, and rows written at different times expire at their own respective times.

### 6.5. Cell TTL creates the possibility of "row exists, fields missing"

Suppose:

```text
event_type = "CLICK"       (30-day TTL)
payload    = "{...}"       (7-day TTL)
event_time = part of primary key
```

After 10 days, `payload` may have expired while `event_type` remains. The application must tolerate this field being missing/null under an appropriate read model.

If business logic requires every field of an event to vanish together, write them with **the same TTL policy** or pick a model providing unified lifecycles. Independent per-cell TTLs can break an aggregate's logical integrity if designed carelessly.

### 6.6. TTL and tombstones

In Cassandra, expired data is handled via **tombstones** and the storage/compaction pipeline. This prevents a replica holding stale data from resurrecting it after synchronization under the conditions protected by deletion semantics.

Operational consequences:

- Many expired cells can generate a substantial volume of tombstones.
- Range queries scanning tombstone-heavy regions can consume extra CPU/I/O and raise latency.
- Physical disk usage does not necessarily drop immediately when TTL expires.
- Repair, compaction, and `gc_grace_seconds` govern deletion safety; misconfiguring them introduces risk.
- For time-series data written chronologically and expiring by window, consider evaluating a suitable compaction strategy such as `TimeWindowCompactionStrategy` after analyzing write patterns and late-arriving data.

Do not arbitrarily lower `gc_grace_seconds` just to purge tombstones faster. Evaluate repair schedules, replica downtime, and the risk of deleted data reappearing according to engine documentation.

### 6.7. TTL does not ensure all rows in a partition expire together

If rows in the same partition are written on different days with a 7-day TTL, each value expires relative to **its own write timestamp**. That differs from a requirement to "delete a customer's entire history on December 1."

If an entire group must be deleted at a business cutoff, design explicit time cutoffs/partitions, ownership, and controlled deletion mechanisms.

## 7. DynamoDB: item-level TTL via an epoch-seconds numeric attribute

Amazon DynamoDB lets you enable TTL on a designated table attribute. Any item carrying a valid timestamp in that attribute is eligible for automatic deletion upon expiration.

### 7.1. Data pattern

Example session item:

```json
{
  "PK": "SESSION#S100",
  "userId": "U42",
  "issuedAt": "2026-11-14T08:00:00Z",
  "expiresAt": 1794645000
}
```

In this example, `expiresAt` is a **Number containing Unix epoch seconds**, not an ISO 8601 string or milliseconds. The concrete numeric value must be computed accurately for the desired deadline; never copy an example number into production without recalculating.

The table-level TTL configuration references the attribute name, e.g., `expiresAt`. Items missing that attribute or holding an invalid value are not evaluated by that TTL rule as items with valid timestamps are.

### 7.2. Computing Unix epoch seconds in Java

```java
import java.time.Duration;
import java.time.Instant;

Instant now = Instant.now();
long expiresAtSeconds =
        now.plus(Duration.ofMinutes(30)).getEpochSecond();
```

`Instant.toEpochMilli()` returns **milliseconds** and must not be used directly as epoch seconds. Using the wrong unit can keep items alive far longer than intended.

### 7.3. TTL deletes the entire item, not just the attribute

When `expiresAt` expires, the entire `SESSION#S100` item becomes eligible for deletion. DynamoDB TTL **does not delete only the `expiresAt` attribute**.

If a user item holds both a long-lived profile and a short-lived OTP, setting TTL on the user item is dangerous. Split the OTP/session into its own item or clear the field via application workflows.

### 7.4. No guarantee of immediate deletion

DynamoDB TTL deletes asynchronously; expired items may persist and remain readable/writable for a period before the service sweeps them. Depending on service activity, that delay can be significant and is not a second- or minute-level SLA.

Therefore, business paths must check `expiresAt`:

```text
read session item
    |
    +--> item does not exist -> invalid
    |
    +--> expiresAt <= now -> invalid
    |
    +--> expiresAt > now -> proceed with permission/session checks
```

With DynamoDB `Query`/`Scan`, you can filter out expired items from returned results to avoid displaying them, yet **`FilterExpression` does not replace atomic business checks on writes**, and operations still read items before filtering under DynamoDB's execution model.

### 7.5. Propagating deletes to other systems

Items deleted by TTL can emit change records to DynamoDB Streams when streams are configured properly. However, if the application must also remove the item from search or caches, verify **how TTL service deletions are identified**, cluster topology, Global Tables behavior, stream retention, and replay mechanisms.

Never assume every TTL deletion across all regions carries identical metadata or that streams are enabled by default.

## 8. Azure Cosmos DB for NoSQL: container default TTL and per-item TTL

Azure Cosmos DB for NoSQL provides a convenient TTL model illustrating two levels:

- **Container-level TTL:** default policy for items inside the container.
- **Item-level TTL:** an item overrides its lifetime via the `_ttl` property when container settings allow.

### 8.1. Container default

A container can set `defaultTtl` to a positive integer in seconds so items expire after a default duration.

Conceptual configuration example:

```json
{
  "id": "sessions",
  "partitionKey": {
    "paths": ["/tenantId"],
    "kind": "Hash"
  },
  "defaultTtl": 1800
}
```

`defaultTtl = 1800` means items default to a 1,800-second lifetime under Cosmos DB's TTL rules. Lifetime is generally evaluated from the storage-managed last-modified timestamp, not strictly an immutable business `createdAt`.

### 8.2. Item-level override

```json
{
  "id": "S100",
  "tenantId": "T1",
  "userId": "U42",
  "_ttl": 300
}
```

An item with `_ttl = 300` can expire after 300 seconds despite a different container default, provided TTL is enabled and configured accordingly.

Important configuration values to know:

- `defaultTtl` unset/null: TTL is disabled by default under this API model.
- `defaultTtl = -1`: TTL is enabled, yet items do not auto-expire unless an item specifies its own TTL.
- `defaultTtl > 0`: sets a default TTL for items.
- Item `_ttl` can override using API-accepted values; examine the `-1` case carefully.

Exact value semantics should be verified against the specific Cosmos DB API and version in use.

### 8.3. TTL on item updates

Because TTL can be counted from the item's last-modified timestamp, **an update operation can extend its lifetime** under default mechanics. That works well for activity-based caches, yet fails if data must expire strictly 30 days after creation regardless of updates.

If the policy mandates absolute expiration, store an explicit business `hardExpiresAt` timestamp and enforce it on critical read/write paths, or use a design capable of keeping the deadline fixed.

### 8.4. Logical invisibility versus physical deletion

Cosmos DB can hide expired items from read/query operations per TTL semantics before storage resources are fully reclaimed. Do not infer from "cannot be queried" that zero bytes remain in infrastructure or backups.

TTL cleanup can consume resources or affect resource allocation per service mechanics; for large datasets, monitor storage size, throughput, and cleanup progress.

## 9. Cloud Firestore: timestamp-field TTL policy that deletes the document

Cloud Firestore supports TTL policies driven by a timestamp field inside the document, typically scoped to a **collection group**.

Example document:

```json
{
  "sessionId": "S100",
  "userId": "U42",
  "expiresAt": "2026-11-14T08:30:00Z"
}
```

This JSON is illustrative. In actual Firestore writes, `expiresAt` must be mapped to a Firestore **Timestamp** as required by the TTL policy, not a plain string.

### 9.1. Policy scope

When a TTL policy is configured on collection group `sessions` targeting `expiresAt`, Firestore can delete documents eligible for expiration.

Even though the policy **relies on a single field**, the deleted unit is **the entire document**, not just the timestamp field.

### 9.2. Background deletion, not a security expiration mechanism

TTL deletion runs asynchronously with no guarantee of exact-second removal at expiration. An application enforcing "access codes cannot be used after 10:30" must validate `expiresAt` in appropriate business/authorization logic rather than relying on Firestore deleting the document right at 10:30.

If the TTL field is missing or has the wrong type, the document may not receive TTL processing as expected. Validate writes and audit historical records when enabling a policy.

### 9.3. Relationships with other documents

Deleting a session document does not automatically delete related documents in application terms. For instance, a user profile's subcollection or a separate `sessions_by_device` read model may require its own policy.

Do not treat a document's TTL as a cascading delete across all relationships.

## 10. Couchbase: document expiry and bucket/collection limits

Couchbase supports document expiration, and in supporting versions/configurations allows declaring **maxTTL** at the bucket or collection level to enforce lifecycle bounds.

### 10.1. Document expiry

A cache or session document can be written with a relative duration or an explicit expiration time via the SDK per the version's API.

```text
collection.upsert(
    key = "session::S100",
    value = sessionDocument,
    expiry = 30 minutes
)
```

This is **illustrative pseudocode**, not literal syntax across every Couchbase SDK. The key takeaway is that expiration binds to the **document key**, not an arbitrary JSON field.

### 10.2. Scoped MaxTTL

Bucket/collection `maxTTL` configurations set an upper cap or default policy depending on version and engine support. When creating a collection for short-lived sessions, configuring default retention helps prevent bugs when an application omits the expiry argument.

However:

- Do not assume bucket and collection precedence rules are identical across all versions.
- Update/upsert operations may alter or clear expiry unless instructed to preserve it; many SDKs offer a preserve-expiry option.
- Physical reclamation follows the storage engine's mechanics.

Never place a user profile and a short-lived session in the same document expecting expiry to affect only one field.

## 11. Search engines: index-level retention differs from per-document TTL

Elasticsearch and OpenSearch are frequently used for time-series logs and events. A common pattern creates periodic indexes or data stream backing indices, then applies lifecycle policies:

```text
logs-2026-11-01
logs-2026-11-02
logs-2026-11-03
       |
       v
Retain data during retention window
       |
       v
Rollover / delete old index
```

Mechanisms like **Index Lifecycle Management (ILM)** or **Index State Management (ISM)** handle rollover, storage tiering, closing, or deleting indexes according to product capabilities.

### 11.1. Why deleting an entire index can be cheaper than deleting documents

With millions of logs per day, deleting individual old documents via many delete operations creates overhead and segment fragmentation. When data is partitioned by time, deleting an entire expired index can be simpler and far more efficient.

However, this works only if **all data inside that index shares a compatible retention policy**. If an index mixes old and new data, dropping the index can destroy still-valid records.

### 11.2. Do not confuse index lifecycle with field-based TTL

Having an `expiresAt` field inside a search document does not make the search engine auto-delete that document without a matching mechanism. In modern Elasticsearch versions, do not rely on legacy deprecated `_ttl` mapping types.

When individual documents must be deleted, use ID-based deletion workflows, `delete_by_query` jobs, or appropriate index organization. Evaluate cost, refresh impact, source synchronization events, and the risk of deleted records being replayed.

## 12. When only one field should expire: choosing a model

This is central to the topic. Suppose a user document:

```json
{
  "userId": "U42",
  "displayName": "An",
  "lastOtp": "934812",
  "otpExpiresAt": "2026-11-14T08:05:00Z"
}
```

Requirement: retain `displayName` long-term, and erase or invalidate `lastOtp` after 5 minutes.

### 12.1. Option A — Database supports field/cell-level TTL

For instance, Cassandra writing cell `last_otp` with a short TTL, or newer Redis versions applying hash-field expiration.

Pros:

- The field expires via the storage engine itself.
- No need to create a second document solely for that field.

Cons:

- Remaining records may lack fields, so the application must tolerate heterogeneous shapes.
- If a business invariant requires multiple fields to coexist together, per-cell TTL can leave the record "half-alive, half-expired."
- Field TTL update behavior and failure recovery must be verified per engine.

### 12.2. Option B — Extract short-lived data into a separate object

```text
users:
    U42 -> {displayName: "An"}

otp_challenges:
    OTP#U42#requestId -> {
        codeHash: "...",
        expiresAt: ...
    }
~~~

Pros:

- Explicit lifecycles.
- Works with key/document/item-level TTL across many engines.
- Reduces the risk of accidentally deleting long-lived profiles.
- Easy to monitor active OTP volume.

Cons:

- Introduces extra keys/documents and read operations.
- Requires handling linkages when a user is deleted or a new OTP is issued.
- If only one valid OTP per user is allowed, uniqueness or session state must be enforced at the source.

This is usually the **most controllable approach when the database lacks native field TTL**.

### 12.3. Option C — Store a timestamp and enforce logically

Keep `lastOtp` and `otpExpiresAt` in the user document, yet during verification:

```text
if now >= otpExpiresAt:
    reject
else:
    verify code
~~~

Later, a job runs `$unset` or overwrites expired fields.

Pros: requires no field-TTL feature from the database. Cons: expired data may linger physically; if the job fails, the field stays stored. Verification paths **must** check the timestamp rather than merely checking field presence.

For OTPs, store codes hashed per proper authentication design, enforce attempt limits, and prevent replay; TTL alone does not solve all security needs.

### 12.4. Comparing the three options

| Criterion | Native field/cell TTL | Separate object | Timestamp + cleanup |
|---|---|---|---|
| Requires special DB support | Yes | Minimal | Minimal |
| Independent lifecycle | Yes | Clear | Application-managed |
| Read alongside profile | Convenient | May require extra read | Convenient |
| Risk of deleting profile by mistake | Low if used properly | Low | Low |
| Automatic physical cleanup | Per engine | Object TTL | Requires job |
| Exact expiration guarantee | Still needs read checks | Still needs read checks | Must check in application |
| Records may miss fields | Yes | Stable profile | May retain expired field |

## 13. TTL with caches and business data of differing consistency

### 13.1. Cache-aside

Cache-aside pattern:

```text
Read product P100
      |
      v
GET cache:P100
      |
   +--+--+
   |     |
 hit    miss
   |     |
   |     v
   |   Read source DB
   |     |
   |     v
   |   SET cache:P100 EX 120
   |     |
   +---> return result
~~~

A 120-second TTL prevents the cache from holding data forever. Yet **the cache can remain stale throughout the TTL window** after the source updates.

If a product price changes, waiting for TTL expiry may violate SLOs. Add explicit invalidation or write-through/read-through strategies as appropriate.

### 13.2. TTL does not prevent cache stampedes

If thousands of requests read a key right after it expires, they may all query the source concurrently. Consider:

- Adding jitter to TTLs to avoid synchronized expiration;
- Single-flight / request coalescing;
- Stale-while-revalidate when business rules permit;
- Rate limiting and fallbacks;
- Versioned cache keys or event-driven invalidation.

Example TTL jitter:

```text
baseTTL = 120 seconds
jitter  = random value 0..30 seconds
ttl     = baseTTL + jitter
~~~

This spreads out expiration timestamps, though it is not a rigid formula for every cache.

### 13.3. Short TTL does not replace source checks on transactions

Suppose an inventory cache has a 5-second TTL. A customer places an order while the cache still shows 1 item in stock, yet the source already has 0.

Making purchase decisions purely off the cache risks overselling. The final confirmation step must hit the authoritative source with properly guarded inventory deduction and invariant checks.

## 14. TTL, sessions, and authorization: correctness demands are stronger than cleanup

### 14.1. Sessions must not be used after their deadline

Even if an expired session document has not yet been purged by MongoDB or DynamoDB, the auth layer must treat it as **invalid immediately past the deadline**, subject to defined clock/skew policy.

Illustrative logic:

```java
import java.time.Instant;

public boolean isSessionValid(
        Instant expiresAt,
        boolean revoked,
        Instant now) {

    return !revoked
            && expiresAt != null
            && now.isBefore(expiresAt);
}
```

This is a very small slice of authentication; it does not replace token signature verification, permissions, replay protection, or revocation-state consistency.

### 14.2. Sliding TTL updates must not exceed absolute lifetime

Suppose a session:

```json
{
  "sessionId": "S100",
  "createdAt": "2026-11-14T08:00:00Z",
  "idleExpiresAt": "2026-11-14T08:30:00Z",
  "absoluteExpiresAt": "2026-11-15T08:00:00Z"
}
```

Activity at 08:20 can push `idleExpiresAt` to 08:50. Yet activity near the 24-hour mark must never extend beyond `absoluteExpiresAt`.

If using a key-level database TTL for sliding expiration, the application must compute the **effective TTL** bounded by both deadlines. Blindly calling `EXPIRE key 1800` on every request can accidentally keep a session alive indefinitely.

### 14.3. Revoking permissions cannot wait for TTL

Locked accounts or revoked permissions must take effect per the security contract. Waiting 30 minutes for a cache/session TTL to expire is often unacceptable.

You can combine:

- Source revocation-state checks.
- Session/permission versions.
- Invalidation events.
- Short-lived tokens with controlled refresh flows.
- Risk-appropriate authorization policies.

TTL is a **time limit**, not a complete authorization mechanism.

## 15. TTL and data relationships: no automatic cascade delete

Suppose user U42 has:

```text
users/U42
    |
    +--> sessions/S1 (30-min TTL)
    +--> sessions/S2 (30-min TTL)
    +--> login_events/E1 (30-day TTL)
    +--> recommendations/R1 (7-day TTL)
~~~

When `sessions/S1` expires, the database may delete that session. That **does not mean user U42 is deleted**, nor does it mean read models elsewhere containing `S1` automatically update.

### 15.1. Replicated data with mismatched TTLs

If `sessions_by_user` uses a 30-minute TTL while `sessions_by_device` has no TTL, the same session can linger in the device list after disappearing from the user list.

Policies are needed for:

- Do projections share the same deadline?
- Are delete/expire events emitted so other tables clean up?
- Does a reconciler detect orphans?
- If one table is allowed to keep longer history, does the display semantics change?

### 15.2. TTL and periodic reconciliation

A reconciliation job can look for:

- Expired sessions still lingering in search or read models.
- Projections expired by TTL earlier than the source.
- Deleted rows replayed from old snapshots.
- Fields with differing TTLs leaving records intact yet missing required fields.
- Tables whose retention differs from contract.

**The authoritative source for reconciliation must be clearly defined:** a logically expired session may need to be treated as "non-existent" for active views even before the source item is physically purged.

### 15.3. Do not use TTL to enforce multi-entity constraints

If a completed order requires retaining receipts and history for auditing, setting a TTL on the source record can destroy information that derived tables cannot reconstruct.

Separate them cleanly:

- Ephemeral data: short TTL.
- Core business data: regulatory/business retention.
- History/audit: long-term retention or dedicated archive.
- Projections/caches: query-driven TTL, rebuildable from source.

## 16. Clocks, timezones, and time precision

TTL depends on time; misunderstanding units or timezones creates subtle bugs.

### 16.1. Unix epoch seconds versus milliseconds

Java example:

```java
import java.time.Instant;

Instant deadline = Instant.parse("2026-11-15T00:00:00Z");

long seconds = deadline.getEpochSecond();
long millis = deadline.toEpochMilli();
```

The two values differ by a factor of **1,000**. If DynamoDB expects seconds while the application writes milliseconds, the item will not expire anywhere near the expected time.

Other systems accept `Date` in internal milliseconds; use the proper driver/codec rather than passing raw numbers arbitrarily.

### 16.2. Store UTC timestamps, format by timezone for display

Example:

```text
2026-11-14T08:30:00Z
2026-11-14T15:30:00+07:00
```

Both represent the exact same instant. Timestamps should be parsed into an appropriate instant type and compared on a unified UTC timeline.

Avoid timezone-less local date strings like `"2026-11-14 15:30"` as deadlines without an explicit convention.

### 16.3. Clock skew in distributed systems

If two servers have skewed clocks, independent expiration checks may disagree within a narrow window. For ordinary caches this may be benign; for payments or access control, establish proper clock/trust rules.

Many databases use the storage engine's clock to evaluate TTL. Applications may still use their own clocks for business deadlines. Define **which clock is authoritative** and what skew tolerance is acceptable.

### 16.4. Elapsed wall time differs from job execution time

If a background TTL sweeper runs once per minute, physical deletion lags behind expiration. Conversely, some engines hide expired data immediately even before reclaiming physical bytes.

When testing, distinguish:

- Checking whether data is **still valid** before/after the deadline;
- Checking whether data is **still visible to queries** per engine semantics;
- Checking whether storage space has been **physically reclaimed**.

All three can yield different answers at the exact same moment.

## 17. TTL and tombstones, compaction, and operational costs

### 17.1. Logical deletion can generate extra work

In LSM storage engines, deletes or TTL expirations create metadata/tombstones so reads and synchronization know the data is no longer valid. Disk bytes may only be reclaimed when compaction runs.

Consequently, TTL is not free:

- Processing expirations/deletions consumes CPU.
- Expired data can occupy storage for some time.
- Tombstones degrade range-scan read queries.
- Cleanup can require heavy I/O.
- Replication and backups carry their own costs and policies.

### 17.2. Mass simultaneous expirations

Suppose 10 million cache keys are created at 10:00 with an exact 1-hour TTL. They all expire at 11:00, potentially causing CPU/I/O spikes or cache misses depending on the engine.

You can:

- Add jitter to cache TTLs.
- Use rolling retention.
- Partition by time.
- Rate-limit cleanup or batch jobs.
- Pre-warm hot cache keys if necessary.
- Monitor hit rates and backend load during mass expirations.

Do not add jitter when business logic demands a strict absolute deadline, such as OTPs; in those cases, enforce the deadline explicitly and never extend validity arbitrarily.

### 17.3. Cleaning up by time partition

For time-series logs/events:

```text
events_2026_11_12
events_2026_11_13
events_2026_11_14
~~~

If an entire partition or index holds data sharing one retention period, dropping the whole partition/index can be far more efficient than deleting individual records.

However, if one partition mixes 7-day data and 90-day data, dropping the whole partition after 7 days violates policy. **Data partitioning must align with lifecycle boundaries**.

## 18. TTL does not replace sensitive-data deletion workflows

A personal data erasure request can span:

- Primary databases;
- Caches;
- Search indexes;
- Vector stores;
- Denormalized read models;
- Analytics per applicable policy;
- Backups and exports;
- Event logs retaining payloads.

A collection TTL does not guarantee all related copies are erased. Similarly, a 30-day search index retention does not satisfy immediate user-requested erasure commitments.

You need a workflow to:

1. Identify all stores holding the data.
2. Emit corresponding deletion commands/events.
3. Apply deletions with ID/version guards.
4. Guard against older events "resurrecting" data.
5. Reconcile projections within scope.
6. Document backup/retention handling per applicable policies and legal obligations.

Never infer that application TTL automatically satisfies all data-protection obligations.

## 19. TTL and replays: prevent expired data from resurrecting

Suppose session S100 expired and was deleted. A worker restoring from an old snapshot receives:

```json
{
  "sessionId": "S100",
  "expiresAt": "2026-11-14T08:30:00Z",
  "version": 3
}
```

If the worker blindly upserts, the session can reappear inside a read model.

### 19.1. Rules for imports and replays

Before rebuilding a projection:

- Determine the deadline and TTL policy.
- If the object is already logically expired, do not treat it as active data.
- If a newer delete event/version exists, do not apply the older upsert.
- If it is an intentional historical snapshot, store it in a historical system with separate semantics rather than injecting it back into active session lists.
- Retain tombstones/version markers long enough to block stale events within the replay window.

### 19.2. Backfills must account for ongoing mutations

A snapshot + stream pipeline needs a log/CDC watermark or catch-up mechanism to avoid gaps. If snapshot `v5` is written after event `v6` without a version guard, the read model can regress to stale state or resurrect expired data.

TTL makes this sharper because **expiration-driven deletion** is also a mutation that must participate in synchronization.

## 20. Choosing TTL by data type and requirements

### 20.1. Questions to answer upfront

- Does the data expire after **a duration from creation**, from last access, or at an absolute deadline?
- Does expiration apply to **the whole key/document**, a single field, or an entire dataset tier?
- Is reading stale data for a few seconds or minutes acceptable?
- Must access be blocked past the deadline even if the database has not cleaned up yet?
- Can the data be reconstructed from another source?
- Does it link to records without TTL?
- Are audit or legal retention rules involved?
- What are the delete/tombstone/compaction costs?
- When TTL expires, how do read models and caches update?
- During replay/backfill, could expired data be restored?

### 20.2. Decision matrix

| Use case | Suitable storage unit | Recommended strategy |
|---|---|---|
| Response cache | Redis key | `SET ... EX/PX`, add invalidation/jitter as needed |
| 5-minute OTP | Separate key/document or supported field TTL | Check deadline and cap attempts |
| 30-minute session | Separate key/item/document | TTL + logical expiration check and revocation |
| Temporary attribute on profile | Cell/field or extracted object | Never attach document TTL to long-lived profile |
| IoT events kept 30 days | Time-series table / time-series collection | Default TTL/retention by partition and monitor cleanup |
| DynamoDB session | Item `expiresAt` epoch seconds | Table TTL + application-side deadline check |
| Short-lived Firestore document | Document with Timestamp TTL field | Collection-group policy; do not assume instant delete |
| Cosmos container with short-lived items | Container `defaultTtl` + item `_ttl` | Clarify update behavior |
| Daily logs in search | Time-based index/data stream | ILM/ISM rollover and index deletion |
| Core transaction table | No automatic short TTL | Business- and audit-driven retention/archiving |

A storage unit with a markedly distinct lifecycle should usually be **separated**. For example, password reset tokens, OTPs, and user profiles have different lifetimes; bundling all three and placing a TTL on the shared document easily causes severe bugs.

## 21. Rolling out and changing TTL policies on existing data

### 21.1. Before enabling TTL on a large collection/table

Suppose a `sessions` collection holds 20 million documents without prior TTL. Creating a TTL index can make millions of old documents **immediately eligible for deletion**, causing a cleanup spike.

Consider this rollout checklist:

1. Profile record counts and age distribution.
2. Distinguish active data, data requiring retention, and malformed types.
3. Choose the timestamp field and confirm its semantics.
4. Check for missing/null/string fields.
5. Estimate how many records will expire immediately upon enabling.
6. Provision capacity, disk headroom, backups/retention, and rollback plans.
7. Roll out in a controlled manner and monitor cleanup progress.

Never add a TTL in production just "to auto-clean" without knowing how much data will vanish.

### 21.2. Changing TTL can have asymmetric effects

Lowering retention from 90 days to 7 days can instantly mark large volumes of non-expired data for deletion. Raising it from 7 to 90 days **cannot bring back records already physically deleted**.

Verify whether valid snapshots/backups exist, whether backfills are required, and whether the change impacts reports needing historical data.

### 21.3. Do not use TTL to blindly purge mistyped data

For instance, most `expiresAt` values are BSON Dates, yet some documents store strings. A TTL index will not necessarily process string documents as expected. Plan type migration and validation rather than assuming the index fixes data bugs.

Similarly, DynamoDB TTL requires epoch seconds; if an app accidentally wrote milliseconds, merely enabling TTL will not infer the intended deadline.

### 21.4. Rollout and rollback

A sound deployment plan:

- Align TTL contracts in APIs and schemas.
- Enforce validation for new writes.
- Test on a canary collection/partition where appropriate.
- Enable TTL or lifecycle policy per engine capabilities.
- Measure eligible objects, cleaned count, latency, and errors.
- Reconcile impact on read models.
- Tighten retention gradually only after confirming old data is no longer needed.

Rolling back a configuration change **does not restore** already-purged records. Exercise extra caution with destructive changes.

## 22. Observing and measuring TTL in production

### 22.1. Metrics to track

| Group | Suggested metrics | Meaning |
|---|---|---|
| Timeliness | Rate of reads returning values past business deadline | Verifies read path |
| Cleanup | Records/keys expired over time | Confirms cleanup runs |
| Backlog | Objects expired yet not cleaned up | Tracks cleanup lag |
| Storage | Storage footprint before/after retention | Measures true cost |
| Performance | p95/p99 read/write, CPU/I/O/compaction | Detects TTL overhead |
| Cache | Hit ratio, misses, evictions, stampedes | Checks if TTL overloads source |
| Cassandra | Tombstone-related reads, compaction pressure | Spots cell-TTL cost |
| DynamoDB | TTL deletion metrics/streams where available | Confirms item sweeps |
| Projection | Orphans/missing after expiry, repair lag | Checks replica lifecycles |
| Security | Access after expiry, overdue deletions | Ensures business obligations |

Not every metric is exposed natively by every product. Where TTL backlog is hidden, use sampling or low-impact reconciliation jobs.

### 22.2. Example SLOs

For sessions:

> 100% of authentication requests past the defined deadline must be rejected by business logic, regardless of document-cleanup lag.

For telemetry data:

> At least 99% of data past the 30-day retention window is excluded from active query paths within 24 hours of the deadline; physical reclamation is tracked per storage engine capacity.

These two SLOs govern **two different things**: business validity and cleanup latency. Thresholds are illustrative and must be replaced with real requirements.

### 22.3. Alerts should distinguish failure modes

- Many expired records still treated as valid by APIs → severe business-layer bug.
- Delayed cleanup while expired records are filtered properly → operational/capacity issue.
- New TTL causes long-lived records to disappear → data-model/policy bug.
- Projections retain orphaned records post-expiration → lifecycle-sync bug.
- Rising tombstones/read latency → compaction pressure or TTL design flaw.
- Millions of cache keys expiring simultaneously → cache stampede or un-jittered configuration.

## 23. Testing TTL: do not just wait on wall clocks

### 23.1. Required test scenarios

1. Read **before deadline**.
2. Read **exactly at deadline** per `<` vs `<=` rule.
3. Read **after deadline** before background cleanup executes.
4. Update key/field and verify TTL is preserved or extended as intended.
5. Record with no TTL.
6. TTL of 0 or negative values when API gives them special meaning.
7. Wrong timestamp types, seconds vs milliseconds mistakes.
8. Multiple fields with distinct TTLs.
9. Deleting or replaying stale events.
10. Restarts/failovers/multi-region under active guarantees.

Security and transactional paths must also be tested while **expired records still sit in the database past their deadline**.

### 23.2. Testing deadlines in Java with Clock

Instead of scattering `Instant.now()` calls across code, inject `Clock`:

```java
import java.time.Clock;
import java.time.Instant;

public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        if (expiresAt == null) {
            return true; // Example rule: missing deadline = invalid.
        }
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

Example using a fixed clock:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
        Instant.parse("2026-11-14T08:30:00Z"),
        ZoneOffset.UTC
);

ExpiryPolicy policy = new ExpiryPolicy(fixed);

boolean expired = policy.isExpired(
        Instant.parse("2026-11-14T08:30:00Z")
);
// true: right at the deadline is already considered expired.
```

This deterministically tests **application-level expiration rules**. It does not replace database integration tests observing actual TTL monitors or compaction behavior.

### 23.3. Integration tests should not demand instant physical deletion

A test structured as:

```text
Write item with 2-second TTL
Sleep 2 seconds
Assert database has definitely physically deleted it
```

can fail flakily on asynchronously sweeping engines even when the database works properly. Instead:

- Test business deadlines using `Clock`.
- Use bounded polling with timeouts when observing physical deletion.
- Separate **invalid past deadline** from **physically purged**.
- Never assume a cleanup window tighter than the product's documented guarantees.
- Test consistency after replays and worker crashes.

## 24. Common misconceptions

**"TTL always deletes data at the exact second it expires."** False on many engines. TTL can separate logical expiration from asynchronous physical cleanup.

**"A TTL index on a field deletes only that field."** False in MongoDB: a TTL index uses a Date field to decide when to delete **the entire document**.

**"DynamoDB TTL is an ISO 8601 timestamp."** False: it uses a Number attribute in **Unix epoch seconds**.

**"Redis EXPIRE on a hash expires only one field."** False: `EXPIRE` applies to the entire key. Hash-field expiration exists only in Redis versions supporting dedicated field-expiry APIs.

**"Cassandra TTL always deletes an entire row at once."** Not by default: TTL operates at the cell level, so columns can expire independently.

**"default_time_to_live in Cassandra means the table gets dropped."** False: it is the default TTL applied to data written into the table.

**"Cosmos DB TTL always counts from createdAt."** Not by default: understand last-modified timestamp rules and item/container TTL interactions.

**"Firestore TTL field is a string containing an ISO date."** False: the policy requires a Firestore-supported timestamp type; a field name does not turn a string into a Timestamp.

**"If an item isn't returned by queries, disk space has been reclaimed."** Not necessarily: many systems separate logical visibility from physical cleanup.

**"TTL is an instant access-revocation mechanism."** No. Enforce deadlines and permission state in business logic, especially when cleanup runs asynchronously.

**"Putting TTL on the source automatically cleans caches, search, and views."** No: secondary copies have their own lifecycles and need synchronization, deletion, and reconciliation.

**"Enabling TTL on existing data is always safe."** Not if many older records are already past deadline or hold mistyped timestamps; assess data-loss risks beforehand.

## 25. Self-practice exercises

### Exercise 1 — Does MongoDB delete the document or the field?

A `users` collection has the document:

```javascript
{
  userId: "U42",
  displayName: "An",
  otp: "934812",
  otpExpiresAt: ISODate("2026-11-14T08:05:00Z")
}
```

The engineering team creates a TTL index on `otpExpiresAt` with `expireAfterSeconds: 0`.

**Question:** After expiration, does `displayName` remain? How should the model be fixed?

**Hint:** A TTL index marks **the entire document** eligible for deletion. Extract OTPs into a separate document or use a timestamp + controlled field cleanup.

### Exercise 2 — Redis key versus hash field

```redis
HSET user:U42 displayName "An" otp "934812"
EXPIRE user:U42 300
```

**Question:** What is affected after 300 seconds? If only the OTP should expire, what should be done?

**Hint:** The entire hash key. Separate OTP into its own key with TTL, or use hash-field TTL if the Redis version supports it and the model fits.

### Exercise 3 — DynamoDB seconds or milliseconds?

Java produces:

```java
long expiresAt = Instant.now()
        .plusSeconds(1800)
        .toEpochMilli();
```

and writes it to the DynamoDB TTL attribute.

**Question:** Where is the bug?

**Hint:** `toEpochMilli()` returns milliseconds; DynamoDB TTL requires epoch **seconds**. Use `getEpochSecond()`.

### Exercise 4 — Cassandra columns with different lifecycles

A row has `event_type` with a 30-day TTL and `payload` with a 7-day TTL.

**Question:** After 10 days, what might the application observe?

**Hint:** `payload` may have expired while `event_type` remains. Schemas and read code must tolerate missing fields, or change the model if the entire event must expire uniformly.

### Exercise 5 — Cosmos DB and item updates

An item has a 30-minute TTL evaluated under the container's last-modified timestamp semantics. A worker updates metadata every 10 minutes.

**Question:** Can the item live longer than 30 minutes from creation?

**Hint:** Yes, if updates refresh the TTL clock. Enforce a separate absolute expiry rule if it must stop strictly 30 minutes after creation.

### Exercise 6 — Session expired yet item persists

DynamoDB has not yet swept a session item expired 2 hours ago. The API reading the item still gets a result.

**Question:** Should the user be authenticated using that item?

**Hint:** No; the authentication path must compare `expiresAt` against current time and check all other session conditions.

### Exercise 7 — TTL does not cascade

Session S1 expires in Redis, yet `sessions_by_device` in Cassandra still contains row S1.

**Question:** What is required to keep the views consistent?

**Hint:** Define the source of truth, synchronize expire/delete events, or reconcile orphaned rows; Redis TTL does not delete Cassandra rows.

### Exercise 8 — Time-series retention

A sensor collection stores 30 million readings/day, requiring 30-day retention.

**Question:** Which options should be evaluated?

**Hint:** Engine-specific default TTL/time-series storage, time-based partitions/buckets, compaction and tombstones, dropping whole partitions/indexes where appropriate, cleanup lag, backups, and late-arriving data queries.

### Exercise 9 — Cache stampede

One million cache keys are created simultaneously at 10:00 with a 3,600-second TTL. At 11:00, source query load spikes sharply.

**Question:** How can this be mitigated?

**Hint:** TTL jitter for caches without strict absolute deadlines, single-flight coalescing, pre-warming, or stale-while-revalidate when business rules allow.

### Exercise 10 — Difference between retention and TTL

A transaction event requires 5 years of historical retention, yet an aggregated summary cache only needs 10 minutes.

**Question:** Should a 10-minute TTL be placed on the source transaction?

**Hint:** No. Source data and caches have distinct lifecycles; apply short TTL to the cache while keeping business-driven retention/archiving on history.

### Exercise 11 — Testing physical deletion

A test creates a MongoDB document with `expiresAt` 1 second ahead, sleeps 1 second, and asserts the document has definitely vanished.

**Question:** Why is this test flaky?

**Hint:** The TTL monitor deletes asynchronously, so there is no 1-second physical deletion guarantee. Test business deadlines separately and test database cleanup using engine-appropriate expectations.

### Exercise 12 — Replays and expired data

Snapshot v3 contains expired session S1, while delete event v4 has already been applied to the view.

**Question:** How do you keep S1 from reappearing?

**Hint:** Check deadlines, retain delete versions/tombstones, block older snapshots/events, and reconcile after rebuilds.

## 26. Conclusion

**TTL is a mechanism for managing data lifetimes, yet its granularity of enforcement varies substantially across NoSQL systems.** Redis is well known for key-level TTL and adds hash-field expiration in newer versions; MongoDB uses TTL indexes on Date fields to delete entire documents; DynamoDB uses a Unix epoch-seconds attribute to delete items; Cassandra supports cell-level TTLs and table defaults; Cosmos DB offers container defaults and per-item overrides; Firestore uses timestamp fields to delete documents; and search engines typically rely on index or data stream lifecycles.

When designing, distinguish **true field-level TTL** from **field-indexed TTL that deletes the whole record**. Also separate **logical deadlines** from **physical space reclamation timing**: many engines sweep asynchronously, so a record's continued presence is never proof of validity.

A reliable TTL policy must state **the expiring unit, start anchor, time unit, extension rules, read semantics, retention, impact on relationships/read models, replay safety, and reconciliation/deletion workflows**. Choosing proper data boundaries upfront—especially isolating objects with differing lifecycles—lets the system clean up efficiently without accidentally erasing business data that must be preserved.
