# Polymorphic Associations with `@Any` and Referential Integrity Limits in Hibernate ORM

In a standard relational model, an entity attribute like `Comment.article` is mapped with `@ManyToOne`: the `article_id` column in `comments` references the primary key of **one specific target table**, `articles`.

However, some domains want a single record to point to **different entity types**. For instance, a comment might attach to an article (`Article`), a video (`Video`), or another kind of content. Those target entities may reside in completely separate tables and **not share a JPA entity inheritance hierarchy**.

Hibernate ORM provides the specialized `@Any` mapping for this scenario. Instead of storing a foreign key to a single table, the source record stores **two pieces of information**:

- **Discriminator**: a code indicating which entity type is referenced.
- **Identifier**: the primary key value of the row in that type's table.

For example:

| comment_id | body | target_type | target_id |
|---:|---|---|---:|
| 1 | Very helpful article | `ARTICLE` | 12 |
| 2 | Clear video | `VIDEO` | 12 |
| 3 | Needs more examples | `ARTICLE` | 18 |

The value `target_id = 12` can exist in both articles and videos; **only the pair `(target_type, target_id)` identifies the target object**.

This approach is flexible, yet comes with an important architectural trade-off: **a single `target_id` column cannot use a standard SQL foreign key to point alternately to multiple different tables based on `target_type`**. Hibernate can interpret the reference at the ORM layer, but the database cannot automatically guarantee the existence of every target the way a traditional single-target foreign key does.

This lesson presents the `@Any` mechanism, a complete example, referential integrity limits, query and data-lifecycle implications, and compares alternative modeling approaches.

## 1. From `@ManyToOne` to Polymorphic Associations

### 1.1. Standard Single-Target Association

When modeling a comment belonging to an article:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "article_id", nullable = false)
private Article article;
```

The database can enforce the link:

```sql
CREATE TABLE comments (
    id BIGINT PRIMARY KEY,
    article_id BIGINT NOT NULL,
    body VARCHAR(500) NOT NULL,

    CONSTRAINT fk_comment_article
        FOREIGN KEY (article_id)
        REFERENCES articles(id)
);
```

If the application writes `article_id = 999` without a matching article 999, the foreign key rejects the operation. If someone tries to delete a referenced article, the database can also block it or execute the configured `ON DELETE` policy.

In this case, the association has **one unambiguous target table**, so the FK constraint is explicitly defined.

### 1.2. The Polymorphic Requirement

Suppose a comment can belong to one of several content types:

```text
                      +------------------+
                      |      Comment     |
                      |------------------|
                      | id               |
                      | body             |
                      | target           |
                      +--------+---------+
                               |
                    target_type + target_id
                               |
                +--------------+--------------+
                |                             |
         ARTICLE, 12                    VIDEO, 12
                |                             |
                v                             v
       +----------------+             +----------------+
       |    articles    |             |     videos     |
       | id = 12        |             | id = 12        |
       +----------------+             +----------------+
```

Using a `Comment.target` property, the Java type of target can be an interface like `CommentTarget`; each concrete entity defines its own table, fields, and business logic.

Standard `@ManyToOne` cannot express "the FK points to `articles` or `videos` depending on another column's value." That is the scenario `@Any` solves at the **Hibernate mapping layer**.

### 1.3. "Polymorphism" Here Differs from JPA Inheritance Polymorphism

Two kinds of polymorphism must be distinguished:

1. **Polymorphism within an entity hierarchy (`@Inheritance`):** `Article` and `Video` inherit from a parent `Content` entity mapped in JPA using `SINGLE_TABLE`, `JOINED`, or `TABLE_PER_CLASS`.
2. **`@Any`:** target entities may **share no common parent entity**, share no tables, and are linked solely by discriminator plus primary key.

`@Any` does not create a JPA inheritance hierarchy and does not give target tables a shared identity space. It is a **"one of many types" polymorphic association**, not a subtype mapping of the source object.

## 2. Data Structure of an `@Any` Mapping

A single-valued `@Any` association is typically stored as two columns in the owning entity's table:

```text
comments
+----+------------------+-------------+-----------+
| id | body             | target_type | target_id |
+----+------------------+-------------+-----------+
|  1 | Comment A        | ARTICLE     |        12 |
|  2 | Comment B        | VIDEO       |        34 |
+----+------------------+-------------+-----------+
                         |             |
                         |             +-- Target identifier
                         |
                         +-- Code selecting target entity mapping
```

Hibernate needs to know:

- If `target_type = 'ARTICLE'`, which Java entity class corresponds to it?
- If `target_type = 'VIDEO'`, which Java entity class corresponds to it?
- What Java/JDBC key type does `target_id` use to look up the target row?
- When the application assigns a concrete entity to `Comment.target`, which discriminator and identifier must Hibernate write?

These details are declared using `@Any` and its companion annotations.

Unlike a traditional FK: **Hibernate knows how to locate the table via metadata; the database sees only ordinary column values**, unless the project adds dedicated enforcement mechanisms.

## 3. Hibernate 6 Example: A Comment on an Article or Video

The annotations in this section illustrate **Hibernate ORM 6.x mapping style**. `@Any` is a Hibernate-specific feature, not a Jakarta Persistence annotation. `@Any` APIs and mapping syntax differed in older Hibernate versions; consult documentation matching your exact version when upgrading.

### 3.1. Interface Representing Commentable Targets

```java
package com.example.content;

public interface CommentTarget {
    Long getId();
}
```

This interface is an **application-level Java contract**, not a JPA entity, and has no physical table of its own.

### 3.2. `Article` Entity

```java
package com.example.content;

import jakarta.persistence.*;

@Entity
@Table(name = "articles")
public class Article implements CommentTarget {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    protected Article() {
    }

    public Article(String title) {
        this.title = title;
    }

