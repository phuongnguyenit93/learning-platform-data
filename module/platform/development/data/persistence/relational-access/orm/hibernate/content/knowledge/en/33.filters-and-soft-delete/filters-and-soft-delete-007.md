# Associations, Root Queries, and the Boundaries Where Implicit Predicates Apply in Hibernate

In a Hibernate application, a row can exist in the database yet remain absent when queried through the ORM. For example, a document system has rules:

- Show only documents belonging to the current tenant.
- Do not show soft-deleted documents.
- Show only unhidden comments.
- Show only active tags in a many-to-many relationship.

Developers may use `@Filter`, `@SQLRestriction`, `@SoftDelete`, or repository-level conditions. Those rules are commonly called **implicit predicates** because callers invoking `findAll()` or `document.getComments()` do not write every `WHERE` expression explicitly.

The hardest part is not annotation syntax, but knowing **which alias/table the condition applies to, in which query types, and at what moment**:

1. Root queries: is `select d from Document d` restricted?
2. Association joins: are `join d.workspace` and `join d.comments` filtered by the same rule?
3. Loading by key: does `entityManager.find(Document.class, id)` behave like a JPQL query?
4. Collection lazy loading: is accessing `d.getComments()` filtered?
5. Link tables: when a tag is valid but the link is disabled, does the condition sit on the tag table or the join table?
6. Do native SQL, bulk HQL, caches, and the persistence context always obey the filter?
7. If a filter is disabled or tenant context changes, do already-managed entities vanish?

> **Core principle:** Filters attach to **specific ORM application points**, not as an omnipotent shield covering every database access path. Correct and safe data access requires defining the boundary across **root entities, association targets, collections, join tables, load-by-key, HQL/Criteria/native SQL, and the persistence context**.

The examples below follow Hibernate ORM 6.x/Jakarta Persistence style; features such as `@SoftDelete` or `@SQLRestriction` appear only in specific Hibernate 6.x releases. Cross-check annotations, attributes, and actual SQL against your runtime version. Illustrative snippets separate **alternative strategies** and are not meant to stack every annotation onto one entity in production.

---

## 1. What Are Implicit Predicates?

An application query writes:

```java
List<Document> documents =
    entityManager.createQuery(
        "select d from Document d",
        Document.class
    ).getResultList();
```

In intent, this means "fetch documents". Yet if the mapping/configuration includes tenant and soft-delete filters, the actual SQL can carry extra conditions:

```sql
SELECT d.*
FROM document d
WHERE d.tenant_id = ?
  AND d.deleted = false;
```

These two expressions can originate from provider mappings or filters enabled on the `Session`, even though JPQL did not write them explicitly.

This is the benefit of implicit predicates: reducing forgotten filters across many queries. At the same time, it is a hazard: someone reading only `select d` may not realize the SQL is constrained, while the author may assume all access paths are protected.

### 1.1. Do Not Call Every WHERE Condition a Hibernate Filter

```hql
select d from Document d where d.deleted = false
```

This is an **explicit query condition**. It does not automatically appear in `findById` or other queries.

By contrast, `@Filter`/`@SQLRestriction` configured on mappings can affect queries/loads Hibernate constructs for that target. The exact scope depends on the annotation, association type, loading path, and version.

## 2. Running Data Model

Suppose a document management platform has:

- `Workspace` belonging to a tenant.
- `Document` belonging to a tenant and a workspace.
- `Comment` belonging to a document.
- `Tag` attachable to many documents.
- `document_tag` as the join table, carrying a link-active flag.

```mermaid
erDiagram
    WORKSPACE ||--o{ DOCUMENT : contains
    DOCUMENT ||--o{ COMMENT : has
    DOCUMENT ||--o{ DOCUMENT_TAG : links
    TAG ||--o{ DOCUMENT_TAG : referenced
    WORKSPACE {
        BIGINT id PK
        BIGINT tenant_id
        BOOLEAN deleted
    }
    DOCUMENT {
        BIGINT id PK
        BIGINT tenant_id
        BIGINT workspace_id FK
        VARCHAR title
        BOOLEAN deleted
    }
    COMMENT {
        BIGINT id PK
        BIGINT document_id FK
        BIGINT tenant_id
        BOOLEAN deleted
    }
    TAG {
        BIGINT id PK
        BIGINT tenant_id
        BOOLEAN deleted
    }
    DOCUMENT_TAG {
        BIGINT document_id FK
        BIGINT tag_id FK
        BOOLEAN active
    }
```

### 2.1. Sample Rows

| Table | ID | Tenant | State |
|---|---:|---:|---|
| workspace | 1 | 10 | active |
| workspace | 2 | 10 | deleted |
| document | 101 | 10 | active, workspace 1 |
| document | 102 | 10 | deleted, workspace 1 |
| document | 103 | 20 | active |
| document | 104 | 10 | active, workspace 2 |
| comment | 201 | 10 | active, document 101 |
| comment | 202 | 10 | deleted, document 101 |
| tag | 301 | 10 | active |
| tag | 302 | 10 | deleted |

This example intentionally includes tricky scenarios:

- Document 102 must be hidden when listing active documents.
- Document 103 belongs to another tenant.
- Document 104 is active, yet its workspace is deleted.
- Comment 202 is deleted even though Document 101 is active.
- Tag 302 is deleted.
- A `document_tag` link can be inactive even when both Document and Tag are active.

**A single `Document.deleted=false` flag does not automatically handle all the remaining cases.**

## 3. Baseline Entity Mapping Without Implicit Conditions

```java
import jakarta.persistence.*;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "document")
public class Document {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false)
    private boolean deleted;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "workspace_id", nullable = false)
    private Workspace workspace;

    @OneToMany(mappedBy = "document")
    private Set<Comment> comments = new HashSet<>();

    @ManyToMany
    @JoinTable(
        name = "document_tag",
        joinColumns = @JoinColumn(name = "document_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id")
    )
    private Set<Tag> tags = new HashSet<>();

    protected Document() {}

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public boolean isDeleted() { return deleted; }
    public Set<Comment> getComments() { return comments; }
    public Set<Tag> getTags() { return tags; }
    public Workspace getWorkspace() { return workspace; }
}
```

The remaining entities map accordingly. Example `Comment`:

```java
@Entity
@Table(name = "comment")
public class Comment {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(nullable = false)
    private boolean deleted;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "document_id", nullable = false)
    private Document document;

    protected Comment() {}
}
```

Without a hiding rule, Hibernate does not infer "deleted=true must be hidden" simply because a property is named `deleted`. We must express the policy through queries, mappings, provider features, or database policies.

## 4. Three Axes to Evaluate When Designing Filters

An implicit filter spans at least **three independent axes**.

**Axis 1 — Target object being filtered:**

- Root entity (`Document`).
- To-one target entity (`Workspace`).
- Collection elements (`Comment`, `Tag`).
- Join-table rows (`document_tag`).

**Axis 2 — Access path:**

- JPQL/HQL root query.
- Criteria/Spring Data derived query.
- `EntityManager.find()` or `Session.get()` by ID.
- Lazy proxy initialization.
- Collection load/fetch join.
- Native SQL/JDBC.
- Bulk HQL/Criteria DML.

**Axis 3 — Timing/state:**

- Before the filter is enabled.
- After enabling/disabling the filter.
- Before or after the entity/collection enters the persistence context.
- Within the current transaction or a fresh transaction/session.
- After soft delete but before flush/commit.
- Across different isolation levels.

You cannot prove a filter is safe with a single `findAll()` test.

## 5. Common Mechanisms and Design Scope

| Mechanism | Nature | Dynamically changeable? | Key points to watch |
|---|---|---|---|
| Explicit `WHERE` in JPQL | Filter lives inside the query | Via parameters | Does not propagate to other queries |
| `@FilterDef` + `@Filter` | Named Hibernate condition enabled on Session | Yes | Mapping scope, load-by-key, and session state |
| `@FilterJoinTable` | Condition on collection join table | Yes | Distinct from filtering target entity |
| `@SQLRestriction` | Fixed mapping SQL predicate | No | No runtime parameters |
| `@SQLJoinTableRestriction` | Fixed predicate on join table | No | Used for link-row conditions |
| `@SoftDelete` | Built-in Hibernate soft-delete feature in supported versions | Fixed by mapping | Generates soft-delete DML and visibility rules |
| `@SQLDelete` + restriction | Custom SQL replacing ORM delete | Fixed definition | Easy to mismatch versions/locking/bulk paths |
| Spring Data `Specification` | Predicate builder for queries | Yes | Applies only to queries using the Specification |
| DB row-level security | Policy enforced by the database | Per DB/session policy | Can protect direct SQL too if configured properly |

