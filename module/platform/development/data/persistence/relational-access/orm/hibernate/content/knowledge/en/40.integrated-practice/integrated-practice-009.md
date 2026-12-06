# Adding History with Envers and Evaluating Soft Delete Requirements

## 1. Two requirements that are often confused

In an order management application, the business team may ask for:

1. When staff edit an order, the system must record the old value, the new value, and who made the change so history can be inspected.
2. When a user deletes an order, the data does not necessarily vanish from the database right away; the application should hide the order from normal lists and allow restoration.

The first requirement is **audit history**. Hibernate Envers stores revisions of entities marked for auditing.

The second requirement is **soft delete**. Instead of physically deleting a row, the application marks the row as deleted. Hibernate ORM has a `@SoftDelete` annotation in supported versions; older systems may use different mapping mechanisms.

Both requirements can appear together, yet they answer two different questions:

| Business question | Appropriate mechanism |
|---|---|
| Who edited the order? What was the old value? | Envers or audit/event log |
| Is the order still active? | Soft delete or business status |
| Can we view data at a prior revision? | Envers |
| Can deleted records be restored? | Restore workflow |
| Must data be genuinely deleted after a retention period? | Retention, purge, or anonymization |

Do not enable both out of habit. First clarify history requirements, access permissions, restore capabilities, and retention policies.

## 2. Distinguishing audit history, soft delete, and physical purge

### 2.1. Audit history

Audit history answers: **how did the data change across commits?**

```text
Order #42
  Revision 10: status = DRAFT, total = 100.00
  Revision 14: status = CONFIRMED, total = 100.00
  Revision 18: status = CANCELLED, total = 100.00
```

Envers stores snapshots by revision, enabling queries for an entity's state at a given revision and finding related revisions.

### 2.2. Soft delete

Soft delete answers: **is the entity still considered active in the system?**

```text
Before:
  id = 42
  deleted = false

After logical deletion:
  id = 42
  deleted = true
```

The row remains in the main table yet is hidden from standard ORM queries according to the soft-delete mapping.

### 2.3. Physical purge

Physical purge answers: **must the data be deleted or anonymized from primary storage after some retention period?**

Soft delete does not make a row disappear. Envers may also retain old snapshots in audit tables. Therefore, personal data deletion or retention requirements cannot be satisfied by a single `deleted` flag alone.

## 3. Evaluating requirements before choosing technology

Turn requirements into concrete decisions:

| Question | Example answer | Design impact |
|---|---|---|
| Do we need old values for individual fields? | Yes, for 7 years | Audit snapshots or event history |
| Do we need to know who changed it? | Yes, users and service accounts | Revision metadata |
| Do we need to know the reason for change? | Yes, reason code | Command/audit event metadata |
| Must deletions be restorable? | Yes, within 30 days | Soft delete + restore flow |
| Who may view history? | Auditors and admins in same tenant | Authorization for audit APIs |
| Who may restore? | Support with dedicated permission | Restore permission + conflict checks |
| Is there sensitive data? | Email, address | Access control, retention, masking |
| What happens after retention expires? | Anonymize certain fields | Retention workflow |
| Are there writers outside Hibernate? | ETL and SQL jobs | Policy covering all write paths |
| Is it multi-tenant? | Yes | Tenant-aware audit metadata and isolation |

A sound technical decision must serve agreed policies, not merely get `remove` or `@Audited` working.

## 4. Where does Envers sit in Hibernate?

Hibernate ORM manages entity state and performs persistence operations. Envers integrates with Hibernate to record corresponding revisions in audit tables.

```text
Application service
      |
      v
EntityManager / Hibernate Session
      |
      +---- INSERT / UPDATE / DELETE entity
      |
      v
Hibernate event lifecycle
      |
      +---- Envers audit listeners
      |          |
      |          v
      |     Audit entity row
      |     Revision metadata row
      |
      v
Database transaction
      |
      +---- Business table
      +---- Audit tables
      +---- Revision table
```

Within the same database transaction, Envers typically writes audit data alongside entity changes. If the transaction rolls back, the corresponding audit revision must also roll back. This is a key reason to test with real transactions.

Envers is a Hibernate extension, not a standard automatic audit feature across all JPA providers.

## 5. Adding the Hibernate Envers dependency

Maven:

```xml
<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-envers</artifactId>
</dependency>
```

Gradle:

```kotlin
implementation("org.hibernate.orm:hibernate-envers")
```

In Spring Boot projects, let the BOM/dependency management align the version with the Hibernate ORM version in use. Do not manually pin an Envers version different from Hibernate core without justification and compatibility testing.

If `org.hibernate.envers.Audited` cannot be found or API/binary mismatches appear, inspect the dependency tree and runtime classpath.

## 6. Marking an entity with @Audited

Example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.envers.Audited;

@Entity
@Table(name = "purchase_orders")
@Audited
public class PurchaseOrder {

    @Id
    private Long id;

    private String orderNumber;
    private String status;
    private BigDecimal total;

    protected PurchaseOrder() {}
}
```

When the entity is persisted, updated, or deleted through Hibernate event paths supported by Envers, Envers records the corresponding history.

You do not need to create a separate Java entity for each audit table if using only the Envers API. However, audit table schemas must still be managed via migrations.

## 7. Which tables does Envers create?

Suppose the entity table is:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(80) NOT NULL,
    status VARCHAR(30) NOT NULL,
    total NUMERIC(19, 2) NOT NULL
);
```

Envers typically creates an audit table named such as `purchase_orders_AUD`:

```sql
CREATE TABLE purchase_orders_AUD (
    id BIGINT NOT NULL,
    REV INTEGER NOT NULL,
    REVTYPE SMALLINT,
    order_number VARCHAR(80),
    status VARCHAR(30),
    total NUMERIC(19, 2),
    PRIMARY KEY (id, REV)
);
```

The default revision table is usually `REVINFO`, containing revision number and timestamp:

```sql
CREATE TABLE REVINFO (
    REV INTEGER PRIMARY KEY,
    REVTSTMP BIGINT
);
```

The DDL above is an illustrative diagram. Revision ID types, table/column names, foreign keys, indexes, and other details depend on Envers version, dialect, naming strategy, and configuration. Generate/verify the schema on your exact version and manage it with Flyway/Liquibase.

## 8. What is a revision?

A revision is an audited change point recorded by Envers. Multiple entity changes within the same transaction can belong to the same revision.

```text
Transaction T1
  update Order #42
  update Customer #7
  insert Payment #99
  commit

Revision 120
  Order #42 changed
  Customer #7 changed
  Payment #99 added
```

A revision is not synonymous with an HTTP request, an entity ID, a repository call, a SQL statement, or a business event emitted over a broker.

