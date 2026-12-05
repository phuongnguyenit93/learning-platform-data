# CqlTemplate and the CqlOperations Interface

When building applications that access **Apache Cassandra with Spring Data Cassandra**, not every data operation needs to map to an entity. Sometimes you only want to read a few columns, run CQL optimized by partition key, process `Row` directly, or execute a conditional statement. **`CqlTemplate`** addresses these needs with Spring Data's CQL-level API; **`CqlOperations`** is the interface defining the operations the template provides.

This is a lower layer than `CassandraTemplate`. You still benefit from `CqlSession` management, callback APIs, and exception translation into Spring's `DataAccessException` hierarchy, but **you must write CQL yourself and decide how to turn CQL rows into Java objects**. Annotations such as `@Table`, `@PrimaryKey`, or custom entity converters are not automatically applied to a hand-written `RowMapper`.

This lesson uses the scenario of **reading and updating a student's course enrollments**. From there we practice `CqlOperations.query(...)`, `queryForObject(...)`, `queryForRows(...)`, `execute(...)`, parameter binding, callbacks, and controlling paging, consistency, and performance limits in a distributed data system.

## 1. Distinguishing Four Easily Confused Components

In a Spring Data Cassandra project, these APIs are related but not fully equivalent:

| Component | Purpose | Abstraction Level |
| --- | --- | --- |
| `CassandraRepository` | CRUD and query methods for mapped entities | High |
| `CassandraTemplate` / `CassandraOperations` | Entity operations using mapping metadata, Query/Update API | High–medium |
| **`CqlTemplate` / `CqlOperations`** | Direct CQL execution, parameter binding, reading via callbacks and `RowMapper` | Medium–low |
| Java Driver `CqlSession` | Direct driver access, manually managing statements, results, and options | Low |

```mermaid
flowchart TD
    A["Application service / DAO"] --> R["CassandraRepository"]
    A --> CT["CassandraTemplate"]
    A --> CQ["CqlOperations"]
    A --> JS["Direct CqlSession"]
    R --> CT
    CT --> MD["Spring Data entity mapping"]
    CQ --> RM["CQL + RowMapper / ResultSetExtractor"]
    MD --> DR["Java Driver / CqlSession"]
    RM --> DR
    JS --> DR
    DR --> DB["Apache Cassandra cluster"]
```

`CassandraTemplate` is usually appropriate when saving/reading `Course`, `Enrollment`, or an entity with a composite primary key. `CqlTemplate` fits when a query returns a small **projection**, when code needs direct control over CQL, or when processing `Row` data without defining a full entity.

**`CqlOperations` is an interface, not an implementation class.** An application can inject `CqlOperations` to decouple from the concrete class, while a `CqlTemplate` bean implements those methods. This also makes it easy to swap in a stub/mock in unit tests.

### CqlTemplate Does Not Replace Query-Driven Table Design

Regardless of which API is called, Cassandra still enforces CQL rules: partition keys locate partitions, clustering keys determine row order within a partition, secondary indexes have limitations, and `ALLOW FILTERING` is not a default solution for queries lacking an access path.

`CqlTemplate` **does not automatically create partition keys, indexes, JOINs, offset pagination, or multi-table ACID transactions**. API choice is a Java-layer decision; how distributed data is stored and queried must still be designed in CQL.

## 2. Running Example: Course Enrollments by Student

The API needs to serve:

```text
GET /tenants/{tenantId}/students/{studentId}/enrollments
```

Data is ordered from newest enrollment to oldest. A course can have many students, but here we choose the read direction of **courses for a given student within a tenant**.

