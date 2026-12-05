# SINGLE_TABLE strategy and discriminator columns

A learning platform may store text lessons and video lessons. Both have an ID and a title, yet text lessons have text body content whereas video lessons have a URL and duration. If both types genuinely belong to the same business hierarchy, JPA can map them using entity inheritance.

With `SINGLE_TABLE`, the entire hierarchy is stored in one table. A discriminator column tells the provider which concrete entity class each row represents.

This lesson covers mapping, constraint design, querying via Spring Data JPA, and trade-offs when schemas or subtypes change. Examples use `jakarta.persistence` annotations; DDL with specific constraints is illustrated using PostgreSQL.

## 1. One Java hierarchy, one data table

Java model:

```mermaid
classDiagram
    class Lesson {
        <<abstract>>
        Long id
        String title
    }
    class TextLesson {
        String textBody
    }
    class VideoLesson {
        String videoUrl
        Integer durationSeconds
    }
    Lesson <|-- TextLesson
    Lesson <|-- VideoLesson
```

Physical table might be:

| id | content_type | title | text_body | video_url | duration_seconds |
|---:|---|---|---|---|---:|
| 1 | TEXT | JPA Transactions | Article content… | NULL | NULL |
| 2 | VIDEO | Mapping entity | NULL | https://media.example/lesson-2 | 600 |

Each concrete entity corresponds to one row in the `lesson_content` table. There is no parent-table row plus child-table row as in the `JOINED` model.

Subtype-specific columns must be physically nullable for rows belonging to other subtypes. This is the trade-off noted by Jakarta Persistence for single-table inheritance. [Single table per class hierarchy](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

## 2. Three annotations with distinct roles

| Annotation | Where placed in the example? | Responsibility |
|---|---|---|
| `@Inheritance(strategy=SINGLE_TABLE)` | Root entity `Lesson` | Chooses how to store the hierarchy |
| `@DiscriminatorColumn` | Root entity `Lesson` | Chooses name and type of the identifying column |
| `@DiscriminatorValue` | Each concrete entity | Chooses the value identifying the row type |

Condensed example:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
        name = "content_type",
        discriminatorType = DiscriminatorType.STRING,
        length = 16)
public abstract class Lesson {
    // ID và thuộc tính chung.
}

@Entity
@DiscriminatorValue("TEXT")
public class TextLesson extends Lesson {
    // Thuộc tính của bài văn bản.
}
```

The root can be an abstract entity. Abstract prevents Java code from directly creating `new Lesson(...)`, yet the root remains an entity type usable in JPQL, associations, and polymorphic repositories.

Discriminator values are needed only for stored concrete types. Do not assign a value to try to persist rows of an abstract class.

## 3. Explicit discriminator declarations

If no discriminator column is declared when the mechanism needs one, JPA defaults to name `DTYPE` and type `STRING`; default length for a string discriminator is `31`. Declare them explicitly to make the schema easier to read and manage. [DiscriminatorColumn API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/DiscriminatorColumn.html)

With a string discriminator, if no value is declared, the default value is tied to the entity name. Therefore, renaming an entity can affect the stored data contract. [DiscriminatorValue API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/discriminatorvalue)

The example chooses:

```text
TEXT  → TextLesson
VIDEO → VideoLesson
```

The two values must be unique within the hierarchy and short enough for `content_type`. They are stable schema codes, not UI labels to be translated into user languages.

Do not use a fully qualified Java name including package as a discriminator just because it is auto-generated. A package refactor should not inadvertently become a bulk data change.

`CHAR` or `INTEGER` discriminators can be used if suitable for the schema. When using numbers, maintain a clear convention table; the number `1` does not self-document business type better than the string `TEXT`.

## 4. Root entity holds the ID and shared data

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorColumn;
import jakarta.persistence.DiscriminatorType;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
import jakarta.persistence.Table;

@Entity
@Table(name = "lesson_content")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
        name = "content_type",
        discriminatorType = DiscriminatorType.STRING,
        length = 16)
public abstract class Lesson {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    protected Lesson() {
    }

    protected Lesson(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title must not be blank");
        }
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

The ID belongs to the root and is shared across the entire hierarchy. Two rows of different subtypes cannot collide on primary key in the same table.

The example uses identity to keep the mapping short. That is an illustrative choice, not a requirement of `SINGLE_TABLE`; another generator suitable for the database and batch-import needs can be chosen.

Shared attributes required for all types, such as `title`, can be protected with column-wide `NOT NULL`. The constructor validates the non-blank rule on the application creation path; the corresponding DB constraint remains a separate design concern.

## 5. Concrete entities declare only their own parts

### 5.1. Text lesson

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

@Entity
@DiscriminatorValue("TEXT")
public class TextLesson extends Lesson {
    @Column(name = "text_body", length = 10000)
    private String textBody;

    protected TextLesson() {
    }

    public TextLesson(String title, String textBody) {
        super(title);
        if (textBody == null || textBody.isBlank()) {
            throw new IllegalArgumentException("textBody must not be blank");
        }
        this.textBody = textBody;
    }

    public String getTextBody() {
        return textBody;
    }
}
```

