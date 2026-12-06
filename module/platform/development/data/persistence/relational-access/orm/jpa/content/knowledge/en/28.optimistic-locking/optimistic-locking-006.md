# Evaluating Conflicts When Merging Detached Entities

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge group:** Optimistic Locking

An entity can be loaded into an editing form by a user, become **detached** when the persistence context closes, and then be submitted back for saving minutes later. In the meantime, another transaction may have modified that very record. Simply calling **`EntityManager.merge(...)`** without understanding the versioning mechanism can overwrite newer data or handle errors at the wrong time.

**Optimistic locking** with **`@Version`** enables JPA to recognize an update based on a stale version. When merging a detached entity carrying a stale version, the provider must perform appropriate version checking under the JPA contract. A conflict may be reported via **`OptimisticLockException`** at **`merge`**, **`flush`**, or **`commit`**; never assume the exception is always thrown on the `merge` line itself.

~~~text
T0  Database Article#42: version=7, title="Intro", body="Old"
T1  User A reads Article#42 version=7 then closes EntityManager
T2  User B reads Article#42 version=7
T3  B changes title and commits → database version=8
T4  A edits body on detached Article version=7
T5  A calls merge(detached)
T6  JPA checks version: 7 no longer matches 8
T7  OptimisticLockException at merge/flush/commit
T8  A's transaction rolls back; B's change is preserved
~~~

**`merge` does not mean treating the old object's data as the latest source of truth.** At the same time, `@Version` is no magic wand: other write paths such as native SQL, bulk JPQL, or stored procedures may fail to update versions according to ORM rules unless explicitly designed.

This lesson walks through entity lifecycles, version snapshots, `merge` mechanics, exception timing, field-overwrite risks, cascades and relationships, DTO-based editing APIs, retries, transactions, and testing with two real transactions.

## 1. Distinguishing detached, managed, and merge

### 1.1. Basic states

| State | Meaning | Dirty checking? |
|---|---|---|
| New/transient | Java object not yet persisted | No |
| Managed | Managed by a persistence context | Yes |
| Detached | Has persistence identity, no longer managed | No |
| Removed | Marked for deletion within context | Per JPA remove lifecycle |

Example:

~~~java
EntityManager em = emf.createEntityManager();
Article article = em.find(Article.class, 42L);
em.close();

// article is still a Java object, now detached.
// Mutating fields here does not automatically create an UPDATE.
~~~

An entity becomes detached via **`em.detach(entity)`**, **`em.clear()`**, **`em.close()`**, or when the corresponding context ends. It still retains its ID, version, and previously loaded persistent attributes.

### 1.2. Merge consolidates state into a managed target

~~~java
Article detached = ...;
Article managed = em.merge(detached);
~~~

Meaning:
- **`detached`** is the source object, and remains detached after merge.
- **`managed`** is the returned object managed in the active persistence context.
- JPA merges the source's state into a managed entity with the same identity or a managed copy.
- If a managed target with the same identity already exists in the context, JPA can reuse that target.
- SQL UPDATE may be emitted only at flush/commit.
- On an entity with `@Version`, the provider must safeguard version consistency.

Avoid writing:

~~~java
em.merge(detached);
detached.rename("Further edit", Instant.now());
// detached is still not dirty-checked.
~~~

Instead write:

~~~java
Article managed = em.merge(detached);
managed.rename("Further edit", Instant.now());
~~~

If `merge` detects a conflict and throws an exception, a managed result may not be returned at all.

### 1.3. Merge does not equal commit

**Merge** consolidates state into the persistence context. **Flush** synchronizes pending changes with the database within the transaction. **Commit** finalizes the transaction. Any step can fail, and none is synonymous with the next.

~~~text
detached
   |
   v
EntityManager.merge
   |
   +-- validate identity/version/state per provider
   |
   v
managed target with pending changes
   |
   v
flush → SQL UPDATE ... WHERE id=? AND version=?
   |
   v
commit or rollback
~~~

### 1.4. Optimistic locking protects snapshots

A detached object carrying version **V** indicates the client edited based on snapshot V. If the DB record is now V+1, the application must treat this as a stale edit rather than silently overwriting.

Optimistic locking is a **detection** mechanism, not an automatic reconciliation algorithm for two edits. It does not diff text, know user intent, or synthesize a merged result.

## 2. Example entity `Article` with `@Version`

Example using Jakarta Persistence and the `articles` table.

~~~java
package com.example.content;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "articles")
public class Article {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(name = "body", nullable = false, length = 10000)
    private String body;

    @Column(nullable = false)
    private Instant modifiedAt;

    protected Article() {}

    public Article(String title, String body, Instant now) {
        rename(title, now);
        rewriteBody(body, now);
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getTitle() { return title; }
    public String getBody() { return body; }
    public Instant getModifiedAt() { return modifiedAt; }

    public void rename(String nextTitle, Instant now) {
        if (nextTitle == null || nextTitle.isBlank()) {
            throw new IllegalArgumentException("Blank title");
        }
        title = nextTitle.trim();
        modifiedAt = Objects.requireNonNull(now);
    }

    public void rewriteBody(String nextBody, Instant now) {
        if (nextBody == null || nextBody.isBlank()) {
            throw new IllegalArgumentException("Blank content");
        }
        body = nextBody;
        modifiedAt = Objects.requireNonNull(now);
    }
}
~~~

**No public setter for `version`.** Applications must not set version arbitrarily just to bypass concurrency checks. Let JPA/the provider manage this attribute when using managed entities.

### 2.1. Illustrative PostgreSQL schema

~~~sql
CREATE TABLE articles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    body VARCHAR(10000) NOT NULL,
    modified_at TIMESTAMPTZ NOT NULL
);
~~~

DDL is illustrative. Real migrations must align with the provider, especially version initialization on INSERT. Do not assume version always starts at 0 on every system; subsequent examples denote the initial version as **V**.

### 2.2. Why use `Long`?

Numeric versions make reasoning clear:
- A successful managed update generally increments version.
- SQL writes condition on `oldVersion`.
- Stale snapshots are easy to identify.
- Versions can travel inside DTOs or controlled ETags.

JPA supports specification-defined version types; not all types support manual `+ 1` arithmetic. This article uses `Long` consistently.

### 2.3. `modifiedAt` does not replace `@Version`

| Field | Purpose |
|---|---|
| `id` | Entity identity |
| `version` | Optimistic lock token |
| `title`/`body` | Business state being merged |
| `modifiedAt` | Business timestamp |

Using `modifiedAt` timestamps alone to detect conflicts risks resolution collisions, clock drift, and out-of-band ORM writes. For JPA optimistic locking, use **`@Version`**.

### 2.4. Entities and DTOs differ

- **Detached `Article`**: holds identity, persistent state, and snapshot version.
- **`ArticleEditRequest`**: client-sent data, possibly containing only a few fields.
- **Managed `Article`**: tracked by JPA within the current transaction.

Do not construct an `Article` from JSON containing only ID/title and call `merge` if other fields are missing; NULL or stale state may be merged unintentionally.

## 3. Progression of two concurrent editors

### 3.1. Conflict timeline

~~~text
Initial database:
Article#42 {title="Intro", body="Old", version=7}

A loads then detaches:
A_article {title="Intro", body="Old", version=7}

B loads, edits title:
B_article {title="New intro", body="Old", version=7}

B flushes/commits:
Database {title="New intro", body="Old", version=8}

A edits body on detached:
A_article {title="Intro", body="A content", version=7}

A merges:
Stale snapshot version=7 while DB version=8
→ optimistic conflict
→ rollback A
~~~

A and B may edit different fields and still conflict. `@Version` typically protects the **entity-row snapshot** rather than comparing whether “different fields were touched.”

### 3.2. A reads and leaves the persistence context

~~~java
EntityManager emA = emf.createEntityManager();
Article detachedA;

try {
    emA.getTransaction().begin();

    detachedA = emA.find(Article.class, articleId);

    emA.getTransaction().commit();
} finally {
    emA.close();
}

Long originalVersion = detachedA.getVersion();
detachedA.rewriteBody("Content A", Instant.now());
~~~

This is a resource-local `EntityManager` example. In Spring, `EntityManager` is typically framework-managed; never call `begin`/`commit` manually on an injected transaction-scoped `EntityManager`.

