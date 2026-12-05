# Repository Fragments and Custom Behavior Implementation

In **Spring Data Cassandra**, `CassandraRepository` helps Java applications perform familiar data operations such as `save`, `findById`, and `deleteById`. For fixed queries, you can declare derived query methods or `@Query` directly on the repository. However, some requirements are not well suited to expression through a single method derived from its name: dynamic query bounds, controlled CQL execution, mapping to specialized DTOs, handling paging state, applying execution profiles, or coordinating multi-step operations with business rules.

A **repository fragment** is a mechanism for extending a repository with **an interface describing custom behavior and a class implementing that behavior**. Spring Data composes the fragment with the default repository implementation so services only need to use **a single repository interface**.

In the **SPRING_DATA_CASSANDRA** module, fragments must still respect CQL, partition keys, clustering order, and Apache Cassandra's distributed semantics. Writing a custom implementation does not magically make a query missing its partition key fast; it simply gives us control over how the query executes and organizes code more cleanly.

This lesson builds a fragment for an API **listing the courses a student recently enrolled in**, from CQL schema, entity, repository interface, and fragment implementation class to service and integration test.

After this lesson, you will be able to:

- Distinguish derived query methods, `@Query`, repository fragments, `CassandraTemplate`, and direct `CqlSession`.
- Create a fragment interface, `...Impl` class, and attach them to `CassandraRepository` following conventions.
- Explain how Spring Data composes a repository from multiple fragments and diagnose missing-implementation errors.
- Write custom queries with the proper partition key, use prepared statements, and map results into DTOs.
- Choose where to place paging, consistency, retries, and validation, while understanding multi-table transaction limits.
- Verify a custom fragment using integration tests and realistic error scenarios.

## 1. When Is a Repository Fragment Needed?

Suppose you have an interface:

```java
public interface CourseRepository
        extends CassandraRepository<Course, UUID> {
}
```

Standard CRUD is already provided by Spring Data Cassandra. When a simple query with Cassandra-valid criteria is needed, Spring Data can derive it from the method name; when static CQL must be specified, `@Query` is usually sufficient.

Example query with the full partition key:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface ProgressRepository
        extends CassandraRepository<Progress, ProgressKey> {

    @Query("SELECT * FROM progress_by_student " +
           "WHERE tenant_id = ?0 AND student_id = ?1")
    List<Progress> findProgressForStudent(UUID tenantId, UUID studentId);
}
```

Here, a fragment is not strictly necessary: the CQL statement is fixed, returns entities, and already follows the table's access path. In this example, `progress_by_student` is assumed to have partition key `(tenant_id, student_id)`.

Fragments become useful when **the behavior is no longer a simple static CQL statement**:

| Need | Typically Suitable Choice | Reason |
| --- | --- | --- |
| CRUD by primary key | `CassandraRepository` | Minimal boilerplate, clear mapping |
| Fixed CQL supported by schema | `@Query` on repository | Readable, no implementation class required |
| Build valid query criteria from parameters, returning entities | `CassandraTemplate` / `CassandraOperations` | Leverages mapping and Query API |
| Custom data access behavior exposed through the repository | **Repository fragment** | Separates interface and implementation; composes with default CRUD |
| Set specialized statement options, use paging state, or manual row projection | `CqlSession` inside a fragment | Direct Java Driver and CQL control |
| Non-blocking operations in reactive apps | Reactive repository/template and matching async API | Avoids blocking on the event loop |

**A repository fragment is a way to organize and compose behavior, not a replacement API for `CassandraTemplate` or the Java Driver.** Inside a fragment, the implementation can use templates, the driver, or other dependencies depending on the problem.

## 2. Architecture: A Repository Is a Composition of Fragments

Spring Data generates a proxy for the repository interface. The proxy provides base methods, query methods, and methods coming from custom fragments.

```mermaid
flowchart TD
    S["EnrollmentService"] --> R["EnrollmentRepository (interface)"]
    R --> P["Spring Data repository proxy"]
    P --> B["Default CRUD: CassandraRepository"]
    P --> Q["Query methods: @Query / query derivation"]
    P --> F["Custom fragment: RecentEnrollmentFragment"]
    F --> I["RecentEnrollmentFragmentImpl"]
    B --> M["Spring Data mapping / Cassandra operations"]
    Q --> M
    I --> C["CassandraTemplate or CqlSession"]
    M --> D["Apache Cassandra Java Driver"]
    C --> D
    D --> K["Apache Cassandra cluster"]
