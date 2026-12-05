# RowMapper, ResultSetExtractor, and Result Extraction

## 1. Why Extract CQL Results Manually?

With **Spring Data Cassandra**, two common data-access approaches are repositories and `CassandraTemplate`: they rely on entity metadata to map Cassandra rows into Java objects. However, some queries do not fit returning a full entity:

- An API only needs three columns from a table with many attributes.
- A reporting job wants to **sum, count, and group** results within a single partition.
- A CQL query returns a non-entity shape, such as a summary table or a read-only DTO.
- The application needs control over handling `null`, `decimal`, or `timestamp`, or wants to avoid instantiating unnecessary entity objects.

In those cases, **`CqlTemplate`** provides Spring Data Cassandra's relatively low-level CQL access layer; **`RowMapper<T>`** and **`ResultSetExtractor<T>`** are two commonly used result-extraction strategies.

Lesson goals:

1. Distinguish `CqlTemplate`, `CassandraTemplate`, and the Java Driver's `CqlSession`.
2. Use `RowMapper` to convert each driver `Row` into a typed DTO.
3. Use `ResultSetExtractor` to convert **the entire result set** into an aggregated value.
4. Understand how Cassandra's `ResultSet` differs from JDBC, especially when results are paginated.
5. Use CQL with bound parameters, partition keys, result limits, and appropriate consistency levels.
6. Avoid data loss from type conversions, loading entire result sets into memory, or uncontrolled distributed aggregations.

This lesson belongs to the **CQL and CqlTemplate** chapter of the `SPRING_DATA_CASSANDRA` module. Examples use Spring Boot 3.x, Spring Data Cassandra 4.x, and Java Driver 4.x for illustration; when using other versions, verify the exact available API signatures.

> **Important boundary:** `RowMapper` and `ResultSetExtractor` govern **how Java processes results**. They do not alter how Cassandra selects replicas by partition key, do not guarantee a multi-partition scan becomes fast, and do not replace query-driven table design.

## 2. Where CqlTemplate Fits in the Architecture

```mermaid
flowchart TD
    A["Service / API"] --> B{"Access approach"}
    B --> C["CassandraRepository / CassandraTemplate"]
    B --> D["CqlTemplate"]
    B --> E["CqlSession / Java Driver"]
    C --> F["Mapping metadata / converters"]
    D --> G["RowMapper: each Row → DTO"]
    D --> H["ResultSetExtractor: ResultSet → aggregated result"]
    E --> I["Prepared / BoundStatement"]
    G --> E
    H --> E
    F --> E
    I --> J["Cassandra Coordinator"]
    J --> K["Replicas by partition key and CL"]
```

Different classes carry distinct responsibilities:

| Component | Function | When Appropriate? |
| --- | --- | --- |
| `CqlSession` | Java Driver session to send CQL, prepare/bind statements, and receive `ResultSet`. | Need control over driver APIs, execution profiles, paging state, or specialized queries. |
| `CqlTemplate` | Provides template-style CQL operations integrated with Spring Data exception handling. | Writing CQL queries with DTO mapping or custom extractors, without needing entity converters. |
| `RowMapper<T>` | Maps **one** `Row` into **one** object of type `T`. | DTO lists, manual projections, controlled column conversions. |
| `ResultSetExtractor<T>` | Processes **one** `ResultSet` and returns an arbitrary value `T`. | Small bounded aggregations, inspecting result status, non-row-for-row output shapes. |
| `CassandraTemplate` | Spring Data API with entity mapping and conversion. | `select`/`insert`/`update` using objects and entity metadata. |
| `CassandraRepository` | Repository abstraction, CRUD, and declarative query methods. | Entity-based application data access with stable query patterns. |

**Do not confuse names:** `CqlTemplate` in Spring Data Cassandra uses **CQL**, not `JdbcTemplate`. Both libraries have conceptually parallel interfaces like `RowMapper`, yet **they belong to different packages and use different `Row` and `ResultSet` types**.

Common imports with Java Driver 4.x:

```java
import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.data.cassandra.core.cql.RowMapper;
import org.springframework.data.cassandra.core.cql.ResultSetExtractor;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.ResultSet;
```

Do not use `java.sql.ResultSet` or `org.springframework.jdbc.core.RowMapper` in this Cassandra code.

## 3. A Query-Driven Sample Table

Suppose a product needs to display **an account's latest activities by day**, along with a small statistics view for that same day.

