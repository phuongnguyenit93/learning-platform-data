# Preserving Organization Isolation and Access Control When Using Hibernate ORM Caching

In multi-tenant enterprise applications, each organization (*tenant*) typically owns isolated data, while multiple users within the same organization hold different roles and access permissions. Without caching, an application may rely on `WHERE organization_id = ...` predicates or Hibernate's multi-tenancy support to restrict data. Once caching is enabled, a new security question emerges:

**Could Organization A's data be returned to Organization B, or could an unauthorized user view an entity stored in the cache from an earlier authorized access?**

This risk is very real if an application crafts cache keys solely by ID, places service-layer caches without user scoping, reuses Sessions across wrong tenants, or assumes data sitting in Hibernate's cache has already passed permission checks. However, you should not assume Hibernate's second-level cache always mixes tenants by default: **when Hibernate multi-tenancy is properly configured, Hibernate's cache keys incorporate the tenant identifier to isolate entity identities across tenants**. Trouble usually stems from configuration/boundary flaws and caches, queries, or authorization logic living outside that mechanism.

This lesson explains:

- The difference between **tenant isolation** and **authorization** (RBAC, ACL, ABAC).
- How persistence context/first-level cache, second-level cache, and query cache view identity.
- Hibernate multi-tenancy, `@TenantId`, tenant resolvers, and binding tenants to Sessions.
- Designing cache keys for DTOs, permissions, and query results outside Hibernate.
- Handling role, membership, permission, soft-delete, and revocation changes.
- Query filters, native SQL, entity associations, background jobs, and asynchronous tasks.
- Cache invalidation strategies, transactions, tests preventing cross-tenant leakage, and safe operations.

Guiding principle: **caching is an acceleration mechanism for data access; it is never an authorization boundary. Organization and access-control rules must be enforced independently of whether a cache hits or misses.**

---

## 1. Two isolation dimensions common in applications

Suppose a document-management SaaS serves multiple organizations:

```text
Rental SaaS
|
+-- Organization A
|   +-- User Alice: ADMIN
|   +-- User Bob: VIEWER
|   +-- Document A-101 (PUBLIC_TO_ORG)
|   +-- Document A-102 (ADMIN_ONLY)
|
+-- Organization B
    +-- User Carol: ADMIN
    +-- Document B-101
```

There are two distinct questions:

1. **Tenant isolation:** Can a query for Organization A see `Document B-101`? The answer must be no—even if both documents share the same internal numeric ID across separate databases.
2. **Authorization:** Can Bob in Organization A view `Document A-102`? The answer must also be no if only ADMINs may view it.

An application can enforce rock-solid tenant isolation yet still leak private documents between two users **within the same tenant**. Conversely, checking per-document ACLs properly while forgetting the tenant filter in a repository can leak data across organizations.

### 1.1. Three identity scopes

| Scope | Example | What must be guaranteed |
|---|---|---|
| **Tenant/organization** | `org-a`, `org-b` | Never read/write another tenant's data |
| **Actor/principal** | User Alice, Bob | Authenticated identity, bound to valid tenant |
| **Resource permission** | Bob has `document:read` on A-101 | Authorization decision matches resource, action, and context |

Do not collapse all three into a single `userId` attribute if the domain ties permissions to roles/groups/documents or multiple organization memberships.

### 1.2. Permissions can change faster than data

A `Document` may keep its content unchanged for months, yet Bob's view permission gets revoked today. A one-hour content cache lifetime does not mean Bob may keep viewing it for another hour.

**Long-lived cached data and authorization decisions have different validity lifetimes.** Design this explicitly, especially when supporting tenant switching, role changes, and user revocation.

## 2. At which layers do Hibernate caches operate?

Hibernate ORM has at least three directly relevant caching layers:

- **First-level cache (L1) / Persistence Context:** bound to a single `Session` or `EntityManager`; keeps managed entities, the identity map, and dirty-checking state.
- **Second-level cache (L2):** when configured, keeps entity/collection state across Sessions/EntityManagers within the same `SessionFactory`.
- **Query cache:** when configured, stores results of queries marked cacheable; coordinates with update timestamps/query spaces and L2 depending on result shape.

Applications may also use:

- Spring Cache (`@Cacheable`).
- Redis, Memcached, or in-process Caffeine.
- Service-layer policy/permission caches.
- HTTP response caches, CDNs, reverse proxies.
- Client-side caches or offline storage.

Caches outside Hibernate **do not automatically inherit Hibernate's tenant isolation**.

### 2.1. Access path diagram

```text
HTTP request
    |
    v
Authentication + tenant resolution
    |
    v
Authorization / policy decision
    |
    v
Application service / repository
    |
    +--> Application cache (Redis / Spring Cache)
    |       application-designed key
    |
    v
Hibernate Session / EntityManager
    |
    +--> L1 Persistence Context
    |       identity in current context
    |
    +--> L2 entity / collection cache
    |       provider key per mapping / tenant
    |
    +--> Query cache (if enabled + cacheable)
    |
    v
SQL with tenant / permission restrictions
    |
    v
Database
```

Every arrow is a place to inspect: a cache hit higher up can return an object **without running the repository query** that previously enforced tenant and permission predicates.

## 3. First-level cache: entity identity inside a single Session

Within the same `EntityManager`, Hibernate generally retains one managed instance per entity key:

```java
Document first = em.find(Document.class, documentId);
Document second = em.find(Document.class, documentId);

System.out.println(first == second); // Typically true.
```

The second `find` can be served from L1 without issuing a new SQL SELECT. This improves performance and guarantees identity consistency within one persistence context.

### 3.1. Why does L1 require strict tenant boundaries?

A Session created under tenant A's context **must never be switched mid-flight to serve tenant B**.

Architecturally flawed pattern:

```java
// Bad idea: one long-lived EntityManager shared across requests.
EntityManager sharedEntityManager = factory.createEntityManager();

handleRequestFromOrgA(sharedEntityManager);
setCurrentTenant("org-b");
handleRequestFromOrgB(sharedEntityManager);
```

Aside from thread-safety violations (`EntityManager` cannot be shared concurrently across requests), the identity map already holds tenant A's entities. Flipping an external tenant variable does not erase those objects or turn them into B's entities.

**Never switch the tenant identifier of an active Session to serve a different user.**

### 3.2. Better practice

- Resolve the tenant from the authenticated request/context.
- Open `EntityManager`/Session strictly scoped to that tenant.
- Use it for one controlled transaction/request.
- Close or release the context after the unit of work.
- Never share `EntityManager` instances across threads or users.

Conceptual model:

```text
Request Alice, org-a -> Session A -> Persistence Context A
Request Carol, org-b -> Session B -> Persistence Context B

Never:
    A global reused Session constantly switching orgs.
```

### 3.3. Do not confuse L1 cache with authorization state

Even within tenant A's Session, a managed `Document` might be `ADMIN_ONLY`. Hibernate does not know Bob is a `VIEWER` just because the object resides in L1.

The service must still check whether Bob is authorized to read that `Document` in **the current request context**.

## 4. Second-level cache: tenant is part of entity identity when Hibernate multi-tenancy is properly configured

Hibernate's L2 cache stores entity state under keys generated by Hibernate/cache access strategies. In Hibernate's multi-tenancy support, cache keys generally incorporate:

- Entity type / entity name.
- Entity identifier.
- Tenant identifier bound to the Session.
- Any internal cache key components required by version/region.

Conceptual illustration:

```text
Tenant org-a:
    Document(id=101) -> "Content of A"

Tenant org-b:
    Document(id=101) -> "Content of B"

Hibernate L2 cache keys (illustrative):
    (Document, 101, org-a) -> state A
    (Document, 101, org-b) -> state B
```

When multi-tenancy and the provider work properly, two entities sharing the same ID in two tenants remain **two distinct cache entries**.

### 4.1. Do not rely on assumptions about key formats

Actual key structures are implementation details varying across Hibernate versions, cache regions/providers, and configurations. Applications should never directly read/write L2 cache entries using guessed custom keys like the illustration above.

What your design must enforce is: **every Session used for multi-tenant access receives the verified tenant identifier**, and every custom cache outside Hibernate uses matching tenant namespaces.

### 4.2. Hibernate cannot defend against a wrongly declared tenant

