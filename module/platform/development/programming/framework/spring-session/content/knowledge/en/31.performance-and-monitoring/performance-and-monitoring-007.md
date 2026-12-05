# Principal Index, Cleanup Jobs, and Auxiliary Data Overhead

Spring Session can store multiple sessions for the same user in Redis or JDBC. When you need to find all sessions belonging to a user—such as for limiting concurrent logins, displaying signed-in devices, or revoking all sessions after a password change—the application needs a lookup from principal to session IDs. The principal index solves this query by storing an auxiliary mapping alongside session data.

Indexes speed up lookups but also add overhead: every time a session is created, authenticated, changes principal, is extended, deleted, or expires, it can entail an index update; cleanup must clean both sessions and auxiliary data; large indexes increase RAM, database storage, I/O, replication traffic, and recovery time. If an index becomes stale, queries may return session IDs that no longer exist or miss valid sessions.

This lesson focuses on:

- The role of `FindByIndexNameSessionRepository` and the principal index.
- How Spring Session extracts the principal from a session, typically via Spring Security.
- Differences between the Redis indexed repository and the JDBC indexed repository.
- Keeping the index synchronized on session creation, update, deletion, and expiration.
- Designing safe cleanup when running across multiple instances.
- Measuring auxiliary data overhead and controlling index growth.
- Testing correctness, race conditions, and performance of principal-based queries.

## 1. Why is a principal index needed?

Sessions are normally looked up by the session ID from a cookie. That is the common read path for HTTP requests. However, some business workflows start from a principal name and need to locate related sessions:

- An administrator viewing active sessions for an account.
- Limiting an account to at most N concurrent sessions.
- Signing out all devices after a password change.
- Revoking sessions when an account is locked or suspected compromised.
- Detecting a principal with an abnormally high session count.
- Displaying signed-in devices and last access timestamps.

With only session-ID lookup, the application has no efficient query path from a principal to its session list. A naive approach scans the entire session store, reads each session, and compares principals. That cost grows with the total number of sessions in the system and can generate heavy load.

The principal index stores a secondary mapping:

~~~text
principal name -> session IDs
~~~

For example:

~~~text
alice@example.test -> [S101, S208, S309]
bob@example.test   -> [S410]
~~~

When all of Alice's sessions must be revoked, the application reads Alice's ID list and deletes each corresponding session. The index locates candidates quickly, while primary session state remains in the repository.

## 2. FindByIndexNameSessionRepository

Spring Session defines the `FindByIndexNameSessionRepository<S extends Session>` interface so repositories can support finding sessions by an index name and index value. A common constant:

~~~java
FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME
~~~

This index name represents the principal name. The interface also provides a convenience method `findByPrincipalName(String principalName)` on supporting implementations.

Example:

~~~java
Map<String, ? extends Session> sessions =
        repository.findByPrincipalName("alice@example.test");

sessions.forEach((sessionId, session) -> {
    System.out.println(session.getLastAccessedTime());
});
~~~

This is an illustrative example. In a real application, inject the exact repository type produced by your configuration; not every `SessionRepository` implements `FindByIndexNameSessionRepository`. If the repository does not support principal lookup, this method cannot synthesize an index by scanning all of storage.

You can use the general API:

~~~java
Map<String, ? extends Session> sessions =
        repository.findByIndexNameAndIndexValue(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                "alice@example.test");
~~~

The return value is typically a map from session ID to session. Treat it as a candidate set at query time; a session may expire or be deleted immediately after results return. When performing sensitive operations, handle missing sessions and races between query and delete.

## 3. The principal index is auxiliary data

The principal index is not an independent source of authentication. It is navigational data for finding sessions. Authentication must still be restored and verified from session state and Spring Security policies.

Distinguish:

| Data | Role | Can serve as proof of authentication? |
| --- | --- | --- |
| Session record | Stores attributes, timestamps, and session state | May hold `SecurityContext` that must be verified by the security chain |
| Session ID in cookie | Identifies the session for repository lookup | Sensitive credential; must be protected |
| Principal index | Finds sessions related to a principal | No; auxiliary index only |
| Account record | Account status, lock/unlock, security version | Business source of truth per application policy |
| Audit record | Records actions and actors | Does not replace current authorization decisions |

An index can become stale or incomplete due to update failures, cleanup, failover, or incompatible code versions. Therefore, index results must never by themselves grant data access or prove a user is currently logged in. Before acting on each session, the repository must verify the session still exists and is still valid.

## 4. Where does Spring Session get the principal name?

