# Rotating Session Identifiers While Keeping Related Data and Indexes Consistent

A custom `SessionRepository` may store sessions under an identifier sent by the client while maintaining auxiliary structures to look up sessions by principal, expiration time, or business attributes. When the session ID changes—such as after login to prevent session fixation—the repository must keep all related data consistent. Changing only the object ID or cookie without updating records and indexes can leave orphaned sessions, retain references to the old ID, or break session lookup by user.

Spring Session provides a shared API to create, read, save, and delete sessions. The custom repository is responsible for mapping those operations onto the target store and preserving the contract when IDs change. This lesson covers designing identifiers, internal keys, and secondary indexes; implementing rotation; coordinating atomic operations with transactions; and testing multiple nodes updating the same session concurrently.

## 1. Distinguishing Three Types of Identifiers

A repository may use multiple kinds of keys. Do not treat them all as the session ID:

| Type | Purpose | Changes on Rotation? |
|---|---|---|
| Public session ID | Value sent by the client via cookie/header to resume the session | Yes |
| Internal record key | Primary key of the row/document used to store the session | Not necessarily |
| Secondary index key | Links the session to a principal, expiry bucket, or lookup attribute | Depends on index design |

For example, in JDBC, the standard session table has `PRIMARY_ID` as the internal primary key and `SESSION_ID` with a unique index. The two columns serve different roles. When the session ID changes, `SESSION_ID` can be updated while `PRIMARY_ID` stays the same, and attribute rows remain linked by the internal key. In Redis, repositories typically use the session ID in keys; if indexes also contain the session ID, every auxiliary reference must be updated together.

A custom repository design should decide early:

- Is the session ID the primary key of stored data or only a lookup key?
- Do secondary indexes store the session ID or a stable internal key?
- Can a new ID collide with an existing session?
- Are lookups by principal or other attributes supported?
- How many stores or partitions can a single session save write to?

When possible, keep a stable internal key and treat the session ID as a rotatable alias. Then rotation does not force updating every internal relationship. However, APIs returning results keyed by session ID must still return the current ID, never the old alias.

## 2. SessionRepository and Session Contracts

Spring Session's foundational API is `SessionRepository<S extends Session>`. The primary operations are:

- `createSession()`: creates a session that can be persisted by that repository.
- `findById(id)`: reads a session by ID; returns `null` if not found or expired per the implementation's contract.
- `save(session)`: saves a session created or loaded from the same repository.
- `deleteById(id)`: deletes a session by ID; does nothing if it does not exist.

`Session` provides `getId()` and `changeSessionId()`. After calling `changeSessionId()`, `getId()` returns the new ID. This operation changes the identifier on the `Session` object; the custom repository must still ensure the next persist updates the storage key and all indexes it manages.

Do not construct an arbitrary `MapSession` and pass it into a repository if the implementation needs to track dirty attributes, original ID, version, or deletion state. `createSession()` and `findById()` should return the `Session` type the repository knows how to persist.

Application-level API usage example:

~~~java
Session session = repository.findById(currentId);
if (session == null) {
    throw new IllegalStateException("Session is no longer valid");
}

String oldId = session.getId();
String newId = session.changeSessionId();

repository.save(session);
~~~

This example only illustrates the sequence of calls. In web applications, let the Servlet container, Spring Session filter, and Spring Security handle session ID rotation via standard mechanisms. Do not manually update cookies or call the repository directly in controllers merely to replace session fixation protection.

## 3. Indexes That Must Stay Consistent

A repository might only need lookup by session ID. If lookup by other criteria is needed, it can implement `FindByIndexNameSessionRepository` or a dedicated lookup API.

Common indexes:

| Index | Indexed Data | Purpose |
|---|---|---|
| Session ID unique index | Current session ID | Look up an exact session |
| Principal index | Normalized principal name | Find a user's sessions |
| Expiration index | Expiration timestamp or bucket | Clean up overdue sessions |
| Tenant/application index | Tenant or app owning the session | Partition lookups if business rules require |
| Custom attribute index | Approved attribute value | Specialized feature lookups |

`FindByIndexNameSessionRepository` extends `SessionRepository` to find a `Map` keyed by session ID with `Session` values for a given index name/value. For principals, the standard index name is `PRINCIPAL_NAME_INDEX_NAME`. Spring Session does not know every custom authentication mechanism an application may use, so the application must ensure the principal name is placed in the session/index; some built-in repositories automatically derive the username from the Spring Security context.

Not every custom repository is required to implement indexing. Only expose `FindByIndexNameSessionRepository` when the implementation can maintain accurate lookup results. An incomplete or stale index is more dangerous than not exposing an index API at all.