If an `org-a` request accidentally opens with tenant ID `org-b`, Hibernate operates under the tenant ID **supplied to the Session**. It cannot guess the user's true intent from a JWT if the application resolver supplies the wrong ID.

Likewise, if the app does not enable Hibernate's tenant-aware mapping and instead relies on an ordinary `organizationId` column with manual `WHERE` clauses, do not assume L2 entity cache keys automatically inject `organizationId` into identity.

### 4.3. ID-based keys when using manual shared tables

A single-table schema:

```sql
CREATE TABLE documents (
    id BIGINT PRIMARY KEY,
    organization_id VARCHAR(64) NOT NULL,
    title VARCHAR(200) NOT NULL
);
```

If `id` is a **global primary key**, the same ID cannot exist for two organizations in this table. Then L2 entity state keyed by ID can be valid at the data-identity level.

Yet **valid identity does not mean valid authorization**: an entity with `organizationId="org-b"` must still never be returned to `org-a` if code calls `find(Document.class, id)` without checking scope.

If IDs are only unique **per tenant**, use an appropriate schema/composite key/tenant-aware mapping. Never store duplicate IDs from different tenants in a table whose PK is only `id`.

## 5. Common multi-tenancy architectures

Three common architectural deployment models:

| Model | Storage | Characteristics |
|---|---|---|
| **Database per tenant** | One database per tenant | Strong physical isolation; complex connection/migration operations |
| **Schema per tenant** | Shared database, distinct schemas | Must switch schema/connection per tenant |
| **Shared schema + tenant discriminator** | Tenants share tables with a `tenant_id` column | Centralized deployment; requires strict tenant filtering |

Hibernate supports multiple strategies through version-specific multi-tenancy APIs. In Hibernate 6+, `@TenantId` handles discriminator-based multi-tenancy; database/schema separation can use `MultiTenantConnectionProvider` and a tenant identifier resolver.

### 5.1. Do not copy configurations across strategies unchanged

- Database-per-tenant requires routing connections to the right database.
- Schema-per-tenant requires setting the right schema/`current_schema` on connections.
- Shared-table discriminator requires proper tenant predicates in SQL and mappings.
- All cache layers must match how Hibernate represents tenant identity.

Changing multi-tenancy strategies is a persistence architecture change requiring integration tests across both read **and** write paths.

## 6. `@TenantId`: Hibernate's tenant discriminator example

In Hibernate ORM versions supporting `org.hibernate.annotations.TenantId`, an entity can declare its tenant attribute:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.TenantId;

@Entity
@Table(name = "documents")
public class Document {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @TenantId
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private String classification;

    protected Document() {}

    public Long getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getTitle() {
        return title;
    }
}
```

Here, Hibernate uses the tenant identifier bound to the Session to manage the tenant field and filter queries per mapping rules.

**`@TenantId` is a Hibernate feature**, not a portable JPA annotation. Check your exact Hibernate ORM version, Jakarta Persistence version, and mapping documentation.

### 6.1. Never trust an arbitrary unverified header as the tenant ID

Broken trust boundary:

```java
// Never trust an unverified header directly as the tenant.
String tenant = request.getHeader("X-Tenant-Id");
```

Headers can be forged by clients. Tenant context must come from verified authentication identity and **authorized membership/tenant selection**.

If a user belongs to multiple organizations, the client may request a specific org, yet the server must verify the user is an active member authorized to enter that org before opening a Session.

### 6.2. Example resolver

Hibernate provides `CurrentTenantIdentifierResolver` in supporting versions:

```java
import org.hibernate.context.spi.CurrentTenantIdentifierResolver;

public final class AuthenticatedTenantResolver
        implements CurrentTenantIdentifierResolver<String> {

    private final VerifiedTenantContext context;

    public AuthenticatedTenantResolver(
            VerifiedTenantContext context) {
        this.context = context;
    }

    @Override
    public String resolveCurrentTenantIdentifier() {
        return context.requireAuthorizedTenantId();
    }

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }
}
```

`VerifiedTenantContext` is an illustrative application abstraction; it must supply a tenant verified by the authentication/authorization layer. Do not rely on an uncleaned global `ThreadLocal` as a complete solution for async/reactive execution.

Registering the resolver happens via Hibernate bootstrap/configuration (such as `hibernate.tenant_identifier_resolver`); check exact APIs and DI integration for your version.

### 6.3. Tenant ID must stay stable for the Session's lifetime

If a user switches from Organization A to Organization B mid-flow, never reuse the old `EntityManager` while just mutating a context variable.

Safer flow:

1. Finish org A's unit of work.
2. Verify the user is permitted to select org B.
3. Open a fresh persistence context/transaction bound to org B.
4. Execute queries in the new context.

For connection pools, ensure database schema/tenant session variables never leak to subsequent requests due to missing connection cleanup.

## 7. Using an ordinary `organizationId` instead of automatic multi-tenancy

Many applications skip `@TenantId` and map an ordinary column:

```java
@Entity
@Table(name = "documents")
public class Document {

    @Id
    private Long id;

    @Column(name = "organization_id", nullable = false)
    private UUID organizationId;

    private String title;
}
```

In this setup, Hibernate treats `organizationId` as a regular attribute.

Safe queries must explicitly scope:

```java
public Optional<Document> findInOrganization(
        UUID orgId,
        Long documentId) {

    return em.createQuery("""
        select d
        from Document d
        where d.id = :id
          and d.organizationId = :orgId
        """, Document.class)
        .setParameter("id", documentId)
        .setParameter("orgId", orgId)
        .getResultStream()
        .findFirst();
}
```

This illustrates a 0..1 lookup by primary key. `getResultStream().findFirst()` does not replace a unique constraint if the query is not actually constrained by PK.

### 7.1. Watch out for `find(id)`

```java
Document document = em.find(Document.class, documentId);
```

When Hibernate is not configured to enforce tenant restrictions automatically, `find` by ID retrieves the resource regardless of `organizationId`. Any user guessing another tenant's ID can exploit **Insecure Direct Object Reference (IDOR)** if the service returns it without verification.

Therefore:

- Use scoped queries (`where id = :id and organizationId = :orgId`).
- Or use verified tenant-aware mapping/Sessions.
- Combine with service-layer authorization when resources have ACLs.
- Never treat "hard-to-guess IDs" as security controls.

### 7.2. Do not assume annotation filters cover every access path

`@Filter` or `@SQLRestriction` can help restrict visibility per mapping/Session in Hibernate. However, verify how they affect `find`, associations, HQL mutations, and native SQL.

**Never treat a single annotation as a blanket guarantee that every indirect query path is tenant-safe.** Design security boundaries and integration tests per actual API path.

## 8. Authorization differs from tenant identity

Suppose `Document#101` belongs to org A, yet only ADMINs may read it.

```text
Tenant check:
    Document.organizationId == currentOrganization

Permission check:
    action = READ_DOCUMENT
    actor = Bob
    resource = Document#101
    requiredRole = ADMIN

Bob is VIEWER -> DENY
```

If `Document#101` entered Hibernate L2 cache when Alice read it, Bob reading the same entity in org A can hit cached state very fast. That **does not perform a permission check**.

### 8.1. L2 cache stores entity state, not "permission decisions"

Hibernate caches have no knowledge of your application's full IAM/RBAC/ABAC rules:

- Current user roles.
- Group/project memberships.
- Updated resource ACLs.
- Time/location policies.
- Temporary delegated permissions.
- Data classification and revised policies.

Repositories/services must enforce authorization **for the current request**, even when entities come straight from cache.

### 8.2. Enforcing tenant and permission checks in services

Illustrative example:

```java
@Transactional(readOnly = true)
public DocumentDto getDocument(
        AuthenticatedPrincipal principal,
        UUID requestedOrgId,
        Long documentId) {

    tenantAccess.requireMembership(
        principal,
        requestedOrgId
    );

    Document document = documentRepository
        .findInOrganization(requestedOrgId, documentId)
        .orElseThrow(DocumentNotFoundException::new);

    documentPolicy.requireCanRead(
        principal,
        document
    );

    return documentMapper.toDto(document);
}
```

Abstractions like `AuthenticatedPrincipal`, `tenantAccess`, `documentPolicy`, and DTOs are application components, not built-in JPA APIs.

There are **two distinct steps** here:

1. Scope the resource to an authorized tenant.
2. Check the actor's permission for that resource.