An annotation's name does not guarantee it covers every branch. For tenant data leakage risks, policies must also cover non-ORM access paths.

## 6. Dynamic Filters: `@FilterDef` and `@Filter`

A typical setup defines a parameterized tenant filter:

```java
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;

@Entity
@Table(name = "document")
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(
        name = "tenantId",
        type = Long.class
    )
)
@Filter(
    name = "tenantScope",
    condition = "tenant_id = :tenantId"
)
public class Document {
    // field mappings as in the baseline example
}
```

This follows Hibernate 6.x style. `@FilterDef` declares the name and parameter type; `@Filter` attaches the SQL condition to the mapped entity.

### 6.1. Who Enables the Filter?

`@FilterDef` does not mean every `Session` automatically enables the filter. In typical configurations, you must enable it on the Session:

```java
Session session = entityManager.unwrap(Session.class);

session.enableFilter("tenantScope")
       .setParameter("tenantId", 10L);
```

Hibernate queries **executed after the filter is enabled** can receive the matching condition at places supported by the mapping/filter.

### 6.2. A Filter on `Document` Does Not Automatically Filter `Comment`

If `@Filter(name="tenantScope")` is attached only to `Document`, a query:

```hql
select c from Comment c
```

is not automatically constrained by `Document`'s filter. For `Comment` to share the same tenant rule in root queries, attach an appropriate policy to `Comment` (and any other independently queryable entity).

Likewise, filtering root `Document` does not prove all `Workspace`, `Tag`, or join-table accesses share the same tenant filtering.

## 7. Example: Enabling and Disabling Filters Around Queries

In a Spring service:

```java
@Service
public class DocumentReadService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public List<Document> findForTenant(long tenantId) {
        Session session =
            entityManager.unwrap(Session.class);

        session.enableFilter("tenantScope")
               .setParameter("tenantId", tenantId);

        try {
            return entityManager.createQuery(
                """
                select d
                from Document d
                order by d.id
                """,
                Document.class
            ).getResultList();
        } finally {
            session.disableFilter("tenantScope");
        }
    }
}
```

**Critical limitation of this example:** `tenantId` in the service must come from an authenticated server-side context, never blindly from a client-supplied request parameter. Moreover, returning managed entities from the method can leave unloaded associations behind; lazy calls occurring later will no longer share the same filter configuration.

If a filter must apply across **the entire unit of work**, enable it before any query/load in the transaction, keep it active throughout the use case, and project to DTOs before leaving scope. Never disable early and touch associations afterward.

### 7.1. Enabling a Filter on One Session Is Not Global Configuration

Filter state attaches to the Session. Other Sessions, other transactions, or asynchronous tasks do not necessarily share that filter state.

In auto-managed Session environments, clearly define where filters are enabled and cleaned up at the request/transaction layer. Never assume an annotation or call in a controller filters all Sessions across the app.

## 8. Static Filters: `@SQLRestriction`

For conditions that **never vary per request**, like `deleted=false`, newer Hibernate 6.x versions offer:

```java
import org.hibernate.annotations.SQLRestriction;

@Entity
@Table(name = "document")
@SQLRestriction("deleted = false")
public class Document {
    // ...
}
```

`@SQLRestriction` attaches a fixed SQL predicate to the mapping. Across supported ORM paths, Hibernate injects the condition so deleted rows do not appear.

**Characteristics:**

- No `session.enableFilter(...)` call required.
- Cannot use runtime placeholders like `:tenantId` as in dynamic `@Filter`.
- Cannot be disabled arbitrarily on a Session.
- SQL fragment depends on database column names, not Java properties.
- Syntax must be checked against the Dialect and Hibernate version.

### 8.1. Static Conditions vs Dynamic Conditions

`@SQLRestriction("deleted = false")` fits a rule like "hide deleted" across all ordinary queries. `@Filter(condition="tenant_id=:tenantId")` fits rules tied to the currently accessed tenant.

However, if admins must also see deleted documents, a static restriction offers no built-in off switch. You may need a dedicated repository/path, a separate Session/mapping, controlled native SQL, or a dedicated view/audit model depending on requirements.

**Do not choose a static restriction if use cases frequently alter visibility on the same entity type without a design for privileged reads.**

## 9. Built-In Soft Delete: `@SoftDelete`

Hibernate ORM 6.4+ provides `org.hibernate.annotations.SoftDelete`, supporting built-in soft deletion across supported mapping scopes.

Standalone example independent of the baseline `deleted` property:

```java
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.SoftDeleteType;

@Entity
@Table(name = "document")
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "deleted"
)
public class Document {
    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(nullable = false)
    private String title;

    protected Document() {}
}
```

Under `SoftDeleteType.DELETED`, the indicator column marks deleted state; the alternative strategy marks active state. Before deploying, verify boolean converter/column semantics, provider version, mappings, and existing schema.

### 9.1. Do Not Stack Two Writable Mappings on the Same Column

Declaring both:

```java
@SoftDelete(columnName = "deleted")
@Column(name = "deleted")
private boolean deleted;
```

can trigger mapping or semantic conflicts when both the framework and property attempt to write to the column. With built-in soft delete, let Hibernate own the indicator per your version's API or design a read-only view if presenting state is genuinely needed.

### 9.2. What Sets Built-In Soft Delete Apart

Unlike `@SQLRestriction`, which only governs visibility, `@SoftDelete` also establishes semantics for certain ORM delete operations. It is not merely shorthand for `WHERE deleted = false`.

Still, **never claim all bulk HQL, native SQL, cascades, and association modes always behave identically**. Capabilities and limits depend on Hibernate version, entity mapping, and operation type; test against your target runtime.

### 9.3. Existing Data and Migrations

When adding `@SoftDelete` to an existing production table with data:

- Create the indicator column with proper defaults and backfill.
- Ensure existing active rows carry the matching indicator state.
- Review indexes and constraints.
- Verify other SQL writers honor the indicator.
- Test load-by-id, association loads, and deletion behavior.

Do not just add the annotation and assume legacy rows have valid state.

## 10. Legacy Pattern: `@SQLDelete` Paired with Restrictions

In older projects you may find:

```java
@SQLDelete(sql = "UPDATE document SET deleted = true WHERE id = ?")
@Where(clause = "deleted = false")
@Entity
class Document {
    // ...
}
```

`@Where` is a legacy annotation deprecated in newer Hibernate 6.x releases. The replacement is typically `@SQLRestriction` for static conditions, or `@SoftDelete` for built-in soft deletion where version/mapping supports it.

Never treat the legacy snippet as copy-paste production configuration:

- For `@Version` entities, custom delete SQL may need extra parameters and row-count semantics.
- `@SQLDelete` alters ORM delete SQL; it does not add a read visibility filter without another mechanism.
- Bulk deletes/native SQL do not necessarily run custom per-entity delete SQL.
- Cascades, row-count checks, and multi-table/inheritance setups carry version-specific rules.
- Migrating from `@Where`/`@SQLDelete` to `@SoftDelete` requires schema/data migration and tests.

This lesson centers on **where visibility applies**, not just soft-delete DML.

## 11. Root Queries and Implicit Conditions

A root query:

```hql
select d from Document d
order by d.id
```

opens a query root bound to alias `d`. If `Document` maps a static restriction and has the dynamic tenant filter enabled, the SQL can mean:

```sql
SELECT d.*
FROM document d
WHERE d.deleted = false
  AND d.tenant_id = ?
ORDER BY d.id;
```

Given Section 2's sample data, `tenant=10`, and `deleted=false`, the root result holds IDs `101` and `104`.

At this point, **deleted Workspace has not been checked**. Because root Document 104 is active and in tenant 10, Document 104 can still appear unless the query also filters target `Workspace` or another business rule applies.

### 11.1. Root Conditions Do Not Guarantee Valid Join Targets

A Document pointing to a deleted Workspace may need to be hidden completely by business rules. Yet an entity-level rule on Document cannot automatically deduce:

```text
Document.deleted=false
AND Document.workspace.deleted=false
```

You must express the condition on Workspace/joins or enforce a database invariant blocking references to deleted workspaces per policy.

### 11.2. Spring Data Derived Queries Are Still Root Queries

```java
List<Document> findByTitleContaining(String text);
```

When Spring Data generates a JPQL/Criteria query for `Document`, Hibernate can inject matching mapping conditions. However, do not take that as proof all repository methods follow the same query path (for instance, `findById` may use direct identifier lookup).

