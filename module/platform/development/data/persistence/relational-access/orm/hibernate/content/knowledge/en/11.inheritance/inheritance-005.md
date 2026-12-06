# Discriminator Columns and Subtype Discriminator Values

When mapping **inheritance** in JPA/Hibernate, a Java class can be the parent of multiple concrete entity types. For instance, a content management application has a base class `ContentItem` and two subclasses `ArticleContent` (articles) and `VideoContent` (videos). On the Java side, we use `extends` and polymorphism; on the relational database side, Hibernate must know **which specific Java class** a row corresponds to when reading data.

With the **single table per hierarchy** inheritance strategy (`InheritanceType.SINGLE_TABLE`), that information typically resides in a **discriminator column**. Each subclass is associated with a **discriminator value**. The two standard Jakarta Persistence annotations expressing this mechanism are **`@DiscriminatorColumn`** and **`@DiscriminatorValue`**.

This lesson explains how discriminators work, how to declare them on parent and child classes, their impact on table structure, polymorphic queries, differences across `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS`, and data maintenance issues when evolving the hierarchy. Examples use Jakarta Persistence (`jakarta.persistence.*`) and Hibernate ORM; SQL illustrations follow PostgreSQL.

## 1. Why Does Hibernate Need to Distinguish Subtypes?

Suppose we have the model:

~~~text
                      ContentItem
                  (id, title, status)
                           |
              +------------+------------+
              |                         |
        ArticleContent             VideoContent
         (wordCount)              (durationSeconds)
~~~

In Java:

~~~java
ContentItem item = ...;

if (item instanceof ArticleContent article) {
    System.out.println(article.getWordCount());
} else if (item instanceof VideoContent video) {
    System.out.println(video.getDurationSeconds());
}
~~~

The code above requires the runtime object to actually be an `ArticleContent` or `VideoContent`. If the database stores everything in a single table, the `id`, `title`, and `status` columns are insufficient for Hibernate to know which class to instantiate. Even a row with `word_count = NULL` is not guaranteed to be a video, because the value might be missing due to legacy data or business rules.

A discriminator column solves this by explicitly recording the row type:

| id | content_kind | title | status | word_count | duration_seconds |
| ---: | --- | --- | --- | ---: | ---: |
| 1 | ARTICLE | JPA basics | PUBLISHED | 1250 | `NULL` |
| 2 | VIDEO | Hibernate in 10 minutes | DRAFT | `NULL` | 600 |
| 3 | ARTICLE | Entity mapping | DRAFT | 2100 | `NULL` |

In this example:

- Rows with `content_kind = 'ARTICLE'` are mapped to `ArticleContent`.
- Rows with `content_kind = 'VIDEO'` are mapped to `VideoContent`.
- Columns shared across the entire hierarchy reside in the same `content_items` table.
- Columns dedicated to each subtype also reside in that table, typically holding `NULL` for rows belonging to other subtypes.

**`content_kind` is entity-type identification metadata**, not the row's ID. The ID remains `id`. A single table can contain row `id=1` as `ArticleContent` and row `id=2` as `VideoContent`, both belonging to the `ContentItem` hierarchy.

## 2. `@Inheritance` Determines the Inheritance Storage Strategy

JPA defines three primary entity inheritance strategies:

| Strategy | Basic Table Structure | What Role Does the Discriminator Play? |
| --- | --- | --- |
| `InheritanceType.SINGLE_TABLE` | One table holding all entities in the hierarchy | **Usually the primary mechanism** for Hibernate to identify each row's subtype |
| `InheritanceType.JOINED` | Parent table for shared fields, child tables for specific fields, sharing primary keys | A discriminator can be declared; **not always mandatory** because subtypes can be inferred from child tables |
| `InheritanceType.TABLE_PER_CLASS` | Each concrete entity has a table containing all needed columns | No shared table holding a discriminator for all subtypes; polymorphic queries usually combine table results |

Example choosing the single-table strategy:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
public abstract class ContentItem {
    // ...
}
~~~

`@Inheritance` is placed on the **root entity class of the hierarchy**, not on each child class. If no strategy is declared, JPA defaults to `SINGLE_TABLE` for entity hierarchies, though **explicit declaration** generally helps readers understand the intended design.

Keep in mind: `@DiscriminatorColumn` and `@DiscriminatorValue` do not choose the strategy in place of `@Inheritance`. They supply classification details according to the strategy the hierarchy uses.

## 3. Complete Example with `SINGLE_TABLE`

We build a hierarchy with an abstract parent class `ContentItem` and two child classes `ArticleContent` and `VideoContent`.

The classes are in package:

~~~text
com.example.content.domain
  ContentItem.java
  ArticleContent.java
  VideoContent.java
~~~

### 3.1. Parent Class Declaring the Discriminator Column

**`ContentItem.java`:**

~~~java
package com.example.content.domain;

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
import java.util.Objects;

@Entity
@Table(name = "content_items")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "content_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 16
)
public abstract class ContentItem {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    @Column(name = "status", nullable = false, length = 20)
    private String status;

    protected ContentItem() {
        // Constructor for JPA/Hibernate.
    }

