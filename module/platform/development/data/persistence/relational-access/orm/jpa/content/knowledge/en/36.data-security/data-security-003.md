# Keeping Authorization and Ownership Scope in Every JPA Query

In an application using the Java Persistence API (JPA), user authentication only answers **who is sending the request**. The more important next question for data is: **which exact records is that person allowed to read, update, or delete?** If a repository queries by ID but forgets to check tenant, owner, or membership permissions, the application may return the technically right entity while returning **the wrong data from a security standpoint**.

For example, user A calls:

```http
GET /api/documents/9876
Authorization: Bearer <access-token>
```

If the service simply executes:

```java
Document document = em.find(Document.class, 9876L);
```

then JPA looks up by primary key, **without automatically knowing** whether the caller has permission to view Document 9876. Changing the ID in the URL to view someone else's document is a form of **Broken Object Level Authorization (BOLA)**, also known as **Insecure Direct Object Reference (IDOR)** in many security references.

This lesson belongs to the **Data Security** chapter of the **Data Persistence Relational Access ORM JPA** topic, aiming to establish one consistent rule:

> Every query and write operation must be constrained by a **trusted data scope**: tenant, owner, share permissions, project permissions, record status, and related business policies. No query may bypass mandatory conditions just because it lives in a new method, uses a different API, or runs in a background task.

The lesson covers JPQL, Criteria API, Spring Data JPA, `find`/`getReference`, entity relationships, aggregates and pagination, count/exists, bulk UPDATE/DELETE, native SQL, caches, authorization for write operations, database Row-Level Security (RLS), testing, and operations.

---

## 1. Authentication does not mean per-record authorization

Suppose a multi-tenant document management system serves multiple organizations (tenants). Each document has:

- `tenantId`: the organization's data space.
- `ownerId`: the creator/direct owner.
- `projectId`: the project containing the document.
- `deletedAt`: soft-delete timestamp, if any.
- `status`: business status.
- `version`: for optimistic locking.

A validly authenticated user is still not automatically permitted to read every document in the same tenant.

### 1.1. Three layers of conditions

| Layer | Question | Example |
|---|---|---|
| Authentication | Who sent the request? | Authenticated User 501 |
| Tenant isolation | Which data space does the request belong to? | Tenant 42 |
| Object-level authorization | Does the user have permission on this row? | Owner, project member, or tenant admin |

All three must be right. A `@PreAuthorize("isAuthenticated()")` does not replace row-limiting predicates.

### 1.2. Owner and tenant are distinct concepts

A user may own many documents in a tenant, and may also view documents owned by other users if shared. Conversely, a tenant admin may only view data within the tenant they administer, and does not automatically gain access across all tenants.

### 1.3. A row often has multiple mandatory conditions

Example:

```sql
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL
  AND (
       d.owner_id = :actor_id
       OR EXISTS (
            SELECT 1
            FROM project_membership m
            WHERE m.tenant_id = d.tenant_id
              AND m.project_id = d.project_id
              AND m.user_id = :actor_id
              AND m.active = TRUE
       )
  )
```

In this example, `tenant_id` and `deleted_at` are **mandatory constraints**; the owner/project member alternatives are grouped in parentheses so they cannot accidentally expand into another tenant.

---

## 2. Running data model across the lesson

Entity `Document`:

```java
package com.example.docs.domain;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(
    name = "document",
    indexes = {
        @Index(
            name = "ix_document_tenant_owner",
            columnList = "tenant_id, owner_id"
        ),
        @Index(
            name = "ix_document_tenant_project",
            columnList = "tenant_id, project_id"
        )
    }
)
public class Document {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(
        name = "tenant_id",
        nullable = false,
        updatable = false
    )
    private Long tenantId;

    @Column(name = "owner_id", nullable = false)
    private Long ownerId;

    @Column(name = "project_id", nullable = false)
    private Long projectId;

    @Column(nullable = false, length = 250)
    private String title;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    @Version
    private long version;

    protected Document() {}

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public Long getOwnerId() { return ownerId; }
    public Long getProjectId() { return projectId; }
    public String getTitle() { return title; }
    public Instant getDeletedAt() { return deletedAt; }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException(
                "Document title is required"
            );
        }
        this.title = newTitle.strip();
    }

    public void softDelete(Instant now) {
        if (deletedAt == null) {
            deletedAt = now;
        }
    }
}
```

Membership entity:

```java
@Entity
@Table(
    name = "project_membership",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_project_member",
        columnNames = {
            "tenant_id", "project_id", "user_id"
        }
    )
)
public class ProjectMembership {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "project_id", nullable = false)
    private Long projectId;

    @Column(name = "user_id", nullable = false)
    private Long userId;

    @Column(nullable = false)
    private boolean active;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private ProjectRole role;

    protected ProjectMembership() {}
}

public enum ProjectRole {
    VIEWER, EDITOR, ADMIN
}
```

The example uses a scalar `projectId` column to focus on security predicates. Another application might use `@ManyToOne Project project`; **mapping an association does not automatically guarantee both entities share the same tenant**.

### 2.1. Never create an entity missing a tenant on the write path

The tenant ID must be assigned by the service from the authenticated context. Never use an arbitrary client-supplied tenant ID without verification.

### 2.2. Ownership should not be changed arbitrarily

Transferring ownership requires a dedicated command, policy, and audit. Never let a request DTO auto-bind into the entity and overwrite `ownerId` arbitrarily.

---

## 3. AccessScope is data from a trusted source

A structure passed down to the repository:

```java
public record AccessScope(
    long tenantId,
    long actorId,
    boolean tenantAdmin
) {
    public AccessScope {
        if (tenantId <= 0 || actorId <= 0) {
            throw new IllegalArgumentException(
                "Invalid access scope"
            );
        }
    }
}
```

`AccessScope` must be created at the security boundary from an authenticated principal and a trusted authorization service.

### 3.1. Wrong: taking scope directly from the query string

```java
@GetMapping("/documents")
public List<Document> list(
        @RequestParam long tenantId,
        @RequestParam long ownerId) {

    return repository.findByTenantAndOwner(
        tenantId, ownerId
    );
}
```

Without verification, callers only need to change parameters to view someone else's data.

### 3.2. Right direction

Controller/service builds scope from the authenticated principal:

```java
AccessScope scope =
    accessScopeResolver.fromAuthenticatedPrincipal();
```

Then:

```java
documentService.listVisible(scope, filter);
```

The resolver must verify active tenant, membership, admin privileges, and account status according to the real system. This article does not assume every JWT claim can be trusted unconditionally after signature verification; tenant switching, revocation, and policy freshness must be designed.

### 3.3. Tenant-admin is a scoped role

`tenantAdmin = true` must mean **admin of `scope.tenantId`**, not a “superuser across all tenants” boolean. The `tenantId = :tenantId` predicate must always be present.

---

## 4. Defining Document's authorization contract

Example read policy:

> In tenant T, user U can read Document D when D is not deleted, and U is the owner of D, or U is an active member of the project containing D, or U is an admin of tenant T.

Written logically:

```text
canRead(D, S)
    = (D.tenantId = S.tenantId)
    AND (D.deletedAt IS NULL)
    AND (
         D.ownerId = S.actorId
         OR activeProjectMember(D.projectId, S.actorId, S.tenantId)
         OR S.tenantAdmin
    )
```

A write policy may be stricter:

```text
canEdit(D, S)
    = sameTenant(D, S)
    AND notDeleted(D)
    AND (
         owner(D, S)
         OR projectEditorOrAdmin(D, S)
         OR tenantAdmin(S)
    )
```

### 4.1. Read permission does not imply edit permission

A project member with role `VIEWER` can read, but must not `rename`/soft-delete. If a repository only uses one `visibleTo` predicate for all operations, the write path may over-grant permissions.

### 4.2. Policies must be named by action

Methods such as `findReadableById`, `findEditableById`, `countReadable`, and `softDeleteEditable` are easier to review than a generic `findByIdAndTenant` assumed by callers to be authorized.

### 4.3. Deny by default

If scope is missing, the role is unverified, membership does not exist, or status is disallowed, the result must be **access denied**. Avoid falling back to querying all data.

---

## 5. Mistake: checking only at the controller

Example:

```java
@PreAuthorize("isAuthenticated()")
@GetMapping("/documents/{id}")
public DocumentDto get(@PathVariable long id) {
    return mapper.toDto(repository.findById(id));
}
```

This is an authentication gate, not row-level authorization.

### 5.1. “Logged in” is not enough

A user can swap the ID to someone else's document and still pass `isAuthenticated()`.

### 5.2. New endpoints often forget old checks

A `GET /documents/{id}/download`, export worker, or `POST /search` endpoint might call the repository directly. If security only sits in one controller method, new paths easily bypass it.

### 5.3. Durable defense layers

- Security layer verifies principal and active tenant.
- Application service defines action-specific policies.
- Repository applies security predicates **inside the query**.
- Database constraints/RLS support defense-in-depth where feasible.
- Tests verify both positive and negative access.

No single annotation automatically replaces all layers.

---

## 6. JPQL: Looking up a Document by ID with ownership conditions

