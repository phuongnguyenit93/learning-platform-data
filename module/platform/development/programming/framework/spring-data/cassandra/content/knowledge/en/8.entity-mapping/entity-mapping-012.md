# Missing Data, Null Values, and Limits of Primitive Properties

In **Spring Data Cassandra**, a Java entity does not necessarily hold a value for every column in an Apache Cassandra table. A row may have only a subset of columns written, or a column may have never been written, been deleted, or expired due to TTL. When reading through **CQL**, the **Java Driver**, `CassandraTemplate`, or `CassandraRepository`, those cases typically surface as **`null`** on the Java side.

This becomes dangerous when an entity uses primitive properties like `int` and `boolean`: primitive types **have no `null` state**, only values such as `0` and `false`. If unwritten data silently turns into `0` or `false`, a service can misinterpret "unknown" as an explicit business fact.

This lesson explains how to distinguish **missing data**, **CQL `NULL`**, **`UNSET` parameters**, **Java default values**, and entity mapping constraints. It is foundational knowledge when using Spring Data Cassandra with query-driven tables, partition keys, consistency, paging, and distributed performance optimization.

After this lesson, you will be able to:

- Distinguish a **non-existent row**, a **column with no value**, and **explicit values of `0`/`false`/empty string**.
- Choose `Integer`/`Boolean`/`Long` instead of `int`/`boolean`/`long` when data can be absent.
- Understand why `NULL` and `UNSET` produce different write behavior, including tombstones and partial updates.
- Read nullable data safely using Spring Data Cassandra and the Java Driver.
- Design update APIs that separate **omitted field**, **clear field**, and **update to new value**.
- Build a testing strategy for tables with legacy rows, newly added columns, TTL, missing values, and paginated queries.

## 1. Running Example: Student Course Progress

A learning platform needs an API:

```text
GET /tenants/{tenantId}/students/{studentId}/progress
```

Each student has one progress row per course; the system tracks completed lessons count, certification status, score, and an instructor note.

Suppose the `learning` keyspace already exists and the CQL table is:

```sql
CREATE TABLE IF NOT EXISTS learning.course_progress_by_student (
    tenant_id uuid,
    student_id uuid,
    course_id uuid,

    completed_lessons int,
    certified boolean,
    score_percent double,
    teacher_note text,
    last_opened_at timestamp,

    PRIMARY KEY ((tenant_id, student_id), course_id)
);
```

`(tenant_id, student_id)` is a **composite partition key**, and `course_id` is a **clustering column**. The table is designed to read a student's progress within a tenant, for example:

```sql
SELECT course_id, completed_lessons, certified,
       score_percent, teacher_note, last_opened_at
FROM learning.course_progress_by_student
WHERE tenant_id = ? AND student_id = ?;
```

`?` placeholders represent parameters bound via the Java Driver; they are not built-in variables in `cqlsh`.

In practice, initializing progress might only know `tenant_id`, `student_id`, and `course_id`. The completed lesson count is not computed yet, tests are not graded yet, and `certified` has not been decided yet. These columns **must not default to `0` or `false`** if business logic distinguishes "not yet processed".

To reason clearly, inspect data across three separate layers:

```mermaid
flowchart TD
    A["CQL: regular column has a value or no live value"] --> B["Java Driver: Row + isNull/get(...)"]
    B --> C["Spring Data: MappingCassandraConverter"]
    C --> D["Java Entity: Integer, Boolean, Double, String..."]
    D --> E["Service: business rules"]
    E --> F["API DTO: distinguish unknown / 0 / false"]
    G["CQL: row does not exist"] --> H["No Row in result"]
    H --> I["Repository.findById: Optional.empty"]
```

## 2. "Missing Data" Has at Least Three Meanings

Cassandra uses a **sparse** storage model: rows do not need values in every regular column. An unwritten column, a deleted column, and a TTL-expired column can all return `NULL` when read at the CQL level. By contrast, a **non-existent row** is a different case.

| Case | In Cassandra/CQL | How Should the App Interpret It? |
| --- | --- | --- |
| No row exists for the target primary key | Keyed lookup returns no row | Progress record not found |
| Row exists, `completed_lessons` never written | Column has no live cell; reads as `NULL` | Completed lesson count is not yet recorded |
| Row exists, `completed_lessons` was deleted | Live value is gone; reads as `NULL` | Read result alone cannot tell why it was deleted |
| Row exists, `completed_lessons = 0` | Holds integer value `0` | Confirmed progress is 0, per business contract |
| Row exists, `certified = false` | Holds boolean value `false` | Confirmed not certified |
| Row exists, `certified` has no value | `NULL` | Status not decided yet or missing data |
| Row exists, `teacher_note = ''` | Deliberate empty string | Empty string stored, distinct from no note |
| Row exists, `teacher_note` has no value | `NULL` | No note yet or note was deleted |

