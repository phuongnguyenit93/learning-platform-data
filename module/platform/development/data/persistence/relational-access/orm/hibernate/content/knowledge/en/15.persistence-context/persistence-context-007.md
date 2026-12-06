# Read-Only Mode and Which Changes Actually Bypass Tracking

## 1. Core Question: Does "Read-Only" Truly Make an Entity Immutable?

In Hibernate ORM, an entity can be loaded into a persistence context yet marked **read-only**. That typically means Hibernate **skips dirty-checking and does not generate SQL `UPDATE` statements for changes to simple properties or single-ended associations belonging to that entity**. However, read-only should not be understood as:

- The Java object becomes immutable and setters cannot be called.
- The entity is removed from the persistence context.
- All operations on collections and associations are blocked.
- The entity cannot be deleted, or cascades cannot execute.
- The transaction/database automatically forbids all write SQL.

These misconceptions easily cause lost-data bugs or unintended database writes.

For example, a news system loads articles to render a page:

```text
               Database
         articles(id=10, title="A", version=3)
                      │
                      │ Session.get(...)
                      ▼
              Persistence Context
         Article(id=10) [MANAGED, READ-ONLY]
                      │
           ┌──────────┴───────────┐
           │                      │
       article.rename("B")    article.addKeyword("ORM")
           │                      │
           ▼                      ▼
   Scalar field change       Collection change
   not dirty-checked         may still synchronize
   into UPDATE article       into collection table
           │                      │
           └──────────┬───────────┘
                      ▼
                flush/commit
        Cannot assume "zero write SQL"
```

This document explains Hibernate's read-only mechanisms, which parts of state they affect, how they combine with transactions and caches, and how to design a genuinely safe read-only flow.

## 2. Persistence Context and Dirty Checking

Hibernate uses `Session` (or `EntityManager` via Jakarta Persistence) to manage entity lifecycles. Within a persistence context, Hibernate typically maintains one managed instance per entity type and identifier, while tracking its state to synchronize with the database.

For a normal mutable entity:

```text
Loaded from database:
  id=10, title="Old title", category_id=5
        │
        ▼
  Managed Article
  Snapshot or change-tracking info
        │
        ├── article.rename("New title")
        └── article.changeCategory(otherCategory)
        │
        ▼
  Flush → determines which properties/associations changed
        │
        ▼
  SQL UPDATE articles ... WHERE id=10 ...
```

For a **read-only** entity in Hibernate, dirty-checking of basic attributes and single-ended associations can be skipped; Hibernate does not need to keep full state snapshots for updating those attributes. The goal is reducing tracking overhead for entities that a use case **intends only to read**.

Two statements must be distinguished:

1. "Hibernate does not track changes on part of this entity's state for UPDATE."
2. "Hibernate stops managing this entity completely."

The first describes read-only; the second describes a **detached** entity. A read-only entity still has identity in the persistence context, can participate in lazy loading, and can be referenced by other entities in the session.

## 3. Layers of "Read-Only" That Can Appear

| Mechanism | Scope | Main Effect | Does Not Guarantee |
|---|---|---|---|
| `session.setReadOnly(entity, true)` | One specific managed entity | Skips dirty checking of state defined for read-only entities | Does not block all collection changes, cascades, or removals |
| `session.setDefaultReadOnly(true)` | Entities subsequently loaded into the session via applicable paths | Defaults newly loaded objects in that scope to read-only | Does not auto-convert already-managed entities |
| `query.setReadOnly(true)` | Entities newly loaded by that Hibernate query | Read-only per query | Does not turn DTOs into entities; does not overwrite state of entities already in PC |
| `@Immutable` on entity | Hibernate entity mapping | Entity is treated as immutable for standard dirty checking | Not a database constraint; does not forbid native SQL |
| `@Immutable` on collection | Hibernate collection mapping | Forbids mutating the marked immutable collection per Hibernate rules | Not identical to `setReadOnly(entity, true)` |
| `@Column(updatable=false)` | One mapped column | Hibernate omits that column from normal SQL UPDATE | Entity and other columns can still update |
| `@Transactional(readOnly=true)` | Framework-managed transaction | Optimization hint/policy for transaction and ORM | Not a firewall blocking all write SQL |
| `FlushMode.MANUAL` | Session auto-flush rules | Suppresses auto-flush at many normal points | Entities remain managed; explicit `flush()` can still write |
| Database read-only user/role | Database permissions and constraints | Blocks writes per actual DB privileges | Does not automatically make Java entities immutable |

The key factor is **scope**. A read-only query, a read-only transaction, and an `@Immutable` entity can coexist, yet they protect different things.

## 4. Data Model Used Throughout the Lesson

Suppose an article management system where each article belongs to a category and has a set of keywords:

```sql
CREATE TABLE categories (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE articles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    category_id BIGINT NOT NULL REFERENCES categories(id),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE article_keywords (
    article_id BIGINT NOT NULL REFERENCES articles(id),
    keyword VARCHAR(80) NOT NULL,
    PRIMARY KEY (article_id, keyword)
);
```

Entity `Category`:

```java
package com.example.blog.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "categories")
public class Category {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    protected Category() {}

    public Category(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid category name");
        }
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

Entity `Article`:

```java
package com.example.blog.domain;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "articles")
public class Article {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 255)
    private String title;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "category_id", nullable = false)
    private Category category;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
            name = "article_keywords",
            joinColumns = @JoinColumn(name = "article_id"))
    @Column(name = "keyword", nullable = false, length = 80)
    private Set<String> keywords = new HashSet<>();

    @Version
    private Long version;

    protected Article() {}

    public Article(String title, Category category) {
        if (title == null || title.isBlank() || category == null) {
            throw new IllegalArgumentException("Invalid article");
        }
        this.title = title;
        this.category = category;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public Category getCategory() { return category; }
    public Long getVersion() { return version; }

    public Set<String> getKeywords() {
        return Collections.unmodifiableSet(keywords);
    }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = newTitle;
    }

    public void changeCategory(Category category) {
        if (category == null) {
            throw new IllegalArgumentException("Missing category");
        }
        this.category = category;
    }

    public void addKeyword(String keyword) {
        if (keyword == null || keyword.isBlank()) {
            throw new IllegalArgumentException("Invalid keyword");
        }
        keywords.add(keyword.trim());
    }

    public void removeKeyword(String keyword) {
        keywords.remove(keyword);
    }
}
```

`Article.title` is a scalar property. `Article.category` is a **single-ended** `@ManyToOne` association, where `articles.category_id` is the FK column owned by Article. `Article.keywords` is a **persistent collection** with its own collection table. These three state kinds clearly show which changes are ignored when Article is read-only and which changes Hibernate may still process.

Examples assume the database already has Article and Category records. Where `SessionFactory` is used, Hibernate is configured and transactions are properly lifecycle-managed.

## 5. Per-Entity Read-Only: `Session.setReadOnly()`

Hibernate provides a dedicated API:

```java
session.setReadOnly(article, true);
```

where `article` must be an instance in a suitable state for the session to manage. Status can be checked with `session.isReadOnly(article)`:

```java
import org.hibernate.Session;
import org.hibernate.Transaction;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Article article = session.get(Article.class, 10L);
        if (article == null) {
            throw new IllegalArgumentException("Article not found");
        }

        session.setReadOnly(article, true);
        System.out.println(session.contains(article));   // true
        System.out.println(session.isReadOnly(article)); // true

        article.rename("Title changed only in memory");

        session.flush();
        tx.commit();
    } catch (RuntimeException | Error error) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackError) {
                error.addSuppressed(rollbackError);
            }
        }
        throw error;
    }
}
```

In the simple case of changing only `title` **after** marking read-only, Hibernate does not generate `UPDATE articles SET title = ...` from Article dirty checking. Yet calling `rename()` still mutates the Java field; `article.getTitle()` right after may return the new name in memory.

This creates two views:

```text
Database title  = "A"
Managed Article [read-only]
    article.rename("B")
        │
        ├── Java field title = "B"
        ├── Hibernate skips dirty-checking title for UPDATE
        └── Database still holds title = "A"
```

**Read-only does not disable mutating Java state; it changes how Hibernate synchronizes some of that state.** Hence avoid calling state-mutating methods on entities marked read-only, even when you trust no SQL UPDATE will occur. In-memory data can mislead the rest of the transaction.

### 5.1. Read-Only Is Still Managed

```java
Article article = session.get(Article.class, 10L);
session.setReadOnly(article, true);

Article again = session.get(Article.class, 10L);
System.out.println(article == again); // true in the same PC
```

Hibernate still keeps the identity map for Article. This is not `session.evict(article)` or `entityManager.detach(article)`. A read-only entity can still participate in relationships, be re-queried in the same persistence context, and use lazy associations while the session remains open.

### 5.2. Single-Instance Scope

```java
Article a = session.get(Article.class, 10L);
Article b = session.get(Article.class, 11L);

session.setReadOnly(a, true);

System.out.println(session.isReadOnly(a)); // true
System.out.println(session.isReadOnly(b)); // typically false
```

Marking `a` does not make every other Article in the session read-only. If the session default is modifiable, entity `b` continues to be dirty-checked normally.

## 6. Exactly Which Scalar Changes Bypass Tracking?

For a **read-only entity** per Hibernate semantics, typical changes to:

- Simple properties such as `String`, `int`, `boolean`, `BigDecimal`, `LocalDate`.
- Basic fields of an embeddable or component mapped as part of the entity's state.
- Updatable **single-ended associations** such as `@ManyToOne` or `@OneToOne`.

are normally not dirty-checked by Hibernate to generate a SQL `UPDATE` on that read-only entity's row.

Example:

```java
Article article = session.get(Article.class, articleId);
Category other = session.get(Category.class, otherCategoryId);

session.setReadOnly(article, true);

article.rename("Name changed in memory");
article.changeCategory(other);

session.flush();
// No UPDATE articles for title/category_id changes
// made after Article became read-only.
```

The consequence can be subtle: code sees `article.getCategory() == other`, yet the database still holds the old `category_id`. Calling `refresh()` or loading in another persistence context can yield values differing from the held object.

### 6.1. Is an Embeddable State or an Independent Entity?

An `@Embeddable` such as `Money` or `Address` is usually stored as part of the owner's attributes. If the owner is read-only, editing mapped fields of the component also does not turn into an owner UPDATE through standard dirty checking.

Conversely, an `Address @Entity` referenced via `@ManyToOne` has its **own** identity and read-only status. If Article is read-only while Address/Category remains mutable and managed, editing a field on the related entity can generate an UPDATE for **the related row**.

```java
session.setReadOnly(article, true);

Category category = article.getCategory();
// category does not automatically become read-only just because article is read-only.
// If Category has rename() and remains managed/modifiable,
// calling that method can update the categories table.
```

Do not equate an owner being read-only with "freezing the entire object graph".

### 6.2. Fields Disallowed from Changing by Business Rules

Read-only mode is not a business-invariant checker. If an `approvedAt` or `status` field may only be changed through a dedicated workflow, design domain APIs and authorization accordingly; do not rely on a query's read-only flag to enforce that across all write paths.

## 7. Collections Can Still Be Synchronized by Hibernate

This is the most important limitation of read-only entities.

Hibernate distinguishes scalar/to-one entity state from **mapped collection** state. A read-only entity does not mean its collections are immutable. Collection modifications can be detected by Hibernate and written to the database; depending on mapping, a collection becoming dirty may even affect the owning entity's version.

Example:

```java
Article article = session.get(Article.class, 10L);
session.setReadOnly(article, true);

article.rename("Changed title without wanting to save");
article.addKeyword("hibernate");

session.flush();
```

With the `@ElementCollection Set<String> keywords` mapping in this lesson:

```text
Scalar state:
  Article.title = "Changed title..." in Java
  → No UPDATE title due to read-only dirty checking.

Collection state:
  Article.keywords adds "hibernate"
  → May generate INSERT into article_keywords.
  → May alter Article's version per collection/version semantics.
```

Exact SQL results also depend on snapshots, collection type, prior state, and how Hibernate manages versions. What does not change: **never use `setReadOnly(article, true)` as a guarantee that operations on the Article graph cannot issue write SQL**.

### 7.1. Collections Are Not Managed Like Scalar Properties

A read-only entity may skip snapshot/dirty-checking overhead for basic fields and single-ended associations, yet Hibernate still manages persistent collections through collection wrappers, collection entries, row keys, and relationship synchronization plans.

With:

```java
@ElementCollection(fetch = FetchType.LAZY)
private Set<String> keywords = new HashSet<>();
```

Hibernate can track adding/removing values in the collection table. With:

```java
@OneToMany(mappedBy = "article", cascade = CascadeType.PERSIST)
private List<Comment> comments = new ArrayList<>();
```

adding a new child can generate an `INSERT` for Comment when the FK-owning side is set properly and cascade/persist applies. If `Comment` is managed and mutable, editing `comment.body` is still a Comment change, not Article's scalar state.

### 7.2. Bidirectional Does Not Mean Modifying Only the Inverse Side Suffices

Suppose:

```java
@OneToMany(mappedBy = "article")
private List<Comment> comments = new ArrayList<>();
```

and Comment has:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "article_id")
private Article article;
```

