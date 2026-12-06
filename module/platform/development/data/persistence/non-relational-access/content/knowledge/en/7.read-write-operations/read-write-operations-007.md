# Record Deletion, Conditional Deletion, and Soft Deletion

In Java applications using NoSQL, "deleting" is not merely calling `deleteById()`. Deleting a MongoDB document, a Redis key, a Cassandra row, or a Neo4j node has different consequences for queries, data relationships, replication, caching, and space reclamation. If two requests concurrently edit and delete a record, lacking a version condition can cause a lost update. If you merely flag `deleted=true`, every query must respect that status, and the system still needs policies for retention, restoration, or permanent purge.

This lesson belongs to the **Read-Write Operations** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. It covers Java access to document, key–value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j, focusing on **record deletion, conditional deletion, and soft deletion**. Learners need to understand the consistency, transactions, indexing, scalability, and error handling accompanying each strategy.

After this lesson, learners will be able to:

- Distinguish hard deletion, conditional deletion, soft deletion, TTL expiration, and policy-driven purge.
- Design deletion preconditions using tenant, primary key, status, and version to avoid accidental deletion or overwriting concurrent edits.
- Write controlled deletion operations with the MongoDB Java Driver, Redis/Lettuce, Cassandra CQL, and Neo4j Cypher.
- Explain why "zero records deleted" has multiple causes and why a timeout does not prove an operation did not execute.
- Integrate hiding, restoration, purging, cache invalidation, auditing, and failure testing into deletion workflows.

## 1. Five Behaviors Commonly Grouped as "Delete"

| Behavior | What changes | Suitable when | What to control |
| --- | --- | --- | --- |
| **Hard delete** | Record or key is no longer visible to normal queries; physical storage may be reclaimed later | Clearing cache, unneeded data, or final purge step | Referential relationships, tombstones/replicas, backups, retries |
| **Conditional delete** | Deletes only if current condition still holds | User deletes exact version viewed; deleting drafts only | Condition must sit inside an atomic operation or be guarded by proper concurrency control |
| **Soft delete** | Records `DELETED`, `deletedAt`, or equivalent flag; data remains stored | Restoration needed, syncing to other systems, business history | Every read path, index, cache, and relationship must respect deleted state |
| **Expiration (TTL)** | Storage engine automatically marks/removes data after lifetime | Sessions, caches, data with fixed retention | Reclamation timing is not exact; does not replace business workflows |
| **Policy-driven purge** | Hard delete after retention/eligibility conditions pass | Soft-deleted data past allowed retention period | Legal/hold blockers, idempotent purge jobs, backups/snapshots, and completion proof |

Behaviors can be combined: an account-deletion request **marks soft delete immediately**, stops serving normal queries, schedules cleanup tasks, and **purges** once eligible. Conversely, a cache key can be `DEL`eted immediately without soft deletion.

Distinguish **logical deletion succeeding** from **bytes being reclaimed from disk/memory**. For instance, Redis `UNLINK` removes the key from the keyspace immediately while memory reclamation completes asynchronously; Cassandra `DELETE` writes a tombstone; MongoDB TTL runs asynchronously; backups follow separate lifecycles. Hence an API `204 No Content` response cannot automatically serve as proof that every physical copy has vanished.

## 2. Defining Boundaries and Business Conditions Before Deleting

Consider a tenant's document:

```json
{
  "tenantId": "TENANT-7",
  "documentId": "DOC-42",
  "status": "DRAFT",
  "version": 12,
  "deletedAt": null,
  "createdBy": "USER-3"
}
```

Three APIs may carry distinct requirements:

- `DELETE /documents/DOC-42`: an authorized user requests deletion; may perform soft delete.
- `DELETE /documents/DOC-42?expectedVersion=12`: delete only if version has not changed since reading.
- Purge job: hard delete only when `deletedAt` is old enough, no legal hold applies, and the record has not been restored.

Never filter solely by `documentId` in a multi-tenant system if IDs are unique only per tenant. Also never trust a `tenantId` sent by the client blindly: the application must derive tenant/access scope from the authentication context, and the adapter applies it as a filter condition.

### Invariants to Preserve

