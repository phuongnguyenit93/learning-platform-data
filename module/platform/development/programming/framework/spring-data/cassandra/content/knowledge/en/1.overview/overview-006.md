# Repository, CassandraTemplate, and CqlTemplate: Roles and Relationships

In Spring Data Cassandra, an application can access Apache Cassandra through a **Repository**, **CassandraTemplate**, or **CqlTemplate**. All three lead to the same Cassandra system but operate at different levels of abstraction: Repository expresses operations on domain objects; CassandraTemplate lets you build queries programmatically while still leveraging entity mapping; CqlTemplate works closer to CQL and raw driver results.

The key principle is **choosing the access approach after designing tables around queries**. Spring Data reduces boilerplate and maps data, but it does not turn Cassandra into a relational database: queries must still respect partition keys, clustering columns, and distributed characteristics.

## 1. Where Do the Three Access Layers Sit?

```mermaid
flowchart TD
    A["Service / use case"] --> R["Repository interface"]
    A --> T["CassandraTemplate"]
    A --> C["CqlTemplate"]
    R --> O["CassandraOperations"]
    O -. "common implementation" .-> T
    T --> M["Entity mapping / converter"]
    M --> D["CqlSession (DataStax Java Driver)"]
    C --> D
    D --> DB[("Apache Cassandra cluster")]
```

- **Repository** is a high-level interface, typically extending `CassandraRepository<Entity, Id>`. Spring Data generates the implementation and uses `CassandraOperations` under the hood. Developers primarily work with entities and repository methods.
- **CassandraTemplate** is a primary implementation of `CassandraOperations`. It provides `insert`, `update`, `select`, `delete`, `Query`/`Criteria` queries, and data mapping based on entity annotations.
- **CqlTemplate** implements lower-level CQL operations via `CqlOperations`. It executes statements and returns raw results or maps each `Row` via a `RowMapper`; by itself, it does not use entity mapping like `CassandraTemplate`.
- **CqlSession** from the Java Driver is the component that actually communicates with the cluster, manages connections, executes statements, and applies retry configuration and driver options. Both templates can share the same session configured by the application.

This relationship is a **stack of capabilities**, not a rule that every call passes sequentially through all three APIs. Specifically, Repositories are typically built on `CassandraOperations`, whereas `CqlTemplate` is a separate entry point when working directly with CQL.

| Criterion | Repository | CassandraTemplate | CqlTemplate |
| --- | --- | --- | --- |
| Primary object operated on | Entity and ID | Entity plus `Query`/`Criteria` | CQL statement and `Row` |
| Mapping | Spring Data auto-maps | Spring Data auto-maps | Manual mapping via `RowMapper` or result extraction |
| Amount of code to write | Minimal | Moderate | More |
| Reasonable scenarios | CRUD, stable queries, simple business APIs | Dynamic queries, customized entity operations | Specific CQL, infrastructure tasks, statement-level control |
| What never changes | Must still obey Cassandra keys and query limits | Same | Same |

## 2. Starting from Tables and Query Patterns

Suppose an application records events and needs to answer: **"Fetch the latest events for a tenant on a given day."** A suitable table could be:

```sql
CREATE TABLE events_by_tenant_day (
    tenant_id  text,
    event_day  date,
    event_id   timeuuid,
    event_type text,
    payload    text,
    PRIMARY KEY ((tenant_id, event_day), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
```

Structure explanation:

- `(tenant_id, event_day)` is a **composite partition key**. Events for the same tenant on the same day reside in one logical partition.
- `event_id` is the **clustering column**. The `timeuuid` type allows ordering by UUID creation time; `DESC` serves the requirement to read newest first.
- The query `WHERE tenant_id = ? AND event_day = ? LIMIT ?` touches only a single deterministic partition, favoring bounded queries.
- Partitions must stay reasonably sized. If a tenant generates too many events per day, consider smaller buckets (hourly or pre-designed shards) and adjust the query pattern accordingly.

This is **query-first design**: you may need another table to look up events by `event_type` or by ID system-wide. Do not default to `ALLOW FILTERING` or expect Cassandra to join and scan like a relational database.

### Entity and Composite Primary Key

Spring Data Cassandra describes the table above using `@Table`, `@PrimaryKeyClass`, and `@PrimaryKeyColumn`:

```java
import java.io.Serializable;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.*;

@PrimaryKeyClass
public class EventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "event_id", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID eventId;

    public EventKey() {}

    // Add constructors, getters/setters, equals(), and hashCode().
}

@Table("events_by_tenant_day")
public class Event {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public Event() {}

    // Add constructors and getters/setters.
}
```

The snippet focuses on mapping annotations; when integrating into a project, complete the noted methods. In particular, a key used as an ID needs `equals()` and `hashCode()` with consistent value semantics. Ordinal ordering distinguishes partition key components and clustering columns accurately as in CQL.

## 3. Repository: Interface for Familiar Operations

