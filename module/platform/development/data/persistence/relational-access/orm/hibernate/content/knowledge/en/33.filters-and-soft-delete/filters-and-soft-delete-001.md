# Dynamic Filters with @FilterDef, @Filter, and Session-Scoped Parameters

In Hibernate ORM, sometimes the same entity must be queried with **different conditions depending on the active runtime context**:

- Regular users should only see documents belonging to their own tenant.
- Default lists exclude soft-deleted rows, while an admin screen can view history.
- Reports need records valid at a point in time chosen by the user.
- Regional staff should only see data belonging to their authorized regions.
- A collection should only display elements satisfying a condition at load time.

You could repeat those conditions in every HQL/JPQL query:

~~~java
List<Document> documents = session.createQuery(
    """
    select d from Document d
    where d.tenantId = :tenantId
      and d.deleted = false
    order by d.id
    """,
    Document.class
)
.setParameter("tenantId", tenantId)
.getResultList();
~~~

However, when dozens of queries depend on the same rule, writing them manually every time easily leads to missing conditions, scattered logic, and rules that are hard to change consistently.

Hibernate supports **dynamic filters**, defined using these annotations:

- `@FilterDef` — declares the filter name, parameter names/types, default condition, and several options.
- `@Filter` — attaches a declared filter to an **entity or persistent collection**, optionally providing its own SQL condition.
- `@ParamDef` — declares a filter parameter so Hibernate knows how to bind the value.
- `Session.enableFilter(name)`, `setParameter(...)`, `disableFilter(name)` — enables/disables and assigns filter values **per Hibernate Session**.

Core example:

~~~java
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class
    )
)
@Entity
@Table(name = "documents")
@Filter(
    name = "tenantScope",
    condition = "tenant_id = :tenantId"
)
public class Document {
    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;
}
~~~

When handling a request:

~~~java
session.enableFilter("tenantScope")
       .setParameter("tenantId", "tenant-a");

List<Document> documents = session.createQuery(
    "from Document d order by d.id",
    Document.class
).getResultList();
~~~

Hibernate appends the corresponding condition to the SQL used by the query, allowing the query above to fetch data matching the enabled filter.

**Most important point:** a filter is enabled within a **single Session**, is not automatically enabled for every Session, and **is not an absolute security boundary**. Direct loading by ID, entities already present in the persistence context, native SQL, bulk mutations, and other access paths have their own rules. Those limitations will be explained thoroughly in this lesson.

This lesson belongs to the **Filters and Soft Delete** chapter of the *Data Persistence Relational Access ORM Hibernate* module. Examples target Hibernate ORM 6.6/7.2, Jakarta Persistence, and common relational databases. Some options such as `autoEnabled`, `resolver`, and `applyToLoadByKey` require a compatible Hibernate version.

## 1. What Is a Dynamic Filter?

A dynamic filter is a SQL condition attached to a mapping, but **it only takes effect when the filter is enabled** in the Session, unless configured to be auto-enabled.

Imagine the flow:

~~~text
Application creates Hibernate Session
              |
              v
enableFilter("tenantScope")
  tenantId = "tenant-a"
              |
              v
HQL: from Document d
              |
              v
Hibernate generates SQL with condition from mapping:
  SELECT ...
  FROM documents d
  WHERE d.tenant_id = ?
              |
              v
Bind "tenant-a" and execute
~~~

The exact same HQL query can return different results between two Sessions:

~~~text
Session A:
    tenantScope.tenantId = "tenant-a"
    => only rows matching tenant-a on query paths where the filter applies

Session B:
    tenantScope.tenantId = "tenant-b"
    => only rows matching tenant-b on query paths where the filter applies

Session C:
    tenantScope is not enabled
    => the filter does not restrict the result
~~~

That is the difference compared to a fixed `WHERE` clause in HQL or `@SQLRestriction` on the mapping.

## 2. Three Independent Steps: Define, Attach, Enable

A filter works when all required components are in place.

**Step 1 — Declare the filter:**

~~~java
@FilterDef(
    name = "visibleForTenant",
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class
    )
)
~~~

`@FilterDef` defines a filter named `visibleForTenant` and a `tenantId` parameter of type `String`.

**Step 2 — Attach to an entity or collection:**

~~~java
@Filter(
    name = "visibleForTenant",
    condition = "tenant_id = :tenantId"
)
~~~

`@Filter` states that this mapping must be subject to the filter and provides the SQL condition.

**Step 3 — Enable in the Session:**

~~~java
session.enableFilter("visibleForTenant")
       .setParameter("tenantId", currentTenantId);
~~~

Only after that do you execute the query.

If you only have `@FilterDef` without `@Filter` on the entity/collection to be filtered, the filter does not automatically propagate to every mapping. If an entity has `@Filter` but the Session does not enable the corresponding filter, the condition is normally not added to the query.

### Quick Reference Table

| Component | Question it answers |
| --- | --- |
| `@FilterDef(name=...)` | What is the filter called? What parameters does it have? |
| `@ParamDef(name,type)` | What Java/JDBC mapping type does the parameter have? |
| `@Filter(name,condition)` | Which mapping does the filter affect? What is the SQL predicate? |
| `session.enableFilter(name)` | Does this Session use the filter? |
| `filter.setParameter(name,value)` | For this Session, what is the condition value? |
| `session.disableFilter(name)` | Should this filter stop being applied in this Session? |
| `@FilterDef(autoEnabled=true)` | Should the filter be automatically enabled when creating a Session? |
| `@FilterDef(applyToLoadByKey=true)` | Should it apply to direct lookups by ID? |

## 3. Data Model Used in the Examples

A multi-tenant document management application with soft delete:

~~~sql
CREATE TABLE folders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    name VARCHAR(150) NOT NULL
);

CREATE TABLE documents (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    folder_id BIGINT,
    title VARCHAR(250) NOT NULL,
    status VARCHAR(32) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE,
    valid_from TIMESTAMP NOT NULL,
    valid_to TIMESTAMP,
    CONSTRAINT fk_documents_folder
        FOREIGN KEY (folder_id) REFERENCES folders(id)
);

CREATE INDEX idx_documents_tenant_deleted
    ON documents(tenant_id, deleted, id);

CREATE INDEX idx_documents_folder
    ON documents(folder_id);
~~~

Sample data:

~~~sql
INSERT INTO folders (id, tenant_id, name) VALUES
(10, 'tenant-a', 'Hồ sơ A'),
(20, 'tenant-b', 'Hồ sơ B');

INSERT INTO documents (
    id, tenant_id, folder_id, title, status,
    deleted, valid_from, valid_to
) VALUES
(101, 'tenant-a', 10, 'A - công khai', 'PUBLISHED',
 FALSE, TIMESTAMP '2026-01-01 00:00:00', NULL),
(102, 'tenant-a', 10, 'A - đã xóa', 'ARCHIVED',
 TRUE, TIMESTAMP '2026-01-01 00:00:00', NULL),
(103, 'tenant-a', 10, 'A - chưa hiệu lực', 'DRAFT',
 FALSE, TIMESTAMP '2027-01-01 00:00:00', NULL),
(201, 'tenant-b', 20, 'B - công khai', 'PUBLISHED',
 FALSE, TIMESTAMP '2026-01-01 00:00:00', NULL);
~~~

The SQL examples follow PostgreSQL. Additional foreign keys/indexes/constraints enforcing tenant boundaries properly can exist in a production schema; this schema is only meant to illustrate filters and **is not sufficient as a production multi-tenant security model**.

The hands-on exercises will answer: how does a Session for tenant-a see only tenant-a documents, how are deleted documents hidden, and how are documents valid at a specific point in time fetched?

## 4. Writing a Basic Entity with `@FilterDef` and `@Filter`

~~~java
package com.example.documents.domain;

import java.time.LocalDateTime;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.FetchType;
import jakarta.persistence.Table;

import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;

@Entity
@Table(name = "documents")
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class
    )
)
@Filter(
    name = "tenantScope",
    condition = "tenant_id = :tenantId"
)
public class Document {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "title", nullable = false)
    private String title;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "deleted", nullable = false)
    private boolean deleted;

    @Column(name = "valid_from", nullable = false)
    private LocalDateTime validFrom;

    @Column(name = "valid_to")
    private LocalDateTime validTo;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "folder_id")
    private Folder folder;

    protected Document() {
    }

    public Long getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getTitle() {
        return title;
    }

    public boolean isDeleted() {
        return deleted;
    }
}
~~~

`@FilterDef` and `@Filter` on the same class serve two different purposes. The name `tenantScope` must match exactly.

### SQL Predicates Belong to the SQL Layer, Not JPQL

In:

