# Mapping Basic Values with ElementCollection

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Collections and Maps

An entity in a Java application often contains not only single-valued attributes like `String title` or `Long id`, but also **collections of simple values**: a list of keywords, a set of tags, multiple secondary phone numbers, a list of supported languages, or a `Map` storing configuration key–value pairs. These elements may simply be `String`, `Integer`, `Enum`, or other basic types, **not entities with their own identity**.

In Jakarta Persistence (JPA), `@ElementCollection` allows mapping a collection containing **basic values** or `@Embeddable` objects. This lesson focuses on the **basic values** branch—namely mapping `Set<String>`, `List<String>`, `Set<Enum>`, `Map<String, String>`, and similar types.

**Core point:** `@ElementCollection` stores elements in a **collection table** attached to the owning entity. Elements have no separate `@Id` and are not managed via `EntityManager.find`/`remove` as independent entities. When elements are added or removed, JPA synchronizes the rows in the value table according to the **owner entity**'s lifecycle.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a set of tags `Set<String>` should be a basic-value collection instead of prematurely creating a `@Entity Tag`.
2. Declare `@ElementCollection` together with `@CollectionTable`, `@JoinColumn`, and `@Column`.
3. Understand the generated auxiliary table, the foreign key back to the owner table, and how elements are stored.
4. Distinguish the semantics of `Set`, `List`, and `Map` when storing basic values.
5. Use `@OrderColumn` to preserve `List` order and `@MapKeyColumn` to store `Map` keys.
6. Map enums using `@Enumerated(EnumType.STRING)` in an element collection.
7. Add, remove, and replace values within a transaction; understand ownership-based propagation, dirty checking, and flush timing.
8. Query value collections using `JOIN`, `MEMBER OF`, `KEY`, and `VALUE` in JPQL.
9. Identify collection update costs, lazy queries, N+1 issues, row delete/reinsert behavior, and unique/index constraints.
10. Choose between `@ElementCollection`, `@OneToMany`, `@ManyToMany`, and `AttributeConverter` based on business needs.

## 2. Starting from a Business Requirement

Suppose an article management system stores:

- `Article` with identifier `id` and title `title`.
- Each article has **multiple tags** such as `"java"`, `"jpa"`, `"database"`.
- A tag is simply a string value belonging solely to the article: there is no tag manager, no separate ID, and no separate creation date or status.
- Within a single article, duplicate tags are not allowed after normalization.

Java mindset:

```java
class Article {
    Long id;
    String title;
    Set<String> tags = new HashSet<>();
}
```

If you merely put `@Entity` on `Article` without declaring how `tags` is persisted, JPA cannot automatically treat a `Set<String>` as a simple `VARCHAR` column holding multiple rows. The data relationship must be modeled explicitly.

An appropriate relational design:

```text
articles                            article_tags
+----+---------------------+        +------------+-----------+
| id | title               |        | article_id | tag_value |
+----+---------------------+        +------------+-----------+
| 10 | JPA Basics          |        | 10         | java      |
| 20 | Persistence Context |        | 10         | jpa       |
+----+---------------------+        | 10         | database  |
                                   | 20         | orm       |
                                   +------------+-----------+

Article#10
    tags = {"java", "jpa", "database"}

Article#20
    tags = {"orm"}
```

The `articles` table holds **entities**. The `article_tags` table holds **values belonging to entities**. There is no need for a `tags` table with separate entity IDs if the domain only requires tag strings.

## 3. What Does @ElementCollection Actually Represent?

A basic mapping:

```java
@ElementCollection
private Set<String> tags = new HashSet<>();
```

JPA understands `tags` as a collection of non-entity elements managed through the owner. `String` elements are a **basic type**. With many providers, the collection is stored in an auxiliary table using default naming conventions for the table and columns; however, default names can be surprising and depend on the naming strategy.

For clear code and a stable schema, explicitly specify the table and column names:

```java
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "article_tags",
    joinColumns = @JoinColumn(name = "article_id")
)
@Column(name = "tag_value", nullable = false, length = 40)
private Set<String> tags = new HashSet<>();
```

Explanation of each annotation:

| Annotation | Role |
|---|---|
| `@ElementCollection` | Marks the attribute as a collection of basic values or embeddables, not an entity collection |
| `fetch = FetchType.LAZY` | Requests loading the collection on demand; `LAZY` is also the default for element collections |
| `@CollectionTable(name = "article_tags")` | Specifies the table storing the elements |
| `joinColumns = @JoinColumn(name = "article_id")` | Specifies the column in the collection table referencing the owning entity's ID |
| `@Column(name = "tag_value")` | Specifies the column holding **the `String` value of each element** |
| `nullable = false` | Expresses that the tag value must not be null in the schema/mapping |
| `length = 40` | Length metadata for the string column; does not replace business validation |

**Common point of confusion:** `@JoinColumn(name = "article_id")` here describes the foreign key **on the `article_tags` table** pointing to `articles`. Meanwhile, `@Column(name = "tag_value")` describes **the element's content**, not a foreign key or an attribute of a `Tag` entity.

### 3.1. Corresponding DDL

For a database supporting the syntax below, the schema can be:

```sql
CREATE TABLE articles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE article_tags (
    article_id BIGINT NOT NULL,
    tag_value VARCHAR(40) NOT NULL,

    CONSTRAINT fk_article_tags_article
        FOREIGN KEY (article_id) REFERENCES articles(id),

    CONSTRAINT uq_article_tags_value
        UNIQUE (article_id, tag_value)
);
```

This DDL is illustrative and close to H2/PostgreSQL; other databases may use different identity syntax. The foreign key guarantees that a tag belongs to a real article. The unique constraint on `(article_id, tag_value)` prevents two identical tags on the same article **at the database level**.

From the fact that `Set<String>` deduplicates in Java, **you cannot infer** that the database will automatically create a two-column unique constraint. If uniqueness is an invariant, declare and verify the constraint in migrations. Providers may generate different DDL depending on configuration; do not treat auto-generated schemas as the operational contract of a real system.

## 4. Complete Example: Article Entity with Set<String>

### 4.1. Defining the Entity

```java
package demo.domain;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;

import java.util.Collections;
import java.util.HashSet;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "articles")
public class Article {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "article_tags",
        joinColumns = @JoinColumn(
            name = "article_id",
            nullable = false
        )
    )
    @Column(name = "tag_value", nullable = false, length = 40)
    private Set<String> tags = new HashSet<>();

    protected Article() {
        // JPA requires a no-arg constructor.
    }

    public Article(String title) {
        this.title = requireTitle(title);
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Set<String> getTags() {
        return Collections.unmodifiableSet(tags);
    }

    public boolean addTag(String input) {
        return tags.add(normalizeTag(input));
    }

    public boolean removeTag(String input) {
        return tags.remove(normalizeTag(input));
    }

    public void rename(String newTitle) {
        this.title = requireTitle(newTitle);
    }

    private static String requireTitle(String value) {
        Objects.requireNonNull(value, "title");
        String normalized = value.trim();

        if (normalized.isEmpty() || normalized.length() > 200) {
            throw new IllegalArgumentException("Invalid title");
        }
        return normalized;
    }

    private static String normalizeTag(String input) {
        Objects.requireNonNull(input, "tag");

        String normalized =
            input.trim().toLowerCase(Locale.ROOT);

        if (normalized.isEmpty() || normalized.length() > 40) {
            throw new IllegalArgumentException("Invalid tag");
        }
        return normalized;
    }
}
```

