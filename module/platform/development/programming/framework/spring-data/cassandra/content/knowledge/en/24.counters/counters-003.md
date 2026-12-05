# Incrementing and Decrementing Counters with CQL or Update

## 1. Why Does Cassandra Have a Separate `counter` Type?

In **Spring Data Cassandra**, most entities are saved using `INSERT` or `UPDATE` by primary key. However, there are requirements such as *"increment article view count"*, *"decrement like count after unliking"*, or *"add to the number of processed events"*. With a regular `bigint` column, reading the value and writing back `value + 1` easily loses updates when multiple requests arrive concurrently.

Apache Cassandra provides the CQL type **`counter`**, specifically designed for **incrementing and decrementing a 64-bit signed integer**. Instead of assigning an absolute value, the application sends a **delta**:

```sql
UPDATE metrics_lab.article_counters_by_id
SET view_count = view_count + 1
WHERE article_id = ?;
```

Cassandra treats this as a **counter mutation**, not an arbitrary arithmetic `UPDATE` on a `bigint` column. Counters have their own storage rules and restrictions, distinct from regular columns governed by last-write-wins.

```mermaid
flowchart TD
    A["API receives a view event"] --> B["Application service"]
    B --> C{"Choose write path"}
    C --> D["CQL: UPDATE counter = counter + ?"]
    C --> E["CassandraTemplate + Update.increment"]
    C --> F["CqlSession + PreparedStatement"]
    D --> G["Cassandra counter table"]
    E --> G
    F --> G
    G --> H["Read counter by primary key"]
    B --> I["Control duplicate events, retries, hot keys"]
```

**Crucial point:** a counter is a tool for representing distributed addition/subtraction, **not a default exactly-once counter**. When a request times out, the application may not know whether the delta was applied. If resent, the total can be incremented twice.

This lesson focuses on how to increment/decrement counters using **CQL**, `CassandraTemplate` with `org.springframework.data.cassandra.core.query.Update`, the Java Driver, and repository `@Query` methods; while explaining constraints around schema, consistency, idempotency, performance, and testing.

## 2. Designing a Counter Table Around the Access Path

Suppose a service tracks views and likes for an article. A minimal counter table:

```sql
-- Keyspace for practicing on a local Cassandra node.
CREATE KEYSPACE IF NOT EXISTS metrics_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS metrics_lab.article_counters_by_id (
    article_id uuid PRIMARY KEY,
    view_count counter,
    like_count counter
);
```

In this table:

- `article_id` is the **partition key** and the entire primary key, so an operation by `article_id` targets one partition.
- `view_count` and `like_count` are **`counter`** columns, not regular `bigint` columns.
- Non-primary-key columns in a counter table must **all be counters**. You cannot add `title text`, `updated_at timestamp`, or `status text` to the same table.
- The example keyspace uses RF=1 for local use. Production requires an appropriate replication strategy and datacenter configuration, typically `NetworkTopologyStrategy`; do not infer fault tolerance or quorum behavior from a single-node test.

Article metadata should live in a separate table:

```sql
CREATE TABLE IF NOT EXISTS metrics_lab.articles_by_id (
    article_id uuid PRIMARY KEY,
    title text,
    author_id uuid,
    published_at timestamp
);
```

This is a **regular table** containing no counters. To display an article along with its view count, the service can read `articles_by_id` and `article_counters_by_id` by the same `article_id` and assemble a DTO. Cassandra **does not automatically join the two tables or wrap the two writes in a transaction**.

### Invalid Schema Examples

```sql
-- Wrong: mixing counter with a regular column outside the primary key.
CREATE TABLE invalid_article_metrics (
    article_id uuid PRIMARY KEY,
    title text,
    view_count counter
);

-- Wrong: counter cannot participate in the primary key.
CREATE TABLE invalid_counter_key (
    article_id uuid,
    view_count counter,
    PRIMARY KEY (view_count)
);
```

Do not use the invalid CQL statements above to build a real schema. Beyond data-type rules, a table with `article_id` as its partition key also needs to be evaluated for **hot partitions** when an article goes viral; a later section covers bucketing/sharding if needed.

## 3. Incrementing Counters with CQL `UPDATE ... +`

### 3.1. Incrementing by One

```sql
UPDATE metrics_lab.article_counters_by_id
SET view_count = view_count + 1
WHERE article_id = 11111111-1111-4111-8111-111111111111;
```

If no counter existed for this key previously, the first increment behaves **as if the prior value were 0**. After a successful operation and when read under appropriate consistency, the expected value is `1`.

Reading back:

```sql
SELECT view_count, like_count
FROM metrics_lab.article_counters_by_id
WHERE article_id = 11111111-1111-4111-8111-111111111111;
```

Do not assume `like_count` must be `0` just because it has never been incremented. **An uninitialized column** may be represented as `null` in the result; distinguish an uninitialized counter from a live counter whose numeric value is 0. Returning `0` to the UI must be an **intentional mapping rule**, not an assumption that Cassandra always stores a 0 cell.

### 3.2. Incrementing by Multiple Units

```sql
UPDATE metrics_lab.article_counters_by_id
SET view_count = view_count + 5
WHERE article_id = 11111111-1111-4111-8111-111111111111;
```

The delta can be any integer within the range Cassandra accepts for a 64-bit `counter`. After `+1` and then `+5`, the ideal total (with no other mutations) is `6`.

This is an **addition**, not setting an absolute value of `5`. If the client sends the same `+5` command twice, the value can increase by **10**, without automatic deduplication.

### 3.3. Incrementing Multiple Counter Columns in the Same Row

```sql
UPDATE metrics_lab.article_counters_by_id
SET view_count = view_count + 1,
    like_count = like_count + 1
WHERE article_id = 11111111-1111-4111-8111-111111111111;
```