### 3.3. B edits and commits in another context

~~~java
EntityManager emB = emf.createEntityManager();

try {
    emB.getTransaction().begin();

    Article articleB =
        emB.find(Article.class, articleId);

    articleB.rename("Title B", Instant.now());

    emB.getTransaction().commit();
} finally {
    emB.close();
}
~~~

When the update succeeds, JPA handles checking/incrementing the version. Do not write code manually setting version on entity B.

### 3.4. A merges the stale copy

~~~java
EntityManager emMerge = emf.createEntityManager();

try {
    emMerge.getTransaction().begin();

    Article managed = emMerge.merge(detachedA);

    // May fail right at merge, at flush, or at commit.
    emMerge.flush();

    emMerge.getTransaction().commit();
} catch (RuntimeException ex) {
    if (emMerge.getTransaction().isActive()) {
        emMerge.getTransaction().rollback();
    }
    throw ex;
} finally {
    emMerge.close();
}
~~~

With a stale detached version, the provider must prevent the stale edit from committing under `@Version`. The exception may be wrapped at the transaction/framework layer; do not rely exclusively on one exact exception class from a single line.

### 3.5. Database after rollback

After the optimistic conflict and rollback:
- B's committed change is preserved.
- A's uncommitted changes are discarded.
- A's transaction must not continue attempting to “force save” the same stale instance.
- Reload fresh state in a new transaction/persistence context before deciding to retry or reconcile.

## 4. Timing of `OptimisticLockException`

### 4.1. At `merge`

The provider can read the current target and compare versions:

~~~java
Article managed = em.merge(detached);
// May throw OptimisticLockException here.
~~~

### 4.2. At `flush`

The provider can defer SQL until flush:

~~~java
Article managed = em.merge(detached);
em.flush();  // May detect version mismatch here.
~~~

**Flush does not equal commit**. SQL statements may run, yet the transaction can still roll back.

### 4.3. At `commit`

Without an explicit flush:

~~~java
Article managed = em.merge(detached);
transaction.commit(); // May fail at flush/commit.
~~~

In Spring `@Transactional`, commit is normally performed by the interceptor **after the method body returns**. Therefore a try/catch wrapping only `em.merge` inside the method may miss commit-time errors.

### 4.4. Mistake: catching errors only at `merge`

~~~java
try {
    em.merge(detached);
} catch (OptimisticLockException ex) {
    // Insufficient if the exception only surfaces at flush/commit.
}

em.flush();
transaction.commit();
~~~

Handle errors at a boundary enclosing the entire transaction. Use Spring exception translation and controller advice / service callers where appropriate.

### 4.5. Possible exception types

| Layer | Possible error types |
|---|---|
| Jakarta Persistence | `OptimisticLockException` |
| Transaction commit | `RollbackException` with related cause |
| Spring | `OptimisticLockingFailureException` or `ObjectOptimisticLockingFailureException` |
| Provider | Provider-specific stale object/row exception, wrapped |
| Database | Deadlocks, serialization errors, or other constraint errors—not identical to optimistic conflicts |

Do not classify solely by string error message matching. Inspect the cause chain and appropriate API exception translation.

### 4.6. Rollback when one entity conflicts

Suppose a transaction updates Article#1 and Article#2. Article#2 hits an optimistic conflict; uncommitted changes to Article#1 must also roll back as part of the same transaction.

Do not claim “Article#1 saved successfully” merely because its SQL UPDATE ran before flush threw an exception.

### 4.7. Successful flush is still not confirmation

Commit can still fail due to deferred constraints, connection drops, lock/isolation issues, or other transaction failures. Report success to users only after the transaction boundary completes cleanly.

## 5. Detached source vs. managed result after merge

### 5.1. The input object stays detached

~~~java
Article detached = obtainDetachedArticle();
Article managed = em.merge(detached);

System.out.println(em.contains(detached)); // false
System.out.println(em.contains(managed));  // true
~~~

**`obtainDetachedArticle`** is an illustrative helper that must be defined in your project/test when used. The managed result returned by `merge` shares the same persistent identity, yet **is not necessarily the same Java reference** as the detached source.

To make further edits, edit **`managed`**:

~~~java
Article managed = em.merge(detached);
managed.rename("Title after merge", Instant.now());
~~~

Do not edit `detached` assuming dirty checking tracks it.

### 5.2. Detached version does not auto-update

~~~text
Before successful merge:
    detached.version = 7

After managed update and commit:
    database.version = 8
    managed.version  = 8 (with numeric @Version)
    detached.version may still = 7
~~~

The detached source holds the old snapshot. Reusing it for another merge could look stale. To return a new version token to a client, read from the saved/committed state in a valid transaction, not from the detached source's version.

### 5.3. An already-managed target can have stale data copied over it

~~~java
Article managed = em.find(Article.class, id);
managed.rename("Fresh edit from service", now);

Article result = em.merge(detachedWithSameId);
~~~

JPA can merge detached state directly onto the existing managed target in the context. If `detached` holds an old title, merging can **overwrite the title edit just made in memory** even when the database version did not change. This is an operation-ordering conflict **within the same persistence context**, not automatically prevented by `@Version`.

### 5.4. Classifying conflicts

| Situation | What happens | Protection mechanism |
|---|---|---|
| Detached V, DB V+1 | Snapshot is no longer current | `@Version`, `OptimisticLockException` |
| Detached same V, managed target already mutated field | Can overwrite in memory | Service/domain flow design |
| A edits body, B edits title from V | Row-level conflict after first commit | `@Version` + business resolution |
| Native SQL alters DB without bumping version | May fail to detect stale snapshot | Unified policy across all write paths |
| DTO missing fields built into entity and merged | Can copy NULL/stale state | DTO patch + managed update |
| Stale child graph version | Conflict may occur on child | Child `@Version` + cascade/flush |

**Optimistic locking only detects version-based conflicts**; it does not automatically reconcile every scenario where users are unhappy with merge results.

## 6. SQL version checks and limits of `@Version`

### 6.1. Illustrative SQL

Suppose DB Article#42 has `version=7` and a managed update must write. Logical SQL typically looks like:

~~~sql
UPDATE articles
SET title = ?,
    body = ?,
    version = 8
WHERE id = 42
  AND version = 7;
~~~

If no row has `version=7`, an optimistic-lock-compliant update must not silently overwrite `version=8`. The provider detects this and raises an error.

This is illustrative; providers may update only dirty columns, use bind parameters, or apply alternative version strategies.

### 6.2. Version does not auto-increment on every `merge` call

If `merge` produces no persistent state change needing an UPDATE, do not assert that **every `merge` necessarily increments version**. Optimistic locking ties to entity updates and specific lock modes, not merely calling an API method.

### 6.3. Do not let clients increment version manually

Incorrect:

~~~java
// Do not expose APIs like this to bypass conflicts:
detached.setVersion(detached.getVersion() + 1);
em.merge(detached);
~~~

Version is **a marker of the read snapshot**. Allowing users to set it to the current value just to pass verification breaks stale-update detection.

### 6.4. Native SQL outside ORM

~~~sql
UPDATE articles
SET body = 'Body from another job'
WHERE id = 42;
~~~

If that writer does not increment version, a detached entity at `version=7` may be treated as valid even though the DB body changed. Align policies across all write paths: ORM, native SQL, stored procedures, bulk updates, triggers, and other applications.

With numeric versions, a SQL CAS pattern is:

~~~sql
UPDATE articles
SET body = :new_body,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
~~~

Callers must check the affected row count and transaction, never assuming JPA checks/increments versions for native queries automatically.

### 6.5. Bulk JPQL UPDATE is also a separate write path

~~~java
em.createQuery(
    "update Article a set a.title = :title where a.id = :id"
)
.setParameter("title", "New title")
.setParameter("id", id)
.executeUpdate();
~~~

Even targeting a single ID, this is **bulk DML**: it does not automatically apply managed-entity `@Version` behavior or synchronize Java instances. If optimistic locking is needed, specify the version predicate/increment explicitly or choose a managed update.

### 6.6. `modifiedAt` does not replace concurrency tokens

Timestamps can collide due to resolution, be omitted by some writers, or suffer clock skew. Use **`@Version`** for clear locking semantics; `modifiedAt` is for auditing and display.

## 7. Row-level vs. field-level conflicts