Assume the `learning` keyspace is already deployed:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student (
    tenant_id uuid,
    student_id uuid,
    enrolled_at timestamp,
    course_id uuid,
    enrollment_status text,
    teacher_note text,
    PRIMARY KEY ((tenant_id, student_id), enrolled_at, course_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, course_id ASC);
```

Meaning of each part:

- **`(tenant_id, student_id)`** is the composite partition key. Reading a student's enrollment list requires knowing both values.
- **`enrolled_at`** is a descending clustering column; no cluster-wide post-read sorting is needed.
- **`course_id`** is the next clustering column, distinguishing enrollments sharing the same timestamp.
- **`enrollment_status`** and **`teacher_note`** are regular columns, which may lack live values.

CQL matching the API:

```sql
SELECT enrolled_at, course_id, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?
LIMIT ?;
```

The query specifies the full partition key, caps the maximum row count, and selects only the columns needed in the response. The `?` markers are **bind variables**, not slots for concatenating HTTP input into CQL strings.

If an API needs “all students of a course,” you must consider a different table designed with partition key `(tenant_id, course_id)`. Do not switch from `CqlTemplate` to `CassandraTemplate` expecting the same table to answer a new query direction.

## 3. Bringing CqlTemplate into a Spring Boot Application

### 3.1. CqlSession and CqlOperations Beans

When using Spring Boot with the Spring Data Cassandra starter, the framework typically configures `CqlSession` from properties like contact points, local datacenter, and keyspace. If the application does not already have a suitable `CqlOperations` bean, you can declare one explicitly:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.cql.CqlOperations;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

@Configuration(proxyBeanMethods = false)
public class CqlAccessConfiguration {

    @Bean
    public CqlOperations cqlOperations(CqlSession session) {
        return new CqlTemplate(session);
    }
}
```

The `new CqlTemplate(session)` constructor takes an existing `CqlSession`. **Never create a new session per repository call**: the Java Driver session manages connections and metadata, carries significant initialization cost, and must be managed for the application lifecycle.

If the Spring context **already** provides a `CqlTemplate` or `CqlOperations` bean, do not add a duplicate bean. Check your Spring Boot/Spring Data configuration and version before declaring one. In multi-cluster applications, select the right session and bean using explicit qualifiers/configuration.

Local configuration example:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: learning
    schema-action: none
```

The name `datacenter1` is only an example for a matching local cluster; real environments must use the datacenter name advertised by Cassandra. `schema-action: none` means the schema must be created via CQL migrations/bootstrapping before the application relies on it.

### 3.2. Injecting the Interface into a DAO

```java
import org.springframework.data.cassandra.core.cql.CqlOperations;
import org.springframework.stereotype.Repository;

@Repository
public class EnrollmentCqlDao {
    private final CqlOperations cql;

    public EnrollmentCqlDao(CqlOperations cql) {
        this.cql = cql;
    }

    // Data access methods are added in later sections.
}
```

The strength of the `CqlOperations` interface is that the DAO depends only on a CQL operations contract. In integration tests, use the real implementation; when unit-testing business validation, swap the dependency with a fake/mock.

Not all queries belong in one DAO. Group methods by **table/access path and data responsibility**, keeping HTTP logic, authorization checks, and orchestration in services.

## 4. Querying Multiple Rows with query and RowMapper

`RowMapper<T>` is a callback converting a `com.datastax.oss.driver.api.core.cql.Row` into a Java object of type `T`. It does not require `@Table` or a full entity.

Define a DTO containing only the three API fields:

```java
import java.time.Instant;
import java.util.UUID;

public record EnrollmentSummary(
        UUID courseId,
        Instant enrolledAt,
        String status) {
}
```

`CqlOperations.query(String, RowMapper<T>, Object... args)` prepares and binds the query, then invokes the mapper for each result row.

Example of a complete read DAO:

```java
import java.util.List;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.CqlOperations;
import org.springframework.data.cassandra.core.cql.RowMapper;
import org.springframework.stereotype.Repository;

@Repository
public class EnrollmentReadDao {

    private static final String RECENT_CQL = """
        SELECT course_id, enrolled_at, enrollment_status
        FROM learning.enrollments_by_student
        WHERE tenant_id = ? AND student_id = ?
        LIMIT ?
        """;

    private static final RowMapper<EnrollmentSummary> SUMMARY_MAPPER =
        (row, rowNum) -> new EnrollmentSummary(
            row.getUuid("course_id"),
            row.getInstant("enrolled_at"),
            row.getString("enrollment_status")
        );

    private final CqlOperations cql;

    public EnrollmentReadDao(CqlOperations cql) {
        this.cql = cql;
    }

    public List<EnrollmentSummary> findRecent(
            UUID tenantId, UUID studentId, int limit) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(studentId, "studentId");

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                "limit must be between 1 and 100");
        }

        return cql.query(
            RECENT_CQL, SUMMARY_MAPPER, tenantId, studentId, limit);
    }
}
```

Explanation:

1. **The CQL string stays fixed.** Parameters arriving from HTTP only enter bind variables.
2. **Full partition key** lets the query locate the student's data.
3. **`LIMIT` controls total row count**, not page number or an OFFSET value.
4. **`RowMapper` reads by column name.** In this example, `row.getInstant("enrolled_at")` matches CQL `timestamp` and Java Driver 4.x.
5. `query` returns a `List<EnrollmentSummary>` and does not automatically turn `EnrollmentSummary` into a Spring Data entity.
6. `RowMapper` should be stateless and reusable. The `rowNum` parameter is the row index **within the result currently being mapped**, not a clustering key or cluster-wide row position.

### Handling NULL When Reading

If `enrollment_status` is CQL NULL, `getString("enrollment_status")` returns `null`. When a field represents missing state, the DTO can keep `String status` nullable or use an explicit domain state.

For primitive getters such as `row.getInt(...)` or `row.getBoolean(...)`, the Java Driver may return default primitive values on CQL NULL. If business logic must distinguish `NULL` from `0`/`false`, use `row.isNull("column")` or boxed object getters.

**A hand-written RowMapper does not automatically run custom conversions registered via `CassandraCustomConversions`.** If an entity uses value objects, convert them inside the mapper or choose `CassandraTemplate` when automatic entity mapping is desired.

## 5. Reading Exactly One Row or One Value

`CqlOperations` provides `queryForObject` variants suited when a query is expected to return **exactly one row**.

### 5.1. Reading a Scalar Value

When the **full primary key** of an enrollment is known, you can read the exact row's status:

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlOperations;

public class EnrollmentStatusLookup {

    private final CqlOperations cql;

    public EnrollmentStatusLookup(CqlOperations cql) {
        this.cql = cql;
    }

    public String findRequiredStatus(
            UUID tenantId, UUID studentId,
            Instant enrolledAt, UUID courseId) {

        return cql.queryForObject("""
            SELECT enrollment_status
            FROM learning.enrollments_by_student
            WHERE tenant_id = ? AND student_id = ?
              AND enrolled_at = ? AND course_id = ?
            """,
            String.class,
            tenantId, studentId, enrolledAt, courseId);
    }
}
```

