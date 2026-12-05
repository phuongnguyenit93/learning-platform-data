# Configuring Consistency via Annotations, QueryOptions, and Driver Profiles

## 1. Consistency is a per-data-access-path decision

Apache Cassandra is a distributed database: a partition may be replicated across multiple **replicas** according to the keyspace's replication strategy. With **Spring Data Cassandra**, developers access those replicas through repositories, `CassandraTemplate`, `CqlTemplate`, or the Java Driver. **Consistency level (CL)** defines the condition on how many replicas must respond for a read/write operation to be considered complete and successful.

Thus, a business requirement like *"a user who just paid must see the new status"* may need a different access policy than *"reading a statistics dashboard that can lag slightly."* Choosing CL must consider all of the following together:

- Replication factor (RF), datacenter names, and keyspace replica placement.
- How fresh the data must be for reads and what write contention can occur.
- Latency, how many replicas must be contacted, and ability to keep operating when nodes fail.
- The boundary between **one partition/table** and **denormalized read models** that must be updated separately.
- Retries, timeouts, query type, LWT, and paging mechanisms.

In Spring Data Cassandra, there are three common configuration points:

1. **`@Consistency` on a repository query method:** declares a **static** consistency level for a given query.
2. **`QueryOptions` passed to a repository method:** picks consistency and request options **per invocation**.
3. **Java Driver execution profiles:** defines a reusable group of policies shared across statements, as well as a **default** when statements do not explicitly override it.

```mermaid
flowchart TD
    A["Application use case"] --> B{"Which execution path?"}
    B --> C["Repository query method"]
    B --> D["CqlTemplate / CassandraTemplate"]
    B --> E["CqlSession / Java Driver"]
    C --> F["@Consistency<br/>or QueryOptions"]
    D --> G["Template defaults or<br/>matching query/update API"]
    E --> H["Execution profile<br/>or statement options"]
    F --> I["Java Driver request"]
    G --> I
    H --> I
    I --> J["Cassandra coordinator / replicas"]
```

**There is no single best consistency level for every command.** Higher levels generally increase the number of required replica responses, which can improve read-after-write conditions on the same data while also increasing error risk/latency when replicas are unavailable. Conversely, lower levels reduce replica response requirements but do not guarantee always reading the latest update.

## 2. Understand consistency levels before writing annotations

Common consistency level names in Cassandra:

| Consistency level | General meaning | Points to consider |
| --- | --- | --- |
| `ONE` | One replica satisfies the read/write condition | Lower guarantee than quorum; not restricted to the local datacenter |
| `LOCAL_ONE` | One replica in the local DC | Fits some low-latency read paths that tolerate stale data |
| `QUORUM` | Majority of replicas in the relevant RF set under Cassandra's quorum scope | With multiple DCs, not equivalent to local-DC-only quorum |
| `LOCAL_QUORUM` | Majority of replicas in the **local DC** | Commonly used in DC-pinned architectures with adequate local RF |
| `ALL` | All involved replicas must respond | Low availability if any replica is unresponsive |
| `EACH_QUORUM` | Quorum in each replicated DC, used for supported write cases | Cross-DC cost and dependency; do not use as a default |
| `SERIAL`, `LOCAL_SERIAL` | **Serial consistency for the conditional phase of LWT** | Does not replace normal consistency for unconditional SELECT/UPDATE |

These are general descriptions; some CLs also depend on command type (read vs. write), Cassandra version, and multi-DC environments. Do not choose `QUORUM`/`EACH_QUORUM` by intuition without inspecting keyspace topology and RF.

### 2.1. Example: RF = 3 in a single datacenter

Suppose `dc1` has **three replicas** for a partition:

```text
Keyspace: RF(dc1) = 3

Replica A   Replica B   Replica C
    ●           ●           ●

LOCAL_ONE    requires 1 replica response
LOCAL_QUORUM requires 2 replica responses
ALL          requires 3 replica responses
```

With RF = 3, quorum is `floor(3 / 2) + 1 = 2`. When **write CL = LOCAL_QUORUM** and **read CL = LOCAL_QUORUM** in the same DC, `W + R = 2 + 2 > 3` creates an **overlap of participating replica sets** at quorum. Under normal conditions, this provides a basis for reducing the risk of stale reads after a successful write.