**Cassandra does not store "`NULL` as a third business value" in the way regular cells are written.** Writing `NULL` to a regular column carries deletion semantics and creates a tombstone so replicas know the previous value was removed. If an app must distinguish "never submitted" from "explicitly cleared by user", **a single nullable column is not enough**; store an explicit status/event or convention.

### 2.1. A Non-Existent Row Differs from an Empty Column

Suppose the repository is:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseProgressRepository
        extends CassandraRepository<CourseProgress, StudentCourseKey> {
}
```

When looking up by the full key and Cassandra returns no row, `findById(key)` returns `Optional.empty()`. If the row exists but `score_percent` was never written, the repository returns an `Optional` holding an entity with `scorePercent == null`.

Therefore:

- `Optional.empty()` from `findById` means **the entity was not found**.
- `entity.getScorePercent() == null` means **that property has no value** in the loaded entity.

Never casually call `orElse(new CourseProgress(...))` and treat the fallback entity as a persisted record. That makes it hard for APIs to tell an uncreated record apart from one with default values.

### 2.2. CQL NULL Is Not SQL NULL in Every Context

Cassandra handles missing data under CQL's own rules and does not offer full relational SQL semantics or arbitrary filtering for rows missing a column.

For instance, do not expect this query to be a valid or efficient way to find every uncertified student:

```sql
-- Do not use this filter as a regular Cassandra query:
SELECT *
FROM learning.course_progress_by_student
WHERE certified = null;
```

The table's access path is `(tenant_id, student_id)`, not scanning all data by `certified`. If the product needs a list of students "pending certification", define an **explicit business status** and design a query-aligned table or suitable projection/stream.

`NULL` does not create a partition key, does not act as an index, and does not turn Cassandra into a relational database supporting `JOIN`s or arbitrary `IS NULL` predicates.

## 3. Omitting a Column, Writing NULL, and Writing UNSET

These three operations sound similar, yet **they are not equivalent**.

### 3.1. Inserting a Row with Only a Subset of Columns

A progress row can be initialized before results exist:

```sql
INSERT INTO learning.course_progress_by_student (
    tenant_id, student_id, course_id, last_opened_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    33333333-3333-3333-3333-333333333333,
    '2026-11-25T08:00:00Z'
);
```

Because this statement omits `completed_lessons`, `certified`, and `score_percent`, it **does not assign `0`, `false`, or `0.0`** to those columns. On read, unwritten columns return `NULL`.

If you later write:

```sql
UPDATE learning.course_progress_by_student
SET completed_lessons = 0, certified = false
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND student_id = 22222222-2222-2222-2222-222222222222
  AND course_id = 33333333-3333-3333-3333-333333333333;
```

`0` and `false` are **explicitly written values**. They do not mean missing data.

### 3.2. Writing CQL NULL: Deleting a Column Value

Suppose `teacher_note` currently holds a note. To clear the note:

```sql
UPDATE learning.course_progress_by_student
SET teacher_note = null
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND student_id = 22222222-2222-2222-2222-222222222222
  AND course_id = 33333333-3333-3333-3333-333333333333;
```

For regular columns, clearing a value like this is represented by Cassandra as a **tombstone**. Another CQL syntax to delete an individual column is:

```sql
DELETE teacher_note
FROM learning.course_progress_by_student
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND student_id = 22222222-2222-2222-2222-222222222222
  AND course_id = 33333333-3333-3333-3333-333333333333;
```

On re-read, `teacher_note` is `null` in Java. Looking at `null` alone **cannot distinguish** whether the note never existed, was deleted via `DELETE`, or expired via TTL.

### 3.3. UNSET: Skipping Updates to That Column

In modern Cassandra/Java Driver versions supporting the corresponding native protocol, **UNSET** is a state of a **bind variable** in a prepared statement. UNSET tells INSERT/UPDATE statements to **skip** that column instead of writing CQL `NULL`.

Suppose the table currently holds:

```text
completed_lessons = 12
teacher_note       = "Good progress"
```

An update only wants to set `completed_lessons = 13`. Two very different choices exist:

- **UNSET `teacher_note`:** leaves the existing note untouched.
- **SET TO NULL `teacher_note`:** deletes the existing note and writes a tombstone.

When reusing a prepared query containing both placeholders, the Java Driver lets you decide per bind variable whether to bind a real value, `NULL`, or `UNSET`.

Example with **Java Driver 4.x**:

```java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

public class ProgressColumnWriter {
    private final CqlSession session;
    private final PreparedStatement update;

    public ProgressColumnWriter(CqlSession session) {
        this.session = session;
        this.update = session.prepare(
            "UPDATE course_progress_by_student " +
            "SET completed_lessons = ?, teacher_note = ? " +
            "WHERE tenant_id = ? AND student_id = ? AND course_id = ?");
    }