In modern Spring Data Cassandra versions, the `queryForObject(cql, String.class, args...)` variant expects **one row, one column**:

- If there is exactly one row and the value is non-NULL, returns `String`.
- If there is exactly one row but the read column is CQL NULL, the result may be Java `null`.
- If the query returns **0 rows or more than 1 row**, this API can throw `IncorrectResultSizeDataAccessException`.
- If the query returns more than one column when a scalar is requested, it likewise violates the contract.

Therefore, **do not use `queryForObject` like an optional `findById`** if “no row found” is normal. For that case, use `query` returning a list and check its size, or choose an appropriate repository `findById` API.

### 5.2. Reading One Row into a DTO

If you want a multi-field DTO, use the overload taking a `RowMapper`:

```java
EnrollmentSummary one = cql.queryForObject(
    """
    SELECT course_id, enrolled_at, enrollment_status
    FROM learning.enrollments_by_student
    WHERE tenant_id = ? AND student_id = ?
      AND enrolled_at = ? AND course_id = ?
    """,
    (row, rowNum) -> new EnrollmentSummary(
        row.getUuid("course_id"),
        row.getInstant("enrolled_at"),
        row.getString("enrollment_status")),
    tenantId, studentId, enrolledAt, courseId);
```

This is a **method-body snippet** assuming `cql`, `tenantId`, `studentId`, `enrolledAt`, and `courseId` are already in scope. Behavior when zero or multiple rows are returned mirrors other `queryForObject` overloads.

### 5.3. Do Not Use COUNT Across an Entire Table for Cheap Row Counts

`queryForObject("SELECT COUNT(*) ...", Long.class, args...)` can be valid when the CQL uses a suitable partition key. However, Cassandra's `COUNT(*)` is not a free metadata count: on large datasets, it can scan many rows and generate substantial load.

If an API frequently needs counts, consider a dedicated counter table/projection, or bound the counted range and query frequency. Do not use `COUNT(*)` on large tables to emulate SQL-style pagination.

## 6. queryForRows and queryForList: Fetching Data Without Entities

Besides `RowMapper` callbacks, `CqlOperations` lets you return data closer to CQL format.

### 6.1. queryForRows

`queryForRows(String cql, Object... args)` returns an `Iterable<Row>`. When logic needs direct Java Driver column access:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.Row;

public List<UUID> findCourseIds(
        UUID tenantId, UUID studentId) {

    Iterable<Row> rows = cql.queryForRows(
        """
        SELECT course_id
        FROM learning.enrollments_by_student
        WHERE tenant_id = ? AND student_id = ?
        LIMIT 50
        """,
        tenantId, studentId);

    List<UUID> ids = new ArrayList<>();
    for (Row row : rows) {
        ids.add(row.getUuid("course_id"));
    }
    return ids;
}
```

This snippet sits **inside a class with field `CqlOperations cql`**. Do not collect an unbounded `Iterable<Row>` into a massive `List`. Iterating `ResultSet`/`Iterable<Row>` can trigger the driver to fetch additional pages in the background; **do not mistake `Iterable` for reading only a single page**.

### 6.2. queryForList

`CqlOperations.queryForList(...)` can return a list representing rows as `Map<String,Object>` according to the version's supported APIs. It is useful for data inspection tools or ad hoc queries with dynamic shapes.

Drawbacks include:

- Column names are accessed by string, less type-safe than DTOs/records.
- Requires manual casting and null checks.
- Returning unnecessary columns inflates payloads.
- Should not be overused to avoid defining clear data contracts.

When an endpoint already has a fixed contract, **`RowMapper<EnrollmentSummary>` is far easier to maintain**.

## 7. CqlOperations Callbacks

To process CQL results directly without writing loops in every DAO, `CqlTemplate` offers several callbacks:

| Callback | Purpose | Scenario |
| --- | --- | --- |
| `RowMapper<T>` | Creates one object from each `Row` | List-based DTOs/projections |
| `RowCallbackHandler` | Processes each `Row` without requiring the API to return an object list | Small aggregations, per-row processing |
| `ResultSetExtractor<T>` | Reads the entire `ResultSet` as the app chooses and returns one result | Aggregation, building custom structures |
| `PreparedStatementBinder` | Customizes binding parameters to a prepared statement | Special bind types or statement options |
| `PreparedStatementCreator` | Customizes preparing the statement | Statements needing control over preparation |
| `SessionCallback<T>` | Runs logic directly on the session within template scope | Special driver interactions |

### 7.1. RowCallbackHandler

Example processing statuses of up to 20 enrollments:

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.cassandra.core.cql.RowCallbackHandler;

// Snippet inside a DAO with field cql and two input UUIDs:
List<String> statuses = new ArrayList<>();

cql.query(
    """
    SELECT enrollment_status
    FROM learning.enrollments_by_student
    WHERE tenant_id = ? AND student_id = ?
    LIMIT 20
    """,
    (RowCallbackHandler) row ->
        statuses.add(row.getString("enrollment_status")),
    tenantId, studentId);
```