```

In the example we are about to build, the service calls `repository.findRecentForStudent(...)` like a normal repository method. Yet its logic is supplied by `RecentEnrollmentFragmentImpl`, **not derived by Spring Data from the method name**.

A fragment typically consists of:

1. **Fragment interface:** describes the additional methods to add to the repository.
2. **Implementation class:** implements the interface and can inject `CassandraTemplate` or `CqlSession`.
3. **Repository interface:** extends both `CassandraRepository` and the fragment interface.
4. **Spring configuration / repository scanning:** discovers the implementation by naming convention and package scope or explicit bean configuration.

Business logic only depends on the repository interface and never calls the implementation class directly.

## 3. Design the Table Around Queries Before Writing the Fragment

API requirement:

```text
GET /tenants/{tenantId}/students/{studentId}/enrollments?limit=20
```

It must return enrollments for **one student within one tenant**, newest first. The Cassandra data model must align with this read direction.

Assume keyspace `learning` already exists:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student (
    tenant_id uuid,
    student_id uuid,
    enrolled_at timestamp,
    course_id uuid,
    enrollment_status text,
    PRIMARY KEY ((tenant_id, student_id), enrolled_at, course_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, course_id ASC);
```

| Component | Meaning |
| --- | --- |
| `(tenant_id, student_id)` | **Composite partition key**: locates enrollments for one student in one tenant |
| `enrolled_at` | First clustering column, descending order |
| `course_id` | Second clustering column, distinguishing enrollments with identical timestamps |
| `enrollment_status` | Regular column, e.g., `ACTIVE`/`CANCELLED` |

Primary CQL that the fragment needs to issue:

```sql
SELECT course_id, enrolled_at, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?
LIMIT ?;
```

The `WHERE` clause includes the **full partition key**. Cassandra can query the target partition without scanning every student. "Newest first" ordering comes from the table's clustering order.

**Do not** use a fragment to force this onto a table partitioned only by `course_id` and add `ALLOW FILTERING` when the query is rejected. A flawed access path must be fixed in the schema/projection, not in a Java wrapper.

### 3.1. What This Table Does Not Solve

If another API asks for "all students enrolled in a course", that query runs in the opposite direction and generally requires a table like `students_by_course` partitioned by `(tenant_id, course_id)`. A fragment can help organize reads/writes, yet **it does not synchronize two tables automatically** or create multi-partition transactions.

If a single student's enrollment count can grow without bound, evaluate partition size, retention, and bucketing strategies. Fragments do not fix hot/large partitions on their own.

## 4. Mapping the Entity and Composite Key

First, map the Cassandra table to enable basic `CassandraRepository` capabilities. The Java examples use modern Java syntax; place public classes in separate files in a real project.

### 4.1. Primary Key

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

    @PrimaryKeyColumn(name = "course_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID courseId;

    protected StudentEnrollmentKey() {}

    public StudentEnrollmentKey(
            UUID tenantId, UUID studentId,
            Instant enrolledAt, UUID courseId) {
        this.tenantId = tenantId;
        this.studentId = studentId;
        this.enrolledAt = enrolledAt;
        this.courseId = courseId;
    }

    // Getters, setters, equals, and hashCode across all key components.
}
```

`@PrimaryKeyClass` and `@PrimaryKeyColumn` separate the partition key from clustering columns. `enrolledAt` and `courseId` must stay stable for the same enrollment; retrying with a new timestamp could create extra rows instead of writing to the same key.

### 4.2. Entity

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("enrollments_by_student")
public class EnrollmentByStudent {

    @PrimaryKey
    private StudentEnrollmentKey key;

    @Column("enrollment_status")
    private String enrollmentStatus;

    protected EnrollmentByStudent() {}

    public EnrollmentByStudent(
            StudentEnrollmentKey key, String enrollmentStatus) {
        this.key = key;
        this.enrollmentStatus = enrollmentStatus;
    }

    public StudentEnrollmentKey getKey() { return key; }
    public String getEnrollmentStatus() { return enrollmentStatus; }

    // Setters or constructor mapping matching project conventions.
}
```

The entity includes only the columns needed for this read model. In a real application, ensure constructor/getter/setter mapping matches your Spring Data Cassandra version rules and add business validation.

### 4.3. DTO Returned from the Fragment

A fragment can return only the columns needed by the API rather than forcing callers to receive the full entity:

```java
import java.time.Instant;
import java.util.UUID;

public record EnrollmentSummary(
        UUID courseId,
        Instant enrolledAt,
        String status) {
}
```