1. **Deletion permission:** caller is authorized to act on the specific object.
2. **Exact record:** key and tenant scope identify the right target.
3. **Valid status:** e.g., allow deleting only `DRAFT`, while `PUBLISHED` requires a separate unpublish/retraction flow.
4. **Expected version:** if modified concurrently, a deletion targeting a stale version must report conflict.
5. **Data retention policy:** never purge while a valid hold exists; conversely, never retain data beyond committed limits.
6. **Linked artifacts:** caches, read models, indexes, graph relationships, and downstream systems receive the change signal.

Running `findById() → if (version == 12) deleteById()` executes **two independent steps**, leaving a gap where an edit can slip in. The condition must be embedded in the delete command itself or executed inside a transaction/locking mechanism with proper concurrency semantics.

### What Should a Deletion Outcome Mean?

`deletedCount = 1` confirms a hard delete matched and removed one record within the database's operation scope. `deletedCount = 0` **does not distinguish** among never existed, already deleted, wrong tenant, unauthorized, or version changed. The application layer can perform an access-controlled read to classify the cause, or intentionally withhold existence details.

Deletion is **state-idempotent** if repeating the same request leaves the system in "record no longer active". That does not automatically mean every call returns the same HTTP status, nor that side effects (events, billing adjustments, cascading deletes) are automatically idempotent. Use operation IDs and deduplication when side effects matter.

## 3. MongoDB: `deleteOne`, Version Conditions, and Soft Delete

MongoDB provides `deleteOne(filter)`, `deleteMany(filter)`, and `updateOne` for marking deletions. The filter is the most critical piece: it must include key, tenant, and status/version conditions whenever business rules require them.

### Hard Delete by ID and Tenant

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.DeleteResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

public final class MongoDeleteExample {
    private final MongoCollection<Document> documents;

    public MongoDeleteExample(MongoCollection<Document> documents) {
        this.documents = documents;
    }

    // true means this command deleted exactly one document.
    public boolean hardDelete(String tenantId, String documentId) {
        DeleteResult result = documents.deleteOne(
            and(eq("tenantId", tenantId), eq("_id", documentId))
        );
        return result.getDeletedCount() == 1;
    }
}
```

This example assumes `_id` is unique collection-wide and holds `documentId`. If the system encodes `_id` as `tenantId:documentId` or uses `ObjectId`, the filter must match that type and convention. Never query with a mistyped ID string and conclude the data does not exist.

### Conditional Delete by Version and Status

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

public boolean deleteDraftIfUnchanged(
        String tenantId, String documentId, long expectedVersion) {
    return documents.deleteOne(and(
        eq("_id", documentId),
        eq("tenantId", tenantId),
        eq("status", "DRAFT"),
        eq("version", expectedVersion),
        eq("deletedAt", null)
    )).getDeletedCount() == 1;
}
```

This illustrative method lives in a repository holding a `documents` field as shown above. MongoDB deletes **a single document** matching the filter atomically; if version or status no longer matches, the record is left intact. In MongoDB, `eq("deletedAt", null)` matches both explicit `null` and an absent field; if you need to distinguish those two states, design a different filter.

When multiple related documents must be deleted atomically, evaluate MongoDB transactions under your deployment capabilities and workload. Deleting an order with `deleteOne` does not automatically delete history documents in another collection.

### Soft Delete with an Atomic Update

```java
import java.time.Instant;
import java.util.Date;
import com.mongodb.client.result.UpdateResult;

import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public boolean softDeleteIfUnchanged(
        String tenantId, String documentId,
        long expectedVersion, String actorId, Instant now) {
    UpdateResult result = documents.updateOne(
        and(
            eq("_id", documentId),
            eq("tenantId", tenantId),
            eq("version", expectedVersion),
            eq("deletedAt", null)
        ),
        combine(
            set("deletedAt", Date.from(now)),
            set("deletedBy", actorId),
            set("status", "DELETED"),
            inc("version", 1)
        )
    );
    return result.getModifiedCount() == 1;
}
```

This is a single `updateOne`: timestamp, actor, status, and version update atomically in **one document**. In production code, `actorId` must be authenticated beforehand and `now` must follow an explicit clock policy; server time may be used to avoid clock skew. Every write path updating the document must honor `version` and disallow editing deleted records, otherwise another path could mutate or "resurrect" the record.

