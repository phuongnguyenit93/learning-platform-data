# Time-to-Live (TTL), Expiration Deadlines, and Renewal Policies

A login session is permitted to remain active for 30 minutes after its last use. A verification code is valid for only 5 minutes from issuance. A cache entry can be discarded after 10 minutes, whereas a business document must be retained for at least 90 days by regulation. All four cases involve **data lifetime**, yet none can be solved by calling the same TTL command.

The challenge lies in distinguishing: **when data expires logically under business rules**, **when the database stops returning the data**, **when the data is purged from storage**, and **whether an access extends its lifetime**. These milestones can differ, especially across Redis, MongoDB, Cassandra, and Neo4j.

This lesson belongs to the **Durability and Lifecycle** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The goal is to design TTL and renewal mechanisms in Java applications accessing document, key-value, wide-column, and graph stores, while accounting for indexes, consistency, transactions, partitioning, cleanup load, and error handling.

After this lesson, you will be able to:

- Distinguish relative TTL, absolute expiration timestamps, fixed expiration, sliding expiration, and hard deadlines.
- Understand the difference between **logical expiration** and **physical deletion** across the four NoSQL models.
- Implement TTL, read remaining lifetime, or renew entries in Redis, MongoDB, Cassandra, and Neo4j according to actual engine semantics.
- Avoid erroneous renewal bugs caused by concurrency races, clock skew, cache eviction, or late-arriving requests.
- Design testing, monitoring, and cleanup mechanisms suitable for sessions, caches, tokens, and retention-governed data.

## 1. Terms to Define First

| Concept | Meaning | Example |
| --- | --- | --- |
| **TTL (time to live)** | Relative duration during which a value is allowed to exist or remain valid, depending on the engine | 600-second TTL from write time |
| **expiresAt** | Absolute timestamp determining when validity ends | 2026-11-29T10:30:00Z |
| **issuedAt/createdAt** | Issuance/creation timestamp, often used to compute maximum lifetime | Token issued at 10:00 |
| **lastAccessAt** | Most recent valid access, if policy requires an idle window | Session used at 10:15 |
| **Idle timeout** | Maximum allowed interval without valid activity | Expires after 30 minutes of inactivity |
| **Absolute lifetime / hard expiry** | Maximum expiration deadline that cannot be extended past | Token cannot live beyond 12 hours from issuance |
| **Refresh/renewal/touch** | Updating the expiration deadline when conditions hold | Read valid session and extend TTL |
| **Eviction** | Database/cache discarding data due to resource pressure or replacement policies | Redis may evict keys before TTL when configured with `maxmemory` |
| **Retention** | Policy governing how long data must be kept for business, audit, or legal reasons | Logs must be stored per policy |

TTL is typically a **duration**, whereas `expiresAt` is a **point in time**. If current time is 10:00 and TTL is 30 minutes, the expected `expiresAt` is 10:30. However, the conversion depends on the reference point, precision, clock skew, and each engine's semantics. Never assume every database deletes records at precisely 10:30.

## 2. Logical Expiration Differs from Physical Deletion

Three events should be treated as separate:

1. **Logical expiry:** under business rules, the data is no longer permitted for use.
2. **Read visibility:** whether the engine or application layer still returns the data to normal queries.
3. **Physical reclamation:** actual deletion/reclamation of data and storage resources, including compaction and replicas/backups where applicable.

~~~mermaid
flowchart LR
    A["Create record at 10:00"] --> B["Logical expiry at 10:30"]
    B --> C["Read path stops permitting use"]
    C -.->|"Async cleanup / compaction"| D["Physical storage reclamation"]
    D -.-> E["Backups / replicas / archives have separate lifecycles"]
~~~

**Never use physical deletion timing as the sole condition for deciding whether a session or token is still valid.** The read path must enforce the expiration timestamp at the time of use, even if an expired document still resides in a collection or a graph node has not yet been swept by a cleanup job.

| Engine | How it views expiration | How it cleans up data |
| --- | --- | --- |
| **Redis** | Keys with expiry are no longer treated as live after the deadline on access; uses lazy and active expiration | Engine removes expired keys proactively or upon access |
| **MongoDB** | TTL indexes schedule background deletion of expired documents; documents may remain readable before the TTL monitor deletes them | Background deletion via TTL monitor, not a per-second exact deletion scheduler |
| **Cassandra** | Cells past TTL are no longer live values per read semantics; tombstone mechanics apply to deletion | Data/tombstones are reclaimed during compaction when eligible |
| **Neo4j** | No universal built-in automatic node/relationship TTL in core equivalent to Redis EXPIRE | Application/jobs or optional utilities must clean up data; queries must filter `expiresAt` themselves |

Recoverability and retention in backups/replication do not vanish simply because TTL elapsed. For **personal data erasure**, **legal retention**, or **proof of deletion**, you need explicit policies for live data, replicas, snapshots, backups, and audits. TTL alone is not proof of complete erasure.

## 3. Common Renewal Policies

| Policy | Rule | Typical use cases | Risks |
| --- | --- | --- | --- |
| **Fixed TTL** | Expires after a fixed duration from creation/write; reads do not change the deadline | OTP codes, one-time tokens | Accidental renewal extends lifetime and creates abuse risk |
| **Absolute expiry** | Assigns a concrete `expiresAt`, not automatically shifted on access | Temporary contracts, invite links, legal deadlines | Wrong clock or timezone handling |
| **Sliding TTL / idle timeout** | Qualifying activity moves the deadline to `now + idleDuration` | Interactive sessions, refreshed caches | Continuous activity can keep a session alive forever |
| **Sliding + hard maximum** | New deadline = `min(now + idleDuration, issuedAt + maxLifetime)` | Sessions needing both idle timeout and max lifetime | Faulty renewal can exceed the hard deadline |
| **Explicit refresh** | Only a dedicated command or action is allowed to renew | Refresh tokens, work leases | Races between refresh and revoke |
| **No renewal** | Data expires naturally; re-issuance requires a new ID | OTPs, replay-prevention keys with TTL | Retries must not resurrect a consumed code |