If policy allows only the owner to read:

```java
public Optional<Document> findOwnedDocument(
        long documentId,
        AccessScope scope) {

    List<Document> results = em.createQuery(
            """
            SELECT d FROM Document d
            WHERE d.id = :documentId
              AND d.tenantId = :tenantId
              AND d.ownerId = :actorId
              AND d.deletedAt IS NULL
            """,
            Document.class
        )
        .setParameter("documentId", documentId)
        .setParameter("tenantId", scope.tenantId())
        .setParameter("actorId", scope.actorId())
        .getResultList();

    return results.stream().findFirst();
}
```

Missing results are expressed as `Optional.empty()`, avoiding leaking whether that ID exists in another tenant.

### 6.1. Do not look up an unscoped ID and check afterwards

Wrong:

```java
Document document = em.find(Document.class, id);
assertCanRead(document, scope);
```

Loading an out-of-scope row can put unauthorized data into the persistence context, metrics, logging, entity listeners, or mapping code before the check finishes. For simple reads, scoping the predicate directly in the DB is safer and cheaper.

### 6.2. Do not omit `tenantId` just because owner is checked

An owner ID may only be unique within one tenant, or a user may belong to multiple tenants. The tenant condition remains an independent policy boundary.

### 6.3. Do not omit `deletedAt IS NULL`

Soft-deleted documents may not be accessible via normal APIs, even for the user who still owns them.

---

## 7. JPQL: Reading by owner or membership

When project members are also allowed to read:

```java
public Optional<Document> findReadableById(
        long documentId,
        AccessScope scope) {

    String jpql = """
        SELECT d FROM Document d
        WHERE d.id = :documentId
          AND d.tenantId = :tenantId
          AND d.deletedAt IS NULL
          AND (
               d.ownerId = :actorId
               OR EXISTS (
                    SELECT m.id
                    FROM ProjectMembership m
                    WHERE m.tenantId = d.tenantId
                      AND m.projectId = d.projectId
                      AND m.userId = :actorId
                      AND m.active = true
               )
               OR :tenantAdmin = true
          )
        """;

    List<Document> results = em.createQuery(
            jpql, Document.class
        )
        .setParameter("documentId", documentId)
        .setParameter("tenantId", scope.tenantId())
        .setParameter("actorId", scope.actorId())
        .setParameter(
            "tenantAdmin",
            scope.tenantAdmin()
        )
        .getResultList();

    return results.stream().findFirst();
}
```

### 7.1. Parenthesize OR predicates

In JPQL, `AND` has different precedence from `OR`. The parentheses above ensure:

```text
tenant AND notDeleted AND (owner OR member OR admin)
```

rather than an expression where a membership/admin branch escapes the tenant check.

### 7.2. `EXISTS` avoids multiplying results

A project can have multiple memberships or role records. `EXISTS` expresses “at least one valid membership exists”, usually giving better cardinality control than `JOIN`ing the ACL table and filtering.

### 7.3. Correlate the tenant of membership and document

Checking only `m.projectId = d.projectId` can fail if project IDs are not globally unique or if anomalous cross-tenant data exists. Same-tenant alignment must be enforced in both queries and the database model.

### 7.4. Admins remain tenant-scoped

The branch `OR :tenantAdmin = true` stays inside the action permission group, while `d.tenantId = :tenantId` remains mandatory outside.

---

## 8. AND/OR parenthesis bugs create data leaks

Wrong:

```sql
WHERE d.tenant_id = :tenantId
  AND d.owner_id = :actorId
   OR d.visibility = 'PUBLIC'
```

Actual logic:

```text
(tenant match AND owner match)
OR public document in any tenant
```

If `PUBLIC` only means “public within the tenant”, the query is wrong.

Right:

```sql
WHERE d.tenant_id = :tenantId
  AND (
       d.owner_id = :actorId
       OR d.visibility = 'PUBLIC'
  )
```

### 8.1. Never append a trailing OR and forget the security predicate

A keyword filter like `(title LIKE ... OR body LIKE ...)` must be wrapped in its own group, then `AND`ed with the mandatory scope.

### 8.2. Test each OR branch separately

A query with multiple grant paths must be tested for each branch—owner, member, admin, public—and cross-tenant cases with matching branches.

### 8.3. Security invariants are outer ANDs

Safe mental model:

```text
mandatoryScope AND (allowedWaysToAccess) AND optionalFilters
```

Never let an optional filter or role branch accidentally OR with the entire `mandatoryScope`.

---

## 9. Dynamic search: never let user filters replace security scope

Suppose the API receives:

```json
{
  "keyword": "contract",
  "status": "DRAFT",
  "ownerId": 999
}
```

If `ownerId` is a business filter, it **must not** replace `scope.actorId()` or `scope.tenantId()`.

### 9.1. Two kinds of predicates

| Kind | Source | Can be omitted? |
|---|---|---|
| Mandatory authorization predicate | Server-side authenticated scope + ACL | No |
| Optional business predicate | Validated request filter | Yes, per search request |
| Sorting/pagination | Request, allowlisted/capped | Yes, does not alter scope |
| Soft-delete/status policy | Business/security policy | Changes only per permitted action |

### 9.2. Do not construct AccessScope from the request DTO

Wrong:

```java
AccessScope scope = new AccessScope(
    request.tenantId(),
    request.ownerId(),
    request.isAdmin()
);
```

Clients can pick those fields arbitrarily. Use a resolver from the trusted security context; request fields act solely as filters within the authorized scope.

### 9.3. Optional owner filters must sit behind authorization

For example, to view user 999's documents, the caller may only see documents that the caller themselves has read permission on; filtering by 999 grants no extra rights.

---

## 10. Criteria API: extract mandatory predicates into a function

With JPA Criteria, policies can be built as typed `Predicate`s.

```java
public final class DocumentSecurityPredicates {

    private DocumentSecurityPredicates() {}

    public static Predicate readable(
            CriteriaBuilder cb,
            CriteriaQuery<?> query,
            Root<Document> document,
            AccessScope scope) {

        Subquery<Long> membership =
            query.subquery(Long.class);

        Root<ProjectMembership> member =
            membership.from(ProjectMembership.class);

        membership.select(member.get("id"))
            .where(
                cb.equal(
                    member.get("tenantId"),
                    document.get("tenantId")
                ),
                cb.equal(
                    member.get("projectId"),
                    document.get("projectId")
                ),
                cb.equal(
                    member.get("userId"),
                    scope.actorId()
                ),
                cb.isTrue(member.get("active"))
            );

        Predicate tenant = cb.equal(
            document.get("tenantId"),
            scope.tenantId()
        );

        Predicate notDeleted = cb.isNull(
            document.get("deletedAt")
        );

        Predicate allowed;

        if (scope.tenantAdmin()) {
            allowed = cb.conjunction();
        } else {
            allowed = cb.or(
                cb.equal(
                    document.get("ownerId"),
                    scope.actorId()
                ),
                cb.exists(membership)
            );
        }

        return cb.and(
            tenant,
            notDeleted,
            allowed
        );
    }
}
```

### 10.1. Why use an outer `cb.and`?

So that tenant and not-deleted conditions are always preserved regardless of whether the inner policy grants via owner, membership, or admin.

### 10.2. `cb.conjunction()` is a true predicate

In the verified tenant-admin branch, the action permission is true while still keeping the tenant/soft-delete predicates. Never replace the entire security predicate with `cb.conjunction()`.

### 10.3. `Subquery` uses the current query's root

Do not build a `Predicate`/`Root` once and try to reuse it across two different `CriteriaQuery` instances; they are bound to their respective query trees.

### 10.4. Policy names and relationships must be explicit

`readable()` should not be used for delete/update if edit permission differs from read permission. Provide a dedicated `editable()`.

---

## 11. Criteria API: Searching with security and optional filters

Title search example:

```java
public List<Document> searchReadable(
        AccessScope scope,
        String keyword,
        int limit) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<Document> cq =
        cb.createQuery(Document.class);

    Root<Document> d = cq.from(Document.class);

    Predicate security =
        DocumentSecurityPredicates.readable(
            cb, cq, d, scope
        );

    List<Predicate> all = new ArrayList<>();
    all.add(security);

    if (keyword != null && !keyword.isBlank()) {
        String escaped = escapeLike(
            keyword.strip().toLowerCase(Locale.ROOT)
        );

        all.add(
            cb.like(
                cb.lower(d.get("title")),
                "%" + escaped + "%",
                '\\'
            )
        );
    }

    cq.select(d)
      .where(all.toArray(Predicate[]::new))
      .orderBy(
          cb.desc(d.get("id"))
      );

    return em.createQuery(cq)
        .setMaxResults(Math.min(
            Math.max(limit, 1), 100
        ))
        .getResultList();
}
```