~~~java
condition = "tenant_id = :tenantId"
~~~

`tenant_id` is the **database column name**. Do not write `d.tenantId = :tenantId` using a JPQL alias/entity property; `@Filter.condition` is a **SQL predicate fragment**, which Hibernate later injects into the corresponding SQL.

The `:tenantId` parameter is the name defined in `@ParamDef`. Hibernate binds the value passed to `Filter.setParameter` instead of concatenating strings directly.

## 5. Placing `@FilterDef` in One Place and Reusing `@Filter` in Many Places

`@FilterDef` is a named definition within the persistence unit. There is no need to redeclare the same filter on every entity.

Example in `package-info.java`:

~~~java
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class
    )
)
package com.example.documents.domain;

import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;
~~~

Document:

~~~java
@Entity
@Filter(
    name = "tenantScope",
    condition = "tenant_id = :tenantId"
)
public class Document {
    // ...
}
~~~

Folder:

~~~java
@Entity
@Filter(
    name = "tenantScope",
    condition = "tenant_id = :tenantId"
)
public class Folder {
    // ...
}
~~~

Both entities are subject to the same filter when the Session enables `tenantScope`, using the same `tenantId` parameter.

Notes:

- `@FilterDef` targets **TYPE or PACKAGE** in Hibernate 6.x/7.x.
- A filter name must be unique within the persistence unit.
- Repeatable annotations can be used to declare multiple FilterDefs.
- Each entity/collection needs its corresponding `@Filter` if you want that mapping filtered.
- When a filter is enabled, different conditions on different mappings can share the **same parameter**.

Do not declare two `@FilterDef` definitions with the same name but different types/semantics across different modules; that creates a conflict during Hibernate bootstrap.

## 6. Enabling Filters Immediately at the Start of a Session

Native Hibernate:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        session.enableFilter("tenantScope")
               .setParameter("tenantId", "tenant-a")
               .validate();

        List<Document> documents =
            session.createSelectionQuery(
                "from Document d order by d.id",
                Document.class
            ).getResultList();

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

`validate()` on `org.hibernate.Filter` checks that parameter state has been provided appropriately to the extent Hibernate supports. In small examples the explicit call can be omitted because Hibernate also checks the filter when used, but calling it right after configuration is helpful for catching missing parameters early.

**Enable filters and set all parameters before any relevant read operations in the Session.** Hibernate documentation recommends setting parameters immediately after `enableFilter` and before using the Session.

### Illustrative SQL

HQL:

~~~hql
from Document d order by d.id
~~~

The SQL generated by Hibernate can have the equivalent semantics:

~~~sql
SELECT d.id, d.tenant_id, d.title, d.status,
       d.deleted, d.valid_from, d.valid_to
FROM documents d
WHERE d.tenant_id = ?
ORDER BY d.id;
~~~

The driver receives the bind value `tenant-a`.

The exact SQL depends on the dialect, query shape, and mapping. The key takeaway is that the predicate is added **because the filter is enabled**, not because HQL explicitly wrote a WHERE clause.

## 7. Each Session Has Its Own Filter State

Example:

~~~java
try (Session sessionA = sessionFactory.openSession();
     Session sessionB = sessionFactory.openSession()) {

    sessionA.enableFilter("tenantScope")
            .setParameter("tenantId", "tenant-a");

    sessionB.enableFilter("tenantScope")
            .setParameter("tenantId", "tenant-b");

    List<Document> a = sessionA.createSelectionQuery(
        "from Document", Document.class
    ).getResultList();

    List<Document> b = sessionB.createSelectionQuery(
        "from Document", Document.class
    ).getResultList();
}
~~~

These are two independent contexts. Parameters in Session A do **not** automatically transfer to Session B.

Filter state does not belong to the whole JVM, is not a static variable, and is not a mutable property on `SessionFactory`.

### What Happens with a New Session?

Unless the filter is defined with `autoEnabled=true`, a new Session **does not automatically inherit filters enabled in an older Session**.

Another request creating a new Session and forgetting to enable `tenantScope` can run queries without the tenant predicate. Therefore, production applications need a **controlled Session initialization path**, or an appropriate multi-tenancy/database-level security mechanism when tenant isolation is a security requirement.

## 8. Disabling Filters with `disableFilter`

After enabling:

~~~java
session.enableFilter("tenantScope")
       .setParameter("tenantId", "tenant-a");
~~~

you can disable it:

~~~java
session.disableFilter("tenantScope");
~~~

From that point on, future queries generated by Hibernate may no longer include the `tenantScope` condition (unless re-enabled). **However, this does not automatically remove managed entities already loaded** into the persistence context.

In code where a Session is reused across multiple independent operations, control the scope carefully:

~~~java
session.enableFilter("tenantScope")
       .setParameter("tenantId", "tenant-a");

try {
    // Only execute queries suitable for tenant-a.
} finally {
    session.disableFilter("tenantScope");
}
~~~

The `finally` pattern cleans up filter state in the Session. However, it **does not turn a long-lived Session into a safely tenant-isolated one** if the Session already holds entities/collections loaded under another filter. For multi-tenancy, it is normally best to use a dedicated Session/transaction per request context and avoid switching tenants mid-lifecycle of a persistence context.

## 9. Why Enabling a Filter Late Can Be Wrong

Suppose:

~~~java
Document document =
    session.find(Document.class, 201L);

session.enableFilter("tenantScope")
       .setParameter("tenantId", "tenant-a");
~~~

There are two problems:

1. Direct `find` by primary key **does not apply filters** by default unless configured with the corresponding `applyToLoadByKey`.
2. Entity 201 may already have been placed in the persistence context. Enabling the filter afterward **does not evict** the managed object already held there.

Similarly:

~~~java
Folder folder = session.find(Folder.class, 10L);
int countBefore = folder.getDocuments().size();

session.enableFilter("notDeleted");

int countAfter = folder.getDocuments().size();
~~~

If the `documents` collection has already been initialized, enabling a filter afterward **does not automatically reload a different collection**. It can still contain the elements loaded previously.

**Rule:** set filter state right at the beginning of the Session, before queries and before initializing collections. Do not toggle filters inside a long-lived Session and rely on that as a strict data boundary.

## 10. Adding a Toggleable Soft-Delete Filter

The Document entity has the column:

~~~sql
deleted BOOLEAN NOT NULL DEFAULT FALSE
~~~

Declaration:

~~~java
@FilterDef(name = "notDeleted")
@Filter(
    name = "notDeleted",
    condition = "deleted = false"
)
@Entity
public class Document {
    // ...
}
~~~

In a normal Session:

~~~java
session.enableFilter("notDeleted");

List<Document> visible = session.createSelectionQuery(
    "from Document d order by d.id",
    Document.class
).getResultList();
~~~

In an admin Session that needs to view deleted rows as well:

~~~java
// Do not enable notDeleted for this special flow
// after verifying administrative permissions.
List<Document> all = adminSession.createSelectionQuery(
    "from Document d order by d.id",
    Document.class
).getResultList();
~~~

The advantage is **toggleability**. The drawback is that forgetting to enable the filter in a Session can expose deleted rows or feed them into the wrong workflow.

### Filters Do Not Perform Soft-Delete DML

`@Filter(name="notDeleted")` only affects data reads when the filter applies. It **does not** turn:

~~~java
session.remove(document);
~~~

into:

~~~sql
UPDATE documents SET deleted = true WHERE id = ?;
~~~

If you want remove operations to become UPDATEs, you need a dedicated soft-delete mapping mechanism. Hibernate 6.4+ provides `@SoftDelete`, which is generally preferred when the entire domain has a fixed soft-delete rule.

**A filter can support flexible read views, but the filter itself does not define deletion behavior.**

## 11. How Do `@SoftDelete`, `@SQLRestriction`, and `@Filter` Differ?

| Mechanism | Dynamic per Session? | Accepts parameters? | Purpose |
| --- | --- | --- | --- |
| `@Filter` | Yes | Yes | Predicate that can be enabled/disabled per Session |
| `@FilterDef` | Declaration only; does not auto-apply to mappings | Declares param types | Defines a filter |
| `@SQLRestriction` | No | No | Static SQL predicate on a mapping |
| `@SoftDelete` (Hibernate 6.4+) | Mapping-level, not a toggle filter | Not in the `@Filter` model | Official soft-delete semantics |
| JPQL/HQL `where` | Per individual query | Yes | Condition for a single query |
| Database row-level security | By DB policy and connection/user context | By DB | Enforces access control at the database level |
| Hibernate multi-tenancy | By tenant selection/schema/connection | By configuration | Data partitioning at the persistence layer |

Example of `@SQLRestriction`:

~~~java
@Entity
@SQLRestriction("deleted = false")
public class Document {
    // ...
}
~~~

You cannot call `disableFilter` to bypass `@SQLRestriction` because it is not a named dynamic filter. The condition is static.

Example of Hibernate `@SoftDelete`:

~~~java
@Entity
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "deleted"
)
public class Document {
    // ...
}
~~~

This illustrates the concept with Hibernate 6.4+ `@SoftDelete`. If you have a boolean property `deleted` mapped concurrently as a writable field, you must check mapping rules to avoid duplicate column mappings/duplicate writes; the example is not suggesting overwriting the entire previous entity definition.

**Prefer `@SoftDelete`** for immutable and standardized soft-delete policies. `@Filter` fits cases requiring dynamic read states such as admins viewing deleted records or tenant/time-window conditions.

## 12. Multiple Filters Enabled Together: Combining Conditions

An entity with multiple `@FilterDef`/`@Filter` annotations:

~~~java
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class
    )
)
@FilterDef(name = "notDeleted")
@Entity
@Filter(
    name = "tenantScope",
    condition = "tenant_id = :tenantId"
)
@Filter(
    name = "notDeleted",
    condition = "deleted = false"
)
@Table(name = "documents")
public class Document {
    // ...
}
~~~

Enabling both:

~~~java
session.enableFilter("tenantScope")
       .setParameter("tenantId", "tenant-a");

session.enableFilter("notDeleted");
~~~

Logical SQL:

~~~sql
SELECT ...
FROM documents d
WHERE d.tenant_id = ?
  AND d.deleted = false;
~~~

Typically, active filter predicates applying to the same table/query are combined as **AND** conditions alongside predicates from HQL and other mappings.

If you want an **OR** between two business conditions, do not simply enable two filters and expect Hibernate to switch to OR. Express the OR explicitly inside **a single condition** or an appropriate query.

### Filters and Query WHERE Coexist

HQL:

~~~hql
select d
from Document d
where d.status = :status
order by d.id
~~~

When `tenantScope` and `notDeleted` are enabled, the logical SQL contains:

~~~sql
WHERE d.status = ?
  AND d.tenant_id = ?
  AND d.deleted = false
~~~

`:status` is a query parameter; `:tenantId` is a filter parameter. The two binding mechanisms are independent even though both use colon-prefixed named parameter syntax.

## 13. Using One Filter with a Boolean Parameter

One use case wants to return deleted documents **based on a view mode**:

~~~java
@FilterDef(
    name = "deletionView",
    parameters = @ParamDef(
        name = "includeDeleted",
        type = Boolean.class
    )
)
@Filter(
    name = "deletionView",
    condition = "(:includeDeleted = true OR deleted = false)"
)
@Entity
public class Document {
    // ...
}
~~~

Enabling with `false`:

~~~java
session.enableFilter("deletionView")
       .setParameter("includeDeleted", false);
~~~

Enabling with `true`:

~~~java
session.enableFilter("deletionView")
       .setParameter("includeDeleted", true);
~~~

When the parameter is false, the predicate keeps only `deleted=false` rows; when true, the predicate always evaluates to true.

**Portability note:** SQL boolean literals `true`/`false` inside a filter condition depend on the dialect and DB boolean column type. For databases storing flags as `CHAR(1)` or numeric values, you need compatible predicates/Java type mappings rather than copying PostgreSQL boolean SQL across all DBMSs.

In many applications, the two choices "enable `notDeleted`" or "do not enable" are easier to understand than a complex boolean filter. However, the non-enabled mode must be protected by authorization, never left to a raw request parameter.

## 14. Filtering by Effective Timestamp

Suppose each Document has:

~~~text
valid_from: effective start timestamp
valid_to:   effective end timestamp, nullable
~~~

Condition over a half-open interval:

\[
validFrom \leq at < validTo
\]

where `validTo = NULL` means no expiration date.

Declaration:

~~~java
@FilterDef(
    name = "validAt",
    parameters = @ParamDef(
        name = "at",
        type = LocalDateTime.class
    )
)
@Filter(
    name = "validAt",
    condition = """
        valid_from <= :at
        AND (valid_to IS NULL OR valid_to > :at)
        """
)
@Entity
public class Document {
    // ...
}
~~~

In Java annotation sources, text blocks are supported on compatible Java versions; if code style/build rules restrict annotation constant expressions or to avoid syntax differences, use string concatenation:

~~~java
@Filter(
    name = "validAt",
    condition = "valid_from <= :at " +
                "and (valid_to is null or valid_to > :at)"
)
~~~

Enabling:

~~~java
LocalDateTime asOf =
    LocalDateTime.of(2026, 11, 15, 9, 0);

session.enableFilter("validAt")
       .setParameter("at", asOf);
~~~

**A filter parameter can appear multiple times** in the condition. Values with the same name are bound by Hibernate according to the appropriate mapping.

### Why Use a Half-Open Interval?

For versioned data:

~~~text
Version 1: [09:00, 10:00)
Version 2: [10:00, 11:00)
~~~

At exactly 10:00, version 1 has expired and version 2 begins. A half-open interval avoids treating two versions as simultaneously valid at boundary timestamps.

**Time zone:** If the database uses `TIMESTAMP WITHOUT TIME ZONE`, time semantics must be standardized. For global or audit data, design time types and conversions consistently in UTC/offset; `LocalDateTime` here serves to illustrate the filter idea and does not automatically solve all timezone issues.

## 15. Defining a Default Condition with `defaultCondition`

`@FilterDef` can declare a shared predicate:

~~~java
@FilterDef(
    name = "notDeleted",
    defaultCondition = "deleted = false"
)
~~~

The entity only needs:

~~~java
@Entity
@Filter(name = "notDeleted")
public class Document {
    // ...
}
~~~

Another object that also has a `deleted` column:

~~~java
@Entity
@Filter(name = "notDeleted")
public class Folder {
    // ...
}
~~~

When the filter is enabled, both entities apply the default condition.

It can be overridden on a mapping with a different schema:

~~~java
@Entity
@Filter(
    name = "notDeleted",
    condition = "archived_flag = 'N'"
)
public class LegacyRecord {
    // ...
}
~~~

**`defaultCondition` does not automatically generate `@Filter` for every entity.** It only supplies the default condition for mappings that have attached the filter name.

If a module has multiple tables storing deletion state differently, reusing a filter name must be designed consistently. Do not let a default condition point to a non-existent column.

## 16. Using `setParameterList` with IN

An application may allow multiple document statuses:

~~~java
@FilterDef(
    name = "allowedStatuses",
    parameters = @ParamDef(
        name = "statuses",
        type = String.class
    )
)
@Filter(
    name = "allowedStatuses",
    condition = "status IN (:statuses)"
)
@Entity
public class Document {
    // ...
}
~~~

Enabling:

~~~java
session.enableFilter("allowedStatuses")
       .setParameterList(
           "statuses",
           List.of("PUBLISHED", "REVIEW")
       );
~~~

In Hibernate `org.hibernate.Filter`, `setParameterList` supports collections or arrays for IN-style predicates.

### Do Not Pass a List to `setParameter` Just Because Java Accepts Object

Incorrect intent:

~~~java
session.enableFilter("allowedStatuses")
       .setParameter(
           "statuses",
           List.of("PUBLISHED", "REVIEW")
       );
~~~

Use `setParameterList` to pass IN values per Hibernate's contract.

### What About an Empty List?

`IN ()` is not handled identically across all databases. Do not rely on a specific behavior for an empty parameter list without verifying Hibernate and the dialect.

If the list of accessible values is empty, the application should **fail closed**:

~~~java
if (allowedStatuses.isEmpty()) {
    return List.of();
}

session.enableFilter("allowedStatuses")
       .setParameterList(
           "statuses",
           allowedStatuses
       );
~~~

Or substitute an always-false query safely. Never disable the filter when the permission list is empty, as doing so can widen access to "all statuses".

## 17. Retrieving an Enabled Filter and Checking State

Hibernate Session provides:

~~~java
Filter filter = session.getEnabledFilter("tenantScope");
~~~

The result can be `null` if the filter has not been enabled.

Example:

~~~java
Filter active = session.getEnabledFilter("tenantScope");

if (active == null) {
    throw new IllegalStateException(
        "Tenant filter has not been enabled"
    );
}
~~~

Import `org.hibernate.Filter`, and do not confuse it with the annotation `org.hibernate.annotations.Filter`.

Distinguishing the two types:

~~~java
import org.hibernate.Filter;                 // Runtime Filter object
import org.hibernate.annotations.FilterDef;  // Annotation
~~~