Example of a session with **idleDuration = 30 minutes** and **maxLifetime = 8 hours**:

~~~text
issuedAt         = 09:00
hardExpiresAt    = 17:00
lastValidAccess  = 09:20
idleExpiresAt    = 09:50
effectiveExpiry  = min(09:50, 17:00) = 09:50

If valid access occurs at 09:45:
  newIdleExpiry   = 10:15
  effectiveExpiry = min(10:15, 17:00) = 10:15

If valid access occurs at 16:50:
  newIdleExpiry   = 17:20
  effectiveExpiry = 17:00, must not exceed hard limit
~~~

A session is invalid when **now >= effectiveExpiry**. This boundary condition must be consistent across APIs, database queries, and tests—never mix `>` in one place and `>=` in another arbitrarily.

### Which Accesses Count as Renewal?

Not every HTTP request represents meaningful activity. Depending on the product, automatic health-check calls, image preloads, background polling, or error retries should **not** extend a session. Specify clearly:

- Do only **successfully authenticated** requests renew, or unauthenticated requests as well?
- Do read-only requests renew, or is direct user interaction required?
- Is TTL update frequency throttled to avoid database writes on every single request?
- Can an expired session be renewed, or must a new session be created?
- Can renewal exceed hard expiry, be shortened by revocation, or be affected by logout?

For security-sensitive sessions, the cautious rule is **never resurrect an expired or revoked session** unless an explicit re-authentication flow is designed.

## 4. Standardizing Time in Java

In the Java domain, prefer **java.time** types:

| Type | Suitable for | Notes |
| --- | --- | --- |
| **Duration** | Relative TTL / idle timeout | Not a timestamp |
| **Instant** | `issuedAt`, `expiresAt`, and absolute deadline comparisons | Represents a point on the UTC timeline |
| **Clock** | Time source for business logic and tests | Can use `Clock.fixed(...)` for boundary testing |
| **ZonedDateTime** | Displaying calendar times in a user's timezone | Avoid local times lacking offsets as expiration keys |
| **System.nanoTime()** | Measuring elapsed time within the same process | Never persist as `expiresAt` across processes/machines |