However, the quorum formula is not a promise of **linearizability** for every business case:

- Operations must target the **same partition/keyspace/relevant replica group**, not two different tables.
- There is no business-order guarantee when multiple writers compete or timestamps/clocks are skewed.
- Timeouts can occur after some or all replicas have already received the data.
- Replica failures, repairs, hinted handoff, tombstones, and topology changes affect how data is synchronized and observed.
- If you need compare-and-set or competitive condition checks, consider **LWT** rather than merely raising consistency.

### 2.2. Availability vs. replica requirement diagram

| Live replicas in DC (RF=3) | `LOCAL_ONE` | `LOCAL_QUORUM` | `ALL` |
| --- | --- | --- | --- |
| 3/3 | Can satisfy | Can satisfy | Can satisfy |
| 2/3 | Can satisfy | Can satisfy | **Cannot satisfy** |
| 1/3 | Can satisfy | **Cannot satisfy** | **Cannot satisfy** |
| 0/3 | Cannot satisfy | Cannot satisfy | Cannot satisfy |

This table considers only **available replica count**, excluding coordinator issues, network faults, load pressure, latency, retry policies, or request-type constraints. Even with enough replicas, operations can still time out.

## 3. Preparing schema and entity for examples

To illustrate consistency in a real RF=3 system, assume a cluster deployed with a datacenter named `dc1` and at least three eligible nodes:

```sql
-- Run only when dc1 actually exists and topology supports RF=3.
CREATE KEYSPACE IF NOT EXISTS shop_app
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS shop_app.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    updated_at timestamp
);
```

**Do not use this RF=3 schema as a single-node local config.** With local RF=1, `LOCAL_QUORUM` requires only 1 replica, so you cannot observe quorum trade-offs like in an RF=3 setup. Keyspace, datacenter, and schema setup must fit the running environment.

Entity:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("status")
    private String status;

    @Column("updated_at")
    private Instant updatedAt;

    protected OrderById() {
    }

    public UUID getOrderId() {
        return orderId;
    }

    public String getStatus() {
        return status;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    // Add constructor/accessors per the project's object creation pattern.
}
```

`order_id` is the **partition key**, so `WHERE order_id = ?` locates a clear partition. Even a great CL will not make `WHERE status = 'PAID'` efficient if the table lacks an access path by status.

## 4. Static configuration with `@Consistency` on a repository

`org.springframework.data.cassandra.repository.Consistency` is an annotation for **repository query methods**. With Spring Data Cassandra on Java Driver 4.x, its value can be the `com.datastax.oss.driver.api.core.DefaultConsistencyLevel` enum.

```java
import java.util.Optional;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Consistency;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {

    @Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)
    @Query("SELECT * FROM orders_by_id WHERE order_id = ?0")
    Optional<OrderById> findAuthoritativeView(UUID orderId);

    @Consistency(DefaultConsistencyLevel.LOCAL_ONE)
    @Query("SELECT * FROM orders_by_id WHERE order_id = ?0")
    Optional<OrderById> findLowLatencyView(UUID orderId);
}
```

Both methods read by `order_id`, yet have different static consistency policies. The example uses two methods to **teach configuration**; that does not mean a product should necessarily expose two APIs for one use case. The service layer should decide when `LOCAL_ONE` fits and when `LOCAL_QUORUM` is required.

`@Consistency` has important limits:

1. **Placed on a query method** per the Spring Data Cassandra API, not as an attribute of a `@Table` entity, `@Column`, or primary key.
2. It is a **static** configuration: the same method normally uses the same CL on every call.
3. It affects queries executed through that **repository proxy**; it does not automatically affect `CqlSession.execute(...)` calls written in another service.
4. It does not govern retries, timeouts, partition keys, `ORDER BY`, paging, or synchronization across denormalized tables.
5. It does not turn an ordinary `SELECT` query into an LWT or a business-condition check.

Do not confuse Spring Data Cassandra's `@Consistency` with JPA annotations, Spring Data MongoDB annotations, or RDBMS transaction isolation mechanisms.

### 4.1. Should `@Consistency` be placed on `save()`?

In this lesson, annotation examples are placed on explicitly declared query methods. Do not assume that placing annotations arbitrarily on the repository interface or entity will automatically alter **every** CRUD call inherited from `CassandraRepository`.

When you need a specific write policy for `save`, check the exact API of your Spring Data Cassandra version, use framework-supported write options, or use an adapter built on CQL/driver with explicit consistency. Most importantly, **verify that the actual request goes out with the intended CL** in integration tests.

## 5. Dynamic configuration via `QueryOptions` on repository methods

`org.springframework.data.cassandra.core.cql.QueryOptions` lets you choose **request options per invocation**. By Spring Data Cassandra's contract, a `QueryOptions` parameter in a repository query method is a **special parameter** and is not counted as a value bound to `?0`, `?1` in CQL. This fits well when one method must serve multiple policies selected by the application service.

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderFlexibleRepository
        extends CassandraRepository<OrderById, UUID> {

    @Query("SELECT * FROM orders_by_id WHERE order_id = ?0")
    Optional<OrderById> findWithOptions(UUID orderId, QueryOptions options);
}
```

