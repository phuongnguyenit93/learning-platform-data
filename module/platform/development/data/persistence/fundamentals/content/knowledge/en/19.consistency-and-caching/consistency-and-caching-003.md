# Reading from the Source After Writes and Requiring Freshly Updated Data

A user updates their profile name, receives a **“Saved successfully”** notification, yet upon refreshing the page immediately sees the old name. This bug can happen even when the `UPDATE` ran properly, the transaction executed `COMMIT`, and the primary database lost no data. The cause usually lies in the **read path**: the subsequent request was routed to a lagging read replica or a cache still holding the pre-write version.

In systems with multiple replicas and storage layers, a business requirement often needs a **read-your-writes** guarantee: after a write is confirmed, the same user or session can read at least the state reflecting their own change, unless a newer change has superseded it. This lesson belongs to the **Consistency and Caching** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, where learners design Java persistence from schemas, queries, and indexes through transactions, isolation, connection-failure handling, backups, and performance tuning. Examples use **PostgreSQL, JDBC, Spring, and the cache-aside pattern**; exact details of LSNs, replication, and routing depend on the DBMS, drivers, and actual deployment infrastructure.

## 1. Learning Objectives

After this lesson, learners can:

- Accurately explain **read-your-writes**, distinguishing it from eventual consistency, monotonic reads, and linearizability.
- Explain why a successful `COMMIT` on primary does not guarantee read requests via replicas or caches immediately see the change.
- Design post-write read paths using **primary reads**, **primary affinity**, **consistency tokens/replication watermarks**, or **bounded replica catch-up waits**.
- Distinguish state **within a transaction**, **after COMMIT**, **inside a persistence context**, and **across data copies**.
- Coordinate cache invalidation, TTL, and versioning to prevent stale data from reloading after cache deletion.
- Write Java/JDBC code and organize transactions/routing in Spring under an explicit consistency contract.
- Test lagging replicas, stale caches, two concurrent requests, ambiguous commit outcomes, and failover.

## 2. What Exactly Does “Seeing Freshly Updated Data” Mean?

Suppose user U modifies a record:

~~~text
t0  GET profile            --> name = "An"
t1  PUT profile            --> name = "Bình"
t2  Server returns 200 OK  --> transaction COMMITted
t3  GET profile by U       --> must see "Bình" or a newer version
~~~

What the user expects at **t3** is an example of **read-your-writes (RYW)**. This guarantee governs **the observation order of a single user/session**, and does not automatically require everyone globally to see the change at the exact same instant.

Separate these concepts:

| Guarantee | Question Answered | Example |
| --- | --- | --- |
| **Eventual consistency** | Without new writes, do copies converge after some time? | Replica catches up with primary later |
| **Read-your-writes** | After I complete a write, does my next read see the change? | Save profile then view it again |
| **Monotonic reads** | Do my subsequent reads avoid reverting to versions older than previously read? | Page A sees version 8; page B does not go back to version 6 |
| **Monotonic writes** | Are writes from the same session applied in the required order? | Change address then confirm the new address |
| **Linearizability** | Does every operation appear to occur atomically at a point between invocation and return, respecting global real-time order? | Any read after a completed write must fit global order |

RYW and monotonic reads are **session guarantees** commonly used to build consistent experiences on distributed systems. A system can provide RYW to the writer while allowing other users to temporarily read older data from replicas.

**RYW does not promise the value always equals what you just submitted.** If user U writes version 8 and someone else validly writes version 9 before U's `GET`, reading version 9 can be completely valid: it already includes a newer state. To protect editing intent under contention, you also need **optimistic locking, version checks, or merge rules**, not just changing where reads go.

## 3. The Problem When Primary, Replicas, and Cache Exist

Common architecture:

~~~text
                    Java API
                       |
          +------------+------------+
          |                         |
      Write path                Read path
          |                         |
          v                         v
       Primary ----------------> Read replica
          |       replication       |
          |         with lag        |
          +-----> Cache <-----------+
                 (may hold an
                  older copy)
~~~

A failing execution timeline:

~~~text
Time           Primary              Replica                 Cache
t0             name = "An"          name = "An"             "An"
t1  UPDATE     name = "Bình"        name = "An"             "An"
t2  COMMIT     confirmed            lagging                 "An"
t3  GET        not read             may return "An"         may return "An"
t4             ...                  replays change          cache may still be stale
t5             name = "Bình"        name = "Bình"           not guaranteed updated
~~~

**Two different lags** are present:

1. **Replication lag:** the standby/replica has not yet received, flushed, or replayed enough changes from primary.
2. **Cache staleness:** the cached entry has not been deleted or updated; even once the replica catches up, the cache can still return the old value.

There is also **application-tier lag**: projections updated via message brokers, search indexes, other services, or old persistence contexts can also delay visibility. You must trace the actual read path rather than assuming every `GET` queries the primary database.

## 4. Reading in the Same Transaction vs. Reading After COMMIT

Within a PostgreSQL transaction, the transaction normally sees **its own changes** across subsequent statements, even though other transactions cannot yet see those changes:

~~~sql
BEGIN;

UPDATE customer_profiles
SET display_name = 'Bình'
WHERE tenant_id = 10 AND customer_id = 501;

SELECT display_name
FROM customer_profiles
WHERE tenant_id = 10 AND customer_id = 501;
-- Normally sees "Bình" within the same transaction.

COMMIT;
~~~

Compare this with:

~~~text
Request #1:
  BEGIN on primary
  UPDATE profile
  COMMIT
  return HTTP 200

Request #2:
  GET on replica or cache
  may see stale data
~~~

Inside a transaction, the database tracks that transaction's own writes. After `COMMIT`, a new request may be routed to a different data source. **Transaction boundaries do not automatically create session affinity across HTTP requests.**

Another distinction: **flush is not commit**. With JPA/Hibernate, calling `entityManager.flush()` may send an `UPDATE` to the DB, yet the transaction can still roll back. Do not route a user to a replica and treat data as confirmed merely because flush succeeded.

### 4.1. Reading Primary Can Still Fail to Be Latest Under Some Conditions

Reading from primary **after COMMIT succeeds**, in a new read transaction via a clean access path, is usually the simplest way to observe confirmed writes. Yet exceptions must be distinguished:

- A **`REPEATABLE READ`** transaction that established its snapshot **before** the other transaction committed can continue seeing older data, even when connected to the same primary.
- A JPA persistence context already managing an old entity can return the in-memory instance rather than reloading from DB.
- A cache/ORM/query-result cache or proxy can still serve previously stored data.
- Another transaction may already have written an even newer version.

Therefore, the accurate statement is not “primary is always fresh,” but **reading from primary via a path that does not reuse stale state, after the write transaction has committed, with an appropriate snapshot**.

## 5. Consistency Contracts Should Be Designed per Use Case

Not every screen needs the same consistency level:

| Use Case | Typical Requirement | Reasonable Read Path |
| --- | --- | --- |
| Save profile then view it | Must see own changes | Primary right after write or token/fence on replica |
| Add item to cart then open cart | Must not “lose” just-added item | Session RYW, primary, or confirmed session store |
| Pay then check order status | Cannot report unpaid just due to replica lag | Primary for critical results or status API with consistency contract |
| Multi-day analytics dashboard | Can tolerate minutes of lag | Replica, cache, or projection with clear freshness SLA |
| Public article listing | Short delay acceptable | Cache/replica with appropriate TTL and invalidation |
| Account permissions & admin roles | Cannot arbitrarily use stale permissions after revocation | Dedicated security-safe consistency and cache rules; often needs strong guarantees |

Start from **what the user or business needs**, then choose the technique. Do not blindly enforce RYW on every API if primary cost is too high; neither sacrifice correctness on a payment-confirmation screen to boost cache hit rates.

## 6. Simplest Approach: Read Primary After Writes

An easy-to-verify design:

1. Write to primary inside a transaction.
2. Return success only after `COMMIT` completes.
3. For related read requests right after the write, force the read path to primary.
4. After a defined termination condition, allow reading from replica/cache again.

Diagram:

~~~text
PUT profile --> Primary --> COMMIT --> 200 + version
                                      |
                                      v
GET profile right after write -----> Primary
                                      |
                                      v
                              sees version >= written
~~~

Pros: simple, easy to test, no replica wait. Trade-off: higher read load on primary and requires **correct routing** when the application uses multiple `DataSource`s.

### 6.1. Time-Bounded Primary Affinity

An application can keep a **“read primary after write”** mode for a short window:

~~~text
Session U just committed a change at t0
  |
  +-- read requests pinned with PRIMARY affinity
  +-- after affinity window expires, fall back to REPLICA
~~~

This is a **heuristic**, not proof that replicas have caught up. If replication lag exceeds the affinity window, subsequent reads can still see stale data. Thus only use time windows when the business accepts that risk or pairs them with freshness checks.

In multi-instance API deployments, storing an affinity flag **only in one instance's RAM** is lost if the next request hits another instance. Use a session token, shared session store, or server-verified route hint; never let clients arbitrarily dictate which database endpoint they are allowed to query.

## 7. JDBC: Write on Primary, Read Back in a New Transaction

Suppose the table is:

~~~sql
CREATE TABLE customer_profiles (
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    display_name TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, customer_id)
);
~~~