Deadline calculation can be modeled as a pure Java record:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public record SessionDeadline(
    Instant issuedAt,
    Instant expiresAt,
    Instant hardExpiresAt
) {
    public boolean expired(Clock clock) {
        Instant now = Instant.now(clock);
        return !now.isBefore(expiresAt)
            || !now.isBefore(hardExpiresAt);
    }

    public SessionDeadline renew(Clock clock, Duration idleTimeout) {
        Objects.requireNonNull(idleTimeout, "idleTimeout");
        if (idleTimeout.isZero() || idleTimeout.isNegative()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        Instant now = Instant.now(clock);
        if (!now.isBefore(expiresAt) || !now.isBefore(hardExpiresAt)) {
            throw new IllegalStateException("Session has expired");
        }
        Instant candidate = now.plus(idleTimeout);
        Instant next = candidate.isBefore(hardExpiresAt)
            ? candidate : hardExpiresAt;
        return new SessionDeadline(issuedAt, next, hardExpiresAt);
    }
}
~~~

This is **in-memory timing logic**: it alone is insufficient for safe renewal when multiple instances share a session. In practice, perform **liveness checks and deadline updates under appropriate datastore concurrency control**, or use atomic/conditional updates. Production code should also validate initial invariants: `issuedAt` is not abnormally in the future, `expiresAt` does not exceed `hardExpiresAt`, and TTL does not cause time overflow.

### Clock Skew and Precision

- Standardize on **UTC Instant** for deadlines. If an API accepts ISO-8601 timestamps, require an offset/timezone or normalize to UTC.
- App and DB server clocks can drift; for critical sessions, pick a **trusted time source** and monitor clock skew.
- Some engines take TTL in **whole seconds**, others take millisecond timestamps. Specify **rounding** rules; never accidentally turn a sub-second TTL into 0 or "no TTL."
- Daylight saving time and display timezones must never alter a deadline stored as an `Instant`.
- Enforce an upper bound on TTL inputs; reject negative, excessively large, or overflowing durations from callers.

## 5. Redis: Key-Level TTL and Atomic Renewal Mechanisms

Redis supports **key-level** TTL, assignable as either a relative duration or an absolute timestamp. Common commands:

| Command / API | Effect | Notes |
| --- | --- | --- |
| **EXPIRE key seconds** | Sets TTL in seconds from invocation | Replaces existing deadline by default |
| **PEXPIRE key milliseconds** | Sets TTL in milliseconds | Check precision and integer limits |
| **EXPIREAT / PEXPIREAT** | Sets deadline as Unix timestamp | Pass seconds or milliseconds matching the command |
| **TTL / PTTL** | Reads remaining time | Negative values carry special meanings, not remaining seconds |
| **PERSIST key** | Removes expiration, making the key persistent | Risky for sessions that must expire |
| **SET ... EX/PX** | Writes value and sets TTL in one command | Prevents gaps between SET and EXPIRE |
| **SET ... KEEPTTL** | Replaces value while retaining old TTL | Useful when updates must not accidentally renew |
| **GETEX key ...** | Reads value and updates deadline if key exists, per options | Suitable for simple sliding expiration |
| **EXPIRE ... NX/XX/GT/LT** | Conditional TTL assignment on supported Redis versions | Conditions compare against current TTL, not hard lifetime |

Example in `redis-cli`:

~~~text
SET session:s42 "user-42" EX 1800
TTL session:s42
GETEX session:s42 EX 1800
TTL session:s42
~~~

Here **GETEX** reads and resets the deadline in **a single command**. Using two commands (**GET** then **EXPIRE**) risks the session being deleted or revoked in between and breaks renewal logic under concurrency. For complex data structures or hard-limit policies, use appropriate multi-step atomic logic.

### 5.1. Distinguishing -2 and -1 from TTL

Redis returns TTL values by convention:

- **-2:** the key does not exist at the time of inspection, including expired keys.
- **-1:** the key exists yet **has no expiration deadline**.
- **Non-negative integer:** remaining time in the unit of **TTL** or **PTTL**.

If the system requires sessions always to expire yet `TTL` returns **-1**, it may indicate a bug writing the key without TTL or some component calling `PERSIST`. Never treat **-1** as "valid indefinitely" when business policy forbids it.

**Note on SET:** overwriting a key with a plain `SET` typically strips its existing TTL unless a TTL option or `KEEPTTL` is passed per command semantics. For example, an operation updating `displayName` can accidentally turn an expiring session into a permanent key if it replaces the value without preserving expiration.

### 5.2. Java Spring Data Redis: Fixed TTL

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class OtpStore {
    private final StringRedisTemplate redis;

    public OtpStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void put(String otpId, String payload) {
        redis.opsForValue().set(
            "otp:" + otpId,
            payload,
            Duration.ofMinutes(5)
        );
    }
}
~~~

This code illustrates a fixed TTL on a key, though a real OTP also needs verification, brute-force protection, non-plaintext secret handling, single-use enforcement, and consumption-race handling. **TTL does not automatically make an OTP one-time**: two concurrent requests reading the OTP can both observe it as valid without an appropriate atomic consume operation.

### 5.3. Java Spring Data Redis: Sliding TTL

~~~java
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisSessionStore {
    private final StringRedisTemplate redis;

    public RedisSessionStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public Optional<String> findAndTouch(String sessionId) {
        String key = "session:" + sessionId;
        String userId = redis.opsForValue().getAndExpire(
            key,
            Duration.ofMinutes(30)
        );
        return Optional.ofNullable(userId);
    }
}
~~~

On Spring Data Redis/driver versions supporting the command, **getAndExpire** maps to atomic read-and-renew like `GETEX`. Verify the exact API and Redis mode in your target environment before deployment. This snippet implements **pure sliding TTL**: as long as valid requests arrive continuously, the key can be renewed indefinitely.

To cap sessions at **8 hours** from issuance, you must store and check **hardExpiresAt** inside session data/metadata. **GETEX with 30 minutes alone is not enough.** You can use a Lua script or Redis Function to read, verify the hard deadline, verify non-revoked status, and update TTL atomically—or issue a new token at hard expiry. Avoid reading the hard deadline in Java and calling `EXPIRE` separately when concurrent workers may race on revoke vs. renew.

### 5.4. Expiration, Eviction, and Persistence

- Redis uses **lazy expiration** on access and background **active expiration**. An expired key may not be physically reclaimed immediately, though normal access treats it as expired per engine mechanics.
- When memory limits and eviction policies are configured, keys can be evicted **before** their TTL even if not yet expired.
- TTL does not assert a write is durable on disk or replicas. RDB, AOF, replication, `WAIT`/`WAITAOF`, and failover settings answer separate questions about data loss.
- Expiration on replicas and replication have specific semantics; verify failover behavior for your version and config. Do not infer from a `GET` on the primary that every replica immediately sees the exact same state.
- In Redis Cluster, hash slots affect multi-key operations and Lua/transactions; avoid building multi-key session scripts while ignoring same-slot requirements where applicable.

## 6. MongoDB: TTL Index Deletes Documents Asynchronously

MongoDB lets you create a **TTL index** on an appropriate date field. A flexible design stores **expiresAt** as a BSON Date and creates a TTL index with **expireAfterSeconds = 0** to mean "delete once `expiresAt` has passed."

Example document:

~~~json
{
  "_id": "session-42",
  "userId": "user-42",
  "expiresAt": {"$date": "2026-11-29T10:30:00Z"},
  "revoked": false
}
~~~

This uses **Extended JSON** to depict a BSON Date. From Java, write a **java.util.Date** (or compatible codec) rather than a plain ISO string if you want the TTL index to recognize the timestamp.

### 6.1. Creating a TTL Index with the MongoDB Java Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;
import java.util.concurrent.TimeUnit;

// sessions comes from a MongoClient shared across the application lifecycle.
MongoCollection<Document> sessions = mongoClient
    .getDatabase("auth")
    .getCollection("sessions");

sessions.createIndex(
    Indexes.ascending("expiresAt"),
    new IndexOptions().expireAfter(0L, TimeUnit.SECONDS)
);
~~~

In this lesson, **mongoClient** is an already bootstrapped dependency; do not create and close a client per operation. Index creation belongs to schema migration/deployment, not unconditionally on every HTTP request.

MongoDB runs a background TTL monitor for deletions. Deletion speed depends on monitor cycles, load, version, and expired volume. **Never rely on when the TTL monitor runs to decide whether a login is still valid**: an expired document can remain queryable until deleted. A TTL index is not a per-second precision scheduler.

### 6.2. Writing Documents and Filtering expiresAt on Reads

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gt;

Clock clock = Clock.systemUTC();
Instant now = Instant.now(clock);
Date deadline = Date.from(now.plus(Duration.ofMinutes(30)));

sessions.insertOne(
    new Document("_id", "session-42")
        .append("userId", "user-42")
        .append("expiresAt", deadline)
        .append("revoked", false)
);

// On read, obtain a fresh current timestamp rather than reusing old now.
Date readNow = Date.from(Instant.now(clock));
Document active = sessions.find(
    and(
        eq("_id", "session-42"),
        eq("revoked", false),
        gt("expiresAt", readNow)
    )
).first();
~~~

Even when MongoDB has not yet physically deleted the document, the **expiresAt > now** filter ensures this read path rejects expired documents under the application's clock. In multi-instance systems, account for clock skew and consistency needs; for sensitive authorization decisions based on a session, never ignore expiration and revocation state merely because a document was found by `_id`.

### 6.3. Renewing Documents: Do Not Let Late Requests Resurrect a Session

A common bug:

~~~text
Request A reads an active session.
Request B revokes the session.
Request A updates expiresAt without checking revoked or expiresAt.
The session is renewed despite having been revoked.
~~~

The fix is placing the conditions inside **the same single-document update**:

~~~java
import com.mongodb.client.result.UpdateResult;
import static com.mongodb.client.model.Updates.max;

Date renewNow = Date.from(Instant.now(clock));
Date candidate = Date.from(
    Instant.now(clock).plus(Duration.ofMinutes(30))
);

UpdateResult renewed = sessions.updateOne(
    and(
        eq("_id", "session-42"),
        eq("revoked", false),
        gt("expiresAt", renewNow)
    ),
    max("expiresAt", candidate)
);

if (renewed.getMatchedCount() == 0) {
    // No valid session existed at the moment of update.
}
~~~

**$max** prevents a smaller candidate from shortening an existing deadline, helpful when two renewal requests race. However, the snippet above **does not yet enforce a hard maximum**: a valid request could push `expiresAt` past the max lifetime without extra capping. To strictly enforce **min(now + idleTimeout, hardExpiresAt)**, store an immutable `hardExpiresAt` and use an appropriate atomic update mechanism (such as an update pipeline or transaction over stored fields, versions, or server-side logic), accompanied by concurrency tests.

### 6.4. Limitations of TTL Indexes

- A standard TTL index is a **single-field** index supporting TTL semantics; do not assume arbitrary compound indexes work as TTL indexes.
- Missing fields, wrong types, or unsupported field types prevent documents from being deleted as expected. Test explicitly with malformed data.
- TTL deletions still generate write, replication, and index maintenance load; large batches expiring simultaneously can trigger deletion spikes.
- Never treat TTL indexes as proof that data vanished from snapshots, backups, or other storage copies.
- Avoid mixing long-retention business records and short-lived cache entries in one TTL collection when retention rules conflict.

## 7. Cassandra: Cell/Value-Level TTL and Tombstone Costs

Cassandra supports TTL on data written with CQL, such as **INSERT ... USING TTL** or **UPDATE ... USING TTL**. TTL is typically managed at the written cell/value level (alongside row liveness semantics), unlike Redis expiring an entire key or MongoDB TTL indexes deleting whole documents.

Consider a table:

~~~sql
CREATE TABLE session_by_id (
    session_id uuid PRIMARY KEY,
    user_id text,
    payload text
);
~~~

Writing with a 1,800-second TTL:

~~~sql
INSERT INTO session_by_id (session_id, user_id, payload)
VALUES (?, ?, ?)
USING TTL 1800;
~~~

TTL is calculated from write time, and columns written with that TTL expire under Cassandra's rules. When data expires, it can generate **tombstones**, which are evaluated on reads and reclaimed during compaction when eligible; bytes do not physically vanish at second 1,800.

### 7.1. Java Cassandra Driver: Binding TTL Safely

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.UUID;

public final class CassandraSessionWriter {
    private final CqlSession session;
    private final PreparedStatement insert;

    public CassandraSessionWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO session_by_id "
                + "(session_id, user_id, payload) "
                + "VALUES (?, ?, ?) USING TTL ?"
        );
    }

    public void create(UUID sessionId, String userId, String payload) {
        int ttlSeconds = 1800;
        session.execute(
            insert.bind(sessionId, userId, payload, ttlSeconds)
        );
    }
}
~~~