Here `tags` is a set of **immutable `String`s**. `addTag` and `removeTag` apply the same normalization rule so that `"JPA"` and `" jpa "` are treated as a single `"jpa"` tag. This normalization rule is **a business convention of the example**, not a JPA requirement.

Design notes:

1. Only the `Article` entity has an `@Id`. `String` elements in `tags` do not have their own IDs.
2. `tags` is initialized with `HashSet` so tags can be added right when creating a new `Article` before persisting.
3. The getter returns an unmodifiable view so all mutations go through validated domain methods.
4. `@ElementCollection` is managed by JPA when `Article` is managed; there is no need to call `em.persist(tag)`.
5. Tags can be added to an `Article` before persisting; when saving the owner, the provider synchronizes the values.
6. Do not infer from `HashSet` that tag order will be preserved in the database; a `Set` is unordered.
7. If you want a fixed display order, sort at the read/DTO layer using a clear rule, or choose an ordered model.

### 4.2. Why Not Store the Set as a Comma-Separated String?

A seemingly simple solution:

```text
articles.tags = "java,jpa,database"
```

This can work when storing an opaque monolithic document in some systems, but it causes major friction if the application needs to search for an exact tag, index tags, prevent duplicates, add/remove individual values, or enforce constraints.

With a collection table, each value lives in its own row, enabling SQL `JOIN` lookups, indexing, and foreign key enforcement. It is a normalized relational option that integrates cleanly with JPA for multiple values belonging to one entity.

That does not mean every dataset must become multiple rows: if the business **always stores/reads it as a single unit** and has specific needs for JSON, converters, or database array columns, another design may fit better. Still, `@ElementCollection` is a clear starting point when you want to query and manage individual values relationally.

## 5. Persistence Unit to Run the Example

A Java SE application can declare `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
               https://jakarta.ee/xml/ns/persistence
               https://jakarta.ee/xml/ns/persistence/persistence_3_0.xsd"
             version="3.0">

    <persistence-unit name="elementCollectionPU"
                      transaction-type="RESOURCE_LOCAL">

        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.domain.Article</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:element_collection;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>

            <!-- Only for temporary databases in this lesson. -->
            <property name="hibernate.hbm2ddl.auto"
                      value="create-drop"/>
            <property name="hibernate.show_sql" value="true"/>
            <property name="hibernate.format_sql" value="true"/>
        </properties>
    </persistence-unit>
</persistence>
```

Running this requires compatible dependencies including the Jakarta Persistence API, Hibernate ORM provider, and H2 JDBC driver. `hibernate.*` are Hibernate-specific properties, not part of the standard JPA API.

**Warning:** `hibernate.hbm2ddl.auto=create-drop` creates and drops the schema; use it only with test databases. For real data, use controlled migrations and constraints matching your target database.

## 6. Persisting an Entity with ElementCollection

The following program demonstrates that no `Tag` entity needs to be persisted independently:

```java
package demo;

import demo.domain.Article;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class CreateArticleDemo {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("elementCollectionPU");

        try {
            saveExample(emf);
        } finally {
            emf.close();
        }
    }

    private static void saveExample(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();
            tx.begin();

            try {
                Article article = new Article("Learning JPA");
                article.addTag("Java");
                article.addTag(" JPA ");
                article.addTag("database");
                article.addTag("java"); // Duplicate after normalization.

                em.persist(article);

                tx.commit();

                System.out.println("Article ID: " + article.getId());
                System.out.println("Tags: " + article.getTags());
            } catch (RuntimeException failure) {
                if (tx.isActive()) {
                    try {
                        tx.rollback();
                    } catch (RuntimeException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            }
        } finally {
            em.close();
        }
    }
}
```

After commit, the expected data model is:

```text
articles:
  (id=1, title="Learning JPA")

article_tags:
  (article_id=1, tag_value="java")
  (article_id=1, tag_value="jpa")
  (article_id=1, tag_value="database")
```

The exact IDs, row order, and generated SQL statements may vary depending on the database, provider, and synchronization timing. For example, `GenerationType.IDENTITY` may cause the `INSERT` into `articles` to run early to obtain the owner's ID; the `article_tags` rows are written during persistence context synchronization.

**Why is there no `CascadeType.PERSIST` on `tags`?** Because this is an **element collection**, not an association to a child entity. The values belong to the owner's lifecycle under `@ElementCollection` semantics; there is no `Tag` object carrying identity to cascade `persist` to.

## 7. Reading ElementCollection: Lazy Loading and Persistence Context

`@ElementCollection` defaults to `fetch = FetchType.LAZY`. This indicates the intent to defer loading the collection until needed; in JPA, `LAZY` is a **hint** whose execution strategy is decided by the provider. Observe the SQL of your specific stack rather than assuming every provider or code path loads in the exact same way.

### 7.1. Loading Article First, Reading Tags Later

```java
EntityManager em = emf.createEntityManager();

try {
    Article article = em.find(Article.class, articleId);

    System.out.println(article.getTitle());

    // May trigger an additional query to load the collection.
    System.out.println(article.getTags().size());
} finally {
    em.close();
}
```

When the collection has not been initialized yet, the provider may query:

```sql
SELECT article_id, tag_value
FROM article_tags
WHERE article_id = ?;
```

It will not always be a separate SQL statement: the provider may load it together via joins, fetch plans, caching, or other optimizations.

### 7.2. Reading the Collection After Closing EntityManager

```java
Article detached;

EntityManager em = emf.createEntityManager();
try {
    detached = em.find(Article.class, articleId);
} finally {
    em.close();
}

System.out.println(detached.getTags().size());
```

If `tags` was not loaded and the provider uses a lazy proxy/collection, accessing it after the persistence context closes can throw an exception such as Hibernate's `LazyInitializationException`. This is a **provider exception**, not a standard JPA exception class.

To avoid this issue, proactively fetch the required data **while the context is still open**, for example:

- Load the collection before closing the `EntityManager` if the use case genuinely needs it.
- Use a JPQL fetch join or an appropriate entity graph.
- Return a DTO containing the values copied into plain Java structures instead of passing lazy entities outside the transaction boundary.

Do not switch every element collection to `EAGER` merely to avoid post-transaction access errors: with a list of many `Article`s, that can trigger extra queries or load excessive data.

## 8. Adding, Removing, and Replacing Elements on a Managed Entity

When an `Article` entity is managed within a transaction, changes to the collection are tracked by the provider's dirty checking / collection tracking mechanism.

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    try {
        Article article = em.find(Article.class, articleId);

        if (article == null) {
            throw new IllegalArgumentException("Article not found");
        }

        article.addTag("Hibernate");
        article.removeTag("database");

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}
```

Semantically, the database needs to reach the state:

```sql
-- One possible implementation:
INSERT INTO article_tags (article_id, tag_value)
VALUES (?, 'hibernate');