Service layer building options:

```java
import java.time.Duration;
import java.util.Optional;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {

    private final OrderFlexibleRepository repository;

    public OrderReadService(OrderFlexibleRepository repository) {
        this.repository = repository;
    }

    public Optional<OrderById> readAfterConfirmedWrite(UUID id) {
        QueryOptions options = QueryOptions.builder()
            .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .timeout(Duration.ofSeconds(2))
            .build();

        return repository.findWithOptions(id, options);
    }

    public Optional<OrderById> readForNonCriticalWidget(UUID id) {
        QueryOptions options = QueryOptions.builder()
            .consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
            .timeout(Duration.ofSeconds(1))
            .build();

        return repository.findWithOptions(id, options);
    }
}
```

In this example, CL comes from the **`QueryOptions` passed per request**. Avoid simultaneously putting a conflicting `@Consistency` value on the same method without checking precedence in your chosen Spring Data Cassandra version.

### 5.1. Commonly used options

| QueryOptions builder | Purpose | Do not misunderstand |
| --- | --- | --- |
| `consistencyLevel(...)` | Regular CL for the request | Does not verify business conditions |
| `serialConsistencyLevel(...)` | CL for the serial phase of LWT when applicable | Not a substitute CL for normal reads |
| `executionProfile("...")` | Selects a pre-defined Java Driver profile | Profile must exist in the active session |
| `pageSize(...)` | Target page size per fetch | Not `LIMIT` or an API cursor |
| `timeout(Duration)` | Client-side wait budget for the request | Timeout does not prove a write was not applied |
| `idempotent(boolean)` | Idempotency hint for driver/retry policy | Does not make a counter increment idempotent |
| `tracing(boolean)` | Enables request tracing for diagnostics | Has overhead; avoid enabling broadly in production |

Only configured options are applied to the query. Exact builder APIs can evolve across versions; the example targets Spring Data Cassandra with Java Driver 4.x and should be tested against your Spring Boot BOM.

### 5.2. QueryOptions is not a CQL parameter

This is an easy mistake to make:

```java
@Query("SELECT * FROM orders_by_id WHERE order_id = ?0")
Optional<OrderById> findWithOptions(UUID id, QueryOptions options);
```

`?0` corresponds to `id`. The `options` argument is recognized by Spring Data to configure the statement, **not** as a `?1` marker in the CQL query. If you add `WHERE order_id = ?0 AND status = ?1`, you must provide a business parameter matching `?1`—do not use `QueryOptions` in its place.

### 5.3. When to choose QueryOptions instead of the annotation?

Choose **`@Consistency`** when a read path has a single fixed, clear CL verified in code review. Choose **`QueryOptions`** when the application service needs to vary policy per use case or user journey without duplicating equivalent query methods.

Never turn `QueryOptions` into an open capability for HTTP clients to pick arbitrary CLs. Map from a **whitelisted set of business policies**—such as `LOW_LATENCY_READ` or `CONFIRMED_ORDER_READ`—to internal options, enforcing authorization and rate limits in the service.

## 6. Execution profiles in the Java Driver: shared policies

Java Driver 4.x supports **execution profiles** to define reusable bundles of request options. Profiles are configured in a HOCON file (typically `application.conf` or equivalent driver config), not via entity annotations.