## 4. Choosing How to Store Secondary Indexes

There are two common strategies.

### 4.1. Index Pointing to the Session ID

Example:

~~~text
principal:alice -> { sid-A, sid-B }
expiry:2026-11-26 -> { sid-A, sid-C }
session:sid-A -> session data
~~~

The advantage is direct querying and simple implementation. The drawback is that when rotating `sid-A` to `sid-Z`, the repository must replace `sid-A` with `sid-Z` across every related index. Missing even one index can cause lookups to return the old ID.

### 4.2. Index Pointing to a Stable Internal Key

Example:

~~~text
principal:alice -> { record-17, record-22 }
expiry:2026-11-26 -> { record-17, record-31 }
record:17 -> { currentSessionId: sid-Z, session data }
~~~

On rotation, the repository only updates `currentSessionId` inside `record-17`; principal and expiry indexes still point to the same internal key. When an API needs to return session IDs, the repository reads the record and retrieves the current ID.

This strategy reduces the number of indexes that must change when public IDs rotate. In return, each index lookup may require mapping from the internal key to the session ID and session data. Weigh join/lookup costs, partitioning support, and cleanup behavior.

No single strategy fits every store. What matters is specifying clearly which type of key the index stores and keeping that contract consistent across create, save, rotate, delete, and expiration.

## 5. Rotation Must Be a Consistent Change

When the ID changes from `oldId` to `newId`, the repository must guarantee:

1. The new ID does not collide with another session.
2. Current session data is preserved, aside from valid request changes.
3. The primary record can be looked up by the new ID.
4. The old ID can no longer locate the authenticated session.
5. The principal index and auxiliary indexes still point to the active session.
6. Expiration metadata and cleanup schedules remain attached to the right session.
7. Attribute data is neither duplicated nor lost.
8. The cookie/header returned to the client carries the new ID.

~~~mermaid
flowchart TD
    A[Read session by oldId] --> B[Session.changeSessionId()]
    B --> C[Check newId is unused]
    C --> D{Valid identifier?}
    D -->|No| E[Rollback and report conflict]
    D -->|Yes| F[Update session record]
    F --> G[Update or retain index keys]
    G --> H[Delete oldId alias/record]
    H --> I[Commit transaction/atomic operation]
    I --> J[Return newId cookie/header]
~~~

Never send the new ID to the client before the store commits. If the response carries the new ID while the repository has not finished persisting, the next request may fail to find the session. Conversely, if the store committed but the response was lost, the client may keep sending the old ID; the application must handle this under security policy, typically requiring re-authentication if the mapping cannot be reliably recovered.

## 6. Tracking Original ID and Record Version

A custom `Session` implementation should track the most recently persisted identifier. When `getId()` differs from the original ID, the repository knows this is a rotation rather than a brand-new session.

An illustrative structure:

~~~java
final class TrackedSession {
    private final MapSession delegate;
    private String persistedId;
    private long version;

    String getId() {
        return this.delegate.getId();
    }

    String getPersistedId() {
        return this.persistedId;
    }

    long getVersion() {
        return this.version;
    }

    void markPersisted(String currentId, long newVersion) {
        this.persistedId = currentId;
        this.version = newVersion;
    }

    void changeSessionId() {
        this.delegate.changeSessionId();
    }
}
~~~

This is a conceptual sketch, not a full `Session` implementation. A custom `Session` must delegate the remaining methods, manage attributes, timestamps, max inactive interval, and dirty tracking. When the repository reads a session, it sets `persistedId` and `version` from persisted data. After a successful save, it updates both values.

Versioning helps detect stale requests writing after newer requests. Tracking only the original ID without a version lets two requests that read the same ID save sequentially; the older request might accidentally recreate the record or overwrite data after rotation.

## 7. Updating IDs and Indexes in a JDBC Transaction

With JDBC, transactions are the natural way to update the session record and indexes in the same database. If using a stable internal key, rotation can update `SESSION_ID` on the existing row:

~~~sql
UPDATE APP_SESSION
SET SESSION_ID = ?,
    VERSION = VERSION + 1
WHERE PRIMARY_ID = ?
  AND SESSION_ID = ?
  AND VERSION = ?;
~~~

Parameters include the new ID, internal key, old ID, and read version. Conditioning on both `SESSION_ID` and `VERSION` prevents an older request from updating the row after another request rotated the ID or wrote a new version.

Inside the same transaction:

1. Lock or read the row with the required version.
2. Verify the new ID does not already exist.
3. Conditionally update `SESSION_ID`.
4. Save attribute and metadata deltas.
5. Update index tables if they store the session ID.
6. Commit.