If the system intentionally returns 404 instead of 403 to avoid disclosing resource existence, enforce that policy consistently at the API layer without skipping authorization in the repository.

## 9. Cache keys: whose data, whose permissions?

In application-managed caches, underscoped keys are a major source of data leaks.

Dangerous example:

```java
@Cacheable(cacheNames = "documentDetail", key = "#documentId")
public DocumentDto getDocument(Long documentId) {
    ...
}
```

If `documentId` is not globally unique across tenants or the DTO is tailored to user permissions, caching returns the wrong data:

```text
Cache key = 101

Org A request -> caches Document A-101
Org B request -> hits key 101 -> receives A-101
```

### 9.1. Pick keys matching data dependencies

For cached DTOs depending only on org and ID:

```text
document:org-a:101
document:org-b:101
```

For DTOs redacted/filtered per actor:

```text
document-view:org-a:user-bob:101:permission-v7
```

Putting user ID and permission version into keys is one option, **though not every system should cache user-specific views**. When permissions change rapidly, it is often better to cache permission-agnostic data and re-evaluate authorization every time.

### 9.2. Never build keys solely from unverified client values

If a key embeds an `orgId` sent by the client without verification, callers can request another org's key. Having an org prefix in the key stops nothing if the API returns cached entries before verifying membership.

Safer pipeline:

```text
Authenticated request
     |
     v
Resolve & authorize effective org
     |
     v
Build key from verified effective org
     |
     v
Check cache
     |
     v
Authorize resource/action appropriately
     |
     v
Return permitted response
```

## 10. Cache key patterns to distinguish

| Cached data | Minimum scope to consider | Why |
|---|---|---|
| Hibernate L2 entity under standard multi-tenancy | Tenant-aware Hibernate entity identity | Hibernate manages keys; do not craft raw strings |
| Shared DTO within an organization | Verified org ID + resource ID + representation version | Avoids key collisions and DTO schema drift |
| Organization document list | Org ID + filter/sort/page + policy scope | Avoids serving another org's or filter's list |
| User-specific dashboard | Org ID + user ID + query params + permission state | Output can depend on actor |
| Permission decision | Actor ID + org ID + action + resource + policy version | Permissions can be revoked |
| Role/membership | Org ID + user ID + membership version or invalidation | Memberships change |
| Negative lookup ("not found") | Org ID + resource/lookup scope | Never share global negative caches across tenant-local IDs |
| HTTP response | Authenticated scope, private headers, or `no-store` | CDNs/browsers do not understand RBAC without proper keys |
| Public product catalog | Can be global if truly public, immutable/clearly scoped | No user key needed when containing zero private data |

Keys must include **every parameter that alters the return value**. If a list query takes sort/filters/pagination and the cache keys only by org ID, page 1 can wrongly be returned for page 2.

### 10.1. Never put secrets directly in keys or logs

Never place access tokens, passwords, raw session cookies, or sensitive PII in cache keys or logs. Use stable internal IDs for actor identification and restrict visibility of cache infrastructure.

### 10.2. Namespacing and versioning

An application key might follow:

```text
rental:v3:tenant:{tenantId}:document:{documentId}
```

Versioning helps during serialization schema changes, without replacing tenant isolation or permission invalidation.

## 11. Application service caching: check ordering is critical

A `@Cacheable` service method skips executing its body on a cache hit. Therefore, placing authorization checks **inside the cached method body** means later requests skip that check.

Conceptually flawed example:

```java
@Cacheable(cacheNames = "documents", key = "#id")
public DocumentDto loadDocument(Long id) {
    policy.requireCanRead(currentUser(), id);
    return repository.loadDto(id);
}
```

A cache hit returns the DTO without executing `policy.requireCanRead(...)` again.

### 11.1. Separate authorization from the cached method

Cleaner structure:

```java
public DocumentDto getForUser(
        Principal principal,
        UUID organizationId,
        Long documentId) {

    membership.requireActive(
        principal,
        organizationId
    );

    policy.requireCanRead(
        principal,
        organizationId,
        documentId
    );

    return documentContentCache.load(
        organizationId,
        documentId
    );
}
```

The cached method stores only user-agnostic data:

```java
@Cacheable(
    cacheNames = "documentContent",
    key = "#organizationId.toString() + ':' + #documentId"
)
public DocumentDto load(
        UUID organizationId,
        Long documentId) {
    return repository.loadSharedDto(
        organizationId,
        documentId
    );
}
```

**Note:** This is safe only if `DocumentDto` may be shared among all users **after** policy verification passes and contains no user/role-specific fields. If fields require redaction, cache appropriately scoped representations or assemble authorized views after caching.

### 11.2. Spring AOP and self-invocation

With Spring proxy-based caching, calling a `@Cacheable` method from within the same bean bypasses the cache proxy. While primarily a correctness/performance pitfall, security design must never rely on whether a proxy executed to enforce permissions.

Enforce authorization at a service boundary testable independently of cache hits/misses.

## 12. Query cache: identical queries do not guarantee identical permissions

Hibernate's query cache is not a naive map from HQL string to result. It tracks query structure, parameters, pagination, filter state, query spaces, and tenant context depending on version.

Under properly configured multi-tenancy, Hibernate separates query results by tenant identifier. Still, **never assume Hibernate understands custom external ACL policies**.

Query example:

```java
List<Document> docs = em.createQuery("""
    select d
    from Document d
    where d.status = 'ACTIVE'
    order by d.id
    """, Document.class)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

Without tenant-aware mapping or explicit tenant predicates, the query cache immediately caches an unscoped result set on first run. No cache key rescues a query missing security predicates.

### 12.1. Cacheable queries need proper predicates

With manual shared-table scoping:

```java
List<Document> docs = em.createQuery("""
    select d
    from Document d
    where d.organizationId = :orgId
      and d.status = 'ACTIVE'
    order by d.id
    """, Document.class)
    .setParameter("orgId", authorizedOrgId)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

Here `authorizedOrgId` must come from a verified tenant context. The organization parameter shapes the query semantics and participates in Hibernate's query cache key.

### 12.2. Query caches cannot know permissions missing from the query

If a query filters only by organization and status while policy demands document-level ACLs, it returns every matching document in the org—even if Hibernate's query cache behaves properly.

To uphold authorization:

- Include ACL predicates directly in the query where appropriate.
- Or fetch candidate IDs and evaluate per-user policy before returning.
- Or decouple data caching from policy evaluation as shown earlier.

For sensitive data, **avoid user-specific query caches** unless keys, dependencies, and permission-state invalidation are proven.

### 12.3. Query caches and permission changes

Suppose a cacheable query joins an ACL table:

```sql
select d
from Document d
join d.permissions p
where p.user.id = :userId
  and p.canRead = true
```

The query depends on permission rows. When permissions change:

- If modified through Hibernate within tracked mappings/query spaces, Hibernate invalidation marks the cached query stale.
- If ACLs change via external SQL, Redis, IAM services, or external providers, Hibernate's query cache does not automatically receive notifications.
- If policy depends on external claims/tokens, the query cache cannot tell when claims are revoked.

Never assume TTLs or Hibernate invalidation cover every source of authorization state.

## 13. Query cache and L2 cache are not equivalent

A query cache stores identifier/row representations to serve queries, whereas L2 entity cache stores entity state. Details depend on Hibernate version and query projection.

Example:

```text
Query cache:
    "ACTIVE documents list for org-a"
       -> [Document ID 101, 102, 103]

L2 cache:
    Document (org-a, 101) -> state
    Document (org-a, 102) -> state
    Document (org-a, 103) -> state
```

Even when a query result is cached, entities may still need state loaded from L2 or the database. Query caching does not imply entities are already in L2.

### 13.1. Valid entity keys do not fix bad queries

If org A's HQL query is buggy and selects org B's IDs, Hibernate L2 returns entity state for those identities; that does not make those resources authorized.

**Scope must be guaranteed by queries/policies before data reaches users.**

### 13.2. Query caches may bring zero value on volatile data

If document lists change constantly, frequent query cache invalidation yields low hit rates plus extra memory/metadata costs. For user-specific lists with shifting ACLs, operational overhead and stale-permission risk often outweigh gains.

Measure empirically and cache only queries with stable semantics.

## 14. Filters and Session state in Hibernate

Hibernate provides `@FilterDef`, `@Filter`, and `Session.enableFilter(...)` in supporting versions.

Conceptual example:

```java
Session session = em.unwrap(Session.class);

session.enableFilter("visibleDocuments")
       .setParameter("organizationId", authorizedOrgId);
```

Entity mappings must define the filter; exact annotation syntax and parameter typing depend on Hibernate version, so verify documentation for your branch.

### 14.1. Risk of enabling filters too late

If an entity was already loaded into L1 **before enabling the filter**, enabling it afterward does not remove already-managed objects or guarantee filtering on all direct identity lookups.

```text
Session:
    load Document#9
    enableFilter(...)
    find(Document#9)  -> may return already-managed object
```

Therefore, never toggle filters inside a single Session serving multiple identity contexts as a shortcut for switching organizations or roles.

### 14.2. Changing filters is not role authorization

A filter can restrict `organization_id` or `deleted=false`. Granular actor/group permissions may still belong in services/repositories and external caches.

If filter parameters carry user IDs or role IDs, verify query cache keys and invalidation when memberships change instead of assuming "Hibernate caches by query automatically".

### 14.3. Native SQL takes a separate path

Native SQL written by the app or external tools does not automatically apply Hibernate entity filters and tenant predicates like HQL/Criteria.

Unscoped native SQL example:

```sql
SELECT *
FROM documents
WHERE id = :documentId;
```

With manual shared-table scoping, add the predicate explicitly:

```sql
SELECT *
FROM documents
WHERE organization_id = :authorizedOrgId
  AND id = :documentId;
```

With database row-level security (RLS), also ensure session-level DB security context is set and reset cleanly across pooled connections.

## 15. Entity associations must also be isolated

Suppose `Document` belongs to `Organization` and has many `Comments`:

```java
@Entity
public class Comment {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Document document;

    private String text;
}
```

A direct `Document` query may be tenant-safe, yet navigating to `Comment` could:

- Point across tenants if the schema allows it.
- Include soft-deleted records.
- Include private comments visible only to authors/moderators.
- Be cached as a collection before permissions changed.

Never assume "passing an authorized root `Document`" means **all fields and child associations** are safe to display.

### 15.1. Tenant-aware foreign keys

In shared tables, a strong database design uses composite unique/FK keys including tenant:

```sql
CREATE TABLE documents (
    id BIGINT NOT NULL,
    organization_id UUID NOT NULL,
    title VARCHAR(200) NOT NULL,
    PRIMARY KEY (organization_id, id)
);

CREATE TABLE comments (
    id BIGINT NOT NULL,
    organization_id UUID NOT NULL,
    document_id BIGINT NOT NULL,
    text VARCHAR(4000) NOT NULL,
    PRIMARY KEY (organization_id, id),
    FOREIGN KEY (organization_id, document_id)
        REFERENCES documents (organization_id, id)
);
```

This schema enforces that a `Comment` in org A cannot reference a `Document` in org B via composite FK.

JPA mappings for composite identities/FKs must match this structure; adding schema constraints alone does not make Hibernate map them automatically.

### 15.2. Collection caching per tenant

Hibernate collection caches tie identity to role/owner and tenant context under properly configured multi-tenancy. However, if a collection contains items authorized **per individual user**, caching one shared collection for the whole tenant will not reflect individual ACLs.

Distinguish:

- Entity association collections representing domain data.
- Lists of elements the current user **is allowed to see**.

The latter is an **authorized view**, not necessarily equivalent to the collection cache.

### 15.3. Never serialize whole entity graphs into shared DTO caches

A DTO mapped from an entity graph might embed permissions, comments, or private fields. Caching it by org+ID and serving it to all org users leaks data even when the root `Document` entity is readable.

Apply field-level/row-level redaction per actor after retrieving shared data, or cache explicitly permission-scoped representations with reliable invalidation.

## 16. How do RBAC, ACL, and ABAC affect caching?

### 16.1. RBAC — Role-Based Access Control

Example:

- ADMIN views all Documents in the org.
- EDITOR views and edits Documents in assigned projects.
- VIEWER views only public-to-org documents.

If caching views by role, verify:

- Which role does the user currently hold?
- Do role rights also depend on project/group assignments?
- Has the policy changed since the last cache write?

A key like `orgId + roleName` is insufficient if two VIEWERs belong to different projects.

### 16.2. ACL — Access Control Lists

Suppose `Document` has `document_permissions`:

```text
(document_id, user_id, permission)
(101, Alice, READ)
(101, Alice, WRITE)
(101, Bob, READ)
```

Caching document content by org+document ID works when authorization always runs before returning data. Caching a "documents visible to Bob" list requires invalidation whenever Bob's ACL changes.

### 16.3. ABAC — Attribute-Based Access Control

Policies depend on attributes such as:

- Department.
- Classification.
- Project status.
- Employee contract.
- Location/device/time.
- Risk score.

Many attributes change rapidly. Caching permission decisions with long TTLs is riskier than caching entity state. Certain policies must re-evaluate on every request or rely on an epoch/version that can be invalidated immediately.

### 16.4. Never use roles as tenant identifiers

Tenant identifiers govern **organizational boundaries**; roles govern **privilege levels within an organization**. Never set `tenantId = "admin"` or create a separate tenant per role as a substitute for authorization, unless the architecture genuinely models isolated tenant domains that way.

## 17. Caching authorization decisions: when is it viable?

Suppose a service checks:

```java
boolean allowed = policy.canRead(
    principal,
    orgId,
    documentId
);
```

If evaluation is expensive, decisions might be cached. Yet this is a **security-sensitive cache**.

Illustrative permission cache key:

```text
authz:
    orgId=org-a:
    principalId=bob:
    action=read:
    resourceId=doc-101:
    policyVersion=42
```

### 17.1. Cover all dependencies

A permission decision can depend on:

- User status (active/disabled).
- Org membership.
- Group memberships.
- Assigned roles.
- Document owner/classification.
- Explicit allow/deny ACLs.
- Policy definitions.
- Request risk/context.

If keys or invalidation omit critical dependencies, the cache can retain an "allow" decision after access is revoked.

### 17.2. TTL does not guarantee immediate revocation

Suppose TTL is 10 minutes and an admin revokes access at 09:00:

```text
08:59 -> canRead(Bob, Doc) = true -> caches "allow"
09:00 -> admin revokes permission in DB
09:01 -> cached "allow" persists unless invalidated
```

If policy demands immediate or near-immediate revocation, a 10-minute TTL is unacceptable.

Options:

- Invalidate precisely by principal/resource whenever permissions change.
- Bump a `permissionVersion`/security epoch embedded in the key.
- Use a very short TTL combined with event invalidation, if brief lag is acceptable.
- Never cache "allow" decisions for sensitive actions; always check the source of truth.
- Use a centralized authorization service with an explicit staleness contract.

### 17.3. Negative caching also needs care

Caching "DENY" can lock out a newly granted user temporarily. This is mainly an availability/UX issue, though it still affects correctness.

Never design invalidation solely for revocations while forgetting grants, group joins/leaves, and resource policy edits.

## 18. When roles or memberships change, which caches are affected?

Suppose Bob changes from ADMIN to VIEWER. Affected cached layers may include:

| Cached data | Needs invalidation / re-evaluation? | Reason |
|---|---|---|
| `Document` L2 entity state (no per-user permission fields) | Can remain | Entity content unchanged, though authz must re-evaluate |
| Permission decision `canEdit(Bob, Doc)` | Yes | Role changed |
| Role-redacted user dashboard DTO | Yes | Authorized view changed |
| Query result "admin-only docs for Bob" | Yes | Membership/role changed |
| Session/JWT holding old role claims | Needs token/version/revocation strategy | Claims can go stale outside Hibernate |
| CDN caching private responses | Must prevent serving to wrong actor | May need purge / `no-store` |
| Redis list "documents Bob can read" | Yes | List depends on ACL/role |

A role change **does not necessarily make `Document` entity state in L2 wrong**, yet it immediately invalidates **cached authorized views**.

### 18.1. Fix the right layer

When permission policies change, evicting all L2 `Document` entries won't fix a Spring Cache still serving "Bob is admin".

Conversely, clearing permission caches while repository queries omit tenant predicates won't prevent cross-tenant lookups.

**Invalidation must target the right data types and dependencies.**

## 19. Stale data across L1, L2, and permission caches

Three kinds of staleness to separate:

1. **Entity stale:** Document content in objects/caches differs from DB.
2. **Query stale:** Document lists no longer reflect updated status/ACL.
3. **Permission stale:** A "can view" decision remains valid after revocation.

Example:

```text
T0: Doc content = "A"; Bob canRead = true
T1: cache Doc content = "A"
T2: Alice updates Doc content to "B"
T3: Admin revokes Bob's access
T4: Bob requests Doc
```

A sound design at T4 guarantees:

- Bob is blocked by updated authorization, **regardless of whether content cache holds "A" or "B"**.
- If Alice accesses it, content version/freshness follows the application consistency contract.
- Never rely on a single cache invalidation call to solve both problems.

### 19.1. Read-after-write consistency

A service updating a `Document` and reading it again inside the same transaction sees updated managed state in L1, while other requests may see older content from cache if invalidation lags.

Hibernate supports several L2 concurrency strategies; pick based on whether data updates and needed isolation. Even with strong cache coherence, authorization remains a separate concern.

### 19.2. Long-lived Sessions and permission revocation

If a Session stays open too long, objects may have been loaded before permissions were revoked. Services must never treat "object is already in Session" as perpetual authorization.

For sensitive operations, check current permissions or security epochs; shorten Session lifespans. Hibernate Sessions are not long-term permission stores.

## 20. Cache concurrency strategies and security boundaries

Hibernate L2 cache concurrency strategies/mapping options include:

- `READ_ONLY`.
- `NONSTRICT_READ_WRITE`.
- `READ_WRITE`.
- `TRANSACTIONAL` if supported by cache provider.

These strategies address **entity/cache data consistency on updates**, not per-user authorization.

### 20.1. `READ_ONLY` does not mean public

A rarely modified `Document` can use `READ_ONLY` caching if truly immutable per mapping, while remaining `ADMIN_ONLY`. Never expose read-only cached data to unauthorized users.

### 20.2. `NONSTRICT_READ_WRITE` has a stale window

Data can stay briefly stale per concurrency strategy contract. Acceptable for public or low-sensitivity data; for access decisions, **never treat entity cache strategies as revocation models**.

### 20.3. `TRANSACTIONAL` depends on the provider

A transaction-aware cache provider does not automatically know about external transactions in IAM services, message buses, or JWT changes. Design cross-system consistency separately.

## 21. Soft deletes and data isolation

Many applications mark deleted rows:

```java
private Instant deletedAt;
```

Query:

```java
List<Document> docs = em.createQuery("""
    select d
    from Document d
    where d.organizationId = :orgId
      and d.deletedAt is null
    """, Document.class)
    .setParameter("orgId", orgId)
    .getResultList();
```

When a `Document` is soft-deleted, not only entity state but cached lists, DTOs, and permission views may require invalidation.

### 21.1. Stale query caches can retain deleted item IDs

Hibernate's query cache invalidates via tracked query spaces for Hibernate-managed updates. Yet native SQL/external writers, custom caches, or app-level list caches can fall out of sync.

Never skip soft-delete checks on cached document lists if items can be deleted.

### 21.2. Direct ID lookups and soft deletes

A code path calling `em.find(Document.class, id)` under manual soft deletes can return an entity with `deletedAt != null` unless restricted properly. Cache hits make missing predicates even easier to overlook in SQL logs.

Service/repository layers must enforce "deleted resources are inaccessible" uniformly across all paths.

### 21.3. Hibernate `@SoftDelete` is version-dependent

Hibernate supports dedicated soft-delete mappings in specific releases; older versions use `@SQLDelete`, `@Where`, or `@Filter`.

Verify how your exact version handles direct lookups, associations, bulk HQL, L2 caches, and native SQL under soft-delete mappings. Never assume every mutation and cache honors it flawlessly without tests.

## 22. Bulk HQL/Criteria DML and cache isolation

Bulk DML updates many rows without per-entity dirty checking.

Example:

```java
int updated = em.createQuery("""
    update Document d
    set d.status = 'ARCHIVED'
    where d.organizationId = :orgId
      and d.status = 'EXPIRED'
    """)
    .setParameter("orgId", authorizedOrgId)
    .executeUpdate();
```

Remember:

- Bulk DML does not refresh managed entities sitting in L1.
- L2/query caches use separate invalidation when Hibernate knows query spaces, depending on version/strategy.
- `@Version` may not increment automatically like entity lifecycle updates.
- Entity listeners/callbacks do not execute per row.
- If mutations affect visibility, application caches/authorized views must invalidate accordingly.

### 22.1. Do not rely on SELECT's WHERE clauses to scope UPDATE/DELETE

Having a tenant predicate on SELECTs does not add it to a separate bulk UPDATE. Verify Hibernate applies tenant restrictions on **bulk DML paths**, or write the tenant predicate explicitly under manual scoping.

Dangerous HQL example:

```sql
update Document d
set d.status = 'ARCHIVED'
where d.status = 'EXPIRED'
```

Without an active tenant-aware Hibernate mechanism on shared tables, this statement affects multiple organizations.

### 22.2. `clear` is not security invalidation

`em.clear()` drops managed state in one `EntityManager`; it does not clear:

- Redis/Spring Cache entries.
- L2 caches across other `SessionFactory` instances.
- Browser/CDN caches.
- External permission decisions.

Each layer requires its own contract-based invalidation.

## 23. Native SQL, scheduled jobs, and external writes

Background jobs often run without an HTTP request principal, complicating tenant context resolution:

```text
Job: archive all expired documents

Questions:
    Running for which tenant?
    Authorized to touch all tenants?
    Which tenant is bound to Session/connection?
    How are caches updated afterward?
```

### 23.1. Avoid uncontrolled default-tenant fallbacks

If a resolver finds no tenant and defaults to `"default"` or reuses the last `ThreadLocal` tenant, the job can corrupt another organization's data.

For tenant-scoped jobs:

- Pass tenant ID explicitly as a validated/authorized job parameter.
- Open a Session/transaction for that specific tenant.
- Process and close before moving to the next tenant.
- Tag metrics/audit logs with the tenant.
- Never reuse an old `EntityManager` across tenants.

Cross-tenant admin jobs must use an explicitly designed and audited **privileged execution mode**, never by disabling filters inside a user Session.

### 23.2. Async propagation

`ThreadLocal` from web requests does not automatically cross `@Async`, executors, or reactive contexts. Tenant IDs or principals can get lost, inherited wrongly from pooled threads, or retain stale values.

Good APIs pass verified tenant contexts explicitly or use framework-managed context propagation with strict cleanup—never leftover values from earlier requests.

### 23.3. Direct JDBC writes

When a job runs direct JDBC UPDATEs, Hibernate caches and permission caches may miss the change event.

Depending on requirements:

- Evict matching cache entries/regions.
- Bump authorization versions.
- Publish post-commit domain/data change events via outbox/CDC.
- Or forbid external writers from bypassing designed cache synchronization.

## 24. Database Row-Level Security as defense-in-depth

Some databases (e.g., PostgreSQL) support **Row-Level Security (RLS)**, enforcing row policies by identity/tenant context in SQL queries.

Conceptual PostgreSQL example:

```sql
CREATE POLICY document_tenant_policy
ON documents
USING (
    organization_id = current_setting(
        'app.current_organization',
        true
    )::uuid
);
```

This is conceptual; production setups need `ENABLE ROW LEVEL SECURITY`, INSERT/UPDATE policies (`WITH CHECK`), roles/`BYPASSRLS`, table-owner handling, `SET LOCAL` statements, connection lifecycle guards, fail-closed errors if context is unset, and thorough migration/testing.

### 24.1. RLS does not protect caches sitting in front of the database

If an application cache returns DTOs directly without hitting the DB, RLS policies never execute for that request.

Therefore, **RLS hardens SQL paths**, while APIs, services, and caches must still enforce authorization and proper cache keys.

### 24.2. Pooled connections must reset context

If a connection served org A and returns to the pool, org B's request must never inherit `app.current_organization=org-a`.

Use transaction-local settings (`SET LOCAL`) or mechanisms guaranteeing reset/restore on all paths including exceptions, per DB/provider guidance. Test against real connection pools, not standalone connections.

## 25. Choosing caching based on sensitivity

Not every entity should be cached alike.