    @Override
    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

### 3.3. `Video` Entity

```java
package com.example.content;

import jakarta.persistence.*;

@Entity
@Table(name = "videos")
public class Video implements CommentTarget {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 250)
    private String playbackUrl;

    protected Video() {
    }

    public Video(String playbackUrl) {
        this.playbackUrl = playbackUrl;
    }

    @Override
    public Long getId() {
        return id;
    }

    public String getPlaybackUrl() {
        return playbackUrl;
    }
}
```

Both entities implement `CommentTarget`, yet **do not inherit from a common `@Entity`** and live in two independent tables.

### 3.4. `Comment` Entity Using `@Any`

```java
package com.example.content;

import jakarta.persistence.*;
import org.hibernate.annotations.Any;
import org.hibernate.annotations.AnyDiscriminator;
import org.hibernate.annotations.AnyDiscriminatorValue;
import org.hibernate.annotations.AnyKeyJavaClass;

@Entity
@Table(name = "comments")
public class Comment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 500)
    private String body;

    @Any(fetch = FetchType.LAZY)
    @AnyDiscriminator(DiscriminatorType.STRING)
    @AnyDiscriminatorValue(
        discriminator = "ARTICLE",
        entity = Article.class
    )
    @AnyDiscriminatorValue(
        discriminator = "VIDEO",
        entity = Video.class
    )
    @AnyKeyJavaClass(Long.class)
    @Column(name = "target_type", nullable = false, length = 16)
    @JoinColumn(name = "target_id", nullable = false)
    private CommentTarget target;

    protected Comment() {
    }

    public Comment(String body, CommentTarget target) {
        this.body = body;
        this.target = target;
    }

    public Long getId() {
        return id;
    }

    public String getBody() {
        return body;
    }

    public CommentTarget getTarget() {
        return target;
    }

    public void setTarget(CommentTarget target) {
        this.target = target;
    }
}
```

`jakarta.persistence.*` imports supply `DiscriminatorType`, `FetchType`, `Column`, and `JoinColumn`. The specialized `Any`, `AnyDiscriminator`, `AnyDiscriminatorValue`, and `AnyKeyJavaClass` annotations come from Hibernate.

### 3.5. Explaining Each Annotation

| Annotation | Role |
|---|---|
| `@Any` | Declares this as a Hibernate-specific polymorphic association |
| `@Any(fetch = LAZY)` | Requests lazy loading of the target entity when supported by runtime/configuration |
| `@AnyDiscriminator(DiscriminatorType.STRING)` | Specifies the stored discriminator type, here a string |
| `@AnyDiscriminatorValue(discriminator = "ARTICLE", entity = Article.class)` | Maps code `ARTICLE` to entity `Article` |
| `@AnyDiscriminatorValue(discriminator = "VIDEO", entity = Video.class)` | Maps code `VIDEO` to entity `Video` |
| `@AnyKeyJavaClass(Long.class)` | Declares the Java type of target identifiers |
| `@Column(name = "target_type")` | Physical column holding the discriminator |
| `@JoinColumn(name = "target_id")` | Physical column holding the target identifier |

When a `Comment` points to `Article(id = 12)`, Hibernate writes `target_type = 'ARTICLE'` and `target_id = 12`. If it points to `Video(id = 12)`, the target ID column is still 12 while the discriminator changes to `VIDEO`.

**Important limitation:** target types in an `@Any` must have identifier types compatible with the declared key mapping. For instance, if `Article.id` is `Long` while `Video.id` is `UUID`, you cannot simply share `@AnyKeyJavaClass(Long.class)` and expect Hibernate to handle both losslessly. Linking disparate key types requires redesigning the key contract or choosing another model.

### 3.6. Corresponding DDL

PostgreSQL example, independent of specific generator choices:

```sql
CREATE TABLE articles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE videos (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    playback_url VARCHAR(250) NOT NULL
);

CREATE TABLE comments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    body VARCHAR(500) NOT NULL,
    target_type VARCHAR(16) NOT NULL,
    target_id BIGINT NOT NULL,

    CONSTRAINT ck_comments_target_type
        CHECK (target_type IN ('ARTICLE', 'VIDEO'))
);

CREATE INDEX idx_comments_target
    ON comments(target_type, target_id);
```

Two easily missed points:

1. `comments` has an **index `(target_type, target_id)`** to serve queries fetching all comments for a target.
2. `comments` **has no SQL foreign key from `target_id` to both `articles` and `videos`**, because a standard SQL foreign key must reference one fixed target table.

The `CHECK` constraint only guarantees the discriminator belongs to the allowed set. It does not prove that `Article(12)` or `Video(12)` actually exists.

## 4. When Hibernate Reads and Writes an `@Any` Association

### 4.1. Writing Data

Suppose the application loads an existing article:

```java
Article article = em.find(Article.class, articleId);

if (article == null) {
    throw new IllegalArgumentException("Article not found");
}

Comment comment = new Comment(
    "Article has clear examples",
    article
);

em.persist(comment);
```

On flush, Hibernate inspects the target entity type (`Article`), its declared discriminator code, and the article's identifier to write `target_type` and `target_id`.

Illustrative SQL:

```sql
INSERT INTO comments (body, target_type, target_id)
VALUES ('Article has clear examples', 'ARTICLE', 12);
```

Hibernate does not turn `target_id` into a dynamic FK in the database. The relationship is only interpreted properly when Hibernate reads both columns together.

Also note: this runs within a **transaction managed by the caller or framework**, not as a standalone `persist` call guaranteed to commit on its own.

### 4.2. Reading Data

When loading `Comment(id = 1)`, Hibernate reads `target_type` and `target_id`. For example:

```text
comments:
  id = 1
  target_type = 'ARTICLE'
  target_id = 12

Hibernate:
  'ARTICLE' -> Article.class
  12        -> Article primary key
       |
       v
  Comment.target -> Article(id = 12)
```

If the association is lazy and lazy-loading conditions are met, Hibernate might not fetch all `Article` columns immediately. When the application accesses `comment.getTarget()` or a target property, Hibernate may execute an extra query.

For example:

```java
Comment comment = em.find(Comment.class, commentId);

CommentTarget target = comment.getTarget();

if (target instanceof Article article) {
    System.out.println(article.getTitle());
} else if (target instanceof Video video) {
    System.out.println(video.getPlaybackUrl());
}
```

The code shows branching by actual target type. In larger systems, delegate this dispatching to a suitable service/domain interface instead of scattering `instanceof` checks across controllers.

### 4.3. Changing the Target

If the application allows moving a comment from an article to a video:

```java
Comment comment = em.find(Comment.class, commentId);
Video video = em.find(Video.class, videoId);

if (video == null) {
    throw new IllegalArgumentException("Video not found");
}

comment.setTarget(video);
```

Within a valid transaction, on flush Hibernate can update both the discriminator and the ID:

```sql
UPDATE comments
SET target_type = 'VIDEO',
    target_id = :videoId
WHERE id = :commentId;
```

Both columns **must change consistently**. Manually updating only `target_id` in SQL while leaving `target_type` unchanged can silently re-point the link to a different object or a nonexistent one.

### 4.4. Unsaved Target

If you assign a brand-new `Article` with no ID yet to `Comment.target`, Hibernate needs to resolve the identifier and persistence ordering. Do not assume `@Any` automatically cascades persist to every new target type.

For example:

```java
Article article = new Article("New Article");
Comment comment = new Comment("Comment", article);

// Explicitly persist entities according to business lifecycle.
em.persist(article);
em.persist(comment);
```

This makes the intent clear: create `Article` before `Comment` needs its ID. If using a generator that executes `INSERT` immediately to obtain the ID (`IDENTITY`), exact SQL timing depends on Hibernate and the transaction.

Typically, targets like `Article` or `Video` have lifecycles independent of comments, so **never enable cascade `REMOVE` from `Comment` to `target`**.

## 5. What Is Referential Integrity and Why Does `@Any` Weaken It?

In relational databases, **referential integrity** means a referencing key cannot point to a nonexistent row according to declared constraint policies.

With `@ManyToOne` to a single table:

```sql
FOREIGN KEY (article_id)
REFERENCES articles(id)
```

the database enforces existence on insert/update and governs target row deletion.

With `@Any`:

```text
comments.target_type = ARTICLE -> articles(id)
comments.target_type = VIDEO   -> videos(id)

Yet there is only one comments.target_id column.
```

A standard SQL foreign key has no syntax like:

```sql
-- PSEUDO-SYNTAX, NOT VALID SQL:
FOREIGN KEY (target_id)
REFERENCES CASE target_type
    WHEN 'ARTICLE' THEN articles(id)
    WHEN 'VIDEO' THEN videos(id)
END;
```

Because an FK must reference **one fixed target relation**, the schema cannot declare **a single multi-table FK** conditional on the discriminator column in that straightforward way.

Consequence: the database will accept data like:

```sql
INSERT INTO comments (body, target_type, target_id)
VALUES ('Orphan comment', 'ARTICLE', 999999);
```

Even when `articles` has no ID `999999`, `CHECK(target_type IN (...))` passes, the data type is valid, and no FK to `articles` exists to reject it.

**Hibernate knows how to resolve the object, yet cannot generate physical foreign-key constraints protecting all targets.**

### 5.1. What Can the Database Still Guarantee?

Even without a standard multi-table FK, the schema can still enforce several properties:

- `NOT NULL`: both discriminator and ID must have values.
- `CHECK (target_type IN (...))`: discriminator belongs to the supported list.
- SQL type of `target_id`: e.g. `BIGINT`, not arbitrary strings.
- Index `(target_type, target_id)`: faster lookups, though an index **does not verify target existence**.
- `UNIQUE`: if business rules limit links per target, accounting for uniqueness scope and null semantics.

These are all useful constraints. However, **none of them verifies that the target ID currently exists in the right table**.

### 5.2. Overlapping IDs Across Tables Are Normal

Suppose:

```text
Article(id=12) is article "Hibernate 6"
Video(id=12)   is video "Intro to ORM"
```

Then:

```text
('ARTICLE', 12) != ('VIDEO', 12)
```

If a query or cache keys only by `target_id` without the discriminator, two objects get mixed up. Wrong example:

```java
Map<Long, List<Comment>> commentsByTargetId;
```

This map cannot distinguish `Article(12)` from `Video(12)`. A complete logical key must include **type and ID**, plus tenant or other scope if part of application identity:

```java
public record TargetKey(String type, Long id) {
}
```

In a multi-tenant system, you may need a key containing `tenantId`, `type`, and `id` per business design.

## 6. The Biggest Hazard: Orphan References When Deleting Targets

An entity can legitimately exist when a Comment is created, yet be deleted later.

Suppose:

```text
articles:
  id = 12, title = "Hibernate ORM"

comments:
  id = 1, target_type = ARTICLE, target_id = 12
```

Later comes:

```sql
DELETE FROM articles WHERE id = 12;
```

Without additional protection, the database leaves behind:

```text
comments:
  id = 1, target_type = ARTICLE, target_id = 12

articles:
  [row 12 no longer exists]
```

The Comment now holds a **dangling reference**. Hibernate may fail when resolving the target—for example throwing an entity-not-found exception; exact exception type and timing depend on loading path, lazy proxies, and Hibernate version.

### 6.1. Do Not Rely on Lazy Proxies to Prove Existence

For lazy associations, Hibernate sometimes only needs the discriminator and ID to create a reference. A non-`null` reference **does not prove** the target row still exists. Accessing an actual target property triggers the query and exposes the failure.

Therefore, do not write:

```java
if (comment.getTarget() != null) {
    // Insufficient basis to conclude the target actually exists.
}
```

to guard sensitive business operations. When verification is needed, check existence against the right entity type while accounting for transactions and concurrency.

### 6.2. Policies When Deleting a Target

Applications using `@Any` must clearly define what happens to links when a target is deleted:

| Policy | Meaning | What Must Be Implemented |
|---|---|---|
| **RESTRICT** | Forbid deleting target if comments exist | Reference check, concurrency protection, potentially triggers/extra constraints |
| **Application-level CASCADE** | Delete comments alongside target | Service or job deletes related comments matching both type and ID |
| **SOFT DELETE** | Target row stays, marked deleted | Every query and access check respects soft-delete state |
| **RETAIN AS HISTORY** | Keep comment even if target disappears | Design clear snapshot data and UX when original content is gone |
| **SET NULL / UNLINK** | Comment loses its target | Only if mapping allows nullable association; both columns must stay consistent |

No choice is universally right. For public comments, cascade delete may fit; for audit records, keeping independent snapshots may be necessary. **What matters is enforcing the policy across all deletion paths**, including admin scripts, batch jobs, and other services.

### 6.3. Deleting by Type + ID Pair

If deleting comments before deleting an Article, SQL must filter on both columns:

```sql
DELETE FROM comments
WHERE target_type = 'ARTICLE'
  AND target_id = :articleId;
```

Omitting `target_type` can accidentally delete comments belonging to a `Video` with the same ID.

Only afterward delete the Article:

```sql
DELETE FROM articles
WHERE id = :articleId;
```

Both steps should run in an appropriate transaction. Yet **transactions alone do not eliminate all race conditions** when other writers can insert Comments concurrently. Concurrency is covered next.

## 7. Limits of Application-Layer Checks and Concurrent Writes

A service may check that `Article` exists before creating a Comment:

```java
Article article = em.find(Article.class, articleId);
if (article == null) {
    throw new IllegalArgumentException("Article not found");
}

em.persist(new Comment("New content", article));
```

This is good business validation, yet **it is not equivalent to a database FK constraint**.

Consider two transactions:

```text
Transaction T1: create Comment       Transaction T2: delete Article
-------------------------------      --------------------------------
SELECT article 12 -> exists
                                     DELETE article 12
                                     COMMIT
INSERT comment(target=ARTICLE,12)
COMMIT
-------------------------------      --------------------------------
Result: comment points to a deleted article.
```

Depending on isolation level, locking schedules, operation order, and persistence mechanics, systems can hit similar anomalies. Simply placing the check and insert in one transaction does not prevent **other transactions** from deleting the target.

### 7.1. Mitigations to Reduce or Eliminate the Risk

- Define **one service layer owning the lifecycle** of creating/deleting targets and links.
- Use **locking** with a consistent lock protocol across all create/delete paths if database and requirements allow.
- Consider **database triggers** for known target types, covering both link insert/update and target delete, while analyzing isolation/concurrency to avoid races.
- Use a **shared root/registry table** with real FKs if DB-level referential integrity is mandatory.
- In distributed systems, use events/outbox and reconciliation if eventual consistency is acceptable, recognizing this **is not synchronous referential integrity**.
- Run periodic orphan-detection jobs to catch violations from legacy data or out-of-band writes.

**Note:** "adding a trigger that checks if the target exists" is not always enough. If the trigger only checks existence without coordinating locks with delete transactions, races can still occur. Achieving FK-grade guarantees requires protecting all write and delete paths on the actual DB.

## 8. Finding and Handling Orphan References

Without hard FKs, projects should proactively monitor links whose targets no longer exist.

PostgreSQL SQL example to find comments with valid discriminators pointing to missing targets:

```sql
SELECT c.id, c.target_type, c.target_id
FROM comments c
LEFT JOIN articles a
       ON c.target_type = 'ARTICLE'
      AND c.target_id = a.id
LEFT JOIN videos v
       ON c.target_type = 'VIDEO'
      AND c.target_id = v.id
WHERE
    (c.target_type = 'ARTICLE' AND a.id IS NULL)
    OR
    (c.target_type = 'VIDEO' AND v.id IS NULL);
```

This query assumes discriminators are limited to `ARTICLE` and `VIDEO`. If the database allows unknown discriminators, also check for invalid types:

```sql
SELECT id, target_type, target_id
FROM comments
WHERE target_type NOT IN ('ARTICLE', 'VIDEO');
```

If `target_type` is nullable, `NOT IN` does not catch `NULL` automatically; for mandatory columns, enforce `NOT NULL`.

### 8.1. Handling Orphans According to Business Rules

Do not blindly delete every orphan if comments hold legal, audit, or historical value. Options include:

- Deleting orphans under an explicit retention policy.
- Flagging broken records and excluding them from standard views.
- Storing target snapshots at creation time if historical viewing is required.
- Restoring the target if deleted by mistake and recoverable.
- Logging the root cause (migration, batch delete, bug, discriminator change).

Detection jobs only reveal broken data at run time; they do not replace concurrency safeguards at write time.

## 9. `@Any` and HQL/JPQL Query Limitations

A normal `@ManyToOne` maps to **one concrete entity type**. Hibernate knows the target table and FK join conditions at query compile time:

```java
select c
from CommentToArticle c
join c.article a
where a.title like :pattern
```

With `@Any`, the target table is known only from `target_type` on **each row**. Consequently, **do not expect all path-join and fetch-join syntax from standard JPA associations to work identically**.

Non-portable / structurally flawed conceptual example:

```sql
-- Structurally invalid SQL idea:
JOIN c.target t
-- "t" would sometimes be articles, sometimes videos;
-- a standard SQL JOIN must know its table at compile time.
```

HQL capabilities for `@Any` vary across Hibernate versions; Hibernate restricts polymorphic association paths lacking a unified target entity type. **Do not design complex queries assuming `JOIN FETCH c.target` is always supported.**

### 9.1. Querying by the Two Physical Columns

To fetch comments for `Article(12)`, simply filter by discriminator and ID. Native SQL example:

```sql
SELECT c.id, c.body, c.target_type, c.target_id
FROM comments c
WHERE c.target_type = 'ARTICLE'
  AND c.target_id = :articleId
ORDER BY c.id;
```

When displaying comments alongside details of a known target type, join that **specific** target table:

```sql
SELECT c.id, c.body, a.title
FROM comments c
JOIN articles a
  ON c.target_type = 'ARTICLE'
 AND c.target_id = a.id
WHERE c.target_type = 'ARTICLE'
ORDER BY c.id;
```

The SQL above applies only to Article comments; it does not attempt to force `@Any` into a universal multi-table join.

### 9.2. When Multiple Target Types Are Needed in One Report

You can:

1. Query comments and `(target_type, target_id)` pairs first.
2. Group them by discriminator.
3. Batch-load each entity type by **set of IDs**.
4. Assemble DTOs keyed by `TargetKey(type, id)`.

Or use `UNION ALL` in dedicated reporting SQL:

```sql
SELECT c.id AS comment_id,
       c.body,
       'ARTICLE' AS target_type,
       a.id AS target_id,
       a.title AS target_label
FROM comments c
JOIN articles a
  ON c.target_type = 'ARTICLE'
 AND c.target_id = a.id

UNION ALL

SELECT c.id AS comment_id,
       c.body,
       'VIDEO' AS target_type,
       v.id AS target_id,
       v.playback_url AS target_label
FROM comments c
JOIN videos v
  ON c.target_type = 'VIDEO'
 AND c.target_id = v.id;
```

This is illustrative SQL for two specific target types; adapt real queries to your schema and display columns. **Every time a new target type is added**, related queries/reports must be updated; `@Any` does not eliminate that cost.

### 9.3. Never Use Client-Supplied Discriminators Directly to Build SQL

If an API accepts `targetType` from a request, parse it against a finite allowed set, validate authorization, and map via server configuration. Never concatenate user-provided strings into SQL/HQL table names.

Instead of:

```java
String sql = "SELECT * FROM " + requestType + " WHERE id = ?";
```

use an application-defined enum/registry, known queries, and properly bound parameters. This prevents SQL injection and keeps clients from arbitrarily choosing entity classes or SQL tables.

## 10. Lazy Loading and N+1 Risks

With the mapping:

```java
@Any(fetch = FetchType.LAZY)
private CommentTarget target;
```

Hibernate already holds the discriminator and target ID, so in some configurations it can defer loading the target entity. However, actual laziness depends on version, proxy/bytecode enhancement, fetch plans, and whether the target is already in the persistence context or cache.

Example querying 100 comments:

```java
List<Comment> comments = em.createQuery(
    "select c from Comment c order by c.id",
    Comment.class
).getResultList();

for (Comment comment : comments) {
    System.out.println(comment.getTarget());
}
```

If `toString()` on the target touches unloaded fields, Hibernate may execute separate queries to resolve multiple targets, causing an **N+1 pattern**:

```text
1 SELECT loading 100 comments
+
n SELECT(s) loading respective targets
-----------------------------
Potentially many database round-trips
```

Do not assume Hibernate can use **one single multi-table fetch join** to load all target types at once. Optimized queries often group by target type, batch-load, or use dedicated reporting SQL.

### 10.1. Options When Use Cases Only Need Metadata

If a screen only needs comments and a target-type badge, a DTO with `target_type`/`target_id` is often enough. There is no reason to load full `Article`/`Video` rows when the list does not display them.

When each comment needs a target title, consider:

- Loading per target type using `IN (...)` to reduce query count.
- Reading display info from a snapshot stored on the comment if synchronization rules allow.
- Using `UNION ALL` native reporting SQL when target types are few and schemas stable.
- Paginating comments before resolving targets for the current page.

### 10.2. Do Not Use `EAGER` to Mask Issues

Setting `fetch = EAGER` does not fix FK limitations and can force Hibernate to load unnecessary targets. Eager also does not guarantee all data is fetched in one SQL query.

Optimization comes from choosing a **fetch plan tailored to each screen**, not forcing the ORM to load every polymorphic link all the time.

### 10.3. Session and Proxies

If you return `Comment` outside a Session and access an uninitialized lazy target, you can hit `LazyInitializationException` or entity-resolution errors if the target was deleted.

For APIs, build DTOs inside the transaction and avoid letting serializers traverse `getTarget()` uncontrollably.

## 11. `@Any` Does Not Automatically Provide Bidirectional Associations

When `Comment` has:

```java
@Any
private CommentTarget target;
```

you cannot automatically assume `Article` can declare a standard collection:

```java
@OneToMany(mappedBy = "target")
private List<Comment> comments;
```

the way it would with a regular `@ManyToOne`. The reason is that `target` is not a single FK to `articles`, but a link interpreted via **discriminator + ID** that can point to many other tables.

If business logic needs `article.getComments()`, consider:

- An explicit repository method: `findCommentsForArticle(articleId)`.
- A supplementary Hibernate-specific filtered/discriminator mapping only if carefully designed and verified.
- An alternative DB model with real FKs or inheritance.
- Dedicated DTOs/queries for the use case rather than forcing bidirectional navigation.

Trying to build full bidirectional associations from every concrete target tends to make mappings complex and SQL/lifecycle behavior harder to control than the convenience is worth.

## 12. `@Any` vs. `@ManyToAny`

Hibernate has a related concept: **`@ManyToAny`**, used for a collection holding entities of different types.

Conceptual example:

```text
ArticleBundle
    |
    +--> items:
           - Article(12)
           - Video(34)
           - Article(18)
```

For such a collection, Hibernate typically needs a **join table** storing owner ID, discriminator, and target ID, along with the corresponding `@ManyToAny` mapping annotations.

Distinction:

| Criterion | `@Any` | `@ManyToAny` |
|---|---|---|
| Targets per field | One polymorphic object | A collection of multiple polymorphic objects |
| Reference storage | Usually two columns on the source entity table | Usually a join table for elements |
| Can point to multiple entity types | Yes | Yes |
| Multi-table FK limitation | Still applies | Still applies on target links |
| Typical use case | Comment pointing to Article or Video | A bundle containing mixed content entity types |

Switching from `@Any` to `@ManyToAny` **does not automatically solve referential integrity**; it only changes cardinality and link storage structure.

## 13. Adding New Entity Types or Changing Discriminators

Suppose initially only `ARTICLE` and `VIDEO` are supported, and later you want to add `PODCAST`.

Required changes may include:

1. Creating the `Podcast` entity and `podcasts` table.
2. Adding `@AnyDiscriminatorValue(discriminator = "PODCAST", entity = Podcast.class)`.
3. Updating `CHECK(target_type IN (...))` in a migration if present.
4. Adding create/delete logic, access-control checks, lookups, and lifecycle policies.
5. Updating reporting queries, analytics, and orphan scans.
6. Ensuring `Podcast`'s primary key type is compatible with `@AnyKeyJavaClass`.
7. Ensuring older deployments cannot choke on rows written with the new discriminator by newer deployments.

### 13.1. Discriminators Are Long-Term Storage Contracts

Do not arbitrarily rename `ARTICLE` to `POST` in annotations without migrating historical rows. If existing rows store:

```text
target_type = ARTICLE
target_id   = 12
```

while the new mapping only recognizes `POST`, Hibernate will fail to resolve old discriminators. A data migration or controlled compatibility phase is required.

**Discriminator codes should be stable** and must not depend on Java class names or package names that may change during refactoring. Schema-managed explicit codes are far more durable than class-name-derived defaults.

### 13.2. Rolling Deployments

When two application versions run concurrently, a newer version might write a target type the older version does not recognize. Rollout sequencing must consider:

- Deploying code capable of reading new values before starting to write them.
- Updating database constraints and data at the right stage.
- Checking workers, consumers, and batch jobs sharing the table.
- Having a data-compatible rollback plan, not just a Java code rollback.

With `@Any`, discriminators are part of the **storage protocol across application versions**.

## 14. Security and Tenant Boundaries

A `(type, id)` link is technical metadata and carries no built-in access-control information. If a request lets clients pass `targetType = 'ARTICLE'` and `targetId = 12`, the application must also verify:

- Does the user have permission to read or comment on that target?
- Is the target public, locked, or soft-deleted?
- Does the target belong to the same tenant, organization, or workspace as the Comment?
- Are comments permitted on all target types supported by the discriminator?
- Do all target types share the same retention and security rules?

For instance, in a multi-tenant system, `Article(12)` may exist in tenant A and `Article(12)` in tenant B. If IDs are tenant-scoped or queries do not filter by tenant, `('ARTICLE', 12)` may **not uniquely identify** the target system-wide.

You may need a key model like:

```text
(tenant_id, target_type, target_id)
```

along with consistent query/authorization rules. However, merely adding `tenant_id` to `comments` **still does not create a multi-table FK**. Cross-tenant integrity must be enforced at the right layer or via a schema redesign providing real common FKs.

### Avoid Mapping Arbitrary Classes from Input

Never feed a client-supplied Java class name into reflection to choose an entity type. Discriminators should come from a server-side allowlist, such as an enum or registry mapping controlled API values to supported target types.

This prevents confusing "a content-type selector code" with "arbitrary client invocation of Java classes or SQL tables."

## 15. Cascade Policies and Target Lifecycles

Do not confuse "a comment references content" with "a comment owns content."

Deleting a `Comment` should generally **not** delete the referenced `Article` or `Video`. Conversely, when a target is deleted, the application needs a policy for associated comments.

For `@Any`, cascade support and lifecycle behavior depend on annotations, mappings, and Hibernate version. Yet even where cascade APIs exist, **ORM configuration cannot fully compensate for missing database referential integrity** when data is modified by external processes or direct SQL.

A business design is usually clearer when:

- The comment-creation service accepts a target that **exists and permits comments**.
- The target-deletion service handles deleting/retaining/hiding related comments.
- Batch/admin migration paths follow the same policy.
- Orphan detection and remediation exist for incidents or legacy data.

### Soft Delete

If an Article only updates `deleted_at` rather than being physically deleted, the `(type, id)` pair still points to an existing row. At the business layer, however, the target may no longer be valid to display or comment on.

This highlights that **referential integrity** and **business validity** are two separate checks. Even a real FK cannot automatically verify that a target isn't locked, hidden, or unauthorized for the user.

## 16. Alternatives to `@Any`

`@Any` is flexible, yet usually involves trade-offs. Before adopting it, compare against relational models capable of real FKs.

### 16.1. Common Superclass Entity with `@Inheritance`

If `Article` and `Video` belong to a shared domain concept modeled as `Content`, you can use **JPA inheritance**.

For example:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "contents")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Content {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    protected Content() {
    }

    public Long getId() {
        return id;
    }
}
```

Subtypes:

```java
@Entity
@Table(name = "articles")
public class Article extends Content {
    private String title;
}