In a bidirectional relationship, `Comment.article` is the FK-owning side. Merely adding `comment` to `article.comments` on the inverse side may not write the FK properly. Domain helpers must sync both sides, and persisting the new Comment must be decided explicitly.

Do not use read-only on Article to assume adding/removing associations will definitely be ignored; equally, do not treat collection wrappers as a way to bypass JPA owning-side rules.

## 8. Does a Read-Only Entity's Version Always Stay Still?

Not necessarily.

If a read-only entity only had scalar fields or an updatable single-ended association mutated, Hibernate skips dirty-checking those changes for UPDATE, so those edits themselves do not increment version via normal mechanisms.

However, if a **persistent collection** belonging to the read-only entity becomes dirty and the mapping calls for syncing version with collection changes, Hibernate may increment the owner's version. This does not contradict read-only: Hibernate is processing **collection changes**, not the scalar state updates excluded from dirty checking.

| Operation on Read-Only `Article` | Typical Outcome |
|---|---|
| `article.rename("B")` | No UPDATE title; version does not increment just from title edit |
| `article.changeCategory(other)` | No FK UPDATE via scalar/to-one dirty checking |
| `article.addKeyword("ORM")` | Collection table may INSERT; owner version may change |
| Modifying field of another managed `Category` | Category UPDATE may occur; Article read-only does not shield Category |
| `session.remove(article)` / `em.remove(article)` | Remove can still delete the entity; read-only does not forbid it |
| Bulk JPQL/native SQL updating Article | Not blocked by session read-only flag |

Collection version behavior also depends on owning side, collection type, `@Version`, mapping, and Hibernate version. Do not rely on any specific version number in examples without verifying actual configuration. If the application uses parent version to protect child graph consistency, design an explicit concurrency protocol.

## 9. Cascades and `remove` Are Not Disabled by Read-Only

A read-only entity is still a managed entity. Hibernate can still execute cascade operations per mapping and lifecycle schedules.

Example relationship:

```java
@OneToMany(
        mappedBy = "article",
        cascade = {CascadeType.PERSIST, CascadeType.REMOVE},
        orphanRemoval = true)
private List<Comment> comments = new ArrayList<>();
```

Even if Article is marked read-only in the session, that **does not automatically disable** cascade persist/remove or orphan removal when code alters the graph via a valid operation. Read-only is not a tool to shield related entities from deletion.

A statement:

```java
Article article = session.get(Article.class, 10L);
session.setReadOnly(article, true);

session.remove(article);
```

is still a request to delete Article. Hibernate does not reject it merely because Article is read-only for dirty checking. Whether deletion succeeds depends on FKs, cascades, database constraints, and transaction state.

### 9.1. How to Guarantee "Cannot Be Deleted"

If domain rules forbid deleting published articles, enforce it through domain services, authorization, status checks, FKs, or corresponding database constraints. A read-only entity is not equivalent to `SELECT`-only database privileges and does not replace access control.

### 9.2. `CascadeType.ALL` Must Be Understood in Full

Putting `cascade = CascadeType.ALL` on an association affects more than persist or merge; it includes remove, refresh, and detach. On an association to a shared entity like `Category`, carelessly placing cascade remove can attempt to delete Category when deleting an Article. The read-only flag does not make that safe.

## 10. `Session.setDefaultReadOnly(true)`: Default for Loaded Entities

If a use case reads many entities with no plan to update them, Hibernate can set a read-only default on the session:

```java
session.setDefaultReadOnly(true);

Article a = session.get(Article.class, 10L);
Article b = session.get(Article.class, 11L);

System.out.println(session.isReadOnly(a)); // true
System.out.println(session.isReadOnly(b)); // true
```

This fits read-heavy batch queries over many managed entities. However, it has **timing boundaries**:

- Default read-only primarily applies to entities loaded via eligible loading paths **after** it is set.
- It **does not automatically convert** entities already present in the persistence context to read-only.
- It does not change the semantics of explicit operations such as `persist()`, `remove()`, and cascades.
- It does not eliminate the persistence context; newly loaded entities still have identity, associations, and managed lifecycles.

### 10.1. Previously Managed Entities Keep Their Own State

```java
Article earlier = session.get(Article.class, 10L);
// Assume earlier is modifiable.

session.setDefaultReadOnly(true);

Article same = session.get(Article.class, 10L);
Article later = session.get(Article.class, 11L);

System.out.println(earlier == same);            // true
System.out.println(session.isReadOnly(earlier)); // still false
System.out.println(session.isReadOnly(later));   // true
```

When `get()` returns an already-managed object, changing the session default does not overwrite that instance's read-only/modifiable flag. To change an existing managed entity, call `session.setReadOnly(entity, true)` explicitly.

### 10.2. Restoring Session Default After Reading

A session may be reused across multiple operations in the same unit of work. If a helper casually turns on default read-only without restoring it, later code can load entities expecting them to be modifiable when they are actually read-only.

```java
boolean previous = session.isDefaultReadOnly();
try {
    session.setDefaultReadOnly(true);

    List<Article> articles = session
            .createQuery(
                    "select a from Article a order by a.id",
                    Article.class)
            .setMaxResults(100)
            .getResultList();

    // Only read data within this scope.
    articles.forEach(a -> consume(a.getTitle()));
} finally {
    session.setDefaultReadOnly(previous);
}
```

The snippet assumes `consume(String)` is an application method. Restoring the default affects only **future loads**; instances already created as read-only inside the block keep their own flags. Do not automatically flip them to modifiable in `finally`.

For narrowly scoped read-only queries, setting the flag on the query usually expresses intent more clearly than changing the entire session default.

## 11. `Query.setReadOnly(true)`: Per-Query Specification

Hibernate provides `setReadOnly(true)` on `org.hibernate.query.Query`:

```java
import org.hibernate.Session;
import org.hibernate.query.Query;

Query<Article> query = session.createQuery(
        "select a from Article a " +
        "where a.title like :prefix " +
        "order by a.id",
        Article.class);

List<Article> rows = query
        .setParameter("prefix", "Hibernate%")
        .setReadOnly(true)
        .setMaxResults(50)
        .getResultList();
```