### 7.1. Two people editing two different fields

~~~text
Base version=7:
    title="Intro"
    body="Old"

A sets body="A body" on detached version=7.
B sets title="B title" and commits version=8.

A merges version=7 → conflict.
~~~

Why doesn't JPA automatically merge into B's title + A's body? A's detached object may carry **both the old title and the new body**:

~~~text
A detached:
    title="Intro"    (old)
    body="A body"    (A edited)
    version=7
~~~

Copying all of A into the DB without a version check would **lose B's title**. JPA does not know A only intended to edit `body`.

### 7.2. Three-way reconciliation

Conflict resolution can compare:

| Field | Base V=7 | A wants | Current DB V=8 |
|---|---|---|---|
| `title` | Intro | Intro (unchanged) | B title |
| `body` | Old | A body | Old |

If A's intent is clear and the DB did not alter `body`, the application can attempt:
1. Keep `title` from the DB;
2. Apply A's `body`;
3. Write onto the managed `Article` at the current version;
4. Commit; optimistic locking still guards against a third writer.

If both A and B edited `body`, define a clear policy: reject, prompt the user to choose, or perform domain-specific merging. **Never assume last-write-wins is safe.**

### 7.3. A detached entity cannot express full intent

`title="Intro"` in the detached source could mean:
- The user intentionally reverted `title` to `"Intro"`;
- Or `title` was never touched since the form opened.

To resolve conflicts at field level, retain a **base snapshot or list of modified fields**. Patch DTOs usually express intent much better than full detached entities.

### 7.4. Provider-specific dirty optimistic locking

Hibernate and some ORMs provide optimistic locking extensions based on dirty or all columns in certain mappings. Do not assume such features are part of the portable JPA `@Version`/`merge` contract; configure and test them explicitly. This lesson focuses on optimistic row versioning.

## 8. Optimistic vs. pessimistic locking differences

### 8.1. Optimistic does not lock the database during user input

User A can keep a form open for 20 minutes without holding DB locks. User B can still commit during that time; when A saves, version checking detects the conflict.

That is why optimistic locking fits long-lived web interactions—not because it guarantees “nobody will ever edit at the same time.”

### 8.2. Pessimistic locking

~~~java
Article article = em.find(
    Article.class, id,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

The database can hold a lock until the transaction ends per DB/driver behavior. Never hold a transaction open while a user types in a form just to avoid optimistic conflicts.

### 8.3. `OPTIMISTIC` and `OPTIMISTIC_FORCE_INCREMENT`

~~~java
Article article = em.find(
    Article.class, id,
    LockModeType.OPTIMISTIC
);
~~~

~~~java
em.lock(
    article,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
~~~

**`OPTIMISTIC`** requests version verification for a managed entity under JPA. **`OPTIMISTIC_FORCE_INCREMENT`** requests advancing the version per contract to guard cases needing explicit revision marking, such as coordinated updates. Neither can make **an already-stale detached object** valid.

### 8.4. Selection table

| Use case | Tool to consider |
|---|---|
| Users editing long forms | `@Version` + conflict response |
| Short managed entity edit in transaction | Standard `@Version` |
| Write lock needed during short transaction | `PESSIMISTIC_WRITE` |
| Verifying version of a read entity | `OPTIMISTIC` |
| Must deliberately advance version | `OPTIMISTIC_FORCE_INCREMENT` |
| Atomic update with `expectedVersion` | Conditional UPDATE / CAS |

## 9. Transactions after conflict

### 9.1. Roll back and do not continue using the failed transaction

~~~java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    Article result = em.merge(detached);
    em.flush();

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

`OptimisticLockException` usually marks the transaction for rollback. After a conflict:
- Roll back the transaction;
- Do not continue editing/saving in the same failed transaction;
- Do not trust managed objects' state inside the rolled-back context;
- Reload the fresh version in a new transaction/context if resolution is needed.

### 9.2. Do not blindly retry with the same detached source

Semantically wrong:

~~~java
for (int i = 0; i < 3; i++) {
    try {
        em.merge(stale);
    } catch (OptimisticLockException ex) {
        // Retry the exact same stale object in the same transaction?
    }
}
~~~

If source version=7 and DB version=8, retrying the exact same source yields nothing new. Moreover, the transaction may already be rollback-only.

To retry properly:
1. Roll back and create a new transaction;
2. Load the current version;
3. Check business changes/intent;
4. Apply resolution policy;
5. Commit and handle potential subsequent conflicts.

### 9.3. Classifying errors at the application layer

Optimistic conflicts differ from:
- FK/UNIQUE/CHECK constraint violations;
- Validation errors;
- Serialization failures / deadlocks;
- Resource not found;
- Authorization denied.

Never turn all exceptions into “someone else modified this.” In Spring, expect translated exceptions such as `ObjectOptimisticLockingFailureException`; in plain JPA, expect `OptimisticLockException` or `RollbackException` with a corresponding cause.

### 9.4. HTTP responses for conflicts

- **`409 Conflict`** suits many APIs rejecting stale edits due to domain/version conflicts.
- **`412 Precondition Failed`** suits **`If-Match`** when a version/ETag precondition fails.
- **`404 Not Found`** or matching policy if the row was deleted.
- **`403 Forbidden`** if the user lacks access rights.

Do not treat 0 affected rows from a conditional update as always 409: it could be permissions, status, version, or a missing resource.

### 9.5. Publish success only after commit

If the transaction rolls back after the service already sent an email/webhook saying “article updated,” external side effects and database state diverge. When notifications are required:
- Write an event/outbox record in the same transaction;
- Publish after commit with proper retries/idempotency;
- Do not treat `merge`/`flush` or returning from a method body as commit.

## 10. Spring Data JPA: `save` and `saveAndFlush`

### 10.1. `save` may call `merge`

~~~java
Article saved = articleRepository.save(detached);
~~~

Spring Data chooses `persist` or `merge` based on its new-entity detection strategy. For existing detached entities, `save` usually routes through `merge`. **`saved`** is the reference to use within context; do not assume **`saved == detached`**.

### 10.2. `saveAndFlush` is not commit

~~~java
Article saved = articleRepository.saveAndFlush(detached);
~~~

Can force SQL version checking early at flush, yet the transaction can still roll back or fail at commit. Never return HTTP 200 solely because `saveAndFlush` did not throw right on that line.

### 10.3. Spring transaction interceptor

~~~java
@Service
public class ArticleService {
    private final ArticleRepository repository;

    public ArticleService(ArticleRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Article editDetached(Article detached) {
        return repository.save(detached);
    }
}
~~~

This snippet illustrates mechanics, **not the best API for JSON clients**. Commit-time exceptions may be thrown by Spring's transaction interceptor **after the method body has returned**; place error handling at the proper boundary.

### 10.4. Use `EntityManager.merge` only when truly needed

Many web applications do not need to merge detached entities from requests. For PATCH/PUT:
- Accept a request DTO containing `expectedVersion`;
- Load the current managed entity by ID;
- Verify `expectedVersion`;
- Call domain methods for changed fields;
- Flush/commit;
- Return the new version.

This avoids accidentally copying stale values in fields the client never meant to change. The next section builds a complete example.

## 11. Safer API: `expectedVersion` and managed entities

An HTTP request should not construct a detached entity with missing fields from JSON and call `merge` by default. Explicitly design **which object is edited**, **which version the client read**, and **which fields actually changed**.

### 11.1. Return version in the DTO when opening the edit form

~~~java
public record ArticleView(
    Long id,
    Long version,
    String title,
    String body
) {
    public static ArticleView from(Article article) {
        return new ArticleView(
            article.getId(),
            article.getVersion(),
            article.getTitle(),
            article.getBody()
        );
    }
}
~~~

GET Article#42 version=7:

~~~json
{
  "id": 42,
  "version": 7,
  "title": "Intro",
  "body": "Old body"
}
~~~

Client keeps `version=7` as a snapshot token and must not increment it before saving.

### 11.2. Request editing only the title

~~~java
public record RenameArticleRequest(
    Long expectedVersion,
    String newTitle
) {}
~~~

This request omits `body` because the client **is not asking to change `body`**. That is a big difference from building an `Article` with `body=null` and merging.

### 11.3. Service managed update with version precondition

~~~java
@Service
public class ArticleEditService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public ArticleView rename(
            long articleId,
            long expectedVersion,
            String newTitle) {

        Article article = em.find(
            Article.class, articleId);

        if (article == null) {
            throw new ArticleNotFoundException(articleId);
        }

        if (!Objects.equals(
                article.getVersion(),
                expectedVersion)) {
            throw new ArticleConflictException(
                articleId,
                expectedVersion,
                article.getVersion()
            );
        }

        article.rename(newTitle, Instant.now());
        em.flush();

        return ArticleView.from(article);
    }
}
~~~

**`ArticleNotFoundException`** and **`ArticleConflictException`** are custom application exceptions to define, not JPA APIs. Required imports include Spring `Service`/`Transactional`, Jakarta `PersistenceContext`/`EntityManager`, `Objects`, and `Instant`.

### 11.4. Why is explicit `expectedVersion` needed?

If a service simply loads the current version:

~~~java
Article current = em.find(Article.class, id);
current.rename(request.newTitle(), now);
~~~

JPA manages version **from when the server read it**, unaware that the client prepared the request from an older version minutes ago.

The client sends an edit from `version=7`, while DB is already `version=8`; without comparing `expectedVersion`, the server succeeds on managed `version=8` and **overwrites someone else's intended change**.

### 11.5. Why is the Java check alone insufficient?

Suppose:
1. Server A reads DB `version=8`.
2. Client `expectedVersion=8` passes check.
3. Server B commits, moving DB to `version=9`.
4. A flushes update from managed `version=8`.

Here **`@Version` on the SQL update** still catches the newer writer. The Java precondition protects against stale forms *before the operation*, while the JPA version check protects against races *after the server read*.

### 11.6. PATCH does not equate `null` with absent

A request:

~~~json
{
  "expectedVersion": 7,
  "title": "New title"
}
~~~

differs from:

~~~json
{
  "expectedVersion": 7,
  "title": "New title",
  "body": null
}
~~~

An absent field can mean “keep unchanged,” while a `null` field can mean “clear” or “invalid.” Use command DTOs, field-presence semantics, or JSON Patch appropriately. Never blindly copy `null` fields onto managed entities.

### 11.7. Authorization

If the entity belongs to an owner/tenant, the service must authenticate that the user is allowed to edit the Article before disclosing `currentVersion` or content details. `@Version` is not an access-control filter.

## 12. `ETag` and `If-Match` in HTTP

Versions can be represented as ETags so clients send conditional requests.

### 12.1. GET returns ETag

~~~http
HTTP/1.1 200 OK
ETag: "article-42-v7"
Content-Type: application/json

{"id":42,"title":"Intro","body":"Old body"}
~~~

### 12.2. PATCH sends `If-Match`

~~~http
PATCH /articles/42
If-Match: "article-42-v7"
Content-Type: application/json

{"title":"New title"}
~~~

The server checks the precondition, loads the managed `Article`, applies only the requested field change, and lets `@Version` guard flush/commit.

### 12.3. Precondition conflict

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{"code":"ARTICLE_VERSION_CONFLICT"}
~~~

**412** fits failed `If-Match`. If the API uses an `expectedVersion` body field instead of HTTP preconditions, **409 Conflict** usually fits. Depending on policy, **404** fits missing resources and **403** fits insufficient permissions.

### 12.4. ETag does not replace SQL version checks

If the server compares ETag and then runs a native UPDATE without a version condition, another writer can slip in between the check and the UPDATE. **ETag is the HTTP contract**, while **`@Version`/CAS** protects the transaction at the DB.

### 12.5. Do not auto-merge all edits to different fields

A stale ETag can be rejected even if A and B edited different fields. To reconcile at field level, define an explicit policy and base snapshot. ETags do not perform three-way merges automatically.

## 13. Cascade merge and conflicts on entity graphs

When `Article` has a relationship to `Sections`, merging the root can cascade to children if configured.

### 13.1. Child `ArticleSection` has its own version

~~~java
@Entity
@Table(name = "article_sections")
public class ArticleSection {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "article_id", nullable = false)
    private Article article;

    @Column(nullable = false)
    private String heading;

    @Column(nullable = false, length = 5000)
    private String content;

    protected ArticleSection() {}

    public Long getId() { return id; }
    public Long getVersion() { return version; }

    public void rewrite(String nextContent) {
        if (nextContent == null) {
            throw new IllegalArgumentException("Content null");
        }
        content = nextContent;
    }
}
~~~

Added to `Article`:

~~~java
@OneToMany(
    mappedBy = "article",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE
    },
    orphanRemoval = true
)
private List<ArticleSection> sections =
    new ArrayList<>();