In a single-node Cassandra lab in data center `dc1`, create:

```sql
-- RF=1 is only for a single-node learning environment.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};

CREATE TABLE IF NOT EXISTS learning.activity_by_account_day (
    account_id uuid,
    activity_day date,
    occurred_at timestamp,
    activity_id uuid,
    activity_type text,
    amount decimal,
    description text,
    PRIMARY KEY ((account_id, activity_day), occurred_at, activity_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    activity_id ASC
);
```

Reading the two key layers:

- **Partition key:** `(account_id, activity_day)`. Both values identify a partition so the coordinator can locate replicas.
- **Clustering columns:** `(occurred_at, activity_id)`. They distinguish and order rows **within** the partition; newer timestamps appear first.
- **Data columns:** `activity_type`, `amount`, `description`. They cannot substitute for the partition key in efficiently routed queries.

Insert a few sample rows:

```sql
INSERT INTO learning.activity_by_account_day (
    account_id, activity_day, occurred_at, activity_id,
    activity_type, amount, description
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T08:00:00Z',
    22222222-2222-2222-2222-222222222222,
    'PURCHASE',
    125000.75,
    'Order payment'
);

INSERT INTO learning.activity_by_account_day (
    account_id, activity_day, occurred_at, activity_id,
    activity_type, description
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T07:00:00Z',
    33333333-3333-3333-3333-333333333333,
    'LOGIN',
    'Account login'
);

INSERT INTO learning.activity_by_account_day (
    account_id, activity_day, occurred_at, activity_id,
    activity_type, amount, description
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T06:00:00Z',
    44444444-4444-4444-4444-444444444444,
    'PURCHASE',
    49999.25,
    'Service package purchase'
);
```

The `LOGIN` record omits `amount`, so that column reads back as `null`; it **does not default to 0**.

Primary query:

```sql
SELECT activity_id, occurred_at, activity_type, amount, description
FROM learning.activity_by_account_day
WHERE account_id = 11111111-1111-1111-1111-111111111111
  AND activity_day = '2026-11-25'
LIMIT 100;
```

Expect three rows in one partition, ordered `08:00`, `07:00`, `06:00`. `LIMIT 100` sets a row ceiling for the lab; production applications must still define maximum record counts and pagination under real traffic.

## 4. Initializing CqlTemplate and Connection Configuration

In a **Spring Boot 3.x** application with the `spring-boot-starter-data-cassandra` dependency, a basic configuration is:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

`schema-action: NONE` signals intent to use a schema already created via CQL or migrations. The name `dc1` must match the datacenter actually advertised by Cassandra; an application running inside the **same Docker network** as the Cassandra service typically uses the service hostname rather than `127.0.0.1` pointing to the app container itself.

`CqlTemplate` needs a `CqlSession` whose lifecycle is managed by Spring. When the application does not already have a `CqlTemplate` bean, you can declare:

```java
package com.example.activity.config;

import com.datastax.oss.driver.api.core.CqlSession;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

@Configuration
public class CqlAccessConfig {

    @Bean
    CqlTemplate cqlTemplate(CqlSession session) {
        return new CqlTemplate(session);
    }
}
```

If the project already has a `CqlTemplate` bean, **do not create another bean with a duplicate name/role**. The critical rule is reusing the application's `CqlSession` rather than creating a new session per query. When choosing between Boot auto-configuration and Java configuration such as `AbstractCassandraConfiguration`, keep **a single source of session configuration**.

`CqlTemplate` works primarily with CQL and driver types. It **does not rely on `@Table`/`@PrimaryKey`** to build DTOs like `CassandraTemplate`. Thus, when extracting results manually, code must know the exact CQL column names and matching Java types.

## 5. RowMapper: Mapping Each Row to One DTO

### 5.1. The RowMapper Contract

Conceptually, `RowMapper<T>` defines:

```java
T mapRow(Row row, int rowNum);
```

On each invocation, the mapper receives:

- `row`: a `com.datastax.oss.driver.api.core.cql.Row` from the Cassandra Driver.
- `rowNum`: the row index currently processed by the template. This is **per-extraction iteration metadata**, not a primary key or persistent storage index.
- Return value: an object `T` representing that row.

A `RowMapper` should generally **hold no mutable state across calls**. When code simply reads columns and instantiates a fresh DTO, it stays reusable, easy to test, and independent of call order across threads.