In Spring Security applications, the principal usually resides in the `Authentication` stored inside `SecurityContext`. Spring Session can use `PrincipalNameIndexResolver` to extract the principal name from the `SecurityContext` stored in the session.

High-level flow:

1. The user logs in.
2. Spring Security creates `Authentication` and saves `SecurityContext`.
3. `SecurityContext` is saved into the session per the security context repository configuration.
4. When the repository saves the session, the index resolver reads the principal name.
5. The repository updates the principal index to map the principal to the session ID.
6. Queries by principal use the index instead of scanning every session.

In applications using Spring Security, a session attribute typically holds `SecurityContext`. Attribute names and extraction depend on integration/version; do not blindly assume every application stores `Authentication` the exact same way.

If custom authentication does not place the principal inside `SecurityContext` in the structure the default resolver expects, the index may not be populated. In that case, configure an appropriate resolver or store a controlled dedicated index attribute.

## 5. PrincipalNameIndexResolver and custom index resolvers

A resolver determines which index name/value pairs are extracted from a session. For principal lookup, Spring Session provides a standard resolver that extracts the principal name from `SecurityContext`. If you need to index by tenant, account ID, or another principal type, you can build a custom resolver using your version's API.

A custom resolver should return stable index name/value pairs:

~~~text
principalName -> alice@example.test
tenantId      -> tenant-42
accountId     -> 78123
~~~

Do not put sensitive or unstable data into index values. Avoid display names because users can rename themselves; prefer immutable IDs. If a principal name can change, update old and new indexes consistently.

Decisions to lock down:

- Is the principal name case-sensitive?
- Is Unicode or whitespace normalized?
- Is tenant part of the index key?
- Can a principal be renamed or reused after account deletion?
- Do multiple `Authentication` types extract the principal the same way?
- Are anonymous sessions indexed or not?

If multiple tenants can share the same username, indexing by username alone mixes sessions across tenants. Use a globally unique identifier, such as tenant ID combined with account ID, or separate indexes per query dimension.

## 6. Redis indexed repository

Spring Session Redis provides an indexed implementation to support queries by principal and other session indexes. Configuration and annotations enabling the repository depend on Spring Session version; you typically select the Redis indexed session repository configuration rather than a non-indexed Redis repository.

Logically, a Redis indexed repository manages:

- Primary session data.
- Expiration metadata and auxiliary keys needed for lifecycle management.
- Indexes from principal name to session IDs.
- Auxiliary structures for finding sessions by index value.

Exact key names and data structures are implementation details; avoid hard-coding them in application code when repository APIs already expose queries. Across version upgrades, internal structures can change.

### 6.1. Redis index overhead

Each principal can have a set of session IDs. Cost depends on:

- Number of principals with sessions.
- Average and maximum sessions per principal.
- Length of principal/index values and session IDs.
- Redis data types used to store the index.
- Number of additional indexes beyond principal.
- Replication, persistence, and memory fragmentation.

An account with thousands of sessions can create a large index and expensive bulk deletions. A system with millions of principals—even with one session each—still creates a substantial number of keys/members.

Do not measure only primary session count. Measure index key counts, member counts, memory usage, and principal query/delete latency as well.

### 6.2. Redis keyspace notifications and expiration

Some cleanup/index/event capabilities of the Redis repository rely on keyspace notifications. When a session expires, notifications can help the repository or listener clean up indexes and emit events. However:

- Notifications must be enabled with the Redis configuration flags required by the implementation.
- Managed Redis services may restrict `CONFIG` or notification settings.
- Expiration events may arrive late relative to the deadline.
- Notifications should not be treated as a durable event stream.
- Listener disconnects or process restarts can miss events.

Therefore, do not treat keyspace notifications as the sole guarantee that indexes never become stale. Understand cleanup fallbacks and reconciliation capabilities for your repository version.

## 7. JDBC indexed repository

With JDBC, sessions are typically stored in a session table and an attributes table. The indexed repository can store the principal name in a dedicated column of the session table for principal queries.

The standard Spring Session JDBC schema normally has timestamp columns such as creation time, last access time, max inactive interval, and expiry time, plus principal name when using the indexed repository. The attributes table stores session attributes. Column names, data types, and indexes must match the schema script for the exact version.

Principal queries can leverage a database index on the principal name column. High-level SQL example:

~~~sql
SELECT PRIMARY_ID, SESSION_ID, EXPIRY_TIME
FROM SPRING_SESSION
WHERE PRINCIPAL_NAME = :principalName
  AND EXPIRY_TIME > :now;