This sends deltas to **two counter columns** on the same primary key. Do not treat it as an ACID transaction enforcing a rule like "a view only counts if there is a like"; business invariants must still be designed at the service layer. If both increments belong to one business event, attach a request/event identity for retry handling and reconciliation.

## 4. Decrementing Counters with `UPDATE ... -`

### 4.1. Decrementing by One

```sql
UPDATE metrics_lab.article_counters_by_id
SET like_count = like_count - 1
WHERE article_id = 11111111-1111-4111-8111-111111111111;
```

Business example: a user previously liked an article and now unlikes it, so the system sends a `-1` delta.

### 4.2. Decrementing by Multiple Units

```sql
UPDATE metrics_lab.article_counters_by_id
SET view_count = view_count - 3
WHERE article_id = 11111111-1111-4111-8111-111111111111;
```

If a counter has never been updated, the first decrement **treats the prior value as 0**; therefore the total can become negative, such as `-3`. The `counter` type does not automatically enforce "like count is non-negative".

**Safe service-layer rule:** the `delta` parameter must have an explicit sign contract. Prefer two explicit methods `increaseLikes(id, positiveDelta)` and `decreaseLikes(id, positiveDelta)`, enforcing `delta > 0`, and using `+` or `-`. Avoid letting callers pass arbitrary negative signs into a method named `increase`, as that inverts the operation's meaning.

```java
private static void requirePositive(long delta) {
    if (delta <= 0) {
        throw new IllegalArgumentException("delta must be greater than 0");
    }
}
```

**Counters have no built-in `MAX(0, counter - 1)` or `IF counter > 0` semantics.** If the business requires strict non-negativity or inventory that never drops below 0, reconsider using counters. Reading the counter first and then decrementing is also **not atomic** under concurrency.

### 4.3. No Reassignment with `=`

The following commands cannot be used on counters:

```sql
-- Wrong: counters do not accept absolute value assignment.
UPDATE metrics_lab.article_counters_by_id
SET view_count = 100
WHERE article_id = 11111111-1111-4111-8111-111111111111;

-- Wrong: INSERT does not support writing counters.
INSERT INTO metrics_lab.article_counters_by_id (article_id, view_count)
VALUES (11111111-1111-4111-8111-111111111111, 100);
```

If you need to "reset views to 100", there is no safe `SET view_count=100` command like on regular columns. Designing a **new epoch/generation**, a new counter table, or recomputing totals from source events is far better than attempting to assign a counter value.

## 5. Mandatory Restrictions of CQL Counters

| Behavior/Syntax | On a `counter` column | Reason or Alternative |
| --- | --- | --- |
| `UPDATE ... SET c = c + N` | **Supported** | Add delta |
| `UPDATE ... SET c = c - N` | **Supported** | Subtract delta |
| `UPDATE ... SET c = 100` | **No** | No absolute assignment |
| `INSERT` counter value | **No** | Use `UPDATE` add/subtract |
| `USING TTL` on counter mutation | **No** | Design buckets/retention with suitable tables |
| `USING TIMESTAMP` or custom query timestamp for counter | **No** on CQL counter operations | Cannot manually force LWW timestamp on counters |
| `UPDATE counter ... IF ...` | **No** via regular conditional LWT | Do not use CAS on counter columns; choose another state model |
| `counter` in primary key | **No** | Use UUID/text/date/int as keys |
| Counter with regular non-PK columns | **No** | Separate counter table and metadata table |
| `DELETE` counter then add to the same counter | **Do not rely on stable behavior** | Counter deletion has caveats; do not arbitrarily reuse deleted keys |
| `BEGIN COUNTER BATCH` | **Supported** for counter updates | Does not mean exactly-once or higher throughput |

These restrictions come from **Apache Cassandra**, regardless of whether you call `@Query`, `CassandraTemplate`, `CqlTemplate`, or the Java Driver. Spring APIs only express CQL; they cannot make counters accept TTL, LWT, or `INSERT`.

### 5.1. Why Is Deleting Counters Dangerous?

Apache Cassandra supports deleting counters, but the documentation explicitly states that counter deletion **is only guaranteed to work properly on the first delete**; continuing to update a deleted counter may not yield guaranteed results. Therefore:

- Do not use `DELETE counter; UPDATE counter = counter + 1` as a periodic reset trick.
- When resetting by day/month is needed, put a **time bucket in the primary key** to create a fresh counter series per new bucket.
- When deleting figures for data-policy reasons, account for read models, replicas, and governance procedures; do not simply delete and recreate the same key.
- Be especially cautious with TTL/retention: counter columns **do not support automatic expiration** like regular data.

### 5.2. Counters Are 64-bit Signed Integers

Do not use Java `int` for counts that can exceed the 32-bit range; choose `Long`/`long`. In the application, validate deltas to prevent unintended operations and monitor long-term growth. The signed 64-bit type can hold negative numbers; it does not inherently enforce "views are always non-negative".

## 6. Spring Data Cassandra `Update.increment` and `Update.decrement`

Spring Data Cassandra provides **`org.springframework.data.cassandra.core.query.Update`** with these operations:

```java
Update.empty().increment("view_count");
Update.empty().increment("view_count", 5L);
Update.empty().decrement("like_count");
Update.empty().decrement("like_count", 2L);
```

These methods return **a new `Update`** in an immutable style. You must **capture the returned value**, rather than calling and discarding it.

```java
// Correct: keep the newly created Update.
Update change = Update.empty()
    .increment("view_count", 5L);

// Incorrect: calling and ignoring the return value on immutable Update.
Update ignored = Update.empty();
ignored.increment("view_count", 5L); // ignored still contains no new operation.
```