Routine read queries must exclude soft-deleted data:

```java
Document live = documents.find(and(
    eq("_id", documentId),
    eq("tenantId", tenantId),
    eq("deletedAt", null)
)).first();
```

Define indexes aligned with real filters: tenant, active status, sort order. Fields like `deletedAt`, `status`, and `purgeAfter` may also belong in index design depending on the ratio of deleted records. Avoid creating every possible index combination blindly: each index consumes storage and increases write cost.

### Is a TTL Index a Soft Delete?

No. A MongoDB TTL index can support **automatic physical purging** after an expiration date, such as a soft-deleted document carrying a `purgeAfter` date field:

```javascript
db.documents.createIndex(
  { purgeAfter: 1 },
  { expireAfterSeconds: 0 }
);
```

`purgeAfter` must be a valid date value; documents without a valid expiration date will not be purged by TTL as intended. TTL deletion is a background process with no millisecond-exact guarantee. Before relying on TTL for complex retention rules, consider purge cancellation, auditing, backups, and checking latest conditions right before deletion. If business conditions must be evaluated at purge time, a conditional delete job is usually more flexible than raw TTL.

## 4. Redis: DEL, UNLINK, and Conditional Deletion via Scripts

Redis accesses data primarily by **key**. `DEL key` removes the key from the keyspace and returns the count of deleted keys. `UNLINK key` also makes the key inaccessible immediately, while freeing memory asynchronously, which helps for large values.

```text
DEL cart:tenant7:user3
UNLINK cache:document:tenant7:DOC-42
EXPIRE session:abc 0
```

`EXPIRE key 0` expires the key immediately; it is **not** equivalent to saving a soft-delete marker and does not leave a restorable object. Actual memory reclamation depends on Redis internals.

Java example using Lettuce:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisKeyDeleteExample {
    public static long removeCacheKey(RedisClient client, String key) {
        // Production applications normally reuse managed connections;
        // this example illustrates a single-call lifecycle.
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            return connection.sync().del(key);
        }
    }
}
```

An error-prone anti-pattern is:

```text
GET version
if version == expectedVersion:
    DEL key
```

Two network commands are two separate operations; another client can update the key between `GET` and `DEL`. For data stored as a Redis hash with a `version` field, use a Lua script to read and delete atomically on a Redis node:

```lua
-- KEYS[1]: hash key; ARGV[1]: expected version as string.
local actual = redis.call('HGET', KEYS[1], 'version')
if not actual then
  return 0   -- key or version field missing
end
if actual ~= ARGV[1] then
  return -1  -- version conflict
end
redis.call('DEL', KEYS[1])
return 1     -- deleted
```

Lettuce can execute the script via `RedisCommands.eval(...)` and receive the status code; the application must map `1`, `0`, and `-1` to business outcomes. This script assumes every write mutating the hash **increments `version` under the same contract**. If another writer can `SET` or recreate the key without checking version, script protection alone is incomplete.

In Redis Cluster, scripts may only access keys within permitted slots; when multiple keys are needed, hash-tag conventions must align. Script atomicity does not make it a durable distributed transaction spanning Redis and MongoDB; under failovers or timeouts, idempotency and state verification must still be defined.

### Does Redis Have Soft Delete?

Redis has no built-in soft-delete semantics for business objects. Applications can keep a `document:{id}` hash with `deletedAt` and `version`, or write a TTL-bound **tombstone key** to block stale caches from being repopulated briefly. However, those are **application protocols** that every read/write path must honor, and they do not automatically guard data in another datastore.

Specifically, when Redis is only a cache, delete/invalidate the cache after the **authoritative datastore** updates. Setting a short cache TTL of a few seconds does not guarantee a deleted record will not be resurrected by an in-flight stale read; the design may need versions, event IDs, and conditional cache writes.

## 5. Cassandra: DELETE Creates Tombstones; Conditions Rely on LWT

In Cassandra, `DELETE` does not simply erase bytes immediately. Deletions are recorded as **tombstones** so replicas learn old data was deleted; compaction and tombstone management govern when disk space is safely reclaimed. TTLs also produce expired data handled through this mechanism.

Suppose we have a table looking up a note by tenant and ID:

```sql
CREATE TABLE notes_by_id (
    tenant_id text,
    note_id uuid,
    content text,
    status text,
    version bigint,
    deleted_at timestamp,
    PRIMARY KEY ((tenant_id, note_id))
);
```

### Deleting a Row by Primary Key

```sql
DELETE FROM notes_by_id
WHERE tenant_id = ? AND note_id = ?;
```

To target a row/partition cleanly, you must know the primary key. An API like `DELETE WHERE status='DRAFT'` without a partition key is not a standard Cassandra operation to scan and delete all matching rows; you must design read/index models and process in safe batches where every step uses deterministic keys.

### Conditional Delete and Lightweight Transactions

If the rule is "delete only while version is still 12", use a CQL condition:

```sql
DELETE FROM notes_by_id
WHERE tenant_id = ? AND note_id = ?
IF version = ?;
```

`IF version = ?` uses a **lightweight transaction (LWT)** and incurs consensus overhead unlike normal `DELETE`. The driver returns `[applied]`; if `false`, the delete was not applied because the condition failed. Reserve LWT for invariants genuinely needing conditional checks, and benchmark latency, contention, and throughput limits.

Not every Cassandra batch provides RDBMS-style isolated transactions. An LWT on a source table does not automatically delete read copies across multiple tables or in Redis simultaneously.

### Soft Delete as a Conditional Update

```sql
UPDATE notes_by_id
SET status = 'DELETED',
    deleted_at = ?,
    version = ?