If secondary indexes use the stable `PRIMARY_ID`, index entries do not need rewriting just because the session ID changed; however, every index query must join/map to the current ID. If secondary indexes store the session ID, remove the old ID and insert the new ID within the same transaction.

A unique constraint on `SESSION_ID` is the final safeguard against duplicates. Never rely solely on a `SELECT` check for the new ID followed by an `UPDATE`, as two transactions can both observe the ID absent. Catch unique constraint violations and handle them as ID conflicts.

### 7.1. Conceptual Service Example

~~~java
@Transactional
public long saveRotatedSession(TrackedSession session) {
    String oldId = session.getPersistedId();
    String newId = session.getId();

    SessionRow row = dao.findBySessionIdForUpdate(oldId)
        .orElseThrow(SessionNotFoundException::new);

    if (dao.existsBySessionId(newId)) {
        throw new SessionIdCollisionException();
    }

    int changed = dao.updateSessionId(
        row.primaryId(), oldId, newId, session.getVersion()
    );

    if (changed != 1) {
        throw new ConcurrentSessionUpdateException();
    }

    attributeDao.saveChanges(row.primaryId(), session);
    indexDao.replaceSessionIdReferences(row.primaryId(), oldId, newId);

    return session.getVersion() + 1;
}
~~~

DAO and method names are illustrative. Lock ordering and SQL statements must be designed for your actual database. If `indexDao` uses a stable internal key, `replaceSessionIdReferences` may not need to alter indexes; if indexes contain the session ID, the update must happen inside the same transaction. Only after the Spring-proxied call returns normally (meaning the transaction committed) should the caller invoke `session.markPersisted(newId, committedVersion)`. If using another transaction API, update tracked object state only in the corresponding after-commit callback.

Do not call `session.markPersisted` inside the transactional method body before commit finishes. If the commit fails, the in-memory object must not be treated as saved under the new ID.

## 8. Updating Indexes in Redis

If a custom repository uses Redis and indexes store the session ID, rotation must coordinate multiple keys:

~~~text
session:{sid-old}
principal:{alice} -> sid-old
expiry:{bucket} -> sid-old
custom-index:{tenant-7} -> sid-old
~~~

An atomic operation can:

1. Verify the old key exists and the version still matches.
2. Verify the new key does not yet exist.
3. Write session data under the new ID.
4. Replace the old ID with the new ID in principal/custom indexes.
5. Update the expiration index.
6. Delete the old key.
7. Increment the version.

A Lua script or appropriate transaction can execute this group of commands in Redis. However, Redis Cluster requires keys participating in a multi-key Lua script/transaction to be slot-compatible; hash tags can be used to co-locate related keys in the same slot. If indexes live in different slots, a single script cannot automatically turn them into a distributed transaction.

When updating all keys atomically is not possible, choose an alternative design:

- Use a stable internal key as the value stored in secondary indexes.
- Use a single authoritative current-ID mapping record.
- Use pending/committed states with an idempotent repair mechanism.
- Accept eventual consistency only for indexes that do not affect authentication or access decisions, paired with an explicit reconciliation process.

Never delete the old key before the new data and new indexes are successfully written. Deleting first and then failing can make the session vanish. If writing the new record first and deleting the old one fails, ensure the old ID is no longer accepted; any temporary alias must follow a strict rotation policy and never allow unintended prolonged access via the old ID.

## 9. Principal Index and Identity Changes

The principal index is typically used to find a user's sessions, such as for concurrent session limits or logging out all devices. Index values must be stable and normalized identically across every node.

When the session ID changes while the principal stays the same:

- If the index points to a stable internal key, keep the existing link.
- If the index stores the session ID, replace the old ID with the new ID.

When the principal changes—for instance, a user logs out and logs into another account within the same session:

1. Determine the old principal from persisted data.
2. Determine the new principal from the new authentication state.
3. Remove the session from the old principal's index.
4. Add the session to the new principal's index.
5. Save the corresponding `SecurityContext`/session attributes.

Do not only add to the new index while forgetting to remove from the old index. Otherwise, logout-all or concurrent-session controls could find the session under both principals.

If the repository implements `FindByIndexNameSessionRepository`, `findByIndexNameAndIndexValue` must return a map keyed by the current session ID. Never return the old ID or internal key as the map key unless that is explicitly the published API contract.

## 10. Expiration Index and Cleanup

Many repositories maintain an expiration index to find sessions needing cleanup. When rotation changes only the ID without changing the expiration time, the expiry index must still reference the current active session.

If the expiry index stores the session ID:

- Remove the old ID from the old bucket or sorted set.
- Add the new ID with the same expiration score.
- If the interval changed in the same request, compute the new score and update the right bucket.