`Update.increment("view_count", 5L)` represents the update expression **`view_count = view_count + 5`**; with the schema above, `view_count` is a **counter**. Do not assume it turns any regular `bigint` column into an atomic SQL-style RDBMS increment/decrement.

### 6.1. Entity Mapping for the Counter Table

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.CassandraType;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("article_counters_by_id")
public class ArticleCounters {

    @PrimaryKey("article_id")
    private UUID articleId;

    @Column("view_count")
    @CassandraType(type = CassandraType.Name.COUNTER)
    private Long viewCount;

    @Column("like_count")
    @CassandraType(type = CassandraType.Name.COUNTER)
    private Long likeCount;

    protected ArticleCounters() {
    }

    public UUID getArticleId() {
        return articleId;
    }

    public Long getViewCount() {
        return viewCount;
    }

    public Long getLikeCount() {
        return likeCount;
    }
}
```

Here, `Long` matches the signed 64-bit value of CQL `counter`; `@CassandraType(Name.COUNTER)` specifies the CQL type explicitly, since Java `Long` otherwise typically maps to `bigint`. This entity is used for **query/update mapping**, and must not be taken to mean you can call `save(entity)` to set a counter to a current value.

To omit the `metrics_lab.` prefix in CQL, configure the **default keyspace** of the Spring Data session as `metrics_lab`. Example with Spring Boot:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1:9042
    keyspace-name: metrics_lab
    local-datacenter: datacenter1
    schema-action: none
```

`datacenter1` must match the actual datacenter name; this is a local example. A session configured with another keyspace will not automatically map `@Table("article_counters_by_id")` into `metrics_lab` unless explicitly configured.

### 6.2. Incrementing/Decrementing via `CassandraTemplate.update`

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.cassandra.core.query.Update;
import org.springframework.stereotype.Repository;

@Repository
public class ArticleCounterTemplateWriter {

    private final CassandraTemplate template;

    public ArticleCounterTemplateWriter(CassandraTemplate template) {
        this.template = template;
    }

    public void addViews(UUID articleId, long delta) {
        requirePositive(delta);

        Query query = Query.query(
            Criteria.where("article_id").is(articleId)
        );
        Update update = Update.empty()
            .increment("view_count", delta);

        template.update(query, update, ArticleCounters.class);
    }

    public void removeLikes(UUID articleId, long delta) {
        requirePositive(delta);

        Query query = Query.query(
            Criteria.where("article_id").is(articleId)
        );
        Update update = Update.empty()
            .decrement("like_count", delta);

        template.update(query, update, ArticleCounters.class);
    }

    private static void requirePositive(long delta) {
        if (delta <= 0) {
            throw new IllegalArgumentException("delta must be > 0");
        }
    }
}
```

`Query` in both methods **targets the exact primary key**. `Update.increment/decrement` expresses delta changes, avoiding read-modify-write patterns that risk lost updates.

`CassandraTemplate.update(Query, Update, Class<?>)` returns a `boolean` per the Spring Data Cassandra API, but **never interpret that boolean as meaning the increment happened exactly once system-wide**. If a request times out and throws an exception, the caller still cannot tell whether the mutation applied. Do not rely on a single call's return value to build an exactly-once guarantee.

**Compatibility note:** the API names `Update.empty()`, `increment(String, Number)`, `decrement(String, Number)`, and template overloads exist in modern Spring Data Cassandra releases. Verify compilation against your project's dependency BOM; do not substitute `Update` methods from Spring Data MongoDB or JPA.

### 6.3. Updating Two Counters in the Same Row

```java
Query query = Query.query(Criteria.where("article_id").is(articleId));

Update update = Update.empty()
    .increment("view_count", 1L)
    .increment("like_count", 1L);

template.update(query, update, ArticleCounters.class);
```

This builds **one update definition** containing two deltas, corresponding to one valid UPDATE statement if your mapper version builds statements as expected. Inspect the generated CQL during initial integration; never assume `Update.set(...)` on a counter column will be automatically converted into an increment by the framework.

## 7. Repository `@Query` Can Express Counter CQL

If the application prefers declaring explicit CQL statements on a repository interface, use `@Modifying` together with `@Query`:

```java
import java.util.UUID;

import org.springframework.data.repository.Repository;
import org.springframework.data.cassandra.repository.Modifying;
import org.springframework.data.cassandra.repository.Query;

public interface ArticleCounterCommands
        extends Repository<ArticleCounters, UUID> {

    @Modifying
    @Query("""
        UPDATE article_counters_by_id
        SET view_count = view_count + ?1
        WHERE article_id = ?0
        """)
    void addViews(UUID articleId, long positiveDelta);

    @Modifying
    @Query("""
        UPDATE article_counters_by_id
        SET like_count = like_count - ?1
        WHERE article_id = ?0
        """)
    void subtractLikes(UUID articleId, long positiveDelta);
}
```

The example intentionally extends base `Repository` **without exposing `save()`**, so readers do not mistakenly think counters should be saved via entity snapshots. Methods annotated with `@Modifying` denote write commands; `?0`, `?1` are positional parameters bound by Spring Data.

The service layer must validate `positiveDelta > 0`, authorize article/user access, and define retry policy **before calling** the repository. Never inject `positiveDelta` from HTTP into CQL strings via literal concatenation.

For specialized counter CQL needs, `CqlTemplate` or the Java Driver directly provides clearer control over CQL and statement options. On your specific Spring Data Cassandra version, an **integration test** confirms that `@Modifying @Query` emits a valid counter update and translates exceptions properly.

## 8. Java Driver: Prepared Counter UPDATE and Idempotence

To control bound values, consistency, and marking the statement non-idempotent, use Java Driver 4.x:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Repository;

@Repository
public class ArticleCounterDriverWriter {

    private final CqlSession session;
    private final PreparedStatement incrementViews;
    private final PreparedStatement decrementLikes;

    public ArticleCounterDriverWriter(CqlSession session) {
        this.session = session;
        this.incrementViews = session.prepare("""
            UPDATE metrics_lab.article_counters_by_id
            SET view_count = view_count + ?
            WHERE article_id = ?
            """);
        this.decrementLikes = session.prepare("""
            UPDATE metrics_lab.article_counters_by_id
            SET like_count = like_count - ?
            WHERE article_id = ?
            """);
    }

    public void addViews(UUID articleId, long delta) {
        requirePositive(delta);
        BoundStatement statement = incrementViews.bind(delta, articleId)
            .setIdempotent(false);
        session.execute(statement);
    }

    public void removeLikes(UUID articleId, long delta) {
        requirePositive(delta);
        BoundStatement statement = decrementLikes.bind(delta, articleId)
            .setIdempotent(false);
        session.execute(statement);
    }

    private static void requirePositive(long delta) {
        if (delta <= 0) {
            throw new IllegalArgumentException("delta must be > 0");
        }
    }
}
```