    public void updateCountWithoutChangingNote(
            UUID tenantId, UUID studentId, UUID courseId, int count) {
        BoundStatement statement = update.bind()
                .setInt("completed_lessons", count)
                .unset("teacher_note")
                .setUuid("tenant_id", tenantId)
                .setUuid("student_id", studentId)
                .setUuid("course_id", courseId);
        session.execute(statement);
    }

    public void updateCountAndClearNote(
            UUID tenantId, UUID studentId, UUID courseId, int count) {
        BoundStatement statement = update.bind()
                .setInt("completed_lessons", count)
                .setToNull("teacher_note")
                .setUuid("tenant_id", tenantId)
                .setUuid("student_id", studentId)
                .setUuid("course_id", courseId);
        session.execute(statement);
    }
}
```

This example assumes `CqlSession` has `learning` configured as its default keyspace. Without a default keyspace, use `learning.course_progress_by_student` in the CQL. `BoundStatement` in Java Driver 4 follows an immutable API; each setter returns a new statement as chained above.

**Common pitfall:** UNSET is not a readable data type in Cassandra and not a business value stored in a cell. It tells Cassandra **not to apply a mutation** for that binding when executing the statement. Never use UNSET for primary keys or CQL positions requiring real key values.

| Write Input | Expected Outcome on a Populated Regular Column |
| --- | --- |
| Column omitted from INSERT/UPDATE | Keeps existing value |
| Bind variable marked UNSET | Keeps existing value |
| Explicit value `0`, `false`, or `""` | Replaced with that exact value |
| CQL `NULL` written | Removes existing value; creates a tombstone |
| Column-level `DELETE` | Removes existing value via a tombstone mutation |

### 3.4. Why Does This Difference Impact Performance?

Tombstones notify replicas that an old value was deleted; they are a normal part of Cassandra's distributed mechanics. However, if an application repeatedly writes `NULL` across hundreds of unchanged columns, it generates unnecessary tombstones. That hurts read performance, compaction, and latency—especially on large partitions or update-heavy workloads.

**Never use NULL to mean "do not update."** When preserving existing values, build statements containing only the modified columns or use UNSET bind variables when supported by the driver/protocol.

## 4. Limits of Java Primitive Types

Java has two type categories to keep distinct:

| CQL Type | Java Primitive | Default Primitive Initial Value | Nullable Java Wrapper |
| --- | --- | --- | --- |
| `int` | `int` | `0` | `Integer` |
| `boolean` | `boolean` | `false` | `Boolean` |
| `bigint` | `long` | `0L` | `Long` |
| `double` | `double` | `0.0d` | `Double` |
| `float` | `float` | `0.0f` | `Float` |
| `smallint` | `short` | `0` | `Short` |
| `tinyint` | `byte` | `0` | `Byte` |

Those default values are **Java primitive field initialization rules**, not default constraints enforced by Cassandra. Cassandra does not convert an absent `completed_lessons` column into CQL `0`.

### 4.1. Risky Entity Example

```java
@Table("course_progress_by_student")
public class CourseProgressUnsafe {
    @PrimaryKey
    private StudentCourseKey key;

    private int completedLessons;
    private boolean certified;

    protected CourseProgressUnsafe() {}
    // Getters/setters...
}
```

Constructing `new CourseProgressUnsafe()` sets `completedLessons = 0` and `certified = false` before the program **even reads Cassandra**. When mapping a row whose CQL columns are `NULL` into primitive fields, exact behavior depends on the read path/converter: it can throw a conversion/assignment error, or silently leave the primitive default. **Never rely on implicit defaults** to infer business meaning.

If the service subsequently calls `save()` on an entity holding those defaults, it risks turning "unknown lesson count" into "confirmed 0" or "certification pending" into "confirmed false".

### 4.2. Choosing Wrappers for Nullable Data

A safer entity when those columns can be missing:

```java
import java.time.Instant;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("course_progress_by_student")
public class CourseProgress {
    @PrimaryKey
    private StudentCourseKey key;

    @Column("completed_lessons")
    private Integer completedLessons;

    @Column("certified")
    private Boolean certified;

    @Column("score_percent")
    private Double scorePercent;

    @Column("teacher_note")
    private String teacherNote;

    @Column("last_opened_at")
    private Instant lastOpenedAt;

    protected CourseProgress() {}

    public StudentCourseKey getKey() { return key; }
    public Integer getCompletedLessons() { return completedLessons; }
    public Boolean getCertified() { return certified; }
    public Double getScorePercent() { return scorePercent; }
    public String getTeacherNote() { return teacherNote; }
    public Instant getLastOpenedAt() { return lastOpenedAt; }

