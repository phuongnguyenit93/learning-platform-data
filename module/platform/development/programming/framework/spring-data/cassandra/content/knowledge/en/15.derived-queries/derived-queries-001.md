# Generating CQL Conditions from Repository Method Names

**Spring Data Cassandra** lets you declare query methods on a `CassandraRepository` without writing a CQL statement for each method. For example, a method named `findByKey_TenantIdAndKey_StudentId(...)` can be parsed by Spring Data into search conditions based on **the entity's Java properties**.

This mechanism is called **derived queries** (*derived query* or *query derivation*). It reduces boilerplate in the data access layer, but it has an important boundary: **Spring Data generates the CQL conditions; Apache Cassandra is the system that decides whether those conditions are valid and have an efficient access path**.

You cannot rely on a method name like `findByStatus(...)` to turn the `status` column into a partition key. If the Cassandra table is not designed to be queried by status, the method might parse successfully in Spring Data, yet the actual CQL query will still be rejected by Cassandra or cause inappropriate load.

This lesson is part of the **Derived Queries** chapter in the **SPRING_DATA_CASSANDRA** module. We will progress from query-driven table design, composite primary key mapping, how Spring Data parses method names, and corresponding CQL examples, to paging, Cassandra's limitations, error handling, and testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **Java method names**, **entity properties**, and **CQL column names**.
2. Declare derived methods by **partition key** and **clustering columns** supported by Cassandra.
3. Recognize the role of keywords such as `findBy`, `And`, `GreaterThanEqual`, and `LessThan` without mistaking them for a full SQL query language.
4. Use the underscore `_` to express nested property paths of a composite key when needed.
5. Spot methods with valid names that produce CQL missing a partition key or filtering on an unsupported regular column.
6. Choose between **derived queries**, `@Query`, `CassandraTemplate`, and repository fragments based on requirements.
7. Verify queries with integration tests against a **real Cassandra instance**, rather than only checking whether the method name compiles.
8. Evaluate paging, result limits, consistency, and query performance in a distributed system.

## 2. How Does Query Derivation Work?

In Spring Data, a repository can declare:

```java
List<EnrollmentByStudent> findByKey_TenantIdAndKey_StudentId(
    UUID tenantId,
    UUID studentId
);
```

Spring Data parses the `findBy...` part into a **query tree**:

- `find`: this is a data lookup operation.
- `By`: begins the condition expression section.
- `Key_TenantId`: traverses the Java property path `key.tenantId`.
- `And`: combines two conditions.
- `Key_StudentId`: traverses the property path `key.studentId`.
- Method parameters are bound in order to the two conditions.

When mapping to CQL, Java paths must be resolved through the entity and primary key metadata:

```mermaid
flowchart TD
    A["Method: findByKey_TenantIdAndKey_StudentId"] --> B["Spring Data query parser"]
    B --> C["Java property paths: key.tenantId, key.studentId"]
    C --> D["Mapping metadata: tenant_id, student_id"]
    D --> E["CQL WHERE tenant_id = ? AND student_id = ?"]
    E --> F["Java Driver bind UUID parameters"]
    F --> G["Cassandra checks key conditions and executes"]
```

This is a **logical flow**, not necessarily the exact step-by-step sequence of class calls in every Spring Data version.

> **Core rule:** Spring Data understands the object model; Cassandra understands the partition and clustering model. A good derived query must fit **both**.

## 3. Query-Driven Table Design

Suppose a learning platform has the endpoint:

```text
GET /tenants/{tenantId}/students/{studentId}/enrollments
```

Requirement: retrieve the courses a student has enrolled in, ordered from newest to oldest.