The DTO is the custom method's result type; it is not an entity and does not need `@Table`. On older Java versions without records, replace it with an immutable class.

## 5. Creating the Fragment Interface

The interface name describes **additional behavior**, not a Cassandra table:

```java
import java.util.List;
import java.util.UUID;

public interface RecentEnrollmentFragment {

    List<EnrollmentSummary> findRecentForStudent(
        UUID tenantId, UUID studentId, int limit);
}
```

The method takes both `tenantId` and `studentId` because they form the table's partition key. The `limit` parameter lets the API cap returned rows.

This method is a **custom contract**. You do not need to name it `findByTenantIdAndStudentIdOrderBy...` following query-derivation syntax because execution is handled by the fragment implementation.

### Avoid Oversized Interfaces

A fragment should group a cohesive set of behaviors, such as reading enrollment lists with specialized options. Never build a `CustomEverythingRepository` mixing search, user authentication, email sending, REST calls, and invoice updates. Business workflows belong in services; fragments are a **specialized data-access layer**.

## 6. Implementing the Fragment with the Java Driver

The implementation name must match the interface name plus the default **`Impl`** suffix:

- Interface: `RecentEnrollmentFragment`
- Implementation: `RecentEnrollmentFragmentImpl`

The example below uses a Spring Boot-managed `CqlSession`. The query is prepared once for reuse, and parameters are bound rather than concatenated from input strings.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Repository;

@Repository
public class RecentEnrollmentFragmentImpl
        implements RecentEnrollmentFragment {

    private final CqlSession session;
    private final PreparedStatement findRecent;

    public RecentEnrollmentFragmentImpl(CqlSession session) {
        this.session = session;
        this.findRecent = session.prepare("""
            SELECT course_id, enrolled_at, enrollment_status
            FROM learning.enrollments_by_student
            WHERE tenant_id = ? AND student_id = ?
            LIMIT ?
            """);
    }

    @Override
    public List<EnrollmentSummary> findRecentForStudent(
            UUID tenantId, UUID studentId, int limit) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(studentId, "studentId");

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                "limit must be between 1 and 100");
        }

        BoundStatement statement =
            findRecent.bind(tenantId, studentId, limit);

        ResultSet resultSet = session.execute(statement);
        List<EnrollmentSummary> summaries = new ArrayList<>();

        for (Row row : resultSet) {
            summaries.add(new EnrollmentSummary(
                row.getUuid("course_id"),
                row.getInstant("enrolled_at"),
                row.getString("enrollment_status")
            ));
        }
        return List.copyOf(summaries);
    }
}
```

Explaining each decision:

1. **Inject `CqlSession`; never open a session per request.** The session manages connection pooling, cluster metadata, and driver resources; reusing one session aligns with the application lifecycle.
2. **`PreparedStatement` is prepared once** when the bean initializes. Inputs `tenantId`, `studentId`, and `limit` are bound positionally—never concatenated into the CQL string.
3. **Bounds from 1 to 100** prevent a request from accidentally loading tens of thousands of rows onto the Java heap. The range is an illustrative rule; production chooses limits based on SLAs/load.
4. **`ResultSet` is mapped to `EnrollmentSummary` manually.** When going through `CqlSession` directly, Spring Data does not map `Row` via `MappingCassandraConverter`.
5. **`List.copyOf(...)`** returns an unmodifiable list to callers; it does not turn Cassandra data into an immutable snapshot across requests.
6. **Preparing the query in the constructor requires the schema to already exist.** With `schema-action: none`, apply CQL migrations before starting the application; otherwise preparing the statement can fail startup.

In this example, the CQL includes `LIMIT ?`, so the loop reads at most the requested row count. On a query **without LIMIT**, iterating `ResultSet` can automatically fetch subsequent pages and cause the application to consume far more data than expected.

### Can a Custom Method Have the Same Name as a Derived Query Method?

Yes. If the method is declared by a fragment interface and its implementation is discovered, the repository proxy routes calls to the fragment rather than deriving a query from the method name.

However, when names collide with base repository methods or multiple fragments, tracing which implementation runs becomes harder. Prefer **clear behavioral names, avoiding unnecessary signature collisions**, and write tests that invoke through the repository interface.

### Why Not Create `CqlSession` Inside the Method?

Every `CqlSession` carries initialization overhead and manages multiple connections. Opening/closing a session per request spikes latency and connection churn. A constructor-injected session managed by Spring Boot is the safer standard choice.

## 7. Attaching the Fragment to CassandraRepository

The repository interface extends **both interfaces**: the base repository and the custom fragment.

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface EnrollmentRepository
        extends CassandraRepository<
            EnrollmentByStudent, StudentEnrollmentKey>,
                RecentEnrollmentFragment {
}
```