@Entity
@Table(name = "videos")
public class Video extends Content {
    private String playbackUrl;
}
```

Comment:

```java
@Entity
@Table(name = "comments")
public class Comment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "content_id", nullable = false)
    private Content target;
}
```

With the `JOINED` strategy, targets in the hierarchy share a base row in `contents`, and `comments.content_id` can be a **real foreign key to `contents(id)`**.

Advantages:

- The association becomes a standard `@ManyToOne`.
- The database enforces the FK from Comment to the base `Content` row.
- HQL/JPQL polymorphism is generally more natural.
- Content types share a common identity and work with standard ORM mechanisms.

Trade-offs:

- Requires designing a shared entity inheritance hierarchy.
- `JOINED` can introduce extra joins when fetching subtypes.
- Radically different target types may fit poorly in one hierarchy.

Note: `TABLE_PER_CLASS` still scatters subtype rows across multiple tables and does not provide the same "single physical base table" FK benefit that `JOINED` or `SINGLE_TABLE` does. Choose the inheritance strategy deliberately.

### 16.2. Multiple Nullable Foreign Keys

If the target set is small and stable, put explicit real FKs on `Comment`:

```sql
CREATE TABLE comments (
    id BIGINT PRIMARY KEY,
    body VARCHAR(500) NOT NULL,

    article_id BIGINT NULL REFERENCES articles(id),
    video_id BIGINT NULL REFERENCES videos(id),

    CONSTRAINT ck_comment_exactly_one_target CHECK (
        (CASE WHEN article_id IS NOT NULL THEN 1 ELSE 0 END)
      + (CASE WHEN video_id IS NOT NULL THEN 1 ELSE 0 END)
      = 1
    )
);
```

The entity can declare two standard associations:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "article_id")
private Article article;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "video_id")
private Video video;
```