**Why `setIdempotent(false)`?** Counter addition/subtraction is unsafe to re-execute for the same request after a timeout. Marking the statement **non-idempotent** gives driver mechanisms accurate information when deciding on retries or speculative executions per configuration. It **does not guarantee zero duplicates** under server/network failures, and does not replace application-level idempotency design.

Do not create a `CqlSession` per request; Spring Boot typically configures a shared session. `PreparedStatement` can be reused across many `delta` and `articleId` values, while `BoundStatement` must be created per execution.

### 8.1. Reading Back with the Java Driver

```java
PreparedStatement read = session.prepare("""
    SELECT view_count, like_count
    FROM metrics_lab.article_counters_by_id
    WHERE article_id = ?
    """);

var row = session.execute(read.bind(articleId)).one();
if (row == null) {
    // No counter row created yet by any effective mutation.
} else {
    Long views = row.isNull("view_count")
        ? null : row.getLong("view_count");
    Long likes = row.isNull("like_count")
        ? null : row.getLong("like_count");
    // Presentation layer decides whether to map null to 0.
}
```

Do not call `getLong("view_count")` and assume Java value 0 proves Cassandra stored an explicit 0 cell. Distinguish **missing row**, **unincremented cell**, and **counter holding 0 after offsetting deltas**.

### 8.2. Low-Level `CqlTemplate`

`CqlTemplate` fits when you want to run explicit CQL with Spring's familiar exception translation and row mapping. For a fixed CQL statement, such as:

```java
// Illustrating fixed CQL execution in a lab environment only.
cqlTemplate.execute("""
    UPDATE metrics_lab.article_counters_by_id
    SET view_count = view_count + 1
    WHERE article_id = 11111111-1111-4111-8111-111111111111
    """);
```

In real applications, **never concatenate user input into CQL strings**. Use prepared/bind APIs or a Driver adapter as shown above for dynamic values. `CqlTemplate` executes CQL, but gives counters no extra exactly-once or LWT semantics.

## 9. How Counters Differ from Regular `bigint` Columns

Suppose we have a regular table:

```sql
CREATE TABLE IF NOT EXISTS metrics_lab.article_stats_by_id (
    article_id uuid PRIMARY KEY,
    last_viewed_at timestamp,
    cached_views bigint
);
```

`cached_views bigint` is a **regular column**, so an absolute value can be assigned:

```sql
UPDATE metrics_lab.article_stats_by_id
SET cached_views = 100
WHERE article_id = 11111111-1111-4111-8111-111111111111;
```

However, `cached_views` does not gain atomic `+1` semantics like `counter` merely because both are integers. The familiar pattern below has a race:

```text
Read cached_views = 100 (client A)
Read cached_views = 100 (client B)
Client A writes 101
Client B writes 101

Two views, yet the result stays 101.
```

Counters allow sending deltas and merging contributions via Cassandra's mechanism, avoiding that naive snapshot read-write model. Still, if you must **record each event exactly once**, counters alone are not enough because retries/duplicate jobs can re-apply increments.

| Property | Regular `bigint` | `counter` |
| --- | --- | --- |
| Assign an absolute value | Yes | No |
| Send +/- delta via CQL counter syntax | No | Yes |
| Coexist with regular columns in same table | Yes | No, except primary key |
| `USING TTL` via regular CQL | Yes when operation supports it | No |
| Conditional `IF`/LWT | Yes on supported CQL statements | Not supported like regular columns |
| Resending same request after timeout | Depends on operation and write timestamp | Risk of double increment/decrement |
| Enforcing strictly non-negative inventory | Needs LWT/business rules | Does not satisfy automatically |

**Do not use `Update.increment(...)` just because the method name is familiar from Spring Data on another database.** Verify in CQL schema that the target column is genuinely `counter` and the operation is supported by Cassandra.

## 10. Write Outcomes, Consistency, and Visibility

A counter `UPDATE` confirms success once the request's consistency requirement is met. In a multi-replica system, **reading immediately from another replica** may not yet reflect the same total at that instant, depending on CL and convergence progress.

### 10.1. What Can Happen?

```text
Request A: +1 view_count
   ↓
Some replicas receive mutation
   ↓
Client receives ACK or timeout
   ↓
Read request: may see old/new value,
depending on faults, CL, replicas, and sync state.
```

Consistency level does not turn counters into an exactly-once addition transaction. If a request applied but its response was lost, the client still cannot tell safely whether to retry.

### 10.2. Setting Consistency Based on Topology

With RF=3 in a single datacenter, `LOCAL_ONE` requires one local replica to respond; `LOCAL_QUORUM` requires a majority (2/3) of local replicas. Higher levels increase response/availability requirements and can improve data freshness when workload conditions permit.

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

