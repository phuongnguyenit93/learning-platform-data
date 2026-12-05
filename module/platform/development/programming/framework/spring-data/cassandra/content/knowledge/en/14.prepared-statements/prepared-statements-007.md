# Execution Profiles for Query Groups

In **Spring Data Cassandra**, an application typically runs multiple groups of Apache Cassandra operations: reading a single order by ID, fetching a page of recent history, writing business state, and occasionally scanning a larger dataset for reconciliation. These operations do not necessarily share the same latency target, consistency level, or page size. **Execution profiles** in **Cassandra Java Driver 4** let you group execution options into **named** configurations and attach those names to individual CQL statements.

This lesson belongs to the **Prepared statement** chapter of the **SPRING_DATA_CASSANDRA** module. We will design tables around queries, define profiles for read/write groups, use `PreparedStatement` and `BoundStatement`, integrate with `CqlTemplate`, and contrast with `CassandraTemplate` entity APIs. Consistency, retries, idempotency, paging, and performance are framed in the context of a distributed data store.

> **Guiding principle:** An execution profile controls **how the driver executes** a request; it **does not change CQL**, create indexes, fix partition keys, isolate cluster resources into separate queues, or turn a poorly designed query into a fast one.

## 1. Why use execution profiles?

Suppose an e-commerce system has the following query groups:

| Operation group | Business example | Distinct goal |
|---|---|---|
| **Point read** | Fetch one order by `tenant_id + order_id` | Short query, tight wait limit |
| **Timeline read** | Fetch a page of a customer's order history for a month | May contain many rows; needs page size control |
| **State write** | Update order status | Consistency and idempotency per business rules |
| **Conditional write** | Transition `NEW → PAID` only if condition holds | LWT, serial consistency, and `[applied]` handling |

If every statement uses a very short timeout, timeline queries may fail unnecessarily. If every statement uses a very long timeout, single-order lookup APIs may wait far beyond their SLA and tie up in-flight requests.

Instead of scattering `.setTimeout(...)`, `.setConsistencyLevel(...)`, or `.setPageSize(...)` across the codebase, you can:

1. Place shared defaults in the **default profile**.
2. Define **named profiles** such as `point_read`, `timeline_read`, and `state_write`.
3. Attach the profile name on **each appropriate statement**.
4. Measure, verify behavior, and tune through controlled configuration management.

This is a Java Driver mechanism, **not a special annotation** on `@Table`, `@Query`, or `@PrimaryKey`.

## 2. Profile inheritance in Java Driver 4

The driver always has an unnamed **default execution profile**. Named profiles **inherit** any option they do not declare from the default profile and override specific options.

~~~text
datastax-java-driver
     |
     +-- default profile
     |     +-- timeout
     |     +-- consistency
     |     +-- page size
     |     +-- default idempotence
     |
     +-- point_read
     |     +-- override timeout
     |     +-- inherit remaining options
     |
     +-- timeline_read
     |     +-- override timeout and page size
     |
     +-- state_write
           +-- override consistency and timeout
~~~

When a statement **does not specify a profile**, the driver uses the default profile. When `setExecutionProfileName("timeline_read")` is set, effective options come from that profile plus inherited defaults.

**Precedence to remember:** options set explicitly on a statement, such as `bound.setTimeout(Duration.ofMillis(900))`, can override the corresponding option in the execution profile. Avoid over-relying on ad-hoc per-statement overrides: profiles should be the primary configuration source, with statement-level overrides reserved for genuinely special, verified cases.

### 2.1. What profiles typically configure

| Driver option | HOCON key | Role |
|---|---|---|
| Request timeout | `basic.request.timeout` | Driver-side request timeout |
| Consistency | `basic.request.consistency` | Replica acknowledgment level for CQL commands |
| Serial consistency | `basic.request.serial-consistency` | Serial consistency for conditional/LWT statements |
| Page size | `basic.request.page-size` | Number of rows the driver requests per fetch |
| Default idempotence | `basic.request.default-idempotence` | Default value when a statement has not set idempotence |

Some advanced policy options also support profile-level overrides, though **not every option can be overridden per profile**. In particular, avoid blindly creating many profiles with separate load-balancing or connection policies, as that can increase resource and operational overhead. Check the **reference configuration** for your specific driver version before enabling advanced options.

**A shorter timeout does not make CQL faster**: it only makes requests fail sooner when the limit is missed. **A smaller page size does not fix a hot partition**. **Higher consistency does not replace a multi-table ACID transaction**.

## 3. Designing query patterns and tables before splitting profiles