    protected ContentItem(String title) {
        this.title = Objects.requireNonNull(title);
        this.status = "DRAFT";
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getStatus() {
        return status;
    }

    public void publish() {
        this.status = "PUBLISHED";
    }

    public void rename(String newTitle) {
        this.title = Objects.requireNonNull(newTitle);
    }
}
~~~

Meaning:

- `@Entity`: the parent class is an entity type in the JPA model, even though declared `abstract`.
- `@Inheritance(SINGLE_TABLE)`: the entire hierarchy uses the `content_items` table.
- `@DiscriminatorColumn(name = "content_kind")`: selects the discriminator column name in the table.
- `discriminatorType = DiscriminatorType.STRING`: stores entity type values as strings.
- `length = 16`: specifies the length of the string discriminator column when the provider generates DDL.
- `id`, `title`, and `status`: shared attributes inherited by both child classes.

An `abstract` parent class means the application does not invoke `new ContentItem(...)`; it can still appear in **polymorphic queries** such as `SELECT c FROM ContentItem c`. If the parent class is a concrete entity (non-`abstract`), it can also have its own data rows and may require `@DiscriminatorValue`.

### 3.2. Child Classes Declaring Discriminator Values

**`ArticleContent.java`:**

~~~java
package com.example.content.domain;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

@Entity
@DiscriminatorValue("ARTICLE")
public class ArticleContent extends ContentItem {
    @Column(name = "word_count")
    private Integer wordCount;

    protected ArticleContent() {
    }

    public ArticleContent(String title, int wordCount) {
        super(title);
        if (wordCount < 0) {
            throw new IllegalArgumentException(
                "Word count must be non-negative"
            );
        }
        this.wordCount = wordCount;
    }

    public Integer getWordCount() {
        return wordCount;
    }

    public void updateWordCount(int value) {
        if (value < 0) {
            throw new IllegalArgumentException(
                "Word count must be non-negative"
            );
        }
        this.wordCount = value;
    }
}
~~~

**`VideoContent.java`:**

~~~java
package com.example.content.domain;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

@Entity
@DiscriminatorValue("VIDEO")
public class VideoContent extends ContentItem {
    @Column(name = "duration_seconds")
    private Integer durationSeconds;

    protected VideoContent() {
    }

    public VideoContent(String title, int durationSeconds) {
        super(title);
        if (durationSeconds < 0) {
            throw new IllegalArgumentException(
                "Duration must be non-negative"
            );
        }
        this.durationSeconds = durationSeconds;
    }

    public Integer getDurationSeconds() {
        return durationSeconds;
    }

    public void updateDuration(int seconds) {
        if (seconds < 0) {
            throw new IllegalArgumentException(
                "Duration must be non-negative"
            );
        }
        this.durationSeconds = seconds;
    }
}
~~~

The two `@DiscriminatorValue` annotations specify the value stored in `content_kind` for each subtype:

~~~text
ArticleContent   →  content_kind = 'ARTICLE'
VideoContent     →  content_kind = 'VIDEO'
~~~

Child classes **do not declare a separate `@Table`** in `SINGLE_TABLE`, because they share the parent class's `content_items` table. If each subtype needs its own table, evaluate a different inheritance strategy.

### 3.3. Corresponding Database Table

An illustrative PostgreSQL schema:

~~~sql
CREATE TABLE content_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,

    content_kind VARCHAR(16) NOT NULL,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,

    word_count INTEGER,
    duration_seconds INTEGER,

    CONSTRAINT ck_content_kind
        CHECK (content_kind IN ('ARTICLE', 'VIDEO')),

    CONSTRAINT ck_word_count
        CHECK (word_count IS NULL OR word_count >= 0),

    CONSTRAINT ck_duration_seconds
        CHECK (duration_seconds IS NULL OR duration_seconds >= 0)
);
~~~

Notable points:

1. **Only one table** stores both child classes.
2. **One discriminator column** `content_kind` holds `ARTICLE` or `VIDEO`.
3. **One primary key** `id` is shared across the whole hierarchy, since all rows reside in the same table.
4. `word_count` is meaningful only for `ArticleContent`.
5. `duration_seconds` is meaningful only for `VideoContent`.

In this schema example, both subtype-specific columns can be `NULL` at the table level, even if business rules require them on their respective subtypes. The next sections show how to protect that requirement with discriminator-based constraints.

## 4. Which Java Class Does Hibernate Instantiate from a Row?

When executing:

~~~java
ContentItem item = em.find(ContentItem.class, 1L);
~~~

Hibernate looks up the entity in the persistence context or loads it from the database. If row `id = 1` has `content_kind = 'ARTICLE'`, Hibernate creates (or retrieves) a managed instance corresponding to `ArticleContent`, so:

~~~java
if (item instanceof ArticleContent article) {
    System.out.println(article.getWordCount());
}
~~~

can access the `wordCount` attribute. For a row with discriminator `VIDEO`, the corresponding concrete type is `VideoContent`.

**The discriminator is the information Hibernate uses to classify the entity type when materializing a row.** The application does not manually read the string and invoke `new ArticleContent(...)` to construct the entity; the provider uses hierarchy metadata.

Because Hibernate may use proxies and lazy loading mechanisms, do not design logic that relies strictly on `item.getClass() == ArticleContent.class` in every situation. When type-specific handling is needed, use `TYPE` queries, appropriate Java polymorphism, or Hibernate-specific APIs if you truly need to inspect proxies.

### Identifiers Are Not Partitioned by Subtype

Suppose there are two rows:

~~~text
(id=1, content_kind='ARTICLE')
(id=2, content_kind='VIDEO')
~~~

`ArticleContent` does not have a separate ID range from `VideoContent`. With `SINGLE_TABLE`, all entities in the hierarchy are stored in one table with **a single primary key namespace**.

Two rows cannot share `id=1` with different `content_kind` values in the same table when `id` is the primary key.

## 5. Where Is `@DiscriminatorColumn` Declared and What Attributes Does It Have?

Standard syntax:

~~~java
@DiscriminatorColumn(
    name = "content_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 16
)
~~~