## 12. Root Queries on Another Entity Open a New Root

```hql
select c from Comment c
```

uses `Comment` as its root. Even if `Document` has tenant/soft-delete filters, querying `Comment` **does not by default** become:

```sql
SELECT c.*
FROM comment c
JOIN document d ON c.document_id = d.id
WHERE d.deleted = false
  AND d.tenant_id = ?;
```

Such a query requires intentional mapping/query design. If `Comment` has `tenant_id` and `deleted`, place the corresponding rules on `Comment` or write explicit join predicates in the query.

### 12.1. Design Rule

**Every entity that can be queried independently must be treated as an independent visibility/security entry point.** Never filter only the parent entity assuming child entities will never be queried directly.

This is especially critical for:

- Comment APIs by comment ID.
- Attachment downloads.
- Search indexing/export jobs.
- Count/exists queries.
- Background notifications.
- Admin/import tools.
- Native SQL.

## 13. `JOIN` on To-One Associations

Suppose:

```hql
select d
from Document d
join d.workspace w
where w.name = :name
```

There are **two aliases of interest**:

- `d` for Document.
- `w` for Workspace.

If Document has tenant/deleted restrictions and Workspace has its own restriction, SQL may need conditions for both:

```sql
SELECT d.*
FROM document d
JOIN workspace w
  ON d.workspace_id = w.id
 AND w.deleted = false
WHERE d.tenant_id = ?
  AND d.deleted = false
  AND w.name = ?;
```

This SQL illustrates logical requirements, not a guarantee Hibernate places every predicate in these exact literal spots. With inner joins, predicates can often move between `ON` and `WHERE` without changing the result set where applicable.

### 13.1. Target Filters vs Root Filters Differ

- Document filters govern which root documents qualify.
- Workspace filters govern which workspace rows count as valid.
- Join conditions can drop a Document if its workspace fails to match.
- With lazy to-one loading by ID, filter application mechanics can differ from root join queries.

Never assume from a single `SELECT JOIN` that `document.getWorkspace()` in another query shares identical semantics.

## 14. `LEFT JOIN`: Predicate Placement Determines the Result

Consider Document 101 with one active comment and one deleted comment, and Document 105 with zero comments.

Goal: **keep every valid root Document**, even roots without active comments.

Placing the condition in `ON`:

```sql
SELECT d.id, c.id
FROM document d
LEFT JOIN comment c
  ON c.document_id = d.id
 AND c.deleted = false
WHERE d.deleted = false
  AND d.tenant_id = 10
ORDER BY d.id;
```

Illustrative result:

```text
d.id | c.id
-----+------
101  | 201
105  | NULL
```

If instead the child condition lands in `WHERE`:

```sql
SELECT d.id, c.id
FROM document d
LEFT JOIN comment c
  ON c.document_id = d.id
WHERE d.deleted = false
  AND d.tenant_id = 10
  AND c.deleted = false;
```

Document 105 produces `c.deleted=NULL` and is dropped because the predicate is not true. The `LEFT JOIN` loses its purpose of preserving childless roots here.

### 14.1. A Subtler Bug: Only Deleted Children Exist

If Document 106 has only Comment 206 with `deleted=true`:

- Filter in `ON`: no child matches, yet Document 106 still appears with `c.id=NULL`.
- Filter `c.deleted=false` in `WHERE`: joined child 206 is rejected, and **no** NULL fallback child row is generated; Document 106 vanishes.

This bug often hides when test datasets only include childless roots or roots with active children.

### 14.2. Predicates on Joined Aliases Can Nullify an Outer Join

A condition:

```hql
where c.authorName = :name
```

also drops roots without Comments even when using `LEFT`, because `c.authorName` is null. To preserve roots when no child matches, express the business logic differently (`ON` filtering, `EXISTS`, or carefully considered `OR ... IS NULL`) instead of simply changing `JOIN` to `LEFT JOIN`.

## 15. Do Mapping Filters Always Place Predicates in `ON`?

Hibernate uses SQL AST logic to decide predicate placement based on join/filter type, Dialect, and version. In many cases the provider tries to preserve collection-filtering semantics on outer joins, yet **you must never guess alias placement from annotations alone**.

When correctness depends on `LEFT JOIN` root retention:

1. Clarify the expectation: "Should a Document with no active comments still appear?"
2. Inspect the SQL Hibernate generates for the actual query path.
3. Test roots with zero children, roots with only deleted children, and roots with both active and deleted children.
4. For explicit JPQL/HQL conditions, consider `JOIN ... ON` or `EXISTS` subqueries.
5. Never append child filters to `WHERE` after an outer join assuming semantics stay unchanged.

This is one of the most important boundaries for implicit predicates.

## 16. JPQL Queries with `JOIN ... ON`

To fetch Documents and active Comments while preserving childless Documents:

```hql
select d.id, c.id
from Document d
left join d.comments c on c.deleted = false
where d.tenantId = :tenantId
order by d.id, c.id
```

Here `c.deleted=false` is an **explicit join condition**, not a mapping filter.

Note that this query returns scalar/root-row pairs; it **does not** initialize/filter each entity's `d.comments` collection. If collection initialization is desired, design an appropriate fetch strategy or mapping filter.

### 16.1. Do Not Arbitrarily Add `ON` to `JOIN FETCH`

Many HQL/JPQL implementations restrict adding `ON`/`WITH` join conditions to fetched associations because partially fetching a collection can corrupt collection state or create confusion. Hibernate may reject `left join fetch ... on ...` in certain versions.

If you only need a subset of children, prefer a **DTO projection** or a separate child query instead of trying to alter association fetch semantics with `ON`.

## 17. Collection Loading: `document.getComments()`

When `Document.comments` is `LAZY`:

```java
Document d = em.find(Document.class, 101L);

int count = d.getComments().size();
```

Accessing the collection can trigger a dedicated SQL query:

```sql
SELECT c.*
FROM comment c
WHERE c.document_id = ?
  AND c.deleted = false;
```

The `c.deleted=false` condition **appears only if a filter/static restriction applies to this collection loading path**.

### 17.1. Filters on the `Comment` Entity vs Filters on Collection Mappings

Hibernate lets you place filters on the entity or on the collection mapping within supported scopes:

```java
@OneToMany(mappedBy = "document")
@Filter(name = "visibleComments", condition = "deleted = false")
private Set<Comment> comments = new HashSet<>();
```

With filter definition `visibleComments` declared and enabled, the condition can restrict this **collection load**. However:

```hql
select c from Comment c
```

is not necessarily affected if `@Filter` sits only on `Document.comments` and not on the `Comment` root mapping.

### 17.2. Filtering a Collection Is Not Filtering the Entity Type

This distinction is vital:

- `@Filter` on `Document.comments` governs the association collection along eligible load paths.
- `@Filter` on `Comment` governs entity-level paths where the provider applies it.
- The two scopes may partially overlap, yet **must not be assumed equivalent** across all load paths and fetch strategies.

If `Comment` can be queried both directly and via `Document`, ensure both access paths enforce policy or back it with a database policy.

## 18. Already-Initialized Collections Do Not Change When Filters Change

Within the same persistence context:

```java
session.enableFilter("visibleComments");
Document d = em.find(Document.class, 101L);
int filteredCount = d.getComments().size();

session.disableFilter("visibleComments");
int countAgain = d.getComments().size();
```

Once the collection is initialized, the second `size()` call uses **the same in-memory collection state** without automatically re-querying all comments. Toggling filter state does not rebuild already-managed collections.

Likewise, enabling a filter after a collection was loaded does not remove entries from the managed collection.

### 18.1. Design Load Boundaries to View a Different Policy

Safe approach:

- Use separate Sessions/persistence contexts per policy/tenant visibility.
- Run a dedicated DTO query rather than reusing one managed collection under two semantics.
- If using `clear`/`refresh`, recognize they detach/reload managed state and can affect pending changes; avoid using them casually mid-write transaction.
- Never share Sessions across requests/threads.

**The persistence context is a stateful memory cache, not a live SQL view that recomputes every time a filter toggles.**

## 19. Loading by ID: Different from Root Queries

Compare:

```java
// A: HQL root query
Document byQuery = em.createQuery(
    "select d from Document d where d.id = :id",
    Document.class
)
.setParameter("id", 102L)
.getResultStream()
.findFirst()
.orElse(null);
```

and:

```java
// B: Direct identifier lookup
Document byId = em.find(Document.class, 102L);
```

Both aim at Document 102, yet take different internal paths.