We use two tables for two distinct read paths.

### 3.1. Table for looking up a single order by ID

~~~sql
CREATE TABLE orders_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    total_amount decimal,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Point-read query with the full composite partition key:

~~~sql
SELECT status, total_amount, updated_at
FROM orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Because `(tenant_id, order_id)` is the complete primary key, the query locates a single row. The `?` symbols are prepared statement bind markers, not strings concatenated from user data.

### 3.2. Table for reading customer history by month

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    month_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

Timeline-read query:

~~~sql
SELECT created_at, order_id, status
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?;
~~~

The partition key is the triple `(tenant_id, customer_id, month_bucket)`; within a partition, rows are ordered by `created_at DESC` then `order_id ASC`. Reading history across multiple months means reading **multiple partitions**; a profile with a small page size does not merge them into one global cursor.

### 3.3. State-changing mutation

~~~sql
UPDATE orders_by_id
SET status = ?, updated_at = ?
WHERE tenant_id = ? AND order_id = ?;
~~~

This statement modifies regular columns at **a specific primary key**, yet an unconditional Cassandra `UPDATE` has **upsert semantics**: if the row does not exist, it can create one. When business logic requires "must exist and prior status must be NEW," use a conditional statement such as:

~~~sql
UPDATE orders_by_id
SET status = ?, updated_at = ?
WHERE tenant_id = ? AND order_id = ?
IF status = 'NEW';
~~~

**Profiles do not change the semantics of `UPDATE` or `IF`**. They only apply execution options such as timeout and consistency to the selected statement.

## 4. Defining named profiles with HOCON

Java Driver 4 uses **Typesafe Config / HOCON** by default. A common location is `src/main/resources/application.conf` on the classpath, under the `datastax-java-driver` namespace.

~~~hocon
datastax-java-driver {
  # Shared defaults: named profiles inherit values
  # not overridden below.
  basic.request {
    timeout = 2 seconds
    consistency = LOCAL_ONE
    page-size = 500
    default-idempotence = false
  }

  profiles {
    point_read {
      basic.request.timeout = 500 milliseconds
      basic.request.consistency = LOCAL_ONE
      basic.request.page-size = 50
    }

    timeline_read {
      basic.request.timeout = 3 seconds
      basic.request.consistency = LOCAL_ONE
      basic.request.page-size = 100
    }

    state_write {
      basic.request.timeout = 2 seconds
      basic.request.consistency = LOCAL_QUORUM
      basic.request.default-idempotence = false
    }

    conditional_write {
      basic.request.timeout = 5 seconds
      basic.request.consistency = LOCAL_QUORUM
      basic.request.serial-consistency = LOCAL_SERIAL
      basic.request.default-idempotence = false
    }
  }
}
~~~

The timeouts, consistency levels, and page sizes above are **illustrative values**, not fixed universal recommendations. They are only valid after accounting for your replication factor, datacenter layout, data sizes, network latency, and application SLAs. For example, `LOCAL_QUORUM` behaves differently depending on the number of replicas configured in the local DC.

Notes:

- `point_read` and `timeline_read` override timeout/page size and use `LOCAL_ONE` in the example; neither profile alters the partition key.
- `state_write` sets `LOCAL_QUORUM` and keeps default idempotence at `false` so the application **explicitly** declares which write statements are genuinely idempotent.
- `conditional_write` adds `LOCAL_SERIAL` for LWT. Serial consistency applies only to supported conditional statements; it does not turn an unconditional `UPDATE` into an LWT.
- `basic.request.page-size` counts **rows**, not bytes. It is not equivalent to CQL `LIMIT`.
- When a profile omits an option, the effective value comes from the default profile and the rest of the driver configuration.

### 4.1. HOCON and Spring Boot YAML operate at different layers

Spring Boot typically configures connectivity with properties like:

~~~yaml
# application.yml — cluster connection in Spring Boot 3.x
spring:
  cassandra:
    contact-points:
      - cass-1.internal:9042
      - cass-2.internal:9042
    local-datacenter: dc1
    keyspace-name: app_data
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
~~~

Meanwhile, `application.conf` above defines **driver profiles**. Do not arbitrarily rename `datastax-java-driver` to `spring.cassandra.profiles` and expect Spring Boot to understand it.

When an application customizes session or driver config loading, HOCON loading, override precedence against Spring Boot properties, and the final config source can vary. Therefore, **inspect the effective profiles directly from `CqlSession`** (see section 5), rather than only checking that the file exists in resources. In Spring Boot 2.x, some connection property names also differ from 3.x.