If the expiry index stores a stable internal key, rotation does not need to modify the index element, but cleanup must read the current ID before deleting the record. Never let cleanup delete by an old ID and leave the new record orphaned.

On session deletion or expiration, delete all corresponding indexes. TTL on the primary key does not guarantee all secondary indexes are cleaned up automatically if the store lacks a built-in sync mechanism. Listeners, scheduled cleanup, or repair tasks are needed per design.

## 11. Saving Deltas to Avoid Overwriting Concurrent Changes

Spring Session may persist `HttpSession` multiple times in a single request: first to ensure the session is ready when the client receives the ID, and again after the request finishes because attributes may keep changing. Spring Session documentation recommends that custom repositories track changes and save only deltas when possible instead of overwriting the entire snapshot.

This matters when multiple requests operate on the same session:

- Request A adds attribute `cartHint`.
- Request B updates attribute `locale`.
- Both loaded the same prior snapshot.
- If each request writes the entire snapshot, the later write can wipe out the earlier request's change.

A tracked session should record:

- New or modified attributes.
- Removed attributes.
- Metadata changes such as last accessed time and max inactive interval.
- Original ID and current ID.
- Read version.

On save, the repository applies only intended changes and checks the version. Delta tracking reduces lost updates caused by overwriting entire stale objects, though it does not resolve conflicts when two requests modify the exact same attribute. For critical data, versioning, transactions, or business-store invariants are still required.

## 12. Handling ID Collisions and Retries

Generators have very low collision probability, yet repositories must still handle collisions properly. Scenarios include:

- The new ID already exists due to a generator bug or rare collision.
- A request retries after a timeout without knowing whether the previous rotation committed.
- Two requests concurrently rotate the same session from the same old ID.
- An older node writes a session under the old ID after a newer node rotated it.

Rules:

- Never overwrite a different session if the new ID already exists.
- Use unique constraints or atomic create-if-absent for the new ID.
- Check both the old ID and version in the same update operation.
- If the update matches nothing, reload current state and treat it as a conflict; never recreate the old record.
- Retry only when the operation is idempotent and commit status is handled safely.
- Never send the new ID to the client before the store confirms commit.

If the client loses the response after commit, the next request may send the old ID. Depending on architecture, the application can reject it and require re-login, or keep a tightly controlled, ultra-short rotation alias. Any alias must be strictly time-bounded and never make the old ID act as a full-fledged credential after rotation.

## 13. Preventing Stale Requests from Overwriting After Rotation

A dangerous race condition:

1. Requests A and B both load session `sid-old`, version 10.
2. A authenticates and rotates the ID to `sid-new`, writing version 11.
3. B finishes late and saves its version-10 snapshot.
4. If the repository permits blind writes, B can recreate `sid-old` or overwrite A's data.

Solutions:

- Every session has a monotonically increasing version.
- `save` requires the read version to match the stored version.
- Rotation updates ID and version in one conditional operation.
- On conflict, the older request must not overwrite the superseded record.
- If needed, use fencing tokens to stop older workers from writing after lease/ownership changes.

Never treat last-write-wins as a safe default policy for session IDs or authentication state. If an older request carries an old `SecurityContext`, it must never restore a revoked identifier.

## 14. Migration Workflow When Changing Identifier Structure

If changing ID generation, ID format, or custom repository schema/indexes, roll out in phases:

1. Identify old/new formats and every place storing or parsing IDs.
2. Add new schema/indexes in a backward-compatible way.
3. Deploy code able to read both old and new IDs.
4. Only after every node can read both, enable the new generator or rotation format.
5. Monitor lookup misses, unique conflicts, and index mismatches.
6. Wait for old sessions to expire or be revoked per policy.
7. Run reconciliation to locate stale indexes and orphaned records.
8. Drop support for the old format only when no valid data uses it anymore.

If indexes store session IDs, you may need to backfill or rebuild indexes from primary records. If indexes store stable internal keys, migration can be simpler, though you must still verify queries return the current session ID.

Do not delete old data merely because a new application version was deployed. During rolling deployments, old nodes may still be serving traffic and old sessions may still be valid.

## 15. Reconciliation and Self-Healing Indexes

Secondary indexes should be treated as data reconstructible from session records when the architecture allows. A reconciliation job can:

- Find index entries pointing to nonexistent session IDs.
- Find valid sessions missing principal/expiry index entries.
- Find a session appearing multiple times in the same index.
- Compare principal/expiry metadata in the primary record against the index.
- Repair discrepancies in bounded batches.

