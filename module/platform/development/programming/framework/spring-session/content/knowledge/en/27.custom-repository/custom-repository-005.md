# Saving Changes, Removing Attributes, and Deleting Sessions Safely Under Repeated Calls

A custom Spring Session repository must withstand the same operation being invoked multiple times. This commonly happens when a request retries after a timeout, a worker reprocesses a message, a client resends a request, or two nodes run a cleanup flow concurrently. If a second save creates duplicate records, a second delete throws an unnecessary error, or a late save restores a deleted session, session state becomes inconsistent.

The design must clearly define the semantics of `save`, `removeAttribute`, and `deleteById`. Given the same input and the same state version, repeating an operation must converge to the same final result. In particular, the repository must persist the fact that an attribute was removed; merely overwriting currently present attributes will leave stale data behind. Deleting a session must handle primary data, attributes, indexes, and TTL, while preventing a stale request from rewriting the session after logout or revocation.

## 1. What Is Idempotency in a Repository?

An operation is idempotent when executing it once or multiple times with the same intent produces the same final state. For example, deleting a session that no longer exists is still treated as a success; there is no need to raise a business error simply because a previous delete already completed.

| Operation | Desired Idempotent Behavior |
|---|---|
| `save(session)` | Saving the same session state does not create duplicate records or unintended mutations |
| `removeAttribute(name)` | An already absent attribute remains absent |
| `deleteById(id)` | An already deleted session remains deleted |
| Expiration cleanup | Re-running does not corrupt data or fail merely because rows were already deleted |
| Logout event processing | Duplicate events do not restore or accidentally delete a different session |

Idempotency is especially critical in distributed systems because the caller may not know whether the prior operation committed. For instance, the database may have committed a `DELETE`, yet the connection dropped before the application received the response. Caller retry is normal behavior; the repository must handle the case where the data is already gone.

Idempotent does not mean ignoring all errors. If the database is unavailable, a transaction rolls back, or Redis times out, the repository must raise an error so the caller knows the operation was not confirmed. Only the "target no longer exists" case is normally a successful outcome for a delete command.

## 2. Core Contract of `SessionRepository`

In Spring Session, `SessionRepository<S extends Session>` provides the primary operations:

```java
public interface SessionRepository<S extends Session> {
    S createSession();
    void save(S session);
    S findById(String id);
    void deleteById(String id);
}
```

A custom repository implements this contract for its own data store. `save` must persist session state per the implementation's published semantics; `findById` returns the session if found and valid; `deleteById` deletes the session by ID. The interface itself does not provide transactions, optimistic locking, or idempotency for the underlying store. Those properties must be guaranteed by the repository implementation.

`Session` provides attribute and metadata operations such as:

```java
session.getId();
session.getAttributeNames();
session.getAttribute("cartId");
session.setAttribute("cartId", "cart-2048");
session.removeAttribute("cartId");
session.setLastAccessedTime(Instant.now());
session.setMaxInactiveInterval(Duration.ofMinutes(30));
```

The method names and types above belong to the modern Spring Session abstraction; use the API corresponding to your project's dependency version. In a custom repository, do not infer dirty state from only a few fields if the implementation also needs to track removed attributes.

## 3. Saving the Same Session Multiple Times

`save(session)` is typically called when a session changes or when the request lifecycle completes. The same session may be saved multiple times due to the filter lifecycle, retries, or business logic. A custom repository should use the session ID as a stable key so writes are upserts or keyed updates rather than inserting a new session on every save.

Example using the repository inside a service:

```java
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;

class PreferenceService<S extends Session> {
    private final SessionRepository<S> repository;

    PreferenceService(SessionRepository<S> repository) {
        this.repository = repository;
    }

    void changeLocale(String sessionId, String locale) {
        S session = repository.findById(sessionId);
        if (session == null) {
            throw new SessionExpiredException();
        }

        session.setAttribute("locale", locale);
        repository.save(session);
    }
}
```

If the same state is saved twice, the repository must not create two session records or two sets of attributes. In JDBC, session ID must have a unique constraint; insert/update logic must handle conflicts per the schema design. In Redis, the session ID and key namespace must uniquely identify that session.

### Save Retries Must Not Unintentionally Extend TTL

If a save times out on the client side, the caller may retry. When retrying the same snapshot, the repository should not automatically set expiry to "retry time + timeout" if that retry does not represent a new user access. Idle timeout renewal must be based on the session's last-access semantics, not the number of save retries.

