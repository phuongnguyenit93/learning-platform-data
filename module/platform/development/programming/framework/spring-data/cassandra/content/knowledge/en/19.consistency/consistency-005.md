# Eventual Consistency and Conditions for Read-After-Write

## 1. The problem: write succeeds, yet an immediate read does not see the data?

Imagine a Spring Boot service using **Spring Data Cassandra** to store a user's display name. The API does:

1. Writes `display_name = "An"` for `user_id`.
2. Cassandra responds that the write succeeded.
3. Another API immediately reads the same `user_id`, yet sometimes still sees the old value.

This sounds unusual if you are used to single-node relational databases, but it can happen when Cassandra reads/writes use a low **consistency level (CL)** and **replicas** are not yet synchronized. In a distributed system, a write acknowledged by some replicas does not mean **every replica** has received and applied that value at the same instant.

This is the starting point for understanding:

- **Eventual consistency**: absent new updates, live and properly synchronized replicas converge toward the same state via Cassandra's reconciliation mechanisms. There is no fixed time bound guaranteeing this happens under every failure.
- **Read-after-write / read-your-writes**: after a completed write, a dependent read must see the just-written data. This is a **business-flow requirement**, not a default guarantee of every CL combination.
- **Tunable consistency**: Cassandra lets you choose how many replicas must respond per operation. This choice trades off latency, responsiveness during node failures, and the consistency the application can reason about.
- **Last-write-wins (LWW)**: Cassandra reconciles cell values by mutation timestamp and related rules, so "written later by user wall-clock time" is not guaranteed to win.
- **Lightweight transactions (LWT)**: a consensus-based conditional write mechanism for protecting certain competing state transitions; its cost and scope differ from regular writes.

This lesson belongs to the **Consistency** chapter in the `SPRING_DATA_CASSANDRA` module: using entity mapping, repositories, `CassandraTemplate`, and CQL to work correctly with distributed data, alongside partition key design, paging, and performance control.

**Learning outcome:** Beyond memorizing `R + W > RF`, learners understand the **formula's assumptions**, pick the right CL per topology/DC, handle timeouts and retries, and test read-after-write behavior on a real cluster.

## 2. Replica model, coordinator, and write/read paths

Suppose a keyspace has **replication factor RF = 3** in one datacenter. By partition key, a row has three replicas, denoted `R1`, `R2`, `R3`.

```mermaid
sequenceDiagram
    participant App as Spring Data / Java Driver
    participant C as Coordinator
    participant R1 as Replica 1
    participant R2 as Replica 2
    participant R3 as Replica 3

    App->>C: Write key=K, CL=ONE
    C->>R1: Mutation
    C->>R2: Mutation
    C->>R3: Mutation
    R1-->>C: ACK
    C-->>App: Write succeeded at CL=ONE
    Note over R2,R3: May not have ACKed or finished applying yet
    App->>C: Read key=K, CL=ONE
    C->>R3: Read
    R3-->>C: Stale version
    C-->>App: May receive stale data
```

This diagram illustrates a **possible scenario**, not a mandatory schedule for every request.

Key points to remember:

1. **Coordinator** receives CQL requests, determines replicas by token/partition key, and coordinates reads/writes.
2. **RF** specifies the target number of data copies the topology/keyspace maintains per partition; RF is not the number of replicas that succeeded in a specific request.
3. **Write CL** specifies how many replicas must ACK before the coordinator reports success to the client. The coordinator generally attempts to send the mutation to the appropriate replicas, not only to `W` replicas.
4. **Read CL** specifies how many responses are required to complete the read request. The coordinator can compare copies and reconcile values according to Cassandra's rules; response count alone does not tell whether data is "newest" by a business clock.
5. A **temporarily slow or disconnected replica** can cause closely spaced reads to observe different states if CL allows completion with a small replica set.
6. **Partition key** determines where data lives. CL cannot locate a record if the query uses the wrong partition key or wrong day bucket.

### Distinguishing "consistency" concepts often lumped together

| Term | Question it answers | Do not infer |
| --- | --- | --- |
| **Eventual consistency** | Can copies converge if synchronization runs and failures are handled? | Does not guarantee a maximum convergence delay in all circumstances. |
| **Read-your-writes** | Does a read after a successful write see at least the written value? | Not provided automatically by every CL. |
| **Monotonic reads** | Does a client that already saw a newer version always avoid seeing an older one on the next read? | Not guaranteed merely because a repository reuses a Java object. |
| **Quorum overlap** | Do the read replica set and write-ACK replica set share at least one common replica? | Not a global transaction or simultaneous sync across all replicas. |
| **Linearizability** | Can operations be ordered into one sequence respecting real-time order? | Cannot be inferred from plain `QUORUM` in all cases. |
| **LWT conditional update** | Are competing write conditions coordinated by a suitable consensus mechanism? | Does not automatically turn multiple partitions/tables into an RDBMS ACID transaction. |

## 3. RF, CL, and required replica responses

### 3.1. Basic consistency levels

| CL | Simple meaning | Key notes |
| --- | --- | --- |
| `ONE` | One eligible replica responds. | Can complete fast, though reads may hit a stale replica. |
| `LOCAL_ONE` | One replica in the **local DC** responds. | Useful for preferring the nearby DC; depends on the driver's local DC config. |
| `QUORUM` | Majority of RF for the operation within the relevant replica scope. | With total RF=3, quorum is 2; in multi-DC, calculated against total RF, not identical to local quorum. |
| `LOCAL_QUORUM` | Majority of replicas in the **local DC**. | With local RF=3, requires 2 replicas in the local DC. |
| `ALL` | All replicas must respond. | Poor availability if any replica is slow or down. |
| `EACH_QUORUM` | Quorum in each DC, primarily for supported write operations. | Not a default choice for reads; understand operation constraints. |
| `ANY` | Write-only level, satisfiable via hinted write in special situations. | Offers **no** read-after-write guarantee; cannot be used as a read CL. |