DELETE FROM article_tags
WHERE article_id = ? AND tag_value = 'database';
```

**Do not assert** that Hibernate or every JPA provider always emits these exact two SQL statements. Depending on the collection type, configuration, and how the provider identifies changed rows, it may delete and rewrite some or many elements of the collection. What matters is **the state after the transaction**, not assumptions about specific SQL statements.

### 8.1. When the Collection Has No Elements Yet

```java
Article article = new Article("New");
article.addTag("JPA");
article.addTag("JPA");

System.out.println(article.getTags().size()); // 1
```

`Set<String>` uses `String.equals()` to deduplicate. Because `String` is immutable, values added to `HashSet` have a stable `hashCode()`. There is no entity generated-ID issue per tag because elements here **are not entities**.

### 8.2. Do You Need to Call em.persist(article) Again When Editing Tags?

No. On an already managed entity, calling methods that modify the managed collection will be picked up by JPA on flush. You do not need to call `em.persist` again, nor is `em.persist` an independent way to "save a collection".

If `Article` is already **detached** because the previous `EntityManager` closed, changes to the detached collection **are not automatically synchronized**. You can reload the `Article` in a new transaction and apply the changes, or use `merge` when appropriate while understanding how the provider merges collection state.

### 8.3. Be Careful When Replacing the Entire Collection Field

The following code can make tracking difficult:

```java
article.tags = new HashSet<>(incomingTags);
```

It replaces the collection reference that the provider wrapped/tracked. Depending on the provider and mapping, reassigning the entire collection can trigger row deletions/reinsertions or collection-management issues, especially if the mapping has orphan-related behavior or specific configurations.

In an application, it is usually better to provide a domain method that updates **the existing collection** with a normalized set of values:

```java
public void replaceTags(Set<String> inputs) {
    Objects.requireNonNull(inputs);

    Set<String> normalized = new HashSet<>();
    for (String input : inputs) {
        normalized.add(normalizeTag(input));
    }

    tags.clear();
    tags.addAll(normalized);
}
```

This is an example of an additional method on the `Article` entity; there is no need to expose a public setter. Still, `clear`/`addAll` does not guarantee the provider will emit optimal SQL: if the system updates very frequently and the collection is large, inspect the actual SQL statements and consider another model.

### 8.4. Collection Changes Only Become Durable After Commit

```text
tx.begin()
  |
  +-- load Article (managed)
  +-- article.addTag("jpa")
  +-- article.removeTag("legacy")
  |
  +-- flush may synchronize SQL
  |
  +-- tx.commit() -> data is confirmed
      or
      tx.rollback() -> uncommitted changes are not kept
```

`flush()` is not equivalent to commit. If the provider inserted/deleted `article_tags` rows during the transaction and then the transaction rolls back, the results are rolled back according to database rules.

## 9. Set<String>: A Set of Unique Values

`Set` is appropriate when **uniqueness** is part of the business rules and **order does not matter**.

Example:

```java
@ElementCollection
@CollectionTable(
    name = "article_tags",
    joinColumns = @JoinColumn(name = "article_id")
)
@Column(name = "tag_value", nullable = false, length = 40)
private Set<String> tags = new HashSet<>();
```

Characteristics:

- In Java, `Set` does not store two elements considered equal.
- `HashSet` does not preserve iteration order.
- To be independent of Java state and protect data against direct writes, add a `UNIQUE(article_id, tag_value)` constraint to the schema if the business requires it.
- `"Java"` and `"java"` are **different** under `String.equals()`. If the domain requires case-insensitivity, normalize inputs before adding; database collation/index policies can also be aligned.

### 9.1. Set Does Not Replace Database Constraints

Suppose two transactions run concurrently:

```text
Transaction A                   Transaction B
-------------                   -------------
load Article#10                 load Article#10
addTag("new-tag")               addTag("new-tag")
commit                          commit
```

The `Set` in each persistence context only sees data from that transaction. Without a database unique constraint and an appropriate concurrency policy, you cannot rely on a Java `Set` to deduplicate across all concurrent write scenarios.

For the invariant "each `Article` has at most one row per tag", use a unique constraint `(article_id, tag_value)` and handle conflict errors in the transaction. `@Version` on the owner can detect some concurrent updates, though exact behavior on collection changes depends on the mapping/provider and update method. A database constraint remains a critical safeguard.

### 9.2. When a Tag Needs Its Own Identity

If you need a tag catalog with IDs, descriptions, display names, creators, or shared tags with their own state, `String` no longer captures the full model. In that case, you may need `Tag` as an `@Entity` and a `@ManyToMany` association or a join-table entity.

`@ElementCollection` fits **values owned by the entity** better than objects requiring independent lifecycles.

## 10. List<String>: A List That Allows Duplicates and May Need Order

If element order is meaningful—such as instruction steps or a list of recommendations displayed in a user-defined sequence—`List<String>` may be appropriate.

```java
@ElementCollection
@CollectionTable(
    name = "article_keywords",
    joinColumns = @JoinColumn(name = "article_id")
)
@Column(name = "keyword_value", nullable = false, length = 80)
private List<String> keywords = new ArrayList<>();
```

A `List` allows duplicate elements and is indexed in Java. **However, persisting a `List` does not automatically guarantee that iteration order will be preserved after reloading from the database** unless the mapping stores the order. SQL tables have no default row order.

### 10.1. Using @OrderColumn to Store Position

```java
@ElementCollection
@CollectionTable(
    name = "article_steps",
    joinColumns = @JoinColumn(name = "article_id")
)
@OrderColumn(name = "step_position")
@Column(name = "step_text", nullable = false, length = 500)
private List<String> steps = new ArrayList<>();
```

The auxiliary table can be:

```text
article_steps
+------------+---------------+------------------------+
| article_id | step_position | step_text              |
+------------+---------------+------------------------+
| 10         | 0             | Create entity          |
| 10         | 1             | Add mapping            |
| 10         | 2             | Run transaction        |
+------------+---------------+------------------------+
```

`@OrderColumn` stores the element position in a dedicated column. The provider manages index values when updating the collection. Data-wise, the order belongs to **the position in the list**, not lexicographical order of `step_text`.

### 10.2. What Happens When Inserting at the Beginning of the List?

Suppose:

```java
steps.add(0, "Prepare project");
```

Existing positions may have to be updated:

```text
Before:
0 -> "Create entity"
1 -> "Add mapping"
2 -> "Run transaction"

