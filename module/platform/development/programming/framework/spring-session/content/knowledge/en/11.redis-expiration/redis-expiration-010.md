# Checking Stale Index Data and Reconciliation Strategies

Spring Session can store session state in Redis and maintain indexes to look up sessions by principal, such as the logged-in username. These indexes let applications look up sessions quickly without scanning all data. However, Redis expiration and Pub/Sub keyspace notifications work asynchronously. If expiration notifications are disabled, subscribers disconnect, ACLs reject commands, or cleanup is interrupted, an index may still reference a session that has already expired or been deleted.

Index reconciliation is the process of finding and repairing references that no longer reflect current session state. With Spring Session, the session data in the repository is the primary source of truth; the index is an auxiliary lookup structure. Therefore, distinguish stale index references from valid sessions, repair only the broken entries, and rate-limit maintenance work while the system serves users.

## 1. What Role Do Redis Indexes Play?

`RedisIndexedSessionRepository` stores sessions in Redis and supports `FindByIndexNameSessionRepository`. Applications can look up sessions by an index, most commonly principal name. For example, when inspecting a user's login sessions, the application queries the principal index rather than scanning every session.

Conceptually, the data has two parts:

- **Session record:** holds ID, access times, inactive interval, and session attributes.
- **Index entry:** maps an index value, such as principal name, to one or more session IDs.

```mermaid
flowchart LR
    P[Principal: linh] --> I[(Principal index)]
    I --> S1[Session ID A]
    I --> S2[Session ID B]
    S1 --> R1[(Session record A)]
    S2 --> R2[(Session record B)]
```

One principal can have multiple sessions because a user logs in from multiple browsers or devices. The index helps locate related IDs; the repository must still verify whether each ID has a valid session.

Key names and how indexes are represented in Redis are Spring Session implementation details. They can change across namespaces, configurations, and library versions. Do not write maintenance tools based on guessed key names or assume every application uses the `spring:session` namespace.

## 2. Forms of Out-of-Sync Index Data

### 2.1. Index Still Holds an Expired Session's ID

This is commonly called a *stale index entry* or orphaned reference. The index set still contains the session ID, yet `findById(id)` no longer finds a valid session.

Example:

| Principal index | Session repository | Result |
|---|---|---|
| `linh` contains `A`, `B` | `A` exists, `B` expired | `B` is a stale reference |

Causes can include missed expiration notifications, stopped listeners, incorrect keyspace notification configuration, or incomplete auxiliary cleanup.

### 2.2. Valid Session Missing an Index Entry

The session record still exists and has a valid principal, yet the index does not contain that session ID. When the application looks up sessions by principal, the session may fail to appear even though the user is still logged in.

Possible causes include index write errors, interrupted session updates, changes in how the application resolves principals, or a manual Redis operation accidentally removing the member.

### 2.3. Session Changes Principal While Old Index Remains

If the attribute used as the principal index changes during a session's lifecycle, the old index must be removed and the new index updated. If the update does not finish, an ID may linger under the old principal or be missing under the new one.

Applications must use the exact same principal resolution rule across all instances and versions. Do not build custom index logic by reading an arbitrary attribute if the repository uses a different `IndexResolver`.

### 2.4. Auxiliary Index Outlives the Session

The main session key may expire on time per its TTL while an auxiliary key or member in an index set lingers. This does not necessarily mean the session is still valid. Some auxiliary structures have their own lifecycle and cleanup mechanism; clearly identify whether the object you are observing is a session record, an expiration key, or an index entry.

### 2.5. Unusual Growth in Index Size

If stale references are not removed, index sets can grow steadily even when active session counts do not increase proportionally. As a result, principal queries consume extra memory and time, set scans take longer, and cleanup work places heavier load on Redis.

## 3. Why Might Expiration Events Fail to Clean Up Indexes?

Redis TTL governs when a key becomes eligible for expiration. Keyspace notifications are Pub/Sub messages emitted when Redis actually processes expiration and deletes the key. These two moments do not necessarily coincide.

Spring Session Redis uses notifications to detect lifecycle changes needing handling. However, Pub/Sub is not a durable queue: if a subscriber disconnects at the moment an event is emitted, that event is not retained for the subscriber to read after reconnecting.

Common causes include:

- `notify-keyspace-events` lacks the flags required for the events the repository listens to.
- Managed Redis blocks `CONFIG` commands; the application uses `ConfigureRedisAction.NO_OP`, yet operators have not enabled notifications on the service side.
- ACLs allow key reads/writes, but do not allow subscribing to expiration channels.
- Redis failover, reconnect, or endpoint changes interrupt the subscriber.
- A maintenance process or external script deletes keys/sessions/indexes directly.
- Instances use different namespaces, databases, or repository configurations.
- Principal resolution logic is inconsistent across application versions.