Spring Data provides methods like `findById`, `save`, and `deleteById`, while wiring in the implementation for `findRecentForStudent`.

The service uses the unified repository:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class EnrollmentQueryService {
    private final EnrollmentRepository repository;

    public EnrollmentQueryService(EnrollmentRepository repository) {
        this.repository = repository;
    }

    public List<EnrollmentSummary> recentForStudent(
            UUID tenantId, UUID studentId, int limit) {
        // Enforce tenant/student authorization at the security/business layer.
        return repository.findRecentForStudent(
            tenantId, studentId, limit);
    }
}
```

The service does not inject `RecentEnrollmentFragmentImpl`; it only depends on the repository contract. You also do not need to subclass `SimpleCassandraRepository` just to add a specialized query method.

### Package Layout

An illustrative layout:

```text
com.example.learning.enrollment/
  EnrollmentByStudent.java
  StudentEnrollmentKey.java
  EnrollmentSummary.java
  RecentEnrollmentFragment.java
  RecentEnrollmentFragmentImpl.java
  EnrollmentRepository.java
  EnrollmentQueryService.java
```

Under Spring Data's standard discovery mechanism, the implementation must be found within the repository scan scope with **fragment interface name + `Impl` suffix**. The package layout above keeps this easy to follow.

**The fragment implementation does not strictly require `@Repository`** if Spring Data discovers it by convention and registers a bean, though the annotation makes bean intent explicit in example setups. Under manual configuration or when multiple implementations share a name, avoid ambiguous bean definitions.

### Spring Boot Requirements

When using `spring-boot-starter-data-cassandra`, repository scanning is usually auto-configured from the application package. If repositories sit outside the scan scope, configure `@EnableCassandraRepositories` with appropriate base packages. Never use that annotation merely to mask a misplaced package path.

Example connection configuration:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: learning
    schema-action: none
```

The datacenter name must match the actual cluster. Production requires credentials/TLS/secrets per infrastructure and should manage schema via separate migrations.

## 8. Can a Fragment Be Implemented Using CassandraTemplate?

**Yes.** When the behavior still operates on **Java entities** and only needs to construct queries with Cassandra-valid criteria, `CassandraTemplate` or `CassandraOperations` is a strong fit because it uses mapping metadata to map results.