After:
0 -> "Prepare project"
1 -> "Create entity"
2 -> "Add mapping"
3 -> "Run transaction"
```

Because the indices of multiple rows change, the provider may emit multiple SQL statements. For long lists with frequent insertions/deletions in the middle, using `@OrderColumn` can incur significant cost.

If the application needs durable ordering and each element also has its own metadata such as creation timestamp, status, and edit permissions, a child entity with a domain-managed position column may be more suitable.

### 10.3. @OrderColumn vs. @OrderBy

- `@OrderColumn` **stores the `List` position** in a provider-managed column. The order is maintained as element positions change.
- `@OrderBy` specifies how to **sort retrieved results** by value/attribute, without necessarily storing user-defined positions.

For basic value collections, `@OrderBy` syntax and ordering capabilities depend on specification/provider rules; when you need to preserve Java list order, `@OrderColumn` is the clearer solution.

Do not place `@OrderColumn` on a `Set` just because you want ordered iteration: a `Set` does not naturally represent an indexed sequence that can contain duplicates. Choose the business-appropriate collection type first.

### 10.4. Without @OrderColumn

If the domain **does not require preserving order**, `List<String>` may carry bag semantics (allowing duplicates) from a persistence perspective. This affects how the provider identifies individual rows when removing an element, because duplicate values are hard to distinguish if the table has neither a position column nor a separate row ID.

With providers like Hibernate, modifying a bag can lead to deleting and rewriting more rows than expected. That is one reason to inspect the generated SQL, especially for large collections.

## 11. Map<String, String>: Storing Basic Key–Value Pairs

An `Article` may have simple metadata such as:

```text
{"language": "vi", "format": "markdown", "difficulty": "beginner"}
```

If metadata consists solely of strings belonging to the `Article` without needing a separate entity per pair, you can use `@ElementCollection` on `Map<String, String>`.

### 11.1. Mapping the Map

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.MapKeyColumn;

import java.util.HashMap;
import java.util.Map;

@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "article_metadata",
    joinColumns = @JoinColumn(name = "article_id")
)
@MapKeyColumn(name = "meta_key", length = 60)
@Column(name = "meta_value", length = 300)
private Map<String, String> metadata = new HashMap<>();
```

The annotations have distinct roles:

| Component | Column in `article_metadata` |
|---|---|
| `@JoinColumn(name = "article_id")` | Foreign key to owner `Article` |
| `@MapKeyColumn(name = "meta_key")` | **Key** of each entry in the `Map` |
| `@Column(name = "meta_value")` | **Value** of each entry |
| `@ElementCollection` | Binds the entire map to the owner's lifecycle |

Illustrative DDL:

```sql
CREATE TABLE article_metadata (
    article_id BIGINT NOT NULL,
    meta_key VARCHAR(60) NOT NULL,
    meta_value VARCHAR(300),

    CONSTRAINT fk_article_metadata_article
        FOREIGN KEY (article_id) REFERENCES articles(id),

    CONSTRAINT uq_article_metadata_key
        UNIQUE (article_id, meta_key)
);
```

Here `Map` has **one value per key** in Java. To protect key uniqueness in the database, place a unique constraint on `(article_id, meta_key)`. Whether `meta_value = NULL` is permitted must be decided by the domain.

### 11.2. Adding and Removing Entries

Inside the owner class, you can write:

```java
public void putMetadata(String key, String value) {
    Objects.requireNonNull(key, "key");
    Objects.requireNonNull(value, "value");

    String normalizedKey = key.trim().toLowerCase(Locale.ROOT);
    if (normalizedKey.isEmpty()) {
        throw new IllegalArgumentException("Metadata key is blank");
    }

    metadata.put(normalizedKey, value.trim());
}

public void removeMetadata(String key) {
    Objects.requireNonNull(key, "key");
    metadata.remove(key.trim().toLowerCase(Locale.ROOT));
}
```

If `Article` is managed, JPA tracks changes to the map and synchronizes the collection table on flush/commit. Do not call `em.persist` for individual `Map.Entry` items.

### 11.3. MapKeyColumn Is Not MapKey for Entity Associations

`@MapKeyColumn` stores a map's **basic key** in a column in the collection table. It fits `Map<String, String>` or supported basic key types.

`@MapKey` is typically discussed when a map association derives its key from **an attribute of the entity/value**, and it has different semantics. For storing separate `String` keys in a collection table, `@MapKeyColumn` is the direct, readable annotation.

### 11.4. Map vs. Set and List

| Java Collection | Element | Semantics |
|---|---|---|
| `Set<String>` | Single `String` value | Unique by `equals`; unordered |
| `List<String>` | Single `String` value per position | Ordered in Java; allows duplicates |
| `Map<String, String>` | `key -> value` pair | Each key is unique; replaces value by key |
| `Set<Enum>` | Single enum value | Unique; stored via enum mapping strategy |

For instance, a `Map` is not a `List` of strings formatted as `"key=value"`: using a map lets the domain look up by key and lets the database model the two columns explicitly.

## 12. @ElementCollection with Enums and Other Basic Types

`@ElementCollection` is not limited to `String`. An entity can store a set of enum choices.

### 12.1. Enum Sets

```java
public enum Channel {
    EMAIL,
    SMS,
    PUSH
}
```

Mapping:

```java
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "notification_channels",
    joinColumns = @JoinColumn(name = "profile_id")
)
@Enumerated(EnumType.STRING)
@Column(name = "channel_code", nullable = false, length = 20)
private Set<Channel> channels =
    EnumSet.noneOf(Channel.class);
```

This snippet is a field in a hypothetical `NotificationProfile` entity with an appropriate `@Id`. `EnumSet` is Java's specialized enum set implementation and can be used to initialize values before persistence; the provider may replace the collection with its own managed implementation.

**Consider `EnumType.STRING`** to store values `"EMAIL"`, `"SMS"`, `"PUSH"` instead of ordinals `0`, `1`, `2`. If the order of enum constants changes later, ordinals stored in the database risk being misinterpreted. However, renaming a constant can also break mapping for existing `STRING` data; migrations and compatibility policies are still needed.

`EnumType.STRING` guarantees representation by enum name per API rules; it does not allow renaming enum constants without migration.

### 12.2. Date and Numeric Types

Depending on basic types supported by the JPA provider, you can also store:

```java
@ElementCollection
@CollectionTable(
    name = "profile_lucky_numbers",
    joinColumns = @JoinColumn(name = "profile_id")
)
@Column(name = "lucky_number", nullable = false)
private Set<Integer> luckyNumbers = new HashSet<>();
```

With `LocalDate`, `BigDecimal`, and standard basic types, the column mapping must be compatible with JDBC/the database. When using date–time types, distinguish calendar dates `LocalDate` from instants with timezone/UTC; do not assume all temporal types share the same semantics.

If a value needs custom domain rules (such as a normalized country code), a value object and an appropriate converter can be used, though applying converters to collection elements must be declared in the right place and verified against your Jakarta Persistence/provider version. This lesson primarily uses standard basic types to avoid mixing in specialized mapping requirements.

### 12.3. @Enumerated and @MapKeyEnumerated

When **the element value** is an enum, `@Enumerated(EnumType.STRING)` is usually the clear choice. When **the `Map` key** is an enum, JPA provides `@MapKeyEnumerated` to configure key storage.

Example:

```java
@ElementCollection
@CollectionTable(
    name = "localized_titles",
    joinColumns = @JoinColumn(name = "article_id")
)
@MapKeyEnumerated(EnumType.STRING)
@MapKeyColumn(name = "language_code")
@Column(name = "localized_title")
private Map<Language, String> localizedTitles =
    new HashMap<>();
```