With **dynamic `@Filter`**, Hibernate has special rules for **load-by-key** (direct identifier loads). Across Hibernate 6.x series, standard filters may **not apply** to direct load-by-ID unless the filter definition/configuration explicitly requests applying to load-by-key and the load path supports it.

This is a frequent blind spot: `findAll()` is filtered while `findById()` behaves differently.

### 19.1. `@FilterDef.applyToLoadByKey`

In supported Hibernate versions:

```java
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(
        name = "tenantId",
        type = Long.class
    ),
    applyToLoadByKey = true
)
```

`applyToLoadByKey` instructs Hibernate to evaluate the filter on supported load-by-key paths.

**Warning:** this also affects loading to-one associations. If an entity has a foreign key to an entity hidden by the filter, resolving the reference may raise an exception instead of "turning the to-one into null"—depending on mapping and Hibernate version. Never enable this option without testing `@ManyToOne`, `@OneToOne`, lazy proxies, eager joins, and nullable semantics.

### 19.2. Static Restrictions and Soft Delete

`@SQLRestriction`/`@SoftDelete` have different semantics from dynamic filter enable/disable; ORM load-by-ID paths may enforce restriction/soft-delete rules depending on mapping/version. Never extrapolate `@SQLRestriction` test results onto `@Filter` or vice versa.

**Always test both `findById` and HQL root queries** before concluding deleted/other-tenant data is hidden across all paths.

## 20. `getReferenceById` and Proxy Initialization

Spring Data JPA:

```java
Document reference =
    repository.getReferenceById(102L);
```

JPA:

```java
Document reference =
    em.getReference(Document.class, 102L);
```

Both APIs can return a proxy/reference without emitting a SELECT immediately. Upon accessing a non-identifier field, Hibernate loads the entity by ID.

Things to verify:

- Is the filter enabled at the moment the proxy initializes?
- Does the load-by-ID path apply the filter?
- Is a deleted/cross-tenant target treated as non-existent or an exception?
- Does the persistence context already hold a managed instance with that ID?
- Is the Session still open when the proxy initializes?

Never treat obtaining a reference as confirmation that the entity is authorized or even exists in the DB.

## 21. To-One Associations: A Document with a Hidden Workspace

Example: Document 104 is active, yet Workspace 2 is deleted:

```text
Document 104:
    deleted = false
    workspace_id = 2

Workspace 2:
    deleted = true
```

A root Document query can return Document 104. Then:

```java
Workspace workspace = document.getWorkspace();
String name = workspace.getName();
```

If Workspace is filtered as "non-existent" along this to-one load path, several outcomes are possible depending on provider/mapping:

- Target not found and entity-not-found error raised.
- Filter-aware load-by-key throws a Hibernate-specific exception.
- A load path skips dynamic filters and still loads Workspace 2.
- An eager join fetch applies another condition and excludes Document 104.
- Optional/nullable associations exhibit their own semantics.

**There is no universal rule that "hiding Workspace makes the getter return null" for every `@ManyToOne`.** The foreign key still holds a value and `optional=false` expresses a mandatory reference.

### 21.1. Which Business Policy Is Right?

There are at least three possible policies:

1. **Active Document stays visible**, while deleted Workspace details are hidden: needs an explicit DTO/null/placeholder policy.
2. **Hide Document when Workspace is deleted**: filter the root query on Workspace via `EXISTS`/join or enforce an invariant.
3. **Forbid deleting Workspace while active Documents exist**: block parent soft deletion via domain rules.

Pick one policy and test all access paths. Filter annotations do not choose business semantics for the application.

## 22. Enabling Filters for To-One Can Throw Exceptions

When `applyToLoadByKey=true` is enabled, an FK can point to a target excluded by the filter. Hibernate must distinguish:

```text
Target exists but is hidden by filter
Target truly does not exist in the database
```

Depending on version and association mapping, Hibernate may throw an exception rather than silently substituting `null`, because silent nullification violates mandatory to-one contracts and risks data loss.

### 22.1. Do Not Use `@NotFound` as a Default Fix

Some Hibernate-specific association mappings use `@NotFound` for missing targets, yet it carries fetch/semantic consequences and is not a general security or soft-delete policy.

When an FK points to a soft-deleted row, resolve it with domain constraints, explicit queries/DTOs, or parent-child lifecycle design before adding annotations to suppress exceptions.

## 23. To-Many Associations: Are Parents Dropped When Children Are Filtered?

With a collection:

```hql
select d
from Document d
left join d.comments c
```

A filter on `Comment` can drop child rows in applicable SQL joins/loads. Yet "does Document still appear?" depends on:

- Whether the join is inner or left.
- Whether the child condition sits in `ON` or `WHERE`.
- Any query predicates on alias `c`.
- Whether `distinct` or aggregates are used.
- Whether the mapping/fetch path applies collection filters.

A query:

```hql
select d
from Document d
join d.comments c
```

with an inner join will exclude Documents lacking active Comments. That is a consequence of join cardinality, not necessarily a "filter on the Document root".

### 23.1. Use `EXISTS` to Select Roots Having Matching Children

```hql
select d
from Document d
where exists (
    select 1
    from Comment c
    where c.document = d
      and c.deleted = false
)
```

This clearly expresses "only documents with at least one active Comment" and avoids multiplying root rows like a to-many join. If `Comment` also has a tenant filter, verify the subquery/entity mapping scope.

### 23.2. Use `NOT EXISTS` to Find Roots Without Active Children

```hql
select d
from Document d
where not exists (
    select 1
    from Comment c
    where c.document = d
      and c.deleted = false
)
```

Results include Documents with zero comments and Documents having only deleted comments per that rule. Avoid writing `left join ... where c.id is null` without verifying predicate placement when deleted children exist.

## 24. Join Tables and Target Entities Are Two Distinct Layers

Many-to-many relationship:

```text
Document 101 ---- document_tag(active=false) ---- Tag 301(active=true)
```

If you filter only `Tag.deleted=false`, Tag 301 remains valid, yet the **link** was disabled. Querying the association could still return Tag 301 because conditions on the target do not inspect `document_tag.active`.

Two policies are needed:

1. **Target visibility:** tag is not deleted and belongs to the right tenant.
2. **Membership visibility:** `document_tag` link is active.

### 24.1. Illustrative SQL

```sql
SELECT t.*
FROM document_tag dt
JOIN tag t ON t.id = dt.tag_id
WHERE dt.document_id = ?
  AND dt.active = true
  AND t.deleted = false
  AND t.tenant_id = ?;
```

Each condition binds to the right table/alias. Omitting `dt.active` exposes inactive memberships; omitting `t.deleted` exposes deleted Tags through active links.

## 25. `@FilterJoinTable` for Dynamic Conditions on Join Tables

Hibernate provides `@FilterJoinTable` for collections backed by join tables.

Example:

```java
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.FilterJoinTable;

@FilterDef(name = "activeDocumentTag")
@Entity
class Document {

    @ManyToMany
    @JoinTable(
        name = "document_tag",
        joinColumns = @JoinColumn(name = "document_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id")
    )
    @FilterJoinTable(
        name = "activeDocumentTag",
        condition = "active = true"
    )
    private Set<Tag> tags = new HashSet<>();
}
```

Once `activeDocumentTag` is enabled on the Session, Hibernate can apply the condition to **join-table rows** when loading the collection via supported paths.

```java
session.enableFilter("activeDocumentTag");
```

### 25.1. Difference from `@Filter` on `Tag`

- `@FilterJoinTable` targets **relationship rows**; it does not restrict root queries like `select t from Tag t`.
- `@Filter` on `Tag` targets the target entity; it cannot inspect `document_tag.active`.
- When both are needed, declare and enable both corresponding rules.

Do not place `@FilterJoinTable` on associations lacking a matching join table expecting the provider to guess which table owns the column.

## 26. `@SQLJoinTableRestriction` for Static Conditions on Join Tables

In Hibernate versions that support it:

```java
import org.hibernate.annotations.SQLJoinTableRestriction;

@ManyToMany
@JoinTable(name = "document_tag",
    joinColumns = @JoinColumn(name = "document_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id"))
@SQLJoinTableRestriction("active = true")
private Set<Tag> tags = new HashSet<>();
```

This is a **fixed** restriction on the join table requiring no `enableFilter`. It fits when all normal association loads must exclude inactive links.

Contrast with `@SQLRestriction("deleted = false")` on `Tag`:

| Condition | Table | Meaning |
|---|---|---|
| `document.deleted=false` | document | Root/owner remains visible |
| `document_tag.active=true` | document_tag | Owner–tag link remains active |
| `tag.deleted=false` | tag | Target tag remains visible |
| `tag.tenant_id=:tenantId` | tag | Target belongs to right tenant |