We design the table around that read path. Assume keyspace `learning` has already been created:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student (
    tenant_id uuid,
    student_id uuid,
    enrolled_at timestamp,
    enrollment_id uuid,
    course_id uuid,
    status text,
    completed_lessons int,
    PRIMARY KEY ((tenant_id, student_id), enrolled_at, enrollment_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, enrollment_id ASC);
```

### 3.1. Primary Key Breakdown

| Component | Key/Column Type | Meaning |
| --- | --- | --- |
| `tenant_id` | Partition key component 1 | Scopes data by tenant |
| `student_id` | Partition key component 2 | Selects the specific student within the tenant |
| `enrolled_at` | Clustering column 1 | Orders rows by enrollment timestamp |
| `enrollment_id` | Clustering column 2 | Uniquely identifies rows when multiple events share the same timestamp |
| `course_id` | Regular column | The course the student enrolled in |
| `status` | Regular column | Enrollment status |
| `completed_lessons` | Regular column | Number of completed lessons |

**The actual partition key is the entire pair** `(tenant_id, student_id)`. A query with only `tenant_id` is not enough to identify a partition in this table, even though it is the first component of the composite partition key.

Example of a suitable CQL query:

```sql
SELECT enrolled_at, enrollment_id, course_id, status
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

Cassandra locates the partition from the two UUID values and then returns the rows in the clustering order defined on the table.

The following CQL statement is **not the read path the table was designed for**:

```sql
-- Wrong access pattern: missing student_id from the composite partition key.
SELECT *
FROM learning.enrollments_by_student
WHERE tenant_id = ?;
```

Nor does the following query automatically become efficient just because `status` is a field on the entity:

```sql
-- Cannot be assumed to be a valid/efficient query:
SELECT *
FROM learning.enrollments_by_student
WHERE status = ?;
```

Cassandra does not support arbitrary filtering on every regular column across all partitions like an RDBMS with an appropriate index system. The required approach is usually to **design an additional read-oriented table**, or to use a selective index mechanism appropriate for the version and workload after careful evaluation.

### 3.2. Clustering Order Is Not a Cluster-Wide ORDER BY

Within the same partition, `enrolled_at DESC` helps read recent enrollments first. That does **not** mean you can request `ORDER BY enrolled_at` across all partitions and expect Cassandra to merge/sort all data cheaply.

If the endpoint needs "the 20 latest enrollments for a student", the query should include the full partition key, leverage clustering order, and limit the results. This is a schema design decision before writing any derived method.

## 4. Mapping a Composite Primary Key in Spring Data Cassandra

A derived query is generated from **Java property names**, not directly from table column names. Therefore, clear mapping definitions are required.

### 4.1. The StudentEnrollmentKey Composite Key

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class StudentEnrollmentKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "student_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID studentId;

    @PrimaryKeyColumn(
        name = "enrolled_at",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED
    )
    private Instant enrolledAt;

    @PrimaryKeyColumn(
        name = "enrollment_id",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED
    )
    private UUID enrollmentId;

    protected StudentEnrollmentKey() { }

    public StudentEnrollmentKey(
            UUID tenantId,
            UUID studentId,
            Instant enrolledAt,
            UUID enrollmentId) {
        this.tenantId = tenantId;
        this.studentId = studentId;
        this.enrolledAt = enrolledAt;
        this.enrollmentId = enrollmentId;
    }

    public UUID getTenantId() { return tenantId; }
    public UUID getStudentId() { return studentId; }
    public Instant getEnrolledAt() { return enrolledAt; }
    public UUID getEnrollmentId() { return enrollmentId; }

    // Add setters/equals/hashCode per the entity mapping contract.
}
```

The `@PrimaryKeyColumn` annotation specifies the CQL column, ordinal, and partition/clustering role. The Java properties are `tenantId`, `studentId`, `enrolledAt`, and `enrollmentId`, differing from the underscore-separated CQL column names.

**Note:** when using a class as a repository ID, you must define stable `equals`/`hashCode` based on all key components, along with an appropriate instantiation mechanism for the mapper. The Java snippets are abbreviated to focus on query derivation.

### 4.2. The EnrollmentByStudent Entity

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("enrollments_by_student")
public class EnrollmentByStudent {

    @PrimaryKey
    private StudentEnrollmentKey key;

    @Column("course_id")
    private UUID courseId;

    @Column("status")
    private String status;

    @Column("completed_lessons")
    private Integer completedLessons;

    protected EnrollmentByStudent() { }

    public EnrollmentByStudent(
            StudentEnrollmentKey key,
            UUID courseId,
            String status,
            Integer completedLessons) {
        this.key = key;
        this.courseId = courseId;
        this.status = status;
        this.completedLessons = completedLessons;
    }

    public StudentEnrollmentKey getKey() { return key; }
    public UUID getCourseId() { return courseId; }
    public String getStatus() { return status; }
    public Integer getCompletedLessons() { return completedLessons; }

    // Add setters if required by the Spring Data version or entity design.
}
```

With `@PrimaryKey private StudentEnrollmentKey key`, the property path for a tenant ID value is **`key.tenantId`**, while the corresponding CQL column is **`tenant_id`**.

Use `Integer` instead of `int` for `completedLessons` because a regular column may not have a live value yet; `null` does not mean `0`.

### 4.3. Do Not Manually Convert Java Properties to CQL Column Names

A method named `findByTenant_id(...)` is not the recommended way to represent the `tenant_id` column. Query derivation works on **property paths**, while translation to `tenant_id` is handled by mapping metadata.

Method names must originate from `key.tenantId`, not from physical column names.

## 5. Creating Derived Repository Methods