**CqlSession** is shared across the application; **PreparedStatement** is prepared once and reused. When TTL comes from callers, bound its range, reject zero/negative TTLs unless explicitly allowed by policy, and check TTL representation limits in your Cassandra version.

### 7.2. Reading Remaining TTL and Renewing

CQL can inspect the remaining TTL of a column:

~~~sql
SELECT TTL(payload) AS remaining_seconds
FROM session_by_id
WHERE session_id = ?;
~~~

The result reflects the TTL of **payload**, not necessarily all other cells in the row. For columns without TTL, the result may be null; for expired data, the row or value may no longer be returned per read semantics.

Renewal usually means **rewriting the data/cells with a new TTL**:

~~~sql
UPDATE session_by_id USING TTL 1800
SET payload = ?
WHERE session_id = ?;
~~~

However, CQL `UPDATE` has **upsert semantics**. If the row already expired, rewriting can create a live row again and accidentally **resurrect the session**. If business rules require renewing only live records, design appropriate conditional boundaries, potentially using **LWT/IF** where supported or a different session model. LWT adds cost and does not replace hard-expiry checks.

Furthermore, updating only **payload** with a new TTL does not extend **user_id** if that cell retains its old expiration. Having cells in the same row expire at different times leads to confusing partial rows if the application treats the row as an atomic session. If a unified lifecycle is needed, write/renew the full group of fields together explicitly.

