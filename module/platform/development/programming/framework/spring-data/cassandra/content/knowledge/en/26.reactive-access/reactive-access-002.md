# ReactiveCqlTemplate for Low-Level CQL

In **Spring Data Cassandra**, developers do not always want to access the database through entities and repositories. Sometimes an application needs to execute a **custom CQL statement**, fetch only a few columns, increment a counter, read metadata from `system.local`, run a query optimized around a partition key, or manually map results into a lightweight DTO. When the system is built on **Spring WebFlux** or Project Reactor, you also want to express those operations as **`Mono`** or **`Flux`** instead of blocking a thread while waiting on Cassandra.

**`ReactiveCqlTemplate`** is the low-level CQL utility in Spring Data Cassandra. It accepts **CQL/Statements**, handles cross-cutting concerns such as preparing and binding parameters, executes via the reactive Cassandra infrastructure, maps each `Row` through a callback, and translates driver exceptions into Spring's `DataAccessException` hierarchy. It **does not automatically map entities using `@Table`/`@Column`** like `ReactiveCassandraTemplate`.

This lesson belongs to the **Reactive Access** chapter of the **SPRING_DATA_CASSANDRA** module — learning how to access Apache Cassandra with entity mapping, repositories, `CassandraTemplate`, and CQL, while designing tables around queries, partition keys, consistency, paging, and performance for a distributed data system. We will write reactive DAOs with `ReactiveCqlOperations`, run `SELECT`, `INSERT`, `UPDATE`, `DELETE`, prepared CQL, page size options, Reactor error handling, and integration tests.

