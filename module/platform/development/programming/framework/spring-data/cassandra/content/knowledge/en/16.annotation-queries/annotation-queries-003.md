# Using SpEL Within Supported Version Boundaries

In **Spring Data Cassandra**, the `@Query` annotation declares explicit CQL on a repository method. The most common approach is writing a fixed CQL statement and binding parameters positionally or by name. On **versions that support expression-based parameters**, Spring Expression Language (**SpEL**) can also be used to compute **bind values** from method arguments.

This is not a mechanism for running arbitrary SQL-like queries against Cassandra. SpEL is evaluated in the Java/Spring Data layer; the **Apache Cassandra server still receives only CQL** and enforces all rules regarding partition keys, clustering, indexes, consistency, and paging. Therefore, a valid SpEL expression will never turn a query that violates the data model into a valid or efficient one.

This lesson belongs to the **@Query Queries** chapter of the **SPRING_DATA_CASSANDRA** module. It focuses on **using SpEL within supported version boundaries**: syntax, compatibility verification, scoped usage, security risks, and simpler alternatives using standard `@Query`, `CassandraTemplate`, repository fragments, or `CqlSession`.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish SpEL from CQL and from Java Driver parameter binding.
2. Explain the `?#{...}` and `:#{...}` patterns and how method parameters are accessed on supported versions.
3. Declare a baseline non-SpEL repository query, then evolve a SpEL variant when genuinely needed.
4. Understand why **support in your specific Cassandra module and Spring Data version** is the deciding criterion.
5. Protect queries from evaluating expressions received from untrusted sources.
6. Ensure CQL includes full partition key and valid clustering conditions.
7. Build integration tests against real Cassandra to verify parsing, binding, query execution, and entity mapping.
8. Choose Java/service alternatives when SpEL is unsupported or harms maintainability.

## 2. Which Layer Does SpEL Live In?

**SpEL** is Spring Framework's expression language. It can read properties, invoke accessors on an object, or evaluate Java-like expressions within a provided **evaluation context**.

With Spring Data Cassandra, an expression inside `@Query` is parsed and evaluated only when **the query binder of the version in use supports expression parameters**. The resulting value is then passed as a **parameter value** to the statement.

```mermaid
flowchart TD
    A["Repository method + @Query CQL"] --> B["Spring Data query parser"]
    B --> C["SpEL evaluation if supported"]
    C --> D["Computed Java value"]
    D --> E["Statement bind parameters"]
    E --> F["Apache Cassandra Java Driver"]
    F --> G["Cassandra validates and executes CQL"]
    G --> H["Rows and Spring Data entity mapping"]
```

Semantic illustration:

```text
Java Method:
  findForScope(scope)

scope:
  tenantId  = 11111111-1111-1111-1111-111111111111
  studentId = 22222222-2222-2222-2222-222222222222

SpEL in @Query (if supported by your version):
  ?#{[0].tenantId()}
  ?#{[0].studentId()}

CQL Semantics:
  WHERE tenant_id = ? AND student_id = ?

Bound Values:
  first UUID and second UUID
```

Expressions like `?#{...}` are **Spring Data-side syntax**, not CQL syntax that can run directly in `cqlsh`.

**Rule:** SpEL produces *values*; it does not design partition keys, teach the Java Driver a new schema, or change Cassandra's execution path.

## 3. Support Scope and Compatibility Principles

Spring Data Commons provides shared query and value-expression infrastructure across modules. However, **Spring Data JPA, Cassandra, MongoDB, and other modules do not guarantee identical feature support**.

The Spring Data Cassandra 4.5 API documentation for `StringBasedCassandraQuery` states that string-based queries support **named**, **index-based**, and **expression parameters**. The **Value Expressions Fundamentals** documentation for Spring Data Cassandra also describes SpEL and property placeholders in query methods.

Nevertheless, you **must not assume** any of the following:

- Not every SpEL pattern seen in **JPA/JPQL** examples works in Cassandra.
- `?#{...}` and `:#{...}` do not necessarily behave identically across every release.
- Not every function or bean in the Spring container is exposed to the query evaluation context.
- You cannot use SpEL to dynamically substitute **keyspace**, **table**, or **column** names.
- Older Spring Data Cassandra versions do not gain this capability merely because `spring-expression` is on the classpath.

### 3.1. Decision Matrix

| Usage | Meaning | What to Verify |
| --- | --- | --- |
| `?0`, `?1` | Positional parameter | Positional binding syntax of Spring Data Cassandra |
| `:tenantId` | Named parameter | `@Param` or parameter-name discovery in the current version |
| `?#{[0]}` | Evaluate positional method argument 0 | Whether expression binding is supported in string `@Query` |
| `?#{[0].tenantId()}` | Invoke accessor on parameter object | Parser, SpEL property/method access, and return type |
| `:#{#scope.tenantId()}` | Evaluate a named parameter | Named expression binding together with `@Param("scope")` |
| `?${some.config.property}` | Positional Spring property placeholder | Version's query value expressions, not CQL |
| `@Value("#{target...}")` | SpEL on projections | Projection mechanism, **different** from SpEL inside `@Query` |

The `?${some.property}` syntax in the table only illustrates Spring Data value expressions; repository support in Cassandra must still be verified for your exact version.

### 3.2. Which Versions Should You Check?

Before using SpEL in production, record:

1. **Spring Boot** version and release-train dependency management.
2. **Spring Data Cassandra** and **Spring Data Commons** versions.
3. Java, Java Driver, and Apache Cassandra versions.
4. Whether the repository is **imperative** or **reactive**.
5. The exact SpEL syntax pattern you intend to use.
6. Test results via the real repository proxy against test Cassandra.

A snippet from newer documentation is not proof for an older release. When upgrading, rely on the Spring Boot-compatible BOM rather than swapping a single Spring Data JAR arbitrarily and assuming everything stays aligned.

### 3.3. Why This Lesson Uses Conditional Examples

This lesson clearly distinguishes:

- **Baseline:** static `@Query` queries without SpEL.
- **Candidate:** expression parameter syntax enabled only after verifying documentation/APIs and integration tests on the target version.
- **Anti-pattern:** using expressions to assemble CQL strings or feeding client-supplied SpEL into the system.

This distinction prevents copying code that runs on one release train only to fail at startup on another.

## 4. Query-Driven Table Design Before Writing SpEL

A learning application needs:

```text
GET /tenants/{tenantId}/students/{studentId}/enrollments
```