The callback processes each row; it **does not guarantee lower load if the CQL query still scans millions of results**. Always apply appropriate bounds or build true pagination APIs.

### 7.2. ResultSetExtractor

An extractor can return an aggregate structure other than `List`. Illustrative example counting `ACTIVE` rows among **at most 50 selected rows**:

```java
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.data.cassandra.core.cql.ResultSetExtractor;

// Snippet inside a DAO with field cql and two UUIDs:
Integer activeAmongFirst50 = cql.query(
    """
    SELECT enrollment_status
    FROM learning.enrollments_by_student
    WHERE tenant_id = ? AND student_id = ?
    LIMIT 50
    """,
    (ResultSetExtractor<Integer>) resultSet -> {
        int active = 0;
        for (Row row : resultSet) {
            if ("ACTIVE".equals(row.getString("enrollment_status"))) {
                active++;
            }
        }
        return active;
    },
    tenantId, studentId);
```

This is the count of ACTIVE rows **within the 50 returned rows**, not the student's total ACTIVE enrollments. An API providing full totals needs a suitable data/read-path design rather than repeated `COUNT`s or unbounded scans.

**Note:** `RowCallbackHandler`, `ResultSetExtractor`, and `RowMapper` are distinct interfaces; pick the right overload and callback type. A lambda can become ambiguous if the compiler sees multiple overloads taking functional interfaces, so declare a typed callback variable or cast explicitly as shown above.

## 8. Writing Data with execute

`CqlOperations.execute(...)` can run CQL `INSERT`, `UPDATE`, `DELETE`, or DDL. Overloads accepting `Object... args` use prepared statements and bind values in order.

### 8.1. INSERT

```java
import java.time.Instant;
import java.util.UUID;

public void insertEnrollment(
        UUID tenantId, UUID studentId, UUID courseId,
        Instant enrolledAt, String status) {

    cql.execute(
        """
        INSERT INTO learning.enrollments_by_student
            (tenant_id, student_id, enrolled_at, course_id,
             enrollment_status)
        VALUES (?, ?, ?, ?, ?)
        """,
        tenantId, studentId, enrolledAt, courseId, status);
}
```

This is a body snippet inside a class holding `CqlOperations cql`. Cassandra `INSERT` typically behaves as an **upsert**: writing to an existing primary key can update the specified columns. It does not fail by default if the key already exists.

If you need “create only if absent,” consider `IF NOT EXISTS` (LWT) with its corresponding cost and consistency implications.

### 8.2. UPDATE Only Changed Columns

```java
public void changeStatus(
        UUID tenantId, UUID studentId,
        Instant enrolledAt, UUID courseId,
        String nextStatus) {

    cql.execute(
        """
        UPDATE learning.enrollments_by_student
        SET enrollment_status = ?
        WHERE tenant_id = ? AND student_id = ?
          AND enrolled_at = ? AND course_id = ?
        """,
        nextStatus, tenantId, studentId, enrolledAt, courseId);
}
```

The `UPDATE` targets the **full primary key** and leaves `teacher_note` untouched. When modifying a single field of a row, this form is often easier to control than constructing a partially populated entity and calling `save()`, which might write unintended NULLs.

Note, however, that a regular Cassandra `UPDATE` can also **create a new row** if the key did not exist. Command success is not proof that an enrollment already existed beforehand.

### 8.3. DELETE

```java
public void deleteEnrollment(
        UUID tenantId, UUID studentId,
        Instant enrolledAt, UUID courseId) {

    cql.execute(
        """
        DELETE FROM learning.enrollments_by_student
        WHERE tenant_id = ? AND student_id = ?
          AND enrolled_at = ? AND course_id = ?
        """,
        tenantId, studentId, enrolledAt, courseId);
}
```

Deleting a row creates a tombstone under Cassandra's storage model. Never issue a `DELETE` missing the clustering key if the goal is deleting a single enrollment, because a statement with only the partition key can delete **the entire partition**.

### 8.4. What Does the Boolean from execute Tell Us?

`CqlOperations.execute(...)` returns a **`boolean` indicating the statement's `applied` status**, not a JDBC-style `int` affected-row count.

For regular writes (without `IF`), `true` does not prove an existing row was updated, that strictly one row changed, or that any other projections are synchronized.

For conditional statements with `IF`, `applied` carries direct meaning: whether the condition held so the mutation was applied.

Example transitioning status from ACTIVE to CANCELLED only when the current state matches:

```java
public boolean cancelIfActive(
        UUID tenantId, UUID studentId,
        Instant enrolledAt, UUID courseId) {

    return cql.execute(
        """
        UPDATE learning.enrollments_by_student
        SET enrollment_status = ?
        WHERE tenant_id = ? AND student_id = ?
          AND enrolled_at = ? AND course_id = ?
        IF enrollment_status = ?
        """,
        "CANCELLED",
        tenantId, studentId, enrolledAt, courseId,
        "ACTIVE");
}
```