WHERE tenant_id = ? AND note_id = ?
IF version = ?;
```

The application passes `newVersion = oldVersion + 1`, treating `[applied] = true` as success. To prevent re-deleting, add an appropriate status predicate in the `IF` clause; verify exact syntax supported on your Cassandra version.

Note that Cassandra is **not optimized for querying all notes filtered by `deleted_at IS NULL`** unless the table was designed for that read path. A read table `active_notes_by_owner` can serve common queries, though updating projections must address consistency and eventual cleanup.

### Tombstones and High-Volume Deletion Risks

- Deleting many columns/rows or mass TTL expirations can accumulate tombstones, hurting read and compaction costs.
- Space reclamation depends on compaction strategy, tombstone grace period (`gc_grace_seconds`), replica repair state, and configuration; never assume "delete immediately frees disk space".
- Verify repair schedules and cluster garbage collection policies. Purging tombstones too early across out-of-sync replicas can cause deleted data to reappear ("zombie data") in certain scenarios.
- Test range reads over intervals with heavy tombstones, monitoring tombstone warnings, p95/p99 latency, and disk headroom when retention kicks in en masse.

Purging millions of events should be designed around retention/time buckets, avoiding massive targeted delete campaigns that overwhelm replicas; consider table/partition/time-window strategies suited to your workload and engine version.

## 6. Neo4j: Deleting Nodes, Deleting Relationships, and Graph Impact

In Neo4j, a node may link to many other nodes. `DELETE n` succeeds only when the node has zero relationships; `DETACH DELETE n` deletes both the node and all connected relationships. Thus "deleting a user" can wipe out numerous `FOLLOWS`, `OWNS`, or `LIKES` edges, impacting dependent queries.

### Conditional Node Deletion

```cypher
MATCH (d:Document {tenantId: $tenantId, id: $documentId})
WHERE d.version = $expectedVersion
  AND d.deletedAt IS NULL
DETACH DELETE d
RETURN count(*) AS deletedCount
```

`MATCH` and `WHERE` select eligible nodes; `DETACH DELETE` deletes the node and its attached relationships. Be especially cautious with supernodes (very high degree): deleting vast numbers of edges in one operation consumes heavy resources, holds locks long, and severely impacts throughput.

When **compare-and-delete** faces strict update contention, examine Neo4j locking/transaction semantics for the entire read–check–delete sequence. Relying solely on a previously read version without coordinating concurrency across writers can still encounter race conditions. All write paths must share the same version contract and transaction discipline, potentially taking write locks or re-checking under lock.

### Soft-Deleting Nodes

```cypher
MATCH (d:Document {tenantId: $tenantId, id: $documentId})
WHERE d.deletedAt IS NULL
SET d.deletedAt = datetime(),
    d.status = 'DELETED'