~~~

This is an illustrative query, not a replacement for the SQL issued by the repository. The repository may join or also read the attributes table and apply additional expiration logic. Do not query internal tables directly from business code when repository APIs suffice.

### 7.1. JDBC index overhead

Database indexes speed up principal queries while increasing:

- On-disk index size.
- Insert/update/delete overhead.
- WAL/redo logs and replication traffic.
- I/O when cleanup deletes many rows.
- Lock contention when concurrent requests update sessions.
- Backup, restore, and migration duration.

Long principal names or indexing many columns grows index size. If queries always filter by tenant and principal, an appropriate composite index may outperform several single-column indexes, though always verify with actual query plans.

## 8. Index synchronization across the session lifecycle

The index must stay consistent with the primary session across transitions:

| Operation | Expected index update |
| --- | --- |
| Create unauthenticated session | May not have a principal index yet |
| Log in and save `SecurityContext` | Add session ID to the principal index |
| Update attributes without changing principal | Keep index mapping intact |
| Principal changes | Remove old mapping and add new mapping |
| Logout/delete | Remove session ID from index |
| Session expires | Remove or make stale index entries no longer return valid sessions |
| Revoke all sessions | Delete each session and update the index accordingly |

Not every repository updates the index at the exact same moment or within the same transaction. Redis may use multiple commands/structures; JDBC may use a transaction on the same database. Identify your implementation's consistency guarantees and test transitional windows.

## 9. Anonymous session becoming authenticated

A session may be created before login. After authentication, `SecurityContext` is added to the session and the principal index can be created on the corresponding save.

Tests should verify:

1. Create an anonymous session.
2. Confirm the session does not yet appear in the principal index if policy excludes anonymous sessions.
3. Perform login and save `SecurityContext`.
4. Look up by principal name.
5. Confirm the session ID is included in the results.
6. Change or clear `SecurityContext` per the logout flow.
7. Confirm the index updates according to contract.

If the index is extracted when the repository saves the session, `SecurityContext` changes must be persisted. Mutating the object in memory without saving is not enough to update the index.

## 10. Principal changes and stale indexes

A principal can change due to account rename, identity provider linking, tenant switch, or custom authentication. When the principal value changes, the repository must remove the old mapping and add the new mapping.

If you add the new index without removing the old index:

- Queries for the old principal return the migrated session.
- A revocation targeting the old principal can mistakenly delete the current session.
- The old index retains orphaned members and increases cleanup cost.

If you delete the old index before saving the new session and the write fails, the session may become unreachable under both principals. With JDBC, a single transaction can update more consistently; with multi-key Redis, understand atomicity and how the repository handles partial failures.

Do not allow concurrent principal renames without ordering rules or versioning. When needed, store an immutable principal ID in the primary index and treat username as a rebuildable secondary index.

## 11. Cleaning up expired sessions and secondary indexes

Cleanup must handle both primary sessions and auxiliary data. Deleting only the session record without removing the principal index leaves principal queries returning orphaned session IDs.

Conversely, deleting the index first while session deletion fails leaves an existing session unreachable via the index. This is a partial update that must be handled via transactions, atomic scripts, retries, or reconciliation depending on storage.

### 11.1. JDBC cleanup

The JDBC repository can provide a periodic cleanup task deleting expired sessions. Verify:

- The cleanup query uses the right expiry column and database index.
- Attribute rows are deleted via foreign-key cascade or the schema's corresponding cleanup step.
- The principal index updates as rows are deleted.
- Batch size does not create oversized transactions.
- Multiple nodes do not contend excessively when running cleanup simultaneously.
- Cleanup emits metrics and logs deleted row counts.

Do not issue direct `DELETE` statements against the session table while the repository manages its lifecycle unless your design accounts for attributes, indexes, events, and transactions. Deleting the parent table while skipping child tables creates orphan data.

### 11.2. Redis cleanup

Redis can expire primary session keys automatically via TTL. However, secondary indexes may have lifecycles distinct from the primary session key. Check:

- Are index members removed when a session expires or is deleted?
- Does cleanup depend on keyspace notifications or another task?
- Are there shadow/phantom keys preserving metadata for events?
- Do dropped notifications leave stale index members behind?
- Is there a mechanism to purge stale members during queries or reconciliation?

Do not assume Redis automatically removes members from every set/zset just because the primary session key expired. Check how your specific repository manages indexes and expiration.

## 12. Multi-instance cleanup execution