| Attribute | Meaning | Example |
| --- | --- | --- |
| `name` | Name of the discriminator column in the table | `content_kind` |
| `discriminatorType` | JPA-supported discriminator value type | `STRING`, `CHAR`, `INTEGER` |
| `length` | Length for string discriminators during DDL generation | `16` |
| `columnDefinition` | Specific SQL column definition if customization is needed | Database-dependent; limit use when portability is desired |

This annotation is typically placed on the **root entity** of a hierarchy using `SINGLE_TABLE` or `JOINED`. Placing a different `@DiscriminatorColumn` on each subtype does not mean “each child class gets its own type column” within the same inheritance tree.

If `@DiscriminatorColumn` is not specified in a `SINGLE_TABLE` hierarchy, the provider typically uses the JPA default discriminator column:

~~~text
Column name: DTYPE
Discriminator type: STRING
~~~

However, physical naming strategies or pre-existing schemas may cause the final SQL name to differ from what appears in annotations. For migration-managed systems, **declare the column explicitly** when its name and type form part of the data contract.

### `@DiscriminatorColumn` Is Not a Regular `@Column`

To map the discriminator value, declare:

~~~java
@DiscriminatorColumn(name = "content_kind")
~~~

Do not add a field such as:

~~~java
@Column(name = "content_kind")
private String kind; // Do not duplicate the discriminator column mapping.
~~~

Because Hibernate already manages this column as part of inheritance metadata. A second mapping writing to the same column can cause mapping conflicts, such as duplicate column mapping errors. If the application needs to *read* the discriminator as data for display, prefer querying the entity type with `TYPE` or a dedicated intentional read-only mapping as supported by the provider; avoid letting application code arbitrarily mutate the discriminator value via a setter.

**A discriminator differs from a business enum column.** Changing status from `DRAFT` to `PUBLISHED` can be a valid operation on an entity; changing `content_kind` from `ARTICLE` to `VIDEO` changes the **entity type** the row represents.

## 6. `@DiscriminatorValue` Binds a Subtype to a Stored Value

Example:

~~~java
@Entity
@DiscriminatorValue("ARTICLE")
public class ArticleContent extends ContentItem {
    // ...
}

@Entity
@DiscriminatorValue("VIDEO")
public class VideoContent extends ContentItem {
    // ...
}
~~~

`@DiscriminatorValue` is placed on an **entity class in the hierarchy** to specify the discriminator value for that entity. The value must be **distinct** across entity types stored in the shared table, matching the discriminator column's type and length.

Although the annotation declares `value` as a Java `String`, the physical column value can be a string, character, or integer depending on `DiscriminatorType`. For example, with numeric classification:

~~~java
@DiscriminatorColumn(
    name = "content_kind_code",
    discriminatorType = DiscriminatorType.INTEGER
)
~~~

then:

~~~java
@DiscriminatorValue("1")
public class ArticleContent extends ContentItem { /* ... */ }

@DiscriminatorValue("2")
public class VideoContent extends ContentItem { /* ... */ }
~~~

The values `"1"` and `"2"` in the annotations are interpreted as numeric discriminator values; the corresponding SQL column should have an integer type supported by the provider/database.

### What Happens If `@DiscriminatorValue` Is Omitted?

For `STRING` discriminators, the JPA default value is typically the **entity name**. This can cause new rows to store values such as:

~~~text
ArticleContent
VideoContent
~~~

If you refactor class names or change `@Entity(name = "...")`, the default value may change and legacy data will no longer match the new mapping. For numeric discriminators, implicit values may be provider-dependent.

Therefore, if data must survive deployments and potential class renames, **declare an explicit, stable `@DiscriminatorValue`**, especially when the schema is managed by migrations.

### Discriminator Values Must Fit the Column

The following example is invalid if the schema allows only one character:

~~~java
@DiscriminatorColumn(
    name = "kind",
    discriminatorType = DiscriminatorType.CHAR
)

@DiscriminatorValue("ARTICLE") // Does not fit a single-character CHAR.
public class ArticleContent extends ContentItem { /* ... */ }
~~~

With `CHAR`, choose short single-character codes such as `"A"` and `"V"`. With `STRING`, verify that `@DiscriminatorColumn(length = ...)` and the actual `VARCHAR` length accommodate every value. Never use a name longer than the column length expecting the database to handle it safely.

## 7. One Table, Multiple Subtypes, and `NOT NULL` Constraints

`SINGLE_TABLE` is convenient for polymorphic queries, but subtype-specific columns typically **cannot be declared unconditionally `NOT NULL`** across the whole table.

Consider:

~~~text
ARTICLE requires word_count
VIDEO requires duration_seconds
~~~

If the schema marks both columns `NOT NULL`:

~~~sql
word_count INTEGER NOT NULL,
duration_seconds INTEGER NOT NULL
~~~

then an `ARTICLE` row missing `duration_seconds` is invalid, and a `VIDEO` row missing `word_count` is also invalid. This is a conflict between a **table-wide** constraint and **subtype-specific** required rules.

The solution is to allow subtype columns to be `NULL` at the SQL column level, then enforce conditions based on the discriminator:

~~~sql
ALTER TABLE content_items
ADD CONSTRAINT ck_content_subtype_fields
CHECK (
       (content_kind = 'ARTICLE'
        AND word_count IS NOT NULL
        AND duration_seconds IS NULL)
    OR (content_kind = 'VIDEO'
        AND duration_seconds IS NOT NULL
        AND word_count IS NULL)
);
~~~

The constraint above assumes:

- Every row belongs to one of the two subtypes.
- `ARTICLE` always has `word_count` and does not use `duration_seconds`.
- `VIDEO` always has `duration_seconds` and does not use `word_count`.

If business rules allow rows to lack word count/duration upon initial creation, the constraint must be relaxed to match the requirement. Do not copy this `CHECK` into a real application without reviewing the data lifecycle.