If a transaction produces no audited changes, do not assume a new revision is always created just because the transaction committed.

## 9. Meaning of REVTYPE

Envers uses revision types to describe the kind of change:

| Revision type | Meaning |
|---|---|
| `ADD` | Entity was added |
| `MOD` | Entity was modified |
| `DEL` | Entity was deleted per audit lifecycle |

Example history:

```text
id   REV   REVTYPE   status
42   10    ADD       DRAFT
42   14    MOD       CONFIRMED
42   18    DEL       CANCELLED
```

Deletion audit rows typically record revision type `DEL`; which field values appear in the audit row on deletion depends on Envers configuration and mapping/version. Do not assume all fields are populated identically across all configurations.

## 10. Querying history with AuditReader

Obtain `AuditReader` from `EntityManager`:

```java
import jakarta.persistence.EntityManager;
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

@Transactional(readOnly = true)
public PurchaseOrder loadAtRevision(
        EntityManager entityManager,
        Long orderId,
        Number revision) {

    AuditReader reader =
        AuditReaderFactory.get(entityManager);

    return reader.find(
        PurchaseOrder.class,
        orderId,
        revision);
}
```

`find()` returns the entity's state at the requested revision according to Envers semantics. If the entity did not yet exist at that point or had already been deleted prior to it, no entity may be returned.

This is historical state, not a managed current entity to mutate directly like a restore command. Use it for reading/comparing and mapping into audit DTOs.

## 11. Retrieving the list of revisions for an entity

```java
AuditReader reader = AuditReaderFactory.get(entityManager);

List<Number> revisions = reader.getRevisions(
    PurchaseOrder.class,
    orderId);
```

Example result:

```text
[10, 14, 18]
```

Then read each revision:

```java
for (Number revision : revisions) {
    PurchaseOrder snapshot = reader.find(
        PurchaseOrder.class,
        orderId,
        revision);
    // Map snapshot into AuditEntry DTO.
}
```

For entities with many revisions, avoid loading all of them and serializing a huge response. Paginate/limit or query appropriate audit metadata.

## 12. Getting revision timestamps and metadata

Envers provides a revision metadata API. You can read the revision entity:

```java
Object revisionEntity = reader.findRevision(
    DefaultRevisionEntity.class,
    revisionNumber);
```

The default revision entity holds the revision number and timestamp. You can also obtain the revision date via the corresponding API:

```java
Date revisionDate =
    reader.getRevisionDate(revisionNumber);
```

Default timestamps alone do not tell who made the change or which request triggered it. To capture actor, tenant, and reason, use a custom revision entity.

## 13. Custom revision entity to record who made the change

Example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import org.hibernate.envers.DefaultRevisionEntity;
import org.hibernate.envers.RevisionEntity;

@Entity
@Table(name = "audit_revision")
@RevisionEntity(AuditRevisionListener.class)
public class AuditRevision extends DefaultRevisionEntity {

    private String actorId;
    private String tenantId;
    private String reasonCode;

    public String getActorId() { return actorId; }
    public void setActorId(String actorId) {
        this.actorId = actorId;
    }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getReasonCode() { return reasonCode; }
    public void setReasonCode(String reasonCode) {
        this.reasonCode = reasonCode;
    }
}
```

This example extends `DefaultRevisionEntity`, which already provides revision identity and timestamp. Do not redeclare revision number/timestamp fields unless you have a custom design.

Listener:

```java
import org.hibernate.envers.RevisionListener;

public class AuditRevisionListener
        implements RevisionListener {

    @Override
    public void newRevision(Object revisionEntity) {
        AuditRevision revision = (AuditRevision) revisionEntity;
        revision.setActorId(AuditContext.actorId());
        revision.setTenantId(AuditContext.tenantId());
        revision.setReasonCode(AuditContext.reasonCode());
    }
}
```

`AuditContext` is an application-defined abstraction, for instance reading the authenticated principal and command metadata. Do not take actor/tenant from unverified raw request fields.

## 14. Listeners and context propagation

The revision listener is typically called when Envers creates a revision. Ensure the audit context is available before the persistence operation/flush creates the revision.

A request boundary can set the context:

```java
try {
    AuditContext.set(
        authenticatedUserId,
        authorizedTenantId,
        commandReason);
    chain.doFilter(request, response);
} finally {
    AuditContext.clear();
}
```

This is conceptual code for synchronous request processing. For async jobs, message consumers, and thread pools, context must be propagated explicitly and cleared on every exit path. Never rely on stale `ThreadLocal` values lingering across requests.

System jobs can record the actor as a service account plus operation name. Do not leave actor blank or assign a fake default user.

## 15. Revision metadata is not a complete business audit event

A revision entity can store actor ID, tenant ID, timestamp, reason code, and correlation/request ID. However, it does not automatically capture:

- Who approved per workflow.
- Why a business decision was made.
- IP/device/session details per policy.
- Events sent to external systems.
- Before/after payloads in domain-specific formats.

If those details are needed, create a dedicated domain audit event table or transactional outbox. Do not stuff all business history into the revision entity.

## 16. Choosing which entities need @Audited

You do not need to mark every entity:

| Entity | Should audit? | Reason |
|---|---|---|
| `PurchaseOrder` | Yes | Needs status and value history |
| `CustomerProfile` | Selectively | Needs profile change traceability |
| `SessionToken` | Usually not in full | Secrets and high-churn data |
| `TemporaryCacheRow` | Usually no | Short-lived technical data |
| `ReferenceCountry` | Depends on requirements | Rarely changes; may need edit auditing |
| `PaymentInstruction` | Often needs strong auditing | Financial data and accountability |

Auditing everything increases storage, write amplification, and the risk of retaining sensitive data too long. Choose according to requirements and retention policies.

## 17. @NotAudited for properties that do not need history

Example:

```java
@Entity
@Audited
public class CustomerProfile {

    @Id
    private Long id;

    private String displayName;

    @NotAudited
    private String transientUiPreference;
}
```

`@NotAudited` excludes a property from audit mapping. Consider:

- If an excluded field changes, history cannot reconstruct the full state.
- Do not exclude fields merely because the audit schema is inconvenient to manage.
- Secrets/tokens should not be audited verbatim; omit them, store a fingerprint, or log a redacted event.

Audit exclusions must be documented in the design so auditors know which fields history omits.

## 18. Relationships between audited entities

Example:

```java
@Entity
@Audited
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne
    private Customer customer;
}

@Entity
@Audited
public class Customer {
    @Id
    private Long id;