Never put real usernames or passwords in examples, committed files, or logs. A profile is also **not** an authorization or tenant-isolation mechanism.

## 5. Verifying that the driver loaded your profiles

Before serving production traffic, you can inspect the effective configuration via `CqlSession`:

~~~java
import java.time.Duration;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import com.datastax.oss.driver.api.core.config.DriverConfig;
import com.datastax.oss.driver.api.core.config.DriverExecutionProfile;

public class ProfileInspector {

    public static void verify(CqlSession session) {
        DriverConfig config = session.getContext().getConfig();

        DriverExecutionProfile point = config.getProfile("point_read");
        DriverExecutionProfile timeline = config.getProfile("timeline_read");

        Duration pointTimeout =
                point.getDuration(DefaultDriverOption.REQUEST_TIMEOUT);
        int timelinePageSize =
                timeline.getInt(DefaultDriverOption.REQUEST_PAGE_SIZE);

        if (!Duration.ofMillis(500).equals(pointTimeout)) {
            throw new IllegalStateException("point_read timeout mismatch");
        }
        if (timelinePageSize != 100) {
            throw new IllegalStateException("timeline_read page size mismatch");
        }
    }
}
~~~

`config.getProfile("...")` will not create a missing profile when given an invalid name; validate profiles in integration tests or startup checks so typos like `point-read` instead of `point_read` are caught early.

Beyond timeout and page size, verify **effective consistency**, serial consistency, default idempotence, and HOCON loading behavior in your target environment. When shipping new profiles to production, do not rely solely on compilation succeeding: a statement referencing a misspelled profile name can fail at runtime.

## 6. Selecting an execution profile on BoundStatement

A **PreparedStatement** is prepared from a fixed CQL query and reused across many parameter values. A **BoundStatement** holds bound values and options for **one specific request**, including the execution profile name.

~~~mermaid
flowchart LR
    A[CQL with bind markers] --> B[session.prepare]
    B --> C[Reusable PreparedStatement]
    C --> D1[bind tenant A / order X]
    C --> D2[bind tenant B / order Y]
    D1 --> E1[BoundStatement + point_read]
    D2 --> E2[BoundStatement + point_read]
    E1 --> F[CqlSession.execute]
    E2 --> F
~~~

### 6.1. Reading a single order with `point_read`

A DAO uses the shared `CqlSession` and prepares the statement during initialization:

~~~java
package example.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class OrderPointReader {
    private final CqlSession session;
    private final PreparedStatement selectById;

    public OrderPointReader(CqlSession session) {
        this.session = session;
        this.selectById = session.prepare(
                "SELECT status, total_amount, updated_at " +
                "FROM orders_by_id WHERE tenant_id = ? AND order_id = ?");
    }

    public Optional<OrderView> find(UUID tenantId, UUID orderId) {
        BoundStatement bound = selectById.bind(tenantId, orderId)
                .setExecutionProfileName("point_read")
                .setIdempotent(true);

        Row row = session.execute(bound).one();
        if (row == null) {
            return Optional.empty();
        }

        return Optional.of(new OrderView(
                orderId,
                row.getString("status"),
                row.getBigDecimal("total_amount"),
                row.getInstant("updated_at")));
    }

    public record OrderView(
            UUID orderId, String status, BigDecimal totalAmount,
            Instant updatedAt) {
    }
}
~~~

`PreparedStatement` is retained for reuse; **each read creates a new `BoundStatement`** with concrete `tenantId` and `orderId`. The profile is attached to the bound statement **before calling `execute`**.

Java Driver 4 uses **immutable** statement types for its built-in implementations: `setExecutionProfileName` and `setIdempotent` return **a new instance**, rather than mutating the existing variable in place. If you write:

~~~java
BoundStatement bound = selectById.bind(tenantId, orderId);
bound.setExecutionProfileName("point_read"); // Return value discarded: bug.
session.execute(bound);                     // Still uses the default profile.
~~~

then the profile name may **not be applied**. You must write:

~~~java
bound = bound.setExecutionProfileName("point_read");
session.execute(bound);
~~~

In this single-order read example, `setIdempotent(true)` makes sense because `SELECT` performs no mutation. However, **reading the same partition** does not guarantee returning identical data if writers update concurrently: idempotence here refers to **the side-effect safety of repeated execution**, not an immutable snapshot.

### 6.2. The same PreparedStatement can use different profiles

`PreparedStatement` describes the CQL and bind-marker metadata. The profile name belongs to the request/statement; the same prepared statement can be bound repeatedly with different profiles when business needs genuinely require it:

~~~java
BoundStatement standardRead = selectById.bind(tenantId, orderId)
        .setExecutionProfileName("point_read");

BoundStatement slowerDiagnosticRead = selectById.bind(tenantId, orderId)
        .setExecutionProfileName("timeline_read");
~~~

This merely illustrates the mechanism. Do not casually pick `timeline_read` for point reads in production without justification and benchmarks. Profiles represent **execution policies**; re-preparing the exact same CQL just to change a timeout is usually unnecessary.

### 6.3. Using `setExecutionProfile` when you already hold the object

The driver also supports:

~~~java
DriverExecutionProfile profile =
        session.getContext().getConfig().getProfile("point_read");

BoundStatement bound = selectById.bind(tenantId, orderId)
        .setExecutionProfile(profile);
~~~

`setExecutionProfileName(String)` is usually simpler when profiles are declared in HOCON. `setExecutionProfile(DriverExecutionProfile)` is useful when passing a resolved config object. Avoid generating thousands of derived profiles per request; each derived profile increases configuration overhead and harms observability.

## 7. Profiles for timeline reads and pagination

For `orders_by_customer_month`, prepare a fixed query and attach `timeline_read`:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public class OrderTimelineReader {
    private final CqlSession session;
    private final PreparedStatement byCustomerMonth;

    public OrderTimelineReader(CqlSession session) {
        this.session = session;
        this.byCustomerMonth = session.prepare(
                "SELECT created_at, order_id, status " +
                "FROM orders_by_customer_month " +
                "WHERE tenant_id = ? AND customer_id = ? " +
                "AND month_bucket = ?");
    }

    public ResultSet execute(
            UUID tenantId, UUID customerId, LocalDate firstDayOfMonth) {
        BoundStatement request =
                byCustomerMonth.bind(tenantId, customerId, firstDayOfMonth)
                        .setExecutionProfileName("timeline_read")
                        .setIdempotent(true);

        return session.execute(request);
    }
}
~~~

In the illustrative configuration, `timeline_read` has `page-size = 100`. That means the driver requests data in **pages targeting 100 rows**, **not** that the total result set is capped at 100 rows. While iterating a synchronous `ResultSet`, the driver automatically fetches subsequent pages.

If the API requires **at most the 50 newest orders**, include `LIMIT 50` in the prepared CQL. If the API needs multi-page cursor navigation, use **paging state** and consume only the requested page slice. Never call `setPageSize(50)`, iterate the whole `ResultSet`, and assume there are only 50 rows.

| Concept | Role | What it cannot do |
|---|---|---|
| `LIMIT 50` | Caps total rows returned by the query | Not a next-page cursor |
| Profile `page-size = 100` | Default driver page request size | Does not cap total row count |
| Statement `.setPageSize(50)` | Overrides page size for one request | Does not guarantee a single network fetch |
| Paging state | Tracks continuation position for a matching query | Cannot be shared arbitrarily across customers, months, or different CQL |

**There is no relational-SQL-style `OFFSET` to jump straight to page 10000.** To scan across multiple months or partitions, the application must manage per-query cursors and result merging. Profiles do not establish a global ordering across partitions.

### 7.1. Precedence when page size is set on the statement

~~~java
BoundStatement request =
        byCustomerMonth.bind(tenantId, customerId, firstDayOfMonth)
                .setExecutionProfileName("timeline_read")
                .setPageSize(25); // Overrides the profile's page-size = 100.
~~~

Calling `setPageSize(25)` is helpful when an endpoint controls its own page size explicitly. However, scattering different overrides across services erodes the centralized governance of named profiles; standardize policies at the API layer.

## 8. Profiles for writes: consistency is not idempotency

Write statement example:

~~~sql
UPDATE orders_by_id
SET status = ?, updated_at = ?
WHERE tenant_id = ? AND order_id = ?;
~~~

Applying the `state_write` profile:

~~~java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public class OrderStateWriter {
    private final CqlSession session;
    private final PreparedStatement updateState;

    public OrderStateWriter(CqlSession session) {
        this.session = session;
        this.updateState = session.prepare(
                "UPDATE orders_by_id SET status = ?, updated_at = ? " +
                "WHERE tenant_id = ? AND order_id = ?");
    }

    public void write(UUID tenantId, UUID orderId,
                      String status, Instant fixedUpdatedAt) {
        BoundStatement request = updateState.bind(
                status, fixedUpdatedAt, tenantId, orderId)
                .setExecutionProfileName("state_write")
                .setIdempotent(true);

        session.execute(request);
    }
}
~~~