For a single DC with RF = 3:

```text
RF = 3
QUORUM = floor(3 / 2) + 1 = 2
LOCAL_QUORUM = 2 (when local RF is also 3)
```

If RF = 5, quorum = 3. In an RF = 1 lab, quorum = 1, lacking the fault tolerance of a three-replica cluster.

### 3.2. Where do RF and CL live in configuration?

**RF lives in Cassandra's keyspace/schema**:

```sql
-- ONLY for a single-node DC=dc1 lab:
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};
```

In a test cluster with **at least three live nodes in `dc1`**, a keyspace with RF=3 can be designed with the matching replication policy:

```sql
-- ONLY apply when cluster dc1 has enough nodes and matching topology.
-- Do not run RF=3 on a single-node lab and expect 2/3 quorum behavior.
CREATE KEYSPACE IF NOT EXISTS learning_rf3
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};
```

When changing RF on an existing keyspace with data, sync/repair procedures and placement verification are required; do not treat editing DDL as automatically copying all existing data correctly.

**CL lives on read/write operations** via the CQL client, Spring Data, or the Java Driver. Changing a request's CL **does not alter RF**, create extra replicas, or move a partition to another datacenter.

## 4. Quorum overlap condition: R + W > RF

Let:

- `RF`: number of partition replicas in the **scope under consideration**.
- `W`: number of replicas acknowledging a successful write.
- `R`: number of replicas participating in a successful read response.

In a simple model (**single DC, stable replica set**), two subsets of size `W` and `R` from the same `RF` elements **must overlap** if:

\[
R + W > RF
\]

Why? If two sets are disjoint, their combined size is at most `RF`. When the sum exceeds `RF`, at least one replica belongs to both sets.

### 4.1. Single DC example, RF = 3

| Write CL | W | Read CL | R | W + R | Mandatory overlap? |
| --- | ---: | --- | ---: | ---: | --- |
| `ONE` | 1 | `ONE` | 1 | 2 | **No** |
| `ONE` | 1 | `QUORUM` | 2 | 3 | **No** |
| `QUORUM` | 2 | `ONE` | 1 | 3 | **No** |
| `QUORUM` | 2 | `QUORUM` | 2 | 4 | **Yes** |
| `ALL` | 3 | `ONE` | 1 | 4 | **Yes**, but writes require all replicas |
| `ONE` | 1 | `ALL` | 3 | 4 | **Yes**, but reads require all replicas |

**Common mistake:** `1 + 2 = 3` is **not enough** because the condition requires `> 3`, not `>= 3`.

With `QUORUM + QUORUM`, after an acknowledged write, a quorum read over the **same replica set** must observe at least one ACKed replica. Under appropriate conditions, Cassandra's reconciliation can pick the newly written mutation instead of the old value.

### 4.2. The formula is a set condition, not magic

The statement "`R + W > RF` guarantees read-after-write" is only accurate when stating **its assumptions**:

1. The write **received a successful ACK** at the chosen write CL; not an uncertain timeout state.
2. The read targets the exact same **primary key / partition / column** affected by the write; keyspace and routing are consistent.
3. The replica sets evaluated are **the same set** (or designed to overlap), not mixing local quorums from two different DCs.
4. No **competing** newer write altered the value, nor did a mutation with a **higher** timestamp cause another value to win reconciliation.
5. Clocks/timestamps across writers are managed properly, with no stale mutation carrying a future timestamp and overwriting newer updates.
6. The data has not expired via TTL or been validly deleted; tombstone/repair risks are under control.
7. The read actually executes at the intended CL rather than the application serving data from an out-of-band **cache** lacking invalidation.

Thus, `R + W > RF` describes **response-set overlap**, **not a locking mechanism or linearizable transaction across all clients**.

### 4.3. Multi-DC: do not add counts mechanically

Suppose a keyspace has:

```text
dc1: RF = 3
dc2: RF = 3
total RF = 6
```

A `LOCAL_QUORUM` write in `dc1` requires 2 replicas **in dc1**. A `LOCAL_QUORUM` read in **`dc2`** requires 2 replicas **in dc2**. Those two sets **do not necessarily intersect**, even though both operations are called "local quorum."

Consequences:

- **Same DC**, `LOCAL_QUORUM` write and `LOCAL_QUORUM` read (local RF=3) overlap within that DC under the assumptions above.
- **Different DCs**, never infer instant read-after-write from two separate local quorums; cross-DC replication may lag behind.
- Cluster-wide `QUORUM` and `LOCAL_QUORUM` differ in scope, latency, and availability. Design for the real topology and where the application is allowed to read/write.

Do not try to "fix" a multi-DC app by blindly raising CL; identify **which write/read operation pairs** must see each other and which DC owns that flow.

## 5. Cassandra's write path and what an ACK actually proves

A normal mutation goes through the coordinator to the corresponding replicas. Replicas write to storage structures such as commit log/memtable per engine mechanics and return a response once the operation's conditions are met.

```mermaid
flowchart LR
    A["Client sends mutation<br/>key K, CL=W"] --> B["Coordinator"]
    B --> C["Replica A"]
    B --> D["Replica B"]
    B --> E["Replica C"]
    C --> F["Enough ACKs per CL?"]
    D --> F
    E --> F
    F -->|"Yes"| G["Return write success"]
    F -->|"Not in time"| H["Write timeout / unavailable"]
```