    private String displayName;
}
```

Audited relations can store references/identifiers to query association history, though behavior depends on relation type and Envers mapping.

If a target entity is not audited, Envers may need appropriate target audit configuration, such as `targetAuditMode = RelationTargetAuditMode.NOT_AUDITED` in supported cases.

Do not assume marking `Order` `@Audited` automatically audits every entity reachable in the graph. Explicitly choose which entities have their own history and which references only resolve current state.

## 19. NOT_AUDITED for target reference data

For example, Order needs change auditing, whereas Country is reference data that does not need version history:

```java
@ManyToOne
@Audited(targetAuditMode = RelationTargetAuditMode.NOT_AUDITED)
private Country country;
```

This means historical Orders preserve the association to an unaudited target in this mode; when reading history, the target may resolve to its current state rather than a historical snapshot.

This suits stable reference data, yet does not suit cases where you must know "the Country label at the time the Order was created". In that case, store a snapshot label or audit the target as well.

## 20. Auditing collections and relation tables

An entity with:

```java
@ElementCollection
@CollectionTable(
    name = "order_tags",
    joinColumns = @JoinColumn(name = "order_id"))
@Column(name = "tag")
private Set<String> tags;
```

If the collection belongs to an audited entity, Envers may create a corresponding audit table for the collection/relation depending on mapping. Adding, removing, or changing elements can create a revision even when scalar fields are unchanged.

Check whether the collection needs historical state, whether the audit join table will grow rapidly, whether composite keys/unique constraints exist, whether elements have their own identities, and whether historical queries will load overly large collections.

For very large collections or rapidly changing relationships, a dedicated domain event or association entity may fit better.

## 21. Audit strategies: Default and Validity

Envers offers different audit strategies for storing and querying revisions:

| Strategy | Idea | Trade-off |
|---|---|---|
| Default | Stores an audit row per revision; looks up the version with the highest revision not exceeding the target revision | Relatively simple writes; historical lookups may require extra revision queries |
| Validity | Adds end-revision info for each version | Can speed up validity-range queries; updates the previous audit row when a new revision arrives |

In the Validity strategy, columns such as `REVEND` or corresponding timestamps can identify the validity interval of a snapshot. Exact names/settings depend on Envers version.

Choose the strategy based on workload: audit write rate, historical query rate, revisions per entity, indexes, DBMS, and retention. Do not switch strategies on an existing database merely by changing a property; migrate the audit schema and verify existing data.

## 22. Querying revisions and change types

Envers provides an audit query API:

```java
AuditReader reader = AuditReaderFactory.get(entityManager);

List<Object[]> results = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false,
        true)
    .add(AuditEntity.id().eq(orderId))
    .getResultList();
```

With `selectEntitiesOnly=false`, results typically contain tuples holding the entity snapshot, revision entity, and revision type. Read the tuple structure according to the API/version in use.

You can filter:

```java
.add(AuditEntity.revisionType().eq(RevisionType.MOD))
```

Or by revision number:

```java
.add(AuditEntity.revisionNumber().ge(100))
```

Audit queries are not current-entity queries. Do not mix `AuditEntity` predicates into ordinary JPQL queries.

## 23. Viewing who changed an entity

With a custom revision entity:

```java
List<Object[]> rows = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false,
        true)
    .add(AuditEntity.id().eq(orderId))
    .getResultList();

for (Object[] row : rows) {
    PurchaseOrder snapshot = (PurchaseOrder) row[0];
    AuditRevision revision = (AuditRevision) row[1];
    RevisionType type = (RevisionType) row[2];

    // Map snapshot + revision metadata into DTO.
}
```

This example assumes a custom revision entity is configured and the query returns tuples per the corresponding Envers API. Never return raw audit entities/revision entities directly via APIs; map to DTOs and enforce history permissions.

## 24. Envers does not automatically produce user-friendly diffs

Audit snapshots capture entity state at each revision. They do not automatically produce a business-friendly JSON diff ready for a UI.

You can compare two snapshots:

```java
PurchaseOrder before =
    reader.find(PurchaseOrder.class, id, previousRevision);

PurchaseOrder after =
    reader.find(PurchaseOrder.class, id, currentRevision);
```

Then construct a DTO:

```java
public record FieldChange(
    String field,
    String oldValue,
    String newValue
) {}
```

Diff logic needs to define which fields are exposed, how null vs empty is distinguished, formatting for enums/numbers/dates, how collection changes are represented, PII masking, and how unaudited fields are shown.

Do not compare `toString()` across entire entities; it can include proxies, sensitive fields, and unstable ordering.

## 25. Soft delete with @SoftDelete

In Hibernate ORM with built-in support (introduced in the Hibernate 6.4 line), you can declare:

```java
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.SoftDeleteType;

@Entity
@Table(name = "purchase_orders")
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "deleted")
public class PurchaseOrder {
    @Id
    private Long id;
}
```

With the `DELETED` strategy, logical true represents deleted; false represents active. `ACTIVE` inverts the column meaning according to its strategy.

`@SoftDelete` is a Hibernate-specific API, not part of standard Jakarta Persistence. Check your Hibernate runtime version, dialect, mapping placement, and restrictions in the documentation for that exact version.

## 26. Soft-delete columns and DDL

Illustrative schema:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(80) NOT NULL,
    status VARCHAR(30) NOT NULL,
    total NUMERIC(19, 2) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);
```

When calling:

```java
entityManager.remove(order);
```

Hibernate can perform a logical deletion by executing an UPDATE on the indicator instead of a physical DELETE for supported entity mappings. Actual SQL depends on version, strategy, version columns, and dialect; inspect generated SQL in integration tests.

Standard ORM queries on soft-delete-mapped entities hide deleted rows. Native SQL/JDBC written by the application must still enforce its own policy.

## 27. Soft delete prior to Hibernate 6.4

In versions without built-in `@SoftDelete`, a common legacy approach was:

```java
@Entity
@SQLDelete(
    sql = "UPDATE purchase_orders SET deleted = true WHERE id = ?")
@Where(clause = "deleted = false")
public class PurchaseOrder {
    @Id
    private Long id;
}
```

This illustrates replacing SQL DELETE and appending a fixed predicate. Annotations/capabilities may be deprecated or change across versions; verify placeholder ordering, `@Version`, associations, bulk operations, and dialects.

Do not combine multiple soft-delete mechanisms on the same entity without understanding how they interact.

## 28. Envers and soft delete can participate in the same lifecycle

Suppose:

```text
PurchaseOrder #42
  active:
    status = CONFIRMED
    deleted = false

User requests deletion
  |
  v
EntityManager.remove(order)
  |
  +-- Soft-delete mapping changes logical state
  |
  +-- Envers may record deletion revision
  |
  v
Commit
```

Points to verify for your Hibernate/Envers version:

- Whether removing through ORM creates an Envers revision.
- Whether the recorded revision type is `DEL` or another specific behavior in that integration.
- Whether the pre-deletion snapshot is fully preserved per configuration.
- Whether the `deleted` indicator itself is audited as a property, especially when managed by `@SoftDelete` rather than as an ordinary entity property.
- Whether rollback rolls back both the soft-delete update and the audit row.
- Whether restoring via SQL outside ORM creates an Envers revision; do not assume it does.

**Do not treat @SoftDelete as automatic audit history.** Write tests on your exact dependency versions to verify actual interaction, then decide whether a domain audit event is also needed.

## 29. Why test Envers + @SoftDelete together?

A test verifying only `deleted=true` in the main table does not prove audit history is correct.

A test verifying only an audit row `REVTYPE=DEL` does not prove the entity is hidden from ordinary APIs/repositories.

Verify separately:

1. Current table: row still exists and the indicator has the expected value.
2. ORM current read: deleted entity no longer appears in standard flows.
3. Audit table: revisions and snapshots match policy.
4. Historical query: pre-deletion state can be read as required.
5. Rollback: leaves neither soft-delete state nor an uncommitted audit revision.
6. Restore: current state is restored and history reflects the restore action per policy.

## 30. Designing an entity with auditing and soft delete

An illustrative entity:

```java
@Entity
@Table(name = "purchase_orders")
@Audited
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "deleted")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal total;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only draft orders can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

This is a directional example. Combining `@Version`, `@Audited`, and `@SoftDelete` must be tested on the actual Hibernate version, especially SQL update/delete statements and revision behavior.

## 31. Deleting an entity via a service

A service:

```java
@Service
public class OrderCommandService {
    private final PurchaseOrderRepository orders;

    public OrderCommandService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void delete(long id) {
        PurchaseOrder order = orders.findById(id)
            .orElseThrow(OrderNotFoundException::new);

        orders.delete(order);
    }
}
```

If the repository invokes the JPA/Hibernate remove path and the entity is configured for soft delete, Hibernate can mark it logically instead of physically deleting it. Envers integration must be tested separately as noted earlier.

Do not return a success response before the transaction commits successfully. Understand Spring transaction boundaries and proxy invocation to know when commits actually happen.

## 32. Soft delete and business statuses

Do not use `@SoftDelete` to replace every status:

| Status | Entity still accessible normally? | Meaning |
|---|---|---|
| `DRAFT` | Yes | Being drafted |
| `CONFIRMED` | Yes | Confirmed |
| `CANCELLED` | Yes | Business cancellation, still needs viewing |
| `ARCHIVED` | Depends on policy | Archived, may still require lookup |
| Soft-deleted | Usually hidden from normal ORM paths | Entity removed from active operations |

A canceled order may still need to appear in history and reports. Soft delete is typically for removing/hiding entities from active views, whereas business status describes the domain lifecycle.

If soft delete is used to represent `CANCELLED`, normal repositories might fail to load the order to inspect the cancellation reason or process a refund.

## 33. Storing deletedAt, deletedBy, and reason

A boolean indicator does not by itself record deletion time, actor, reason, or request/correlation ID.

A domain closure event can be used:

```java
@Entity
public class OrderDeletionEvent {
    @Id
    @GeneratedValue
    private Long id;

    private Long orderId;
    private String actorId;
    private String reasonCode;
    private Instant occurredAt;
    private String requestId;
}
```

The service records the event and removes the entity in the same transaction if both share the database transaction:

```java
@Transactional
public void deleteOrder(
        long id, String actorId, String reason) {

    PurchaseOrder order = orders.findById(id)
        .orElseThrow(OrderNotFoundException::new);

    deletionEvents.save(
        OrderDeletionEvent.create(
            id, actorId, reason, clock.instant()));

    orders.delete(order);
}
```

This is one design option. Envers custom revision metadata can record actor/tenant/reason across a revision; a separate domain event fits when an event schema and business-specific queries are needed. Avoid recording identical metadata in multiple places without a clear source of truth.

## 34. Restoring soft-deleted records

Deleted entities are typically hidden from standard `findById()`/repository paths in a new Session. Thus, repository lookups may not load deleted rows.

You cannot assume you can simply do:

```java
order.setDeleted(false);
repository.save(order);
```

because the indicator may be managed by Hibernate `@SoftDelete` and not mapped as a writable property.

Restore needs an authorized administrative access path, potentially using native SQL/read models or an API supported by your Hibernate version if available.

## 35. Restore and Envers history

Restore is a new state change in the present; it should not erase historical revisions.

Desired model:

```text
Revision 10: ADD    Order #42, DRAFT
Revision 14: MOD    Order #42, CONFIRMED
Revision 18: DEL    Order #42
Revision 25: restore action (revision type depends on implementation)
```

The final line is illustrative. The actual Envers revision type on restore depends on how restore is implemented and the integration/version. If restored via native SQL, Envers event listeners may not fire and no revision will be recorded automatically.

If auditing "Order restored by actor X" is mandatory, record a domain event/audit record in the same transaction, or design restore through a Hibernate-supported lifecycle path and test the resulting revision type/snapshot.

## 36. Controlled SQL restore

Example for the `DELETED` strategy with a Boolean column:

```sql
UPDATE purchase_orders
SET deleted = FALSE
WHERE id = :id
  AND deleted = TRUE;
```

This SQL is strictly a database operation. It can bypass Envers listeners, the Hibernate persistence context, optimistic version checks, L2/query cache invalidation, domain callbacks, and outbox events.

If native restore must be used:

1. Expose only through an authorized admin service.
2. Check tenant/ownership.
3. Check the affected row count.
4. Handle unique conflicts and association validity.
5. Update version/audit metadata per policy.
6. Evict/clear affected caches.
7. Record a recovery event in the same transaction if required.

For `ACTIVE` strategy or Y/N converters, SQL must adapt accordingly. Do not copy `deleted = FALSE` across every mapping.

## 37. Unique constraints and restore conflicts

Suppose an order number is allowed to be reused after deletion:

```text
Order A: number = ORD-100, deleted = true
Order B: number = ORD-100, deleted = false

Admin tries to restore A
```

Restoring A can violate an active-only unique index because B is using the same key.

Decisions:

- Disallow key reuse after soft delete.
- Allow reuse, requiring a restore conflict workflow.
- Rename the old record's business key before restoring if policy permits.
- Merge records through an audited workflow.

In PostgreSQL, an active-only unique index can be:

```sql
CREATE UNIQUE INDEX uq_active_order_number
ON purchase_orders (order_number)
WHERE deleted = FALSE;
```

This is PostgreSQL-specific. A table-wide unique constraint still includes deleted rows and has different semantics. Design per business rules, not merely restore convenience.

## 38. Relationships and cascades under soft delete

Suppose an Order has OrderLines:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true)
private List<OrderLine> lines;
```