RETURN d.id AS documentId, d.deletedAt AS deletedAt
```

Nodes and relationships remain; read queries must exclude soft-deleted nodes, including **intermediate nodes along traversal paths**. Example:

```cypher
MATCH (a:User {id: $userId})-[:FOLLOWS]->(b:User)
WHERE a.deletedAt IS NULL AND b.deletedAt IS NULL
RETURN b.id AS followedUserId
```

Filtering only the starting node while forgetting target nodes causes soft-deleted users to keep appearing in lists and recommendations. For multi-hop queries, apply filtering rules consistently across all relevant nodes and relationships.

If a large subgraph must be hard-deleted, define explicit policies per edge type (delete, transfer ownership, retain aggregate data, or keep minimal audit records) and plan batched execution. Never run `DETACH DELETE` on core business nodes without understanding the meaning of every relationship being erased.

### Java Driver and Transactions

With the Neo4j Java Driver, wrap Cypher queries in appropriate sessions/transactions and pass parameters rather than concatenating IDs into query strings:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jDocumentDeletion {
    private final Driver driver;

    public Neo4jDocumentDeletion(Driver driver) {
        this.driver = driver;
    }

    public long delete(String tenantId, String id, long version) {
        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {
                var record = tx.run(
                    "MATCH (d:Document {tenantId:$tenantId, id:$id}) " +
                    "WHERE d.version=$version AND d.deletedAt IS NULL " +
                    "DETACH DELETE d RETURN count(*) AS deletedCount",
                    parameters("tenantId", tenantId, "id", id, "version", version)
                ).single();
                return record.get("deletedCount").asLong();
            });
        }
    }
}
```

This illustrates query structure and session management, not a universal concurrency solution for every graph. `executeWrite` can automatically retry transaction functions on certain transient errors; keep callbacks free of non-idempotent external side effects. If the logic must also call other services, do not embed external calls inside the callback assuming retries execute them only once.

## 7. Soft Delete Is a Business Lifecycle, Not Just a Column

A document can transition through states:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Created
    ACTIVE --> DELETED: Delete requested
    DELETED --> ACTIVE: Restored (if allowed)
    DELETED --> PURGE_PENDING: Restore window expired
    PURGE_PENDING --> PURGED: Hard-delete completed
    PURGE_PENDING --> DELETED: Deferred due to retention hold
    PURGED --> [*]
```

This is an **example state machine**; not every system needs all five states. What matters is defining policy: who can delete, who can restore, when restoration expires, what conditions block purging, and what outcomes are auditable.

A soft-delete design might include these fields:

| Field | Role | Notes |
| --- | --- | --- |
| `deletedAt` | Timestamp when record was hidden | Clear timezone and precision |
| `deletedBy` | Actor who performed deletion | Avoid retaining personal data past policy |
| `deleteReason` | Business/audit reason code | Bound length and restrict access |
| `version` | Guard against concurrent update/restore | Every writer must follow the same rule |
| `purgeAfter` | Earliest eligible purge timestamp | Account for policy changes prior to purge |
| `lifecycleStatus` | ACTIVE/DELETED/PURGE_PENDING | Avoid contradictory combinations with `deletedAt` |

**Soft delete alone does not guarantee privacy:** data may still reside in databases, backups, logs, caches, read replicas, and analytics warehouses. When true data erasure is required, the system must define erasure scope, retention limits, valid exemptions, backup/archive handling, and completion proof per applicable policy.

### Every Read Path Must Be Consistent

Check not only single-record get-by-ID APIs, but also:

- List pages, searches, aggregations, exports, and reports.
- Background jobs, event consumers, and graph queries traversing through nodes/relationships.
- Caches, search indexes, read models, and data replicated to other stores.
- Restore APIs and admin APIs, which may **intentionally** be permitted to view soft-deleted records after dedicated authorization checks.

To avoid forgetting filters, repositories/query services should expose intent-revealing methods like `findActiveById`, `findDeletedForRestore`, and `findPurgeCandidates`. Avoid hidden implicit filters that admins or purge jobs might bypass accidentally without authorization checks.

### Unique Keys and Restoration

Suppose email must be unique within a tenant. After soft delete, can someone else register that email again? If reuse is allowed and the old record is later restored, two objects will collide. Decide unique-key policies upfront—using engine-appropriate unique/partial indexes, restore behavior when the key has been claimed, and conflict reporting. A `deletedAt` flag alone cannot solve this.

## 8. Deleting an Object with Caches, Read Models, and Related Data

Suppose MongoDB is the profile source, Redis caches profiles, Cassandra holds a read table, and Neo4j stores relationships. A deletion flow might look like:

```text
DELETE /profiles/{id} (expectedVersion = 8)
    |
    v