### 5.2. DTO Independent of Entity Mapping

Because the query only needs a few columns, use a Java 17 DTO:

```java
package com.example.activity.dto;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record ActivityView(
    UUID activityId,
    Instant occurredAt,
    String activityType,
    BigDecimal amount,
    String description
) {
}
```

The DTO needs no `@Table`, `@PrimaryKey`, or Spring Data Cassandra mapping annotations; it simply defines the shape the API returns.

### 5.3. Implementing RowMapper

```java
package com.example.activity.query;

import com.example.activity.dto.ActivityView;

import org.springframework.data.cassandra.core.cql.RowMapper;
import com.datastax.oss.driver.api.core.cql.Row;

public final class ActivityRowMapper implements RowMapper<ActivityView> {

    @Override
    public ActivityView mapRow(Row row, int rowNum) {
        return new ActivityView(
            row.getUuid("activity_id"),
            row.getInstant("occurred_at"),
            row.getString("activity_type"),
            row.isNull("amount") ? null : row.getBigDecimal("amount"),
            row.getString("description")
        );
    }
}
```

Key points:

1. `getUuid` matches CQL `uuid`; `getInstant` matches `timestamp`; `getBigDecimal` matches `decimal`.
2. `row.isNull("amount")` distinguishes an absent value from an amount of 0. Whether the API returns `null`, omits the field, or defaults to 0 requires an explicit business contract.
3. A fresh DTO is created every time; never cache driver `Row` instances or return them directly to controllers.
4. The mapper only reads columns present in `SELECT`. Calling a getter for an unselected column can cause the driver to report a missing column in result metadata.
5. Never use `rowNum` as an ID or cursor; ordering within a partition is defined by **clustering order**, and pagination is controlled by the driver.

If multiple queries share the exact same mapping, extracting `ActivityRowMapper` into a reusable class makes sense. For very small DTOs, a lambda `(row, rowNum) -> new ActivityView(...)` works cleanly.

### 5.4. Using RowMapper with CqlTemplate

A **fixed CQL query example for lab testing**:

```java
import java.util.List;

import org.springframework.data.cassandra.core.cql.CqlTemplate;
import com.example.activity.dto.ActivityView;

List<ActivityView> activity = cqlTemplate.query(
    "SELECT activity_id, occurred_at, activity_type, amount, description " +
    "FROM learning.activity_by_account_day " +
    "WHERE account_id = 11111111-1111-1111-1111-111111111111 " +
    "AND activity_day = '2026-11-25' LIMIT 100",
    new ActivityRowMapper()
);
```

`CqlTemplate.query(...)` here runs the query, applies the mapper to each row, and returns a `List<ActivityView>`. With the three sample rows, the list has three DTOs; the `LOGIN` activity's `amount` field is `null`.

**Never concatenate user input directly into CQL strings.** The hardcoded UUID/date query here is only for testing the mapper in the lab. In production services, use **prepared/bound statements** as shown next.

## 6. Safe Dynamic Queries with Prepared Statements

Cassandra optimizes queries when the partition key is provided. For daily list queries, both `account_id` and `activity_day` must be type-bound rather than concatenated from HTTP requests.

Example low-level CQL repository:

```java
package com.example.activity.query;

import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import org.springframework.data.cassandra.core.cql.CqlTemplate;

import com.example.activity.dto.ActivityView;

public class ActivityCqlQueryService {

    private final CqlTemplate cqlTemplate;
    private final PreparedStatement findLatest;
    private final ActivityRowMapper rowMapper = new ActivityRowMapper();

    public ActivityCqlQueryService(
            CqlTemplate cqlTemplate, CqlSession session) {
        this.cqlTemplate = cqlTemplate;
        this.findLatest = session.prepare(
            "SELECT activity_id, occurred_at, activity_type, amount, description " +
            "FROM learning.activity_by_account_day " +
            "WHERE account_id = ? AND activity_day = ? LIMIT 100"
        );
    }

    public List<ActivityView> latest(UUID accountId, LocalDate day) {
        BoundStatement statement = findLatest.bind(accountId, day)
            .setPageSize(25);

        return cqlTemplate.query(statement, rowMapper);
    }
}
```

In a Spring application, register this class with `@Service` or a `@Bean` for constructor injection; the snippet focuses on the query API.