A repository with a **primary** `DataSource` separate from a **replica** `DataSource` can structure the write path as follows:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ProfileRepository {
    private final DataSource primary;
    private final DataSource replica;

    public ProfileRepository(DataSource primary, DataSource replica) {
        this.primary = primary;
        this.replica = replica;
    }

    public record Profile(long id, String name, long version) {}

    public Profile changeName(
            long tenantId, long customerId, String newName,
            long expectedVersion
    ) throws SQLException {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }

        try (Connection connection = primary.getConnection()) {
            connection.setAutoCommit(false);
            try {
                long newVersion;
                String sql = """
                    UPDATE customer_profiles
                    SET display_name = ?, version = version + 1
                    WHERE tenant_id = ? AND customer_id = ?
                      AND version = ?
                    RETURNING version
                    """;
                try (PreparedStatement st = connection.prepareStatement(sql)) {
                    st.setString(1, newName);
                    st.setLong(2, tenantId);
                    st.setLong(3, customerId);
                    st.setLong(4, expectedVersion);
                    try (ResultSet rs = st.executeQuery()) {
                        if (!rs.next()) {
                            throw new IllegalStateException(
                                    "Not found or version changed");
                        }
                        newVersion = rs.getLong(1);
                    }
                }

                connection.commit();
                return new Profile(customerId, newName, newVersion);
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    public Profile readFromPrimary(long tenantId, long customerId)
            throws SQLException {
        return read(primary, tenantId, customerId);
    }

    public Profile readFromReplica(long tenantId, long customerId)
            throws SQLException {
        return read(replica, tenantId, customerId);
    }

    private static Profile read(
            DataSource source, long tenantId, long customerId
    ) throws SQLException {
        String sql = """
            SELECT display_name, version
            FROM customer_profiles
            WHERE tenant_id = ? AND customer_id = ?
            """;
        try (Connection connection = source.getConnection();
             PreparedStatement st = connection.prepareStatement(sql)) {
            st.setLong(1, tenantId);
            st.setLong(2, customerId);
            try (ResultSet rs = st.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalStateException("Profile not found");
                }
                return new Profile(
                        customerId, rs.getString(1), rs.getLong(2));
            }
        }
    }
}
~~~

This code illustrates **read and write paths** without an access-control layer: **`tenantId`/`customerId` must be authenticated and authorized on the server**. Tables and connections must be properly configured in real environments.

Key points to understand:

- **`changeName`** returns success only when **`connection.commit()`** succeeds per JDBC response. If the connection drops during commit, the caller still may not know whether the server committed.
- **`RETURNING version`** gives the version just updated inside the transaction, though a `RETURNING` value before `COMMIT` is not proof of commit.
- **`readFromPrimary`** runs a fresh `SELECT` on primary; this is the preferred read path when the recent writer needs RYW.
- **`readFromReplica`** may return a lower version due to replication lag. The code **does not yet** enforce replica waiting or watermarks; a router/service must pick the appropriate method.
- The **`version = expectedVersion`** condition prevents overwriting a concurrent update, but does not substitute for RYW on subsequent reads.

## 8. Using the Returned Version to Detect Stale Reads

When each record has a **monotonically increasing version** updated in the same transaction, the write response can return:

~~~text
PUT /profiles/501
  --> 200 OK
  --> {"id": 501, "version": 8}

GET /profiles/501?minVersion=8
  --> must only return data with version >= 8
      (if not present yet, route to primary or indicate waiting)
~~~

On the server, **`minVersion` is a minimum freshness requirement**, not data to be trusted unconditionally. The server must bind it to the user, tenant, record, and proper data source; this parameter must never bypass authorization checks.

A read flow:

~~~text
Client sends minVersion=8
         |
         v
Read replica --> version 6?
         |
         +-- Yes --> read primary, or bounded wait
         |
         +-- No (version >= 8) --> return result
~~~

This is a simple **version gate** technique for a single record. Limitations:

- A record's local version **is not enough** to guarantee a consistent view across multiple rows/tables.
- If a record was deleted, merely checking “not found” cannot distinguish not-yet-replicated from legitimately deleted; tombstones, event/version tracking, or authoritative reads are needed depending on contract.
- If versions can reset due to restore, key change, or migration, a **generation/epoch** or data-source identifier is needed to avoid invalid comparisons.
- If multiple actors edit concurrently, a higher version may hold someone else's changes; the UI must decide whether to surface conflicts.

Version gating is especially useful when the client already holds the new version from an update result and must prevent caches or replicas from returning an older copy.

## 9. Waiting for Replica Catch-Up via WAL/LSN in PostgreSQL

With **physical streaming replication**, PostgreSQL tracks WAL positions representing generated, written, flushed, or replayed data. A stronger idea than time windows is using a **replication watermark**:

1. The write transaction on primary **COMMITs successfully**.
2. Capture an **LSN fence** on primary after `COMMIT`, such as the WAL flush position at that time.
3. Before reading on a standby, verify whether the standby has **replayed at least up to the LSN fence**.
4. If caught up, read from standby; if not, wait with a deadline or read primary.

In a pure PostgreSQL flow, after `COMMIT`, you can query:

~~~sql
-- Run on PRIMARY after the write transaction has COMMITted successfully:
SELECT pg_current_wal_flush_lsn();
~~~

This function returns the WAL position locally flushed on primary at the time of call. **Capturing after COMMIT** is critical: a position captured before sending `COMMIT` might not include the transaction's commit record. A fence captured after commit may include WAL from other transactions, making it a **conservative bound**: the standby waits slightly longer at worst, never missing the confirmed commit.

On a physical PostgreSQL standby, check:

~~~sql
-- Parameter ? is the LSN fence stored by the application as text.
SELECT COALESCE(
    pg_last_wal_replay_lsn() >= CAST(? AS pg_lsn),
    FALSE
);
~~~

**`pg_last_wal_replay_lsn()`** indicates the WAL position already replayed on the standby; it differs from WAL **received** or **written to disk**. Simply having received WAL on the standby does not guarantee its changes are visible to queries.

### 9.1. Replay Position Must Be Verified Before the Consistency-Sensitive Read

~~~text
Primary: UPDATE --> COMMIT --> capture fence F
                                    |
                                    v
Standby: replay_lsn >= F ? --- no ---> wait or fallback to primary
                                    |
                                   yes
                                    |
                                    v
                          SELECT from standby
~~~

After confirming replay has passed `F`, a fresh `SELECT` with an appropriate snapshot on that same standby can observe changes replayed up to `F`. An already-open `REPEATABLE READ` transaction holding an older snapshot may still miss the condition even if the LSN advanced afterward; **choosing a fresh read snapshot** remains essential.

Conditions and limitations:

- LSN comparison is meaningful only within **the same compatible WAL history/timeline**. After failover, primary replacement, logical replication, or cluster switches, never blindly compare LSNs across different sources.
- A post-commit WAL fence only signals database replay; **caches, search indexes, materialized projections, or other services** can still be stale.
- An LSN only indicates WAL ordering, not a business transaction ID. Mapping/reconciliation is still needed when recovering from ambiguous commits.
- If a standby lags long or is unreachable, the router must enforce a **deadline and fallback**, never waiting indefinitely.
- With multiple standbys, the fence must be checked on **the exact standby serving the SELECT**, or the router must ensure the chosen standby meets the same watermark.

### 9.2. Do Not Use Lag Seconds as the Sole Proof

A metric like **`now() - pg_last_xact_replay_timestamp()`** can be helpful for observability, yet when primary has no transactions for a while, the elapsed time since the last replay grows even though the standby is fully caught up. Thus it is **not definitive proof** that a specific commit has replayed. When a specific write must be visible, tie the read to a watermark/LSN, version, or primary fallback associated with that write.

## 10. Consistency Tokens Across Requests and Instances

If write requests and read requests can hit different API instances, a mechanism is needed to carry the watermark:

~~~text
API instance A:
  COMMIT profile version 8
  return {"version":8} or protected token
              |
              v
Client / Session store holds watermark 8
              |
              v
API instance B:
  GET profile with minVersion=8
  pick sufficiently fresh replica, otherwise -> primary
~~~

A consistency token should specify at minimum:

- **Scope:** tenant, subject/resource, or appropriate session scope.
- **Minimum freshness mark:** record version or replication watermark.
- **Source and epoch** if the mark is only meaningful within one cluster/timeline.
- **Expiration and format version** to handle infrastructure changes.
- **Integrity:** sign or protect the token when clients could tamper with it; avoid letting users forge route hints to overload primary or access unauthorized sources.

If a session performs multiple writes, the RYW watermark must **advance** with new operations. For versions of **the same record**, keep the highest known version. For global tokens, compare appropriately per source and generation rather than comparing numbers from unrelated timelines.

**RYW differs from monotonic reads.** A client may never have written yet read version 9; then be routed to a replica at version 7. If the product requires **monotonic reads**, maintain the highest observed read watermark as well, not only the client's own write watermark.

## 11. Cache-Aside: Why Invalidation Is Crucial

In the **cache-aside** pattern:

~~~text
GET:
  cache HIT -> return cached data
  cache MISS -> read DB -> write cache -> return result

UPDATE:
  write DB
  COMMIT
  delete or update related cache keys
~~~

If a post-write `GET` request only reads the cache and the cache still holds stale data, RYW breaks even if the replica has already caught up.

A common sequence in cache-aside is **commit DB first, then invalidate cache**. Do not delete the cache before DB commit assuming it is safe, because concurrent readers can observe old data and repopulate the cache.

Example:

~~~text
T1: UPDATE profile in DB (uncommitted)
T1: DELETE cache key
T2: GET cache MISS
T2: SELECT DB --> sees old copy (T1 uncommitted)
T2: SET cache = old copy
T1: COMMIT
--> cache retains stale value
~~~

Placing invalidation **after COMMIT** narrows this window, yet **does not eliminate all race conditions**.

## 12. Race Condition: Deleting Cache After Commit Is Still Not Enough

A trickier scenario:

~~~text
T1: GET cache MISS
T1: SELECT DB --> reads version 7
T1: stalls before SET cache

T2: UPDATE DB --> version 8
T2: COMMIT
T2: DELETE cache key

T1: SET cache = version 7
--> Cache again holds stale data after invalidation
~~~

This is **stale cache repopulation**. Deleting keys after `COMMIT` is necessary in many designs, but not an absolute guarantee under concurrent requests.

Options for stronger protection:

1. **Version gate on read:** the write response carries version 8; if the cache returns version 7, bypass cache and read primary or a sufficiently fresh source.
2. **Versioned cache keys:** instead of a fixed key like `profile:501`, use a key containing the confirmed version, e.g. `profile:501:v8`; still requires a consistent way to determine the current version.
3. **Version-based compare-and-set** when updating cache: accept a cache write only if the new version is not lower than the existing one. Deletion/invalidation and concurrent operations must also be designed consistently.
4. **TTL** limits how long stale data persists, but TTL **does not guarantee immediate RYW**.
5. **Read primary after write** for screens demanding freshness, rather than relying on the shared cache during the sensitive window.

Not every application needs the cost of version fences across its entire cache. For public content, accepting a few seconds of staleness may be a good trade-off. For payment status and access permissions, a stronger contract must be chosen.

## 13. Ensuring Invalidation Fires After Commit

In Spring, a common approach is publishing notifications in the **`AFTER_COMMIT`** phase instead of deleting the cache before the transaction actually succeeds:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

record ProfileChanged(long tenantId, long profileId, long version) {}

@Component
class ProfileCacheInvalidator {
    private final ProfileCache cache;

    ProfileCacheInvalidator(ProfileCache cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProfileChanged(ProfileChanged event) {
        cache.invalidate(event.tenantId(), event.profileId());
    }
}
~~~

This example assumes `ProfileCache` is an application-implemented abstraction, and the write service publishes `ProfileChanged` inside a Spring-managed transaction. `@TransactionalEventListener` normally triggers only when an active transaction context exists; it does not run by default without a transaction. This illustrates **invalidation timing**, not a durable event-delivery pipeline.

**Remaining gap:** the process can crash **after COMMIT yet before the listener deletes the cache**. Therefore, if invalidation is a critical commitment, a more durable mechanism is needed:

- Write an **outbox event** in **the same DB transaction** as the update.
- After commit, a worker reads the outbox and dispatches invalidation information.
- Consumers deduplicate by event ID/version, retry with backoff, and monitor backlog.
- Use TTL/version gates or primary fallback so a delayed invalidation never breaks RYW requirements.

Outbox puts **notification intent** inside the transaction, yet the cache can still be stale while the worker has not processed it. It does not by itself give a `GET` request “instant visibility” if `GET` only reads cache without freshness checks.

## 14. Cache Write-Through, Write-Behind, and Cache-Aside

| Pattern | Write Flow | Impact on RYW |
| --- | --- | --- |
| **Cache-aside** | App writes DB then deletes/updates cache | Has stale-cache and race windows; needs invalidation and proper read strategy |
| **Write-through** | Writes pass through cache component/coordinator to update backing store | Guarantees depend on atomicity and contract of both layers; not automatically a distributed transaction |
| **Write-behind/write-back** | Writes to cache first, persists to DB later | DB may not yet contain changes when API acknowledges; durability and sync must be defined very carefully |
| **Read-through** | Cache loads from source automatically on miss | Can still load stale data from a replica and still has races |

A “cache hit” is not proof of timely content. If an API returns `200` after writing cache while DB has not committed, clearly document whether that means **accepted/pending** or **confirmed**. Never conflate projection eventual guarantees with APIs promising completed DB transactions.

## 15. Spring and `DataSource` Routing: Transaction Caveats

A Spring application often has primary and replica `DataSource`s and uses a router to select the read/write path. A deceptively simple rule:

~~~text
@Transactional(readOnly = false) --> primary
@Transactional(readOnly = true)  --> replica
~~~

However, **`readOnly = true` does not mean queries always read from an RYW-compliant replica**. It is primarily an optimization hint for the transaction manager and provider; actual routing also depends on `DataSource` configuration, when the connection is acquired, and any existing transaction.

Risks:

- **Transaction already bound a connection:** if an inner method tries to switch to replica or primary after a connection was already acquired, the router may be unable to switch sources mid-transaction.
- **`REQUIRED` propagation:** a read method may join an existing parent transaction, so the child method's `readOnly` or routing hint does not open a new connection.
- **Self-invocation:** a bean calling `this.loadAfterWrite()` can bypass the `@Transactional` proxy.
- **JPA persistence context:** an already-managed entity may be returned from the old context; switching `DataSource` does not clear the identity map.
- **Replica lag:** even when `readOnly` routes properly to a replica, it still does not guarantee RYW without a fence.

To protect RYW, expose an **explicit API contract** such as `readStronglyConsistent()`, `readAtLeastVersion(...)`, or `readWithSessionFence(...)`, rather than routing every `GET` to a replica based solely on HTTP method or annotation.

### 15.1. Dispatch Pattern in an Application Service

~~~java
// Pseudocode illustrating policy, not a complete Spring router.
Profile readProfile(
        long tenantId, long profileId, Long minVersion) {

    if (minVersion == null) {
        return repository.readFromReplica(tenantId, profileId);
    }

    Profile fromReplica = repository.readFromReplica(
            tenantId, profileId);
    if (fromReplica.version() >= minVersion) {
        return fromReplica;
    }

    return repository.readFromPrimary(tenantId, profileId);
}
~~~

This pseudocode **does not handle missing rows on replica, replica errors, or deleted data**. In a real implementation, the router needs safe fallbacks on not-found or replica timeout, deadlines, tenant authorization, and must distinguish a single-row **`version`** from multi-table fences. The primary path must also query using a fresh transaction/snapshot, avoiding contexts retaining old data.

## 16. Asynchronously Derived Data Sources

Read replicas are not the only source of lag. A system may emit events when an order changes, updating a **search index**, **materialized view**, **BI projection**, or **order-list service**:

~~~text
Primary DB: order CONFIRMED --COMMIT--> outbox event
                                      |
                                      v
                                  message broker
                                      |
                                      v
                         projection/search index updated later
~~~

Immediately after `COMMIT`, the **order detail** page reading primary can return `CONFIRMED`, while the **order search** page reading the projection still lists the old status. This is not a primary transaction bug; it is an unaddressed **cross-model consistency contract**.

If the product requires “saved items must appear in search immediately”:

- Read from the primary source for immediate post-write content, or transparently show a “syncing” status.
- Track **event version/offset** in the projection and wait until it has processed at least the write's mark.
- Enforce deadlines, fallbacks, and handling when the projection is unavailable.
- Never treat broker receipt of an event as proof that the search index has applied the event.

Outbox mitigates the risk of **committing DB yet losing event-emission intent** within the design scope; it does not guarantee consumers have finished processing by the moment the user receives HTTP 200.

## 17. What RYW Cannot Solve

RYW is one aspect of observational consistency, while other data invariants need their own mechanisms:

| Issue | Why RYW Alone Is Insufficient | Additional Mechanism |
| --- | --- | --- |
| Two users editing the same entity | Seeing my own write does not stop someone else from overwriting next | `@Version`, optimistic locking, conflict handling |
| Two requests deducting inventory concurrently | Re-reading after write does not prevent selling the same unit twice | Conditional `UPDATE`, constraints, transactions |
| Multiple tables must change together | RYW sets no atomicity boundary across multiple SQL statements | Single DB transaction with commit/rollback |
| Revoked access permissions | Stale cache may still permit unauthorized actions | Auth rules and consistency for security-critical reads |
| API timeout on `COMMIT` | Client does not know whether write actually committed | Request ID, idempotency, reconciliation |
| Reading fresh version yet UI loses an update from UI race | Display updates and responses arrive out of order | Client version guard, request ordering, cache keys, race handling |
| Failure after sending email or message | DB transaction does not roll back external side effects | Outbox, idempotent consumers, saga when needed |

In particular, **do not assume RYW implies linearizability**. A system can let U read the new copy right after writing while other users continue seeing old copies during replica lag. If the business requires every actor to share a globally consistent observation order, a stronger contract is needed and its cost must be evaluated separately.

## 18. Observing Replication Lag and Read Paths

When diagnosing “saved yet reads stale,” gather:

- **Write confirmation:** did the operation truly `COMMIT` or only flush/enqueue work?
- **Primary read:** what version is the record at on primary?
- **Read routing:** did the `GET` go to primary, which replica, which cache, or which projection?
- **Replica progress:** how far has the standby replayed compared to the required fence?
- **Cache:** hit/miss, key, version, TTL, last invalidation, and reload source.
- **Transaction/context:** did the query run in an older snapshot or reuse a previously managed entity?
- **Client:** did a late response from an earlier request overwrite newer UI state?

### 18.1. PostgreSQL Diagnostic Queries

On primary (with appropriate privileges):

~~~sql
SELECT application_name,
       client_addr,
       state,
       sync_state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn
FROM pg_stat_replication;
~~~

On standby:

~~~sql
SELECT pg_is_in_recovery() AS is_standby,
       pg_last_wal_receive_lsn() AS received_lsn,
       pg_last_wal_replay_lsn() AS replayed_lsn,
       pg_last_xact_replay_timestamp() AS last_replayed_commit_time;
~~~

`receive_lsn` and `replay_lsn` can differ: WAL has arrived at the standby without yet being fully applied. A time-lag metric does not by itself prove a specific request has been replayed. Columns and observation privileges depend on the PostgreSQL version; with logical replication, monitoring and guarantees can differ.

### 18.2. Metrics in the Java Application

Metrics worth tracking:

| Metric | Meaning |
| --- | --- |
| `ryw_primary_fallback_total` | Number of fallbacks to primary because replica/cache was not fresh enough |
| `ryw_fence_wait_duration` | Time spent waiting for standby to reach watermark |
| `replica_read_stale_total` | Count of reads returning a version lower than required |
| `cache_stale_hit_total` | Cache returned a version lower than `minVersion` |
| `cache_invalidation_delay` | Latency from commit until invalidation is applied |
| `primary_read_qps` / `replica_read_qps` | Relative load on each read path |
| `read_after_write_violation_total` | Observed violations of the defined consistency contract |

Do not log only a generic “database latency” metric. You need to know exactly which source, snapshot/context, and version a request used. Never write profile data, session tokens, or sensitive information into logs without protection policies.

## 19. Fallback Strategies and Failure Handling

When replicas are too slow or unavailable, options include:

1. **Primary fallback:** prioritizes freshness, increases primary load. Needs load limiting to protect primary from read storms during widespread outages.
2. **Wait with deadline:** wait for replica to reach fence within an allowed window, then fall back to primary or return a clear status if SLA cannot be met.
3. **Return pending status:** suitable for asynchronous projections where the contract allows content not to appear immediately; requires a status endpoint or sensible polling.
4. **Version-gated cache read:** accept cached entry only if it satisfies `minVersion`; otherwise skip it.
5. **Degrade with disclosure:** for non-critical dashboards, display “Data updated as of ...” instead of pretending it is latest.

Do not retry `GET` indefinitely when a replica lags. Multi-round waiting adds load, holds connections open longer, and can slow the replica further. Set deadlines, short jittered backoff if needed, and backpressure.

### 19.1. Ambiguous Commit Outcome Case

If a client sends `COMMIT` and loses connection before receiving a response, it **cannot yet be sure the write succeeded**. At this point the problem is not just RYW; first determine the state of the **write intent**:

~~~text
stable request_id
    |
    +-- Check primary: did the operation commit?
    |       |
    |       +-- Yes: get version/fence, ensure RYW for reads
    |       +-- Unknown: do not blindly repeat non-idempotent work
    |
    +-- Retry with same request_id via unique constraint when safe
~~~

Idempotency keys and business outcomes should be stored in the same write transaction so duplicate requests can reconcile instead of creating extra orders or charging twice.

## 20. Controlled Read-Your-Writes Testing

Testing on a single standalone database cannot verify routing across replicas/caches. Cases needed:

1. **Write then read primary:** update profile, await `COMMIT` success, open a fresh read transaction, verify updated version.
2. **Lagging replica:** pause/throttle replication in a controlled test environment; requests carrying `minVersion` must wait or fall back, never returning stale copies as fresh.
3. **Stale cache:** pre-load version 7 into cache, write version 8, verify `GET` requesting `minVersion=8` does not return version 7.
4. **Cache repopulation race:** a `GET` reads stale copy, then `UPDATE` commits and invalidates, then old `GET` writes cache; verify version gate or CAS rejects stale data.
5. **Multiple API instances:** `PUT` on instance A, `GET` on instance B; token/affinity must be preserved.
6. **Multiple writes:** user creates version 8 then 9; subsequent reads must satisfy the highest mark per contract.
7. **Failed or unknown commit:** never issue a success-committed token before `COMMIT`; use reconciliation when outcome is uncertain.
8. **Failover:** LSN tokens from an old timeline/cluster must be handled safely, never compared blindly against marks on the new primary.
9. **Old transaction snapshot:** `REPEATABLE READ` started before a write can see old data; router needs a fresh transaction/snapshot.
10. **Deleted records:** `GET` seeing no row could mean lag or actual deletion; ensure tombstones/fences or primary fallback per contract.

Use **explicit synchronization points in tests**, simulate replication/cache delays, and assert versions rather than inserting `Thread.sleep(1000)` hoping timings hit the race condition. Measure both correctness and fallback latency to understand the cost of RYW guarantees.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “COMMIT succeeded so every GET sees it right away.” | `GET` may hit a replica, cache, or projection not yet updated |
| “Reading primary is always latest regardless of transaction.” | Old snapshots or stale persistence contexts can still return old data |
| “Using READ COMMITTED solves replica lag.” | Local isolation does not control replica progress |
| “Setting `@Transactional(readOnly=true)` gives RYW.” | `readOnly` does not force primary reads or replica waits |
| “Deleting cache before COMMIT is safe.” | Concurrent readers can reload stale data before commit |
| “Deleting cache after COMMIT is never stale.” | Concurrent `GET` can reload stale data; crash-before-invalidation risk remains |
| “Short TTL means writes are read immediately.” | TTL only caps staleness duration; it offers no immediate guarantee |
| “Replica received WAL means queries see it.” | Must distinguish receive, flush, and replay of WAL |
| “LSNs from any two clusters can be compared.” | LSNs are only meaningful within the matching WAL history/timeline |
| “RYW prevents lost updates from two writers.” | Separate versioning/locking/atomic updates are needed |
| “Session affinity to one server guarantees RYW.” | DB routing, caches, and instance switches can still break it |
| “Outbox updates search indexes right at COMMIT.” | Outbox persists event intent durably; consumers still run asynchronously |

## 22. Self-Check Exercises

### Exercise 1. Write Succeeded Yet Reads Stale

A user changes their name from “An” to “Bình.” `PUT` returns `200` after `COMMIT` on primary; an immediate `GET` hits a replica that has not replayed the change. Where is the fault?

**Hint:** The read path fails to satisfy read-your-writes. Route post-write `GET`s to primary or require the replica to reach a version/LSN fence before returning results.

### Exercise 2. Read-Your-Writes or Monotonic Reads?

A user is only viewing data (no edits). The first `GET` sees version 12; the next `GET` sees version 9 after hitting a different replica. Which guarantee is violated?

**Hint:** **Monotonic reads**. If the contract only guarantees RYW for user writes, this scenario needs an additional read-session rule.

### Exercise 3. Flush vs. Commit

A JPA service modifies an entity and calls `flush()`, then the transaction rolls back. Should it return “Saved successfully” or issue a committed-version token?

**Hint:** No. Flush is not commit; data is not durably confirmed. Emit write-success signals only after the transaction commits successfully per chosen mechanism.

### Exercise 4. Freshly Deleted Cache Already Stale

T1 reads version 7 from DB without writing cache yet. T2 commits version 8 and deletes cache. T1 then writes version 7 into cache. Why is **delete cache after commit** insufficient?

**Hint:** An older `GET` can repopulate stale data after invalidation. Use version gates, CAS/versioned keys, or primary bypass for RYW requirements.

### Exercise 5. LSN Fence

An application calls `pg_current_wal_flush_lsn()` before `COMMIT` and uses that mark to wait on a replica. Is that mark guaranteed to include the transaction's own `COMMIT` record?

**Hint:** No. The fence must be captured **after COMMIT succeeds** or via another mechanism ensuring the fence follows the commit to observe. On the standby, check that WAL was **replayed**, not merely received.

### Exercise 6. Timeout Waiting for Replica

A replica needs 15 seconds to catch up, but the API has a 2-second deadline. How do you preserve RYW without blocking requests indefinitely?

**Hint:** Bounded wait then fall back to primary, or return a transparent pending state if the business contract allows. Never return stale data as fresh and never loop indefinitely.

### Exercise 7. Updating Access Permissions

An admin revokes a user's permission, yet the authorization cache holds the old value. Why might a 30-second TTL be inappropriate?

**Hint:** Access rights require their own consistency and security contract. Allowing up to 30 seconds of staleness can continue permitting unauthorized actions; enforce invalidation/versioning/check paths matching the threat model.

### Exercise 8. Saved on Primary, Read via Old `EntityManager`

A JPA transaction loaded entity version 5. Another transaction commits version 6. The current method calls `find` again and still sees version 5. Is this necessarily a replica issue?

**Hint:** No. A managed entity in the current persistence context or a `REPEATABLE READ` snapshot can keep old data visible. Inspect lifecycle, isolation, and whether a new context/transaction is used.

### Exercise 9. Asynchronous Search Index

Creating a post succeeds on primary, yet search does not find it yet. Can PostgreSQL's LSN fence be applied directly to the search index to confirm the update?

**Hint:** Not by default. The search index must track its own offset/event version and confirm the consumer applied the event. A physical standby's LSN does not prove state in a separate storage system.

## 23. Read-Your-Writes Design Checklist

Before shipping a “save and immediately view” feature, confirm:

1. **Define contract:** whose reads, for how long, on which resources, and whether newer versions are allowed?
2. **Write confirmation:** does HTTP 200 mean DB `COMMIT`ted or merely accepted work?
3. **Source of truth:** which source holds confirmed state? Are replicas/caches/indexes copies or primary sources?
4. **Read routing:** can the next request land on another instance, `DataSource`, or region?
5. **Consistency fence:** which primary, version, LSN, or offset is used; does the mark match the right source/timeline?
6. **Snapshot/context:** can the read query reuse an old transaction or persistence context?
7. **Cache:** when does invalidation happen; what about stale repopulation, TTL, or lost-event failures?
8. **Fallback:** when replicas or caches lag, how long to wait, how to fall back to primary, and how to cap load?
9. **Error handling:** do ambiguous commit outcomes have request IDs/idempotency and reconciliation?
10. **Observability:** do version, route, lag/watermark, cache hit, and violation metrics verify the SLA?
11. **Security:** are tenant/resource scopes and consistency tokens authorized, authenticated, and integrity-protected?
12. **Tests:** do scenarios cover multiple instances, replica lag, cache races, failover, and transaction rollbacks?

## 24. Summary

**Read-your-writes** guarantees that after a user completes a write, subsequent reads within a defined scope **do not revert to state older than that write**. Distinguish clearly between **primary COMMIT**, **replication replay**, **cache invalidation**, **async projections**, and the read request's **snapshot/persistence context**. Each layer can delay visible data even when the primary record is already correct.

The easiest-to-verify solution for use cases requiring immediate visibility is **reading primary after COMMIT in a fresh transaction/snapshot**. When read scaling is needed, use **version gates, LSN/replication watermarks, session tokens, bounded replica waits, and primary fallbacks**. For caches, post-commit invalidation is foundational yet must address **stale repopulation races**, combining versioning and durable notifications where appropriate. Align consistency with business requirements, measure real lag, and test failure modes so the Java persistence layer preserves both data correctness and performance.
