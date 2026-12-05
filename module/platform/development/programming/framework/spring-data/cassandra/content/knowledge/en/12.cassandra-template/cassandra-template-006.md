# InsertOptions, UpdateOptions, DeleteOptions, and QueryOptions in Spring Data Cassandra

When using **Spring Data Cassandra**, `CassandraTemplate.insert(...)`, `update(...)`, `delete(...)`, and `select(...)` allow an application to work with entities and CQL queries without manually managing every connection. However, real-world requirements often demand more than just "write" or "read": **how long should the data live, how many replicas must acknowledge, should a specific timestamp be used, and how many rows should each fetch return?**

The **`InsertOptions`, `UpdateOptions`, `DeleteOptions`, and `QueryOptions`** configuration types express these per-operation choices. This lesson belongs to the **CassandraTemplate** chapter and explains their roles, Cassandra-side behavior, Java/CQL examples, impacts on consistency and performance, and pitfalls to avoid in a distributed data model.

> **Scope:** The examples illustrate modern Spring Data Cassandra, Java Driver 4.x, and standard Cassandra behavior. Specific builder methods and overloads may vary across Spring Data versions; verify the API for your running version before copying into a project. CQL rules regarding partition keys, TTL, timestamps, and consistency remain the baseline for evaluating behavior.

## 1. Why Are Options Needed If We Already Have CassandraTemplate?

`CassandraTemplate` executes operations using entity mapping; **options** describe additional per-statement requirements. For example:

- A notification only needs to exist for 12 hours → write with **time to live (TTL)**.
- An order status must be written at `LOCAL_QUORUM` → require the corresponding **consistency level**.
- A data import needs to preserve original timestamps → consider **write timestamp**, understanding version-conflict risks.
- An API reads 50 events at a time → bound the query and tune **page size** appropriately.

Options classes **do not replace the CQL schema** and do not turn a query missing a partition key into an optimal query. They alter how a statement is sent or executed within what Cassandra supports.

| Options Group | Operation Type | Primary Purpose | Does Not Solve Automatically |
| --- | --- | --- | --- |
| `InsertOptions` | Writing entities via `insert` | Write attributes such as TTL, consistency, or timestamp where supported | Uniqueness and business data validation |
| `UpdateOptions` | Updating entities | Write attributes such as TTL/timestamp/consistency | Multi-partition transactions, automatic contention locking |
| `DeleteOptions` | Deleting data | Delete attributes such as consistency/timestamp | Immediate SSTable cleanup or data recovery |
| `QueryOptions` | Querying/reading CQL | Query attributes such as consistency, fetch page size, timeouts per API | `WHERE` conditions, RDBMS-style `OFFSET` pagination |

`InsertOptions`, `UpdateOptions`, and `DeleteOptions` express **different semantics for each write statement**; do not interchange them simply because they share choices like consistency. `QueryOptions` is not a complete `SELECT` statement: reading the right data still requires `Query`/`Criteria` or CQL with valid partition keys.

```mermaid
flowchart TB
    A["Spring Service"] --> T["CassandraTemplate"]
    I["InsertOptions"] --> T
    U["UpdateOptions"] --> T
    D["DeleteOptions"] --> T
    Q["QueryOptions / Query"] --> T
    T --> M["Spring Data mapping"]
    M --> S["CqlSession / Java driver"]
    S --> C["Apache Cassandra: CQL + replicas + consistency"]
```

## 2. Preparing the Table and Entity for Practice

Assume the keyspace `commerce` already exists with an appropriate replication strategy. The application wants to store notifications by ID, where each notification can expire after a period of time:

```sql
CREATE TABLE commerce.notifications_by_id (
    notification_id uuid PRIMARY KEY,
    recipient_id uuid,
    message text,
    state text,
    created_at timestamp
);
```

The table uses `notification_id` as its **single partition key** and full primary key. Every operation targeting `notification_id` is routed to the replicas responsible for that partition.