- `PreparedStatement` is reusable, whereas each `bind(...)` call creates a statement carrying that request's values.
- `LocalDate` corresponds to CQL `date`, and `UUID` corresponds to `uuid`.
- Providing both partition key components enables **token-aware routing** in the Java Driver so Cassandra only accesses the targeted partition.
- `setPageSize(25)` controls **fetch page** size; `LIMIT 100` caps total rows returned by the query. These two parameters solve different problems.
- For Spring Data versions with different `CqlTemplate` overloads for `Statement<?>`, keep the same principle: bind parameters with the Java Driver and use the `CqlTemplate` API supported by your version; verify in your application.

Pure Java Driver alternative when fine-grained paging state control is needed:

```java
import java.util.ArrayList;
import java.util.List;

import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

ResultSet resultSet = session.execute(findLatest.bind(accountId, day));
List<ActivityView> mapped = new ArrayList<>();
ActivityRowMapper mapper = new ActivityRowMapper();

int index = 0;
for (Row row : resultSet) {
    mapped.add(mapper.mapRow(row, index++));
}
```

With the raw driver path, you are **personally responsible** for bounding data, handling exceptions, mapping, and organizing results. The template layer cuts boilerplate but does not replace Cassandra's paging or aggregation mechanics.

## 7. ResultSetExtractor: Extracting the Entire Result into One Object

### 7.1. Contract Differences

`ResultSetExtractor<T>` receives **a query's entire `ResultSet`** and returns a single `T`:

```java
T extractData(ResultSet resultSet);
```

It fits when the output **is not** “one DTO per row”:

- Building a summary object holding total amount and activity counts.
- Grouping results into `Map<String, Long>` by `activity_type`.
- Inspecting result metadata/status fields when supported by the API.
- Iterating bounded data to build a structure other than `List<Row>`.

This differs from `RowMapper`: the mapper runs **once per row**, whereas the extractor runs **once for the result set** and decides whether and how to iterate rows.

### 7.2. Defining the Summary DTO

```java
package com.example.activity.dto;

import java.math.BigDecimal;
import java.util.Map;

public record ActivitySummary(
    long activityCount,
    BigDecimal totalPurchaseAmount,
    long missingAmounts,
    Map<String, Long> countByType
) {
}
```

From the lab data, we expect:

| Field | Value |
| --- | --- |
| `activityCount` | `3` |
| `totalPurchaseAmount` | `175000.00` |
| `missingAmounts` | `1`, because the `LOGIN` row has no `amount` |
| `countByType` | `PURCHASE: 2`, `LOGIN: 1` |

This result is meaningful because **the query is scoped to a single partition/day and at most 100 rows**. It is not a system-wide or full-account-history total.

### 7.3. Implementing the Extractor

```java
package com.example.activity.query;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.data.cassandra.core.cql.ResultSetExtractor;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import com.example.activity.dto.ActivitySummary;

public final class ActivitySummaryExtractor
        implements ResultSetExtractor<ActivitySummary> {

    @Override
    public ActivitySummary extractData(ResultSet resultSet) {
        long count = 0;
        long missingAmounts = 0;
        BigDecimal totalPurchaseAmount = BigDecimal.ZERO;
        Map<String, Long> byType = new LinkedHashMap<>();

        for (Row row : resultSet) {
            count++;

            String type = row.getString("activity_type");
            byType.merge(type, 1L, Long::sum);

            if (row.isNull("amount")) {
                missingAmounts++;
                continue;
            }

            if ("PURCHASE".equals(type)) {
                BigDecimal amount = row.getBigDecimal("amount");
                totalPurchaseAmount = totalPurchaseAmount.add(amount);
            }
        }

        return new ActivitySummary(
            count,
            totalPurchaseAmount,
            missingAmounts,
            Map.copyOf(byType)
        );
    }
}
```

Business decisions that must be explicit:

1. `totalPurchaseAmount` only includes rows with `activity_type = PURCHASE`; it does not sum `amount` from other types.
2. `null` is not silently treated as 0: the code counts rows missing `amount` separately.
3. `BigDecimal` matches CQL `decimal` so binary floating-point errors from `double` never enter monetary sums.
4. The extractor does not call `resultSet.all()` to materialize every row into `List<Row>` before processing.
5. `Map.copyOf` returns an unmodifiable map. If the output needs deterministic display order, normalize ordering explicitly instead of relying on `Map.copyOf` iteration order.
6. When **zero rows** match, the method still constructs an `ActivitySummary` with count 0 and sum 0. That is a deliberate contract, not an assertion that Cassandra stored a zero-sum record.