### 7.3. Tombstones, Compaction, and Partitions

- Expired TTLs contribute to tombstones; heavy short-TTL writes can strain reads, compaction, and disk space.
- **gc_grace_seconds**, repair schedules, and compaction strategies interact with data/tombstone cleanup; never shorten grace arbitrarily merely to reclaim space faster.
- Writing varying TTLs into a large partition can fragment expiration timestamps across SSTables. Consider time bucketing, uniform TTLs per data type, and appropriate query patterns.
- **default_time_to_live** can be declared at table level in supporting Cassandra versions; understand how it interacts with statement-level TTLs and engine limits.
- Never assume "UPDATE means renewing the whole row's TTL" when only a subset of columns is updated.
- TTL does not replace replication factor, consistency level, commit logs, backups, or recovery requirements. It governs data lifetime per engine semantics.

## 8. Neo4j: Modeling expiresAt as a Property and Proactively Cleaning Nodes

In a graph database, lifecycle often ties to **nodes, relationships, and link semantics**. Neo4j has no universal core node/relationship TTL command equivalent to Redis `EXPIRE`. A common pattern stores an **expiresAt** property and enforces time checks in all business read paths.

Example creating a session node with a Neo4j DateTime deadline:

~~~cypher
MERGE (s:Session {id: $sessionId})
SET s.userId = $userId,
    s.expiresAt = datetime($expiresAtIso),
    s.revoked = false;
~~~

Here **$expiresAtIso** is an offset ISO-8601 timestamp produced in Java from an **Instant**, such as **2026-11-29T10:30:00Z**. To find active sessions:

~~~cypher
MATCH (s:Session {id: $sessionId})
WHERE s.revoked = false
  AND s.expiresAt > datetime()
RETURN s.userId AS userId;
~~~

**datetime()** uses engine-provided time per Cypher semantics; if the whole system needs a trusted clock or common cutoff across databases, define and verify the time source. Add an index or constraint on **Session.id** to look up nodes by ID instead of scanning a large graph on every session check.

### 8.1. Java Neo4j Driver: Querying with Expiration Checks

~~~java
import java.util.Optional;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class Neo4jSessionReader {
    private final Driver driver;

    public Neo4jSessionReader(Driver driver) {
        this.driver = driver;
    }

    public Optional<String> findActiveUser(String sessionId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (s:Session {id: $id}) "
                        + "WHERE s.revoked = false "
                        + "AND s.expiresAt > datetime() "
                        + "RETURN s.userId AS userId",
                    Values.parameters("id", sessionId)
                );
                if (!result.hasNext()) {
                    return Optional.empty();
                }
                return Optional.of(
                    result.single().get("userId").asString()
                );
            });
        }
    }
}
~~~

This code only **reads and checks validity**; it does not renew or delete the node. **Driver** is a shared resource; short-lived **Session** instances are closed. To renew in Cypher, combine the checks (**not revoked, expiresAt > now**) and the update inside the same appropriate transaction. Add a hard maximum if policy caps total lifetime.

### 8.2. Cleaning Expired Nodes in Batches

A scheduled worker can execute:

~~~cypher
MATCH (s:Session)
WHERE s.expiresAt <= datetime()
WITH s LIMIT 100
DETACH DELETE s;
~~~

Run on a schedule and monitor backlog counts. **DETACH DELETE** deletes connected relationships too; that is an impactful graph decision appropriate only for node types like sessions whose relationships may be dropped. For business nodes like Account, Customer, Contract, or AuditEvent, never apply a generic `DETACH DELETE` job without analyzing referential semantics and retention.

Deletions should be **batch-bounded**, supported by an index on `expiresAt` if workload warrants, monitored for cleanup lag, and idempotently retried. If using an optional utility like APOC's TTL features in a specific deployment, verify compatibility, installation, permissions, and exact behavior; never assume it is an always-present core feature.

## 9. Quick Comparison of TTL and Renewal Across the Four Datastores

| Criterion | Redis | MongoDB | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Typical TTL unit | Key | Document selected by TTL index on Date field | Cell/value written with TTL | Deadline property + application-managed queries/jobs |
| Setting deadline | `EXPIRE`/`PEXPIRE`, `SET EX/PX`, `EXPIREAT` | Write `expiresAt` Date; TTL index `expireAfterSeconds` | `INSERT`/`UPDATE USING TTL`, table default TTL if supported | `expiresAt` DateTime, application logic |
| Renewal | `EXPIRE`/`GETEX`; conditional commands/scripts when complex | Atomic conditional update/transaction per document | Rewrite cells with new TTL; guard against upsert | Conditional Cypher update in a transaction |
| Reading remaining TTL | `TTL`/`PTTL`, codes `-1`/`-2` | Compute from `expiresAt` (if stored) | `TTL(column)` per value | Compute from `expiresAt` |
| Logical expiration | Redis automatically expires keys on access | Application **must filter `expiresAt`** for deadline-exact validity | Expired cells cease to be live per engine mechanics | Application **must filter `expiresAt`** |
| Physical reclamation | Lazy/active expiry; also subject to eviction | Background TTL monitor deletion | Tombstones, compaction | Application- or utility-managed batch delete jobs |
| Specific risks | `SET` dropping TTL, early eviction, hard expiry exceeded on renewal | TTL monitor lag, wrong field type, updates resurrecting documents | Heavy tombstones/compaction, per-cell TTL mismatch, UPDATE upsert | No auto-cleanup, deletes impacting relationships |