### `@Column(nullable = false)` on a Subtype Field

In `SINGLE_TABLE`, be careful when writing:

~~~java
@Entity
@DiscriminatorValue("ARTICLE")
public class ArticleContent extends ContentItem {
    @Column(nullable = false)
    private Integer wordCount;
}
~~~

If DDL generation emits a direct `NOT NULL` constraint on `word_count` in the shared table, `VIDEO` rows may fail to save. Exact DDL behavior depends on provider, version, and how the schema is managed; inspect the **actual** schema rather than looking solely at annotations.

Rule of thumb: use validation/domain logic to protect subtype-required fields, combined with **discriminator-conditional CHECK constraints in the database** if enforcement across all write paths is needed, and avoid table-wide constraints that invalidate other subtypes.

## 8. Persisting Entities: Hibernate Selects the Discriminator Value

Assume the application has configured an `EntityManagerFactory emf` with the three entity classes registered and a matching schema.

Example using JPA resource-local transactions:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    ArticleContent article =
        new ArticleContent("JPA basics", 1250);

    VideoContent video =
        new VideoContent("Hibernate in 10 minutes", 600);

    em.persist(article);
    em.persist(video);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

Hibernate uses metadata to insert rows with the appropriate discriminator values. Illustrative SQL, omitting generator/binding details:

~~~sql
INSERT INTO content_items (
    content_kind, title, status, word_count, duration_seconds
)
VALUES (
    'ARTICLE', 'JPA basics', 'DRAFT', 1250, NULL
);

INSERT INTO content_items (
    content_kind, title, status, word_count, duration_seconds
)
VALUES (
    'VIDEO', 'Hibernate in 10 minutes', 'DRAFT', NULL, 600
);
~~~

The values `ARTICLE` and `VIDEO` come from the **Java type being persisted** together with `@DiscriminatorValue` metadata. In standard mappings, the application **does not call** `article.setContentKind("ARTICLE")` and needs no setter for the discriminator.

Actual `INSERT` execution timing may vary by `GenerationType.IDENTITY`, `SEQUENCE`, flush mode, and transaction. `persist` puts an object into the managed state; successful `commit` confirms the transaction's data.

### Modifying Attributes Without Changing Subtype

Inside a transaction:

~~~java
ContentItem content = em.find(ContentItem.class, 1L);
content.publish();
~~~

Hibernate can update `status` on row `id = 1` while leaving `content_kind = 'ARTICLE'` intact. Changing `status` never turns that row into a `VideoContent`.

## 9. Polymorphic Queries and Per-Subtype Queries

A major advantage of inheritance mapping is querying the parent class and receiving child types.

### 9.1. Querying the Parent Class

~~~java
List<ContentItem> allContent = em.createQuery(
    "select c from ContentItem c",
    ContentItem.class
).getResultList();
~~~

With `SINGLE_TABLE`, Hibernate can query the `content_items` table to fetch all content types. Elements in the list are instances of `ArticleContent` or `VideoContent` as appropriate.

This is a **polymorphic query**: `ContentItem` is the shared result type, while each row carries subtype information identified by the discriminator.

### 9.2. Querying a Single Child Class

~~~java
List<ArticleContent> articles = em.createQuery(
    "select a from ArticleContent a",
    ArticleContent.class
).getResultList();
~~~

Hibernate can apply a predicate on the discriminator:

~~~sql
SELECT *
FROM content_items
WHERE content_kind = 'ARTICLE';
~~~

This SQL is a conceptual example. Hibernate may choose different column lists, conditions, and aliases, while still excluding rows not belonging to the requested subtype.

### 9.3. The `TYPE` Operator in JPQL

JPQL allows checking entity types:

~~~java
List<ContentItem> articles = em.createQuery(
    "select c from ContentItem c " +
    "where type(c) = ArticleContent",
    ContentItem.class
).getResultList();
~~~

`TYPE(c)` is an **entity type expression**. It checks the entity type according to JPA metadata, rather than directly comparing the string `"ARTICLE"` in JPQL code.

This is advantageous because the query expresses the Java/JPA type name, while the mapping handles translating it to the database discriminator representation. If the discriminator code changes, queries using `TYPE` continue expressing the condition by entity type rather than hardcoding an SQL string.

### 9.4. `TREAT` to Access Child Class Attributes

When you only have a variable of parent type `ContentItem` yet need to filter by an attribute of `ArticleContent`, you can use `TREAT` syntax in JPQL:

~~~java
List<ContentItem> longArticles = em.createQuery(
    "select c from ContentItem c " +
    "where treat(c as ArticleContent).wordCount >= :minimum",
    ContentItem.class
)
.setParameter("minimum", 2000)
.getResultList();
~~~

`TREAT(c AS ArticleContent)` enables accessing the subtype-specific `wordCount` attribute. This is a JPA polymorphic query feature and does not require making `wordCount` a field on the parent class.

If you only need articles, querying `ArticleContent` directly is usually shorter:

~~~java
List<ArticleContent> longArticles = em.createQuery(
    "select a from ArticleContent a " +
    "where a.wordCount >= :minimum",
    ArticleContent.class
)
.setParameter("minimum", 2000)
.getResultList();
~~~

When Hibernate uses discriminator conditions, joins, or SQL expressions depends on the inheritance strategy and provider version.

## 10. Why Not Use a Business `type` Field Instead of Inheritance?

Not every application with product types, notification types, or statuses needs entity inheritance.

For example:

~~~java
@Entity
public class Task {
    @Id
    private Long id;

    @Enumerated(EnumType.STRING)
    private TaskType type;
}
~~~