Advantages: the DB checks target existence via real FKs and enforces "exactly one target" via a check constraint. Drawbacks: schema and code must add a column/association per new type, and unused columns remain `NULL`.

This is often the best choice when there are only two or three target types and **DB-level referential integrity is mandatory**.

### 16.3. Shared Root/Registry Table

Another approach creates a `targets` or `content_registry` table holding **a global ID and type** for every target:

```text
content_registry
+----+----------+
| id | kind     |
+----+----------+
| 12 | ARTICLE  |
| 13 | VIDEO    |
+----+----------+
   ^
   |
comments.target_registry_id -> FK content_registry(id)
```

Then `Comment` points to **one shared table**, enabling a real FK from comments.

Watch out: an FK from `Comment` to the registry only guarantees **the registry row exists**. It does not automatically prove the concrete `Article` or `Video` row also exists unless the registry and concrete tables are properly constrained and synchronized. Full integrity requires coordinating concrete rows properly, e.g. via `JOINED` inheritance or suitable constraints/transactions.

### 16.4. Separate Join Tables per Target Type

For example, creating `article_comments` and `video_comments`, each with FKs to its target type and Comment:

```text
article_comments(comment_id FK, article_id FK)
video_comments(comment_id FK, video_id FK)
```

Advantage: every link path has an explicit FK. Drawback: more tables, complex union queries, and needing rules to guarantee a Comment belongs to only one target across multiple join tables.