LWTs have different coordination and cost than regular writes; do not add them merely for “peace of mind” when the API does not need compare-and-set. If a timeout occurs, you still need a business-appropriate retry/verification strategy.

## 9. Statement, PreparedStatement, and Safe Binding

### 9.1. When Does CqlTemplate Use Prepared Statements?

Per Spring Data Cassandra documentation, overloads **taking `Object... args`** such as `query(cql, mapper, args...)` or `execute(cql, args...)` use the prepared-statement/binding mechanism. An overload taking only a static CQL string may execute directly as an unbound statement.

Therefore, prefer:

```java
cql.query(
    "SELECT course_id FROM learning.enrollments_by_student " +
    "WHERE tenant_id = ? AND student_id = ? LIMIT 10",
    (row, n) -> row.getUuid("course_id"),
    tenantId, studentId);
```

Over:

```java
// DO NOT DO THIS: concatenating user values into CQL.
String unsafeCql =
    "SELECT course_id FROM learning.enrollments_by_student " +
    "WHERE tenant_id = " + tenantId +
    " AND student_id = " + studentId;
```

Even when the current example uses validated UUIDs, keeping the binding rule prevents formatting bugs, quoting issues, and injection when code is later reused with strings or other inputs.

### 9.2. Binding Values vs. Binding Table/Column Names

Prepared statements bind **CQL values**, not arbitrary identifiers such as keyspace, table, or column names. If an application genuinely needs to pick a table by environment/tenant, maintain a tightly controlled allowlist of identifiers and validate strictly; **never put table names from requests directly into CQL**.

In multi-tenant designs, prefer putting `tenant_id` into the partition key where appropriate and enforcing separate authorization checks, rather than letting clients pick keyspaces or table names.

### 9.3. Statement-Level Options

Besides CQL string overloads, `CqlOperations` accepts Java Driver `Statement<?>` objects. This helps when you need page size, execution profiles, or specific attributes:

```java
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public List<UUID> readFewIds(
        UUID tenantId, UUID studentId) {

    SimpleStatement statement = SimpleStatement.newInstance(
        """
        SELECT course_id
        FROM learning.enrollments_by_student
        WHERE tenant_id = ? AND student_id = ?
        LIMIT 50
        """,
        tenantId, studentId
    ).setPageSize(25);

    return cql.query(
        statement,
        (row, rowNum) -> row.getUuid("course_id"));
}
```

Note that `SimpleStatement.newInstance(...)` in this example builds a statement with driver-level bound values; that is a Java Driver mechanism, not an entity converter. When running a query repeatedly, consider deliberate prepared statements and execution profiles.

If applying custom consistency, timeouts, and retry policies, weigh **replication factor, datacenters, SLAs, and operation type**; do not randomly hardcode `LOCAL_ONE` or `LOCAL_QUORUM` just because a setter exists on the statement.

## 10. Paging: Avoiding Confusion Between LIMIT and Page Size

Cassandra data can span multiple pages. Distinguish:

| Concept | Meaning |
| --- | --- |
| `LIMIT 50` | Maximum number of rows returned by the entire query |
| `pageSize = 25` | Desired page size when the driver fetches data |
| **Paging state** | Continuation marker for the exact same query and bind parameters |
| `OFFSET 25` | Not an arbitrary pagination mechanism supported by Cassandra like some RDBMSs |

A critical point: **`CqlOperations.query(...)` returns a `List`**, and mapping may keep fetching multiple pages to build the result. Setting a small page size **does not** prevent the application from loading the entire result set if there is no CQL limit or if code consumes everything.

`CqlOperations.queryForRows(...)` returns `Iterable<Row>`, yet the iterator can also advance across pages. Do not assume `Iterable` means “only the first page.”

### 10.1. How Should an API Fetch the Next Page?

If a product requires “Load more” with `nextPageToken`:

1. Keep the CQL statement and bind parameters stable by partition key/clustering.
2. Choose a Java Driver paging-state API or suitable Spring Data paging abstraction.
3. Cap row counts and each page's size.
4. Preserve the exact CQL, bind values, authorization checks, and token context on subsequent requests.
5. Do not treat paging state as an arbitrary jumpable page number.
6. Handle or accept data changes between page fetches per the API contract.

`CqlTemplate` is convenient for CQL execution, yet **does not define an HTTP cursor contract for your application**. When an API requires exact per-page control and extracting paging state, use `CqlSession` and result-set APIs or a dedicated paging mechanism. Avoid fetching a huge `List` and slicing it to fake pagination.

### 10.2. Reading the Right Partition Can Still Be Slow

The partition key locates data, yet an oversized or hot partition can still cause latency. Evaluate bucketing, retention/TTL, clustering design, and query caps before trying to micro-optimize the Java mapper.

Runtime performance matters more than Java line count: measure p95/p99 latency, rows per page, partition sizes, timeouts, tombstones/compaction, and replica load.