Main repository:

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface EnrollmentRepository
        extends CassandraRepository<EnrollmentByStudent, StudentEnrollmentKey> {

    List<EnrollmentByStudent> findByKey_TenantIdAndKey_StudentId(
        UUID tenantId,
        UUID studentId
    );

    List<EnrollmentByStudent>
        findByKey_TenantIdAndKey_StudentIdAndKey_EnrolledAtGreaterThanEqual(
            UUID tenantId,
            UUID studentId,
            Instant fromTime
        );
}
```

Spring Data Commons supports explicitly separating nested property paths using `_` in method name expressions. In this example:

- `Key_TenantId` explicitly specifies the `key.tenantId` property.
- `Key_StudentId` explicitly specifies the `key.studentId` property.
- `Key_EnrolledAtGreaterThanEqual` expresses a range condition on `key.enrolledAt`.
- The `And` part combines the conditions.

**Do not add arbitrary underscores** in Java property names; this character serves as a property path delimiter according to parser rules. If your project's entity names the key field something other than `key`, you must adjust the method name accordingly.

### 5.1. Method Using Only the Partition Key

The method:

```java
List<EnrollmentByStudent> findByKey_TenantIdAndKey_StudentId(
    UUID tenantId, UUID studentId);
```

corresponds semantically to:

```sql
SELECT *
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

Cassandra reads only that student's partition. Because `enrolled_at` is defined in descending order in the schema, rows are normally returned in clustering order.

**Note:** The illustrative CQL is written with the fully qualified table name `learning.enrollments_by_student`. Queries generated by a repository normally use the default keyspace or the entity's mapping. The two statements do not have to match character-for-character in whitespace or bind order; what matters is the **key conditions, data types, and query semantics**.

### 5.2. Method Adding a Condition on a Clustering Column

The method:

```java
List<EnrollmentByStudent>
findByKey_TenantIdAndKey_StudentIdAndKey_EnrolledAtGreaterThanEqual(
    UUID tenantId, UUID studentId, Instant fromTime);
```

corresponds logically to:

```sql
SELECT *
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at >= ?;
```

Cassandra can apply a range condition on the first clustering column once the partition key is specified. There is no need to scan the entire cluster to find a student's recent enrollments.

If business logic requires a time interval `[from, to)`, you can combine greater-than-or-equal and less-than conditions if your Spring Data version supports the corresponding derived syntax, or write `@Query` to state the exact CQL conditions as shown later. In both cases, you must still verify against real datasets and actual CQL.

### 5.3. How Long Is Reasonable for a Method Name?

A method with four to six conditions and multiple nested property paths can become very long and hard to review. Query derivation is useful when the condition part is **clear, short, and aligned with the schema**; if an expression needs specialized operators, statement metadata, explicit clustering order, or complex paging, `@Query`, `CassandraTemplate`, or a repository fragment can be more maintainable.

**Do not judge query quality by how short the Java source code is**. The actual query and data distribution pattern are what matter.

## 6. Interpreting Keywords in Method Names

Spring Data provides a shared method-name parsing system; **not every keyword in SQL/JPA modules is supported by Cassandra with the same semantics**. A method name accepted by the parser is not proof that the final CQL is supported by Cassandra.

| Name Component | Common Meaning | What to Check in Cassandra |
| --- | --- | --- |
| `findBy` / `readBy` | Query records matching conditions | Access path by partition/clustering |
| `And` | Combines predicates | Combined columns must comply with CQL restrictions |
| `GreaterThan` | Greater-than comparison | Usually relates to clustering ranges; cannot be arbitrarily applied to regular columns |
| `GreaterThanEqual` | Greater-than-or-equal | Valid range bound on clustering |
| `LessThan` / `LessThanEqual` | Less-than comparison | Must match keys/clustering and version support |
| `In` | Match within a set of values | Cassandra has its own `IN` rules; avoid large fan-out |
| `OrderBy...Asc/Desc` | Requests ordering where supported | `ORDER BY` is only valid within clustering/order restrictions |
| `First` / `Top` | Limits result count, depending on module/version | Does not replace real paging; verify support before using |
| `Or` | Combines alternative branches | Cassandra does not support arbitrary SQL-like `OR` by default |
| `Containing` / `Like` | String/collection matching in some modules | Requires appropriate CQL index/semantics; usually not a safe direct choice |
| `IsNull` / `NotNull` | Null checks in some datastores | Cannot by default be used to scan rows with NULL columns in Cassandra |

**Safe example for learning the mechanism:** `findByKey_TenantIdAndKey_StudentId(...)`. The method name is short, uses accurate property paths, and the CQL condition is equality on the partition key.