| Data type | Generally fitting strategy |
|---|---|
| Public, immutable reference data | Long-lived cache with clear namespace/version |
| Per-org product catalog, low churn | Tenant-aware L2 or per-org DTO cache |
| Internal documents with ACLs | Cache entity content if suitable; check permissions per request |
| Per-user authorized document list | Avoid long caching or require permission-version/invalidation |
| User permission decisions | Skip caching, or very short TTL + revoke-driven invalidation |
| Sensitive financial records | Prioritize correctness/authorization; cache only with clear threat model |
| One-time tokens, secrets, credentials | Never place raw secrets in general caches; enforce strict security policies |
| Audit/event logs | Usually require consistency and strict access control; consider scoped read-only caching |

### 25.1. Enabling L2 does not always speed things up

L2 pays off when the same entity is re-read across Sessions and invalidation is cheap. For continuously mutating data, L2 creates overhead and churn.

For massive tenant datasets read once per row, L2 wastes RAM. Measure hit rates per tenant and entity region.

### 25.2. Per-organization cache budgets

One huge tenant can dominate cache capacity, evicting smaller tenants' hot data. This is a **fairness and performance isolation** concern—distinct from security leaks, yet crucial for SaaS stability.

Consider:

- Regions/namespaces partitioned by data category.
- TTL/size/eviction policies.
- Quotas/per-tenant budgets in custom caches.
- Cache hit/miss/eviction metrics per tenant (avoiding excessive high-cardinality labels).
- Bounding user-specific query caches with large keyspaces.

## 26. Hibernate `CacheMode` and query hints

Hibernate provides cache controls such as `CacheMode`, `@Cache`, `@Cacheable`, query cache hints, and `RegionFactory`.

Example marking an entity for L2 caching in Hibernate:

```java
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "document-entities"
)
public class Document {
    // ...
}
```

Example cacheable query hint:

```java
List<Document> docs = em.createQuery("""
    select d from Document d
    where d.organizationId = :orgId
    """, Document.class)
    .setParameter("orgId", authorizedOrgId)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

These examples require a compatible Hibernate cache provider/configuration; exact hint/property names can vary by version.

### 26.1. `CacheMode` does not replace authorization

Setting `CacheMode.GET` or disabling query caching does not protect resources if repositories omit org predicates and services omit policy checks.

### 26.2. Test with caching both enabled and disabled

Security bugs hidden when caching is off yet surfacing when caching is on point to caching boundaries or key scoping. Conversely, testing only cache hits can miss SQL paths lacking tenant restrictions.

## 27. Designing safe repositories for manual org-scoping

When not using automatic Hibernate tenant discriminators, repositories should explicitly require `organizationId` across all critical queries.

Example:

```java
public interface DocumentReader {
    Optional<Document> findVisibleCandidate(
        UUID organizationId,
        Long documentId
    );
}
```

Implementation:

```java
@Repository
public class JpaDocumentReader implements DocumentReader {

    @PersistenceContext
    private EntityManager em;

    @Override
    public Optional<Document> findVisibleCandidate(
            UUID organizationId,
            Long documentId) {

        List<Document> results = em.createQuery("""
            select d
            from Document d
            where d.id = :documentId
              and d.organizationId = :organizationId
              and d.deletedAt is null
            """, Document.class)
            .setParameter("documentId", documentId)
            .setParameter("organizationId", organizationId)
            .setMaxResults(2)
            .getResultList();

        if (results.size() > 1) {
            throw new IllegalStateException(
                "Document identity is not unique"
            );
        }

        return results.stream().findFirst();
    }
}
```

This assumes `Document` has `organizationId` and `deletedAt`. `setMaxResults(2)` helps catch cardinality anomalies if the schema permits multiple logical IDs; if `id` is already a global PK, it can be simpler.

### 27.1. Do not let controllers call `EntityManager` directly

When every controller writes ad-hoc HQL, forgetting a tenant predicate becomes likely. Encapsulating scoped repositories and authorization services shrinks the bug surface.

### 27.2. Scoped repositories do not replace resource policies

`findVisibleCandidate` only verifies the resource belongs to the organization and is not soft-deleted. It does not check document-level ACLs. Services must distinguish "candidate in scope" from "authorized for action".

### 27.3. Repositories must also scope mutation methods

Not just SELECTs:

```java
int changed = em.createQuery("""
    update Document d
    set d.title = :title
    where d.id = :id
      and d.organizationId = :orgId
    """)
    .setParameter("title", newTitle)
    .setParameter("id", documentId)
    .setParameter("orgId", authorizedOrgId)
    .executeUpdate();
```

For UPDATE/DELETE, you still need WRITE/DELETE action policies, versioning, callbacks, and cache invalidation. An org predicate handles tenant scoping alone, not full authorization.

## 28. Where does authorization sit relative to caching in services?

A document update use case:

```java
@Transactional
public void renameDocument(
        AuthenticatedPrincipal principal,
        UUID organizationId,
        Long documentId,
        String newTitle) {

    tenantAccess.requireMembership(
        principal,
        organizationId
    );

    Document doc = documentRepository
        .findInOrganization(organizationId, documentId)
        .orElseThrow(DocumentNotFoundException::new);

    documentPolicy.requireCanEdit(
        principal,
        doc
    );

    doc.rename(newTitle);
}
```

With Hibernate dirty checking, updates flow through entity lifecycles and cache synchronization per mapping. With bulk HQL/Criteria, explicitly design optimistic locking, callbacks/auditing, and invalidation.

### 28.1. Never check permissions after mutating the object

If a service edits fields before running policy checks, poorly caught exceptions or transaction edge cases can commit unauthorized changes.

Safer pattern: verify membership and permissions prior to mutation, roll back transactions cleanly on errors, and enforce concurrency/row-level invariants.

### 28.2. Never encode permissions by mutating the cached entity itself

Do not write:

```java
Document doc = em.find(Document.class, id);

// Wrong: using a field on the entity to store per-user decisions.
doc.setCanEditForCurrentUser(policy.canEdit(user, doc));
```

If `canEditForCurrentUser` is persistent, it could write the current user's privilege into a shared entity, granting wrong permissions to subsequent users.

Permission flags belong in user-specific DTOs/view models, never on shared entity attributes unless genuinely part of the domain model.

## 29. DTO projections and caching: limiting returned data

A DTO query:

```java
public record DocumentSummary(
    Long id,
    String title,
    String classification
) {}
```

Might run:

```java
List<DocumentSummary> summaries = em.createQuery("""
    select new com.example.DocumentSummary(
        d.id, d.title, d.classification
    )
    from Document d
    where d.organizationId = :orgId
    """, DocumentSummary.class)
    .setParameter("orgId", authorizedOrgId)
    .getResultList();