### 16.5. Storing `targetType` and `targetId` as Plain Fields

Instead of `@Any`, define:

```java
@Column(name = "target_type", nullable = false)
private String targetType;

@Column(name = "target_id", nullable = false)
private Long targetId;
```

Repositories/services resolve targets explicitly by type and ID. This has the same **DB referential integrity limitations** as `@Any`, yet makes application control over resolution, caching, and transactions transparent.

It fits when targets reside in **another service**, cannot be managed inside the same Hibernate Session, or when the app only stores logical references and rarely navigates objects.

**Do not choose `@Any` merely to get an `Object`-like property**; if the ORM does not need to resolve the association automatically, storing explicit type/ID fields can be simpler.

### 16.6. Comparison Table

| Model | Real FK to Target? | Polymorphic Queries | Cost of Adding a Target Type |
|---|---|---|---|
| `@Any` | No single standard multi-table SQL FK | Limited; often split by type | Add discriminator mapping, policy, and queries |
| `@Inheritance(JOINED)` with root entity | Can FK to root table | Easier via standard association | Add subtype and schema table |
| `@Inheritance(SINGLE_TABLE)` | Can FK to shared table | Easier via root entity | Subtype columns in wide table, potentially many nulls |
| Multiple nullable FKs | Yes, individual FK per table | Explicit queries per association | Add column, constraint, and code |
| Shared registry table | Yes to registry | Requires resolution design | Add type and sync registry/concrete tables |
| Separate join tables | Yes on each join table | Needs union/aggregation | Add table and queries |
| Plain type/ID attributes | No | Manual implementation | Easy to add types, more service responsibility |