~~~

These are illustrative mapping snippets, not two complete entity classes in a single Java file. `List`/`ArrayList` imports and bidirectional relationship helpers are needed.

### 13.2. `CascadeType.MERGE`

~~~java
Article managed = em.merge(detachedArticle);
~~~

With cascade `MERGE`, linked `ArticleSection` states can be merged under JPA rules. If a detached section carries `version=4` while the DB section is already `version=5`, an optimistic conflict can arise **on the child**, not just on the root.

### 13.3. Root version does not protect all child updates by default

`Article.version` might not increment for every separate `ArticleSection` edit, depending on mapping/operation/provider. Do not deduce that one `@Version` on the root automatically catches all deep edits across the object graph.

Design clearly:
- Does `Section` have its own `@Version`?
- Can `Section` be edited independently?
- Does adding/removing a `Section` count as changing the root aggregate?
- Must `Article.version` be forced to increment when children change?
- Do editors receive snapshots at Article level or Section level?

### 13.4. Without cascade MERGE

If an association omits cascade `MERGE`, do not expect merging the root to automatically update detached children. Manage child states explicitly in the service or configure cascades per business rules.

Never add `CascadeType.ALL` casually just to merge children: `ALL` also includes `REMOVE` and other lifecycle behaviors.

### 13.5. Detached children stay detached

Merging a graph creates/finds managed targets. Source child references can remain detached; mutating them after `merge` does not automatically dirty-check them.

## 14. Collections, `orphanRemoval`, and unfetched LAZY attributes

### 14.1. Replacing a collection is not a PATCH

A reads `Article` with Sections `[S1, S2]`. B adds `S3`. A sends the old detached snapshot `[S1, S2]` and merges. If the app treats the source collection as final state with `orphanRemoval`/cascades, membership may be altered in ways A never intended.

Clarify:
- Was the collection loaded when A read?
- Did the client intend to delete children or simply omit the field?
- Are `orphanRemoval`/cascade `MERGE` active?
- Do root/child versions properly guard membership changes?

### 14.2. Empty collections differ from omitted fields

Do not build a detached `Article` from JSON omitting `sections` with:

~~~java
private List<ArticleSection> sections =
    new ArrayList<>();
~~~

and blindly merge it as a command to “delete all sections.” A field absent from a request does not necessarily mean an empty collection.

### 14.3. Unfetched LAZY attributes

JPA specifies that providers must ignore **unfetched LAZY fields** when merging detached entities; they must not be treated as `null` or data to overwrite.

Still distinguish:
- Unfetched LAZY → provider does not merge unavailable state;
- LAZY fetched long ago → source may carry stale state;
- JSON DTO `null` → not proof of an unfetched JPA field;
- Collection initialized/cleared by code → concrete state.

Do not rely on this rule as an excuse to merge arbitrary partial entities from HTTP requests.

### 14.4. Owning side of bidirectional relationships

With `mappedBy="article"`, **`ArticleSection.article`** is the owning side of the FK. Provide a sync helper:

~~~java
public void addSection(ArticleSection section) {
    sections.add(section);
    section.attachTo(this);
}
~~~

**`attachTo`** is a domain method to implement on `ArticleSection`. If the collection and owning reference fall out of sync, merge/cascade can produce unexpected FKs or SQL.

### 14.5. Conflicts between deleting a child and editing a child

B deletes `Section#10`; A holds detached `Section#10` and merges. Outcomes can be an optimistic conflict, missing row, or provider/constraint error depending on mapping and timing. Do not assert every scenario throws the exact same exception class.

### 14.6. Merging overly wide graphs

An Article may have thousands of Sections/Comments. Merging the whole graph can:
- Copy many Java objects;
- Trigger N+1/extra selects;
- Increase flush cost;
- Cause conflicts unrelated to the edited field;
- Trigger unintended cascades.