Example alternative logic inside another fragment implementation, assuming `CassandraTemplate template` is injected:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public List<EnrollmentByStudent> findRowsForStudent(
        UUID tenantId, UUID studentId, int limit) {

    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid limit");
    }

    Query query = Query.query(
            Criteria.where("tenant_id").is(tenantId))
        .and(Criteria.where("student_id").is(studentId))
        .limit(limit);

    return template.select(query, EnrollmentByStudent.class);
}
```

This is an **illustrative snippet placed inside a class already holding a `template` field**, not a complete Java class. Check Query/Criteria APIs against your project's Spring Data Cassandra version.

Comparison:

| Criterion | `CassandraTemplate` in Fragment | `CqlSession` in Fragment |
| --- | --- | --- |
| Results | Spring Data entity mapping | Manual `Row` reading or developer-chosen mapper/codec |
| Queries | Spring Data Query API or supported operations | Manual CQL, prepared/bound statements |
| Advanced statement options | Depends on Spring Data API support | Direct access to Java Driver options |
| Custom conversions | Participates in Spring Data mapping path | Does not automatically use `CassandraCustomConversions` |
| CQL flexibility | Convenient for entity-oriented queries | Ideal when specialized CQL/driver options are needed |
| Coding effort | Usually less mapping boilerplate | Developer owns binding, mapping, and result bounds |

Both approaches are valid as long as the CQL **matches partition key and clustering restrictions**. Choose based on actual needs, not a habit of "custom means abandoning Spring Data".

### Do Not Create Two Implementations for the Same Fragment in a Real App

The main example uses `RecentEnrollmentFragmentImpl` with `CqlSession`. The template snippet above is an **educational alternative**, not a request to add a second bean for the same interface. If multiple implementations satisfy one fragment without explicit configuration, bean resolution becomes ambiguous and startup may fail.

## 9. How Do Fragments Differ from a Custom Base Repository?

Some projects want every repository to share common behavior, such as a data-access auditing policy. In that case, consider a **custom repository base class** configured via `repositoryBaseClass` or an appropriate factory. That is a different need from a fragment.

| Repository Fragment | Custom Base Repository |
| --- | --- |
| Only repositories that **extend the fragment interface** receive the behavior | Affects all repositories within the configured scope |
| Organized by small capabilities; multiple fragments can be composed | Modifies/wraps shared base implementation behavior |
| Easy to test in isolation per capability | Must assess impact across all repositories |
| Usually sufficient for custom queries, DTOs, custom paging/driver logic | Consider only when base mechanics genuinely must change globally |

Never subclass `SimpleCassandraRepository` just to add a single `findRecentForStudent` method. That unnecessarily couples code to internal implementations.

### Can Fragments Be Reused?

You can create a fragment whose contract and implementation work across multiple repositories, provided entities, schemas, and APIs are genuinely compatible. However, sharing a method name does not guarantee tables share the same partition key; avoid writing a generic fragment and applying it blindly to every entity without checking key types and query paths.

### When a Repository Has Multiple Fragments

Example:

```java
public interface EnrollmentRepository
        extends CassandraRepository<EnrollmentByStudent, StudentEnrollmentKey>,
                RecentEnrollmentFragment,
                EnrollmentMaintenanceFragment {
}
```

`EnrollmentMaintenanceFragment` needs its own interface and implementation following the same convention. Avoid letting two fragments declare **identical method signatures**, as precedence can depend on declaration order or composition rules and cause maintenance surprises.

Spring Data prioritizes custom fragments over base repository methods when signatures match. Overriding a core method like `save` requires clear justification, thorough testing, and documented semantics.

## 10. Paging, LIMIT, and Performance Inside Fragments

### 10.1. LIMIT Is Not Offset Pagination

In the `LIMIT ?` example, the CQL **caps total rows** fetched by that request, such as the first 20 rows. It does not provide "page 2" or random jumps to page 100 via an offset.

Cassandra paginates via **paging state**: the driver fetches the next page of the **exact same query and bound parameters**. Spring Data offers corresponding paging abstractions; the Java Driver offers APIs managing page size and paging state. Use the right API for synchronous, asynchronous, or reactive execution.

Distinguish clearly:

| Concept | Effect | What It Does Not Mean |
| --- | --- | --- |
| `LIMIT 50` | Caps maximum total rows returned | Not `OFFSET 0..50` |
| Page size = 50 | Target rows returned per page by the driver | Does not guarantee iterating reads only 50 rows total |
| Paging state | Token to resume reading from the same query/bound values | Not an arbitrary page number |
| Clustering order | Row ordering **within a partition** | Not arbitrary cluster-wide sorting |

If you need a "Load more" API, add a contract such as `RecentEnrollmentPage` containing `items` and `nextPageToken`; the implementation uses paging state/driver or Spring Data options properly. Never return `Page<T>` implying total page counts unless data counting and its cost have been designed.

### 10.2. Paging State Is Context-Bound

A paging token must be used with the exact same CQL and bound parameters, including the partition key and related filters. Never:

- Use student A's token to read student B's data.
- Reuse a token after changing the `SELECT` statement or filter predicates.
- Expose or decode raw tokens without controls on public APIs.
- Assume data stays immutable between two page fetches.

API-returned tokens should enforce versioning, user scope, authorization, and validity checks. When data changes during pagination, accept or handle records appearing/disappearing across pages per product contract.

### 10.3. Do Not Turn a Fragment into "Query Anything"

A fragment method accepting many optional filters does not mean Cassandra can arbitrarily query regular columns across all partitions. Signatures like:

```text
findRecent(status=?, titleContains=?, from=?, tenant=?)
```

must be designed around **allowed queries**. If only `tenant_id` is known without `student_id`, `enrollments_by_student` cannot route directly to one partition. Evaluate query-aligned tables, intentional indexing, or dedicated search engines.

`ALLOW FILTERING` is not a default remedy for designs missing a partition key.

## 11. Consistency, Transactions, Retries, and Fragment Limits

A repository fragment can execute multiple consecutive statements, yet **bundling multiple statements in one Java method does not turn them into a general ACID transaction**.

Suppose an enrollment event must update two tables:

```text
EnrollmentService
  -> repository fragment method
       -> INSERT enrollments_by_student
       -> INSERT students_by_course