    // Add constructors, getters/setters, and required domain methods.
}
```

The composite key is mapped separately:

```java
import java.io.Serializable;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class StudentCourseKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "student_id", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID studentId;

    @PrimaryKeyColumn(name = "course_id", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID courseId;

    protected StudentCourseKey() {}

    public StudentCourseKey(UUID tenantId, UUID studentId, UUID courseId) {
        this.tenantId = tenantId;
        this.studentId = studentId;
        this.courseId = courseId;
    }

    // Getters/setters, equals, and hashCode across the key fields.
}
```

When using these two Java classes, supply full constructors, setters, `equals`/`hashCode`, and immutability rules per project conventions; the snippets are trimmed to focus on nullable property types.

With `Integer` and `Boolean`, the application can distinguish:

```java
Integer count = progress.getCompletedLessons();
if (count == null) {
    // No metric yet, or value was deleted/expired.
} else if (count == 0) {
    // Metric present: student completed exactly 0 lessons.
} else {
    // Metric present: completed more than 0 lessons.
}

Boolean certified = progress.getCertified();
if (certified == null) {
    // No decision yet.
} else if (certified) {
    // Confirmed passed.
} else {
    // Confirmed not passed.
}
```

**Never write** `if (progress.getCertified())` when `getCertified()` can return null: Java auto-unboxes it and throws a `NullPointerException`. If business logic only checks truthiness, use `Boolean.TRUE.equals(progress.getCertified())`, keeping in mind that it treats both `false` and `null` identically as "not true"; do not use it when you must distinguish the two.

### 4.3. Should Entities Default to 0?

Only default to `0` if the business contract truly guarantees: **newly created rows always start at progress 0**, and write flows ensure that value is stored or reliably reconstructed.

If "not computed yet" must remain separate from "computed as 0", defaulting to `0` destroys vital information. Instead:

- Keep `Integer completedLessons` nullable, or
- Use a dedicated status field such as `progress_calculation_status = 'PENDING' | 'READY' | 'FAILED'`, and
- Treat `completedLessons` as valid only once the status is `READY`.

Example adding a status column:

```sql
ALTER TABLE learning.course_progress_by_student
ADD progress_calculation_status text;
```

For existing rows lacking that column, `progress_calculation_status` will also be `NULL`. Design **how legacy rows are interpreted and backfilled** rather than assuming a schema change immediately sets every row to `PENDING`.

## 5. NULL When Reading via the Java Driver

The Java Driver provides separate APIs for primitives and objects.

Direct read example with `CqlSession`:

```java
import java.util.Optional;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public class ProgressLookup {
    private final CqlSession session;

    public ProgressLookup(CqlSession session) {
        this.session = session;
    }

    public Optional<Integer> findCompletedLessons(
            UUID tenantId, UUID studentId, UUID courseId) {
        Row row = session.execute(SimpleStatement.newInstance(
                "SELECT completed_lessons FROM course_progress_by_student " +
                "WHERE tenant_id = ? AND student_id = ? AND course_id = ?",
                tenantId, studentId, courseId
        )).one();

        if (row == null) {
            return Optional.empty();  // Row not found.
        }

        Integer count = row.get("completed_lessons", Integer.class);
        return Optional.ofNullable(count);
    }
}
```

Here, `Optional.empty()` happens in **two distinct cases**: no row exists, or the row exists with `completed_lessons` equal to NULL. If an API must tell them apart, **do not return just `Optional<Integer>`**; return a result carrying a `rowExists` flag or an explicit status type.

### 5.1. Primitive Getters Can Mask NULL

In Java Driver 4.x, primitive getters have specific behavior:

- `row.getInt("completed_lessons")` returns `0` when the CQL value is NULL.
- `row.getBoolean("certified")` returns `false` when the CQL value is NULL.
- `row.getDouble("score_percent")` returns `0.0` when the CQL value is NULL.

Always check `row.isNull("...")` before calling a primitive getter if you need to tell them apart:

```java
Integer count = row.isNull("completed_lessons")
        ? null
        : row.getInt("completed_lessons");

Boolean certified = row.isNull("certified")
        ? null
        : row.getBoolean("certified");