Check permissions, status, and retention holds
    |
    v
MongoDB: mark DELETED + version=9
         + outbox event in suitable transaction
    |
    v
Publish ProfileDeleted(id, version=9, operationId)
    |---------------------|-----------------------|
    v                     v                       v
Redis: invalidate      Cassandra: remove       Neo4j: hide/remove
corresponding cache    from query table        matching relationships
    |                     |                       |
    +---------------------+-----------------------+
                          |
                          v
            Monitor lag, idempotent retry, reconcile
                          |
                          v
             Purge once eligible
```

The diagram shows separation of responsibilities; using all four stores must be justified by actual workload needs. **Source deletion succeeding followed by cache deletion failing** is a normal failure mode that must be handled, since a single transaction cannot span all engines. If immediate invisibility is required on all APIs, critical read paths may need to verify state at the source or check reliable tombstones rather than relying solely on asynchronously updated read models.

### Guarding Against "Resurrection" from Late-Arriving Events

Failure sequence:

1. Event `ProfileUpdated(version=8)` is sitting in a queue.
2. `ProfileDeleted(version=9)` arrives and the consumer deletes from the read model.
3. Version-8 event arrives late, re-writing the record or repopulating cache with stale data.

The fix is to store and enforce **monotonic versions** or versioned tombstones in read models, rejecting stale events and designing replay workflows. A `DEL`eted cache entry holds no version metadata; you need a mechanism preventing older writers from repopulating it if cache updates happen asynchronously. `operationId` handles duplicate events; sequence/version handles out-of-order events.

### Batch Deletion

For multi-record deletion requests, first enumerate/locate records using validated keys and scopes, record the job scope, and execute in bounded batches. Every step must be retry-safe and checkpointed. Avoid `deleteMany({})`, wiping an entire Redis keyspace, or unconstrained `DETACH DELETE` in shared environments. Large-scale delete jobs must measure load, compaction/GC duration, replica lag, and impact on normal queries.

## 9. APIs and Java Design: Returning Meaningful Outcomes

An application contract can distinguish:

```java
public enum DeleteOutcome {
    DELETED,
    ALREADY_DELETED,
    NOT_FOUND,
    VERSION_CONFLICT,
    NOT_ALLOWED
}