**Never build a generic `save(key, value, ttl)` TTL interface assuming every backend behaves like Redis.** If adapters must be swappable, the contract must explicitly state when data becomes expired, whether renewal occurs, whether hard expiry applies, and how read paths behave.

## 10. Concurrency Races: Renewal, Revocation, and Expiration

### 10.1. Race Between Renew and Revoke

~~~mermaid
sequenceDiagram
    participant A as Request A (renew)
    participant B as Request B (logout)
    participant D as Database
    A->>D: Read active session
    D-->>A: active
    B->>D: Revoke session
    D-->>B: revoked
    A->>D: Write new expiresAt without checking revoked
    Note over A,D: Risk of resurrecting session if update lacks conditions
~~~

Solutions:

- Treat **revocation as irreversible** within the lifecycle of the same session ID.
- Place validity checks and TTL updates inside one atomic operation/transaction when the engine permits.
- Use **version/CAS** to prevent stale writes, or maintain versioned tokens if needed.
- If deleting a Redis key represents revocation, avoid **old GET -> SET new key** flows that recreate the same ID after logout; use renewal commands that affect only existing keys.
- When retrying a renewal request, never push lifetime past the hard maximum.

### 10.2. Renewal Must Never Shorten a Deadline

Suppose request A reads at 10:10 and wants to set expiry to 10:40; request B reads at 10:11 and sets 10:41. If B writes first and A writes second using a plain `SET expiresAt`, the deadline shrinks from 10:41 back to 10:40. You can use a conditional **max** per engine, yet still **cap at hard maximum** and never resurrect revoked sessions.

In distributed systems, choice of time units and clock sources affects candidate ordering. Define reconciliation rules for late updates, particularly when reading from lagging replicas.

### 10.3. Grace Periods on Renewal

Some products allow a grace period to avoid dropping sessions due to network jitter. That is a **separate business policy**, not a default property of TTL. When allowing renewal past `expiresAt`:

- Specify whether re-authentication or fresh credentials are required.
- Never allow grace periods to exceed hard expiry or revocation time.
- Check permissions, anomalous activity, and replay protection.
- Keep logic consistent across instances without relying on whether records remain physically uncollected.

For single-use tokens or security OTPs, you should normally **not grant grace by resurrecting an old token**; issue a fresh token with proper verification.

## 11. TTL and Durability: Two Orthogonal Dimensions

The chapter title **Durability and Lifecycle** reminds us that "data with TTL" and "durable data" are not opposites:

- A Redis key with a 24-hour TTL can be lost before 24 hours due to cache eviction, server data loss per persistence settings, or operational mistakes.
- A MongoDB document expiring at 10:30 can stay on disk past 10:30 before the TTL monitor deletes it, and continue appearing in older backups.
- An expired Cassandra value is no longer visible as live data yet still leaves a footprint in tombstones/compaction.
- A Neo4j node with a past `expiresAt` persists until cleanup runs, and queries omitting time filters will still see it.

Therefore, evaluate each separately:

| Requirement | Evaluation question |
| --- | --- |
| **Validity** | Is the value permitted to be used after its deadline? |
| **Visibility** | Do queries still return the value even before physical deletion? |
| **Premature loss** | Under what failures can the engine drop/evict data before TTL? |
| **Recovery** | Can backups/failover bring back expired data? Does the read path re-check? |
| **Complete erasure** | Does data linger in replicas, snapshots, logs, or backups, and what are their retentions? |
| **Auditability** | Must you prove a token lost access, data was destroyed, or records were retained per law? |

For data that must be retained for at least N days, **automatic TTL deletion is unsuitable unless governed alongside retention schedules, legal holds, and backups**. For rebuildable caches, short TTLs and eviction are acceptable. For login sessions, what matters most is **revoking access once expired or revoked**, not merely "was it deleted from the database."

## 12. Structuring Java Architecture for Expiry Policies

A clean design separates:

1. **Domain policy:** defines `issuedAt`, idle timeout, hard lifetime, qualifying touch activity, and expiration rules.
2. **Store adapter:** translates policy into `EXPIRE`/`GETEX`, BSON Date + TTL index, CQL `USING TTL`, or Neo4j DateTime and filter queries.
3. **Application service:** validates permissions, decides creation, renewal, revocation, and handles store error outcomes.
4. **Background cleanup:** if required by the engine, runs bounded batch deletes past deadlines and monitors lag.
5. **Observability/operations:** measures TTL errors, uncollected expired records, active session counts, tombstones, evictions, and processing latency.

~~~mermaid
flowchart TB
    API["API / Consumer / Scheduled Job"] --> S["SessionService"]
    S --> P["ExpiryPolicy: idle + hard deadline + revoke"]
    S --> PORT["SessionStore (business contract)"]
    PORT --> R["Redis adapter: GETEX / script"]
    PORT --> M["Mongo adapter: Date + TTL index + filter"]
    PORT --> C["Cassandra adapter: USING TTL + conditional write"]
    PORT --> N["Neo4j adapter: datetime() + cleanup"]
    CLEAN["Cleanup / reconcile worker"] -.-> PORT
    OBS["Metrics / tracing / audit"] -.-> S
    OBS -.-> CLEAN
~~~

This diagram shows **adapter choices**, not a recommendation to store sessions simultaneously across all four systems. A normal system picks one fitting datastore, adding caches or projections only with justification. If switching backends, write **contract tests** proving identical time policies hold; native TTL behavior is not fully equivalent across engines.

### Suggested Contract

~~~java
import java.time.Instant;
import java.util.Optional;

public interface SessionStore {
    void create(String sessionId, String userId,
                Instant expiresAt, Instant hardExpiresAt);