Missed notifications can prevent event publishing and auxiliary cleanup from running. Even so, an expired session must still be treated as invalid when queried through the repository; never treat an index entry as proof that the user is still logged in.

## 4. Verifying Whether an Index Entry Is Truly Stale

Do not delete an ID merely because an index query returned an unusual result. Reconciliation must verify at least three facts:

1. Does the session ID still exist in the repository?
2. If the session exists, is it still within its valid lifetime?
3. Does the session's current principal or index value match the index holding that ID?

With the repository API, you can check a session by ID:

```java
Session session = sessionRepository.findById(sessionId);
if (session == null) {
    // Repository found no valid session at inspection time.
}
```

And query sessions by principal using the standard API:

```java
Map<String, ? extends Session> sessions =
    indexedSessionRepository.findByIndexNameAndIndexValue(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName
    );
```

This example assumes the application injected a `FindByIndexNameSessionRepository` compatible with the active Redis repository. `findById` checks session state via the repository; `findByIndexNameAndIndexValue` queries by index. This public API does not necessarily expose every raw member sitting in a Redis index set, because the repository may already filter out or ignore invalid references.

If you need to inspect raw members of an index set, maintenance tooling must read the exact Redis schema of the running Spring Session version. Do not assume the result of `findByIndexNameAndIndexValue` represents the complete raw list of IDs still sitting in Redis.

## 5. Multi-Layered Reconciliation Strategy

A resilient design usually combines event-driven handling, query-time checks, and periodic reconciliation jobs.

| Strategy | How it works | Best suited when |
|---|---|---|
| Event-driven cleanup | Spring Session handles keyspace notifications as received | Day-to-day operation, low latency |
| Lazy cleanup | On index query, checks sessions and ignores or prunes invalid references per repository logic | Stale entries can be handled when accessed |
| Periodic reconciliation | Scheduled job checks in batches and fixes stale references | Guarding against missed notifications |
| Full audit/rebuild | Controlled scan of session data and indexes to compare or rebuild indexes | Major incidents, migrations, or suspected widespread drift |

Event-driven cleanup reacts quickly, but depends on notifications. Lazy cleanup reduces the impact of stale data on access, yet does not guarantee rarely accessed indexes get cleaned up. Periodic reconciliation serves as an extra repair layer; full audits should run on a planned schedule because they can generate heavy load.

## 6. Designing a Periodic Reconciliation Job

### 6.1. Define Scope and Per-Run Limits

Do not scan all of Redis in a single request or an unbounded run. The job should be configured with:

- Allowed namespace and index types to inspect.
- Maximum index keys or members per batch.
- Maximum execution time and read rate limit.
- Retry count, backoff, and checkpoint resumption.
- Low-traffic execution window or schedule tuned to data growth rate.
- Lock/lease mechanism or work partitioning so multiple instances do not all scan everything.

For large datasets, split work into small batches. Save a checkpoint after each batch so if the job stops mid-run it can resume without starting over from scratch.

### 6.2. Scanning Redis Safely

If you must inspect raw keys, use `SCAN` instead of `KEYS` in production. `KEYS` can block Redis while scanning a large keyspace. `SCAN` returns paginated results and may emit duplicate keys; tools must tolerate duplicates and process idempotently.

If an index is a large Redis Set, use `SSCAN` to read members in batches instead of fetching the whole set with `SMEMBERS`. Always bound the number of members processed per turn and watch Redis latency.

Example diagnostic commands in a controlled environment:

```text
SCAN 0 MATCH <namespace>:index:* COUNT 500
SSCAN <index-key> 0 COUNT 200
```

`<namespace>:index:*` and `<index-key>` are placeholders. Determine actual key names from your configuration and the exact version's documentation/schema; never copy them verbatim into production commands without verification.

### 6.3. Classifying Each Member

For each session ID read from an index:

1. Look up the session via the repository or an equivalent verified check for the implementation.
2. If no valid session is found, mark the member as a stale candidate.
3. If the session is still valid, determine the current principal/index value using the exact same rule the application uses for indexing.
4. If the principal matches, keep the member.
5. If the principal differs, record the mismatch and schedule fixing the old/new index using a version-compatible mechanism.
6. Emit batch metrics and summaries, avoiding logging raw session IDs or sensitive principals in plaintext.

Never use an index read to conclude a session is valid. Only the repository can verify a session's state and expiration.

### 6.4. Removing Stale References Safely

Once an ID is confirmed to have no valid session, remove only that exact member from that exact index set. Never delete the entire index for the principal because the principal may still have other active sessions.