```

If the first statement succeeds and the second times out, the application must handle having one projection out of sync. `@Transactional` must not be assumed to roll back across multiple Cassandra partitions/tables like an RDBMS transaction.

Options to evaluate:

- Use a source of truth and durable events to update read tables with retries and reconciliation.
- Keep primary key values stable so a retry does not create a duplicate row.
- Distinguish timeouts from "definitely not written": Cassandra may have applied the mutation even though the client timed out.
- Use LWT/conditional updates when genuine compare-and-set is required, understanding its cost and semantic scope.
- Use Cassandra batches only when semantics and limits fit; never treat multi-partition logged batches as fully isolated SQL transactions or a speedup trick.

### Where Should Consistency Level Be Set?

Consistency can be configured via driver execution profiles or statements, plus certain Spring Data options. A fragment using `CqlSession` can control statement-level options, yet **must not hardcode `LOCAL_ONE` or `LOCAL_QUORUM` carelessly**.

Consistency choices must follow replication factor, datacenter layout, read/write requirements, and SLAs. Changing consistency does not change the partition key and does not synchronize two projection tables.

### Reactive Code Must Never Call Blocking Driver APIs

If the application uses `ReactiveCassandraRepository`/`ReactiveCassandraTemplate`, never call synchronous `CqlSession.execute(...)` inside a blocking-sensitive reactive pipeline. A reactive fragment requires an async/reactive driver contract and implementation, such as returning `Mono`/`Flux` with proper backpressure and paging.

## 12. Testing Repository Fragments

**Unit testing the fragment implementation** verifies validation, mapping, and branching logic. Yet to confirm Spring Data actually wires the fragment into the repository proxy, you need **integration tests** against an isolated test Cassandra instance (e.g., Testcontainers) with a real Spring context.

### 12.1. Testing Through the Real Path

An essential test:

1. Start an isolated test Cassandra instance and create `learning.enrollments_by_student` via CQL script.
2. Boot the Spring Boot context containing `EnrollmentRepository` and `RecentEnrollmentFragmentImpl`.
3. Seed two rows in the **same `(tenantId, studentId)` partition** with different `enrolled_at` timestamps.
4. Call **`EnrollmentRepository.findRecentForStudent(...)`**, not the implementation class directly.
5. Assert newest-first order, limit enforcement, and DTO mapping.
6. Verify a second student does not read data belonging to the first student.
7. Delete only the created test partition rather than scanning/wiping other data.

Example test body assuming `repository` and `session` are injected, the schema is initialized, and tests use an isolated keyspace:

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import static org.assertj.core.api.Assertions.assertThat;

UUID tenantId = UUID.randomUUID();
UUID studentId = UUID.randomUUID();
UUID oldCourseId = UUID.randomUUID();
UUID newCourseId = UUID.randomUUID();

String insertCql = """
    INSERT INTO learning.enrollments_by_student
       (tenant_id, student_id, enrolled_at, course_id, enrollment_status)
    VALUES (?, ?, ?, ?, ?)
    """;

try {
    session.execute(SimpleStatement.newInstance(
        insertCql,
        tenantId, studentId, Instant.parse("2026-11-01T09:00:00Z"),
        oldCourseId, "ACTIVE"));

    session.execute(SimpleStatement.newInstance(
        insertCql,
        tenantId, studentId, Instant.parse("2026-11-24T09:00:00Z"),
        newCourseId, "ACTIVE"));

    List<EnrollmentSummary> latest =
        repository.findRecentForStudent(tenantId, studentId, 1);

    assertThat(latest)
        .extracting(EnrollmentSummary::courseId)
        .containsExactly(newCourseId);
} finally {
    session.execute(SimpleStatement.newInstance(
        "DELETE FROM learning.enrollments_by_student " +
        "WHERE tenant_id = ? AND student_id = ?",
        tenantId, studentId));
}
```

This is a **test snippet inside a configured integration test**, not a complete Java test class. The `INSERT` statements share the same partition key with distinct clustering timestamps. Calling through the repository proxy simultaneously verifies composition wiring and result mapping.

The test suite must create the keyspace/table before the fragment bean prepares statements; with Testcontainers, use an appropriate CQL init script. Never point tests at a production cluster or hardcode shared UUIDs that collide across parallel test runs.

### 12.2. Test Cases to Include