```

Or use object getters such as `row.get("completed_lessons", Integer.class)` and `row.get("certified", Boolean.class)`. That is why Java wrappers fit data that may be unwritten.

### 5.2. Unselected Columns Differ from Selected Columns Returning NULL

A projection query may select only a few columns:

```sql
SELECT tenant_id, student_id, course_id, completed_lessons
FROM learning.course_progress_by_student
WHERE tenant_id = ? AND student_id = ?;
```

The `Row` metadata **does not contain** `teacher_note` or `certified`. That differs from selecting both columns and finding NULL values.

- For an **unselected** column, reading it by name through the driver fails with a missing-column error.
- For a **selected column that is NULL**, `row.isNull(name)` returns true.

When Spring Data maps a partial-column result into a full entity, properties absent from the result keep Java defaults or stay unpopulated per mapping mechanics. **Never treat a partial entity as a complete snapshot safe to save back.**

To trim network payloads, use a DTO/projection containing only the needed fields. To update, issue a statement updating only the target columns; avoid loading a partial entity and calling `save()` on the whole object.

## 6. How Does Spring Data Cassandra Map Nulls?

Spring Data Cassandra uses `MappingCassandraConverter` to map CQL `Row` values to Java objects using metadata like `@Table`, `@PrimaryKey`, `@Column`, and instantiation/population hooks.

### 6.1. Constructors, Fields, and Null

Spring Data can instantiate an entity via a no-arg constructor, persistence constructor, or factory, then populate persistent properties. With a persistence constructor, a database NULL maps to `null` for an `Integer` parameter, whereas null cannot validly be passed to an `int` parameter.

Example constructor with range validation:

```java
public CourseProgress(
        StudentCourseKey key,
        Integer completedLessons,
        Boolean certified) {
    this.key = java.util.Objects.requireNonNull(key);
    if (completedLessons != null && completedLessons < 0) {
        throw new IllegalArgumentException("completedLessons < 0");
    }
    this.completedLessons = completedLessons;
    this.certified = certified;
}
```

This allows a missing count while rejecting negative values. When multiple constructors exist, follow Spring Data's constructor selection rules and add `@PersistenceCreator` where needed. Avoid adding arbitrary overloaded constructors that create mapping ambiguity.

If an entity is defined as a **Java record** with primitive components, records suffer the same primitive limit: an `int` component cannot hold null. Use wrapper or domain types when data can be absent.

### 6.2. `@Column` Does Not Create a NOT NULL Constraint

Example:

```java
@Column("completed_lessons")
private Integer completedLessons;
```

`@Column` declares column name mapping; it does not force Cassandra to store non-NULL values. Even if an application configures validation frameworks, never assume a Java `@NotNull` annotation turns into a cluster-level CQL constraint.

When a field becomes mandatory after a certain business step, validate at the **service/command DTO**, keep write flows consistent, and cover it with integration tests. Historical rows, TTLs, or schema changes can still yield missing values on read.

### 6.3. `@Transient` and `@ReadOnlyProperty` Are Mapping Decisions, Not Null Values

- `@Transient` removes a property from persistent mapping. Its Java field may be null, and there is no Spring Data–managed column behind it.
- `@ReadOnlyProperty` allows reading a property from the store while omitting it from entity-bound INSERT/UPDATE statements. Useful for display-only columns or columns managed by another workflow.
- `@Column` only specifies column names and mapping metadata; it does not remove primitive limits.

Do not use `@Transient` as a workaround to "handle nulls" on fields the business actually needs to persist.

### 6.4. Do Not Confuse Different Mappers

Spring Data Cassandra provides its **entity mapping converter** as well as helper `RowMapper` utilities for CQL. For instance, `BeanPropertyRowMapper` has its own settings regarding primitive defaults on NULL; behavior in one mapper is not a universal contract across every access method.

Therefore, if tests show nulls throwing exceptions or turning into `0`, identify the **exact mapping path** (repository entity converter, `CassandraTemplate`, direct `CqlSession`, or custom `RowMapper`). Do not assume every Spring Data API behaves identically.

## 7. Partial Updates and the `save()` Trap

Cassandra uses **upsert** semantics for normal INSERT/UPDATE operations. When updating a single field, the key question is not merely "what values are on this entity?", but rather:

> **Which exact statement is sent to Cassandra, which columns receive values, which receive NULL, and which are UNSET?**

### 7.1. Data-Loss Example

Suppose the initial row is:

```text
completed_lessons = 12
certified          = true
teacher_note       = "Approved"
```

A client sends a request intending to update only the completed lesson count to 13:

```json
{
  "completedLessons": 13
}
```

If code constructs a fresh entity with only the key and `completedLessons = 13`, leaving `certified` and `teacherNote` null, and calls `repository.save(entity)`, the result depends on the **actual CQL generated by Spring Data, its version, and null-write policies**. A write sending unintended NULLs can **wipe existing data** and create tombstones.

Never assume every `save` method performs a "merge all non-null fields" uniformly across versions. Check the actual API behavior and generated statements. Avoid using partial entities to represent PATCH requests unless you control exactly what gets written.

### 7.2. The Clear Approach: Update Only Requested Columns

To update only the completed lesson count, CQL can be:

```sql
UPDATE learning.course_progress_by_student
SET completed_lessons = ?
WHERE tenant_id = ? AND student_id = ? AND course_id = ?;
```

The statement never mentions `certified` or `teacher_note`, leaving those columns untouched. Spring Data Cassandra offers flexible update APIs via `CassandraTemplate`, or you can use the Java Driver directly as shown earlier. Either way, ensure CQL specifies the full primary key and only the intended mutations.

Note: a standard Cassandra `UPDATE` **creates a new row** if the key does not exist yet, due to upsert semantics. If business rules must reject updates when no progress record exists, design an appropriate conditional check while weighing cost and consistency; a read-before-UPDATE does not guarantee atomicity under concurrent writes.

### 7.3. Three States of a PATCH API

A partial update request must clearly define three states:

| Request State | Meaning | CQL Action |
| --- | --- | --- |
| `teacherNote` field omitted | Keep note unchanged | Omit column from statement or mark UNSET |
| `"teacherNote": null` present | User wants to clear note | Write CQL NULL or `DELETE` column |
| `"teacherNote": "Reviewed"` present | Update note | Write the given string |
| `"teacherNote": ""` present | Update to empty string | Write empty string if contract permits |

A DTO such as:

```java
public record ProgressPatch(
    Integer completedLessons,
    String teacherNote
) {}
```

**cannot distinguish** an omitted `teacherNote` from `"teacherNote": null` if a JSON binder maps both to Java null. Use an explicit **presence** representation (such as `JsonNode`, a tri-state wrapper, or presence-aware binding) when the API needs all three behaviors.

Example checking presence at the HTTP layer with Jackson:

```java
import com.fasterxml.jackson.databind.JsonNode;