If every `Task` shares the same set of attributes and behaviors, `type` is simply a **business value**, not necessarily corresponding to a Java subclass. In that case, an enum can be simpler, clearer, and more flexible than an inheritance model.

Comparison:

| Entity Inheritance Discriminator | Business Enum / Column |
| --- | --- |
| Determines the **runtime entity class** Hibernate instantiates | Holds an **attribute value** of the same entity class |
| Controlled by inheritance metadata | Read and written as a regular attribute by the application |
| Normally not updated independently like a regular field | Can change according to business rules |
| Used with `@Inheritance`/`@DiscriminatorValue` | Can use `@Enumerated` or a converter |
| Changing the value can change entity type and mapping | Changing the value usually keeps the same entity class |

**Choose entity inheritance** when subtypes genuinely differ in structure, behavior, relationships, or rules that need Java type management. **Choose a status/type attribute** if only a mutable business flag is needed without turning the record into a different Java class.

## 11. `JOINED`: Can Have a Discriminator, but Differs from `SINGLE_TABLE`

With the `JOINED` strategy, each subtype has its own table for specific attributes, while the parent table holds shared attributes.

Conceptual example:

~~~java
@Entity
@Table(name = "content_items")
@Inheritance(strategy = InheritanceType.JOINED)
@DiscriminatorColumn(
    name = "content_kind",
    discriminatorType = DiscriminatorType.STRING
)
public abstract class ContentItem {
    @Id
    private Long id;
    // title, status...
}

@Entity
@Table(name = "article_contents")
@DiscriminatorValue("ARTICLE")
public class ArticleContent extends ContentItem {
    private Integer wordCount;
}

@Entity
@Table(name = "video_contents")
@DiscriminatorValue("VIDEO")
public class VideoContent extends ContentItem {
    private Integer durationSeconds;
}
~~~

These are **mapping illustration snippets**: if placed in source code, complete constructors, imports, and field definitions must be added as in the `SINGLE_TABLE` example.

The schema could be:

~~~sql
CREATE TABLE content_items (
    id BIGINT PRIMARY KEY,
    content_kind VARCHAR(16) NOT NULL,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE article_contents (
    id BIGINT PRIMARY KEY REFERENCES content_items(id),
    word_count INTEGER NOT NULL
);

CREATE TABLE video_contents (
    id BIGINT PRIMARY KEY REFERENCES content_items(id),
    duration_seconds INTEGER NOT NULL
);
~~~

Here:

- The parent table holds `id` and shared fields.
- The child table `article_contents` adds `word_count`, with `id` as PK and FK to the parent table.
- The child table `video_contents` adds `duration_seconds`, also using `id` as PK/FK.
- If a `content_kind` column exists in the parent table, it can help identify the subtype.
- Not every `JOINED` configuration requires a physical discriminator column; the provider can also infer the subtype from child table presence/joins.

**One key difference:** in `JOINED`, the required column `word_count` can be declared `NOT NULL` in `article_contents` without affecting video rows, because videos have no corresponding row in the article table. This makes subtype structural constraints more natural than in `SINGLE_TABLE`.

If you decide to use a discriminator in `JOINED`, the schema and data must guarantee it stays consistent with child table rows. A row tagged `content_kind='ARTICLE'` that only has data in `video_contents` is malformed data. Hibernate may raise an error or fail to instantiate the right object when reading.

## 12. `TABLE_PER_CLASS` Has No Shared Physical Discriminator

With `TABLE_PER_CLASS`, each concrete entity is stored in its own table carrying inherited fields as well:

~~~text
article_contents
  id
  title
  status
  word_count

video_contents
  id
  title
  status
  duration_seconds
~~~

Model:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class ContentItem {
    @Id
    private Long id;
    // ...
}
~~~

Each subtype's table already tells which type the row belongs to. A polymorphic `ContentItem` query may have to combine data across multiple tables, such as via `UNION ALL` or an equivalent approach.

An SQL query illustrating the idea:

~~~sql
SELECT id, title, status, 'ARTICLE' AS result_kind
FROM article_contents
UNION ALL
SELECT id, title, status, 'VIDEO' AS result_kind
FROM video_contents;
~~~

The `result_kind` column in the example is a **value synthesized by the query**, not a shared physical discriminator column stored in every row. Hibernate may generate an internal classification column/expression when running polymorphic queries, but that does not mean you declare `@DiscriminatorColumn` as in `SINGLE_TABLE`.

**Do not confuse synthetic classification data in query results with a discriminator column stored in a table.** Both mechanisms solve the need to determine result types, yet they have different storage structures.

## 13. `@MappedSuperclass` Does Not Create a Polymorphic Entity Hierarchy

A Java parent class can use:

~~~java
@MappedSuperclass
public abstract class Auditable {
    @Column(name = "created_by")
    private String createdBy;
}
~~~

Child entities inherit the `createdBy` field, yet `Auditable` **is not an independent entity type** that JPA can query polymorphically via `FROM Auditable`. Consequently, declaring a discriminator on `Auditable` as the root entity of a `SINGLE_TABLE` tree makes no sense.

Comparison:

| Parent Class | Entity Type? | JPQL Queries from Parent Type? | Has Hierarchy Discriminator? |
| --- | --- | --- | --- |
| `@Entity abstract ContentItem` with `@Inheritance` | Yes | Yes, returns subtypes | Can be needed/declared depending on strategy |
| `@MappedSuperclass abstract Auditable` | No | No, not an entity | Does not create a separate hierarchy discriminator |
| Plain Java class as superclass | Not automatically | No | No |

A system can combine both layers—for example, `Auditable` as a mapped superclass of `ContentItem`, while `ArticleContent`/`VideoContent` belong to entity inheritance. In that setup, the discriminator applies **at the root entity `ContentItem`**, not at the mapped superclass `Auditable`.

## 14. Is Changing a Subtype by Updating the Discriminator Valid?

Suppose a row is:

~~~text
id=1, content_kind='ARTICLE',
title='JPA basics', word_count=1250
~~~

Someone wants to turn it into a video via SQL:

~~~sql
UPDATE content_items
SET content_kind = 'VIDEO'
WHERE id = 1;
~~~

This operation **is not equivalent** to converting a Java `ArticleContent` object into a `VideoContent` in JPA. Java does not allow an instance to change its runtime class after creation; Hibernate likewise manages entity identity together with the type determined on load.

Moreover, the updated row has `content_kind='VIDEO'` while `duration_seconds=NULL`, potentially violating business rules or `CHECK` constraints. An open persistence context may still hold a managed `ArticleContent` instance. Caches may also retain the old classification state.

**Do not use a setter or SQL discriminator update as a regular business operation to “switch subclasses.”** If content type must change frequently, revisit the model:

- If it is a mutable state, use a business enum/attribute on a single entity.
- If converting to another entity type is genuinely necessary, implement a controlled migration or new-entity creation / related-data handling workflow.
- If keeping the same ID across a structural conversion, design the schema and data transition separately, ensuring all attributes, foreign keys, caches, and contexts remain consistent.

## 15. What Changes Are Required to Add a New Subtype?

Suppose you want to add `PodcastContent` with `episodeCount` and discriminator `PODCAST`.

~~~java
@Entity
@DiscriminatorValue("PODCAST")
public class PodcastContent extends ContentItem {
    @Column(name = "episode_count")
    private Integer episodeCount;

    protected PodcastContent() {
    }

    public PodcastContent(String title, int episodeCount) {
        super(title);
        this.episodeCount = episodeCount;
    }
}
~~~

With `SINGLE_TABLE`, items to consider during feature development:

1. Register the child entity class in the persistence unit or ensure entity scanning discovers it.
2. Add the `episode_count` column to `content_items` via migration if not already present.
3. Expand `CHECK(content_kind IN (...))` to accept `PODCAST`.
4. If subtype-specific constraints exist, add conditions for the new type.
5. Verify the `content_kind` column length accommodates `PODCAST`.
6. Update services, APIs, serialization, queries/reports, and UI that need to recognize the new type.
7. Consider compatibility when the system runs **multiple application versions** during deployment.

Every new subtype is a **data contract change** when the table already has a discriminator and is read by multiple application versions.

### Safe Deployment Sequence with Concurrent Instances

If an older application version does not yet know `PODCAST`, and new data contains rows with `content_kind='PODCAST'`, the older version may error when attempting to materialize that row in a polymorphic query. Therefore, do not deploy one new instance and let it write the new discriminator while old instances still read the entire table.

A deployment sequence typically requires:

~~~text
1. Migration expanding schema and constraints
          ↓
2. Ensure relevant reader versions understand the new subtype
          ↓
3. Enable write paths creating the new subtype
          ↓
4. Monitor read/write errors and clean up old compatibility branches as appropriate
~~~

This is a general data compatibility principle; exact rollout steps depend on the system. For small applications without concurrent versions, the process can be simpler.

## 16. What Are the Risks of Renaming Classes or Changing `@DiscriminatorValue`?

Suppose legacy data contains:

~~~text
content_kind = 'ARTICLE'
~~~

Later, a developer changes the annotation to:

~~~java
@DiscriminatorValue("BLOG_POST")
public class ArticleContent extends ContentItem {
}
~~~

Without **migrating legacy data**, Hibernate may fail to find a matching entity mapping when encountering `'ARTICLE'`. Within a hierarchy, discriminator values must match the running metadata.

An illustrative data migration:

~~~sql
UPDATE content_items
SET content_kind = 'BLOG_POST'
WHERE content_kind = 'ARTICLE';
~~~

However, before executing it, adjust `CHECK` constraints and account for every application version reading the table. Such a change must be managed as a migration with backup/rollback strategy and clear deployment ordering; the SQL above merely states the target transformation.

### Why Use Explicit Stable Values?

Compare:

~~~java
// Relying on default entity name:
@Entity
public class ArticleContent extends ContentItem { }

// Choosing a stable storage code:
@Entity
@DiscriminatorValue("ARTICLE")
public class ArticleContent extends ContentItem { }
~~~

In the first approach, refactoring the entity name can change the default discriminator value and break legacy rows. In the second approach, you can rename the Java class while **retaining the `ARTICLE` code** if the data meaning has not changed.

This is especially important when data is archived long-term, used in SQL reporting, or read directly by other systems.

## 17. Invalid Data in the Discriminator Column

Suppose an administrator inserts:

~~~sql
INSERT INTO content_items (
    content_kind, title, status
)
VALUES (
    'UNKNOWN', 'Odd record', 'DRAFT'
);
~~~

If the schema has:

~~~sql
CHECK (content_kind IN ('ARTICLE', 'VIDEO'))
~~~

the database will reject the invalid value. If the schema lacks that constraint, the row may be stored yet Hibernate **will have no matching subtype mapping** when querying the hierarchy.

Possible outcomes depending on provider/version include: unrecognized discriminator value errors, materialization failures, or unexpected results. **Do not assume Hibernate will automatically skip unknown rows or treat them as the parent class.**

You can audit anomalous data before changing code:

~~~sql
SELECT content_kind, COUNT(*) AS row_count
FROM content_items
GROUP BY content_kind
ORDER BY content_kind;
~~~

In the current model, valid values are only `ARTICLE` and `VIDEO`. If other values appear, clarify which schema version they belong to, whether they are legacy data, and whether the corresponding class still exists before fixing them.

### Subtype-Mismatched Data Can Also Reside in Secondary Columns

Even when `content_kind='ARTICLE'` is valid, a row with `duration_seconds=600` and `word_count=NULL` may still violate business rules. The discriminator determines the **Java class**; it does not by itself guarantee all subtype column values are valid.

Therefore, combine ORM metadata, Java-side validation, and database constraints where the business requires it.

## 18. How Does a Discriminator Relate to `@Id` and `@Version`?

These three pieces solve three distinct problems:

| Component | Role |
| --- | --- |
| `@Id` | Identifies the **row/entity identity**; must not change after the entity is persistent |
| `@DiscriminatorColumn` / `@DiscriminatorValue` | Identifies the **entity subtype** of a row in the hierarchy |
| `@Version` | Detects **concurrent update conflicts** via optimistic locking |

Suppose the parent entity has:

~~~java
@Id
private Long id;

@Version
private Long version;
~~~

and the hierarchy has `content_kind`. A row might carry:

~~~text
id=1, version=3, content_kind='ARTICLE'
~~~

- `id=1` tells which entity it is.
- `content_kind='ARTICLE'` tells Hibernate to use the `ArticleContent` class mapping.
- `version=3` provides the version used to check concurrent updates.

**The discriminator does not replace ID, and version does not replace the discriminator.** An entity can increment its version many times while keeping the same ID and subtype.

## 19. Indexes and Query Performance by Subtype

With `SINGLE_TABLE`, queries on a child class typically filter by discriminator. If the table holds millions of records and the application frequently queries only articles, consider an index on `content_kind` or a composite index with frequently filtered columns.

Example:

~~~sql
CREATE INDEX ix_content_items_kind_status
ON content_items(content_kind, status);
~~~

This index can help queries such as:

~~~sql
SELECT id, title
FROM content_items
WHERE content_kind = 'ARTICLE'
  AND status = 'PUBLISHED';
~~~

However, **not every discriminator column should be indexed**. If the column has only two evenly distributed values and queries typically scan most of the table, a single-column index may offer little benefit. Inspect query plans, data volume, and write frequency before deciding.

High-level comparison:

| Strategy | Single-Subtype Query | Polymorphic Query | Schema Characteristics |
| --- | --- | --- | --- |
| `SINGLE_TABLE` | Usually filters one table by discriminator | Usually simple, single table | Many subtype-specific columns may be `NULL` |
| `JOINED` | May need to join parent and child tables | May require multiple joins | Subtype tables separated, clearer field constraints |
| `TABLE_PER_CLASS` | Reads the subtype's dedicated table | Usually combines results from multiple tables | Parent fields duplicated in concrete tables |

These are architectural traits, not a guarantee that every Hibernate query follows one fixed SQL template. Performance depends on actual queries, database engine, table/subtype counts, indexes, and data size.

## 20. Common Discriminator Configuration Mistakes

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Hibernate reads row but fails to identify subtype | Discriminator value does not match entity mapping | Check `@DiscriminatorValue`, legacy data, and registered classes |
| Two subtypes both use `@DiscriminatorValue("ARTICLE")` | Duplicate discriminator value within the same hierarchy | Use distinct codes per entity type |
| Discriminator column too short | Value exceeds `VARCHAR`/`length` | Choose sufficient length and update migration |
| Legacy data errors after renaming entity | Relied on default entity-name discriminator | Keep explicit stable codes or run synchronized migration |
| Table lacks `content_kind` as mapped | Mapping and actual schema mismatch | Check `@DiscriminatorColumn`, naming strategy, and migrations |
| Saving `VIDEO` fails with `word_count NOT NULL` | Subtype column constraint applied table-wide in `SINGLE_TABLE` | Use discriminator-conditional constraints |
| Field `@Column(name="content_kind")` coexists with discriminator | Duplicate column mapping or attempting to write ORM-managed column | Remove duplicate writable field; use intentional read-only mechanism if truly needed |
| Using `@DiscriminatorColumn` on `@MappedSuperclass` | Confused mapped superclass with root entity inheritance | Place metadata on the root `@Entity` |
| Assuming `@Table` on each subtype is always used with `SINGLE_TABLE` | Misunderstood storage strategy | Use one shared table or switch strategy with migration |
| Updating discriminator column to “turn” Article into Video | Entity runtime type cannot be changed by editing a field | Design dedicated migration/conversion or a different model |
| Old version errors when new subtype is written | Old readers lack mapping for the new value | Deploy compatible readers before enabling new write path |
| Querying `ContentItem` misses a subtype | Child class unregistered or broken hierarchy mapping | Check persistence unit, entity scan, and metadata |

### Interaction with `@Entity(name = ...)`

Entity name in JPQL and discriminator code are two distinct concepts:

~~~java
@Entity(name = "BlogArticle")
@DiscriminatorValue("ARTICLE")
public class ArticleContent extends ContentItem {
}
~~~

In this example:

- `ArticleContent`: Java class name.
- `BlogArticle`: entity name used in JPQL, e.g., `FROM BlogArticle`.
- `ARTICLE`: value stored in the discriminator column.
- `content_items`: shared SQL table.

Do not confuse table name, entity name, and discriminator when reading error logs or writing queries.

## 21. Full Lifecycle Illustration of a Row in the Hierarchy

Examine the sequence:

~~~mermaid
flowchart TD
    A["new ArticleContent(title, wordCount)"] --> B["em.persist(article)"]
    B --> C["Hibernate resolves ArticleContent mapping"]
    C --> D["Uses discriminator value ARTICLE"]
    D --> E["INSERT into content_items"]
    E --> F["Transaction commit"]
    F --> G["DB row: id=1, content_kind=ARTICLE"]
    G --> H["em.find(ContentItem.class, 1L)"]
    H --> I["Reads discriminator and instantiates ArticleContent"]
    I --> J["JPQL TYPE(c) = ArticleContent"]
    I --> K["Invoke methods belonging to ArticleContent"]
~~~

Read the diagram in two directions:

**Write path:** from child entity Java type to the `ARTICLE` value and SQL row.

**Read path:** from the SQL row with `content_kind='ARTICLE'` to an instance of the `ArticleContent` class.

This is the mechanism enabling polymorphism to work consistently between Java code and the database. If metadata and table values are out of sync, the read path can fail.

## 22. Practice: Adding a Subtype and Predicting Outcomes

Suppose the project already has `ArticleContent` and `VideoContent` as in the example. The requirement is to add audio content with duration `durationSeconds`.

### Exercise A — Declare a New Subtype

Write an `AudioContent` entity with discriminator `AUDIO`.

One possible implementation:

~~~java
@Entity
@DiscriminatorValue("AUDIO")
public class AudioContent extends ContentItem {
    @Column(name = "audio_duration_seconds")
    private Integer durationSeconds;

    protected AudioContent() {
    }

    public AudioContent(String title, int durationSeconds) {
        super(title);
        if (durationSeconds < 0) {
            throw new IllegalArgumentException("Invalid duration");
        }
        this.durationSeconds = durationSeconds;
    }

    public Integer getDurationSeconds() {
        return durationSeconds;
    }
}
~~~

In `SINGLE_TABLE`, this entity **does not need a separate audio table**. Extend `content_items` with an `audio_duration_seconds` column and update constraints for `content_kind='AUDIO'`.

### Exercise B — Explain the Query

Suppose the table contains:

| id | content_kind | title |
| ---: | --- | --- |
| 1 | ARTICLE | A |
| 2 | VIDEO | B |
| 3 | AUDIO | C |

Query:

~~~java
List<ContentItem> items = em.createQuery(
    "select c from ContentItem c order by c.id",
    ContentItem.class
).getResultList();
~~~

**Answer:** if all three subtypes are registered and data is valid, the list has three elements whose runtime types are `ArticleContent`, `VideoContent`, and `AudioContent`, respectively. The query is declared using the parent class type, yet the results retain polymorphism.

### Exercise C — Mismatched Discriminator Code

Entity:

~~~java
@Entity
@DiscriminatorValue("AUDIO")
public class AudioContent extends ContentItem {
    // ...
}
~~~

However, there is an SQL row with `content_kind='PODCAST'`. Will Hibernate automatically default to treating that row as `AudioContent`?

**Answer:** No. The discriminator value must have a matching mapping; if unrecognized, loading may throw an error. Either fix the data, update annotations, or run an explicit migration.

### Exercise D — Comparing Two Mechanisms

There is a requirement that “a draft can transition to published.” Should you create two subtypes `DraftArticle` and `PublishedArticle` just to change the discriminator on publication?

**Suggested Answer:** Usually no. `status` is a mutable attribute of the same article, so a status field is more appropriate. Changing business status should not require changing the runtime entity class.

### Exercise E — Protecting Required Fields

`ArticleContent` must have `wordCount`; `VideoContent` must have `durationSeconds`. Should both columns be declared `NOT NULL` in the shared table?

**Answer:** No, because rows of one subtype lack values for the other subtype's field. Use class-level validation and `CHECK` constraints conditioned on `content_kind` if database-level protection is desired.

### Exercise F — Understanding JPA Syntax

Consider:

~~~java
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "content_kind")
public abstract class ContentItem { /* ... */ }