> Examples reference **Spring Data Cassandra 4.5.x**, Java driver 4.x, Java 17+, and a Cassandra server supporting the corresponding CQL. Do not assume the Java driver itself is a pure Reactive Streams library: Spring Data builds its reactive API on top of the driver's **asynchronous** capabilities and Reactive Streams infrastructure. Use only test keyspaces/tables, and never enable automatic schema creation in production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role and boundaries of **`ReactiveCqlTemplate`** compared to `CqlTemplate`, `ReactiveCassandraTemplate`, and reactive repositories.
2. Configure or inject **`ReactiveCqlOperations`**/**`ReactiveCqlTemplate`** from the Spring context.
3. Understand `Mono<T>`, `Flux<T>`, **composition**, **subscription**, and why `block()` must not be used in a reactive flow.
4. Execute `INSERT`/`UPDATE`/`DELETE` via **`execute(String, Object...)`** and interpret the `Mono<Boolean>` result accurately.
5. Read a single value with `queryForObject`, a single row with `queryForMap`/`queryForRows`, and multiple rows with `query` and a `RowMapper`.
6. Use **bind markers `?`** and prepared statements, avoiding concatenating user input into CQL strings.
7. Customize queries with `Statement<?>`, **page size**, `LIMIT`, and consistency levels without unintended scans.
8. Distinguish **`ReactiveResultSet.rows()`** from **`availableRows()`** and know that paging does not create a transactional snapshot.
9. Use `flatMap`/`then`/`onErrorMap`/`doOnError`/`timeout` properly, without swallowing errors or retrying non-idempotent mutations.
10. Write integration tests with `StepVerifier` proving that publishers run on subscription and real data is written and read accurately.

## 2. Where does ReactiveCqlTemplate sit in the stack?

There are several common access tiers:

| API | Returns | Who writes CQL? | Mapping |
|---|---|---|---|
| **`CqlTemplate`** | Synchronous value/`List` | Application | Manual column selection, `RowMapper`, callback |
| **`ReactiveCqlTemplate`** | **`Mono`/`Flux`** | **Application** | `RowMapper` or direct `Row` access; no automatic entity mapping |
| **`ReactiveCassandraTemplate`** | **`Mono`/`Flux`** | Framework via `Query`/`Criteria`, or accepts `Statement` | Cassandra entity mapping, converters, and annotations |
| **Reactive repository** | `Mono`/`Flux` | Framework from method names/`@Query` | Entity/projection defined by the repository |

**Selection rules:**

- Need CQL close to the server, raw `Row` access, scalar mapping, counter increments, or ad-hoc queries: use **`ReactiveCqlTemplate`**.
- Need to persist/read entities with `@Table`, `@PrimaryKey`, converters, and query DSL: use **`ReactiveCassandraTemplate`**.
- Standard CRUD/domain queries: reactive repositories are usually more concise.
- Only need synchronous execution in an imperative app: `CqlTemplate` may suffice; do not wrap blocking calls in `Mono.just(...)` and claim they are non-blocking.

### 2.1. Data flow architecture

```mermaid
flowchart TD
    A["WebFlux controller / service"] --> B["ReactiveCqlOperations"]
    B --> C["ReactiveCqlTemplate"]
    C --> D["ReactiveSessionFactory / ReactiveSession"]
    D --> E["Java driver async capabilities"]
    E --> F["Cassandra coordinator + replicas"]
    F --> G["ReactiveResultSet / Rows"]
    G --> H["RowMapper or Row mapping"]
    H --> I["Mono / Flux to subscriber"]
```

On the application side, you assemble a **publisher** via `Mono`/`Flux`. When a WebFlux or test subscriber activates the chain, the Cassandra operation executes. Read flow, backpressure, and page fetch requests are coordinated; however, you should **not** confuse "reactive" with "the query always uses less CPU" or "Cassandra always returns data instantaneously."

### 2.2. What ReactiveCqlTemplate does and does not do

**Does:**

- Executes CQL reactively.
- Provides overloads for bind parameters and driver statements.
- Supports `RowMapper`, callbacks, and `ReactiveResultSet`.
- Translates `DriverException` into more meaningful Spring exceptions.
- Reuses the configured session infrastructure; the template is **thread-safe after initialization**.

**Does not:**

- Design the right partition keys, indexes, or business read models.
- Automatically map a `Row` into a `@Table` entity like higher mapping layers.
- Turn every query into a prepared statement when you pass a **static CQL string with no arguments**.
- Cap total returned rows simply because it returns a `Flux`.
- Provide SQL transactions or rollbacks across multiple partitions.
- Guarantee that any publisher executes without a subscription.

## 3. Mono, Flux, and execution timing

### 3.1. Mono for at most one data signal

`Mono<T>` represents **0 or 1 element**, an empty completion, or an error:

```java
Mono<Boolean> applied = cql.execute(
    "UPDATE sdc_reactive_lab.messages_by_thread " +
    "SET body = ? " +
    "WHERE tenant_id = ? AND thread_id = ? " +
    "AND created_at = ? AND message_id = ?",
    "New body", tenantId, threadId, createdAt, messageId
);
```

Here `applied` is a **publisher**, not an already evaluated `boolean`. If the program does not subscribe or return the publisher to the framework, you must not expect the CQL to have run.

### 3.2. Flux for multiple rows

`Flux<T>` represents **0 to many elements**:

```java
Flux<String> bodies = cql.queryForFlux(
    "SELECT body FROM sdc_reactive_lab.messages_by_thread " +
    "WHERE tenant_id = ? AND thread_id = ? LIMIT ?",
    String.class,
    tenantId, threadId, 20
);
```

`Flux` allows incremental consumption of results, but it **does not** guarantee the query only reads 20 rows unless the CQL itself enforces a limit as shown; Reactor demand and CQL query limits are **two separate concepts**.

### 3.3. Composition first, subscription later

```mermaid
sequenceDiagram
    participant S as Service
    participant P as Mono/Flux Publisher
    participant W as WebFlux / StepVerifier
    participant D as Cassandra
    S->>P: Call cql.query(...) to create publisher
    Note over P: No subscriber yet, CQL not executed
    S-->>W: Return publisher
    W->>P: subscribe()
    P->>D: Execute CQL
    D-->>P: Page/Row or error
    P-->>W: onNext / onComplete / onError
```

**Wrong** example in a WebFlux service:

```java
// Avoid: creates a publisher and discards it; nobody subscribes.
public void saveMessage(MessageDto dto) {
    cql.execute(
        "INSERT INTO sdc_reactive_lab.messages_by_thread " +
        "(tenant_id, thread_id, created_at, message_id, body) " +
        "VALUES (?, ?, ?, ?, ?)",
        dto.tenantId(), dto.threadId(), dto.createdAt(),
        dto.messageId(), dto.body()
    );
}
```

The **correct** approach is to return the publisher to the caller:

```java
public Mono<Boolean> saveMessage(MessageDto dto) {
    return cql.execute(
        "INSERT INTO sdc_reactive_lab.messages_by_thread " +
        "(tenant_id, thread_id, created_at, message_id, body) " +
        "VALUES (?, ?, ?, ?, ?)",
        dto.tenantId(), dto.threadId(), dto.createdAt(),
        dto.messageId(), dto.body()
    );
}
```

### 3.4. Do not block or manually subscribe in request handlers

Two anti-patterns:

```java
// Anti-pattern 1: blocks the WebFlux thread.
Boolean result = cql.execute("...").block();

// Anti-pattern 2: manual subscribe loses control over results/errors.
cql.execute("...").subscribe();
```

In a reactive controller or service, **return `Mono`/`Flux`** and let WebFlux manage subscription, cancellation, and the response. `block()` can cause stalls or errors on schedulers that disallow blocking. Manual `subscribe()` easily creates side effects detached from the HTTP response, tracing, security context, and error handling.

**Reasonable exceptions:** `StepVerifier` in tests is an intentional subscriber; standalone startup jobs may have their own subscription/lifecycle handling, which must be explicitly designed.

## 4. Setting up the Cassandra lab by partition key

We use the problem of storing messages inside a tenant's conversation threads. Each thread is a **partition**; `created_at` and `message_id` are clustering columns.

### 4.1. Keyspace and table

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_reactive_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_reactive_lab.messages_by_thread (
    tenant_id uuid,
    thread_id uuid,
    created_at timestamp,
    message_id uuid,
    body text,
    author_id uuid,
    PRIMARY KEY (
        (tenant_id, thread_id),
        created_at,
        message_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    message_id ASC
);
```

**Note:** `SimpleStrategy` with RF=1 is only for single-node experimentation, not multi-datacenter production setups.

Key design:

- **Partition key**: the pair `(tenant_id, thread_id)`. Listing messages in a thread requires knowing **both**.
- **Clustering columns**: `created_at`, `message_id`; they establish ordering within the partition and distinguish messages with identical timestamps.
- **Regular columns**: `body`, `author_id`; they cannot route primary-key queries.
- **Read pattern**: view the N newest messages of a thread in clustering order.

### 4.2. Loading sample data

```sql
INSERT INTO sdc_reactive_lab.messages_by_thread
(tenant_id, thread_id, created_at, message_id, body, author_id)
VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-25T08:00:00Z',
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    'Hello',
    99999999-9999-9999-9999-999999999999
);

INSERT INTO sdc_reactive_lab.messages_by_thread
(tenant_id, thread_id, created_at, message_id, body, author_id)
VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-25T08:01:00Z',
    bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb,
    'Starting reactive lesson',
    99999999-9999-9999-9999-999999999999
);

INSERT INTO sdc_reactive_lab.messages_by_thread
(tenant_id, thread_id, created_at, message_id, body, author_id)
VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-25T08:02:00Z',
    cccccccc-cccc-cccc-cccc-cccccccccccc,
    'Direct CQL and Reactor',
    88888888-8888-8888-8888-888888888888
);
```

After seeding a fresh partition, the following query returns **three rows**, newest first:

```sql
SELECT tenant_id, thread_id, created_at,
       message_id, body, author_id
FROM sdc_reactive_lab.messages_by_thread
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND thread_id = 22222222-2222-2222-2222-222222222222
LIMIT 20;
```

`LIMIT 20` caps the total rows returned. If you only set a page size of 20 **without `LIMIT`**, the query can still return many additional pages.

### 4.3. Why not create an arbitrary table and use ALLOW FILTERING?

A query like `WHERE body = 'Hello'` cannot run efficiently on the table above without an appropriate index or read model. `ReactiveCqlTemplate` only changes the **access API**; it **does not change Cassandra's data model**. Response speed must come from proper partition keys and clustering, not from turning `List` into `Flux`.

## 5. Setting up the Spring application

### 5.1. Dependencies

With Spring Boot 3.x compatible with Spring Data Cassandra 4.5, the typical dependency is:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra-reactive</artifactId>
</dependency>
```

If exposing reactive HTTP endpoints, add the WebFlux starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

**Version management:** use a Spring Boot BOM compatible with the chosen Spring Data release train; do not arbitrarily combine a brand-new Spring Boot version with Spring Data 4.5 without checking the compatibility matrix.

### 5.2. Connection configuration

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: sdc_reactive_lab
```

`datacenter1` is only an example; verify it with `SELECT data_center FROM system.local;` in your real environment. Production requires TLS, authentication, credentials from a secret manager, timeouts, and appropriate connection policies.

**Do not use `ReactiveCqlTemplate` to auto-create keyspaces on every application startup**. DDL and migrations should belong to a controlled deployment workflow.

### 5.3. ReactiveSessionFactory and template bean

`ReactiveCqlTemplate` has a constructor accepting **`ReactiveSessionFactory`**. If the framework/configuration already provides the bean, simply inject it; otherwise, define the bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.data.cassandra.ReactiveSessionFactory;
import org.springframework.data.cassandra.core.cql.ReactiveCqlTemplate;

@Configuration(proxyBeanMethods = false)
public class ReactiveCqlConfiguration {

    @Bean
    ReactiveCqlTemplate reactiveCqlTemplate(
        ReactiveSessionFactory sessionFactory
    ) {
        return new ReactiveCqlTemplate(sessionFactory);
    }
}
```

Declare this bean **only if the application does not already define an equivalent bean**; `AbstractReactiveCassandraConfiguration` can create `reactiveCqlTemplate()` automatically. `ReactiveSessionFactory` should be a Spring-managed bean, never creating a new `CqlSession` per query.

### 5.4. Prefer injecting the interface

```java
import org.springframework.data.cassandra.core.cql.ReactiveCqlOperations;
import org.springframework.stereotype.Repository;

@Repository
public class LowLevelMessageDao {

    private final ReactiveCqlOperations cql;

    public LowLevelMessageDao(ReactiveCqlOperations cql) {
        this.cql = cql;
    }
}
```

`ReactiveCqlTemplate` implements **`ReactiveCqlOperations`**. Injecting the interface makes testing/mocking/stubbing easier and reduces coupling to the implementation. The template can be **shared across threads** once configured; only publishers and statements should be created per request.

## 6. Low-level CQL: execute with INSERT, UPDATE, and DELETE

### 6.1. INSERT with bind markers

`ReactiveCqlOperations.execute(String, Object...)` returns **`Mono<Boolean>`**. When varargs arguments are provided, Spring Data uses a **prepared statement** and binds values by position.

```java
import java.time.Instant;
import java.util.UUID;

import reactor.core.publisher.Mono;
import org.springframework.data.cassandra.core.cql.ReactiveCqlOperations;

public class MessageWriteDao {

    private static final String INSERT = """
        INSERT INTO sdc_reactive_lab.messages_by_thread
        (tenant_id, thread_id, created_at, message_id, body, author_id)
        VALUES (?, ?, ?, ?, ?, ?)
        """;

    private final ReactiveCqlOperations cql;

    public MessageWriteDao(ReactiveCqlOperations cql) {
        this.cql = cql;
    }

    public Mono<Boolean> insert(
        UUID tenantId, UUID threadId, Instant createdAt,
        UUID messageId, String body, UUID authorId
    ) {
        return cql.execute(
            INSERT,
            tenantId, threadId, createdAt,
            messageId, body, authorId
        );
    }
}
```

**Meaning:**

- `execute(...)` represents a CQL write operation inside a publisher.
- Java arguments are bound in the exact order of the `?` markers.
- `Mono<Boolean>` emits the result **after subscription and statement completion**.
- For an `INSERT` **without `IF`**, `true` generally means the unconditional statement was applied per CQL semantics—it **does not** prove the row did not already exist.
- Cassandra `INSERT` has **upsert** semantics by primary key; if you need insert-only creation, consider `IF NOT EXISTS` and inspect the applied flag.

### 6.2. UPDATE must supply the full key

```java
private static final String UPDATE_BODY = """
    UPDATE sdc_reactive_lab.messages_by_thread
    SET body = ?
    WHERE tenant_id = ?
      AND thread_id = ?
      AND created_at = ?
      AND message_id = ?
    """;

public Mono<Boolean> updateBody(
    UUID tenantId, UUID threadId, Instant createdAt,
    UUID messageId, String newBody
) {
    return cql.execute(
        UPDATE_BODY,
        newBody, tenantId, threadId, createdAt, messageId
    );
}
```

This is a fragment extending `MessageWriteDao` using `cql` from the previous example. Because the table has a composite partition key and two clustering columns, updating a single message requires specifying all four columns: **`tenant_id`, `thread_id`, `created_at`, `message_id`**.

**Do not interpret `UPDATE` returning `true` as "the old row definitely existed"**. Cassandra `UPDATE` is normally an upsert; a non-existent key can create data if the statement is valid. To enforce preconditions, use LWT or a dedicated business mechanism.

### 6.3. DELETE by primary key

```java
private static final String DELETE_ONE = """
    DELETE FROM sdc_reactive_lab.messages_by_thread
    WHERE tenant_id = ?
      AND thread_id = ?
      AND created_at = ?
      AND message_id = ?
    """;

public Mono<Boolean> deleteOne(
    UUID tenantId, UUID threadId, Instant createdAt, UUID messageId
) {
    return cql.execute(
        DELETE_ONE, tenantId, threadId, createdAt, messageId
    );
}
```

`DELETE` creates a **tombstone**; `true` does not guarantee the row previously existed or that bytes were physically removed immediately. Be mindful of TTLs, write timestamps, retries, and consistency when a subsequent read returns unexpected results.

### 6.4. When Boolean is not needed, use then()

In command services, you may only care about completion:

```java
public Mono<Void> insertAndComplete(MessageDto message) {
    return cql.execute(
        INSERT,
        message.tenantId(), message.threadId(), message.createdAt(),
        message.messageId(), message.body(), message.authorId()
    ).then();
}
```

`then()` ignores the `Boolean` value while **still propagating errors** downstream. Do not use `then()` if the statement includes `IF NOT EXISTS`/`IF ...` and the business logic needs to check for `false`; in that case, branch on the applied flag.

## 7. Multi-row SELECT: query + RowMapper

### 7.1. Lean DTO without entity mapping

`ReactiveCqlTemplate` works with low-level CQL; you map each `Row` into a DTO yourself:

```java
import java.time.Instant;
import java.util.UUID;

public record MessageDto(
    UUID tenantId,
    UUID threadId,
    Instant createdAt,
    UUID messageId,
    String body,
    UUID authorId
) {}
```

`MessageDto` is a Java record and **needs no `@Table`, `@Column`, or `@PrimaryKey`**. The DAO itself is responsible for selecting column names and parsing types.

### 7.2. Spring Data Cassandra's RowMapper

```java
import org.springframework.data.cassandra.core.cql.RowMapper;

public final class MessageRowMapper
        implements RowMapper<MessageDto> {

    @Override
    public MessageDto mapRow(
        com.datastax.oss.driver.api.core.cql.Row row, int rowNum
    ) {
        return new MessageDto(
            row.getUuid("tenant_id"),
            row.getUuid("thread_id"),
            row.getInstant("created_at"),
            row.getUuid("message_id"),
            row.getString("body"),
            row.getUuid("author_id")
        );
    }
}
```

Notes:

- `RowMapper` is in package **`org.springframework.data.cassandra.core.cql`**.
- The Java driver's `Row` is accessed via typed getters such as `getUuid`, `getInstant`, and `getString`.
- Do not call `row.getString("created_at")` if the column is CQL `timestamp` expecting automatic conversion to `Instant`.
- Null regular columns can be valid; DTOs should define null handling if a field is required.
- Mapping runs on the row-emitting thread; avoid blocking I/O or heavy CPU processing inside `mapRow`.

### 7.3. DAO using query(String, RowMapper, args...)

```java
import java.util.UUID;

import reactor.core.publisher.Flux;
import org.springframework.data.cassandra.core.cql.ReactiveCqlOperations;

public class MessageReadDao {

    private static final String RECENT = """
        SELECT tenant_id, thread_id, created_at,
               message_id, body, author_id
        FROM sdc_reactive_lab.messages_by_thread
        WHERE tenant_id = ? AND thread_id = ?
        LIMIT ?
        """;

    private final ReactiveCqlOperations cql;
    private final MessageRowMapper mapper = new MessageRowMapper();

    public MessageReadDao(ReactiveCqlOperations cql) {
        this.cql = cql;
    }

    public Flux<MessageDto> recent(
        UUID tenantId, UUID threadId, int maxRows
    ) {
        if (tenantId == null || threadId == null) {
            return Flux.error(
                new IllegalArgumentException("Missing partition key")
            );
        }
        if (maxRows < 1 || maxRows > 100) {
            return Flux.error(
                new IllegalArgumentException("LIMIT must be between 1..100")
            );
        }

        return cql.query(
            RECENT, mapper,
            tenantId, threadId, maxRows
        );
    }
}
```

**Both partition key parts are required.** `WHERE thread_id = ?` alone does not match the table's access pattern. `LIMIT ?` is bound to cap server-side results; the application validates `maxRows` so requests cannot arbitrarily demand millions of rows.

**Ordering:** Cassandra returns rows in clustering order within the partition, so the query can retrieve newest messages first. Never extrapolate this ordering into a global order across multiple partitions.

### 7.4. Multi-row queries do not return a List by default

`cql.query(...)` returns `Flux<MessageDto>`. If an endpoint genuinely needs a small list, you can do:

```java
Mono<List<MessageDto>> page = dao.recent(
    tenantId, threadId, 20
).collectList();
```

Only call `collectList()` when total rows are already **bounded and controlled**. On queries without `LIMIT`, this can materialize the entire result in heap, negating streaming benefits and increasing memory pressure.

## 8. Low-level SELECT variants

### 8.1. queryForRows: fetch Raw Rows to map inline

When mapping is simple, you do not need a dedicated `RowMapper` class:

```java
Flux<MessageDto> messages = cql.queryForRows(
    """
    SELECT tenant_id, thread_id, created_at,
           message_id, body, author_id
    FROM sdc_reactive_lab.messages_by_thread
    WHERE tenant_id = ? AND thread_id = ?
    LIMIT ?
    """,
    tenantId, threadId, 20
).map(row -> new MessageDto(
    row.getUuid("tenant_id"),
    row.getUuid("thread_id"),
    row.getInstant("created_at"),
    row.getUuid("message_id"),
    row.getString("body"),
    row.getUuid("author_id")
));
```

`queryForRows` returns **`Flux<com.datastax.oss.driver.api.core.cql.Row>`**. Convert rows into DTOs close to the data access layer; avoid leaking `Row` or driver-specific types up to the Web API whenever possible.

### 8.2. queryForObject: single column, single row

Example querying `COUNT(*)` on a partition in the lab:

```java
Mono<Long> count = cql.queryForObject(
    """
    SELECT COUNT(*)
    FROM sdc_reactive_lab.messages_by_thread
    WHERE tenant_id = ? AND thread_id = ?
    """,
    Long.class,
    tenantId, threadId
);
```

`queryForObject(String, Class<T>, Object...)` expects **one row and one column** (here `COUNT(*)`). Incorrect row or column counts throw `IncorrectResultSizeDataAccessException` per contract. For a CQL `null` value, the reactive method can return `Mono.empty()`.

**Performance note:** `COUNT(*)` in Cassandra has to count the relevant rows; do not put it on an API's hot path just to show a total message count on every page load. If business requirements call for exact or approximate counters, design a dedicated read model or aggregation.

### 8.3. queryForMap: flexible single row

```java
Mono<java.util.Map<String, Object>> one = cql.queryForMap(
    """
    SELECT body, author_id
    FROM sdc_reactive_lab.messages_by_thread
    WHERE tenant_id = ? AND thread_id = ?
      AND created_at = ? AND message_id = ?
    """,
    tenantId, threadId, createdAt, messageId
);
```

`queryForMap` fits ad-hoc queries without a fixed model, but remember:

- Expects **one row**; zero or multiple rows can trigger a result-size error.
- `Map` gives up type safety compared to a DTO.
- Null-value semantics and key names must be handled explicitly when exposed over an API.

### 8.4. queryForFlux: multiple values of a single column

```java
Flux<String> bodies = cql.queryForFlux(
    """
    SELECT body
    FROM sdc_reactive_lab.messages_by_thread
    WHERE tenant_id = ? AND thread_id = ?
    LIMIT ?
    """,
    String.class,
    tenantId, threadId, 20
);
```

`queryForFlux(..., String.class, ...)` suits queries selecting **one column** across multiple rows. Do not pass `MessageDto.class` expecting the library to auto-map multiple columns into a record; that is the job of `RowMapper` or higher-level entity mapping.

### 8.5. Key lookup returning Mono.empty when absent

An exact-key query might find no row. Instead of forcing `queryForObject`, use:

```java
Mono<MessageDto> byKey = cql.queryForRows(
    """
    SELECT tenant_id, thread_id, created_at,
           message_id, body, author_id
    FROM sdc_reactive_lab.messages_by_thread
    WHERE tenant_id = ? AND thread_id = ?
      AND created_at = ? AND message_id = ?
    """,
    tenantId, threadId, createdAt, messageId
).next().map(row -> new MessageDto(
    row.getUuid("tenant_id"),
    row.getUuid("thread_id"),
    row.getInstant("created_at"),
    row.getUuid("message_id"),
    row.getString("body"),
    row.getUuid("author_id")
));
```

Here `next()` turns `Flux<Row>` into a `Mono<Row>` taking the first element, and **may complete empty** if no record exists. Use this when CQL filters by the **exact primary key**, so at most one row is expected. If the query is supposed to return exactly one row and zero rows is a business error, pick the appropriate API and error handling explicitly.

## 9. Prepared CQL and bind parameters

### 9.1. When does Spring prepare statements?

The Spring Data Cassandra documentation distinguishes:

- `query("SELECT ...", mapper)` with **static CQL** and no bind arguments usually executes as a direct statement without prior preparation.
- `query("SELECT ... WHERE id = ?", mapper, id)` with arguments uses a **prepared statement**, binding arguments by position.
- `execute("UPDATE ... WHERE id = ?", arg1, id)` likewise uses prepared statements.
- The API offers `ReactivePreparedStatementCreator` and `PreparedStatementBinder` for custom prepare/bind control when needed.

`PreparedStatement` instances are **cached in Java driver 4.x**; most applications do not need to build an additional string-to-prepared-statement cache.

### 9.2. Do not concatenate input into CQL strings

**Avoid:**

```java
String cql = "SELECT body FROM messages_by_thread " +
    "WHERE tenant_id = " + userProvidedTenant +
    " AND thread_id = " + userProvidedThread;
```

Even though UUIDs normally contain no quotes, concatenating inputs into CQL risks formatting bugs, produces ever-changing query strings, prevents parameterization, and builds a dangerous habit if `text` columns are used later.

**Prefer:**

```java
Flux<String> bodies = cql.queryForFlux(
    """
    SELECT body
    FROM sdc_reactive_lab.messages_by_thread
    WHERE tenant_id = ? AND thread_id = ?
    LIMIT ?
    """,
    String.class,
    tenantId, threadId, 20
);
```

CQL retains a **fixed structure**, and parameters are passed as typed values. The driver and server handle binding against prepared statement metadata.

### 9.3. PreparedStatementCreator and Binder

When you need explicit control over preparation, Spring Data 4.5 supports this overload:

```java
import reactor.core.publisher.Flux;
import org.springframework.data.cassandra.core.cql.ReactiveCqlOperations;

public Flux<String> findBodiesWithCallbacks(
    ReactiveCqlOperations cql,
    UUID tenantId,
    UUID threadId
) {
    return cql.query(
        session -> session.prepare("""
            SELECT body
            FROM sdc_reactive_lab.messages_by_thread
            WHERE tenant_id = ? AND thread_id = ?
            LIMIT 20
            """),
        prepared -> prepared.bind(tenantId, threadId),
        (row, rowNum) -> row.getString("body")
    );
}
```

Here:

1. **ReactivePreparedStatementCreator** calls `session.prepare(CQL)` via `ReactiveSession`.
2. **PreparedStatementBinder** creates a bound statement with `tenantId` and `threadId`.
3. **RowMapper** converts each `Row` into a `String`.
4. `query(...)` returns `Flux<String>` for the caller to subscribe to.

You do not need callbacks for every query: the CQL + varargs overloads suffice for most cases. Callbacks fit when applying special statement settings or binding via statement metadata.

### 9.4. CQL parameter binding does not replace authorization

Properly binding `tenantId` does not mean the caller is authorized to read that tenant. The API layer must **authenticate the user**, derive the tenant scope from a trusted security context, and enforce access control. Never take `tenantId` directly from a raw URL path into a query and treat the `WHERE` clause as multi-tenancy isolation.

## 10. Configuring page size, LIMIT, and ReactiveResultSet

### 10.1. Page size is not LIMIT

In Cassandra:

- **`LIMIT 20`**: caps the total number of rows returned by the query.
- **Page size / fetch size 20**: target number of rows fetched per **single page between driver and server**, not the overall limit.
- **`Flux`**: a mechanism to consume results via `onNext` signals and demand; it does not imply all elements are loaded into memory upfront.
- **Paging state**: the continuation position between pages, **not an immutable transactional snapshot**.

| Setting | Caps total rows? | Can it fetch more pages? |
|---|---|---|
| `LIMIT 20`, page size 100 | Yes, at most 20 | Usually one page if satisfied |
| `LIMIT 1000`, page size 50 | Yes, at most 1000 | Potentially multiple pages |
| No `LIMIT`, page size 50 | **No** | Can continue across many pages |
| `flux.take(20)` after an unlimited query | Only caps downstream items | Driver may already have fetched a larger page and server still processes the query accordingly |

### 10.2. Per-statement page size

Java driver 4.x allows configuring `setPageSize`:

```java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.newInstance(
    """
    SELECT tenant_id, thread_id, created_at,
           message_id, body, author_id
    FROM sdc_reactive_lab.messages_by_thread
    WHERE tenant_id = ? AND thread_id = ?
    LIMIT ?
    """,
    tenantId, threadId, 100
).setPageSize(25);

Flux<MessageDto> messages = cql.query(
    statement, new MessageRowMapper()
);
```

`Statement<?>` is accepted by `ReactiveCqlOperations.query(...)`. `SimpleStatement` carries the query string and driver-bound values; to optimize repeatedly executed queries, use Spring's prepared overloads or prepare statements explicitly.

**Java driver statements are immutable**: `setPageSize(25)` returns a new statement, so you must **chain or assign the return value** rather than calling the setter and ignoring it.

### 10.3. Template-level page size

`ReactiveCqlTemplate` also exposes `setPageSize(int)` (the older `setFetchSize` method is deprecated):

```java
@Bean
ReactiveCqlTemplate reactiveCqlTemplate(
    ReactiveSessionFactory factory
) {
    ReactiveCqlTemplate template = new ReactiveCqlTemplate(factory);
    template.setPageSize(64);
    return template;
}
```

Only use this snippet in place of the bean configuration in Section 5 if the app does not already have an equivalent bean. Choose page size based on row width, SLAs, and load; `64` is just an example.

### 10.4. ReactiveResultSet.rows() vs. availableRows()

At a lower level:

```java
import org.springframework.data.cassandra.ReactiveResultSet;

Mono<ReactiveResultSet> resultSet = cql.queryForResultSet(
    """
    SELECT tenant_id, thread_id, created_at,
           message_id, body, author_id
    FROM sdc_reactive_lab.messages_by_thread
    WHERE tenant_id = ? AND thread_id = ?
    LIMIT ?
    """,
    tenantId, threadId, 100
);

Flux<MessageDto> allRows = resultSet.flatMapMany(
    result -> result.rows()
        .map(row -> new MessageDto(
            row.getUuid("tenant_id"),
            row.getUuid("thread_id"),
            row.getInstant("created_at"),
            row.getUuid("message_id"),
            row.getString("body"),
            row.getUuid("author_id")
        ))
);
```

**`ReactiveResultSet`** provides two key methods:

| Method | Meaning |
|---|---|
| **`rows()`** | `Flux<Row>` that handles **transparent paging**, fetching subsequent pages based on reactive demand |
| **`availableRows()`** | `Flux<Row>` covering only the **currently buffered chunk/page**, without automatically fetching further pages |

`availableRows()` is useful when manually building page continuation, provided you understand paging state and result set lifetimes. For most multi-row mapping scenarios, `cql.query(...)` or `result.rows()` is simpler and less error-prone.

`ReactiveResultSet` exposes **execution info** and column definitions; it is a low-level abstraction and **not thread-safe** according to its Javadoc. Do not share a single result set across multiple subscribers or threads arbitrarily.

### 10.5. Backpressure does not fix expensive CQL

`Flux` provides demand/backpressure so the application can pace row consumption. However, it **does not**:

- Turn a full-table `SELECT *` into a single-partition read.
- Eliminate secondary index scan, tombstone, or coordinator fan-out overhead.
- Guarantee the driver fetches strictly one row at a time rather than by page.
- Maintain a consistent multi-page snapshot in the presence of concurrent writers.
- Replace `LIMIT`, bucketing, and API-level pagination tokens.

Combine **partition-key queries**, `LIMIT`, page size, concurrency caps, and real p95/p99 observability.

## 11. Reactive composition for business services

### 11.1. flatMap: write then read back

Example reading a message only after the mutation has executed:

```java
public Mono<MessageDto> createThenRead(MessageDto dto) {
    return writeDao.insert(
        dto.tenantId(), dto.threadId(), dto.createdAt(),
        dto.messageId(), dto.body(), dto.authorId()
    ).flatMap(applied -> {
        if (!applied) {
            return Mono.error(
                new IllegalStateException("Write was not applied")
            );
        }
        return readDao.findByPrimaryKey(
            dto.tenantId(), dto.threadId(),
            dto.createdAt(), dto.messageId()
        );
    });
}
```

`findByPrimaryKey` here is a DAO helper built with `queryForRows(...).next()` as in Section 8.5. Because `flatMap` is invoked only after the upstream emits a value, the chain expresses **async ordering** without blocking.

**However:** standard inserts are upserts, so `applied=true` does not prove this was a brand-new record. Moreover, a `SELECT` after write still depends on read/write consistency levels and concurrent writers.

### 11.2. thenMany: emit a list after write completes

```java
public Flux<MessageDto> writeAndList(
    MessageDto dto, int limit
) {
    return writeDao.insert(
        dto.tenantId(), dto.threadId(), dto.createdAt(),
        dto.messageId(), dto.body(), dto.authorId()
    ).thenMany(
        readDao.recent(dto.tenantId(), dto.threadId(), limit)
    );
}
```

`thenMany` discards the `Boolean` result; if the statement is a **conditional insert** where `false` means failure, this pattern can mask an unmet condition. With CAS/LWT, **check the applied flag before continuing**.

### 11.3. Do not create nested subscriptions

**Wrong:**

```java
return writeDao.insert(...).doOnNext(ok -> {
    readDao.recent(tenantId, threadId, 20)
        .subscribe(); // Unmanaged side effect.
});
```

**Structurally right:**

```java
return writeDao.insert(...)
    .flatMapMany(ok ->
        ok
            ? readDao.recent(tenantId, threadId, 20)
            : Flux.error(new IllegalStateException("CAS failed"))
    );
```

Both snippets assume existing variables/call sites to illustrate **Reactor operators**, not standalone runnable code. When chaining publishers, use `flatMap`/`flatMapMany`/`concatMap`/`then` instead of nested `subscribe()`.

### 11.4. flatMap can parallelize multiple operations

`Flux.fromIterable(commands).flatMap(command -> cql.execute(...))` can issue multiple requests in parallel. This benefits independent partitions, provided you **bound concurrency** and define retry policies:

```java
Flux<Boolean> results = Flux.fromIterable(commands)
    .flatMap(
        cmd -> writeDao.insert(
            cmd.tenantId(), cmd.threadId(), cmd.createdAt(),
            cmd.messageId(), cmd.body(), cmd.authorId()
        ),
        8 // Up to 8 inner publishers running concurrently.
    );
```

Do not blindly apply concurrency to updates requiring **ordering** on the same row. If sequential execution within a stream is needed, consider `concatMap`; even then, Java call order **does not turn Cassandra writes into CAS** against other concurrent writers.

## 12. CAS/LWT conditions via execute: Mono<Boolean> shines

### 12.1. UPDATE with IF

When business rules require transitioning a document from `DRAFT` to `PUBLISHED` only if its current state matches, you need LWT/conditional CQL. Our earlier table has no `status`, so create a **dedicated status table**:

```sql
CREATE TABLE IF NOT EXISTS sdc_reactive_lab.documents_by_id (
    document_id uuid PRIMARY KEY,
    status text,
    body text
);

INSERT INTO sdc_reactive_lab.documents_by_id
(document_id, status, body)
VALUES (
    ffffffff-ffff-ffff-ffff-ffffffffffff,
    'DRAFT',
    'Draft copy'
);
```

CAS CQL:

```sql
UPDATE sdc_reactive_lab.documents_by_id
SET status = 'PUBLISHED'
WHERE document_id = ffffffff-ffff-ffff-ffff-ffffffffffff
IF status = 'DRAFT';
```

### 12.2. ReactiveCqlTemplate returns the applied flag

```java
public Mono<Boolean> publishDocument(UUID documentId) {
    return cql.execute(
        """
        UPDATE sdc_reactive_lab.documents_by_id
        SET status = ?
        WHERE document_id = ?
        IF status = ?
        """,
        "PUBLISHED", documentId, "DRAFT"
    );
}
```

- **`true`**: the LWT condition succeeded (`[applied]=true`).
- **`false`**: the condition was not met (`[applied]=false`), e.g., already `PUBLISHED` or row not in `DRAFT`.
- **`onError`**: driver error, timeout, cluster unavailable, invalid CQL, etc.; **not** equivalent to `false`.

There is no guarantee the HTTP response reaches the caller if the client times out; an LWT may have executed without the client knowing. Use idempotency/reconciliation with an operation ID when required by the business.

### 12.3. Turning Boolean into a business outcome

```java
public Mono<Void> publishOrConflict(UUID documentId) {
    return publishDocument(documentId)
        .flatMap(applied -> {
            if (applied) {
                return Mono.<Void>empty();
            }
            return Mono.error(
                new org.springframework.dao
                    .OptimisticLockingFailureException(
                        "Document is no longer DRAFT"
                    )
            );
        });
}
```

**Distinction:** This is **hand-written CQL CAS**, not automatic `@Version` from `ReactiveCassandraTemplate`. `ReactiveCqlTemplate` does not understand entity versions; it simply sends the CQL condition you write.

### 12.4. LWT does not support custom write timestamps

With conditional mutations, Cassandra restricts custom timestamps. Do not arbitrarily add `USING TIMESTAMP` to queries containing `IF` to "preserve ordering"—server rules for LWT differ from regular writes. Additionally, **LWT carries coordination cost** and uses `SERIAL`/`LOCAL_SERIAL` consistency; do not use it on every mutation when no invariant requires it.

## 13. A strong fit for low-level CQL: counters

The Spring Data Cassandra reference highlights `ReactiveCqlTemplate` as well-suited for **counter increments** and ad-hoc CRUD, because these operations rely on specialized CQL where entity mapping adds little value.

### 13.1. Create a dedicated counter table

```sql
CREATE TABLE IF NOT EXISTS sdc_reactive_lab.message_metrics (
    tenant_id uuid,
    metric_name text,
    total counter,
    PRIMARY KEY ((tenant_id), metric_name)
);
```

The table contains key columns and a **counter column** `total`. Do not mix counter columns with regular non-key columns in the same table.

### 13.2. Incrementing a counter reactively

```java
public Mono<Boolean> incrementMetric(
    UUID tenantId, String metricName
) {
    return cql.execute(
        """
        UPDATE sdc_reactive_lab.message_metrics
        SET total = total + 1
        WHERE tenant_id = ? AND metric_name = ?
        """,
        tenantId, metricName
    );
}
```

This is a low-level CQL counter update without needing a `@Version` Java entity. However:

- Counter increments are **not idempotent**: retrying after a timeout can increment the counter again.
- Do not treat counters as "exact counts that can never drift" in workflows with retries or duplicates unless explicitly designed for it.
- Do not apply regular-column TTL rules to counters.
- If exact business accounting is required, use event IDs, deduplication, and external reconciliation rather than relying solely on counters.

### 13.3. Reading a counter

```java
Mono<Long> value = cql.queryForObject(
    """
    SELECT total
    FROM sdc_reactive_lab.message_metrics
    WHERE tenant_id = ? AND metric_name = ?
    """,
    Long.class,
    tenantId, "messages_received"
);
```

This is a single-row/single-column `queryForObject` example; if the counter row has never been initialized, handle the API's zero/missing contract rather than assuming every query returns `0L`.

## 14. Reactive error handling and timeouts

### 14.1. Exceptions flow through onError

`ReactiveCqlTemplate` translates applicable driver errors into Spring's **`DataAccessException`**. Errors inside a publisher are delivered via **`onError`** after subscription, not necessarily thrown immediately when calling the method returning `Mono`.

Example:

```java
public Flux<MessageDto> recentWithLogging(
    UUID tenantId, UUID threadId
) {
    return readDao.recent(tenantId, threadId, 20)
        .doOnError(error ->
            logger.warn(
                "Cassandra read failed for thread {}",
                threadId, error
            )
        );
}
```

`logger` here is the service logger. In production, avoid logging message bodies or sensitive customer data; stick to correlation IDs, operation types, latency, and sanitized keys.

### 14.2. onErrorResume needs an explicit policy

**Avoid:**

```java
return readDao.recent(tenantId, threadId, 20)
    .onErrorResume(error -> Flux.empty());
```

This code turns **database unavailable** into "the thread has no messages," misleading users and monitoring systems.

If a real fallback exists, catch only **specific error types**, backed by metrics and a clear business contract:

```java
return readDao.recent(tenantId, threadId, 20)
    .onErrorMap(
        org.springframework.dao.DataAccessException.class,
        ex -> new MessageReadFailureException(
            "Failed to read from Cassandra", ex
        )
    );
```

`MessageReadFailureException` is an application-defined exception. Do not automatically retry mapping errors, invalid queries, or authorization errors.

### 14.3. Reactor timeouts differ from driver timeouts

```java
Mono<MessageDto> message = readDao.findByPrimaryKey(
    tenantId, threadId, createdAt, messageId
).timeout(java.time.Duration.ofSeconds(2));
```

Reactor's `timeout(...)` sets a time limit **on the publisher chain**. It cancels the subscription and signals `TimeoutException`, but **does not prove the Cassandra server did not execute the query or mutation**. The driver also has its own per-request timeout configuration.

For **mutations**, especially counters and LWTs, a timeout leaves the outcome **indeterminate**; do not retry blindly.

### 14.4. Conditional retries

For **read-only** queries with well-defined transient failure handling, retrying can make sense when bounded by max attempts, backoff, and an overall deadline:

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Flux<MessageDto> result = readDao.recent(
    tenantId, threadId, 20
).retryWhen(
    Retry.backoff(2, Duration.ofMillis(100))
        .filter(error -> isTransientReadError(error))
);
```

`isTransientReadError` is an application-defined predicate targeting retryable errors; never assume every `RuntimeException` is transient. For writes, verify **idempotency** and timestamp/TTL effects before enabling retries.

## 15. Using ReactiveCqlTemplate in Spring WebFlux

The controller simply **returns the publisher** for the framework to subscribe to:

```java
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/tenants/{tenantId}/threads/{threadId}")
public class MessageController {

    private final MessageReadDao readDao;

    public MessageController(MessageReadDao readDao) {
        this.readDao = readDao;
    }

    @GetMapping("/messages")
    public Flux<MessageDto> recent(
        @PathVariable UUID tenantId,
        @PathVariable UUID threadId,
        @RequestParam(defaultValue = "20") int limit
    ) {
        return readDao.recent(tenantId, threadId, limit);
    }

    @GetMapping("/messages/by-key")
    public Mono<ResponseEntity<MessageDto>> byKey(
        @PathVariable UUID tenantId,
        @PathVariable UUID threadId,
        @RequestParam java.time.Instant createdAt,
        @RequestParam UUID messageId
    ) {
        return readDao.findByPrimaryKey(
            tenantId, threadId, createdAt, messageId
        )
        .map(ResponseEntity::ok)
        .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

**Notes for completeness:**

- `MessageReadDao` must define the `findByPrimaryKey` helper following the `queryForRows(...).next()` pattern in Section 8.5.
- This controller snippet illustrates routing; production must add **authentication/authorization**, tenant access validation, rate limiting, and response bounds.
- `@RequestParam Instant` requires clients to send a valid timestamp format compatible with Spring WebFlux binding.
- Never call `subscribe()` or `block()` in the controller; the framework manages subscription and the HTTP response lifecycle.

### 15.1. HTTP streaming does not mean unbounded streams

Returning `Flux<MessageDto>` can cause WebFlux to stream data depending on content negotiation and codecs. Still, an API must never dump all messages of a thread unboundedly just because it is reactive.

Design endpoints with:

- `LIMIT` validated at the service/DAO layer.
- An appropriate driver page size.
- Rate limiting and tenant authorization.
- Paging-state continuation rules if data volume is large.
- Timeout and cancellation handling.

If pagination spans multiple HTTP requests, **paging state must be managed securely**, wrapped in a protected opaque token, and never reused across altered queries or bind parameters; paging is not an immutable snapshot.

## 16. Comparing with ReactiveCassandraTemplate and reactive repositories

### 16.1. When you want entity mapping

With a Java entity:

```java
@Table("messages_by_thread")
public class MessageEntity {
    // Composite primary key and regular columns...
}
```

`ReactiveCassandraTemplate` can read and write directly through the mapping context and converters, for example:

```java
Flux<MessageEntity> values = reactiveCassandraTemplate.select(
    org.springframework.data.cassandra.core.query.Query.query(
        org.springframework.data.cassandra.core.query.Criteria
            .where("tenant_id").is(tenantId),
        org.springframework.data.cassandra.core.query.Criteria
            .where("thread_id").is(threadId)
    ).limit(20),
    MessageEntity.class
);
```

This snippet assumes `MessageEntity` has valid primary key mappings and `reactiveCassandraTemplate` is injected; it is shown only to compare abstractions. By contrast, with **`ReactiveCqlTemplate`**, the application explicitly writes `SELECT` and `RowMapper`.

### 16.2. Detailed comparison table

| Criterion | ReactiveCqlTemplate | ReactiveCassandraTemplate | Reactive repository |
|---|---|---|---|
| Writing CQL | Direct | Can use DSL or `Statement` | Via derived methods/`@Query` |
| Returns Reactor publisher | Yes | Yes | Yes |
| Entity mapping annotations | **Not applied automatically** | Yes | Yes |
| Custom `RowMapper` | Direct, convenient | Typically uses converters/mapping | Typically entities/projections |
| Counters / ad-hoc CQL | Well-suited | Can drop to lower-level API | Not always the cleanest fit |
| Requires partition-key queries | **Yes** | **Yes** | **Yes** |
| Creates cross-partition transactions | No | No | No |
| LWT | Write CQL `IF` directly | Mapping/options APIs where applicable | Supported via paths like `@Version` |

**Do not confuse `ReactiveCqlTemplate` with `ReactiveCassandraTemplate.getReactiveCqlOperations()`**. If the app already injects `ReactiveCassandraTemplate`, you can reach the CQL layer via `getReactiveCqlOperations()` without necessarily declaring a duplicate bean.

### 16.3. When should you switch API tiers?

A DAO maintaining hundreds of lines of `RowMapper` boilerplate for stable entities can often be simplified with `ReactiveCassandraTemplate` mapping. Conversely, when querying counters, schema metadata, or a tiny slice of columns, `ReactiveCqlTemplate` gives clearer CQL control.

**Do not switch API tiers based solely on performance assumptions**. Both sit on the same driver and Cassandra backend; measure the generated CQL, partition access, page size, serialization, and end-to-end latency.

## 17. Testing with StepVerifier and real Cassandra

### 17.1. Why reactive tests must use a subscriber

A test like:

```java
Mono<Boolean> pending = writeDao.insert(...);
// No subscribe, no verify -> database was never exercised.
```

is insufficient because it only constructs the publisher. Use **`StepVerifier`** (`reactor-test`) to subscribe and assert signals.

Test dependency (if not already brought in by the BOM/test starter):

```xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 17.2. Integration test: Insert -> Read -> Update -> Delete

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import reactor.test.StepVerifier;

@SpringBootTest
class MessageReactiveCqlIT {

    @Autowired
    private MessageWriteDao writeDao;

    @Autowired
    private MessageReadDao readDao;

    @Test
    void shouldWriteReadUpdateDeleteWithReactiveCql() {
        UUID tenantId = UUID.randomUUID();
        UUID threadId = UUID.randomUUID();
        UUID messageId = UUID.randomUUID();
        UUID authorId = UUID.randomUUID();

        // CQL timestamps have millisecond precision.
        Instant createdAt = Instant.now()
            .truncatedTo(ChronoUnit.MILLIS);

        StepVerifier.create(
            writeDao.insert(
                tenantId, threadId, createdAt,
                messageId, "Before", authorId
            )
        )
        .expectNext(true)
        .verifyComplete();

        StepVerifier.create(
            readDao.findByPrimaryKey(
                tenantId, threadId, createdAt, messageId
            )
        )
        .assertNext(row -> {
            assertThat(row.body()).isEqualTo("Before");
            assertThat(row.messageId()).isEqualTo(messageId);
        })
        .verifyComplete();

        StepVerifier.create(
            writeDao.updateBody(
                tenantId, threadId, createdAt, messageId,
                "After"
            )
        )
        .expectNext(true)
        .verifyComplete();

        StepVerifier.create(
            readDao.findByPrimaryKey(
                tenantId, threadId, createdAt, messageId
            )
        )
        .assertNext(row ->
            assertThat(row.body()).isEqualTo("After")
        )
        .verifyComplete();

        StepVerifier.create(
            writeDao.deleteOne(
                tenantId, threadId, createdAt, messageId
            )
        )
        .expectNext(true)
        .verifyComplete();

        StepVerifier.create(
            readDao.findByPrimaryKey(
                tenantId, threadId, createdAt, messageId
            )
        )
        .verifyComplete(); // No onNext once the row is deleted.
    }
}
```

**To run this test for real**, complete both DAOs from Sections 6–8, register them as Spring beans (`@Repository` or `@Bean`), and ensure a Cassandra test instance and the `sdc_reactive_lab` schema exist. `@SpringBootTest` alone does not start a Cassandra server. You can use Testcontainers to manage a container lifecycle in CI.

**Do not treat mocked tests as proof of driver/paging/Cassandra semantics.** Mocks validate Reactor operator composition, whereas integration tests verify bind markers, CQL syntax, column types, and actual database behavior.

### 17.3. Testing when a query returns no row

```java
StepVerifier.create(
    readDao.findByPrimaryKey(
        UUID.randomUUID(),
        UUID.randomUUID(),
        Instant.now().truncatedTo(ChronoUnit.MILLIS),
        UUID.randomUUID()
    )
)
.verifyComplete();
```

This verifies the `Mono.empty()` contract for helpers built on `queryForRows(...).next()`. Never collapse `onError` into `Mono.empty()`, because connection/database failures must surface separately.

### 17.4. Testing LWT applied=false

Create a `DRAFT` document and call `publishDocument` the first time:

```java
StepVerifier.create(dao.publishDocument(documentId))
    .expectNext(true)
    .verifyComplete();
```

Second call with `IF status = 'DRAFT'`:

```java
StepVerifier.create(dao.publishDocument(documentId))
    .expectNext(false)
    .verifyComplete();
```

**Condition:** No other writer reverted the status to `DRAFT` between the two calls. Note that this tests CAS behavior, which is distinct from network errors where no applied flag is received.

## 18. Debugging and observability

### 18.1. Ordered checklist

1. **No data written:** Is there a subscriber? Did the controller return the publisher? Was a `Mono` accidentally ignored?
2. **WebFlux hangs/slows down:** Is `block()`, JDBC, blocking file I/O, or CPU-heavy mapping running on the event loop?
3. **Query rejected:** Does the CQL specify the full partition key and compatible `UUID`/`timestamp`/`int` types?
4. **Driver reports bound variable mismatch:** Does the `?` count match the argument order? Was `Long` passed instead of `Integer` for a CQL `int`?
5. **Empty Mono:** Does the exact-key query match a row? Are you using `queryForRows(...).next()` or `queryForObject` with a different contract?
6. **Read returns too much data:** Are `LIMIT` and paging configured, or is `collectList()` buffering an unbounded `Flux`?
7. **Duplicate writes:** Are there multiple subscriptions to a cold publisher or retries lacking idempotency?
8. **Write returns `true` but data didn't change:** Check LWW timestamps, concurrent writers, TTL/tombstones, or wrong `UPDATE` key columns.
9. **LWT returns `false`:** The precondition failed; this is not a connection error. Do not blindly retry.
10. **Timeout:** The write may still have executed; reconcile by primary key or operation ID.

### 18.2. Metrics to monitor

- Latency per CQL operation: p50/p95/p99.
- Driver request timeouts, in-flight requests, connection pool usage, and retries.
- Rows per page, pages fetched, and row/byte payload size.
- Reactor cancellations, backpressure/demand, dropped errors, and operator timeouts.
- Unexpected `block()` calls and event-loop stalls.
- Missing partition key queries, secondary index fan-out, and `ALLOW FILTERING`.
- Tombstone warnings, read latency, and compaction when TTLs are used.
- Rate of LWT `applied=false` (contention) separated from driver errors.

If enabling debug logging for `org.springframework.data.cassandra.core.cql.ReactiveCqlTemplate`, avoid exposing message bodies, tokens, or customer data; restrict log levels and retention per security policy.

### 18.3. Consistency and query option considerations

At the low level, `Statement<?>` can carry `setConsistencyLevel(...)`, `setPageSize(...)`, `setTimeout(...)`, and `setIdempotent(...)` depending on the driver API. These settings serve specific requirements and do not automatically improve every query.

For example, `LOCAL_QUORUM` only fits when replication and topology support it, and it does not turn a multi-partition scan into a partition lookup. Align consistency with paging, replica count, SLAs, and cluster capacity.

## 19. Key anti-patterns

| Anti-pattern | Why is it dangerous? | How to fix |
|---|---|---|
| Creating a `Mono` and discarding it | **No subscription** means no DB operation runs | Return the publisher or let execution infrastructure subscribe |
| Calling `block()` in a WebFlux controller | Blocks the event loop, degrading concurrency | Chain Reactor operators |
| Calling `subscribe()` in a service | Side effects/errors detach from request, breaking cancellation/tracing | Use `flatMap`/`then` and return the chain |
| Concatenating raw input into CQL | Dynamic query strings, escaping/binding bugs, security risks | Bind `?` via prepared overloads |
| Using `queryForObject` for multi-row queries | Violates result cardinality | Use `query` or `queryForRows` |
| Using `queryForMap` for fixed domain DTOs | Loses type safety and clear mapping | Use `RowMapper` and records |
| `Flux.collectList()` on queries without `LIMIT` | Can buffer huge row sets in heap | Paginate or cap total rows |
| Thinking page size equals limit | Can still fetch all pages | Add `LIMIT` and API pagination |
| Assuming `Flux` is always 100% non-blocking | Mappers or custom operators can block | Keep blocking I/O out of callbacks |
| Retrying all writes automatically | Can double counters, reset TTLs, or alter LWW order | Retry only after proving idempotency |
| Treating `execute(...)=true` as a new row | Unconditional INSERT/UPDATE is an upsert | Use LWT for create-if-absent |
| Swallowing errors with `onErrorResume(...empty)` | Disguises outages as "no data" | Classify errors and propagate real failures |
| Skipping tenant authorization checks | Allows cross-tenant reads despite valid CQL | Derive tenant scope from security context |
| Running `COUNT(*)` on every large page request | Counting Cassandra rows can be expensive | Use read models, counters, or cursor pagination |
| Using reactive repositories while calling sync `CqlTemplate` in `map` | Blocking does not disappear inside `Flux` | Switch to reactive CQL or isolate blocking properly |

## 20. Practice exercises

### Exercise 1 — Composition and subscription

Given:

```java
Mono<Boolean> saved = cql.execute(
    """
    INSERT INTO sdc_reactive_lab.documents_by_id
    (document_id, status, body)
    VALUES (?, ?, ?)
    """,
    UUID.randomUUID(), "DRAFT", "Hello"
);
```

**Question:** If you only assign `saved` and exit the method, has Cassandra necessarily received the INSERT? Why?

**Answer:** No. It is a cold publisher; a subscriber or reactive execution chain is required to trigger I/O.

### Exercise 2 — Choosing the right API

You need to execute:

1. `SELECT COUNT(*)` on a partition.
2. Read multiple rows into a DTO.
3. Read all columns as `Row`.
4. Increment a counter.
5. Persist an entity with `@Table` and custom converters.

**Hint:** `queryForObject`, `query(..., RowMapper)`, `queryForRows`, `execute`, and `ReactiveCassandraTemplate` respectively.

### Exercise 3 — Replacing concatenated CQL with bind markers

Code:

```java
String cql = "SELECT body FROM ... WHERE tenant_id = " + tenant;
```

Rewrite it using `?` and `queryForFlux(String, String.class, args...)`, and include the full composite partition key.

### Exercise 4 — Reading three rows from a thread

Using the lab dataset, write a `ReactiveCqlOperations.query(...)` call with `MessageRowMapper` to read the newest messages first. Why is `ORDER BY created_at DESC` across multiple partitions unnecessary?

**Guided answer:** `created_at` is already a clustering column sorted `DESC` within **a single partition**, so querying with both `tenant_id` and `thread_id` naturally reads in the desired order.

### Exercise 5 — queryForRows.next()

Write a `Mono<MessageDto> findByPrimaryKey(...)` helper using `queryForRows` and `next()`. If no row exists, how should the publisher complete? On a connection error, should it become empty?

**Answer:** No row -> `Mono.empty()`. Connection error -> `onError`, never masked as empty.

### Exercise 6 — Boolean from UPDATE

An `UPDATE` without `IF` returns `true`. Does that prove the row previously existed or won LWW?

**Answer:** No. It is not CAS; use LWT conditions or separate reads/reconciliation if required by business logic.

### Exercise 7 — Counter retries

A counter increment times out, and the system retries the same command. Why might the value be incremented twice? Propose an appropriate idempotency/reconciliation approach.

### Exercise 8 — Page size and LIMIT

A CQL query has no `LIMIT` but sets a Statement page size of 50. Does that guarantee at most 50 total rows are returned?

**Answer:** No. The driver/`ReactiveResultSet.rows()` can fetch multiple pages; page size only controls each fetch batch, not the overall total.

### Exercise 9 — WebFlux anti-pattern

Fix this code:

```java
@GetMapping("/messages")
public List<MessageDto> get() {
    return dao.recent(tenantId, threadId, 20)
        .collectList()
        .block();
}
```

Return `Flux<MessageDto>` or `Mono<List<MessageDto>>` directly and let the framework subscribe.

### Exercise 10 — CAS and the applied flag

Execute `UPDATE ... IF status = 'DRAFT'` twice on the same document; predict the `Mono<Boolean>` output on the first and second runs assuming no other writers.

### Exercise 11 — Testing a real publisher

Write a JUnit 5 `StepVerifier` test to:

1. Insert a message into a test Cassandra cluster.
2. Query by exact key and assert `body`.
3. Update `body` with reactive CQL.
4. Query again and assert the new value.
5. Delete and verify `Mono.empty()`.

### Exercise 12 — Fixing a memory-heavy query

An endpoint returns `Flux<Row>` from `SELECT *` without a partition `WHERE` clause; the caller invokes `collectList()`. List the risks and fix the schema/query, `LIMIT`, page size, output DTO, and rate limit.

### Exercise 13 — Multi-tenant authorization

A controller reads `tenantId` from the URL and runs `WHERE tenant_id = ?`. Why is a prepared statement **not enough** to prevent cross-tenant reads?

**Answer:** Binding only separates values from CQL syntax; the application must still authenticate identity and check permissions against a trusted tenant scope.

## 21. Self-check questions

1. **Which package does `ReactiveCqlTemplate` belong to?** `org.springframework.data.cassandra.core.cql`.
2. **Which interface should you prefer to inject?** `ReactiveCqlOperations`.
3. **Does `ReactiveCqlTemplate` auto-map `@Table` entities like `ReactiveCassandraTemplate`?** No.
4. **What does `execute(String, Object...)` return?** `Mono<Boolean>`.
5. **What does `query(String, RowMapper, args...)` return?** `Flux<T>`.
6. **What cardinality does `queryForObject` fit?** One row and one column when passing `Class<T>`, per the API contract.
7. **What does `queryForRows` return?** `Flux<Row>`.
8. **What does `queryForMap` return?** `Mono<Map<String,Object>>` for a single row.
9. **What does `queryForResultSet` return?** `Mono<ReactiveResultSet>`.
10. **Does calling a method returning `Mono` guarantee CQL has executed?** No, subscription is required.
11. **Should you call `block()` in a WebFlux controller?** No.
12. **Should you call nested `subscribe()` in a service for side effects?** No, compose and return the publisher.
13. **How does prepared CQL bind arguments?** `?` markers with varargs or a `Binder` callback.
14. **Is a CQL string with no arguments automatically a prepared statement?** Not by default; usually it runs as a static statement.
15. **Does a page size of 20 cap total query results at 20 rows?** No.
16. **Does `ReactiveResultSet.rows()` perform transparent paging?** Yes.
17. **Does `ReactiveResultSet.availableRows()` automatically fetch the next page?** No, only the current chunk.
18. **Does backpressure replace a partition key?** No.
19. **Does `execute(...)=true` on an `INSERT` without `IF` prove the row did not exist?** No.
20. **Do LWT `[applied]=false` and a driver error mean the same thing?** No.
21. **Are counter increments idempotent under retries?** No.
22. **How does `Mono.empty()` differ from `onError`?** Empty completion vs. failure.
23. **What is `StepVerifier` used for?** Subscribing and asserting signals/completion/errors in tests.
24. **Does `ReactiveCqlTemplate` speed up queries filtering without a partition key?** No.
25. **What is the risk of `collectList()` on an unbounded `Flux`?** Increased heap/memory usage and latency.
26. **Should CQL `COUNT(*)` be run on every list request?** Generally no, especially on large datasets.
27. **Does a request timeout guarantee a mutation was not applied?** No.
28. **Does the underlying reactive Java driver eliminate custom blocking I/O in application code?** No; custom callbacks can still block.
29. **Does the reactive API create multi-partition transactional snapshots?** No.
30. **When should you prefer `ReactiveCassandraTemplate`?** When you want entity mapping/conversion and query DSL instead of manual `Row` mapping.

## 22. Summary

- **`ReactiveCqlTemplate`** is the **low-level, reactive CQL** abstraction in Spring Data Cassandra; it implements `ReactiveCqlOperations` and is built/injected via `ReactiveSessionFactory`.
- `execute(...)` for writes returns **`Mono<Boolean>`**, `query(...)`/`queryForRows(...)` return **`Flux`**, and `queryForObject` / `queryForMap` return **`Mono`** matching their respective cardinalities.
- **Having a publisher does not mean the query ran**: a subscription is required. In WebFlux, **return `Mono`/`Flux`** so the framework subscribes; avoid `block()` and manual `subscribe()`.
- **Prepared statements + bind markers** pass typed parameters safely and leverage the driver cache, but do not replace authorization or partition key design.
- **`RowMapper`** maps each driver `Row` to a DTO; `ReactiveCqlTemplate` does not replace the entity mapper of `ReactiveCassandraTemplate`.
- **`LIMIT`** bounds total rows while **page size** controls each fetch batch; `ReactiveResultSet.rows()` performs transparent paging, whereas `availableRows()` reads only the currently buffered chunk.
- **Reactor operators** like `flatMap`, `then`, and `onErrorMap` enable non-blocking async composition; retries require understanding idempotency, especially for counters, LWTs, and TTLs.
- Cassandra still enforces **partition keys, clustering, consistency, LWW, tombstones, and paging**—reactive does not make broad scans cheap or provide cross-partition transactions.
- **Testing with `StepVerifier` against real Cassandra** verifies that publishers are subscribed to, CQL/binding/mapping work, and result contracts hold.

## References

1. [Spring Data Cassandra 4.5 — Reactive Infrastructure](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/reactive-cassandra.html): reactive composition/execution, Reactor, `ReactiveCqlTemplate`, and differences from `ReactiveCassandraTemplate`.
2. [Spring Data Cassandra 4.5 — CQL Template API](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/cql-template.html): `queryForObject`, `query`, `execute`, `RowMapper`, and reactive examples.
3. [Spring Data Cassandra 4.5 — ReactiveCqlTemplate JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/cql/ReactiveCqlTemplate.html): constructors, thread safety, method overloads, and exception translation.
4. [Spring Data Cassandra 4.5 — ReactiveCqlOperations JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/cql/ReactiveCqlOperations.html): signatures for `execute`, `query`, `queryForRows`, `queryForObject`, `queryForFlux`, and `queryForResultSet`.
5. [Spring Data Cassandra 4.5 — ReactiveResultSet JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/ReactiveResultSet.html): transparent paging `rows()`, `availableRows()`, result metadata, and `wasApplied()`.
6. [Spring Data Cassandra 4.5 — ReactiveSessionFactory JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/ReactiveSessionFactory.html): creating reactive sessions.
7. [Spring Data Cassandra 4.5 — AbstractReactiveCassandraConfiguration](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/config/AbstractReactiveCassandraConfiguration.html): reactive session factory and template beans.
8. [Spring Data Cassandra — Prepared Statements](https://docs.spring.io/spring-data/cassandra/reference/cassandra/prepared-statements.html): static CQL vs. prepared args, `ReactivePreparedStatementCreator`/`PreparedStatementBinder`, and driver cache.
9. [Spring Data Cassandra — Persisting Entities](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/template.html): differences between entity-mapping template and low-level CQL.
10. [Apache Cassandra — CQL DML](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `LIMIT`, and LWT.
11. [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): partition/clustering keys and query-driven table design.
12. [Apache Cassandra Java Driver 4.19 — Simple Statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/simple/): bind values and statement options such as page size.
13. [Project Reactor — Reactor 3 Reference Guide](https://projectreactor.io/docs/core/release/reference/): cold publishers, backpressure, `flatMap`, `then`, `timeout`, and `retryWhen`.
14. [Project Reactor — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html): subscribing and asserting reactive signals.