If every instance runs the cleanup task, the same session can be discovered by multiple workers. Cleanup tasks should be idempotent and use a work-distribution strategy:

- A single leader worker using a distributed lease.
- Partitioning by shard or key range.
- Multiple workers using conditional/atomic deletes where only the worker that actually deleted the record updates the corresponding metrics.
- JDBC using batch locking/skip locked if supported by the database.

`synchronized` locks or static variables only operate within a single JVM and do not prevent workers on other nodes from running concurrently.

Cleanup must avoid racing with requests extending a session. If a worker reads an old expiry and deletes after a request already updated a newer expiry, a valid session can be deleted. Use conditional deletes keyed on observed expiry/version, or transactions/atomic scripts, to prevent accidental deletion.

## 13. Auxiliary data overhead

Total session storage is not just attributes. You can estimate:

~~~text
Total storage
  = session records
  + serialized attributes
  + principal indexes
  + expiration metadata
  + secondary indexes
  + event/outbox records
  + storage overhead
~~~

Auxiliary overhead grows with session count, indexes per session, principal count, and how long stale data lingers. An index that looks logically small can still consume substantial RAM or disk due to key, object, allocator, page, and replication overhead.

Cost components:

| Component | Redis | JDBC |
| --- | --- | --- |
| Principal index | Keys and collection members | B-tree/index entries |
| Expiration metadata | TTL keys, shadow keys, or auxiliary structures | Expiry column and index |
| Session attributes | Serialized values/hashes | Attribute rows or payloads |
| Cleanup | Expire notifications, delete keys/members, scan/repair | Batch DELETE, cascade, vacuum/maintenance |
| Replication | Replication stream and replica memory | WAL/redo and replica apply |
| Backup/restore | RDB/AOF and dataset size | Database and index backups |

Do not compare cost by session count alone. Two systems with identical session counts but differing principal index cardinality, attribute sizes, and sessions per principal can have very different costs.

## 14. Index cardinality and principal distribution

Cardinality is the number of distinct indexed principal values. Measure together:

- Total sessions.
- Principals with at least one session.
- Average sessions per principal.
- P95/P99 session count per principal.
- Principal with the highest session count.
- Number of stale members in the index.

Skewed distributions can create hot keys or hot rows. A shared account used across many devices/kiosks can accumulate far more sessions than a typical user. Querying and revoking that principal will require many operations.

In multi-tenant systems, inspect distributions by tenant so one large tenant does not dominate indexes or cleanup. You can cap concurrent sessions per account/tenant to protect storage, provided the limit is enforced safely under concurrent logins.

## 15. Principal query cost

Lookups by principal typically involve two steps:

1. Retrieving the list of session IDs from the index.
2. Reading corresponding session records and filtering out expired/nonexistent sessions.

If a principal has thousands of sessions, fetching the ID list may be quick while loading all session attributes into memory remains expensive. Fetch only needed data if the API supports it, or query the index for IDs and process in batches.

When revoking many sessions:

- Bound batch size.
- Do not load full session attributes if you only need to delete.
- Treat already-gone IDs idempotently.
- Set timeouts and concurrency caps.
- Measure index query, session load, and delete durations separately.
- Avoid holding long transactions while calling external services.

Do not call `findByPrincipalName` and hold every session object in memory when a principal may own huge numbers of sessions. Process by page/batch if the repository provides a suitable API; otherwise, enforce business limits or design batched revocation jobs.

## 16. Write cost and write amplification

A single session save can trigger multiple writes:

- Writing or updating the session record.
- Writing modified attributes.
- Updating expiration TTL.
- Adding or removing index members.
- Updating auxiliary metadata.
- Writing outbox/event records if used.

That is write amplification: one business operation creates multiple storage operations. As request volume grows, index overhead can become a bottleneck even when session payloads are small.

Measure:

- Average Redis/SQL operations per session-backed request.
- Actual save-to-read ratio.
- Index add/remove counts.
- Session and index write durations.
- Transaction duration and lock waits.
- Redis command latency, CPU, and memory.
- Database write IOPS, WAL/redo, deadlocks, and index bloat.

Spring Session's save mode and flush mode can affect write counts. Do not alter them solely to reduce writes without checking session and index update semantics. A setting that cuts writes yet misses principal changes can cause security bugs or broken session lookups.

## 17. Session limits and handling concurrent logins

A common principal index use case is capping concurrent sessions. Naive flow:

1. Find sessions by principal.
2. If over the limit, delete the oldest session.
3. Allow creating the new session.