Entities **newly loaded** by the query can be marked read-only by Hibernate per this flag. Yet remember the persistence context is still an identity map.

### 11.1. A Read-Only Query Does Not Override an Entity Already in the PC

```java
Article earlier = session.get(Article.class, 10L);
// earlier is managed, modifiable.

List<Article> articles = session.createQuery(
        "select a from Article a where a.id = :id",
        Article.class)
        .setParameter("id", 10L)
        .setReadOnly(true)
        .getResultList();

Article result = articles.get(0);

System.out.println(earlier == result);          // true
System.out.println(session.isReadOnly(result)); // still false
```

If the query returns an already-existing managed instance, the query's read-only flag does not alter that instance's state. This is especially important when a transaction runs multiple queries, because entity load order can determine which flag applies to each instance.

### 11.2. Projections Are Not Read-Only Entities

```java
public record ArticleListItem(Long id, String title) {}
```

```java
List<ArticleListItem> items = session.createQuery(
        "select new com.example.blog.read.ArticleListItem(" +
        "  a.id, a.title" +
        ") from Article a order by a.id",
        ArticleListItem.class)
        .setMaxResults(50)
        .getResultList();
```

Here `ArticleListItem` is a DTO record, not a managed entity. There is no need to mark it read-only through a Hibernate query. It does not participate in dirty checking from the start. The package name in the JPQL constructor expression must match the actual DTO class.

If you only need a few columns for UI/API display, a projection usually has a cleaner contract and lower management cost than loading many managed entities and turning on read-only.

### 11.3. Join Fetch Queries and Associations

A query loading Article together with Category/collections can initialize additional related entities. How the read-only flag applies to entities loaded in a fetch plan depends on when they enter the PC and Hibernate's loading mechanism; related entities **already managed** beforehand do not have their status altered by the query. Do not treat a read-only query as converting an entire already-loaded graph to read-only.

If you need certainty that a specific managed instance will not be dirty-checked, manipulate the flag explicitly on that instance; if immutability is required application-wide, consider `@Immutable` on the proper mapping.

## 12. Switching from Read-Only Back to Modifiable

Hibernate allows switching the state of a managed **mutable entity**:

```java
session.setReadOnly(article, true);
// ...
session.setReadOnly(article, false);
```

However, there is an easily missed consequence: while an entity is read-only, Hibernate does not maintain snapshots of basic fields as it does for a normal modifiable entity. When switched back to modifiable, Hibernate may **treat the entity's current state as the baseline state** for comparing subsequent changes. Thus changes made **while read-only** are not automatically written merely because you re-enabled write mode.

Example to distinguish:

```java
Article article = session.get(Article.class, articleId);

session.setReadOnly(article, true);
article.rename("B"); // Mutates Java field, excluded from dirty checking.

session.setReadOnly(article, false);
// Do not assume rename("B") just now will be saved.
```

If code continues modifying a field **after** switching back to modifiable, Hibernate can track changes relative to the new snapshot. Still, the object may hold state out of sync with the database. A safe update flow should **reload a trustworthy baseline state** before applying commands.

### 12.1. Safe Pattern When Edits Are Needed After a Read Phase

```java
Article article = session.get(Article.class, articleId);
session.setReadOnly(article, true);

// ... read processing ...

session.setReadOnly(article, false);
session.refresh(article); // Resync state from DB within transaction.

article.rename("Title to update");
// flush/commit per transaction; optimistic locking if @Version exists.
```

`refresh()` reloads entity state per provider/transaction isolation, which can **overwrite unflushed in-memory changes**. Do not place `refresh()` casually after other valid edits have already been made. In real code, an even simpler option exists: use a separate pure-read transaction, end it, then start a write transaction and load a fresh managed entity.

### 12.2. Do Not Enable Modifiable on an `@Immutable` Entity

If an entity class is mapped with `@Immutable`, that mapping tells Hibernate the entity is inherently not meant for state updates. Do not treat `setReadOnly(entity, false)` as a way to "unlock" an immutable entity for normal Hibernate dirty checking. If business logic needs to update data, revisit the mapping/transaction and proper write path.

## 13. `@Immutable`: Immutability by Entity Mapping

Hibernate provides the annotation:

```java
import org.hibernate.annotations.Immutable;
```

Example of a currency code reference table:

```java
package com.example.reference.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.Immutable;

@Entity
@Immutable
@Table(name = "currency_codes")
public class CurrencyCode {
    @Id
    @Column(length = 3)
    private String code;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected CurrencyCode() {}

    public String getCode() { return code; }
    public String getDisplayName() { return displayName; }
}
```

`@Immutable` at the entity level tells Hibernate **not to dirty-check entity state changes** to generate normal UPDATEs. It differs from per-session read-only:

- It is a mapping choice, applying uniformly for that mapped entity type.
- Suitable for reference data that this business logic does not edit through normal ORM operations.
- Can reduce entity dirty-checking/snapshot overhead.
- Does not become a `CHECK` constraint/trigger or `SELECT ONLY` privilege in the database.
- Does not prevent bulk HQL, native SQL, or another application from modifying the table.

A configuration table updated periodically by DB admins/migrations can still be mapped `@Immutable` if the application only reads it, though you need a refresh/cache invalidation plan when data changes outside normal Hibernate write paths.

### 13.1. Hibernate `@Immutable` Is Not Java `final`

An `@Immutable` class can still have setters, mutable fields, or mutable lists in Java. The annotation does not block Java statements from mutating the object; it tells the ORM how to synchronize part of the state.

Conversely, a Java record or `final` class with `final` fields can be immutable at the API level, yet is not automatically a Hibernate entity. "Java immutable object" and "Hibernate immutable entity" are not the same concept.

### 13.2. `@Immutable` on an Entity Does Not Absolutely Forbid INSERT/DELETE

An update-immutable entity may still be persisted or removed through appropriate lifecycles, depending on mapping and operation. If a table must be strictly append-only or forbid all deletes/updates, enforce limits in the database and application policies.

For example, do not rely on:

```java
@Entity
@Immutable
class AuditRecord { /* ... */ }
```

to conclude nobody can call `em.remove(auditRecord)` or delete via direct SQL. Immutable/undeletable audit logs are a system requirement; they require retention policies, DB privileges, constraints, or suitable storage.

## 14. `@Immutable` on a Collection Differs from a Read-Only Entity

This is one of the easiest points to confuse when reading Hibernate documentation.

Hibernate allows marking a collection mapping as immutable:

```java
import org.hibernate.annotations.Immutable;

@Immutable
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
        name = "published_article_keywords",
        joinColumns = @JoinColumn(name = "article_id"))
@Column(name = "keyword", nullable = false)
private Set<String> publishedKeywords = new HashSet<>();
```

When a collection is mapped `@Immutable`, mutating the managed persistent collection can make Hibernate throw `HibernateException` upon detecting collection modification/flush. This is not "silently ignoring" every change like read-only scalar entity state.

Comparison:

| Case | `article.rename("B")` | `article.addKeyword("ORM")` |
|---|---|---|
| Mutable Article and mutable keywords | UPDATEs Article when needed | Updates collection table when needed |
| Article read-only via `setReadOnly(true)` | Usually skips scalar UPDATE | Collection can still be updated |
| Article `@Immutable` at entity level | Skips standard entity state updates | Does not automatically forbid mutable collections; inspect collection mapping |
| `@Immutable` on keywords collection itself | Article scalars still follow Article mapping | Modifying collection may be rejected with an exception |

Therefore, when a use case requires both the article and keywords to remain unchanged, do not just turn on the read-only flag on Article and assume the whole aggregate is frozen. Choose the proper protection level in mapping, domain layer, and database.

## 15. `@Column(updatable=false)` Is Not a Read-Only Entity

An attribute that must not be updated after creation can have:

```java
@Column(name = "created_at",
        nullable = false,
        updatable = false)
private Instant createdAt;
```

Hibernate will omit the `created_at` column from normal SQL UPDATEs of that entity mapping. However:

- Other fields are still dirty-checked/updated if the entity is mutable.
- If Java code assigns a new `createdAt`, the in-memory field still changes.
- Direct SQL, triggers, or other services can still update the column if DB privileges allow.
- The annotation does not make the whole entity read-only.

For an audit field that should not change, combine constructor/lifecycle callbacks, no public setter, domain rules, and appropriate database constraints/privileges. For database-generated columns, generated-value mappings may be needed so Hibernate reads back the right value; `updatable=false` alone does not auto-reload.

## 16. `FlushMode.MANUAL` Does Not Mean Read-Only

In Hibernate, the flush mode determines **when Hibernate automatically synchronizes pending changes**, not directly which entities are modifiable.

Example:

```java
import org.hibernate.FlushMode;

session.setHibernateFlushMode(FlushMode.MANUAL);

Article article = session.get(Article.class, 10L);
article.rename("B");

// AUTO flush is suppressed per MANUAL,
// yet the entity remains managed and modifiable.
session.flush(); // Explicit flush can still UPDATE Article.
```

In this case, Hibernate can still dirty-check and execute SQL UPDATE when `flush()` is called explicitly. Hence `FlushMode.MANUAL` is not a business safeguard guaranteeing the database is never written to.

Conversely, if an entity is already read-only while the session uses `FlushMode.AUTO`, Hibernate can still flush other modifiable entities or collection changes. Flush mode and entity read-only flag are **two independent axes**.

| Situation | Entity State | Flush Behavior |
|---|---|---|
| Managed mutable + AUTO | Normal dirty checking | Hibernate auto-flushes per conditions |
| Managed mutable + MANUAL | Still mutable | Requires explicit flush for pending changes |
| Read-only entity + AUTO | Skips scalar/to-one dirty checking for that entity | Can still flush other changes |
| Read-only entity + MANUAL | Skips scalar/to-one dirty checking | Manual flush can still write collections/other entities |

Do not change the flush mode on a shared Session inside a transaction without understanding the active flow, as valid changes from callers might fail to sync at the right time.

## 17. Spring `@Transactional(readOnly = true)`: Another Layer

