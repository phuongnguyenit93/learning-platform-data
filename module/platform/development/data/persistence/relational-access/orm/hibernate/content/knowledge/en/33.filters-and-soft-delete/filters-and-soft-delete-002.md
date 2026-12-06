# Static Conditions with @SQLRestriction and Scope of Application in Hibernate

In Hibernate applications, many tables contain rows that **still physically exist but should not appear in normal queries**. Examples include soft-deleted documents, locked accounts, or expired many-to-many links.

If every repository manually writes `where deleted = false`, it is very easy for one query to forget the condition. Hibernate provides **`org.hibernate.annotations.SQLRestriction`** to declare a **fixed SQL predicate at the entity or collection mapping level**. When Hibernate generates SQL for a scope where the annotation applies, the predicate is included in the query.

~~~java
import jakarta.persistence.*;
import org.hibernate.annotations.SQLRestriction;

@Entity
@Table(name = "document")
@SQLRestriction("deleted = false")
public class Document {

    @Id
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private boolean deleted;

    // Constructor and accessors.
}
~~~

JPQL:

~~~java
List<Document> documents = entityManager.createQuery(
    "select d from Document d order by d.id",
    Document.class
).getResultList();
~~~

Equivalent SQL semantics:

~~~sql
SELECT d.id, d.title, d.deleted
FROM document d
WHERE d.deleted = false
ORDER BY d.id;
~~~

**Key takeaway:** `@SQLRestriction` is a **read-visibility condition**. It does not automatically turn `DELETE` into `UPDATE`, does not block SQL/JDBC paths outside the ORM, and does not establish an authorization mechanism. The predicate **always applies within its corresponding mapping scope**—it cannot be disabled or parameterized at runtime like `@Filter`.

> **Version scope:** `@SQLRestriction` was introduced in Hibernate ORM **6.3** and is not part of standard Jakarta Persistence. Examples use Hibernate 6.3–6.6, Java 17+, and PostgreSQL as the illustrative context. Hibernate 6.4+ added `@SoftDelete` for built-in soft deletion. Behavior around to-one associations, inheritance, caching, and bulk DML has version-dependent nuances that must be verified.

---

## 1. Learning Objectives

After this lesson, you will:

1. Understand `@SQLRestriction` syntax and its non-parameterizable nature.
2. Distinguish **class-level entity restrictions** from **field/getter-level collection restrictions**.
3. Use `@SQLJoinTableRestriction` properly when the predicate targets the **join table** rather than the target entity table.
4. Understand which read paths may apply the restriction: HQL/JPQL, entity loading, collections, and associations.
5. Recognize that native SQL, bulk mutations, first-level cache, and second-level cache **are not guaranteed** to behave like a fresh SELECT with the restriction attached.
6. Distinguish read restrictions from `@SQLDelete`, `@SoftDelete`, and `@Filter`.
7. Understand SQL NULL, enum status, dialect, indexing, and security caveats.
8. Build integration tests to verify both results and the actual SQL emitted by Hibernate.

## 2. Scenario: A Document Table with Soft-Deleted Rows

Suppose the database has:

~~~sql
CREATE TABLE document (
    id BIGINT PRIMARY KEY,
    owner_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT false
);

INSERT INTO document(id, owner_id, title, deleted)
VALUES
    (1, 10, 'Active document', false),
    (2, 10, 'Soft-deleted document', true),
    (3, 20, 'API guide', false);
~~~

Normal features should only see rows 1 and 3; only admins may view row 2.

If the condition is declared per query:

~~~java
entityManager.createQuery(
    """
    select d from Document d
    where d.deleted = false
    """,
    Document.class
).getResultList();
~~~

then every search/list/export endpoint must remember the same predicate. A class-level restriction can reduce the risk of omissions **on SQL loads governed by the entity mapping**.

SQL operations outside Hibernate or native queries do not automatically inherit that condition; this boundary must be understood from the start.

## 3. Correct Annotation Syntax

Hibernate defines `@SQLRestriction` to take a **native SQL predicate** string:

~~~java
@SQLRestriction("deleted = false")
~~~

Other examples:

~~~java
@SQLRestriction("deleted_at IS NULL")
~~~

~~~java
@SQLRestriction("status = 'ACTIVE'")
~~~

~~~java
@SQLRestriction("status IN ('ACTIVE', 'PENDING')")
~~~

~~~java
@SQLRestriction("valid_until > CURRENT_TIMESTAMP")
~~~

Each snippet is an **alternative** example, not meant to all be stacked on the same entity.

Do not write:

~~~java
@SQLRestriction("WHERE deleted = false") // Wrong: do not include WHERE.
~~~

Or:

~~~java
@SQLRestriction("deleted == false") // Wrong: Java expression, not SQL.
~~~

Hibernate combines the predicate with the SQL parts it generates.

## 4. Use Database Column Names, Not Java Property Names

Mapping:

~~~java
@Column(name = "deleted_at")
private Instant deletedAt;
~~~

Correct JPQL:

~~~java
select d from Document d where d.deletedAt is null
~~~

Correct SQLRestriction:

~~~java
@SQLRestriction("deleted_at IS NULL")
~~~

Do not write:

~~~java
@SQLRestriction("d.deletedAt is null")
~~~

This is a SQL fragment, not a JPQL expression. Hibernate may generate aliases such as `d1_0`, `d2_0`, and others depending on the query/dialect. Always write the physical column name belonging to the mapping's table rather than hard-coding an alias spotted in a SQL log.

## 5. Static Conditions Are Fixed in the Mapping

~~~java
@SQLRestriction("deleted = false")
~~~

It cannot be switched to `deleted = true` per request via `Session.enableFilter()`, because that API is for Hibernate `@Filter`.

It cannot be parameterized:

~~~java
@SQLRestriction("owner_id = :ownerId") // Bind parameters are not supported.
~~~