Here `setIdempotent(true)` is set only when **the exact same command** resends **the exact same key, status, and pre-fixed timestamp**, with no counter increments, list appends, or new ID generation. Never generate `Instant.now()` inside each retry attempt and assume the request is unchanged.

Moreover, idempotence does not mean **immunity to race conditions**. If transitions `NEW → PAID → SHIPPED` arrive out of order from multiple writers, a stale `PAID` write can arrive late. When state transition ordering must be enforced, add versioning/conditional writes and proper synchronization.

### 8.1. When must idempotent=true NOT be set?

| Statement | Should it be marked idempotent? | Reason |
|---|---|---|
| `SELECT ... WHERE full_partition_key` | Usually **yes** | Reads perform no mutation |
| `UPDATE ... SET status = 'PAID'` with same key/payload | Possibly, absent special concurrency semantics | Re-applies the same command value |
| `UPDATE counter = counter + 1` | **No** | Running twice increments twice |
| `UPDATE list_col = list_col + [value]` | **No** | Retries can append duplicates |
| `INSERT` using `now()` or a fresh UUID per retry | **No** per command logic | Each attempt may generate a different key |
| LWT depending on current state | Evaluate case-by-case | A retry may see `[applied]=false` after the first attempt succeeded |

The driver's `basic.request.default-idempotence` option supplies the fallback when a statement has **not** been marked explicitly. Defaulting to `false` is a defensive choice; mark statements `setIdempotent(true)` explicitly only when proven safe. Idempotence governs driver retries and speculative executions; mislabeling a statement can corrupt data unexpectedly.

## 9. Conditional writes and serial consistency

LWT supports conditional mutations:

~~~sql
UPDATE orders_by_id
SET status = ?, updated_at = ?
WHERE tenant_id = ? AND order_id = ?
IF status = 'NEW';
~~~

With `conditional_write`, the example HOCON has:

~~~hocon
profiles {
  conditional_write {
    basic.request.timeout = 5 seconds
    basic.request.consistency = LOCAL_QUORUM
    basic.request.serial-consistency = LOCAL_SERIAL
  }
}
~~~

`LOCAL_SERIAL` serves the **serial phase** of LWT operations within the local datacenter. `LOCAL_QUORUM` here is the statement's regular consistency level. Both must align with replication, topology, and consistency requirements; neither is an absolute default for every cluster.

Example:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement transition = session.prepare(
        "UPDATE orders_by_id SET status = ?, updated_at = ? " +
        "WHERE tenant_id = ? AND order_id = ? IF status = 'NEW'");

BoundStatement command =
        transition.bind("PAID", fixedUpdatedAt, tenantId, orderId)
                .setExecutionProfileName("conditional_write");

Row outcome = session.execute(command).one();
if (outcome == null) {
    throw new IllegalStateException("Missing LWT result");
}

boolean applied = outcome.getBoolean("[applied]");
if (!applied) {
    // Current state did not match condition or data changed concurrently.
    // Handle domain conflict / retry per business rules.
}
~~~

Never interpret `applied=false` as "the write definitely never succeeded on the prior attempt." If the first attempt succeeded but its response was lost, a retry may encounter status `PAID` and return `false`. Use idempotency keys, state re-reads, or reconciliation workflows per your business contract.

**A profile does not turn an unconditional UPDATE into an LWT**: the `IF` clause must be present in the CQL. Conversely, attaching `conditional_write` to a plain `SELECT` does not introduce compare-and-set behavior.

## 10. Using execution profiles from CqlTemplate

In Spring Data Cassandra, `CqlTemplate`/`CqlOperations` works with CQL and `RowMapper`. When you need exact profile control per statement, prepare/bind via the Java Driver and pass a **`BoundStatement`** into `CqlOperations`'s `query(Statement<?>, RowMapper<T>)` overload.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.data.cassandra.core.cql.CqlOperations;
import org.springframework.data.cassandra.core.cql.RowMapper;

public class OrderCqlReader {
    public record OrderSnapshot(
            String status, BigDecimal totalAmount, Instant updatedAt) {}

    private static final RowMapper<OrderSnapshot> MAPPER = (row, index) ->
            new OrderSnapshot(
                    row.getString("status"),
                    row.getBigDecimal("total_amount"),
                    row.getInstant("updated_at"));

    private final CqlOperations cql;
    private final PreparedStatement byId;