However, two concurrent logins can both read the same old list and both create new sessions, exceeding the limit. The index helps locate sessions but does not automatically lock the entire login flow.

If the cap is a hard requirement, add synchronization:

- Atomic counter/lock per principal.
- Database transaction with a row lock on the account.
- Compare-and-set/versioning.
- Spring Security's `SessionRegistry`/concurrent-session control properly wired to the repository.

Even with locks, handle crashes and lease timeouts. Never hold locks while sending emails or calling external services.

The principal index also does not guarantee "oldest session" ordering if the repository returns an unordered map. To pick the oldest session, compare creation/last-access timestamps from actual session data and handle ties/races.

## 18. Security and privacy of the index

The principal index can expose usernames/emails or link accounts to session IDs if storage is accessed without authorization. Ensure:

- Restrict Redis ACLs or database permissions strictly to required applications.
- Encrypt connections and protect credentials.
- Never log raw session IDs, cookies, or principal index keys.
- Never expose admin APIs querying the principal index without authorization.
- Isolate tenants cleanly.
- Consider using account IDs or HMAC/pseudonymous values for custom indexes where appropriate.
- Set retention and cleanup for stale indexes.

Hashing a principal does not automatically secure an index: unsalted hashes can be brute-forced against common username lists. If using HMAC, manage key rotation and lookup of old indexes during transition windows.

Never treat a session ID appearing in the principal index as proof the user is currently signed in. Always verify the session record and account status per policy.

## 19. Principal changes, account deletion, and tenant migration

When an account is deleted or migrated across tenants, handle:

- Existing sessions for the old principal.
- Indexes under the old principal.
- Indexes under the new principal on rename.
- Session registries or concurrent-session state.
- Audit records and outbox events.

Do not merely rename a username in the account database and expect the session index to update automatically. Session attributes and indexes may still retain the old principal until the session is saved or expires.

A safe strategy:

1. Lock or bump the account's security version to block old sessions.
2. Locate sessions using the old index.
3. Delete/revoke in batches.
4. Clean auxiliary indexes and metadata.
5. Update principal/tenant mappings.
6. Verify no valid sessions remain under the old principal.
7. Record audit logs and metrics on revoked session counts.

If deleting many sessions takes noticeable time, keep the account blocked from logging in while revocation completes, per business policy.

## 20. Measurement and alerting

Track both correctness and cost:

| Metric | Meaning |
| --- | --- |
| sessions.active | Number of sessions considered valid by the repository |
| sessions.principals.indexed | Number of indexed principals |
| sessions.index.members | Total session IDs in the principal index |
| sessions.index.stale_members | Members pointing to sessions that no longer exist |
| sessions.lookup.by_principal.latency | Principal query latency |
| sessions.lookup.by_principal.result_size | Sessions returned per principal |
| sessions.cleanup.deleted | Number of sessions cleaned up |
| sessions.cleanup.index_members_removed | Number of index members cleaned up |
| sessions.cleanup.lag | Delay from expiration to physical cleanup |
| sessions.index.update.errors | Principal index update errors |
| sessions.storage.bytes | Size of sessions and auxiliary data |
| sessions.write.operations | Storage operations per save |

Never use principal name or session ID as metric labels because cardinality is extremely high and data may be sensitive. Use repository type, operation, node, tenant tier, or bounded buckets.

Alerts should include:

- Index members growing faster than active sessions.
- Stale member ratio exceeding threshold.
- Principal lookup p95/p99 climbing.
- Prolonged cleanup lag.
- Sessions per principal exceeding limits.
- Redis memory or database index size approaching capacity.
- Index update errors rising after a deployment.

## 21. Testing the principal index

Test suites should verify the index across the lifecycle:

1. Create an anonymous session and confirm no principal index exists yet if policy skips indexing anonymous sessions.
2. Add `SecurityContext`/authentication and save the session.
3. Look up by principal and confirm the exact session ID.
4. Create multiple sessions for the same principal and confirm all are returned.
5. Create a session for a different principal and confirm no cross-talk.
6. Change principal or tenant under a custom resolver and confirm the old index entry is removed.
7. Delete the session and confirm the index no longer returns that ID.
8. Let the session expire and confirm queries do not return expired sessions as valid.
9. Run cleanup and confirm stale metadata is removed per guarantees.
10. Simulate failures between session and index updates; verify retry/reconciliation.

Tests must use real repository implementations when verifying Redis/JDBC indexing. Mocks can test service logic but cannot prove index structures, cleanup, or transactions.