Illustrative helper to escape `%`, `_`, and `\` in SQL LIKE:

```java
private static String escapeLike(String raw) {
    return raw
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_");
}
```

Actual escape syntax may need verification against dialect/provider and collation. This is just one keyword filter: what matters is that **security is always added before optional business predicates**, regardless of whether the request provides a keyword.

### 11.1. Do not call `where()` twice to accumulate

Wrong:

```java
cq.where(security);
cq.where(keywordPredicate); // Overwrites the previous restriction.
```

`CriteriaQuery.where(...)` sets the restrictions for the query; a subsequent call replaces the prior restriction. The right way is to gather all predicates into one `cb.and(...)`/single `where(...)` call.

### 11.2. Optional filters must not become an outer OR

Wrong:

```java
cq.where(cb.or(security, keywordPredicate));
```

The query would return rows matching the keyword **even when unauthorized**, whenever `keywordPredicate` is true.

### 11.3. Cap pagination

Even when a query is safe, unbounded result sets can cause DoS or leak excessive volumes. Control max page size and sortable/filterable fields.

---

## 12. Spring Data JPA Specification: extend only within scope

With `JpaSpecificationExecutor<Document>`, you can define a Specification for the mandatory scope.

```java
public final class DocumentSpecs {

    private DocumentSpecs() {}

    public static Specification<Document> ownedInTenant(
            AccessScope scope) {

        return (root, query, cb) -> cb.and(
            cb.equal(
                root.get("tenantId"),
                scope.tenantId()
            ),
            cb.equal(
                root.get("ownerId"),
                scope.actorId()
            ),
            cb.isNull(
                root.get("deletedAt")
            )
        );
    }

    public static Specification<Document> titleContains(
            String keyword) {

        return (root, query, cb) -> {
            if (keyword == null || keyword.isBlank()) {
                return cb.conjunction();
            }

            return cb.like(
                cb.lower(root.get("title")),
                "%" + keyword.toLowerCase(Locale.ROOT) + "%"
            );
        };
    }
}
```

Usage:

```java
Specification<Document> spec =
    Specification.where(
        DocumentSpecs.ownedInTenant(scope)
    ).and(
        DocumentSpecs.titleContains(keyword)
    );

Page<Document> page =
    documentRepository.findAll(
        spec,
        pageable
    );
```

**Note:** APIs for creating/combining `Specification` and nullable specifications vary across Spring Data JPA versions. The example illustrates the composition model; use the API available in your actual project.

### 12.1. Specification is not automatically a security boundary

If the repository still exposes `findAll()`, `findById()`, or `findAll(otherSpec)`, a developer may omit the scope. It is safer for the service to expose only policy-enforcing methods and avoid handing the raw repository directly to controllers.

### 12.2. Do not let callers pass a Specification that replaces security

Design:

```java
findAll(userProvidedSpec)
```

is unsafe if callers can optionally drop the mandatory spec. Security must be composed by the server from the verified scope.

### 12.3. `and` vs. `or`

Use:

```text
securitySpec AND businessFilterSpec
```

Do not use:

```text
securitySpec OR businessFilterSpec
```

### 12.4. Count queries must also be scoped

Spring Data may generate a count query for pagination. Verify that every overload/custom count specification preserves mandatory tenant/owner conditions, not only the data query.

---

## 13. Encapsulate the repository to reduce scope omission

An interface designed around use cases:

```java
public interface DocumentAccessRepository {

    Optional<Document> findReadableById(
        long documentId,
        AccessScope scope
    );

    Optional<Document> findEditableById(
        long documentId,
        AccessScope scope
    );

    Page<Document> searchReadable(
        AccessScope scope,
        DocumentSearchFilter filter,
        Pageable pageable
    );

    long countReadable(
        AccessScope scope,
        DocumentSearchFilter filter
    );
}
```

### 13.1. API requires scope from a trusted caller

Methods require `AccessScope`; there is no `findAllDocumentsForEveryone()` broadly exposed.

### 13.2. You do not always need to hand-write the entire JPA repository

A Spring Data repository can be an internal implementation detail inside an adapter. Application services should only call policy-enforcing abstractions; access to raw `EntityManager`/`JpaRepository` should be restricted by architecture and code review.

### 13.3. Method names must reflect the action

`findReadableById` and `findEditableById` differ even though both operate on the `Document` entity.

### 13.4. Do not trust method names if the implementation lacks predicates

Names containing `Secure` or `Authorized` do not guarantee correct SQL. Integration tests and query inspection remain necessary.

---

## 14. `findById` and `EntityManager.find` do not filter by owner automatically

```java
Document document =
    em.find(Document.class, documentId);
```

JPA `find` operates on the entity primary key. If business policy requires `tenantId`/owner, this method **does not automatically add conditions** under the JPA specification.

### 14.1. Do not derive authorization from the primary key

A sequential ID or UUID is just an identifier. Harder-to-guess IDs reduce enumeration risk, but do not replace permission checks.

### 14.2. When can `find` still be used?

If the application already has a proven security layer guaranteeing object authorization before the operation, or database RLS blocks unauthorized rows, `find` may fit certain designs. However, you must understand caching, tenant scope, and transaction boundaries; never assume `find` is secure by default.

### 14.3. `getReference` does not grant authorization

```java
Document ref =
    em.getReference(Document.class, documentId);
```

A reference/proxy might not query the database immediately. Obtaining a reference neither confirms the entity exists nor that the caller may use it.

### 14.4. Better: query scoped by ID

```java
SELECT d FROM Document d
WHERE d.id = :id
  AND d.tenantId = :tenantId
  AND d.ownerId = :actorId
  AND d.deletedAt IS NULL
```

If no row matches, return not-found within scope without revealing whether a document exists elsewhere.

---

## 15. `exists` and `count` are also sensitive data queries

An API:

```http
GET /documents/9876/exists
```

can leak whether someone else's document exists.

Wrong:

```java
boolean exists = repository.existsById(id);
```

if the API means existence **within the caller's scope**.

Right in principle:

```java
Long count = em.createQuery(
        """
        SELECT COUNT(d)
        FROM Document d
        WHERE d.id = :id
          AND d.tenantId = :tenantId
          AND d.ownerId = :actorId
          AND d.deletedAt IS NULL
        """,
        Long.class
    )
    .setParameter("id", id)
    .setParameter("tenantId", scope.tenantId())
    .setParameter("actorId", scope.actorId())
    .getSingleResult();

boolean visible = count > 0;
```

### 15.1. Count can leak aggregate information

Returning “tenant has 25,000 documents” to a member only permitted to see 30 documents is a form of information disclosure even without returning raw rows.

### 15.2. Data query and count query must share the same scope

If the list returns 20 documents while `totalElements` counts 1 million across the entire system, the API has leaked data. The mismatch also breaks pagination accuracy.

### 15.3. Do not use unscoped `exists` to arbitrarily decide HTTP 403/404

Checking existence outside permissions can create an observable difference. Policy should dictate when to conceal resource existence; many APIs return 404 for out-of-scope IDs.

---

## 16. Pagination: filter permissions before paginating

Wrong processing order:

```java
List<Document> all =
    repository.findAll(pageable).getContent();

return all.stream()
    .filter(d -> canRead(d, scope))
    .toList();
```

### 16.1. Why is filtering after pagination wrong?

- Unauthorized data was already read into memory.
- The page may end up with only 2 items even though valid documents exist on later pages.
- Total row count can leak unauthorized documents.
- Sorting/relevance can be skewed by excluded documents.
- Latency increases and entity listeners/lazy loads may see out-of-scope data.

### 16.2. Right: scope in WHERE before LIMIT/OFFSET

```sql
SELECT d.*
FROM document d
WHERE d.tenant_id = :tenant_id
  AND d.owner_id = :actor_id
  AND d.deleted_at IS NULL
ORDER BY d.id DESC
LIMIT :limit OFFSET :offset;
```

### 16.3. Keyset pagination must also be scoped

```sql
WHERE d.tenant_id = :tenant_id
  AND d.owner_id = :actor_id
  AND d.deleted_at IS NULL
  AND d.id < :cursor_id
ORDER BY d.id DESC
LIMIT :limit;
```

A cursor containing an ID does not turn into permission; every subsequent page must continue enforcing mandatory scope.

### 16.4. Sort allowlist

Do not let users sort by arbitrary entity paths such as `owner.passwordHash`, `internalRiskScore`, or unauthorized relationships. Sort fields must be allowed by the API contract and permissions.

---

## 17. Project memberships, sharing, and role-based permissions

In this lesson, read permission is owner **or** active project member. Edit permission may require editor/admin:

```java
String jpql = """
    SELECT d FROM Document d
    WHERE d.id = :id
      AND d.tenantId = :tenantId
      AND d.deletedAt IS NULL
      AND (
           d.ownerId = :actorId
           OR EXISTS (
               SELECT m.id
               FROM ProjectMembership m
               WHERE m.tenantId = d.tenantId
                 AND m.projectId = d.projectId
                 AND m.userId = :actorId
                 AND m.active = true
                 AND m.role IN :roles
           )
           OR :tenantAdmin = true
      )
    """;