## 11. Comparing CqlTemplate and CassandraTemplate

Suppose both APIs read the same student's enrollment list:

### CqlTemplate

```java
List<EnrollmentSummary> summaries = cql.query(
    """
    SELECT course_id, enrolled_at, enrollment_status
    FROM learning.enrollments_by_student
    WHERE tenant_id = ? AND student_id = ? LIMIT 20
    """,
    (row, n) -> new EnrollmentSummary(
        row.getUuid("course_id"),
        row.getInstant("enrolled_at"),
        row.getString("enrollment_status")),
    tenantId, studentId);
```

### CassandraTemplate

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

// Assumes EnrollmentByStudent is an entity mapped properly to the table/CQL.
Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
    .and(Criteria.where("student_id").is(studentId))
    .limit(20);

List<EnrollmentByStudent> entities =
    cassandraTemplate.select(query, EnrollmentByStudent.class);
```

The second snippet is an **in-method illustration** assuming `CassandraTemplate cassandraTemplate` and required inputs; the result is mapped entities, not a directly built DTO as with `RowMapper`.

| Criterion | CqlTemplate | CassandraTemplate |
| --- | --- | --- |
| Primary input | CQL string or `Statement<?>` | Entity, `Query`, `Update`, and mapping APIs |
| Typical output | Scalar, `List<T>` via mapper, `Row`, callback | Entities/objects mapped by Spring Data |
| Annotation mapping | Does not automatically use `@Table`/`@Column` in manual mappers | Uses entity mapping metadata |
| Custom conversions | Does not automatically invoke `CassandraCustomConversions` in `RowMapper` | Applied along the entity mapping path |
| CQL control | Explicit, written by the developer | Can use fluent queries and CQL-specific APIs |
| Best fit | CQL projections, custom queries, callbacks | Entity-oriented CRUD and data access |

**You do not need to pick only one API for an entire project.** You can use repositories for CRUD, `CassandraTemplate` for custom entity queries, and `CqlTemplate` for specialized CQL projections. What matters is avoiding uncontrolled duplication of binding and validation logic.

## 12. Exceptions: What CqlTemplate Helps With and What It Does Not

`CqlTemplate` catches driver exceptions where appropriate and **translates them into `org.springframework.dao.DataAccessException`**. This lets application code handle errors through Spring's data-access hierarchy instead of coupling tightly to Java Driver internals.

Examples of situations to handle:

| Scenario | Symptom | Reasonable Response |
| --- | --- | --- |
| Missing keyspace/table | CQL fails at prepare/execute | Check migrations and keyspace names; never create tables ad hoc per request |
| Invalid partition/clustering predicate | Query rejected by Cassandra or runs inefficiently | Fix table/query model instead of enabling `ALLOW FILTERING` |
| `queryForObject` returns 0 or many rows | `IncorrectResultSizeDataAccessException` | Choose the right method and clarify expected row count |
| Read/write timeout | Timeout-related data-access exception | Inspect cluster/driver metrics, timeout policy, and safe retries |
| Column/type mismatch | Driver mapping/getter error | Cross-check schema against column names, CQL types, and DTO |
| Network/availability | No available nodes or insufficient replicas | Monitor topology, consistency, and bounded retries |
| CQL NULL data | Getter returns null or primitive default | Use boxed wrappers/`isNull`, never conflate with valid values |

**The template does not retry infinitely, guarantee every exception is retryable, or turn a timeout into “write definitely failed.”** Cassandra may have applied a mutation even if the client never received acknowledgment. Retrying writes requires idempotency, stable keys, event ordering rules, and reconciliation.

### Do Not Swallow Exceptions to “Return an Empty List”

Business-incorrect example:

```java
try {
    return enrollmentReadDao.findRecent(tenantId, studentId, 20);
} catch (Exception ignored) {
    return List.of();  // Wrong: cluster errors look like missing data.
}
```

If the cluster is unavailable, the HTTP API should return an appropriate error or use a deliberately designed fallback; never turn data errors into “the student has not enrolled in any courses.”

## 13. CQL Consistent with the Distributed Model

The Java layer does not replace Cassandra's distributed properties:

### 13.1. Consistency

Levels such as `LOCAL_ONE` or `LOCAL_QUORUM` govern replica coordination per operation, depending on replication factor and datacenter layout. They do not turn writes across multiple denormalized tables into a single transaction.

If an enrollment is also written to `students_by_course`, a successful `cql.execute(...)` on `enrollments_by_student` **does not prove** the second table was updated. Design proper sync flows, retries, reconciliation, or event mechanisms.

### 13.2. Upsert and LWT

Regular `INSERT`/`UPDATE` statements write to an existing primary key or create the row. Only use `IF NOT EXISTS`/`IF...` when business rules truly need concurrency conditions; it costs more and does not replace multi-table transactions.

### 13.3. TTL, NULL, and Tombstones

Writing a regular column as CQL `NULL` has deletion semantics and typically creates a tombstone. To leave a column **unchanged** during a PATCH, include only columns actually being modified in `UPDATE` or use driver-supported `UNSET` bind values.

Apply TTLs when data has a clear lifecycle; do not add arbitrary TTLs solely to shrink partitions without accounting for historical reads, tombstones, and consistency.

### 13.4. Do Not Assume RDBMS-Style Transactions

A Java method:

```java
void updateTwoProjections() {
    cql.execute("INSERT INTO table_a ...", /* args */);
    cql.execute("INSERT INTO table_b ...", /* args */);
}
```

**does not provide ACID rollback across two tables**. The above is pseudo-code illustrating two statements, not complete CQL. Design independent projection update flows and recovery for partial failures.

## 14. Testing CqlOperations at the Right Level

### 14.1. Unit Tests

For a DAO injecting the `CqlOperations` interface, unit tests can mock the interface to verify:

- Does the CQL query contain the expected `WHERE` clause?
- Are bound parameters passed in the exact order `tenantId`, `studentId`, `limit`?
- Does validation reject `limit <= 0` or `limit > 100`?
- Does the DAO handle `DataAccessException` per policy or propagate it?

However, mocks do not prove the CQL is valid on a cluster or that CQL type mappings work. Never use unit tests as proof of runtime performance.

### 14.2. Integration Tests with Real Cassandra

An integration test should use **Testcontainers** or an isolated test cluster with schemas created via explicit CQL.

Suggested scenario:

1. Start a test Cassandra instance with the `learning` keyspace and `enrollments_by_student` table.
2. Seed two rows in the same partition with distinct `enrolled_at` timestamps.
3. Construct `CqlTemplate` from the test `CqlSession` and inject it into `EnrollmentReadDao`.
4. Call `findRecent(tenantId, studentId, 1)` and verify the newer course is returned.
5. Verify a different student/tenant cannot read the test partition's data.
6. Test `queryForObject` on an existing row and a missing row; confirm exception behavior matches the contract.
7. Test `execute` with `UPDATE ... IF enrollment_status = ?` for both matching and non-matching conditions.
8. Test `teacher_note` as NULL and non-null, checking `RowMapper`/getters.
9. Use dedicated test UUIDs and clean up only test-created data; never run `DELETE` on shared clusters.

Example assertion on the DAO once test Cassandra setup is in place:

```java
List<EnrollmentSummary> recent =
    enrollmentReadDao.findRecent(tenantId, studentId, 1);