Watch out for a race condition: a session can be created or updated while the job is checking it. Before removing a member, re-check the session right before modifying. For maintenance tools operating directly on Redis, use a Lua script or transaction to coordinate checking and removal per the verified schema. If atomic execution cannot be guaranteed, run in dry-run mode first, keep batches small, and re-run the check immediately before editing.

Never delete the session record simply because the index entry was stale. The session record might have been refreshed during an update or the index might be in the middle of being rebuilt. The goal of this operation is to repair the index relationship, not revoke a valid session.

### 6.5. Recovering Missing Indexes

If a session is still valid yet lacks an index entry, the job must determine the current principal using the exact `IndexResolver` or indexing rule used by the repository. It can then restore the index relationship through a supported API or a maintenance adapter tested against that specific version's schema.

Never guess the principal from a request username or an arbitrary attribute. Spring Security may store principal details inside `SecurityContext`, and `PrincipalNameIndexResolver` has its own rules for resolving the value. Using the wrong source creates indexes incompatible with application queries.

For widespread drift, consider building a new index in a temporary namespace, comparing results, and switching over in a controlled fashion. Replacing indexes live while traffic is actively writing sessions can drop updates; coordinate with write traffic, use change synchronization, or run during a maintenance window.

## 7. Pseudocode for One Reconciliation Pass

The following example illustrates the algorithm, not a direct API of `RedisIndexedSessionRepository`. Raw index reads and member repairs must be implemented in a separate adapter suited to the schema of your running version.

```java
for (IndexBatch batch : indexScanner.nextBatches()) {
    for (IndexEntry entry : batch.entries()) {
        Session session = sessionRepository.findById(entry.sessionId());

        if (session == null) {
            // Re-read right before editing to reduce races with new sessions.
            Session rechecked = sessionRepository.findById(entry.sessionId());
            if (rechecked == null) {
                indexMaintenance.removeMember(
                    entry.indexKey(), entry.sessionId()
                );
                metrics.increment("session.index.stale.removed");
            }
            continue;
        }

        String actualPrincipal = principalResolver.resolve(session);
        if (!entry.principal().equals(actualPrincipal)) {
            indexMaintenance.repairMembership(entry, actualPrincipal);
            metrics.increment("session.index.mismatch.repaired");
        }
    }
}
```

`indexScanner`, `indexMaintenance`, and `principalResolver` are abstractions built by the application or operations tooling. Those classes are not provided out of the box by Spring Session. In a real implementation, membership repairs must re-verify the session and follow the schema, serializer, namespace, and indexing rules of the running version.

## 8. Handling Race Conditions and Multiple Instances

Reconciliation running in a multi-instance system must account for concurrent session changes:

- A user may log in while the job is scanning the principal index.
- A request may renew the session or change the principal attribute.
- An instance may process logout while the job is inspecting the session.
- Multiple workers may spot the same stale entry and attempt to delete it simultaneously.

Principles to reduce risk:

1. **Idempotency:** re-running the same batch does not corrupt already-valid data.
2. **Targeted member removal:** remove only the session ID verified as stale; never delete the entire principal index.
3. **Recheck:** re-read state immediately before applying repairs.
4. **Clear ownership:** only one worker/leader or partitioned workers handle a given index region at a time.
5. **Load limiting:** use batching, backoff, and circuit breakers when Redis latency rises or errors occur.
6. **Avoid long locks:** avoid holding a distributed lock across a large scan; use short leases and checkpoints.

If using a distributed lock, the lock only coordinates maintenance work. It does not replace session verification and does not make Redis operations an atomic transaction. The design must stay safe if a worker crashes mid-run or a lease expires.

## 9. Observing and Measuring Index Quality

Reconciliation is only effective when metrics reveal trends. Track:

| Metric | Meaning |
|---|---|
| Index entries checked | Workload processed within a window |
| Stale entries detected | Observed degree of drift |
| Entries removed or repaired | Reconciliation output |
| Valid sessions missing an index | Sign of write failures or wrong resolver |
| Processing time per batch | Operational impact and growth trend |
| Redis command latency | Impact of the job on the data store |
| Pub/Sub reconnects and listener errors | Risk of missed expiration events |
| ACL/NOPERM errors | Insufficient command, key pattern, or channel pattern permissions |

You can compute the stale ratio against checked entries to compare over time. Do not judge solely by total index entry count because a single principal can legitimately have many logged-in devices. Set alert thresholds based on baselines and normal system churn.

Logs should record batch ID, namespace, checked count, stale count, and execution duration. Avoid logging full session IDs, access tokens, usernames, or principal names unless necessary; use hashes or controlled correlation IDs.

