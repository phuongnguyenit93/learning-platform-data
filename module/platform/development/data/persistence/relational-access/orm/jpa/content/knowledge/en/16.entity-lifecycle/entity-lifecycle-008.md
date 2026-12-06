# Distinguishing Updating a Managed Entity and Merging a Detached Graph

In JPA, the two code snippets below **can both lead to an `UPDATE` in the database, yet they carry very different lifecycle semantics**:

```java
// A. Directly modify an entity that is already managed.
Article managed = em.find(Article.class, articleId);
managed.changeTitle("New Title");
// Dirty checking handles it at flush/commit.

// B. Merge the state of a detached entity.
Article managedCopy = em.merge(detachedArticle);
// JPA copies persistent state into a managed instance.
```

Snippet A modifies the **managed instance itself** belonging to the current persistence context. Snippet B takes a **detached object** that was loaded or processed outside the context, and asks JPA to **copy its persistent state** into a corresponding managed instance. When the source object also holds multiple relationships, B can become an operation that **merges an entire entity graph**, not merely updating one column.

This difference becomes especially important when an article has many comments, an order has many lines, or a profile has linked entities. Failing to distinguish these two paths leads to common issues: redundant `save`/`merge` calls, overwriting data with `null` fields from incomplete DTOs, deleting children via `orphanRemoval`, missing uncascaded relationships, or hitting optimistic locking conflicts.

This lesson belongs to the **Entity Lifecycle** chapter of *Data Persistence Relational Access ORM JPA*. Its goal is to understand **updating managed entities** and **merging detached graphs** accurately, practice both, and choose the right approach for your transaction boundaries.

## 1. Review of Entity States in JPA

A Java object annotated with `@Entity` is not always tracked by JPA. Its state depends on the persistence context and which operations have taken place.

| State | Meaning | How It Commonly Occurs |
|---|---|---|
| **New / transient** | New object, not yet managed | `new Article(...)` |
| **Managed / persistent** | Inside a persistence context; JPA tracks changes | Result of `find`, query, `persist`, or returned by `merge` |
| **Detached** | Has identity or was previously managed, yet currently outside the persistence context in question | After `detach`, `clear`, closing `EntityManager`, or crossing a transaction boundary |
| **Removed** | Managed entity marked for deletion | After `em.remove(entity)` in an appropriate context |

```mermaid
flowchart TD
    N["new Article(...)"] -->|"persist"| M["Managed"]
    M -->|"modify fields"| M
    M -->|"flush/commit"| DB["DB synchronized"]
    M -->|"detach / clear / close context"| D["Detached"]
    D -->|"edit outside context"| D
    D -->|"merge(detached)"| MC["Managed instance returned"]
    MC -->|"flush/commit"| DB
    M -->|"remove"| R["Removed"]
```

**Important:** an entity having a non-null primary key **is not enough** to know it is managed. An object newly assigned a UUID by the application can still be new. An object loaded in a previous request can be detached.

You can check accurately with `EntityManager.contains(object)` for the **current persistence context**:

```java
Article article = em.find(Article.class, id);
System.out.println(em.contains(article)); // true

em.detach(article);
System.out.println(em.contains(article)); // false
```

`contains` is not a check for whether a DB row exists; it only checks whether the object belongs to that specific context.

## 2. Two Update Paths Viewed in One Diagram

Suppose `Article` has a one-to-many relationship with `Comment`.

```mermaid
flowchart LR
    subgraph A["Path A: managed"]
        A1["find Article"] --> A2["Managed Article"]
        A2 --> A3["Edit title / comments"]
        A3 --> A4["Dirty checking"]
        A4 --> A5["flush + commit"]
    end
    subgraph B["Path B: detached graph"]
        B1["Load Article + Comments"] --> B2["Close context"]
        B2 --> B3["Edit detached graph"]
        B3 --> B4["merge"]
        B4 --> B5["Managed copy + cascade"]
        B5 --> B6["flush + commit"]
    end
```

| Criterion | Editing a **managed** entity | `merge` a **detached graph** |
|---|---|---|
| Object modified | Entity already in current context | Object outside context, potentially carrying a graph |
| Primary mechanism | Provider dirty checking | Copying persistent state into a managed instance |
| Must call `merge`? | **No** | Yes, if choosing to merge detached state |
| Object after operation | Still the original managed instance | Argument remains detached; **return value** is managed |
| Change scope | Fields/associations application explicitly edits | All persistent state merged per metadata/cascade |
| Child relationships | Can load/edit explicitly as needed | Must check `cascade = MERGE` and graph state |
| Risk from partial DTOs | Low if updating only permitted fields | High if building incomplete entities and merging |
| Conflict handling | Can use `@Version`/DB locks | `@Version` especially vital for stale detached state |
| Usually fits best | Service transactions, partial PATCH, business updates | Syncing complete snapshots from offline/long-running workflows with clear rules |

It is not that `merge` is always slower or more dangerous in every case. However, it has **broader semantics**, requiring clear understanding of the graph and each node's state.

## 3. Updating a Managed Entity via Dirty Checking

For a managed entity, changing persistent attributes inside a transaction is usually enough for JPA to detect and synchronize:

```java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Article article = em.find(Article.class, articleId);
    if (article == null) {
        throw new IllegalArgumentException("Article not found");
    }

    article.changeTitle("JPA Lifecycle in Practice");

    tx.commit(); // Provider flushes changes needing to be written.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

The provider may issue SQL similar to:

```sql
UPDATE article
SET title = ?, version = ?
WHERE id = ? AND version = ?;
```

SQL is illustrative; column list, `UPDATE` timing, and how the provider manages version depend on mapping/configuration.

### Why Not Call persist or merge Again?

- `persist` puts a **new entity** into managed state; it does not mean "save any edited entity".
- `merge` can accept a managed entity, yet in this use case it is unnecessary: the object is already managed by the context.
- Changes may synchronize at `flush` or commit depending on flush mode; calling a setter does not necessarily emit SQL immediately.
- `flush` synchronizes SQL within the transaction, yet **is not commit**. If the transaction rolls back, flushed changes are also canceled per DB rules.

If a method already loaded the entity via `find`/repository inside a transaction and modified only the necessary fields, **dirty checking** is usually the clearest update path.

## 4. A Detached Entity Is a Snapshot, Not a Managed Instance

Suppose an `EntityManager` loads an article and closes after returning data to another process:

```java
Article detached;

