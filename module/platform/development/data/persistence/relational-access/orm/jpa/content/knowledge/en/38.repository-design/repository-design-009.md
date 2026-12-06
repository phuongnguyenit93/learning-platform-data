# Designing Not-Found and Version-Conflict Contracts in JPA Repositories

In applications using **Java Persistence API (JPA)** and **Spring Data JPA**, Repositories typically provide operations to find, save, and delete entities. However, method signatures such as `findById()` or `save()` alone do not specify what happens when a record no longer exists or when two users concurrently edit the same data. Without clear contracts for these cases, the service layer easily returns wrong errors, overwrites another user's changes, or exhibits inconsistent behavior across endpoints.

This lesson builds a consistent contract across **Repository → Service → API**, focusing on two scenarios:

1. **Not found:** a resource with the requested identifier does not exist in the observed data state.
2. **Version conflict:** the resource exists or existed recently, but the write command is based on a stale version and is no longer safe to apply.

These two scenarios have different causes, responses, and recovery paths. A sound design must express that distinction directly in the contract while protecting data against *race conditions*.

## 1. What Must the Contract Define?

Before writing code, align on five questions:

- **What data unit is being managed?** For example: an `Article` with `id`, `title`, and `version`.
- **Is "not found" an error?** Looking up a single article that must exist differs from a search returning a potentially empty list.
- **Which version does the write rely on?** The version the user read earlier, or a version reloaded right at execution time?
- **Who is responsible for detecting conflicts?** The Service checks the client-supplied version; JPA/DB detects concurrent modifications during execution.
- **What can the caller do on failure?** Fix the ID, fetch the latest version to reconcile edits, or retry a safe operation?

Examples of common contracts:

| Operation | Scenario | Recommended behavior |
|---|---|---|
| `findById(id)` | No record found | Return `Optional.empty()`; deciding whether it is an error belongs to Service |
| `GET /articles/{id}` | ID does not exist | HTTP `404 Not Found` |
| `GET /articles?keyword=...` | No matching results | `200 OK` with empty list `[]` |
| Update by ID | ID does not exist when read | `404 Not Found` |
| Update by ID | Client-sent version is stale | `409 Conflict`; if using HTTP `If-Match`, typically `412 Precondition Failed` |
| Update by ID | Version changed after Service read it | Reject commit/flush via optimistic locking; map conflict error |
| Delete by ID | ID does not exist | Consistently choose `404` or `204` per delete contract |
| Create with duplicate business key | Unique constraint violation | Business conflict, typically `409`; **do not** conflate with `@Version` conflict |

The HTTP codes in the table are **API-boundary policies**. The Repository should accurately express data state without needing to know about HTTP.

## 2. Designing "Not Found" Semantics

### 2.1. Repository returns `Optional` for single-entity lookups

With Spring Data JPA, the clearest expression of "data may be absent" is:

```java
public interface ArticleRepository extends JpaRepository<Article, Long> {
    // JpaRepository already provides Optional<Article> findById(Long id).
}
```

The Service layer decides whether to convert `Optional.empty()` into a business exception:

```java
Article article = repository.findById(id)
    .orElseThrow(() -> new ArticleNotFoundException(id));
```

Do not return `null` and leave every caller to guess its meaning. Also avoid using `getReferenceById(id)` to verify existence: that method can return a **proxy** without querying the database; failures only appear when accessing the proxy, depending on the provider and load timing.

Distinguish two usage patterns clearly:

- **Lookup where absence is normal:** `Optional<Article> findById(id)` is the right contract.
- **Command requiring the entity to exist:** Service calls `orElseThrow(...)`, producing a meaningful domain exception.

A search query returning an empty list does not mean "resource not found"; therefore, empty search results should not automatically become `404`.

### 2.2. Choosing a deletion policy before implementation

Both deletion contracts can be valid:

**Strict delete:** `DELETE /articles/42` returns `404` if Article 42 does not exist at check time. Use when the caller needs to be informed that the target ID was wrong or already gone.

**Idempotent final-state delete:** returns `204 No Content` even if the ID is already absent. Use when the goal is "after this request, the resource no longer exists." This approach is convenient for retries.

HTTP `DELETE` is considered *idempotent* in terms of its intended effect on server state; repeated calls are not required to return the same status code. Thus, a strict contract can return `204` on the first call and `404` on subsequent calls while preserving idempotency of state.

Do not infer API semantics directly from `repository.deleteById(id)`. Behavior for missing IDs can vary by Spring Data version or implementation; if you need a deterministic contract, check existence and handle it in the Service. However, **check-then-delete still does not eliminate race conditions**: another transaction can modify or delete the record between the two steps.

## 3. Why Must Version Conflicts Be Distinguished?

Suppose two users open article `id=42` at `version=7`:

| Time | User A | User B |
|---|---|---|
| T1 | Reads title "Draft", version 7 | Reads the same title, version 7 |
| T2 | Changes to "Approved" | Still editing the old draft |
| T3 | Saves successfully; version becomes 8 | Submits title "B's edit" with expectedVersion=7 |
| T4 | — | Must receive a conflict error; must not silently overwrite A's version |

If the application simply loads the latest Article and calls `save()` with client data, B's write can **overwrite A's changes**. B sending `expectedVersion=7` asserts: "Only allow this edit if the record is still at version 7."

A second problem occurs **concurrently during server processing**: two transactions both read version 7, pass validation, and both write. Manual checks in the Service are insufficient to stop this race.

Hence two complementary layers of protection are needed:

1. **Checking the caller-known version** to reject stale requests before writing, even if the previous update finished long ago.
2. **Optimistic locking in JPA/database** to detect another transaction modifying the record after the current transaction read it.

Merely declaring `@Version` **does not automatically detect** a client submitting stale data if the Service loads the newest record from the database and applies old content onto it. The client must carry the version or equivalent precondition for the Service to check.

## 4. Using `@Version` for Optimistic Locking

JPA supports a version field managed by the persistence provider. The example below uses **Jakarta Persistence** (Spring Boot 3+):

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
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

    protected Article() {
        // JPA requires a no-arg constructor.
    }

    public Article(String title) {
        rename(title);
    }

    public Long id() {
        return id;
    }

    public Long version() {
        return version;
    }

    public String title() {
        return title;
    }

    public void rename(String newTitle) {
        Objects.requireNonNull(newTitle, "title is required");
        if (newTitle.isBlank()) {
            throw new IllegalArgumentException("title must not be blank");
        }
        this.title = newTitle;
    }
}
```

The provider manages `version` across the entity lifecycle. For a normal tracked modification, the ORM typically emits SQL equivalent to:

```sql
UPDATE articles
SET title = :new_title,
    version = :next_version
WHERE id = :id
  AND version = :version_read_before;
```

If the record already has a different version, the updated row count will not match expectations and the provider raises an optimistic locking error. The error may surface at `flush()` or at transaction commit. **Do not manually increment or set `version` on the entity in standard write commands:** incrementing and checking belong to the provider.

Optimistic locking fits when conflicts are relatively rare and you do not want to hold write locks across read interactions. It **does not replace** unique constraints, business validation, or dedicated locking strategies for invariants spanning multiple rows.

## 5. Complete Repository and Service Design Example

Suppose the API requires the client to send `expectedVersion` when renaming a title. The Service returns the new version for the client to use in subsequent operations.

### 5.1. DTOs and domain exceptions

```java
public record RenameArticleCommand(String title, long expectedVersion) {}

public record ArticleView(Long id, String title, Long version) {
    public static ArticleView from(Article article) {
        return new ArticleView(
            article.id(),
            article.title(),
            article.version()
        );
    }
}
```

```java
public class ArticleNotFoundException extends RuntimeException {
    public ArticleNotFoundException(Long id) {
        super("Article " + id + " does not exist");
    }
}

public class VersionConflictException extends RuntimeException {
    public VersionConflictException(Long id, long expected, Long actual) {
        super("Article " + id + " expected version " + expected
            + " but current version is " + actual);
    }
}
```

These exceptions are Service-published error types. Do not put `HttpStatus` in entities or Repositories; that keeps the Service usable across REST, batch, or messaging.

### 5.2. Repository and transaction boundary

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface ArticleRepository extends JpaRepository<Article, Long> {
}
```

```java
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ArticleCommandService {
    private final ArticleRepository repository;

    public ArticleCommandService(ArticleRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public ArticleView getRequired(Long id) {
        Article article = findRequired(id);
        return ArticleView.from(article);
    }

    @Transactional
    public ArticleView rename(Long id, RenameArticleCommand command) {
        Article article = findRequired(id);
        requireVersion(article, command.expectedVersion());

        article.rename(command.title());

        // Force ORM to execute the UPDATE early in the transaction.
        // @Version remains the mechanism detecting race conditions.
        repository.flush();
        return ArticleView.from(article);
    }

    @Transactional
    public void deleteStrict(Long id, long expectedVersion) {
        Article article = findRequired(id);
        requireVersion(article, expectedVersion);
        repository.delete(article);
        repository.flush();
    }

    private Article findRequired(Long id) {
        return repository.findById(id)
            .orElseThrow(() -> new ArticleNotFoundException(id));
    }

    private void requireVersion(Article article, long expectedVersion) {
        if (!Objects.equals(article.version(), expectedVersion)) {
            throw new VersionConflictException(
                article.id(), expectedVersion, article.version());
        }
    }
}
```

Key points:

- `@Transactional` is placed on the **Service**, spanning reading, version comparison, entity mutation, and flush. If a runtime exception occurs, the transaction rolls back under Spring's default behavior.
- The entity retrieved via `findById()` is managed in the persistence context; **dirty checking** is enough to write changes. Do not construct a new entity with only `id` and call `save()`, because merging a detached entity missing fields can cause unintended data overwrites.
- `repository.flush()` forces the provider to send SQL before the method finishes so concurrency errors typically surface near the write operation. **Flush is not commit**; the transaction can still fail during commit.
- Checking `expectedVersion` catches stale requests that were already outdated **before** the transaction began. The DB `@Version` condition continues catching modifications **after** the Service loaded the Article.
- If another transaction deletes the Article after `findRequired()`, the write failure may manifest as a concurrent conflict. It is not always possible to distinguish "was deleted" from "was updated" solely from an optimistic-lock exception.

For deletion, the example policy is **strict delete with a version precondition**. If a product chooses "idempotent final-state delete," design a separate intentional Service method; never use `catch (Exception)` to swallow all errors because it can hide real database failures.

## 6. Mapping Errors to the REST Contract

The REST controller simply translates input into a command and Service results into a response. One approach using Spring Framework 6 `ProblemDetail`:

```java
import jakarta.persistence.OptimisticLockException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ArticleExceptionHandler {
    @ExceptionHandler(ArticleNotFoundException.class)
    public ProblemDetail notFound(ArticleNotFoundException exception) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND, exception.getMessage());
        body.setTitle("Article not found");
        body.setProperty("code", "ARTICLE_NOT_FOUND");
        return body;
    }

    @ExceptionHandler(VersionConflictException.class)
    public ProblemDetail staleClient(VersionConflictException exception) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT, exception.getMessage());
        body.setTitle("Article version conflict");
        body.setProperty("code", "ARTICLE_VERSION_CONFLICT");
        return body;
    }

    @ExceptionHandler({
        OptimisticLockingFailureException.class,
        OptimisticLockException.class
    })
    public ProblemDetail concurrentWrite(Exception exception) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "The article changed during this operation; reload and retry.");
        body.setTitle("Concurrent modification");
        body.setProperty("code", "CONCURRENT_MODIFICATION");
        return body;
    }
}
```

Spring may translate provider exceptions into `ObjectOptimisticLockingFailureException` (a subclass of `OptimisticLockingFailureException`). For some commit-time paths, the underlying error may be wrapped in another exception; exception handling configuration should inspect the cause chain according to your stack. Never expose stack traces, SQL, or internal transaction details in responses.

Example exchange:

```http
GET /articles/42

HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"title":"Draft","version":7}
```

```http
PATCH /articles/42
Content-Type: application/json

{"title":"Approved","expectedVersion":7}

HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"title":"Approved","version":8}
```

If another client subsequently sends `expectedVersion=7`, the Service returns `409` with `code=ARTICLE_VERSION_CONFLICT`. The client should reload Article 42, compare changes, and decide whether to resubmit.

### 6.1. Using HTTP `ETag` and `If-Match` when appropriate

Instead of an `expectedVersion` field in JSON, the API can also represent versions via ETag:

```http
GET /articles/42

HTTP/1.1 200 OK
ETag: "v7"

{"id":42,"title":"Draft","version":7}
```

```http
PATCH /articles/42
If-Match: "v7"
Content-Type: application/json

{"title":"Approved"}
```

With this **conditional request** contract, if the `If-Match` condition fails, the appropriate response is **`412 Precondition Failed`**. If the endpoint requires a conditional header and the client omits it, **`428 Precondition Required`** can be chosen. Construct and validate ETags consistently for the *exact representation* returned; if a representation changes without changing `@Version`, an ETag derived solely from version is no longer sufficient. Do not mix `409` and `412` arbitrarily for the same request type.

If the API uses `If-Match`, the HTTP → Service adapter must parse the ETag and pass the version into the command; checking the header in the controller **does not replace** JPA's `@Version` inside the transaction.

## 7. Distinguishing Race Conditions in Practice

There are three distinct timelines:

**Case A — ID absent when read:** `findById(42)` returns empty; Service throws `ArticleNotFoundException`. Do not fabricate a dummy entity or call `save()` to "auto-repair" data.

**Case B — Client already stale beforehand:** DB is at version 8, client sends 7. `findById()` succeeds but `requireVersion()` rejects it. This is a conflict defined by the client–server contract.

**Case C — Two transactions race:** both read version 7 and pass `requireVersion()`. Transaction A writes first, incrementing version to 8; transaction B writes against version 7 and is rejected by JPA/DB optimistic locking.