public void inspectPatch(JsonNode payload) {
    if (!payload.has("teacherNote")) {
        // Leave teacher_note column unchanged.
    } else if (payload.get("teacherNote").isNull()) {
        // Clear teacher_note: CQL NULL/DELETE.
    } else if (payload.get("teacherNote").isTextual()) {
        String newNote = payload.get("teacherNote").asText();
        // Write newNote value, including empty string if allowed.
    } else {
        throw new IllegalArgumentException("teacherNote must be string or null");
    }
}
```

This snippet illustrates request semantics; production code also needs authorization, string length bounds, validation, and translating into statements with the full primary key.

### 7.4. Null Alone Does Not Express Business Rules

In APIs, you may need an explicit status field:

```json
{
  "calculationStatus": "PENDING",
  "completedLessons": null
}
```

This is a different contract from:

```json
{
  "calculationStatus": "READY",
  "completedLessons": 0
}
```

Never let the frontend infer "null probably means zero" if the product must distinguish uncomputed, calculation failed, and real values.

## 8. Null, TTL, Tombstones, and Consistency

### 8.1. TTL Makes Values Disappear Over Time

Cassandra supports TTL for expiring data. Example:

```sql
UPDATE learning.course_progress_by_student
USING TTL 3600
SET teacher_note = 'Temporary note'
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND student_id = 22222222-2222-2222-2222-222222222222
  AND course_id = 33333333-3333-3333-3333-333333333333;