In older Hibernate versions, you may encounter legacy `@WhereJoinTable`. Do not assume legacy annotations remain recommended or available identically across newer releases.

## 27. An Association Can Combine Both Join-Table and Target Filters

Example policy:

```text
Document.tags contains only:
  link.active = true
  AND tag.deleted = false
  AND tag.tenant_id = currentTenant
```

This can require a matching combination of mappings/filters across:

- Root Document tenant/deleted.
- Join-table active membership.
- Target Tag tenant/deleted.

However, **having annotations on all three does not prove every load path enforces all three**. Query paths include root Document + lazy collection, root Tag, explicit HQL joins, fetch joins, and native SQL.

Define expected SQL per path and test each separately.

### 27.1. Do Not Confuse "Hiding a Link" with Deleting a Link

When a restriction filters out `document_tag.active=false` rows, they remain in the database. Fetching the collection without them **is not** proof they were DELETED. Native/audit queries can still see them.

## 28. Mutating a Filtered Collection: Data Risks

A loaded collection containing only visible items does not necessarily represent the full underlying association in the database.

Suppose:

```text
document_tag:
  (doc=101, tag=301, active=true)
  (doc=101, tag=302, active=false)
```

If mappings/filters expose only Tag 301, and the app runs:

```java
document.getTags().clear();
```

You must ask:

- Does Hibernate treat the initialized collection as all managed rows?
- For this collection type, which rows will relationship-deletion SQL target?
- Will the ORM delete or overwrite hidden links?
- Do link rows carry soft-delete semantics or physical removal?
- Are cascades/`orphanRemoval` involved?
- If filters change mid-transaction, does the collection snapshot stay accurate?

Never use a **filtered collection view** as the full list driving bulk removals when correctness depends on hidden rows.

### 28.1. Separate Read and Write Models When Needed

If users should see only active tags, use a separate DTO query to read active tags. When admins modify all memberships, use a dedicated workflow accessing all link records with proper authorization and transactions.

When a join table carries metadata (`active`, `createdAt`, `createdBy`), modeling a **dedicated entity** like `DocumentTagMembership` is usually cleaner than plain `@ManyToMany`, because link rows have their own business lifecycle.

## 29. One-to-Many with `orphanRemoval` and Hidden Children

Example:

```java
@OneToMany(
    mappedBy = "document",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
@Filter(name = "visibleComments", condition = "deleted = false")
private Set<Comment> comments;
```

`orphanRemoval=true` means removing a child from the managed collection can trigger entity removal per the mapping. Yet a filtered collection may omit some persisted children.

Consequences:

- Hidden children can remain and hold FKs/indexes.
- Replacing a collection from a visible list may not mean "sync the whole relationship".
- A business invariant like "Document has at most N comments including hidden ones" cannot simply check the visible collection's size.
- Cascaded `REMOVE` on parent deletion may have wider effects than the filtered read view, depending on provider and mapping.

**Never rely on display filters to enforce invariants or clean up all children.** Use full-scope queries, DB constraints, or reviewed admin workflows.

## 30. Filters and `JOIN FETCH`

`JOIN FETCH` instructs the ORM to materialize the association in the same query:

```hql
select distinct d
from Document d
left join fetch d.comments
where d.id = :id
```

When the collection is filtered, SQL and result shapes can differ from unfiltered queries. Points to verify:

- To-many fetch joins produce multiple SQL rows per root.
- Child/collection filters must attach to the right alias.
- `distinct` does not necessarily reduce JDBC row counts when child columns differ.
- A collection initialized under a filter is a restricted view.
- Disabling the filter afterward does not populate hidden items into the initialized collection.
- Fetch-joining a to-one may behave differently from lazy load-by-key.

### 30.1. Collection Fetch and Pagination

```java
query.setFirstResult(0).setMaxResults(20);
```

with a collection join fetch does not automatically mean 20 root Documents. Each root can span multiple child rows; Hibernate has version-specific handling/warnings, yet you should never rely on in-memory pagination to "fix" semantics.

When paginating roots + children:

1. Query a page of Document IDs with root filters and deterministic ordering.
2. Fetch corresponding children for that ID batch.
3. Apply child visibility rules explicitly.
4. Restore root order matching the ID page.
5. Run a separate count query using root semantics.

## 31. Implicit Conditions Change the Meaning of `COUNT` and `EXISTS`

Suppose root `Document` has tenant/deleted filters:

```hql
select count(d) from Document d
```

The result reflects documents **visible under active filters**, not the physical row count in `document`.

Similarly:

```java
boolean exists =
    repository.existsById(documentId);
```

may use a query mechanism distinct from `findById` or direct identifier loading, depending on Spring Data/Hibernate version. Never assume `existsById` and `findById` share identical visibility merely because both accept an ID.

### 31.1. Count JOIN Can Multiply Roots

```hql
select count(d)
from Document d
join d.comments c
```

If a Document has three visible comments, the join produces three rows. To count Documents that have comments, use `count(distinct d.id)` or `exists`.

A child filter changes joined row counts, yet **never turns `count(join)` into `count(distinct root)` automatically**.

## 32. Spring Data `Specification`: Explicit Conditions on the Root

Example specification:

```java
public static Specification<Document> visibleForTenant(
        long tenantId) {

    return (root, query, cb) -> cb.and(
        cb.equal(root.get("tenantId"), tenantId),
        cb.isFalse(root.get("deleted"))
    );
}
```

When calling:

```java
repository.findAll(visibleForTenant(10L));
```

the predicate applies to the query built by the Specification.

However:

```java
repository.findById(101L);
```

does not automatically apply that Specification. Ensure other entry points also enforce tenant/soft-delete policies.

### 32.1. Avoid Contradicting Implicit Filters with Specifications

If the mapping always adds `deleted=false`, yet a Specification asks for deleted rows:

```java
cb.isTrue(root.get("deleted"))
```

the query reduces logically to:

```sql
WHERE deleted = false
  AND deleted = true
```

→ zero results. That does not mean no deleted rows exist in the DB; the conditions simply cannot both be true.

Define a clear privileged admin path rather than trying to "override" a static restriction with an opposite predicate.

## 33. Root Filters and Scalar/Projection Queries

```hql
select d.id, d.title
from Document d
where d.title like :prefix
```

This is still a query rooted at `Document`, so matching mapped filters can apply to the root query even though the result is a scalar tuple rather than a managed entity.

By contrast:

```sql
SELECT id, title FROM document
```

inside `createNativeQuery` is **native SQL**; Hibernate has no obligation to inject `Document` entity filters into raw SQL, because the query is not necessarily bound to the `Document` mapping alias.

**Evaluate filter coverage by query path and mapping source, not by whether the return type is `List` or `DTO`.**

## 34. Native SQL and JDBC Bypass ORM Implicit Conditions

Example:

```java
List<Object[]> rows = em.createNativeQuery(
    """
    select id, title
    from document
    order by id
    """
).getResultList();
```

There is no `WHERE tenant_id=...` or `deleted=false` in this SQL. `@Filter`/`@SQLRestriction`/`@SoftDelete` on the entity do not transform raw native SQL into a protected query in all cases.

Likewise:

```java
jdbcTemplate.queryForList(
    "select * from document"
);
```

is direct Spring JDBC, completely bypassing Hibernate entity filtering.

### 34.1. Right Solutions by Requirement Level

- For manageable native queries: add explicit predicates and bind parameters.
- For sensitive/multi-tenant tables: use database row-level security or schema/database-per-tenant with policy-enforced roles/connections.
- For exports/reports: define full visibility explicitly before issuing SQL.
- For user APIs: authenticate and authorize at service + query layers.
- For caches/search indexes: enforce scope when indexing, querying, and serving responses.

**Never treat `@Filter` as the sole security barrier against cross-tenant data leaks.**

## 35. Bulk UPDATE/DELETE Is Not Per-Entity Filtering

JPQL bulk DML:

```java
int affected = em.createQuery(
    """
    update Document d
    set d.deleted = true
    where d.tenantId = :tenantId
    """
)
.setParameter("tenantId", 10L)
.executeUpdate();
```

is not equivalent to:

```java
for (Document d : loadedDocuments) {
    d.setDeleted(true);
}
```

Bulk HQL/Criteria DML runs through a mutation query path with semantics distinct from per-entity lifecycles. Never assume entity filters, `@SQLDelete`, Envers listeners, optimistic version increments, or cascades apply identically to managed entity operations.