When a predicate depends on the logged-in user, tenant, "as-of" time, role permissions, or region, use `@Filter`, parameterized HQL/Criteria, or an appropriate tenant strategy.

**Never use a static annotation to embed SQL built from user input.** This is build/boot-time mapping metadata.

## 6. Static Does Not Necessarily Mean Time-Invariant Results

~~~java
@SQLRestriction("expires_at > CURRENT_TIMESTAMP")
~~~

The SQL fragment is static, but `CURRENT_TIMESTAMP` is evaluated by the database on each execution. That can produce a **time-dependent loaded view**.

Consequences:

- Caches can hold expired results because cache entries do not automatically expire with the clock.
- SQL functions and timezones depend on the DB.
- Query plans/indexes may differ compared to a bound-parameter condition.
- Tests can easily become flaky.
- You cannot choose "view data as of time X" via a runtime parameter in the annotation.

If you need historical as-of queries, consider dynamic query/filter parameters. If using a time-dependent static predicate, carefully control caching and evaluation timing.

## 7. Entity-Level Restriction

~~~java
@Entity
@Table(name = "account")
@SQLRestriction("active = true")
public class Account {
    @Id private Long id;
    private boolean active;

    // Other fields.
}
~~~

The predicate is attached to the entity table when Hibernate loads Account along applicable paths.

Example:

~~~java
List<Account> accounts = entityManager.createQuery(
    "select a from Account a order by a.id",
    Account.class
).getResultList();
~~~

Equivalent SQL:

~~~sql
SELECT a.*
FROM account a
WHERE a.active = true
ORDER BY a.id;
~~~

Class-level restrictions fit when the condition represents the **default visibility of the entire entity type**. If only one association needs filtering by subtype, do not put the subtype condition on the entire entity.

## 8. Collection-Level Restriction

If a Client has many Accounts, but one collection should only display debit accounts:

~~~java
@OneToMany(mappedBy = "client")
@SQLRestriction("account_type = 'DEBIT'")
private List<Account> debitAccounts;
~~~

The predicate belongs to the **`debitAccounts` collection**, and does not automatically restrict every `from Account` query to DEBIT only.

An entity may appear filtered through a restricted association yet still appear in another root query if the entity-level mapping lacks the same predicate. Be sure to target the right scope.

## 9. Example with Two Collection Restrictions

~~~java
public enum AccountType {
    DEBIT,
    CREDIT
}

@Entity
@Table(name = "account")
@SQLRestriction("active = true")
public class Account {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "client_id")
    private Client client;

    @Enumerated(EnumType.STRING)
    @Column(name = "account_type")
    private AccountType type;

    private boolean active;

    public boolean isActive() { return active; }
    public AccountType getType() { return type; }
}
~~~

~~~java
@Entity
@Table(name = "client")
public class Client {

    @Id
    private Long id;

    @OneToMany(mappedBy = "client")
    @SQLRestriction("account_type = 'DEBIT'")
    private List<Account> debitAccounts;

    @OneToMany(mappedBy = "client")
    @SQLRestriction("account_type = 'CREDIT'")
    private List<Account> creditAccounts;

    public List<Account> getDebitAccounts() { return debitAccounts; }
    public List<Account> getCreditAccounts() { return creditAccounts; }
}
~~~

When lazy-loading `client.debitAccounts`, the SQL means:

~~~sql
SELECT a.*
FROM account a
WHERE a.client_id = ?
  AND a.active = true
  AND a.account_type = 'DEBIT';
~~~

When loading `creditAccounts`, the predicate becomes `account_type = 'CREDIT'`.

**Both conditions participate:** the `Account` entity is only visible if active, and the collection only includes the declared account type.

## 10. Querying Account Directly Still Has a Different Scope

~~~java
List<Account> allActive = entityManager.createQuery(
    "select a from Account a",
    Account.class
).getResultList();
~~~

A root Account query applies `active = true`, but **does not** automatically add DEBIT or CREDIT from Client's association restrictions.

Principle:

~~~text
Root Account query
  -> Entity-level condition: active = true

Client.debitAccounts
  -> Entity-level condition: active = true
  -> Collection-level condition: account_type = 'DEBIT'
~~~

Therefore, do not use a collection annotation in place of an entity-wide policy.

## 11. OneToMany with Child Visibility

Suppose an Order has many OrderLines, but the collection only includes uncancelled lines:

~~~java
@Entity
class PurchaseOrder {
    @Id Long id;

    @OneToMany(mappedBy = "order")
    @SQLRestriction("cancelled = false")
    List<OrderLine> activeLines;
}
~~~

SQL when loading the association means:

~~~sql
SELECT l.*
FROM order_line l
WHERE l.order_id = ?
  AND l.cancelled = false;
~~~

The predicate targets **the child entity table**. If you query `from OrderLine` and OrderLine has no entity-level restriction, cancelled lines can still appear.

Adding a cancelled OrderLine to the Java collection is also not automatically rejected by `@SQLRestriction`: the annotation is a loaded-view condition, not validation.

## 12. ManyToMany Involves Two Types of Tables

Example Document–Tag relationship:

~~~text
document
    |
document_tag       <- join table, stores link status
    |
tag                <- entity table, stores Tag status
~~~

Two different questions:

1. Is the Tag itself still active/visible?
2. Is the link between Document and Tag still active?

If Tag is archived, filter the **tag entity table**.

If the Document–Tag link is revoked, filter the **document_tag join table**.

Do not use an annotation targeting the wrong table.

## 13. SQLJoinTableRestriction Filters the Join Table

Table:

~~~sql
CREATE TABLE document_tag (
    document_id BIGINT NOT NULL,
    tag_id BIGINT NOT NULL,
    relation_status VARCHAR(20) NOT NULL,
    PRIMARY KEY (document_id, tag_id)
);
~~~

Mapping:

~~~java
@ManyToMany
@JoinTable(
    name = "document_tag",
    joinColumns = @JoinColumn(name = "document_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
@SQLJoinTableRestriction("relation_status = 'ACTIVE'")
private Set<Tag> tags = new HashSet<>();
~~~

Generated SQL means:

~~~sql
SELECT t.*
FROM document_tag dt
JOIN tag t ON t.id = dt.tag_id
WHERE dt.document_id = ?
  AND dt.relation_status = 'ACTIVE';
~~~

`@SQLJoinTableRestriction` is used when the column belongs to the **association table**, not the target entity table. This annotation was also introduced in Hibernate 6.3.

## 14. Combining Target Restriction and Join Restriction

Tag entity:

~~~java
@Entity
@Table(name = "tag")
@SQLRestriction("archived = false")
public class Tag {
    @Id private Long id;
    private boolean archived;
}
~~~

Document.tags:

~~~java
@ManyToMany
@JoinTable(
    name = "document_tag",
    joinColumns = @JoinColumn(name = "document_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
@SQLJoinTableRestriction("relation_status = 'ACTIVE'")
private Set<Tag> tags;
~~~

The collection should only display a Tag when:

- Join row: `relation_status = 'ACTIVE'`.
- Target Tag row: `archived = false`.

Illustrative SQL:

~~~sql
SELECT t.*
FROM document_tag dt
JOIN tag t ON t.id = dt.tag_id
WHERE dt.document_id = ?
  AND dt.relation_status = 'ACTIVE'
  AND t.archived = false;
~~~

This is how restrictions on **two separate tables** compose.

## 15. SQLRestriction on ManyToMany Targets Entity Rows

You may see the form:

~~~java
@ManyToMany
@JoinTable(name = "document_tag")
@SQLRestriction("archived = false")
@SQLJoinTableRestriction("relation_status = 'ACTIVE'")
private Set<Tag> tags;
~~~

In this mapping:

- `@SQLRestriction` targets the target Tag table predicate.
- `@SQLJoinTableRestriction` targets the `document_tag` table predicate.

Do not write `@SQLRestriction("relation_status='ACTIVE'")` expecting Hibernate to automatically locate a column that exists only in the join table; an invalid SQL alias or column error can occur.

## 16. ElementCollection and Collection Tables

Example:

~~~java
@ElementCollection
@CollectionTable(
    name = "document_note",
    joinColumns = @JoinColumn(name = "document_id")
)
@Column(name = "note_text")
@SQLRestriction("visible = true")
private List<String> visibleNotes;
~~~

Here the condition targets rows of the collection table per Hibernate mapping support.

Distinguish between:

- The SQL restriction for **reading note rows**.
- Default value of `visible` on INSERT.
- How collection elements are added/removed.
- Collection caching and generated SQL.
- Schema ensuring the column exists with the proper type.

Filtering annotations do not define database defaults or alter collection mutation semantics.

## 17. To-One Associations and Hidden Targets

Example:

~~~java
@Entity
@SQLRestriction("active = true")
class Customer {
    @Id Long id;
    boolean active;
}
~~~

~~~java
@Entity
class PurchaseOrder {
    @Id Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    Customer customer;
}
~~~

The database may hold `purchase_order.customer_id=42` pointing to an inactive Customer. The FK is valid, but the entity-level restriction can make the target invisible.

**Behavior across eager/lazy/fetch join/to-one loading differs between Hibernate versions.** One version may return NULL for a hidden association on one path; another version or path may throw when initializing the proxy.

You must test:

- `find()` loading the parent.
- LAZY to-one initialization.
- EAGER to-one.
- Fetch join.
- Entity graph.
- Target already present in persistence context/cache.

Do not rely on `optional=false` alone to assume a hidden target will be loaded.

## 18. LEFT JOIN and Predicate Placement

SQL:

~~~sql
SELECT o.*, c.*
FROM purchase_order o
LEFT JOIN customer c
  ON c.id = o.customer_id
 AND c.active = true;
~~~

keeps the Order when Customer is invalid, with the Customer columns potentially NULL.

Different SQL:

~~~sql
SELECT o.*, c.*
FROM purchase_order o
LEFT JOIN customer c
  ON c.id = o.customer_id
WHERE c.active = true;
~~~

can drop the Order because WHERE rejects `c.active=NULL`.

Hibernate places mapping restrictions into SQL based on each version/mapping's join plan. For optional to-one and collection fetch joins, **inspect the SQL and test parent retention** rather than assuming from annotation syntax that predicate placement is always identical.

## 19. JPQL/HQL Combines Predicates with AND

~~~java
@SQLRestriction("deleted = false")
~~~

and HQL:

~~~java
select d
from Document d
where d.ownerId = :ownerId
order by d.id
~~~

yield the semantics:

~~~sql
WHERE d.owner_id = ?
  AND d.deleted = false
~~~

Hibernate may add parentheses, aliases, and other conditions. You do not need to retype `d.deleted=false` in every HQL query when the mapping already has the restriction.

However, if an explicit query predicate serves a query contract or portability across JPA providers, it may be kept by convention. Do not let duplicate predicates mislead you into thinking one of the two conditions is actually inactive.

## 20. Load by ID and `@SQLRestriction`

~~~java
Document d = entityManager.find(Document.class, id);
~~~

Behavior to examine:

- When fresh SQL is needed, Hibernate applies the entity restriction on the mapping.
- If the entity **is already managed**, the first-level cache can return the same object without a SELECT.
- L2 cache may participate depending on configuration/version.
- `getReference()` may create only a proxy before actual loading.
- To-one association loading paths have changed across Hibernate versions.

**Do not test only `from Document` and conclude that all `find()/getReference()` and association loads share the same semantics.** Use a fresh persistence context and SQL logs to verify.

## 21. Restrictions Do Not Automatically Filter Java Objects Already in Memory

Example:

~~~java
Document d = entityManager.find(Document.class, id);

// Another transaction marks the row deleted=true.
// The Java variable d does not automatically vanish from the persistence context.
~~~

An already-initialized collection also does not automatically re-run its SQL predicate whenever an element property changes.

A restriction is a **SQL loading condition**, not a `Predicate<Document>` continuously evaluated on the heap.

If you need to observe updated DB data:

1. Flush/commit changes.
2. Close or clear the persistence context.
3. Reload in a new transaction/context.
4. Test raw native SQL row state if needed.
5. Review transaction isolation and cache policy.

## 22. Second-Level Cache and Query Cache

Hibernate has:

- L1 cache per Session.
- L2 cache per SessionFactory/cache provider.
- Query cache when enabled.

`@SQLRestriction` does not automatically handle every stale-cache scenario:

- Native SQL/ETL updates the deleted flag.
- An external application modifies the database.
- `CURRENT_TIMESTAMP` causes visibility to change over time without an UPDATE.
- An entity became managed before the condition stopped holding.

Do not claim caching always bypasses or always reevaluates restrictions. Behavior depends on load path, provider version, and cache invalidation.

When visibility depends on time or external writers, verify TTL, invalidation, and multi-transaction/cache-enabled integration tests.

## 23. `@SQLRestriction` Does Not Enforce Data Invariants on Write

~~~java
@Entity
@SQLRestriction("active = true")
class Account {
    @Id Long id;
    boolean active;
}
~~~

The annotation does not prevent the application from creating a row with `active=false`:

~~~java
Account a = new Account();
a.setActive(false);
entityManager.persist(a);
~~~

Whether the DB accepts it depends on constraints. After clearing the context, the row may become hidden when queried via the restricted entity.

**Not seeing a row after persisting does not mean the INSERT failed.** Query visibility and validation/mutation are separate concerns.

## 24. Using `@SQLRestriction` Alone Is Not Soft Delete

~~~java
@Entity
@SQLRestriction("deleted = false")
class Document {
    // ...
}
~~~

If you call:

~~~java
entityManager.remove(document);
~~~

Hibernate can still emit a **physical DELETE** according to the default entity mapping.

To implement soft delete, a separate mutation mechanism is needed:

- `@SQLDelete` custom SQL.
- Built-in `@SoftDelete` in Hibernate 6.4+.
- Service/DB trigger policy if explicitly designed.

**Read visibility does not automatically create write semantics.**

## 25. Custom Soft Delete: `@SQLDelete` + `@SQLRestriction`

~~~java
import org.hibernate.annotations.SQLDelete;
import org.hibernate.annotations.SQLRestriction;

@Entity
@Table(name = "document")
@SQLDelete(
    sql = "UPDATE document SET deleted = true WHERE id = ?"
)
@SQLRestriction("deleted = false")
public class Document {
    @Id
    private Long id;

    private String title;

    private boolean deleted = false;
}
~~~

For appropriate entity removals, Hibernate can run the custom UPDATE instead of DELETE. The restriction ensures entity reads hide deleted rows.

Important considerations:

- The example omits `@Version`. With versioned entities, custom SQL parameter ordering and optimistic lock semantics must be adjusted for the version column.
- Custom SQL may require affected-row verification.
- Entity callbacks/cascades and second-level cache must be tested.
- Bulk SQL/JPQL/native DELETEs can bypass custom entity DELETE SQL.
- The Java `deleted` field does not automatically change in every scope just because custom SQL executed.

This pattern is useful for legacy versions or custom business rules; a single-line annotation should not be treated as sufficient for the entire soft-delete system.

## 26. Hibernate `@SoftDelete` from 6.4+

Hibernate 6.4 introduced a built-in annotation:

~~~java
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
    private String title;
}
~~~

With `SoftDeleteType.DELETED`, indicator `true` means deleted and `false` means active.

Built-in support coordinates predicates and soft-delete mutations instead of manually pairing `@SQLDelete`/`@SQLRestriction`.

Do not stack all similar-looking soft-delete annotations onto the same entity without understanding conflicts. Test mappings with DB indicator types, converters, inheritance, caching, and mutation paths.

## 27. `@SoftDelete` on Collections Has Its Own Limits

Hibernate supports built-in soft delete on certain collection-table mappings, such as ElementCollection or ManyToMany join tables.

~~~java
@ElementCollection
@CollectionTable(
    name = "document_label",
    joinColumns = @JoinColumn(name = "document_id")
)
@Column(name = "label")
@SoftDelete(columnName = "deleted")
private List<String> labels;
~~~

With `@OneToMany`, child rows are entities with their own lifecycle. According to the Hibernate User Guide, placing `@SoftDelete` directly on a one-to-many association is not supported the same way as on collection tables in the documented versions.

Do not confuse the **soft-delete indicator mutation** of `@SoftDelete` with the read-only join-table condition of `@SQLJoinTableRestriction`.

## 28. `@SQLRestriction` vs `@Filter`

| Property | SQLRestriction | Filter |
|---|---|---|
| Condition fixed in mapping | Yes | Condition declared, runtime activation |
| Can be disabled per Session | No | Yes |
| Runtime parameters | No | Possible |
| Best suited for | Always-on loaded-view predicate | User/time/tenant scoped queries |
| Requires remembering to enable | No | Yes |
| Admin temporarily views hidden rows | Not with the same entity mapping | Can disable if authorized |
| Standard JPA | No | No |

If a predicate needs `currentUserId`, `visibleAt`, `region`, or request-varying settings, `@Filter`/query parameters are more suitable.

## 29. Dynamic `@Filter` Example

~~~java
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;

@Entity
@FilterDef(
    name = "byOwner",
    parameters = @ParamDef(
        name = "ownerId",
        type = Long.class
    )
)
@Filter(
    name = "byOwner",
    condition = "owner_id = :ownerId"
)
public class Document {
    // ...
}
~~~

In the Session:

~~~java
Session session = entityManager.unwrap(Session.class);

session.enableFilter("byOwner")
    .setParameter("ownerId", currentUserId);

try {
    List<Document> docs = session.createQuery(
        "from Document",
        Document.class
    ).getResultList();
    process(docs);
} finally {
    session.disableFilter("byOwner");
}
~~~

Filters have edge cases with load-by-key/lazy associations and caching depending on Hibernate version. They are not by themselves a database security boundary. If the class also has `@SQLRestriction`, the static predicate continues to apply even when the Filter is disabled.

## 30. `@FilterJoinTable` vs `@SQLJoinTableRestriction`

If a join-table condition needs a time parameter:

~~~java
@ManyToMany
@JoinTable(name = "document_tag")
@FilterJoinTable(
    name = "activeAt",
    condition = "valid_from <= :moment AND valid_until > :moment"
)
private Set<Tag> tags;
~~~

You must define the `FilterDef` and enable the `moment` parameter per Session.

If only a static status is needed:

~~~java
@SQLJoinTableRestriction("relation_status = 'ACTIVE'")
~~~

Choose the tool using two questions: **which table does the predicate belong to?** and **are parameters/toggling needed?**

## 31. SQL NULL Can Unexpectedly Hide Rows

If the `deleted` column is nullable:

~~~sql
SELECT *
FROM document
WHERE deleted = false;
~~~

rows with `deleted=NULL` do not match because `NULL = false` evaluates to `UNKNOWN`, not TRUE.

Options:

- Migrate NULL to false.
- Schema `NOT NULL DEFAULT false`.
- Explicit predicate `deleted IS NULL OR deleted = false`.

Similarly:

~~~java
@SQLRestriction("status <> 'DELETED'")
~~~

does not display rows with `status=NULL`.

Prefer defining the meaning of NULL in the domain and enforcing database constraints rather than letting SQL three-valued logic decide unintentionally.

## 32. Status Whitelist vs Blacklist

Blacklist:

~~~java
@SQLRestriction("status <> 'DELETED'")
~~~

Whitelist:

~~~java
@SQLRestriction("status IN ('ACTIVE', 'PENDING')")
~~~

When a new status is introduced:

- A blacklist may expose it immediately.
- A whitelist only exposes it once explicitly added.
- Both typically exclude NULL.

Neither pattern is universally right. You need to know the state machine and display policy. With `EnumType.STRING`, use the exact string stored in the database.

## 33. SQL Dialects and Boolean Storage

On PostgreSQL:

~~~sql
WHERE deleted = false
~~~

Another DB might use:

~~~sql
WHERE deleted = 0
~~~

or:

~~~sql
WHERE deleted = 'N'
~~~

`@SQLRestriction` is **native SQL**, not JPQL translated automatically by Hibernate according to property type. If a project supports multiple dialects:

- Test against each actual DB.
- Use sufficiently portable predicates.
- Check `DialectOverride.SQLRestriction` capabilities in supported versions.
- Do not hard-code arbitrary vendor functions/aliases.
- Verify naming strategies and physical column names.

## 34. Multi-Table Mappings and Inheritance

An entity may use:

- `@SecondaryTable`.
- `@Inheritance(strategy=JOINED)`.
- `SINGLE_TABLE` with discriminator.
- `TABLE_PER_CLASS`.
- HQL polymorphic root queries.

A restriction may need to be resolved across SQL with multiple aliases/tables. Especially if a column lives in a secondary table or subclass hierarchy, test individual query/load paths on your Hibernate version.

Do not treat an alias copied from one SQL log as fixed across all paths. Test root/subtype queries, associations, `find()`, fetch joins, and soft-delete DML where applicable.

## 35. LEFT JOIN FETCH and Collection Cardinality

~~~java
List<Client> clients = entityManager.createQuery(
    """
    select distinct c
    from Client c
    left join fetch c.debitAccounts
    """,
    Client.class
).getResultList();
~~~

When a collection is restricted, Hibernate can inject the predicate to hydrate only active DEBIT accounts. However, ORM issues still remain:

- To-many joins produce multiple SQL rows per parent.
- Pagination with collection fetches has limits; it can trigger warnings or in-memory pagination depending on version/config.
- Predicate placement in ON vs WHERE affects parent retention.
- Already-initialized collections in the persistence context do not auto-reload.
- Lazy collection loading may use different SQL from a fetch join.

Inspect the SQL and test parents that have no visible children.

## 36. Native SQL Does Not Automatically Add WHERE

~~~java
List<?> rows = entityManager.createNativeQuery(
    """
    SELECT id, title, deleted
    FROM document
    ORDER BY id
    """
).getResultList();
~~~

Native SQL written by developers is not automatically rewritten by Hibernate on every statement to append entity `@SQLRestriction`.

If you want a native query with the same visibility:

~~~java
List<?> rows = entityManager.createNativeQuery(
    """
    SELECT id, title
    FROM document
    WHERE deleted = false
    ORDER BY id
    """
).getResultList();
~~~

When native results are mapped to entities, the provider may perform hydration/association resolution steps depending on version; do not infer that raw SQL text is protected by the annotation.

This is why `@SQLRestriction` **is not sufficient for authorization/security**.

## 37. Bulk JPQL/HQL Mutations and Custom Deletes

~~~java
entityManager.createQuery(
    """
    delete from Document d
    where d.ownerId = :ownerId
    """
)
.setParameter("ownerId", ownerId)
.executeUpdate();
~~~

Bulk DML is not equivalent to calling `entityManager.remove()` on each managed entity. It can bypass lifecycle callbacks, entity custom delete SQL, and cascade semantics.

Do not assume an entity `@SQLRestriction` turns every bulk mutation into "affect only active rows". If business rules require it, add an explicit predicate and check the generated SQL:

~~~sql
UPDATE document
SET deleted = true
WHERE owner_id = :ownerId
  AND deleted = false;
~~~

Keep **read visibility** separate from **mutation policy**.

## 38. Spring Data Batch Delete Must Also Be Checked

Spring Data JPA:

~~~java
repository.deleteAllInBatch();
~~~

may use bulk delete SQL rather than invoking entity removal row by row. In that case:

- `@PreRemove`/`@PostRemove` may not fire as in entity lifecycle removal.
- `@SQLDelete` has no opportunity to replace per-entity SQL in the same way.
- ORM cascades/orphan removal may not run.
- Soft-deleted rows may be physically deleted if SQL is not designed properly.

Test `delete`, `deleteAll`, `deleteAllInBatch`, and custom bulk queries separately in applications with soft-delete requirements.

## 39. `@SQLRestriction` Is Not Tenant Isolation

Hard-coding:

~~~java
@SQLRestriction("tenant_id = 100")
~~~

does not work when `tenantId` varies per request. Even less is it sufficient as a security boundary:

- Native SQL/JDBC can bypass it.
- ETL/reporting queries outside Hibernate ignore the annotation.
- Cached/loaded contexts need separate lifecycle management.
- There is no guarantee UPDATE/DELETE across all SQL paths are constrained.
- The DB user may still hold permissions to access other tenants.

For data isolation, use proper multi-tenancy support, authorization, DB permissions, and row-level security (RLS) where strong enforcement is required. Hibernate Filter is only an aiding layer, not a replacement for DB authorization.

## 40. Restoring Hidden Data

Because `@SQLRestriction("deleted=false")` cannot be disabled, an admin may not load a deleted Document via regular entity queries.

An explicitly authorized restore path:

~~~java
@Transactional
public int restoreDocument(Long id) {
    return entityManager.createNativeQuery(
        """
        UPDATE document
        SET deleted = false
        WHERE id = :id AND deleted = true
        """
    )
    .setParameter("id", id)
    .executeUpdate();
}
~~~

After a native mutation, manage cache invalidation and the persistence context.

Checks needed:

- Is the actor authorized to restore?
- Are there unique key conflicts with newer active rows?
- Should child rows/links also be restored?
- Where should audit logs and `DocumentRestored` domain events be recorded?
- Does the retention policy still permit restoration?

Never expose restriction-bypassing native SQL to regular users.

## 41. Soft Delete and Foreign Keys

Soft-deleted rows remain in the DB:

- FKs from children to parents remain valid.
- DB `ON DELETE CASCADE` generally does not fire on an UPDATE flag change.
- ORM restrictions can hide the parent entity across an association.
- A Java association may appear null/missing even though the FK is non-null.
- Restoring does not automatically restore the entire graph.

Example:

~~~text
order.customer_id = 42
customer#42.active = false

DB foreign key is valid,
but Hibernate Customer @SQLRestriction(active=true)
may make the association invisible depending on load path/version.
~~~

Do not confuse **physical referential integrity** with **ORM visibility**.

## 42. Soft Delete and UNIQUE Constraints

If the Account table has a unique email constraint, a deleted row still stays in the DB. `@SQLRestriction` does not make a unique index ignore that row.

PostgreSQL can use a partial unique index if the domain allows reusing emails after soft delete:

~~~sql
CREATE UNIQUE INDEX uq_account_email_live
ON account (lower(email))
WHERE deleted = false;
~~~

Considerations:

- Should reusing identifiers/emails actually be permitted?
- Will restoring an old account cause a conflict?
- Do FKs and audits still point to the old Account?
- Are collation and case sensitivity handled properly?
- Does the DB support partial indexes?

Visibility is one concept; database data integrity is another.

## 43. Indexes for Common Predicates

Query:

~~~sql
SELECT id, title
FROM document
WHERE owner_id = ?
  AND deleted = false
ORDER BY id;
~~~

You can evaluate a composite index:

~~~sql
CREATE INDEX ix_document_owner_deleted
ON document (owner_id, deleted, id);
~~~

Or a PostgreSQL partial index:

~~~sql
CREATE INDEX ix_document_live_owner
ON document (owner_id, id)
WHERE deleted = false;
~~~

Effectiveness depends on deleted-row distribution, owner selectivity, table size, `ORDER BY`/`LIMIT`, and write overhead. Measure with `EXPLAIN`/`ANALYZE` on a representative dataset; never assume one index is always better.

## 44. SQL Logging Reveals the Scope of Application

Spring Boot/Hibernate 6:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Observe:

- Does the HQL root query include the entity restriction?
- Does lazy collection loading include both entity-level and collection-level predicates?
- Is the ManyToMany join-table predicate attached to the right alias?
- Does an optional LEFT JOIN preserve the parent as expected?
- Does native SQL automatically add restrictions?
- Does remove emit UPDATE or DELETE?
- Does bulk DELETE emit different SQL from entity delete?

Bind logging can expose PII/secrets; enable it only under control. SQL logs are for observation, not a replacement for integration test assertions.

## 45. Testing Entity-Level Restrictions

Fixture:

~~~sql
INSERT INTO document(id, owner_id, title, deleted)
VALUES
  (1, 10, 'A', false),
  (2, 10, 'B', true),
  (3, 20, 'C', false);
~~~

JUnit/AssertJ:

~~~java
@Test
void hidesDeletedDocumentsInEntityQuery() {
    entityManager.clear();

    List<Document> docs = entityManager.createQuery(
        "select d from Document d order by d.id",
        Document.class
    ).getResultList();

    assertThat(docs)
        .extracting(Document::getId)
        .containsExactly(1L, 3L);
}
~~~

Native SQL control check:

~~~java
@Test
void nativeSqlStillCountsPhysicalRows() {
    Number count = (Number) entityManager.createNativeQuery(
        "select count(*) from document"
    ).getSingleResult();

    assertEquals(3L, count.longValue());
}
~~~

Tests need committed fixtures and cleanly managed persistence contexts to avoid managed objects from test setup skewing observations.

## 46. Testing Collection-Specific Restrictions

Account fixture:

| Type | Active | Debit collection | Credit collection |
|---|---|---|---|
| DEBIT | true | Yes | No |
| DEBIT | false | No | No |
| CREDIT | true | No | Yes |
| CREDIT | false | No | No |

Test:

~~~java
@Test
void composesEntityAndCollectionRestrictions() {
    entityManager.clear();

    Client c = entityManager.find(Client.class, clientId);

    assertThat(c.getDebitAccounts())
        .allMatch(a -> a.isActive()
                 && a.getType() == AccountType.DEBIT);

    assertThat(c.getCreditAccounts())
        .allMatch(a -> a.isActive()
                 && a.getType() == AccountType.CREDIT);
}
~~~

Do not assert only the Java list; inspect the SQL to confirm both `active` and `account_type` were included in the collection query.

## 47. Testing Two-Layer ManyToMany

With Tag `archived` and `document_tag.relation_status`:

| Link | Target Tag | Expected |
|---|---|---|
| ACTIVE | archived=false | Yes |
| INACTIVE | archived=false | No |
| ACTIVE | archived=true | No |
| INACTIVE | archived=true | No |

Testing all four cases verifies both `@SQLJoinTableRestriction` and `@SQLRestriction` on the target entity. Testing only an inactive Tag with all links active fails to prove the link-table restriction.

## 48. Testing Fresh Persistence Contexts and Caching

After modifying the `deleted` field:

~~~java
Document d = entityManager.find(Document.class, id);

d.setDeleted(true);
entityManager.flush();

// d is still a Java object in the current context.
entityManager.clear();

Document freshlyLoaded =
    entityManager.find(Document.class, id);
~~~

Tests must distinguish:

1. Did the SQL UPDATE of the deleted flag actually execute?
2. Was the persistence context cleared?
3. Does load-by-ID apply the restriction in the running version?
4. Are query cache/L2 cache enabled?
5. Does the test transaction automatically roll back at the end?

Do not rely solely on asserting the Java field `d.isDeleted()` to conclude the restriction works. To verify durable state, commit the scenario and read using a new transaction/EntityManager.

## 49. Testing Soft-Delete Operations

When using `@SQLDelete`+`@SQLRestriction` or `@SoftDelete`:

1. Persist an active entity and commit.
2. Open a new transaction and load the entity.
3. Call `entityManager.remove()`.
4. Commit.
5. Run native SQL to verify the row still physically exists and the deleted flag changed.
6. Run JPQL/HQL to verify it is no longer visible.
7. Test bulk delete separately on a reset test database.
8. Test `@Version` entities if applicable.
9. Test FK associations and cache behavior.

Checking only that `findAll().size()` decreased is **insufficient** to prove soft delete: a physical DELETE also reduces the count.

## 50. Legacy `@Where` vs Newer `@SQLRestriction`

Before Hibernate 6.3, many codebases used:

~~~java
import org.hibernate.annotations.Where;

@Entity
@Where(clause = "deleted = false")
public class Document {
    // ...
}
~~~

Since Hibernate 6.3, `@Where` has been deprecated, with Javadocs recommending:

~~~java
@SQLRestriction("deleted = false")
~~~

Similarly, `@WhereJoinTable` has the counterpart `@SQLJoinTableRestriction`.

When migrating:

- Update imports/annotations to match the version.
- Test HQL root queries, collections, and `find`.
- Test optional to-one fetch paths.
- Test many-to-many join-table filtering.
- Test cache behavior and bulk/native mutations.
- If using soft delete, consider Hibernate 6.4+ `@SoftDelete`.

Do not treat migration as a pure rename if the application has a complex object graph.

## 51. Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Thinking SQLRestriction auto soft-deletes | Remove can still physical DELETE | SQLDelete/SoftDelete |
| Using `:ownerId` in restriction | Cannot bind | Filter/query param |
| Confusing target entity with join table | Predicate references wrong column | SQLJoinTableRestriction |
| Adding collection restriction and assuming root query filters too | Root query returns other rows | Use entity-level restriction |
| Using Java properties in SQL fragment | SQL fails with invalid column name | Physical column names |
| `status <> 'DELETED'` with NULL | NULL rows are excluded | NOT NULL/migration |
| Hard-coding aliases | Aliases change per query | Let Hibernate handle aliases |
| Native SQL omits WHERE | Hidden rows still appear | SQL predicate/authorization |
| Bulk DELETE bypasses custom DML | Physical delete/lost callbacks | Test each mutation path |
| Using restriction for dynamic tenants | Cannot parameterize | Tenant strategy/RLS |
| Using restriction as security | Other SQL/JDBC paths bypass | Authorization/DB policy |
| Caching with CURRENT_TIMESTAMP | Stale visibility | TTL/invalidation |
| Testing within same EntityManager | Managed entity masks SQL behavior | New context |
| Assuming to-one loading is identical across versions | Null/exception behavior differs | Version-specific tests |
| Forgetting unique/FK constraints on soft delete | Restore conflicts | DB constraints/domain policy |

## 52. Decision Matrix

| Situation | Choice |
|---|---|
| Always hide deleted entity rows | SQLRestriction |
| Two filtered collections DEBIT/CREDIT | SQLRestriction on association |
| ManyToMany showing only active links | SQLJoinTableRestriction |
| Condition varies by user/time | Filter or query parameters |
| Dynamic condition on join table | FilterJoinTable |
| Entity soft delete, Hibernate 6.4+ | SoftDelete |
| Legacy soft delete with custom SQL | SQLDelete + read restriction |
| Admin restore or auditing hidden rows | Authorized native/DTO read model |
| Strong multi-tenant isolation | Tenant strategy + DB RLS/permissions |
| JDBC/reporting outside Hibernate | Database policies/SQL conditions |
| Native/bulk mutations | Explicit DML predicates and tests |
| Time-based loaded view | Dedicated cache/expiry design |

## 53. Implementation Checklist

**Mapping**

- [ ] Does the Hibernate version support SQLRestriction (6.3+)?
- [ ] Is the predicate written using SQL physical columns?
- [ ] Are runtime parameters or enable/disable toggling unnecessary?
- [ ] Is entity-level vs collection-level scoped properly?
- [ ] Does the join table use SQLJoinTableRestriction?
- [ ] Are NULL/default/status behaviors clear?
- [ ] Are Hibernate aliases not hard-coded?
- [ ] Are inheritance/secondary tables tested if present?

**Soft delete and security**

- [ ] Is a mutation mechanism configured if soft delete is needed?
- [ ] Does SQLDelete/SoftDelete match the Hibernate version?
- [ ] Are bulk/native/JDBC paths controlled?
- [ ] Do restore/admin queries have authorization?
- [ ] Is the restriction not treated as a tenant/security policy?
- [ ] Are DB unique/FK/retention rules compatible with hidden rows?

**Runtime**

- [ ] Tested HQL root, `find`, lazy collection, and fetch join?
- [ ] Tested hidden to-one target under lazy/eager?
- [ ] Tested L1/L2/query caches?
- [ ] Evaluated indexes and query plans?
- [ ] Verified predicates on correct tables/aliases via SQL logs?
- [ ] Tested NULLs, enum statuses, and multiple dialects if needed?

## 54. Practice Exercises

1. Create `Document` with 3 rows, 1 deleted. Attach `@SQLRestriction("deleted=false")`; query via HQL and native SQL, and explain why the counts differ.
2. Create `Client`/`Account` with 2 collections DEBIT/CREDIT; verify the composition of entity-level and association-level restrictions.
3. Create ManyToMany Document–Tag with join table `relation_status`; display only ACTIVE links.
4. Attach entity restriction `archived=false` to Tag and test all four combinations of link/target statuses.
5. Make `deleted` nullable and insert NULL; compare `deleted=false` with `deleted IS NULL OR deleted=false`.
6. Try binding `:ownerId` in SQLRestriction, then explain why Filter or query parameters are required.
7. Compare SQL emitted by entity removal with only SQLRestriction, with SQLDelete, and with SoftDelete on Hibernate 6.4+.
8. Test repository bulk DELETE on a test database to observe bypass behavior.
9. Load an entity in one persistence context, then flip the deleted flag; compare the old reference against loading from a new context.
10. Create an Order with an FK to an inactive Customer; test LAZY, EAGER, and fetch join on your specific Hibernate version.
11. Use PostgreSQL `EXPLAIN` to compare a composite index and a partial index on active rows.
12. Design an admin restore workflow with authorization, auditing, and unique conflict handling.

## 55. Decision Flowchart

~~~mermaid
flowchart TD
    A["Want to filter data during ORM reads"] --> B{"Is the condition static?"}
    B -- "No" --> C["@Filter / JPQL parameter / tenant policy"]
    B -- "Yes" --> D{"Which table does the predicate belong to?"}
    D -- "Entity table" --> E["@SQLRestriction on entity"]
    D -- "An association collection" --> F["@SQLRestriction on collection"]
    D -- "Many-to-many join table" --> G["@SQLJoinTableRestriction"]
    E --> H{"Need soft-delete mutation?"}
    F --> H
    G --> H
    H -- "Yes" --> I["@SoftDelete 6.4+ or custom @SQLDelete"]
    H -- "No" --> J["Static loaded-view rule"]
    I --> K["Test SQL, native/bulk/cache/restore"]
    J --> K
    C --> K
    K --> L["Authorization and DB policy for sensitive data"]
~~~

## 56. Official References

- [Hibernate ORM 6.6 — SQLRestriction Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/SQLRestriction.html) — condition for entities/collections, always applied, cannot be disabled or parameterized.
- [Hibernate ORM 6.3 — SQLJoinTableRestriction Javadoc](https://docs.hibernate.org/orm/6.3/javadocs/org/hibernate/annotations/SQLJoinTableRestriction.html) — predicate on the join table distinct from the target entity table.
- [Hibernate ORM 6.3 — Where Javadoc](https://docs.hibernate.org/orm/6.3/javadocs/org/hibernate/annotations/Where.html) — `@Where` deprecated since 6.3, replaced by SQLRestriction.
- [Hibernate User Guide — Filtering entities and associations](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — class-level/association-level restrictions, Filter/FilterJoinTable.
- [Hibernate User Guide — Soft Delete](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — built-in SoftDelete since 6.4, strategies, and collections.

Online documentation may describe a Hibernate version newer than your current application. Version-dependent areas such as to-one association loading, bulk mutations, and soft delete must be verified with tests on the exact major/minor version in use.

## 57. Summary

**`@SQLRestriction`** is a **static native SQL predicate** attached to an entity or collection mapping. Hibernate inserts the predicate into SQL reads within that scope; there are no runtime parameters and it cannot be disabled like a Filter.

Four boundaries to remember:

1. **Entity vs collection:** A restriction on an entity describes the loaded visibility of that entity type; on an association, it describes the loaded view of that specific collection.
2. **Entity table vs join table:** `SQLRestriction` applies the predicate to entity/collection rows, whereas `SQLJoinTableRestriction` targets the association join table.
3. **Read vs write:** `SQLRestriction` does not automatically convert DELETE into UPDATE. For soft delete, use properly configured `SQLDelete` or built-in `SoftDelete` (6.4+).
4. **ORM visibility vs security:** Native SQL, bulk DML, JDBC, caching, tenant isolation, and database authorization each have their own scope.

Determine **whether the predicate is static or dynamic, which table it targets, and whether soft-delete mutation is needed**, then test SQL/HQL, entity/`find`/association paths, and caching on the exact Hibernate version. The best way to use `@SQLRestriction` is to understand **what it guarantees and what still must be designed outside the annotation**.