EntityManager reader = emf.createEntityManager();
try {
    detached = reader.find(Article.class, articleId);
} finally {
    reader.close();
}

detached.changeTitle("Title edited outside context");
```

At `reader.close()`, `detached` no longer belongs to `reader`'s context. Modifying `title` only modifies the Java object.

```java
System.out.println(detached.getId()); // ID is still there.
```

Do not confuse an object having an ID with an object being dirty-checked. Even if you open a new `EntityManager`, the old object **does not automatically reattach**:

```java
EntityManager writer = emf.createEntityManager();

try {
    System.out.println(writer.contains(detached)); // false
} finally {
    writer.close();
}
```

To persist changes the JPA way, there are two common paths:

1. **Load a fresh managed entity in the transaction**, then apply the exact changed data.
2. **Call `merge(detached)`** and use the returned managed instance.

Both paths can produce identical results on simple fields, yet with relationship graphs they differ sharply in scope and risk.

## 5. merge Does Not "Reattach the Argument Itself"

Semantics to remember:

```java
Article managedCopy = em.merge(detachedArticle);
```

JPA takes the persistent state of `detachedArticle` and merges it into **a managed instance** with the same identity in the persistence context (or creates a managed instance per merge rules). The return value is managed.

```java
Article detachedArticle = ...;

EntityTransaction tx = em.getTransaction();
tx.begin();

Article managedCopy = em.merge(detachedArticle);

System.out.println(em.contains(detachedArticle)); // false
System.out.println(em.contains(managedCopy));     // true

managedCopy.changeTitle("Edited further on managed copy");
tx.commit();
```

**The argument object does not itself turn into managed.**

Incorrect example:

```java
em.merge(detachedArticle);
detachedArticle.changeTitle("Edited further, yet still detached");
```

If you want to edit after merge, use the returned object:

```java
Article managed = em.merge(detachedArticle);
managed.changeTitle("Edited further on managed instance");
```

### Does Merge Automatically Choose INSERT or UPDATE?

Do not treat `merge` as a **universal upsert**. The provider must determine whether the input object carries new or detached state, may query the DB, use ID/version, and throw an exception if it recognizes a deleted detached entity. JPA versions/providers can differ in handling details. For **creation**, use `persist` with clear intent; for **updates**, use a managed entity or merge detached state with awareness of identity/version.

## 6. A Realistic Graph: Article with Multiple Comments

Running example throughout this lesson:

- `Article` is the aggregate root.
- `Article` has many `Comment`s.
- Each `Comment` has an `article_id` pointing to `Article`.
- Articles and comments can be loaded, edited, or detached from a context.
- `@OneToMany` on the parent is the **inverse side**; `@ManyToOne` on the child is the **owning side**.
- Comments are treated as lifecycle components of `Article` in this example, so `orphanRemoval = true` is set.

```mermaid
erDiagram
    ARTICLE ||--o{ COMMENT : "contains"
    ARTICLE {
        bigint id PK
        varchar title
        bigint version
    }
    COMMENT {
        bigint id PK
        bigint article_id FK
        varchar message
        bigint version
    }
```

Conceptual DDL:

```sql
CREATE TABLE article (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE comment (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    article_id BIGINT NOT NULL,
    message VARCHAR(1000) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT fk_comment_article
        FOREIGN KEY (article_id) REFERENCES article(id)
);
```

The schema illustrates the data structure; actual table/column names and SQL types depend on database and provider. Examples use Java 17, Jakarta Persistence 3.1, and Hibernate ORM 6.x to show the complete approach.

## 7. Defining Article: Root, Cascade, and Bidirectional Helpers

File `src/main/java/demo/Article.java`:

```java
package demo;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "article")
public class Article {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 255)
    private String title;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @OneToMany(
        mappedBy = "article",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<Comment> comments = new ArrayList<>();

    protected Article() {
        // Constructor for JPA.
    }

    public Article(String title) {
        changeTitle(title);
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getTitle() {
        return title;
    }

    public List<Comment> getComments() {
        return Collections.unmodifiableList(comments);
    }

    public void changeTitle(String value) {
        Objects.requireNonNull(value, "title");
        if (value.isBlank()) {
            throw new IllegalArgumentException("title is required");
        }
        title = value;
    }

    public void addComment(Comment comment) {
        Objects.requireNonNull(comment, "comment");

        if (comment.getArticle() != null
                && comment.getArticle() != this) {
            throw new IllegalArgumentException(
                "Comment belongs to another article");
        }

        for (Comment current : comments) {
            if (current == comment) {
                comment.linkTo(this);
                return;
            }
        }

        comments.add(comment);
        comment.linkTo(this);
    }

    public void removeComment(Comment comment) {
        Objects.requireNonNull(comment, "comment");

        Iterator<Comment> iterator = comments.iterator();
        while (iterator.hasNext()) {
            if (iterator.next() == comment) {
                iterator.remove();
                if (comment.getArticle() == this) {
                    comment.linkTo(null);
                }
                return;
            }
        }
    }
}
```

Design explanation:

- `@Version` on `Article` serves optimistic locking when `Article` is updated per provider mechanism.
- `cascade = CascadeType.ALL` includes `PERSIST` and `MERGE`, allowing appropriate operations to propagate from `Article` to `Comment`s. This configuration is only right when `Comment`s have lifecycles dependent on `Article`.
- `orphanRemoval = true` means a `Comment` removed from the relationship when managed state is synchronized can be deleted from the DB.
- Getter returns an unmodifiable view so external code cannot sneakily mutate `comments` while forgetting to update the owning side.
- `addComment` and `removeComment` synchronize **both the parent collection and the child's reference**.
- The example compares by **reference identity** in helpers because new `Comment`s may not have IDs yet; this avoids depending on entity `equals/hashCode` while studying lifecycle behavior.

In applications that allow moving a `Comment` between `Article`s, `orphanRemoval = true` is usually inappropriate because removing it from the old parent could mark the `Comment` for deletion. In that case, redesign the ownership policy.

## 8. Defining Comment: Owning Side, Version, and Content Updates

File `src/main/java/demo/Comment.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.util.Objects;

@Entity
@Table(name = "comment")
public class Comment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "message", nullable = false, length = 1000)
    private String message;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "article_id", nullable = false)
    private Article article;

    protected Comment() {
        // Constructor for JPA.
    }

    public Comment(String message) {
        changeMessage(message);
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getMessage() {
        return message;
    }

    public Article getArticle() {
        return article;
    }

    void linkTo(Article next) {
        article = next;
    }

    public void changeMessage(String value) {
        Objects.requireNonNull(value, "message");
        if (value.isBlank()) {
            throw new IllegalArgumentException("message is required");
        }
        message = value;
    }
}
```

`Comment.article` is the **owning side**, because the `article_id` foreign key column resides on the `comment` table. If the application only adds a `Comment` to `Article.comments` without setting `Comment.article`, the foreign key may not be updated properly.

`@Version` on `Comment` is useful when editing a comment requires its own conflict detection. `Article`'s version **should not be assumed** to protect every individual `Comment` change across all providers/mappings; when strict consistency is required, apply versioning on the right entity and measure/verify behavior.

## 9. Setup to Run the Example in Java SE

Project structure:

```text
managed-vs-merge/
├── pom.xml
└── src/main/
    ├── java/demo/
    │   ├── Article.java
    │   ├── Comment.java
    │   └── Main.java
    └── resources/META-INF/
        └── persistence.xml