```

Parameter:

```java
.setParameter(
    "roles",
    List.of(ProjectRole.EDITOR, ProjectRole.ADMIN)
)
```

### 17.1. Read and write roles differ

`VIEWER` must not be used as an owner substitute for an UPDATE. Do not reuse a `findVisible` method and assume every visible entity is mutable.

### 17.2. Memberships can expire or be revoked

An active flag, expiry time, or revocation version must be part of the policy by design. The query checks `m.active=true` only if the application defines that flag as meaning the permission is currently valid.

### 17.3. Project membership and tenant ID

A membership in a Project belonging to another tenant must never grant access to the current Document. Correlating `m.tenantId = d.tenantId` is a critical safeguard.

### 17.4. Special handling for tenant-admin

An admin role is only accepted after server-side verification; never trust a boolean sent by the client.

---

## 18. Group sharing and multi-source ACLs

A large system may grant access via:

- Direct owner.
- Project membership.
- Team/group membership.
- Direct user share grants.
- Organization unit.
- Tenant admin.
- Resource classification/visibility policy.
- Time-limited access grants.

The contract may look like:

```text
sameTenant
AND notDeleted
AND resourceClassificationAllowed
AND (
    owner
    OR projectMember
    OR directShare
    OR groupShare
    OR tenantAdmin
)
```

### 18.1. Do not OR grant sources outside tenant scope

Each grant branch only opens access **within** the appropriate tenant and resource state.

### 18.2. Do not check only the role name

A role like `ADMIN` must include the scope of that role. Being an ADMIN of project X does not automatically permit editing documents in project Y.

### 18.3. Deny rules have their own precedence

If the system has explicit denies, legal holds, or restricted classifications, the policy may need `AND NOT denied`. A simple OR of grants is not enough to express deny precedence.

### 18.4. Dynamic ACLs affect query complexity

Multiple `EXISTS` clauses can consume significant CPU/index work. You can optimize via indexes, materialized permission views, or authorized resource sets, provided there is invalidation when ACLs change.

---

## 19. Search projections/DTOs must also be scoped

Not only entity queries are sensitive. A DTO projection can still leak titles, metadata, or owner identities:

```java
public record DocumentSummary(
    Long id,
    String title,
    Long ownerId
) {}
```

JPQL:

```java
List<DocumentSummary> summaries =
    em.createQuery(
        """
        SELECT new com.example.docs.api.DocumentSummary(
            d.id, d.title, d.ownerId
        )
        FROM Document d
        WHERE d.tenantId = :tenantId
          AND d.deletedAt IS NULL
          AND d.ownerId = :actorId
        ORDER BY d.id DESC
        """,
        DocumentSummary.class
    )
    .setParameter("tenantId", scope.tenantId())
    .setParameter("actorId", scope.actorId())
    .getResultList();
```

### 19.1. DTOs are not an authorization mechanism

Returning fewer fields can reduce data exposure, but does not fix a query returning unauthorized rows.

### 19.2. Aggregate projections must also be scoped

`SELECT d.status, COUNT(d)` must apply the right tenant/ACL predicates before `GROUP BY`, otherwise statistics can leak others' data.

### 19.3. Query streams must also be scoped

`getResultStream()` does not make a query missing `WHERE` safe. Streams also have resource lifecycle considerations within transactions.

---

## 20. JOIN associations can leak related data

Suppose Document has an association:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Project project;
```

A query:

```java
SELECT d FROM Document d
JOIN FETCH d.project
WHERE d.tenantId = :tenantId
```

scopes Document's tenant, yet the `project` association could point to the wrong tenant if the database does not enforce relationship integrity. When serializing the DTO, another tenant's Project information could leak.

### 20.1. Cross-tenant relationships must be guarded on the write path

When assigning `Document.project`, the service must verify that Project belongs to the right tenant. Never use:

```java
em.getReference(Project.class, request.projectId());
```

without verifying tenant and corresponding permissions.

### 20.2. FK does not enforce tenant by default

A foreign key `document.project_id REFERENCES project(id)` guarantees the project ID exists, **not** that `document.tenant_id = project.tenant_id`.

### 20.3. Composite foreign keys as defense in depth

On supporting DBs:

```sql
ALTER TABLE project
ADD CONSTRAINT uk_project_tenant_id
UNIQUE (tenant_id, id);

ALTER TABLE document
ADD CONSTRAINT fk_document_project_tenant
FOREIGN KEY (tenant_id, project_id)
REFERENCES project (tenant_id, id);
```

This prevents a Document from referencing another tenant's Project when columns are mapped properly, complementing service authorization.

### 20.4. FK only confirms consistency, not permission

A Project in the same tenant does not mean the user has permission to create a Document in that Project. Membership/role checks are still required separately.

---

## 21. Lazy loading does not automatically re-run endpoint policies

An already-loaded entity may hold lazy associations. Calling:

```java
document.getComments().size();
```

causes the provider to issue an extra query to load Comments. Do not assume every lazy load automatically applies object-level authorization under the same initial policy.

### 21.1. Visible parent does not mean all children are visible

A Comment might have its own visibility, moderation status, private attachments, or author-only flag. The contract of `Document.comments` must define whether all comments share the same scope or need separate filtering.

### 21.2. DTO or repository queries for children

Instead of serializing an arbitrary entity graph, query:

```sql
WHERE comment.document_id = :document_id
  AND comment.tenant_id = :tenant_id
  AND ...child-specific access conditions...
```

### 21.3. Open Session in View is not a security control

Keeping the persistence context open in the view allows lazy loading during serialization, but does not ensure authorization for every association and can trigger unintended queries.

### 21.4. Avoid leaking through debug/toString

Entity `toString()` or log serialization traversing lazy associations automatically can dump out-of-scope data into logs. Limit logged fields and avoid automatic graph traversal.

---

## 22. Updating records: check permissions inside the write transaction

A service:

```java
@Service
public class DocumentCommandService {

    private final DocumentAccessRepository repository;

    public DocumentCommandService(
            DocumentAccessRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void rename(
            long documentId,
            String title,
            AccessScope scope) {

        Document document =
            repository.findEditableById(documentId, scope)
                .orElseThrow(
                    () -> new DocumentNotFoundException()
                );

        document.rename(title);
    }
}
```

`findEditableById` must enforce the **write authorization predicate**, not just tenant.

### 22.1. Never let callers load Document via an unscoped findById

A controller should not be allowed to mutate a managed entity arbitrarily and hope the service blocks it later. The write path should own the entire transaction and permission checks.

### 22.2. Transferring ownership is a separate command

If the business supports ownership transfer:

```text
canTransferOwner = owner/admin policy + target user in tenant
```

Do not let a generic `PATCH /documents/{id}` bind `ownerId` from the payload.

### 22.3. Soft delete is still a write operation

A user permitted to read a Document is not automatically permitted to soft-delete it. Require `findDeletableById`/`canDelete` with its own policy.

---

## 23. Race conditions when permissions are revoked

Timeline:

```text
Tx A                              Tx B
--------------------------------  ------------------------------
A checks user is still EDITOR
                                  Admin revokes membership
                                  COMMIT
A modifies Document
A COMMIT
```

Depending on transaction isolation, locking, and policy, A may commit after the permission was already revoked.

### 23.1. Define revocation semantics

- Does the permission only need to be valid **when the command starts**?
- Or must it still be valid **at write/commit time**?
- Is near-instant revocation required?
- Do external systems hold cached grants?

You cannot guarantee all semantics solely with a `SELECT` before `UPDATE`.

### 23.2. Measures depending on requirements

- Lock the membership row and/or document inside the transaction.
- Conditional DML with authorization predicates in the same statement.
- Optimistic policy version or grant version.
- Serializable isolation/DB RLS depending on workload.
- Revocation events to invalidate permission caches.
- Accepting a bounded revocation propagation window if allowed by policy.

### 23.3. `@Version` only protects the entity version

`@Version` on Document detects concurrent writes on Document, but does not automatically detect a revoked membership in another table.

---

## 24. Bulk UPDATE is a common place where authorization is missed

JPQL bulk DML:

```java
int changed = em.createQuery(
        """
        UPDATE Document d
        SET d.deletedAt = :now
        WHERE d.tenantId = :tenantId
          AND d.ownerId = :actorId
          AND d.deletedAt IS NULL
          AND d.id IN :ids
        """
    )
    .setParameter("now", Instant.now())
    .setParameter("tenantId", scope.tenantId())
    .setParameter("actorId", scope.actorId())
    .setParameter("ids", ids)
    .executeUpdate();
```

This illustrates **owner-only soft delete**, without applying an editor-membership policy. If the command allows editors to delete, include the corresponding predicate; never run an owner-only query and assume the full business policy is implemented.

### 24.1. Mandatory predicates must sit directly inside the bulk WHERE

Wrong:

```java
UPDATE Document d
SET d.deletedAt = :now
WHERE d.id IN :ids
```

Callers can pass IDs from other tenants/owners. A single call can affect numerous unauthorized rows.

### 24.2. Bulk DML bypasses per-entity lifecycle

JPQL bulk update/delete does not go through entity callbacks/dirty checking per managed entity like normal mutations. Never rely on `@PreUpdate`, `@PreRemove`, or `@Version` by default to guarantee authorization/optimistic locking for bulk DML.

### 24.3. Persistence context can become stale