No model wins universally; select based on **target-set volatility, referential integrity requirements, query patterns, and data lifecycle ownership**.

## 17. Choosing Based on Real Scenarios

### Scenario A: Comments Attach to Multiple Independent Domain Entities

If there are only a few target types that do not share a sensible entity hierarchy, `@Any` can keep a single association property in Java and avoid multiple nullable columns.

Accept it **only when** you have clear policies for validation, deletion, orphan detection, and discriminator evolution. If comment data is critical or tied to financial/legal records, strongly favor a design with real FKs.

### Scenario B: Article and Video Are Both Content

If both genuinely share lifecycles, permissions, statuses, and many polymorphic queries, a `Content` root entity with `JOINED` or `SINGLE_TABLE` is usually cleaner. `Comment.target` becomes `@ManyToOne Content`, simplifying queries and FKs.

### Scenario C: A Service Stores References to Data Owned by Another Service

`@Any` does not turn cross-service references into foreign keys. When targets live in a separate database/service, Hibernate in the source service cannot manage target entities as standard associations.

In this case, storing `targetType` + `targetId` or an explicit resource identifier alongside API/event validation reflects the architecture much more accurately.

### Scenario D: Long-Term Audit Data

If audit records must outlive deleted targets, a plain `@Any` link is insufficient: audit records typically need **snapshots of target attributes** at event time, such as type, ID, title, actor, timestamp, and context. That is an audit-design requirement—do not expect a live entity proxy to preserve history.