BoundStatement statement = incrementViews.bind(delta, articleId)
    .setIdempotent(false)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(statement);
```

Do not treat `LOCAL_QUORUM` in this example as a fixed requirement for all counters. With RF=1 locally, quorum still requires only one replica and does not test surviving a node outage. In multi-DC setups, evaluate `LOCAL_*`, replication strategy, and traffic routing.

**More importantly:** `LOCAL_QUORUM` does not grant **exactly-once** and does not stop clients from resending a delta after a timeout. Nor can you use LWT `IF view_count < 100` on a counter to guarantee "never exceeds 100".

## 11. Non-Idempotent Counters: The Biggest Retry Hazard

Suppose the application receives a view event:

```text
Request ID = E123
Article ID = A42
Delta = +1
```

Failure flow:

```mermaid
sequenceDiagram
    participant Client as Application
    participant Coordinator as Cassandra coordinator
    participant Replica as Replica
    Client->>Coordinator: UPDATE view_count = view_count + 1
    Coordinator->>Replica: Counter mutation
    Note over Replica: May have already applied +1
    Coordinator--xClient: Response lost / timeout
    Client->>Coordinator: Retry same +1
    Coordinator->>Replica: Counter mutation again
    Note over Replica: May add a second time
```

**A timeout does not prove the mutation was not applied.** If the application retries automatically, the total can be incremented twice. If it does not retry, the application can **miss** a view when the first mutation never completed.

| Action | Possible Underlying Situation | Outcome |
| --- | --- | --- |
| Retry immediately after timeout | First attempt actually wrote | **Overcount** |
| Do not retry | First attempt did not write | **Undercount** |
| Duplicate event from message broker | Both deliveries add | **Overcount** |
| Send `-1` to compensate by guesswork | First `+1` may not have happened | Can cause **undercount** |
| Set `setIdempotent(true)` | Driver treats addition as safe to repeat | Does not fix logic; risks double-counting |

Never infer from `CassandraTemplate.update(...)` returning `true` that **the business event was processed exactly once**. Returning success only reflects the API contract of that call; it is not a permanent deduplication receipt tied to an event ID.

### 11.1. Difference Between "Per Request" and "Per Event"

One view can generate multiple HTTP requests or multiple message deliveries. If the business only needs **approximate** statistics, counters are usually helpful enough. But if "every transaction must be counted exactly once", you need a **source of truth with IDs and reconciliation**.

There is no way to turn a counter into an exact counter merely by:

- Raising CL.
- Wrapping deltas in `COUNTER BATCH`.
- Adding `@Transactional` at the Spring layer.
- Using `IF NOT EXISTS` directly on a counter update.
- Setting `.setIdempotent(true)` or retrying indefinitely.

### 11.2. Designing an Event Ledger When High Accuracy Is Needed

Example regular event data table:

```sql
CREATE TABLE IF NOT EXISTS metrics_lab.view_events_by_id (
    event_id uuid PRIMARY KEY,
    article_id uuid,
    occurred_at timestamp,
    source text
);
```

Record a unique event by key:

```sql
INSERT INTO metrics_lab.view_events_by_id
    (event_id, article_id, occurred_at, source)
VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

This uses LWT on a **regular table** to reject duplicate event IDs. However, note that **the two steps are not atomic**:

```text
1. INSERT view_events_by_id IF NOT EXISTS  -> applied=true
2. UPDATE article_counters_by_id +1        -> timeout or app crash
```

If step 2 fails, the ledger has the event while the counter was not updated. If step 2 wrote but the response was lost and a worker reprocesses it, the counter can be incremented again. **A ledger table plus a counter UPDATE statement does not automatically yield cross-table exactly-once.**

Solutions may include: treating the ledger/stream as the **source of truth**, persisting conditional progress/checkpoints in a consistent pipeline, treating counters as a **rebuildable projection**, and running periodic batch/window reconciliation. If strict exactness is required at every instant, consider another architecture with stronger transactional primitives.

## 12. Counters Can Go Negative: Never Use Them to Guard Inventory

Suppose an API uses `remaining_stock counter` for checkout:

```sql
UPDATE metrics_lab.remaining_stock_counter
SET remaining = remaining - 1
WHERE sku = ?;
```

Counters allow negative values. Two concurrent buyers can both decrement stock **without any stock-level condition check before decrementing**. Counters do not support regular LWT conditions like `UPDATE ... IF remaining > 0`.

If you need invariants:

```text
remaining >= 0
sold <= stock_initial
```

consider a **regular table with LWT/optimistic locking**, conditional reservation mechanisms, or a properly designed and proven quota/escrow strategy. A counter can still act as a **read-side metric** of items sold, but never as the sole source deciding whether an order is permitted.

More suitable purposes:

- Views, downloads, observed events, display statistics.
- Measurements that tolerate **temporary drift** and can be recomputed.
- Operational/technical counters where lag or slight overcount/undercount is explainable.

Do not use counters for money balances, spending caps, strictly non-negative remaining tokens, or exact billing without separate protective mechanisms.

## 13. `COUNTER BATCH`: Grouping Deltas, Not Guaranteeing Exactly-Once

Cassandra provides `BEGIN COUNTER BATCH` for counter operations:

```sql
BEGIN COUNTER BATCH
    UPDATE metrics_lab.article_counters_by_id
    SET view_count = view_count + 1
    WHERE article_id = 11111111-1111-4111-8111-111111111111;

    UPDATE metrics_lab.article_counters_by_id
    SET like_count = like_count + 2
    WHERE article_id = 11111111-1111-4111-8111-111111111111;
APPLY BATCH;
```