Misconceptions to avoid:

- **ACK at CL=ONE** proves the request met the threshold of one eligible replica; it **does not prove all RF replicas applied it**.
- **ACK at CL=QUORUM** proves the quorum threshold acknowledged; remaining replicas may still lag.
- **ACK at CL=ALL** lowers completion availability when a node fails; it does not make the write a multi-table ACID transaction.
- **Write timeout** means the client did not receive enough acknowledgments within the wait window; it **does not** prove no replica wrote. A request may have partially or fully modified data while the client response lagged.
- A successful write also does not preclude **concurrent updates** to the same key. Timestamp reconciliation rules may make the observed value differ from the business value "sent last."

### Mechanisms helping replicas converge

Cassandra provides several mechanisms to handle diverged replicas, depending on version and config, such as:

- **Hinted handoff**: records a hint in certain cases when a replica temporarily misses a mutation, then attempts replay when appropriate. Hints have time/capacity limits and **do not replace anti-entropy repair**.
- **Read reconciliation/read repair**: when reading multiple replicas, the coordinator can detect differences and act according to strategy/version/schema. Never assume every `SELECT` repairs all replicas.
- **Anti-entropy repair** (for example, `nodetool repair` workflows): synchronizes differences between replicas, especially vital when a node is unreachable for long periods or hints expire.
- **Tombstones/TTL and compaction**: help manage deletions/retention, but compaction **does not replace repair**; mismanaging deletion windows and repairs can resurrect old data under certain conditions.

Eventual consistency is a system property requiring **sound operations**: not a promise that a replica down for days will recover full data automatically without repair/recovery workflows.

## 6. Read path: why ONE can see stale data, and what QUORUM helps with

### 6.1. An example with two reads

Before the write, all three replicas hold:

```text
K = { display_name: "Old Name" }
```

After writing `"New Name"` acknowledged at CL `ONE`, the temporary state might be:

| Replica | Current value |
| --- | --- |
| `R1` | `New Name` |
| `R2` | `Old Name` |
| `R3` | `Old Name` |

A `ONE` read from `R2` can see `Old Name`; a `ONE` read from `R1` sees `New Name`. That "the second request happened after the first request" in the application does not force both requests onto the same replica.

If a `QUORUM` write succeeds on `R1` and `R2`, and then a `QUORUM` read succeeds from any two replicas in the same replica set, they share at least one ACKed replica. Read reconciliation has a basis to select the new value **if it wins by timestamp and there are no competing writes**.

### 6.2. Do not blame Cassandra consistency for stale caches

A response path might look like:

```text
HTTP -> API cache -> Service -> Repository -> Java Driver -> Cassandra
```

If the API reads from Redis, an in-JVM cache, a CDN, or an asynchronously updated search index, raising Cassandra's read CL **does not refresh that cache**. When diagnosing read-after-write issues, verify the request actually hit Cassandra using the same keyspace/query.

### 6.3. Reading multiple columns and multiple partitions is a separate issue

Cassandra reconciles mutations per data cell by timestamp and does not provide a global snapshot transaction across all columns, tables, and partitions by default. For example, updating a profile in table A and a search table in table B: a reader may see A updated while B is still stale.

A quorum read on **one row** does not combine two updates in two tables into one atomic operation. To synchronize multiple read models, design states, event-driven projections, idempotency, and reconciliation appropriately.

## 7. Mutation timestamps and last-write-wins: a frequent source of confusion

Cassandra uses **write timestamps** on cells to resolve competing mutations. Normally, timestamps are represented in microseconds at CQL write time, distinct from a CQL `timestamp` column value (which typically has millisecond precision).

Suppose:

1. Writer A creates mutation `display_name = "A"` with a **larger** write timestamp.
2. Writer B arrives later in wall-clock time, yet writes `display_name = "B"` with a **smaller** write timestamp due to clock skew or an application-supplied older timestamp.
3. Replicas reconcile the mutations and **"A" can win**, even though B received a valid write ACK.

```text
Real-time order: A -----------------> B
Write timestamp: 2_000_000          1_999_000

Winner by timestamp: likely A
```

Therefore:

- `updated_at` is an application-written data column, **not** automatically identical to the write timestamp Cassandra uses for reconciliation.
- `QUORUM` can help readers observe ACKed mutations chosen by reconciliation; it **does not fix clock skew**.
- Avoid relying on unsynchronized client clocks to determine versions of critical data.
- If you need **conditional update ordering by version**, consider `@Version`/optimistic locking and LWT on supported persistence paths instead of just raising CL.
- When backfilling old data using `USING TIMESTAMP`, check impact on new writes: a "future" timestamp can cause old values to keep winning later.

### Do not confuse three kinds of time

| Kind | Example | Role |
| --- | --- | --- |
| **Write timestamp** | CQL `WRITETIME(display_name)` | Reconciles cell values under Cassandra rules. |
| **CQL timestamp column** | `updated_at timestamp` | Business data describing a moment; not a CAS mechanism. |
| **Application time** | `Instant.now()` | Clock where code runs; can drift between instances. |

Using an `occurred_at` column as a clustering key in an events table defines **row identity/ordering in the schema**, not concurrency resolution for writes to the same cell. A value with the newest business timestamp does not necessarily have the highest write timestamp.

## 8. Concrete conditions for designing read-after-write

Below is a sequential checklist for an API that **writes and then reads back the same key**.

### Condition A — The write actually completed