```

An illustrative `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>managed-vs-merge</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.persistence</groupId>
            <artifactId>jakarta.persistence-api</artifactId>
            <version>3.1.0</version>
        </dependency>
        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.4.Final</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.4.1</version>
                <configuration>
                    <mainClass>demo.Main</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

File `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
                https://jakarta.ee/xml/ns/persistence
                https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">

    <persistence-unit name="articlePU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.Article</class>
        <class>demo.Comment</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:articlesdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

`drop-and-create` is only suitable for demos/tests because it can **erase data**. Production should manage schemas with migrations and ensure proper FK/unique/version constraints. Dependency versions are only contemporaneous examples, not claimed to be the latest versions.

## 10. Complete Program: Managed Update vs. Detached Graph Merge

File `src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class Main {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("articlePU");

        try {
            Long id = seed(emf);
            updateManaged(emf, id);
            updateDetachedGraphWithMerge(emf, id);
            printCurrent(emf, id);
        } finally {
            emf.close();
        }
    }

    private static Long seed(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();

                Article article = new Article("Initial Title");
                article.addComment(new Comment("First comment"));
                article.addComment(new Comment("Second comment"));

                // CascadeType.ALL includes PERSIST.
                em.persist(article);

                tx.commit();
                return article.getId();
            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static Article loadWithComments(
            EntityManager em, Long id) {

        return em.createQuery(
                """
                SELECT DISTINCT a
                FROM Article a
                LEFT JOIN FETCH a.comments
                WHERE a.id = :id
                """,
                Article.class
            )
            .setParameter("id", id)
            .getSingleResult();
    }

    private static void updateManaged(
            EntityManagerFactory emf, Long id) {

        EntityManager em = emf.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();

                Article article = loadWithComments(em, id);

                article.changeTitle("Title edited via managed");
                article.getComments().get(0)
                    .changeMessage("Managed edited comment 1");

                // No need to call merge(article).
                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static void updateDetachedGraphWithMerge(
            EntityManagerFactory emf, Long id) {

        // Phase 1: load full graph and close EntityManager.
        EntityManager reader = emf.createEntityManager();
        Article detached;
        try {
            detached = loadWithComments(reader, id);

            // comments initialized via JOIN FETCH,
            // accessible after reader.close().
            System.out.println(
                "Loaded comments: " + detached.getComments().size());
        } finally {
            reader.close();
        }

        // Phase 2: modify graph while no longer managed.
        detached.changeTitle("Title edited while detached");
        detached.getComments().get(0)
                .changeMessage("Detached edited comment 1");

        // Phase 3: open new context and merge.
        EntityManager writer = emf.createEntityManager();
        try {
            EntityTransaction tx = writer.getTransaction();
            try {
                tx.begin();

                Article managedCopy = writer.merge(detached);

                System.out.println("Detached is managed? "
                    + writer.contains(detached));   // false
                System.out.println("Copy is managed? "
                    + writer.contains(managedCopy)); // true

                managedCopy.changeTitle(
                    "Title after edit on managed copy");

                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            writer.close();
        }
    }

    private static void printCurrent(
            EntityManagerFactory emf, Long id) {

        EntityManager em = emf.createEntityManager();
        try {
            Article article = loadWithComments(em, id);

            System.out.println("Article: " + article.getTitle());

            for (Comment c : article.getComments()) {
                System.out.println("  Comment: " + c.getMessage());
            }
        } finally {
            em.close();
        }
    }
}
```

Run:

```bash
mvn compile exec:java
```

A successful run might print lines with the following output:

```text
Loaded comments: 2
Detached is managed? false
Copy is managed? true
Article: Title after edit on managed copy
  Comment: Detached edited comment 1
  Comment: Second comment
```

**Do not depend on the order of Comments in a `List` lacking `@OrderBy`/`@OrderColumn`.** If stable ordering when reloading is required, add an order field or appropriate `ORDER BY`; the sample output assumes the first `Comment` is the one chosen for editing. SQL, ID retrieval timing, and provider logs also depend on database and configuration.

Purpose of the code:

1. Create an `Article` with two `Comment`s using cascade persist.
2. Edit a managed `Article` and a managed `Comment`, **without merging**.
3. Load the graph with `LEFT JOIN FETCH` and close `EntityManager` to produce a detached graph with initialized `Comment`s.
4. Edit title and comment message on the detached graph.
5. Call `merge` in a new transaction/context and keep **managedCopy**.
6. Further edit `managedCopy` itself; commit and reload.

This example intentionally **does not remove or add a Comment during the detached phase**, to separate state-merge concepts from orphan-removal rules and new-entity detection.

## 11. Why Does Cascade MERGE Determine Graph Scope?

A Java graph often looks like:

```text
Article (root)
  |
  +-- Comment #1
  |
  +-- Comment #2
```

When calling:

```java
Article managed = em.merge(detachedArticle);
```

JPA is not obligated to copy the state of **every object reachable through any reference**. It relies on association metadata and **cascade** rules.

For example:

```java
@OneToMany(mappedBy = "article", cascade = CascadeType.MERGE)
private List<Comment> comments;
```

and:

```java
@OneToMany(mappedBy = "article", cascade = CascadeType.ALL)
private List<Comment> comments;
```

both allow cascading the merge operation from `Article` to `Comment`. `ALL` includes `MERGE` along with other cascade types. If configured only as:

```java
@OneToMany(mappedBy = "article", cascade = CascadeType.PERSIST)
private List<Comment> comments;
```

then **PERSIST does not automatically become MERGE**. When merging a detached `Article`, do not assume all edits on detached `Comment`s will also be copied. Relationship references to related managed entities may still be preserved under merge semantics, yet **internal state of Comment is not guaranteed to cascade-merge without MERGE**.

### Cascade vs. Fetch

| Mechanism | What Does It Decide? |
|---|---|
| `fetch = LAZY / EAGER` | When/how association state is loaded per JPA semantics |
| `cascade = MERGE` | Whether merge propagates to related entities |
| `cascade = PERSIST` | Whether persist propagates to related entities |
| `cascade = REMOVE` | Whether remove propagates to related entities |
| `orphanRemoval = true` | Whether a child removed from the relationship falls under deletion lifecycle |

**LAZY does not mean no cascade MERGE.** A lazy association that has already been loaded can still cascade merge per mapping. Conversely, `fetch = EAGER` does not mean that association will automatically merge if the corresponding cascade is not configured.

### Do Not Overuse CascadeType.ALL

With Article–Comment, `Comment` can depend completely on `Article`, so `ALL` makes sense for the example. With shared relationships like Order–Product or Student–Course, do not turn on `REMOVE`/`ALL` carelessly: deleting the root entity could attempt to delete entities used in many places.

## 12. Owning Side Still Matters When Merging a Graph

Suppose there is a bidirectional relationship:

```java
// Article - inverse side.
@OneToMany(mappedBy = "article")
private List<Comment> comments;

// Comment - owning side.
@ManyToOne
@JoinColumn(name = "article_id")
private Article article;
```

If the graph is edited inconsistently:

```java
// Only modifies the inverse-side Java collection.
article.getComments().add(comment);

// comment.article is still null or points to the wrong Article.
```

then during merge the provider cannot infer every new link solely from business intent. The `@ManyToOne` side holds the `article_id` foreign key; therefore, **both sides must be synchronized**.

Sample helper method:

```java
article.addComment(comment);
```

ensures:

```text
article.comments contains comment
comment.article == article
```

Similarly, when removing a `Comment`:

```java
article.removeComment(comment);
```

the helper removes from the collection and clears the child's parent reference. In an `orphanRemoval=true` mapping, this operation means **deleting the child** when managed state is synchronized; not merely setting the FK to null.

### Is Reassigning a Comment to Another Parent the Same as Merge?

No. `merge` governs state merging, not domain transfer rules. If a `Comment` is allowed to move to a different `Article`, define a domain method that removes it from the old collection, adds it to the new collection, and updates the owning side; consider dropping `orphanRemoval=true` if children are moved instead of deleted.

## 13. A Risk of Graph Merging: Unintentional Orphan Deletion

Suppose `Article` already stores three `Comment`s:

```text
Article #10
  - Comment #101
  - Comment #102
  - Comment #103
```

An API receives an update containing only `Comment`s `#101` and `#102`. The developer builds a detached `Article` with a collection holding just those two objects and calls `merge`:

```java
Article managed = em.merge(partialArticle);
```

If the collection is treated as the **complete target state** and the mapping has `orphanRemoval=true`, `Comment #103` may be treated as a child removed from the relationship and deleted during synchronization. Exact details depend on mapping, graph load state, and provider, yet this is a **core design risk**.

**Missing elements in a request do not necessarily mean requesting deletion of those elements.**

### Distinguishing Two API Styles

| Update Type | Example Payload | Meaning for Collection |
|---|---|---|
| **PATCH a few fields** | `{ "title": "New Title" }` | Does not mention Comments → keep existing Comments |
| **PATCH one Comment** | `{ "commentId": 102, "message": "..." }` | Only edit Comment #102 |
| **PUT replace entire set** | `{ "comments": [ ... ] }` | Can define the list as full state; absent elements are removed |
| **Delete one Comment** | `DELETE /articles/10/comments/103` | Delete specifically Comment #103 |

If the API is a partial update, do not turn omitted data into `null`/empty collections on a detached entity and merge the whole thing. Use field-by-field managed updates, or a reconciliation algorithm distinguishing "not sent" from "empty list sent".

### Do Not Arbitrarily Replace Collection References

For managed entities, the provider may track a collection wrapper. Replacing it with a new `ArrayList` to "sync the whole graph" can break tracking mechanisms or trigger unintended DELETE/INSERT pairs:

```java
// Avoid updating a managed collection like this:
article.comments = incomingComments;
```

Using helpers and computing diffs clearly expresses each add/remove business operation.

## 14. Managed Update from DTO: A Safe Choice for PATCH

Suppose a request only allows changing the title and the content of one `Comment`. DTOs are used to **express the request** rather than creating partially populated JPA entities.

```java
public record EditCommentRequest(
        Long commentId,
        String message
) {}

public record EditArticleRequest(
        String newTitle,
        EditCommentRequest comment
) {}
```

Inside a transactional service, load managed entities and apply requested fields:

```java
@Transactional
public void editArticle(Long articleId, EditArticleRequest request) {
    Article article = em.find(Article.class, articleId);

    if (article == null) {
        throw new IllegalArgumentException("Article not found");
    }

    // Convention: null means no change to title.
    if (request.newTitle() != null) {
        article.changeTitle(request.newTitle());
    }

    if (request.comment() != null) {
        Comment target = em.find(
            Comment.class, request.comment().commentId());

        if (target == null || target.getArticle().getId() == null
                || !target.getArticle().getId().equals(articleId)) {
            throw new IllegalArgumentException(
                "Comment does not belong to this article");
        }

        target.changeMessage(request.comment().message());
    }

    // No need to merge managed entities.
    // Transaction commit triggers flush of changes.
}
```

This snippet is a **Spring pattern**: requires importing appropriate `@Transactional` and injected `EntityManager em` (e.g., via `@PersistenceContext`); it is not part of the Java SE `Main` program above.

Advantages:

- Only fields permitted by the API are modified.
- Does not accidentally overwrite `version`, `articleId`, collections, or security fields.
- Verifies the `Comment` belongs to the `Article` before editing.
- Provides a clear place to verify the caller has permission to edit the `Article`/`Comment`.
- Applies business rules directly on managed entities.

In practice, requests needing to distinguish "field omitted" from "intentionally set to null" (if null is valid) should use a patch object/JSON Merge Patch/field-presence mechanism. The `null = unchanged` convention here is illustrative only.

## 15. Syncing an Entire Subset: Designing Reconciliation on a Managed Graph

When an API **intentionally replaces the entire list of Comments**, you can update the managed graph by diffing instead of creating a half-populated detached `Article` and blindly merging.

Example DTO:

```java
public record CommentInput(Long id, String message) {}

public record ReplaceCommentsRequest(
        List<CommentInput> comments
) {}
```

Rules:

- `id == null`: new Comment.
- `id` exists and belongs to `Article`: update existing Comment.
- Old `id` no longer in the **complete** list: remove via `removeComment` (since this is PUT/replace).
- `id` belongs to another `Article` or is duplicated in the request: reject.
- Proceed only when the request is authenticated and authorized.

Illustrative service algorithm:

```java
@Transactional
public void replaceComments(
        Long articleId, ReplaceCommentsRequest request) {

    Article article = em.createQuery(
            """
            SELECT DISTINCT a
            FROM Article a
            LEFT JOIN FETCH a.comments
            WHERE a.id = :id
            """,
            Article.class
        )
        .setParameter("id", articleId)
        .getSingleResult();

    Map<Long, Comment> existing = article.getComments().stream()
        .filter(c -> c.getId() != null)
        .collect(Collectors.toMap(Comment::getId, c -> c));

    Set<Long> retained = new HashSet<>();

    for (CommentInput input : request.comments()) {
        if (input.id() == null) {
            article.addComment(new Comment(input.message()));
            continue;
        }

        Comment current = existing.get(input.id());
        if (current == null) {
            throw new IllegalArgumentException(
                "Comment not found in this article: " + input.id());
        }
        if (!retained.add(input.id())) {
            throw new IllegalArgumentException("Duplicate comment ID");
        }

        current.changeMessage(input.message());
    }

    List<Comment> snapshot = new ArrayList<>(article.getComments());
    for (Comment current : snapshot) {
        if (current.getId() != null
                && !retained.contains(current.getId())) {
            article.removeComment(current);
        }
    }

    // Cascade PERSIST + orphanRemoval handle changes
    // on the managed Article's collection at flush/commit.
}
```

This snippet belongs to a Spring-configured service, with appropriate imports for `Map`, `Set`, `List`, `HashMap`/`HashSet`, `ArrayList`, and `Collectors`. When comment counts are very large, fetch-joining the entire graph can be resource-intensive; consider pagination, querying by ID, direct SQL, or alternative association handling. This snippet demonstrates the **replace entire collection** policy, not an optimal strategy for every scale.

For strict workflows, validate the **entire request** upfront (duplicate IDs, permissions, ownership, maximum limits) so you do not dirty managed state before detecting errors; on error, roll back the transaction. Combine with optimistic locking or appropriate DB conditions to avoid lost updates when two requests replace the list concurrently.

## 16. How Merging a Detached Graph Can Emit SQL

A single `merge(detachedArticle)` call can trigger much more than one `UPDATE`:

1. Find or obtain the managed `Article` with the same identity.
2. Copy allowed persistent properties of `Article`.
3. Traverse associations with cascade MERGE per metadata.
4. For each detached `Comment`, find the corresponding managed target or handle new entities per merge rules.
5. Synchronize necessary changes to collections and relationships.
6. At flush/commit, generate `UPDATE`, `INSERT`, and possibly `DELETE` via `orphanRemoval`.

Example SQL **might** include:

```sql
SELECT * FROM article WHERE id = ?;
SELECT * FROM comment WHERE article_id = ?;

UPDATE article
SET title = ?, version = ?
WHERE id = ? AND version = ?;

UPDATE comment
SET message = ?, version = ?
WHERE id = ? AND version = ?;
```

Do not treat the SQL above as a guarantee: the provider may already have the entity in the first-level cache, use second-level cache, batch statements, issue different fetch queries, or skip updates if there is no dirty state. Actual SQL depends on context state, ID type, cascades, collections, versioning, DB dialect, and provider.

To evaluate performance, measure:

- Number of `SELECT`s emitted when merging root and children.
- Number of entities instantiated in the persistence context.
- Collection snapshot and dirty-checking overhead.
- Number of `UPDATE/INSERT/DELETE` statements actually executed.
- Transaction duration and lock waits.
- Graph breadth, lazy loading, and N+1 potential.

**Merge is not a default optimization tool** merely because the code is one short line. For a use case updating two fields, loading the managed entity and changing two fields is usually easier to control in cost.

## 17. Detached Graphs, Lazy Attributes, and State Scope

A detached graph often **does not contain every association**. For example, `Article` was loaded yet `comments` stayed LAZY and uninitialized when `EntityManager` closed.

```java
Article article = em.find(Article.class, articleId);
em.detach(article);

// If comments were not initialized, accessing them after detach
// can lead to LazyInitializationException in Hibernate.
```

JPA specifies that providers must not merge lazy fields/associations **that have not been loaded**. However, do not design APIs depending on the provider guessing "unloaded" for objects **manually constructed or deserialized** with empty/null collections. **Unfetched** state and **fetched, empty-value** state have different meanings.

Distinction:

| Situation | Meaning and Risk |
|---|---|
| Detached entity loaded by JPA with a lazy association still **unfetched** | Provider must respect unfetched attribute semantics on merge; must not auto-treat as a delete request |
| Association fetched, user intentionally clears entire collection | Can be a genuine relationship change; `orphanRemoval` matters |
| DTO only has title; developer creates `new Article`, sets ID manually, leaves comments empty | No guarantee "omitted comments" will be interpreted as unfetched JPA state |
| JSON object deserialized into entity with `comments = []` | Empty data can be interpreted as desired collection state, risking child deletion |
| Association contains detached entities yet lacks cascade MERGE | Internal edits in children are not guaranteed to be merged |

Therefore, when merging graphs, clearly specify **whether the snapshot is complete, which associations are allowed to update, and what an empty collection means**. If a payload is not genuinely a JPA-loaded graph retaining provider state, prefer translating DTOs into controlled edits on managed entities.

## 18. Merge and New Child Relationships

A detached graph can contain **both existing children** and **new children**:

```text
Article #10 (detached)
  - Comment #101 (detached)
  - Comment #102 (detached)
  - New Comment (id = null)
```

When cascade MERGE traverses the graph, the provider can handle children according to their appropriate states and create managed copies for new children, yet avoid these assumptions:

- Do not assume the passed-in new child object itself becomes managed.
- Do not populate fake IDs and treat them as "existing entities".
- Do not assume processing order and SQL are always identical to `persist`.
- Ensure the owning side of `Comment` points to the right `Article`.
- If a new entity needs to be created explicitly inside a transaction, a managed update with `article.addComment(new Comment(...))` and cascade PERSIST is usually easier to understand.

For entities using `@GeneratedValue`, the new ID may not exist until the provider runs key generation. Identifier types/`@Version` influence how providers detect new vs. detached; do not infer state solely by ID.

A bidirectional helper like `Article.addComment` keeps the object graph consistent whether working on managed or detached objects. Yet **a clean object model does not replace** cascade configuration, FK constraints, or transactions.

## 19. Concurrent Conflicts and `@Version`

Detached graphs are especially prone to becoming **stale data snapshots**.

Suppose:

1. Request A reads `Article` `id=10` with `version=3` and closes the context.
2. Request B loads that `Article`, changes the title, and commits; version becomes 4.
3. Request A changes the title on detached `Article` version 3.
4. Request A calls `merge`.

If `Article` uses `@Version` properly, the JPA provider must check optimistic locking at merge or flush/commit. When detecting a version mismatch, the operation can lead to `OptimisticLockException` or a framework-wrapped equivalent, and the transaction must be treated as failed.

```java
@Entity
public class Article {

    @Version
    private Long version;

    // ...
}
```

The essence of `@Version` is preventing a stale session from silently overwriting newer changes. Do not catch the exception and retry by endlessly re-merging **the exact same stale snapshot**, because that defeats conflict protection.

### Handling Conflicts at the Application Layer

A clean approach:

- Send the current version or ETag along with data the user is editing.
- Before updating, verify whether the requested version is still valid.
- If a conflict occurs, return an appropriate conflict status and let the user refresh/reconcile changes.
- If automatic retry is needed, load the fresh state and re-apply the **business intent** instead of overwriting with the entire stale snapshot.
- For large graphs, evaluate versioning on both `Article` and editable `Comment`s.

### Does the Root Version Cover Every Comment?

Do not assume so. Modifying one `Comment` might only increment `Comment`'s version, depending on mapping and provider; `Article`'s version does not automatically lock against every child edit. If business rules require a single version unit for the entire aggregate, design concurrency in the service, root locking/versioning, or explicit sync conditions, and verify with concurrent transactions.

## 20. Merge Does Not Replace Authorization Checks

A detached graph sent by a client or external system may contain fields the caller is not permitted to modify:

```json
{
  "id": 10,
  "title": "New Title",
  "authorId": 7,
  "moderationStatus": "APPROVED",
  "comments": []
}
```

If the application deserializes JSON directly into an entity and calls `merge`, it can accidentally allow updating unintended fields, clearing collections, or reassigning relationships. **JPA does not automatically know which fields a client is authorized to edit.**

Design approach:

1. Accept a DTO containing only fields the API allows.
2. Determine identity from the route or trusted context, not solely from a client-supplied entity.
3. Enforce authentication/authorization in the service.
4. Load the managed `Article` and any `Comment`s needing edits.
5. Apply explicit change commands and verify invariants.
6. Let dirty checking + transaction synchronize data.

If you genuinely use graph merge to sync trusted data from an internal workflow, still verify ownership and graph completeness before merging. Never let a client "hijack" updates to another entity merely by changing a primary key inside the payload.

## 21. How Do persist, merge, remove, refresh, and clear Differ?

| API | Primary Meaning | When to Use |
|---|---|---|
| `em.persist(newEntity)` | Puts new entity into managed state, schedules INSERT | Creating a new entity |
| Edit managed fields | Dirty checking on already-managed state | Updating specific fields or graph in transaction |
| `em.merge(detached)` | Copies detached/new entity state per merge semantics into managed instance, returns that instance | Controlled sync of detached snapshot |
| `em.remove(managed)` | Marks managed entity for deletion | Deleting an entity |
| `em.refresh(managed)` | Re-reads DB state into managed entity, may discard unflushed changes | Needing to refresh a managed snapshot |
| `em.detach(managed)` | Stops managing one entity, plus cascade DETACH if any | No longer wanting dirty checks on that entity |
| `em.clear()` | Detaches all managed entities in context | Cleaning context after batch/bulk SQL |
| `em.flush()` | Synchronizes pending changes in transaction | Needing SQL emitted before a subsequent step |
| `em.find(Type, id)` | Looks up managed entity by PK in context | Starting a controlled update |

**Do not call `merge` just because you "want to save".** First answer whether the entity you hold is **managed or detached** and whether the input data is **field-level changes** or a **complete snapshot**.

## 22. Transaction Boundaries in Spring Data JPA

In Spring, repository-returned entities are normally used within a transaction managed by `@Transactional`:

```java
@Service
public class ArticleService {

    private final ArticleRepository repository;

    public ArticleService(ArticleRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void rename(Long id, String title) {
        Article article = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Not found"));

        article.changeTitle(title);
        // Managed entity in transaction.
        // Usually no need for repository.save(article).
    }
}
```

This snippet assumes `ArticleRepository extends JpaRepository<Article, Long>` and corresponding Spring imports. When the method executes in a transaction with an appropriate persistence context, `article` stays managed; dirty checking handles changes.

### repository.save() Does Not Mean Immediate UPDATE

Spring Data JPA normally picks `persist` for entities detected as **new**, or `merge` for entities detected as **not new**, based on state detection mechanisms (such as version/ID or `Persistable`). Therefore, a `repository.save(article)` call does not precisely mean "wrote an UPDATE" and does not replace understanding managed vs. detached.

For a managed entity loaded and modified inside a transaction, calling `save` at the end of the method is usually unnecessary. Conversely, if a DTO is turned into an entity carrying an ID and then saved, Spring may call `merge` with **incomplete state**, bringing the risks analyzed above.

### Open EntityManager in View Is No Reason to Confuse State

Some applications keep the persistence context open past the service transaction to support lazy loading in the web layer. This does not make serializing entity graphs directly a safe practice. Transaction boundaries, edit permissions, and fetched data scope still require explicit control. Separating DTOs in the service is usually more predictable.

## 23. Problem of Detached Graphs with Duplicate Identity Instances

A complex graph may contain **two distinct Java objects carrying the same entity type + ID**, for instance:

```text
Article #10
  |
  +-- Comment object A: id = 101
  |
  +-- Comment object B: id = 101
```

For a persistence context, there should be only one managed instance per identity. When merging a graph with multiple distinct detached representations of the same ID, the provider can detect a conflict, throw an exception, or apply its own policy. Hibernate has configuration mechanisms related to entity copies, yet that is **provider-specific** and should not be used to legitimize a contradictory input graph.

Design solutions:

- DTOs accept a child ID at most once in a complete set, unless business rules allow repeated references rather than duplicate entity objects.
- Do not re-instantiate entities with the same ID in multiple places just to update individual fields.
- Use the single managed instance returned by `find`/repository to receive all updates for that identity.
- If a graph is assembled from multiple sources, normalize and detect duplicate IDs before merging.

### Does Entity `equals/hashCode` Help?

A `Set` can deduplicate elements by `equals/hashCode`, yet entity equality when IDs are not yet assigned, when proxies exist, or when versions change is a separate problem. Do not rely on `Set` alone to resolve semantic graph conflicts. Design explicit identity and ID matching in the service.

## 24. Bulk JPQL and Stale Managed/Detached Data

A bulk update like:

```java
em.createQuery(
    "UPDATE Article a SET a.title = :title WHERE a.id = :id"
)
.setParameter("title", "Updated by bulk query")
.setParameter("id", articleId)
.executeUpdate();
```

goes directly to the database without automatically updating managed instances already loaded in the persistence context. If an `Article managed` was loaded earlier, the object may still hold the old title. Merging a stale detached snapshot right after a bulk update can overwrite the new bulk value if version/transaction checks are missing.

When coordinating bulk operations and ORM:

1. Synchronize pending managed changes if needed using `flush`.
2. Execute bulk DML inside the transaction.
3. Refresh or clear the stale context using `refresh`/`clear` when appropriate.
4. Load fresh managed entities before applying subsequent changes.
5. Under strict concurrency, manage `@Version` or conditional SQL because bulk DML does not automatically follow the same dirty checking/versioning rules as normal entity operations.

`clear` does not commit, does not roll back, and does not universally clear second-level caches. Old Java references after `clear` remain detached snapshots.

## 25. When to Choose Which Approach?

| Context | Preferred Approach | Reason |
|---|---|---|
| PATCH title or simple values | Load managed entity and modify fields | Explicit write scope; low risk of overwriting other fields |
| Edit one Comment in an Article | Load managed Comment, verify it belongs to Article and permissions, then edit | No need to merge whole graph |
| Add/remove a child in an aggregate | Managed root + bidirectional helpers | Controls cascade, owning side, orphanRemoval |
| Replace entire subset | Managed graph + diff by ID, version | Clear semantics for each add/edit/delete |
| Offline workflow returning full, trusted entity snapshot with valid version | Can use graph merge with cascade MERGE | Fits merging detached state conceptually |
| API receiving partial JSON with many uneditable fields | DTO command + managed update | Avoids mass assignment and accidental collection deletions |
| Very large graph, changing only a few entities | Query exact entities needing edits; avoid merging whole graph | Reduces SELECTs/dirty checking |
| Batch data import or bulk SQL | Controlled batching, JDBC, or bulk JPQL | Avoids heavy entity graphs and stale contexts |

### Decision Process

```mermaid
flowchart TD
    A["You want to save changes"] --> B{"Is current object managed?"}
    B -->|"Yes"| C["Edit right fields/associations in transaction"]
    C --> D["Dirty checking → flush → commit"]
    B -->|"No"| E{"Is input a complete, trusted detached snapshot?"}
    E -->|"No"| F["Load managed entity by ID"]
    F --> G["Apply controlled DTO/command"]
    G --> D
    E -->|"Yes"| H{"Cascade, version, and collection semantics clear?"}
    H -->|"Not yet"| F
    H -->|"Clear"| I["merge(detached), use managed result"]
    I --> D
```

The diagram is a design guide, not a claim that only one approach is permitted. What matters is **intentionally identifying the entity state and the meaning of input data** before calling persistence APIs.

## 26. Common Errors and Remedies

### Error 1: Calling merge and Continuing to Edit the Argument

```java
em.merge(detached);
detached.changeTitle("Edit further");
```

The argument remains detached. Use `Article managed = em.merge(detached)` and edit `managed`.

### Error 2: Updating a Managed Entity Yet Calling persist Again

```java
Article article = em.find(Article.class, id);
article.changeTitle("New Title");
em.persist(article); // Unnecessary for updates.
```

Instead, edit fields within a transaction and let dirty checking handle it.

### Error 3: Seeing an Entity with an ID and Thinking It Is Managed

`id != null` does not prove state. Use `em.contains(entity)` to check managed status for the current context, and remember new entities can also have application-assigned IDs.

### Error 4: Merging an Entity Constructed from an Incomplete DTO

```java
Article partial = new Article("New Title");
// Populating ID via reflection / setter and merging is not
// a safe pattern for PATCH.
```

The better approach is loading managed `Article` by ID and editing `title`, rather than setting omitted fields to null/empty.

### Error 5: Only Cascading PERSIST Yet Expecting Children to MERGE

`cascade = PERSIST` differs from `cascade = MERGE`. With detached graphs, specify which associations are allowed to cascade MERGE and which fields were actually fetched.

### Error 6: Failing to Sync Both Sides

Changing only the inverse collection while omitting `Comment.article` can cause wrong foreign keys on persist/merge. Use helpers that synchronize both sides.

### Error 7: OrphanRemoval Accidentally Deleting Children

A payload omitting Comments does not necessarily ask to delete Comments. Only perform reconciliation/deletion when the request defines a full set or has an explicit delete command.

### Error 8: Merging a Stale Snapshot Without Version Control

Two users editing the same entity concurrently can cause lost updates without `@Version` or an appropriate concurrency mechanism. Detect conflicts and let business rules decide reconciliation.

### Error 9: Closing EntityManager and Trying to Access Lazy Collections

A detached graph can hold unloaded parts. Use DTO projections/fetching as needed within the transaction, or do not touch lazy fields after detaching.

### Error 10: Believing Merge Only Runs One UPDATE

The provider may need to SELECT root/children, cascade across the graph, create managed copies, and process INSERTs/DELETEs. Inspect actual SQL and measure costs for large graphs.

### Error 11: Calling clear and Continuing to Edit Old References

After `em.clear()`, all old references are detached. Reload managed instances or merge explicitly if you want to continue synchronizing.

### Error 12: Treating Merge as an Access Control Check

JPA does not automatically verify whether a caller is permitted to edit an entity with a given ID. Authorization, allowed fields, tenant scope, and ownership must be enforced before persistence operations.

## 27. Practice Exercises

### Exercise 1 — Demonstrating Dirty Checking

Using the `Article` example, load inside a transaction, call `changeTitle`, and commit without calling `merge`. Use a new `EntityManager` to read back the title and observe the SQL `UPDATE`.

### Exercise 2 — Distinguishing Merge Argument and Result

Load `Article`, close `EntityManager`, change the title, and merge into a new context. Print `em.contains(detached)` and `em.contains(managedCopy)`. After merge, edit both references to different values and predict the committed data.

### Exercise 3 — Evaluating Cascade MERGE

Test the Article–Comment mapping first with `cascade = PERSIST` and then with `cascade = {PERSIST, MERGE}`. Load the graph, detach, change a `Comment`'s message, and merge `Article`. Observe SQL and DB state; explain the role of cascade.

### Exercise 4 — Overwrites from an Incomplete DTO

Design a request containing only `title`. Analyze the risks of converting JSON directly into an `Article` entity and merging. Write a managed-update service that only edits `title`, without affecting `Comments` or other fields.

### Exercise 5 — Deleting Orphans According to Request Semantics

Create an `Article` with three `Comment`s. For a PUT replacing all `Comment`s, send a list containing two IDs; use a helper on the managed `Article` to remove the `Comment` no longer in the list. Contrast with a PATCH changing one `Comment` without deleting the remaining two.

### Exercise 6 — Optimistic Locking Contention

Two `EntityManager`s load the same `Article` at initial version. The first EM commits a change; the second EM tries to commit an old snapshot or merge the old graph. Observe the exception/transaction and build an appropriate conflict error response.

### Exercise 7 — Graph with Lazy Associations

Load `Article` without fetching `Comments`, close the context, and access the lazy collection. Then load `Article` using `JOIN FETCH a.comments` and try again. Explain the difference between an **unfetched** association and an **intentionally empty** collection when designing merge.

### Exercise 8 — Performance of Merging a Large Graph

Create an `Article` with thousands of `Comment`s. Compare updating a title by:

1. Loading managed `Article` and modifying title.
2. Loading the full graph, detaching, modifying title, and merging the entire graph.

Enable SQL logging and measure query count, rows, heap, and elapsed time. Note the provider/version and do not infer results from Java line counts.

### Exercise 9 — Reproducing an Owning-Side Error

Create a new `Article` and `Comment`, adding `Comment` only to the collection without setting `Comment.article`. Observe flush behavior with a `NOT NULL` FK. Fix with `addComment` syncing both sides and re-run.

### Exercise 10 — Blocking Duplicate Identity Graphs

Create a request where the same `Comment` ID appears twice. Write validation rejecting it before merge or reconciliation, and explain why `Set`/`equals` should not be the sole defense layer.

## 28. Self-Check Questions

1. **Does editing a managed entity require `merge`?** No. Dirty checking handles persistent changes in an appropriate transaction.
2. **Does `merge(detached)` turn the argument itself into managed?** No. The returned instance is managed.
3. **Does merging an `Article` automatically merge all `Comment`s?** Only per mapping/cascade semantics such as `MERGE` or `ALL` and graph state.
4. **Which side holds the Article–Comment FK?** `Comment.article` with `@ManyToOne` is the owning side; `Article`'s collection is the inverse side.
5. **Why shouldn't a PATCH DTO missing collections be turned into a detached entity and merged?** It can overwrite fields/collections with missing data or delete orphans unintentionally.
6. **What does `orphanRemoval=true` mean when removing a child?** A child removed from a dependent relationship can be deleted when the provider synchronizes.
7. **How does `@Version` help with stale detached graphs?** Helps detect optimistic locking conflicts instead of silently overwriting.
8. **Does root version automatically protect all Comment changes?** Not to be assumed; consider versioning and policies on the relevant entity/write path.
9. **Does having a non-null ID mean managed?** No. You must evaluate the persistence context and entity state.
10. **Does merge guarantee only one UPDATE statement?** No. There may be SELECT/INSERT/UPDATE/DELETE depending on graph and mapping.
11. **How must `@ManyToOne` and `@OneToMany(mappedBy=...)` be synchronized?** Update both the child reference and parent collection via helpers.
12. **After `clear`, are old references dirty-checked?** No. They are detached.
13. **When should managed update be preferred?** When only a few fields change, permissions/validation apply, or a large graph does not need full merging.
14. **When can graph merge be a reasonable option?** When you have a complete, trusted detached snapshot with clear cascade/version and collection semantics.

**Key takeaway:** **Updating a managed entity** means modifying an object currently inside a persistence context and letting JPA **dirty-check and flush/commit**; no `merge` needed. **Merging a detached graph** with `merge` means copying persistent state from objects outside the context into a **managed copy**, potentially propagating across associations with cascade MERGE, while **the argument stays detached**. When a graph contains collections and relationships, control owning sides, `orphanRemoval`, lazy state, versions, edit permissions, and the difference between **partial PATCH** and **full graph replacement** to prevent unintended data modifications.