assertThat(recent).hasSize(1);
assertThat(recent.get(0).courseId()).isEqualTo(newerCourseId);
```

This snippet assumes `enrollmentReadDao`, `tenantId`, `studentId`, and `newerCourseId` are declared in the test class. Schema creation and fixtures must be wired per project conventions. **Never run data-access tests against production.**

### 14.3. Paging and Performance Tests

A single-node Cassandra container is well suited for checking CQL, type mapping, and callbacks, yet **does not fully simulate replica failures or multi-node cluster consistency**. For RF, retry, and timeout verification, use an appropriate test environment/topology.

Seed more than one page of data to observe `ResultSet` fetching, measuring how many rows are processed when `query` returns `List` versus `queryForRows` returning `Iterable<Row>`, avoiding the false assumption that page size equals `LIMIT`.

## 15. Common Errors and How to Debug

| Symptom | Likely Cause | First Step |
| --- | --- | --- |
| Spring cannot inject `CqlOperations` | Bean missing or duplicate/wrong session configuration | Inspect bean graph and `@Configuration` |
| `Unknown keyspace` / `Unconfigured table` | Schema not migrated or wrong environment | Verify actual keyspace, DC, and schema |
| `RowMapper` reports invalid column name | `SELECT` omits column or alias differs | Compare CQL, result metadata, and getters |
| `getInt` returns 0 even when CQL lacks a value | Primitive getters cannot represent NULL | Check `row.isNull` or use boxed getters |
| `queryForObject` throws exception on missing row | Method expects strictly one row | Use `query`/repository Optional when rows may be absent |
| `execute` returns true yet row didn't “change” | Regular writes do not count affected rows | Check idempotency, keys, and CQL conditions |
| CQL filtering regular column is rejected | Table is not designed for that query | Redesign table per query; do not default to `ALLOW FILTERING` |
| Page size set yet API consumes lots of RAM | `query` materializes all rows or iterator consumes all pages | Use LIMIT, paging state/cursors, and bounded DTOs |
| Error binding custom object | `CqlTemplate` does not invoke entity converters as assumed | Convert to Java Driver-supported types or use entity mapping |
| Timeouts appear after deploy | Large/hot partitions, network, RF/consistency, node load | Inspect p95/p99 and driver/cluster metrics |
| Writing two tables yields inconsistent data | No cross-projection transaction | Implement retries, reconciliation, and source of truth |
| Error only on reactive endpoint | Calling blocking `CqlTemplate` on an event loop | Use appropriate reactive/async APIs |

Effective debugging flow: check **profile/session → keyspace/schema → CQL and partition key → bind types → callback/mapping → driver/cluster metrics**. Only tune timeouts after collecting measurements; raising timeouts cannot fix broken schemas or unbounded fan-out queries.

## 16. Reactive and Asynchronous Usage

`CqlTemplate` uses a **blocking** model. In reactive applications, never call blocking methods directly on an event loop hoping Reactor will magically make them non-blocking.

Spring Data Cassandra also provides variants such as:

- `AsyncCqlTemplate` for `CompletableFuture`-based asynchronous programming.
- `ReactiveCqlTemplate` for Reactive Streams/Project Reactor.

Your choice depends on application architecture and how `CqlSession`, mappers, backpressure, and paging are managed. Never freely mix `Mono`, blocking `query(...)`, and async driver calls inside one method without clear boundaries.

**Underlying CQL behavior remains identical regarding data design**: queries still require valid access paths, replica consistency, partition bounds, and application-level handling of multi-table writes.

## 17. Practice Exercise

Suppose Cassandra has the table:

```sql
CREATE TABLE learning.progress_by_student (
    tenant_id uuid,
    student_id uuid,
    course_id uuid,
    completed_lessons int,
    score_percent double,
    PRIMARY KEY ((tenant_id, student_id), course_id)
);
```

The application needs to fetch a student's progress and update completed lesson counts.

Answer:

1. When using `CqlOperations.query(...)`, why must both `tenant_id` and `student_id` be passed?
2. Write a `RowMapper` returning record `ProgressSummary(UUID courseId, Integer completedLessons, Double scorePercent)`. How do you handle an unset `completed_lessons` column?
3. When updating `completed_lessons = 0`, which key conditions must the CQL `UPDATE` include?
4. Does `cql.execute(updateCql, 0, tenantId, studentId, courseId)` returning `true` prove the row existed beforehand?
5. If a query only needs the first 50 records, do `LIMIT 50` and `pageSize=50` mean the same thing?
6. When a query returns zero rows, is `queryForObject` a good choice for a list-returning endpoint?
7. Why doesn't `@Table` on `Progress` make `CqlOperations.query(...)` return entities automatically?
8. If page-by-page reading with `nextPageToken` is needed, which Cassandra concept should replace `OFFSET`?
9. If updating two denormalized tables with two `cql.execute` calls, is there a multi-table transaction?
10. What must tests on real Cassandra verify that mocking `CqlOperations` cannot?

**Solution hints:** Query using the exact partition key `(tenant_id, student_id)`. For nullable numeric columns, use boxed wrappers and `row.isNull(...)` or object getters. A single-row `UPDATE` requires the full primary key including `course_id`. `execute` returns an applied flag rather than affected rows; `LIMIT` caps total rows while page size sizes each fetch round-trip. `queryForObject` suits cases expecting strictly one row. The API should use cursors/paging state, and two write statements share no cross-table ACID transaction. Integration tests must genuinely bind CQL and verify types and mappings.

## 18. Checklist for Production CqlTemplate Adoption

- [ ] Designed CQL around **partition keys and clustering columns**, not bypassing errors with `ALLOW FILTERING`.
- [ ] Configured a `CqlOperations`/`CqlTemplate` bean using a lifecycle-managed `CqlSession`.
- [ ] Bound all parameters; never concatenated user input into CQL.
- [ ] Selected the right API (`query`, `queryForObject`, `queryForRows`, or `execute`) for the result contract.
- [ ] Handled nullable columns, schema types, and Java Driver types properly in `RowMapper`.
- [ ] Avoided confusing `CqlTemplate` with `CassandraTemplate`'s entity mapping.
- [ ] Avoided interpreting `execute`'s boolean return as an updated row count.
- [ ] Configured appropriate `LIMIT`/page size/paging state; never materialized unbounded results.
- [ ] Handled timeouts and retries safely, never assuming a mutation was not applied on client timeout.
- [ ] Verified RF/datacenter/consistency settings and permissions in the deployment environment.
- [ ] Added integration tests against real Cassandra, covering NULL data, multi-row reads, and empty results.
- [ ] Avoided calling blocking `CqlTemplate` inside reactive non-blocking flows.
- [ ] Established metrics and alert thresholds for latency, timeouts, hot/large partitions, and tombstones.

## Remember

**`CqlTemplate` is Spring Data Cassandra's low-level CQL execution class, and `CqlOperations` is the API contract applications use to invoke those operations.** They eliminate boilerplate for preparing statements, binding parameters, handling `ResultSet`s, and translating exceptions, but do not automatically map entities using Spring Data metadata like `CassandraTemplate` does.

**`query` + `RowMapper` fits DTO lists**, `queryForObject` requires exact result cardinality, `queryForRows` exposes driver rows for direct processing, and `execute` runs mutations/DDL while returning an `applied` flag—**not an affected-row count**.

Ultimately, every query must still respect **partition keys, clustering, consistency, paging, and distributed Cassandra constraints**. Picking the right Java API is only part of the work; query-driven data modeling and operational planning determine system performance and correctness.

### References

- [Spring Data Cassandra — CQL Template API](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
- [Spring Data Cassandra — CqlOperations API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/cql/CqlOperations.html)
- [Spring Data Cassandra — CqlTemplate API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/cql/CqlTemplate.html)
- [Spring Data Cassandra — Prepared Statements](https://docs.spring.io/spring-data/cassandra/reference/cassandra/prepared-statements.html)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/)