Example `application.conf` on the classpath:

```hocon
datastax-java-driver {
  basic.request {
    consistency = LOCAL_ONE
    timeout = 2 seconds
    page-size = 500
  }

  profiles {
    critical-read {
      basic.request.consistency = LOCAL_QUORUM
      basic.request.timeout = 3 seconds
      basic.request.page-size = 100
    }

    dashboard-read {
      basic.request.consistency = LOCAL_ONE
      basic.request.timeout = 1 second
      basic.request.page-size = 50
    }
  }
}
```

These values only illustrate **evaluated policies**, not default latency/timeout recommendations for every product. Page size is the target row count per fetch and does not limit total returned data if code iterates across pages.

**Important with Spring Boot:** the application must actually load the driver config file into the **same `CqlSession`** used by Spring Data Cassandra. Creating a separate `CqlSession` with another `application.conf` can leave repositories and direct driver code using conflicting settings. Verify config-loader integration, classpath files, Spring Boot properties, and exact driver version instead of assuming any property in `application.yml` automatically controls CL.

### 6.1. Selecting a profile when using the Java Driver directly

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Repository;

@Repository
public class DriverOrderReader {

    private final CqlSession session;
    private final PreparedStatement readById;

    public DriverOrderReader(CqlSession session) {
        this.session = session;
        this.readById = session.prepare("""
            SELECT order_id, status
            FROM shop_app.orders_by_id
            WHERE order_id = ?
            """);
    }

    public String readStatus(UUID id) {
        BoundStatement statement = readById.bind(id)
            .setExecutionProfileName("critical-read");

        Row row = session.execute(statement).one();
        return row == null ? null : row.getString("status");
    }
}
```

Notes:

- `readById` is the **prepared CQL template**, while `bind(id)` creates a per-request statement.
- `setExecutionProfileName("critical-read")` selects a profile pre-defined in the **executing session**.
- The query specifies the **full partition key**, avoiding unnecessary indexes.
- `row == null` means no row was found, which is **distinct** from a row existing with a null `status`.

To override a single option for one request:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

BoundStatement statement = readById.bind(id)
    .setExecutionProfileName("dashboard-read")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
```

In the Java Driver, a consistency level **set explicitly on a statement** takes precedence over the CL inherited from a profile. This example intentionally demonstrates precedence and is not a pattern to apply casually: picking `dashboard-read` only to override its CL makes code harder to read. In production code, pick a profile matching the use case or set explicit options deliberately with a clear rationale.

### 6.2. Selecting a profile via Spring Data QueryOptions

If a repository method accepts `QueryOptions`:

```java
QueryOptions options = QueryOptions.builder()
    .executionProfile("critical-read")
    .build();

repository.findWithOptions(orderId, options);
```

This passes the profile name into the query options Spring Data uses to configure the statement, **without needing a new `CqlSession`**. However, `"critical-read"` must actually exist in driver config; verify with integration tests that the configuration takes effect.

### 6.3. Do not create dynamic profiles per request

An execution profile is a **named policy group**, so the number of profiles should be small and intentional: for example `critical-read`, `dashboard-read`, `bulk-export`. Do not generate new profiles from user IDs or per-request UUIDs. While the driver may support derived execution profiles, creating them continuously adds overhead and complicates caching and observability.

## 7. Precedence across configuration layers

There is no single precedence order for **every Spring Data API** if annotations, query options, and template/driver mechanisms are mixed on the same method. To avoid wrong assumptions, understand the boundaries:

| Execution path | Typical deciding level | If not explicitly provided |
| --- | --- | --- |
| Repository query method with `@Consistency` | CL declared on the method | Query follows remaining framework/driver settings |
| Repository query method with `QueryOptions` | Options passed for that invocation | Unspecified options inherit from lower layers |
| `CqlTemplate` | Template's own defaults and supported request/statement options | Java Driver profile/default |
| `CqlSession` + `Statement` | Explicit option on `Statement` | Selected execution profile or default profile |
| Java Driver with no overrides | Default execution profile | Driver configuration/built-in defaults |

### Practical rules