## 10. Dry-Run, Audit, and Repair Workflow

A reconciliation job should support at least two modes:

- **Dry-run:** read-only pass reporting likely stale or principal-mismatched members; writes nothing to Redis.
- **Apply:** performs repairs once drift thresholds, namespace, batch size, and operational permissions are confirmed.

An operational workflow can include:

1. Confirm notifications and subscribers are healthy; if broken, fix the root cause first.
2. Select a namespace and a small index subset for a dry-run.
3. Compare found sessions against index members and sample mismatches.
4. Confirm principal logic and Spring Session version schema.
5. Run apply with small batches, rate limiting, and Redis latency monitoring.
6. Re-run dry-run to confirm stale counts dropped and no new errors appeared.
7. Save an audit record of counts and outcomes; never store raw session IDs or sensitive data.

Never run `FLUSHDB`, `FLUSHALL`, wildcard key deletions, or bulk index-set deletions to clear stale entries. Those actions can wipe valid user sessions and disrupt other applications sharing Redis.

## 11. Testing the Reconciliation Strategy

Tests should cover both data drift and concurrent mutations:

| Case | How to construct | Expected outcome |
|---|---|---|
| Orphaned ID in index | Create a test index entry without a session record | Dry-run detects it; apply removes only that member |
| Expired session | Create a session with a short TTL and wait for Redis expiration | Session is no longer treated as valid; index is cleaned up per mechanism |
| Valid session | Create a session with a principal and active TTL | Job preserves the index member |
| Missing index | Create a valid session without index membership in test environment | Job detects and restores it using the right resolver |
| Principal changed | Update principal/index value in test | Old index is removed, new index is established |
| Notifications disabled | Disable events in test Redis | Job catches stale entries even though no events arrive |
| Subscriber reconnect | Drop and restore Pub/Sub connection | Listener reconnects; periodic job catches missed entries |
| Concurrent request | Update or log out while the job is scanning | Job does not remove valid sessions or new indexes |
| Repeated job run | Re-run the same batch | Idempotent result, no unintended side effects |
| Multiple workers | Assign two workers the same partition in test | Lock/partition prevents conflicting work or operations stay safe |

Use real Redis in integration tests, such as a containerized test environment, because mock repositories do not reproduce TTL, Pub/Sub, set membership, or reconnects.

## 12. Common Issues

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Index contains many missing IDs | Notifications disabled/missed or cleanup interrupted | Check keyspace notifications and run batched reconciliation |
| User has a session but disappears in principal lookups | Missing index or inconsistent principal resolver | Check `IndexResolver`, session updates, and rebuild mechanism |
| Job deletes active sessions too | Treating index entry as source of truth or skipping recheck | Remove only verified stale members; never delete the session record |
| Redis latency spikes during job | Full key/set scan or overly large batches | Use `SCAN`/`SSCAN`, shrink batch size, and rate-limit |
| Index drifts again right after repair | Job and session writes run concurrently without synchronization rules | Make operations idempotent, recheck, and coordinate workers |
| Only specific principals fail | Principal encoding or index key mapping differs from expected | Check resolver, serializer, and namespace |
| Reconciliation misses raw members | Using only the query API that already filters stale entries | Use a raw-index reader adapter aligned to the verified version schema |
| Multiple instances run the job simultaneously | Missing lock or work partitioning | Use explicit leader/lease or partitioning |

## 13. Implementation Principles

- Treat valid session records in the repository as the primary source of truth; indexes are lookup structures only.
- Distinguish stale members, missing members, wrong principals, and lingering auxiliary keys.
- Use keyspace notifications for day-to-day cleanup, backed by periodic reconciliation as a safety net.
- Use `findById` and public index APIs to verify sessions; only read/edit raw keys via an adapter tied to a specific version schema.
- Use `SCAN` and `SSCAN`, small batches, checkpoints, and rate limits for large datasets.
- Recheck right before deleting, remove only the exact session ID from the exact index, and never delete active sessions.
- Use the exact same `IndexResolver` and principal mapping as the application.
- Coordinate jobs across instances; ensure idempotency and safety if a worker stops mid-run.
- Include dry-run, metrics, audits, and tests against real Redis before applying in production.
- Never use Pub/Sub events as the sole source for auditing or business logic requiring durable guarantees.

Redis indexes help Spring Session find sessions by principal quickly, yet they are not the final authority for authentication. Proper reconciliation requires checking session state in the repository, understanding how notifications and indexes behave in the deployed version, and repairing references in controlled batches. Combining event-driven cleanup with periodic checks, observability, and a dry-run/apply workflow keeps index data consistent without disrupting active sessions.
