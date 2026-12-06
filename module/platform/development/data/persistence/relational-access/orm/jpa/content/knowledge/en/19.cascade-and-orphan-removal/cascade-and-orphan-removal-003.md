# Applying MERGE When Merging a Detached Graph

In JPA, an entity can be linked to many other entities to form an **object graph**. For instance, a `BlogPost` article has multiple `PostSection` content sections. After loading data and closing the `EntityManager`, both the post and the loaded sections can become **detached**. The application can still modify them in Java, but those changes are not automatically written to the database.

To merge the state of a detached entity into a new persistence context, JPA provides `EntityManager.merge(...)`. When the graph contains related entities, the **`cascade = CascadeType.MERGE`** annotation (or `CascadeType.ALL`) determines **whether merging propagates across that relationship**.

This is an important topic in the **Cascade and orphanRemoval** chapter of *Data Persistence Relational Access ORM JPA*, because a single merge of an entire graph can not only update the root entity, but also update child entities, add new child entities, and—when `orphanRemoval = true` is set—**delete child entities removed from the relationship**.

The goal of this lesson is to understand and apply `MERGE` according to the entity lifecycle, distinguish cascade from fetching, avoid overwriting incomplete graphs, protect relationship ownership rules, and choose a safe approach when an API only needs to update part of the data.

## 1. Scenario: a BlogPost graph that has left the persistence context

Suppose a content management system has:

- `BlogPost`: an article consisting of a title and content sections.
- `PostSection`: a content section belonging to exactly one post.
- The `post_section` table has a foreign key `post_id` pointing to `blog_post.id`.

```mermaid
flowchart TD
    P["BlogPost #10"] --> S1["PostSection #101"]
    P --> S2["PostSection #102"]
    P --> S3["PostSection #103"]
```

An editing session may span multiple stages:

```text
First transaction/context:
    Load BlogPost #10 along with three PostSections
    Close EntityManager
    => Object graph becomes detached

Outside persistence context:
    Change BlogPost title
    Edit Section #101 content
    Remove Section #102
    Add a new Section without an ID

Second transaction/context:
    em.merge(detachedBlogPost)
    => Managed copy of root and MERGE-cascaded nodes
    Flush / commit
    => UPDATE, INSERT, and possibly DELETE orphan
```

If you only call `merge` on `BlogPost` and the relationship to `PostSection` lacks `CascadeType.MERGE`, you cannot assume changes inside the `PostSection` instances will also be merged.

If `CascadeType.MERGE` is present but the graph lacks data or the collection is edited improperly, a single merge can write more changes than intended. Therefore, you must understand the **semantics of detached state** before applying the API.

## 2. Review of entity states related to merge

An entity in JPA can be in common states:

| State | Description | Is dirty checking active? |
|---|---|---|
| **New / transient** | Newly created with `new`, not yet managed | No |
| **Managed** | Belongs to the current persistence context | Yes |
| **Detached** | May have been managed, but no longer belongs to the current context | No |
| **Removed** | Managed entity pending deletion within the transaction | Not treated as a normal updated entity |

Example:

```java
BlogPost post = em.find(BlogPost.class, postId);

System.out.println(em.contains(post)); // true

em.detach(post);

System.out.println(em.contains(post)); // false
```

`detach` does not delete the database record. It only causes the `post` object to no longer be managed by that `EntityManager`. Related sections may remain managed if there is no DETACH cascade; whereas when closing the entire `EntityManager`, managed entities of that context also cease to be managed.

An entity with `id != null` is **not necessarily managed**. A new entity with an application-assigned ID before persist can also be new, not detached.

### Comparing modifying managed entities vs. merging detached ones

```java
// Approach 1: edit an already managed entity.
BlogPost managed = em.find(BlogPost.class, postId);
managed.changeTitle("New Title");
// Dirty checking synchronizes on flush/commit.
```

```java
// Approach 2: having a detached object from another context.
BlogPost detached = ...;

BlogPost managedCopy = em.merge(detached);
// managedCopy belongs to context; detached remains detached.
```

Approach 1 operates on a tracked object. Approach 2 copies the **persistent** state of the source onto a target managed instance. `merge` does not turn the argument object itself into a managed instance.

## 3. Core semantics of EntityManager.merge()

The method:

```java
<T> T merge(T entity);
```

When calling:

```java
BlogPost merged = em.merge(detachedPost);
```

keep six points in mind:

1. `merge` **copies persistent state** from the source into the corresponding managed entity; the argument is not automatically reattached.
2. **The return value** is the managed instance to use for subsequent operations in the current persistence context.
3. The provider may read from the DB, retrieve from the first-level cache, or create an appropriate managed instance to perform the merge.
4. `merge` on the root can propagate to related entities across relationships with `cascade = MERGE` or `ALL`.
5. `merge` is not synonymous with `commit`. Changes synchronize per transaction/flush and only become durable upon successful commit.
6. `merge` is not an arbitrary **upsert** API: new/detached state, ID, version, and whether the DB row exists all affect the outcome; do not use it as a substitute for explicitly determining create vs. update intent.

A common pitfall:

```java
em.merge(detachedPost);
detachedPost.changeTitle("Edited after merge");

// detachedPost is still outside the context;
// edits after merge here are not automatically tracked.
```

What you should do:

```java
BlogPost managedPost = em.merge(detachedPost);
managedPost.changeTitle("Further edit on managed copy");
```

```mermaid
flowchart LR
    D["Detached BlogPost"] -->|"merge"| M["Managed BlogPost copy"]
    M -->|"dirty checking"| F["flush"]
    F --> C["commit"]
    D -.->|"still detached"| D
```

## 4. What exactly is CascadeType.MERGE?

A JPA relationship can declare:

```java
@OneToMany(
    mappedBy = "post",
    cascade = CascadeType.MERGE
)
private List<PostSection> sections;
```

When `em.merge(post)` is called, the merge operation can **cascade from `post` to the `PostSection` instances referenced in an appropriate relationship state**. Each child is merged according to its own identity/state.

Important cascade options:

| Cascade | Propagated operation | Scenario |
|---|---|---|
| `PERSIST` | `persist` | Create a new root and save new children |
| `MERGE` | `merge` | Merge detached graph state |
| `REMOVE` | `remove` | Delete root and propagate deletion to related objects per policy |
| `REFRESH` | `refresh` | Reload related state |
| `DETACH` | `detach` | Detach related entities from context |
| `ALL` | All of the above cascades | Only sensible when related lifecycles strongly depend and all operations fit |