1. **Pick one primary CL declaration site** for a specific query path.
2. On a method with `@Consistency`, avoid passing conflicting `QueryOptions.consistencyLevel(...)` without verifying precedence on your exact version.
3. With direct driver usage, prefer **profiles** for shared policies; use statement overrides when there is a concrete reason.
4. Template defaults are **defaults**; never assume they always beat every statement option.
5. Verify actual behavior with integration tests and controlled logging/tracing; do not guess from bean names alone.

Consistency policies should be **documented per use case**, so nobody edits HOCON and accidentally alters critical business commands without test coverage.

## 8. Default configuration on CqlTemplate and CassandraTemplate boundaries

`CqlTemplate` belongs to `org.springframework.data.cassandra.core.cql` and can be configured with a default consistency through its superclass `CassandraAccessor` API.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

@Configuration
public class CassandraReadTemplateConfig {

    @Bean("quorumCqlTemplate")
    CqlTemplate quorumCqlTemplate(CqlSession session) {
        CqlTemplate template = new CqlTemplate(session);
        template.setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
        return template;
    }
}
```

Give the bean a distinct name so it is not confused with the default auto-configured `CqlTemplate`. When injecting, use `@Qualifier("quorumCqlTemplate")` if the app has multiple templates; never create multiple `CqlSession`s solely to get multiple CLs.

This sets a **default on the template**; it does not guarantee every custom-built statement or repository query uses the same CL. Defaults must also be verified if methods construct statements with overriding options.

`CassandraTemplate` is a higher-level entity-mapping API with operations and options determined by the Spring Data version. When a specific CQL query or update needs its own CL, use the **query/write options API supported by your version**; if unclear or when fine-grained statement control is needed, place the query in an adapter using `CqlSession`/`CqlTemplate`. Do not copy Spring Data MongoDB/JPA APIs onto Cassandra just because they share the `Template` name.

## 9. LWT: serial consistency is not the same as normal consistency

When business logic needs conditional state transitions:

```sql
UPDATE shop_app.orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-4111-8111-111111111111
IF status = 'PENDING';
```

Cassandra executes a **lightweight transaction (LWT)** to evaluate the condition within its supported scope. LWT carries overhead compared to unconditional writes and returns an `[applied]` result. Two consistency types apply:

| Type | Example | Role |
| --- | --- | --- |
| **Normal consistency** | `LOCAL_QUORUM` | Applies to the regular read/write portion of the request per Cassandra mechanics |
| **Serial consistency** | `LOCAL_SERIAL` | Controls the serial/quorum scope for the LWT conditional phase |

Do not pass `LOCAL_SERIAL` into `setConsistencyLevel(...)` as if it were `LOCAL_QUORUM`. With the driver, set both options separately:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

var conditional = session.prepare("""
    UPDATE shop_app.orders_by_id
    SET status = ?
    WHERE order_id = ?
    IF status = ?
    """);

var bound = conditional.bind("PAID", orderId, "PENDING")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

boolean applied = session.execute(bound).wasApplied();
```

This snippet assumes `session` and `orderId` exist with proper `CqlSession`/`UUID` types and illustrates option settings and outcome reading. `wasApplied()` should only be used to infer the business outcome when **the request actually returned a result**; on timeout, **never** automatically assume `false`.

LWT does not update two different denormalized tables in a relational ACID transaction. Nor does it change the partition key or automatically decide retry behavior on network errors.

### When to use `SERIAL` instead of `LOCAL_SERIAL`?

Choosing serial CL depends on replica/datacenter scope and condition synchronization requirements; in DC-local services, `LOCAL_SERIAL` is often evaluated to limit coordination scope, though it does not fit every workload or multi-DC scenario. Do not set `SERIAL` on every request thinking "serial is surely safer" without analyzing performance and topology.

## 10. Which problems can consistency solve?

### 10.1. Read-after-write on the same table

A sample policy:

```text
Write orders_by_id at LOCAL_QUORUM
    ↓ receive success acknowledgment
Read orders_by_id at LOCAL_QUORUM
    ↓ using the same primary key
Expect to observe new state assuming no competing writes
```

With local RF=3 and W=R=2, quorum overlap holds as analyzed earlier. Yet if the read hits a **different** table, replicas written in table A do not automatically represent the state in table B.

### 10.2. Two tables for two queries