A repository fits when read/write patterns are clear and relatively stable. Simply declare an interface:

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventRepository
        extends CassandraRepository<Event, EventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 LIMIT 50")
    List<Event> findRecentInDay(String tenantId, LocalDate day);
}
```

Services can use it directly:

```java
@Service
public class EventService {
    private final EventRepository repository;

    public EventService(EventRepository repository) {
        this.repository = repository;
    }

    public Event save(Event event) {
        return repository.save(event);
    }

    public List<Event> recent(String tenantId, LocalDate day) {
        return repository.findRecentInDay(tenantId, day);
    }
}
```

Operations like `save`, `findById`, `existsById`, and `deleteById` come out of the box from the repository; Spring Data handles mapping between `Event` and Cassandra rows. `@Query` lets you declare explicit CQL, with `?0` and `?1` bound safely instead of concatenating input strings.

Spring Data also supports derived queries from method names in cases compatible with the data model. However, **method names do not bypass CQL restrictions**. For instance, filtering all events by `event_type` without a partition key does not become efficient just because a method is named `findByEventType`.

**Choose Repository when:** you need to store/read entities by key, the query set is clearly defined, and you want services focused on business logic without repeating mapping code.

## 4. CassandraTemplate: Query Control on Entities

When result limits or conditions must be constructed at runtime, `CassandraTemplate` lets you write directly with `Query` and `Criteria` while still receiving mapped `Event` objects:

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.stereotype.Service;

@Service
public class EventReader {
    private final CassandraTemplate template;

    public EventReader(CassandraTemplate template) {
        this.template = template;
    }

    public List<Event> recent(String tenantId, LocalDate day, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be in [1, 100]");
        }

        Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
                .and(Criteria.where("event_day").is(day))
                .limit(limit);

        return template.select(query, Event.class);
    }
}
```

Here, `Criteria` specifies **the entire partition key** accurately; `limit` caps the rows returned. `CassandraTemplate` uses `Event` metadata to map columns and convert Cassandra types to Java. Compared to Repositories, the template allows composing `Query` instances dynamically, picking `insert/update/delete` operations explicitly, and implementing custom repository methods when genuinely needed.

Do not treat `Query`/`Criteria` as an arbitrary SQL builder. An invalid or full-scan `Criteria.where("event_type").is(...)` can still be rejected by Cassandra, even though the Java code compiles cleanly.

**Choose CassandraTemplate when:** query logic varies by parameters within the access patterns supported by the table; you need a more flexible entity-manipulation API than repository methods; or you want to implement a custom repository.

## 5. CqlTemplate: Working Directly with CQL and Row

`CqlTemplate` fits when you need control over CQL syntax or need to read data not tied to an entity. For example, reading cluster info from a system table:

```java
import java.util.List;
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public class ClusterDiagnostics {
    private final CqlTemplate cql;

    public ClusterDiagnostics(CqlSession session) {
        this.cql = new CqlTemplate(session);
    }

    public List<String> clusterNames() {
        return cql.query(
                "SELECT cluster_name FROM system.local",
                (row, rowNum) -> row.getString("cluster_name"));
    }
}
```

The query returns driver `Row` instances; the lambda acts as a `RowMapper<String>`, explicitly extracting the `cluster_name` column. Neither `@Table` nor `@PrimaryKey` participates in this mapping.

In a Spring project, you can declare a `CqlTemplate` bean backed by the shared `CqlSession` if your current configuration does not already provide one. Avoid creating an independent session per query. Beyond `query`, `CqlTemplate` also serves low-level statement/CQL execution operations.

For user-supplied parameters, **never concatenate strings to build CQL**. Use driver bound values or prepared/bound statements. Example showing the idea when specific execution options are needed:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT event_type FROM events_by_tenant_day " +
        "WHERE tenant_id = ? AND event_day = ? LIMIT ?")
    .addPositionalValues(tenantId, day, limit)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

List<String> types = cqlTemplate.query(
    statement,
    (row, rowNum) -> row.getString("event_type"));