Deleting Order can cascade remove to children per mapping. However:

- Parent having `@SoftDelete` does not automatically guarantee children also soft-delete.
- Children without soft-delete mappings can be physically deleted when remove cascades.
- Children with `@Audited` and Envers may produce separate revisions if lifecycle events are handled.
- `orphanRemoval=true` is a lifecycle rule separate from soft-delete policy.
- Database `ON DELETE CASCADE` does not fire simply because a parent receives an indicator UPDATE.

Decide the lifecycle of each entity. For `OrderLine` as transactional document data, you may need to retain history independently and avoid cascading physical deletes.

## 39. Envers and cascade auditing

When an aggregate changes:

```text
Order #42
  |
  +-- status changes
  |
  +-- OrderLine #1 quantity changes
  |
  +-- OrderLine #2 removed
```

Envers can record revisions for audited entities/relations participating in the change. However, auditing a parent does not automatically audit every child unless the child is configured accordingly.

Check which parent/child entities carry `@Audited`, whether associations are audited, whether collection tables have separate audit tables, whether cascade remove matches aggregate lifecycle, and how child changes create revisions.

A single transaction can share the same revision number across multiple audited entity changes; do not assume every audit row has a distinct revision.

## 40. Auditing and soft delete in multi-tenancy

If the primary table has `tenant_id`, the audit design must preserve tenant scope:

```text
purchase_orders
  tenant_id | id | status | deleted

purchase_orders_AUD
  tenant_id | id | REV | REVTYPE | status | ...

REVINFO / custom revision
  REV | timestamp | actor | tenant
```

Exact columns/keys depend on Envers mapping and ID strategy. Crucially:

- Audit APIs must restrict by tenant.
- Revision metadata must take tenant from an authorized context.
- Do not filter only by entity ID if IDs can collide across tenants.
- Native SQL against audit tables must include tenant predicates.
- Custom revision metadata does not replace row-level tenant isolation.

With schema-per-tenant/database-per-tenant, audit tables must be migrated/provisioned alongside tenant schemas/databases and routed through the right Session.

## 41. History queries also handle sensitive data

Audit tables can contain old values that the current entity has modified or deleted:

```text
Current customer email: new@example.test
Historical email: old@example.test
```

A user authorized to view a current profile is not necessarily authorized to view historical snapshots. Audit APIs need dedicated history authorization, tenant/ownership checks, field-level masking, pagination/retention, and access logging for reading audit records if policy requires.

Do not expose `AuditReader` directly through controllers or let clients pass arbitrary revision/entity IDs without permission checks.

## 42. Envers does not automatically satisfy privacy erasure

When a user requests data deletion:

- The current entity may be soft-deleted.
- Envers audit rows still retain prior values.
- Custom revision entities may store actor/tenant/request metadata.
- Logs, backups, replicas, search indexes, and outboxes may still hold data.

Therefore, identify which data must be retained for legal/accounting obligations, which can be anonymized, whether audit history can be purged after retention, whether minimal non-PII records must remain, and how backup expiration handles erasure requests.

Never promise "completely erased" just because the current row was marked deleted.

## 43. Anonymization and audit snapshots

Suppose `Customer` has name, email, phone, and tax identifier. If policy requires anonymizing PII while keeping Order audit history, decide how to handle audit snapshots containing old PII.

Options:

- Anonymize current rows and corresponding fields in audit rows.
- Exclude certain secrets/PII fields from auditing from the outset.
- Store tokenized references instead of raw data if the business allows.
- Keep masked data in a separate audit projection.
- Purge all historical data after the legal retention period.

Modifying audit tables directly can affect historical provability. This is a compliance/domain decision requiring migrations/audit records of the anonymization operation and an approved policy.

## 44. Retention for business tables and audit tables

| Data store | Question |
|---|---|
| Current business table | How long are soft-deleted rows retained? |
| Envers audit tables | How long are revisions retained? |
| Revision metadata | How long is actor/tenant metadata retained? |
| Domain audit/event tables | Do they have independent retention? |
| Outbox/inbox | When are event payloads purged? |
| Search/cache | When are they invalidated/deleted? |
| Backups/replicas | What are expiration limits and restore policies? |

If only the main table is purged while audit tables are kept indefinitely, data can persist inside historical snapshots.

If audit tables are purged before current rows, the ability to explain historical changes becomes limited. Define retention per data class and document the decision.

## 45. Audit table growth and indexing

Envers adds write workload: every entity change can generate an audit row, collection changes can generate multiple audit rows, the revision table grows with revisions, and indexes are needed for history queries.

Common queries:

```text
History of one order:
  WHERE id = ?
  ORDER BY REV

Entities changed in revision:
  WHERE REV = ?

Revision range:
  REV >= ? AND REV <= ?
```

Appropriate indexes depend on audit strategy and DBMS. The composite key `(id, REV)` can serve some entity history queries; an index on `REV` can support revision-centric lookups. Measure execution plans on real data.

Do not automatically index every audit column; each index increases insert cost and storage.

## 46. Schema migration when enabling Envers

A safe procedure:

1. Select entities/relations to audit.
2. Run schema generation on your exact Hibernate/Envers version in dev to inspect audit table shapes.
3. Review table/column names, types, keys, indexes, and FKs.
4. Write Flyway/Liquibase migrations for the audit tables.
5. Deploy the schema beforehand or in a rollout compatible with the application.
6. Enable Envers in the application.
7. Verify audit revisions on insert/update/delete.
8. Verify rollbacks and historical queries.

Do not use `ddl-auto=update` in production to create audit tables unreviewed.

## 47. Migration when entities already have data before enabling auditing

Enabling Envers today does not retroactively create historical snapshots for past changes.

```text
Order #42 existed before Envers was enabled.

Revision 100:
  first audited update

Audit history can begin at revision 100.
It does not prove the original state at creation time.
```

If a baseline snapshot is needed:

- Design an intentional audit-row backfill migration.
- Or explicitly store a "history starts at" marker.
- Never fabricate old revision dates without verifiable source data.
- Inform audit consumers that history prior to feature enablement is incomplete.

Manual audit-table backfills must adhere to Envers schema and revision semantics; this is a specialized migration, not an arbitrary INSERT.

## 48. Useful Envers configuration

Some settings you may encounter:

```properties
spring.jpa.properties.org.hibernate.envers.audit_table_suffix=_AUD
spring.jpa.properties.org.hibernate.envers.revision_field_name=REV
spring.jpa.properties.org.hibernate.envers.revision_type_field_name=REVTYPE
```

Property names and support must be verified against your Envers version. You can configure audit table naming, default schema, revision table, and audit strategy.

Do not rename audit columns once data exists without writing synchronized migrations for both the application and history-querying tooling.