Do not fire an asynchronous write and read right away before its `Future` completes. Wait for a successful write outcome at the required CL before depending on it:

```text
Wrong:
asyncWrite(K, V);
read(K);              // May run before the write finishes

Correct call ordering:
await write(K, V);    // Check result/error
read(K);              // Proceed to verify CL and remaining conditions
```

With reactive Spring Data, **compose** publishers rather than firing two unordered independent `subscribe()` calls. Correct application ordering is a necessary condition, yet **not sufficient** for read-after-write guarantees across replicas.

### Condition B — Choose an overlapping CL pair

In a stable DC with RF = 3, a commonly evaluated policy is:

```text
write CL = LOCAL_QUORUM   -> W = 2 in dc1
read  CL = LOCAL_QUORUM   -> R = 2 in dc1
W + R = 4 > RF(local) = 3
```

The CL pair must be applied **explicitly to both statements**. Do not set CL only on the read while forgetting the write, or assume a repository propagates CL from one request to the next.

### Condition C — Read the exact same data identifier

Be consistent across:

- Keyspace and table name.
- Partition key, including **every component** of a composite partition key.
- Clustering key when accessing a specific row.
- Day/month bucketing rules and timezone.
- Column mapping and converters; check `UUID`, `LocalDate`, `Instant`, and `BigDecimal` types.

A wrong day/bucket sends the query to a different partition; no CL can fix that.

### Condition D — No competing writer alters the expected data

If another writer updates the same key between the write and the read, the result may reflect the **competing mutation**. Reading "the value I just wrote" must be defined by business rules: should a newer version from another actor be accepted, or must conflicts be rejected?

If lost updates are unacceptable, use conditional writes/versioning rather than relying solely on read-after-write under quorum.

### Condition E — Timestamps, TTL, caches, and replica topology are controlled

Check:

- Reasonable write timestamps, no severe clock skew.
- Columns have not expired via TTL or been validly deleted via `DELETE`.
- No intermediate cache/consumer returns stale data.
- Local DC and RF are properly defined.
- Topology/replica placement is not changing during tests without controlled bootstrap/repair.

### Condition F — Handle timeouts and uncertain errors properly

If a write times out, the subsequent read lacks the premise that "the write succeeded." Re-check state by business ID, apply bounded retry/backoff, or use reconciliation.

**In short:** `LOCAL_QUORUM/LOCAL_QUORUM` in one DC helps support read-after-write reasoning, **but conditions A–F must still be controlled**.

## 9. CQL Lab: testing reads/writes across consistency levels

### 9.1. Single-row-by-ID demo table

Create the table in the `learning` keyspace configured in section 3:

```sql
CREATE TABLE IF NOT EXISTS learning.profile_by_user (
    user_id uuid PRIMARY KEY,
    display_name text,
    updated_at timestamp
);

INSERT INTO learning.profile_by_user
    (user_id, display_name, updated_at)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'Initial Name',
    '2026-11-25T01:00:00Z'
);

SELECT user_id, display_name, updated_at
FROM learning.profile_by_user
WHERE user_id = 11111111-1111-1111-1111-111111111111;
```

These operations use a **single partition key**. When a lab only has RF = 1 and one node, you can verify syntax, mapping, and CL selection, but **cannot simulate slow replicas or 2/3 quorum**.

### 9.2. Setting CL in cqlsh

`cqlsh` has its own shell command to set CL for subsequent statements:

```text
CONSISTENCY LOCAL_ONE;
CONSISTENCY LOCAL_QUORUM;
CONSISTENCY QUORUM;
```

These lines are **`cqlsh` commands**, not `WHERE` expressions or schema attributes. Once CL is set, execute `INSERT`/`UPDATE`/`SELECT` normally.

Example:

```sql
UPDATE learning.profile_by_user
SET display_name = 'New Name',
    updated_at = '2026-11-25T02:00:00Z'
WHERE user_id = 11111111-1111-1111-1111-111111111111;

SELECT display_name, updated_at
FROM learning.profile_by_user
WHERE user_id = 11111111-1111-1111-1111-111111111111;
```

With `RF=1` and the single node alive, both `LOCAL_ONE` and `LOCAL_QUORUM` require one replica. Observing immediate read-after-write in a single-node lab is **insufficient evidence** about eventual consistency on an RF=3 cluster.

### 9.3. Observing diverged replicas requires a multi-node cluster

In a **dedicated test environment** with at least three nodes in the same DC and an `RF=3` keyspace:

1. Create a row in an initial state and verify all three replicas are synchronized.
2. Write `display_name` with `LOCAL_ONE`, recording the ACK, where the app reads, and each request's CL.
3. Introduce a slow/disconnected replica scenario **only if permitted in the lab**, then read at `LOCAL_ONE` and observe differences that can occur.
4. Sync/recover the node per the operations runbook and observe data convergence.
5. Repeat with `LOCAL_QUORUM` writes and `LOCAL_QUORUM` reads, comparing replica-set overlap and latency.
6. Test concurrent writes, TTL, or timeouts in a **controlled** manner to illustrate the formula's limits.

Never intentionally shut down nodes or alter RF in shared/production clusters just for an exercise. Failure injection must be planned and coordinated with operations.

## 10. Spring Data Cassandra: setting read CL with QueryOptions

With **Spring Boot 3.x** and the Spring Data Cassandra starter:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
}
```

A basic lab config:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

`schema-action: NONE` keeps schema managed via CQL/migrations. If the app runs in a separate Docker container, `127.0.0.1` points to the app container; use the service hostname in the Docker network. Set local DC to match `system.local`; do not assume `dc1` for every cluster.

### 10.1. Entity mapping

```java
package com.example.consistency.domain;