| Test Case | Outcome to Verify |
| --- | --- |
| Repository proxy initialization | Spring finds the fragment implementation without trying to derive the custom method |
| No enrollments | Returns an empty list without failing on absent `Row` |
| Multiple rows in same partition | Accurate clustering order |
| Limit = 1, 20, 100 | Matching count and valid inputs accepted |
| Limit = 0 or 101 | Rejected per fragment contract |
| Null `tenantId` or `studentId` | Rejected before sending CQL |
| Two different students | No data leakage across partitions |
| Null status | DTO represents missing value per business rules |
| Queries under heavy load | Does not accidentally traverse the entire partition |
| Multi-page paging (if supported) | Keeps identical CQL/bound parameters and valid tokens |
| Timeout/retry errors | Defined behavior, never infinite retries by default |
| Query on new table | CQL matches current schema/migrations |

### 12.3. Unit Tests Do Not Prove Wiring

Even if a unit test calls directly:

```java
new RecentEnrollmentFragmentImpl(session)
    .findRecentForStudent(tenantId, studentId, 20);
```

and the method passes, Spring Data may still **fail to discover** the implementation when initializing the repository: e.g., wrong class name, package outside scan scope, or repository forgetting to extend the fragment interface.

Only integration tests calling **`EnrollmentRepository`** verify both wiring and CQL. For the Java Driver, use real Cassandra in integration tests; mocking all of `CqlSession` and `Row` does not validate real CQL syntax or semantics.

## 13. Common Errors and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Spring fails to create repository due to `findRecentForStudent` | Fragment implementation not found; method treated as derived query | Verify repository extends fragment, `...Impl` naming, and package scanning |
| Repository call runs an unexpected implementation | Multiple fragments/beans share signatures or collide | Avoid signature collisions; clarify ordering and bean registration |
| `No qualifying bean of type CqlSession` | Boot Cassandra infrastructure unconfigured or auto-configuration overridden | Check starter, connection config, and created beans |
| `InvalidQueryException`, missing table/keyspace | Migrations have not run or pointing to wrong keyspace | Verify schema, keyspace, and deployment order |
| Query missing partition key | Fragment uses CQL incompatible with schema | Design query-driven tables; do not tack on `ALLOW FILTERING` |
| Results in wrong order | Clustering order mismatches API or query expects a different sort | Check `PRIMARY KEY` and `CLUSTERING ORDER BY` |
| Entity mapping fails while direct driver works | `CqlSession` bypasses Spring Data mapping converters | Check entity annotations, converters, and choose the right mapping path |
| Some requests return too many rows | Missing limit; iterating `ResultSet` fetches multiple pages | Set LIMIT/page size and enforce API bounds |
| Subsequent page is wrong | Paging state used with a different query/parameters | Preserve query context and validate tokens |
| Changing consistency does not align two tables | Consistency governs per-operation replicas, not two projections | Design retries, reconciliation, and source of truth |
| Reactive repository calls a blocking fragment | Calling synchronous `CqlSession.execute` inside a reactive path | Switch to appropriate async/reactive driver APIs |
| Custom query logic dumped in service instead of fragment | Unclear separation of data access and business orchestration | Move CQL/mapping access to fragment, orchestration to service |
| Using `findAll` to "filter in Java" | Unnecessarily scans entire table/partitions | Build a query-driven model keyed by partition key |

### Short Debugging Workflow

1. **Check the repository interface:** does it extend the exact fragment interface?
2. **Check the implementation:** does the class implement the interface with matching method signatures and the right naming suffix?
3. **Check packages/beans:** does repository scanning cover the implementation, and are there duplicate beans?
4. **Check the schema:** do keyspace, table, partition key, and clustering order match the code?
5. **Check the actual CQL:** does the query supply the full partition key, bind valid types, and enforce sensible limits?
6. **Check driver and cluster:** timeouts, consistency, page size, connection metrics, and node load.
7. **Write an integration test through the repository proxy** to lock down expected behavior.

## 14. Extension Scenario: Adding a Conditional Write Fragment

Suppose you need a business operation "cancel enrollment" only when its current status is `ACTIVE`. You can declare another fragment:

```java
public interface EnrollmentCommandFragment {
    boolean cancelIfActive(StudentEnrollmentKey key);
}
```

An implementation can use a CQL conditional update with `IF`, such as:

```sql
UPDATE learning.enrollments_by_student
SET enrollment_status = 'CANCELLED'
WHERE tenant_id = ? AND student_id = ?
  AND enrolled_at = ? AND course_id = ?
IF enrollment_status = 'ACTIVE';
```

Conditional statements use Cassandra's LWT/compare-and-set mechanism. They carry different costs and semantics than ordinary updates; always inspect **`[applied]`** rather than relying solely on execution not throwing an exception.