A system may store:

```text
orders_by_id            -> GET /orders/{id}
orders_by_customer_day  -> GET /customers/{id}/orders?day=...
```

After changing status:

```text
Service:
  1. update orders_by_id (LOCAL_QUORUM)
  2. update orders_by_customer_day (LOCAL_QUORUM)
```

If step 1 succeeds and step 2 fails or awaits retry, the customer dashboard may still read the old status. **No CL level automatically synchronizes these two tables.** The service needs idempotency, bounded retries, data-freshness communication, and reconciliation. Batch/LWT features have their own limits and must not be mistaken for multi-table business transactions simply because CL is high.

### 10.3. Consistency does not fix queries with the wrong partition key

`LOCAL_QUORUM` will not make `WHERE status = 'PAID'` fast on a table partitioned only by `order_id`. For list APIs, design a read table with the appropriate partition key and clustering order; use repositories, `CassandraTemplate`, paging, or SAI/indexes based on measured workload. Query design and consistency are **two independent dimensions**.

## 11. Timeouts, Unavailable, and business-aware retries

In Cassandra, a timeout does not always mean **no data was written**. For example:

```text
Client                    Replica/coordinator
   |  UPDATE status = PAID     |
   |-------------------------->|
   |       Written on some replicas
   |         lost/errored response X
   |   Client does not know for sure
```

Raising CL may cause writes to wait for more replicas; it does not eliminate timeouts or partial states during failures.

| Situation | General meaning | Handling direction |
| --- | --- | --- |
| `Unavailable` | Insufficient replicas available for the requested consistency in the coordinator's view | Check RF, topology, replica up/down status, CL policy |
| `ReadTimeout` | Insufficient read responses within the timeout | Measure latency, load, and CL; bounded retries per SLO |
| `WriteTimeout` | Insufficient write ACKs within the timeout | Do not assume write failed completely; assess idempotency |
| Client `Request timeout` | Client-side deadline expired | Server may still be processing or have already applied the command |
| LWT `[applied] = false` | Condition unmet in a valid response | Return business outcome / read latest state; do not treat as network error |

### 11.1. Do not mark every CQL statement idempotent

- Key-based reads do not mutate data and can usually be retried per policy.
- Setting a fixed status by key can be **value-idempotent**, though timestamps, TTL, and impact on other read models must be weighed.
- An `INSERT` generating a fresh UUID on every retry can create duplicate business rows.
- `counter = counter + 1` is **not idempotent**; retrying after a timeout can double-increment.
- LWT requires handling conditional outcomes, contention, and timeouts with unknown applied status.

`QueryOptions.idempotent(true)` or `.setIdempotent(true)` merely **declares** idempotency to the driver/retry policy; it does not magically make a non-idempotent write safe. Define idempotency keys and retry budgets in the service layer when business logic requires them.

## 12. Common configuration mistakes

| Symptom | Possible cause | Check step |
| --- | --- | --- |
| Added `@Consistency` yet other queries still use default | Annotation was placed on only one repository method | Identify the exact access path and query method called |
| Passed `QueryOptions` yet values are ignored | Wrong repository method/API or options not built properly | Check imports, method signature, and Spring Data version |
| Method has both annotation and options with different CL | Unclear precedence in Spring Data | Keep a single CL source or test the actual request |
| Profile `"critical-read"` not found | Driver config not loaded into the active session | Check HOCON, session, and profile name |
| Profile sets CL yet requests use another level | Statement/QueryOptions is overriding it | Inspect explicit options and defaults |
| `LOCAL_QUORUM` fails on local cluster | Wrong RF/local DC or insufficient replicas | Verify keyspace replication, topology, and `local-datacenter` |
| `LOCAL_SERIAL` used as normal CL | Confused with LWT serial phase | Use `serialConsistencyLevel` separately |
| Wrote RF3 at quorum, yet another read model shows stale data | Two tables do not auto-sync | Design retries/reconciliation in the application service |
| Chose `ALL` to "always be latest" | Single replica failure causes unavailable; does not prevent races | Define SLOs and business invariants |
| Raised CL to cure high p99 caused by fan-out | Root cause is in data model/query | Check partition keys, tombstones, fan-out, and payload |
| Auto-retried all writes on timeout | Can duplicate counters/IDs | Classify idempotency and retry policies |
| `pageSize` assumed to cap total rows per request | Driver can fetch subsequent pages | Use `LIMIT`, cursors, and loop bounds |