## 18. Integrity Validation in a Service: An Example with Clear Limits

A service allowing comments only on Articles or Videos can be written with an allowlist:

```java
public enum TargetType {
    ARTICLE,
    VIDEO
}
```

```java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CommentService {

    private final EntityManager em;

    public CommentService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public void add(
            TargetType type,
            Long targetId,
            String text) {

        if (targetId == null || text == null || text.isBlank()) {
            throw new IllegalArgumentException("Invalid comment input");
        }

        CommentTarget target = switch (type) {
            case ARTICLE -> em.find(Article.class, targetId);
            case VIDEO -> em.find(Video.class, targetId);
        };

        if (target == null) {
            throw new IllegalArgumentException("Target not found");
        }

        // In production, also check permissions and target status.
        em.persist(new Comment(text, target));
    }
}
```

This example assumes Spring handles `@Transactional` and `EntityManager` is backed by Hibernate. No class name is taken from the request to select a table. Hibernate automatically writes the declared discriminator based on the target entity.

**Limitation of this service:** it verifies the target at query time, yet if another transaction deletes the target concurrently, an orphan can still occur unless additional synchronization exists. That is why application-level validation must never be described as "a complete replacement for FKs."

### When Stronger Guarantees Are Needed

Technical options include:

- Routing all Comment creation and target deletion through services enforcing a shared locking protocol.
- Protecting at the DB level with custom triggers/constraints and analyzing isolation levels.
- Using a shared root table with a real FK instead of `@Any`.
- Disallowing physical target deletion in business flows and managing soft deletes consistently.

No single `@Transactional` snippet guarantees integrity if other writers can delete target rows without coordination.

## 19. Common Operational Pitfalls

### 19.1. Adding `@Any` and Expecting Hibernate to Generate an FK

**Wrong expectation:** Hibernate will generate an FK from `comments.target_id` to Articles or Videos based on `target_type`.

**Reality:** such a multi-table FK does not exist in standard SQL FK models. Choose a different schema if hard constraints are needed.

### 19.2. Filtering Only by Target ID

**Wrong expectation:** `target_id = 12` uniquely identifies the object.

**Reality:** `Article(12)` and `Video(12)` are two distinct targets. Every lookup, delete, report, and cache key must include the discriminator.

### 19.3. Checking Target Existence Only When Creating the Comment

**Wrong expectation:** if the target existed at creation time, data stays consistent forever.

**Reality:** targets can be deleted later or concurrently. Lifecycle policies and race-condition controls are required.

### 19.4. Renaming Discriminators Without Migration

**Wrong expectation:** renaming a class or `@AnyDiscriminatorValue` code updates old rows automatically.

**Reality:** existing rows retain old discriminators. The new mapping will fail to resolve them or resolve the wrong target.

### 19.5. Mixing Incompatible Identifier Types

**Wrong expectation:** one `target_id BIGINT` column can store both `Article`'s `Long` and `Video`'s `UUID` without extra design.

**Reality:** `@Any` needs compatible key types/JDBC mappings. Standardize keys or pick another model.

### 19.6. Expecting Fetch Joins and Cascades Identical to `@ManyToOne`

**Wrong expectation:** every query/lifecycle feature of standard JPA associations works unchanged on `@Any`.

**Reality:** `@Any` is a Hibernate-specific mapping with limitations on query paths, target types, and inverse mappings; check the Javadoc/User Guide for your exact version.

### 19.7. Auto-Serializing the Target

**Wrong expectation:** returning a `Comment` entity straight to a JSON serializer is always safe.

**Reality:** serializers can trigger N+1 queries, expose sensitive fields, or fail if the target no longer exists. Explicit DTOs and fetch strategies are safer.

### 19.8. Treating Soft Delete as a Foreign Key