import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("profile_by_user")
public class UserProfile {

    @PrimaryKey("user_id")
    private UUID userId;

    @Column("display_name")
    private String displayName;

    @Column("updated_at")
    private Instant updatedAt;

    public UserProfile() { }

    public UUID getUserId() { return userId; }
    public String getDisplayName() { return displayName; }
    public Instant getUpdatedAt() { return updatedAt; }

    public void setUserId(UUID userId) { this.userId = userId; }
    public void setDisplayName(String displayName) { this.displayName = displayName; }
    public void setUpdatedAt(Instant updatedAt) { this.updatedAt = updatedAt; }
}
```

`updatedAt` here is **display data**, not a `@Version` column, and does not provide compare-and-set. If the application needs to guard against concurrent updates, choose another approach from section 13.

### 10.2. Repository method accepting QueryOptions

```java
package com.example.consistency.repository;

import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

import com.example.consistency.domain.UserProfile;

public interface UserProfileRepository
        extends CassandraRepository<UserProfile, UUID> {

    @Query(
        "SELECT user_id, display_name, updated_at " +
        "FROM profile_by_user WHERE user_id = ?0"
    )
    Optional<UserProfile> findWithOptions(
        UUID userId, QueryOptions options
    );
}
```

`QueryOptions` is a **special parameter** in Spring Data Cassandra, not bound as `?1`. It lets you apply execution options such as CL, page size, or timeout to the `@Query` statement.

Service:

```java
package com.example.consistency.service;

import java.time.Duration;
import java.util.Optional;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.cql.QueryOptions;

import com.example.consistency.domain.UserProfile;
import com.example.consistency.repository.UserProfileRepository;

public final class UserProfileLookup {

    private final UserProfileRepository repository;

    public UserProfileLookup(UserProfileRepository repository) {
        this.repository = repository;
    }

    public Optional<UserProfile> readAtLocalQuorum(UUID userId) {
        QueryOptions options = QueryOptions.builder()
            .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .timeout(Duration.ofSeconds(3))
            .build();

        return repository.findWithOptions(userId, options);
    }
}
```

**Important:** The code above only shows **read CL**. To evaluate read-after-write, you must control the **write CL** of the corresponding write operation rather than assuming a prior repository `save(...)` used the same CL unless explicitly configured and verified.

## 11. Java Driver: explicitly controlling both write CL and read CL

An easily verifiable illustration performs both writes and reads via a Spring-managed `CqlSession`. The snippet below does not require replacing repositories project-wide; it highlights the **CL pair** on the two statements.

```java
package com.example.consistency.gateway;

import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class ProfileGateway {

    private final CqlSession session;
    private final PreparedStatement upsert;
    private final PreparedStatement findById;

    public ProfileGateway(CqlSession session) {
        this.session = session;

        this.upsert = session.prepare(
            "INSERT INTO learning.profile_by_user " +
            "(user_id, display_name, updated_at) VALUES (?, ?, ?)"
        );

        this.findById = session.prepare(
            "SELECT user_id, display_name, updated_at " +
            "FROM learning.profile_by_user WHERE user_id = ?"
        );
    }

    public void write(UUID userId, String name, Instant updatedAt) {
        session.execute(
            upsert.bind(userId, name, updatedAt)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        );
    }

    public Optional<String> readName(UUID userId) {
        Row row = session.execute(
            findById.bind(userId)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        ).one();

        return row == null
            ? Optional.empty()
            : Optional.ofNullable(row.getString("display_name"));
    }
}
```

Synchronous call flow:

```java
UUID userId = UUID.fromString(
    "11111111-1111-1111-1111-111111111111"
);

gateway.write(userId, "Lan", Instant.now());
Optional<String> name = gateway.readName(userId);
```

**What is controlled in this example?** Both write and read set `LOCAL_QUORUM`. Within the same RF=3 DC, with two successful requests on the same key and no competing writes/anomalous timestamps, we have a basis for read-after-write via quorum overlap.

**What is not guaranteed?** If another writer updates the same key, or the app has a stale cache, or reads hit another DC, the expectation of "returning `"Lan"`" may fail. Nor is there a multi-table transaction merely because both methods live in the same Java class.

### Using @Consistency and default configs?

Depending on the Spring Data Cassandra version, consistency can be set via repository annotations, `CassandraTemplate` options, or driver execution profiles. However, **do not mix multiple policy sources without verifying precedence**.

For a flow relying on read-after-write, document **both actual statements sent** and both CLs, then test behavior under the real RF/DC. If the system has multiple write paths to the same table (repositories, templates, driver, batch jobs), make sure none accidentally bypass the policy.

## 12. Reactive, asynchronous execution, and ordering

A WebFlux/Reactive Cassandra application may create two publishers:

```java
Mono<Void> write = saveProfile(...);
Mono<UserProfile> read = findProfile(...);
```

Key point: if the two publishers are **subscribed independently**, execution order is not assured. Compose the read after the write completes, conceptually like:

```java
return saveProfile(userId, value)
    .then(findProfile(userId));