The query returns enrollments for **one student in one tenant**, newest first. Assume keyspace `learning` already exists.

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student (
    tenant_id uuid,
    student_id uuid,
    enrolled_at timestamp,
    enrollment_id uuid,
    course_id uuid,
    status text,
    PRIMARY KEY ((tenant_id, student_id), enrolled_at, enrollment_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, enrollment_id ASC);
```

| Column | Role | Consequence |
| --- | --- | --- |
| `tenant_id` | Partition key part 1 | Required to locate partition |
| `student_id` | Partition key part 2 | Required alongside `tenant_id` |
| `enrolled_at` | Clustering column 1 | Orders rows by timestamp |
| `enrollment_id` | Clustering column 2 | Distinguishes rows with identical timestamps |
| `course_id` | Regular column | Does not provide a lookup path by course ID |
| `status` | Regular column | Cannot be filtered table-wide by default |

Primary read CQL:

```sql
SELECT *
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

Cassandra can locate the logical partition only from **both components** of the partition key. Querying by `tenant_id` alone cannot identify a single partition, and querying by `status` alone has no access path under this schema.

Even a SpEL expression computing `status = "ACTIVE"` does not make a query on `status` valid for this table.

## 5. Entity Mapping and Baseline Repository

### 5.1. Composite Primary Key

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class StudentEnrollmentKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "student_id", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID studentId;

    @PrimaryKeyColumn(name = "enrolled_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED)
    private Instant enrolledAt;

    @PrimaryKeyColumn(name = "enrollment_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID enrollmentId;

    protected StudentEnrollmentKey() {}

    // Constructor, getters/setters, equals/hashCode covering all key components.
}
```

### 5.2. Entity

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

    protected EnrollmentByStudent() {}

    public StudentEnrollmentKey getKey() { return key; }
    public UUID getCourseId() { return courseId; }
    public String getStatus() { return status; }

    // Constructor/setters for mapping according to the version in use.
}
```

This is abbreviated illustrative code; production Java classes must provide complete constructors, accessors, and identity contracts.

### 5.3. Baseline @Query Without SpEL

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EnrollmentRepository
        extends CassandraRepository<EnrollmentByStudent, StudentEnrollmentKey> {

    @Query("""
        SELECT *
        FROM learning.enrollments_by_student
        WHERE tenant_id = ?0 AND student_id = ?1
        """)
    List<EnrollmentByStudent> findForStudent(
        UUID tenantId, UUID studentId);
}
```

This query uses positional binding without concatenating input into the CQL string. When you only need two UUIDs, **this is usually better than adding SpEL**.

In Spring Data Cassandra, `?0` and `?1` are the positional placeholders used across repository CQL examples. Always verify against your specific version, especially when upgrading from older releases.

## 6. Positional SpEL: Extracting Values from a Parameter Object

Sometimes the service layer already holds an object containing both IDs:

```java
import java.util.Objects;
import java.util.UUID;

public record StudentScope(UUID tenantId, UUID studentId) {

    public StudentScope {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(studentId, "studentId");
    }
}
```

If your Spring Data Cassandra query engine **supports expression binding**, you can declare a method accepting that single object instead of two UUIDs.

```java
import java.util.List;

import org.springframework.data.cassandra.repository.Query;

// Illustrative method: place inside the Spring Data-managed EnrollmentRepository.
@Query("""
    SELECT *
    FROM learning.enrollments_by_student
    WHERE tenant_id = ?#{[0].tenantId()}
      AND student_id = ?#{[0].studentId()}
    """)
List<EnrollmentByStudent> findForScope(StudentScope scope);
```

Explanation:

- `[0]` represents the **first parameter** of the method.
- `.tenantId()` calls the record accessor, returning a `UUID`.
- `.studentId()` returns the second `UUID`.
- Spring Data must convert the evaluated results into **bind values** compatible with CQL `uuid` columns.
- Cassandra receives `WHERE tenant_id = ? AND student_id = ?`.

This snippet is a **candidate to test**; it is not guaranteed to work on every version. Knowing that the SpEL parser understands an expression does not prove that the Cassandra query binder accepts the syntax and maps the result.

### 6.1. Simplest Fallback

When SpEL is unsupported or unnecessary, extract the properties in the Java service:

```java
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class EnrollmentService {

    private final EnrollmentRepository repository;

    public EnrollmentService(EnrollmentRepository repository) {
        this.repository = repository;
    }

    public List<EnrollmentByStudent> findForScope(StudentScope scope) {
        return repository.findForStudent(
            scope.tenantId(),
            scope.studentId()
        );
    }
}
```

This approach is clear, carries zero expression-parser risk, and is usually easier to debug. **Do not force every query into SpEL** just to pass a single object to the repository.

### 6.2. Method Access vs. Property Access?

A Java record exposes accessor `tenantId()`. For a regular class, SpEL can read property `tenantId` if `getTenantId()` exists. Support for property access, method calls, and reflection depends on the evaluation context created by your Spring Data version.

To avoid ambiguity, use Java accessors matching the contract and **test the actual expression**. If property paths grow complex, compute the values in Java and bind scalars.

## 7. Named Parameters and Named SpEL

With many parameters, naming makes CQL reviews easier.

### 7.1. Named Binding Without SpEL

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.repository.query.Param;

// Method belonging to a repository interface.
@Query("""
    SELECT *
    FROM learning.enrollments_by_student
    WHERE tenant_id = :tenantId
      AND student_id = :studentId
    """)
List<EnrollmentByStudent> findNamed(
    @Param("tenantId") UUID tenantId,
    @Param("studentId") UUID studentId
);
```

Verify named-parameter syntax in your Spring Data Cassandra release line. With `@Param`, the source name of each bind value is explicit in Java rather than relying completely on compiled parameter-name metadata.

### 7.2. Conditional Named Expressions

Spring Data Value Expressions describe the `:#{...}` form in supporting modules and versions. For Cassandra, treat the following pattern as a **compatibility test** rather than universal syntax:

```java
import org.springframework.data.repository.query.Param;

// Method belonging to a repository interface; must be tested against real Cassandra.
@Query("""
    SELECT *
    FROM learning.enrollments_by_student
    WHERE tenant_id = :#{#scope.tenantId()}
      AND student_id = :#{#scope.studentId()}
    """)
List<EnrollmentByStudent> findNamedScope(
    @Param("scope") StudentScope scope
);
```

`#scope` points to the named parameter. Without `@Param("scope")` or a compatible query evaluation context, the expression may fail to resolve.

**Recommendation:** if your version does not accept `:#{...}`, do not resort to formatting UUIDs into CQL literals. Switch to scalar `:tenantId`/`:studentId` or `?0`/`?1`.

## 8. Expressions with Time Windows: Correct Partition and Clustering

Suppose you need student enrollments in the interval `[from, until)`. Create a constrained domain object:

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record EnrollmentWindow(
        UUID tenantId,
        UUID studentId,
        Instant fromInclusive,
        Instant untilExclusive) {

    public EnrollmentWindow {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(studentId);
        Objects.requireNonNull(fromInclusive);
        Objects.requireNonNull(untilExclusive);

        if (!fromInclusive.isBefore(untilExclusive)) {
            throw new IllegalArgumentException("Invalid time window");
        }
    }
}
```

Matching CQL:

```sql
SELECT *
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at >= ?
  AND enrolled_at < ?;
```

The application can use SpEL to extract values from the record, **once version support is confirmed**:

```java
// Method belonging to a repository interface; use only after testing.
@Query("""
    SELECT *
    FROM learning.enrollments_by_student
    WHERE tenant_id = ?#{[0].tenantId()}
      AND student_id = ?#{[0].studentId()}
      AND enrolled_at >= ?#{[0].fromInclusive()}
      AND enrolled_at < ?#{[0].untilExclusive()}
    """)
List<EnrollmentByStudent> findInWindow(EnrollmentWindow window);
```

The query above still uses four **bind values**. SpEL does not enable Cassandra to scan all rows with arbitrary date filters; its efficiency comes from targeting the exact partition and applying a range on the first clustering column.

If the method simply passes four scalars, a more controllable option is `@Query` with `?0`/`?1`/`?2`/`?3` called from the service using the record's accessors.

## 9. Distinguishing SpEL from Property Placeholders

Spring Data documentation defines **Value Expressions**, covering both SpEL and property placeholders.

| Form | Target | Conceptual Example |
| --- | --- | --- |
| `#{...}` | SpEL expression | `#{1 + 2}` |
| `?#{...}` | Expression for positional query parameter | `?#{[0]}` |
| `:#{...}` | Expression for named parameter | `:#{#scope.tenantId()}` |
| `${config.name}` | Property placeholder | Loaded from Spring `Environment` |
| `?${config.name}` | Placeholder in query value expressions when supported | Not a CQL identifier |

Both `${config.name}` and `?${config.name}` are Spring property placeholders in supported contexts; they are not CQL variables evaluated by the Cassandra server.

### Can Placeholders Select a Table or Keyspace?

**Do not** use this syntax to pick arbitrary table names per request. CQL parameter binding is for **values**, not arbitrary identifiers. Keyspace, table, and column selection must be governed by approved schemas and configuration.

Example of **what not to do**:

```java
// Anti-pattern: taking the table name from the request and concatenating it into CQL.
String query = "SELECT * FROM " + request.getTableName()
             + " WHERE tenant_id = ?";
```

If the product uses multiple tables from query-driven design, select the appropriate DAO/repository from an explicit allowlist. Never let clients choose the accessed data object arbitrarily.

## 10. @Query SpEL vs. @Value on Projections

SpEL can appear in both queries and projections, but the two mechanisms play different roles.

### 10.1. Expressions in @Query

```java
@Query("""
    SELECT *
    FROM learning.enrollments_by_student
    WHERE tenant_id = ?#{[0].tenantId()}
      AND student_id = ?#{[0].studentId()}
    """)
List<EnrollmentByStudent> findForScope(StudentScope scope);
```

When supported, the expression computes **parameter values before sending the query**.

### 10.2. SpEL in Projection @Value

```java
import org.springframework.beans.factory.annotation.Value;

public interface EnrollmentLabelView {

    String getStatus();

    @Value("#{target.status + ' / enrollment'}")
    String getDisplayLabel();
}
```

This expression runs while mapping/projecting fetched data into a Java view. It **does not** rewrite `WHERE` and **does not** change the partition key.

Open projections using SpEL can disable certain column-pruning optimizations because the expression might access multiple target properties. Do not assume that because `@Value` works, `@Query` expressions will also work in every version—they follow different execution paths.

## 11. Security: Only Evaluate Trusted Expressions

SpEL is a powerful expression language. Therefore, **never accept raw SpEL source from clients** and evaluate it with `SpelExpressionParser` or inject it into annotations/query builders.

Unsafe example:

```java
// DO NOT DO THIS: request.getExpression() is client-supplied data.
Expression expression = new SpelExpressionParser()
        .parseExpression(request.getExpression());

Object result = expression.getValue();
```

Expressions in `@Query` must be **fixed literals in trusted source code**, while client-supplied data is passed strictly as **validated bind values**.

Important rules:

- Verify access rights to `tenantId` in the service/security layer instead of trusting fields in the request.
- Do not invoke I/O beans, network calls, or side effects from expressions.
- Do not let expressions pick table/keyspace names from HTTP input.
- Do not log sensitive values solely to debug SpEL.
- Avoid exposing unnecessary functions or beans in the evaluation context.
- When branching or business logic is needed, put it in a separately tested Java service/helper.
- Bound time windows, result sizes, and query rates to prevent hot partitions.

**SpEL does not prevent one user from guessing another user's `studentId`.** Authorization remains a separate responsibility that must run before the query.

## 12. Apache Cassandra Limits Still Apply

### 12.1. Missing Partition Key

```sql
-- Not a valid default access path for a table with
-- partition key ((tenant_id, student_id)).
SELECT *
FROM learning.enrollments_by_student
WHERE tenant_id = ?;
```

No SpEL expression can turn `tenant_id` alone into a complete partition key.

### 12.2. Filtering a Regular Column

```sql
-- Requires a suitable read model/index; not valid/efficient by default.
SELECT *
FROM learning.enrollments_by_student
WHERE status = ?;
```

`status` is only a regular column. An expression returning `"ACTIVE"` neither creates an index nor selects a partition.

### 12.3. Paging Differs from OFFSET

Cassandra uses **paging state** to resume the exact same query and bind values. It does not support arbitrary offset pagination like relational SQL databases.

- `LIMIT 20` caps the total rows returned by the whole query.
- A page size of 20 governs how many rows are fetched per trip, not the total result count.
- Paging state must be used with the same CQL and parameters; do not reuse student A's token to query student B.
- Data may change between pages; there is no immutable snapshot guarantee.

SpEL only supplies bind values; it does not manage cursor APIs or validate paging tokens.

### 12.4. Consistency and Multiple Tables

Levels like `LOCAL_ONE` and `LOCAL_QUORUM` depend on replication factor, datacenters, and read/write requirements. Using SpEL **does not alter consistency**.

Writing the same data to two denormalized tables does not become an ACID transaction just because it occurs within one repository method. If one write succeeds and the other times out, the application needs idempotency, retries, reconciliation, and a clear source of truth.

### 12.5. Timeouts, Tombstones, and Performance

A query with a simple expression can still be slow if the partition is oversized, contains many tombstones, or the cluster is overloaded. When failures occur, inspect CQL, partition sizes, p95/p99 latency, driver metrics, and consistency before blaming SpEL.

## 13. Cost and Maintainability

SpEL must be parsed and evaluated at runtime; Spring Data caches components appropriately depending on version, yet expression evaluation still runs against each call's arguments. Never place I/O or heavy computation inside annotations.

| Need | Appropriate Approach | Reason |
| --- | --- | --- |
| Two clear UUIDs | `@Query` with `?0`/`?1` | Simple and easy to test |
| An object holding two UUIDs | SpEL if version supports it, or unwrap in service | Weigh convenience against complexity |
| Time-window query with validation | Java record/helper then bind scalars | Easy to validate boundaries |
| Dynamic multi-branch queries | Repository fragment/`CassandraTemplate` | More transparent CQL |
| Fine-grained paging state control | Java Driver/DAO | SpEL does not handle pagination |
| Business type conversion | `CassandraCustomConversions` or service | Keep conversions out of query expressions |
| Filtering on a regular column | Query-driven table or evaluated index | Does not depend on SpEL |
| High-throughput queries | Benchmark baseline vs. expression | Avoid unnecessary overhead |

A practical rule: **if a one-line Java service method is clearer than a SpEL string inside an annotation, choose the Java service**. String-based CQL annotations are hard to refactor automatically, and errors may only surface at repository startup or query execution.

## 14. Imperative and Reactive Repositories

Spring Data Cassandra supports both imperative and reactive repositories. Many query semantics match, but you should not assume **every expression evaluation and extension** is supported identically.

A reactive baseline might look like:

```java
import java.util.UUID;

import reactor.core.publisher.Flux;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ReactiveEnrollmentRepository
        extends ReactiveCassandraRepository<
            EnrollmentByStudent, StudentEnrollmentKey> {

    @Query("""
        SELECT *
        FROM learning.enrollments_by_student
        WHERE tenant_id = ?0 AND student_id = ?1
        """)
    Flux<EnrollmentByStudent> findForStudent(
        UUID tenantId, UUID studentId);
}
```

If you need `?#{...}` in a reactive query, **test it separately** against the reactive repository proxy. Never invoke blocking `CqlSession.execute(...)` on a reactive event loop when the application requires non-blocking execution.

## 15. Testing @Query SpEL Against Real Cassandra

### 15.1. Why Parser Unit Tests Are Not Enough

A test calling `new SpelExpressionParser().parseExpression(...)` verifies SpEL syntax, but **does not verify** whether Spring Data Cassandra `@Query` accepts the expression, binds `UUID`/`Instant` types properly, resolves entity mapping, or produces valid CQL.

Therefore, write integration tests through the **repository proxy** against real Cassandra—using Testcontainers or a dedicated test cluster, never production.

### 15.2. Preparation

1. Match the exact Spring Boot, Spring Data Cassandra, Commons, and Driver versions used by your application.
2. Start test Cassandra and create keyspace `learning` and table `enrollments_by_student`.
3. Set `spring.cassandra.schema-action: none` if migration scripts manage schema creation.
4. Seed rows into **multiple partitions** to catch swapped or misbound `studentId` values.
5. Boot the repository containing both the baseline method and the SpEL candidate.
6. Call both methods and compare results.
7. Test wrong accessors, nulls, invalid inputs, and time ranges.
8. If syntax is unsupported, do not ship the candidate; fall back to scalar bindings.

### 15.3. Fixture Data

```sql
INSERT INTO learning.enrollments_by_student (
    tenant_id, student_id, enrolled_at, enrollment_id, course_id, status
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-15T09:00:00Z',
    33333333-3333-3333-3333-333333333333,
    44444444-4444-4444-4444-444444444444,
    'ACTIVE'
);

INSERT INTO learning.enrollments_by_student (
    tenant_id, student_id, enrolled_at, enrollment_id, course_id, status
) VALUES (
    11111111-1111-1111-1111-111111111111,
    55555555-5555-5555-5555-555555555555,
    '2026-11-16T09:00:00Z',
    66666666-6666-6666-6666-666666666666,
    77777777-7777-7777-7777-777777777777,
    'COMPLETED'
);
```

Both rows share the same tenant but have **different `studentId` values**, placing them in separate partitions. A single-row test cannot catch all binding bugs.

### 15.4. Repository Assertions

The snippet below sits inside an integration test with an active Spring context and injected `repository`:

```java
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

UUID tenantId = UUID.fromString(
    "11111111-1111-1111-1111-111111111111");
UUID studentId = UUID.fromString(
    "22222222-2222-2222-2222-222222222222");

StudentScope scope = new StudentScope(tenantId, studentId);

List<EnrollmentByStudent> baseline =
    repository.findForStudent(tenantId, studentId);

List<EnrollmentByStudent> candidate =
    repository.findForScope(scope);

assertThat(baseline).hasSize(1);
assertThat(candidate).hasSize(1);
assertThat(candidate.get(0).getCourseId())
    .isEqualTo(baseline.get(0).getCourseId());
```

Run `findForScope` **only after declaring the method and confirming expression binding support**. If your version does not support it, adjust the test to the baseline instead of forcing deployment.

### 15.5. Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Baseline `?0`/`?1` | Correct CQL query and entity mapping |
| `?#{[0].tenantId()}` | Parsing/evaluation/binding work properly |
| `:#{#scope.tenantId()}` | Enable only if current version supports named expressions |
| Two different `studentId` values | Does not fetch data from the wrong partition |
| Misspelled accessor name | Fails explicitly instead of silently filtering wrong data |
| Expression returns wrong type | Caught during conversion/binding |
| Query missing composite key | Must not reach production; fix query/schema |
| NULL columns | Java mapping does not confuse null with `0`/`false` |
| Multiple pages | Token used with identical CQL/bind values |
| Reactive repository | Test separately if the system actually uses reactive |
| Version upgrades | Re-run full integration suite before release |

**Never test SpEL by evaluating user-supplied strings.** Expressions in tests should be trusted literals matching what is committed in repository source.

## 16. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Repository fails to initialize with `?#{...}` | Unsupported version or parser error | Check dependencies; fall back to `?0`/`?1` |
| SpEL reports missing method/property | Wrong `[0]`, wrong accessor, mismatched object type | Cross-check method signature and record/class |
| `#scope` fails to resolve | Missing `@Param` or named expressions unsupported | Fix annotation or pass scalars |
| Cassandra reports UUID type mismatch | Expression returned `String` instead of `UUID` | Return proper Java type, check converters |
| No data returned | Wrong partition key bound, or no matching rows | Compare input against actual CQL data |
| Query on `status` rejected | Regular column lacks access path | Redesign table or add evaluated index |
| SpEL runs but query is slow | Large partition, tombstones, node load | Measure metrics/latency instead of tweaking expressions |
| Copied JPQL `LIKE` example fails | CQL/index semantics differ from JPA | Use CQL supported by your Cassandra version |
| Dynamic table name causes errors/risks | Identifiers cannot be bound as values | Use controlled DAOs/schemas |
| Logs expose sensitive info | Logging raw input/secrets/query context | Reduce logging, strip sensitive values |
| Standalone SpEL test passes but query fails | Spring Data query binder not tested | Run integration test via repository proxy |
| Reactive pipeline blocks | Sync driver called inside event loop | Switch to reactive/async operations |

Suggested debugging workflow: **verify versions → baseline `@Query` → small incremental expressions → bind types → CQL partition key → cluster/test data → performance metrics**. Never turn on `ALLOW FILTERING` just to bypass a missing-key error.

## 17. Hands-on Exercises

Suppose we have a table:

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

The service receives:

```java
public record StudentScope(UUID tenantId, UUID studentId) {}
```

Answer the following:

1. Write CQL to query **one student's** progress using the complete partition key.
2. Write a `@Query` method taking two UUIDs with positional binding.
3. On versions supporting expression parameters, which `?#{...}` expressions read the two accessors of `StudentScope`?
4. Why is an integration test through the repository required rather than calling `SpelExpressionParser` alone?
5. If your version does not support SpEL, what should a Java service method do?
6. Can SpEL efficiently query `WHERE completed_lessons > 0` across the whole cluster without changing the schema?
7. Why should clients never be allowed to send expression source passed to `parseExpression(...)`?
8. Distinguish projection `@Value("#{target...}")` from SpEL query parameters.
9. If a query needs to look up by `course_id` without tenant/student, how must the table model change?
10. Does `LOCAL_QUORUM` update two denormalized tables atomically?
11. Why must paging state be reused with the exact same query and bind values?
12. What role does `@Param("scope")` play in `:#{#scope.tenantId()}`?
13. Why should expression binding be re-verified after upgrading the Java Driver or Spring Data?
14. When should you prefer a repository fragment or `CassandraTemplate` over long SpEL strings?

**Solution Outline:** The query needs `WHERE tenant_id = ? AND student_id = ?`. Baseline binds two UUIDs, while the SpEL candidate can use `?#{[0].tenantId()}` and `?#{[0].studentId()}` **if the version supports it**. Otherwise, the service calls the accessors and delegates to the baseline method. SpEL transforms **client-side values** only; it does not replace partition modeling, authorization, or transactions.

## 18. Pre-Deployment Checklist

- [ ] Verified Spring Boot, Spring Data Cassandra, Commons, and Driver versions.
- [ ] Read the query-expression docs for the exact version in use.
- [ ] Static query with standard binding passes before adding SpEL.
- [ ] Expressions perform lightweight computation only—no I/O, no side effects.
- [ ] User input is strictly bound as values, never evaluated as SpEL code.
- [ ] Never concatenate table, keyspace, or column names from requests.
- [ ] Full partition key and clustering constraints present in CQL.
- [ ] `ALLOW FILTERING` is not used to mask data-model flaws.
- [ ] Tenant authentication/authorization and query bounds are enforced.
- [ ] Positional/named expressions tested for the exact module/version.
- [ ] Tested multiple partitions, nulls, invalid accessors, and mismatched types.
- [ ] Clear paging and limit rules are in place.
- [ ] No assumption that SpEL adds consistency or transaction guarantees.
- [ ] Java/service fallback exists if expressions are unsupported.
- [ ] Latency and Cassandra load measured on representative data.

## 19. Key Takeaways

**SpEL inside `@Query` is a version-dependent capability of the Spring Data layer**, not part of Apache Cassandra's CQL language. String-based Cassandra queries on supported versions can evaluate expression parameters, yet **each specific syntax pattern must be tested against the exact dependency stack deployed by your application**.

When the task is simply unpacking a `StudentScope` into two UUIDs, a small service method paired with a plain `@Query` is often cleaner than SpEL.

Above all: **Cassandra still demands query-driven table design, complete partition keys, proper paging, deliberate consistency, and tenant-level security**. SpEL is a convenience for preparing values, never a way around those constraints.

### Official Reference Documentation

- [Spring Data Cassandra — Value Expressions Fundamentals](https://docs.spring.io/spring-data/cassandra/reference/cassandra/value-expressions.html)
- [Spring Data Cassandra — Cassandra-specific Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra — StringBasedCassandraQuery API 4.5](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/repository/query/StringBasedCassandraQuery.html)
- [Spring Data Cassandra — StringBasedQuery API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/repository/query/StringBasedQuery.html)
- [Spring Data Cassandra — Repository Projections](https://docs.spring.io/spring-data/cassandra/reference/repositories/projections.html)
- [Spring Data Commons — Query Methods](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html)
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/)