When using both the `@Filter` annotation and the runtime `Filter` interface in the same file, use a fully-qualified type in one place to avoid import collisions:

~~~java
org.hibernate.Filter runtimeFilter =
    session.enableFilter("tenantScope");
~~~

`getEnabledFilter` helps inspect state, but the presence of the filter object **does not prove** every SQL path is filtered or that all managed entities belong to the right tenant.

## 18. `autoEnabled = true`: Auto-Enabling per Session

Since Hibernate 6.5, `@FilterDef` supports `autoEnabled`:

~~~java
@FilterDef(
    name = "notDeleted",
    autoEnabled = true,
    defaultCondition = "deleted = false"
)
@Entity
@Filter(name = "notDeleted")
public class Document {
    // ...
}
~~~

When a Session is created, the `notDeleted` filter is enabled automatically without needing:

~~~java
session.enableFilter("notDeleted");
~~~

However, `autoEnabled=true` does not turn the filter into a security constraint or DDL constraint. A Session can still disable the filter, and direct load by ID follows different rules by default unless `applyToLoadByKey` is enabled.

### Without Parameters

For a parameterless filter such as `deleted=false`, `autoEnabled` is relatively straightforward.

### With Parameters

For a tenant filter:

~~~java
@FilterDef(
    name = "tenantScope",
    autoEnabled = true,
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class,
        resolver = CurrentTenantSupplier.class
    )
)
~~~

Hibernate needs a mechanism to provide the `tenantId` value for each Session/current context. `@ParamDef.resolver` is how you define a `Supplier` for the parameter. Do not simply enable `autoEnabled` and leave the tenant parameter unprovided.

## 19. Resolver for Auto-Enabled Filters

A resolver can be implemented as:

~~~java
package com.example.documents.security;

import java.util.function.Supplier;

public final class CurrentTenantSupplier
        implements Supplier<String> {

    private final CurrentTenantContext tenantContext;

    public CurrentTenantSupplier(
            CurrentTenantContext tenantContext) {
        this.tenantContext = tenantContext;
    }

    @Override
    public String get() {
        String tenant = tenantContext.requiredTenantId();

        if (tenant == null || tenant.isBlank()) {
            throw new IllegalStateException(
                "Unable to determine current tenant"
            );
        }

        return tenant;
    }
}
~~~

`CurrentTenantContext` is an application-defined interface/component, not a Hibernate API.

`@ParamDef.resolver` requires a class implementing `Supplier`. According to Hibernate documentation, the resolver is integrated as a managed bean, so constructor injection only works if Hibernate has compatible bean container integration (for example, in a properly configured Spring application).

Declaration:

~~~java
@FilterDef(
    name = "tenantScope",
    autoEnabled = true,
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class,
        resolver = CurrentTenantSupplier.class
    )
)
@Filter(
    name = "tenantScope",
    condition = "tenant_id = :tenantId"
)
@Entity
public class Document {
    // ...
}
~~~

### Risks to Control

- If no tenant exists in context, **throw an error**—never return null and inadvertently widen access.
- The resolver must have proper scope management and dependency injection.
- Do not read the tenant ID from a non-thread-safe global mutable variable.
- If using `ThreadLocal`, clean it up after the request and ensure context propagation across async/executors.
- Never trust a client-supplied tenant ID without authentication and authorization.
- A Session that already holds entities before the tenant value changes will not automatically refilter managed state.
- An `autoEnabled` filter does not replace database RLS or multi-tenancy enforcement.

**`autoEnabled` is a convenience mechanism for filter state, not a place to solve the entire authentication/authorization system.**

## 20. `applyToLoadByKey`: An Important Filter Exception

By default, Hibernate dynamic filters apply to entity queries, but **do not necessarily apply to direct entity loading by primary key**.

Example:

~~~java
session.enableFilter("tenantScope")
       .setParameter("tenantId", "tenant-a");

Document doc = session.find(Document.class, 201L);
~~~

If the mapping only has:

~~~java
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class
    )
)
~~~

then `find` may still load tenant-b's Document 201 by ID. This is **intended behavior by design**, not a bug.

Hibernate 6.6/7.2 supports:

~~~java
@FilterDef(
    name = "tenantScope",
    applyToLoadByKey = true,
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class
    )
)
~~~

With this configuration, the filter can be applied to direct load operations by ID, including corresponding to-one association loading paths.

**However, this is an SPI option still marked `@Incubating` in the documentation of several versions.** When using it, verify the specific version and write integration tests.

## 21. `applyToLoadByKey=true` Can Affect To-One Associations

Suppose Order has an FK to Customer:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
~~~

Customer has a filter with `applyToLoadByKey=true`. When Hibernate needs to load Customer by FK and the filter excludes that row, an association expected to exist may not be satisfied.

Hibernate Javadocs describe that when a filter causes a to-one association to become nullified, it may throw `EntityFilterException`.

Why?

~~~text
orders.customer_id = 15      // FK exists
customers.id = 15            // row exists
customers.tenant_id = 'B'    // Session tenant A filter excludes row
~~~

If Hibernate silently turned the association into null, the entity state would no longer accurately reflect the foreign key/constraint.

Be especially careful when combining `@NotFound(action=IGNORE)` with a load-by-key filter. Hibernate documentation warns that doing so can turn the association into null and in some cases lead to unintended FK updates on flush.

**Do not enable `applyToLoadByKey` across all mappings without testing related associations and entity graphs.**

## 22. Filters Do Not Automatically Evict Managed Entities Already in L1 Cache

The Session's persistence context is the first-level (L1) cache:

~~~java
Document first = session.find(Document.class, 201L);

// An entity has already been loaded and managed.
session.enableFilter("tenantScope")
       .setParameter("tenantId", "tenant-a");

Document again = session.find(Document.class, 201L);
~~~

If entity 201 is still managed, Hibernate can return **the same existing object** without issuing SQL. A filter added to new SQL queries cannot retroactively remove an object from the Java persistence context.

Even with `applyToLoadByKey=true`, do not assume it will make a Session that already holds another tenant's entity safe after changing parameters.

Principles:

1. Determine the tenant/context before creating or using the Session.
2. Enable filters before any loads.
3. Do not switch tenants within the same persistence context.
4. Do not share a Session across threads/requests.
5. Do not use `session.clear()` as a generic security fix; it can also discard pending changes.
6. For strict isolation, enforce at the DB level or use an appropriate multi-tenancy design.

## 23. How Do Filters Apply to Collections?

Suppose a Folder has many Documents:

~~~java
@Entity
@Table(name = "folders")
public class Folder {

    @Id
    private Long id;

    @OneToMany(
        mappedBy = "folder",
        fetch = FetchType.LAZY
    )
    @Filter(
        name = "notDeleted",
        condition = "deleted = false"
    )
    private List<Document> documents = new ArrayList<>();

    public List<Document> getDocuments() {
        return documents;
    }
}
~~~

Assume `notDeleted` is already defined via `@FilterDef` in package/class metadata. When the Session enables `notDeleted`:

~~~java
session.enableFilter("notDeleted");

Folder folder = session.find(Folder.class, 10L);

List<Document> visible = folder.getDocuments();
visible.size(); // Lazy collection can now be initialized.
~~~

The collection load SQL can include:

~~~sql
SELECT d.*
FROM documents d
WHERE d.folder_id = ?
  AND d.deleted = false;
~~~

**An annotation on a collection role does not mean all other root entity queries are automatically filtered.** If both are needed, attach `@Filter` on the Document entity **and** on the appropriate collection mapping.

### What About an Already-Initialized Collection?

If `folder.getDocuments()` was already loaded while the filter was off, enabling the filter afterward **does not automatically trim elements from the existing Java List/Set**. You must design a consistent Session/collection lifecycle.

## 24. Distinguishing Entity Filters from Join-Table Filters

With ManyToMany:

~~~sql
CREATE TABLE tags (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE document_tags (
    document_id BIGINT NOT NULL,
    tag_id BIGINT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (document_id, tag_id)
);
~~~

`Tag` is an entity; `document_tags` is the join table.

If you want to filter **the status of rows in the join table**, use `@FilterJoinTable`:

~~~java
@FilterDef(name = "activeDocumentTagLinks")
@Entity
public class Document {

    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "document_tags",
        joinColumns = @JoinColumn(name = "document_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id")
    )
    @FilterJoinTable(
        name = "activeDocumentTagLinks",
        condition = "active = true"
    )
    private Set<Tag> tags = new HashSet<>();
}
~~~

Enabling:

~~~java
session.enableFilter("activeDocumentTagLinks");
~~~

When loading `document.getTags()`, the filter targets **the `active` column of the join table**, not a `Tag` property.

