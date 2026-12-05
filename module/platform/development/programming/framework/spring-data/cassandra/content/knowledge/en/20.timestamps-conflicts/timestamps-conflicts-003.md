# Timestamp Generation from Driver or Coordinator

In **Apache Cassandra**, a write operation carries not only values and keys, but also a **write timestamp** to resolve conflicts when multiple data versions reach replicas in different orders. When two operations modify the same data cell, Cassandra generally picks the version with the larger timestamp under the **last-write-wins (LWW)** rule. "Last" here **does not necessarily mean the request that arrived last**, nor does it automatically mean the latest business action: it is the order by **mutation timestamp**.

In an application using **Spring Data Cassandra**, the timestamp source can be the **Apache Cassandra Java Driver on the client** or the **coordinator node on the server**. Beyond those two automatic sources, developers can also specify an explicit timestamp via CQL `USING TIMESTAMP` or the `Statement.setQueryTimestamp(...)` API. Knowing which source is active is essential for explaining bugs such as "update succeeded yet reads still return the old value," "later write lost to earlier write," or "data did not disappear as expected after deletion."

This lesson belongs to the **Timestamps and Conflicts** chapter of the **SPRING_DATA_CASSANDRA** module and connects directly with entity mapping, repositories, `CassandraTemplate`, CQL, consistency, paging, and distributed data modeling operations. The focus is on **timestamp generation from the Driver or coordinator**, precedence order, clock differences, monotonicity limits, and verifying real data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **write timestamp**, CQL `timestamp` column values, event time, and request arrival time at the server.
2. Explain when the **Driver** attaches a timestamp and when the **coordinator** must generate one.
3. State the precedence order among **CQL `USING TIMESTAMP`**, **`setQueryTimestamp(...)`**, **`TimestampGenerator`**, and **server-side generation**.
4. Configure `AtomicTimestampGenerator`, `ThreadLocalTimestampGenerator`, or `ServerSideTimestampGenerator` in Java Driver 4.x.
5. Understand why **microsecond** timestamps and per-process monotonic generation do not create a global ordering across multiple services.
6. Observe actual timestamps with `WRITETIME(...)` and reproduce cases where a larger write timestamp wins even if the request arrived earlier.
7. Recognize the risks of **clock skew**, future timestamps, tombstones, TTL, and backfilled historical data.
8. Explain why **LWT/conditional statements** follow different rules and do not accept regular custom write timestamps.
9. Design retries, consistency, logging, and integration tests suitable for multi-replica Cassandra.
10. Choose safe timestamp management practices for repositories, `CassandraTemplate`, and direct `CqlSession` calls.

## 2. Three Time Concepts Not to Conflate