    Optional<String> findActiveUser(String sessionId, Instant now);

    boolean renewIfActive(String sessionId,
                          Instant now, Instant requestedExpiry);

    void revoke(String sessionId);
}
~~~

This contract is only a skeleton; **renewIfActive** must be implemented by the adapter with explicit concurrency guarantees, capped by `hardExpiresAt`, unable to renew expired/revoked sessions, and with clear `false` semantics. Storing only plain Redis keys without `hardExpiresAt` metadata cannot fulfill this contract with `EXPIRE` alone.

## 13. Monitoring TTL and Cleanup Schedules in Production

To confirm policies work as intended, track at least:

| Metric / signal | Meaning |
| --- | --- |
| **Expired access rejected** | Count of rejected attempts using expired sessions/tokens |
| **Renew success / conflict / refused** | Valid renewals, concurrency races, or rejections due to expiry/revocation |
| **Expiry lag** | Delay between `expiresAt` and physical reclamation, where measurable |
| **Redis evicted keys / expired keys** | Separate premature memory eviction from time-based TTL expiry |
| **MongoDB TTL delete activity** | Whether the TTL monitor keeps up with backlog; write load impact |
| **Cassandra tombstone / compaction pressure** | Cost of TTL-expired data and partition structure |
| **Neo4j cleanup batch count / duration** | Whether cleanup jobs keep pace with node creation and graph growth |
| **Clock skew / invalid expiry values** | Wrong deadlines caused by clock drift or invalid timestamps |
| **Unexpected no-expiry records** | Data expected to carry TTL that lacks expiration |

Never log secret tokens, OTP codes, or sensitive payloads just to debug TTL. Log **masked or hashed operationId/sessionId**, operation type, `expiresAt`, renewal result, timing errors, and correlation IDs per security policy.

### Bulk Simultaneous Expiration

If one million records share the exact same `expiresAt` at minute `:00`, cleanup can trigger write spikes or backlogs. Engine-specific mitigations:

- Redis: spread cache lifetimes using **bounded jitter** when appropriate to prevent stampedes; do not add arbitrary jitter to security deadlines.
- MongoDB: monitor TTL deletes/backlog, batch data in suitable models, and consider separating collections by lifecycle.
- Cassandra: choose aligned TTLs, partitions/buckets, and compaction strategies; monitor tombstones and read latency.
- Neo4j: delete in bounded batches, index `expiresAt` for cleanup filters, and avoid massive graph delete transactions.

If caches expire simultaneously and every request hits the primary datastore, add stampede protection such as concurrency limits, single-flight coalescing, or stale-while-revalidate **only for data permitted to be served stale**. Never apply stale-while-revalidate to expired access-control decisions.

## 14. Testing Plan for TTL, Renewal, and Failures

| Test case | Expected verification |
| --- | --- |
| Valid positive TTL | Data stays live before deadline and unusable from deadline onward |
| Zero, negative, or oversized TTL | Rejected or handled per explicit contract, never silently becoming "no TTL" |
| Boundary timestamp checks | `now == expiresAt` counts as expired; second/millisecond rounding is accurate |
| Fixed TTL | Repeated reads do not extend lifetime |
| Sliding TTL | Valid activity extends lifetime without resurrecting expired sessions |
| Sliding + hard expiry | Late renewals never exceed `issuedAt + maxLifetime` |
| Two concurrent renewals | Deadline never shrinks contrary to policy |
| Renew vs. revoke race | Revoke cannot be undone by an in-flight stale renewal |
| Redis `SET` overwrite | TTL is not accidentally dropped; `-1` keys trigger alerts where needed |
| Redis eviction | Cache misses and premature loss are handled per contract |
| Delayed MongoDB TTL monitor | Queries filtering `expiresAt` still reject expired records |
| Wrong MongoDB field type | Records failing TTL deletion are detected and fixed |
| Cassandra partial-column update | Remaining cells are not assumed to have extended TTLs |
| Large Cassandra TTL reads/deletes | Tombstones and compaction remain within SLO |
| Neo4j cleanup job disabled | Read path still filters expired records; backlog is alerted |
| Failover / backup restore | Restored data does not re-authorize expired sessions or tokens |

### 14.1. Unit Testing Without Waiting on Real Time

Use **Clock.fixed(...)** to test boundaries without `Thread.sleep`:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

Instant issued = Instant.parse("2026-11-29T09:00:00Z");
Instant hard = issued.plus(Duration.ofHours(8));
Instant expires = issued.plus(Duration.ofMinutes(30));

SessionDeadline deadline = new SessionDeadline(
    issued, expires, hard);

Clock before = Clock.fixed(
    Instant.parse("2026-11-29T09:29:59Z"), ZoneOffset.UTC);
Clock atExpiry = Clock.fixed(expires, ZoneOffset.UTC);

if (deadline.expired(before)) {
    throw new AssertionError("Should not be expired before deadline");
}
if (!deadline.expired(atExpiry)) {
    throw new AssertionError("Must expire exactly at deadline");
}

Clock renewalTime = Clock.fixed(
    Instant.parse("2026-11-29T09:20:00Z"), ZoneOffset.UTC);
SessionDeadline renewed = deadline.renew(
    renewalTime, Duration.ofMinutes(30));
if (!renewed.expiresAt().equals(
        Instant.parse("2026-11-29T09:50:00Z"))) {
    throw new AssertionError("Sliding expiry mismatch");
}
~~~

This test verifies **domain logic**, not that engines expire records accurately. Write real integration tests against Redis, MongoDB, Cassandra, or Neo4j covering reads, writes, renewals, races, and cleanup. When testing physical cleanup lag, allow tolerances aligned with asynchronous cleanup; never assert that MongoDB's TTL monitor deletes at the exact millisecond of the deadline.