```

Yet if `classification = "CONFIDENTIAL"` requires ADMIN, the DTO projection hasn't filtered out that row. If `title` itself is sensitive, caching tenant-wide DTO lists leaks information in list views.

### 29.1. Two design patterns

**Pattern A — data-first, authorize-before-return:**

1. Cache shared entities/DTOs by org+ID.
2. Check permissions in the service.
3. Map/redact fields per actor.
4. Return user-specific responses without putting them in a shared cache.

**Pattern B — policy-aware queries:**

1. Query only documents the actor may read.
2. Apply ACL/role predicates and tenant restrictions.
3. If caching results, key + invalidate by actor/policy.
4. Ensure external IAM updates also propagate.

Which pattern fits depends on ACL churn rate, sensitivity, document counts, and query cost.

### 29.2. Never serialize JPA entities directly

Returning raw entities over REST JSON risks:

- Accidentally triggering lazy associations.
- Hitting `LazyInitializationException`.
- Exposing internal fields absent from API contracts.
- Serializing user/tenant associations.
- Uncontrolled N+1 queries.

API-contract DTOs paired with field-level authorization are much easier to safeguard.

## 30. HTTP response caches and CDNs

Cache layers outside the JVM do not understand Hibernate tenant keys.

API example:

```http
GET /api/documents/101
Authorization: Bearer ...
```

If a CDN or caching proxy caches the response under the bare URL `/api/documents/101` and serves it to another user, data leaks even when Hibernate L2 is completely tenant-safe.

### 30.1. For private responses

Consider headers like:

```http
Cache-Control: private, no-store
```

This is a conservative choice for sensitive information; review HTTP caching semantics and application policy. Where client-side caching is needed, use `private` with appropriate freshness rules instead of `no-store`, keeping shared-device risks in mind.

### 30.2. Do not rely blindly on `Vary: Authorization`

CDNs and reverse proxies differ in cache key construction and header handling. Some never cache authenticated responses by default, while others can be overridden. Verify actual proxy configuration instead of assuming the entire `Authorization` header always partitions cache keys.

### 30.3. Browser/client caches after logout

If sensitive data is cached client-side, logging out or switching orgs must clear local state, frontend query caches, and paginated lists. A tenant-safe backend still exposes stale org data in the UI if client state is not reset.

## 31. Switching organizations within the same account

A user belonging to multiple organizations may have a "Current organization" switcher.

When switching from org A to org B:

1. Server verifies membership in org B.
2. Opens a fresh context/transaction bound to tenant B.
3. Never reuses an `EntityManager` holding A's entities.
4. Clears or namespaces application/frontend caches by org.
5. Refreshes page/list data and permission state.
6. Prevents in-flight background requests from org A from overwriting org B's UI.

### 31.1. Frontend race conditions

Example:

```text
T0: UI on org A calls fetch /documents
T1: user switches to org B
T2: UI calls fetch /documents for B
T3: response A arrives after B
T4: UI overwrites current list with response A
```

This is not a Hibernate bug, yet **data isolation still breaks at the presentation layer**.

Clients must key state by org/actor and discard stale responses when active org changes—e.g., canceling requests or verifying request scope before rendering.

### 31.2. Never use a mutable global `currentOrg` on the server

A static field or singleton tracking the last active org causes cross-request/cross-thread races. Tenant context must be strictly scoped per request/transaction/async execution and tightly validated.

## 32. Permission revocation via messages/events

When an admin revokes access, many systems publish an event:

```text
PermissionRevoked {
    organizationId,
    principalId,
    resourceId,
    action,
    version
}
```

Service/cache subscribers can then:

- Evict matching permission decisions.
- Increment a security epoch to obsolete old cache keys.
- Purge user-specific document lists/DTOs.
- Update local caches.
- Limit reuse of old sessions/tokens per policy.

### 32.1. Pub/sub does not guarantee delivery by itself

If messages drop or consumers go down, caches go stale. Strict revocation requirements call for:

- Durable outbox/streams.
- Retries and idempotency.
- Version-based checks against the source of truth.
- TTLs as fallback safety nets, never sole guarantees.
- Fail-closed behavior when permissions cannot be verified for sensitive operations.

### 32.2. Invalidation must fire at the right moment

Updating ACLs in a DB transaction while publishing invalidation **before commit** lets a subscriber clear the cache right before another concurrent request reads and re-caches the old permission.

If the transaction rolls back, premature invalidation doesn't leak data directly yet causes needless churn. A solid pattern writes events/outbox records inside the DB transaction and publishes after commit once data is durable.

## 33. Threat model: common data leakage vectors

| Risk | Cause | Primary mitigation |
|---|---|---|
| Cross-tenant cache hit | App cache key uses only entity ID | Key by verified tenant |
| Cross-tenant Session reuse | Session reused across org switch | Dedicated Session/transaction per tenant |
| Faulty tenant resolver | Trusts unverified HTTP headers | Resolve from authenticated + authorized context |
| Unauthorized same-tenant read | L2 hits then skips ACL | Enforce authorization on every request |
| Stale allow after revoke | Permission cache TTL too long | Invalidate/version or skip caching allow |
| Cached admin DTO served to viewer | User-specific DTO cached org-wide | Separate data caching from authorized views |
| Unscoped `find(id)` | Manual tenant model omits `WHERE` | Scoped repositories / tenant-aware mappings |
| Native SQL bypass | Missing org predicates/filters/RLS | Scope native queries + DB policies |
| Stale user-specific query cache | ACLs edited outside Hibernate | Invalidation, policy versioning, cache strategy |
| Soft-deleted row still appears | Stale cached lists/lookups | Visibility checks and invalidation |
| Wrong org in async job | Tenant context lost or uncleaned | Explicit verified tenant context |
| Connection schema leak | Pooled connection not reset | Proper tenant connection provider/cleanup |
| Cross-tenant FK link | FK lacks tenant column | Composite tenant-aware FKs |
| Frontend displays prior org data | Client cache/state unreset | Org-namespaced keys and stale-response guards |
| CDN caches private responses | Response cache key omits principal | `private`/`no-store`, strict CDN policy |
| Cache keys expose secrets | Raw tokens/PII in keys/logs | Internal identifiers, masking, restricted access |

Security incidents can arise from **any of these layers**, not solely "Hibernate cache".

## 34. Testing cross-tenant access with colliding identifiers

A vital test for database/schema-per-tenant multi-tenancy assigns two tenants **identical IDs** with distinct data:

```text
Tenant org-a: Document#42 -> "Alpha"
Tenant org-b: Document#42 -> "Beta"
```

Test:

1. Open Session for tenant A.
2. Load `Document#42` to warm L2 cache.
3. Close Session A.
4. Open Session for tenant B.
5. Load `Document#42`.
6. Assert title is `Beta`, not `Alpha`.
7. Reverse the order (B before A) and verify.
8. Repeat with caching enabled and disabled.

In shared-table models where `id` is a global PK, two rows cannot share an ID in the same table. In that setup, test two distinct IDs and verify cross-tenant lookups fail even when L2 is warm.

### 34.1. Always open genuinely fresh EntityManagers/Sessions

If a test mutates a tenant variable while reusing the same `EntityManager`, it is testing an invalid usage pattern. To test tenant cache isolation, open fresh Sessions properly bound to each tenant context.

### 34.2. Warm the query cache too

Run cacheable queries in org A, then equivalent queries in org B, confirming B never receives A's ID lists or DTOs. Also test filter parameters, pagination, sorting, and invalidation upon updates.

### 34.3. Use a production-like database

For schema switching, RLS, SQL dialects, or transaction isolation, H2/in-memory DBs often fail to reproduce production behavior. Run critical tests against a DB engine/version close to production alongside your actual cache provider/configuration where feasible.

## 35. Testing permissions when caches are warm

Suppose:

- Alice is ADMIN; Bob is VIEWER.
- `Document A-101` is `ADMIN_ONLY`.

Test:

1. Alice accesses A-101, warming L2/DTO caches.
2. Bob accesses A-101.
3. Expect Bob to be denied without receiving the DTO.
4. Alice accesses again; result remains valid.
5. Promote Bob to ADMIN; verify grant takes effect.
6. Revoke Bob's ADMIN role; verify revocation takes effect within SLA.
7. Test under DB/cache hits/misses and delayed invalidation events.

**Never test Bob only on a cold cache.** Many security bugs appear only when cache hits bypass permission checks inside method bodies.

### 35.1. Test ACLs within the same org

Tenant isolation alone is insufficient. Create two users in the same org with different permissions on one resource—because Hibernate's tenant cache key matches, making authorization bugs surface clearly.

### 35.2. Test multiple org memberships

A user belongs to both org A and B with different roles in each. Verify:

- A's role never applies in B.
- Permission cache keys include org scope.
- Switching orgs establishes the proper query context.
- Session A is never reused to read B.
- Client caches never render A's stale list after switching to B.

### 35.3. Test concurrent access

Two concurrent requests for tenant A and B catch global variable/`ThreadLocal` cleanup bugs missed by sequential tests.

Also test async jobs and thread pool reuse, especially when tenant resolvers rely on request contexts.

## 36. Testing mutations and permission cache invalidation

A test workflow:

```text
1. User Bob has READ permission on Doc#42.
2. Call API -> caches allowed result.
3. Admin revokes READ in a transaction.
4. Commit.
5. Wait for / run invalidation mechanism per contract.
6. Bob calls API again.
7. Must DENY within guaranteed time bound.
```

If business rules mandate immediate revocation, tests must not accept unbounded stale cache windows without clear SLAs.

Test similarly for:

- Granting permissions.
- Disabling users.
- Removing org memberships.
- Changing roles.
- Changing document classification.
- Soft-deleting documents.
- Transferring resource ownership.
- Updating tenant mappings.
- Bulk DML or external IAM sync.

### 36.1. Test with the real cache provider

Mocks rarely reproduce:

- Distributed cache TTLs/evictions.
- Races between concurrent invalidation and reads.
- Partitions/network failures.
- Cache key serialization.
- Multiple instances accessing concurrently.
- Query-cache timestamps.

Security-critical paths deserve integration tests running against your real cache provider and version.