    public OrderCqlReader(CqlOperations cql, CqlSession session) {
        this.cql = cql;
        this.byId = session.prepare(
                "SELECT status, total_amount, updated_at " +
                "FROM orders_by_id WHERE tenant_id = ? AND order_id = ?");
    }

    public List<OrderSnapshot> find(UUID tenantId, UUID orderId) {
        BoundStatement bound = byId.bind(tenantId, orderId)
                .setExecutionProfileName("point_read")
                .setIdempotent(true);

        return cql.query(bound, MAPPER);
    }
}
~~~

`cql.query(bound, MAPPER)` executes the application-supplied statement; options attached to `BoundStatement` flow straight through to the driver call. Using a prepared statement also keeps bind markers strictly controlled instead of concatenating user values into CQL strings.

Spring Data Cassandra also supports overloads taking `PreparedStatementCreator` and `PreparedStatementBinder`, for example:

~~~java
List<OrderSnapshot> rows = cql.query(
        session -> session.prepare(
                "SELECT status, total_amount, updated_at " +
                "FROM orders_by_id WHERE tenant_id = ? AND order_id = ?"),
        ps -> ps.bind(tenantId, orderId)
                .setExecutionProfileName("point_read")
                .setIdempotent(true),
        MAPPER);
~~~

This pattern keeps `CqlTemplate` handling row mapping and exception translation. Java Driver 4 caches prepared statements, so preparing the same fixed query does not necessarily send a new `PREPARE` to the server every time; even so, holding fixed statements in a DAO/bean expresses ownership and intent more clearly.

### 10.1. What about CassandraTemplate and repositories?

`CassandraTemplate`/`CassandraOperations` operates at the entity level, generally generating CQL and using prepared statements automatically. Repositories build atop those abstractions. However, **there is no universal `@Query(profile="point_read")` annotation** that makes the driver pick a named profile automatically.

When a specific query requires a profile:

- Use `CqlOperations` with a `BoundStatement` specifying the profile as shown above.
- Or use `CqlSession` directly with prepared/bound statements.
- With your version of `CassandraTemplate`, inspect `Statement` overloads and how the template prepares/binds so you do not assume every option set on a `SimpleStatement` is always preserved.
- Organize DAOs or custom repositories by query group so profiles are never accidentally omitted.

**Important:** using a profile in code must be **verified in practice**. Simply calling `template.select(Query, Entity.class)` does not mean the underlying statement uses `timeline_read` just because the service is named `TimelineService`.

## 11. Precedence and misconceptions about profiles

A request can inherit or receive settings from multiple layers:

~~~text
Driver configuration:
   default profile
        |
        v
   named profile (if specified)
        |
        v
   options set directly on Statement (if specified)
        |
        v
   request sent to cluster
~~~

| Scenario | Expected outcome |
|---|---|
| No profile name set | Uses default profile |
| `setExecutionProfileName("point_read")` | Uses that named profile |
| `point_read` omits page size | Inherits page size from default |
| Bound statement sets profile then `.setPageSize(10)` | Statement's page size takes precedence |
| Profile has 500ms timeout while server is slow | Request may time out; server does not speed up automatically |
| Profile uses `LOCAL_QUORUM` while keyspace lacks available replicas | Request may fail to achieve consistency |
| Profile attached to query missing partition key | Cassandra may still reject it or run an expensive scan |
| Creating 100 profiles differing only by minor timeout tweaks | Complicates config/observability without necessarily improving performance |

Do not treat a profile name as a **business label understood by Cassandra**. The cluster does not know `point_read` means "SLA under 100ms"; the driver simply applies the configured options.

### 11.1. Request timeout vs. session initialization

The driver's request timeout governs **a single request's execution time**; it does not replace connect timeouts, TLS handshakes, authentication, or session initialization settings. Failures caused by unreachable contact points, a wrong local datacenter, or a missing keyspace cannot be fixed by raising `point_read.basic.request.timeout`.

### 11.2. Profiles do not replace application resource management

If 10,000 `timeline_read` requests hit a single hot partition at once, even a small page size can overload Cassandra. You still need concurrency limits, backpressure/rate limiting, time bucketing, proper partition keys, timeouts, and controlled retries.

Heavy query groups may need dedicated worker pools or load shedders in the application or separate services. Execution profiles **do not automatically reserve dedicated CPU, I/O, or replicas** for a group.

## 12. Testing and observing performance by profile

To prove a profile works as intended, do more than check that its name appears in a config file. A validation plan can span three layers:

### 12.1. Configuration verification

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import org.junit.jupiter.api.Test;