Bulk updates do not automatically sync managed entity instances currently in the persistence context. Design `flush`/`clear` or separate scope to avoid reading stale data.

### 24.4. Check the affected row count

`executeUpdate()` returns the count of affected rows/entities per provider semantics. If the client asks to delete 5 documents but only 3 rows are authorized, define the contract: partial success, all-or-nothing, or `404/403`. Never silently report all 5 deleted.

---

## 25. Bulk DELETE carries the same risks

Wrong:

```java
em.createQuery(
    "DELETE FROM Document d WHERE d.id IN :ids"
).setParameter("ids", ids)
 .executeUpdate();
```

More accurate for an owner-only policy:

```java
em.createQuery(
    """
    DELETE FROM Document d
    WHERE d.tenantId = :tenantId
      AND d.ownerId = :actorId
      AND d.id IN :ids
    """
)
.setParameter("tenantId", scope.tenantId())
.setParameter("actorId", scope.actorId())
.setParameter("ids", ids)
.executeUpdate();
```

### 25.1. Do not switch hard-delete/soft-delete semantics arbitrarily

If data has retention/audit/soft-delete policies, hard DELETE may be forbidden even for the owner. Check the action policy before choosing SQL.

### 25.2. Cascades differ from per-entity remove

Bulk DELETE does not automatically execute JPA per-entity cascades/lifecycle callbacks. Foreign key constraints and DB cascades have different semantics and require separate design.

### 25.3. Dynamic native bulk SQL is even riskier

Native SQL built by concatenating strings from the request can both lack authorization predicates and introduce SQL injection risk. Use bind parameters and control identifiers/allowlists.

---

## 26. Native SQL must enforce scope manually

JPQL/Criteria object mappings do not guarantee native SQL understands Java-side `@Filter` or application policies.

Wrong:

```java
em.createNativeQuery(
    "SELECT * FROM document WHERE id = ?"
);
```

Right for tenant/owner scope:

```java
List<?> rows = em.createNativeQuery(
        """
        SELECT id, title
        FROM document
        WHERE id = :id
          AND tenant_id = :tenantId
          AND owner_id = :actorId
          AND deleted_at IS NULL
        """
    )
    .setParameter("id", documentId)
    .setParameter("tenantId", scope.tenantId())
    .setParameter("actorId", scope.actorId())
    .getResultList();
```

### 26.1. Native queries do not inherit all provider filters

Hibernate filters/soft-delete extensions may not apply to arbitrary native SQL. When security relies on them, native queries must be reviewed carefully.

### 26.2. SQL injection differs from omitted authorization

Bind parameters prevent SQL injection through values, yet the query can still miss the tenant predicate. A perfectly parameterized SQL query can still return unauthorized data.

### 26.3. Dynamic table/column names

SQL identifiers generally cannot be bound as values; if dynamic sort/fields are needed, use constant allowlists and never concatenate raw user text.

---

## 27. SQL reports, aggregates, and exports must preserve scope

A reporting endpoint:

```sql
SELECT d.status, COUNT(*)
FROM document d
WHERE d.tenant_id = :tenantId
  AND d.owner_id = :actorId
  AND d.deleted_at IS NULL
GROUP BY d.status;
```

Omitting the owner/membership logic, even when returning only counts, can leak another user's data.

### 27.1. Totals and counts are also data

An analyst barred from viewing private customers is not necessarily allowed to view tenant-wide aggregations if policy forbids it.

### 27.2. Exports are often riskier than list screens

A CSV export endpoint or scheduled reporting job can read millions of records. Never drop scope because something runs in batch or is “internal”.

### 27.3. Background workers need explicit service identities

Scheduled jobs without an end-user principal still need a `JobAccessScope` or explicit service-account role with defined purpose and permissions. Never fall back to “no user means query everything”.

### 27.4. Admin reports differ from user reports

If business rules truly allow tenant admins to view tenant-wide statistics, the query needs the tenant predicate and verified admin authority. Never reuse an unscoped database-wide SQL query.

---

## 28. Insert/create also requires permission checks

Security is not only SELECT/UPDATE/DELETE. When creating a Document:

```java
@Transactional
public Long create(
        CreateDocumentCommand command,
        AccessScope scope) {

    Project project = projectRepository
        .findCreatableProjectById(
            command.projectId(),
            scope
        )
        .orElseThrow(
            () -> new ProjectNotFoundException()
        );

    Document doc = documentFactory.create(
        scope.tenantId(),
        scope.actorId(),
        project,
        command.title()
    );

    em.persist(doc);
    return doc.getId();
}
```

### 28.1. Take tenant/owner only from scope

Never take arbitrary `tenantId`/`ownerId` from a user request as authoritative. For an admin creating on behalf of another user, require a dedicated command/action policy.

### 28.2. Link only to authorized parents

A Project existing does not mean the caller can create documents inside it. `findCreatableProjectById` must check both tenant and creation permission.

### 28.3. DB FKs and NOT NULL do not verify permission

A valid project ID can still belong to another user/tenant. Schema constraints protect data relationships, while authorization predicates protect actions.

---

## 29. Mass assignment: do not merge DTOs into entities arbitrarily

Wrong:

```java
Document detached = objectMapper.convertValue(
    requestBody,
    Document.class
);

em.merge(detached);
```

If the DTO can carry `ownerId`, `tenantId`, `deletedAt`, `version`, or `status`, callers can attempt to alter sensitive fields. Furthermore, `merge` copies state onto a managed entity—it is not an authorization check.

### 29.1. Use command DTOs with allowlisted fields

```java
public record RenameDocumentCommand(
    String title
) {}
```

The service loads the **editable entity within scope**, then calls:

```java
document.rename(command.title());
```

### 29.2. Do not let HTTP serialization dictate persistence state

JPA entities should not be exposed directly as public PATCH schemas. Domain methods protect invariants and the repository enforces authorization.

### 29.3. Versions must be handled intentionally

If the API supports optimistic concurrency via version or ETag, the server must verify it per policy; never let clients set `@Version` directly and trust JPA to enforce it properly.

---

## 30. Optimistic locking and authorization conditions are separate layers

```java
@Version
private long version;
```

`@Version` detects concurrent updates to Document. It does not check tenant/owner automatically.

### 30.1. An update can have a valid version yet wrong owner

If the application loads an out-of-scope Document, a valid version does not make the operation authorized.

### 30.2. Permission revocation does not change `Document.version`

Removing a membership may leave the Document row untouched. An optimistic update on Document does not automatically detect revoked permissions in another table.

### 30.3. If atomic authorization at write time is needed

You may need:
- Query/conditional UPDATE with complete security predicates.
- DB RLS `WITH CHECK`.
- Appropriate locks on membership/Document.
- Version/grant revisions.
- Designed isolation level or workflow policy.

No single `@Version` annotation solves all of these.

---

## 31. Soft delete and business state

Typically:

```sql
AND d.deleted_at IS NULL
```

is part of the visibility scope.

However, a “Trash” view may need to read deleted documents that the owner still has access to.

### 31.1. Define action-specific policies

- `findReadable`: not deleted.
- `findTrashForOwner`: deleted, owned within tenant.
- `findRestorable`: deleted and user has restore permission.
- `findForAudit`: special audit permission, tenant scoped.

### 31.2. Do not pass an unchecked filter-bypass boolean from the client

Wrong:

```java
if (!request.includeDeleted()) {
    predicate.add(notDeleted);
}
```

if any caller can turn on `includeDeleted=true` to view hidden records. Only authorized service actions may alter the policy.

### 31.3. Other visibility flags

`DRAFT`, `PRIVATE`, `ARCHIVED`, `LEGAL_HOLD`, `CONFIDENTIAL` can alter read/edit/delete permissions. A generic soft-delete predicate is insufficient for full business policy.

---

## 32. Hibernate filters, multi-tenancy, and soft-delete extensions

Some Hibernate versions support `@Filter`, session filters, multi-tenant discriminators, or SQL restrictions.

Provider-specific conceptual example:

```java
@FilterDef(
    name = "tenantFilter",
    parameters = @ParamDef(
        name = "tenantId",
        type = Long.class
    )
)
@Filter(
    name = "tenantFilter",
    condition = "tenant_id = :tenantId"
)
```

Exact usage, annotation imports, and `@ParamDef` configuration depend on the Hibernate version; this is not a Jakarta Persistence standard annotation.

### 32.1. Filters forgotten to be enabled

If calling:

```java
session.enableFilter("tenantFilter")
    .setParameter("tenantId", scope.tenantId());
```

is required and one code path forgets to enable it, data can leak. That is why a session filter alone is not a sufficiently strong default security boundary.

### 32.2. Do not assume filters apply to every access path

`EntityManager.find`, direct ID loads, associations, native SQL, bulk DML, and cached entities may behave differently across Hibernate/provider versions and filter features. Test specifically.

### 32.3. `@Where`/SQL restrictions cannot express all dynamic ACLs

A static SQL restriction such as `deleted=false` knows nothing about the authenticated actor, active memberships, or whether the request is read or write.

### 32.4. Defense in depth