## 37. Monitoring, logging, and auditing

A cached multi-tenant system should monitor:

- L2 cache hits/misses/evictions by region.
- Query cache hits/misses and invalidations.
- Redis/Caffeine hit rates and memory.
- Cache key cardinality.
- Authorization allow/deny metrics.
- Tenant resolver failures.
- Suspicious cross-tenant access attempts.
- Permission revocation propagation lag.
- Stale permission cache incidents.
- Data exposure alerts and audit trails.

### 37.1. Never put sensitive values into metric labels

Tenant IDs can number in the millions. Attaching every tenant ID to Prometheus labels triggers massive cardinality explosions and leaks identifiers.

Aggregate by cache region, tier, tenant class, or controlled sampling. Audit logs may capture tenant/resource IDs under strict access controls.

### 37.2. Log authorization denials cleanly

To investigate IDOR/cross-tenant probes, log correlation ID, actor ID, effective org ID, resource ID, and action per privacy policy—never document contents or raw access tokens.

### 37.3. Cache hit traces do not imply authorization

A `CACHE_HIT document:42` log assists performance debugging, yet never proves `AUTHZ_ALLOW`. Keep those two events distinct in observability.

## 38. Safe cache design checklist for organizational data

Before enabling or expanding caching, answer:

1. Is this data public, tenant-private, or user-private?
2. From which verified source is the tenant identifier resolved?
3. Where is organization membership verified?
4. Under which tenant are Sessions/EntityManagers opened and closed?
5. Could a Session ever be reused across tenants or threads?
6. Are you using real `@TenantId`/multi-tenancy or manual `organizationId` fields?
7. Do L2 entity cache keys include tenant under current configuration?
8. Do custom Redis/Spring Cache keys omit org, user, or query parameters?
9. Could any cache hit skip policy checks inside a method body?
10. Is resource authorization RBAC, ACL, or ABAC?
11. Are authorized DTOs mistakenly cached as shared data?
12. When roles/memberships/ACLs change, which caches must invalidate?
13. How fast must permission revocation take effect?
14. Is there a fallback if invalidation events drop?
15. Do query caches carry user-dependent predicates and proper invalidation?
16. Do direct `find`, associations, native SQL, and bulk DML enforce tenant restrictions?
17. Do soft deletes or data classifications restrict visibility?
18. Are tenant-aware FKs or DB RLS configured as defense-in-depth?
19. How do background jobs and async tasks resolve tenant context?
20. Could HTTP/CDN/frontend caches serve a prior org's data?
21. Have tests covered tenant A/B same-ID collisions, warm caches, role revocation, and concurrent requests?
22. Are monitoring/auditing active to detect violations and measure propagation lag?

If any item remains unanswered, enabling new caching for sensitive data widens the security attack surface.

## 39. Practice exercises

### Exercise 1: Cache key by ID

```java
@Cacheable(cacheNames = "doc", key = "#id")
DocumentDto get(Long id);
```

**Question:** Why can this key be broken in a multi-tenant app?

**Explanation:** If IDs are only unique per tenant, key collisions serve another tenant's data. Even if IDs are globally unique, if the DTO depends on user permissions, the key lacks permission scope. Key by verified effective tenant and required dependencies—or avoid caching authorized views.

### Exercise 2: Second-level cache with tenant ID

Tenant A and B both have `Document#42` in separate databases. Hibernate multi-tenancy is properly configured, and each request uses its corresponding tenant Session.

**Question:** Should you expect A's L2 entry to overwrite B's?

**Explanation:** No. Standard Hibernate multi-tenancy builds tenant-aware cache identities. Still, verify with integration tests on your exact version/cache provider and ensure the resolver always supplies the right tenant. App-level caches do not inherit this protection automatically.

### Exercise 3: Bob gets revoked

Alice reads a `Document`, caching the L2 entity. Bob previously had READ access, which was just revoked.

**Question:** Is clearing the `Document` L2 cache a complete fix?

**Explanation:** No. The core issue is a stale decision cache or an authorization flow skipping checks. You must re-evaluate permissions or invalidate scoped decisions/authorized views. You may not even need to clear entity L2 state if document content didn't change.

### Exercise 4: Tenant header

A client sends `X-Tenant-Id: org-admin`. The backend binds that header straight onto the Hibernate Session.

**Question:** What is wrong?

**Explanation:** Unverified header. A user can forge another org. The server must authenticate identity and verify membership/authorization to access that tenant before opening a Session.

### Exercise 5: `@Cacheable` authorization inside

A `@Cacheable` method checks ACLs inside its body before returning a DTO.

**Question:** Will a cache hit re-run the ACL check?

**Explanation:** Normally no, because the cache proxy returns the cached result skipping the method body. Place authorization at a boundary always executed before cache lookup, or design explicitly policy-governed user-scoped caching and invalidation.

### Exercise 6: Query cache for permission-filtered list

A cacheable Hibernate query returns documents visible per DB ACLs. Later, ACLs are updated via an external JDBC tool outside Hibernate.

**Question:** Is the query cache guaranteed to invalidate?

**Explanation:** No. External writers can bypass Hibernate tracking. You need explicit invalidation/events or to avoid caching permission-sensitive query results.

### Exercise 7: Background job

An `@Async` import job reads the tenant from an HTTP request's `ThreadLocal`.

**Question:** Will the async worker definitely get the right tenant?

**Explanation:** No. Thread contexts may not propagate across threads, or pooled threads may retain stale values if cleanup failed. Pass verified tenant contexts explicitly and ensure proper lifecycle cleanup.

### Exercise 8: RLS and Redis

PostgreSQL RLS is enabled on the database. The API returns `Document` DTOs straight from Redis before querying the DB.

**Question:** Does RLS run and protect this cached DTO return?

**Explanation:** No. Cache hits bypass the database. APIs must enforce authorization and key scoping independently.

## 40. Takeaways

- **Tenant isolation and authorization are two separate problems.** Isolating organizations does not ensure users inside the same organization only see authorized items.
- **Hibernate L1 cache** belongs to a Session/EntityManager; never reuse Sessions across users/tenants or threads, and never switch tenants mid-Session.
- **Hibernate L2 cache** maintains tenant-aware cache identities under properly configured multi-tenancy; never confuse this with custom ID-only app caches.
- **Tenant resolvers must pull tenants from authenticated/authorized contexts**, never raw HTTP headers or mutable global variables.
- **`@TenantId`** is a version-dependent Hibernate feature; with plain `organizationId` fields, enforce scoped queries/authorization manually or via tested mechanisms.
- **An entity cache hit does not mean the actor is authorized to view it.** Always enforce resource/action policies at the service boundary.
- **Application cache keys** must include the effective tenant and every dependency altering results—including filters/sorts/pages and user/permission state if caching authorized views.
- **`@Cacheable` can skip the method body on a hit**, so never place the sole authorization check inside a cached method body.
- **Query caches** know nothing of IAM policies, external ACL edits, or app-level permissions; caching ACL-dependent queries demands explicit invalidation and versioning.
- **Revocation mechanisms need SLAs:** long TTLs are unsuitable if permissions must revoke immediately. Use events/versioning/short TTLs or re-verify the source of truth per threat model.
- **L2 cache coherence and access permissions are separate layers.** Evicting an entity does not fix wrong permission decisions.
- **Native SQL, bulk DML, filters, soft deletes, and background jobs** must all enforce tenant scoping along their real execution paths.
- **Tenant-aware composite FKs and DB RLS** add defense-in-depth, though RLS never protects caches sitting above the database.
- **HTTP/CDN/frontend caches** must also respect org/user scope or skip caching private responses.
- **Test warm caches, cross-tenant same-ID collisions, same-org role differences, permission revocations, concurrent requests, and async contexts** to catch bugs that surface only when caching is active.
- **Monitoring** must separate cache hits/misses from authorization allow/deny events, without logging sensitive content.

**Conclusion:** Caching helps Hibernate reduce SQL and speed up multi-tenant applications, yet it also opens paths returning data without executing SQL queries that previously enforced tenant and ACL scopes. Safe architecture guarantees **fixed tenant contexts, proper Hibernate cache identities, properly namespaced custom cache keys, authorization evaluated independently of cache hits, and clear invalidation policies for permission changes**. When every layer respects its boundary, the application enjoys caching speed while safeguarding every organization's and user's data.