// Inside an integration test with CqlSession session injected:
@Test
void namedProfilesHaveExpectedSettings() {
    var config = session.getContext().getConfig();

    assertEquals(
            Duration.ofMillis(500),
            config.getProfile("point_read")
                    .getDuration(DefaultDriverOption.REQUEST_TIMEOUT));

    assertEquals(
            100,
            config.getProfile("timeline_read")
                    .getInt(DefaultDriverOption.REQUEST_PAGE_SIZE));
}
~~~

This is an **illustrative test skeleton**: it requires imports, session fixtures, and HOCON config loaded in tests. It does not represent a test run executed within STEP 4.

### 12.2. Executing query verification

- Seed `orders_by_id` and `orders_by_customer_month` with the same `tenant_id`, multiple customers, and multiple months.
- For `point_read`, verify single-row lookup by `(tenant_id, order_id)`; no full-table scans.
- For `timeline_read`, read a single partition, verify clustering order, and verify subsequent pages if present.
- For `state_write`, deliberately test retrying **with the same ID/payload**, and check any secondary access tables that must be updated.
- For `conditional_write`, test `[applied]` for both matching and non-matching states, plus ambiguous timeout scenarios.
- Compare direct CQL results against `CassandraTemplate` when querying the same table/access path.

Run tests against real CQL/Java Driver and a Cassandra integration test instance. Unit tests that only mock `CqlSession` do not prove HOCON was loaded, the keyspace exists, or consistency is satisfied by the cluster.

### 12.3. Monitoring by query group

| Metric | Which group to watch | How to use it |
|---|---|---|
| p50/p95/p99 latency | All profiles | Compare against each group's SLO, not just averages |
| Timeout/error rate | Point read, timeline, write | Separate timeouts, unavailable errors, bind errors, and schema errors |
| In-flight requests | Timeline and heavy groups | Verify load limits and backpressure |
| Pages / fetches per query | Timeline read | Check page size and payload size |
| Retries / speculative executions | Idempotent-enabled groups | Prevent amplification during cluster slowdowns |
| Hot partitions / tombstones | Long-history read paths | Revisit table design, bucketing, and TTLs |
| LWT latency and `[applied]` | Conditional write | Separate valid domain conflicts from infrastructure errors |

Attach metrics to **query group or profile names** with bounded cardinality. Never put `customerId`, `orderId`, or sensitive values into metric labels. When benchmarking, change one option group intentionally, record before/after measurements, and monitor cluster resources as well as client latency.

## 13. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Defining a profile in HOCON without setting it on statements | Requests fall back to default | Call `setExecutionProfileName` on bound statements |
| Calling setter and discarding the returned object | Old statement stays unchanged | Reassign or chain setter calls |
| Misspelling profile name `point-read` vs. `point_read` | Fails to select configured profile | Check `getProfile(name)` at runtime and in tests |
| Treating `setPageSize(50)` as `LIMIT 50` | Driver can fetch additional pages | Use CQL `LIMIT` or proper cursor paging |
| Raising timeout to fix a query missing partition key | Still scans data or times out | Fix schema and query access path |
| Marking all writes idempotent | Counters/list appends can duplicate | Evaluate each CQL/command individually |
| Using LWT while ignoring `[applied]` | Cannot tell conflicts from successes | Inspect conditional outcome and handle business logic |
| Assuming `LOCAL_QUORUM` always means 2 replicas | Wrong if RF/topology differs | Check replication in the local DC |
| Assuming Spring repository picks profiles automatically | Queries lack expected profile | Use custom repository/DAO with controlled statements |
| Too many nearly identical profiles | Hard to maintain, measure, and deploy | Group by real SLAs and semantics |
| Confusing `request.timeout` with connect timeout | Misdiagnoses bootstrap failures | Check each connection and driver layer |
| Running benchmarks in production without rate limits | Drives up cluster load and latency | Benchmark in a controlled environment |

## 14. Hands-on exercise

A logistics system has three endpoints:

~~~text
GET  /packages/{packageId}                      → inspect current state
GET  /packages/{packageId}/scans?day=2026-11-25 → 50 latest scan events
POST /packages/{packageId}/scans                → record a scan event
~~~

Two corresponding tables:

~~~sql
CREATE TABLE packages_by_id (
    package_id uuid PRIMARY KEY,
    state text,
    updated_at timestamp
);

CREATE TABLE scans_by_package_day (
    package_id uuid,
    scan_day date,
    scanned_at timestamp,
    scan_id uuid,
    hub_id uuid,
    PRIMARY KEY ((package_id, scan_day), scanned_at, scan_id)
) WITH CLUSTERING ORDER BY (scanned_at DESC, scan_id ASC);
~~~