public interface DocumentDeletionService {
    DeleteOutcome delete(
        String authenticatedTenantId,
        String documentId,
        long expectedVersion,
        String operationId
    );
}
```

Not every repository can distinguish all five outcomes from a **single** delete command. For instance, MongoDB `deletedCount=0` or Cassandra `[applied]=false` requires an extra access-controlled lookup if the application must distinguish `NOT_FOUND`, `ALREADY_DELETED`, and `VERSION_CONFLICT`. That follow-up read may observe state that has changed again; the design must accept this or use transactions/coordination if stricter guarantees are needed.

The HTTP layer can map outcomes per API contract:

| Scenario | Illustrative response | Notes |
| --- | --- | --- |
| Synchronous delete completed, no body | `204 No Content` | Does not imply all backups are purged |
| Asynchronous delete accepted | `202 Accepted` with tracking ID | Needs status endpoint for progress and errors |
| Record absent or forbidden from disclosure | `404 Not Found` per policy | Avoid leaking cross-tenant record existence |
| `If-Match`/ETag mismatch | `412 Precondition Failed` | Standard for HTTP conditional requests; other contracts may use 409 |
| Business state disallows deletion | `409 Conflict` or explicit domain error code | e.g., cannot delete settled/closed orders |
| Store temporarily yields indeterminate result | API-appropriate error/status response | Client queries status via `operationId` rather than blindly retrying |

**Timeout does not mean failure:** the database may have committed and only the response was lost. Before re-sending a side-effecting command, the application needs idempotency keys, version preconditions, operation ID lookup, or state re-reads. For automatically retried transaction callbacks, keep callback code free of external side effects.

## 10. What Should Deletion Tests Cover?

| Scenario | Expectation |
| --- | --- |
| Delete existing record with valid permission | Target state reached, outcome accurate |
| Delete same ID a second time | Idempotent per contract; no unintended duplicate side effects |
| Different tenant using same `documentId` | Must not delete or reveal the other tenant's data |
| Version incremented prior to delete request | Conditional delete does not remove newer state |
| Record moved out of deletable status | Status precondition prevents deletion |
| Soft delete then query lists/details | Normal read paths exclude the record |
| Soft delete then restore | Restores with authorization, within window, and without unique-key collision |
| Delayed cache/read model update | Read paths state stale policy clearly; consumers enforce event versions |
| Timeout right after database accepts command | Retry or status lookup avoids wrong deletion or duplicate effects |
| Mass deletion / bulk TTL expiration | Latency, tombstones/compaction, memory/disk, and retries stay within bounds |
| Backups or replicas exist | Purge and retention policies applied and verified within scope |

### An Essential Concurrency Test

Initialize a document at `version=5`. Two clients read it; Client A updates it to `version=6`, while Client B requests deletion with `expectedVersion=5`. The test must prove B **does not** delete the new state. Then reverse the order: B soft-deletes successfully, and A attempts to update against version 5; A must fail or detect the deleted state.

In MongoDB, test with conditional `updateOne`/`deleteOne`. In Cassandra, use LWT and inspect `[applied]`. In Redis, test version-checking scripts alongside all write paths. In Neo4j, verify how transactions/locks and writers sharing the version contract handle concurrent operations; do not rely solely on sequential queries.

Integration tests should run against real databases or environments with matching semantics, because repository mocks easily miss race conditions, tombstones, TTLs, topologies, and driver behaviors.

## 11. Exercise: Document Deletion in a Multi-Tenant System

A Java document management service has these requirements:

- Documents belong to tenants and have fields `documentId`, `status`, `version`, `deletedAt`, and `updatedAt`.
- Only authorized users may delete documents in `DRAFT` status.
- Each document has edit history in a separate collection; list views are cached in Redis.
- Soft-deleted documents may be restored within 14 days; afterward they may be purged if no retention hold applies.
- Fresh data may be read from asynchronous read models, and update/delete events may arrive out of order.

**Requirements:**

1. Design an atomic MongoDB soft-delete filter using `tenantId`, `documentId`, `status`, `expectedVersion`, and `deletedAt`.
2. Explain the difference between returning `modifiedCount=0` and returning `NOT_FOUND`; when should you re-read and apply a non-disclosure policy?
3. Explain how to invalidate Redis and prevent older edit events from resurrecting deleted cache entries.
4. Choose a post-14-day purge mechanism, contrasting a conditional delete job against a TTL index; identify impacts on edit history, backups, and audits.
5. Write at least four tests: authorized delete, wrong version, soft-deleted excluded from lists, and retry after timeout.

**Reference guidance:** The MongoDB filter can use `and(eq("tenantId", t), eq("_id", id), eq("status", "DRAFT"), eq("version", v), eq("deletedAt", null))`, then set `deletedAt`, `deletedBy`, and increment `version` in the same `updateOne`. `modifiedCount=0` only confirms no document satisfied the filter, not the root cause. After source commit succeeds, emit an event carrying `documentId`, `version`, and `operationId`; read models/caches apply only newer versions and may keep tombstones to block stale events. Purge runs via a conditional filter checking expiration and retention holds; if using TTL, accept asynchronous execution and limited business-rule checking. Deletion policies must explicitly scope comments, events, backups, and logs rather than touching only the primary document.

**Key takeaway:** Reliable deletion must get **target, authorization, status, version, and lifecycle policy** right. Hard delete, conditional delete, soft delete, and TTL address different requirements; their atomicity and physical consequences depend on the engine. In Java systems spanning multiple NoSQL stores, controlling retries, event ordering, and data copies is essential to making deletion truly accurate in business terms.