### 5.2. Video lesson

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

@Entity
@DiscriminatorValue("VIDEO")
public class VideoLesson extends Lesson {
    @Column(name = "video_url", length = 1000)
    private String videoUrl;

    @Column(name = "duration_seconds")
    private Integer durationSeconds;

    protected VideoLesson() {
    }

    public VideoLesson(String title, String videoUrl, int durationSeconds) {
        super(title);
        if (videoUrl == null || videoUrl.isBlank()) {
            throw new IllegalArgumentException("videoUrl must not be blank");
        }
        if (durationSeconds <= 0) {
            throw new IllegalArgumentException("durationSeconds must be positive");
        }
        this.videoUrl = videoUrl;
        this.durationSeconds = durationSeconds;
    }

    public String getVideoUrl() {
        return videoUrl;
    }

    public Integer getDurationSeconds() {
        return durationSeconds;
    }
}
```

Each public class resides in its corresponding Java file when deployed. Do not add separate `@Table` annotations to the two subclasses and expect three tables under this strategy.

Subtype-specific columns must not be declared `nullable=false` across the whole table simply because they are required in the Java subtype. TEXT rows have no `duration_seconds`; VIDEO rows have no `text_body`.

The constructors in the example only check the listed rules. Validation on length, URL format, or content still needs to be added at appropriate boundaries if required by the application.

## 6. Discriminator-based constraints instead of table-wide NOT NULL

An illustrative PostgreSQL migration:

```sql
create table lesson_content (
    id bigint generated by default as identity primary key,
    content_type varchar(16) not null,
    title varchar(200) not null,
    text_body varchar(10000),
    video_url varchar(1000),
    duration_seconds integer,
    constraint ck_lesson_content_shape check (
        (
            content_type = 'TEXT'
            and text_body is not null
            and video_url is null
            and duration_seconds is null
        )
        or
        (
            content_type = 'VIDEO'
            and text_body is null
            and video_url is not null
            and duration_seconds is not null
            and duration_seconds > 0
        )
    )
);
```

The constraint describes two valid data shapes. Subtype-specific columns remain declaratively nullable to serve other types, yet a VIDEO row cannot lack a duration.

The `is not null` conditions are intentional. SQL has three-valued logic; a comparison expression with null can evaluate to unknown. Do not write only `duration_seconds > 0` and assume it simultaneously substitutes for the non-null condition in every check.

The check in the example does not reject whitespace-only strings. If that rule must be protected in the DB, add an expression matching the database and the system's string contract.

Do not assume JPA automatically generates this full conditional constraint from subclass constructors or annotations. Manage it in migrations and verify on the target database.

## 7. Provider writes and reads the discriminator column

When persisting:

```java
entityManager.persist(new TextLesson("Giao dịch", "Nội dung bài học"));
entityManager.persist(new VideoLesson(
        "Mapping entity", "https://media.example/mapping", 600));
```

SQL may carry semantics such as:

```sql
insert into lesson_content (title, text_body, content_type)
values (?, ?, 'TEXT');