In Spring:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ArticleQueryService {
    private final ArticleRepository repository;

    public ArticleQueryService(ArticleRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Article loadForDisplay(Long id) {
        return repository.findById(id)
                .orElseThrow(() ->
                        new IllegalArgumentException("Not found"));
    }
}
```

The code assumes `ArticleRepository` is a Spring Data JPA-compatible repository. `@Transactional(readOnly=true)` is **a directive at the transaction manager layer** indicating the method is designed for reading. Depending on Spring/transaction manager/Hibernate integration, the framework may:

- Configure an optimized flush mode, typically suppressing auto-flush on the session for read transactions.
- Propagate read-only status down to the JDBC connection/transaction when supported.
- Set session default read-only for newly loaded entities in compatible integrations/versions.
- Optimize dirty-checking work.

There is no uniform guarantee across all environments that this annotation **forbids** `entityManager.persist()`, `executeUpdate()`, or native SQL. Some databases/drivers enforce read-only transactions strictly; other environments treat it merely as a hint or behave differently. Check your actual configuration when designing data immutability policies.

### 17.1. Calling Write Methods from a Read Transaction

Example:

```java
@Transactional(readOnly = true)
public void dangerousMixedOperation(Long id) {
    Article article = em.find(Article.class, id);
    article.rename("Modified");
    // Do not expect the change to commit,
    // nor treat readOnly=true as a security barrier.
}
```

This is an inconsistent method contract: declaring read-only while mutating state. Depending on integration, SQL may skip auto-flushing or be rejected by the database on DML; yet an explicit SQL statement might still execute in permissive environments.

A clearer design is:

```java
@Transactional(readOnly = true)
public ArticleSummary viewArticle(Long id) {
    // Query read DTO.
}

@Transactional
public void renameArticle(Long id, String title) {
    Article article = em.find(Article.class, id);
    article.rename(title);
}
```

In Spring, watch out for proxy-based transactions and self-invocation: if a method in the same bean directly calls another `@Transactional` method on itself, the annotation on the callee may not be applied by the proxy as intended. Transaction boundaries must be organized at application service boundaries.

### 17.2. A Read-Only Transaction Is Not Authorization

Even if the database rejects an UPDATE inside a read-only transaction, that does not guarantee the client is authorized to read every row. Enforce authorization, tenant isolation, and proper data filtering. "Read-only" means not intending to write; it does not mean "allowed to read anything".

## 18. Read-Only Database: A Genuine Protection Level Separate from the ORM

If a service **must never be allowed to write** to the production database, turning on Hibernate read-only is insufficient. Examine database privileges:

```sql
-- General PostgreSQL example:
GRANT SELECT ON TABLE articles TO reporting_reader;
GRANT SELECT ON TABLE categories TO reporting_reader;
GRANT SELECT ON TABLE article_keywords TO reporting_reader;
```

A user granted only SELECT with no write privileges from other roles will have invalid DML rejected by the database. For the policy to truly hold, check inherited roles, schema privileges, views, stored procedures, owner privileges, and actual connection paths; a few GRANT lines do not automatically revoke previously granted rights.

In PostgreSQL, read-only transactions can be configured at database/session/transaction levels; driver and transaction manager must pass configurations accurately. Different databases have different semantics, especially when stored procedures or temporary objects participate. Never use a Hibernate annotation as proof of data-security compliance.

### 18.1. Does a Read Replica Make a Session Read-Only?

A read replica may only permit reads per database/cluster configuration. Yet that does not automatically make Hibernate entities read-only in memory. If the session is modifiable, Hibernate can still run dirty checking and **attempt** to issue an UPDATE, only for the database to return an error.

In addition, replicas can suffer replication lag; read values may be older than the primary. Read/write routing policies and consistency requirements must be designed at the application/storage layers, not merely by toggling `setReadOnly()`.

## 19. Read-Only Does Not Eliminate the Persistence Context's Role

Even when an Article is read-only:

```java
Article first = session.get(Article.class, 10L);
session.setReadOnly(first, true);
Article second = session.get(Article.class, 10L);

System.out.println(first == second); // true
```

Hibernate still retains the managed reference in the PC. That entails:

- The identity map can still consume memory.
- The entity graph can hold lazy proxies and persistent collections.
- Associations accessed later can still trigger extra SQL SELECTs.
- Other entities in the PC continue to be dirty-checked if modifiable.
- `clear()` or `detach()` remain separate operations to stop managing state.

Read-only can reduce snapshot/dirty-checking overhead, yet does not eliminate the cost of entity materialization, JDBC result sets, identity maps, collection wrappers, or JSON serialization.

### 19.1. Do Not Confuse Read-Only with Detach

| Property | Managed Read-Only | Detached |
|---|---|---|
| Present in PC | Yes | No |
| Hibernate manages identity | Yes | Not in old PC |
| Scalar change auto-creates UPDATE | No per read-only semantics | Not via old PC |
| Lazy loading while Session open | Can execute | Uninitialized associations can fail |
| Collection/cascade | Can still be processed by ORM | Does not auto-flush via old PC |
| Return to modifiable/managed mode | `setReadOnly(false)` when mapping allows | `merge()` or load fresh entity |
| Purpose | Keep entity in PC while reducing write tracking | End object management |

To free state from the PC in a large import, `setReadOnly(true)` does not replace `clear()`. If you only want a query building a DTO for an API response, neither operation may be needed.

### 19.2. `StatelessSession` Is Also Not a "Read-Only Session"

Hibernate has `StatelessSession` for certain bulk data workloads; it does not use a persistence context/dirty checking like a stateful Session. Insert/update/delete operations carry more explicit semantics, and many ORM capabilities like cascades/lifecycle events differ depending on version.

Do not pick `StatelessSession` merely because the name sounds read-only-friendly. It changes the application's operational and consistency model, rather than just flipping an optimization flag on a normal Session.

## 20. Read-Only in a Transaction with Multiple Different Entities

Suppose an application reads an article merely for reference, while updating statistics on another entity:

```java
@Transactional
public void recordArticleView(Long articleId) {
    Session session = em.unwrap(Session.class);

    Article article = em.find(Article.class, articleId);
    if (article == null) {
        throw new IllegalArgumentException("Article not found");
    }

    session.setReadOnly(article, true);

    ArticleViewCounter counter = em.find(
            ArticleViewCounter.class, articleId);
    counter.increment();
}
```

The snippet assumes an `ArticleViewCounter` entity with a matching key and `increment()` method, used to illustrate state boundaries. In this transaction:

- Article stays managed, yet Article's scalar changes are excluded from dirty checking.
- Counter stays managed and modifiable, so incrementing the count can generate an UPDATE.
- Commit can still issue write SQL (counter), even though a specific entity is read-only.

If the use case goal is **the whole transaction performs zero writes**, do not mix view counting into the same read transaction. Record metrics via a separate event or command, depending on consistency needs.

### 20.1. Entity-Level Read-Only Does Not Propagate Automatically to Other Entities

`Article` being read-only does not mean:

```text
Article [read-only]
   ├── Category [auto read-only?]     → Not guaranteed
   ├── Comments [auto read-only?]     → Not guaranteed
   └── ViewCounter [auto read-only?]  → No
```

When Hibernate loads a related entity, its read-only status depends on mapping/loading and the default/query flags active at load time, rather than being inferred solely from the parent's flag. Use `@Immutable` on genuinely fixed reference data or query DTOs when wanting to prevent accidental edits to the object graph.

## 21. Collection Behavior with `@ElementCollection`, `@OneToMany`, and `@ManyToMany`

An overview table clarifies the difference between "not dirty-checking scalars" and "not operating on relationships":

| `Article` Mapping | Java Example | What Can Happen at Flush When Article Is Read-Only |
|---|---|---|
| Basic field `title` | `rename("B")` | Title edit excluded from Article's dirty checking |
| `@ManyToOne Category` | `changeCategory(other)` | No Article FK UPDATE from single-ended association change |
| `@ElementCollection Set<String>` | `addKeyword("JPA")` | Can INSERT into the collection table |
| `@OneToMany Comment` | `comments.add(new Comment(...))` | Can cascade persist/update relationship when owning side is set |
| `@ManyToMany Tag` | `tags.add(tag)` | Can INSERT join-table row when owning-side collection changes |
| Managed mutable Comment | `comment.editBody("...")` | Comment can UPDATE even though Article is read-only |

With `@OneToMany(mappedBy=...)`, mind the owning side: changing only the inverse collection without updating the child's FK may fail to persist the relationship in the database. With `@ManyToMany`, mutate the owning side of the join table; `CascadeType.REMOVE` toward a shared Tag entity is usually inappropriate.

**Technical conclusion from the table:** a read-only entity is not a "no-UPDATE zone" for every table the entity relates to.

## 22. Untracked Changes Can Cause In-Memory Discrepancies

This is a subtle failure mode when applications assume read-only means immutable objects.

```text
T0: Database Article #10 has title="A"
T1: Session loads Article and calls setReadOnly(true)
T2: A business method accidentally calls rename("B")
T3: Another method reads article.getTitle() → sees "B"
T4: Transaction commits; database still has "A"
T5: Another request loads Article → receives "A"
```

If the method at T3 uses `title` to build an email, audit event, or cache entry, it can emit data **that was never saved**. Therefore, consider two layers of protection:

1. **No need for update SQL:** Hibernate's read-only flag can be helpful.
2. **Preventing code from mutating objects:** design immutable/encapsulated class APIs, return DTOs/value objects from read-only use cases, or avoid passing mutable entity references to presentation layers.

A DTO record:

```java
public record ArticlePreview(Long id, String title) {}
```

has no setter for `title`; its fields are `final`. It is not a managed entity, so Hibernate dirty-checking logic does not govern it. Still, a record can hold references to mutable objects, so record immutability is shallow; value objects inside DTOs should also be designed appropriately.

### 22.1. Using a Read Model Instead of Read-Only Entities in APIs

```java
@Transactional(readOnly = true)
public ArticlePreview findPreview(Long id) {
    return em.createQuery(
            "select new com.example.blog.read.ArticlePreview(" +
            "  a.id, a.title" +
            ") from Article a where a.id = :id",
            ArticlePreview.class)
            .setParameter("id", id)
            .getResultStream()
            .findFirst()
            .orElseThrow(() ->
                    new IllegalArgumentException("Article not found"));
}
```

With this DTO projection, the UI layer holds neither managed nor detached Articles. It receives only the selected data. If an endpoint needs to read a large list, add filtering, sorting, and pagination to avoid fetching all rows.

## 23. Read-Only and Second-Level Cache

Hibernate can have a `SessionFactory`-scoped second-level cache. A read-only flag on an entity in a Session is not a command to clear or configure a second-level cache region.

- `session.setReadOnly(article, true)` alters state management of that instance in the current PC.
- `session.clear()` drops managed entries of the first-level cache without automatically evicting all second-level cache entries.
- An `@Immutable` entity can suit a read-only cache concurrency strategy **if data truly does not change through un-invalidated paths**.
- Another application/admin updating the table can cause the cache to keep returning stale values without an invalidation/expiry strategy.

Do not treat a "read-only" second-level cache as a database security boundary. If reference data is updated via migrations or jobs, implement an eviction/invalidation process matching your Hibernate cache provider and deployment topology.

### 23.1. Reading from Cache Does Not Mean Latest

After another transaction modifies the database, an entity currently in the PC can still hold old state until refreshed/cleared/loaded in a new session depending on isolation. Adding a second-level cache adds another layer to manage. The read-only flag does not determine isolation level or cross-session consistency.

## 24. Avoid Using the Read-Only Flag to "Optimize" When Later Updates Are Needed

Suppose a service executes:

```java
Article article = session.get(Article.class, id);
session.setReadOnly(article, true);

// Read properties to compute...

article.rename("New name from computation");
tx.commit();
```

If the ultimate goal is updating `title`, enabling read-only right before calling `rename()` violates the contract. Speeding up dirty checking is not worth sacrificing correctness.

A clearer path:

```java
@Transactional
public void renameArticle(Long id, String newTitle) {
    Article article = em.find(Article.class, id);
    if (article == null) {
        throw new IllegalArgumentException("Not found");
    }

    article.rename(newTitle);
    // Managed mutable → updates when needed, @Version if mapped.
}
```

If a task needs lengthy computation over read data before writing back later, you can:

1. Query a DTO snapshot in a read transaction.
2. Run the computation outside the transaction if possible.
3. Open a write transaction, load the managed entity, and verify expected version/state.
4. Apply the command cleanly; handle optimistic lock conflicts.

This is a cleaner design than toggling read-only on and off repeatedly on the same managed instance that may have already drifted from the database.

## 25. An Efficient Batch Reading Workflow

For a batch of hundreds of thousands of articles, loading all entities into a single read-only session still consumes memory due to the identity map and application references.

A paginated read using a read-only query:

```java
public void exportArticleTitles(SessionFactory factory,
                                java.util.function.Consumer<String> output) {
    final int pageSize = 500;
    long cursor = 0L;

    try (Session session = factory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            while (true) {
                List<Article> batch = session.createQuery(
                        "select a from Article a " +
                        "where a.id > :cursor " +
                        "order by a.id",
                        Article.class)
                        .setParameter("cursor", cursor)
                        .setReadOnly(true)
                        .setMaxResults(pageSize)
                        .getResultList();

                if (batch.isEmpty()) {
                    break;
                }

                for (Article article : batch) {
                    output.accept(article.getTitle());
                    cursor = article.getId();
                }

                session.clear(); // Free managed state between pages.
            }
            tx.commit();
        } catch (RuntimeException | Error error) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
            }
            throw error;
        }
    }
}
```

The example assumes `Article.id` is a positive Long with matching ascending order and that `output` performs no unintended writes. This is a **read-only use case** design; if `output` writes to files/network, examine errors/rollbacks and resource lifecycles. A transaction spanning millions of rows can tie up database resources, so real exports may require per-page transactions, appropriate snapshot isolation, or streaming cursors.

Notes:

- `setReadOnly(true)` reduces certain state-tracking overhead.
- `session.clear()` releases managed entries after use; it does **not** roll back SQL or close the session.
- Cursor `id > :cursor` bounds the page; a PK index supports this efficiently.
- If only titles are needed, using DTO/scalar projections instead of entities avoids state management from the outset.
- If rows change concurrently during export, keyset pagination does not automatically create a single consistent snapshot for the whole export.

A leaner option to avoid entities:

```java
List<String> titles = session.createQuery(
        "select a.title from Article a " +
        "where a.id > :cursor order by a.id",
        String.class)
        .setParameter("cursor", cursor)
        .setMaxResults(500)
        .getResultList();