Calculate expiry from session metadata such as `lastAccessedTime + maxInactiveInterval` or according to the Spring Session implementation's rules. Repeating `save` with the same snapshot must converge to the same expiry unless a request actually updates the last-access time.

## 4. Saving Modified and Removed Attributes

This is a common mistake in custom repositories: code iterates over current attributes and upserts them, but fails to delete attributes that were removed from the session.

Suppose a session initially has:

```text
locale = en-US
cartId = cart-2048
checkoutStep = 3
```

The application calls:

```java
session.removeAttribute("checkoutStep");
repository.save(session);
```

After saving, the repository must ensure `checkoutStep` is no longer in stored data. If the implementation only loops through `session.getAttributeNames()` and writes present values, the old `checkoutStep` row/entry remains unless a deletion step runs.

There are two common strategies:

1. **Full snapshot replacement:** within a transaction/atomic operation, delete the old attribute set and write the current attribute set.
2. **Delta tracking:** maintain a set of attributes added/updated and a set of attributes removed; apply upserts and deletes accordingly.

The snapshot strategy is simpler but writes more data and is more prone to lost updates if two requests share a session. The delta strategy reduces write amplification but requires accurate dirty tracking, especially with mutable objects and repeated operations.

## 5. Removing Attributes Must Have Clear Semantics

`Session.removeAttribute(name)` expresses intent to remove an attribute. The repository must translate this intent into a durable deletion in the store.

An idempotent remove operation has these properties:

- An existing attribute is deleted.
- A nonexistent attribute remains nonexistent.
- Calling remove multiple times does not raise an error just because a previous call already deleted it.
- Saving after removal does not make the old attribute reappear.
- A stale request must not write back a snapshot containing the removed attribute if concurrency policy requires protecting newer removals.

Example:

```java
void removeCheckoutStep(Session session) {
    session.removeAttribute("checkoutStep");
    repository.save(session);
}
```

Calling that method a second time on a reloaded session where the attribute is already gone still leaves the attribute absent. There is no need to distinguish an "attribute not found" error from success when the API semantics only require deletion.

### Do Not Confuse Null Values with Removed Attributes

Some serializers or data models represent a `null` value differently from an absent attribute. If the domain allows `null`, explicitly specify whether `null` means a stored value or a delete instruction. Use `removeAttribute` to express removal intent clearly rather than relying on an implicit null convention of a serializer.

At the store layer, be able to distinguish:

- Attribute does not exist.
- Attribute exists with a `null` value (if supported).
- Attribute is marked deleted in the delta.

Do not let an old `null` record be deserialized as a valid value after the application requested removal.

## 6. Tracking Removed Attributes via Tombstones or Dirty Sets

If the repository only receives a session snapshot at the end of a request, it needs to know which attributes were removed compared to previously persisted state. A dirty set with two groups can be kept:

```text
attributesToUpsert = { locale, cartId }
attributesToRemove = { checkoutStep }
```

On save:

1. Upsert attributes in `attributesToUpsert`.
2. Delete attributes in `attributesToRemove`.
3. Update session metadata.
4. Commit everything in an appropriate transaction or atomic unit.

If deltas are passed over messages or retry queues, removals must be explicitly represented. Sending only the list of currently present attributes will not tell the consumer which attributes must be deleted.

A tombstone is a marker recording that an attribute or session was deleted. It is useful when deletes and writes can arrive out of order. However, tombstones require TTL/cleanup and versioning so they are not purged too early while stale requests might still send late updates.

## 7. Deleting a Session Must Delete Related Data

A session in the store may consist of multiple components:

- Metadata record: ID, creation time, last access, max inactive interval, expiry.
- Session attributes.
- Principal index or secondary indexes.
- Expiration keys or cleanup metadata.
- Tombstones/versions if the custom repository uses them to guard against stale writes.

`deleteById(id)` must delete or invalidate all components belonging to that session according to a consistent rule. Deleting only metadata while leaving attributes leaves orphaned data behind. Deleting only attributes while metadata remains lets the repository return an empty session while still treating the session as alive.

With JDBC, use foreign keys with `ON DELETE CASCADE` if schema and migrations allow, or delete attribute rows and then the session row in the same transaction. With Redis, if a session uses multiple keys or indexes, delete the exact set of session keys and update corresponding indexes. Do not hardcode internal keys of Spring Session's built-in implementations if the custom repository does not own that schema.