If `activity_type` can be `null`, design explicit handling: `Map.copyOf` forbids `null` keys, so the example schema should enforce a non-null activity type rule, or the mapper must normalize `null` into a placeholder category.

### 7.4. Calling the Extractor via CqlTemplate

```java
import org.springframework.data.cassandra.core.cql.ResultSetExtractor;
import com.example.activity.dto.ActivitySummary;

ResultSetExtractor<ActivitySummary> extractor =
    new ActivitySummaryExtractor();

ActivitySummary summary = cqlTemplate.query(
    "SELECT activity_type, amount " +
    "FROM learning.activity_by_account_day " +
    "WHERE account_id = 11111111-1111-1111-1111-111111111111 " +
    "AND activity_day = '2026-11-25' LIMIT 100",
    extractor
);
```

The return value is **a single `ActivitySummary`**, not `List<ActivitySummary>`. For dynamic inputs, use a prepared/bound statement as in Section 6:

```java
PreparedStatement prepared = session.prepare(
    "SELECT activity_type, amount " +
    "FROM learning.activity_by_account_day " +
    "WHERE account_id = ? AND activity_day = ? LIMIT 100"
);

ActivitySummary summary = cqlTemplate.query(
    prepared.bind(accountId, day).setPageSize(25),
    new ActivitySummaryExtractor()
);
```

**Important limitation:** If a day's activities exceed `100`, this summary only aggregates **the rows returned by the `LIMIT 100` query**. Never label the result “total daily revenue” unless all data is read or a dedicated summary table is used. A CQL query with `LIMIT` does not automatically compute exact sums across all partitions.

## 8. Comparing RowMapper, ResultSetExtractor, and RowCallbackHandler

| Criterion | `RowMapper<T>` | `ResultSetExtractor<T>` | `RowCallbackHandler` |
| --- | --- | --- | --- |
| Input unit | One `Row` and `rowNum` | One `ResultSet` | One `Row` |
| Return value from callback | One `T` per row | One `T` for the whole query | Returns nothing per row |
| Common output form | `List<DTO>` | Summary/map/aggregated result | Logging/counting/controlled per-row side effects |
| Who iterates rows? | Template iterates and invokes mapper | Extractor iterates itself | Template iterates and invokes callback |
| Main risk | Building an oversized list | Scanning too many rows or accumulating huge state | Repeated side effects on retry; hard transactional consistency |
| When to use | Result lists with one-to-one row mapping | Custom output shapes, bounded statistics | Per-row processing without needing a list |

`RowCallbackHandler` is another option in Spring Data's CQL layer, though this lesson focuses on the first two strategies. Regardless of callback choice, if a query spans multiple pages, the driver may keep fetching; never interpret “reading row by row” as “the database only reads one row” or avoids network/CPU pressure.

**Quick selection guide:**

- API returns a list of records: start with `RowMapper` or a projection/template with entity mapping.
- API returns a small summary from a bounded partition: consider `ResultSetExtractor`.
- API needs to aggregate millions of records or many tenants: **redesign a summary table or processing pipeline**; do not scan the whole cluster with an extractor from an HTTP request.
- API returns entities needing write-back: `CassandraTemplate`/repositories with clear mapping are usually easier to maintain than manually extracted DTOs.

## 9. Cassandra ResultSet and Paging: Not Like JDBC

### 9.1. A Single ResultSet Can Span Multiple Fetches

In Java Driver 4.x, a synchronous query's `ResultSet` represents the result and can **automatically fetch additional pages** as you iterate. `setPageSize(25)` controls the fetch page size—it does not mean `for (Row row : resultSet)` stops after 25 rows.

```mermaid
sequenceDiagram
    participant App as CqlTemplate / Extractor
    participant Driver as Java Driver
    participant DB as Cassandra Cluster
    App->>Driver: query (pageSize=25)
    Driver->>DB: Fetch page 1
    DB-->>Driver: Up to 25 rows + paging state
    Driver-->>App: ResultSet / iterator
    App->>Driver: Continue iterating
    Driver->>DB: Fetch next page if more remain
    DB-->>Driver: Next rows
    Driver-->>App: Next Row
```

Therefore:

- `ResultSetExtractor` can consume **the entire result** if its `for` loop runs to completion.
- `CqlTemplate.query(..., RowMapper)` typically returns a list of DTOs for all traversed rows; on unbounded queries, that list can exhaust memory.
- `ResultSet.all()` materializes all remaining rows; use extreme caution on large results.
- A query with `LIMIT 100` returns at most 100 rows for that invocation; an endpoint wanting the next page of **the full dataset** must design a proper paging contract, not merely change page size.
- Cassandra has no efficient `OFFSET` to jump past thousands of records in a partition.
- The driver's paging state is an opaque token tied to the statement and bind values; never edit it or treat it as a durable immutable cursor over time.

### 9.2. Should ResultSetExtractor Sum an Entire Partition?

Only when the partition has a **known bound** and scan cost is acceptable. For time-growing data, running `SELECT ... LIMIT 100` and summing produces **incomplete numbers**; dropping `LIMIT` to read millions of rows risks severe latency and resource spikes.

More realistic options:

1. **Query-driven summary table:** store pre-aggregated figures by account/day when fast responses are required.
2. **Async/stream processing:** update reporting tables from event streams with idempotency and reconciliation.
3. **Small windows:** allow aggregation only over a bounded slice, such as a few dozen or hundred latest events.
4. **Large-scale analytics:** use dedicated analytics tools/architectures instead of cluster-wide OLTP Cassandra scans.

If using Cassandra counters for statistics, study counter-specific semantics carefully, especially retries and idempotency. Never assume `counter` equals atomic multi-partition addition with RDBMS transactions.

### 9.3. Faster Java Mapping Does Not Mean Correct Reading

A `RowMapper` or extractor is code that **runs after Cassandra has already processed the request**. If the partition key is wrong, the query hits many partitions, or tombstones abound, faster mapping will not remove cluster read costs.

Prioritize optimization in order: **query pattern → partition key → limits/paging → consistency level → node load → mapper efficiency**. Measure p95/p99 latency before and after changes; do not micro-optimize DTO allocations while the bottleneck is I/O or the coordinator.

## 10. Data Types and Null Handling

Manual extraction makes data explicit, yet introduces type-conversion risks. The table below uses Java Driver 4.x:

| CQL Type | Common Row Getter | Java Type |
| --- | --- | --- |
| `uuid` | `row.getUuid("activity_id")` | `UUID` |
| `text`, `varchar` | `row.getString("activity_type")` | `String` |
| `timestamp` | `row.getInstant("occurred_at")` | `Instant` |
| `date` | `row.getLocalDate("activity_day")` | `LocalDate` |
| `decimal` | `row.getBigDecimal("amount")` | `BigDecimal` |
| `int` | `row.getInt("some_count")` | `int`/`Integer` per null rules |
| `bigint` | `row.getLong("some_count")` | `long`/`Long` per null rules |

### Principles for Preserving Data Semantics

- **`decimal` → `BigDecimal`:** money and exact decimal quantities must not pass through `double` before summing; scale and rounding must be governed by business rules.
- **`timestamp` → `Instant`:** Cassandra timestamps represent an instant in time, typically at millisecond precision. Display zones such as `Asia/Ho_Chi_Minh` belong to the business/UI layer, not stored inside the timestamp.
- **`date` → `LocalDate`:** calendar dates carry no timezone. When a date forms part of a partition key, all writers and readers must agree on the date-calculation rule.
- **`null`:** use `row.isNull(column)` for nullable columns, especially with primitive-returning getters. Never silently turn missing data into 0.
- **Column names:** `row.getX("name")` must match the column name or alias **selected** in `SELECT`, not necessarily a camelCase Java field name.
- **Do not leak `Row` outward:** `Row` is coupled to driver buffers and metadata, not a stable API DTO. Convert to clean Java objects at the repository/query layer.

Example with aliases:

```sql
SELECT activity_id AS id,
       occurred_at AS happened_time,
       amount
FROM learning.activity_by_account_day
WHERE account_id = 11111111-1111-1111-1111-111111111111
  AND activity_day = '2026-11-25'
LIMIT 10;
```

When the query defines aliases `id` and `happened_time`, the mapper must call `row.getUuid("id")` and `row.getInstant("happened_time")`; do not keep accessing original column names when the result exposes only the new aliases.

### Should Mapping Errors Return Empty Results?

No. If a column is missing, a type mismatches, or the schema drifted unexpectedly, catching every exception and returning `List.of()` makes the API look like “no data.” It hides deployment bugs.