The job must be idempotent and checkpointed. Never scan or repair the entire store inside a single long transaction. Emit metrics on entries checked, fixed, skipped, and errored; avoid logging session IDs or sensitive principals unless necessary.

If the repository uses stable internal keys, reconciliation can compare index keys against primary record metadata. If indexes use session IDs, verify the ID is the current ID rather than an old alias.

## 16. Testing Consistency During ID Rotation

Unit tests for `Session.changeSessionId()` are not enough. Verify primary data, indexes, and HTTP behavior:

| Scenario | How to Test | Expected Result |
|---|---|---|
| Basic rotation | Create, save, change ID, save again | New ID found; old ID not found |
| Attribute preservation | Write multiple attributes before rotation | All valid attributes remain intact |
| Principal index | Look up by principal before/after rotation | Session still found under current ID |
| Principal change | Switch principal within the same session | Old index removed, new index added |
| Expiry index | Rotate while keeping expiration time | Cleanup still finds the right session |
| Delete after rotation | Delete by new ID | Record and all indexes cleaned up |
| ID collision | Force generator to return an existing ID | Does not overwrite another session |
| Two concurrent rotations | Send parallel requests with same old ID/version | One update wins; the other hits conflict |
| Stale save after rotation | Deliberately delay saving old version | Neither recreates old ID nor overwrites new data |
| Mid-flight store failure | Cause transaction/script to fail | Rollback or repair restores consistent state |
| Multi-node | Rotate on Node A, read/delete on Node B | B sees new ID and rejects old ID |
| Rolling deployment | Old and new nodes run concurrently | Both read supported formats as planned |

### 16.1. Testing Against a Real Repository

For JDBC, run tests against the same database engine as production to verify transactions, unique constraints, row locks, indexes, and rollbacks. For Redis, test Lua/`MULTI`, key slots in Redis Cluster, TTL, and partial command failures.

Mock stores do not prove database or Redis atomicity. Build integration tests using barriers/latches so two requests start simultaneously and verify the final invariant: only one current ID exists, no stale indexes remain, and no attributes are lost.

## 17. Common Mistakes

| Symptom | Possible Cause | Remediation |
|---|---|---|
| New ID works, but lookup by principal misses | Principal index still points to old ID | Update index in same transaction or use stable internal key |
| Old ID still restores session | Old alias/key not deleted or stale request rewrote it | Delete/revoke old ID and enforce version checks |
| Session disappears after rotation | Old record deleted before new record/index committed | Write and verify new data first; transaction/atomic script |
| Attributes lost | Overwrote with stale snapshot or broken delta save | Track dirty attributes, versions, and conflicts |
| Logout-all misses sessions | Principal index not updated or stale | Fix index lifecycle and reconciliation |
| Cleanup deletes wrong session or misses it | Expiry index still holds old ID | Update expiry reference or use stable internal key |
| Two sessions merged | ID collision with no unique constraint | Enforce uniqueness in the store |
| Errors occur on only one node | Node running different code/schema/index format | Align versions and compatible migrations |
| Redis script fails in cluster | Involved keys sit in different slots | Design hash tags or index by stable keys |
| Stale request restores revoked ID | Missing version/fencing checks | Conditional save and reject stale writes |

## 18. Implementation Principles

- Distinguish the client-facing session ID, internal record key, and secondary index keys.
- Use `Session.changeSessionId()` via standard Spring Session/Servlet mechanisms; do not manually tweak cookies or internal keys.
- Decide explicitly whether secondary indexes store the session ID or a stable internal key.
- When indexes store the session ID, replace the old ID with the new ID inside the same transaction or atomic operation.
- When using a stable internal key, all index APIs must map results back to the current session ID.
- Enforce uniqueness in the database/Redis; do not rely only on a separate pre-read check.
- Track original ID and version to block stale saves after rotation.
- Save attribute and metadata deltas; avoid overwriting newer data with an entire stale snapshot.
- Update principal indexes, expiry indexes, and custom indexes across create/save/rotate/delete/expire.
- Issue the new ID cookie/header only after the store commit succeeds.
- Across multiple stores or Redis Cluster, clearly define atomicity boundaries and repair procedures when a step fails.
- Test rotation, collisions, concurrent requests, rollbacks, cleanup, multiple nodes, and rolling deployments.
- Provide idempotent reconciliation to detect and repair stale indexes or orphaned records.

Changing a session ID is an identifier transition spanning the entire repository. A custom implementation must ensure the primary record, attributes, principal index, expiry index, and all auxiliary references reflect the current ID together. Designing stable internal keys, atomic updates, version checks, and reconciliation keeps rotation safe even when multiple requests or instances operate on a session concurrently.