If `students_by_course` must also stay in sync, an LWT on the first table **does not create an ACID transaction across all tables**. The service still needs a projection update and error-handling workflow. Fragments only encapsulate data-access behavior; business-level consistency must be designed separately.

Each fragment can expose clearly named APIs like `cancelIfActive`, rather than overriding `save` and altering data-saving semantics for unrelated screens.

## 15. Repository Fragment Design Checklist

- [ ] Confirmed the query cannot be cleanly expressed by a simple `@Query` method.
- [ ] Defined a **fragment interface** containing only methods belonging to the same behavioral group.
- [ ] Created **`<FragmentInterface>Impl`** within the package/bean scope discovered by Spring Data.
- [ ] Repository interface **extends the fragment** and `CassandraRepository`.
- [ ] Services depend on the repository interface, never coupling directly to the implementation class.
- [ ] CQL obeys the table's partition key and clustering restrictions.
- [ ] Parameters are bound rather than concatenated into CQL strings.
- [ ] Result limits/page sizes are enforced; pagination is added if the API requires it.
- [ ] If using `CqlSession`, explicit `Row` mapping is present; if using templates, converters/mappings are configured consistently.
- [ ] Accounted for upserts, timeouts, retries, consistency, LWT, and multi-table sync where needed.
- [ ] Integration tests invoke through the **repository proxy** on real Cassandra, not just unit tests of the implementation class.
- [ ] CQL schema is managed prior to startup; tables are never altered ad-hoc inside fragments.
- [ ] Evaluated tenant access controls, sensitive data logging, and API load limits.
- [ ] Never assumed `@Transactional` turns multiple Cassandra statements into a relational transaction.
- [ ] Never placed blocking driver calls inside a reactive pipeline.

## 16. Practical Exercise

A learning system has the table:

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

The team wants to add a custom method:

```text
findProgressForStudent(tenantId, studentId, onlyStarted, maxRows)
```

When `onlyStarted = true`, the API returns only courses with at least one completed lesson; when `onlyStarted = false`, it returns the student's courses.

Answer the following:

1. When `onlyStarted = false`, what is the CQL query's partition key?
2. Should you directly write `SELECT ... WHERE tenant_id=? AND student_id=? AND completed_lessons > 0` on this table without another index or schema?
3. If filtering `completed_lessons > 0` involves small load within a single partition, what read/filter approach might the app consider? Under high load, how would a different model help?
4. What naming conventions should the fragment interface and implementation class follow?
5. Which interfaces must the repository interface extend so services can call the method?
6. If you only need a single fixed CQL query by partition key, why might `@Query` be simpler than a fragment?
7. When using `CqlSession`, does a fragment automatically apply Spring Data's `CassandraCustomConversions`?
8. Does `maxRows` automatically provide the next page? If not, what additional contract does the API need?
9. If a service calls two fragments to update two tables, does it get a multi-table ACID transaction simply by sitting in one Java method?
10. Which test catches Spring Data failing to locate `...Impl` even when unit tests of the implementation pass?

**Hint:** querying `progress_by_student` requires both `(tenant_id, student_id)`. Do not assume Cassandra efficiently filters `completed_lessons > 0` because it is a regular column; if the partition is small, reading bounded rows for one student and filtering in code may be viable. Under high load and frequent filtering, design a query-aligned read table or suitable index. A fragment consists of an interface + `Impl`-suffixed implementation, and the repository extends the fragment; tests must invoke through the repository proxy. LIMIT does not replace paging state; multi-table operations require dedicated handling.

## Key Takeaways

**Repository fragments extend `CassandraRepository` with custom data-access behavior organized into a separate interface and implementation.** Spring Data merges fragments with CRUD/query methods via the repository proxy so services consume a single clean contract.

**Fragments do not replace CassandraTemplate or the Java Driver; they are where you use those tools.** Pick templates when convenient entity mapping helps, or `CqlSession` when fine-grained CQL/statement control is required and manual `Row` mapping is acceptable.

Most importantly, **CQL inside a fragment must still follow the distributed data model**: full partition keys, sound clustering, stateful paging, bounded load, appropriate consistency, and intentional multi-projection writes. Creating an `...Impl` class neither makes a poorly modeled query fast nor conjures ACID transactions.

### References

- [Spring Data Commons — Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html)
- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/repositories.html)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Apache Cassandra Java Driver — Prepared Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/)
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/)