insert into lesson_content (title, video_url, duration_seconds, content_type)
values (?, ?, ?, 'VIDEO');
```

This is conceptual SQL. Column ordering, parameters, ID retrieval, and null columns can differ by provider/dialect.

Business code does not need to assign a `contentType` field for the provider to know the type. The concrete entity class and discriminator mapping already supply that information.

When reading a row via the root, the provider uses the discriminator to determine which subtype to materialize. The discriminator does not only serve a WHERE filter; it is part of the mapping between data and object types.

If the database contains an unmapped discriminator, do not expect the provider to silently ignore it or instantiate an abstract root. That is incompatible data/schema that must be detected and handled intentionally.

## 8. A repository on the root is a polymorphic repository

```java
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface LessonRepository extends JpaRepository<Lesson, Long> {
    List<Lesson> findByTitleContainingIgnoreCase(String title);
}
```

The repository can save subtypes:

```java
Lesson text = repository.save(
        new TextLesson("Giao dịch", "Nội dung về transaction"));

Lesson video = repository.save(
        new VideoLesson("Khóa lạc quan", "https://media.example/locking", 480));
```

`findAll`, `findById`, or queries by title on the root can return `TextLesson` and `VideoLesson`. An abstract root does not invalidate polymorphic queries.

Do not assume every returned element is a video and cast the whole list. If a business flow serves only videos, choose a subtype-specific query or repository to make the intent clear.

A subtype repository:

```java
public interface VideoLessonRepository
        extends JpaRepository<VideoLesson, Long> {
    List<VideoLesson> findByDurationSecondsGreaterThanEqual(Integer seconds);
}
```

Needs `JpaRepository` and `List` imports as in the prior example. Queries on the subtype consider only that subtype and its further subclasses if the hierarchy is later extended.

## 9. JPQL uses entity types, not necessarily raw discriminators

Querying the entire hierarchy:

```jpql
select l
from Lesson l
order by l.id
```

Querying videos:

```jpql
select v
from VideoLesson v
where v.durationSeconds >= :minimumSeconds
order by v.id
```

Querying exact type via root:

```jpql
select l
from Lesson l
where type(l) = VideoLesson
```

`TYPE` expresses the concrete type. If `VideoLesson` later has another subclass, an exact-type filter and a query on `VideoLesson` will not necessarily have the same result set: an entity query is polymorphic, whereas exact type selects only that exact type.

`content_type` is a SQL column name and does not automatically become a JPQL attribute named `contentType`. The example has no such persistent property, so a derived query `findByContentType(...)` on the root has no basis solely because the database has a discriminator column.

If you need to access subtype attributes from a root expression, evaluate `TREAT` according to query needs. Usually a direct query on the subtype is easier to read than adding unnecessary downcasts.

## 10. Do not map the discriminator as an arbitrarily mutable field

Misleading pattern:

```java
@Column(name = "content_type")
private String contentType;
```

The provider already manages that column for inheritance. Adding another writable mapping can cause duplicate mappings or mislead readers into thinking a subclass can be changed via a setter.

If you genuinely need to inspect the discriminator code on the object, evaluate a read-only mapping and provider behavior, or represent the type via DTOs/Java behavior. There is no need to add that field for the basic example.

Also distinguish:

- Entity type: TEXT or VIDEO, affecting structure and mapping.
- Lifecycle status: DRAFT, PUBLISHED, ARCHIVED.

Status frequently changes per business rules and can be a regular enum attribute. Do not use the discriminator as a status column just because both have a small set of values.

## 11. Changing a discriminator is not changing a normal string

A Java object currently of type `TextLesson` does not turn into `VideoLesson` after running SQL that updates `content_type`.

If updated directly in the DB while the persistence context holds the old object, the provider may still see the previously loaded type and state. Second-level caches, associations, and other instances complicate things further.

If business rules frequently require changing types:

1. Determine whether it is genuinely a stable inheritance relationship or simply content with multiple components/configurations.
2. Evaluate composition or a more suitable model.
3. If data migration is required, design a transaction/migration preserving IDs, references, and constraints as required.
4. Handle the relevant persistence context and caches; do not treat this as a normal setter.

Do not offer a single `UPDATE content_type` statement as a general solution for switching subtypes. The new row must have the right shape and readers must understand the new type.

## 12. Performance: one table does not mean zero trade-offs

A polymorphic query does not need to join hierarchy tables just to fetch inherited attributes. This is a common advantage of `SINGLE_TABLE`. However, associations from lessons to authors, courses, or other resources can still trigger joins/N+1 depending on mapping and fetch plans.

Costs to weigh:

- The table contains the union of columns of all subtypes, which can become wide and sparse with nulls.
- Entity-returning queries may read more columns than a projection serving a small screen.
- All subtypes share the write load, indexes, and operations of a single table.
- Adding subtypes can entail adding columns and migrating the shared table.
- Overly wide tables and large attributes can produce different I/O patterns than expected.

Do not assert `SINGLE_TABLE` is always fastest for every workload. Measure against queries, row width, indexes, subtype ratios, and real database characteristics.

If queries frequently filter by type and sort by ID, you can evaluate an index such as:

```sql
create index ix_lesson_content_type_id
    on lesson_content (content_type, id);