@DiscriminatorValue("ARTICLE")
public class ArticleContent extends ContentItem { /* ... */ }
~~~

What must be added for this to form a valid JPA entity hierarchy?

**Answer:** Both parent and child classes must be declared/registered as **entities** (e.g., adding `@Entity` to each class), have a valid mapped identifier on the parent class or via proper inheritance, a no-arg constructor, and satisfy remaining entity requirements. The two discriminator annotations **do not automatically turn plain Java classes into entities**.

## 23. Design Principles to Remember

1. **The discriminator column tells which subtype a row belongs to.** In `SINGLE_TABLE`, it lets Hibernate instantiate the right class on read and write the right code on persist.
2. **`@DiscriminatorColumn` sits on the root entity**, defining the column and storage type. **`@DiscriminatorValue` sits on an entity type**, defining each subtype's specific code.
3. **ID, discriminator, and version have distinct roles.** ID identifies the row; discriminator identifies the entity type; version controls concurrent updates.
4. **Discriminator values should be explicit and stable.** Changing codes or adding subtypes must be treated as data contract changes with migrations and compatibility plans.
5. **`SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS` have different storage structures.** `SINGLE_TABLE` uses one table and typically requires a discriminator; `JOINED` may use a discriminator; `TABLE_PER_CLASS` has no shared physical discriminator column.
6. **Subtype fields in `SINGLE_TABLE` require conditional constraints if mandatory per type.** Unconditional `NOT NULL` on every subtype-specific column is usually inappropriate.
7. **Do not mutate the discriminator to switch the type of a managed entity.** If the entity type must change frequently, evaluate whether it is truly a subtype or simply a business status.

When inspecting an entity hierarchy, always read **`@Inheritance`, `@DiscriminatorColumn`, `@DiscriminatorValue`, table structure, and polymorphic queries** together. These five elements reveal how Hibernate maps the Java class tree onto SQL data, preventing confusion between subtypes, status columns, and record identifiers.