Meanwhile, a `@Filter` attached to `Tag` or a collection with a condition referencing target table columns has a different meaning.

### Comparison Table

| Annotation | Target of predicate |
| --- | --- |
| `@Filter` on entity | Table/rows of the entity |
| `@Filter` on collection | Elements/collection rows per mapping |
| `@FilterJoinTable` on association | Association join table |
| `@SQLJoinTableRestriction` | Static predicate on join table |
| `@SQLRestriction` | Static predicate on entity/collection table |

Do not put `active = true` on `Tag` if the `active` column actually lives in `document_tags`.

## 25. Filter Conditions Are SQL Fragments and the Alias Problem

Normally, Hibernate automatically inserts table aliases into SQL fragments:

~~~java
@Filter(
    name = "notDeleted",
    condition = "deleted = false"
)
~~~

In complex queries, column names can become ambiguous or the alias deducer might mistake a token in a SQL expression for a column name.

Example requiring explicit alias control:

~~~java
@Filter(
    name = "tenantScope",
    condition = "{alias}.tenant_id = :tenantId",
    deduceAliasInjectionPoints = false
)
~~~

When `deduceAliasInjectionPoints=false`, Hibernate only injects the alias at the explicitly specified `{alias}` placeholder.

This reduces ambiguity when a SQL fragment contains:

- SQL function names.
- Keywords resembling column names.
- Columns with special names.
- Subqueries.
- Multiple tables and complex joins.
- SQL fragments intentionally requiring an alias.

### Specifying Aliases per Table

Hibernate provides `@SqlFragmentAlias` to map a placeholder to a table:

~~~java
@Filter(
    name = "tenantScope",
    condition = "{doc}.tenant_id = :tenantId",
    deduceAliasInjectionPoints = false,
    aliases = @SqlFragmentAlias(
        alias = "doc",
        table = "documents"
    )
)
~~~

This example imports `org.hibernate.annotations.SqlFragmentAlias`. The `{doc}` placeholder is linked to the alias of the `documents` table in the Hibernate-generated SQL according to mapping metadata/dialect.

**Do not hard-code a SQL alias guessed from HQL** like `d.tenant_id` if Hibernate may generate another alias; use the alias injection mechanism designed for `@Filter`.

## 26. A Condition Is Not a Full SQL SELECT Statement

`@Filter.condition` takes the form of a predicate:

~~~java
condition = "tenant_id = :tenantId"
~~~

Do not write:

~~~java
condition = "SELECT * FROM documents WHERE tenant_id = :tenantId"
~~~

because Hibernate injects the condition into the existing SQL. This is not a standalone native query.

A filter condition may contain dialect-compatible SQL expressions or subqueries, but must not arbitrarily add JOIN clauses as if writing an entire FROM tree. If complex join logic is required, consider a subquery/EXISTS with the proper alias, or an explicit query in the repository.

Conceptual subquery example:

~~~java
@Filter(
    name = "allowedDocument",
    deduceAliasInjectionPoints = false,
    condition = """
        exists (
            select 1
            from document_acl a
            where a.document_id = {alias}.id
              and a.user_id = :userId
        )
        """
)
~~~

`FilterDef` needs a `userId` parameter and the SQL must be verified on the actual database/dialect. If ACL is a security invariant, relying solely on a Hibernate filter **is not enough** because there are still access paths that bypass filters.

## 27. Filters and SQL Injection

Filter parameters are bound by Hibernate via:

~~~java
session.enableFilter("tenantScope")
       .setParameter("tenantId", userTenantId);
~~~

That is safer than concatenating values into a SQL fragment yourself.

Do not do this:

~~~java
String dynamicCondition =
    "tenant_id = '" + userTenantId + "'";
~~~

`@Filter.condition` is fixed annotation metadata and must never be turned into a dynamic SQL string constructed from untrusted input.

If an application constructs dynamic column/table/order-by names, bind parameters do not protect identifiers; you must use an allowlist or fixed query design.

Especially in multi-tenant setups, **the tenant ID must come from the authenticated authorization context**—do not trust a client-sent header without verifying tenant permissions.

## 28. Filters and Multi-Tenancy: Risk of Data Leakage

A filter named `tenantScope` is convenient, but must not be treated as the sole security layer for tenant separation.

Paths that can behave unexpectedly:

- A Session forgets to call `enableFilter`.
- `EntityManager.find` by ID does not apply filters by default.
- An entity is already in L1 before the filter is enabled.
- Native SQL/JDBC does not automatically inherit filters.
- A bulk HQL/native mutation has different semantics from entity SELECTs.
- A collection lacks `@Filter`.
- A background job opens a separate Session.
- ThreadLocal tenant context bugs in async requests.
- Application-level DTO caches missing the tenant key.
- A service returns entity references without service-layer authorization.

For strict tenant isolation requirements, evaluate:

1. Database-per-tenant/schema-per-tenant or a row discriminator by design.
2. Hibernate multi-tenancy support where appropriate.
3. Database row-level security (RLS) if the database supports it and all SQL must be enforced.
4. ID design and composite foreign keys ensuring no cross-tenant links.
5. Service/API-level authorization.
6. Integration tests for **all** read/write paths.
7. Never sharing a persistence context across tenants.

A filter can be **a supporting layer** but does not replace a database authorization boundary.

## 29. Security Bug Example with Direct Find

Suppose an endpoint receives a document ID from the URL:

~~~text
GET /documents/201
~~~

Implementation:

~~~java
session.enableFilter("tenantScope")
       .setParameter("tenantId", "tenant-a");

Document document = session.find(Document.class, 201L);
~~~

If the filter does not have `applyToLoadByKey=true`, lookup by ID can load tenant-b's document. If the service then returns the response without checking permissions, data is leaked.

An explicit query-level safeguard:

~~~java
Document document = session.createSelectionQuery(
    """
    select d
    from Document d
    where d.id = :id
      and d.tenantId = :tenantId
    """,
    Document.class
)
.setParameter("id", 201L)
.setParameter("tenantId", authenticatedTenantId)
.uniqueResult();
~~~

The query expresses the tenant condition directly in HQL, though it still needs authorization/business logic, proper filter state, and verification of associations loaded via other paths.

If the domain must enforce every SQL access to tenant data, database-level policies or a stronger multi-tenancy architecture should be considered.

## 30. Filters and Soft Delete Can Interact with Associations

Suppose Order has an association:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "document_id", nullable = false)
private Document document;
~~~

If `Document` is filtered to hide deleted rows:

- Document queries may omit deleted rows.
- Direct loading by ID may bypass the filter if `applyToLoadByKey` is not enabled.
- If `applyToLoadByKey` is enabled and the target is excluded by the filter, Hibernate may throw `EntityFilterException` on the to-one association rather than assuming the FK does not exist.
- If users need to view historical Orders still referencing deleted Documents, fetch and soft-delete semantics must be designed carefully.

This is the difference between:

**Hiding Documents from search lists** and **forbidding any association from referencing a deleted Document**.

Those two rules are not always the same. Do not turn on a global filter without reviewing history, reporting, audit, and foreign key use cases.

## 31. Impact on L1 Cache and Collection State

L1 cache (persistence context) holds managed entities. When querying:

~~~java
session.enableFilter("tenantScope")
       .setParameter("tenantId", "tenant-a");

List<Document> docs = session.createSelectionQuery(
    "from Document", Document.class
).getResultList();
~~~

Hibernate can use the SQL predicate to select rows. However, if a Document is already managed in the Session with stale state, the Hibernate identity map may keep/reuse that instance.

For collections:

~~~java
Folder folder = session.find(Folder.class, 10L);
folder.getDocuments().size(); // Collection initialized.

session.enableFilter("notDeleted");
~~~

The collection is not automatically refiltered in memory.

Therefore, **filter state should remain stable throughout a Session**. Treat a Session as a unit of work with a fixed tenant/visibility context.

## 32. Second-Level Cache and Filtered Collections

The Hibernate User Guide 6.6/7.2 highlights an important limitation:

**You cannot combine a collection `@Filter` with collection `@Cache` in the normal way.**

Why?

~~~text
Session A:
  filter notDeleted = enabled
  Folder.documents -> [Document 101]

If the collection cache stored only a subset:
  collection cache ownerId=10 -> [101]

Session B:
  filter notDeleted = disabled
  Folder.documents needs [101, 102, 103]

But the cached collection only contains [101] -> wrong!
~~~

The L2 collection cache normally stores membership of the **entire collection** by owner, not subsets for every combination of filter parameters.

Thus, Hibernate restricts using the collection cache with filtered collections to prevent a cached subset from being misused in another Session.

### Entity L2 Cache Can Be Misleading