```

If continued pagination is needed, the scalar query must also return ID to update the cursor, such as a record `ArticleCursorRow(Long id, String title)`. Selecting only `title` without ID leaves no way to know the next keyset position from the result.

## 26. Common Misconceptions

| Misconception or Symptom | Why It Is Incorrect | How to Handle |
|---|---|---|
| "Read-only entities cannot mutate Java fields" | Setters/methods still mutate in-memory state | Use DTOs/encapsulation if API must forbid mutation |
| "Marking Article read-only prevents writes in the whole transaction" | Other entities, collections, or explicit SQL can still write | Clarify scope; use transaction/DB policies when needed |
| "Collections of a read-only entity also won't change" | Collections have separate state tracking | Avoid mutation; use `@Immutable` collection when domain fits |
| "`@Immutable` collection silently ignores edits" | Hibernate can throw an exception on mutating persistent immutable collections | Treat it as an unmodifiable contract; handle errors properly |
| "`setDefaultReadOnly(true)` converts all existing managed entities" | Affects only future loads | Use `setReadOnly(entity, true)` on existing instances |
| "`Query.setReadOnly(true)` turns already-managed instances read-only" | Identity map returns existing instance and existing flag | Check instance state and manage scope |
| "Enable read-only → edit → disable read-only saves edits" | Edits made while read-only are not tracked as pending updates | Reload/refresh state, then edit after becoming modifiable |
| "`@Immutable` blocks all SQL updates" | Native/bulk DML or external actors can still modify DB | Enforce privileges/constraints in DB |
| "`@Column(updatable=false)` makes the entity immutable" | Affects only one column in normal UPDATEs | Use mapping matching desired protection level |
| "`FlushMode.MANUAL` is read-only" | Manual flush can still write mutable state | Distinguish dirty checking from flush scheduling |
| "`@Transactional(readOnly=true)` is a security mechanism" | Primarily an optimization hint depending on integration | Keep authorization and DB privileges separate |
| "If Article is read-only, Category is also read-only" | Related entities have their own management state | Check graph and individual mappings |
| "Read-only prevents `em.remove(article)`" | Remove is a lifecycle operation distinct from dirty checking | Enforce deletion rules in domain/DB |
| "Read-only stops PC from retaining objects" | Identity map still holds managed instances | Use projections or clear/detach where appropriate |
| "Read replicas always return the latest state" | Replication lag can occur | Pick proper consistency and read routing |
| "`@Version` never increments on a read-only entity" | Dirty collections can trigger version updates | Understand collection versioning and mappings |

## 27. Analyzing Four Real-World Scenarios

### Scenario A: View-Only List Screen

Requirement: display 50 titles and category names, with no update command.

**Usually suitable choice:** constructor projection into a record:

```java
public record ArticleSummary(
        Long id, String title, String categoryName) {}