Illustrative entity:

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("notifications_by_id")
public class NotificationRow {

    @PrimaryKey("notification_id")
    private UUID notificationId;

    @Column("recipient_id")
    private UUID recipientId;

    @Column("message")
    private String message;

    @Column("state")
    private String state;

    @Column("created_at")
    private Instant createdAt;

    public NotificationRow() {}

    public UUID getNotificationId() { return notificationId; }
    public void setNotificationId(UUID value) { notificationId = value; }

    public UUID getRecipientId() { return recipientId; }
    public void setRecipientId(UUID value) { recipientId = value; }

    public String getMessage() { return message; }
    public void setMessage(String value) { message = value; }

    public String getState() { return state; }
    public void setState(String value) { state = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
}
```

A Spring service receives `CassandraTemplate` via constructor injection:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class NotificationStore {
    private final CassandraTemplate template;

    public NotificationStore(CassandraTemplate template) {
        this.template = template;
    }

    // Operations in this lesson will be placed here.
}
```

Depending on the project, you can declare the dependency using the `CassandraOperations` interface instead of the `CassandraTemplate` implementation. The underlying session is managed by Spring; do not create or close `CqlSession` per template call.

## 3. InsertOptions: Controlling Writes of New Data

`InsertOptions` is passed to `insert` operations to supply write-statement options. In Cassandra, a standard `INSERT` has **upsert** semantics: if the full primary key already exists, Cassandra writes/updates the columns of that row. Thus, the word "insert" **does not imply automatic rejection of duplicate IDs**.

### 3.1. Writing a Notification with TTL

Suppose a notification is valid only for 12 hours from the time it is written:

```java
import java.time.Duration;
import org.springframework.data.cassandra.core.InsertOptions;

// notification is a NotificationRow with a valid notificationId.
InsertOptions options = InsertOptions.builder()
    .ttl(Duration.ofHours(12))
    .build();

template.insert(notification, options);
```

Equivalent CQL semantics for TTL:

```sql
INSERT INTO commerce.notifications_by_id (
    notification_id, recipient_id, message, state, created_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    'Order delivered',
    'NEW',
    '2026-11-25T09:00:00Z'
) USING TTL 43200;
```

**TTL is the time-to-live of data**, measured in seconds in CQL; once expired, the associated value is treated as deleted. In Cassandra, TTL operates on the written cell values—it is not a timer that immediately deletes entire SSTables. Expired TTL values become tombstones/expired data cleaned up during compaction when eligible; physical removal is not instantaneous.

Do not rely on "the row will definitely disappear from every query down to the exact millisecond after 12 hours" as a business scheduler. Latency, consistency, replica skew, and read timing must be evaluated separately. If strict expiration is required at the API layer, consider checking an explicit expiration timestamp in business logic as well.

### 3.2. TTL Does Not Change the Partition Key

TTL does not automatically distribute data evenly. If a table has a low-cardinality partition key and heavy write volume, adding TTL bounds storage lifetime but **does not prevent hot partitions**.

With `PRIMARY KEY (notification_id)`, each ID targets one partition. However, if you use a table storing notifications by `recipient_id` with clustering columns and one user receives huge volumes of notifications, consider time/shard bucketing in the schema design. `InsertOptions` cannot fix a poor partition key choice.

### 3.3. Consistency Level on Insert

Depending on the API version, write options allow specifying consistency, such as `LOCAL_QUORUM` for an important operation:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.InsertOptions;

InsertOptions options = InsertOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

template.insert(notification, options);
```

For example, with RF = 3 in the local DC, a `LOCAL_QUORUM` write normally requires acknowledgment from two replicas in that DC. **It does not guarantee that all three replicas, or remote datacenters, are already updated when the call returns.**

Appropriate consistency values depend on request type, replica count, and cluster topology. Setting consistency per request overrides driver defaults; define a clear policy at the application layer to prevent different code paths from drifting unintentionally.

### 3.4. "Create Only If Not Exists" Requires Conditional Writes

If business rules require duplicate prevention, CQL supports:

```sql
INSERT INTO commerce.notifications_by_id (
    notification_id, recipient_id, message, state, created_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    'Order delivered',
    'NEW',
    '2026-11-25T09:00:00Z'
) IF NOT EXISTS;
```

`IF NOT EXISTS` uses a **lightweight transaction (LWT)**; it is not equivalent to a normal `INSERT`. It involves extra replica coordination and typically higher latency. Some Spring Data versions support conditional inserts via options or dedicated APIs; verify **how to inspect the `[applied]` result** instead of assuming "no exception means a new row was created."

**Do not do `existsById(id)` followed by `insert` to simulate create-only semantics**: between those two requests, another client can insert the same ID.

## 4. UpdateOptions: Controlling Data Updates

`UpdateOptions` is used with `update` operations. In Cassandra, an update generally means **writing a mutation to the specified columns for a key**; it does not read the row, check a version, and lock the row like many relational ORMs.

Example updating a notification's state:

```java
import org.springframework.data.cassandra.core.UpdateOptions;

notification.setState("READ");

UpdateOptions options = UpdateOptions.builder().build();
template.update(notification, options);
```

CQL representing a single-column update:

```sql
UPDATE commerce.notifications_by_id
SET state = 'READ'
WHERE notification_id = 11111111-1111-1111-1111-111111111111;
```

**Important distinction:** `template.update(entity, options)` operates based on entity mapping. Exact CQL and `null`-field handling depend on the Spring Data version and conversion settings. If you want to update strictly `state` without touching any other column, use a field-level update API or explicit `SET state = ...` CQL and verify the generated statement.

### 4.1. TTL on Updated Values

For a column that should persist only another 30 minutes, you can set TTL when supported by the API version:

```java
import java.time.Duration;
import org.springframework.data.cassandra.core.UpdateOptions;

UpdateOptions options = UpdateOptions.builder()
    .ttl(Duration.ofMinutes(30))
    .build();

template.update(notification, options);
```

Corresponding CQL for **one specific column**:

```sql
UPDATE commerce.notifications_by_id USING TTL 1800
SET state = 'READ'
WHERE notification_id = 11111111-1111-1111-1111-111111111111;
```

TTL applies to the values written by that mutation; **it does not mean the whole row shares a single countdown timer**, nor does it extend expiration by 30 minutes for untouched columns. If an entire business object needs an expiration time, explicitly model which fields carry TTL and how re-writes affect them.

For example, if a row has `message` without TTL and only `state` is later updated with TTL, when TTL expires `state` may disappear while `message` remains. Never infer that an entire object was deleted simply because one column's TTL expired.

### 4.2. Timestamps and Write Conflicts

Cassandra resolves versions using **mutation/cell timestamps**. CQL allows specifying a timestamp on writes:

```sql
UPDATE commerce.notifications_by_id
USING TIMESTAMP 1795597200000000
SET state = 'READ'
WHERE notification_id = 11111111-1111-1111-1111-111111111111;
```

In CQL, timestamps are expressed in **microseconds since the Unix epoch** (not milliseconds). The value above only illustrates the numeric format. With `InsertOptions`/`UpdateOptions`, if the API accepts a timestamp, ensure the units match your version's contract.

**Never supply far-future timestamps** to "prioritize a record": an abnormally large timestamp can prevent later writes with normal timestamps from ever overwriting the old version. If multiple writers or regions update the same key, define a clear clock/timestamp strategy to avoid unintended overwrites.

### 4.3. Conditional Updates Are Not Standard Updates

CQL supports conditional writes:

```sql
UPDATE commerce.notifications_by_id
SET state = 'READ'
WHERE notification_id = 11111111-1111-1111-1111-111111111111
IF state = 'NEW';
```

This is an LWT conditioned on the current value. If the condition is false, Cassandra returns a result indicating the mutation **was not applied**. Depending on Spring Data/driver versions, options or specialized CQL APIs express conditions; read the applied status and handle the rejected branch.

A standard `update` does not create business-level optimistic locking. Do not encode assumptions like "only `NEW` can transition to `READ`" in Java without an actual concurrency-enforced mechanism.

## 5. DeleteOptions: Configuring Deletes and Understanding Tombstones

`DeleteOptions` applies to delete operations. Deleting in Cassandra writes a **tombstone** so replicas agree the value was removed; it does not immediately erase physical data from every SSTable.

```java
import org.springframework.data.cassandra.core.DeleteOptions;

DeleteOptions options = DeleteOptions.builder().build();
template.delete(notification, options);
```

For `notifications_by_id`, deleting by full primary key corresponds to:

```sql
DELETE FROM commerce.notifications_by_id
WHERE notification_id = 11111111-1111-1111-1111-111111111111;
```

Key distinctions:

| Concept | Behavior |
| --- | --- |
| `DeleteOptions` | Options for the delete request (such as consistency and timestamp per API). |
| `WHERE` / primary key | Selects which row or partition is deleted; required key predicates cannot be omitted arbitrarily. |
| **Tombstone** | Marker recording deleted data so replicas synchronize properly. |
| **Compaction / repair** | Mechanisms that reconcile and physically purge expired tombstones later under safe conditions. |
| **TTL** | Expiration rule for **written** data; not a meaningful standard option on a `DELETE` statement. |

**Do not set TTL on `DeleteOptions`** as if it meant "wait 30 minutes and then delete." To expire a notification after 30 minutes, set TTL on the written values or build an independent scheduled cleanup workflow.

### 5.1. Consistency for Deletes

Deletion is also a distributed mutation; consistency level determines how many replicas must respond. Example:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.DeleteOptions;

DeleteOptions options = DeleteOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

template.delete(notification, options);
```

If a replica temporarily misses a tombstone, **anti-entropy repair** and synchronization mechanisms are still needed to prevent replicas from diverging. Do not treat a successful `LOCAL_QUORUM` `DELETE` as proof that the data vanished from every replica instantaneously.

Because Cassandra retains tombstones during the grace period and purges them physically only when eligible, clusters with heavy deletes/TTLs can face increased read and compaction overhead. Plan record counts, TTLs, repair schedules, and partition sizes holistically.

### 5.2. Identifying Rows When Deleting

`template.delete(entity, options)` relies on the entity's primary key. With a **composite primary key**, you must specify all required components for the operation. If you need to delete all events for a tenant on a given day, that is a **partition/range delete using matching CQL conditions**, not something achieved by creating a dummy entity with `null` clustering columns and calling `delete`.

Similarly, trying to delete notifications for a recipient when you only have `recipient_id` is unsupported by `notifications_by_id`. Do not attempt to delete "by a regular column" without a table or access path built for that query.

## 6. QueryOptions: Options When Querying and Reading Data

`QueryOptions` represents read-request parameters, typically involving **consistency**, **page size**, and request settings supported by the framework version. It **does not replace** `Query` or CQL.

Separate three components:

| Component | Question It Answers |
| --- | --- |
| `Query`/`Criteria` or CQL `SELECT` | **What to read?** Which table, columns, `WHERE` conditions, ordering, and `LIMIT`. |
| `QueryOptions` or driver request config | **How to read?** Consistency, per-page transfer size, timeouts where supported by the API. |
| Keyspace/table schema | **Where to read, and is it efficient?** Partition key, clustering, indexes, and replica placement. |

Example querying by ID with `CassandraTemplate`:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

UUID id = UUID.fromString("11111111-1111-1111-1111-111111111111");

Query query = Query.query(
    Criteria.where("notification_id").is(id)
);

NotificationRow row = template.selectOne(query, NotificationRow.class);
```

Above, `Criteria.where(...)` filters on the partition key, allowing efficient query routing. When tuning request-level options, build `QueryOptions` using your Spring Data version's API and **attach it to the request/query via the method provided by that version**; do not mistake creating an options object for automatically applying it to every query.

The equivalent view at the **Java Driver 4.x** layer for a specific read query:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;

// session is managed by Spring in a real application.
SimpleStatement statement = SimpleStatement.builder(
    "SELECT notification_id, message, state " +
    "FROM commerce.notifications_by_id WHERE notification_id = ?")
    .addPositionalValue(
        UUID.fromString("11111111-1111-1111-1111-111111111111"))
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(50)
    .build();

session.execute(statement);
```

This illustrates **statement behavior**: `LOCAL_QUORUM` defines the read requirement, and `pageSize(50)` is the target number of rows fetched per driver page. This is the **Java Driver** API, not passing `QueryOptions` directly into `CassandraTemplate`; avoid conflating the two API layers when reading examples.

### 6.1. Page Size Is Not LIMIT

A query with `LIMIT 50` instructs Cassandra to return at most 50 rows total; **page size = 50** is the expected page chunk size exchanged between driver and server. They are distinct concepts:

- A query may match thousands of rows while the driver fetches them page-by-page to bound memory per round-trip.
- `LIMIT 50` caps the total rows returned by the query, whereas page size does not cap the overall result count.
- Cassandra uses **paging state** to resume queries; there is no arbitrary `OFFSET` like in many relational SQL systems.
- Paginating across multiple requests **does not create a consistent snapshot** if underlying data is changing.
- Too large a page size stresses memory/network/latency; too small increases round-trips. Measure on realistic datasets.

Do not assume a `template.select(query, Entity.class)` call returning a large `List` saves memory simply because the driver uses a small page size: if all pages are collected into one `List`, the application still holds the entire dataset in memory. For large reads, use streaming/paging APIs and bound the query scope.

### 6.2. QueryOptions Cannot Rescue a Query Missing the Partition Key

`notifications_by_id` has `notification_id` as its primary key. The following query is **not** a single-partition read path:

```sql
-- Without a suitable dedicated table/index:
SELECT * FROM commerce.notifications_by_id
WHERE recipient_id = 22222222-2222-2222-2222-222222222222;
```

Even if the request specifies `LOCAL_QUORUM`, increases page size, or raises timeouts, Cassandra lacks a routing path by `recipient_id` and may reject the query. To retrieve notifications by recipient, design a **`notifications_by_recipient_day`** table or matching access pattern with recipient and a date bucket in the partition key if needed.

## 7. TTL, Timestamp, Consistency, and LWT: Four Non-Interchangeable Concepts

| Concept | Applies To | Meaning | Example |
| --- | --- | --- | --- |
| **TTL** | Written values | Data lifetime in CQL; commonly used on insert/update | `USING TTL 43200` |
| **Write timestamp** | Write/delete mutation | Version precedence in reconciliation | `USING TIMESTAMP ...` |
| **Consistency level** | Read or write request | Replica acknowledgments required for the request to succeed | `LOCAL_QUORUM` |
| **LWT condition** | Conditional write | Applies the mutation only if the consistency condition holds | `IF NOT EXISTS` or `IF state = ...` |

Key points to remember:

1. **TTL does not guarantee uniqueness** and is not a delay before executing a statement.
2. **Timestamp is not an optimistic lock**; bumping a timestamp does not replace a conditional `IF`.
3. **Consistency is not transaction isolation**; `LOCAL_QUORUM` is a request acknowledgment rule, not an ACID guarantee across partitions.
4. **LWT is not free**; evaluate coordination overhead and handle rejected conditions (`[applied] = false`).
5. **Delete uses tombstones**, not "instant physical erasure on all replicas."
6. **Page size is not LIMIT**; neither creates a snapshot when reading pages over time.

### An Example Avoiding Consistency Misunderstandings

With RF = 3 in `dc1`, suppose an application writes `state = 'READ'` at `LOCAL_QUORUM` and receives two ACKs. An immediate `LOCAL_ONE` read may still hit the third replica that has not received the mutation yet and return the stale value. If business logic needs read-after-write within the same DC, consider quorum for both reads and writes, understand how the driver selects the local DC, and account for Cassandra timestamp conflict resolution.

Cassandra quorums **do not automatically provide linearizability for all concurrent writes**. Conditional invariants should use LWT when appropriate for the problem.

## 8. Organizing Options in an Application for Maintainability

Do not scatter arbitrary timeouts/TTLs/CLs inside controllers. Define data policies by use case:

| Use Case | Options to Consider | Design Questions |
| --- | --- | --- |
| Self-expiring notification | TTL on insert | Is losing content upon expiration acceptable, or is separate audit storage needed? |
| Status update | Consistency on update | Will it be read immediately, are multiple writers competing, is LWT needed? |
| Notification deletion | Consistency/timestamp on delete | Should an audit event be kept, and is repair operating properly? |
| Notification listing | QueryOptions/page size, `LIMIT`, partition key | Which recipient and day are queried; how is paging state handled? |
| Backfill/migration | Timestamp, batch size, retries | Is there risk of old data overwriting new data; should original timestamps be preserved? |

### Encapsulation Pattern Example

```java
import java.time.Duration;
import org.springframework.data.cassandra.core.InsertOptions;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class ExpiringNotificationWriter {
    private final CassandraTemplate template;

    public ExpiringNotificationWriter(CassandraTemplate template) {
        this.template = template;
    }

    public void create(NotificationRow value) {
        InsertOptions options = InsertOptions.builder()
            .ttl(Duration.ofHours(12))
            .build();

        template.insert(value, options);
    }
}
```

The service encapsulates the **12-hour** policy in one discoverable place instead of letting controllers pick arbitrary values. In larger projects, you can introduce a shared options factory/policy without over-engineering early. Clearly document where default CL is configured when options omit it.

### When Should You Use CqlSession Directly?

`CassandraTemplate` is great for entity-mapped operations. For advanced CQL needs—such as complex conditional writes, CAS operations, specialized queries, or statement-level attributes not exposed by your Spring Data version's template API—use the Spring-managed **`CqlSession`/driver**:

- Bind values with proper types; never concatenate input into CQL strings.
- Set consistency, timeouts, and page size on statements when needed.
- Inspect results and `[applied]` status for LWTs.
- Do not create a new `CqlSession` per request, and never close a session shared by repositories/templates.

These two API layers complement each other; using `CqlSession` for edge cases does not mean rewriting an entire project in raw CQL.

## 9. Common Errors

| Symptom | Likely Cause | How to Investigate |
| --- | --- | --- |
| Notification "disappears" after a while | Insert/update set a TTL on written columns | Check TTLs, which values were rewritten, and audit requirements. |
| Some columns remain while others expire | TTL applies per written cell, not to the whole object | Inspect the exact CQL of each mutation. |
| Calling `insert` twice with the same ID raises no duplicate error | Standard Cassandra inserts are upserts | If create-only is required, use `IF NOT EXISTS`/LWT appropriately. |
| Update unexpectedly affects other columns | Full-entity write or unexpected `null` mapping | Use explicit field updates/CQL and verify generated requests. |
| Newer record loses to older data | Manual timestamp in wrong units or too large | Compare write timestamps and writer clocks. |
| Delete succeeds yet disk space is not freed | Cassandra writes tombstones and cleans physically via compaction | Monitor tombstones, repair, compaction, and retention. |
| Read-after-write occasionally sees stale values | Read CL lower than expected, replica lagging | Check RF, local DC, write CL, and read CL. |
| Reading 50 rows per page but API returns thousands | Confusing page size with `LIMIT` | Bound results or use proper paging/streaming APIs. |
| Query remains slow despite increasing timeout | Missing partition key or hot partition | Design tables around queries and check token distribution. |
| LWT did not apply yet code reports success | Ignored `[applied]` condition status | Read the applied flag and handle rejected branches. |

## 10. Pre-Production Checklist for Options

1. **Verify versions:** which Spring Data Cassandra/Java Driver versions are used? Which builders/overloads are supported?
2. **Verify schema:** do partition keys, clustering, column types, table default TTLs, and replication strategy match the queries?
3. **Verify write behavior:** what exact mutations do `insert`/`update` emit; are there unexpected `null`s, TTLs, or timestamps?
4. **Verify permissions and auth:** does the connecting role have `SELECT`/`MODIFY` on the right tables, with proper TLS and credentials?
5. **Verify consistency:** are driver default CLs and option-level CL overrides aligned with the SLA?
6. **Verify business invariants:** are create-only semantics, CAS, or immediate read-after-write required? If so, prove the mechanism satisfies them.
7. **Verify pagination:** do `LIMIT`, page size, and paging state fit the API, memory budget, and traffic?
8. **Measure in integration:** test insert/read/delete with representative data; verify TTL expiration over time, latency, and retry errors.
9. **Operational observability:** track timeouts, failed reads/writes, tombstones, compaction, repair, and request throughput per use case.
10. **Maintainability docs:** document which options are business policies vs. driver defaults, and who owns changes.

Never stop at checking whether code "compiles." Calling the right API with the wrong partition key, wrong timestamp units, or wrong consistency still causes subtle business bugs.

## 11. Scenario Exercises

**Scenario 1 — TTL:** An app calls `insert(notification, options)` with a 10-minute TTL. Five minutes later, the app updates only `state` using CQL without a TTL. After minute 10, do `state` and `message` necessarily disappear at the same time? Why?

**Scenario 2 — CL:** A keyspace has RF = 3 in the local DC. The app writes at `LOCAL_QUORUM` but reads at `LOCAL_ONE` immediately afterward and occasionally sees stale data. Is this necessarily a repository bug? What should be evaluated?

**Scenario 3 — Uniqueness:** Two concurrent requests try to create a notification with a fixed ID. A developer uses `existsById` followed by `insert`; why does this still have a race condition? Which CQL handles create-only semantics?

**Scenario 4 — Paging:** An API wants to return exactly 30 notifications per response. Can you simply set `pageSize(30)` and return the result of an unbounded `select`? What distinction must be made?

**Scenario 5 — Delete:** Why does a successful `DELETE` not mean the data has disappeared from SSTables and every replica immediately? Which Cassandra mechanisms are involved?

**Scenario 6 — Timestamp:** A team decides to set the write timestamp for every update using `System.currentTimeMillis()`, without unit conversion. What is wrong? What happens when other writers use standard timestamps?

**Suggested answers:**

1. No. TTL applies to the written values; the updated `state` has its own timestamp/TTL (none here) and outlives `message`.
2. Not necessarily. `LOCAL_ONE` may read a replica that has not yet received the write. Evaluate quorum reads/writes in the same DC, latency, and desired semantics.
3. Checking and writing in two steps is not atomic. Use `INSERT ... IF NOT EXISTS`/LWT when strict deduplication is needed.
4. No. Page size controls driver chunk transfer size; use `LIMIT`/query bounds and proper paging APIs to limit the response.
5. Cassandra writes a tombstone, and data is reconciled/purged during repair/compaction when eligible.
6. CQL timestamps use microseconds, whereas `currentTimeMillis()` returns milliseconds. The unit mismatch causes abnormal version ordering where writes fail to win against other mutations.

**Key Takeaway:** `InsertOptions`, `UpdateOptions`, `DeleteOptions`, and `QueryOptions` specify **how** a Cassandra operation executes, but they do not replace **data modeling and CQL conditions**. Apply TTL within the right scope, timestamps in the right units, consistency aligned with SLAs, LWT when conditional invariants truly require it, and proper paging. When using Spring Data Cassandra, always verify options against your framework version, schema, and driver execution behavior.