Provider filters can reduce repeated conditions, yet the application still needs architectural policies and tests. For high isolation requirements, database RLS or database/schema-per-tenant can strengthen protection when properly designed.

---

## 33. Database Row-Level Security (RLS)

Some databases, such as PostgreSQL, allow database policies to restrict rows for SELECT/INSERT/UPDATE/DELETE.

**Owner-only policy illustration only** on table `document`:

```sql
ALTER TABLE document
ENABLE ROW LEVEL SECURITY;

CREATE POLICY doc_owner_policy
ON document
USING (
    tenant_id =
        current_setting('app.tenant_id', true)::bigint
    AND owner_id =
        current_setting('app.actor_id', true)::bigint
)
WITH CHECK (
    tenant_id =
        current_setting('app.tenant_id', true)::bigint
    AND owner_id =
        current_setting('app.actor_id', true)::bigint
);
```

This policy only fits an **owner-only** model. If the application allows project members to read/edit, RLS must incorporate the corresponding ACL logic; never copy an owner-only policy and assume shared documents are supported.

### 33.1. `USING` and `WITH CHECK`

In PostgreSQL RLS:
- `USING` restricts which existing rows are visible/targeted per operation.
- `WITH CHECK` restricts new values written via INSERT/UPDATE under the policy.

Being allowed to see a row does not mean being allowed to change the row's tenant/owner.

### 33.2. Set context per transaction

A design may use transaction-local settings:

```sql
SELECT set_config('app.tenant_id', '42', true);
SELECT set_config('app.actor_id', '501', true);
```

Set inside the transaction on the **exact DB session/connection** executing the query. The `true` argument to `set_config` in PostgreSQL indicates local to the current transaction.

### 33.3. Connection pools and session contamination

If session-level variables are used without resetting, connection reuse can leak an old tenant context into a new request. Transaction-local context/connection lifecycles must be rigorously verified.

### 33.4. RLS bypass privileges

PostgreSQL has role/superuser/table-owner behaviors that can bypass RLS depending on configuration. The runtime application role must not be a privileged role able to skip policies; check DB privileges and options such as `FORCE ROW LEVEL SECURITY` when needed.

### 33.5. RLS does not solve all authorization by itself

Policies with membership subqueries, caches, cross-tenant FKs, service-account jobs, `SECURITY DEFINER` functions, or reporting queries still require careful design. RLS is a strong defense layer, not a substitute for threat modeling and tests.

---

## 34. Multi-tenancy strategies: Database/schema/row

Common models:

| Model | Data separation | Security caveats |
|---|---|---|
| Database per tenant | Separate DB | Tenant routing credentials, cross-DB access |
| Schema per tenant | Separate schema | Search path/schema routing, pool isolation |
| Shared table + `tenant_id` | Shared table rows | Mandatory tenant predicate/RLS/composite FKs |

### 34.1. Row-level tenancy needs explicit WHERE

With shared tables, the tenant condition is a mandatory boundary in every query and write.

### 34.2. Schema-per-tenant still needs owner ACLs

Separating schemas does not stop user A from reading user B's Document within the same tenant.

### 34.3. Database-per-tenant still has routing risk

A request routed to the wrong tenant's database can cause massive data leakage. Tenant resolution/auth must ensure accurate datasource selection.

### 34.4. Do not mix tenant contexts in the same persistence context

A long-lived EntityManager/session switching tenant contexts mid-flight can hold managed/cached entities from the prior scope. Design proper transaction/request scoping and never switch tenant sessions arbitrarily.

---

## 35. Caches and ownership scope

JPA L1 cache in `EntityManager` is keyed by entity identity; L2/query caches depend on provider/config. They are not authorization engines.

### 35.1. Querying by ID may return an already-loaded managed entity

If an out-of-scope entity is already in the persistence context, `em.find()` may return it from L1 without issuing new SQL. You cannot rely on a DB predicate if you do not run a scoped query.

### 35.2. Shared L2 caches need tenant-aware identity

In multi-tenancy, the provider must configure cache keys/tenant discrimination accurately. A custom `Map<Long,Document>` cache can collide when the same ID appears across tenants.

### 35.3. Caching access decisions requires invalidation

If permission is revoked, a cached `canEdit=true` becomes stale. Define TTL, event invalidation, grant revision, or strong consistency per SLA.

### 35.4. HTTP/application caches also need scope

A cache key with only `documentId` can serve another user's data. Include tenant/scope/policy version, or only cache data where authorization is re-evaluated.

### 35.5. Never cache raw entities and share them across users

Managed entities are not thread-safe and are not security-safe DTOs. Outbound data should be mapped under the caller's field-level policy.

---

## 36. Field-level authorization differs from row-level authorization

Even when a user can read a Document, they may not be permitted to see:

- Internal review notes.
- Owner email.
- Confidential legal attachments.
- Private audit events.
- Financial metadata.
- Security classification.

### 36.1. A scoped row query is necessary, not sufficient

A DTO projection must select only the fields the caller is permitted to view.

### 36.2. Never `SELECT d` and serialize all getters

JPA entities can hold sensitive basic fields and associations. Use allowlisted DTOs/resolvers; never serialize arbitrary entity graphs.

### 36.3. Field-level policy can affect count/search

If callers cannot view `internalStatus`, they likely must not filter or sort by it either, as response counts/order can disclose information.

---

## 37. Sorting, filtering, and SQL injection

Input:

```json
{
  "sortBy": "title",
  "sortDirection": "asc"
}
```

An allowlist:

```java
private static final Set<String> ALLOWED_SORTS =
    Set.of("id", "title", "createdAt");
```

### 37.1. Never concatenate client identifiers directly

Wrong:

```java
String jpql = "SELECT d FROM Document d ORDER BY d."
    + request.sortBy();
```

Since field names cannot normally be bound as parameters, dynamic paths must be whitelisted and checked against metadata.

### 37.2. Parameterize values

```java
query.setParameter("tenantId", scope.tenantId());
```

Never concatenate `tenantId` or keywords arbitrarily into JPQL strings.

### 37.3. Injection differs from missing authorization

A properly parameterized query can still lack a tenant predicate. Conversely, a query with the right tenant predicate can still be vulnerable to injection if raw inputs are concatenated into SQL.

### 37.4. Whitelisting sort does not replace row scope

Valid sorting must still apply after filtering down to authorized data.

---

## 38. Testing IDOR/BOLA across user/tenant pairs

A test fixture should have at minimum:

```text
Tenant T1:
    User A: owner Document D1
    User B: owner Document D2
    User A: viewer Project P3 (Document D3 owned by B)

Tenant T2:
    User C: owner Document D4

Soft deleted:
    Document D5 owned by A
```

Verify:

| Caller | Resource | Action | Expected |
|---|---|---|---|
| A/T1 | D1 | READ | Allowed |
| A/T1 | D2 | READ | Denied if not shared |
| A/T1 | D3 | READ | Allowed if membership active |
| A/T1 | D3 | EDIT | Denied if role VIEWER |
| A/T1 | D4/T2 | READ | Denied |
| A/T1 | D5 deleted | Normal READ | Denied |
| Admin T1 | D1/D2 | READ | Per tenant-admin policy |
| Admin T1 | D4/T2 | READ | Denied |
| Anonymous | Any | READ | Denied |
| B/T1 | D1 | UPDATE | Denied unless editor/owner |

### 38.1. Test with real IDs belonging to others

Do not test only nonexistent random IDs. Test **real existing IDs** outside the caller's permissions.

### 38.2. Test count/exists as well

Returning `false`/`0` for out-of-scope resources is usually better than revealing the entity exists but is forbidden, depending on API policy.

### 38.3. Test read and write separately

The same user may be able to read D3 without editing it. Testing only GET leaves PATCH/DELETE vulnerabilities exposed.

---

## 39. Test every query path, not just one endpoint

Coverage table:

| Query path | Required test |
|---|---|
| `findReadableById` | ID outside tenant/owner |
| Search/list | Does not leak unreadable documents |
| Count/exists | Does not leak unauthorized counts |
| Pagination | total/page scoped |
| DTO projection | Both rows and fields scoped |
| Export CSV | No cross-tenant data leakage |
| Aggregate dashboard | Scope on GROUP BY source rows |
| Lazy association | Child-specific visibility |
| Bulk update | Does not modify unauthorized rows |
| Bulk delete | Does not delete unauthorized rows |
| Native SQL | Explicit tenant/owner filters |
| Scheduled job | Service-account scope |
| Cache hit | Does not bypass permission check |
| Permission revoke | Cached grants do not exceed SLA |
| Create with Project ID | Does not link out-of-scope Project |
| Transfer owner | Action-specific policy |
| Soft delete/restore | Correct lifecycle/action scope |

### 39.1. New queries must have negative tests

When adding a new repository method, add tests confirming user A cannot read/edit B's row or tenant T2's row, even if the client guesses the ID.

### 39.2. Test SQL behavior on a real provider

Mocks do not prove JPQL WHERE/EXISTS/Criteria actually filters correctly. Integration tests against a database of the target dialect catch predicate, join, and RLS bugs.

### 39.3. Tests do not replace policy review