## 8. `deleteById` Should Be Idempotent

Deleting a session may be invoked by logout, administrative revocation, expiration cleanup, or worker retries. If the session was already deleted, subsequent calls should complete as a successful deletion.

Service-layer example:

```java
void revokeSession(String sessionId) {
    repository.deleteById(sessionId);
}
```

Do not call `findById` before deleting merely to avoid a "not found" error. A find-then-delete pair introduces a race: the session can disappear between the two calls. It is better to call delete directly with idempotent semantics.

In JDBC, `DELETE ... WHERE SESSION_ID = ?` can return 0 rows affected if no session exists. That is normally a valid outcome for an idempotent delete. Distinguish 0 rows deleted from SQL errors, timeouts, or transaction rollbacks.

In Redis, deleting a nonexistent key normally returns "0 keys deleted" rather than an error. If multiple keys must be deleted and indexes updated, use a transaction/script or suitable atomic mechanism to avoid half-finished state.

## 9. JDBC: Transactions for Metadata and Attributes

A custom JDBC repository may store metadata in a session table and attributes in a separate table. On deletion, ensure both parts are handled within a single transaction:

```sql
DELETE FROM APP_SESSION_ATTRIBUTES
WHERE SESSION_PRIMARY_ID = ?;

DELETE FROM APP_SESSIONS
WHERE SESSION_ID = ?;
```

This example illustrates ordering and data relationships; table/column names must match your actual custom schema. Both statements must run in the same transaction if cascading deletes are not used. If deleting attributes succeeds but deleting metadata fails without transaction rollback, data can end up inconsistent.

For `save`, updating metadata and attributes to be written should likewise be wrapped in a transaction when business rules require them to appear as a consistent snapshot. Unique constraints on session ID and attribute primary keys prevent duplicate rows on retries.

### Retrying Transactions After Ambiguous Outcomes

If a connection drops during commit, the client may not know whether the database committed. When retrying:

- Upsert by stable key rather than inserting a new record without an idempotency key.
- Keyed deletes can safely be re-executed.
- Use transactions and constraints to prevent duplicates.
- If an operation spans multiple steps outside a transaction, maintain state/markers for recovery.

Do not treat every JDBC exception as "session not found". Treat only a row count of 0 as no rows found; connection errors, deadlocks, or constraint violations must be classified and handled separately.

## 10. Redis: Deleting Multiple Structures Atomically

A custom Redis repository may store session metadata and attributes in one hash or across separate keys; it may also keep a principal index and expiration keys. Deletion must match the repository's exact data model.

If multiple keys must be deleted and indexes updated, a non-atomic multi-step operation can leave half-finished state if the process stops mid-way. Options include:

- A Redis Lua script to verify version and delete keys/indexes in one atomic execution.
- A Redis transaction (`MULTI`/`EXEC`) when operations and conditions fit.
- A tombstone marking the session revoked, followed by retryable cleanup of auxiliary keys.

Do not run a script that blindly deletes all keys sharing a common prefix if that prefix is shared across multiple applications or tenants. Derive the key namespace from configuration and ensure only authorized sessions are deleted.

If Redis Cluster is used, keys participating in a single script/transaction must obey the topology's hash slot rules. Design appropriate hash tags if atomic multi-key operations are needed. Test on a production-equivalent topology; a standalone Redis test will not expose cross-slot errors.

## 11. Risk of Late Saves Resurrecting Deleted Sessions

This is the most critical race condition when operations are repeated and run across multiple nodes:

1. Request A loads session version 5.
2. Request B logs out and deletes the session from the repository.
3. Request A finishes processing its stale snapshot and calls `save(session)`.
4. If `save` is an unchecked upsert, the session can be recreated.

```mermaid
sequenceDiagram
    participant A as Request A
    participant R as Repository
    participant B as Logout B
    A->>R: find session version 5
    B->>R: delete session
    R-->>B: deleted
    A->>R: save stale version 5
    Note over R: Blind upsert can resurrect session
```

Idempotent `deleteById` alone is not enough to prevent this scenario. The repository needs rules determining which saves are allowed after a delete.

Common strategies:

- **Version/CAS:** `save` succeeds only if the current version still matches the version read by the caller.
- **Deletion tombstone:** record a revoked/deleted state with a generation; stale saves cannot overwrite the tombstone.
- **Fencing token:** each session lifecycle has a monotonically increasing generation; stale operations carrying a lower generation are rejected.
- **Atomic compare-and-set:** check state and write in a single atomic command or transaction.
- **Do not upsert revoked sessions:** separate create and update semantics in the custom store if needed.

The basic `SessionRepository` interface does not carry version/CAS in the `save` signature. If strict anti-resurrection is required, a custom repository can use internal version/tombstone metadata or an extended service/repository with an explicit contract. Never assume standard `save` solves this race on its own.

## 12. Versions and Fencing Tokens

An illustrative data model:

```text
sessionId: opaque-id
generation: 12
version: 37
state: ACTIVE | DELETED
attributes: ...
```

When creating a new session, allocate a new generation. On logout, transition state to `DELETED` or write a tombstone with the current generation. A stale request carrying a lower generation cannot flip the session back to `ACTIVE`.

The version increments on successful updates. `save` can use an equivalent condition:

```sql
UPDATE APP_SESSIONS
SET VERSION = VERSION + 1,
    LAST_ACCESS_TIME = ?,
    EXPIRY_TIME = ?
WHERE SESSION_ID = ?
  AND VERSION = ?
  AND STATE = 'ACTIVE';
```

This is illustrative SQL for a custom schema, not Spring Session JDBC's standard SQL. If the updated row count is 0, the repository must distinguish a deleted/expired session from a version conflict and respond accordingly.

Do not use per-node timestamps as fencing tokens if clocks can drift. Store-side atomically incremented counters/versions are usually much safer. If a session ID were ever regenerated after some interval, generations help distinguish old and new lifecycles.

## 13. Idempotent Save Does Not Equal Safe Merge

Suppose two requests load the same session snapshot:

- A changes `locale` to `en-US`.
- B changes `theme` to `dark`.

If each save writes the entire stale snapshot, the later save can overwrite the earlier request's change even though they modified different attributes. If the repository writes per-attribute deltas, both changes may survive, though semantics depend on dirty tracking and atomicity.

When editing the same attribute concurrently, optimistic locking or an accepted last-write-wins rule is required. Idempotency handles repeating the same operation; concurrency control handles competing distinct operations. These two requirements do not substitute for one another.

## 14. Expiration and Cleanup Must Also Tolerate Repeated Calls

Expired sessions may be detected by requests, Redis TTL, or JDBC cleanup jobs. Multiple nodes may detect the same expired session simultaneously and request deletion.

Cleanup should:

- Select sessions by a well-defined expiry.
- Delete metadata and attributes in an appropriate transaction/atomic operation.
- Tolerate sessions already deleted by another node.
- Avoid deleting a new session if the same ID/generation were reused contrary to legacy assumptions.
- Enforce batch sizes and load limits so cleanup does not cause traffic spikes.
- Be safely retryable after transient errors.

With JDBC, apply expiry conditions in the delete query along with proper relational constraints. With Redis, TTL and keyspace cleanup must remain consistent with secondary indexes. Never delete a principal index based solely on an old session ID if that index might already belong to a new generation.

## 15. Events, Retries, and At-Least-Once Delivery

Some systems emit events when a session is created, updated, or deleted. Message brokers typically provide at-least-once delivery, meaning consumers can receive the same event multiple times. Consumers must never assume each event arrives exactly once.

Example event:

```json
{
  "eventId": "evt-9f31",
  "sessionId": "opaque-session-id",
  "generation": 12,
  "type": "SESSION_REVOKED"
}
```

This payload only illustrates structure. In practice, avoid putting raw session IDs into topics/logs unnecessarily; use internal references or protect topics with proper access controls.

Consumers can record processed `eventId` values or use generations to discard stale events. If a revoke event arrives twice, the second delivery must not cause errors. If a stale `SESSION_SAVED` event arrives after `SESSION_REVOKED`, the consumer must not restore the revoked session.

## 16. Error Handling and Result Classification

Do not collapse every outcome into success or not-found. Distinguish:

| Outcome | Meaning | Appropriate Behavior |
|---|---|---|
| Delete succeeded, rows/keys removed | Session was deleted | Complete normally |
| Delete succeeded, zero rows/keys | Session was already absent | Treat as idempotent success |
| Save succeeded | State persisted | Return success |
| Save hit version conflict | Snapshot is stale | Reload/merge or return conflict per policy |
| Database/Redis unavailable | Could not confirm operation | Raise error, bounded retry |
| Serialization failure | Incompatible or corrupt data | Log error, quarantine/revoke per policy |
| Transaction rollback | Changes not committed | Retry if safe and within budget |