```

Once expired, `teacher_note` has no live value and the application reads `null`. That does not mean a client just submitted a note-deletion request. Both TTL expirations and explicit deletes produce tombstones in Cassandra.

If an API needs to know *why* a field is absent, record **status/lifecycle metadata** in an appropriate model rather than guessing from entity `null`s.

### 8.2. Tombstones Are Normal, Yet High Counts Are a Warning

Tombstones implement deletes across a distributed cluster. Still, writing unnecessary NULLs, overly short TTLs, or bulk deletes strains reads and compaction.

Signals to monitor:

- Rising read latency on partitions with many deleted/expired cells.
- Tombstone warnings or failure threshold alerts per Cassandra configuration.
- Unbounded partition growth and oversized pages.
- Redundant mutations from repositories or batch writers emitting NULLs for unchanged columns.

Remedies depend on root cause: use UNSET/partial statements, adjust TTLs, bucket large partitions, or redesign the read path. Never raise `tombstone_warn_threshold` to mask a flawed write pattern.

### 8.3. Consistency Does Not Turn NULL into Zero or Vice Versa

Levels like `LOCAL_ONE` and `LOCAL_QUORUM` govern how many replicas participate in reads/writes and consistency guarantees across the cluster. During transient windows, replicas may not observe the exact same version yet, causing reads to vary by consistency and timing.

Regardless of which replica responds, **CQL NULL never means "equal to 0"**. Java mapping can make the two look identical if you use primitive getters or primitive fields. Fix data boundaries first before blaming consistency.

### 8.4. No Relational Transactions Across Multiple Projections

Suppose student progress lives in both `course_progress_by_student` and a `students_by_course` table to serve another query. An update can succeed on the first table and fail on the second. Writing both through Spring Data repositories does not create a JPA-style multi-table ACID transaction.

If a property is missing because projections are out of sync, the service needs an eventual consistency contract, retries, and reconciliation. An `Integer` wrapper cannot fix missing synchronization logic; wrappers only **represent** what was read accurately.

## 9. Legacy Data and Schema Evolution

Missing-value bugs commonly surface when adding columns to an existing table.

Suppose the table initially stored only:

```sql
CREATE TABLE IF NOT EXISTS learning.progress_legacy (
    tenant_id uuid,
    student_id uuid,
    course_id uuid,
    completed_lessons int,
    PRIMARY KEY ((tenant_id, student_id), course_id)
);
```

Months later, `certified` is added:

```sql
ALTER TABLE learning.progress_legacy
ADD certified boolean;
```

`ALTER TABLE` **does not backfill `false`** onto historical rows. Reading older data returns `NULL` for `certified`.

A sensible upgrade path:

1. **Add the column** before new code starts reading or writing it.
2. **Change the entity** to `Boolean certified` to accept unpopulated legacy rows.
3. **Define what legacy missing data means**: "not decided yet" or "default not passed"?
4. **Controlled backfill** if business logic truly needs values; avoid hammering all partitions at once.
5. **Test both old and new rows** before enforcing constraints in services/APIs.
6. If considering `boolean` in the future, only do so with airtight guarantees across every read path and incomplete-row case. In distributed systems where missing values occur over time, keeping `Boolean` is usually safer.

**Never backfill `false` just to dodge a `NullPointerException`** when `false` means "evaluated and failed." That corrupts business data.

## 10. Mapping in Paginated Results and Projections

Cassandra commonly returns results in pages to avoid loading an entire large partition. Paging state resumes the **exact same CQL and bound parameters**; it does not alter how Java represents NULLs.

Cases to test:

- First page and later pages mixing rows written before and after a column was added.
- Entities/projections on later pages do not lose fields due to omitted columns.
- Code never calls `getInt` and mistakes NULL for `0`.
- APIs do not treat `Optional.empty()` from a single property as "no more pages left."
- Paging tokens are used strictly with the same CQL and request context, never transferred to another query.

If you only need `course_id` and `completed_lessons`, build a projection/DTO instead of mapping into a full entity with other nullable fields. That cuts payload size and prevents accidentally saving back an incomplete record.

Even so, **selecting fewer columns alone does not make a query efficient**. Queries must still align with partition keys, clustering bounds, and Cassandra limits; do not rely on `ALLOW FILTERING` as a default shortcut.

## 11. Mandatory Testing for Potentially Missing Data

An integration test should run against real Cassandra (e.g., Testcontainers) and verify the difference between a missing row, a NULL column, `0`, `false`, and UNSET. Unit tests mocking repositories cannot verify how drivers/converters handle CQL.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Missing row | Query an unwritten primary key | `findById` returns `Optional.empty()` |
| Row exists, `completed_lessons` unwritten | INSERT key + another column | `Integer completedLessons == null` |
| Explicit 0 written | UPDATE `completed_lessons = 0` | `Integer.valueOf(0)`, not null |
| Row exists, `certified` unwritten | INSERT omitting `certified` | `Boolean certified == null` |
| Explicit `certified = false` written | UPDATE boolean | `Boolean.FALSE`, not null |
| Column-level delete | `DELETE teacher_note` or SET NULL | Property becomes null |
| UNSET a placeholder | Existing value, UPDATE another column with UNSET | Existing value preserved |
| Java primitive getter on NULL | Row has NULL column | `getInt` returns 0 / `getBoolean` returns false; `isNull` is true |
| Partial SELECT | Select only key + count | Never save back as a full entity |
| New column on old rows | `ALTER TABLE ADD certified` | Old rows can read null |
| Expired TTL | Write column with short TTL in controlled test | Column has no live value left |
| Multi-page pagination | More than one page mixing null and non-null | Distinction preserved across pages |

### 11.1. Repository Assertion Example

The following shows how to assert nullable values after the test creates the keyspace/table and defines `CourseProgress` with required constructors/accessors:

```java
import static org.assertj.core.api.Assertions.assertThat;

CourseProgress progress = repository.findById(key).orElseThrow();

assertThat(progress.getCompletedLessons()).isNull();
assertThat(progress.getCertified()).isNull();

// After updating the same row:
// completed_lessons = 0, certified = false
CourseProgress updated = repository.findById(key).orElseThrow();