```

This is a candidate for a specific pattern, not a mandatory index. A discriminator column with only two values typically has low selectivity; a standalone index on it may not be useful. Check execution plans before and after with representative data.

For unique rules applying to only one subtype, consider conditional constraints/indexes depending on database capabilities. A table-wide `UNIQUE` on the shared table may have a different scope than what the business actually wants.

## 13. Brief comparison with other models

| Model | How stored | When to consider |
|---|---|---|
| `SINGLE_TABLE` | One table for the hierarchy, with discriminator | Many polymorphic queries, subtypes do not make schema overly wide |
| `JOINED` | Root table and subtype tables linked by PK | Want separate per-type columns and constraints, willing to accept joins |
| `TABLE_PER_CLASS` | Table per concrete type | Certain specialized models/queries; evaluate unions and provider support |
| `@MappedSuperclass` | Inherits mappings into separate entities | Only want to reuse fields, no need for a polymorphic root entity |
| Composition | Entity links to another component | Type/structure changes or lacks a stable "is-a" relationship |

`@MappedSuperclass` does not create a root entity usable in JPQL like `Lesson`. It is not equivalent to `SINGLE_TABLE` merely because Java code also uses `extends`.

Choosing inheritance just to share a few fields easily leads to a hard-to-evolve hierarchy. First check whether subtypes can be used interchangeably in shared business operations.

## 14. Testing writing and reading the right subtype

An illustrative round-trip test:

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class LessonInheritanceTest {
    @Autowired
    EntityManager entityManager;

    @Test
    void restoresConcreteTypesWhenLoadingThroughRoot() {
        TextLesson text = new TextLesson("Transaction", "Nội dung bài học");
        VideoLesson video = new VideoLesson(
                "Mapping", "https://media.example/mapping", 600);

        entityManager.persist(text);
        entityManager.persist(video);
        entityManager.flush();

        Long textId = text.getId();
        Long videoId = video.getId();
        entityManager.clear();

        Lesson loadedText = entityManager.find(Lesson.class, textId);
        Lesson loadedVideo = entityManager.find(Lesson.class, videoId);

        assertThat(loadedText).isInstanceOf(TextLesson.class);
        assertThat(((TextLesson) loadedText).getTextBody())
                .isEqualTo("Nội dung bài học");

        assertThat(loadedVideo).isInstanceOf(VideoLesson.class);
        assertThat(((VideoLesson) loadedVideo).getDurationSeconds())
                .isEqualTo(600);
    }
}
```

`clear()` is critical because without it, `find` can return the still-managed object, failing to prove the provider read the discriminator from the DB to reconstruct the type.

This test only checks round-trip mapping in the test database. To verify PostgreSQL CHECK/DDL constraints, run migrations against a PostgreSQL test instance with an appropriate datasource and avoid having the test silently substitute another database engine.

Do not compare `getClass()` strictly in every situation involving proxies just to check an entity's subtype. An `isInstanceOf` assertion usually expresses what needs to be proved more clearly.

## 15. Schema and query verification matrix

| Scenario | What to verify |
|---|---|
| Persist valid TEXT | One row, TEXT discriminator, video columns null |
| Persist valid VIDEO | One row, VIDEO discriminator, text column null |
| Load via root | Restores exact concrete type |
| Query root | Can return multiple subtypes |
| Query VideoLesson | Does not return TextLesson |
| Direct SQL creates VIDEO missing duration | DB constraint rejects per policy |
| Direct SQL uses unknown type | Constraint/migration protects valid type set |
| Rename entity while keeping DiscriminatorValue | Old data still recognized via stable code |
| Polymorphic paginated query | Stable ordering and accurate result scope |
| Add new subtype | Readers, writers, and constraints coordinate properly |