Do not catch `Exception` and ignore it inside `deleteById`. That can make logout report success while the session remains active. For infrastructure failures, return an appropriate error or route to observable retry/compensation.

## 17. Idempotency Testing Examples

Tests should assert final state after repeated operations, not merely that methods throw no exceptions.

### Removing an Attribute Twice

```java
@Test
void removingAnAttributeTwiceLeavesItAbsent() {
    Session session = repository.createSession();
    session.setAttribute("checkoutStep", 2);
    repository.save(session);

    Session loaded = repository.findById(session.getId());
    loaded.removeAttribute("checkoutStep");
    repository.save(loaded);

    Session loadedAgain = repository.findById(session.getId());
    loadedAgain.removeAttribute("checkoutStep");
    repository.save(loadedAgain);

    Session finalState = repository.findById(session.getId());
    assertThat(finalState.getAttribute("checkoutStep")).isNull();
}
```

This is a contract-level test example; `repository` and `Session` types are supplied by project fixtures. If the system distinguishes `null` from an absent attribute, also assert that `getAttributeNames()` does not contain the attribute name.

### Deleting a Session Twice

```java
@Test
void deletingTheSameSessionTwiceIsSafe() {
    Session session = repository.createSession();
    repository.save(session);

    repository.deleteById(session.getId());
    repository.deleteById(session.getId());

    assertThat(repository.findById(session.getId())).isNull();
}
```

The test confirms the second delete does not break the flow and the session is no longer found. Adapt generic types and fixtures to the concrete repository being implemented.

### Save Retries and Delete Races

Additional tests:

1. Call `save` twice with the same snapshot and verify no duplicate sessions/attributes exist.
2. Simulate a timeout after commit, then retry save/delete.
3. Load a session in Request A, delete in Request B, then attempt to save snapshot A; confirm tombstones/versions block resurrection if required.
4. Two requests delete the same session simultaneously; both finish without leaving orphaned attributes.
5. Two requests remove the same attribute; the attribute remains absent afterward.
6. Inject a failure between deleting metadata and attributes; verify transaction rollback or cleanup retry recovers cleanly.
7. Run tests against real Redis/JDBC and from multiple application nodes.

## 18. Observability and Operations

To catch bugs under repeated calls and resurrections, monitor:

- Count of retried save/delete/remove operations.
- Rate of deletes returning zero rows/keys.
- Count of duplicate key/constraint violations.
- Count of version conflicts and stale-write rejections.
- Count of sessions recreated immediately after revocation.
- Count of orphaned attributes or long-lived tombstones.
- Transaction, Redis script, and serialization errors.
- Save/delete latency and cleanup backlog.

Do not use session IDs as metric labels. Use operation type, repository name, outcome, and application instance. Log correlation IDs along with protected fingerprints when investigating a specific session.

## 19. Design Principles

- Use the session ID as a stable key for upserts; repeated saves of the same snapshot create no duplicates.
- Distinguish present attributes, removed attributes, and `null` values.
- Ensure `removeAttribute` is reflected in the store, not only removed from an in-memory object.
- Use transactions or atomic operations to update metadata and attributes consistently.
- Design `deleteById` so deleting a nonexistent session succeeds cleanly.
- Delete metadata, attributes, principal indexes, and dependent data per the data model.
- Prevent stale saves from restoring logged-out sessions via versions, tombstones, generations, or CAS when needed.
- Distinguish idempotency from concurrency control; repeated saves do not automatically prevent lost updates.
- Never swallow database/Redis errors; treat only not-found as a valid delete success outcome.
- Test post-timeout retries, repeated deletes, repeated removes, save/delete races, and multi-node cleanup.
- Monitor retries, conflicts, orphaned data, and signs of session resurrection.

A safe custom repository must converge to the same state when `save`, `removeAttribute`, or `deleteById` are called repeatedly. Saves must reflect both added and removed attributes; deletes must clean up all related data and treat not-found as a valid result. In multi-request and multi-node environments, add transactions, versions, or tombstones so stale saves cannot resurrect revoked sessions. Testing retries and races against the real store is how you verify these guarantees.