```

This snippet is **service-layer pseudocode**: both methods must return proper `Mono` types and apply CL policies to each operation using the real API.

Even when `then(...)` enforces ordering at the reactive layer, **CL and quorum assumptions still need to hold**. Conversely, even with the right CL, if the application issues the read before the write completes, an early read can still see the old value.

With the asynchronous Java Driver, chain `CompletionStage`/futures in order; never assume an incomplete callback equals an ACK.

## 13. When do you need @Version or LWT instead of just raising CL?

### 13.1. Lost updates and concurrent writes

Suppose two requests read the same state:

```text
Request A reads version=7 -> wants to change name to "A"
Request B reads version=7 -> wants to change name to "B"
A writes successfully
B writes successfully
```

If both use unconditional CQL writes, Cassandra reconciles by write timestamp. One request can silently **overwrite** the other's change even when both use `QUORUM` for writes and reads.

This is a **concurrency control** issue, not just replication lag. When you need to reject writes based on changed state, consider:

- **Spring Data `@Version`** on persistence paths supporting optimistic locking, tested on your exact Spring Data Cassandra version.
- **LWT** with `IF NOT EXISTS` or `IF version = ...` for conditional writes.
- Append-only/idempotent event designs where suitable for business logic rather than mutating state in place.

### 13.2. CQL condition and the [applied] result

Example table storing an explicit version:

```sql
CREATE TABLE IF NOT EXISTS learning.profile_versioned_by_user (
    user_id uuid PRIMARY KEY,
    display_name text,
    version bigint
);

INSERT INTO learning.profile_versioned_by_user
    (user_id, display_name, version)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'Initial Version',
    1
) IF NOT EXISTS;
```

After reading version `1` and wanting to update to `2`:

```sql
UPDATE learning.profile_versioned_by_user
SET display_name = 'New Version', version = 2
WHERE user_id = 11111111-1111-1111-1111-111111111111
IF version = 1;
```

An LWT command returns a conditional result, typically including the `[applied]` field. If two writers both try moving from `1` to `2`, only one update satisfies the condition during coordination; the failing writer must handle the conflict or re-read.

Example reading the result with the Java Driver:

```java
Row result = session.execute(
    conditionalUpdate.bind(
        "New Version", 2L, userId, 1L
    )
).one();

boolean applied =
    result != null && result.getBoolean("[applied]");