**Do not mix counter updates with regular-column mutations** in an arbitrary batch, and do not view a batch as an ACID transaction across partitions. For the same row, a single `UPDATE` with multiple additions is usually simpler than a counter batch:

```sql
UPDATE metrics_lab.article_counters_by_id
SET view_count = view_count + 1,
    like_count = like_count + 2
WHERE article_id = 11111111-1111-4111-8111-111111111111;
```

Batches are not a default way to increase throughput when many independent partitions are updated. Overly large or multi-partition batches increase coordinator/network overhead; failures/timeouts still leave **uncertain outcomes** for each delta in practice. For independent events, prepared single counter updates with controlled concurrency are usually easier to operate.

### Do Not Use Logged Batches as a Transaction Between Event and Counter

```text
INSERT event into regular table
UPDATE counter +1
```

You cannot wrap these two commands into a *counter batch* that simultaneously offers deduplication, rollback, and exactly-once. Separate **recording the event** from **incrementing the projection**, define the source of truth, and design recovery for mid-flight failures.

## 14. Hot Partitions and Bucket/Shard Strategies

The table `article_counters_by_id` has exactly **one partition per article**. If a viral article receives tens of thousands of views per second, all deltas for that article converge on one partition and its owning replicas.

```mermaid
flowchart TD
    A["10000 events/sec for article A"] --> B["One partition: article_id=A"]
    B --> C["Replica set of partition A"]
    C --> D["CPU, network, write latency, coordinator load"]
```

Adding nodes to the cluster does not split one hot partition into multiple independent partitions. When per-key throughput grows too high, consider **time bucketing** and/or **sharding within a bucket**.

### 14.1. Counter Table by Day and Shard

```sql
CREATE TABLE IF NOT EXISTS metrics_lab.article_views_by_day_shard (
    article_id uuid,
    day_bucket date,
    shard int,
    view_count counter,
    PRIMARY KEY ((article_id, day_bucket, shard))
);
```

Example:

```sql
UPDATE metrics_lab.article_views_by_day_shard
SET view_count = view_count + 1
WHERE article_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-25'
  AND shard = 3;
```

Thus, one article/day has multiple **partitions** across shards, distributing writes. When reading the daily total, the service must read all shards, sum the returned `view_count` values, and accept that reading across multiple partitions **is not a single shared atomic snapshot**.

```mermaid
flowchart LR
    A["view event(article A)"] --> B["Select day_bucket and shard"]
    B --> C["Counter shard 0"]
    B --> D["Counter shard 1"]
    B --> E["Counter shard 2..N"]
    C --> F["Read all shards + SUM"]
    D --> F
    E --> F
    F --> G["Approximate total at read time"]
```

### 14.2. Choosing a Shard

You can use **a stable hash from `eventId`** to distribute events:

```java
int shard = Math.floorMod(eventId.hashCode(), shardCount);
```

This routes the same event ID **to the same shard**, aiding logging and reconciliation. However, it **does not prevent double-counting**: resending the same event still adds the delta to that shard unless deduplicated elsewhere.

Sharding with a fresh random number on every retry can scatter the same event across shards, making tracing harder. `shardCount` must also be versioned when scaling from 8 to 16 shards; do not change config abruptly and read only the new shard count, or old counts will be missed.

### 14.3. Trade-offs

| Design | Benefit | Cost |
| --- | --- | --- |
| One counter/`article_id` | One lookup read and one partition/metric | Hot key when an article goes viral |
| Counter/`article_id, day_bucket` | Bounded by day/retention logic | Extremely hot articles still overheat the daily partition |
| Counter/`article_id, day_bucket, shard` | Spreads write load across partitions | Reads require fan-out and SUM; complex cursor/consistency |
| Event ledger + aggregate | Source available for reconciliation/rebuild | More storage and processing pipeline |

There is no universal optimal shard count. Choose based on **RPS per hot key, p95/p99, replica throughput, and read fan-out cost**; do not shard merely to touch every node in the cluster.

## 15. Distinguishing `COUNT(*)` from Maintained Counters

Query:

```sql
SELECT COUNT(*)
FROM metrics_lab.view_events_by_id;
```

differs from:

```sql
SELECT view_count
FROM metrics_lab.article_counters_by_id
WHERE article_id = 11111111-1111-4111-8111-111111111111;
```

`COUNT(*)` over a wide dataset may need to scan many rows/partitions; it is not an instant, cheap aggregation like in some relational databases. A maintained counter provides a narrow key lookup, in exchange for **write amplification, retry drift, and hot keys**.

For dashboards needing near-real-time views, counters are a common read model. For billing reports, audits, or exact sales totals, rely on **controlled event/ledger data**, not on a counter as final proof.

## 16. Integration Testing and Failure Scenarios

### 16.1. Basic CQL Syntax Tests

On a test Cassandra instance with table `article_counters_by_id`:

1. Pick a fresh `article_id` and verify no row may exist before mutations.
2. Execute `view_count + 1` and read the value back.
3. Execute `view_count + 5`, read back, and verify expected total `6` in an error-free environment with no concurrent writers.
4. Execute `view_count - 2` and verify expected total `4`.
5. Verify another counter `like_count` is unaffected when only `view_count` changes.
6. On **another fresh ID**, try decrementing before incrementing to observe that counters can go negative.
7. Try `SET view_count = 100`, `INSERT` on a counter, and `USING TTL` to confirm the server rejects them per CQL rules.

Each test should use its own key to avoid leftover state corrupting expectations. Never delete and recreate the same counter key to reset fixtures; generate fresh UUIDs or recreate an isolated test keyspace/table at the environment level.

### 16.2. Testing Spring Data `Update`

Integration test:

```java
UUID id = UUID.randomUUID();

writer.addViews(id, 1L);
writer.addViews(id, 5L);
writer.removeLikes(id, 2L);

// Read back via Java Driver or CassandraTemplate:
// view_count expected 6; like_count expected -2
// in a local test with no faults or concurrent writers.
```

Verify that `Update.empty().increment(...)` and `decrement(...)` are translated by the mapper into valid counter CQL, not an absolute `SET`. Reading directly with the driver helps cross-check `@CassandraType(Name.COUNTER)` entity mapping.

When testing `@Modifying @Query`, verify parameter binding `?0`, `?1` and valid counter UPDATE CQL on your framework version. Unit tests with mocks only prove the method was called, not that Cassandra added the delta.

### 16.3. Concurrency Testing Across Multiple Keys and Hot Keys

Compare:

- 100 workers, each incrementing a **different article ID**.
- 100 workers concurrently incrementing **one article ID**, with no network errors and awaiting completion.
- 100 workers incrementing across evenly distributed shards.

Measure p50/p95/p99, timeouts, CPU/network, in-flight requests, and successful acknowledgment rates. In an ideal error-free test environment, totals can be verified after convergence; however, **never use a passing concurrency test to claim exactly-once when timeouts/retries occur**.

### 16.4. Fault Injection: Uncertain Outcomes

Simulate a lost response after a mutation may already have been applied. Using the same `eventId`, test:

```text
Case A: delta actually wrote, but client timed out.
Case B: delta did not write, and client timed out.
```

A client seeing only a **timeout** cannot reliably distinguish the two cases from that single error. Tests must verify the service:

- Does not blindly retry counter updates requiring accuracy.
- Keeps stable event IDs for reconciliation against a ledger if one exists.
- Does not automatically send a compensating `-1` just because `+1` timed out.
- Enforces deadlines/retry budgets and proper error states.
- Accounts for replication and eventual consistency when reading/aggregating back.

### 16.5. Testing Unsupported Behaviors

Ensure no code path:

- Calls `repository.save(entity)` to assign a counter value.
- Uses `@Version`/LWT directly to condition a counter increment.
- Configures TTL on a counter or supplies arbitrary write timestamps.
- Mixes regular metadata columns into a counter table.
- Uses DELETE followed by adding to the same counter key as a reset.
- Attaches automatic safe retries to every statement despite being non-idempotent.

## 17. Performance Observability and Common Issues

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| Views double after deploy/retry | Counter mutation reprocessed after timeout/message redelivery | Correlate event IDs, retries, logs, and source of truth |
| Views lower than actual | Dropped mutations on timeout, lost queue events | Check dead-letter/reconciliation and event pipelines |
| Negative counter | Decremented before incrementing or multiple times | Check unlike/remove logic and duplicate deliveries |
| Counter `INSERT` rejected | Counters only allow add/subtract updates | Use CQL UPDATE or `Update.increment` |
| TTL/TIMESTAMP fails | Unsupported on counters | Design separate buckets/retention |
| `Update.set("count", value)` fails | Attempting absolute assignment | Use `Update.increment/decrement` and check schema |
| `@Version` on counter table causes errors | LWT/regular versioning is incompatible with counters | Move conditional data to a regular table |
| Counter occasionally returns null | No live cell yet or read hasn't seen data | Check row/cell existence, CL, and mapping |
| Only one article has high p99 | Hot partition on `article_id` | Inspect throughput/key, consider buckets/shards |
| Strange values after DELETE then increment | Post-delete counter reuse is not guaranteed | Do not reset via delete; switch generation/key |
| Raising CL doesn't stop double-counting | Issue is retries/idempotency | Distinguish consistency from exactly-once |
| Large `COUNTER BATCH` slows cluster | Unnecessary multi-partition coordination | Shrink batches or use independent statements |

### Important Metric Groups

1. Counter mutations/sec, broken down by **article ID or hot key group**.
2. Read/write p50/p95/p99 latency, timeouts, retries, overloaded/unavailable errors.
3. Unique events, event deliveries, counter increment attempts, and drift against ledger totals.
4. Lag and backlog of the aggregation/reconciliation pipeline.
5. CPU, network, compaction, and disk pressure on replicas.
6. Number of shards/days read per dashboard request.
7. RPS and fan-out by partition key, especially for viral articles.

Never log raw user IDs, tokens, or sensitive payloads into unbounded-cardinality metric labels. Use query families and properly anonymized/hashed identifiers when monitoring hot keys. Exact metric names depend on Cassandra version, Java Driver, and monitoring stack.

## 18. Decision Matrix: Counter vs Other Models

| Requirement | What to Evaluate First? | Why? |
| --- | --- | --- |
| Display near-real-time views, slight drift acceptable | **Counter** or aggregate projection | Delta writes are cheaper than manual read-modify-write |
| Per-user like/unlike state preventing duplicate likes | **Per-user like state table + count projection** | A standalone counter cannot track whether a user already liked |
| Enforce sales never exceed available seats | **LWT/optimistic locking or quota allocation** | Needs non-negative/concurrency conditions |
| Bill accurately per event | **Event ledger/transactional source of truth** | Retried counters can double-count |
| Technical stats by hour/day | **Time-bucketed counters** | Bounds time range, easy to aggregate |
| Article receiving massive write rate | **Sharded counters or stream aggregation** | Avoids a single hot partition |
| Auditable historical reports | **Source data + batch/reconciliation** | Traceable and recomputable |
| Periodic counter reset | **Switch bucket/generation**, not delete-reincrement | Reusing deleted counters has caveats |

### Like/Unlike Business Example

If a user clicks "Like" three times due to timeouts, `like_count` must not increase three times. A system can store:

```sql
CREATE TABLE IF NOT EXISTS metrics_lab.likes_by_article_user (
    article_id uuid,
    user_id uuid,
    liked_at timestamp,
    PRIMARY KEY ((article_id), user_id)
);
```