```

This snippet illustrates **binding parameters**, setting statement-level consistency, and mapping a single column. `cqlTemplate`, `tenantId`, `day`, and `limit` are assumed to be in scope. For queries invoked repeatedly, consider `CqlSession.prepare(...)` and binding the prepared statement for reuse.

**Choose CqlTemplate when:** you need specialized CQL, want to read selected columns or system tables without defining entities, or need to process results directly as `Row`. If you need very driver-specific features (such as fine-grained paging state control), you can work with `CqlSession` directly; none of these three APIs completely hides the driver's capabilities.

## 6. How Do the Three APIs Solve the Same Requirement?

For the requirement to read events by tenant and day, the underlying execution flow is essentially the same:

| Approach | Statement / Input | What the Application Receives | What the Application Must Handle Itself |
| --- | --- | --- | --- |
| Repository | `findRecentInDay(tenantId, day)` | `List<Event>` | Define interface and valid CQL |
| CassandraTemplate | `Query` with both keys and `limit` | `List<Event>` | Build `Query` matching the query pattern |
| CqlTemplate | Statement with bound values | `List<String>` in the example | CQL, `RowMapper`, fields to fetch |

Within a single application, you can use Repository for straightforward reads/writes, CassandraTemplate for dynamic entity queries, and CqlTemplate for specialized CQL tasks. A custom repository can also inject `CassandraOperations` to implement queries beyond default interface capabilities.

You do not need to manually chain from Repository to CassandraTemplate to CqlTemplate: inject the exact abstraction each use case needs. Choosing an API layer **does not change partition keys, default consistency levels, or Cassandra's lack of arbitrary JOINs**.

## 7. Cassandra Constraints All Three Layers Must Respect

### 7.1. Partition Key and Clustering Column Govern Queries

Efficient queries normally provide the full partition key and use clustering columns in permitted orders. If a screen needs "all events of type X in the last 30 days", consider a supplementary table keyed by `event_type` and a time bucket, along with a write process serving both read paths. Avoid relying on `ALLOW FILTERING` as a general solution: distributed data scans can be very expensive and degrade latency as data grows.

### 7.2. Paging Is Paging State, Not OFFSET

Cassandra reads by **result pages with continuation state (paging state)**; it does not support jumping to `OFFSET 100000` like traditional SQL. When using repository APIs with `Pageable`/`Slice` (depending on query type and Spring Data version), understand continuation state and do not assume total row counts or cheap random access to any page are always available.

For viewing the latest events, typically prefer `LIMIT`, moderate page sizes, and a "Load more" button. If an API returns a paging token to clients, bind that token to **the exact same query, parameters, and page size configuration**; validate it and never treat it as untrusted arbitrary input.

### 7.3. Consistency and Writes

Cassandra allows configuring **consistency levels** per read/write operation, such as `LOCAL_ONE` or `LOCAL_QUORUM`, depending on topology and latency/consistency goals. `LOCAL_QUORUM` in the `CqlTemplate` example is an illustration, not the optimal value for every cluster. Consider replication factor, datacenter count, SLAs, and availability.

Neither `repository.save(event)` nor `template.insert(event)` carries full relational ORM semantics. Cassandra uses **upsert** semantics for many writes, timestamp conflict resolution, and TTL policies; multi-row/multi-table operations do not behave like relational ACID transactions. If business logic needs conditional writes like `IF NOT EXISTS` or compare-and-set, evaluate **lightweight transactions (LWT)** and their distinct execution cost.

### 7.4. Performance and Statement Safety

- **Design tables around queries:** verify partition keys, clustering order, and result bounds before deciding which API to use.
- **Avoid oversized or hot partitions:** use intentional time buckets or shards if traffic demands it.
- **Bind input values:** avoid string concatenation in CQL, especially at the `CqlTemplate` layer.
- **Avoid `COUNT(*)` on large datasets as a default page counter:** it can be very costly; consider dedicated counters or statistics if required.
- **Monitor operations:** track p95/p99 latency, timeouts, retries, slow queries, partition sizes, round-trip counts, and error rates; do not benchmark just the speed of a Java method.
- **Test against real Cassandra:** mappings may look fine while CQL fails due to missing keys, clustering order, or schema mismatches. Integration tests with Cassandra/Testcontainers help catch these issues.

## 8. Choosing the Right Tool in Real Scenarios

| Need | Preferred Choice | Reason |
| --- | --- | --- |
| Save new events and read by ID | Repository | Concise CRUD and mapping, easy to test |
| Read 20–100 newest events by tenant/day with dynamic limit | CassandraTemplate | Controlled `Query` building while keeping entity mapping |
| Read `system.local` info for diagnostics | CqlTemplate | Small result set, no entity needed |
| Execute statements with custom consistency or driver options | CqlTemplate or `CqlSession` | Close control over CQL/driver |
| Read by a field outside designed access patterns | Redesign/add a table first | Changing APIs does not make key-less queries efficient |

**Self-check:** If an application already has `EventRepository`, should you replace every repository with `CqlTemplate` to "speed things up"? There is no basis for concluding that. Query time depends primarily on partitions, CQL statements, data volume, paging, consistency, network, and cluster health. Higher-level APIs add mapping overhead, yet that is rarely the first bottleneck. Lower the abstraction level only when a specific requirement and measurements justify it.

## 9. Key Takeaways

**Repository** presents data access as domain operations on entities. **CassandraTemplate** gives you query control while preserving entity mapping. **CqlTemplate** handles direct CQL execution and `Row` mapping. All three ultimately rely on the driver to access Apache Cassandra; no layer replaces proper table design with partition keys, clustering columns, consistency, and paging.

When selecting a tool, follow this order: **define the queries to serve → design tables and keys → verify valid/efficient CQL → pick Repository, CassandraTemplate, or CqlTemplate at just the right abstraction level**.