`Language` is an application-defined enum, such as `VI`, `EN`. The snippet above belongs in the `Article` entity alongside the enum declaration and a migration for the corresponding table. Its purpose is to illustrate **an enum key** versus **a `String` value**.

## 13. Querying Basic Elements with JPQL

One advantage of a collection table is being able to query **individual values** using JPQL collection association syntax.

### 13.1. Finding All Articles with a Specific Tag

Approach 1 — using `JOIN`:

```java
List<Article> articles = em.createQuery(
    "select distinct a from Article a " +
    "join a.tags t " +
    "where t = :tag",
    Article.class)
    .setParameter("tag", "jpa")
    .getResultList();
```

`t` here represents the **`String` element** in the collection, not a `Tag` entity. The provider generates a join with the collection table based on the mapping.

`distinct` can be helpful when joining multiple elements produces duplicate parent rows in the result; with a predicate matching a single tag in a unique `Set`, exact record counts depend on the data and query structure.

Approach 2 — using `MEMBER OF`:

```java
List<Article> articles = em.createQuery(
    "select a from Article a " +
    "where :tag member of a.tags",
    Article.class)
    .setParameter("tag", "jpa")
    .getResultList();
```

`MEMBER OF` expresses "is this value an element of this collection?". For basic collections, it is a direct expression without referencing auxiliary table names at the JPQL level.

### 13.2. Counting Elements

```java
List<Article> results = em.createQuery(
    "select a from Article a " +
    "where size(a.tags) >= :minimum",
    Article.class)
    .setParameter("minimum", 3)
    .getResultList();
```

`SIZE(a.tags)` returns the collection size under JPQL semantics. The provider translates it into appropriate SQL (typically a subquery or equivalent optimization).

If counting and filtering conditions run very frequently on a large auxiliary table, inspect the query plan and required indexes.

### 13.3. Querying by Key/Value in a Map

With `Article.metadata` as `Map<String, String>`:

```java
List<Article> markdownArticles = em.createQuery(
    "select distinct a from Article a " +
    "join a.metadata m " +
    "where key(m) = :key " +
    "and value(m) = :value",
    Article.class)
    .setParameter("key", "format")
    .setParameter("value", "markdown")
    .getResultList();
```

`KEY(m)` retrieves the map entry's key, and `VALUE(m)` retrieves its value. These functions belong to JPQL semantics for map-valued associations and are not direct SQL functions on a JSON column.

### 13.4. Query Returning String Values

If you only need an `Article`'s list of tags, you can select the elements directly:

```java
List<String> tags = em.createQuery(
    "select t from Article a join a.tags t " +
    "where a.id = :articleId",
    String.class)
    .setParameter("articleId", articleId)
    .getResultList();
```

Here the result is `List<String>`, not `List<Tag>`. Querying separately can be beneficial when an API only needs a few values without loading the entire `Article`.

### 13.5. Avoid Writing Native SQL Without the Join Condition

In raw SQL:

```sql
SELECT a.id, a.title
FROM articles AS a
JOIN article_tags AS t
  ON t.article_id = a.id
WHERE t.tag_value = 'jpa';
```

With native SQL, the application is responsible for writing join conditions, column names, and tenant policies (if any). With JPQL, the provider derives the join from the mapping.

## 14. Fetching, N+1, and Data Loading Strategies

Suppose an API displays 100 articles, each with 20 tags.

```java
List<Article> articles = em.createQuery(
    "select a from Article a", Article.class)
    .getResultList();

for (Article a : articles) {
    System.out.println(a.getTags().size());
}
```

With a lazy collection, one query loading 100 `Article`s can be followed by many secondary queries to load tags as the loop touches each collection. That is the **N+1** pattern:

```text
1 query: SELECT articles ...
N queries: SELECT article_tags WHERE article_id = ?
```

Not every provider and configuration produces exactly N+1 queries: batch fetching, caching, or subselect optimizations may be active. Inspect SQL logs rather than inferring from the annotation alone.

### 14.1. Fetch Join When the Tag Set Is Actually Needed

```java
List<Article> articles = em.createQuery(
    "select distinct a from Article a " +
    "left join fetch a.tags",
    Article.class)
    .getResultList();
```

`LEFT JOIN FETCH` loads the collection in the main query via JPA's fetch-join mechanism. However, if each `Article` has many tags, the SQL join multiplies row counts:

```text
Article#1 has 10 tags -> can produce 10 rows in the SQL result.
Article#2 has 20 tags -> can produce 20 rows in the SQL result.
```

JPA/the provider must reconstruct entities and collections from these rows. `distinct` in JPQL expresses unique entity results; whether `DISTINCT` is pushed down to SQL depends on the provider/version.

**Be cautious when paginating with a collection fetch join.** Limiting SQL rows does not equal limiting the number of root `Article`s; some providers must paginate in memory or reject certain configurations. For large datasets, usually paginate IDs/entities first and then fetch the collection for that small subset in a second query.

### 14.2. When There Are Multiple Collections

An `Article` might have `tags`, `steps`, and `metadata`. Fetch-joining multiple collections simultaneously can create a Cartesian product:

```text
Article has 10 tags and 8 steps
-> joining both collections can produce around 80 SQL rows.
```

Some providers (notably Hibernate) also impose restrictions on fetching multiple bags simultaneously, such as errors related to **multiple bag fetch**.

Therefore, do not fetch every collection in one query as a default rule. Select only the data actually needed for the use case, use appropriate queries/projections/batch fetching, and monitor SQL row counts.

### 14.3. Do Not Switch Everything to EAGER

`@ElementCollection(fetch = FetchType.EAGER)` instructs the provider to load the collection eagerly, which can increase cost on code paths that **do not need** the collection values. `EAGER` does not guarantee a single SQL query; the provider may still issue secondary queries.

Prefer designing **use-case-specific fetch plans**: for example, a list screen only needs titles/counts, while a detail screen needs tags and metadata.

## 15. Lifecycle of Basic Elements Tied to the Owner

This is the major difference between `@ElementCollection` and entity associations.

### 15.1. Persisting the Owner

```java
Article article = new Article("JPA");
article.addTag("java");
article.addTag("orm");

em.persist(article);
```

The provider saves `Article` and the `article_tags` rows within the transaction. There is no `Tag` entity to `persist` separately.

### 15.2. Removing an Element

```java
article.removeTag("orm");
```

This means the `"orm"` value row belonging to `Article` will no longer exist in the collection after synchronization succeeds. **No `Tag` entity** is marked removed in the persistence context, because a tag is just a basic value.

### 15.3. Deleting the Owner

```java
Article managed = em.find(Article.class, articleId);

if (managed != null) {
    em.remove(managed);
}
```

Because rows in the collection table belong to the owner, JPA/the provider must clean up the corresponding collection data when deleting `Article`, or coordinate with database FK/cascade rules depending on configuration. After the transaction succeeds, no `article_tags` rows remain for the deleted `Article`.

**Do not add** `cascade = CascadeType.REMOVE` to `@ElementCollection`; this annotation does not define a `cascade` attribute like `@OneToMany`.

### 15.4. Does Removing a Value from One Owner Delete It Elsewhere?

