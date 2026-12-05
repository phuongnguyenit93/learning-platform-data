# Reading, Entity Conversion, and Statement Construction Stages

In **Spring Data Cassandra**, a simple call such as `repository.findById(key)` or `repository.save(entity)` often hides many steps: looking up entity metadata, generating CQL suited to the key and table, binding Java values into Cassandra types, sending the statement through the Java Driver, receiving a `Row`, reconstructing the domain object, and possibly triggering **entity callbacks** or **auditing**.

Looking only at the repository layer, developers easily mistakenly assume that Cassandra "stores Java objects directly," that `save` is always an `INSERT` in the relational sense, or that the `@LastModifiedDate` field is the timestamp used to resolve conflicts between replicas. None of those three assumptions is accurate.

This lesson belongs to the **Entity Lifecycle and Auditing** chapter in the **SPRING_DATA_CASSANDRA** module: accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL queries, while focusing on query-driven table design, partition keys, consistency, paging, and distributed data model performance. The core focus of this lesson is **"Reading, Entity Conversion, and Statement Construction Stages"** — from the Java API down to CQL, and back.

> **Principle:** Mapping is the process of converting **Java object ↔ CQL data**; statement construction is the process of building the **command/parameters sent to Cassandra**; auditing is the process of populating business metadata such as the creator or modification time. The three tasks are related, yet **not identical**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Draw both the **read** and **write** pipelines of Spring Data Cassandra, stating the roles of the repository, `CassandraTemplate`, converter, statement, and `CqlSession`.
2. Distinguish **metadata mapping** (`@Table`, `@PrimaryKey`, `@Column`) from the concrete entity data in each request.
3. Explain how Spring Data maps a `Row` to an object and an object to CQL values when executing a mutation.
4. Distinguish **construction of a CQL statement** from **execution of that statement**.
5. Know when callbacks/auditing can mutate an entity and why you should not infer exact detailed ordering without verifying the version.
6. Configure `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` within the supported auditing scope.
7. Explain why auditing fields are **ordinary data columns**, distinct from Cassandra's internal **write timestamp**.
8. Analyze the impact of `null`, converters, partial projections, and primary keys on the CQL statement actually generated.
9. Compare the execution paths of `CassandraRepository`, `CassandraTemplate`, `CqlTemplate`, and direct `CqlSession`.
10. Understand the difference between callbacks in synchronous and reactive access, avoiding blocking I/O inside callbacks.
11. Write integration tests verifying CQL/schema, mapping, auditing, and stored data against a real Cassandra instance.
12. Use a diagnostic checklist when an entity is read incorrectly, auditing does not run, or a statement causes unintended side effects.

## 2. Overview Map: Two Data Directions

An application typically flows from the **API/service** down to Cassandra on writes and in the reverse direction on reads.

```mermaid
flowchart TD
    A["Service / Repository / CassandraTemplate"] --> B{"READ or WRITE?"}
    B -->|"READ"| R1["Locate table, key, query metadata"]
    R1 --> R2["Build SELECT statement + bind parameters"]
    R2 --> R3["Java Driver executes CQL"]
    R3 --> R4["Rows from Cassandra"]
    R4 --> R5["MappingCassandraConverter: Row → entity"]
    R5 --> R6["Read callbacks/events if supported"]
    R6 --> R7["Entity / DTO for caller"]
    B -->|"WRITE"| W1["Entity + metadata + input validation"]
    W1 --> W2["Auditing / before-convert callbacks"]
    W2 --> W3["Mapping conversion: Java values → CQL values"]
    W3 --> W4["Build INSERT/UPDATE/DELETE + bind parameters"]
    W4 --> W5["Driver executes mutation"]
    W5 --> W6["After-save callbacks/events if applicable"]
    W6 --> W7["Return result to caller"]
```

This diagram is a **conceptual model**. Depending on the Spring Data Cassandra version, template/repository operation, callbacks, and statement API, metadata evaluation, conversion, and partial statement construction may interleave. **Do not treat this diagram as an absolute ordering guarantee for every internal method**.

### 2.1. Core Components

| Component | Core Role | Should Not Be Understood As |
| --- | --- | --- |
| `CassandraRepository` | Entity CRUD/query API | Cross-partition ACID transaction manager |
| `CassandraTemplate` / `CassandraOperations` | Executes mapping-aware operations | Plain Java Driver without metadata |
| `CassandraMappingContext` | Metadata about entities, tables, properties, and keys | Actual storage of row data |
| `MappingCassandraConverter` / `CassandraConverter` | Converts Row/entity and CQL values | Engine that automatically redesigns partitions |
| `CassandraCustomConversions` | Registers custom read/write type conversions | Automatically fixing an incorrect CQL schema |
| Internal statement builder | Builds `SELECT`, `INSERT`, `UPDATE`, `DELETE` structures | Guarantee that every query is a prepared statement |
| `CqlSession` / Java Driver | Binding, execution, paging, consistency, timeout | Entity auditor |
| Entity callbacks/events | Intercept/observe supported lifecycle milestones | Transaction rollback or durable audit log |
| Auditing | Populates `created_at`, `updated_at`, `created_by`... | Write timestamp used for Cassandra LWW |

### 2.2. Two Meanings of "Conversion"

In a read path, there are at least two layers of conversion:

1. **CQL protocol → Driver value**: The Java Driver decodes bytes according to the CQL type, for example `uuid` to `UUID` and `timestamp` to `Instant`.
2. **Driver Row → domain entity**: Spring Data uses mapping metadata, constructors, property access, and custom conversions to create `EnrollmentByStudent`.

Do not merge these two layers into "Cassandra automatically deserializes Java entities." Cassandra stores columns/values according to the CQL schema; Java entities exist only on the application side.

## 3. Running Example: Course Enrollment Table

Suppose a learning platform has two requirements:

- Read recent enrollments of a student within a tenant.
- Write an enrollment along with creation/modification metadata for application auditing.