assertThat(updated.getCompletedLessons()).isEqualTo(0);
assertThat(updated.getCertified()).isFalse();
```

Never write assertions like `assertThat(progress.getCompletedLessons() == 0)` for nullable fields: it risks an unboxing `NullPointerException` and fails to express the missing-data case.

### 11.2. Avoiding Misleading Tests

Tests should have:

- Explicitly created CQL schemas rather than relying on accidental entity auto-creation.
- Isolated test keys and fixtures covering "column omitted", "NULL written", and "0/false written".
- Verification queries using the **exact same primary key**; do not scan tables to locate test data.
- Coverage of both Spring Data mapping **and** direct Java Driver queries if the application uses both.
- Zero shared state with production clusters or other developers' data.
- Cleanup scoped strictly to test-owned keys.

Simply instantiating `new CourseProgress()` in memory and inspecting Java defaults **does not verify** how the mapper reads NULL columns from Cassandra.

## 12. Practical Design Rules

Before picking a Java field type, answer three questions:

1. **Can the value legitimately be absent?** If yes, prefer wrappers or domain types representing presence/status.
2. **Does `0`/`false` mean something different from "unknown"?** If yes, never use a primitive to represent both.
3. **Must the app preserve, clear, or update when a request omits a field?** If all three behaviors are needed, design a tri-state PATCH and matching CQL.

A quick decision table:

| Requirement | Suggested Design |
| --- | --- |
| Progress is always written as `0` on creation and `0` is valid | `int` may be used after verifying all read/write paths and migrations |
| Progress can be "not calculated yet" | `Integer` + calculation status if needed |
| Certification has pending/pass/fail states | Nullable `Boolean` or explicit status enum |
| Note can be blank | `String`, clarifying null vs. empty string |
| PATCH omitting a field keeps it | CQL updating only specified columns or UNSET bind variables |
| PATCH sending null clears the field | CQL NULL/DELETE under an explicit policy |
| Data uses TTL | Nullable mapping and lifecycle logic per requirements |
| Reading from a partial projection | Dedicated DTO/projection; never save as a full entity |
| Nullable data where API wants a default | Apply default at DTO/service layer without silently altering stored data |
| Need to query pending records by status | Explicit status field and query-aligned table; avoid cluster-wide NULL filtering |

## 13. Self-Guided Practice Exercise

Suppose `course_progress_by_student` contains three rows:

| course_id | completed_lessons | certified | teacher_note |
| --- | --- | --- | --- |
| C1 | NULL (not calculated) | NULL (undecided) | NULL |
| C2 | 0 | false | Empty string |
| C3 | 12 | true | `"Completed"` |

Answer:

1. If the Java entity uses `int completedLessons` and `boolean certified`, which rows can be misinterpreted? Why?
2. If it uses `Integer` and `Boolean`, how do the Java representations of C1 and C2 differ?
3. With `CqlSession`, why isn't `row.getInt("completed_lessons")` sufficient to distinguish C1 and C2?
4. When sending PATCH `{"teacherNote": null}` for C3, what must happen? What if `teacherNote` is omitted?
5. When changing C3's `completed_lessons` to 13, how do you guarantee `teacher_note` stays intact?
6. If `score_percent` is added to a populated table, why don't existing rows automatically get `0.0`?
7. If `certified` was deleted or expired by TTL, can `NULL` reveal the reason it is missing?
8. Why does `Optional.empty()` from `findById` differ from `getCertified() == null` on an existing entity?
9. When a service updates two denormalized tables, does using `Boolean` automatically keep both copies synchronized?
10. To list all uncertified courses across all students, does simply adding `findByCertifiedNull()` solve the partitioning problem?

**Answer Hints:**

- C1 requires nullable wrappers or a separate status, because `0` and `false` in C2 are real values.
- Java Driver primitive getters return defaults on NULL; use `isNull` or object getters.
- PATCH sending null actively clears; omitting the field preserves existing data using partial CQL/UNSET.
- `ALTER TABLE ADD` does not backfill legacy rows. NULL carries no reason for why a value is absent.
- Row not found differs from row found with a missing property.
- Nullable mapping never replaces query-driven table design, projection synchronization, or consistency policies.

## 14. Key Takeaways

**Missing data does not equal zero or `false`.** Cassandra allows rows to omit regular columns; on read, columns without live values appear as `NULL`. Java primitives cannot hold `null`, easily erasing critical business distinctions.

**When writing, clearly separate `NULL` and `UNSET`.** CQL NULL/DELETE removes the previous value and can create tombstones; UNSET skips updating the corresponding bind variable. Never accidentally turn a PATCH into column deletion via a partial entity and `save()`.

**Spring Data Cassandra provides entity mapping, repositories, and templates, yet Java type choices, API contracts, and update strategies remain the application's responsibility.** For potentially absent fields, wrapper types, explicit business statuses, and clear CQL queries protect data semantics end-to-end from Cassandra to your API.

### References

- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — JSON, DEFAULT NULL and DEFAULT UNSET](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/json.html)
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Apache Cassandra Java Driver — Prepared Statements and UNSET](https://docs.datastax.com/en/developer/java-driver/4.14/manual/core/statements/prepared/)
- [Apache Cassandra Java Driver — GettableByIndex](https://docs.datastax.com/en/drivers/java/latest/com/datastax/oss/driver/api/core/data/GettableByIndex.html)