Renaming a title normally only needs loading the managed `Article` and calling `rename`, not merging all detached relationships.

## 15. Entities deleted between read and merge

### 15.1. Merge is not an arbitrary UPSERT

If A loads `Article#42` then detaches, B DELETEs that row and commits, and A merges the stale copy—do not design assuming merge will **recreate `Article#42`** like an SQL UPSERT.

For entities with identity/version, merging a stale deleted row must be treated as a concurrency/missing-row scenario; the exact exception and detection timing can vary by provider.

### 15.2. API contract

After rollback, the server can re-check:
- Article was deleted → `404`/`410` per API policy;
- Article still exists with changed version → `409`/`412`;
- User lost permissions → `403` or `404` hiding existence per security policy.

If allowing A's content to be recovered as a **new article**, issue a create command with a new ID/version rather than relying on `merge` to resurrect a deleted row.

### 15.3. Soft delete

An Article with non-null `deletedAt` still has a row. `@Version` can increment when soft-deleting via a managed update, yet the business service must still forbid editing deleted articles if policy dictates. Matching version does not mean the operation is permitted.

## 16. Conflict recovery paths for users

### 16.1. Preserve the draft

On optimistic conflict:
- Do not return HTTP success;
- Do not wipe out A's typed content;
- Do not force-overwrite B's version;
- Let A view the new version and decide.

### 16.2. Example response

~~~json
{
  "code": "ARTICLE_VERSION_CONFLICT",
  "message": "The article changed since you opened the form.",
  "expectedVersion": 7,
  "currentVersion": 8,
  "resolution": "RELOAD_AND_REVIEW"
}
~~~

Expose `currentVersion`/new content only if the user is authorized to read it.

### 16.3. Handling flow

~~~text
Client submits draft version=7
         |
         v
Server detects database version=8
         |
         v
Rollback, HTTP 409/412
         |
         v
Client retains draft and loads current version
         |
         +-- Compare local vs. remote
         +-- User selects changes to keep
         |
         v
Send new command expectedVersion=8
         |
         v
Server verifies version and writes if no third writer intervened
~~~

### 16.4. Three-way merge

For text editors, you can compare:
- **Base:** original snapshot;
- **Local:** A's draft;
- **Remote:** new DB version.

If Local and Remote edited different paragraphs, a merge can be proposed; if both edited the same paragraph, apply a clear policy. After resolution, still pass Remote's `expectedVersion` and let the DB optimistic check guard against a subsequent writer.

### 16.5. Retries must reload state

Do not retry the exact same stale detached source inside a failed transaction. Retry an idempotent transformation only when:

- Rolling back and opening a new transaction;
- Reading current state;
- Confirming the transformation remains business-valid;
- Re-applying the intent;
- Bounding retries and handling further conflicts.

## 17. Comparing detached merge vs. managed entity update

Not every workflow should go through `EntityManager.merge`. Evaluating conflicts also means evaluating **which write path is appropriate**.

| Criterion | Merge detached | Load managed then mutate |
|---|---|---|
| Data source | Detached entity snapshot | Command DTO / domain inputs |
| Target of dirty checking | Managed result of `merge` | Newly loaded managed entity |
| Client `expectedVersion` | Included in detached if valid snapshot | Must be passed and checked explicitly |
| Risk of overwriting untouched fields | High if detached snapshot is stale without conflict policy | Lower when editing only requested fields |
| Applying domain methods | Only if caller invokes them deliberately | Natural when service calls domain method |
| Graph cascades | Can propagate to children per mapping | Service controls association operations |
| JPA version checking | Yes, when versioned and managed properly | Yes, when updating versioned entity |
| Best suited for | Synchronizing a genuinely needed detached graph | REST commands, partial updates, business workflows |
| Debugging | Requires tracking snapshots and cascades | Easier to trace each operation's intent |

### 17.1. When `merge` has a valid justification

Merge makes sense when:
- Clients/internal logic genuinely manage a detached entity graph with identity/version;
- All properties are loaded and updated per an explicit contract;
- Cascades are intentionally designed for that graph;
- Conflicts are handled at the transaction boundary;
- The API does not accept arbitrary entities missing fields as partial DTOs.

Examples include disconnected desktop client workflows or batch ingestions with explicit snapshots.

### 17.2. When managed updates are safer

For a request “rename `Article#42`,” the service can:
1. Check permissions and `expectedVersion`;
2. Load the managed `Article`;
3. Call `rename`;
4. Let `@Version` check at flush/commit.

There is no need to merge an entire entity just to update one `String`.

### 17.3. When loading the entity is unnecessary

If the operation is very simple and carries `expectedVersion`, you can use a **conditional bulk update**:

~~~java
int changed = em.createQuery(
    """
    update Article a
    set a.title = :title,
        a.modifiedAt = :now,
        a.version = a.version + 1
    where a.id = :id
      and a.version = :expectedVersion
    """
)
.setParameter("title", title)
.setParameter("now", now)
.setParameter("id", id)
.setParameter("expectedVersion", expectedVersion)
.executeUpdate();
~~~

The version condition implements a database **compare-and-set** for numeric `@Version`. If `changed=0`, determine whether the ID is missing, access is denied, or the version changed.

**Note:** this is JPQL bulk DML; it does not invoke `@PreUpdate`, auditing listeners, domain methods, or update managed `Article` instances in the persistence context. Never equate it with `merge` or managed dirty checking.

### 17.4. Use a consistent update style

An aggregate updated both via managed entities and via multiple `@Modifying` repository methods, native SQL, and procedures can create hard-to-diagnose conflicts if version policies diverge.

Define clearly:
- Primary write path;
- Where bulk/native writes are allowed;
- Version checks/increments on each path;
- Cache/context invalidation;
- Audit/event logic;
- Transaction boundaries.

## 18. Concurrency across multiple scenarios

### 18.1. Two editors on the same version

~~~text
DB V=10
A reads V=10
B reads V=10
B commits → V=11
A merges V=10 → conflict
~~~

This is the classic case of optimistic locking.

### 18.2. A holds detached without editing

A reads `V=10` and closes context; B commits `V=11`. A merges `V=10` without mutating any field. How the provider handles merging a stale version must still honor version consistency; **do not rely on the object being “non-dirty” to skip verification**. If the app has no edit to make, do not merge merely to confirm “read.”

### 18.3. Two writers edit concurrently after reading current state

A and B both load `V=10` in different transactions, then both edit. One commits first, and the other must be verified and can conflict at flush/commit.

This occurs **even without detached entities**, since optimistic locking also guards managed updates. Detached merging is one common workflow creating stale snapshots, not the only place conflicts happen.

### 18.4. Entity deleted

A reads `V=10`; B deletes the row and commits; A merges. The outcome is not a normal valid update. Check row existence/version, roll back, and classify missing resources per API policy.

### 18.5. Bulk UPDATE without incrementing version

A holds `V=10`; B runs bulk JPQL setting a new title without bumping version. A later merges still at `V=10`. If the provider receives no signal that the version changed, lost-update risk exists. This is a **versioning policy gap**, not a bug in A's `@Version` configuration.

### 18.6. Native SQL bumps version while JPA managed entity is stale

B uses native SQL to bump version; A holds managed `Article V=10` in context. When A flushes changes, the old version predicate mismatches and an optimistic conflict can surface. If A only calls `find` with the same ID, the identity map can still return the old object; use `refresh`/`clear` or a new context when a fresh read is required.

### 18.7. Two requests to the same tenant/account

`@Version` protects the row, yet tenant predicates/authorization remain mandatory. A client holding the valid `expectedVersion` of someone else's Article **does not gain permission to edit** it. Never leak data through a 409 response before checking permissions.

### 18.8. Transaction isolation and races

Isolation levels affect snapshot visibility and when the DB detects conflicts. `@Version` operates at the ORM layer; DB deadlocks/serialization failures are another error class that can happen concurrently. Keep separate retry policies for transient technical errors vs. optimistic conflicts requiring user decisions.

## 19. Integration testing with two `EntityManager`s

You cannot prove optimistic locking simply by mocking `EntityManager.merge`. You need a real DB/provider or compatible environment with **two independent persistence contexts** and transactions committing in a controlled order.