Across Hibernate versions, soft-delete-aware bulk delete support and filter behavior vary. Always **verify generated SQL on that exact DML path** before applying it to tenant/soft-delete governed data.

### 35.1. Always Include Explicit Tenant Conditions on Bulk Operations

HQL example:

```hql
update Document d
set d.title = :title
where d.id = :id
  and d.tenantId = :tenantId
  and d.deleted = false
```

Even when dynamic `tenantScope` is enabled, explicit tenant/visibility guards inside bulk mutations provide a crucial safeguard alongside service authorization and proper transactions.

### 35.2. `@Modifying` in Spring Data

```java
@Modifying
@Query("""
    update Document d
    set d.deleted = true
    where d.id = :id and d.tenantId = :tenantId
    """)
int softDeleteForTenant(Long id, Long tenantId);
```

This is a bulk HQL update, not `entityManager.remove`. If the application uses built-in `@SoftDelete` to manage the indicator, avoid overriding provider semantics with untested manual DML.

### 35.3. Stale Persistence Context After Bulk DML

If `Document 101` is managed with `deleted=false`, after a bulk UPDATE the database has `deleted=true`, yet the Session object keeps stale state. `@Filter` does not automatically refresh that object.

Plan for `flush`, `clear`/`refresh`, or a fresh transaction—especially when mixing bulk DML with managed entity logic.

## 36. `deleteById`, `remove`, and Soft-Delete Behavior

Spring Data:

```java
repository.deleteById(101L);
```

JPA:

```java
Document d = em.find(Document.class, 101L);
em.remove(d);
```

These paths can route through Hibernate's entity removal semantics. If the entity has `@SoftDelete` or properly mapped `@SQLDelete`, ORM deletes can emit indicator UPDATEs instead of physical DELETEs.

However:

- `deleteById` may load the entity before removing it, and that lookup could be affected by filters.
- Cascades/removals can affect associations depending on mapping.
- Database `ON DELETE CASCADE` triggers only on physical DELETEs.
- Bulk `deleteAllInBatch`/JPQL deletes follow separate semantics.
- Deleting an already soft-deleted row may appear invisible on load paths.
- Never deduce behavior solely from repository method names.

A proper test checks **whether the physical row stays**, how the indicator changed, and what root queries/load-by-ID return after commit.

## 37. Changing Filters Mid-Session Does Not Retroactively Apply to Managed Objects

A dangerous anti-pattern in multi-tenant applications:

```java
session.enableFilter("tenantScope")
       .setParameter("tenantId", 10L);

Document tenant10 = em.find(Document.class, 101L);

// Later switch filter to tenant 20
session.enableFilter("tenantScope")
       .setParameter("tenantId", 20L);

Document stillManaged = em.find(Document.class, 101L);
```

If object ID 101 is already in the persistence context, the ORM can return the managed instance from the identity map without running fresh SQL. Filters act only on generated SQL; they do not enforce authorization over already-managed objects.

**Never reuse one Session across two tenants expecting switching filters to purge the prior tenant's data from memory.**

### 37.1. Session Per Unit of Work / Tenant

Ensure:

- Each Session/transaction has one fixed tenant principal context per policy.
- Context is established before any loads.
- `EntityManager` instances are never shared across threads.
- Managed entities never cross tenant boundaries.
- Admin cross-tenant workflows use isolated scopes and authorization.
- Cache/DTO serialization paths cannot leak data loaded from another tenant.

## 38. Dynamic Filters Are Not Row-Level Security

A filter such as:

```java
session.enableFilter("tenantScope")
       .setParameter("tenantId", 10L);
```

can be forgotten, disabled in admin code, or skipped on native SQL/direct key paths depending on configuration.

If the security requirement is "no tenant request may ever read/write another tenant's rows", evaluate:

- Database RLS with policies enforced at the DB.
- Schema/database-per-tenant.
- Tenant-aware repository/API architecture.
- Least-privilege DB roles and grants.
- Global query guards and audit logs.
- Automated security tests covering every entry path.

### 38.1. RLS Also Requires Connection State Management

In PostgreSQL, typical RLS designs rely on DB policies and tenant context set on the connection/transaction. Because connection pools reuse connections, session variables must be set and reset accurately (`SET LOCAL`/transaction scoping) so tenant context never leaks across requests.

Never assume "we enabled RLS so it's automatically safe" if connection pooling or transaction scoping is flawed.

## 39. Caching: Filters and the Identity Map Are Not the Same Thing

Layers:

| Layer | Scope | Filter-related considerations |
|---|---|---|
| First-level cache | One Hibernate Session | Already-managed objects can return without running SQL |
| Second-level cache | Multiple Sessions if enabled | Cache keys/state and association loads must align with tenant/filter strategy |
| Query cache | Query results if enabled | Filter parameters may affect cache keys per provider |
| Spring `@Cacheable` | Service/repository method results | Cache keys must include tenant/visibility context |
| Database buffer cache | DB page cache | Not responsible for auth/filter semantics |

Never conclude "filters are safe because caches are tenant-aware". Each cache layer has distinct contracts and version/provider behavior.

### 39.1. Spring Cache Can Leak Data

Flawed design:

```java
@Cacheable("documents")
public DocumentDto find(Long id) {
    // result actually depends on tenant
}
```

If the cache key is only `id` while DTO visibility varies by tenant/principal, responses can be served to the wrong tenant.

Cache keys must include tenant and every authorization/visibility attribute affecting results, or skip caching where invalidation/authorization is complex.

### 39.2. Collection Cache and Filters

Filtered collections, initialized state, and cache entries must be understood for your Hibernate version and cache strategy. Never assume cached collections behave identically when filters change. Test cache hits/misses across multiple tenants and soft-delete states.

## 40. Implicit Filters and Transaction Isolation Are Separate Issues

Filters determine **which rows qualify in a query**. Transaction isolation determines **which concurrent changes a transaction can see** per the DBMS.

Example:

- Tenant filter limits to tenant 10.
- Transaction A runs at `READ_COMMITTED`.
- Transaction B soft-deletes Document 101 and commits.
- Transaction A queries again or accesses managed Document 101.

The outcome depends on:

1. Whether new SQL executes.
2. Whether filter/soft-delete predicates apply to that query.
3. Whether the persistence context already holds Document 101.
4. Transaction isolation / DB snapshot.
5. Flush/commit timing.

Never use filters as a substitute for "repeatable read" or lost-update protection. Use proper transactions, locking/`@Version`, and database constraints.

## 41. Indexes for Tenant + Soft-Delete Conditions

If every listing filters:

```sql
WHERE tenant_id = ?
  AND deleted = false
ORDER BY created_at DESC, id DESC
```

consider a composite index:

```sql
CREATE INDEX idx_document_tenant_visible_created
    ON document (tenant_id, deleted, created_at DESC, id DESC);
```

This is illustrative SQL; exact syntax and indexing strategy depend on the DBMS, query workload, and ratio of deleted rows.

On some DBMSs, a partial index for active rows can be effective:

```sql
-- PostgreSQL example:
CREATE INDEX idx_document_active_by_tenant
    ON document (tenant_id, created_at DESC, id DESC)
    WHERE deleted = false;
```

### 41.1. Indexes Depend on Query Roots and Joins

When fetching children:

```sql
SELECT c.*
FROM comment c
WHERE c.document_id = ?
  AND c.deleted = false
```

an index starting with `(document_id, deleted)` can help. If joining `document_tag` on `document_id` and `active`, benchmark indexes on the join table.

Do not add indexes just because you see an annotation. Check `EXPLAIN`/execution plans with real data; every index adds INSERT/UPDATE/soft-delete overhead.

## 42. Soft-Deleted Data Accumulates Long-Term

Soft delete never reclaims physical rows:

```sql
UPDATE document SET deleted = true WHERE id = ?;
```

Therefore:

- Tables and indexes continue holding deleted rows.
- Unique constraints may keep blocking new rows with the same business key.
- Foreign keys still reference deleted rows.
- Native SQL aggregates/reports may accidentally count deleted rows.
- Backups, retention, and PII rules still apply.
- Tenant data could leak through other queries lacking filters.

### 42.1. Unique Keys with Soft Delete

Suppose:

```sql
UNIQUE (tenant_id, slug)
```

After Document `slug='intro'` is soft-deleted, creating a new Document with the same tenant/slug still violates the unique constraint.

If business rules allow reusing slugs after soft delete, design an appropriate constraint (such as a partial unique index on supporting DBMSs) and plan restoration semantics. Hibernate filters do not alter database-enforced uniqueness.