**Example requiring caution:** `findByStatus(...)`. It is valid in terms of Java property semantics, yet `status` is only a regular column in the example table. The query may be rejected by Cassandra because there is no suitable index/path.

When advanced keywords are needed, check the **Spring Data Cassandra documentation for your exact version** and run integration tests against **the exact Cassandra version**. Do not copy the entire Spring Data JPA keyword table over to the Cassandra module.

## 7. Derived Queries That Are Invalid by CQL Design

### 7.1. Missing Part of a Composite Partition Key

An example of a natural-looking method:

```java
// Not a valid read path for the example table.
List<EnrollmentByStudent> findByKey_TenantId(UUID tenantId);
```

CQL meaning:

```sql
SELECT *
FROM learning.enrollments_by_student
WHERE tenant_id = ?;
```

In this schema, the partition key is `(tenant_id, student_id)`. Having only the tenant ID does not identify a specific partition. The query is typically rejected by Cassandra when there is no suitable index or additional condition.

If an API needs to list enrollments for all students in a tenant, you must design a table partitioned by **tenant and an appropriate bucket/group**, or use another search/read architecture. A single partition holding all data for a very large tenant can also become a hot partition, so load must be considered.

### 7.2. Filtering a Regular Column Without an Index or Read Path

Example:

```java
// Valid method syntax does not mean this query is efficient.
List<EnrollmentByStudent> findByStatus(String status);
```

Expected to produce a predicate like:

```sql
SELECT *
FROM learning.enrollments_by_student
WHERE status = ?;
```

The table does not have `status` as a partition key, nor does it have a valid index configured. This is not a query that can serve at scale just because Spring Data allows it.

If the product wants to find all `ACTIVE` enrollments, you may need an `enrollments_by_status_bucket` table or another projection, along with a data synchronization plan aligned with business consistency requirements.

### 7.3. Filtering by a Clustering Column Without a Partition Key

```java
List<EnrollmentByStudent> findByKey_EnrolledAtGreaterThan(
    Instant fromTime);
```

Only a time threshold is supplied without `tenantId` or `studentId`. Even though `enrolled_at` is a clustering column, Cassandra cannot locate a specific partition from this condition alone.

### 7.4. Using `Or` or Flexible SQL-Like Conditions

Example method name:

```java
// CQL does not support this arbitrary OR expression by default.
List<EnrollmentByStudent> findByStatusOrCompletedLessons(
    String status, Integer completedLessons);
```

Even though the Spring Data parser can read the method name via shared keyword rules, Cassandra imposes strict limits on predicate combinations. You should design specific queries, use query-driven tables, or coordinate two controlled queries when truly necessary.

### 7.5. Trying to Patch Around It with ALLOW FILTERING

Some versions of Spring Data Cassandra support the `@AllowFiltering` annotation/option for generated queries. However, **`ALLOW FILTERING` does not turn a multi-partition scan into a stable-cost query**. It merely lets Cassandra perform filtering that would otherwise be rejected, at the risk of high latency and heavy load.

Do not add `@AllowFiltering` just to make an integration test pass. Analyze the query pattern, partition size, indexes, and data model first.

## 8. Derived Queries vs. @Query: When to Choose Which?

`@Query` lets you write explicit CQL on a repository method. It still uses mapping and parameter binding managed by Spring Data, while giving the developer control over the CQL statement.

Example of the same query by partition key:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EnrollmentQueryRepository
        extends CassandraRepository<
            EnrollmentByStudent, StudentEnrollmentKey> {

    @Query("""
        SELECT *
        FROM learning.enrollments_by_student
        WHERE tenant_id = ?0 AND student_id = ?1
        """)
    List<EnrollmentByStudent> findAllForStudent(
        UUID tenantId,
        UUID studentId
    );
}
```

`?0` and `?1` are parameter placeholders in Spring Data syntax in this example; never concatenate client values into a CQL string.

When using `@Query`, the method name `findAllForStudent` **no longer has to encode all CQL conditions**; the annotation body states the query explicitly.

### Comparing the Two Approaches

| Criterion | Derived method | `@Query` |
| --- | --- | --- |
| Where predicates are described | Java method name | CQL inside annotation |
| CQL boilerplate | Minimal | Explicit CQL |
| Readability with a few equality predicates | Usually good | Good |
| Readability with composite keys and multiple ranges | Can get long | Usually clearer |
| Control over SELECT columns and CQL specifics | Depends on projection/module capabilities | More direct |
| Responsibility for partition optimization | **Developer** | **Developer** |
| Automatically creates indexes/new tables? | No | No |
| Eliminates poorly designed query risks? | No | No |

Using `@Query` does not legitimize a CQL statement missing a partition key. Conversely, derived queries can be completely suitable and efficient when the schema is well designed.

### Half-Open Time Window Example

```java
@Query("""
    SELECT *
    FROM learning.enrollments_by_student
    WHERE tenant_id = ?0
      AND student_id = ?1
      AND enrolled_at >= ?2
      AND enrolled_at < ?3
    """)