**Wrong expectation:** because rows are rarely physically deleted, referential integrity is guaranteed.

**Reality:** soft delete is an application policy. Admin scripts, migrations, purge jobs, or data bugs can still create orphans; moreover, an "existing" row may already be invalid in business terms.

## 20. Designing Data Changes and Migrations

When migrating from a traditional `comments.article_id` link to `@Any`, do not merely swap the entity field. Coordinate the migration.

Old schema:

```text
comments(id, body, article_id)
```

New schema:

```text
comments(id, body, target_type, target_id)
```

Logical steps:

1. Temporarily add nullable `target_type` and `target_id` columns under a safe rollout strategy.
2. Backfill existing rows with `target_type = 'ARTICLE'` and `target_id = article_id`.
3. Verify every `article_id` has an existing target; fix broken data before dropping the old FK.
4. Update code to read/write the new model, accounting for rolling-deployment compatibility.
5. Enforce `NOT NULL`/`CHECK` and drop `article_id`/old FK only after transition criteria are met.
6. Establish target deletion policies and orphan-scan jobs since the old FK no longer protects all links.
7. Update queries, reports, and indexes using `article_id`.
8. Define a rollback plan before writing `VIDEO` rows, because the old schema cannot represent `VIDEO` in `article_id`.

A migration like this is not just renaming columns; it is **changing the system's data integrity guarantees**.

## 21. What Must Be Verified Before Production?

For projects deciding to use `@Any`, verify at least:

### Mapping and Version

- Your Hibernate version supports the exact `@Any`/`@AnyDiscriminator`/`@AnyKeyJavaClass` syntax declared.
- Every discriminator maps to the intended entity class.
- All target IDs share compatible Java/JDBC types.
- Physical schema includes discriminator/ID columns, constraints, and indexes.

### Integrity and Lifecycle

- Comments are created only when the target is valid and the user is authorized.
- Clear policies run when an `Article`/`Video` is deleted.
- No job or direct SQL deletes bypass policy untracked.
- Orphan detection and remediation procedures exist per data class.
- Transaction/concurrency behavior is analyzed if strong integrity is required.

### Queries and Performance

- `(target_type, target_id)` index exists for target-based lookups.
- List queries do not accidentally resolve thousands of heterogeneous targets individually.
- DTOs prevent uncontrolled serialization of polymorphic targets.
- Multi-type reporting queries are implemented explicitly rather than assuming polymorphic fetch joins work.

### Evolution and Security

- Discriminators are stable, with migrations planned for renames/additions.
- Rolling deployments prevent older code from encountering unsupported new types.
- Multi-tenant/organization boundaries are enforced on both Comment and target.
- Clients cannot directly turn type inputs into arbitrary SQL tables or Java classes.

## 22. Architecture Reasoning Exercises

### Exercise 1: Is Referential Integrity Sufficient?

Schema:

```sql
CREATE TABLE comments (
    id BIGINT PRIMARY KEY,
    target_type VARCHAR(16) NOT NULL
        CHECK (target_type IN ('ARTICLE', 'VIDEO')),
    target_id BIGINT NOT NULL
);
```

Question: if `target_type = 'VIDEO'` and `target_id = 500`, yet no `Video(500)` exists, will the database block the insert?

**Analysis:** no—only `CHECK` and `NOT NULL` exist. They do not verify that row `Video(500)` exists. Hard FKs require a different relational model or specialized database mechanisms.

### Exercise 2: Accidental Comment Deletion

Both tables have a row with `id = 5`. A job runs:

```sql
DELETE FROM comments WHERE target_id = 5;
```

What is the outcome?

**Analysis:** every comment pointing to any target type with ID 5 can be deleted. The job omitted the discriminator. Conditions must include `target_type` and, where applicable, tenant/scope.

### Exercise 3: Choosing a Model from Requirements

A system has only `Article` and `Video`; data is critical, the database must block all dangling links with real FKs, and adding new target types is unlikely.

**Suitable direction:** consider **multiple nullable FKs with an exactly-one-target constraint**, or a shared root entity if `Article`/`Video` genuinely share an inheritance hierarchy. `@Any` is not the most natural fit when hard FKs are mandatory.

### Exercise 4: Is Sharing a Java Interface Enough?

`Article implements CommentTarget` and `Video implements CommentTarget`, yet one table uses `BIGINT` IDs while the other uses `UUID`.

**Analysis:** the interface only gives a common Java type. `@Any` still stores target keys in a consistent column mapping; reconsider ID types, mapping, or the DB model.

## 23. Key Takeaways

- **`@Any` is a Hibernate ORM feature** for associations that can point to multiple entity types without necessarily sharing a JPA inheritance hierarchy.
- The structure uses **discriminator + identifier**: e.g. `('ARTICLE', 12)` or `('VIDEO', 12)`.
- In Hibernate 6, mappings can use `@Any`, `@AnyDiscriminator`, `@AnyDiscriminatorValue`, `@AnyKeyJavaClass`, `@Column`, and `@JoinColumn`.
- **All target IDs must match the chosen key mapping**; a shared Java interface does not reconcile `Long` vs. `UUID` in the DB.
- A `target_id` column cannot have a **standard SQL FK pointing to multiple tables per discriminator**. A `CHECK` constraint only validates allowed types, not target existence.
- When a target is deleted, Comments can become **dangling references**. Deletion policies, validation, concurrency control, and orphan detection are required.
- All queries, analytics, cache keys, and deletes must identify targets by **both type and ID**.
- `@Any` has limitations on query joins, inverse mappings, and fetch behavior compared to standard JPA associations; use DTOs and type-specific queries when predictable performance is required.
- `@ManyToAny` is the variant for polymorphic collections, and likewise does not create multi-table FKs automatically.
- If **strong database referential integrity** is needed, consider `@Inheritance` with a shared root table, multiple nullable FKs, or separate join tables with real FKs.
- Changing discriminators or adding target types is a **data contract change** requiring migrations and version-compatibility planning.

**Conclusion:** `@Any` solves a specific modeling need: **polymorphic references across independent entity types**. It delivers Hibernate-layer flexibility by interpreting `(discriminator, identifier)` pairs, yet **trades away relational foreign-key protection**. Adopting `@Any` makes sense only when the team understands and accepts this trade-off and implements explicit safeguards for data correctness, target lifecycles, queries, and long-term operations.