### 19.1. Versioned fixture

~~~java
Article newArticle =
    new Article("Intro", "Old body", Instant.now());

EntityManager fixtureEm = emf.createEntityManager();

Long articleId;
try {
    fixtureEm.getTransaction().begin();
    fixtureEm.persist(newArticle);
    fixtureEm.getTransaction().commit();
    articleId = newArticle.getId();
} finally {
    fixtureEm.close();
}
~~~

Record `originalVersion` via a post-commit query rather than hardcoding 0 or 1.

### 19.2. Stale detached merge test

~~~java
@Test
void staleDetachedMergeMustFail() {
    // A reads then detaches.
    EntityManager reader = emf.createEntityManager();
    Article stale;
    try {
        reader.getTransaction().begin();
        stale = reader.find(Article.class, articleId);
        reader.getTransaction().commit();
    } finally {
        reader.close();
    }

    Long oldVersion = stale.getVersion();

    // B updates and commits before A merges.
    EntityManager writerB = emf.createEntityManager();
    try {
        writerB.getTransaction().begin();

        Article current =
            writerB.find(Article.class, articleId);
        current.rename("Title from B", Instant.now());

        writerB.getTransaction().commit();
    } finally {
        writerB.close();
    }

    stale.rewriteBody("Body from A", Instant.now());

    // A attempts to save stale snapshot in another transaction.
    EntityManager writerA = emf.createEntityManager();
    try {
        assertThrows(
            PersistenceException.class,
            () -> {
                writerA.getTransaction().begin();
                writerA.merge(stale);
                writerA.flush();
                writerA.getTransaction().commit();
            }
        );
    } finally {
        if (writerA.getTransaction().isActive()) {
            writerA.getTransaction().rollback();
        }
        writerA.close();
    }

    // Verify B's committed version remains intact.
    EntityManager verify = emf.createEntityManager();
    try {
        Article db = verify.find(Article.class, articleId);

        assertEquals("Title from B", db.getTitle());
        assertEquals("Old body", db.getBody());
        assertTrue(db.getVersion() > oldVersion);
    } finally {
        verify.close();
    }
}
~~~

This example assumes JUnit 5 imports, `jakarta.persistence.PersistenceException`, `EntityManagerFactory`, `Instant`, and a fixture providing `articleId`. With raw JPA, the error can be `OptimisticLockException` or a `RollbackException` with a cause; both are common `PersistenceException`s. If a framework translates exceptions into Spring `DataAccessException`, adjust assertions to the API layer and inspect the cause.

**This is a stale-snapshot scenario with deterministic commit ordering**, requiring no simultaneous threads to verify version rules.

### 19.3. Testing that `merge` returns a managed instance

~~~java
@Test
void mergeReturnsManagedCopyNotSource() {
    Article detached = readAndDetachArticle(articleId);

    EntityManager em = emf.createEntityManager();
    try {
        em.getTransaction().begin();

        Article managed = em.merge(detached);

        assertNotSame(detached, managed);
        assertFalse(em.contains(detached));
        assertTrue(em.contains(managed));

        em.getTransaction().rollback();
    } finally {
        em.close();
    }
}
~~~

**`readAndDetachArticle`** is a fixture helper to implement. This test verifies reference identity and management, not optimistic conflicts.

### 19.4. Testing REST command `expectedVersion`

Flow:
1. GET `ArticleView` `version=V`.
2. Transaction B updates Article and commits `V+1`.
3. Client submits `RenameArticleRequest(expectedVersion=V)`.
4. Service loads current `V+1` and throws `ArticleConflictException`.
5. Assert the stale request's title was not written.
6. Submit a new request with `V+1` and a valid title; assert commit.

Test both application-level precondition errors and SQL `@Version` checks when a concurrent writer intervenes after the service loads the entity.

### 19.5. Testing races after the server verifies version

Simulate:
- Transaction A loads current `V`, passes `expectedVersion=V` check;
- Transaction B loads `V`, updates/commits to `V+1`;
- A updates/flushes from snapshot `V`;
- Expect optimistic conflict even though A's earlier Java check passed.

Use two independent EntityManagers/transactions; coordinate with `CountDownLatch`/Barrier in multi-threaded tests or control operation ordering in integration tests. **Never use the same `EntityManager` concurrently across two threads.**

### 19.6. Testing stale child graphs

Create an `Article` with versioned `ArticleSection`s:
1. A loads article+sections and detaches;
2. B edits a section to `version=5` and commits;
3. A edits the same section on the detached copy;
4. Merge root with `CascadeType.MERGE`;
5. Assert child conflict or transaction rollback per provider;
6. Verify B's edit is not overwritten.

Test with purposeful mappings and cascades rather than assuming root version always increments on child edits.

### 19.7. Testing that failure still rolls back the entire transaction

In transaction A:
- Update `Article#1`;
- Merge stale `Article#2`;
- Flush fails;
- Roll back.

Then a fresh verification transaction must see `Article#1` without A's update if both belonged to the same transaction. This test verifies atomicity, not just the exception.

### 19.8. Testing bulk SQL without version increment

Create Article `V`, run a bulk UPDATE on title without bumping version, and read the DB. Verify version stays `V` from that DML. Try merging a stale snapshot and observe the risk. Then replace the bulk UPDATE with a version-incrementing CAS and verify conflicts are detected.

This is a crucial test demonstrating **the gap left by non-`@Version`-compliant writers**, not advice to skip versioning.

### 19.9. Tests must not rely on the same persistence context

If A and B share one `EntityManager`, the identity map may return the same Java instance. The test then fails to simulate two independent snapshots. Use at least two contexts/transactions and a fresh context to verify committed DB state.

### 19.10. Test on the right database type

Providers and DBs vary in flush timing, JDBC exceptions, transaction isolation, and version mappings. You can run H2 to learn the concepts, yet verify critical concurrency flows on production-like DBs/drivers.

## 20. Troubleshooting: from symptom to cause

| Symptom | Common cause | Handling |
|---|---|---|
| `OptimisticLockException` right at `merge` | Stale detached source | Roll back, reload current version |
| Error appears only at flush/commit | SQL version check deferred | Handle at transaction boundary |
| Unclear HTTP 500 returned | Optimistic exception not mapped | 409/412 and conflict payload |
| `saveAndFlush` succeeds, commit fails | Flush is not commit | Never report success before commit |
| `detached` keeps old version after merge | Source does not become managed | Use managed result / current version |
| Edits to `detached` after merge are lost | Detached is not dirty-checked | Mutate managed result |
| Merge overwrites freshly edited title | Managed target receives state from detached | Avoid merging stale state into same context |
| DTO missing `body` wipes out `body` | Built partial entity then merged | Load managed + patch explicit fields |
| Client version never checked | Server loads latest then overwrites | `expectedVersion`/`If-Match` precondition |
| Conflict despite editing different field | Row-level lock, not diff-based | Three-way resolution if needed |
| `@Version` misses native update | Writer did not increment version | Standardize all write paths |
| Bulk JPQL updates without changing version | Bulk bypasses ORM optimistic behavior | CAS/manual version or managed update |
| Merging child triggers conflict | Cascade `MERGE` hits stale detached child | Explicit version/cascade policy |
| Root version unchanged when child edited | Child has separate lifecycle/version | Define aggregate concurrency boundaries |
| Collection modified unexpectedly | Overly broad stale snapshot merged | Command DTOs and explicit membership handling |
| Children deleted without client requesting | `orphanRemoval` + collection merge | Never treat absent as empty |
| Merging a deleted row | Detached identity has no DB row | Classify 404/410/conflict |
| Optimistic exception swallowed | Code caught and kept going | Roll back, do not return success |
| Repeated retries still conflict | Reusing exact stale detached source | Reload + resolve in a new transaction |
| Transaction B misses fixture data | Setup uncommitted / isolation | Explicitly commit fixture |
| Tests A/B share same Java instance | Shared `EntityManager` | Two independent contexts |
| Both A and B commit despite expecting conflict | Missing version mapping / non-ORM driver | Verify `@Version` and SQL |
| User loses draft on conflict | Frontend clears input on HTTP 409 | Retain local edits and show diff |
| HTTP returns current version without permission | Missing authorization | Enforce access policy before disclosing |
| Flush failed, yet another part thought saved | Confused flush with commit | Verify transaction rollback |