## 13. Layered consistency testing plan

### 13.1. Unit tests: application service policies

Unit tests verify:

1. The `readAfterConfirmedWrite` use case chooses `LOCAL_QUORUM`.
2. Non-critical dashboard use cases choose `LOCAL_ONE`.
3. HTTP clients cannot pass raw strings like `"ALL"` or `"EACH_QUORUM"` to override CL directly.
4. Counter or LWT paths are not mistakenly marked idempotent.
5. When a dependency times out, the service does not assert "not written" or retry infinitely.

Mock repositories prove the service chose the right call path, but **do not prove the actual CL reached Cassandra**.

### 13.2. Integration tests with RF=3 Cassandra and Spring

Prepare a test cluster with **at least three replicas in the DC** and an RF=3 keyspace. Testcontainers can help spin up Cassandra, yet multi-node/topology behavior must actually be configured; **a single RF=1 container cannot test quorum failures**.

Steps:

1. Start the Spring context and verify `CqlSession` connects to the right local DC and keyspace.
2. Verify repository methods with `@Consistency` succeed with enough replicas.
3. Verify repository methods accepting `QueryOptions` apply `LOCAL_ONE`/`LOCAL_QUORUM` as intended.
4. Load driver HOCON with two execution profiles; test a `BoundStatement` using each profile and one with an explicit override.
5. Write an order at `LOCAL_QUORUM`, read back the same key at `LOCAL_QUORUM`; test read/write without competing writes.
6. Temporarily stop one replica and observe `LOCAL_ONE`/`LOCAL_QUORUM`/`ALL`; then stop two replicas to observe availability and timeouts.
7. Test LWT `IF status = ...` with normal CL and serial CL, verifying both `applied=true` and `applied=false`.
8. Test writing to two read models with a failure between steps, ensuring the service detects and reconciles it.

Never disrupt networks or shut down nodes on production clusters. In automation, document how replicas recover so test environments are not left un-repaired after tests.

### 13.3. Production observability

| Metric group | Purpose |
| --- | --- |
| p50/p95/p99 latency by CL and query family | Understand the cost of consistency levels |
| Read/write timeouts and unavailable counts | Distinguish missing replicas from cluster overload |
| Retry counts by request type | Spot retry storms or non-idempotent operations |
| Replica health, repair/compaction metrics | Assess synchronization state and tail latency |
| LWT applied/failed/latency | Monitor contention and conditional overhead |
| Partition size, tombstones, bucket counts | Measure data model health independently of CL |
| Divergence across read models | Detect business-sync lag |

Exact metric names depend on Cassandra, Java Driver, Spring Boot, and observability stack versions. Do not assume a single fixed metric name exists across all versions.

## 14. Process for choosing consistency on a new API

A reusable decision workflow:

1. **Describe business requirements:** instant read-after-write or a few seconds of stale reads acceptable?
2. **Identify table/partition:** does the query use the proper key on a single read model, or must multiple tables sync?
3. **Inspect topology and RF:** what is the local DC, what is RF in each DC, and are there multi-DC requirements?
4. **Analyze R/W:** are the same data read and written with quorum-overlapping CLs? Are there competing writers or LWT?
5. **Choose configuration source:** `@Consistency` for static methods, `QueryOptions` per call, execution profiles for shared policy groups.
6. **Set timeout and retry budgets:** avoid arbitrary defaults across all operation types; classify idempotency.
7. **Test failure modes:** replica down, read/write timeouts, LWT false, out-of-sync state between two tables.
8. **Monitor SLOs:** measure latency and availability under real load, tuning CL and data models when needed.

### Illustrative selection matrix