## 49. Field-level auditing control

You can mark an entire entity audited and exclude specific fields:

```java
@Entity
@Audited
public class UserProfile {
    @Id
    private Long id;

    private String displayName;

    @NotAudited
    private String passwordHash;
}
```

For secret credentials, it is generally better not to store raw secrets in audit tables. If proving a password changed is required, audit a `PASSWORD_CHANGED` event without storing the old hash or password.

Audit field selection should be reviewed with security/privacy teams when sensitive data is involved.

## 50. Recording the reason for changes

A requirement to "record who changed what and why" has two parts:

- Envers stores entity snapshots and revision metadata.
- Application commands supply the reason/business context.

Example command:

```java
public record ChangeOrderStatusCommand(
    long orderId,
    OrderStatus newStatus,
    String reasonCode
) {}
```

Service:

```java
@Transactional
public void changeStatus(ChangeOrderStatusCommand command) {
    AuditContext.setReasonCode(command.reasonCode());
    PurchaseOrder order = orders.findById(command.orderId())
        .orElseThrow(OrderNotFoundException::new);
    order.changeStatus(command.newStatus());
}
```

This is illustrative code. If the revision listener reads context at flush/commit, the context must still exist when Envers creates the revision. Clearing context immediately when the method body ends can be too early depending on flush timing. Manage context at the appropriate transaction boundary/transaction synchronization, or record an explicit domain event to avoid losing the reason.

Do not trust client-supplied reasons when business rules require controlled reason codes; validate against allowlists and permissions.

## 51. Transaction boundaries for Envers

Example:

```java
@Transactional
public void confirmOrder(long id) {
    PurchaseOrder order = orders.findById(id)
        .orElseThrow(OrderNotFoundException::new);
    order.confirm();
}
```

When the transaction commits, Hibernate flushes changes and Envers can write the corresponding revision.

```text
BEGIN
  UPDATE purchase_orders ...
  INSERT INTO purchase_orders_AUD ...
  INSERT INTO audit_revision ...
ROLLBACK
```

Changes sharing the same transaction resource must roll back together. If auditing goes through a different service/database rather than local Envers tables, the consistency problem changes and requires outbox/distributed workflows.

Do not invoke an audit repository in a `REQUIRES_NEW` transaction merely to "guarantee logs always exist" without deciding whether you actually want to audit a rolled-back business change.

## 52. Do not confuse Envers with out-of-transaction event logs

Envers records entity state history tied to the transaction lifecycle. It does not publish Kafka messages or send notifications after commit.

If you need:

```text
Order status changed
  -> persist entity
  -> Envers audit revision
  -> publish OrderConfirmed event
```

then event publishing needs its own consistency strategy, such as transactional outbox. Do not publish messages before commit and let consumers act on rolled-back state.

| Envers | Outbox |
|---|---|
| Entity snapshot history | Messages/events to deliver to other systems |
| Historical revision queries | Relay/retry/consumer delivery |
| ORM event integration | Application/domain event contracts |
| Does not publish messages itself | Relayed to a broker |

## 53. Testing Envers across multiple transactions

Do not make all changes inside one transaction when testing multiple revisions.

Example:

```java
Long id = tx.execute(status -> {
    PurchaseOrder order = new PurchaseOrder();
    order.setOrderNumber("ORD-42");
    order.setStatus(OrderStatus.DRAFT);
    order.setTotal(new BigDecimal("100.00"));
    entityManager.persist(order);
    entityManager.flush();
    return order.getId();
});

tx.executeWithoutResult(status -> {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);
    order.setStatus(OrderStatus.CONFIRMED);
});

tx.executeWithoutResult(status -> {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);
    order.setTotal(new BigDecimal("125.00"));
});
```

This is a pseudo integration test using `TransactionTemplate`; each `execute` must run in an independent transaction. `EntityManager` injection/helpers must fit the test setup.

Then use `AuditReader` to verify revisions and historical snapshots. Never keep a single persistence context across steps and think you verified independent DB history.

## 54. Testing rollback

Tests must prove a failed transaction leaves no committed revision:

```java
assertThrows(RuntimeException.class, () ->
    tx.executeWithoutResult(status -> {
        PurchaseOrder order =
            entityManager.find(PurchaseOrder.class, id);
        order.setStatus(OrderStatus.CANCELLED);
        entityManager.flush();
        throw new RuntimeException("force rollback");
    }));
```

In a new transaction, verify the current entity retains its pre-transaction state, the revision list does not include the rolled-back change, and no rolled-back rows remain in audit tables.

This test is crucial if a service uses multiple repositories, custom revision metadata, or event tables.

## 55. Testing @SoftDelete

A test must verify both database state and ORM visibility:

```java
Long id = tx.execute(status -> {
    PurchaseOrder order = new PurchaseOrder(...);
    entityManager.persist(order);
    entityManager.flush();
    return order.getId();
});

tx.executeWithoutResult(status -> {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);
    entityManager.remove(order);
});

Boolean deleted = jdbcTemplate.queryForObject(
    "select deleted from purchase_orders where id = ?",
    Boolean.class,
    id);

assertEquals(Boolean.TRUE, deleted);

Boolean visible = tx.execute(status ->
    entityManager.find(PurchaseOrder.class, id) != null);

assertEquals(Boolean.FALSE, visible);
```

This example assumes the `DELETED` strategy, a Boolean column `deleted`, proper entity mapping, and transaction helpers. Read via ORM in a new transaction to avoid stale first-level cache.

## 56. Testing Envers and soft delete together

An integration test should include these steps:

1. Persist Order and commit.
2. Read the creation revision and confirm the `DRAFT` snapshot.
3. Update status to `CONFIRMED` and commit.
4. Soft-delete via `EntityManager.remove()` and commit.
5. Confirm the current row still exists and the indicator changed.
6. Confirm normal ORM repositories no longer return the row.
7. Call `AuditReader.getRevisions()` to retrieve history.
8. Inspect the deletion revision type/snapshot on your specific version.
9. Use audit `find()` at the pre-deletion revision to confirm historical state.
10. Roll back another delete operation and confirm no committed audit revision exists.

Do not hardcode `REVTYPE=DEL` for built-in soft delete until an integration test confirms the actual behavior of your dependency stack.

## 57. Testing revision metadata

When using a custom revision entity, confirm the actor ID comes from the authenticated principal/service account, the tenant ID matches the transaction, the reason code is attached when the revision is created, background jobs do not inherit a prior request's context, and secrets/raw tokens are never written to revision metadata.

Interleave two tenants and two actors in a thread pool to catch `ThreadLocal` leakage.

## 58. Testcontainers with the target DBMS