CQL table:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student (
    tenant_id uuid,
    student_id uuid,
    enrolled_at timestamp,
    enrollment_id uuid,
    course_id uuid,
    enrollment_status text,
    created_at timestamp,
    updated_at timestamp,
    created_by text,
    updated_by text,
    PRIMARY KEY ((tenant_id, student_id), enrolled_at, enrollment_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, enrollment_id ASC);
```

| Column | Type | Role |
| --- | --- | --- |
| `tenant_id` | `uuid` | Partition key 1 |
| `student_id` | `uuid` | Partition key 2 |
| `enrolled_at` | `timestamp` | Clustering 1, newest first |
| `enrollment_id` | `uuid` | Clustering 2, tie-breaker for events |
| `course_id` | `uuid` | Regular column |
| `enrollment_status` | `text` | Business status |
| `created_at`, `updated_at` | `timestamp` | Audit timestamps stored as regular data |
| `created_by`, `updated_by` | `text` | Business actor identifiers |

**Key point:** `created_at`/`updated_at` exist in the CQL schema as regular columns. They are **not** system metadata automatically inferred from the moment a replica writes a mutation.

### 3.1. Query-Driven Partition Design

Primary key:

```text
PRIMARY KEY (
  (tenant_id, student_id),  -- two partition key components
  enrolled_at,              -- clustering 1
  enrollment_id             -- clustering 2
)
```

Valid read path:

```sql
SELECT enrollment_id, course_id, enrolled_at, enrollment_status,
       created_at, updated_at, created_by, updated_by
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND student_id = ?
LIMIT 20;
```

Spring Data can generate statements from repository methods, but **you must not assume** the framework automatically fixes a query missing a partition key. Routing capability and performance come primarily from the **CQL schema, partition restrictions, clustering ranges, and workload**.

## 4. Mapping Metadata: How Does Spring Data View an Entity?

We have a composite key:

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class EnrollmentKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "student_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID studentId;

    @PrimaryKeyColumn(
        name = "enrolled_at",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED)
    private Instant enrolledAt;

    @PrimaryKeyColumn(
        name = "enrollment_id",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED)
    private UUID enrollmentId;

    protected EnrollmentKey() {
    }

    // Add constructors, getters/setters, equals, and hashCode
    // based on the ENTIRE primary key in actual source code.
}
```

This class illustrates mapping; to compile and run for real, you must add constructors, accessors, and `equals/hashCode`. The key components identify a row; do not change `enrolledAt` when you only intend to update `enrollment_status`.

### 4.1. Entity Containing Auditing Fields

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Transient;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("enrollments_by_student")
public class EnrollmentByStudent {

    @PrimaryKey
    private EnrollmentKey key;

    @Column("course_id")
    private UUID courseId;

    @Column("enrollment_status")
    private String enrollmentStatus;

    @CreatedDate
    @Column("created_at")
    private Instant createdAt;

    @LastModifiedDate
    @Column("updated_at")
    private Instant updatedAt;

    @CreatedBy
    @Column("created_by")
    private String createdBy;

    @LastModifiedBy
    @Column("updated_by")
    private String updatedBy;

    @Transient
    private String displayLabel;

    protected EnrollmentByStudent() {
    }

    // Constructors, getters/setters, or persistence constructor
    // completed according to the project's immutability/mutability policy.
}
```

Mapping links `EnrollmentByStudent` to the table and column names. `@Transient` indicates that `displayLabel` does not participate in persistence as a regular mapped property.

**Do not assume a `display_label` column exists in CQL** just because the Java class has a field with that meaning. Columns and properties match only when mapping and schema are declared consistently.

### 4.2. At Which Stages Is Metadata Used?

Metadata helps determine:

- The table/UDT corresponding to a class.
- Columns marked as primary keys, their ordinal, and partition/clustering type.
- The CQL column name for each property.
- Constructor/property access when reading an entity.
- Which values require type conversion on write or read.
- Which properties are ignored.
- Which fields carry auditing annotations.
- How to structure a query/statement when operating on an entity.

Metadata is a **description**. It does not execute queries on its own and does not represent a snapshot of Cassandra data.

### 4.3. Schema–Entity Mismatches

Common errors:

| Mismatch | Symptom |
| --- | --- |
| `course_id` is actually `text` while Java uses `UUID` | Codec/conversion error or unmappable data |
| Java mapping mistakenly marks `tenant_id` as clustering | Statement routes incorrectly or CQL error |
| Missing suitable constructor/accessor | Cannot instantiate entity on read |
| Java field named differently without `@Column` | Reads `null` or driver/server reports missing column |
| Entity has auditing fields but CQL table lacks columns | Insert/update/read fails along the statement path |
| Full key is regenerated on update | Creates a new row instead of updating the existing row |

Do not fix schema mismatches by adding `ALLOW FILTERING` or changing page size. Fix the mapping, migration, or query at its root cause.

## 5. READ Path: From Java Call to SELECT

Consider:

```java
EnrollmentByStudent entity =
    cassandraTemplate.selectOneById(
        key, EnrollmentByStudent.class);
```

This example assumes an injected `CassandraTemplate cassandraTemplate` and a fully constructed `EnrollmentKey key`.

Conceptual stages:

1. **Confirm entity class/id:** Spring Data verifies that `EnrollmentByStudent` has mapping metadata.
2. **Determine table and key:** From `@Table` and `@PrimaryKey`/`@PrimaryKeyClass`.
3. **Build SELECT statement:** Conditions matching the full primary key.
4. **Convert/bind key:** Convert `UUID` and `Instant` into corresponding CQL values.
5. **Send to driver:** `CqlSession` executes with the configured consistency/profile.
6. **Receive result:** The driver returns a `Row` or set of `Rows`.
7. **Convert Row to entity:** The Spring Data converter uses mapping metadata.
8. **Emit lifecycle signals if supported:** Callbacks/events on the read path.
9. **Return entity:** The caller receives the Java object, or `null`/empty result depending on the API.

### 5.1. Read Path Diagram

```mermaid
sequenceDiagram
    participant S as Service
    participant T as CassandraTemplate
    participant M as Mapping metadata / converter
    participant D as Java Driver
    participant C as Cassandra

    S->>T: selectOneById(key, EnrollmentByStudent.class)
    T->>M: Resolve table + primary key mapping
    T->>D: SELECT statement / bind CQL values
    D->>C: Execute SELECT
    C-->>D: Result page (Rows)
    D-->>T: Row
    T->>M: Row → entity materialization
    M-->>T: EnrollmentByStudent
    T-->>S: Entity (via callbacks if applicable)
```

The diagram emphasizes **responsibilities**, without trying to depict the exact call order of private/internal classes. In a specific Spring Data version, statement creation and the converter may share metadata or be invoked at different steps.

### 5.2. Reading via Repository

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface EnrollmentRepository
        extends CassandraRepository<EnrollmentByStudent, EnrollmentKey> {
}
```

Then:

```java
Optional<EnrollmentByStudent> result =
    repository.findById(key);
```

A repository provides an abstraction for querying and mapping, but it **does not eliminate the Driver → Row → Converter steps** for queries returning entities.

### 5.3. Reading a List by Partition

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.Query;

public interface EnrollmentRepository
        extends CassandraRepository<EnrollmentByStudent, EnrollmentKey> {

    @Query("""
        SELECT *
        FROM learning.enrollments_by_student
        WHERE tenant_id = ?0 AND student_id = ?1
        LIMIT 20
        """)
    List<EnrollmentByStudent> recent(
        UUID tenantId, UUID studentId);
}
```

With this method, the statement is explicitly defined in `@Query` rather than derived solely from the method name. Still, the resulting `Row` objects must map cleanly to the entity properties.

**`@Query` does not automatically run auditing on read-only operations.** Auditing fields are simply columns being selected and converted into Java values.

## 6. Building a SELECT Statement vs. Executing a SELECT

A CQL statement can be constructed before opening any network request.

```text
Statement construction:
    SELECT ... FROM ...
    WHERE tenant_id = ? AND student_id = ?

Statement binding:
    tenant_id = T1
    student_id = S1

Execution:
    Driver sends CQL to the coordinator
    Cassandra handles consistency, replica reads, and paging

Materialization:
    Driver Row → Spring Data entity
```

Understanding this boundary helps answer:

- Which CQL query is actually being sent?
- Which key values are bound?
- Does the statement include a `LIMIT` or clustering range?
- What is the consistency level?
- Did the converter fail **before** or **after** the query succeeded?
- Is the query fast while mapping millions of rows causes JVM slowdown?

### 6.1. CQL Is Not a JPQL/SQL Join

Spring Data Cassandra does not generate JOINs for entity graphs like a relational ORM. Having an object-typed Java field does not make Cassandra treat it as a foreign key relation.

If a service needs to read an enrollment along with a course title, it typically uses appropriate **query-driven tables**, or executes two queries and combines them in the application. Statement creation follows CQL and the schema, without turning Cassandra into an RDBMS.

### 6.2. Statements Can Be SimpleStatement or Prepared/Bound

Java Driver 4.x provides forms such as `SimpleStatement`, `PreparedStatement`, and `BoundStatement`. Spring Data uses the statement construction and execution mechanisms of the version in use.

**Do not assert that every repository call always creates a `PreparedStatement` or that every query is server-prepared.** If proof is required, observe query metrics/traces or inspect behavior on the actual dependency versions.

At a lower level, this is explicit:

```java
PreparedStatement prepared = session.prepare("""
    SELECT course_id, enrolled_at, enrollment_id, enrollment_status
    FROM learning.enrollments_by_student
    WHERE tenant_id = ? AND student_id = ?
    LIMIT 20
    """);

BoundStatement bound =
    prepared.bind(tenantId, studentId);

ResultSet rows = session.execute(bound);
```

This code belongs inside a class with `CqlSession session` and appropriate imports. It uses the Java Driver directly; **it does not invoke the Spring Data entity converter**.

## 7. Row → Entity: Conversion on Read

When Cassandra responds, the Java Driver holds a `Row` containing CQL values matching the query projection.

Example row:

```text
tenant_id          uuid       T1
student_id         uuid       S1
enrolled_at        timestamp  2026-11-25T09:30:00Z
enrollment_id      uuid       E1
course_id          uuid       C1
enrollment_status  text       ACTIVE
created_at         timestamp  2026-11-25T09:30:00Z
updated_at         timestamp  2026-11-25T09:30:00Z
created_by         text       student-service
updated_by         text       student-service
```

Spring Data needs to:

1. Choose the target entity type.
2. Identify the appropriate constructor/factory.
3. Extract columns present in the `Row`.
4. Decode the Java type of each value (with driver support).
5. Apply custom reading conversions if registered.
6. Populate properties or constructor parameters.
7. Finish entity materialization; run read callbacks/events if the path supports them.

### 7.1. Driver Types Are Not Always Domain Types

| CQL Type | Common Java Driver Type | What the Domain May Want |
| --- | --- | --- |
| `uuid` | `UUID` | `UUID` or value object |
| `text` | `String` | `String` or enum/value object |
| `timestamp` | `Instant` | `Instant` or time wrapper |
| `date` | `LocalDate` | `LocalDate` |
| `list<text>` | `List<String>` | Collection with domain rules |
| `frozen<udt>` | `UdtValue` | Nested domain type, if supported by mapping |

Custom converters bridge the gap between **CQL types** and **Java domain types**. They cannot fix a query missing a partition key or a miscreated server schema.

### 7.2. Constructor Binding and Nullability

If an immutable entity has a constructor:

```java
public record EnrollmentSummary(
        UUID enrollmentId,
        String status,
        Instant updatedAt) {
}
```

A RowMapper/DTO projection must supply the exact columns/types required by the constructor. If a query selects only `enrollment_id` and `enrollment_status` while the constructor requires non-null `updatedAt`, materialization may fail or receive missing values depending on the mapping/version.

Do not use Java primitives `long`/`int` for fields that may be missing/NULL without a clear policy. `null` and "column not selected" are not always treated identically across mappers.

### 7.3. After-Convert Is Not "After Database Transaction Commit"

Lifecycle signals during the read phase typically indicate that an entity has been materialized. They do **not** signify that a DB transaction just committed.

Do not use `after-convert` to emit an "enrollment newly created" event, because simply reading an old entity can also trigger the read callback path, causing duplicate events.

## 8. WRITE Path: Entity → Cassandra Mutation

Suppose the application creates a new enrollment:

```java
EnrollmentByStudent entity = new EnrollmentByStudent(
    /* key, courseId, status ... */
);
repository.save(entity);
```

This illustration requires an actual constructor matching the defined class. A mapping-aware write path goes through these stages:

1. Receive the entity and resolve table/primary key metadata.
2. Check entity state/"newness" if required by the API/auditing.
3. Run supported **before-convert/before-write** callbacks and auditing.
4. Convert Java properties to CQL-typed values.
5. Build the appropriate statement (`INSERT`, `UPDATE`, or equivalent mutation).
6. Apply options such as TTL, consistency, and timestamp per API/version.
7. Driver executes the statement; Cassandra coordinates replicas.
8. Run post-save lifecycle callbacks/events if supported by the API path.
9. Return the result or processed entity per the API contract.

### 8.1. Write Path Diagram

```mermaid
sequenceDiagram
    participant S as Service
    participant T as Repository / CassandraTemplate
    participant A as Auditing / entity callbacks
    participant M as Converter + metadata
    participant D as Java Driver
    participant C as Cassandra

    S->>T: save(entity)
    T->>A: Before-convert / auditing (if applicable)
    A-->>T: Prepared entity
    T->>M: Convert properties / resolve key
    M-->>T: CQL values
    T->>D: Mutation statement + bind values
    D->>C: Execute INSERT / UPDATE / DELETE
    C-->>D: Response / error
    D-->>T: Result
    T->>A: After-save callbacks/events (if applicable)
    T-->>S: Save result
```

This diagram does not guarantee an absolute order for every callback across every Spring Data version. **What matters is distinguishing effects inside the JVM before sending CQL from effects already applied by Cassandra.**

### 8.2. Cassandra UPDATE and INSERT Are Not Like Relational ORMs

In Cassandra, `UPDATE` generally has **upsert** semantics: writing to a primary key that does not yet exist can create new data. Nor should `INSERT` be assumed to fail if a row with the same key already exists, unless using a conditional statement such as `IF NOT EXISTS` with valid syntax.

Therefore:

- An entity with a non-null `id` does not prove the row already exists in Cassandra.
- Calling `save` does not by itself guarantee "create-only."
- Auditing relies on **entity newness**, not on an existence check verified across all replicas.
- If the business requires a unique enrollment, you must design the key, duplicate handling, and LWT/conditional writes where appropriate.

### 8.3. Primary Keys Are Chosen Before Mutation

The key `(tenant_id, student_id, enrolled_at, enrollment_id)` must remain stable. If updating status changes `enrolledAt` to `Instant.now()`, Cassandra treats it as **a different primary key**, not the same row with a new auditing timestamp.

**Business timestamps used in a clustering key are distinct from the `updated_at` auditing field.** Do not reassign the clustering key whenever updating a regular column.

## 9. Statement Construction Stage: From Properties to CQL

Spring Data must convert property values into values suitable for sending in CQL.

An entity:

```text
key.tenantId       = T1
key.studentId      = S1
key.enrolledAt     = 2026-11-25T09:30:00Z
key.enrollmentId   = E1
courseId           = C1
enrollmentStatus   = "ACTIVE"
createdAt          = 2026-11-25T09:30:02Z
updatedAt          = 2026-11-25T09:30:02Z
createdBy          = "student-service"
updatedBy          = "student-service"
```

may correspond to a CQL mutation targeting the full key:

```sql
INSERT INTO learning.enrollments_by_student (
    tenant_id, student_id, enrolled_at, enrollment_id,
    course_id, enrollment_status,
    created_at, updated_at, created_by, updated_by
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
```

**The statement above illustrates intent**, not a claim that every `repository.save` necessarily emits this exact string, column order, or statement type. `insert/update/save` paths and converters may vary by Spring Data version and API choice.

### 9.1. What Questions Does Statement Construction Answer?

- What is the target table/keyspace?
- Which row/cells does the mutation affect?
- Where are the primary-key values bound from?
- Which columns are actually included in `SET` or `VALUES`?
- Are `null` values written, omitted, or converted to UNSET?
- Are TTL/write timestamp and consistency specified?
- Does the statement include `IF NOT EXISTS` or any condition?
- What are the request timeout/page size/profile settings?
- Does the statement conform to the CQL schema and clustering restrictions?

**Inspecting the actual executed statement** is an effective way to separate mapping issues from Cassandra server errors.

### 9.2. Prepared Statements Are an Optimization/Protocol Choice

Java Driver example:

```java
PreparedStatement ps = session.prepare("""
    UPDATE learning.enrollments_by_student
    SET enrollment_status = ?, updated_at = ?
    WHERE tenant_id = ?
      AND student_id = ?
      AND enrolled_at = ?
      AND enrollment_id = ?
    """);

BoundStatement update = ps.bind(
    "COMPLETED",
    java.time.Instant.now(),
    tenantId,
    studentId,
    enrolledAt,
    enrollmentId
);

session.execute(update);
```

A prepared statement binds the query template and parameter values. However, this snippet **does not automatically trigger Spring Data auditing** because it calls `CqlSession` directly; `updated_at` is set by caller code rather than `@LastModifiedDate`.

### 9.3. Do Not Rely on CQL Strings as the Source of Authorization

Even when a statement is safely parameterized, a user must not be allowed to request an arbitrary `tenant_id`. Tenant authorization must be checked **before the query/mutation**, and cursors/paging state must be bound to the correct tenant.

Callbacks should not be the sole place enforcing tenant authorization, because `CqlSession`/`CqlTemplate` paths can bypass them.

## 10. Entity Callbacks and Lifecycle Events

Spring Data provides **entity lifecycle** mechanisms allowing applications to intercept or observe milestones related to reads and writes. Exact interface names, signatures, reactive support, and invocation order must be verified against the Spring Data Cassandra version in use.

Common concepts found in Spring Data documentation:

| Conceptual Milestone | Appropriate Purpose | What to Avoid |
| --- | --- | --- |
| Before convert/write | Normalize properties, populate audit fields | Blocking DB queries or arbitrarily changing keys |
| Before save / before execute | Observe or adjust metadata/statement in supported APIs | Assuming the mutation has already committed |
| After save | Metrics/logging or lightweight local handling | Treating it as a multi-table transaction event |
| After load/convert | Refine presentation/derived fields | Publishing a "newly created" business event |
| Before/after delete | Logging, tracing, or local cleanup | Assuming all replicas have compacted tombstones |

Frequently cited names such as `BeforeConvertCallback`, `BeforeSaveCallback`, `AfterSaveCallback`, and `AfterConvertCallback` must be checked against the **specific Cassandra module and version**, because not all Spring Data stores expose identical interfaces or signatures.

### 10.1. Entity Callbacks vs. Application Events

- **Entity callback:** a mechanism attached to the execution lifecycle that can return a modified entity on supported hooks.
- **Application event/listener:** a mechanism that publishes events to listeners, subject to dispatch behavior and asynchronous event multicasters.

Do not assume an asynchronously running event listener can mutate an entity and have those changes used to build the statement. If you need to modify data **before conversion**, use a callback confirmed by your version's contract and test the outcome.

### 10.2. Before-Convert Changes vs. After-Save Changes

Suppose you want to normalize status:

```text
Input entity:
  enrollmentStatus = " active "

Before-convert:
  " active " → "ACTIVE"

Statement:
  enrollment_status = "ACTIVE"

After-save:
  Receives only result information per contract.
```

If normalization happens in after-save, the statement **may already have sent " active "**. That is not a place to guarantee that the just-written mutation was corrected.

**The moment the mutation is built** determines which values reach Cassandra.

### 10.3. Synchronous Callbacks Must Be Fast and Deterministic

A callback that calls an external API to look up an actor name can make every `save` unpredictably slow, increase timeout risk, and cause inconsistent behavior across requests.

Recommendations:

- Prepare data and context before calling the repository.
- Callbacks should perform only short, deterministic work without breaking the partition key.
- Do not generate a new random primary key on every retry.
- Do not call another `repository.save` inside a callback without a clear lifecycle and recursion policy.
- Do not use callbacks as a distributed transaction.
- Measure callback latency when processing many rows.

## 11. Auditing: Populating Application Metadata at the Right Stage

Spring Data auditing manages fields such as:

- `@CreatedDate`: timestamp when the entity is considered new by the auditing mechanism.
- `@LastModifiedDate`: timestamp of modification per auditing.
- `@CreatedBy`: creating actor.
- `@LastModifiedBy`: modifying actor.

These fields require both Java properties **and corresponding CQL columns**. Not every CQL API applies them automatically.

### 11.1. Synchronous Auditing Configuration

Spring configuration example:

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;

@Configuration
@EnableCassandraAuditing(auditorAwareRef = "auditorProvider")
public class CassandraAuditConfig {

    @Bean
    AuditorAware<String> auditorProvider() {
        return () -> Optional.of("system-import");
    }
}
```

In this example, `"system-import"` merely illustrates **a known technical actor**. In production, the provider must retrieve the authenticated actor matching the request/batch context rather than returning one hardcoded value for all users.

**Note:** Annotation APIs, packages, and auditing configuration vary across Spring Data Cassandra/Boot releases. Check your dependency BOM and documentation for the running version; examples do not replace verifying the actual configuration.

### 11.2. Reactive Auditing Uses a Different Context

In WebFlux applications, `SecurityContext` may reside in the **Reactor Context**, not a fixed `ThreadLocal`. A synchronous `AuditorAware` reading a Web MVC `ThreadLocal` may fail to retrieve the right actor in a reactive flow.

When your Spring Data Cassandra version supports reactive auditing, use the corresponding **reactive auditor provider/configuration**, such as the `ReactiveAuditorAware<T>` concept and the module's reactive auditing annotation. Do not assume copying a synchronous `AuditorAware` straight into WebFlux is sufficient.

### 11.3. Auditing Does Not Automatically Create a Change History

`@LastModifiedBy` stores only the **most recent** actor across mutations that update that column; it does not keep a list of every update.

If requirements ask for:

- Who changed status from ACTIVE to COMPLETED?
- Before/after values for each change?
- Event ordering?
- IP/trace ID and business reason?
- Tamper-resistant/append-only audit history?

then you need an independent **event log/audit trail** with appropriate retention and access controls. Adding four annotations alone does not create an audit ledger.

## 12. The "New" vs. "Existing" Entity Problem

Cassandra has upsert semantics and lacks a "database-generated identity" mechanism common in many RDBMS applications. When keys are pre-assigned:

```java
EnrollmentKey key = new EnrollmentKey(
    tenantId, studentId, enrolledAt, enrollmentId);
```

(This snippet assumes you have written a constructor with matching parameters.)

A **non-null** key before `save` does not mean Cassandra has already stored that row. Some Spring Data newness detection mechanisms rely on ID/version or `Persistable`, depending on store and version. Consequently, whether auditing populates `created_at` or only `updated_at` can depend on **newness detection**.

### 12.1. Expectations to Verify

| Scenario | Do Not Assume by Default |
| --- | --- |
| New entity with pre-assigned ID | `@CreatedDate` is definitely populated just like with a null ID |
| Second `save` | `created_at` is never altered |
| `insert` on an existing key | Automatically raises a duplicate key error |
| `update` on a non-existent key | Automatically returns not-found |
| Custom `Persistable.isNew()` | Works properly when the new flag is unmanaged across round-trips |
| Copied/deserialized entity | Newness state remains preserved |

If your system's auditing requires a strong guarantee that "`created_at` is never overwritten," back it up with **tests and an explicit write policy**; do not rely solely on annotations without checking the generated mutations.

### 12.2. Do Not Use Auditing to Enforce Uniqueness

If an enrollment ID must be unique, CQL can use `INSERT ... IF NOT EXISTS` on an appropriate primary key when compare-and-set is genuinely needed. That requirement is separate from how the framework detects whether an entity is new.

**Auditing = metadata; LWT = conditional write mechanism.** Do not substitute one for the other.

## 13. Auditing Fields vs. Cassandra Write Timestamp

This is one of the most common points of confusion.

| Property | Auditing `updated_at` | Cassandra Write Timestamp |
| --- | --- | --- |
| Where is it stored? | Regular column declared in the table | Metadata on each cell/mutation |
| Typical type | CQL `timestamp` | Microseconds since Unix epoch |
| Who chooses it? | Auditing provider/service/application | CQL `USING TIMESTAMP`, driver generator, or coordinator |
| How is it observed? | `SELECT updated_at` | `WRITETIME(column)` on supported columns |
| Meaning | Modification time per application policy | Version used for Last-Write-Wins reconciliation |
| Can they differ? | **Yes** | **Yes** |
| Creates a transaction? | No | No |
| Is it event time? | Not by default | Not by default |

Example:

```sql
SELECT enrollment_status,
       updated_at,
       WRITETIME(enrollment_status) AS status_write_ts
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at = ?
  AND enrollment_id = ?;
```

`updated_at` might display `2026-11-25T09:45:00Z`, while `status_write_ts` is a number in **microseconds**. They do not necessarily represent the same instant if:

- The auditing clock source differs from the mutation timestamp source.
- Driver/coordinator clocks drift relative to each other.
- The application overrides `USING TIMESTAMP`.
- A writer bypasses auditing.
- A batch/backfill uses historical timestamps.

**Do not use `@LastModifiedDate` to resolve Cassandra conflicts between replicas.** Cassandra picks the winning cell using internal write timestamps and reconciliation rules, rather than reading the `updated_at` column to compare.

### 13.1. @CreatedDate Is Not a DB-Generated Row Creation Timestamp

Cassandra does not automatically emit `created_at` for Spring Data auditing on every CQL write. A direct driver path such as:

```sql
UPDATE learning.enrollments_by_student
SET enrollment_status = ?
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at = ?
  AND enrollment_id = ?;
```

does not automatically populate `created_at`/`updated_at` merely because the Java class has auditing annotations. To keep metadata consistent across writers, define a shared write contract or set those fields explicitly in every CQL path.

### 13.2. Precision

CQL `timestamp` typically represents time at **millisecond** precision, whereas Cassandra's write timestamp uses **microseconds**. When testing auditing `Instant` values, do not assume a round-trip preserves every nanosecond produced by `Instant.now()`. Normalize precision in assertions or use an intentional tolerance.

## 14. Null, UNSET, and Partial Mutations

The entity-to-CQL conversion stage must determine **which columns a write path actually touches**.

Suppose an API only wants to change status:

```json
{
  "enrollmentStatus": "COMPLETED"
}
```

If the service builds an entity containing only the key and status, auditing fields and `courseId` may be `null`. Depending on the Spring Data Cassandra save path and options, `null` values might be ignored, bound specifically, or turned into deletions/tombstones in a CQL update.

**Do not assume `repository.save(partialEntity)` has PATCH semantics.**

### 14.1. CQL Updating Only Intended Columns

An easily inspectable write path:

```sql
UPDATE learning.enrollments_by_student
SET enrollment_status = ?,
    updated_at = ?,
    updated_by = ?
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at = ?
  AND enrollment_id = ?;
```

This statement does not touch `course_id`, `created_at`, or `created_by`, thereby avoiding a class of unintended side effects.

### 14.2. NULL in Cassandra Can Create Tombstones

For regular columns, a mutation such as:

```sql
UPDATE learning.enrollments_by_student
SET created_by = null
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at = ?
  AND enrollment_id = ?;
```

has column deletion semantics and can create a tombstone. That is different from "the field was omitted in JSON PATCH."

An API must distinguish:

| Input | Intended Meaning | Mutation |
| --- | --- | --- |
| Field omitted | Keep existing data | Do not write corresponding column |
| Field has value | Update | `SET col = ?` |
| Explicit null to clear | Delete per contract | `SET col = null` or `DELETE col` |
| Driver UNSET (when supported) | Skip binding value in statement | Not equivalent to CQL NULL |

This distinction cannot be solved with `@Column` alone. You must test the final generated statement and null-handling behavior in your actual version.

### 14.3. Do Not Call save(entity) on a Partial Projection

If a query fetches only `enrollment_status` and `updated_at` and materializes an entity missing `course_id`, calling `save` directly on that object may cause absent properties to be interpreted incorrectly.

For partial queries, return a **DTO/read-only projection** and use a CQL update targeting only the columns to modify. This is clearer in both performance and semantics.

## 15. Where Do Custom Conversions Fit?

Spring Data Cassandra allows registering custom conversions when domain types do not match CQL types directly.

Suppose you want to use a `CourseCode` value object instead of `String` in Java:

```java
public record CourseCode(String value) {
    public CourseCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Course code is required");
        }
    }
}
```

CQL still stores `course_code text`. You need:

- **Writing conversion:** `CourseCode → String`.
- **Reading conversion:** `String → CourseCode`.

### 15.1. Converters for Write/Read

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class CourseCodeWritingConverter
        implements Converter<CourseCode, String> {

    @Override
    public String convert(CourseCode source) {
        return source.value();
    }
}

@ReadingConverter
public class CourseCodeReadingConverter
        implements Converter<String, CourseCode> {

    @Override
    public CourseCode convert(String source) {
        return new CourseCode(source);
    }
}
```

Each `public` class should be placed in its own Java file when implemented. The converter illustrates handling a regular `text` property; it does **not** mean any arbitrary complex Java object can be turned into a column type disallowed by the Cassandra schema.

### 15.2. Registering CassandraCustomConversions

Conceptual configuration:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration
public class CassandraConversionConfig {

    @Bean
    CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(List.of(
            new CourseCodeWritingConverter(),
            new CourseCodeReadingConverter()));
    }
}
```

In applications using Spring Boot auto-configuration or a custom `CassandraConverter` bean, verify how converters are merged or selected for your version; avoid registering beans that wipe out default system conversions.

### 15.3. Conversion Order Affects Written Data

If a callback populates `CourseCode` or normalizes `enrollmentStatus` before converters run, the statement may use the transformed value. If a writing converter returns an invalid CQL value or null, errors may surface during the bind/execute stage.

**A converter should simply take a value and convert its type; it should not perform remote I/O, run other queries, generate new IDs, or make authorization decisions.**

### 15.4. Bidirectional Testing

An integration test should verify:

1. Writing domain `CourseCode("CASS-101")`.
2. Cassandra stores `"CASS-101"` in the `text` column.
3. Reading the Row back and mapping it to `CourseCode`.
4. Null/blank values are handled according to policy.
5. Data is not written to the wrong column or wrong CQL type.

A unit test checking only `Converter.convert` does not prove Spring Data has **registered and actually invoked** it.

## 16. Differences Between API Paths

Not all calls to Cassandra pass through the same lifecycle.

| Access Path | Entity Mapping | Automatic Auditing/Callbacks? | Notes |
| --- | --- | --- | --- |
| `CassandraRepository.save(entity)` | Yes | Per version support/configuration | Check newness, mutation, and converters |
| `CassandraRepository.findById(id)` | Yes | Read callbacks/events if applicable | Performs entity materialization |
| `CassandraTemplate.insert/update/select` | Yes | Depends on operation and configuration | Greater control over options |
| `ReactiveCassandraRepository` | Yes | Per supported reactive lifecycle | Do not block callbacks |
| `ReactiveCassandraTemplate` | Yes | Per supported reactive lifecycle | Has Reactor context |
| `CqlTemplate` / `CqlOperations` | No default entity mapping | **No automatic entity auditing** | Can map Rows via caller-supplied callback |
| `CqlSession.execute(...)` | **No** | **No** | Direct Java Driver |
| `@Query` SELECT returning entity | Possible | Depends on method/query path | Projection/entity materialization differs |
| Explicit `@Query` UPDATE CQL | Not treated as entity save | No default auditing | Must set audit columns explicitly if needed |

This table describes **typical contracts**, not a guarantee for every hook in every version. When a project relies on exact callback behavior, verify it with **integration tests on the version in use**.

### 16.1. CqlTemplate Is Lower-Level Than Mapping Templates

`CqlTemplate` can execute CQL and use a mapper:

```java
List<String> statuses = cqlTemplate.query(
    """
    SELECT enrollment_status
    FROM learning.enrollments_by_student
    WHERE tenant_id = ? AND student_id = ?
    """,
    (row, rowNum) -> row.getString("enrollment_status"),
    tenantId,
    studentId
);
```

This snippet is a conceptual example of the callback mapper API: check the `CqlTemplate` overloads and parameter binding in your version, or use `CqlSession`/prepared statements when tight control is needed. **Mapping errors in a custom RowMapper do not go through the full mapping converter**.

### 16.2. Direct Driver Calls Do Not "See" @CreatedDate

`CqlSession.execute(...)` knows only about statements and driver options. It does not read `@CreatedDate` annotations on a Java entity that the caller never passes to the Spring Data mapper.

If a system has both repositories and raw CQL writers, unify the audit contract at the service layer or ensure every write path populates the corresponding fields; do not rely on hoping the entire system passes through a single hook.

## 17. Reactive Pipeline and Lifecycle

In WebFlux/Reactor, mapping and callbacks can run inside asynchronous chains. A publisher is not necessarily executed at creation time; execution typically begins upon subscription.

```mermaid
flowchart LR
    A["WebFlux handler creates Mono/Flux"] --> B["Subscriber subscribes"]
    B --> C["Reactive repository/template"]
    C --> D["Driver async execution"]
    D --> E["Rows / write response"]
    E --> F["Converter + supported callbacks"]
    F --> G["onNext / onComplete or onError"]
```

### 17.1. Do Not Call block() Inside Callbacks

Anti-pattern example:

```java
// Anti-pattern: blocking from a reactive lifecycle.
String actor = identityService.findActor()
    .block();
```

If executed on an event-loop or driver callback thread, `block()` can stall threads or cause runtime errors. For reactive auditing, use providers/hooks compatible with `Reactor Context` and compose async logic with `Mono`/`Flux` per supported APIs.

### 17.2. Do Not Manually subscribe() to "Ensure the Write"

```java
// Not recommended in an HTTP handler:
repository.save(entity).subscribe();
return Mono.empty();
```

This creates a separate detached subscription isolated from the HTTP lifecycle and error handling. Instead:

```java
return repository.save(entity)
    .map(this::toResponse);
```

This snippet represents the body of a method returning `Mono<...>` in a service or controller with appropriate helper methods/variables declared.

### 17.3. Cancellation Does Not Roll Back a Mutation

If downstream cancels after the driver has already dispatched an `INSERT`, Cassandra can still apply the mutation. Therefore:

- Write using stable business IDs.
- Do not blindly retry non-idempotent writes.
- Treat timeout/cancellation as an **uncertain outcome**.
- Implement reconciliation when writing across multiple read models.
- Do not treat `AfterSave`/`doFinally` as proof that a transaction committed across all tables.

### 17.4. Paging and Conversion Cost

A reactive publisher can emit many entities across multiple pages. Each Row still incurs conversion/mapping CPU and heap cost. `Flux.collectList()` can accumulate every entity in memory; non-blocking does not mean zero memory cost.

Queries must include partition keys/clustering conditions, appropriate page sizes, and bounded demand. An expensive entity callback applied across millions of Rows can create a severe bottleneck even with an async driver.

## 18. Projections, DTOs, and Stages That May Differ

Not every query needs to materialize a full entity.

Suppose you only need:

```sql
SELECT enrollment_id, course_id, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?
LIMIT 20;
```

A DTO:

```java
public record EnrollmentCard(
        UUID enrollmentId,
        UUID courseId,
        String status) {
}
```

can be mapped using a RowMapper or a projection supported by that version of Spring Data Cassandra.

### 18.1. Why Are Projections Useful?

- Request only the columns the UI needs.
- Reduce network bytes and unnecessary object materialization.
- Avoid constructing a full entity from data missing regular columns.
- Separate read models from write entities.
- Make clear which data must not be passed to `save`.

### 18.2. Do Not Assume Entity Callbacks Always Run for DTOs

If a query maps `Row → EnrollmentCard` directly via a custom mapper, the framework may **not** materialize `EnrollmentByStudent` and may not invoke entity callbacks attached only to that entity type.

Verify the mapping path and projection contract. Do not attach security or audit-correctness logic to an after-convert callback while assuming every projection or scalar query triggers it.

### 18.3. Scalar Queries

A `COUNT(*)`/`EXISTS` query may return `long`/`boolean` without materializing a domain entity. It is still a repository query, yet it does not pass through the full Row → entity lifecycle like `findById`.

## 19. CQL Statements, Consistency, and Write Timestamps

Statement construction also involves execution options:

- **Consistency level**: `LOCAL_ONE`, `LOCAL_QUORUM`, and others according to RF/DC.
- **TTL**: expiration policy for specific mutations/columns.
- **Write timestamp**: driver/coordinator source or CQL `USING TIMESTAMP`.
- **Page size**: target row count per fetch on reads.
- **Request timeout/execution profile**.
- **Conditional statements** when using LWT.

These options are independent of auditing fields.

### 19.1. Consistency Does Not Determine Auditing Correctness

A `save(entity)` succeeding at `LOCAL_QUORUM` does not prove:

- Two denormalized tables were updated atomically.
- No concurrent writer had a higher write timestamp.
- `created_at` was protected against overwrite.
- A reader in another datacenter already sees the new mutation.
- A complete audit history exists.

Consistency governs replica acknowledgment requirements per Cassandra architecture; it **does not create multi-partition ACID transactions**.

### 19.2. Write Timestamps and Last-Write-Wins

Cassandra reconciles column values using internal write timestamps. When two writers update `enrollment_status` concurrently, "the latest update according to auditing `updated_at`" is not necessarily the winning cell. To diagnose, run:

```sql
SELECT enrollment_status, updated_at,
       WRITETIME(enrollment_status) AS status_write_ts
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at = ?
  AND enrollment_id = ?;
```

`WRITETIME` uses **microseconds** and is not a history of mutations. It only lets you inspect the timestamp of the currently observed value, not prove whether auditing callbacks ran.

### 19.3. BATCH Does Not Turn Callbacks into Transactions

If a service calls `save` for two tables, each entity's callbacks/auditing do not automatically wrap them into a transaction. Even a multi-partition logged batch **does not provide cross-table isolation**; you still need event IDs, retries, projection reconciliation, and a business consistency policy.

## 20. Observing Each Stage When Debugging

A slow request can result from:

1. Building a query without the right partition key.
2. Driver waiting on network/replicas.
3. Scanning many SSTables/tombstones.
4. Materializing too many Rows.
5. Heavy CPU work in a custom converter.
6. An entity callback performing blocking I/O.
7. An auditing provider calling an external API/DB.
8. Batch/projection updates inside the main request.
9. Slow JSON serialization or HTTP clients.

Do not conclude "Cassandra query is slow" solely from total HTTP latency.

### 20.1. Observability Table

| Stage | Data Worth Observing | What Not to Log |
| --- | --- | --- |
| Service/API | Query ID, latency, request outcome | Raw tokens, unnecessary PII |
| Metadata/query construction | Entity/table, statement type, query fingerprint | Full CQL with sensitive interpolated values |
| Conversion | Row count, converter type, mapping errors | Entire entities containing personal data |
| Driver | Request latency, timeout, consistency, page size | Credentials and raw paging state |
| Cassandra | Read/write latency, SSTables/tombstones, warnings | Full query text flooding logs |
| Auditing | Actor availability, field completeness | Raw security context |
| Reactive | Subscription start/cancel/error, in-flight count | Individual UUIDs as unbounded metric labels |

### 20.2. Isolating Errors by Stage

| Symptom | Suspected Stage |
| --- | --- |
| Cannot create repository bean | Mapping/configuration/metadata |
| CQL reports unknown column | Statement/schema mismatch |
| CQL reports incomplete partition key | Query construction |
| `CodecNotFoundException` | Driver type/binding |
| `ConverterNotFoundException` | Custom conversions/mapping |
| Read Row has data but entity field is null | Property naming/projection/converter |
| `created_at` is not populated | Auditing config/newness/write path |
| `created_at` changes unexpectedly | Newness detection/statement/null write |
| `updated_at` is current but read status is stale | LWW/write timestamp/concurrent writers |
| Handler is responsive yet p99 is high | Cassandra read path or converter/serialization |
| Direct `CqlSession` write lacks audit data | Bypassed entity lifecycle |
| Callback runs twice | Two paths/subscriptions/retries/events or wiring |
| Reactive pipeline blocks | I/O inside callback or `block()` |

Diagnosis requires **the actual query, dependency version, and tests**. Many errors share similar symptoms while having distinct root causes.

## 21. Integration Testing: Verifying Mapping, Auditing, and Statements

Unit tests for getters/setters are insufficient to prove Spring Data generates valid CQL and wires converters/auditors into a real session. Use **Testcontainers Cassandra** or an isolated test cluster.

### 21.1. Test Preconditions

1. Use a dedicated `learning` keyspace.
2. Create `enrollments_by_student` from migrations matching the real schema.
3. Boot a Spring context with auditing configuration enabled.
4. Construct a complete `EnrollmentKey` that stays constant over the entity lifecycle.
5. Use isolated UUID fixtures per test.
6. Keep clocks/auditors controllable for deterministic assertions when needed.
7. Query with the full partition key.
8. Do not rely on implicit auto-schema table creation if the test aims to validate migrations.

### 21.2. Round-Trip Test with CassandraTemplate

Logic illustration:

```java
EnrollmentByStudent created =
    new EnrollmentByStudent(
        /* key, courseId, "ACTIVE", ... */);

EnrollmentByStudent inserted =
    cassandraTemplate.insert(created);

EnrollmentByStudent loaded =
    cassandraTemplate.selectOneById(
        key, EnrollmentByStudent.class);

assertThat(loaded).isNotNull();
assertThat(loaded.getKey()).isEqualTo(key);
assertThat(loaded.getEnrollmentStatus()).isEqualTo("ACTIVE");
```

This is an **illustrative integration test body**, requiring entity constructors/getters and JUnit/AssertJ imports. It tests the **entity → CQL → Row → entity** path rather than an isolated converter alone.

### 21.3. Testing Auditing

With valid auditing configuration and a verified newness policy, tests should confirm:

- `created_at` is populated on creation per contract.
- `updated_at` is populated/updated per contract.
- `created_by` and `updated_by` match the auditor provider.
- `created_at` is not overwritten on updates where policy requires preserving it.
- Raw `CqlSession` paths do not auto-populate audit fields.
- Read-back values match CQL `timestamp` precision.

Do not assert exact nanoseconds from `Instant.now()`. When using assigned composite keys, tests must specifically verify **newness detection**, as it determines whether auditing considers the object new.

### 21.4. Direct CQL Verification

After saving an entity, read directly via the driver to avoid having the mapper mask an error on both write and read:

```java
Row row = session.execute(
    SimpleStatement.newInstance(
        """
        SELECT course_id, enrollment_status,
               created_at, updated_at, created_by, updated_by
        FROM learning.enrollments_by_student
        WHERE tenant_id = ? AND student_id = ?
          AND enrolled_at = ? AND enrollment_id = ?
        """,
        tenantId, studentId, enrolledAt, enrollmentId
    )
).one();

assertThat(row).isNotNull();
assertThat(row.getString("enrollment_status"))
    .isEqualTo("ACTIVE");
```

Add imports for `Row`, `SimpleStatement`, and fixtures. This verifies **the data reached Cassandra** independently of the read mapping path.

### 21.5. Testing Partial Updates

1. Create an enrollment with `created_by` and `course_id` fully populated.
2. Execute an update modifying only `enrollment_status`, `updated_at`, and `updated_by`.
3. Read back and verify untargeted columns remain **unchanged**.
4. Run a case where a null field is intentionally sent; verify tombstone/deletion semantics.
5. Ensure primary keys are not updated.
6. Ensure callers cannot update another tenant's data.

This is the best way to catch a `save(partialEntity)` causing unintended column deletions.

### 21.6. Testing Raw CQL Bypass

Execute:

```sql
UPDATE learning.enrollments_by_student
SET enrollment_status = 'COMPLETED'
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at = ?
  AND enrollment_id = ?;
```

Read `updated_at` and `updated_by` before and after. Since the CQL statement modifies only status, **auditing fields do not update automatically** because raw CQL bypasses entity auditing.

This test demonstrates why production systems with multiple writers need a unified audit contract.

### 21.7. Testing Reactive Paths

When using `ReactiveCassandraTemplate` or reactive repositories:

- Use `StepVerifier` to assert expected emitted entities/results.
- Verify the reactive auditor receives the correct actor from the Reactor Context.
- Do not call `block()` in production callbacks; only use bounded waiting in tests if needed.
- Add a dedicated test verifying converter/callback errors propagate to `onError`.
- Do not interpret cancellation as mutation rollback.

### 21.8. Limitations of Single-Node Testcontainers

A single node suffices to verify mapping, CQL, converters, callbacks, and auditing configuration. It **does not faithfully reproduce** replica consistency, clock skew, node downtime, LWW across concurrent writers, batchlog replay, or production cluster tail latency.

For distributed properties, use an appropriate multi-node topology and controlled fault injection; never experiment by inducing incidents in production.

## 22. Case Study: Auditing Works in Repository, Fails in Import Job

Situation:

- The REST API calls `EnrollmentRepository.save`, and auditing fields are populated.
- A historical import job uses `CqlSession.execute` for higher throughput.
- After migration, many rows imported by the job have `created_at = null`.
- Dashboards sorting by `updated_at` show missing values.

Analysis:

1. The REST API passes through **entity mapping/auditing**.
2. The job invokes **raw CQL**, bypassing Spring Data callbacks.
3. The job's CQL likely writes only `tenant_id`, `student_id`, `enrolled_at`, `enrollment_id`, `course_id`, and status.
4. Cassandra does not infer `created_at` from annotations on a Java entity.
5. The bug is not in consistency levels or driver paging.

### 22.1. Resolution

- Define an **actor policy** for imports, e.g., `"system-import"`.
- Decide whether **`created_at`** reflects historical event time or import time per business rules.
- Include the regular audit columns in the import CQL, or route imports through a verified mapping-aware abstraction.
- Write integration tests exercising the batch job's exact code path.
- Reconcile already-imported rows missing metadata per migration policy.
- Do not use `WRITETIME` as a substitute for `created_at` if business semantics differ.
- Do not set write timestamps far in the future to "fix audit data."

### 22.2. Why Not Just Add a Callback?

A callback on an entity class **does not run** when the job neither materializes nor saves entities via Spring Data. You must fix the **actual write path**. This is the practical value of understanding the boundary between entity conversion and raw statement execution.

## 23. Case Study: Callback Unexpectedly Mutates the Key

Suppose the enrollment key includes `enrolled_at`. A callback meant to "prevent stale timestamps" sets:

```text
key.enrolledAt = Instant.now()
```

before every save.

Consequences:

1. Initial creation writes row K1.
2. A subsequent status update produces key K2 because `enrolledAt` changed.
3. Cassandra writes data to row K2 while row K1 remains present.
4. UI queries by ID may display duplicates or appear "not updated."

**Never mutate the primary key inside a generic auditing callback.** If you need a "last updated" timestamp, use the regular `updated_at` column rather than reusing `enrolled_at` from the clustering key.

### 23.1. Regression Test Against Key Mutation

- Build the key once.
- Save the new entity.
- Update `enrollment_status`.
- Read by the original key and verify that exact row changed.
- Query the partition to confirm **no second row was created** due to a clustering key change.
- If using immutable entities, assert key equality before and after mapping.

## 24. Practice Exercises

Given the schema:

```sql
CREATE TABLE learning.messages_by_conversation (
    tenant_id uuid,
    conversation_id uuid,
    sent_at timestamp,
    message_id uuid,
    sender_id uuid,
    message_text text,
    created_at timestamp,
    updated_at timestamp,
    created_by text,
    updated_by text,
    PRIMARY KEY ((tenant_id, conversation_id), sent_at, message_id)
) WITH CLUSTERING ORDER BY (sent_at DESC, message_id ASC);
```

A WebFlux application and a batch job both write messages. One group of developers uses `ReactiveCassandraRepository`; another uses `CqlSession` directly.

Answer the following:

1. What is the partition key of the table?
2. What are the two clustering columns, and why should `sent_at` not be changed when editing message content?
3. What stages occur between `repository.findById` and receiving a Java object?
4. How does the role of `CassandraMappingContext` differ from `CqlSession`?
5. What kind of work does `MappingCassandraConverter` handle?
6. When a query succeeds yet the entity field `messageText` is null, which stages should you inspect?
7. Why is `@Column("message_text")` important if the Java property has a different name?
8. Does `@CreatedDate` automatically add a column to an existing table?
9. Is `@LastModifiedDate` equal to `WRITETIME(message_text)`?
10. How do a driver `Row` and a `Message` entity differ?
11. When using a DTO containing only `messageId` and `messageText`, should you call `save` on it as if it were a full entity?
12. Does `CqlTemplate` automatically trigger `@CreatedBy` auditing?
13. Why is `CqlSession.execute` unaware of annotations on a Java entity?
14. How do a before-convert callback and an after-save callback differ in how they affect mutations?
15. If a listener runs asynchronously, why must it not be used to modify fields before statement creation?
16. Why can a callback making an external HTTP call on every row read severely degrade p99 latency?
17. When a composite ID already has values before insert, what must you check regarding newness detection?
18. Does `save` on Cassandra always distinguish create vs. update by reading the row first?
19. When message ID uniqueness is required, which conditional mechanism should you examine?
20. Why can a DELETE or an UPDATE writing NULL generate a tombstone?
21. When a PATCH API payload omits `updated_by`, should you assign null to that column?
22. From which context must a reactive auditor obtain the actor if `SecurityContext` is stored in WebFlux?
23. Why should you not rely on `ThreadLocal` without proving it holds across all reactive executions?
24. If downstream cancels after an `INSERT` has been sent, can you conclude the message does not exist?
25. Write a `SELECT` with the full partition key and a limit of 20 rows.
26. Why can `SELECT *` across a large partition incur high mapping memory/CPU costs?
27. Why does `LIMIT 20` still not guarantee scanning only 20 tombstones?
28. If a converter translates `String ↔ value object`, what must a bidirectional test verify?
29. How can you prove a batch job misses audit columns because it bypasses the entity lifecycle?
30. Why does `@Transactional` not automatically create cross-partition ACID transactions on Cassandra?
31. After a successful `LOCAL_QUORUM` write, do auditing fields prevent another writer from overwriting the row?
32. Which metrics help separate Cassandra latency from converter/callback latency?
33. Which stages is a single-node Testcontainers setup sufficient to verify?
34. Which scenarios require separate multi-replica testing?
35. When a tamper-resistant/append-only audit trail is needed, why are the four auditing annotations insufficient?

**Solution guidance:** CQL queries and entity materialization are distinct stages. Auditing populates regular columns where supported by mapping-aware paths; raw CQL bypasses it. `created_at`/`updated_at` are not Cassandra write timestamps. Composite primary keys must remain stable, partial updates should touch only intended columns, and converters must be properly registered. Callbacks do not replace transactions or authorization; all API/version-dependent behavior must be verified via integration tests.

## 25. Code Review and Implementation Checklist

- [ ] Distinguished entity mapping, statement construction, execution, and auditing.
- [ ] CQL schema and Java `@Table`/`@Column` annotations match.
- [ ] `@PrimaryKeyClass` defines accurate partition/clustering keys and ordinals.
- [ ] Primary key does not change when modifying only regular columns.
- [ ] Full partition key included in hot queries.
- [ ] Not relying on `ALLOW FILTERING` to mask a flawed data model.
- [ ] Distinguished sync repository, template, `CqlTemplate`, and raw driver paths.
- [ ] Not assuming every repository operation uses a prepared statement.
- [ ] Identified where converters participate in read/write stages.
- [ ] Custom reading/writing converters tested bidirectionally.
- [ ] Auditing enabled with configuration matching the dependency version.
- [ ] `created_at`/`updated_at` have matching CQL columns and mappings.
- [ ] Auditor provider resolves the actor from the proper tenant/user context.
- [ ] Verified newness detection with assigned/composite primary keys.
- [ ] Not treating auditing timestamps as Cassandra LWW write timestamps.
- [ ] Not using after-save events to infer multi-table transaction commits.
- [ ] Not using callbacks to replace authorization or business idempotency.
- [ ] Reactive callbacks do not block the event loop.
- [ ] Not calling standalone `subscribe()` in HTTP services to fire unmanaged writes.
- [ ] Partial PATCH requests are not mapped into deletions of omitted columns.
- [ ] Checked null/UNSET semantics on the exact Spring Data version.
- [ ] Not calling `save` from column-incomplete DTOs/projections without an explicit write policy.
- [ ] Raw CQL writers populate audit fields under the same contract if required.
- [ ] Appropriate consistency, TTL, and write timestamp policies in place.
- [ ] Logging/tracing protects PII and bounds metric cardinality.
- [ ] Integration tests cover entity ↔ real Cassandra round-trips.
- [ ] Tests verify raw CQL independently of the entity mapper.
- [ ] Tests cover audit fields, null mutations, key stability, and raw-path bypass.
- [ ] Tests cover reactive context/cancellation when using WebFlux.
- [ ] Do not treat completing STEP 4 as having passed specialized QA review.

## 26. Key Takeaways

**Reading an entity** follows the chain from query metadata → SELECT statement → Java Driver → Row → Spring Data converter → entity. **Writing an entity** follows the chain from entity → mapping/auditing/appropriate callbacks → CQL values/statement → driver → Cassandra. Clearly separating these stages helps debug schema, codec, converter, and callback issues without blaming the database for everything.

**Auditing fields are application data.** Annotations like `@CreatedDate` and `@LastModifiedDate` do not turn into Cassandra write timestamps, do not build an audit history, and do not run on raw CQL paths. With assigned primary keys, you must test newness detection to know when Spring Data treats an entity as new.

**Entity callbacks are not a transaction manager.** They do not alter Cassandra's rules around partition keys, Last-Write-Wins, consistency, tombstones, paging, or failure recovery. Design tables around queries, keep keys stable, verify actual statements, and test against real Cassandra.

### References

- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data Cassandra — Entity Callbacks](https://docs.spring.io/spring-data/cassandra/reference/cassandra/entity-callbacks.html)
- [Spring Data Cassandra — Auditing](https://docs.spring.io/spring-data/cassandra/reference/cassandra/auditing.html)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — CqlTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html)
- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html)
- [Apache Cassandra Java Driver 4 — Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/)
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