The entity cache stores state by ID; it does not automatically encode every active filter condition or tenant visibility. An entity loaded via an ID path can hit the cache regardless of filter state if the direct lookup behavior does not apply filters.

**Do not turn on caching and treat a cache hit as proof of row-level authorization.** Caching and filtering solve different problems and must be verified explicitly.

## 33. Query Cache and Filter Parameters

The query cache stores query results keyed by metadata and relevant query inputs, whereas entity/collection L2 caches store data by entity/owner identity.

A query:

~~~java
session.enableFilter("tenantScope")
       .setParameter("tenantId", "tenant-a");

List<Document> docs = session.createSelectionQuery(
    "from Document order by id",
    Document.class
)
.setCacheable(true)
.getResultList();
~~~

should only be cached when the Hibernate query cache is enabled/configured and there is a performance reason. Hibernate has mechanisms to distinguish query results by inputs/filters, but this must not be treated as a multi-tenant security solution.

Points to remember:

- Query cache does not turn on automatically just because a filter is active.
- Dynamic filter parameters multiply query cache keys and reduce reuse across tenants/time windows.
- Cache invalidation on data changes remains critical.
- L1 and entity L2 caches have different lifecycles.
- Native SQL or external DB writers can leave cached results stale if integration does not handle invalidation.
- Correctness of access control must not depend on query cache keys.

If there are thousands of tenants and many filter combinations, caching per combination can cause memory churn with little benefit.

## 34. Are Native SQL/JDBC Affected by Filters?

Not by default.

Example:

~~~java
List<Object[]> rows = session.createNativeQuery(
    "select id, tenant_id, title from documents",
    Object[].class
).getResultList();
~~~

Raw native SQL is not automatically transformed by Hibernate into:

~~~sql
SELECT ...
FROM documents
WHERE tenant_id = :tenantId;
~~~

just because the Session enabled `tenantScope`. Native SQL supplied by the application must enforce its own predicates and authorization.

Direct JDBC:

~~~java
session.doWork(connection -> {
    // PreparedStatement created directly from connection.
});
~~~

also does not automatically apply `@Filter` to the SQL you write.

SQL paths outside Hibernate further reinforce the rule: **dynamic filters do not replace database row-level security**.

## 35. Bulk HQL UPDATE/DELETE and Filters

Bulk HQL operations differ from querying entities and modifying managed state:

~~~java
int changed = session.createMutationQuery(
    "update Document d set d.status = :newStatus"
)
.setParameter("newStatus", "ARCHIVED")
.executeUpdate();
~~~

Do not assume an enabled `@Filter` will be applied **identically** to every entity SELECT and every bulk UPDATE/DELETE across all versions/dialects. Bulk operations go through a separate mutation path, bypass entity-by-entity lifecycle/dirty checking, and have distinct persistence context/cache implications.

For tenant-sensitive mutations, a safe and reviewable approach is:

~~~java
int changed = session.createMutationQuery(
    """
    update Document d
    set d.status = :newStatus
    where d.tenantId = :tenantId
      and d.deleted = false
    """
)
.setParameter("newStatus", "ARCHIVED")
.setParameter("tenantId", authenticatedTenantId)
.executeUpdate();
~~~

And business authorization must still be enforced. If the database must enforce every mutation, use database constraints/RLS or appropriate tenancy isolation.

Do not treat the fact that `@Filter` affects bulk HQL in a specific version as a universal guarantee for all DML in the system.

## 36. Dynamic Filters Do Not Automatically Change How DELETE Works

Filters select rows for read operations along supported paths, but they are not a DML policy.

If the application calls:

~~~java
session.remove(document);
~~~

Hibernate can physically DELETE the row per the entity mapping, unless `@SoftDelete` or another mechanism is configured.

If you only enable:

~~~java
session.enableFilter("notDeleted");
~~~

then remove operations **do not automatically become** `UPDATE deleted=true`.

Soft delete must be designed with all components in place:

- Writing the soft-delete flag within the proper transaction.
- Hiding data on desired read paths.
- Handling associations, orphan removal, and cascades.
- Ensuring business key uniqueness alongside soft-deleted rows (partial unique indexes where appropriate).
- Deciding whether restoration is allowed.
- Handling cache invalidation and auditing.
- Evaluating the official soft-delete semantics of Hibernate 6.4+.

Do not treat `@Filter` as an entire soft-delete strategy.

## 37. Combining `autoEnabled` with Administrative Permissions

Example of auto-enabled `notDeleted`:

~~~java
@FilterDef(
    name = "notDeleted",
    autoEnabled = true,
    defaultCondition = "deleted = false"
)
~~~

For an authorized administrative flow:

~~~java
if (!authorization.canViewDeletedDocuments()) {
    throw new AccessDeniedException(
        "Not permitted to access deleted documents"
    );
}

session.disableFilter("notDeleted");

List<Document> all = session.createSelectionQuery(
    "from Document", Document.class
).getResultList();
~~~

This is a conceptual example; `authorization`/`AccessDeniedException` belong to the corresponding application/framework.

**Authorization must be checked before disabling the filter.** Do not take an `includeDeleted` boolean from a request as sufficient proof that the user is allowed to view that data.

Even with admin rights, use a separate Session/transaction when switching visibility scopes to avoid reusing collection/entity state already loaded under different conditions.

## 38. Spring `@Transactional` and `EntityManager.unwrap`

In a Spring Data JPA application using Hibernate:

~~~java
@Service
public class DocumentSearchService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public List<DocumentSummary> listCurrentTenantDocuments(
            String authenticatedTenantId) {

        Session session =
            entityManager.unwrap(Session.class);

        session.enableFilter("tenantScope")
               .setParameter(
                   "tenantId",
                   authenticatedTenantId
               );

        session.enableFilter("notDeleted");

        return entityManager.createQuery(
            """
            select new com.example.documents.dto.DocumentSummary(
                d.id, d.title
            )
            from Document d
            order by d.id
            """,
            DocumentSummary.class
        ).getResultList();
    }
}
~~~

Assume `DocumentSummary` has the matching constructor, Hibernate is the JPA provider, and Spring/JPA imports are properly configured.

Points to remember:

- `@Transactional` defines the transaction boundary in Spring.
- `entityManager.unwrap(Session.class)` retrieves the current Hibernate Session.
- Filter state applies to the Session used by the EntityManager.
- DTO projections avoid holding unnecessary managed entities.
- Do not open a separate Session in a repository if it needs to inherit the transaction's filter state.
- Do not call `session.close()` on a Spring-managed Session.

### Should `finally` Be Used to Disable?

In a properly managed transaction-scoped EntityManager/Session, the Session ends with the transaction/request scope. If code reuses Sessions across longer lifecycles or uses Open Session in View, pay close attention to filter state, visibility, and cleanup.

A safer practice is defining a **clear policy at the entry point**: a fresh Session gets the tenant filter before queries, transaction scopes are short, and tenants are never switched within the same context. Disabling at the end of a method does not fix L1 state loaded under the wrong scope.

## 39. Open Session in View and Filter State

In a web application with Open Session in View enabled, the EntityManager/Session can remain open through controller/view rendering after the service transaction ends.

Risks:

- A service enables a filter, and the view lazy-loads associations afterward.
- One code path fails to enable filters the way another service did.
- The Session retains more managed objects than expected.
- Filters get enabled/disabled between request rendering and service logic.
- Sensitive data gets serialized when associations auto-initialize in the JSON layer.

For important multi-tenant/visibility data, consider disabling OSIV and returning fully constructed DTOs inside the service transaction, or designing a controlled Session context initializer.

Do not rely on a filter enabled inside service A to guarantee every subsequent lazy load in the view layer is safe.

## 40. Do Not Share a `Session` Across Threads

Hibernate `Session` is not thread-safe. Wrong example:

~~~java
static Session sharedSession;
~~~

and then for each request:

~~~java
sharedSession.enableFilter("tenantScope")
             .setParameter("tenantId", requestTenant);
~~~

In a concurrent system, request A can set `tenant-a` while request B sets `tenant-b` on the **same Session**, causing queries to receive the wrong parameter or persistence context state to mix.

Solutions:

- An appropriate Session/persistence context per unit of work/request.
- Never use a static global Session.
- Do not pass a Session arbitrarily to another asynchronous thread.
- Do not mutate filter parameters while multiple threads use a Session.
- Tenant context must be propagated and cleaned up properly.

When using Spring, let the transaction manager control EntityManager scope and never hold a real EntityManager/Session as singleton mutable request state.

## 41. Testing with Two Tenants and Three Access Paths

An integration test needs to distinguish:

1. HQL/JPQL entity query.
2. Direct `find` by ID.
3. Collection initialization.