### 14.2. Bugs That Must Not Be Masked by Sleep

Writing "sleep 30 seconds then GET returns null" only checks a trivial happy path. It misses:

- Renewing a session right as it is revoked.
- Switching BSON Date to String and breaking a TTL index.
- A Cassandra `UPDATE` extending only `payload` while other cells expire.
- Expired Neo4j nodes still returned by unfiltered queries.
- Clock skew between two services expiring sessions too early or too late.
- Restoring a backup containing expired data when adapters forget time checks.

Actively inject faults, fix clocks in unit tests, run concurrent requests, restore snapshots, and measure cleanup under realistic load.

## 15. Case Studies

**Scenario 1 — Redis.** `SET session:42 user-42 EX 1800` creates an expiring key. Another service calls `SET session:42 user-42` to update the value. `TTL` returns `-1`. What happened and how do you fix it?

**Scenario 2 — Sliding TTL.** A session has a 30-minute idle timeout and an 8-hour hard lifetime. After 7 hours and 50 minutes, a new request calls `GETEX EX 1800`. Which policy was violated?

**Scenario 3 — MongoDB.** A document with `expiresAt = 10:00` is still found at 10:00:20. Can we conclude the TTL index is broken? What must the auth API do?

**Scenario 4 — MongoDB.** An adapter saves `expiresAt` as an ISO string instead of a BSON Date. A TTL index exists on that field. What is the risk?

**Scenario 5 — Cassandra.** A row has `user_id` and `payload`, both written with a 30-minute TTL. With 5 minutes left, Java runs `UPDATE ... payload USING TTL 1800` only. Ten minutes later, what can happen?

**Scenario 6 — Cassandra.** An application creates millions of events with very short TTLs. Read CPU and compaction duration rise. What mechanism might be involved?

**Scenario 7 — Neo4j.** A Session node has `expiresAt` in the past, yet `MATCH (s:Session {id:$id}) RETURN s.userId` still returns the user. Where is the bug?

**Scenario 8 — Neo4j.** A session cleanup job uses `DETACH DELETE` on Customer nodes because Customer has an old `expiresAt` field. What graph risk arises?

**Scenario 9 — Concurrency.** Request A reads an active session, request B logs out, and request A updates `expiresAt`. How do you prevent resurrecting the session?

**Scenario 10 — Time.** One service uses `LocalDateTime` in local time to compute deadlines, while another uses UTC `Instant`. What is the consequence and fix?

**Scenario 11 — Durability.** A Redis key has a 24-hour TTL yet is evicted after 2 hours. Was TTL "wrong," or did the application assume a different guarantee?

**Scenario 12 — Retention.** Compliance requires audit data to be kept for at least 90 days and erased across all copies thereafter per policy. Is setting a 90-day database TTL sufficient?

### Suggested Answers

1. `SET` without TTL or `KEEPTTL` cleared the existing deadline per Redis semantics. Use `SET` with the proper TTL or `KEEPTTL` when intending to preserve the old deadline; alert on keys missing expiration.
2. `GETEX` extending by 30 minutes exceeds the 8-hour hard deadline. Compute `min(now + idleTimeout, hardExpiresAt)` atomically, or require re-authentication upon reaching hard expiry.
3. Not necessarily. MongoDB's TTL monitor runs asynchronously in the background, not on exact second boundaries. The API must filter `expiresAt > now` and check revocation on read.
4. TTL indexes require a field of a matching BSON date type; strings may be ignored by the TTL mechanism, leaving expired records uncollected. Store proper Dates/codecs, migrate existing data, and add tests.
5. `payload` stays alive under the new TTL while `user_id` expires, creating a row with inconsistent live/expired cells. Apply a policy renewing all coupled fields together or remodel the table.
6. Short TTLs generate expired data and tombstones, increasing read scan overhead and compaction cost; review partitioning, compaction strategy, repair, and TTL before altering `gc_grace_seconds`.
7. The query ignores `expiresAt` logic; until cleanup runs, the node still exists. Add `expiresAt > datetime()` and revocation checks in the read path.
8. `DETACH DELETE` removes the node along with all attached relationships. Never point session cleanup jobs at core business nodes without evaluating dependencies and retention.
9. Combine `expiresAt`/revoked checks and renewal in a single conditional update or transaction; use version/CAS if needed, and never recreate an old session ID once revoked.
10. Timezone/DST offsets can skew deadlines. Standardize on storing UTC `Instant`, offset ISO-8601 formats, verify clock skew, and inject `Clock` in tests.
11. TTL only specifies intended expiration, not guaranteed survival until the deadline; eviction and persistence are separate mechanisms. Applications must tolerate cache misses.
12. Not sufficient. You must account for legal retention, legal holds, backups/snapshots/replicas, erasure verification, and audits; TTL alone proves neither full erasure across copies nor guaranteed minimum retention.

## Key Takeaways

**TTL is a lifetime policy; `expiresAt` is a deadline; renewal is a conditional business state change.** Redis manages expiry per key via `EXPIRE`/`GETEX`; MongoDB TTL indexes delete documents asynchronously so read paths must filter `expiresAt`; Cassandra TTL applies per written value/cell and carries tombstone costs; Neo4j typically requires an `expiresAt` property plus cleanup jobs. Fixed, sliding, and hard expirations must be explicitly defined, tested against revocation races, and anchored to a consistent time source. TTL also never replaces durability, backups, retention, or proof of thorough deletion. A sound Java application both rejects logically expired data under business rules and manages physical cleanup and recovery within each engine's real constraints.