Tasks:

1. Design named profiles `package_point_read`, `package_timeline_read`, and `package_write` for the three operation groups, with illustrative timeouts and page sizes.
2. Write `PreparedStatement`s for point read, timeline read, and event insert; identify the exact partition key components for each table.
3. On each `BoundStatement`, call `setExecutionProfileName(...)` and explain why you must capture the returned object.
4. Evaluate the idempotency of `INSERT` when retrying with the **same** `scan_id` and `scanned_at` versus generating a new `scan_id` per attempt.
5. Contrast `setPageSize(50)` with `LIMIT 50` when the API only needs the 50 latest events.
6. Explain why raising timeouts is insufficient if one package accumulates millions of scans per day; propose hourly bucketing or sharding while weighing read costs.

A starting solution outline:

~~~java
PreparedStatement scanQuery = session.prepare(
        "SELECT scanned_at, scan_id, hub_id FROM scans_by_package_day " +
        "WHERE package_id = ? AND scan_day = ? LIMIT 50");

BoundStatement request = scanQuery.bind(packageId, scanDay)
        .setExecutionProfileName("package_timeline_read")
        .setIdempotent(true);

ResultSet result = session.execute(request);
// Consumes at most 50 rows because CQL already specifies LIMIT 50.
~~~

`packageId` is a `UUID`, `scanDay` is a `LocalDate`, and `session` is an existing `CqlSession`. When implementing, declare `package_timeline_read` in the driver config (named differently from `timeline_read` in earlier sections) and verify it is loaded.

### Self-check questions

1. Do execution profiles live in Spring Data annotations or the Cassandra Java Driver?
2. If `timeline_read` omits `default-idempotence`, where does it get the value?
3. Does `BoundStatement.setExecutionProfileName(...)` mutate the old object in place?
4. Can one prepared statement be bound repeatedly for different tenants and profiles?
5. Does a profile with page size 100 stop a query after exactly 100 rows?
6. Does `LOCAL_QUORUM` automatically turn writes to two projection tables into a transaction?
7. Why shouldn't counter increments be marked idempotent?
8. Why doesn't a longer timeout help a `WHERE status=?` query on a table without a status read path?
9. Does an LWT command need to read `[applied]`?

**Suggested answers:** (1) Java Driver; (2) the default profile; (3) no for Driver 4 built-in statements—capture the returned object; (4) yes; (5) no, the driver may fetch subsequent pages; (6) no; (7) retries increment again; (8) because access cost and schema remain unchanged; (9) yes, to tell whether the mutation was applied.

## 15. Production rollout checklist for profiles

- [ ] Classify queries by business need, SLA, and load characteristics, not arbitrary API names.
- [ ] Ensure queried tables have partition keys and clustering columns suited to each query group.
- [ ] Explicitly decide default profile timeout, consistency, page size, and default idempotence.
- [ ] Have named profiles override only the parameters that truly need to differ.
- [ ] Confirm the HOCON file is **actually loaded by the driver**, not merely present in resources.
- [ ] Validate profile names in integration tests and at startup.
- [ ] Capture the return value of every setter on `BoundStatement`, especially `setExecutionProfileName`.
- [ ] Reuse `PreparedStatement`s and ensure bind markers and parameter order match CQL types.
- [ ] Never mark counter/list-append or non-retry-safe mutations as idempotent.
- [ ] Understand `LOCAL_ONE`, `LOCAL_QUORUM`, and `LOCAL_SERIAL` in your actual topology/keyspace.
- [ ] Clearly distinguish `page-size`, `LIMIT`, and paging state in API contracts.
- [ ] Never use profiles to mask hot partitions, flawed schemas, or unkeyed filter scans.
- [ ] Maintain per-group metrics, concurrency limits, retry/backoff policies, and benchmarks on representative data.
- [ ] Include tests covering `CqlTemplate`/driver integration and key LWT, timeout, and pagination behaviors.

## References

- [Apache Cassandra Java Driver 4 — Configuration and Execution Profiles](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/configuration/).
- [Apache Cassandra Java Driver 4 — Reference Configuration](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/configuration/reference/).
- [Apache Cassandra Java Driver 4 — Query Idempotence](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/idempotence/).
- [Spring Data Cassandra — Prepared Statements](https://docs.spring.io/spring-data/cassandra/reference/cassandra/prepared-statements.html).
- [Spring Data Cassandra — CQL Template API](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