**`CascadeType.PERSIST` does not replace `CascadeType.MERGE`.** A mapping with only PERSIST can add new children when persisting the root, but does not ensure changes on detached children are merged when merging the root.

Conversely, having only MERGE does not make a `persist(root)` call automatically cascade persist to new children.

### Why doesn't every association need MERGE?

A Java graph can contain entities shared across multiple roots, such as:

```text
Order -> Product
BlogPost -> Category
Employee -> Department
```

If a `Product`/`Category`/`Department` is an independent entity, changing its fields should not necessarily happen every time an order/post/employee is merged. Cascade MERGE on a relationship to a shared entity can widen the update scope unintentionally.

**Cascade must follow business ownership of state**, not simply whether one object holds a reference to another.

## 5. How does cascade MERGE differ from orphanRemoval?

The two mechanisms are used together quite often, yet they **solve two different problems**:

- **Cascade MERGE:** when merging the root, should the state of entities related via the association also be merged?
- **`orphanRemoval = true`:** when a dependent child entity is removed from the owning relationship, should the provider remove the child under that lifecycle?

Example:

```java
@OneToMany(
    mappedBy = "post",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE},
    orphanRemoval = true
)
private List<PostSection> sections = new ArrayList<>();
```

Here:

1. `PERSIST` allows creating a new `BlogPost` together with new `PostSection` instances.
2. `MERGE` allows merging section state when the root is detached.
3. `orphanRemoval = true` expresses that a section does not exist independently if removed from the post according to the synchronized managed state.

These are not three different names for one behavior. They combine to form the semantics of **lifecycle management for the whole graph**.

### Impact table

| Use case | MERGE | orphanRemoval |
|---|---|---|
| Edit title of a detached BlogPost and merge | Merges root | Unrelated to deletion |
| Edit content of a detached Section and merge root | Requires cascade MERGE across association | Does not govern editing content |
| Add new Section to detached graph and merge root | Cascade MERGE can create a managed copy of the new child | Does not replace cascade |
| Remove existing Section from collection and merge full graph | Merges collection state | Can result in DELETE of the orphan |
| Call `em.remove(post)` | MERGE does not govern this | Removing parent and dependent child lifecycle must be evaluated separately |
| Want to keep Section after removing from Post | MERGE does not guarantee this | Should not enable orphanRemoval as a dependency model |

Do not use `orphanRemoval = true` as a way to "optimize SQL." It is a **data policy**: when a child is detached from the relationship, the child row can be deleted.

## 6. Running example: BlogPost with multiple PostSections

We will walk through a graph covering all three scenarios:

- The detached root has its title changed.
- A detached section has its text edited.
- An old section is removed from the graph and a new section is added.

To keep saving the graph consistent, the relationship is mapped **bidirectionally**:

```mermaid
erDiagram
    BLOG_POST ||--o{ POST_SECTION : "has"
    BLOG_POST {
        bigint id PK
        varchar title
        bigint version
    }
    POST_SECTION {
        bigint id PK
        bigint post_id FK
        varchar heading
        varchar body
        bigint version
    }
```

`PostSection.post` is the side owning the `post_id` FK via `@ManyToOne`; `BlogPost.sections` with `mappedBy = "post"` is the inverse side. Even when merging the whole graph, Java code must still keep **both sides of the association synchronized** when adding/removing elements.

### 6.1. BlogPost entity

File `src/main/java/demo/BlogPost.java`:

```java
package demo;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderBy;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "blog_post")
public class BlogPost {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    @Version
    private Long version;

    @OneToMany(
        mappedBy = "post",
        cascade = {CascadeType.PERSIST, CascadeType.MERGE},
        orphanRemoval = true
    )
    @OrderBy("id ASC")
    private List<PostSection> sections = new ArrayList<>();

    protected BlogPost() {
        // No-arg constructor for JPA.
    }

    public BlogPost(String title) {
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

    public List<PostSection> getSections() {
        // Read-only for caller; all relationship edits go through helpers.
        return Collections.unmodifiableList(sections);
    }

    public void changeTitle(String newTitle) {
        Objects.requireNonNull(newTitle, "title");
        if (newTitle.isBlank()) {
            throw new IllegalArgumentException("Title cannot be blank");
        }
        this.title = newTitle;
    }

    public void addSection(PostSection section) {
        Objects.requireNonNull(section, "section");

        BlogPost previous = section.getPost();
        if (previous != null && previous != this) {
            throw new IllegalArgumentException(
                "Section already belongs to another post");
        }

        for (PostSection current : sections) {
            if (current == section) {
                section.linkTo(this);
                return;
            }
        }

        sections.add(section);
        section.linkTo(this);
    }

    public void removeSection(PostSection section) {
        Objects.requireNonNull(section, "section");

        Iterator<PostSection> iterator = sections.iterator();
        while (iterator.hasNext()) {
            if (iterator.next() == section) {
                iterator.remove();

                if (section.getPost() == this) {
                    section.linkTo(null);
                }
                return;
            }
        }
    }
}
```

Key characteristics:

- `BlogPost` has a database-generated ID and a `@Version` field.
- `@OneToMany` declares **`cascade = {PERSIST, MERGE}`**: sufficient for the two use cases of creation and merging in the example, without automatically adding `REMOVE` just because MERGE is desired.
- `orphanRemoval = true` is chosen **intentionally** because sections are components of the post, not shared entities.
- `getSections()` returns an unmodifiable view; calling code must use `addSection`/`removeSection` to keep both sides consistent.
- `@OrderBy("id ASC")` gives saved sections a clearer order when reloaded; it is **not** a manually sortable business order column. If drag-and-drop positioning is needed, design a separate position field.
- Helpers compare using `==` to properly handle the **same instance**, even when two new entities both have `id == null`. This is an example helper pattern, not prescribing a universal `equals/hashCode` contract for all entities.

### 6.2. PostSection entity