## 21. Practice exercises

Exercises build on the **`Article`** entity (`Long` ID, `Long` `@Version`, `title`, `body`, `modifiedAt`) and **`ArticleSection`** where needed. The goal is **evaluating conflicts** before writing persistence code, not merely memorizing exception names.

### Exercise 1. Identifying entity state

An `Article` is loaded via `EntityManager` A. Then `A.close()` runs and the `Article` reference is kept in a Java variable. Determine:
- Is `Article` still managed?
- Does editing `title` on that reference generate an UPDATE?
- When a new `EntityManager` B wants to save changes, which API should it use and what must it watch regarding version?

### Exercise 2. Distinguishing source from return value

Given:

~~~java
Article detached = ...;
Article result = em.merge(detached);
~~~

Explain:
- Are `detached` and `result` guaranteed to be the same reference?
- What do `em.contains(detached)` and `em.contains(result)` normally return?
- For further edits after merge, which object should you modify?
- If `detached.version=V` and DB becomes `V+1` after commit, does `detached.version` necessarily become `V+1`?

### Exercise 3. Detecting stale snapshots

Database `Article#42` has `version=8`. A holds detached `Article#42` `version=7`. A calls `merge`. At which points can the failure surface? After an optimistic conflict, how must A's transaction proceed?

### Exercise 4. Why is flush not commit?

Code:

~~~java
Article managed = em.merge(detached);
em.flush();
sendEmail("Article saved");
~~~

After flush, transaction commit fails due to a constraint or concurrency error. Analyze the inconsistency between email and DB. Propose an outbox/after-commit policy.

### Exercise 5. Two different fields still conflict

A edits `body`, B edits `title`, both starting from `version=5`. B commits `version=6`. A merges version 5 and is rejected.

Explain why `@Version` cannot automatically conclude both edits combine safely. Outline base/local/remote and three-way merge rules.

### Exercise 6. Missing `expectedVersion` in a REST API

Client opens a form at DB `version=5`. B saves and advances to `version=6`. Client sends PATCH with only `title`; server loads managed `Article` `version=6`, calls `rename`, and commits.

Why might `@Version` **fail** to detect the stale form here? Add `expectedVersion` or `If-Match`.

### Exercise 7. Java version checks still have a race

A loads current `version=6` and passes client `expectedVersion=6`. B commits `version=7` before A flushes. Identify which mechanism protects A at UPDATE time and why comparing versions solely in Java is insufficient.

### Exercise 8. Version of the detached source

A successfully merges an `Article` at `version=3`; managed version post-commit is 4. A reuses the detached source at `version=3` in a later transaction.

Analyze the possible outcome. How should client state be designed to avoid sending stale tokens?

### Exercise 9. Partial edit DTO

JSON request contains only `title` and `expectedVersion`, omitting `body`. A developer constructs an `Article` with `body=null` and calls `merge`. Analyze the risk and write a service that loads the managed entity and calls `rename`.

### Exercise 10. Distinguishing absent, null, and empty string

A PATCH API allows editing `body`. Design semantics for three cases:
- `body` omitted;
- `body` sent as `null`;
- `body` sent as an empty string.

Present suitable DTO/JSON Patch/field-mask patterns and how `@Version` guards them.

### Exercise 11. Version not incremented by a non-ORM writer

Job B executes:

~~~sql
UPDATE articles SET body = 'Job body' WHERE id = 42;
~~~

without incrementing version. A holds a detached `Article` with the same version. Explain the lost-update risk and fix the SQL using numeric-version CAS.

### Exercise 12. Bulk JPQL UPDATE of a single row

Is:

~~~java
update Article a
set a.title = :title
where a.id = :id
~~~

a managed entity update merely because `WHERE id` targets a single row? Explain `@Version`, callbacks, persistence context staleness, and how to add version predicates/increments if needed.

### Exercise 13. Managed target mutated prior to merge

Inside one transaction:

~~~java
Article managed = em.find(Article.class, id);
managed.rename("Title X", now);
em.merge(detachedWithSameId);
~~~

If `detached` has title `"Old"`, what is the risk? Why does `@Version` not automatically arbitrate two changes in the same context?

### Exercise 14. Full transaction rollback

A modifies `Article#1`, then merges stale `Article#2` in the same transaction; `Article#2` triggers `OptimisticLockException`. Can you report “`Article#1` saved successfully”? Design an integration test opening a new transaction to verify the DB.

### Exercise 15. Spring Data `saveAndFlush`

A service calls:

~~~java
Article saved = repository.saveAndFlush(detached);
~~~

and gets an object back. Does that guarantee commit succeeded? If a conflict surfaces after the `@Transactional` method body returns, at which layer should the exception be handled?

### Exercise 16. JPA exceptions in Spring

Distinguish:
- `jakarta.persistence.OptimisticLockException`;
- `jakarta.persistence.RollbackException`;
- Spring `ObjectOptimisticLockingFailureException`;
- SQL deadlock/serialization failure.

Why should you not catch every `RuntimeException` and return a fixed HTTP 409?

### Exercise 17. `ETag` and `If-Match`

Design GET `Article#42` `version=12` with `ETag`, and PATCH sending `If-Match` `version=12`. If the DB reached `version=13`, which HTTP status fits? Without HTTP preconditions, using DTO `expectedVersion`, which HTTP status usually fits?

### Exercise 18. Preserving the user's draft on conflict

A writes an article for 30 minutes; B saved another edit. A clicks Save and receives 409. Design the UI:
- Keep local draft;
- Fetch current DB version;
- Display diff;
- Let user choose what to keep;
- Send new `expectedVersion`;
- Handle a potential third writer.

### Exercise 19. `CascadeType.MERGE` on sections

An `Article` has 5 `Sections`. A detaches root and children at `version=4`. B edits `Section#3` to `version=5`. A merges root with cascade `MERGE`.

Can the conflict originate from root or child? If the child has its own `@Version` yet the root does not increment when a child is edited, what must be reviewed about aggregate boundaries?

### Exercise 20. Omitted collection

A client only changes `title` and omits `sections`. The backend constructs an entity with an empty `List sections` and merges with `orphanRemoval=true`. Explain the risk and propose a command DTO editing only `title`.

### Exercise 21. Unfetched LAZY on merge

A detached `Article` has an unloaded LAZY `sections` relationship. Under JPA, how must unfetched LAZY state be handled during `merge`? Contrast with sections fetched long ago or a collection cleared in code before merge.

### Exercise 22. Deleted entity

A loads `Article` `version=10`. B deletes the Article and commits. A merges the detached `Article`. Should `merge` auto-INSERT the Article from source? Design the API response and a new-article creation flow with a new ID/version if content recovery is needed.

### Exercise 23. Pessimistic vs. optimistic

A screen lets users edit articles for 20 minutes. Why is holding `PESSIMISTIC_WRITE` in a long transaction risky? How does optimistic locking fit better? When is a short-lived pessimistic lock genuinely needed?

### Exercise 24. Writing a deterministic integration test

Create an `Article` fixture. Use:
1. `EntityManager` A loads version `V` then closes.
2. `EntityManager` B updates and commits `V+1`.
3. A modifies detached and merges via `EntityManager` C.
4. Assert `OptimisticLockException` or appropriate wrapper at merge/flush/commit.
5. Roll back C.
6. Context D re-reads the DB and asserts B's state remains intact.

Explain why not to share one `EntityManager` for A/B and why not to hardcode initial version to 0.

### Exercise 25. Testing races after Java precondition

Use two independent transactions. A loads `V` and passes `expectedVersion`. B commits `V+1` before A flushes. Design a test proving JPA `@Version` still catches the error even though A's Java version check succeeded at read time.

### Exercise 26. Offline mobile version tokens

A mobile app edits an `Article` offline. Two days later, the app submits an old detached snapshot. Compare:
- Calling `merge` and catching `OptimisticLockException`;
- Sending a patch command with `expectedVersion` and a base snapshot;
- Auto-reconciling non-conflicting fields;
- Prompting the user to review overlapping fields.

Note retry considerations and avoiding default last-write-wins.

### Exercise 27. Native SQL and transaction boundaries

A non-ORM writer uses a stored procedure to update `Article.body` without incrementing version. Design a shared versioning contract so JPA detached merges do not miss updates.