Use LWT `INSERT ... IF NOT EXISTS` on this **regular table** to identify a new like, then update the count projection. Still, **the two steps are not atomic across two tables**, so reconciliation or consistent event processing is needed. If a viral article receives huge numbers of likes, the `article_id` partition in the likes table can also grow large/hot; a real model must evaluate this and potentially bucket or shard reads by use case.

## 19. Hands-on Exercises

**Exercise 1 — Counter schema:** Write CQL to create `article_counters_by_id` with `article_id uuid PRIMARY KEY`, `view_count counter`, and `like_count counter`. Explain why adding `title text` to the same table is invalid.

**Exercise 2 — CQL add/subtract:** On a new key, run `+1`, `+5`, and `-2` on `view_count` sequentially; predict the total in a stable environment and verify with SELECT. Try subtracting first on another fresh key and explain why counters can go negative.

**Exercise 3 — Spring Data API:** Create entity `ArticleCounters` with `@CassandraType(Name.COUNTER)`. Write `CassandraTemplate.update(Query, Update.empty().increment(...), ArticleCounters.class)` and `Update.empty().decrement(...)`. Inspect the actual CQL executed against Cassandra.

**Exercise 4 — Immutable Update:** Compare `Update.empty().increment(...)` with calling `increment(...)` and discarding the return value. Why does an `Update` whose returned reference is ignored lack the desired operation?

**Exercise 5 — Repository:** Write an interface exposing only two `@Modifying @Query` methods to increment views and decrement likes. Why shouldn't `save(entity)` be exposed to consumers of this API?

**Exercise 6 — Retries:** A `+1` request was applied by Cassandra, but the client timed out. On retry, what can the outcome be? Why is `.setIdempotent(false)` necessary yet insufficient to prove exactly-once?

**Exercise 7 — LWT and counters:** To keep inventory non-negative, a team proposes `UPDATE stock SET remaining = remaining - 1 IF remaining > 0` on a counter. Analyze why this is unsuitable and design a conditional model using regular columns.

**Exercise 8 — Counter batch:** Write a `BEGIN COUNTER BATCH` updating two counter columns. Explain why a batch does not guarantee a counter is incremented only once when a client retries after a timeout.

**Exercise 9 — Shards:** Design a counter table keyed by `article_id`, `day_bucket`, `shard`; pick a stable shard from `eventId` and describe how to SUM across shards. When increasing the shard count, what must the application do so old data is not missed?

**Exercise 10 — Ledger:** Design `view_events_by_id(event_id PRIMARY KEY, ...)`, use `IF NOT EXISTS` to detect duplicate events, then increment a counter. Point out the crash window between the two steps and how to organize reconciliation so the counter acts as a rebuildable projection.

**Exercise 11 — Fault injection:** Simulate timeouts at two points: before the counter mutation is applied and after it has applied. Why can't the client distinguish them from the timeout alone? Design a response/retry policy matching business requirements.

**Exercise 12 — Performance measurement:** Benchmark 1,000 low-traffic articles versus one viral article receiving the same total number of events; measure p99/timeouts/fan-out, then compare the single-partition table against the daily sharded table.

### Self-Check Questions

1. How does `counter` differ from `bigint` in update semantics?
2. What signed integer bit width do Cassandra counters have?
3. Why can't you use `INSERT` or `SET count = 100` on a counter?
4. Which columns are allowed inside a table containing counters?
5. Which package do `Update.increment(String, Number)` and `Update.decrement(String, Number)` belong to?
6. Why must the returned value of immutable `Update` be retained?
7. When decrementing a non-existent counter, why can you get a negative number?
8. Do counters support TTL, user timestamps, or LWT `IF`?
9. Why is `UPDATE counter +1` not idempotent?
10. Does a timeout error tell you for sure whether the delta was applied?
11. Why doesn't `LOCAL_QUORUM` guarantee exactly-once for counters?
12. How does `BEGIN COUNTER BATCH` differ from an RDBMS transaction?
13. Why is deleting and re-incrementing the same counter key not a reliable reset?
14. How can a hot article create a partition bottleneck?
15. How does sharding a counter change the cost of reading the total?
16. When should you store an event ledger instead of only a counter?
17. Why is a ledger table plus a counter UPDATE command still not atomic?
18. Which tests require real Cassandra and multiple replicas instead of mocks?

## Conclusion

In **Spring Data Cassandra**, incrementing/decrementing counters can be done directly via CQL `UPDATE c = c + N` / `UPDATE c = c - N`, via `CassandraTemplate.update(...)` with **`Update.increment` / `Update.decrement`**, or via Java Driver `PreparedStatement` and `BoundStatement`. A counter is a **distinct CQL type** that does not accept `INSERT`, absolute assignments, TTL, custom timestamps, or LWT like regular columns; non-primary-key columns in a counter table must all be `counter`. Most importantly, counter mutations are **not idempotent**: timeouts and retries can cause double-counting or missed counts regardless of high consistency levels or `COUNTER BATCH`. Choose counters for metrics that tolerate appropriate drift, use **event IDs/ledgers and reconciliation** when auditability is needed, and evaluate **hot partitions, buckets, shards, and fan-out costs** at scale. For invariants requiring strict exactness such as non-negative inventory or exact billing, use an appropriate source of truth and conditional update mechanism rather than treating counters as exactly-once transactions.

### References

- [Apache Cassandra — Using a counter](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/counter-column.html)
- [Apache Cassandra — Data Types / Counters](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/types.html)
- [Apache Cassandra — Data Manipulation / Counter batches](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Spring Data Cassandra — Persisting Entities / Updating Rows](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — `Update` API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/query/Update.html)