If two `Article`s both have the `"jpa"` tag, the database stores two rows:

```text
(10, "jpa")
(20, "jpa")
```

Deleting `Article#10`'s tag **does not delete `Article#20`'s tag**, because these are **two value rows belonging to two owners**. The Java string `"jpa"` has no shared ID or lifecycle.

Conversely, if the system uses a shared `Tag` entity across all articles, there is a `tags` table and a join table; unlinking an `Article` from a `Tag` does not automatically delete the shared `Tag` entity.

## 16. Value Collections vs. Entity Relationships

To choose the right annotation, determine whether elements have their own identity/lifecycle.

| Requirement | JPA mechanism to consider |
|---|---|
| `Article` has its own `String` tags; only values matter | `@ElementCollection Set<String>` |
| `User` has a list of chosen integers | `@ElementCollection List<Integer>` |
| `Article` has a `String -> String` metadata map | `@ElementCollection Map<String,String>` |
| `Order` has `OrderLine` entities with ID, status, and lifecycle | `@OneToMany` |
| `Article`s share `Tag` entities with descriptions/status | `@ManyToMany` or a join entity |
| A multi-field value object belonging to the owner | `@Embedded` or `@ElementCollection` of embeddables |
| A collection stored as a single JSON/text column | Converter/JDBC type/provider-specific mapping when appropriate |

### 16.1. ElementCollection Is Not @OneToMany

```java
// Basic elements:
@ElementCollection
private Set<String> tags;

// Entity association:
@OneToMany(mappedBy = "article")
private List<Comment> comments;
```

`String` has no `@Id` or `EntityManager.find(String.class, ...)`. `Comment`, if declared as `@Entity`, has an identity and can have its own lifecycle. Do not use `@OneToMany` for `Set<String>` when strings are simply basic values.

### 16.2. ElementCollection Is Not AttributeConverter

A custom `AttributeConverter<Set<String>, String>` can serialize an entire collection into one string, but JPA then sees it as **a single basic attribute stored in one column**, not a collection table with one row per value.

Consequences:

- Element-level queries can no longer naturally use `JOIN a.tags` as with `@ElementCollection`.
- The schema has no foreign key or separate row per tag.
- Every small change may require rewriting the entire string/JSON.
- Compatibility with SQL indexes, constraints, and migrations differs.

When relational interaction with individual elements is needed, `@ElementCollection` is usually more expressive. When storing a monolithic structure in a single column and the database supports it well, a converter/JSON mapping can be advantageous.

### 16.3. When Should You Avoid ElementCollection?

Consider a child entity instead of basic values if each element needs:

- An ID to be referenced independently.
- Creator, creation date, processing status, or change history.
- Its own optimistic locking.
- Independent CRUD APIs.
- To be shared across multiple owners as the same record.
- Large data volume with frequent per-element updates requiring fine-tuned SQL performance.

Do not create an entity just to avoid `@ElementCollection`, but do not force a concept with clear identity into a `String` either.

## 17. Schema Design: Constraints, Indexes, and Nullability

Basic values do not have entity primary keys, yet the schema can still use **primary keys or unique constraints on the collection table** to maintain consistency.

### 17.1. Uniqueness for Set

If a `Set` stores unique tags per owner:

```sql
ALTER TABLE article_tags
ADD CONSTRAINT uq_article_tags_value
UNIQUE (article_id, tag_value);
```

The unique column pair prevents duplicate rows. You do not necessarily have to make this exact pair the primary key, though doing so can be a clean schema choice if the value completely identifies a row in the set.

### 17.2. Indexes for Reverse Lookups from Tag to Article

If queries frequently ask "find all `Article`s with tag `java`", an index:

```sql
CREATE INDEX idx_article_tags_value
ON article_tags (tag_value, article_id);
```

can help, depending on the optimizer and workload. Meanwhile, an index on `(article_id, tag_value)` serves queries fetching tags by article and enforcing per-owner uniqueness.

Column order in a composite index affects how queries can use it. Inspect `EXPLAIN` plans and real data before deciding on indexes.

### 17.3. Null Elements and Null Keys

With `Set<String>` or `List<String>`, Java may accept `null` depending on the implementation, while the database column may be `NOT NULL`. The domain should decide whether null elements are allowed. A null tag rarely makes sense, so factory/helper methods should reject it.

With `Map<String, String>`, do not assume null keys are valid in the database. If `meta_key` is part of the logical unique/primary key, it should usually be `NOT NULL`. Null values may be valid if the domain distinguishes "key exists with unknown value" from "key does not exist"; otherwise, reject null values to avoid ambiguity.

### 17.4. Indexes and Constraints in JPA vs. Migrations

You can declare JPA metadata such as `@CollectionTable(uniqueConstraints = ...)` in configuration, though databases vary in generated DDL. For production systems, migrations are a clearer place to manage PKs, FKs, `UNIQUE` constraints, indexes, and deployment rules.

For example, if you want unique metadata on the collection table:

```java
@CollectionTable(
    name = "article_tags",
    joinColumns = @JoinColumn(name = "article_id"),
    uniqueConstraints = @UniqueConstraint(
        columnNames = {"article_id", "tag_value"}
    )
)
```

Import `jakarta.persistence.UniqueConstraint` and make sure the column name matches `@Column(name="tag_value")`. Metadata does not replace verifying the actual schema.

## 18. When the Owner Uses a Composite Primary Key

If the owning entity has an `@EmbeddedId` consisting of multiple columns, the collection table must also contain **all join columns** needed to identify the owner.

For example, a `Customer` with key `(tenant_id, customer_code)` and a set of preferred languages:

```java
@ElementCollection
@CollectionTable(
    name = "customer_languages",
    joinColumns = {
        @JoinColumn(
            name = "tenant_id",
            referencedColumnName = "tenant_id"
        ),
        @JoinColumn(
            name = "customer_code",
            referencedColumnName = "customer_code"
        )
    }
)
@Column(name = "language_code", nullable = false)
private Set<String> languages = new HashSet<>();
```

Schema:

```sql
CREATE TABLE customer_languages (
    tenant_id VARCHAR(36) NOT NULL,
    customer_code VARCHAR(32) NOT NULL,
    language_code VARCHAR(10) NOT NULL,

    FOREIGN KEY (tenant_id, customer_code)
        REFERENCES customers(tenant_id, customer_code),

    UNIQUE (tenant_id, customer_code, language_code)
);
```

This is still a collection of **basic `String`s** owned by an entity with a composite PK. `@JoinColumn.name` names the column in the **collection table**, and `referencedColumnName` names the column in the owner's table. Do not omit any component of a composite key if it is required to uniquely identify a customer.

## 19. Performance Issues When Updating Collections

A collection of 5 elements and a collection of 50,000 elements should not be managed the same way.

### 19.1. Why Can a Small Update Generate Multiple SQL Statements?

Unlike a child entity with its own `@Id`, a `String` value in a collection table may lack a surrogate key for the provider to pinpoint the exact row to update. Depending on the mapping, collection type, and provider, element changes may translate into:

- `INSERT` of a new row.
- `DELETE` of a row by owner + value.
- `DELETE` of multiple rows followed by `INSERT` of the remaining rows.
- `UPDATE` or reorganization of positions in a `List` with `@OrderColumn`.

For example, replacing a value in a `List<String>` that allows duplicates or lacks an order column can make it difficult for the provider to identify which specific row to modify.

### 19.2. Should You Use Set Instead of List to Optimize?

Choose `Set` if **the business forbids duplicates**. Choose `List` if **the business needs order or duplicate elements**. Do not change business semantics solely in hopes that the provider will emit fewer SQL statements.

That said, collection structure and element uniqueness strongly affect the provider's ability to pinpoint modified elements. For critical workloads, measure actual SQL with your chosen collection type and provider.

### 19.3. Large Collections Should Not Be Loaded into RAM Just to Remove One Value

If an `Article` has hundreds of thousands of tags (a model that likely needs rethinking anyway), writing:

```java
Article article = em.find(Article.class, articleId);
article.removeTag("obsolete");
```

may force loading the entire collection depending on the provider. If high-performance single-row updates are needed, consider a child entity with an ID, a dedicated repository, or targeted SQL inside a controlled transaction. Such approaches must handle persistence context synchronization and invariants rather than just swapping an annotation.

### 19.4. Does JDBC Batching Help?

If the provider can batch multiple `INSERT`/`DELETE` operations on collection values, batching can reduce round-trips. However, effectiveness depends on the provider, driver, owner ID generator type, transaction, SQL ordering, and collection size. Do not infer that "using `@ElementCollection` automatically batches every element".

Inspect SQL statement counts, JDBC batch metrics, network latency, and DB execution plans when performance matters.

## 20. Concurrency and Consistency When Multiple Transactions Edit the Same Collection

Suppose two requests concurrently edit `Article#10`'s tags:

```text
Transaction A: reads tags = {"java"}
Transaction B: reads tags = {"java"}

A adds "jpa"
B adds "orm"

A commits
B commits
```

The final outcome depends on the provider, collection tracking, isolation level, and concurrency control. Do not automatically expect both `"jpa"` and `"orm"` to be present when two transactions concurrently modify the collection on the same owner.

### 20.1. @Version on the Owner

A common approach to support optimistic locking is placing a version field on `Article`:

```java
@Version
private Long version;
```

When the provider tracks collection changes and increments the owner's version per the mapping, another transaction can detect a version conflict. However, exact behavior for **collection-only changes** can depend on the provider and configuration, so test it on your current stack.

If the application has **native SQL** paths writing directly to the auxiliary table, they may not increment the owner's version automatically. In that case, you need an explicit version-update policy or separate transaction coordination.

### 20.2. Unique Constraints for Hard Invariants

Even with optimistic locking, a `UNIQUE(article_id, tag_value)` constraint remains necessary when the domain forbids duplicate tags. Two transactions might simultaneously try to add the same tag: the database constraint is the final check on committed data.

### 20.3. Do Not Handle Errors by Skipping Commit or Flush

If flush/commit throws an exception due to unique, FK, or `NOT NULL` violations, roll back the transaction and handle the conflict explicitly. Do not keep using a transaction marked rollback-only to write other values. Database errors signal data rules, not issues to bypass by omitting `em.flush()`.

## 21. Common Errors and How to Fix Them

| Symptom | Possible Cause | Fix |
|---|---|---|
| Collection table fails to be created | `@CollectionTable`/`@JoinColumn` names mismatch schema, DB permissions, or migrations | Check actual DDL, mapping, and column names |
| Collection saved but has no elements | Owner not persisted/committed, detached entity edited, or transaction rolled back | Check transaction and managed state |
| Duplicate tags appear in DB | Missing unique constraint, direct SQL bypassing `Set` | Add constraint and clean up old data |
| `List` reloads in wrong order | Position not persisted, missing `@OrderColumn` | Persist order according to domain needs |
| Nullability error when inserting value | `@Column(nullable=false)` column received null | Validate before adding; inspect schema |
| `LazyInitializationException` | Accessing lazy collection after `EM` closed | Fetch or map to DTO while context is open |
| N+1 when reading `Article` list | Accessing each lazy collection individually | Use appropriate fetch plan, batch/subselect |
| Changing one tag emits many DELETE/INSERTs | Provider handles collection via snapshot/collection type | Measure SQL; consider a model with row identity |
| `@ManyToMany`/`@OneToMany` used for `String` | Element is a basic type, not an entity | Switch to `@ElementCollection` |
| Map key/value column names swapped | `@Column` used for key or `@MapKeyColumn` misused | `@MapKeyColumn` -> key, `@Column` -> value |
| Querying by `tag_value` in JPQL fails | JPQL uses field names, not SQL column names | Use `join a.tags t`, `t`, or `member of` |
| Renaming enum breaks loading | Old `EnumType.STRING` data still has old name | Migrate enum data |
| Collection too large and uses too much RAM | Loading entire collection when only one value is needed | Use query/projection/redesign persistence |
| Deleting owner fails with FK error | Schema or provider not handling auxiliary rows per policy | Check FKs, transactions, DDL, and mapping |
| Map has multiple entries with same key via direct SQL | Missing unique constraint on collection table | `UNIQUE(owner_id, map_key)` |
| Detached collection edited but not saved | Not in a managed persistence context | Reload owner or merge under a clear policy |

### 21.1. Do Not Confuse @Column with @JoinColumn

```java
@CollectionTable(
    name = "article_tags",
    joinColumns = @JoinColumn(name = "article_id")
)
@Column(name = "tag_value")
```

`article_id` identifies **the owner**. `tag_value` is **one `String` element**. If the two columns are misconfigured, the provider may create an incorrect schema or throw a mapping error.

### 21.2. Do Not Put @Id on Individual Strings

A `String` is not an `@Entity`. There is no meaningful construct like:

```java
@ElementCollection
@Id // Incorrect on a value collection for this purpose.
private Set<String> tags;
```

`@Id` identifies an entity; it does not create separate identity for basic elements in an element collection. If each element needs an ID, define an appropriate child entity.

### 21.3. HashSet Order Is Unstable

```java
Set<String> tags = new HashSet<>();
tags.add("java");
tags.add("jpa");
tags.add("database");
```

There is no guarantee the collection will print in insertion order, much less that the database will return rows in that order. If the UI needs alphabetical order, sort when building DTOs or use a query with an appropriate `ORDER BY`.

### 21.4. Do Not Treat Default Table Names as a Schema Contract

If `@CollectionTable(name=...)` is omitted, the provider generates a name from the entity/attribute and naming strategy. Renaming a Java field or changing the provider/naming convention can break schema compatibility.

Specifying table and column names explicitly makes migrations and SQL inspection easier to manage.

## 22. Hands-On Practice: Set, List, and Map in One Project

Build a Java SE application with H2/Hibernate or a JPA-compatible database. The goal is to observe data in **auxiliary tables** and changes to **managed collections**.

### Part A — Set<String> tags