Envers audit tables, composite keys, Boolean indicators, partial indexes, and SQL dialects can all vary across DBMSs. H2 tests do not prove production schemas are right.

PostgreSQL Testcontainers example:

```java
@Testcontainers
@SpringBootTest
class OrderAuditIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_test");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

This is a skeleton; add dependencies/imports, Flyway/Liquibase migrations, and test methods. Use the production DBMS major version if behavior is version-dependent.

## 59. History-viewing APIs should return DTOs

Do not return audit entities or Envers tuples directly:

```java
public record OrderRevisionResponse(
    Long orderId,
    Number revision,
    Instant changedAt,
    String actorId,
    String tenantId,
    String revisionType,
    String status,
    BigDecimal total
) {}
```

The service queries history, checks authorization, maps each tuple to a DTO, and paginates/limits. If history contains PII, mask fields according to role.

The API might look like:

```text
GET /api/orders/{id}/history
GET /api/orders/{id}/history/{revision}
POST /api/orders/{id}/restore
```

This is an illustrative API shape. Restore is a command with side effects and separate permissions; never use `GET` to mutate state.

## 60. Audit queries and pagination

An entity may accumulate thousands of revisions. Avoid loading all revisions and snapshots into memory when an endpoint displays only the 20 latest revisions.

You can use Envers audit queries with ordering/restrictions per your API version and paginate by revision. For heavy workloads, consider a dedicated repository/read model for audit history.

Pagination must be stable: order explicitly by revision, use revision number as cursor if suitable, avoid sorting solely by timestamp when revisions happen close together, and inspect query plans/indexes.

## 61. How do audit history and soft delete affect search?

Current repositories typically return only active entities when soft delete is configured:

```java
orders.findAll();
```

Audit queries are the history read path:

```java
reader.getRevisions(PurchaseOrder.class, id);
```

Do not use audit tables to serve active order lists. Do not use current repositories to find deleted records when mappings intentionally hide them.

| Use case | Data access |
|---|---|
| List of active orders | Current entity repository/projection |
| Details of an active order | Current entity query |
| Change history | Envers `AuditReader`/query |
| List of deleted items for admins | Authorized admin read model/query |
| Restore | Dedicated command service |
| Purge/retention | Controlled maintenance job |

## 62. Admin read path for deleted records

Because soft-delete mappings hide rows, admin screens may need access to deleted data via a separate path:

- Native SQL with tenant/authorization predicates.
- A database view dedicated to admin/reporting.
- A read model updated by deletion events.
- A Hibernate/version-specific mechanism if the provider supports include-deleted behavior.

Do not add an `includeDeleted=true` query parameter to public endpoints without permission checks. Deleted data can be even more sensitive than current data.

## 63. Handling restore in a controlled service

Workflow:

```text
Admin request
    |
    v
Authorize RESTORE_ORDER for tenant
    |
    v
Load deleted row via admin read path
    |
    v
Check restore window / legal hold
    |
    v
Check unique keys and relationships
    |
    v
Restore indicator in controlled transaction
    |
    +-- Write recovery event
    +-- Record audit metadata
    +-- Evict affected caches
    |
    v
Commit
    |
    v
Verify current ORM visibility
```

If using native SQL restore, Envers will not necessarily write a revision. A domain recovery event can serve as the history source for the restore. If restore must generate an Envers revision, design an execution path observed by Envers and verify it with tests.

## 64. Purge jobs must handle both current and audit data

Retention example:

```text
Soft-deleted for 30 days
   |
   +-- Restore requested? -> controlled restore
   |
   +-- Legal hold? -> retain
   |
   +-- Retention expired
           |
           v
     Anonymize/purge policy
           |
           +-- Current tables
           +-- Envers audit tables
           +-- Domain audit/event data
           +-- Search/cache/outbox as applicable