Distinguish clearly:

- **No rows:** valid empty result.
- **Row exists with nullable value:** mapper applies the null contract.
- **Schema/codec/conversion error:** log with query fingerprint, table/column names, and trace context, without logging sensitive data.
- **Cassandra timeout/unavailable:** return an error or fallback per business contract; never pretend the database is empty.

## 11. Extracting Conditional Results: Distinguishing Reads from LWT

A `ResultSet` is not always from a regular `SELECT`. Cassandra supports **lightweight transactions (LWT)** for `INSERT ... IF NOT EXISTS` or `UPDATE ... IF ...`. Conditional statement results typically include the `[applied]` status column.

CQL example:

```sql
CREATE TABLE IF NOT EXISTS learning.request_by_id (
    request_id uuid PRIMARY KEY,
    state text
);

INSERT INTO learning.request_by_id (request_id, state)
VALUES (
    55555555-5555-5555-5555-555555555555,
    'RECEIVED'
) IF NOT EXISTS;
```

With Java Driver 4.x, for example:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement once = session.prepare(
    "INSERT INTO learning.request_by_id " +
    "(request_id, state) VALUES (?, ?) IF NOT EXISTS"
);

Row row = session.execute(
    once.bind(requestId, "RECEIVED")
).one();

boolean applied = row != null && row.getBoolean("[applied]");
```

Do not reuse a `SELECT` `RowMapper<ActivityView>` for LWT results: columns and semantics differ. If processing conditional result sets, create a dedicated extractor, and **never infer success just from the absence of an exception**; check `[applied]`. LWTs carry extra coordination/latency overhead and distinct semantics compared to normal writes.

**Note:** After a write timeout, the outcome remains uncertain to the client; retries require stable IDs and an appropriate idempotency policy. `ResultSetExtractor` cannot resolve uncertain mutation outcomes when the coordinator times out.

## 12. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Wrongly imported JDBC `RowMapper` | `org.springframework.jdbc.core.RowMapper` uses `java.sql.ResultSet`. | Import `org.springframework.data.cassandra.core.cql.RowMapper` and `com.datastax...Row`. |
| Mapper reports column not found | `SELECT` omits column, alias renamed it, or schema drift. | Match getters against selected columns/aliases; avoid `SELECT *` when DTOs need stability. |
| `amount` unexpectedly becomes 0 | Code defaults `null` without a contract. | Use `isNull`; remember missing amount differs from 0. |
| Summed money is off by a few digits | Converted `decimal` to `double` and added approximately. | Use `BigDecimal`, explicit scale/rounding rules, and tests. |
| Mapper is fine yet API is slow | Large partitions, tombstones, multi-partition queries, or high CL. | Inspect query, partition key, page size/`LIMIT`, latency, and metrics. |
| Extractor returns incomplete totals | Query capped by `LIMIT` or only processed one page. | Document summary scope or use a summary table; test across pages. |
| Memory spikes sharply | `query(..., RowMapper)` returns a huge list, or extractor calls `all()`. | Bound results; paginate; avoid scanning/loading all rows into RAM. |
| `NoSuchBeanDefinitionException` for `CqlTemplate` | Bean not registered or config not scanned. | Declare bean from managed `CqlSession`; inspect Spring context. |
| Empty results despite existing data | Wrong keyspace, partition key, DC, bound value, or date/time type. | Verify schema, both partition key components, `LocalDate` type, and local DC. |
| `ReadTimeout`, `Unavailable` | Insufficient valid responses for CL or slow node/replica. | Check cluster health, RF/CL, retries, and load; don't just tweak the mapper. |
| Parameterized query fails or is unsafe | Concatenated user input strings into CQL. | Use prepared/bound statements, validate inputs, avoid raw CQL concatenation. |
| LWT not applied yet no exception | `IF NOT EXISTS`/`IF` condition was false. | Read `[applied]` and handle conflicts per business rules. |

### An Isolation Workflow

1. **Verify CQL:** do the same statement and bind values return rows in `cqlsh` or the Java Driver?
2. **Verify routing:** does the query provide the full partition key, right keyspace/DC, and right bind types?
3. **Verify mapper:** are all columns/aliases present, and do getters use the right types and null contract?
4. **Verify limits:** are `LIMIT`, page size, and paging state returning fewer rows than business logic expects?
5. **Verify load:** measure per-query latency and node/replica health; optimize schema if partitions grow too large.
6. **Verify semantics:** for LWT, inspect `[applied]`; on write timeouts, never assume the mutation did not occur.

## 13. Comprehensive Practice Exercises

Use `learning.activity_by_account_day` and the three sample rows from Section 3.

### Exercise 1 — RowMapper Returning a DTO List

Write `ActivityRowMapper` using `getUuid`, `getInstant`, `getString`, and `getBigDecimal`. Use `CqlTemplate.query(...)` to fetch activities by account/day.

Expected outcome:

- List has **3 DTOs**, ordered by `occurred_at DESC`.
- `activityType` values are `PURCHASE`, `LOGIN`, `PURCHASE`.
- The `LOGIN` activity has `amount == null`; do not fill in 0 unless required by the API.

### Exercise 2 — ResultSetExtractor Returning a Summary

Use `ActivitySummaryExtractor` to count and summarize the three rows.

Expected outcome:

- `activityCount = 3`.
- `totalPurchaseAmount` compares numerically equal to `175000.00` via `BigDecimal.compareTo(...) == 0` (independent of scale).
- `missingAmounts = 1`.
- `countByType` contains `PURCHASE = 2` and `LOGIN = 1`.

Try changing `LIMIT 100` to `LIMIT 2`: the summary reflects **only the two returned rows**, not the entire partition. This demonstrates why aggregation scope must be explicitly defined.

### Exercise 3 — Prepared Statements and Paging

Replace hardcoded UUID/date literals with a `PreparedStatement` and `bind(accountId, day)`. Insert roughly 60 sample rows with distinct IDs in the same partition, setting `pageSize = 20` and `LIMIT 100`.

Verify:

1. Iterating completely still fetches subsequent pages as needed.
2. `pageSize = 20` does not cap the entire query at 20 rows.
3. If an API should return strictly 20 rows per page, it needs a dedicated paging contract rather than accidentally returning 60 rows.
4. A query with `LIMIT 100` cannot prove total activities exceed 100.

### Exercise 4 — Picking the Right API

For each requirement, choose the right tool:

| Requirement | Sensible Choice |
| --- | --- |
| Return 20 newest activities to UI | `RowMapper` + `CqlTemplate`, or matching projection/repository |
| Return summary from up to 100 recent activities | `ResultSetExtractor` + documented bound |
| Return total revenue across millions of activities | Dedicated summary table/pipeline, **never** full-scan with an extractor |
| Create record only if absent | Conditional LWT, checking `[applied]` |
| Update entity with clear mapping and lifecycle | `CassandraTemplate`/repository matching schema and business rules |

## 14. Pre-Production Checklist

- [ ] Distinguished `RowMapper` vs. `ResultSetExtractor` according to desired result shape.
- [ ] Imported the right Spring Data Cassandra interfaces and Java Driver `Row`/`ResultSet` types.
- [ ] Selected only columns needed by the DTO in `SELECT`; mapper never reads missing columns or aliases.
- [ ] Bound values via prepared/bound statements; avoided concatenating user input into CQL.
- [ ] Provided full partition key; queries match clustering order and query-driven table design.
- [ ] Handled nullable fields properly; used `BigDecimal` for `decimal` and `Instant` for `timestamp` where appropriate.
- [ ] Configured result limits, page size, and paging contracts; avoided accidentally materializing huge datasets.
- [ ] Defined explicit summary scope; never treated `LIMIT` results as totals across all data.
- [ ] Avoided using `CqlTemplate` to mask schema errors, replica timeouts, or oversized partitions.
- [ ] Distinguished empty results, mapping errors, timeouts/unavailability, and unapplied conditional writes.
- [ ] Ensured repositories/templates and direct CQL do not accidentally use different keyspaces, CLs, or converters than intended.
- [ ] Written Cassandra integration tests covering `null` values, multi-page reads, and controlled larger datasets.
- [ ] Measured latency, bytes transferred, and memory usage; considered summary tables for reporting workloads.

**Conclusion:** `RowMapper` fits when converting **each CQL row into a DTO**, whereas `ResultSetExtractor` fits when converting **a result set into an aggregated value or custom structure**. Either way, Spring Data Cassandra query quality still starts with **partition keys, query-driven table design, consistency levels, paging, and performance controls**. Extracting results with accurate business semantics matters far more than merely turning a `ResultSet` into Java objects.