1. Create the `Article` entity and `Set<String> tags` mapping following section 4.
2. Create an `Article` with tags `"JPA"`, `"java"`, `" java "`.
3. Persist and commit.
4. Verify the Java `Set` contains only the normalized tags.
5. Run SQL to read `article_tags` and confirm each tag belongs to the right `Article`.
6. Open a new `EntityManager`, load the `Article`, add `"orm"` and remove `"jpa"`, and commit.
7. Observe the SQL emitted when modifying the collection.
8. Try inserting a duplicate tag directly via SQL to verify the unique constraint works.

### Part B — Ordered List<String>

1. Add a `steps` field to `Article`, mapped with `@ElementCollection`, `@CollectionTable`, and `@OrderColumn`.
2. Create steps `"A"`, `"B"`, `"C"`.
3. Commit and inspect the `step_position` column.
4. Reload `Article` and verify the order.
5. Insert `"X"` at index 0 and commit.
6. Observe the number of SQL statements affecting positions.
7. Create a variant without `@OrderColumn` in a test environment and note that there is no contract preserving retrieval order.

### Part C — Map<String, String>

1. Add `metadata` as in section 11.
2. Put `("language", "vi")` and `("format", "markdown")`.
3. Commit and verify `article_metadata` has columns `article_id`, `meta_key`, `meta_value`.
4. Change `"format"` to `"html"` and commit.
5. Remove `"language"` and commit.
6. Query `Article`s with `KEY(m)="format"` and `VALUE(m)="html"` using JPQL.

### Part D — LAZY and N+1

1. Create around 20 `Article`s, each with several tags.
2. Load the list using only `select a from Article a`.
3. Count the SQL queries emitted when calling `getTags().size()` in a loop.
4. Compare with `left join fetch a.tags`.
5. Observe SQL row counts when fetch-joining an `Article` with many tags.
6. If pagination is needed, test querying page IDs first and then fetching tags for that set of IDs.

### Part E — Deleting the Owner

1. Create an `Article` with tags, steps, and metadata.
2. Commit and inspect the auxiliary tables.
3. In a new transaction, delete the `Article`.
4. Commit and confirm no collection rows remain for that `Article`.
5. Compare with a model using a shared `Tag` entity: deleting a link should not delete the shared `Tag` entity.

### Part F — Transaction Rollback

1. Begin a transaction, load an `Article`, and add a new tag.
2. Call `em.flush()` to trigger data synchronization.
3. Call `tx.rollback()`.
4. Open a new `EntityManager` and verify the tag was not committed.
5. Explain why SQL executed inside a transaction does not mean the data is durable.

### Sample Result Table

| Experiment | Collection type | Auxiliary table mapping | Possible SQL | What to verify |
|---|---|---|---|---|
| Add tag | `Set<String>` | `article_tags` | `INSERT` | No duplicates and right owner |
| Remove tag | `Set<String>` | `article_tags` | `DELETE` or multi-row update | Remaining tags are accurate |
| Insert step at front | `List<String>` | `article_steps` + position | `INSERT/UPDATE` | Order after reload |
| Change map value | `Map<String,String>` | `article_metadata` | `UPDATE` or `DELETE/INSERT` | One key has the new value |
| Access lazy collection | Any | Auxiliary table | `SELECT` on access | Not accessed after `EM` close if unloaded |
| Delete `Article` | Any | Auxiliary tables | `DELETE` | No rows left for owner |
| Rollback | Any | Auxiliary tables | SQL rolled back in transaction | No newly committed data |

**Note:** This table lists SQL possibilities, not exact statement counts for an untested provider/version. Rely on JDBC logs, Hibernate statistics, and verification queries against a test database.

## 23. Review Questions

1. When should you choose `@ElementCollection` instead of `@OneToMany`?
2. Does a `Set<String>` mapped with `@ElementCollection` create a `Tag` entity?
3. How do `@CollectionTable` and `@Column` differ?
4. What is the role of the `article_id` column in the collection table?
5. Why does `Set` not automatically guarantee a unique constraint in the database?
6. If the system needs a fixed `List` order upon reload, which annotation is needed?
7. Why can inserting an element at the beginning of a `List` with `@OrderColumn` be expensive?
8. In a `Map<String,String>`, what part does `@MapKeyColumn` map?
9. What ways can you use JPQL to find `Article`s containing the tag `"jpa"`?
10. Is `@ElementCollection` `LAZY` or `EAGER` by default? What happens if an unloaded collection is accessed outside the persistence context?
11. When the owner is deleted, what lifecycle must element collection values follow?
12. Is `CascadeType.PERSIST` needed to save individual `String`s in a collection?
13. What risk does `@Enumerated(EnumType.STRING)` avoid compared to `ORDINAL`?
14. Why can a `JOIN FETCH` query across multiple collections multiply result row counts?
15. Does bulk SQL writing directly to the auxiliary table automatically update a managed collection?
16. When the owning entity uses a composite primary key, what must `@CollectionTable.joinColumns` contain?
17. If each tag needs a creator, creation timestamp, and separate delete permissions, should you still use `String`?
18. Why should tags be normalized before saving, and why is a database constraint still necessary?
19. If a collection is modified inside a transaction and then rolled back, is the new data kept?
20. What determines whether multiple values should be stored in a collection table or a single JSON column?

## 24. Core Summary

```text
@Entity Article
    |
    +-- id: Long
    +-- title: String
    |
    +-- @ElementCollection Set<String> tags
    |       |
    |       +-- article_tags(article_id, tag_value)
    |
    +-- @ElementCollection List<String> steps
    |       |
    |       +-- @OrderColumn
    |       +-- article_steps(article_id, step_position, step_text)
    |
    +-- @ElementCollection Map<String, String> metadata
            |
            +-- @MapKeyColumn -> meta_key
            +-- @Column       -> meta_value
            +-- article_metadata(article_id, meta_key, meta_value)

Article is an Entity with identity.
Tags, steps, and metadata are collections of basic values.
Collection tables belong to Article's lifecycle.
```

| Design intent | Mapping approach |
|---|---|
| Store multiple `String`s belonging to one entity | `@ElementCollection` + `@CollectionTable` + `@Column` |
| Deduplicate in Java | `Set<String>` |
| Enforce durable deduplication in the database | `UNIQUE(owner_id, value)` |
| Store a positioned list | `List<String>` + `@OrderColumn` |
| Store simple key/value pairs | `Map<K,V>` + `@MapKeyColumn` + `@Column` |
| Store an `Enum` set | `@ElementCollection` + `@Enumerated(EnumType.STRING)` |
| Find entities by element | JPQL `JOIN` or `MEMBER OF` |
| Load collection on demand | `LAZY` + use-case-appropriate fetch plan |
| Elements have separate identity/lifecycle | Consider `@OneToMany`/`@ManyToMany` instead of basic element collection |
| Very large / frequently updated collection | Measure SQL, review schema and model before choosing |

**Final rule:** Use `@ElementCollection` when **elements are merely values belonging to the owning entity**, requiring no independent identity. Clearly specify the **auxiliary table, foreign key, and value column**; choose `Set`, `List`, or `Map` according to exact semantics; decide ordering, uniqueness, and database constraints; and monitor SQL costs and fetch strategies when collections grow large. This keeps your Java code aligned with business collections while preserving a transparent relational schema.