```

Purge jobs must account for dependency order and FKs. With Envers, audit rows may not be cascade-deleted by the database alongside current rows; a dedicated retention process by entity ID/revision policy is needed.

Do not delete audit rows with a blanket `DELETE` without considering entity relations and compliance record requirements.

## 65. Comparing Envers, soft delete, and domain event logs

| Criterion | Envers | Soft delete | Domain event log |
|---|---|---|---|
| Goal | Entity state history | Hide entities from active flows | Record business events |
| Field snapshots | Yes, per audited mapping | No | Depends on event payload |
| Marks deleted | Can record deletion revision via supported lifecycles | Yes | May emit Deleted event |
| Who changed | Custom revision metadata | No automatic actor | Event actor field |
| Business reason | Custom/separate metadata | Not included automatically | Can be a primary field |
| Query as-of revision | Built-in API | No | Must replay/project events |
| Restore | Separate workflow | Can flip state per policy | New restore event |
| Publish integration event | Does not do itself | No | Can combine with outbox |
| Retention | Separate audit policy | Current row policy | Separate event retention |

All three mechanisms can coexist when each has a well-defined purpose and retention policy.

## 66. When is Envers not the right choice?

Consider alternatives if:

- Event sourcing is needed with events as the source of truth.
- Every SQL writer must be audited, including ETL/JDBC outside Hibernate.
- Tamper-evident/cryptographic integrity proofs are required.
- Highly detailed actor/reason/approval workflows must be captured.
- Data mutates at extreme rates making snapshot auditing too expensive.
- History across multiple databases/services is needed as one business timeline.

Envers is useful for entity history inside Hibernate, not an organization-wide audit system for every data source.

Envers can be combined with database auditing, domain event logs, CDC, or outbox depending on requirements.

## 67. When should you not use soft delete?

Do not default to soft delete if:

- Rows are ephemeral data with no restore requirement.
- Database policy requires immediate physical deletion.
- Foreign keys/unique constraints make deleted rows cause excessive conflicts.
- Entity lifecycle is really a business status such as `CANCELLED`/`SUSPENDED`.
- Every query/report must read both active and deleted rows, negating visibility rules.
- Hard delete/anonymization rules exist where soft delete would create confusion.

Hard delete can be the right choice when data does not need retention and FK/retention policies are resolved.

## 68. Architectural decisions by requirement

| Requirement | Suggested design |
|---|---|
| Only need to hide from lists | Soft delete may suffice |
| Need time-limited restore | Soft delete + admin restore workflow |
| Need to know who edited which field | Envers + custom revision metadata or domain audit |
| Need history of business changes | Domain events/audit records; Envers can supplement |
| Need both history and restore | Envers + soft delete + tested integration |
| Need PII erasure after retention | Anonymization/purge across current + audit + copies |
| Need to audit SQL outside Hibernate | DB audit/CDC or mechanism covering all writers |
| Need events sent to other services | Transactional outbox, not Envers alone |
| Need cross-service history | System-level event/audit architecture |

## 69. End-to-end workflow: updating an order

Suppose staff confirms an order:

```java
@Transactional
public void confirmOrder(
        long id, String actorId, String tenantId) {

    AuditContext.set(actorId, tenantId, "ORDER_CONFIRMED");
    PurchaseOrder order = orders.findById(id)
        .orElseThrow(OrderNotFoundException::new);
    order.confirm();
    outbox.save(OrderConfirmedEvent.from(order));
}
```

The snippet highlights ordering, though it is not yet a complete implementation of context cleanup: if Envers creates the revision at flush/commit after the method body ends, clearing context right here could be too early. Manage context at the appropriate transaction boundary/transaction synchronization, or store actor/reason in a mechanism with an explicit lifecycle.

Expected outcome:

1. Current Order status changes to `CONFIRMED`.
2. Envers writes a revision in the same transaction.
3. Revision metadata contains the right actor/tenant/reason.
4. Outbox event is written in the same transaction.
5. After commit succeeds, the relay publishes the event.

If commit fails, current state, Envers rows, and outbox rows all roll back together when sharing the local transaction.

## 70. End-to-end workflow: deleting an order

Command:

```java
@Transactional
public void deleteOrder(
        long id, String actorId, String reasonCode) {

    PurchaseOrder order = orders.findById(id)
        .orElseThrow(OrderNotFoundException::new);

    deletionEvents.save(
        OrderDeletionEvent.create(
            id, actorId, reasonCode, clock.instant()));

    orders.delete(order);
}
```

Results to verify:

- Does the current table row remain or get physically deleted?
- How does the `deleted` indicator change?
- Do current repository reads hide the row?
- Which Envers revision and revision type are created?
- Which fields does the audit snapshot keep?
- Does the deletion event carry actor/reason?
- Does rolling back the transaction remove both the event and the revision?

Never conclude solely from annotations. Integration tests are the proof for a specific combination of Hibernate/Envers versions and mappings.

## 71. End-to-end workflow: restore

Restore is an administrative command:

```java
public record RestoreOrderCommand(
    long orderId,
    String tenantId,
    String actorId,
    String reasonCode
) {}
```

Workflow:

1. Authenticate admin and verify `RESTORE_ORDER` permission.
2. Read deleted row via an admin path with tenant predicates.
3. Check retention window/legal hold.
4. Check unique constraints/association targets.
5. Execute restore through the designed mechanism.
6. Record a recovery event and audit metadata.
7. Synchronize caches/search/read models.
8. Commit and verify the current repository sees the entity.

If restoring via SQL, do not claim Envers recorded a revision unless tests prove it. A domain recovery event can provide supplemental evidence of the restore action.

## 72. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using Envers instead of soft delete | Current queries still see the entity or physical delete runs | Separate audit history and visibility |
| Using soft delete instead of auditing | Unknown old values/who edited | Envers/domain audit |
| Assuming `@Audited` audits every writer | JDBC/ETL can bypass listeners | DB audit/CDC or standardize writers |
| Assuming `@SoftDelete` always emits Envers `DEL` | Revision behavior depends on integration/version | Test exact stack |
| Restoring via native SQL and ignoring cache | Stale session/cache | Evict/clear and transaction policy |
| Auditing all fields including secrets | Risk of retaining secrets long-term | `@NotAudited`/redacted events |
| Purging only current tables | PII lingers in audit tables | Apply retention across all data copies |
| Audit API returning tuples directly | Exposes fields/unstable contract | Audit DTO + authorization |
| Enabling `ddl-auto=update` for audit tables | Unreviewed production schemas | Controlled migrations |
| No baseline when enabling Envers | Old history misunderstood | Document history start/backfill |
| Treating a revision as an HTTP request | Wrong transaction model | Understand revisions per audit transaction |
| Putting reason in `ThreadLocal` and clearing early | Revision listener misses metadata | Keep context until flush/commit |
| Blindly cascading soft delete | Children physically deleted or lose history | Define lifecycle per entity |
| Ignoring unique constraints on restore | Restore fails or duplicates business keys | Restore conflict workflow |

## 73. Requirements evaluation checklist

- [ ] Which entities need auditing and why?
- [ ] Which fields are excluded from auditing due to secrets/PII?
- [ ] Are historical snapshots or business events needed?
- [ ] Are actor, tenant, reason, and request ID needed?
- [ ] Do revisions share transactions with business updates?
- [ ] Is deletion a cancel/status change, soft delete, or hard delete?
- [ ] Who may restore and within what time window?
- [ ] How does restore handle unique conflicts/relations?
- [ ] Which roles may read audit history?
- [ ] What is retention for current rows, audit rows, outboxes, logs, and backups?
- [ ] Do native SQL/ETL writers bypass Envers?
- [ ] Is there multi-tenancy and audit isolation?
- [ ] Is there a baseline migration for pre-Envers data?
- [ ] Are there Envers + soft delete integration tests on the target DBMS?

## 74. Decision diagram: history, soft delete, or both?

```text
                    Deletion or change-tracking requirement
                                  |
                                  v
                   Need old values / who edited?
                           /              \
                         YES               NO
                          |                 |
                          v                 v
                       Envers          Need to keep rows for
                   or domain audit     restore / hide from
                          |            current queries?
                          |              /        \
                          |            YES         NO
                          |             |           |
                          |             v           v
                          |        Soft delete   Hard delete
                          |             |        per policy
                          +-------------+
                                |
                                v
                   Need both history and restore?
                                |
                                v
                    Envers + soft delete mapping
                    + tested lifecycle integration
                                |
                                v
                   Need purge/anonymize after retention?
                                |
                                v
                   Policy for current + audit + copies
```

## 75. Summary

Hibernate Envers and soft delete solve two different parts of the data lifecycle. **Envers** records revisions to query entity history: who changed it (with custom revision metadata), which revision occurred, and state at a point in time. **Soft delete** keeps the row while marking the entity inactive so standard ORM queries hide it. **Physical purge/anonymization** is a separate step for retention and privacy compliance.

When combining them, verify your exact Hibernate/Envers versions and mappings: what revision `@SoftDelete` produces, which `REVTYPE`, which snapshots are retained, whether the indicator is audited, and whether rollback removes the audit row. Restoring via native SQL can bypass Envers listeners, optimistic versions, and cache invalidation; use a recovery event or a verified lifecycle path.

An operational design requires trustworthy revision metadata, authorized audit DTOs/APIs, tenant isolation, unique/FK rules, migrations for audit tables, indexes, retention for both current and historical data, and integration tests on a real DBMS.

**Principle to remember:** use Envers to answer "how did it change", soft delete to answer "is it still active", and retention/purge to answer "until when is the data allowed to be stored". Combine them only after requirements for all three questions are clear.