List<EnrollmentByStudent> findInTimeWindow(
    UUID tenantId,
    UUID studentId,
    Instant fromInclusive,
    Instant untilExclusive
);
```

Here, the range condition is on the first clustering column and bounded within a single partition. You should validate `fromInclusive.isBefore(untilExclusive)` in the service/DAO before sending CQL.

## 9. When to Switch to CassandraTemplate or a Fragment?

Some query requirements are a poor fit for long method names derived from conventions:

- Conditions are built dynamically across a controlled set of business branches.
- A DTO projection is needed instead of the full entity, depending on version and mapping support.
- You need to configure statement options, page size, or execution profiles at the driver level.
- You need to query multiple tables in a workflow while controlling errors at each step.
- You want to expose a repository API with specialized behavior rather than a single query.

In those cases, you can use:

- **`CassandraTemplate` / `CassandraOperations`:** query entities using Spring Data mapping and the Query API.
- **`CqlTemplate` / `CqlOperations`:** raw CQL and `RowMapper` to return projections/DTOs.
- **`CqlSession`:** work directly with prepared statements, paging state, and the driver API.
- **Repository fragment:** add a custom interface + implementation class into repository composition.

Do not write convoluted `findBy...` names just to avoid creating a small DAO class. The goal is **clear code and correct CQL queries**, not merely minimizing file count.

## 10. Return Types and Paging Capabilities

The same condition on a partition key can return results in several forms. However, your chosen return type must be compatible with your Spring Data Cassandra version and preserve Cassandra semantics.

### 10.1. List Return Type

```java
List<EnrollmentByStudent> findByKey_TenantIdAndKey_StudentId(
    UUID tenantId, UUID studentId);
```

This method typically materializes the entire result into a list. If a student has a very large number of enrollments, reading the whole partition into a `List` can increase latency, heap usage, and I/O.

**Do not assume a partition-key query is always cheap**. A partition can be large or hot even when its partition address is precisely determined.

### 10.2. Optional and Single-Row Queries

`findById(fullPrimaryKey)` is the clear choice when you already have **the complete key**, including `tenantId`, `studentId`, `enrolledAt`, and `enrollmentId`.

```java
Optional<EnrollmentByStudent> enrollment =
    repository.findById(fullKey);
```

When no row exists, it returns `Optional.empty()`. By contrast, a method returning `Optional<T>` whose predicate only specifies a student's partition key **does not guarantee at most one row**. Never pick `Optional` to hide the fact that a query can return multiple results.

### 10.3. Slice and Paging State

Cassandra paginates using **paging state**, and does not support arbitrary offset pagination like traditional SQL. In supported versions of Spring Data Cassandra, repository query methods can work with `Pageable`/`Slice` and related abstractions such as `CassandraPageRequest`.

Example signature illustrating the need to return a slice:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

Slice<EnrollmentByStudent> findByKey_TenantIdAndKey_StudentId(
    UUID tenantId,
    UUID studentId,
    Pageable pageable
);
```

**This signature is a usage pattern to verify against your project's Spring Data Cassandra version**, especially how the framework returns and accepts paging state. Having a `Pageable` parameter does not make Cassandra magically support `OFFSET` or free total row counts.

Several key points:

- `Slice` is usually more appropriate than `Page` when total row count is unnecessary.
- Paging state must be tied to **the exact same CQL statement and bind values**, including the partition key.
- The token is not a random-access "page N".
- Data can change between page fetches; pagination does not inherently provide snapshot isolation.
- If an API returns a cursor to the frontend, bind the token to authorization/tenant identity and limit its lifetime per product design.

Never return all rows as a `List` and slice them into pages on the Java server when partitions can grow large. That only shifts the performance problem from HTTP to the database and JVM heap.

### 10.4. Row Limits Are Not Page Size

A CQL query with `LIMIT 20` caps the total number of returned rows. A page size of 20 controls the size of each fetch round-trip and **does not** limit the total rows that can be read.

If an endpoint wants "the 20 newest", you can use `@Query` with an appropriate `LIMIT` or a verified limit-supporting API. Do not assume a `Top20` keyword from all Spring Data modules produces exact CQL in every version.

### 10.5. Sorting Only Along Valid Clustering Order

Spring Data has `Sort` abstractions and the `OrderBy` keyword, but Cassandra only allows sort orders compatible with clustering columns and partition constraints. You cannot use `Sort.by("status")` on a regular column to ask Cassandra to sort rows across all partitions.