```

Here `conditionalUpdate` is a pre-prepared `PreparedStatement` for `UPDATE ... IF version = ?`; the example focuses on reading `[applied]`, not a complete Java class.

**LWT uses a consensus protocol** and incurs additional latency/cost over regular writes. Normal consistency and **serial consistency** (such as `SERIAL`/`LOCAL_SERIAL`) have distinct scopes; configure both when using conditional operations. LWT provides guarantees within the supported operation/partition scope and does not turn every table into a relational transaction.

### 13.3. @Version does not protect CQL paths that bypass version checks

If a repository uses `@Version` while a backfill job or `CqlSession` executes regular `UPDATE`s, that job can bypass the version condition the repository relies on. When designing optimistic locking, all writers to the same data must obey the protection rules, or out-of-band writers must be explicitly classified.

## 14. Timeouts, retries, and idempotency in read-after-write

### 14.1. Write timeout: it may already have been written

If a client calls:

```text
write(K, V) -> WriteTimeout
```

do not conclude the row does not exist. The coordinator may have timed out before receiving enough ACKs for CL even though some replicas applied the mutation. Retrying with a **new ID** for the same business event can create duplicate records.

A safer workflow:

1. Log/trace with request ID and query fingerprint (avoid logging raw PII).
2. Keep a **stable ID/idempotency key** per business operation.
3. Define bounded retries/backoff based on statement type and evaluated idempotency.
4. When outcome is uncertain, perform a readback/reconciliation at an appropriate CL or conditional write per business rules.
5. Never use a `null` read at low CL as absolute proof that the write never occurred.
6. With LWT, check `[applied]`; LWT timeouts require dedicated verification/recovery strategies.

### 14.2. Read timeout is not "row does not exist"

`ReadTimeout`/`Unavailable` means **a successful result could not be obtained within CL/time limits**, not `Optional.empty()`. At the API layer, distinguish:

| Outcome | Meaning |
| --- | --- |
| Query succeeded, no row | No row found under the used CL/query at that moment. |
| Query succeeded, row has stale value | Possibly due to CL, competing mutations, timestamps, TTL, caches, or wrong key/bucket. |
| `ReadTimeout` | Insufficient responses within deadline; the true value **is unknown** from this error alone. |
| `Unavailable` | Not enough replicas available per CL; changing CL alters the availability/correctness trade-off. |
| `WriteTimeout` | Insufficient write ACKs within deadline; the mutation may have been partially applied. |

Do not catch all Cassandra exceptions and return HTTP `404`: doing so turns a **consistency/availability error** into "data does not exist."

### 14.3. Idempotent is not a decorative label

In the Java Driver, `BoundStatement.setIdempotent(true)` is an **application assertion** allowing the driver to apply retries/speculative execution per policy. It does not make a counter increment or a write generating a new ID idempotent.

Examples:

- A `SELECT` by primary key generally performs no mutation and can be considered idempotent.
- Re-writing the same row with the same data/ID can have suitable retry properties **if** timestamps, TTL, concurrent writes, and mutation semantics are accounted for.
- `UPDATE counter = counter + 1` is not idempotent across repeated executions.
- For `INSERT ... IF NOT EXISTS`, retries must inspect the conditional response and use a stable ID; do not assume "first attempt failed" just because a retry returns `[applied]=false`.

## 15. Relationship to entity mapping, partition keys, and paging

### 15.1. Consistency cannot fix a wrong query schema

Suppose events are stored by:

```sql
PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
```

Reading by `tenant_id` without `event_day` does not specify the full partition. Raising read CL from `LOCAL_ONE` to `LOCAL_QUORUM` does not supply the missing key.

Similarly, if the writer computes `event_day` in UTC while the reader uses `Asia/Ho_Chi_Minh`, the query hits a **different partition**. That is a bucketing/timezone convention bug; CL cannot rescue it.

### 15.2. Paging does not create a consistent multi-page snapshot

An API using `CassandraPageRequest`, `Slice`, or Java Driver paging state reads in chunks. While the client fetches page 2, writers can insert/update/delete data.

- Read CL can strengthen replica consistency **within each request**, but does not create an **immutable snapshot** across all pages.
- Paging state is a token to resume the query; it does not freeze the result set over time.
- Keyset pagination using full clustering keys avoids offset/duplicate-timestamp bugs in many cases, yet is still not a transactional snapshot.
- If consistent exports/audits are needed, consider immutable event models, watermarks/checkpoints, dataset freezing, or dedicated pipelines.

### 15.3. Higher consistency has a cost

| Choice | Can improve | Cost / does not improve |
| --- | --- | --- |
| Write `LOCAL_QUORUM` | More local replicas ACK before reporting success. | Latency/availability can be worse than `LOCAL_ONE`; does not fix clock skew. |
| Read `LOCAL_QUORUM` | Reads/reconciles from a quorum in the local DC. | Costs responses from more replicas; does not create multi-table transactions. |
| `ALL` | High response threshold. | Easily becomes unavailable if one replica lags/fails; do not default for all endpoints. |
| `LWT` | Competing write conditions are coordinated. | Adds consensus, contention, and timeout cost; does not replace data-model design. |
| Proper driver paging | Bounds a single fetch batch. | Does not change CL semantics or fix queries missing a partition key. |

Therefore, measure p95/p99 latency, timeout rate, retries, replica health, and partition size under realistic workloads instead of picking CL by "bigger is better."

## 16. Necessary test scenarios

### 16.1. Functional matrix

| Scenario | Setup/input | Conclusion to verify |
| --- | --- | --- |
| RF=1 lab | `LOCAL_ONE` write/read | Syntax and mapping work; **do not** infer 2/3 quorum. |
| RF=3, W=ONE R=ONE | Same partition, replicas with varying lag | May read stale version after write ACK. |
| RF=3, W=ONE R=QUORUM | `1+2=3` | No mandatory overlap guarantee. |
| RF=3, W=QUORUM R=QUORUM | `2+2=4 > 3` | Overlap exists in a stable replica set; still check timestamps/concurrency. |
| RF=3, W=ALL R=ONE | `3+1=4 > 3` | Overlap exists, but write availability drops. |
| Multi-DC | Write `LOCAL_QUORUM` dc1, read `LOCAL_QUORUM` dc2 | No automatic overlap between two local DCs. |
| Concurrent writers | Two mutations on the same key | LWW may differ from business order; test CAS/LWT if needed. |
| Client clock skew | One mutation has an unusually high write timestamp | Later arrival is not guaranteed to win if its timestamp is smaller. |
| Write timeout | Simulate ACK/network failure in lab | Do not treat timeout as "not written." |
| Read timeout | CL unmet within deadline | Do not turn timeout into empty result/HTTP 404. |
| TTL/delete | Recently written value is deleted/expired | Read-after-write must account for data retention policies. |
| Stale cache | Spring Data read skipped due to cache hit | Cassandra CL does not control cache contents. |
| Composite key | Reader uses wrong zone bucket | Not found even at high CL; fix key/query. |
| Two-page paging | Writer inserts data between two fetches | No automatic snapshot. |
| Conditional update | Two concurrent writers `IF version = ...` | Verify one operation is rejected and read `[applied]`. |

### 16.2. Practice 1: proving the set formula

Given three replicas `A`, `B`, `C`:

- Take write-ACK set `{A, B}`.
- List all two-replica read sets: `{A, B}`, `{A, C}`, `{B, C}`.
- Verify every read set shares at least one element with the write-ACK set.
- Now take a write-ACK set of just `{A}`, and find a disjoint two-replica read set `{B, C}`.

**Conclusion to note:** replica-set intersection explains quorum reads; it is not enough to guarantee update ordering under competing writers.

### 16.3. Practice 2: checking CL in Java

Using `ProfileGateway` from section 11:

1. Write a `display_name` with `LOCAL_ONE` in an RF=1 lab and read back the same ID.
2. Switch both write/read to `LOCAL_QUORUM` and verify operations still run on RF=1 (local quorum equals 1).
3. On an RF=3 test cluster, observe response/latency when one replica is slowed under an approved scenario.
4. Verify `QueryOptions` on the repository read sets the planned CL.
5. Conclude only what the actual topology used can genuinely verify.

### 16.4. Practice 3: timeouts and retries

In an isolated lab, intentionally trigger a controlled write timeout. Record the request ID, write CL, exception, and subsequent read state. Design a retry flow **keeping the same user ID/event ID**, with backoff and a deadline, without issuing a new ID for the same business event.

Without a multi-node lab, simulate timeout conditions in unit tests and **do not** claim that verifies real replication.

### 16.5. Practice 4: lost updates without conditions

Initialize `profile_versioned_by_user` at version=1. Have two processes read version=1 and both send `UPDATE ... IF version=1`. Check `[applied]`; retry the operation from reloaded state rather than overwriting unconditionally.

Compare with two regular CQL `UPDATE`s on the same key: both can be accepted by Cassandra as upserts, with the final record reconciled by timestamp.

## 17. Common failures and diagnostic workflow

| Symptom | Possible cause | What to verify |
| --- | --- | --- |
| Just wrote, yet read still sees old value | W/R do not necessarily overlap; replica lag; cache; competing mutation. | Same keyspace/key/DC? Actual CL? Cache? Write ACK? |
| Used `QUORUM` for read and still surprised | Write `ONE`, or multi-DC, timestamps/contention. | Does `R+W>RF` hold in the exact scope? |
| Write succeeded, but another DC reads stale | Write/read in two DCs with separate local quorums. | Topology and per-DC CL; cross-DC strategy. |
| Higher CL causes many request timeouts | Insufficient responsive replicas, slow network/replicas. | RF, DC, node health, request timeout, CL. |
| Name reverted to old value | Mutation with future write timestamp, client clock skew, competing writer. | `WRITETIME(column)` and source timestamps; all write paths. |
| Added `@Version`, yet legacy rows fail to update | Legacy rows have null version, or another write path bypasses version. | Schema/backfill, Spring Data version mapping, LWT exceptions. |
| Write timed out, retry created duplicate event | Generated new UUID for the same business event. | Idempotency key and retry flow. |
| API returns `404` when cluster errors | Catching every exception into `Optional.empty`. | Separate not-found, timeout, unavailable, and invalid query. |
| Events by day missing | Different partition key/bucket timezone between write and read. | Bucket calculation rules, `LocalDate`, `ZoneId`. |
| Page 2 duplicates or skips rows | Paging state mismatched with query or keyset cursor missing clustering key. | CQL, sort, token, time, and concurrent mutations. |
| Read query too slow | Large partition, heavy tombstones, high CL, many pages. | Query/cluster metrics, limit/page size, table design. |
| Replica down long, data not converging | Expired hints, missing repair, mismanaged tombstones/TTL. | Repair runbook, node lifecycle, deletion windows and retention. |

### Step-by-step isolation workflow

```mermaid
flowchart TD
    A["Read-after-write sees wrong data"] --> B{"Did the write ACK succeed?"}
    B -->|"No / timeout"| C["Uncertain state<br/>reconcile + safe retry"]
    B -->|"Yes"| D{"Same keyspace / partition / DC?"}
    D -->|"No"| E["Fix mapping / bucket / routing"]
    D -->|"Yes"| F{"R+W > RF in the same replica set?"}
    F -->|"No"| G["Re-evaluate read/write CL"]
    F -->|"Yes"| H{"Competing writes / timestamp / TTL?"}
    H -->|"Yes"| I["Handle LWW, versioning, or LWT"]
    H -->|"No"| J["Inspect cache, replica health, repair, and tracing"]