Thus, **`existsById()` followed by `save()` is not a conflict-prevention solution**. Two separate queries cannot guarantee state remains unchanged until write time. Similarly, catching `OptimisticLockException` and immediately reloading the new entity to overwrite it with stale data defeats the protection of another user's changes.

## 8. Other Repository Options and Limits to Understand

### 8.1. Conditional update statements at SQL/JPQL level

If you genuinely need a single atomic version-checked update statement, you can use *compare-and-set*:

```java
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ArticleRepository extends JpaRepository<Article, Long> {
    @Modifying
    @Query("""
        update Article a
           set a.title = :title,
               a.version = a.version + 1
         where a.id = :id and a.version = :expectedVersion
        """)
    int renameIfVersionMatches(
        @Param("id") Long id,
        @Param("title") String title,
        @Param("expectedVersion") long expectedVersion
    );
}
```

This method must be called inside a transaction. The `int` return value is the number of affected rows: `1` indicates the condition matched; `0` can mean **either the ID does not exist or the version did not match**. If the API needs to distinguish `404` and `409`, an additional verification step is required, while recognizing that the follow-up read could itself see concurrent changes.

**Warning:** Bulk JPQL updates bypass dirty checking, entity callbacks, and automatic per-entity optimistic-lock checks; the version must be explicitly updated as shown. The persistence context may hold stale entities if already loaded prior to the bulk update. Do not mix this approach with managed entity updates without a clear context synchronization strategy.

### 8.2. Pessimistic locking

`@Lock(LockModeType.PESSIMISTIC_WRITE)` can be suitable when each transaction needs exclusive modification rights or conflicts occur frequently. In exchange, transactions may face lock waits, deadlocks, or timeouts. Pessimistic locking also **does not solve** the case where a user holds a stale form open for several minutes; if the API needs to protect data the user previously read, a version precondition at the write boundary is still required.

### 8.3. Business constraints

Duplicate `slug`/`email` protected by a unique constraint is a **business key conflict**, not optimistic locking. Pre-checking `existsBySlug()` only helps provide a friendly message; the DB unique constraint is what guarantees two transactions cannot create duplicates. Error mapping should use a dedicated code, such as `ARTICLE_SLUG_CONFLICT`.

## 9. Exception Contracts and Retry Strategy

A large application should standardize machine-readable error codes:

| Error code | Meaning | Possible action |
|---|---|---|
| `ARTICLE_NOT_FOUND` | ID does not exist at check time | Verify ID, navigate back to list, or notify deleted |
| `ARTICLE_VERSION_CONFLICT` | Client-sent `expectedVersion` no longer matches | Reload fresh data, reconcile edits, resubmit with new version if still valid |
| `CONCURRENT_MODIFICATION` | Modified/deleted by another transaction mid-operation | Reload state; consider retry depending on command type |
| `ARTICLE_SLUG_CONFLICT` | Business unique key violation | Choose a different slug |

Do not automatically retry every `PATCH`/`DELETE` command after receiving `409`: a command may trigger side effects or compute values from stale content. If retrying, open a **new transaction**, inspect fresh state, and apply only when business rules allow. For operations with external side effects (sending email, payment, publishing events), design idempotency or a dedicated outbox mechanism to avoid duplicate effects.

Do not expose the current version number on every error if doing so leaks unauthorized data. **Authorization must be checked beforehand** or enforced inside scoped queries; an API may intentionally hide resource existence and return `404` per security policy.

## 10. Scenarios to Verify During Implementation

When integrating Repository, Service, and HTTP adapters, the following scenarios are required behavioral test criteria:

1. **GET missing ID:** creates no record; returns proper "not found" error.
2. **Empty list:** returns empty array, does not report "not found."
3. **Rename with matching version:** persists once, returns new version.
4. **Resubmit stale version after a change:** does not overwrite, returns deterministic conflict error.
5. **Two transactions updating same version:** only one succeeds; the other is rejected by optimistic locking.
6. **Record deleted between read and write:** must not recreate the record, must not report false update success.
7. **Delete missing ID:** outcome matches the published strict or idempotent final-state policy.
8. **Unique constraint violation:** returns dedicated business error code; not disguised as a `@Version` error.
9. **Rollback and side effects:** when a transaction hits a conflict, data and related side effects are handled per strategy.

To verify real concurrency, use **two independent transactions/persistence contexts** reading the same version and interleaving writes. A test calling the method twice sequentially in the same transaction will not simulate a race condition.

## 11. Reusable Design Principles

In JPA Repository design, let query methods express absence accurately with `Optional`, let the Service define when absence is an error, and let the API translate those errors into an understandable contract. For update/delete operations risking overwrites, require the client to provide the observed version, verify it inside the transaction, and use `@Version` to prevent write races at the database. Finally, clearly separate **not found**, **version conflict**, and **business constraint violation** in error codes and recovery flows; that is the foundation for predictable concurrency handling.