If the table already declares `enrolled_at DESC`, that order satisfies the default requirement in our example. When you genuinely need to reverse or change order, check Cassandra's `ORDER BY` rules for your table and version; some ordering requirements call for a separate read table.

## 11. Query Derivation Does Not Introduce Transactions or New Consistency

### 11.1. Consistency

When Spring Data generates CQL, replica acknowledgment on reads and writes still obeys the consistency level, datacenter setup, and replication factor of the cluster/statement. For instance, `LOCAL_ONE` and `LOCAL_QUORUM` carry different trade-offs in latency, availability, and data acknowledgment guarantees.

Renaming a method to `findStronglyConsistentBy...` **does not configure consistency**. If you need non-default consistency, you must use version-appropriate repository/statement/driver capabilities or configure it via execution profiles.

### 11.2. Multiple Denormalized Tables

If the same enrollment is stored in:

```text
enrollments_by_student
students_by_course
```

then a query method on `EnrollmentRepository` only reads the mapped table. It does not automatically keep data in both tables synchronized. Cassandra does not provide general cross-table ACID transactions like an RDBMS.

A multi-table write workflow must define the source of truth, idempotency, retries, partial failure handling, and reconciliation. That is an application architecture responsibility, not part of the method-name parser.

### 11.3. Timeouts and Retries

When a query is slow due to large partitions, tombstones, or an overloaded cluster, switching from `@Query` to a derived query usually **does not fix the root cause** if the resulting CQL is equivalent.

When a write times out, Cassandra may still have applied the mutation even though the client received no response. Retries should only be performed when semantically safe, using stable IDs/keys.

## 12. Verifying the Correctness of Generated CQL

You should never write only unit tests calling a mocked repository and conclude that query derivation works. Unit tests only prove that the service calls a Java method; they **do not prove Spring Data parses the name correctly**, let alone that Cassandra executes the CQL.

A verification workflow:

1. Verify entity and primary key mappings match the CQL schema.
2. Verify method names reference accurate Java property paths.
3. Instantiate the real repository within a Spring context.
4. Run integration tests against a real Apache Cassandra instance via Testcontainers or a dedicated test cluster.
5. Invoke the methods with fixture data spanning multiple partitions.
6. Check results, clustering order, range conditions, NULL fields, and empty-result behavior.
7. Verify behavior with invalid method names or missing partition keys.
8. Observe CQL/metrics where appropriate to confirm queries do not scan unnecessarily, and measure performance on representative data.

### 12.1. Seeding Test Data

Example CQL used in a fixture with two enrollments for a single student:

```sql
INSERT INTO learning.enrollments_by_student (
    tenant_id, student_id, enrolled_at, enrollment_id,
    course_id, status, completed_lessons
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-01T09:00:00Z',
    33333333-3333-3333-3333-333333333333,
    44444444-4444-4444-4444-444444444444,
    'ACTIVE',
    0
);

INSERT INTO learning.enrollments_by_student (
    tenant_id, student_id, enrolled_at, enrollment_id,
    course_id, status, completed_lessons
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-20T09:00:00Z',
    55555555-5555-5555-5555-555555555555,
    66666666-6666-6666-6666-666666666666,
    'COMPLETED',
    12
);
```

With the same partition key, the query in Section 5 must return two rows. Because of the `enrolled_at DESC` clustering order, the enrollment on **Nov 20** comes before **Nov 01**.

In parallel tests, use isolated UUIDs/partition keys per test case and clean up only the test data created. Never point integration tests at production or run `deleteAll()` on a shared cluster.

### 12.2. Integration Test Checking Through the Repository Proxy

Example assertion block, assuming `repository` is injected and the fixture/schema have been created:

```java
import static org.assertj.core.api.Assertions.assertThat;

UUID tenantId = UUID.fromString(
    "11111111-1111-1111-1111-111111111111");
UUID studentId = UUID.fromString(
    "22222222-2222-2222-2222-222222222222");

List<EnrollmentByStudent> rows =
    repository.findByKey_TenantIdAndKey_StudentId(
        tenantId, studentId);

assertThat(rows).hasSize(2);

assertThat(rows.get(0).getKey().getEnrolledAt())
    .isAfter(rows.get(1).getKey().getEnrolledAt());
```

This is an **integration test snippet**, not a complete Java class. When running real tests, you must configure Testcontainers or a test cluster, create the keyspace/schema, start Spring Boot repository scanning, and use the exact entity mappings.

Additional test cases:

- Same `tenantId`, different `studentId`: no data leaks across partitions.
- `fromTime` between the two timestamps: only one row matches the condition.
- No matching rows: returns an empty `List`.
- NULL `completed_lessons` value: maps to `Integer` without being confused with 0.
- Query missing part of the partition key: must be caught as an invalid design and kept out of production.
- Querying enough rows: ensures paging/limits do not inadvertently load too much data.

### 12.3. Testing Invalid Method Names

Example intentionally misspelling a property:

```java
// Example illustrating a parser error; DO NOT add to a real repository:
List<EnrollmentByStudent> findByKey_StudentIdentifier(UUID studentId);
```

`StudentEnrollmentKey` has no `studentIdentifier` property. Spring Data can throw a query/repository creation error at application startup. This differs from a method with valid properties whose CQL has a bad partition key—the second failure mode might only surface when the query executes on Cassandra.

Distinguishing between **parser errors** and **runtime CQL errors** helps diagnose issues faster.

## 13. Redesigning Tables for Status-Based Queries

Suppose the product wants an API:

```text
GET /tenants/{tenantId}/students/{studentId}/enrollments?status=ACTIVE
```

If status is only used to filter a small partition, the application can perform a bounded read by partition key and filter in the service, **provided** cost, partition size, and paging semantics allow it. However, if a student has many enrollments, filtering after reading only the first 20 rows may miss `ACTIVE` rows further down—this approach cannot be assumed correct by default.