### 42.2. Physical Purge by Retention

A job permanently purging old deleted rows must account for:

- Foreign keys and audit history.
- Associated comments/tags.
- Tenant/privacy/legal retention rules.
- Lock contention and batched transactions.
- DB backups and downstream search indexes.
- The difference between admin hard deletes and ORM soft-delete behavior.

Never call `repository.deleteAllInBatch` expecting a physical purge if your mapping converts deletes into soft deletes under the provider. Inspect actual SQL and use an explicit mechanism.

## 43. Implicit Conditions on Inheritance and Multi-Table Mappings

In inheritance mappings (`SINGLE_TABLE`, `JOINED`, `TABLE_PER_CLASS`), an entity may need conditions on the root table, subclass table, or discriminator.

Similarly, `@SecondaryTable` spreads attributes across multiple physical tables; a `deleted` predicate must bind to the right table alias.

Points to watch:

- `@SQLRestriction` SQL fragments depend on mapping/alias availability.
- Association targets may be subclasses carrying their own conditions.
- Parameterized filters on inheritance queries can produce complex SQL.
- Native SQL does not automatically inherit ORM restrictions.
- Multi-table updates/deletes can carry distinct semantics.

When using inheritance or secondary tables, never deduce filter behavior from single-table examples. Write integration tests and inspect generated SQL for every polymorphic query.

## 44. Auto-Enabled Filters and Version Differences

Some Hibernate 6.x versions support `@FilterDef(autoEnabled = true)` or parameter resolver mechanisms so filters turn on automatically. Conceptual example:

```java
@FilterDef(
    name = "activeRows",
    autoEnabled = true
)
@Filter(
    name = "activeRows",
    condition = "deleted = false"
)
```

Exact features, parameter resolvers, scopes, and bootstrap requirements vary by version.

### 44.1. Auto-Enabled Does Not Mean Bulletproof

Even for an auto-enabled filter:

- Know whether it applies to direct load-by-key.
- Which entities/collections have the filter attached?
- Does native SQL bypass it?
- How do admin paths disable the filter?
- Are previously managed entities still in the persistence context?
- Does the parameter resolver pull the tenant from the right thread/transaction context?
- Can async/connection pooling drop context?

If the policy is a security boundary, do not rely solely on an auto-enable flag.

## 45. Diagnostic Process When "Implicit Conditions Are Not Working"

Access-path diagnostic checklist:

1. Identify exact Hibernate ORM and Spring Data versions.
2. Check whether the annotation lives on entity, collection, or join table.
3. Verify whether the filter is enabled, with what parameter value, and on which Session.
4. Determine whether the query is HQL root, Criteria, direct find, lazy load, native, or bulk DML.
5. Check whether the entity/collection already resides in the persistence context.
6. Enable SQL logging in a safe environment.
7. Verify the predicate attaches to the right SQL alias/table.
8. With `LEFT JOIN`, check whether the predicate sits in `ON` or `WHERE` and whether roots drop unintentionally.
9. With to-one, check filtered targets and load-by-key semantics.
10. With join tables, check whether the condition targets link rows or target rows.
11. For multi-tenancy, inspect actor/tenant context and cache keys.
12. Check transaction/flush/clear ordering before re-reading.
13. Verify actual DB rows hold the expected deleted/tenant values.
14. Never "patch" by adding random `WHERE` clauses before finding root cause.

The goal is proving **each specific access path** honors policy—not seeing one SELECT with `deleted=false` and assuming the whole system is safe.

## 46. Filter Boundary Test Matrix

Below is a matrix of **test cases your project should build**, not a claim every provider yields identical outcomes. With dynamic filters, expected behavior depends on your chosen config and load path.

| Access path | Question to verify |
|---|---|
| HQL `select d from Document d` | Do root tenant/deleted restrictions apply? |
| Spring Data `findAll` | Does it share root query semantics? |
| Spring Data `findById` | Does load-by-key apply dynamic filters? |
| `EntityManager.getReference` | How does proxy initialization handle hidden targets? |
| `select c from Comment c` | Does Comment enforce its own scope? |
| `document.getComments()` | Does lazy collection loading exclude deleted comments? |
| `left join d.comments` | Are roots with zero visible comments retained? |
| `join fetch d.comments` | Are filters and initialized collections accurate? |
| `document.getWorkspace()` | What happens when the to-one target is deleted? |
| `document.getTags()` | Are both inactive links and deleted targets excluded? |
| Native SQL | Does it have explicit tenant/deleted guards? |
| HQL bulk UPDATE/DELETE | Can it overwrite hidden rows? |
| After `enable/disableFilter` | Do managed entities/collections keep old state? |
| Fresh Session | Does visibility reapply per policy? |
| Spring cache/2LC | Can cached results leak across tenants? |
| Rollback/commit soft delete | Do indicators and queries reflect true state? |

A test suite covering this matrix is far stronger than a unit test mocking a repository to return three rows.

## 47. Required Boundary Test Dataset

Minimum fixture:

```text
Tenant 10:
  Workspace 1 (active)
  Workspace 2 (deleted)
  Document 101 (active, workspace 1)
    Comment 201 (active)
    Comment 202 (deleted)
    Tag 301 (active, link active)
    Tag 302 (deleted, link active)
    Tag 303 (active, link inactive)
  Document 102 (deleted, workspace 1)
  Document 104 (active, workspace 2)
  Document 105 (active, workspace 1, zero comments)
  Document 106 (active, workspace 1, only deleted comments)

Tenant 20:
  Document 103 (active)
```

Use this exact fixture for:

- Root HQL queries.
- `findById` and proxy access.
- Lazy collections.
- `LEFT`/`INNER JOIN`.
- `EXISTS`/`NOT EXISTS`.
- Many-to-many with join-table restrictions.
- Tenant switching across Sessions.
- Native/bulk DML.
- Cache isolation.

If you only test a Document having one active comment, you easily miss bugs in outer joins, deleted-only children, and link-row visibility.

## 48. Organizing Integration Tests in Spring

A test service using `@DataJpaTest` or Spring Boot integration tests against the target DBMS:

```java
@DataJpaTest
class DocumentVisibilityTest {

    @Autowired
    EntityManager entityManager;

    @Test
    void rootQueryRespectsTenantFilter() {
        Session session =
            entityManager.unwrap(Session.class);

        session.enableFilter("tenantScope")
               .setParameter("tenantId", 10L);

        List<Document> documents =
            entityManager.createQuery(
                "select d from Document d order by d.id",
                Document.class
            ).getResultList();

        // Assert against project fixture and mapping.
    }
}
```

This is a test skeleton only, omitting implementation assertions since project mapping/filter policies must be defined explicitly.

### 48.1. Test ID Paths in a Fresh Persistence Context

If Document was loaded earlier via HQL and `em.find` is then called in the same context, first-level caching hides load-by-key differences.

To test exact semantics, use a fresh transaction/persistence context or call `clear` when no pending changes remain. For an already-managed entity, `find` does not necessarily emit SQL to test the filter.

### 48.2. Test on the Production DBMS

H2 can differ from PostgreSQL/MySQL/SQL Server/Oracle on boolean SQL, outer join optimization, indexes, quoting, and soft-delete DDL. Basic `ON`/`WHERE` boundary logic is standard SQL, yet exact generated SQL and mappings must be tested with the target Hibernate/Dialect/driver.

## 49. Practice Exercise A — Root Filters and ID Loads

Given:

```text
Document 101: tenant=10, deleted=false
Document 102: tenant=10, deleted=true
Document 103: tenant=20, deleted=false
```

Filters:

```java
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(name="tenantId", type=Long.class)
)
@Filter(name="tenantScope", condition="tenant_id=:tenantId")
@SQLRestriction("deleted = false")
```

**Questions:**

1. Which IDs should `select d from Document d` with `tenant=10` see?
2. Is `em.find(Document.class, 103L)` guaranteed to apply the dynamic filter?
3. What changes if `applyToLoadByKey=true` is supported and enabled?
4. If Document 103 was already managed before changing the tenant filter, can it still be returned?
5. Why should this filter not be used as the sole authorization mechanism?

**Hints:** Root queries normally apply matching mapping filters. Direct identifier loads follow load-by-key semantics, and the persistence context can return managed objects without running SQL. Consider DB RLS/authorization.

## 50. Practice Exercise B — `LEFT JOIN` and Deleted Children

Given:

```text
Document A: Comment 1 active
Document B: no Comments
Document C: Comment 2 deleted
```

**Tasks:**