Pseudo-test:

~~~java
try (Session session = sessionFactory.openSession()) {
    session.enableFilter("tenantScope")
           .setParameter("tenantId", "tenant-a");

    List<Document> result =
        session.createSelectionQuery(
            "from Document d order by d.id",
            Document.class
        ).getResultList();

    // Expect no tenant-b Documents.
}
~~~

Direct find:

~~~java
try (Session session = sessionFactory.openSession()) {
    session.enableFilter("tenantScope")
           .setParameter("tenantId", "tenant-a");

    Document byId = session.find(Document.class, 201L);

    // Assert expectation based on applyToLoadByKey configuration.
}
~~~

Collection:

~~~java
try (Session session = sessionFactory.openSession()) {
    session.enableFilter("notDeleted");

    Folder folder = session.find(Folder.class, 10L);

    // Check folder.getDocuments() when the collection has @Filter.
}
~~~

Those are three distinct cases. Testing only that `from Document` has a tenant predicate does not prove all access paths are safe.

## 42. Boundary Conditions to Test

For the time-based filter:

~~~text
valid_from <= at
AND (valid_to IS NULL OR valid_to > at)
~~~

Test cases:

| Scenario | Expectation |
| --- | --- |
| `at` before `valid_from` | Not visible |
| `at == valid_from` | Visible |
| `at` inside interval | Visible |
| `at == valid_to` | Not visible |
| `valid_to IS NULL` and `at` after `valid_from` | Visible |
| `valid_to <= valid_from` | Invalid data; requires constraint/validation |

For the tenant filter:

| Scenario | Expectation |
| --- | --- |
| Tenant A queries A | Sees rows matching other filters |
| Tenant A queries B | Not visible on query paths applying the filter |
| Missing tenant context | Fail closed |
| Empty tenant ID assigned | Validation/authorization error |
| Direct load of B's ID | Verify `applyToLoadByKey` behavior |
| Native SQL without tenant WHERE | Must be blocked by a separate policy |
| Switching tenant mid-Session | Disallowed in service design |

These are scenarios for designing integration tests during verification, not executable commands inside this Markdown document.

## 43. Debugging Hibernate Filter SQL

During development you can enable SQL logging:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Exact loggers and bind-value output vary by Hibernate/Spring version. Do not log sensitive bind values in production unless authorized.

When inspecting a filter:

1. Verify the Session actually enabled the filter.
2. Verify the parameter has the expected value.
3. Inspect SQL WHERE/ON clauses for the predicate.
4. Check which table/alias the condition was injected into.
5. Distinguish between direct find, lazy association, collection, or entity query.
6. Verify the mapping has `@Filter` with the exact matching name.
7. Check whether L1 already held the object or the collection was previously initialized.
8. Check for native SQL/bulk mutation bypasses.
9. Check dialect and data types.
10. If the query is slow, inspect indexes and execution plans.

**Do not conclude a filter is broken just because a managed entity in L1 does not disappear.** It is not designed to evict managed Java objects when parameters change.

## 44. Performance of Dynamic Filters

Adding a filter means adding predicates to SQL, which can alter the query plan.

Example:

~~~sql
WHERE tenant_id = ?
  AND deleted = false
ORDER BY id
LIMIT 20;
~~~

A helpful index could be:

~~~sql
CREATE INDEX idx_documents_tenant_visible_id
ON documents(tenant_id, deleted, id);
~~~

Index suitability depends on data distribution, selectivity, other sort/filter columns, and the actual query plan.

Trade-offs:

- Adding conditions can increase selectivity and reduce rows scanned.
- Without a fitting index, the DB may scan more data.
- Multiple filters plus complex ORs/subqueries can hinder index usage by the optimizer.
- Per-tenant/time-window variations can make cached query results less reusable.
- Collection filters can trigger extra SQL on lazy initialization and do not solve N+1 queries by themselves.
- Predicates wrapping columns in functions can prevent index usage unless a functional index exists.
- A query returning few rows may still scan/sort large volumes of data.

Measure with `EXPLAIN`/`EXPLAIN ANALYZE` and workload metrics rather than adding or removing filters by guesswork.

## 45. Should Filters Be Used for Every Access Requirement?

Not necessarily.

### Good Fit

- Tenant visibility across several read use cases with clear scope.
- Dynamic soft-delete views with controlled administrative rules.
- Queries by as-of date/effective period.
- Filtering collection elements by dynamic conditions.
- Codebases with many queries sharing a standardized predicate.
- Selecting region/status based on Session request context.

### Poor Fit as the Sole Mechanism

- Strict tenant isolation security across diverse SQL paths.
- Complex row/user-specific ACL authorization.
- Soft-delete policies needing DELETE semantics as well.
- Checking business invariants before writes.
- One-off reporting queries where an explicit WHERE is clearer.
- Native SQL/JDBC pipelines where Hibernate filters do not auto-apply.
- Conditions that must be enforced at the database regardless of ORM provider.

Repeating a predicate in a few simple queries can be easier to understand than a filter hidden inside mappings, especially when the team needs exact control over query behavior.

## 46. Common Pitfalls

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Query still returns all tenants | Filter not enabled | Enable at start of Session |
| Filter enabled but has no effect | Entity/collection missing `@Filter` | Check mapping and name |
| Hibernate reports unknown filter | No matching `@FilterDef` name | Declare the definition |
| Filter parameter not set | Missing `setParameter` | Set right after enabling and validate |
| Filter IN list error | Used `setParameter` instead of `setParameterList` | Use list binding |
| Empty list produces unwanted SQL | Empty list case unhandled | Fail closed |
| `find(id)` still returns excluded row | Default does not apply filter to load-by-key | Check `applyToLoadByKey` and authorization |
| To-one load throws EntityFilterException | `applyToLoadByKey` excludes FK target | Design association visibility |
| Session loaded row before enabling | L1 holds the entity | Enable filter early; keep Session scope short |
| Collection unchanged after enabling | Collection already initialized | Avoid toggling mid-Session |
| Predicate missing in native SQL | Native query bypasses filters | Add SQL guard/DB RLS |
| Bulk update affects unexpected rows | No explicit mutation predicate | Write explicit tenant WHERE |
| AutoEnabled filter missing tenant | Wrong resolver/bean context | Fail closed; configure resolver |
| Bean resolver cannot be injected | Missing BeanContainer integration | Configure managed beans |
| Filter condition causes SQL grammar error | Wrong column/alias/function | Check SQL fragment and alias injection |
| ParamDef type incompatible with column | Wrong Java/SQL type mapping | Use correct type mapping |
| Query slow after enabling filter | Missing suitable index/plan | EXPLAIN and index |
| Soft delete enabled but remove still DELETEs | Filter only adjusts reads | Use `@SoftDelete` or another DML policy |
| Collection cache conflict | Filtered collection incompatible with `@Cache` | Remove collection cache or redesign |
| Cross-tenant user sees cached/service data | Missing Session/L1/cache scope isolation | Audit all access paths |
| ThreadLocal tenant persists after request | Context not cleaned up | Safely clear request context |
| Hibernate 5 code fails to compile on 6/7 | `@ParamDef.type` API changed | Use `type=String.class` for newer versions |

## 47. Filter Selection Flowchart

~~~mermaid
flowchart TD
    A["Need a data filtering condition"] --> B{"Is the condition fixed on the mapping?"}
    B -- "Yes" --> C{"Is it a soft-delete policy?"}
    C -- "Yes" --> D["@SoftDelete if suitable"]
    C -- "No" --> E["@SQLRestriction"]
    B -- "No" --> F{"Changes per request/Session?"}
    F -- "No" --> G["Query/repository WHERE clause"]
    F -- "Yes" --> H{"Many queries share the same predicate?"}
    H -- "No" --> G
    H -- "Yes" --> I["@FilterDef + @Filter"]
    I --> J["enableFilter + setParameter at start of Session"]
    J --> K{"Access-by-ID or collections involved?"}
    K -- "Yes" --> L["Check applyToLoadByKey, collection mapping, L1"]
    K -- "No" --> M["Inspect generated SQL"]
    L --> M
    M --> N{"Is it a security boundary?"}
    N -- "Yes" --> O["DB RLS/multi-tenancy + authorization + tests"]
    N -- "No" --> P["Check performance and caching"]
~~~

## 48. Practice Exercises

**Exercise 1 — Roles of `@FilterDef` and `@Filter`.** If an entity only has `@FilterDef` without `@Filter`, does the condition automatically apply to the entity?

**Answer:** No. `@FilterDef` defines the filter; the entity/collection must attach it with the appropriate `@Filter`.