A fixture missing certain grant/deny combinations can miss bugs. Property-based tests/matrix tests can cover many role/tenant/owner combinations.

---

## 40. Special test case: OR predicate precedence

Suppose user A/T1 is a viewer of Project P1; user C/T2 is also a member of Project P1 with the same numeric project ID.

A flawed query:

```sql
WHERE d.tenant_id = 1
  AND d.owner_id = 501
   OR EXISTS (SELECT 1 FROM memberships ...)
```

could return D4/T2.

### 40.1. Expected

Never return cross-tenant results, **even when the membership subquery evaluates to true**.

### 40.2. Test the admin branch

Tenant admin T1 may only view T1. Do not test admin using a database with only T1; seed T2 as well.

### 40.3. Test combinations with keywords

A keyword matching D4/T2 must never make D4 appear due to an improperly ORed optional filter.

---

## 41. Testing the impact of permission revocation

Scenarios:

1. A has EDITOR permission; update succeeds.
2. Membership changes to VIEWER; new update is blocked.
3. Membership becomes inactive; new read is blocked.
4. Cache refreshes according to policy.
5. A transaction already started before revocation: behaves per defined consistency contract.
6. User switches active tenant in session: persistence context/cache does not leak old scope.
7. Admin T1 loses admin rights: subsequent queries are blocked.

### 41.1. Do not test only with a mocked boolean role

Validate the real membership store/query, transaction boundaries, and cache behavior.

### 41.2. Define the revocation SLA

If the rule is “revoked permissions take effect immediately”, long-TTL cached permissions violate it; use an appropriate permission-version/transaction-consistency strategy.

---

## 42. Reviewing static and dynamic queries

When code-reviewing a query, ask:

1. Whose query is this (which actor)?
2. From which trusted source does the Tenant ID come?
3. Is the action READ/EDIT/DELETE/EXPORT/ADMIN?
4. Are mandatory predicates at the SQL/JPQL root?
5. Are OR branches enclosed **inside** the tenant restriction?
6. Is there an EXISTS/ACL join and does it enforce same-tenant alignment?
7. Are soft-delete/status/classification policies applied?
8. Are count/totals scoped identically to the data query?
9. Could entity relationships pull cross-tenant data into the graph?
10. Is there any direct ID load via `find`/`getReference`?
11. Is there any bulk DML or native SQL bypassing provider filters?
12. Could caching make policies stale or cross-tenant?
13. Are there background/job paths lacking a principal?
14. Do DTO fields expose unauthorized information?
15. Are there negative tests for same-tenant/different-owner and cross-tenant?

### 42.1. Do not rely on method names

`findSecureDocuments` is just a name. Predicates and proof tests are what matter.

### 42.2. Do not “fix” missing permissions by hiding UI elements

Hiding an Edit button on the frontend is UX, not blocking direct HTTP requests. The backend must protect queries and mutations.

---

## 43. Monitoring and access auditing

Security events to record per policy:

- Actor/tenant/request correlation ID.
- Action: document read, edit, delete, download.
- Resource ID or safe reference.
- Allow/deny decision and categorized reason.
- Policy version/revision if applicable.
- Command outcome and transaction status.
- Avoid logging raw secrets/PII beyond audit needs.

### 43.1. Do not log the entity graph

A denied access path should not print the entire Document or relations to logs, as that is also a data leak.

### 43.2. Anomaly signals

- Many requests cycling sequential IDs.
- Spikes in 404/denied accesses.
- Unusual query/export volumes.
- Frequent cross-tenant attempts.
- RLS denials or query count mismatches.

### 43.3. Auditing does not replace authorization

Logging unauthorized access after returning the data is not prevention. Security conditions must be enforced before/alongside data access.

---

## 44. Performance of mandatory predicates

Applying `tenantId`/owner/membership in every query has some cost, yet dropping them for performance is the wrong priority.

### 44.1. Index for query patterns

Example:

```sql
CREATE INDEX ix_document_tenant_owner_live
ON document (tenant_id, owner_id, id);
```

If the DB supports partial indexes:

```sql
CREATE INDEX ix_document_live_tenant_owner
ON document (tenant_id, owner_id, id)
WHERE deleted_at IS NULL;
```

Syntax and performance depend on the database; this is a PostgreSQL-like example.

### 44.2. Index membership lookups

```sql
CREATE INDEX ix_membership_read
ON project_membership (
    tenant_id, project_id, user_id, active
);
```

Create composite/partial indexes matching role/expiry policies; measure SQL EXPLAIN rather than blindly adding indexes.

### 44.3. EXISTS can beat joins in some use cases

When checking only whether a grant exists, `EXISTS` avoids duplicate rows caused by joins. Still, the planner, indexes, and data distribution determine real performance.

### 44.4. Caching permission results has trade-offs

Caching can reduce query cost, but requires a revocation/invalidation contract. Never sacrifice access control solely to cut DB queries.

---

## 45. Repository architecture: security by design

A flow should be structured as:

```text
HTTP/Job/Event
     |
     v
Authentication + trusted tenant resolution
     |
     v
AccessScope (actor, tenant, verified roles)
     |
     v
Application service (action-specific policy)
     |
     v
Scoped repository query
     |
     +-- mandatory tenant predicate
     +-- mandatory owner/ACL predicate
     +-- soft-delete/classification constraints
     +-- optional business filters (AND)
     |
     v
Database (+ constraints/RLS when present)
     |
     v
Allowed DTO / result
```

### 45.1. Fewer shortcuts

Restrict controllers from calling raw `EntityManager` directly or using generic `findAll()` repository methods on protected entities.

### 45.2. Default-deny

If there is no authenticated scope, no role, or the security predicate cannot be built, fail closed. Never fall back to an unscoped query.

### 45.3. Service-account exceptions need a policy

A batch data migration may need privileges beyond normal actors, but that must be an explicit privileged operation with auditing and credential controls, never `if (user == null) skipFilter`.

---

## 46. Typical anti-patterns

| Anti-pattern | Vulnerability | Right approach |
|---|---|---|
| `findById(id)` in user endpoint | IDOR/BOLA | Query scoped by tenant/ACL |
| `@PreAuthorize("authenticated")` is enough | Missing object permission check | Row-level authorization |
| Tenant/owner taken from request | Caller picks own scope | Server-resolved `AccessScope` |
| Tenant-only query for private records | Same-tenant users read each other | Owner/membership policy |
| `tenant AND owner OR public` | OR escapes tenant | `tenant AND (owner OR public)` |
| `where(security); where(filter)` | Criteria WHERE overwritten | Single AND composition |
| Filter after pagination | Reads/leaks unauthorized rows, broken pages | WHERE before LIMIT |
| Tenant-wide count for user | Information leakage | Scoped count |
| Unscoped `existsById` | Resource existence leak | Scoped exists |
| View permission reused for update | Viewer edits documents | Action-specific editable predicate |
| Bulk UPDATE by `id IN` | Modifies unauthorized rows | Mandatory predicates in DML |
| Native query missing tenant | Cross-tenant leak | Explicit scope/RLS |
| Hibernate filter forgotten to enable | Bypassed isolation | Defense-in-depth + tests |
| `getReference(Project,id)` on create | Cross-tenant association | Validate project rights |
| FK on project ID only | Allows cross-tenant link | Composite FK + service auth |
| Returning JPA entity directly | Field/lazy data leak | Authorized DTO |
| Cache key with only documentId | Cross-user/tenant leak | Scope-aware cache |
| ADMIN role unchecked for tenant | Privilege escalation | Scoped admin authority |
| Background job missing principal → all | Privilege escalation | Explicit service scope |
| Using UUID instead of permission check | Unpredictability ≠ authorization | Verify object access |
| Delete membership without cache invalidation | Access persists after revoke | TTL/version/invalidation |
| Testing only nonexistent random IDs | Misses IDOR | Seed real unauthorized IDs |
| Restricting only UI button | Backend still callable directly | Enforce server-side |

---

## 47. Practice exercises

### Exercise 1. Is `findById` enough?

A controller receives a Document ID and calls `em.find()`.

**Answer:** No. JPA fetches by PK and does not enforce tenant/owner ACLs automatically.

### Exercise 2. Changing `ownerId` in URL

User A passes `ownerId=B` to a list API.

**Answer:** Never use `ownerId` from the request as the authorization scope. Even if filtering by owner B is allowed, the query must still be ANDed with A's mandatory access policy.

### Exercise 3. Tenant admin

Admin T1 requests a Document in T2.

**Answer:** Deny. A tenant admin only has privileges within their verified tenant.

### Exercise 4. OR membership

Query `tenant=T1 AND owner=A OR activeMember`.

**Answer:** Wrong precedence; can expose T2 data. Use `tenant=T1 AND (owner=A OR activeMember)`.

### Exercise 5. Viewer wants to edit

A user has the `VIEWER` role in Project P.

**Answer:** Allowed to read per policy, not automatically allowed to edit. Use an editable predicate requiring EDITOR/ADMIN.

### Exercise 6. `getResultList` then filter in Java

**Answer:** Bad practice. Unauthorized rows are already loaded and pagination/counts are wrong. Scope inside SQL/JPQL.