1. Write SQL `LEFT JOIN` with `c.deleted=false` in `ON`.
2. Write SQL `LEFT JOIN` with `c.deleted=false` in `WHERE`.
3. Predict whether A/B/C appear in each query.
4. Write HQL `NOT EXISTS` finding Documents with no active Comments.
5. Explain why `JOIN FETCH ... ON ...` should not be treated as an arbitrary workaround.

**Answer hints:** Predicates in `ON` preserve B/C with NULL children; predicates in `WHERE` can drop both B and C. `NOT EXISTS` directly expresses "no matching child exists".

## 51. Practice Exercise C — Roots and To-One Targets

Given:

```text
Document 104 active, workspaceId=2
Workspace 2 deleted=true
```

**Questions:**

1. If only `Document` has a `deleted=false` rule, can Document 104 appear in `findAll`?
2. Is `d.getWorkspace()` guaranteed to return null?
3. How does `join d.workspace w where w.deleted=false` affect Document 104?
4. If business rules forbid showing Document when Workspace is deleted, where should that be enforced?
5. Why can filter-aware load-by-key raise an exception on mandatory `@ManyToOne`?

**Hints:** Root and target scopes differ. To-one does not automatically become optional. Design root query filters, domain invariants, or DTOs per policy.

## 52. Practice Exercise D — Join Tables and Target Visibility

Given:

```text
Document 101
  link -> Tag 301 (link.active=true, tag.deleted=false)
  link -> Tag 302 (link.active=true, tag.deleted=true)
  link -> Tag 303 (link.active=false, tag.deleted=false)
```

**Tasks:**

1. Write SQL returning only Tag 301.
2. Identify which condition belongs to `document_tag`.
3. Identify which condition belongs to `tag`.
4. State the difference between `@FilterJoinTable` and `@Filter` on the target.
5. If Tag 303 is queried directly via Tag repository, does `link.active=false` hide Tag 303?

**Hints:** Root Tag queries are not joined to Document 101's membership row; link filters only apply along the association.

## 53. Practice Exercise E — Two Requests, One Session

A service reuses `Session` unsafely:

```text
Request 1: tenant=10, loads Document 101
Request 2: tenant=20, enables filter=20,
           em.find(Document.class,101)
```

**Questions:**

1. Why does switching the filter not make the first-level cache forget Document 101?
2. Which session/transaction boundaries are needed to isolate tenants?
3. If using Spring caching, what must the cache key contain?
4. Why must an EntityManager never be shared across threads?
5. What protection can be placed at the database rather than only in ORM filters?

**Hints:** Persistence context identity map and filter state are distinct mechanisms. Use per-tenant units of work, RBAC/ABAC, and RLS/tenant partitioning as required.

## 54. Practice Exercise F — Soft Delete and Bulk Mutations

An entity has built-in `@SoftDelete`, yet an admin job writes:

```java
em.createNativeQuery(
    "DELETE FROM document WHERE tenant_id = :tenantId"
)
.setParameter("tenantId", tenantId)
.executeUpdate();
```

**Questions:**

1. Is this a soft delete or a physical delete?
2. Does the Hibernate entity annotation rewrite native SQL into an UPDATE?
3. Does Envers automatically record per-entity deletions for native SQL?
4. What are the consequences for foreign keys, auditing, retention, and soft-delete policy?
5. How should a controlled physical purge job and authorization be designed?

**Hints:** Native SQL executes verbatim; Hibernate annotations are not a SQL firewall. Evaluate database constraints, audit coverage, and purge protocols.

## 55. Practice Exercise G — Designing a Safe API

Endpoints:

```text
GET /tenants/{tenantId}/documents/{documentId}
GET /tenants/{tenantId}/documents/{documentId}/comments
GET /tenants/{tenantId}/documents/{documentId}/tags
```

**Design requirements:**

- Obtain Tenant ID from authenticated context and verify against the route.
- Direct lookup by document ID is explicitly tenant-scoped.
- Deleted Documents must never return data to unauthorized callers.
- Deleted Comments are excluded from responses.
- Deleted Tags or inactive memberships do not appear.
- `LEFT JOIN` does not drop Documents lacking visible Comments.
- Never serialize managed entities/proxies directly to JSON.
- Never reuse a Session across two tenant requests.
- Write integration tests for roots, to-one, to-many, join tables, load-by-ID, and native/bulk paths.
- If admins need deleted data, design a dedicated privileged query with auditing/authorization.

**Hints:** Combine domain authorization + query scoping, DTOs, static/dynamic ORM filters in appropriate scopes, and DB security policies for defense in depth.

## 56. Pre-Use Checklist for Implicit Conditions

- [ ] Identified actual Hibernate version and supported annotations.
- [ ] Understood dynamic `@Filter` vs static `@SQLRestriction`.
- [ ] Understood `@SoftDelete` has DML semantics, not just a query filter.
- [ ] Avoided stacking multiple annotations on one column without understanding mapping conflicts.
- [ ] Defined policies for Document root, Workspace target, Comment collection, and Tag link table.
- [ ] Distinguished `@FilterJoinTable` from target entity filtering.
- [ ] Defined load-by-key semantics for `find`, `getReference`, and `findById`.
- [ ] Tested `applyToLoadByKey` with mandatory/optional to-one associations.
- [ ] Tested `LEFT JOIN` with childless roots and hidden-child-only roots.
- [ ] Avoided arbitrary `JOIN FETCH ... ON` to fetch partial collections.
- [ ] Did not confuse an already-initialized collection with a live filterable SQL view.
- [ ] Ensured each Session has the right tenant/context and is not reused improperly.
- [ ] Verified count/exists/join aggregate queries preserve root semantics.
- [ ] Protected other root entry points.
- [ ] Guarded native SQL, JdbcTemplate, bulk DML, and admin tools separately.
- [ ] Did not treat dynamic filters as the sole authorization barrier.
- [ ] Reviewed cache keys and second-level/query caches for tenant/filter isolation.
- [ ] Designed soft-delete uniqueness, foreign keys, purge, and retention.
- [ ] Prepared schema migrations/indexes matching common filter predicates.
- [ ] Added SQL logging and integration tests on the target DBMS.
- [ ] Defined authorization policies for privileged reads and restores.
- [ ] Avoided treating a filtered collection as the complete association during edits/deletes.
- [ ] Ensured soft-deleted data remains protected under PII/backup policies.
- [ ] Handled transaction isolation and optimistic locking independently.

## 57. Summary

**Hibernate implicit conditions do not exist as a global filter applied to all SQL.** They attach to explicit points in the ORM model and execute when Hibernate builds corresponding queries or loads.

Remember these critical boundaries:

1. **Roots differ from association targets:** filtering `Document` does not guarantee `Workspace`, `Comment`, or `Tag` are also filtered.
2. **Entities differ from collections:** collection filters may apply only to collection loaders; child root queries need their own rules.
3. **Targets differ from join tables:** `Tag.deleted` does not replace `document_tag.active`.
4. **Inner joins differ from `LEFT JOIN`:** child predicates in `WHERE` can drop roots that `LEFT JOIN` meant to keep; `ON` and `WHERE` are not unconditionally interchangeable.
5. **Root queries differ from load-by-ID:** dynamic `@Filter` has separate load-by-key semantics; `applyToLoadByKey` must be tested with to-one associations.
6. **Filter state differs from persistence context:** switching filters does not evict managed entities or reload initialized collections.
7. **`@SQLRestriction` differs from `@Filter`:** static conditions lack runtime parameters and flexible toggling; dynamic filters require proper enabling and context management.
8. **`@SoftDelete` differs from `@SQLDelete`:** built-in soft delete coordinates part of ORM deletion behavior, whereas legacy custom SQL needs paired restrictions and version awareness.
9. **HQL/Criteria differ from native/bulk:** native/JDBC and many mutation paths bypass entity filters and lifecycle callbacks.
10. **Visibility differs from security:** tenant filters are query conveniences, not replacements for authorization or DB row-level policies on sensitive data.
11. **Soft delete differs from physical cleanup:** hidden rows still impact FKs, uniqueness, storage, retention, and auditing.
12. **Correctness must be tested per access path:** roots, to-one, to-many, join tables, load-by-ID, fetches, pagination, caches, and mutations each have distinct boundaries.

When encountering "list queries filter properly yet getters/direct lookups still see data", the first question is not "did Hibernate ignore the annotation?"—it is **"which query path am I on, which object/alias/Session holds the filter, and is the data already sitting in the persistence context?"**. Pinning down those answers lets you build systems with maintainable soft delete and tenant visibility without masking data-access vulnerabilities.