**Exercise 2 — Disabled filter.** An entity has `@Filter`, but the Session never calls `enableFilter`. Is the query filtered?

**Answer:** Normally no, unless the definition has `autoEnabled=true`.

**Exercise 3 — Tenant parameter.** Which API is used?

~~~java
session.enableFilter("tenantScope")
       .setParameter("tenantId", tenantId);
~~~

**Answer:** `Session.enableFilter` and runtime `org.hibernate.Filter.setParameter`. The value is bound via Hibernate.

**Exercise 4 — Two Sessions with different tenants.** Does setting `tenant-a` on Session A automatically affect Session B?

**Answer:** No. Filter state is scoped to each individual Session.

**Exercise 5 — Parameterless filter.** Does `notDeleted` require calling `setParameter`?

**Answer:** No, if the filter condition has no parameters and the definition declares no parameters to bind.

**Exercise 6 — Multiple filters.** Does enabling `tenantScope` and `notDeleted` default to OR semantics?

**Answer:** No. Predicates on the same query/mapping normally combine with AND.

**Exercise 7 — `setParameterList`.** Why does `status in (:statuses)` require this API?

**Answer:** To bind a list of values into an IN-style predicate according to Hibernate's contract.

**Exercise 8 — Direct find.** Why can `find(Document.class, id)` bypass a filter?

**Answer:** Direct loading by primary key does not apply dynamic filters by default, unless `applyToLoadByKey=true` is configured on `@FilterDef` in a supported version.

**Exercise 9 — L1 cache.** Does enabling a tenant filter after loading an entity remove the entity from the Session?

**Answer:** No. The persistence context can still hold the managed instance.

**Exercise 10 — To-one association.** When `applyToLoadByKey` filters out an FK target, what can happen?

**Answer:** Hibernate may throw `EntityFilterException`; association visibility must be designed explicitly.

**Exercise 11 — Collections.** What does adding `@Filter` on `Folder.documents` mean?

**Answer:** Collection loading can apply the predicate to elements when the filter is enabled and the collection has not been initialized yet.

**Exercise 12 — Join table.** The `active` column is in `document_tags`; which annotation should be placed?

**Answer:** `@FilterJoinTable` on the ManyToMany association.

**Exercise 13 — Dynamic soft delete.** With only `@Filter(notDeleted)`, does `session.remove` automatically update the deleted flag?

**Answer:** No. You need a soft-delete DML mapping such as `@SoftDelete` or a dedicated write mechanism.

**Exercise 14 — AutoEnabled with parameters.** Which mechanism supplies `tenantId`?

**Answer:** `@ParamDef.resolver` with a managed `Supplier`, or setting the parameter through the appropriate API. It must fail closed if tenant context is missing.

**Exercise 15 — Native SQL.** Does `select * from documents` automatically get a tenant predicate if the Session enables `tenantScope`?

**Answer:** Not by default. Native SQL/JDBC needs its own guards or database policies.

**Exercise 16 — Collection cache.** Why can `@Filter` and collection `@Cache` not be combined arbitrarily?

**Answer:** Cached membership containing only a subset from one Session could be wrongly reused in another Session with different filter parameters.

**Exercise 17 — Late filter enabling.** `Folder.documents` is already initialized before enabling `notDeleted`; does the Java collection automatically trim elements?

**Answer:** No. Filters affect subsequent operations that need to load data, not retroactively alter existing collection state.

**Exercise 18 — SQL fragment.** Why is `d.tenantId = :tenantId` not reliable condition syntax?

**Answer:** Filter conditions are SQL using database column names, not HQL using entity property names.

**Exercise 19 — Security.** Is `@Filter` alone sufficient for multi-tenant isolation?

**Answer:** No. There are bypass paths and Session/cache states; appropriate authorization, multi-tenancy, or RLS is required.

**Exercise 20 — Indexes.** Tenant/deleted filters work, but queries are slow; what should be checked first?

**Answer:** Inspect the execution plan, indexes, and row selectivity; do not drop the filter just to make the query faster.

## 49. Pre-Deployment Checklist

- `@FilterDef` name is unique and matches `@Filter.name`.
- Each mapping needing filtering has the appropriate `@Filter` or `@FilterJoinTable`.
- Conditions use **SQL column names**, not entity field names by mistake.
- `ParamDef` has the correct Java type and SQL mapping.
- Parameter values are bound via `setParameter`/`setParameterList`.
- Filters are enabled at the very start of the Session, before any queries/collection loads.
- Sessions are never shared across threads or tenants.
- Tenants/filters are not switched mid-persistence context after loading data.
- Decisions on using `autoEnabled` and resolvers are explicitly made.
- Resolvers fail closed when tenant/current context is missing.
- `applyToLoadByKey` behavior is verified for direct finds and to-one associations.
- Never assume native SQL or bulk mutations automatically honor filters.
- Never treat filters as a soft-delete write policy.
- Do not improperly combine filtered collections with second-level collection caching.
- Never let administrators disable filters solely based on an unauthorized client flag.
- If using a tenant filter as a security layer, enforce DB/authorization checks alongside it.
- Verify generated SQL and query plans on the actual DB/dialect.
- Test tenant A/B, deleted/visible, temporal boundaries, collections, find, and native access.
- Evaluate impacts on query cache, L1 state, and Hibernate mapping versions.
- Consider Hibernate 6.4+ `@SoftDelete` and `@SQLRestriction` when dynamic filters are unnecessary.

## 50. Summary

**`@FilterDef`, `@Filter`, and `Session.enableFilter` let you declare a SQL condition on a mapping while deciding activation and parameter values per running Session.** This is a powerful Hibernate capability when the same entity or collection needs different views by tenant, status, or effective time.

Key points to remember:

1. **`@FilterDef` defines**, `@Filter` attaches to an entity/collection, and **`enableFilter` activates** within the Session.
2. Use `@ParamDef(type=SomeClass.class)` and `setParameter` or `setParameterList` to bind parameters.
3. Filters are disabled by default; `autoEnabled=true` can auto-enable them if supported by the Hibernate version.
4. Parameterized auto-enabled filters can use `@ParamDef.resolver` via a managed `Supplier`.
5. Multiple filters normally combine with AND; OR semantics must be written explicitly inside a predicate.
6. Filter conditions are **SQL fragments**; alias injection can be controlled with `{alias}` and `deduceAliasInjectionPoints=false`.
7. Direct `find` by ID ignores filters by default; `applyToLoadByKey` changes this behavior but impacts to-one associations and does not remove already-managed entities.
8. Collection filters and `@FilterJoinTable` target different parts of a mapping; already-loaded collections are not automatically refiltered.
9. **Filters do not generate soft-delete UPDATEs**; Hibernate 6.4+ `@SoftDelete` fits a fixed soft-delete policy better.
10. **Native SQL, JDBC, and certain bulk mutation paths must be guarded separately**; filters are not database authorization rules.
11. Filtered collections cannot be arbitrarily cached in the second-level collection cache because the cache does not store every parameter variant.
12. Sessions must be scoped cleanly per request/transaction; never share across threads or switch tenants mid-unit of work.
13. For strict multi-tenant security, use **RLS, Hibernate multi-tenancy, or proper authorization design**, not a dynamic filter alone.
14. Inspect SQL, caching, and execution plans on the real database to ensure conditions apply and performance is acceptable.

Dynamic filters are most effective when the application actively controls **when filters are enabled, which Session receives parameters, which mappings apply conditions, and which access paths sit outside that mechanism**. Understanding these boundaries lets you leverage Hibernate's flexibility without introducing data leaks.

## References

- [Hibernate ORM 7.2 User Guide — Filtering entities and associations](https://docs.hibernate.org/orm/7.2/userguide/html_single/)
- [Hibernate ORM 6.6 User Guide — @Filter, @FilterDef and collection filtering](https://docs.hibernate.org/orm/6.6/userguide/html_single/)
- [Hibernate ORM 7.2 Javadocs — @FilterDef](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/annotations/FilterDef.html)
- [Hibernate ORM 7.2 Javadocs — @Filter](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/annotations/Filter.html)
- [Hibernate ORM 7.2 Javadocs — Filter runtime API](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/Filter.html)
- [Hibernate ORM 7.2 Javadocs — @ParamDef](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/annotations/ParamDef.html)
- [Hibernate ORM 7.2 Javadocs — @FilterJoinTable](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/annotations/FilterJoinTable.html)
- [Hibernate ORM 7.2 Introduction — Filters and limitations](https://docs.hibernate.org/orm/7.2/introduction/html_single/)
- [Hibernate ORM 6.6 User Guide — Soft delete](https://docs.hibernate.org/orm/6.6/userguide/html_single/)