File `src/main/java/demo/PostSection.java`:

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
@Table(name = "post_section")
public class PostSection {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "heading", nullable = false, length = 120)
    private String heading;

    @Column(name = "body", nullable = false, length = 4000)
    private String body;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "post_id", nullable = false)
    private BlogPost post;

    protected PostSection() {
        // JPA constructor.
    }

    public PostSection(String heading, String body) {
        changeHeading(heading);
        changeBody(body);
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public BlogPost getPost() {
        return post;
    }

    public String getHeading() {
        return heading;
    }

    public String getBody() {
        return body;
    }

    public void changeHeading(String value) {
        Objects.requireNonNull(value, "heading");
        if (value.isBlank()) {
            throw new IllegalArgumentException(
                "Heading cannot be blank");
        }
        this.heading = value;
    }

    public void changeBody(String value) {
        this.body = Objects.requireNonNull(value, "body");
    }

    // Package-private: helper on BlogPost coordinates both sides.
    void linkTo(BlogPost post) {
        this.post = post;
    }
}
```

`PostSection.post` is the **owning side** governing the FK. Modifying only `BlogPost.sections` without updating `section.post` can lead to wrong FK SQL or `NOT NULL` errors.

`@Version` on section helps detect conflicts when editing the same section's content concurrently. You must not assume the root's version protects **every field update across all sections** in every provider/mapping.

### 6.3. Conceptual schema

An equivalent schema for the mapping:

```sql
CREATE TABLE blog_post (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE post_section (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    post_id BIGINT NOT NULL,
    heading VARCHAR(120) NOT NULL,
    body VARCHAR(4000) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT fk_post_section_post
        FOREIGN KEY (post_id) REFERENCES blog_post(id)
);

CREATE INDEX idx_post_section_post_id
    ON post_section(post_id);
```

This is illustrative SQL. A JPA provider may emit different DDL for data types, constraint names, and identity columns. In production, use independently managed migrations/schemas and explicitly define FKs, indexes, and versions.

## 7. Configuring a Java SE environment to run

Example file layout:

```text
merge-graph-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/demo/
        │   ├── BlogPost.java
        │   ├── PostSection.java
        │   └── Main.java
        └── resources/META-INF/
            └── persistence.xml
```

The example uses Java 17, Jakarta Persistence 3.1, Hibernate ORM 6.x, and H2 for illustration. The versions below are an example dependency set, not a claim of the latest releases.

File `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>merge-graph-demo</artifactId>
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

    <persistence-unit name="postsPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.BlogPost</class>
        <class>demo.PostSection</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:postsdb;DB_CLOSE_DELAY=-1"/>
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

The `drop-and-create` setting **can delete data** and should only be used in learning/test environments. Never apply it to a database containing real data.

## 8. Java SE program: merging a graph with edited, added, and removed children

File `src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import java.util.List;

public class Main {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("postsPU");

        try {
            Long id = createPost(emf);

            BlogPost detachedGraph = loadDetachedGraph(emf, id);

            // Edit root while detached.
            detachedGraph.changeTitle("Edited post");

            // Data was fetched and sorted by ID.
            List<PostSection> sections = detachedGraph.getSections();

            // Edit section #1.
            sections.get(0).changeBody("Updated content");

            // Remove section #2 from root's relationship.
            detachedGraph.removeSection(sections.get(1));

            // Add a new section (no ID yet).
            detachedGraph.addSection(
                new PostSection("New section", "New content"));

            mergeDetachedGraph(emf, detachedGraph);
            printResult(emf, id);
        } finally {
            emf.close();
        }
    }

    private static Long createPost(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();

                BlogPost post = new BlogPost("Initial post");
                post.addSection(new PostSection(
                    "Section A", "Content A"));
                post.addSection(new PostSection(
                    "Section B", "Content B"));

                // CascadeType.PERSIST handles the new sections.
                em.persist(post);

                tx.commit();
                return post.getId();
            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static BlogPost loadDetachedGraph(
            EntityManagerFactory emf, Long id) {

        EntityManager em = emf.createEntityManager();
        try {
            // JOIN FETCH so the collection is fully initialized
            // before closing EntityManager.
            return em.createQuery(
                    """
                    SELECT DISTINCT p
                    FROM BlogPost p
                    LEFT JOIN FETCH p.sections
                    WHERE p.id = :id
                    """,
                    BlogPost.class
                )
                .setParameter("id", id)
                .getSingleResult();
        } finally {
            em.close();
        }
    }

    private static void mergeDetachedGraph(
            EntityManagerFactory emf, BlogPost detached) {

        EntityManager em = emf.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();

                BlogPost managed = em.merge(detached);

                System.out.println("Detached managed? "
                    + em.contains(detached));    // false
                System.out.println("Result managed? "
                    + em.contains(managed));     // true

                // From this point on, if further edits are needed, use managed.
                managed.changeTitle("Edited and saved post");

                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static void printResult(
            EntityManagerFactory emf, Long id) {

        EntityManager em = emf.createEntityManager();
        try {
            BlogPost post = em.createQuery(
                    """
                    SELECT DISTINCT p
                    FROM BlogPost p
                    LEFT JOIN FETCH p.sections
                    WHERE p.id = :id
                    """,
                    BlogPost.class
                )
                .setParameter("id", id)
                .getSingleResult();

            System.out.println("Title: " + post.getTitle());
            System.out.println("Section count: "
                + post.getSections().size());

            for (PostSection section : post.getSections()) {
                System.out.println(
                    section.getHeading() + ": " + section.getBody());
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

A successful run may output:

```text
Detached managed? false
Result managed? true
Title: Edited and saved post
Section count: 2
Section A: Updated content
New section: New content
```

Database-generated IDs may vary. Additional Hibernate/H2 logs may appear. `@OrderBy("id ASC")` sorts saved sections by ID on load; therefore, in the example, the first corresponds to `Section A` and the second is `Section B`.

### Step-by-step analysis

**Stage 1 — Persist new graph.** The new `BlogPost` has two new `PostSection` instances. `cascade = PERSIST` allows `em.persist(post)` to propagate to both children. The helper ensures `PostSection.post` points to the root so FKs are written accurately.

**Stage 2 — Load completely before detaching.** `LEFT JOIN FETCH p.sections` brings the sections into the graph. Closing the `EntityManager` causes both the root and the managed sections to no longer be managed in that context.

**Stage 3 — Modify the detached graph.** Java code changes the title, edits one section, removes the other section, and adds a new section. These changes **do not automatically run SQL**.

**Stage 4 — Merge into a new context.** `em.merge(detached)` returns the managed root. `CascadeType.MERGE` helps merge the related sections, including the edited old section's content and the new section in the graph.

**Stage 5 — Orphan deletion and commit.** Because the root after merge no longer has a relationship with the removed section and the mapping specifies `orphanRemoval = true`, the provider can delete the removed section row when synchronizing managed state. Commit succeeds only if all commands and constraints are valid.

**Stage 6 — Verification read.** Querying again shows the updated title, the retained/edited old section, the newly created section, and the removed section no longer belonging to the post.

This is an **educational example per the stated mapping/provider**, not a promise of fixed SQL statement ordering across all JPA providers.

## 9. Observing SQL: merging a whole graph is not just an UPDATE on the root

On a graph like the example, the provider may need:

- `SELECT` to look up the root and its corresponding children.
- `UPDATE blog_post` when the title changed.
- `UPDATE post_section` for the modified existing section.
- `INSERT INTO post_section` for the new section.
- `DELETE FROM post_section` for the orphan.
- `version` checks when `@Version` is present.

A conceptual SQL sequence:

```sql
SELECT * FROM blog_post WHERE id = ?;
SELECT * FROM post_section WHERE post_id = ?;

UPDATE blog_post
SET title = ?, version = ?
WHERE id = ? AND version = ?;

UPDATE post_section
SET body = ?, version = ?
WHERE id = ? AND version = ?;

INSERT INTO post_section
    (post_id, heading, body, version)
VALUES (?, ?, ?, ?);

DELETE FROM post_section
WHERE id = ? AND version = ?;
```

Do not deduce exact query counts or SQL ordering solely from the number of Java calls: persistence context/cache, flush mode, ID strategy, dirty checking, cascade, and dialect all play a part. If a graph is very large, `merge` may have to process many entities and collection snapshots, even when the business operation only edits one field on the root.

### When the graph is too large

If a post has tens of thousands of sections or complex relationships, you should not always load/merge the entire graph just to change a title. Use a managed update on the exact field needing changes, or query specifically for the child to edit.

```java
BlogPost managed = em.find(BlogPost.class, postId);
managed.changeTitle(newTitle);
// No need to load or merge all PostSections.
```

`CascadeType.MERGE` expresses the **capability to propagate merge operations**; it does not require every use case to use graph merging.

## 10. Must use the merge result instead of the detached argument

A common mistake:

```java
BlogPost detached = loadDetachedGraph(...);
detached.changeTitle("Title A");

BlogPost managed = em.merge(detached);

// Wrong if you expect the following change to auto-save:
detached.changeTitle("Title B");
```

After the merge call, the `detached` argument remains detached, so new changes on it are not automatically dirty-checked.

Right:

```java
BlogPost managed = em.merge(detached);
managed.changeTitle("Title B");
```

This also applies to **child entities**. The provider can create managed copies for sections. Do not keep references to detached `PostSection` instances and continue editing them after merge assuming they were reattached.

If you need to find a corresponding child after merge:

```java
Long sectionId = detachedSection.getId();

PostSection managedSection = em.find(
    PostSection.class, sectionId);

managedSection.changeBody("Further edited content");
```

This example applies to an **existing** child with a stable ID. For a new child without an ID yet, access the managed graph or use the processed result returned by the service; do not assume the input new object was assigned an ID by cascade merge.

## 11. Why missing cascade MERGE can drop changes on children

Try changing the mapping to:

```java
@OneToMany(
    mappedBy = "post",
    cascade = CascadeType.PERSIST
)
private List<PostSection> sections;
```

After loading and detaching:

```java
BlogPost detached = ...;
detached.changeTitle("Title changed");
detached.getSections().get(0)
    .changeBody("Section changed");

BlogPost managed = em.merge(detached);
```

`BlogPost` can be merged, but `CascadeType.PERSIST` **does not automatically cascade the MERGE operation** to `PostSection`. Do not treat this as a reliable path to update detached section content.

Distinguish two aspects:

- **Relationship** reference state is handled by JPA according to merge semantics.
- Persistent state **inside the related entity** is only cascade-merged when the mapping allows it.

For a detached child without cascade MERGE, the provider may maintain an appropriate reference to the child's managed identity, yet **does not have to copy its modified fields**.

If the business logic needs to edit sections, there are two clear approaches:

1. Use `cascade = MERGE`/`ALL` on a truly dependent relationship, then merge a complete and trusted graph.
2. Load the `PostSection` needing edits as a managed entity and invoke mutating methods directly in a transaction, without merging the root.

### Should we enable ALL so we don't forget MERGE?

Do not do so reflexively. `ALL` also includes `REMOVE`, `REFRESH`, and `DETACH`. On relationships with shared entities, it can cause unexpected deletion/detachment side effects.

For example, a `BlogPost` linked to an independent `Author`: merging a post should not necessarily be allowed to edit the author's personal details. A `@ManyToOne Author` relationship usually does not need cascade MERGE, unless business rules explicitly establish ownership.

## 12. Adding a new child entity to a detached graph

Suppose the root and existing sections already have IDs, and the application adds a new section:

```java
BlogPost detachedPost = ...;

PostSection newSection = new PostSection(
    "Addendum",
    "Created after context closed"
);

detachedPost.addSection(newSection);
// newSection.getId() == null before being saved.
```

When calling:

```java
BlogPost managed = em.merge(detachedPost);
```

and the association has cascade MERGE, JPA handles the new child through **merge semantics**: creating/obtaining an appropriate managed instance for the new child and scheduling an INSERT in the transaction. This behavior can occur when merging a graph containing both new and detached nodes.

**Distinction:**

- `em.persist(newSection)` puts **`newSection` itself** into managed state.
- `em.merge(newSection)` returns **a managed copy** of `newSection`; the original new object does not itself become managed.
- Cascade MERGE from root to a new child follows merge semantics, not meaning the caller directly persisted that exact instance.

### When should a new child be created on a managed root?

For typical web API/service transactions, this approach is simpler:

```java
BlogPost managed = em.find(BlogPost.class, postId);

managed.addSection(
    new PostSection("New section", "New content")
);

// Cascade PERSIST/dependent relationship and provider
// handle the new child per mapping on sync.
```

Be careful: **do not rely on the idea that "having cascade PERSIST means a new child is saved in every case" without considering state/mapping and flush**. In Hibernate, persist/flush on a managed parent with appropriate cascade can process the new child; a transparent option in the service is `em.persist(newSection)` after linking, or designing appropriate aggregate creation. Observe SQL to be sure for your project's mapping/provider.

If the explicit goal is creating a new section, creating it directly inside a transaction with a managed root is usually easier to control than merging the entire graph just to add one element.

## 13. Removing elements and orphanRemoval in a detached graph

This is where data loss happens most easily.

Suppose the database has:

```text
BlogPost #10
  - Section #101
  - Section #102
  - Section #103
```

An editor loads the full graph, then deliberately removes `#102`:

```java
detachedPost.removeSection(section102);
```

If the full graph is then merged and the mapping has `orphanRemoval = true`, the merged relationship state can result in `#102` being treated as an orphan in the **managed graph** and deleted on flush.

This is intentional **deletion semantics**, not merely "removing from a display list."

### What happens if the collection lacks data because of the API?

Suppose a client sends JSON:

```json
{
  "id": 10,
  "title": "New title",
  "sections": [
    {"id": 101, "heading": "Section A", "body": "..."},
    {"id": 103, "heading": "Section C", "body": "..."}
  ]
}
```

There are at least two interpretations:

- **PATCH:** the client only sends sections needing edits, omitting `#102` because it did not change.
- **PUT/replace:** the client sends the **complete** list; the absence of section `#102` means a deletion request.

If you convert a PATCH payload into a detached graph and merge it as a **full snapshot**, the omitted section can be deleted when `orphanRemoval=true`. **Never infer "omitted = delete" unless the API defines it that way.**

### Orphan removal vs. cascade REMOVE

- `CascadeType.REMOVE` relates to propagating `em.remove(parent)` to related entities.
- `orphanRemoval=true` relates to a dependent child being **detached from the relationship**.
- `CascadeType.MERGE` relates to copying state when merging.

For example: to delete `Section #102` while keeping `BlogPost #10`, use the helper to remove the section on an appropriately managed/merged graph; `cascade REMOVE` by itself does not mean "removing an element from the collection deletes the child row."

### Do not transfer a child between two parents via remove/add when orphanRemoval is true

If `PostSection` is allowed to transfer to another `BlogPost`, removing it from the old parent may cause it to be marked for deletion as an orphan. A transferable-ownership model should **not set orphanRemoval to true** on the transferable relationship, or must use a dedicated data workflow aware of the semantics.

## 14. Unloaded lazy state differs from an empty collection

A detached graph is **not necessarily complete**. `BlogPost.sections` may be declared LAZY and remain uninitialized when the EntityManager closes:

```java
BlogPost post = em.find(BlogPost.class, postId);
em.close();

// If sections is lazy and unloaded:
post.getSections().size(); // May fail with Hibernate.
```

Under JPA merge semantics, the provider **must not merge unfetched lazy fields/associations**. However, this does not mean every `null` field or empty collection in an **object manually constructed from a DTO** is treated as "unfetched."

| State | Meaning |
|---|---|
| Lazy association of detached entity truly **unfetched** | JPA provider must respect unloaded state during merge |
| Association fetched, containing all 3 children | Complete snapshot at read time |
| Association fetched, app explicitly removes 1 child | Can be a genuine relationship change |
| DTO omits `sections` field, app constructs entity with default empty list | No JPA metadata indicating this field is "unfetched" |
| Client sends `"sections": []` | May mean delete all if API defines replace; must not assume so on PATCH |
| Detached graph is stale and DB just gained a new section from another request | Merging snapshot can conflict with new updates; needs version/concurrency policy |

Therefore, when merging a graph, you should:

1. Know where the graph was loaded from and which associations were fetched.
2. Specify whether the request is a PATCH or a full replace.
3. Avoid deserializing JSON straight into entities to merge when fields are not allowed to be edited.
4. Have optimistic locking or a policy preventing deletion of newly added data from other users.
5. For large collections, prefer updating individual entities/relationships rather than loading and merging the whole thing.

## 15. Controlling optimistic locking when merging stale graphs

A detached graph can be held for seconds, minutes, or longer. Meanwhile, another transaction may edit the root or a child.

Suppose:

```text
T1: load BlogPost #10 version = 4
    load PostSection #101 version = 2
    close EntityManager

T2: edit Section #101, commit -> version = 3

T1: edit Section #101 based on version = 2
    call merge(detachedPost)
```

With `@Version` on `PostSection`, the provider should detect the optimistic locking conflict at the appropriate point (merge, flush, or commit) and may throw `OptimisticLockException` or a framework-translated exception.

**Do not proceed to commit by ignoring conflicts.** The failed transaction must roll back; if retrying, open a new transaction, load the fresh state, and reapply the **business intent** after confirming it can be reconciled.

### Is root version enough?

Do not assume so. A section can be updated without the root's version incrementing in all mappings/providers. If the business requires **the entire post and sections to be guarded as one aggregate**, design concurrency at the right level:

- `@Version` on both root and child when individual elements can be edited independently.
- Optionally use locks or intentionally increment root version when collection/child changes must be serialized.
- Or apply API versioning/ETag protocols and appropriate transaction locking.
- Verify conflicts with tests using two EntityManagers/transactions.

**MERGE does not automatically resolve stale data conflicts** merely because it operates on a graph.

## 16. Graphs with multiple objects sharing an identity

A graph might contain two distinct Java objects of the same entity type with the same primary key:

```text
BlogPost #10
   |
   +-- PostSection object A (id = 101)
   |
   +-- PostSection object B (id = 101)
```

A JPA persistence context should manage only **one managed instance per identity**. When merging a graph containing multiple detached copies with the same ID but differing states, the provider may raise an error or apply provider-specific handling. Hibernate has configuration options regarding entity copies on merge, yet you should not rely on them to legitimize conflicting input data.

Measures:

- Validate that the request does not contain the same section ID twice.
- For internal graphs, keep one object representing each identity.
- Do not create separate detached entities for individual fields to edit and mix them into the same graph.
- Use a single managed instance as the target for all changes to the same entity.
- Do not rely on `Set` to catch all duplicates, because `equals/hashCode` on new/detached entities requires careful design.

## 17. The owning side still determines the foreign key during merge

In a bidirectional relationship:

```java
// Inverse side (parent).
@OneToMany(mappedBy = "post", cascade = CascadeType.MERGE)
private List<PostSection> sections;

// Owning side (child).
@ManyToOne
@JoinColumn(name = "post_id")
private BlogPost post;
```

`PostSection.post` is the owning side because the `post_id` FK resides on the child table. Adding a child only to `post.sections` while forgetting to set `child.post` creates an **inconsistent object graph**.

```java
// Wrong idea example, if getter returned a mutable collection:
post.getSections().add(newSection);
// newSection.getPost() is still null.
```

In the sample code, the getter is unmodifiable; you must call:

```java
post.addSection(newSection);
```

After the call, both sides reflect the corresponding state:

```text
post.sections contains newSection
newSection.post == post
```

Similarly, `removeSection` removes from the list and clears the child's reference to accurately express child detachment. Do not expect `merge` to automatically infer missing edits on the owning side.

**Cascade does not replace relationship rules.** `CascadeType.MERGE` only controls merge propagation; database FKs, `mappedBy`, and domain methods still must be right.

## 18. Why does MERGE on ManyToMany require careful thought?

Do not blindly copy the BlogPost–PostSection pattern onto `@ManyToMany` between `Student` and `Course` or `User` and `Role`. In many-to-many relationships, both sides usually have independent lifecycles.

Example:

```java
@ManyToMany
@JoinTable(
    name = "student_course",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses = new HashSet<>();
```

If `Course` is a shared entity:

- Do not enable `CascadeType.ALL` by default; in particular, `REMOVE` poses the risk of deleting a shared Course.
- When adding/removing a course for a student, the goal is usually updating the **join table**, not deleting the Course record.
- There is no equivalent `orphanRemoval` to treat a Course removed from one student as an entity to delete from the DB.
- Cascade MERGE to Course should only be used if the use case is truly allowed to update Course state when merging Student, which is usually false for enrollment models.

If the link itself has metadata (enrollment date, grade, status), consider an intermediate `Enrollment` entity with two `@ManyToOne` relationships, then pick cascades per actual lifecycle.

## 19. Comparison with updating a managed graph

When a request only modifies a single section, the simpler approach is usually:

```java
EntityTransaction tx = em.getTransaction();
try {
    tx.begin();

    PostSection section = em.find(
        PostSection.class, sectionId);

    if (section == null) {
        throw new IllegalArgumentException("Section not found");
    }

    // Check authorization and that section belongs to postId.
    if (!section.getPost().getId().equals(postId)) {
        throw new IllegalArgumentException("Wrong post");
    }

    section.changeBody(newBody);

    // No need to merge already managed PostSection or BlogPost.
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
}
```

Advantages:

- No need to construct or merge a large graph.
- Which fields are edited is explicit.
- No risk of interpreting an absent collection in the request as a child deletion request.
- Easy to check per-section update permissions.
- Optimistic locking on the exact `PostSection` can be applied.

**When does merging a detached graph still make sense?** When the application has a complete, trusted entity snapshot, a policy for updating multiple elements at once, understands cascade/version/orphanRemoval, and wants to merge state according to those semantics.

### Quick comparison

| Criterion | Managed update | Merge detached graph |
|---|---|---|
| Starting object | Already managed in transaction | Detached outside context |
| Main operation | Call domain methods then dirty checking | `merge(detached)`, use managed result |
| Editing one field | Concise and clear scope | Potentially unnecessary work |
| Editing multiple detached children | Must load/find each child or managed root | Can cascade MERGE across association |
| Adding new child | `addSection` and appropriate persist/cascade | Cascade MERGE handles new node per merge semantics |
| Removing child | Call explicit remove helper | Easily mistaken if snapshot is incomplete |
| Optimistic lock | Applies to corresponding managed entity | Must verify versions of detached snapshots |
| Mass assignment risk | Low when using controlled DTOs | High if merging entities built directly from requests |

## 20. Designing PATCH and PUT APIs without accidentally deleting sections

### PATCH — edit only requested fields

Example payload:

```json
{
  "title": "Updated title"
}
```

Omitting `sections` means **do not modify the collection**. Implement via managed update:

```java
BlogPost post = em.find(BlogPost.class, postId);
post.changeTitle(request.title());
```

Do not construct a fake `BlogPost` with `id`, `title`, and `sections = []` and merge it. An object reconstructed from a DTO **does not carry the "unfetched lazy" metadata** of a real JPA-fetched entity.

### PUT — replace the entire section set with explicit rules

Example:

```json
{
  "title": "Fully updated post",
  "sections": [
    {"id": 101, "heading": "Section A", "body": "New A"},
    {"id": null, "heading": "New section", "body": "New content"}
  ]
}
```

If the API defines `sections` as the **complete list**, you can reconcile against the managed graph:

1. Load all existing sections of the post in the transaction.
2. Validate no duplicate input IDs and that every existing ID belongs to that post.
3. Update sections with IDs.
4. Add new sections via `post.addSection(...)`.
5. Remove old sections absent from the payload via `post.removeSection(...)`.
6. Rely on `orphanRemoval=true` to delete orphans on flush/commit.

This is business-level **reconciliation**, which can be clearer and safer than merging an under-specified detached graph.

### Example DTO and reconciliation algorithm

```java
public record SectionInput(
        Long id, String heading, String body) {}

public record ReplacePostRequest(
        String title, List<SectionInput> sections) {}
```

A service method invoked inside a transaction:

```java
public void replaceSections(
        BlogPost managedPost, ReplacePostRequest request) {

    Objects.requireNonNull(request.sections(), "sections");
    managedPost.changeTitle(request.title());

    Map<Long, PostSection> existing = managedPost.getSections()
        .stream()
        .filter(s -> s.getId() != null)
        .collect(Collectors.toMap(
            PostSection::getId, s -> s));

    Set<Long> retained = new HashSet<>();

    // Prefer validating the entire request before mutating if possible.
    for (SectionInput input : request.sections()) {
        if (input.id() == null) {
            managedPost.addSection(
                new PostSection(input.heading(), input.body()));
            continue;
        }

        PostSection section = existing.get(input.id());
        if (section == null) {
            throw new IllegalArgumentException(
                "Section does not belong to post: " + input.id());
        }
        if (!retained.add(input.id())) {
            throw new IllegalArgumentException(
                "Duplicate section id");
        }

        section.changeHeading(input.heading());
        section.changeBody(input.body());
    }

    List<PostSection> snapshot =
        new ArrayList<>(managedPost.getSections());

    for (PostSection section : snapshot) {
        if (section.getId() != null
                && !retained.contains(section.getId())) {
            managedPost.removeSection(section);
        }
    }
}
```

`Map`, `Set`, `HashSet`, `List`, `ArrayList`, `Objects`, and `Collectors` must be imported. This snippet illustrates the algorithm, assuming `managedPost` and its collection were loaded inside the transaction, and needs transaction/authorization/version checks added in a real service.

When the number of sections is very large, avoid fetching everything just to update a few rows. In that case, use repository queries by ID, targeted add/delete commands, or a different association/entity design.

## 21. Merge in Spring Data JPA: understanding repository.save()

In Spring Data JPA, code often writes:

```java
BlogPost saved = repository.save(post);
```

`save` is not a direct SQL UPDATE command. Spring Data JPA typically identifies **new** entities to call `persist`, or entities considered **not new** to call `EntityManager.merge`.

Therefore, if passing a detached graph to `save`:

- The root may take the `merge` path.
- Cascade MERGE still depends on JPA mapping.
- The entity returned by `save` must be used if continuing edits inside the persistence context.
- Orphan removal and collection semantics still matter.
- Do not deserialize a JSON request straight into an entity and call `save` if the payload is only a PATCH.

For a managed entity loaded inside a Spring `@Transactional` service, changing a field and finishing the transaction usually does not require calling `repository.save` again:

```java
@Service
public class PostService {

    private final BlogPostRepository repository;

    public PostService(BlogPostRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void rename(Long postId, String title) {
        BlogPost post = repository.findById(postId)
            .orElseThrow(() ->
                new IllegalArgumentException("Post not found"));

        post.changeTitle(title);
        // Dirty checking on transaction flush/commit.
    }
}
```

This is a Spring snippet; it requires `BlogPostRepository extends JpaRepository<BlogPost, Long>` and corresponding `@Service`/`@Transactional` imports. Do not call `em.getTransaction()` inside a service managed by a Spring transaction manager.

### Can @Transactional rescue an incomplete payload?

No. A transaction only commits/rolls back DB changes per boundary. If code asks to merge a bad graph or unintentionally deletes orphans, the transaction will **atomically commit the wrong business result**. Therefore, validate inputs, edit permissions, and graph semantics before merging.

## 22. Managing errors and transactions during merge

A `merge` call or flush/commit can fail because:

- A detached entity contains an outdated ID/version, causing an optimistic locking conflict.
- A foreign key, unique constraint, or `NOT NULL` constraint is violated.
- The graph contains entities with duplicate identities or invalid relationships.
- The provider cannot handle an association state or transient node under the mapping.
- DB lock timeout, deadlock, or lost connection occurs.
- Cascade traverses a graph with an invalid node and the error surfaces at merge/flush.

Java SE pattern:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        BlogPost managed = em.merge(detached);

        // Perform any needed edits on managed.
        managed.changeTitle("Title after merge");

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

When a transaction fails, do not attempt to keep working with the same persistence context as if its state were still reliable. Roll back and create a new transaction/context if retrying, especially after constraint violations.

### Retrying after an optimistic lock error

If the detached graph is stale, **do not retry by infinitely merging the exact same stale snapshot**. A safer retry needs to:

1. Load fresh state from the DB in a new transaction.
2. Determine what the user is authorized to update and which fields they intend to change.
3. Verify whether the change is still valid given the new state.
4. Reapply the business change or ask the user to reconcile the conflict.
5. Commit after passing version/concurrency checks.

## 23. Can detached graphs cross layers or systems?

Yes, but you must understand the implications:

- JPA entities should not be treated as **stable DTOs** over HTTP or a message broker.
- Lazy proxies and uninitialized collections may fail to serialize, or serializing them may load a huge graph.
- A Java object sent to another process does not carry its persistence context, transaction, connection, or permissions.
- JPA object shapes can change when refactoring mappings, breaking API contracts.
- Clients might tamper with IDs, versions, or associations that the service disallows.

When communicating outside a service/process, use DTOs/commands with an explicit schema, required IDs and versions, and strict control over editable fields. Inside a new transaction, load the needed managed graph slice and apply the command.

Merging detached graphs is better suited for **trusted internal workflows** with clear snapshot provenance and well-designed mapping/version/cascade rules.

## 24. Common mistakes with cascade MERGE

### Mistake 1: Having only PERSIST yet expecting detached children to merge

```java
@OneToMany(mappedBy = "post", cascade = CascadeType.PERSIST)
private List<PostSection> sections;
```

This is not a cascade MERGE configuration. If you want to merge child state via the root, deliberately add `CascadeType.MERGE` or update each child via managed updates.

### Mistake 2: Calling merge yet continuing to edit the detached argument

```java
em.merge(post);
post.changeTitle("After merge");
```

The `post` object remains detached. Use `BlogPost managed = em.merge(post)` and continue editing `managed`.

### Mistake 3: Thinking merge is a single UPDATE

A graph can trigger SELECTs, multiple child UPDATEs, new child INSERTs, and orphan DELETEs. Do not infer performance from a single `merge` line.

### Mistake 4: Removing a child from the collection without synchronizing the owning side

`BlogPost.sections` is only the inverse side. Use a helper to clear `PostSection.post` at the same time as removing the element.

### Mistake 5: Reassigning an orphaned child to another parent

With `orphanRemoval=true`, a removed child can be marked for deletion. If transferring parents is needed, redesign the lifecycle and mapping.

### Mistake 6: Enabling ALL on shared entities

`CascadeType.ALL` includes REMOVE. For example, Order–Product or Student–Course have shared target entities that should not be cascade-deleted merely because a root is deleted.

### Mistake 7: Treating a PATCH payload like PUT

JSON omitting a section does not mean deleting the section. Do not turn an incomplete DTO into a detached graph and merge it as a full snapshot.

### Mistake 8: Thinking an empty collection always means unfetched lazy

An empty collection in a deserialized object is not the same as an unfetched lazy association on a JPA-managed entity. Rely only on explicit data structure semantics.

### Mistake 9: Merging multiple objects with the same ID

Two detached copies of the same Section can cause conflicts or provider-dependent undefined state. Normalize identities before merging.

### Mistake 10: Deleting orphans while forgetting audit/history

If a Section needs history retention or soft deletion, `orphanRemoval=true` defaults toward **deleting the entity**, and does not automatically become a history archival or business soft-delete workflow.

### Mistake 11: Thinking the root's version protects every section

Versioning should be placed and applied at the level of entities actually modified; design an aggregate concurrency strategy if multiple transactions modify the collection concurrently.

### Mistake 12: Calling merge after the context is marked rollback-only

If a transaction has already failed, calling merge again will not make it committable. Handle rollback and start a new context.

## 25. Decision workflow for whether to merge an entire graph

Before an `em.merge(detachedRoot)` call, ask:

| Question | If the answer is unclear |
|---|---|
| Is the root detached from a prior persistence context, or built manually from a DTO? | Identify state provenance; prefer managed updates for DTOs |
| Which associations are allowed to cascade MERGE? | Define per lifecycle and edit authority on related entities |
| Did the graph fetch **completely** the collections being modified? | Fetch exactly what is needed or update partially on a managed graph |
| Does an omitted element in a collection mean delete or unchanged? | Distinguish PATCH from PUT/replace APIs |
| Can the child exist independently outside the parent? | Evaluate orphanRemoval and cascade REMOVE |
| Which entities have `@Version`? | Design optimistic locking on root/child per invariants |
| Are there two objects with duplicate identity in the graph? | Normalize and reject conflicting data |
| Are there new children and are owning sides right? | Use helpers syncing both sides; control cascade |
| Is the graph very large? | Query/edit individual entities; avoid full-graph merge for small edits |
| Are audit, authorization, and tenant scope needed? | Check before merge; do not rely on JPA for authorization |
| Have transaction boundaries been defined? | Merge/flush/commit within proper transaction; roll back on error |

### Suggested flowchart

```mermaid
flowchart TD
    A["Need to update data"] --> B{"Entity already managed?"}
    B -->|"Yes"| C["Use domain helpers / setters"]
    C --> G["Dirty checking + commit"]
    B -->|"No"| D{"Is it a complete, trusted detached graph?"}
    D -->|"No"| E["Load managed by ID"]
    E --> F["Apply DTO/command with validation"]
    F --> G
    D -->|"Yes"| H{"Cascade MERGE + orphan policy + version clear?"}
    H -->|"Not yet"| E
    H -->|"Clear"| I["merge(root), use managed result"]
    I --> G
```

There is no rule that "detached graphs must always be merged." The goal is **business correctness**, not using as much cascade as possible.

## 26. Practice exercises

### Exercise 1 — Observing the merge copy and detached argument

Run the `BlogPost` example. Before and after `merge`, print:

```java
System.out.println(em.contains(detachedPost));
System.out.println(em.contains(managedPost));
```

Explain why the argument remains detached while the return value is managed.

### Exercise 2 — Removing cascade MERGE

Change the mapping to `cascade = CascadeType.PERSIST`, load and detach the graph, edit both the root and a section, then merge the root. Observe the DB result and provider SQL. Explain why fields of a detached child cannot be expected to merge without MERGE.

### Exercise 3 — MERGE without orphanRemoval

Disable `orphanRemoval`, ensuring the FK/relationship semantics allow a child to detach from its parent or define an explicit delete operation. Remove a section and merge. Compare with `orphanRemoval=true`; explain why merely removing from a collection does not automatically equate to DB deletion when orphanRemoval is false.

### Exercise 4 — Adding a new child to a detached graph

After closing the EntityManager, add `new PostSection(...)` to the graph, call merge, and print the ID of the new object before/after alongside the ID of the corresponding managed child. Explain the difference between `merge` and `persist` for new instances.

### Exercise 5 — PATCH API without losing sections

Create a DTO containing only `title`. Load the managed BlogPost and update title via setter. Verify all sections remain after commit. Then explain the risk of constructing a new entity from the DTO and calling merge.

### Exercise 6 — PUT replacing the whole collection

Create a BlogPost with three sections. Send a request replacing the list with one existing section and one new section. Write reconciliation using helpers, identifying which sections get UPDATEd, INSERTed, and DELETEd due to orphanRemoval.

### Exercise 7 — Optimistic lock conflict on child

Use two EntityManagers. T1 loads PostSection and detaches. T2 edits that section and commits. T1 edits its detached copy and merges the containing graph; observe the exception/version and write a conflict-handling flow.

### Exercise 8 — Graph with two detached copies of the same ID

Create two objects representing the same `PostSection.id` with different content in a simulated graph. Analyze why `Set` cannot be relied on as the sole resolution mechanism and propose validation rejecting duplicate IDs.

### Exercise 9 — Unfetched LAZY state

Load BlogPost without fetching `sections`, close the EntityManager, then merge the root after editing only the title. Compare with `LEFT JOIN FETCH` loading sections and the application deliberately removing one section. Explain the difference between an **unfetched association** and a **removed element**.

### Exercise 10 — Updating one section without merging the graph

Write a transaction that only calls `em.find(PostSection.class, id)` and updates `body`. Compare SQL count, loaded entity count, and clarity of change scope against loading/merging the entire BlogPost graph.

### Exercise 11 — Cascade on a shared relationship

Design many-to-many `Student–Course`. Explain why `CascadeType.ALL` and orphan removal like "delete Course when Student unlinks" are inappropriate. Propose an `Enrollment` entity when the relationship carries metadata.

### Exercise 12 — Protecting update authorization

Simulate a user submitting another user's `postId` with a graph containing Sections from multiple posts. Write checks for tenant, owner, and verifying each section belongs to the right post before applying updates. Explain why merge does not enforce authorization automatically.

## 27. Self-check questions

1. **What is `CascadeType.MERGE` used for?** Propagating the merge operation from the merged entity to related entities along associations configured with cascade.
2. **Is `CascadeType.PERSIST` enough for merging detached children?** No. PERSIST and MERGE are distinct operations.
3. **What is the return value of `em.merge(detached)`?** A managed instance holding the merged state per JPA semantics.
4. **After merging, does the detached argument become managed?** No.
5. **Does MERGE guarantee emitting only a single UPDATE?** No. Multiple SELECTs/INSERTs/UPDATEs/DELETEs can occur depending on graph and mapping.
6. **What does `orphanRemoval=true` relate to?** Deleting a dependent child entity when removed from the relationship per JPA semantics.
7. **Why must a missing section in PATCH not automatically mean delete?** Because the request only sends changed data; omission does not mean a remove command.
8. **Is an unfetched lazy association merged as an empty collection?** No. JPA has semantics for unfetched attributes; an object manually built from an empty DTO is a different matter.
9. **Where is the owning side of `@OneToMany(mappedBy="post")`?** `PostSection.post` with `@ManyToOne` and `@JoinColumn`.
10. **How does `@Version` help when merging a detached graph?** Detects conflicts when an old snapshot is used for updates.
11. **Does having `@Version` only on the root always protect every child change?** No. Versioning and locking must be considered on the corresponding entities.
12. **When should `CascadeType.ALL` be avoided?** When an association points to an independent/shared entity or some cascades like REMOVE do not fit the domain.
13. **Do you need to merge a managed root after editing its fields?** Usually not; dirty checking handles it within the transaction.
14. **Why shouldn't you arbitrarily transfer a child between two roots when orphanRemoval is true?** The removed child may be treated as an orphan to delete, conflicting with transferring ownership.
15. **When should managed updates be preferred?** When an API only edits a few fields, the graph is large, fine-grained authorization is needed, or the payload is not a full snapshot.
16. **How should errors after merge at flush/commit be handled?** Roll back the transaction; do not keep using the failed context as if everything were consistent.
17. **Does adding a new child via cascade MERGE keep the input object itself managed?** No; merge creates/returns managed state, while the input object is not automatically attached.
18. **Why are unique/FK constraints needed even if the Java graph is synchronized?** Because the database also serves concurrency and writers outside JPA.

**Takeaway:** **`CascadeType.MERGE`** lets `EntityManager.merge(detachedRoot)` **propagate persistent state merging** to cascade-configured related entities, while **`orphanRemoval=true`** governs the deletion lifecycle of children removed from the relationship. `merge` returns a **managed copy** rather than reattaching the argument; merging a graph can involve UPDATEs, INSERTs, and DELETEs. Only merge a graph when you clearly understand **loaded state, ownership, collection semantics, versioning, and edit permissions**; for partial update requests, **loading managed entities and updating specific fields** is usually the clearer choice.