Suppose a course enrollment application has this table:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student (
    tenant_id uuid,
    student_id uuid,
    enrolled_at timestamp,
    enrollment_id uuid,
    course_id uuid,
    enrollment_status text,
    PRIMARY KEY ((tenant_id, student_id), enrolled_at, enrollment_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, enrollment_id ASC);
```

We easily encounter at least three kinds of time:

| Concept | Example | Purpose |
| --- | --- | --- |
| **Event time** | `enrolled_at` in the primary key | Business occurrence time; also participates in clustering/ordering |
| **Write timestamp** | `WRITETIME(enrollment_status)` | Mutation version used to arbitrate LWW conflicts |
| **Wall-clock / processing time** | Client or coordinator machine clock | Can be used to *generate* a write timestamp if no explicit value is provided |

A CQL value of type `timestamp` is typically used to represent a **business point in time** (CQL `timestamp` has millisecond precision), whereas a mutation's **write timestamp** is represented as an integer in **microseconds since Unix epoch**.

Example:

```text
enrolled_at:
  2026-11-25T09:30:00Z
  The time the student enrolled; stored as table data.

write timestamp of enrollment_status:
  1795599000000000
  An illustrative microsecond value used to decide the value's version.

Date/time the request reached the coordinator:
  May be before or after event time.
  Not automatically equal to the write timestamp when the client sent a timestamp.
```

The microsecond number in the example is an **illustrative value**, not a timestamp read from a live cluster.

**Do not use `enrolled_at` to infer `WRITETIME(enrollment_status)`.** A row might be created at 09:30 while its status transitions from ACTIVE to COMPLETED hours later; the two concepts have different values and purposes.

### 2.1. Units Are a Major Source of Serious Bugs

| Value | Unit / Meaning |
| --- | --- |
| `Instant.toEpochMilli()` | Milliseconds since Unix epoch |
| `System.currentTimeMillis()` | Milliseconds, dependent on OS clock |
| `Statement.setQueryTimestamp(long)` | **Microseconds** since Unix epoch |
| `USING TIMESTAMP 123...` | **Microseconds** since Unix epoch |
| `WRITETIME(column)` | **Microseconds** of the currently stored column value |
| CQL `timestamp` | Point-in-time data type, not a mutation timestamp |

Confusing `milliseconds` with `microseconds` can place data near 1970 or in an unusual future, producing perplexing LWW outcomes.

If you need to convert an `Instant` to microseconds:

```java
import java.time.Instant;

public static long toEpochMicros(Instant instant) {
    return Math.addExact(
        Math.multiplyExact(instant.getEpochSecond(), 1_000_000L),
        instant.getNano() / 1_000L
    );
}
```

This method **truncates sub-microsecond nanoseconds**. Manually calling `Instant.now()` as a write timestamp should be deliberate; when no custom timestamp policy is needed, let the configured driver generator handle it.

## 3. How Does Cassandra Use Timestamps to Arbitrate Conflicts?

Cassandra distributes the same logical partition across replicas according to the keyspace's replication factor. Replicas may receive mutations at different times due to network latency, retries, queues, temporarily unavailable nodes, or writes sent through different coordinators.

Cassandra uses data timestamps to reconcile versions. For regular writes, **the value with the larger timestamp beats the value with the smaller timestamp at the level of the affected cell/column**.

```mermaid
flowchart TD
    A["Client A: status=ACTIVE, ts=100"] --> RA["Replica 1"]
    A --> RB["Replica 2"]
    B["Client B: status=COMPLETED, ts=200"] --> RB
    B --> RA
    RA --> M["Reconciliation by timestamp"]
    RB --> M
    M --> W["Live value: COMPLETED because 200 > 100"]
```

This illustrates **two mutations targeting the same column of the same primary key**. Not every concurrent case in Cassandra turns the entire row into a single version; regular columns can be updated independently.

### 3.1. A Later Write Can Lose to an Earlier Write

Suppose:

```text
09:00:00.000  Writer A sends status=COMPLETED with ts=500.
09:00:00.100  Writer B sends status=ACTIVE    with ts=400.
09:00:00.200  Both operations have been processed by replicas.

Result for that column:
  COMPLETED (ts=500) still wins.
```

Thus, "request B arrived later" is not the winning rule. Only the **effective** timestamp decides the preferred version, aside from specific reconciliation rules when timestamps are equal.

### 3.2. Two Columns Can Win from Two Different Sources

Suppose on the same enrollment:

```text
Writer A: status = COMPLETED, ts=500.
Writer B: teacher_note = "Good progress", ts=450.
```

If each mutation modifies a different regular column, both changes can appear together in the read result. **LWW does not mean the whole row is replaced by whichever write had the highest timestamp.**

This matters when calling `repository.save(...)` on an entity where some properties are `null`: the generated statement type, which columns are actually written, and per-column write timestamps can affect the remaining data.

### 3.3. Equal Timestamps Are Not Something to Create Intentionally

If the same column receives two values with the **same write timestamp**, Cassandra needs a deterministic reconciliation rule. Per Cassandra documentation, tombstones/deletions beat live values in corresponding ties, while between two live values a value comparison rule determines the winner.

**Do not treat tie-breaking as "later write wins" or a business priority rule.** If update order truly matters, use a business ID/version, concurrency control, or appropriate LWT rather than relying on two timestamps happening to match.

## 4. Four Timestamp Sources and Precedence Order

Java Driver 4.x clearly defines the timestamp source precedence for regular mutations:

```mermaid
flowchart TD
    A["Execute Cassandra write statement"] --> B{"Does CQL have USING TIMESTAMP?"}
    B -->|Yes| C["Use explicit timestamp in CQL"]
    B -->|No| D{"Is Statement.setQueryTimestamp() set?"}
    D -->|Yes| E["Use timestamp on the statement"]
    D -->|No| F{"Does TimestampGenerator emit a timestamp?"}
    F -->|Yes| G["Use client timestamp from driver"]
    F -->|No| H["Coordinator generates server-side timestamp"]
    C --> I["Mutation with chosen timestamp"]
    E --> I
    G --> I
    H --> I
```

Precedence table:

| Priority | Source | Decided by whom? | When to use? |
| --- | --- | --- | --- |
| **1 – highest** | CQL `USING TIMESTAMP` | CQL query constructed by application | Writes needing explicit CQL-level timestamps |
| **2** | `Statement.setQueryTimestamp(long)` | Java application / Driver statement | Writes with a specific timestamp without altering CQL text |
| **3** | `TimestampGenerator` | Java Driver configured on session/profile | Normal write path when not overridden |
| **4 – fallback** | Coordinator / server-side timestamp | Cassandra node coordinating the request | Driver sends no timestamp |

**Common misconception:** the coordinator **does not automatically** generate timestamps for every mutation. When the client supplies a valid timestamp, the server uses it according to the statement/operation rules.

This rule applies to regular mutations that permit client timestamps; **conditional writes/LWT are an important exception**, covered in Section 11.

### 4.1. Why Know the Exact Source?

When two Spring Boot instances write to the same key, issues can arise because:

- instance A uses a driver timestamp from a faster-running clock;
- instance B uses a coordinator timestamp with a different clock;
- a `@Query` statement hardcodes `USING TIMESTAMP` in code;
- one service calls `setQueryTimestamp` from event time while another lets the driver generate it;
- a backfill stream writes historical timestamps, which get shadowed by newer mutations with higher timestamps.

Investigating without checking the timestamp source leads to the false conclusion that Cassandra "writes out of order."

## 5. When the Driver Generates Timestamps Client-Side

In Apache Cassandra Java Driver 4.x, **`AtomicTimestampGenerator`** is the default according to driver documentation. It generates client-side timestamps and guarantees **monotonicity within a shared generator instance**, across multiple application threads.

Corresponding Java Driver HOCON example:

```hocon
datastax-java-driver {
  advanced.timestamp-generator {
    class = AtomicTimestampGenerator
  }
}
```

This is a **Java Driver** configuration, not an identically named property in Spring Boot's `application.yml`. How driver configuration is loaded depends on Boot/application wiring, profiles, and how `CqlSession` is constructed. Always verify the effective configuration used by the session.

### 5.1. How Does `AtomicTimestampGenerator` Work?

Idea:

1. Read time from the OS clock or the time source used by the driver.
2. Convert to **microseconds**.
3. If the new time is not greater than the last emitted value, increment the value to preserve monotonicity.
4. Return the timestamp for the new request.

```text
Application A, one CqlSession/AtomicTimestampGenerator:

Request 1  ->  1_800_000_000_000_000
Request 2  ->  1_800_000_000_000_001
Request 3  ->  1_800_000_000_000_002

These values illustrate an increasing sequence,
not data from a real clock.
```

**Limitation:** monotonicity within a generator does not mean global business ordering. Another application instance has its own generator and its own clock; it can emit lower or higher timestamps out of business event order.

### 5.2. Monotonicity Can Cause Timestamps to Drift into the Future

If an application emits more mutations than the number of microseconds the clock can distinguish, or if the **OS clock steps backward**, the generator may artificially increment timestamps to preserve monotonicity.

Consequences:

- Generated timestamps can **run ahead of wall clock** by some margin.
- The driver logs **clock skew/drift** warnings when crossing a configured threshold.
- Another writer with a normal clock can write mutations with lower timestamps and lose conflicts on the same column.
- Monotonic incrementing does not fix clock skew between **two hosts**.

Do not silence the problem merely by suppressing warnings. Check NTP/chrony time sync, host/VM state, request rate, and generator settings first.

### 5.3. `ThreadLocalTimestampGenerator`

The Java Driver also offers `ThreadLocalTimestampGenerator`, which guarantees increasing timestamps **per thread**, rather than across all threads like the shared atomic generator.

```hocon
datastax-java-driver {
  advanced.timestamp-generator {
    class = ThreadLocalTimestampGenerator
  }
}
```

It can reduce contention in some workloads, but **do not switch just for premature optimization** when multiple threads modify the same cell or when the application needs more predictable write ordering within the same process.

Neither generator creates a **global consensus clock** across application instances, JVMs, or multiple datacenters.

## 6. When the Coordinator Generates Timestamps Server-Side

When **no client timestamp is present**, the Cassandra coordinator uses the node's clock to generate a timestamp for the mutation it coordinates.

In Java Driver 4.x, you can request this behavior with:

```hocon
datastax-java-driver {
  advanced.timestamp-generator {
    class = ServerSideTimestampGenerator
  }
}
```

`ServerSideTimestampGenerator` **emits no client timestamp**, leaving Cassandra to assign the value server-side. Equivalently: the Driver chooses **not to supply** a default timestamp, and the coordinator determines the actual timestamp.

### 6.1. Benefits and Limitations

Advantages in some environments:

- Avoids depending on clock skew across many application client hosts.
- Useful when client clocks are hard to control or when centralizing timestamp assignment in Cassandra.
- No custom timestamp-generation logic needed in services.

Limitations:

- **Requests can go through different coordinators.** Clocks across coordinator nodes can also drift.
- Network delay and request scheduling can cause two consecutive calls to receive timestamps out of the client's expected order.
- There is no global guarantee that timestamps increase with business events across all coordinators.
- The cluster still requires time synchronization; server-side does not waive the need for NTP/chrony.

**Server-side generation is not a "strong consistency" solution for event ordering.** It only moves where the timestamp is created; it does not change LWW or add transactions.

### 6.2. Sending Two Sequential Writes from the Same JVM Still Does Not Guarantee Order

Suppose:

```text
Client:
    write 1 -> coordinator A, status PENDING
    write 2 -> coordinator B, status PAID

If clock(B) lags behind clock(A):
    write 2 can receive a lower timestamp than write 1.

Result:
    PENDING can still remain the LWW winner,
    even though the application sent PAID afterward.
```

This illustrates the risk, not a claim that every cluster will fail. Client-side monotonicity can reduce this for requests issued from the **same generator**, though it does not eliminate contention across instances.

## 7. Comparing the Two Timestamp Sources

| Criterion | Driver / client-side | Coordinator / server-side |
| --- | --- | --- |
| Clock used | Client host / driver time source | Coordinator node's clock |
| Java Driver 4.x option | `AtomicTimestampGenerator` (default) | `ServerSideTimestampGenerator` |
| Order within same generator | Atomic guarantees monotonicity within the instance | No client generator to guarantee it |
| Order across multiple clients | **Not guaranteed** | **Not guaranteed** |
| Impact of client clock skew | Yes | Less direct |
| Impact of coordinator clock skew | May affect other mechanisms; TS already set by client | Yes, directly affects assigned timestamp |
| Conditional writes / LWT | Client timestamp not used like regular writes | Server manages per LWT rules |
| Best suited for | Apps with controlled clocks wanting per-session monotonicity | Environments where client clocks are hard to synchronize |
| Risks to monitor | Client drifting into the future, multiple JVMs | Multiple coordinator clocks, request reordering |

### 7.1. Policies Must Be Aligned Across Writers

In a platform with multiple services, you may have:

- a Spring Boot API using the default `AtomicTimestampGenerator`;
- a batch ETL using `USING TIMESTAMP` from historical files;
- an admin tool using `ServerSideTimestampGenerator`;
- a legacy service using a different driver or version.

If all write to **the same primary key and column**, they compete using timestamps from different sources. Therefore, **document the timestamp policy by write path and data type**, rather than picking one config and assuming system-wide consistency.

An intentional policy might be:

- Regular mutations use the default client generator, with NTP and clock-drift monitoring.
- ETL/backfills use explicit timestamps only when genuinely preserving historical versions after verifying semantics.
- Conditional writes use LWT and let the server coordinate timestamps.
- Every writer authorized to mutate production data must follow the same contract for time, versioning, and retries.

There is no single universally right policy. What matters is **consistency and verification of actual write paths**.

## 8. CQL `USING TIMESTAMP`: Highest Override

Cassandra supports specifying a timestamp on eligible mutations.

Examples:

```sql
-- INSERT with an explicit microsecond timestamp.
INSERT INTO learning.enrollments_by_student (
    tenant_id, student_id, enrolled_at, enrollment_id,
    course_id, enrollment_status
) VALUES (?, ?, ?, ?, ?, ?)
USING TIMESTAMP ?;
```

```sql
-- UPDATE with an application-chosen timestamp.
UPDATE learning.enrollments_by_student
USING TIMESTAMP ?
SET enrollment_status = ?
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at = ?
  AND enrollment_id = ?;
```

```sql
-- DELETE using an explicit timestamp.
DELETE FROM learning.enrollments_by_student
USING TIMESTAMP ?
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at = ?
  AND enrollment_id = ?;
```

**Syntax note:** `USING TIMESTAMP` sits in the position specified by CQL for each statement type. Queries with `IF`/LWT have different restrictions; do not copy `USING TIMESTAMP` onto conditional updates.

### 8.1. Can the Timestamp Value Be Bound?

You can use a `?` bind variable for the timestamp in supported CQL statements, instead of interpolating a raw value from a request.

Example with Java Driver:

```java
import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public void updateWithExplicitTimestamp(
        CqlSession session,
        UUID tenantId,
        UUID studentId,
        Instant enrolledAt,
        UUID enrollmentId,
        String nextStatus,
        long timestampMicros) {

    session.execute(SimpleStatement.newInstance(
        """
        UPDATE learning.enrollments_by_student
        USING TIMESTAMP ?
        SET enrollment_status = ?
        WHERE tenant_id = ?
          AND student_id = ?
          AND enrolled_at = ?
          AND enrollment_id = ?
        """,
        timestampMicros,
        nextStatus,
        tenantId,
        studentId,
        enrolledAt,
        enrollmentId
    ));
}
```

This is a method snippet inside a DAO/service class; it assumes a separately configured Cassandra connection and user/tenant authorization at the appropriate layer.

**Never accept arbitrary `timestampMicros` from an HTTP client** allowing callers to set timestamps far in the future. An excessively high value can override subsequent legitimate updates on the same column, causing prolonged data issues.

### 8.2. When Should You Use `USING TIMESTAMP`?

Reasonable scenarios:

- Data migrations/backfills whose policy requires preserving mutation time/version.
- Replaying events in an order confirmed by an authoritative source.
- Testing LWW and tie-breaking in an isolated environment.
- Building a workflow requiring explicit write timestamp control not exposed directly by higher-level abstractions.

Do not use it merely to "make sure new writes win" by adding a huge offset to the clock. Future timestamps can render subsequent updates ineffective until the clock catches up or the data is repaired in a controlled way.

## 9. `Statement.setQueryTimestamp(...)` in Java Driver 4.x

Java Driver 4.x lets you set the timestamp directly on a `Statement` without embedding `USING TIMESTAMP` into the CQL string.

Example:

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public void updateWithStatementTimestamp(
        CqlSession session,
        UUID tenantId,
        UUID studentId,
        Instant enrolledAt,
        UUID enrollmentId,
        String status,
        long timestampMicros) {

    SimpleStatement statement = SimpleStatement.newInstance(
        """
        UPDATE learning.enrollments_by_student
        SET enrollment_status = ?
        WHERE tenant_id = ?
          AND student_id = ?
          AND enrolled_at = ?
          AND enrollment_id = ?
        """,
        status,
        tenantId,
        studentId,
        enrolledAt,
        enrollmentId
    ).setQueryTimestamp(timestampMicros);

    session.execute(statement);
}
```

Points to remember:

- `setQueryTimestamp` takes **microseconds since Unix epoch**.
- For a statement with this value set, the driver **does not need to invoke the generator to determine the effective timestamp** for regular mutations.
- If the CQL itself also contains `USING TIMESTAMP`, **CQL overrides** per precedence rules.
- In driver 4.x, statements follow an **immutable-style** API; setter calls return a new statement (or updated copy per the API), so you must retain the returned value.
- Do not confuse statement timestamps with TTL, page size, consistency level, or clustering key times.

### 9.1. `PreparedStatement` and `BoundStatement`

For frequently executed CQL, `PreparedStatement` avoids repeated preparation:

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement prepared = session.prepare("""
    UPDATE learning.enrollments_by_student
    SET enrollment_status = ?
    WHERE tenant_id = ?
      AND student_id = ?
      AND enrolled_at = ?
      AND enrollment_id = ?
    """);

BoundStatement bound = prepared.bind(
    "COMPLETED", tenantId, studentId, enrolledAt, enrollmentId
).setQueryTimestamp(timestampMicros);

session.execute(bound);
```

This is an **excerpt inside a class that already holds `session` and the input variables**. A prepared statement only defines the query template; each bound execution can receive its own timestamp. Do not share a mutable builder across multiple threads when customizing statements.

**Benefit of `setQueryTimestamp`:** no need to vary CQL text per timestamp, making prepared statement reuse easy. The application remains responsible for choosing timestamps according to policy.

## 10. Spring Data Cassandra: Where Do Timestamps Come From?

A Spring Boot application may use:

```java
public interface EnrollmentRepository
        extends CassandraRepository<EnrollmentByStudent, StudentEnrollmentKey> {
}
```

or:

```java
EnrollmentByStudent saved = repository.save(enrollment);
```

`repository.save(...)` works with Spring Data entity mapping, yet the final mutation is still sent via Java Driver/Cassandra. When no explicit timestamp is set at the Spring Data/CQL/statement layer, **the timestamp is determined by driver or coordinator configuration**.

Mechanically, this holds whether invoked through:

- `CassandraRepository`.
- `CassandraTemplate`/`CassandraOperations`.
- `CqlTemplate`/`CqlOperations`.
- `CqlSession` directly.

The difference is that **each layer exposes different ways to build statements and override timestamps**.

### 10.1. Do Not Assume `@Table` or `@PrimaryKey` Sets the Write Timestamp

Suppose an entity has:

```java
@Table("enrollments_by_student")
public class EnrollmentByStudent {

    @PrimaryKey
    private StudentEnrollmentKey key;

    @Column("enrollment_status")
    private String enrollmentStatus;

    // Constructor and accessors.
}
```

Mapping annotations describe **tables, keys, and columns**, and do not define an LWW timestamp from event time. Adding an `Instant updatedAt` field only creates **a data value**, not an automatic mutation timestamp.

If the application needs to set a specific timestamp, use a write options/statement API supported by your **Spring Data Cassandra version**, or use CQL/Java Driver directly where tight control is needed.

### 10.2. Be Careful with `@Query` and Write Timestamps

`@Query` can declare explicit CQL on a repository method. If using CQL `USING TIMESTAMP` in a write method, verify:

1. The operation's CQL syntax supports timestamps.
2. The method is declared/annotated appropriately for write queries in your Spring Data version.
3. The timestamp parameter is a **microsecond `long`**, not an unconverted `Instant`/millisecond value.
4. Calling the method through the Spring Data repository proxy actually executes the intended CQL.
5. Do not combine `USING TIMESTAMP` with LWT/conditional updates.

Do not assume Spring Data emits write timestamps from an `@UpdatedDate` annotation or auditing callbacks: **auditing fields are separate from Cassandra's internal write timestamps**.

### 10.3. One `CqlSession` Bean Shared Across Write Paths

If `CassandraRepository` and a custom DAO use **the same `CqlSession`/driver profile**, they usually share the same timestamp generator configuration. However, in applications with multiple sessions, clusters, or execution profiles, **configurations can differ**.

For instance, a DAO might specify a `server-side` execution profile while the repository uses the default `atomic` profile. When both write to the same cell, differing timestamp policies interact. Inspect the actual bean graph, profiles, and driver configuration rather than judging solely from `application.yml`.

## 11. LWT: Conditional Updates Are an Important Exception

**Lightweight transactions (LWT)** use conditional statements such as:

```sql
UPDATE learning.enrollments_by_student
SET enrollment_status = 'COMPLETED'
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at = ?
  AND enrollment_id = ?
IF enrollment_status = 'ACTIVE';
```

For conditional writes, Cassandra uses a coordination protocol to determine whether the condition applies. The Java Driver documentation explicitly notes:

- **Explicit CQL `USING TIMESTAMP` is not allowed on LWT**; the server rejects the query.
- Even if the client driver has a generator producing timestamps for an LWT request, **the client timestamp is ignored and the server assigns the timestamp** under the conditional statement protocol.

This means a system using the default `AtomicTimestampGenerator` **does not apply client-timestamp ordering to LWT the same way it does to regular UPDATEs**.

### 11.1. Do Not Use LWT Just to "Keep Timestamps Increasing Properly"

LWT is appropriate when business logic requires conditional concurrency, such as transitioning ACTIVE -> COMPLETED only if the current value is ACTIVE. It has different costs and semantics from regular writes.

Do not enable LWT for every operation just to avoid thinking about clocks. Define your requirements clearly:

- Do you need compare-and-set / preventing unintended state overwrites?
- Is there a business version value to check?
- Can you tolerate LWT's latency/throughput cost?
- Is the condition scoped to a valid primary key and query path?

An LWT on one table also **does not create an ACID transaction across two denormalized projection tables** that the system updates.

## 12. Clock Skew: Seemingly Illogical Lost Updates

Clock skew is divergence between machine clocks. In a system with multiple application instances and coordinator nodes, skew of even a few seconds or minutes directly impacts LWW.

### 12.1. A Client Running 5 Minutes Fast

Suppose:

```text
App A (clock +5 minutes fast):
  Writes status = ACTIVE
  ts = 1_800_000_300_000_000

App B (accurate clock):
  Later writes status = COMPLETED
  ts = 1_800_000_000_500_000

Cassandra:
  ACTIVE has the larger ts, so it wins.
```

Even if the user sees B's update succeed, subsequent reads may still show ACTIVE. **A write acknowledgment does not mean the just-written value is the winner when a higher mutation timestamp already exists.**

Switching consistency from `LOCAL_ONE` to `LOCAL_QUORUM` affects replica participation and visibility, but **does not reverse the winning-timestamp rule**.

### 12.2. Clock Stepping Backward While `AtomicTimestampGenerator` Runs

When the host clock steps backward, the generator can continue emitting increasing values from the last timestamp to preserve in-process monotonicity. If the gap is large, timestamps can **drift into the future** relative to the new clock, and the driver may log warnings.

Operational actions:

1. Configure NTP/chrony and monitor time sync on both client hosts and Cassandra nodes.
2. Monitor clock skew/drift warnings from the driver.
3. Inspect VM/container host clocks and suspend/resume events.
4. Do not arbitrarily reset or swap generators just to "clear warnings" when data already has future timestamps.
5. Check other writers and any manual `USING TIMESTAMP` usage.

### 12.3. Not Every Event Order Is Physical Wall-Clock Order

Two services can process events out of order:

```text
Event #20: status = COMPLETED, processed first.
Event #19: status = ACTIVE, processed late.

If both use "now" on each service as the timestamp:
  event #19 processed later can get a larger ts than event #20.
```

That is a **business ordering bug**, not merely clock skew. Neither automatic client timestamps nor server timestamps solve it. You need per-aggregate versions/sequences, ordered event processing, or conditional updates if state must follow a state machine.

## 13. How Do TTL, NULL, and Tombstones Relate?

Mutation timestamps affect not only two live values, but also deletions and replica reconciliation.

### 13.1. `DELETE` and Tombstones

Cassandra writes a **tombstone** for deletions so replicas know old data was deleted. A tombstone with a higher timestamp than a live value shadows that older value on reads.

Example:

```text
T1: status = ACTIVE, write ts=100.
T2: DELETE status, write ts=200.
T3: A stale request writes status = ACTIVE, write ts=150.

During reconciliation:
  Tombstone ts=200 beats live value ts=150.
  The column remains deleted.
```

This explains why a "successful" write may fail to make a column reappear if a newer tombstone exists.

**Do not use an overly low fixed timestamp to "restore" data** when a higher-timestamp tombstone exists. Handle recovery via proper migrations or business rules.

### 13.2. Writing NULL Can Mean Deletion

In Cassandra, `UPDATE table SET column = null ...` deletes a regular column rather than storing a relational-style null object.

If a PATCH API omits the `status` field, do not map it to CQL NULL when the goal is to keep the existing status. Distinguish clearly:

| Request meaning | Desired mutation |
| --- | --- |
| Field omitted | Leave column untouched / use UNSET where appropriate |
| Valid status provided | Write value with effective write timestamp |
| Explicit null to clear (if permitted) | Deletion/tombstone mutation per contract |
| Must check state before writing | Conditional statement/LWT or version check |

Converters and repository mapping can blur the distinction between "not sent" and "sent as null" on partially populated entities. Inspect the actual CQL before using `save(...)` for partial updates.

### 13.3. TTL Is Data Lifecycle, Not Business Ordering

TTL lets data expire and eventually be treated as deleted. TTL/expiration depends on wall-clock time and Cassandra's storage logic; it does not resolve conflicts between two mutations carrying business-event timestamps.

Do not use TTL as a way to "wait out a future timestamp." A record with an erroneous timestamp must be diagnosed and repaired under a clear data policy, rather than waiting passively.

## 14. Verifying with `WRITETIME(...)` and CQL

Cassandra provides `WRITETIME(column)` to inspect the write timestamp of an eligible column. Using the example table:

```sql
SELECT enrollment_status,
       WRITETIME(enrollment_status) AS status_write_ts
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at = ?
  AND enrollment_id = ?;
```

`status_write_ts` is the microsecond timestamp currently attached to the column value, **not** the event's `enrolled_at`. For a deleted column with no live value left, the output should not be interpreted as the tombstone's timestamp just by looking at `WRITETIME`; specialized inspection tools may be needed depending on the investigation goal.

Some limitations:

- `WRITETIME` applies to **supported regular/static columns**, not as a direct write-timestamp lookup for **primary key** components.
- Watch for collection types, counters, and version-specific support.
- The timestamp changes whenever a newer mutation wins a conflict; it is not a complete audit trail.
- `WRITETIME` only reflects **the currently readable winner**, not every mutation ever sent.

### 14.1. Conflict Test Example with Explicit Timestamps

Create a test row with its full key, then write two values to the same column:

```sql
-- UUID/timestamp keys are test fixtures.
UPDATE learning.enrollments_by_student
USING TIMESTAMP 1700000000000200
SET enrollment_status = 'COMPLETED'
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND student_id = 22222222-2222-2222-2222-222222222222
  AND enrolled_at = '2026-11-25T09:00:00Z'
  AND enrollment_id = 33333333-3333-3333-3333-333333333333;

-- Later statement with a smaller timestamp.
UPDATE learning.enrollments_by_student
USING TIMESTAMP 1700000000000100
SET enrollment_status = 'ACTIVE'
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND student_id = 22222222-2222-2222-2222-222222222222
  AND enrolled_at = '2026-11-25T09:00:00Z'
  AND enrollment_id = 33333333-3333-3333-3333-333333333333;
```

Read back:

```sql
SELECT enrollment_status,
       WRITETIME(enrollment_status) AS write_ts
FROM learning.enrollments_by_student
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND student_id = 22222222-2222-2222-2222-222222222222
  AND enrolled_at = '2026-11-25T09:00:00Z'
  AND enrollment_id = 33333333-3333-3333-3333-333333333333;
```

Expected result when no other mutations compete:

```text
enrollment_status = COMPLETED
write_ts          = 1700000000000200
```

This is an **intentional CQL test**; never reuse production UUIDs/keys. Pick test timestamps in an isolated environment and clean up fixtures afterward.

### 14.2. Always Trace the Write Source When Inspecting Timestamps

If `WRITETIME` returns an unexpectedly large or unusual value, check:

1. Is there an explicit `USING TIMESTAMP` clause?
2. Is `setQueryTimestamp` used in a custom DAO or event replay?
3. Does the driver use `AtomicTimestampGenerator` or `ServerSideTimestampGenerator`?
4. Are there multiple `CqlSession` instances or execution profiles?
5. Are NTP/chrony and host clocks skewed?
6. Did a backfill/restore write old or future timestamps?
7. Was data deleted/tombstoned while an old write retried?

**Do not draw conclusions solely from HTTP request log order** without checking the actual mutation timestamps.

## 15. Units and Timestamp Policy in Java

### 15.1. Avoid Imprecise Conversions

The snippet below has the right unit when multiplied by `1_000`, yet keeps only millisecond precision:

```java
long micros = System.currentTimeMillis() * 1_000L;
```

If multiple mutations happen within the same millisecond, they can produce duplicate timestamps. That is why the Java Driver has a dedicated generator; **do not replace it with `System.currentTimeMillis() * 1000` on every request**.

Also never pass `Instant.toEpochMilli()` directly to `setQueryTimestamp`, because that API expects **microseconds**, not milliseconds.

### 15.2. Do Not Equate Event Time with Write Timestamp

You may need to store an event from 2020 into Cassandra in 2026. If an ETL job uses **2020 event time as the write timestamp**, while the same key's column already has a 2026 update, the historical mutation can lose and fail to appear.

In many cases, the right strategy is:

- Store `event_occurred_at`/`enrolled_at` as **business data**.
- Use the current driver/coordinator timestamp for **when the data was written**.
- If versioning by event sequence is required, use an explicit version field and controlled pipeline.
- Use explicit write timestamps for historical replays only if the reconciliation model is specifically designed for it.

### 15.3. A Larger Timestamp Is Not "More Correct"

LWW compares timestamp numbers; it does not know which business value is logically newest. Writing huge timestamps to "force an update" can block future valid mutations from winning.

If you must repair a record holding an abnormal timestamp, determine:

- The currently winning value/tombstone and its timestamp.
- Which writers are still active.
- The impact of issuing a corrective mutation at a new timestamp.
- Effects on TTL, backups, replicas, and other projection tables.

Ad-hoc fixes using huge timestamps without a plan are strongly discouraged.

## 16. Retries, Idempotency, and Consistency

### 16.1. A Timeout Does Not Mean the Mutation Did Not Happen

Cassandra may have written to some replicas while the client timed out before receiving enough acknowledgments. A subsequent retry can issue **a new mutation**.

With the same primary key, if the retry uses a new timestamp, its value can beat the previous attempt. That often works for simple idempotent upserts, but does not automatically guarantee correctness for:

- Multiple state-changing events processed out of order.
- Counters or non-idempotent operations.
- Update commands with side effects outside Cassandra.
- Writes across multiple denormalized projection tables.
- Retries that generate a new UUID or clustering timestamp.

In particular, **a timestamp generated for a retry attempt** should not be treated as the business version of the original event.

### 16.2. Keep Primary Keys Stable for the Same Event

An enrollment with a stable `enrollment_id` and unchanged `enrolled_at` targets the same primary key on retry. Generating a new ID per retry causes Cassandra to store multiple duplicate business rows, and per-cell LWW **cannot merge rows under different keys**.

Safe design:

1. Generate the event/enrollment ID once.
2. Define valid domain versions or state transitions.
3. Make handlers idempotent by event ID.
4. Use a consistent write timestamp policy across writers.
5. Reconcile denormalized projection tables that may be written asynchronously.

### 16.3. Consistency Does Not Decide the Winner

`LOCAL_ONE`, `LOCAL_QUORUM`, and other levels change how many replicas must acknowledge reads/writes. They **do not** make Cassandra choose a lower-timestamp value when a valid higher-timestamp mutation already exists.

Stronger consistency can reduce stale reads caused by replication lag, but **cannot replace business concurrency/ordering logic**.

### 16.4. Two Denormalized Tables Still Require Separate Synchronization

Suppose the system maintains:

```text
enrollments_by_student
students_by_course
```

When an event updates status, the two tables may be written at different times. Using the same write timestamp for both tables **does not make them an ACID transaction**; a failure between the two writes can leave one table out of date.

You still need bounded retries, an event log or durable outbox/workflow, reconciliation, and a clear source-of-truth policy.

## 17. System Clocks and Production Operations

### 17.1. What to Monitor

| Signal | Risk if ignored | Appropriate action |
| --- | --- | --- |
| Out-of-sync NTP/chrony on app hosts | Client timestamps do not compare reliably against other writers | Check clock offset and sync health |
| Coordinator clock drift | Server-side timestamps lack expected ordering | Fix time synchronization on Cassandra nodes |
| Driver `MonotonicTimestampGenerator` drift warning | Generator may emit future timestamps | Investigate clock rollbacks / load |
| `WRITETIME` far ahead of current time | Future mutations can shadow valid updates | Identify write source and remediate per policy |
| Update succeeds yet value stays stale | Write lost to higher timestamp or shadowed by tombstone | Check `WRITETIME`, deletes, and conflicts |
| Rising timeouts/retries | Duplicate and out-of-order mutations | Review retry policy and idempotency |
| Projection lag | Denormalized read tables out of sync | Monitoring, reconciliation, and retries |
| Increasing tombstone warnings | Heavy deletes/TTLs slowing reads | Check retention, compaction, and partitions |
| Driver version/config change | Timestamp source changes after deploy | Regression tests and effective config checks |

Do not inspect timestamps on the JVM alone. When using server-side generation, the **coordinator clock** directly supplies mutation timestamps, so investigations must include Cassandra nodes too.

### 17.2. Configuration Drift Across Environments

Dev may use the default `AtomicTimestampGenerator`, staging may configure `ServerSideTimestampGenerator`, and production may define multiple execution profiles. Simple functional tests can pass in all three while conflict behavior diverges under load.

Pre-deployment checklist:

- Record the effective timestamp generator class per session/profile.
- Verify Java Driver and Spring Data Cassandra versions.
- Audit methods calling `setQueryTimestamp` or CQL `USING TIMESTAMP`.
- Review LWT conditions and timestamp constraints.
- Verify NTP/clock drift on clients and coordinators.
- Include timestamp conflict and retry cases in the test suite.

### 17.3. Bounded Query Tracing and Logging

When debugging, log a **request ID**, appropriately masked/hashed entity keys, query type, timestamp source, execution profile, latency, and exception class.

**Never log raw sensitive data** or CQL interpolated with tenant/user PII just to verify timestamps. Do not enable heavy cluster-wide tracing during a high-load production incident; use sampling and targeted diagnostics.

## 18. Testing the Difference Between Driver and Coordinator

A unit test converting `Instant` to microseconds does not prove which source Cassandra actually uses for timestamps. You need **integration tests** against real Cassandra, such as Testcontainers or an isolated test cluster.

### 18.1. Testing Explicit Timestamps and LWW

Setup:

1. Create `enrollments_by_student`.
2. Choose dedicated test UUIDs/primary keys.
3. Write `status=COMPLETED` at `ts=200` (using a valid microsecond timestamp in the test environment).
4. Write `status=ACTIVE` at `ts=100`.
5. Read `enrollment_status` and `WRITETIME(enrollment_status)`.
6. Verify `COMPLETED` and `ts=200` win.
7. Write at `ts=300` and verify the new value wins.
8. Clean up fixture data and avoid timestamps far in the future on shared clusters.

The values 100/200/300 in this outline denote **relative ordering**; do not use them as production Unix epoch timestamps—test code should use controlled, realistic microsecond values.

### 18.2. Testing Writes with `Statement.setQueryTimestamp`

Test body (assuming `session` and key variables exist):

```java
long base = 1_700_000_000_000_000L;
long newer = base + 200L;
long older = base + 100L;

session.execute(
    SimpleStatement.newInstance(
        """
        UPDATE learning.enrollments_by_student
        SET enrollment_status = ?
        WHERE tenant_id = ? AND student_id = ?
          AND enrolled_at = ? AND enrollment_id = ?
        """,
        "COMPLETED", tenantId, studentId, enrolledAt, enrollmentId
    ).setQueryTimestamp(newer)
);

session.execute(
    SimpleStatement.newInstance(
        """
        UPDATE learning.enrollments_by_student
        SET enrollment_status = ?
        WHERE tenant_id = ? AND student_id = ?
          AND enrolled_at = ? AND enrollment_id = ?
        """,
        "ACTIVE", tenantId, studentId, enrolledAt, enrollmentId
    ).setQueryTimestamp(older)
);

Row row = session.execute(
    SimpleStatement.newInstance(
        """
        SELECT enrollment_status,
               WRITETIME(enrollment_status) AS ts
        FROM learning.enrollments_by_student
        WHERE tenant_id = ? AND student_id = ?
          AND enrolled_at = ? AND enrollment_id = ?
        """,
        tenantId, studentId, enrolledAt, enrollmentId
    )
).one();

assertThat(row).isNotNull();
assertThat(row.getString("enrollment_status"))
    .isEqualTo("COMPLETED");
assertThat(row.getLong("ts")).isEqualTo(newer);
```

This is an **integration test body snippet**: it requires importing `SimpleStatement`, `Row`, `assertThat`, setting up `session` and fixtures, and creating the keyspace/table. The test uses an explicitly **higher** timestamp to win followed by a **lower** one to verify LWW without depending on the current wall clock.

### 18.3. Testing the Server-Side Generator

To verify actual server-side timestamps:

1. Create a dedicated test `CqlSession` configured with `ServerSideTimestampGenerator`.
2. Write a regular column without `USING TIMESTAMP` and without `setQueryTimestamp`.
3. Query `WRITETIME(...)` to read the generated timestamp.
4. Check that the value falls within an expected tolerance of the cluster's clock.
5. Ensure no other writer competes on the same key during the test.

**You cannot prove the timestamp source merely by seeing a microsecond number close to the current time**: client-side driver timestamps are also close to wall clock. Tests must **explicitly control and verify the generator/session configuration** first.

### 18.4. Testing the Client-Side Generator

Similarly, use `AtomicTimestampGenerator` in a test session without statement or CQL overrides. You can test monotonic timestamp generation at the **unit level** (against the configured generator itself) and verify persistence with `WRITETIME` at the **integration level**.

Do not rely on a quick two-service test to claim global ordering. Two JVMs or two coordinators can have different clocks and latencies; monotonicity in each generator is a **local** property.

### 18.5. Minimum Test Matrix

| Scenario | Outcome to verify |
| --- | --- |
| Default driver | `AtomicTimestampGenerator` is used when no override exists |
| Coordinator / server-side | No client timestamp sent; server assigns mutation timestamp |
| `USING TIMESTAMP` | Overrides statement/generator timestamp per precedence |
| `setQueryTimestamp` | Overrides generator when CQL lacks `USING TIMESTAMP` |
| Higher value written first, lower second | Higher-timestamp value still wins |
| Two columns updated independently | Each column keeps the winner for its own timestamp |
| Equal timestamps | Does not depend on arrival order; tie behavior explicitly assessed |
| LWT + `USING TIMESTAMP` | CQL rejected per conditional-write restrictions |
| LWT + client generator | Server manages timestamp; generator does not override it |
| DELETE and stale write | Tombstone can shadow older live value |
| Retry with same primary key | No extra rows created due to retry |
| Clock skew across writers | Risk of future timestamps identified |
| Historical backfill | Does not unintentionally overwrite newer data or silently lose |
| `WRITETIME` on regular column | Read in correct microsecond unit |
| Multi-replica consistency | Tested on representative topology, not concluded from one node |

## 19. Common Pitfalls

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| UPDATE succeeds yet status stays stale | New mutation has lower timestamp than winning version | Read `WRITETIME`, check timestamp source |
| Column timestamp differs from now by minutes | Client clock skew, generator drift, or explicit timestamp | Check NTP, driver warnings, CQL/statements |
| Driver config changed yet writes keep old TS behavior | `USING TIMESTAMP` or `setQueryTimestamp` override | Verify precedence per statement |
| `Instant.toEpochMilli` passed to `setQueryTimestamp` | Millisecond/microsecond unit mismatch | Convert accurately to microseconds |
| Server-side chosen yet reordering still happens | Multiple coordinator clocks / network delays | Sync clocks, use business versions or LWT |
| Atomic chosen yet two services conflict | Monotonicity applies only within one generator instance | Use system-wide policy and business ordering |
| Adding `USING TIMESTAMP` to LWT fails | Conditional writes forbid explicit timestamps | Remove custom timestamp; use LWT properly |
| Re-writing after delete does not appear | Tombstone timestamp is newer than live mutation | Check delete/`WRITETIME` and recovery policy |
| Retries create duplicate enrollments | New primary key generated each attempt | Derive stable ID/time per event |
| `@Table` has `updatedAt` yet LWW differs | Date field is not the write timestamp | Inspect write paths and query timestamps |
| Two denormalized tables return different data | One projection missed an update/reconciliation | Events/retries/reconciliation |
| Changing consistency fails to resolve conflict | Consistency does not change LWW rules | Fix timestamp policy / business versioning |
| Single-node Testcontainers passes, prod differs | Multi-writer / multi-coordinator clocks differ | Test realistic topology; monitor clock skew |
| Bug after backfill | ETL used historical/future overriding timestamps | Plan replays and migrations carefully |
| Equal timestamps yield surprising winner | Tie-breaking ignores arrival order | Avoid colliding timestamps; use business versions |

### Investigation Procedure

1. Identify the exact **primary key and column** showing unexpected results.
2. Check `WRITETIME(column)` if the column still has a live value.
3. Inspect the actual CQL/statement for `USING TIMESTAMP` or `setQueryTimestamp`.
4. Check the **generator** and execution profile on each `CqlSession`.
5. Check clocks on **client hosts and coordinators**.
6. Determine whether another writer, backfill, delete, or TTL is interacting with the key.
7. Reproduce with **two explicit-timestamp mutations** in a test cluster.
8. Fix the **root cause** (clock, policy, version, retry), rather than merely increasing timeouts or consistency.
9. Add regression tests and post-deploy monitoring.

## 20. Hands-On Exercises

Given the table:

```sql
CREATE TABLE learning.progress_by_student (
    tenant_id uuid,
    student_id uuid,
    course_id uuid,
    completed_lessons int,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, student_id), course_id)
);
```

The system has two Spring Boot instances and one historical import job. Writers may use `CassandraRepository`, `CassandraTemplate`, or direct `CqlSession` calls.

Answer the following:

1. Must the write timestamp of `completed_lessons` equal the `updated_at` value? Why or why not?
2. If Driver 4.x uses the default `AtomicTimestampGenerator`, where is the clock source?
3. If switched to `ServerSideTimestampGenerator`, which node generates the timestamp?
4. Write the precedence order among `USING TIMESTAMP`, `setQueryTimestamp`, generator, and coordinator.
5. What unit does `setQueryTimestamp(1700000000000000L)` expect? How does it differ from `Instant.toEpochMilli()`?
6. Does one Atomic generator's monotonicity guarantee that writer B on another JVM always emits a higher timestamp than writer A?
7. If coordinator A runs 2 minutes ahead of coordinator B, are two server-side requests sent in order guaranteed to win in that order?
8. Why can writing `completed_lessons=10` at ts=200 followed by `completed_lessons=5` at ts=100 still read back 10?
9. If `completed_lessons` has `WRITETIME=300` and code sends a new mutation at ts=250, what will the outcome be?
10. How do `WRITETIME(updated_at)` and the `updated_at` value describe two different times?
11. Why can't an arbitrary `USING TIMESTAMP` be sent on an LWT `UPDATE ... IF ...`?
12. If progress must only increase monotonically, is LWW timestamp alone a complete solution? What domain/conditional-update mechanism is needed?
13. When a PATCH API omits `completed_lessons`, why must it not write NULL into the column?
14. If a DELETE has a higher timestamp than INSERTs, why can re-writing with an older timestamp fail to make the data visible?
15. Why does switching from `LOCAL_ONE` to `LOCAL_QUORUM` not automatically fix timestamp clock skew?
16. When replaying a historical event from 2020 in 2026, how should you separate event time from write timestamp?
17. Which test proves Driver 4.x is not using the coordinator when the generator is emitting timestamps?
18. Which metrics/logs help detect future timestamps?
19. When two read tables duplicate data, is sharing the same write timestamp enough to guarantee atomicity between them?
20. If business logic requires strict state ordering across multiple writers, why do you need versioning or LWT instead of relying solely on physical timestamps?

**Hint:** Mutation timestamps are in microseconds and reconcile data per cell/column. Driver 4.x defaults to `AtomicTimestampGenerator`, which is monotonic within one generator, not cluster-wide. Without a client timestamp, the coordinator generates one. CQL `USING TIMESTAMP` has higher priority than `setQueryTimestamp`, then generator, and finally server. LWT has its own timestamp handling. `WRITETIME` inspects live column versions; consistency does not alter LWW rules.

## 21. Pre-Deployment Checklist

- [ ] Distinguished **event time**, **CQL timestamp type**, and **write timestamp**.
- [ ] Identified the exact timestamp source for every write path.
- [ ] Checked the default `AtomicTimestampGenerator` or configuration overrides.
- [ ] Understood when the coordinator generates timestamps.
- [ ] Avoided confusing milliseconds/nanoseconds with **microseconds** in CQL/Driver.
- [ ] Prevented HTTP clients from arbitrarily picking future timestamps.
- [ ] Enabled NTP/chrony time sync on application hosts and Cassandra nodes.
- [ ] Monitored clock skew / driver drift warnings.
- [ ] Avoided relying on local monotonicity for system-wide business ordering.
- [ ] Established a clear policy for `USING TIMESTAMP` and `setQueryTimestamp`.
- [ ] Avoided attaching arbitrary timestamps to LWT/conditional writes.
- [ ] Handled tombstones, NULLs, TTLs, and partial updates properly.
- [ ] Used stable business keys on retries with proper idempotency.
- [ ] Identified the source of truth and reconciliation for denormalized tables.
- [ ] Verified `WRITETIME(...)` on regular columns against real Cassandra.
- [ ] Added tests for high/low timestamp conflicts and multiple writers.
- [ ] Avoided treating consistency levels as a fix for incorrect write timestamps.
- [ ] Planned migrations/backfills so historical versions do not unexpectedly shadow or get shadowed.
- [ ] Documented effective driver/Spring Data/cluster versions and execution profiles.

## 22. Key Takeaways

**Where Cassandra timestamps come from depends on the write path.** In Java Driver 4.x, `AtomicTimestampGenerator` generates client-side microsecond timestamps by default; if the driver sends no timestamp, the coordinator generates one server-side. Explicit **CQL `USING TIMESTAMP`** has highest priority, followed by **`Statement.setQueryTimestamp()`**, then the **driver generator**, and finally the **coordinator**.

**Last-write-wins does not mean the last-arriving request always wins.** A column's winner depends on its write timestamp and tie-breaking rules when timestamps match. Clock skew, future timestamps, and multiple writers using different policies can cause a newer update to lose to an older version. Monotonicity within one JVM is not global order.

**Spring Data mapping, consistency, and paging do not automatically resolve timestamp conflicts.** When business logic requires strict ordering or preconditions, design versions/sequences, appropriate LWTs, idempotency, and reconciliation. Measure timestamps with `WRITETIME`, monitor clocks on both clients and coordinators, and verify against real Cassandra.

### Official References

- [Apache Cassandra Java Driver 4.19 — Query Timestamps](https://apache.github.io/cassandra-java-driver/4.19.0/core/query_timestamps/)
- [Apache Cassandra Java Driver — Reference Configuration](https://apache.github.io/cassandra-java-driver/4.19.0/core/configuration/reference/)
- [Apache Cassandra Java Driver — TimestampGenerator API](https://apache.github.io/cassandra-java-driver/4.18.1/api/com/datastax/oss/driver/api/core/time/TimestampGenerator.html)
- [Apache Cassandra — Dynamo Architecture and Data Versioning](https://cassandra.apache.org/doc/stable/cassandra/architecture/dynamo.html)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — Tombstones](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/tombstones.html)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/repositories.html)