If status queries are frequent and data volume is significant, you can design an additional table:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student_status (
    tenant_id uuid,
    student_id uuid,
    status text,
    enrolled_at timestamp,
    enrollment_id uuid,
    course_id uuid,
    PRIMARY KEY ((tenant_id, student_id, status),
                 enrolled_at, enrollment_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, enrollment_id ASC);
```

Now the partition key is `(tenant_id, student_id, status)`. The query:

```sql
SELECT course_id, enrolled_at, enrollment_id
FROM learning.enrollments_by_student_status
WHERE tenant_id = ? AND student_id = ? AND status = ?;
```

has a proper access path by partition key. The repository for this table needs corresponding entity and key mappings; a derived method can express `key.tenantId`, `key.studentId`, and `key.status`.

**Cost:** intentional data duplication. When status changes from `ACTIVE` to `COMPLETED`, the record in the `ACTIVE` partition must be removed and the record in the `COMPLETED` partition must be created/updated. This business flow can suffer partial failures and requires retries, consistent state handling, and reconciliation.

Adding a read table is not free, but it aligns much better with **Cassandra query-driven data modeling** than forcing a repository method to filter arbitrary columns.

## 14. Common Mistakes When Using Derived Queries

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Spring reports property not found | Method name points to wrong Java property or nested path | Check entity, `key`, and fields; use `_` to split nested paths when needed |
| Repository starts up, but query fails | Valid parser method name, invalid CQL condition for Cassandra | Inspect actual CQL, partition/clustering schema |
| `findByStatus` errors out or runs slowly | `status` is a regular column with no access path | Design a query-driven table or evaluated index |
| Passing only `tenantId` is insufficient | Composite partition key requires both `tenantId` and `studentId` | Supply full key conditions or switch to a table serving that query |
| Timestamp query still errors | Clustering range lacks partition key or wrong condition order | Supply full partition key and valid clustering restrictions |
| Entity property and column differ in name | Confusing physical `tenant_id` with Java `tenantId` | Name methods using Java properties and let mapping resolve columns |
| Result set is too large | Returning a `List` over a large partition | Use limits/cursors and redesign bucketing if needed |
| Sorting by regular field fails | Cassandra ORDER BY does not support arbitrary sorting | Design clustering/tables to serve required sort order |
| `Pageable` asks for arbitrary offsets | Cassandra uses paging state, not offset pagination | Use version-appropriate page-token APIs |
| `Optional` returns error/wrong result | Predicate can match more than one row | Use `List`/`Slice` or full primary key |
| `@AllowFiltering` makes query very slow | Cassandra must filter data without an access path | Remove filtering and fix the read model |
| Query works locally but is slow in production | Different data volume, hot partitions, consistency, or tombstones | Measure driver/cluster metrics and benchmark on representative data |
| Filtering status after LIMIT 20 misses results | Java filtering runs only on the first page, not the full dataset | Design proper queries or paging/filtering rules |
| Two read tables return inconsistent results | Denormalized updates are out of sync | Implement retries, reconciliation, and clear source of truth |
| Unit tests pass, runtime query fails | Mocked repository does not validate CQL | Run integration tests on real Cassandra |

### Short Debugging Workflow

1. Read the **method name**: does the parser use `findBy` and the exact property names correctly?
2. Check **mapping**: does `key.tenantId` map to `tenant_id`?
3. Check **schema**: what are the actual partition key, clustering order, and CQL types?
4. Inspect the **generated CQL** or test the equivalent query in `cqlsh`.
5. Test the query with **complete bind values and the exact Cassandra version**.
6. Measure **latency, rows per partition, paging, and node load** before optimizing.
7. Write integration tests that lock in correct behavior, rather than just editing the method to silence startup errors.

## 15. Practice Exercises

A development team has the table:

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

Java entity:

```java
@Table("progress_by_student")
public class StudentProgress {
    @PrimaryKey
    private StudentProgressKey key;

    @Column("completed_lessons")
    private Integer completedLessons;

    @Column("updated_at")
    private Instant updatedAt;

    // Constructor and accessors.
}
```

`StudentProgressKey` contains `tenantId`, `studentId` (partitioned), and `courseId` (clustered).

Answer the following:

1. Write a derived query method name to fetch the progress of **one student** using `tenantId` and `studentId`. Why are both values required?
2. Is the method `findByKey_TenantId(UUID tenantId)` valid for this table's access path?
3. If you want to fetch the progress of a course when the full key is already known, should you use `findById(fullKey)` or `findByCourseId(...)`? Why?
4. Can you use `findByCompletedLessonsGreaterThan(0)` to scan all data? If not, what needs to be designed?
5. What does the `_` in `findByKey_TenantId` mean?
6. Does `@Column("completed_lessons")` make `findByCompleted_lessons` the recommended way to declare the method?
7. If an endpoint only needs the first 10 results, why is loading the entire partition as a `List` not a good choice?
8. Distinguish between `LIMIT 10` and paging state in Cassandra.
9. If you need to filter `completed_lessons > 0`, why can reading only the first 10 rows and filtering in Java miss results?
10. What type of test detects a CQL query missing a partition key even when the Java method compiles?
11. When data is replicated to another table to serve a new query, do Spring Data derived queries automatically keep them synchronized?
12. With a composite key having property `studentId`, what must be updated if the field is renamed to `studentIdentifier`?

**Hints:** use `findByKey_TenantIdAndKey_StudentId(...)`. The full partition key of the table is required to locate a logical partition. `findById(fullKey)` is suited for querying a single row by its full key. `completed_lessons` is a regular column and cannot arbitrarily serve as a table-wide search predicate. When frequent filtering or high load is required, design a dedicated read table or evaluated index. Method names use Java property paths; mocked unit tests do not replace real Cassandra integration tests.

## 16. Code Review Checklist

- [ ] Derived query methods reference **exact Java property names**.
- [ ] Nested key paths use `_` explicitly when needed.
- [ ] Queries by partition include the table's full partition key.
- [ ] Range predicates on clustering columns follow valid CQL ordering and restrictions.
- [ ] Regular columns are not arbitrarily filtered without a suitable index or read table.
- [ ] The Spring Data parser is not treated as a Cassandra query optimizer.
- [ ] Return types match the number of rows that can actually be returned.
- [ ] Result limits or paging state are used when partitions can grow large.
- [ ] Sorting stays within Cassandra `ORDER BY` limits.
- [ ] CQL and schema mappings are verified against real Cassandra.
- [ ] Tests cover zero rows, multiple rows, different partitions, and nullable fields.
- [ ] Tests/benchmarks cover paging and representative partition sizes.
- [ ] `ALLOW FILTERING` is not added just to mask a query missing a partition key.
- [ ] Derived queries are not assumed to synchronize data across multiple tables.
- [ ] `@Query`/template/fragment has been considered when methods grow too long or need custom CQL.

## 17. Key Takeaways

**Spring Data Cassandra generates query conditions from repository method names using Java property names and mapping metadata.** With composite keys, you can use names like `findByKey_TenantIdAndKey_StudentId(...)` to describe the `key.tenantId` and `key.studentId` paths.

**A valid method name does not guarantee valid or efficient CQL.** Apache Cassandra still enforces partition keys, clustering restrictions, and query-driven table design. Derived queries do not create indexes, do not allow arbitrary searches, do not add multi-table ACID transactions, and do not alter cluster consistency.

Use **derived queries for short, clear conditions that fit the schema**; use `@Query` when explicit CQL is needed, and `CassandraTemplate`/fragments/the driver when requirements go beyond a readable method name. Spring Data Cassandra performance begins with the performance of the **underlying Cassandra data model**.

### References

- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra — Cassandra Repositories](https://docs.spring.io/spring-data/cassandra/reference/repositories.html)
- [Spring Data Commons — Query Methods](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html)
- [Spring Data Commons — Property Expressions](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.query-methods.query-property-expressions)
- [Apache Cassandra — CQL DML](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html)