### Exercise 7. Unscoped COUNT

**Answer:** Can leak others' document counts. Count must use the exact same visibility predicates.

### Exercise 8. EXISTS by ID

**Answer:** Use a scoped exists; never expose `existsById` directly on a protected endpoint if it omits tenant/owner.

### Exercise 9. DTO projection

**Answer:** Even without returning entities, the query must include tenant/ACL predicates and a field allowlist.

### Exercise 10. Native SQL

**Answer:** Not automatically protected by Hibernate filters. Add explicit scope and consider RLS.

### Exercise 11. Calling `Criteria.where` twice

**Answer:** The second call can overwrite prior restrictions. Combine with `cb.and` in a single `where` call.

### Exercise 12. Spring Specification with only keyword

**Answer:** Insufficient. The server must AND the mandatory scope spec with the optional keyword spec.

### Exercise 13. Soft-deleted document

**Answer:** Normal read APIs must exclude it if policy requires; restore/trash use action-specific policies.

### Exercise 14. Cross-tenant Project association

Document T1 references Project T2 while the project-ID FK still succeeds.

**Answer:** Requires service validation and a composite FK `(tenant_id, project_id)` when supported by the schema.

### Exercise 15. Lazy comments

User validly reads Document; comments have private visibility.

**Answer:** Must have a child-specific authorization query/DTO. Parent access does not automatically grant access to every child.

### Exercise 16. Bulk update of 100 IDs

**Answer:** `WHERE` must include tenant/owner/permission. Check affected rows and remember bulk DML bypasses entity lifecycle/version semantics.

### Exercise 17. Using `@Version`

**Answer:** Prevents concurrent entity updates; does not replace tenant/owner authorization.

### Exercise 18. Revoking membership

**Answer:** Define the revocation consistency window; caches/transactions/locks can allow old permissions to persist briefly.

### Exercise 19. Hibernate filter

**Answer:** Vendor-specific; must be enabled/configured properly and tested across every query path; do not assume native/bulk/find/caches are all covered.

### Exercise 20. RLS and connection pools

**Answer:** Prevent stale tenant context on reused connections; use reliable transaction-local settings/configuration and a non-bypassing DB role.

### Exercise 21. Searching by a confidential field

**Answer:** Row visibility does not grant permission to view/filter sensitive fields. Field-level authorization is required.

### Exercise 22. Exporting CSV from a background job

**Answer:** The job must have an explicit service-account scope. Never fall back to unscoped when a user principal is absent.

### Exercise 23. Client alters `tenantId` in body

**Answer:** The server uses the authenticated active tenant from a trusted source; a body tenant ID is accepted only after authorization.

### Exercise 24. Unguessable UUID

**Answer:** Does not eliminate IDOR. Object-level authorization must still be checked.

### Exercise 25. `@ManyToOne Project`

**Answer:** Association mapping neither guarantees user permissions nor prevents cross-tenant links automatically.

### Exercise 26. Admin report

**Answer:** Admins may view tenant-wide reports if policy permits, yet `tenantId` and field-level limits are still required.

### Exercise 27. Caching `canRead` results

**Answer:** Requires TTL/invalidation/grant revision; revocation can leave cached results stale.

### Exercise 28. Pagination returns an empty page despite data existing

**Answer:** Often caused by Java-side filtering after pagination. Push authorization into the database `WHERE` clause.

### Exercise 29. Permission to transfer ownership

**Answer:** Needs an explicit action, target tenant validation, and audit; never mass-assign `ownerId` via generic PATCH.

### Exercise 30. Testing negative cases

**Answer:** Seed real existing unauthorized rows and test READ/EDIT/DELETE/COUNT/EXPORT and cross-tenant access, not just random IDs.

---

## 48. Safe implementation checklist

1. Is the authentication principal resolved from a trusted source?
2. Is the active tenant retrieved from a server-side trusted resolver?
3. Does every user-facing query include a tenant predicate?
4. Does every private data query include an owner/ACL predicate?
5. Are admin roles constrained by tenant?
6. Do read/write/delete/export have separate policies?
7. Does the system fail closed (deny by default) when scope is missing?
8. Are OR branches grouped inside the mandatory AND?
9. Are optional filters prevented from replacing authorization predicates?
10. Does Criteria builder avoid overwriting `where()`?
11. Does Spring Specification enforce scope at the service/adapter?
12. Are direct `findById`/`find`/`getReference` loads avoided for protected data?
13. Do exists/count/aggregate share the same scope?
14. Does pagination filter before OFFSET/LIMIT?
15. Are sort/filter fields allowlisted?
16. Do DTO projections preserve both row and field-level permissions?
17. Do JOIN FETCH/lazy associations enforce child-specific policies?
18. Do relationship creates/updates check the target's tenant?
19. Are DB composite FKs used where appropriate?
20. Are soft-delete/archived/status conditions aligned with each action?
21. Do bulk UPDATE/DELETE include tenant/owner/ACL in `WHERE`?
22. Does bulk DML handle stale persistence context and version implications?
23. Does native SQL have explicit scope or reliable DB RLS?
24. Are vendor filters tested against `find`, native, bulk, and caches?
25. Does the RLS app role lack policy-bypass privileges?
26. Do connection pools avoid leaking tenant context?
27. Do cache keys include tenant/scope and a revocation policy?
28. Do background jobs have an explicit service identity?
29. Are permission-revocation races addressed?
30. Is `@Version` not mistaken for a permission control?
31. Is mass assignment of `tenantId`/`ownerId` prevented?
32. Are deny/grant decisions audited without logging excess PII?
33. Do indexes support tenant/owner/membership predicates?
34. Are there negative tests for same-tenant/different-owner?
35. Are there negative tests for cross-tenant across every action?
36. Are COUNT/page totals tested for leaks?
37. Are export/report and background flows tested?
38. Are policies tested after membership revocation?
39. Is every new repository method reviewed?
40. Is there an incident procedure if an unscoped query is discovered?

---

## 49. Decision diagram for every query

```text
             Request / scheduled task / event
                           |
                           v
                  Trusted identity present?
                        /       \
                      No        Yes
                        |         |
                        v         v
                    DENY      Tenant scope present?
                                   /      \
                                 No       Yes
                                   |        |
                                   v        v
                                  DENY  Action READ/EDIT/DELETE?
                                            |
                                            v
                                     Select action policy
                                            |
                                            v
                                     Mandatory predicates
                                     tenant + owner/ACL
                                     + lifecycle/classification
                                            |
                                            v
                                     AND optional filters
                                            |
                                            v
                                  Query/JPA/SQL under DB scope
                                            |
                                            v
                                   Authorized rows + fields
                                            |
                                            v
                                   DTO / result / state change
```

For creates, add a step verifying the parent/target association is in the same tenant and the caller has create permission. For bulk DML, security predicates must sit in the DML `WHERE`. For reporting/counts, the same policy must apply before aggregation.

---

## 50. Summary

1. **Authentication is not row-level authorization.** JPA `find`, `getReference`, and generic repository methods do not know caller permissions automatically.
2. **Keep the tenant predicate as a mandatory boundary** in shared-table multi-tenancy, even for tenant admins.
3. **Keep owner/ACL predicates action-specific**: READ differs from EDIT, DELETE, RESTORE, EXPORT, and ADMIN.
4. **Mandatory scope must AND with optional business filters**; wrap OR branches in parentheses so they never escape the tenant.
5. **Use only a trusted `AccessScope` from the authenticated server context**; never let clients supply tenant/owner/admin as authority.
6. **SELECT, COUNT, EXISTS, GROUP BY, DTO projections, and pagination can all leak data** if scope is inconsistent.
7. **Filter in the database before pagination**, never fetch broad rows and filter in Java.
8. **Relationships and lazy loads can cross data boundaries** if target/child permissions and tenant alignment are unchecked.
9. **Bulk UPDATE/DELETE must carry security predicates directly**, without relying on entity callbacks or default optimistic locking.
10. **Native SQL and provider-specific filters need separate review**; never assume Hibernate filters apply to all query paths.
11. **DB Row-Level Security and composite foreign keys are defense in depth**, requiring proper roles, connection/session scoping, and ACLs.
12. **Caches must be tenant-aware and permission-aware**, with invalidation policies when access is revoked.
13. **`@Version` is not a permission control**; revocation races require their own consistency contract.
14. **Prevent mass assignment**, exposing only allowlisted command DTO fields and mutating managed entities loaded within editable scope.
15. **Write negative integration tests for different users, different tenants, counts, bulk ops, exports, associations, and caches.**
16. **Design security by default into repository/service APIs** instead of relying on every developer remembering to add a `WHERE`.

Final principle: **never treat “querying the right entity” as “querying the data the user is allowed to see”**. Every access path must answer two questions before reaching the database: **which tenant owns the data, and which actions is the actor permitted to perform on which rows?** Only when both conditions are consistently embedded in queries or enforced by a trustworthy database policy does a JPA system minimize IDOR/BOLA flaws, statistical leaks, and unauthorized data updates in multi-user, multi-organization applications.