To test DB constraints, use SQL/JDBC in a test environment or a write path that truly reaches the DB. A Java constructor rejecting bad input does not prove the check constraint exists in the schema.

When paginating, include a unique tie-breaker like ID to reduce unstable ordering from duplicate titles. Also consider appropriate projections if a screen needs only a few shared fields instead of the whole entity.

## 16. Adding subtypes and changing discriminator codes safely

Suppose adding `QuizLesson` with code `QUIZ`:

1. Add necessary subtype-specific columns per compatibility plan.
2. Update the shape constraint to accept the new type when appropriate.
3. Deploy readers that understand the new subtype.
4. Enable writers creating QUIZ only once relevant readers can read it.
5. Verify root queries, polymorphic repositories, serialization, and APIs that relied on old types.

In a rolling deployment, older instances may not yet know the new discriminator while still running root queries against the shared table. "The schema migration added the column" does not solve ORM reader compatibility.

If changing code `TEXT` to another code, you need a data migration and a compatibility plan. Changing the annotation alone does not rewrite existing data.

Do not arbitrarily add a Hibernate-specific fallback for unknown discriminators and treat all data as valid. A fallback can be an intentional legacy-schema solution, provided you understand the data types, queries, and business rules it represents.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Each subclass still has its own table | Schema design mismatches `SINGLE_TABLE` | One table holding both shared and specific attributes |
| Required subtype columns marked table-wide NOT NULL | Rows of other subtypes cannot be saved | Use physically nullable columns and per-type constraints |
| Discriminator treated as a status enum | Changing data leaves objects/caches with wrong types | Separate subtypes from lifecycle status |
| No explicit code declared | Entity rename can affect persisted data | Choose stable `DiscriminatorValue`s |
| SQL column automatically treated as JPQL attribute | Invalid query/derived method | Use `type`, subtype query, or intentional mapping |
| Root query only returns root | Ignores polymorphism | Handle lists of multiple concrete types |
| Single table means no N+1 | Overlooks associations and fetch plans | Inspect SQL for relationships outside the hierarchy |
| Not clearing when testing subtypes | Only checking old object in context | Flush, clear, then reload |
| Adding subtype is just adding a class | Constraints and old readers become incompatible | Coordinate migrations and rollouts |
| Always choosing inheritance to reuse fields | Weak business hierarchy, hard to change types | Evaluate `MappedSuperclass` or composition |

## 18. Practice exercise

Build the lesson hierarchy following the example:

1. Create an abstract root with an explicit string discriminator.
2. Create two concrete subtypes without declaring separate tables.
3. Write a single-table migration with per-type shape constraints.
4. Persist each type, clear context, then load through the root to verify types.
5. Write one root query and one subtype query; compare SQL and results.
6. Attempt to insert invalid data via SQL in the lab and confirm the constraint rejects it.
7. Design a third subtype and list schema/reader/writer changes.
8. Explain why changing publication status should not change the discriminator.

Document what is protected by constructors, validation, JPA mapping, and the database. One layer working does not automatically prove the remaining layers are right.

## 19. Completion criteria

After this lesson, you should be able to:

- Explain one table for the entire hierarchy and the discriminator's role when materializing entities.
- Place annotations accurately on the root and concrete subtypes.
- Choose stable discriminator values independent of UI labels or arbitrary refactors.
- Design physically nullable subtype columns and per-subtype constraints when needed.
- Use polymorphic repositories/JPQL within proper scope without confusing column names with properties.
- Evaluate single-table query benefits alongside wide-schema and shared-workload costs.
- Verify round-trips and constraints at the right test layers.
- Coordinate subtype/discriminator changes with schemas and reader versions.

`SINGLE_TABLE` works well when the hierarchy has clear business meaning and polymorphic read benefits are significant. The discriminator column is the contract between stored data and entity types; managing it alongside constraints, queries, and schema evolution keeps the model consistent as the system changes.