| Use case | Configuration option to consider | Rationale | Accompanying conditions |
| --- | --- | --- | --- |
| Reading details right after write confirmation | Repository `@Consistency(LOCAL_QUORUM)` or equivalent `QueryOptions` | Read policy declared explicitly | Matching write, same table/key, adequate local RF, and no contention breaking assumptions |
| Dashboard tolerating lag | Driver profile `dashboard-read` with `LOCAL_ONE` | Reduces replica requirements | Stale-data contract and monitoring |
| Service with multiple read modes by use case | Repository method accepting `QueryOptions` | Select CL at call site | Policy whitelist, no arbitrary CL from clients |
| Direct CQL query needing fine options | `BoundStatement` + execution profile | Control request and paging | Bound params, shared session, verified effectiveness |
| Conditional state transition | LWT + normal CL and serial CL | Contention check at Cassandra | Check `[applied]`, valid retry/timeout handling |
| Updating two denormalized tables | Application service + per-table policy | CL applies only per operation | Idempotency, retries, reconciliation, and sync state |

## 15. Hands-on exercises

**Exercise 1 — Quorum and availability:** With RF(dc1)=3, determine how many replicas are needed for `LOCAL_ONE`, `LOCAL_QUORUM`, and `ALL`. When one or two replicas fail, how do these levels alter availability? Why does "having enough replicas" still not guarantee requests will not time out?

**Exercise 2 — Static annotation:** Write `OrderByIdRepository` with `@Query` finding by `order_id` and `@Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)`. Explain why this method does not automatically change the CL of other `CqlSession.execute()` calls.

**Exercise 3 — QueryOptions by use case:** Create a repository method accepting `UUID` and `QueryOptions`. Have the service call it in case A with `LOCAL_ONE` and case B with `LOCAL_QUORUM`, with separate timeouts. Why is `QueryOptions` not a `?1` bind marker in the CQL query?

**Exercise 4 — Driver profiles:** Configure `critical-read` and `dashboard-read` profiles in HOCON. Use `BoundStatement.setExecutionProfileName(...)` to pick a profile. Then call `.setConsistencyLevel(...)` explicitly and explain the override.

**Exercise 5 — LWT:** Allow only `PENDING -> PAID`. Write CQL `IF status = 'PENDING'`, bind with the Java Driver, set `LOCAL_QUORUM` and `LOCAL_SERIAL`, and inspect `wasApplied()`. What differs between `applied=false` and a timeout?

**Exercise 6 — Two read models:** A service updates status in `orders_by_id` and `orders_by_customer_day`. Both updates use quorum, yet the second table's update times out. Explain why the two tables cannot be considered synchronized and propose a retry and reconciliation mechanism.

**Exercise 7 — Limits of local tests:** A team runs single-node Cassandra with RF=1, sets `LOCAL_QUORUM`, and concludes "quorum is resilient and available even when replicas fail." Point out the flaw in that test and propose a three-replica integration test.

### Self-check questions

1. What does consistency level control in a Cassandra read/write operation?
2. With RF=3, why does `LOCAL_QUORUM` require two replicas?
3. Why does `W + R > RF` not guarantee cross-table ACID transactions?
4. How does `@Consistency` differ from `QueryOptions.consistencyLevel(...)`?
5. Is `QueryOptions` counted as a CQL parameter to bind?
6. What is an execution profile, and does it live in Spring Data or the Java Driver?
7. When a statement declares an explicit CL, what is its relationship to the profile's CL?
8. How do normal consistency and serial consistency differ in LWT?
9. Why does a write timeout not prove data was not applied?
10. When can you pick `LOCAL_ONE`, and when should you evaluate `LOCAL_QUORUM`?
11. How do you verify which CL actually took effect rather than just reading annotations in code?
12. Why does raising CL not make a query missing its partition key efficient?

## Conclusion

With **Spring Data Cassandra**, consistency is a **per-workload data-access policy**, not a decorative annotation or a "higher is better" dial. Use `@Consistency` to fix CL on a repository query method, `QueryOptions` to pass per-call choices, and **Java Driver execution profiles** to manage reusable configuration bundles. Statement and template options must be understood within their exact boundaries and verified during integration. Choosing `LOCAL_ONE`, `LOCAL_QUORUM`, or another level depends on **replication factor, datacenter, available replicas, latency, and read-after-write requirements**. When checking competing state changes, separate **normal consistency** from **LWT serial consistency**; when data spans multiple tables, design idempotency and synchronization in the application service. No consistency level can replace **partition-key-driven table design, controlled paging, timeout/retry handling, and real performance measurement** in a distributed Cassandra system.