### Exercise 28. Testing stale section with current root

A reads `Article` root `version=8` and `Section` `version=3`. B updates `Section` to `version=4` without bumping root. A tries to edit `Section` based on `version=3`.

If the API compares only root `version=8`, what gets missed? Propose checking `Section.version` or enforcing root force-increment rules.

### Exercise 29. Authorization before disclosing `currentVersion`

A user lacking read access to `Article#42` sends PATCH with an old `expectedVersion`. The API must not return the new title/`currentVersion` if access was revoked. Design the ordering of authorization checks, missing-resource responses, and optimistic conflict responses.

### Exercise 30. Choosing update paths for six workflows

Choose among **merge detached / managed update / conditional bulk UPDATE / pessimistic lock / event-driven command**:

1. Renaming a title in a REST API.
2. Synchronizing offline `Article` + `Sections` carrying their own versions.
3. Incrementing an article view counter.
4. Advancing approval status while still `PENDING`.
5. Editing a record's content in a short, high-contention transaction.
6. An approval workflow requiring auditing, transactions, and domain events.

For each item, explain:
- Version token;
- Whether callbacks/domain methods are needed;
- Races at commit;
- Whether drafts/resolution are needed or retries are safe;
- Whether the persistence context can go stale.

## 22. Quick lookup table

| Goal | API / strategy |
|---|---|
| Declare version | `@Version private Long version` |
| Load managed entity | `em.find(Article.class, id)` |
| Move managed entity to detached | `em.detach`, `em.clear`, or close context |
| Merge detached entity | `Article managed = em.merge(detached)` |
| Check if managed | `em.contains(entity)` |
| Sync SQL early | `em.flush()` (does not commit) |
| Complete transaction | `commit` or `rollback` |
| Optimistic exception | `OptimisticLockException` or wrapper |
| Spring Data save entity | `repository.save(entity)` |
| Spring Data early flush | `repository.saveAndFlush(entity)` |
| Compare client version | `expectedVersion == managed.getVersion()` |
| Race after version check | `@Version` SQL update predicate |
| Return HTTP conflict | `409` for version/domain conflicts |
| Return `If-Match` error | `412` when precondition fails |
| Protect REST edits | Command DTO + managed update |
| Auto-merge content | Base/local/remote + conflict policy |
| Merge child graph | `CascadeType.MERGE` + child `@Version` if needed |
| Ignore unfetched LAZY on merge | Per JPA semantics |
| Conditional native/JPQL update | `UPDATE WHERE id AND version` + increment |
| Reload state after rollback | New transaction and `EntityManager` |
| Retry after conflict | Reload + reapply intent + bound retries |
| Concurrent row deletion | Handle missing resource / conflict |
| Solid concurrency tests | Two independent contexts + ordered commits |
| Preserve audit on conflict | Outbox / after-commit |

### 22.1. Five things not to confuse

| Concept A | Does not equal B |
|---|---|
| `Merge` | Reattaching the source object itself |
| `Flush` | `Commit` |
| `@Version` | Automatic content reconciliation |
| Client `expectedVersion` check | Replacing SQL version checks on races |
| Detached snapshot source | PATCH DTO containing only changed fields |

## 23. Pre-merge conflict evaluation checklist

Before passing a detached entity through `EntityManager.merge`, verify:

1. **Does this entity have `@Version`?** Are the version type and mapping correct?
2. **Does the detached source carry a real version from read time?** Or was it misconstructed from JSON?
3. **How did the source become detached?** Which context previously managed it?
4. **Did another writer commit a newer version?** If so, how must it be resolved?
5. **Is it understood that optimistic conflicts can occur at merge/flush/commit?**
6. **Does catch/exception translation cover the full transaction boundary?**
7. **Does the transaction roll back on error?** Never try to keep writing.
8. **Is it clear `merge` returns a managed target distinct from the detached source?**
9. **Do you use the managed result instead of editing `detached` post-merge?**
10. **Do you retain the new post-commit version rather than reusing the old source?**
11. **Is there any in-memory conflict with a managed target sharing the same ID?**
12. **Are full detached snapshots distinguished from partial DTOs?**
13. **Is an omitted field ever misread as NULL/empty?**
14. **If using PATCH, are field-presence semantics defined?**
15. **Are client `expectedVersion`/`If-Match` tokens needed?** Prevents stale forms.
16. **Did you rely on a Java check while forgetting the SQL version check?**
17. **Do native/bulk/procedure writers check and increment versions properly?**
18. **Are domain validators and authorization applied before saving?**
19. **Does `MERGE` cascade to children?** Are child versions accurate?
20. **Does the root version actually protect child edits that need guarding?**
21. **Do collections use `orphanRemoval`?** Is there a risk of deletion from stale snapshots?
22. **Were LAZY attributes loaded?** Never confuse unfetched with null.
23. **Are owning/inverse association sides synchronized?**
24. **If the row was deleted, do you avoid treating `merge` like an UPSERT?**
25. **Do conflict responses preserve the user's draft?**
26. **Are you auto-merging field-by-field without base/local/remote?**
27. **Do retries open a new transaction and reload state?**
28. **Are retry limits, idempotency, and rollbacks enforced?**
29. **Are side effects fired before commit?** Use outbox/after-commit.
30. **Are there integration tests with two `EntityManager`s and the target DB?**
31. **Are updates tested for conflicts at commit, not only at merge?**
32. **Are non-version-compliant external writers tested to expose gaps?**
33. **Are 404/403/409/412 classified so unauthorized data is not leaked?**
34. **Is it clear optimistic locks protect snapshots, not replace business invariants?**

### 23.1. Practical decision tree

~~~text
User wants to save Article edits
              |
              v
Does data come from a real detached entity or a request DTO?
              |
       +------+------+
       |             |
       v             v
 Detached        Request DTO
 snapshot        partial/command
       |             |
       |             +-- Load managed Article
       |             +-- Validate permissions
       |             +-- Check expectedVersion
       |             +-- Apply only changed fields
       |             +-- Flush / commit
       |
       +-- Verify source ID/version
       +-- Control graph/child cascades
       +-- em.merge(detached)
       +-- Use managed result
       +-- Flush / commit
              |
              v
    Optimistic conflict?
       |
       +-- No → Confirm success only after commit
       |
       +-- Yes
             |
             +-- Rollback
             +-- Preserve client draft
             +-- Open new tx to read current
             +-- Resolve via user/domain policy
             +-- Submit new expectedVersion
             +-- Commit again if version still fits
~~~

## 24. Conclusion

**Evaluating conflicts when merging detached entities** starts from the reality that **a detached entity is a snapshot from an earlier moment**, whereas the database may have changed since. **`@Version`** helps JPA detect stale snapshots and prevent many lost updates, yet it cannot infer per-field intent, reconcile business data, or force non-ORM writers to obey versioning.

Three most important principles:

1. **Merge does not reattach the source.** The source stays detached; the managed result is what gets tracked. Never keep mutating the source expecting an UPDATE.
2. **Conflicts can surface at merge, flush, or commit.** Roll back the transaction, classify errors at the transaction boundary, never return success early, and never retry with the same stale source.
3. **Design APIs with explicit `expectedVersion` and changed fields.** For HTTP forms/partial edits, loading the current managed entity, verifying client version, and invoking domain methods is usually safer than merging a JSON-reconstructed object.

With collections/cascade `MERGE`, examine **child versions**, **root aggregate concurrency boundaries**, **`orphanRemoval`**, and fetched/unfetched LAZY states. With native SQL, bulk DML, stored procedures, or external writers, enforce **version checking/incrementing** uniformly across every write path.

~~~text
Detached Article(version=V)
        |
        v
merge(detached) → managed target
        |
        +-- DB current version = V?
        |        |
        |        +-- Yes → Flush UPDATE with version guard
        |        |          |
        |        |          +-- Commit succeeds → new version
        |        |          +-- Concurrent writer → conflict
        |        |
        |        +-- No → conflict
        |
        v
Rollback on conflict
        |
        v
Reload + resolve + new expectedVersion
~~~

**The ultimate goal is not merely “preventing exceptions,” but preventing one person's changes from being silently overwritten by a stale edit.** Clarifying snapshots, versions, changed fields, and transaction boundaries is the foundation for safe JPA update workflows in multi-user systems.