```

```java
List<ArticleSummary> items = em.createQuery(
        "select new com.example.blog.read.ArticleSummary(" +
        "  a.id, a.title, c.name" +
        ") from Article a join a.category c " +
        "order by a.id",
        ArticleSummary.class)
        .setMaxResults(50)
        .getResultList();
```

No managed entities are needed just for display, so toggling read-only flags per row is unnecessary too.

### Scenario B: Report Processing Many Entities Needing Lazy Relationships

Requirement: compute a report from many entities, reading certain associations without editing entities.

**Potentially suitable choice:** read-only session/query combined with pagination, controlled join fetch, or batch fetching. This preserves lazy loading inside the session while avoiding unnecessary scalar dirty checking. Never use `EAGER` or fetch multiple large collections merely because the query is read-only.

### Scenario C: Lookup Table Updated Only by Migrations

Requirement: application queries CountryCode/CurrencyCode without allowing the domain to update them.

**Potentially suitable choice:** `@Immutable` on the entity paired with read-only database privileges when strict protection is required, plus cache invalidation if migrations modify data. The annotation does not replace database data policies.

### Scenario D: Command Reading Metadata While Writing a Primary Entity

Requirement: use Article as reference, while writing `ArticleViewCounter`.

**Choice:** mark Article read-only if the session holds significant read state, and keep Counter modifiable inside the write transaction. Do not declare the entire method read-only contrary to its purpose. If only a few Article scalars are needed, a projection query can be cleaner.

## 28. Choosing Based on Business Requirements

A practical decision process:

**Step 1 — Do you need managed entities or just display data?** If only a few columns are needed, use DTOs/projections. If traversing relationships/lifecycle in the PC is needed, consider read-only entities.

**Step 2 — What is the read-only scope?** One specific instance → `session.setReadOnly()`; one query → `query.setReadOnly()`; multiple loads in one session → `setDefaultReadOnly()`; entire entity type immutable regarding updates → `@Immutable`.

**Step 3 — Can any collection or cascade still write?** Inspect `@ElementCollection`, `@OneToMany`, `@ManyToMany`, owning sides, `orphanRemoval`, and `CascadeType.REMOVE`. Do not assume read-only blocks everything.

**Step 4 — Must the transaction emit strictly zero write SQL?** If so, separate read operations from writes, configure transaction/database roles/read replicas, and enforce checks appropriately. ORM read-only flags do not replace security policies.

**Step 5 — Might an entity transition from read to write in the same Session?** If yes, design clear transaction boundaries, avoid mutating during the read-only phase, and use a reliable baseline state before writing.

**Step 6 — Are caches or replicas involved?** Determine data freshness, isolation, and invalidation rather than relying on a read-only flag to read the latest data.

**Step 7 — Is there an actual performance gain?** Measure entity counts, snapshot/dirty-check overhead, memory, SQL, and latency. For large lists, projections and pagination usually matter far more than toggling read-only flags alone.

## 29. End-of-Lesson Mental Map

```text
               Use case only wants to READ data
                            │
               Are managed entities needed?
                   ┌────────┴────────┐
                   NO               YES
                   │                 │
                   ▼                 ▼
             DTO/projection     Read-only scope?
                                     │
                        ┌────────────┼───────────────┐
                        │            │               │
                    One entity    One query     Multiple loads
                        │            │               │
                        ▼            ▼               ▼
                setReadOnly()    Query.setReadOnly()  setDefaultReadOnly()
                        │            │               │
                        └────────────┴───────────────┘
                                     │
                                     ▼
                       Entity stays MANAGED in PC
                                     │
                           Which state changed?
                     ┌───────────────┴──────────────┐
                     │                              │
              Scalar / to-one                   Collection / cascade
                     │                              │
                     ▼                              ▼
              Skips dirty-check                 Can still issue
              for that state update             INSERT/DELETE/UPDATE
                     │                              │
                     └───────────────┬──────────────┘
                                     ▼
                        Want zero DB writes?
                                     │
                                     ▼
                    Transaction policy + DB privileges
                    + domain authorization/constraints

   @Immutable entity: mapping-level read-only
   @Immutable collection: forbids modifying collection via ORM
   FlushMode.MANUAL: controls flush timing, not a write lock
   detach/clear: ends management, unlike read-only
```

**Conclusion:** read-only mode in Hibernate is a **scoped change-management mechanism**, not absolute immutability of Java objects or the database. On a managed read-only entity, Hibernate primarily skips update tracking for scalar state and single-ended associations; persistent collections, cascades, related entities, removals, and explicit SQL can still perform writes. Choose the right scope among `setReadOnly()`, `setDefaultReadOnly()`, `Query.setReadOnly()`, or `@Immutable`; keep them distinct from flush modes, read-only transactions, and database privileges. When you only need presentation data, a DTO projection usually expresses read-only intent most clearly.