## 22. Testing race conditions and load

Key scenarios:

- Two requests concurrently saving a session and updating the principal index.
- A session-extending request running concurrently with cleanup.
- Logout/delete running concurrently with principal lookup.
- Two concurrent logins for the same principal under a session limit.
- Principal rename while an older request is saving.
- Node A deleting a session while Node B still holds stale cache/index state.
- Delayed expiration notifications or temporarily disconnected listeners.

Use barriers/latches to control test ordering rather than relying on arbitrary sleeps. After each race, verify invariants:

- No index points to invalid sessions once cleanup completes.
- Newly extended sessions are never mistakenly deleted.
- A session belongs only to the principal index matching its saved snapshot.
- Revoked sessions are never treated as authenticated merely because an index member lingers.
- Cleanup consumers tolerate duplicate events.

Benchmarks should test varied distributions: many principals with few sessions, few principals with many sessions, hot principals, small/large attributes, single/multiple indexes. Measure p50/p95/p99, throughput, CPU, memory, disk, Redis command counts, and database query plans.

## 23. Common design mistakes

- **Assuming every repository supports principal lookup:** requires an implementation of `FindByIndexNameSessionRepository`.
- **Using the principal index as an authorization source:** the index is auxiliary data and can be stale.
- **Indexing username without tenant:** can mix sessions across tenants.
- **Failing to update the index when `SecurityContext` is saved:** login succeeds, yet principal queries cannot find the session.
- **Renaming a principal without removing old mappings:** old index retains wrong session IDs.
- **Deleting only the session record:** index members or attributes may remain behind.
- **Assuming Redis automatically cleans all auxiliary members:** primary key TTL does not guarantee other index structures clean themselves.
- **Multi-node cleanup without atomicity:** can emit duplicate events or delete a just-extended session.
- **Loading all sessions of a large principal into memory:** spikes heap and latency.
- **Not bounding session counts:** a hot principal can create massive indexes and revocation workloads.
- **Not measuring write amplification:** index updates raise per-request cost while dashboards only watch session payloads.
- **Logging principals/session IDs:** leaks data and creates high cardinality.

## 24. Operational checklist

- [ ] Actual repository supports principal lookup and is configured properly.
- [ ] Index resolver extracts the principal from the right `Authentication`/`SecurityContext`.
- [ ] Principal key is stable, normalized, and tenant-scoped when required.
- [ ] Anonymous/authenticated sessions are indexed under an explicit policy.
- [ ] Session create/save/delete/expire update the index consistently per guarantees.
- [ ] Cleanup covers primary sessions, attributes, principal indexes, and auxiliary metadata.
- [ ] Cleanup is safe when multiple nodes run concurrently.
- [ ] Refreshing requests cannot be deleted by cleanup based on an old expiry.
- [ ] Retry/reconciliation exists when index updates fail.
- [ ] Principal queries are bounded/batched for accounts with many sessions.
- [ ] Concurrent session limit policy is enforced safely if required.
- [ ] Cardinality, stale members, cleanup lag, and write amplification are measured.
- [ ] Alerts exist for lookup latency, index growth, and cleanup failures.
- [ ] Redis ACLs/database permissions restrict access to indexes.
- [ ] Session IDs, cookies, or principal index keys are never logged.

## 25. Knowledge self-check

You have mastered this lesson if you can answer:

- What capability does `FindByIndexNameSessionRepository` add over `SessionRepository`?
- In which query is `PRINCIPAL_NAME_INDEX_NAME` used?
- Where does `PrincipalNameIndexResolver` extract the principal from in Spring Security applications?
- Why is the principal index auxiliary data rather than an authentication source?
- How do Redis indexed repository and JDBC indexed repository differ in index overhead?
- Why must cleanup handle sessions, attributes, and indexes together?
- What race can happen between a refreshing request and cleanup?
- Why do usernames need tenant scoping or immutable IDs in multi-tenant systems?
- How does write amplification affect latency and capacity?
- Which metrics help detect stale indexes and auxiliary data growth?

The principal index enables user-based session lookups without scanning the entire store, though every index adds storage, write, and cleanup overhead. Treat the index as auxiliary data that can become stale, keep principal keys stable and tenant-scoped, synchronize the index with the session lifecycle, and design cleanup to be safe against refresh/delete races. Measure not just session counts, but also cardinality, stale members, lookup latency, cleanup lag, and write amplification to understand the true cost of auxiliary data as the system grows.