```

Look at **what was actually sent to Cassandra**, not only Java variables. Helpful details include query fingerprint, keyspace, hashed/redacted partition key when sensitive, RF/CL, DC, error codes, ACK timing, version/write timestamp, and whether the request hit a cache. Avoid logging raw personal data or credentials.

## 18. Read-after-write design checklist

- [ ] Identified the **dependent write/read pair** that must see each other, along with table/key and mapping rules.
- [ ] Understood keyspace RF and DCs from real topology, not extrapolated from a single-node lab.
- [ ] Explicitly configured write CL and read CL on **both statements**, not just one side.
- [ ] If relying on quorum overlap, verified `R + W > RF` **within the same replica set/DC scope**.
- [ ] Write completes successfully before the dependent read starts, including in async/reactive code.
- [ ] Accounted for concurrent writes, write timestamps/LWW, clock skew, and tombstones/TTL.
- [ ] Did not confuse quorum overlap with linearizability or multi-partition transactions.
- [ ] Writers use stable IDs/idempotency keys and bounded retry/backoff policies.
- [ ] Write timeouts are treated as potentially **uncertain** states, never assumed "not written."
- [ ] Read timeouts/unavailable errors are not turned into empty results or `404`.
- [ ] Caches, secondary read models, and cross-DC replication have separate update/visibility policies.
- [ ] Evaluated `@Version`/LWT and their costs when protecting against concurrent updates.
- [ ] Designed query-driven schemas, partition keys/buckets, clustering order, and paging independently.
- [ ] Operational processes exist for hinted handoff/anti-entropy repair, TTL/tombstones, and replica health monitoring.
- [ ] Tested on multi-node topologies and failure scenarios in an **authorized environment**, not relying solely on unit tests.
- [ ] Measured/explained latency, availability, and consistency trade-offs against business SLOs.

## 19. References

- [Apache Cassandra — Dynamo / Architecture](https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html): replication, consistency, and Cassandra's read/write mechanics.
- [Apache Cassandra — Consistency](https://cassandra.apache.org/doc/latest/cassandra/architecture/guarantees.html): consistency guarantees and conditions for distributed operations.
- [Apache Cassandra — Data Manipulation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html): CQL INSERT/UPDATE/SELECT and conditional statements.
- [Spring Data Cassandra — Cassandra repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): repository `@Query` and `QueryOptions`.
- [Java Driver 4.x — Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/): bound statement configuration, consistency, and timeouts.

These reference links aid further lookup; when applying to a project, verify against your actual **Cassandra, Spring Data Cassandra, Spring Boot, and Java Driver versions**.

**Conclusion:** Cassandra supports **eventual consistency with tunable consistency levels**, so reading immediately after writing **does not automatically carry the same guarantee in every configuration**. On a stable replica set, a read/write pair with `R + W > RF` guarantees response-set overlap; when the write has completed, reads target the same key, and there are no competing mutations or anomalous timestamps, quorum provides stronger reasoning about observed data. However, **quorum does not replace concurrency control, LWT, idempotency, repair, cache management, partition design, or multi-DC operations**.
