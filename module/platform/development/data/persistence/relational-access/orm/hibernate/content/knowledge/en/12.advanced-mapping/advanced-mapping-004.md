# `@Immutable` for Entities or Collections and Its Guarantee Limits

In Hibernate ORM, `@Immutable` is a Hibernate-specific annotation used to declare that a mapped object **should not be updated via the corresponding state-management mechanism**. It commonly appears on entities representing reference data, unmodifiable historical records, reports read from SQL views, or collections whose membership is fixed after initialization.

The most important point is that **`@Immutable` behaves differently depending on where the annotation is placed**:

- **On an entity:** modifying properties of a managed entity in memory is typically **ignored by Hibernate during synchronization**, emitting no `UPDATE` and **not throwing an exception automatically** just for setting the field.
- **On a collection:** adding or removing elements from a persistent collection marked immutable causes Hibernate to **detect the mutation and throw `HibernateException`**.
- **On a basic property:** Hibernate may ignore changes to that specific property during dirty checking.
- **On a type/converter:** the annotation can describe immutability of a **Java value** for copying and change-detection mechanisms, which does not mean every entity using that type is read-only.

`@Immutable` **is not a database constraint, does not make Java objects immutable, is not an authorization mechanism, and does not replace business rules**. This lesson explains how to use it, what the annotation guarantees, and the gaps that must be protected at other layers.

## 1. Distinguish Multiple Meanings of "Immutable"

In an application with Hibernate, the word *immutable* can refer to four different things:

| Concept | Question Asked | Example |
| --- | --- | --- |
| **Immutable Java object** | Can code alter the object's state after creation? | `String`, value object without setters, `record` in many scenarios |
| **ORM immutable mapping** | Does Hibernate track and write changes to the database via the entity/collection mapping? | `org.hibernate.annotations.Immutable` |
| **Database read-only** | Does the database allow a SQL `UPDATE`/`DELETE`? | Non-updatable view, read-only privileges, blocking trigger |
| **Business immutability rule** | Does business logic allow modifying/deleting data at a given point? | Issued invoices may not be edited |

An entity can declare `@Immutable` while still having public setters; setters still assign values on the Java object. Conversely, a Java class without setters does not guarantee database data is protected from SQL sent by other tools.

### 1.1. Scope of Effect

```text
                          JAVA APPLICATION
                         ┌─────────────────────┐
                         │ Entity / Collection │
                         │ @Immutable          │
                         └──────────┬──────────┘
                                    │
                     Hibernate Session / EntityManager
                     ├─ dirty checking
                     ├─ flush & SQL scheduling
                     └─ collection synchronization
                                    │
                       JDBC / Executed SQL
                                    │
                         DATABASE / TABLE
                         ├─ account privileges
                         ├─ PK/FK/CHECK/trigger
                         └─ transaction / audit
```

`@Immutable` primarily operates at the **Hibernate mapping and persistence context layer**. Direct SQL statements or another application connecting to the database can bypass this layer.

## 2. Proper Annotation Declaration

Import:

```java
import org.hibernate.annotations.Immutable;
```

This is a **Hibernate-specific annotation**, not `jakarta.persistence.Immutable`. Annotations like `@Entity`, `@Id`, `@ElementCollection`, and `@OneToMany` still belong to `jakarta.persistence.*` in modern Jakarta Persistence versions.

You can place `@Immutable` on:

```java
// Entity
@Entity
@Immutable
class LookupValue {
    // ...
}

// Entity collection
@ElementCollection
@Immutable
private Set<String> labels;

// Single attribute
@Immutable
private String sourceSystem;
```

In Hibernate documentation and Javadocs, the annotation's meaning varies by target type. Do not write helpers or conventions assuming **every usage of `@Immutable` throws an exception on modification**.

In particular, `@Immutable` on an entity and `@Immutable` on a collection have **different error-reporting mechanisms**.

## 3. `@Immutable` on an Entity: State Changes Are Ignored

Example of an entity storing historical events:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.Immutable;

import java.time.Instant;
import java.util.Objects;

@Entity
@Immutable
@Table(name = "audit_events")
public class AuditEvent {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "event_type", nullable = false, length = 80)
    private String eventType;

    @Column(name = "occurred_at", nullable = false)
    private Instant occurredAt;

    @Column(name = "message", nullable = false, length = 500)
    private String message;

    protected AuditEvent() {
        // Constructor for Jakarta Persistence.
    }

    public AuditEvent(String eventType, Instant occurredAt, String message) {
        this.eventType = Objects.requireNonNull(eventType);
        this.occurredAt = Objects.requireNonNull(occurredAt);
        this.message = Objects.requireNonNull(message);
    }

    public Long getId() {
        return id;
    }

    public String getMessage() {
        return message;
    }

    // Intentionally exposes a mutating method to demonstrate @Immutable's limits.
    public void changeMessageInMemory(String newMessage) {
        this.message = Objects.requireNonNull(newMessage);
    }
}
```

Suppose the following row already exists:

```sql
INSERT INTO audit_events(id, event_type, occurred_at, message)
VALUES (10, 'LOGIN', CURRENT_TIMESTAMP, 'User logged in');
```

Reading and modifying inside a transaction:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    AuditEvent event = em.find(AuditEvent.class, 10L);
    event.changeMessageInMemory("Changed in memory");

    System.out.println(event.getMessage());
    // "Changed in memory"

    em.flush();
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

For an `@Immutable` entity, Hibernate **does not schedule an `UPDATE` just because `message` changed on the managed instance**. Therefore:

```text
In Java object (same persistence context):
    event.getMessage() == "Changed in memory"

In database row after transaction:
    message == "User logged in"
```

This is **behavior to be aware of**, not a mechanism to shield the application from code calling setters. The entity has mutated in memory even though database data did not change. Hibernate does not automatically restore the old value right after `flush()`.

### 3.1. "Does Not Throw" Is Different from "Forbids Editing"

`@Immutable` on an entity can introduce a subtle logic bug:

```java
AuditEvent event = em.find(AuditEvent.class, 10L);
event.changeMessageInMemory("Approved");

// Application thinks update succeeded because no exception was thrown.
// Other requests still read "User logged in" from the database.
```

If business logic needs to **fail immediately when an edit is attempted**, design the domain API without mutators, or put explicit validation/authorization in place. `@Immutable` does not replace operation checks in services.

### 3.2. Why Can Hibernate Optimize Performance?

For ordinary entities, the persistence context retains loaded state to compare against current state on flush (**dirty checking**). For immutable entities:

- Hibernate does not need to perform basic-property dirty checking as with mutable entities.
- Hibernate does not need to keep the full loaded-state snapshot for that purpose.
- With many read-only entities loaded in the same persistence context, this can reduce memory usage and flush overhead.

This is a **conditional** optimization depending on entity count and workload. You cannot assume adding `@Immutable` cuts execution time by a fixed percentage, speeds up SQL SELECTs, or stops the database from reading data.

## 4. Persisting New and Removing Immutable Entities

`@Immutable` **does not mean only `SELECT` is allowed**. Under ORM semantics, immutable entities can still be created and deleted through lifecycle operations when mapping, database, and other rules permit; what is disabled is **updating the state of a managed entity**.

For example:

```java
AuditEvent event = new AuditEvent(
    "PAYMENT_RECEIVED",
    Instant.now(),
    "Payment was received"
);

em.persist(event); // Can INSERT a new entity.
```

If an audit history must be **append-only and non-deletable**, `@Immutable` **is not enough**. You must design repository/service methods, DB permissions, FKs, retention policies, and dedicated audit trails. `EntityManager.remove(event)` is not turned into an impossible operation by `@Immutable` under all circumstances.

Distinguish:

| Operation | `@Immutable` Entity |
| --- | --- |
| `new` + `persist()` | Can INSERT if the entity is new and DB permits |
| `find()` / query | Reads entity normally |
| Reassign managed field + `flush()` | Entity state changes are typically ignored, no UPDATE |
| `remove(managedEntity)` | Can DELETE per lifecycle and constraints |
| `refresh()` | Can reload DB state per API semantics |
| Native SQL from another app | Annotation does not prevent it |

Exceptions raised by constraints, transactions, or drivers are not proof that `@Immutable` enforces access control.

## 5. Should an Immutable Entity Have Public Setters?

Hibernate does not require a class to have no setters when declared `@Immutable`. However, from a domain design standpoint, if state truly must not be edited, restrict the API:

```java
@Entity
@Immutable
public class CountryCode {

    @Id
    private String code;

    @Column(nullable = false)
    private String displayName;

    protected CountryCode() {
    }

    public CountryCode(String code, String displayName) {
        this.code = code;
        this.displayName = displayName;
    }

    public String getCode() {
        return code;
    }

    public String getDisplayName() {
        return displayName;
    }

    // No setters to modify code or displayName.
}
```

Objects loaded by Hibernate are still Java objects; reflection, another framework, or an accidentally added method can still alter object state. Therefore, **restricting at the API** communicates domain intent to developers, while **restricting at the DB** protects data from non-ORM write paths.

### 5.1. Should You Use `final`?

You do not need to make the entire class or all fields `final` to use `@Immutable`. Under portable Jakarta Persistence entity rules, regular entity classes should not be `final` and persistent fields should not be `final`; Hibernate proxies/lazy loading also have restrictions around `final` classes or methods.

If you want a **strictly immutable Java value object**, use a dedicated value type at the domain layer and map it via `@Embeddable`, a converter, or an ORM-supported approach. Do not confuse `@Immutable` with Java language `record`/immutable object constructs.

## 6. Immutable Entities in an Inheritance Hierarchy

Hibernate Javadocs specify that when an entity belongs to **a mapped inheritance hierarchy**, `@Immutable` must be placed on the **root entity** of that hierarchy and applies to subtypes as well.

For example:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@Immutable
public abstract class HistoricalRecord {
    @Id
    private Long id;
}

@Entity
public class HistoricalLogin extends HistoricalRecord {
    private String loginDevice;
}
```

With this design, entities in the hierarchy are treated as immutable per the root declaration. If you only want certain attributes of a subtype not to be updated, consider `@Immutable` on those specific attributes; **do not arbitrarily put `@Immutable` on a subclass expecting to change mutability for that subclass alone**.

Existing systems must review the inheritance mapping and actual update policies before placing the annotation on the root, because it can disable updates for **all subtypes**.

## 7. `@Immutable` on a Collection: Adding/Removing Elements Throws an Error

This is the most important behavioral difference compared to entities.

Example where an owner has a fixed set of permissions assigned upon creation:

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;
import org.hibernate.annotations.Immutable;

import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "policy_snapshots")
public class PolicySnapshot {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "policy_name", nullable = false)
    private String policyName;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "policy_snapshot_permissions",
        joinColumns = @JoinColumn(name = "snapshot_id")
    )
    @Column(name = "permission_code", nullable = false)
    @Immutable
    private Set<String> permissions = new HashSet<>();

    protected PolicySnapshot() {
    }

    public PolicySnapshot(String policyName, Set<String> permissions) {
        this.policyName = Objects.requireNonNull(policyName);
        this.permissions.addAll(Objects.requireNonNull(permissions));
    }

    public Long getId() {
        return id;
    }

    public Set<String> getPermissions() {
        return java.util.Collections.unmodifiableSet(permissions);
    }
}
```

Permissions are set when the snapshot is created, after which the collection must not change via Hibernate. Database relation:

```sql
CREATE TABLE policy_snapshots (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    policy_name VARCHAR(255) NOT NULL
);

CREATE TABLE policy_snapshot_permissions (
    snapshot_id BIGINT NOT NULL,
    permission_code VARCHAR(255) NOT NULL,
    PRIMARY KEY (snapshot_id, permission_code),
    FOREIGN KEY (snapshot_id) REFERENCES policy_snapshots(id)
);
```

This is illustrative DDL; constraint names and identity syntax can vary by database.

### 7.1. Initializing the Collection on a New Entity

```java
PolicySnapshot snapshot = new PolicySnapshot(
    "policy-v1",
    Set.of("READ", "EXPORT")
);

em.persist(snapshot); // Saves owner and initial elements.
```

The `@Immutable` annotation **does not prevent creating initial contents for a new entity**. Data can be inserted when the snapshot is persisted, after which Hibernate treats the persistent collection as immutable.

### 7.2. Mutating a Persistent Collection

Suppose snapshot ID 10 already exists:

```java
PolicySnapshot snapshot = em.find(PolicySnapshot.class, 10L);

// This example assumes code has access to a mutable collection,
// or the entity exposes an internal mutating method:
snapshot.getMutablePermissionsForExample().add("ADMIN");

em.flush(); // Hibernate may throw HibernateException
```

`getMutablePermissionsForExample()` **is not provided** in the safe class above; this snippet only illustrates an operation if the API allowed mutation. In real domain design, the getter returns an unmodifiable view and provides no mutating methods to block errors early.

If Hibernate detects an add/remove on a persistent collection marked `@Immutable`, a **`HibernateException`** can be thrown during flush/commit (or whenever the provider processes the mutation). **Do not rely on an exact fixed throwing point** immediately at `Set.add()`.

### 7.3. Why Do Entities and Collections Behave Differently?

| Where `@Immutable` Is Placed | Application Sets/Modifies State | Hibernate Behavior |
| --- | --- | --- |
| `@Entity @Immutable` | `entity.setName("new")` | Typically **ignores** change on flush; does not throw just for calling setter |
| `@ElementCollection @Immutable` | `tags.add("new")` | Detects membership change, **throws `HibernateException`** |
| `@OneToMany @Immutable` | `children.remove(child)` | Changing collection membership is treated as invalid |
| `@ManyToMany @Immutable` | `roles.add(role)` | Changing collection membership is treated as invalid |
| `@Basic @Immutable` | `entity.setSource("new")` | Ignores updates to the marked attribute alone |

Key takeaway: **you cannot apply the same "silently ignored" conclusion to collections**.

## 8. `@Immutable` with `@ElementCollection`, `@OneToMany`, and `@ManyToMany`

Hibernate allows marking **plural attributes** immutable across common collection mapping types.

### 8.1. `@ElementCollection`

```java
@ElementCollection
@CollectionTable(
    name = "report_labels",
    joinColumns = @JoinColumn(name = "report_id")
)
@Column(name = "label")
@Immutable
private Set<String> labels = new HashSet<>();
```

Each element is a **value** such as `String`, with no independent entity ID. Once the collection is persistent, adding or removing a label is treated by Hibernate as mutating an immutable collection.

### 8.2. `@OneToMany`

```java
@OneToMany(mappedBy = "catalog", fetch = FetchType.LAZY)
@Immutable
private List<CatalogItem> items = new ArrayList<>();
```

The `items` collection has fixed membership per the mapping. However, `CatalogItem` is still a **separate entity**. Marking the collection immutable **does not automatically turn every `CatalogItem` into an immutable entity**.

For example:

```java
CatalogItem item = entityManager.find(CatalogItem.class, itemId);
item.rename("New Name");  // Can still UPDATE CatalogItem if that entity is mutable.
```

What is restricted is **changing membership** through the collection. If child entities must also be read-only, apply immutability policies on the child class or via business/database constraints.

### 8.3. `@ManyToMany`

```java
@ManyToMany(fetch = FetchType.LAZY)
@JoinTable(
    name = "published_article_topics",
    joinColumns = @JoinColumn(name = "article_id"),
    inverseJoinColumns = @JoinColumn(name = "topic_id")
)
@Immutable
private Set<Topic> topics = new HashSet<>();
```

A `Topic` can be referenced by many articles; the annotation on `Article.topics` marks that article's **association collection** immutable. It does not mean:

- The `topics` table is completely locked against updates.
- `Topic.name` cannot change.
- Every association to `Topic` across the system is immutable.
- All SQL on the join table is blocked by the database.

If a published version needs an immutable topic list, enforce ownership, publish timestamp, and required constraints at the domain/database layer.

## 9. Does an Immutable Entity Automatically Make Its Collections Immutable?

**Do not assume that.** In Hibernate, scalar entity state and association/collection state are tracked by separate mechanisms.

For example:

```java
@Entity
@Immutable
public class ProductCatalog {
    @Id
    private Long id;

    @OneToMany(mappedBy = "catalog")
    private Set<CatalogItem> items = new HashSet<>();
}
```

`@Immutable` on `ProductCatalog` states that **entity state** is not updated via normal dirty checking. It does not necessarily make `items` behave as an `@Immutable`-annotated collection, nor does it stop changes to `CatalogItem` entities.

If both **membership** and **child state** must be immutable, state both explicitly:

```java
@Entity
@Immutable
public class ProductCatalog {
    @Id
    private Long id;

    @OneToMany(mappedBy = "catalog")
    @Immutable
    private Set<CatalogItem> items = new HashSet<>();
}

@Entity
@Immutable
public class CatalogItem {
    @Id
    private Long id;

    private String title;

    // Owning-side relationship must be mapped appropriately.
}
```

This is a **condensed structural example**, not two complete entities. Especially in bidirectional associations, the child's owning `@ManyToOne` side controls the FK. If true database-level immutability is needed, protect **write paths through the child side** too; annotating only the inverse-side collection may not suffice.

## 10. Is Collection Immutability Membership Immutability or Full Object-Graph Immutability?

Separate the scenarios:

```text
@Immutable on Set<Permission>
    ├─ Set.add(permission)        → attempts to change membership
    ├─ Set.remove(permission)     → attempts to change membership
    └─ permission.setDescription  → attempts to change Permission entity state
```

The first two lines modify the **collection**. The last line only changes the state of an element entity. If `Permission` is a mutable entity, Hibernate can still UPDATE it normally. Conversely, `@Immutable` on `Permission` does not prevent `Set.add/remove` on a mutably mapped collection.

Similarly, for an `@ElementCollection` of embeddables, mutating a field directly inside an element may be treated by the provider as changing collection contents or value state depending on dirty checking and mapping. To uphold a "snapshot does not change" rule, use **value objects without public setters**, avoid in-place element mutation, and enforce read-only protection in the database if truly required.

A useful rule of thumb:

> To lock the list of members, annotate the **collection**; to lock each entity's state, annotate the **entity**; to block all write paths, add **database constraints/permissions and business policies**.

## 11. `@Immutable` Is Not `Collections.unmodifiableSet`

In Java, a getter can return a read-only view:

```java
public Set<String> getPermissions() {
    return Collections.unmodifiableSet(permissions);
}
```

When code calls:

```java
snapshot.getPermissions().add("ADMIN");
```

Java throws `UnsupportedOperationException` **right at the add call**, because the view forbids modification.

With Hibernate's `@Immutable`:

```java
@ElementCollection
@Immutable
private Set<String> permissions = new HashSet<>();
```

if the application has a method that actually executes:

```java
permissions.add("ADMIN");
```

the Hibernate error may only surface during flush or when the provider processes persistent collection changes.

The two mechanisms complement each other:

| Mechanism | Enforcement Layer | When Can It Report an Error? |
| --- | --- | --- |
| `Collections.unmodifiableSet()` | Java API | Immediately on mutation attempt through the view |
| No public setters/mutators | Domain API | Blocks standard external mutation paths |
| `@Immutable` on collection | Hibernate ORM | When Hibernate detects modified membership |
| DB trigger/permission/constraint | Database | When violating SQL is executed |

No single mechanism satisfies every immutability requirement alone.

## 12. Difference from `@Column(updatable = false)`

An entity property can be mapped as:

```java
@Column(name = "created_at", updatable = false, nullable = false)
private Instant createdAt;
```

`updatable = false` belongs to Jakarta Persistence and only tells the provider that **the column must not be included in provider-generated SQL UPDATEs**. It does not guarantee:

- The Java field cannot be modified.
- A native SQL query cannot update the column.
- The database will reject an UPDATE.
- The entire entity becomes immutable.

Comparison:

| Configuration | Scope | Goal |
| --- | --- | --- |
| `@Immutable` on entity | State of the entire entity | Hibernate skips state updates via dirty checking |
| `@Immutable` on collection | Collection membership | Hibernate rejects membership changes |
| `@Immutable` on basic attribute | Specific property | Hibernate ignores updates to that property |
| `@Column(updatable=false)` | One mapped column | Excludes column from SQL UPDATE generated by JPA provider |
| `@NaturalId(mutable=false)` | Entity's natural ID | Declares the natural ID does not change |
| `@Version` | Concurrent updates | Detects certain optimistic locking conflicts |

When only `createdAt` must remain unchanged while other fields are updatable, using `@Column(updatable=false)` or an appropriate domain/API rule is usually more sensible than marking the **entire entity** immutable.

### 12.1. Does `@NaturalId(mutable = false)` Replace `@Immutable`?

No. `@NaturalId` represents a business key like `isbn` or `code` and gives Hibernate natural-id lookup/caching features. `mutable=false` asserts that the natural ID does not change, not that the whole entity cannot be updated.

For example, a book has an unchanging ISBN while its price or title can be updated:

```java
@NaturalId(mutable = false)
@Column(nullable = false, unique = true)
private String isbn;

private String title;
private BigDecimal price;
```

Putting `@Immutable` on the entire `Book` would block updates to `title` and `price` via dirty checking, contradicting this requirement.

## 13. Read-Only `Session` and Read-Only Queries vs. the Annotation

Hibernate provides APIs to mark **instances or queries read-only within a specific session**, for example:

```java
org.hibernate.Session session = em.unwrap(org.hibernate.Session.class);

session.setDefaultReadOnly(true);

AuditEvent event = session.find(AuditEvent.class, eventId);
```

Or:

```java
session.setReadOnly(event, true);
```

Depending on the Hibernate version, there is also:

```java
session.createQuery(
        "from AuditEvent e where e.eventType = :type",
        AuditEvent.class
    )
    .setParameter("type", "LOGIN")
    .setReadOnly(true)
    .getResultList();
```

Differences:

- **`@Immutable` on entity class:** static rule on the entity mapping; every session using that mapping knows the entity is immutable.
- **`Session.setDefaultReadOnly(true)`:** changes the default for entities loaded **after** setting the flag in that session; does not make the class globally immutable.
- **`Session.setReadOnly(entity, true)`:** marks a **specific instance** in the session; useful when the same entity type needs to be read in some flows and edited in others.
- **`Query.setReadOnly(true)`:** requests that returned entities be managed in read-only mode within the query scope, per the Hibernate API.

Do not confuse `setDefaultReadOnly(true)` with a "DB read-only transaction": it mainly controls how Hibernate tracks loaded entity state. Other operations like native SQL, collection mutation, explicit remove, or persist have their own semantics.

### 13.1. Is Spring `@Transactional(readOnly = true)` the Same as `@Immutable`?

No. In Spring, `@Transactional(readOnly = true)` is a **transaction** attribute that can influence flush mode, read-only hints, and ORM integration depending on version and configuration.

```java
@Transactional(readOnly = true)
public List<AuditEvent> listEvents() {
    return repository.findAll();
}
```

This differs from:

```java
@Entity
@Immutable
public class AuditEvent {
    // ...
}
```

Do not assume Spring `readOnly=true` alone causes the database to block all DML. Whether the transaction, connection, SQL driver, and database enforce read-only behavior depends on the transaction manager and DBMS.

If you want to **exclude an entity from normal updates across all Hibernate sessions**, a mapping annotation is clearer than a transaction hint. If you want an **efficient read transaction**, a read-only transaction/query can be an extra optimization, not a substitute for domain/database constraints.

## 14. Bulk HQL/JPQL UPDATE/DELETE: Important Change Starting in Hibernate 7

`@Immutable` on entities was primarily designed for dirty checking of **managed instances**. Bulk HQL/JPQL mutations take a different path: statements are sent to the database affecting sets of rows directly, **without setting fields on individual managed entities**.

For example:

```java
int count = em.createQuery(
    "update AuditEvent e " +
    "set e.message = :message " +
    "where e.eventType = :type"
)
.setParameter("message", "rewritten")
.setParameter("type", "LOGIN")
.executeUpdate();
```

**Behavior depends on Hibernate version.** This difference can directly affect upgrade safety:

| Hibernate Version | Documented Default Behavior for Bulk Mutations on Immutable Entities |
| --- | --- |
| **Hibernate 6.x prior to 7.0** | In many versions, logs a warning when an update query targets an immutable entity, but the bulk query may still execute. Check actual patch/settings. |
| **Hibernate 7.0 and later** | Per the migration guide, **throws an exception by default** for bulk update and delete queries targeting immutable entities. |
| **Hibernate 7 with opt-in setting** | Bulk mutations can be re-enabled via `hibernate.query.immutable_entity_update_query_handling_mode=allow`. |

The Hibernate 7.0 Migration Guide explicitly notes this change in default. If an intentional administrative flow requires allowing the mutation, illustrative configuration is:

```properties
hibernate.query.immutable_entity_update_query_handling_mode=allow
```

However, this setting **relaxes the default safeguard**. Do not use it as a quick fix for a query trying to mutate data that "ought to be immutable"; evaluate business requirements and provide a dedicated admin API with proper authorization, audit, and schema.

### 14.1. Native SQL Still Bypasses `@Immutable`

For example:

```java
em.createNativeQuery(
    "update audit_events set message = :message where id = :id"
)
.setParameter("message", "changed via SQL")
.setParameter("id", 10L)
.executeUpdate();
```

This SQL does not go through setting properties on an immutable entity. If the database account has UPDATE privileges and the schema permits it, **a Hibernate annotation is not a security barrier against native SQL**.

Similarly, plain JDBC, migration tools, SQL consoles, stored procedures, triggers, or ETL systems can modify data according to database privileges.

### 14.2. Persistence Context and Cache Can Become Stale

A bulk SQL/JPQL mutation or external application update can modify database rows while `EntityManager` still holds old loaded instances:

```text
Session A loaded AuditEvent(id=10, message="original")
Session B or native SQL changes DB message to "new"
Session A still holds AuditEvent with message="original"
```

`@Immutable` does not force Hibernate to reload all immutable entities after every external UPDATE. If data changes outside Hibernate, consider `refresh()`, `clear()`, closing the session, and appropriate second-level cache invalidation.

**Immutability and caching are two separate concerns.** Adding `@Immutable` does not guarantee data is immutable at the source and does not keep caches synchronized with non-ORM modifications.

## 15. `@Immutable` with `@Subselect` and SQL Views

Hibernate frequently uses `@Immutable` on **entities mapped to read-only queries** or summary views.

Example customer total spending dashboard:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.annotations.Immutable;
import org.hibernate.annotations.Subselect;
import org.hibernate.annotations.Synchronize;

import java.math.BigDecimal;

@Entity
@Immutable
@Subselect("""
    select
        o.customer_id as customer_id,
        count(*) as order_count,
        sum(o.total_amount) as total_amount
    from orders o
    group by o.customer_id
    """)
@Synchronize("orders")
public class CustomerOrderSummary {

    @Id
    @Column(name = "customer_id")
    private Long customerId;

    @Column(name = "order_count")
    private Long orderCount;

    @Column(name = "total_amount")
    private BigDecimal totalAmount;

    protected CustomerOrderSummary() {
    }

    public Long getCustomerId() {
        return customerId;
    }

    public Long getOrderCount() {
        return orderCount;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

Assuming `orders` has `customer_id` and `total_amount` columns and each `customer_id` appears at most once in the `GROUP BY` result. `@Id` is required because this is still an **entity mapping** and each result row must have a unique identifier. For aggregated results without a unique key, redesign the projection/ID before mapping an entity.

Meaning:

- `@Subselect` provides the SELECT query used as the entity mapping source.
- `@Immutable` declares the aggregated entity is not updated via normal dirty checking.
- `@Synchronize("orders")` helps Hibernate know the involved tables to consider flushing pending changes before subselect queries. It does not turn the result into a self-refreshing live object.

This is **a Hibernate-specific pattern**, not a portable JPQL/Jakarta Persistence mapping across all providers.

### 15.1. Why Is `@Immutable` Not Enough for a View?

Whether a SQL view is updatable by the DBMS depends on the view type and database rules. `@Immutable` prevents automatic updates from Hibernate entity state; it **does not grant `SELECT`-only permissions on the view**.

If the system must enforce read-only access, consider:

- Database role with only `SELECT` privileges on the relevant tables/views.
- SQL view or materialized view per DBMS policies.
- Triggers/constraints blocking invalid write paths if necessary.
- APIs and services exposing no mutations.
- Tests verifying write attempts are blocked at the proper layer.

### 15.2. Materialized Views Need a Refresh Strategy

With materialized views, data reflects a point-in-time snapshot and only updates when the database refreshes it. `@Immutable` on a Hibernate entity **does not refresh a materialized view** and does not keep query results up to date.

When refreshed in the DB, plan first-level/second-level cache invalidation if the application has already loaded stale data.

## 16. Read-Only Entities and `@Version` / Optimistic Locking

A mutable entity can use:

```java
@Version
private long version;
```

so Hibernate detects conflicts on UPDATE/DELETE using optimistic locking.

For an `@Immutable` entity, Hibernate **does not expect to emit UPDATEs from dirty checking**, so `@Version` cannot be relied on as a guarantee that "any modification on an immutable entity will be detected and rolled back." Scalar changes on the object may simply be ignored with no UPDATE to check the version.

If business logic requires **allowing edits in `DRAFT` state and locking after `PUBLISHED`**, a static class-level `@Immutable` annotation is usually unsuitable:

```text
DRAFT      → editable content, with @Version
PUBLISHED  → content edits forbidden, only certain business actions allowed
```

Design options:

1. Use a mutable entity and enforce state checks in the service/domain, combined with optimistic locking and SQL constraints/triggers if strong protection is required.
2. Separate the **mutable draft entity** from the **immutable published snapshot entity** with distinct schemas/lifecycles.
3. Choose a versioned-records/append-only model if immutable history must be preserved.

`@Immutable` fits entity types that are **always** considered immutable once persisted/loaded per mapping, rather than per-row state flags where you expect Hibernate to detect mutations and throw errors.

## 17. Security and Data Integrity Limitations

`@Immutable` alone does not fulfill requirements like "no one may edit the audit table" or "issued invoices must be undeletable." Common limitations:

### 17.1. Writes Outside Hibernate

SQL consoles, plain JDBC, ETL, migrations, scheduled jobs, or another service can UPDATE the table if DB permissions allow.

### 17.2. Same Database, Different ORM Path

Native SQL, stored procedures, or bulk HQL/JPQL (depending on configuration/version) can alter data without passing through immutable-entity dirty checking.

### 17.3. Delete/Insert May Still Be Permitted

`@Immutable` does not mean forbidding `DELETE` and `INSERT` in every API. If an audit trail must be append-only, enforce it at the service/database level.

### 17.4. Java Objects Can Still Mutate

Public setters, reflection, or mutable nested values allow objects to change in memory. Code continuing to use that object may observe state **different from the database**.

### 17.5. Collections Modified Through Another Owning Side

In bidirectional associations, marking an inverse collection immutable does not automatically prevent SQL updating the FK generated from the **owning-side child entity**. Design mappings and write paths across both sides of the relationship.

### 17.6. Caches Can Become Stale After External Writes

If the database changes without Hibernate knowing, entities/collections in persistence contexts and caches can continue returning old snapshots.

### 17.7. "Unchanging" May Be a Time-Bound Rule

When an invoice must freeze after issuance but be editable beforehand, putting `@Immutable` on the same entity class removes update capability during the draft phase.

Decide **at which layer and from which point in time** immutability applies.

## 18. Append-Only Design for History

Suppose business requirements call for recording system logs without modifying or deleting them:

```text
events
  id
  occurred_at
  event_type
  payload
```

`@Immutable` is helpful so Hibernate does not accidentally UPDATE loaded events. However, a stronger append-only design requires:

- APIs exposing only `appendEvent`, with no public update/remove operations.
- Transactions isolated from business objects as required.
- A dedicated database role for the service with appropriate permissions (potentially INSERT/SELECT, no UPDATE/DELETE).
- Retention policies, access auditing, admin account governance, and backups.
- If tamper-evident protection against edits/deletes is required, consider immutable log mechanisms, cryptographic signatures/hash chains, or WORM storage per system requirements.

**A table merely marked `@Immutable` in Java is not tamper-proof evidentiary storage.**

### 18.1. When Data Deletion Policies Apply

Some systems must still delete data due to retention or legal obligations. Hardcoding "forever" immutability into every layer without data lifecycle workflows can hinder operations and compliance. Therefore, separate:

- Modifying business contents: may be forbidden after write.
- Deletion per retention policy: may be permitted through controlled procedures.
- Admin/access operations: require separate roles and auditing.

An ORM annotation cannot solve all three on its own.

## 19. Comparing Tools in a Design

| Mechanism | Scope | Prevents Managed-Entity Updates? | Prevents Direct SQL? | Can Error on Mutation? |
| --- | --- | --- | --- | --- |
| `@Immutable` on entity | Type mapping | Yes, by skipping dirty checks | No | Usually no on scalar assignment |
| `@Immutable` on collection | Plural attribute | Prevents syncing membership changes | No | `HibernateException` when Hibernate processes mutation |
| `@Immutable` on basic field | Single attribute | Ignores updates to that field | No | Usually no on assignment |
| `@Column(updatable=false)` | Single column | Omits column from generated UPDATE | No | Usually no |
| Read-only session/query | Instance or query scope | Can skip dirty checks within configured scope | No | Not a business validation mechanism |
| `Collections.unmodifiableSet` | Java API | Only prevents edits via view; does not control SQL | No | `UnsupportedOperationException` immediately via view |
| No public mutation methods | Domain API | Reduces mutation paths in normal code | No | Depends on design |
| `@Version` | Optimistic concurrency | Does not forbid updates; checks conflicts | No | Can throw optimistic-lock exception |
| SELECT-only database role | DB principal | Blocks DML via DB permissions | Yes, for restricted accounts | DB throws permission error |
| Trigger/constraint | Database | Per rule | Yes, including non-Hibernate SQL | DB can reject |
| Read-only transaction | Transaction/infra | Provider-dependent | Depends on DB enforcement | Cannot assume universally |

This table compares **mechanisms**, rather than ranking one option as universally best. In practice, multiple layers are often combined.

## 20. Verification Scenarios to Understand Behavior Accurately

This section describes **expected scenarios** so learners can build their own integration tests with Hibernate and a real database. These are not pre-executed test results.

### 20.1. Immutable Entity: Field Changed, No UPDATE

Prepare `AuditEvent(id=10, message="original")`, then:

```java
AuditEvent event = em.find(AuditEvent.class, 10L);
event.changeMessageInMemory("modified");
em.flush();
```

Observations:

1. `event.getMessage()` inside the persistence context may return `"modified"`.
2. Hibernate does not expect to send `UPDATE audit_events SET message=...` from dirty checking this entity.
3. In a **new** persistence context reading from the database (bypassing cache/stale state appropriately), `message` remains `"original"` assuming no other write path ran.

When testing, create a new session or `refresh` appropriately so you do not accidentally read back the mutated instance from the first-level cache.

### 20.2. Immutable Collection: Changing Membership Causes an Error

Suppose a snapshot has been persisted with `{"READ"}`:

```java
PolicySnapshot snapshot = em.find(PolicySnapshot.class, 10L);

// Assuming an internal method used purely for illustration:
snapshot.addPermissionForExperiment("ADMIN");
em.flush();
```

If the method actually adds an element to the `@Immutable` persistent collection, Hibernate is expected to detect the mutation and throw `HibernateException`.

**Do not test only via `snapshot.getPermissions().add(...)` in the sample class**, because the getter returns `Collections.unmodifiableSet`: Java throws `UnsupportedOperationException` **before Hibernate ever processes it**.

### 20.3. Collection Elements Are Mutable Entities

A `Catalog` has an `@Immutable Set<CatalogItem>` collection, while `CatalogItem` does not have `@Immutable`. In a transaction:

```java
CatalogItem item = em.find(CatalogItem.class, 100L);
item.rename("New title");
```

If `CatalogItem` is a mutable entity, the operation can update its own row. `@Immutable` on the collection does not block state edits on individual items.

### 20.4. Native SQL

```java
em.createNativeQuery(
    "update audit_events set message = 'forced' where id = 10"
).executeUpdate();
```

With a database account having write privileges, SQL can alter the row even though the entity class is marked immutable. Only appropriate DB mechanisms/authorization control this path.

### 20.5. Bulk HQL Across Versions

Running a bulk update targeting an immutable entity on Hibernate 6.x vs. 7.x can behave differently: 6.x defaults generally log a warning, whereas Hibernate 7.0+ throws an exception by default per the migration guide. If running multiple services on different versions, do not assume identical behavior based solely on the annotation name.

## 21. Common Misconceptions

### "Adding `@Immutable` makes setters throw automatically"

False for entities. Java can still mutate fields; Hibernate simply **does not synchronize entity state to the database**.

### "`@Immutable` on a collection silently ignores add/remove"

False. Hibernate explicitly documents that **modifying an immutable collection** leads to `HibernateException`.

### "An `@Immutable` entity can never be INSERTed or DELETEd"

Not true in general. The annotation disables/skips standard state UPDATE paths; other lifecycle operations have their own semantics and may execute if the database allows.

### "Marking a parent entity immutable makes all children and associations immutable"

Cannot be assumed. Collection membership, child entities, and association owning sides are managed separately. Specify scope explicitly and verify write paths.

### "Read-only transaction and `@Immutable` are the same thing"

No. Transaction hints/read-only sessions are transaction- or instance-scoped; `@Immutable` is a static Hibernate mapping.

### "Data in a SQL view is immutable because the entity has `@Immutable`"

No. Edits via other applications or SQL paths still depend on permissions and view/database mechanisms.

### "`@Immutable` is a security solution for audit logs"

No. It is ORM metadata; DB privileges, APIs, auditing, and suitable storage are required to prevent edits outside Hibernate.

### "Hibernate 6 and 7 always allow bulk UPDATE on immutable entities the same way"

No. Hibernate 7.0 changed the default for bulk update/delete queries targeting immutable entities from allowing with a warning to throwing an exception, with a setting to re-enable if truly needed.

## 22. When Should You Use `@Immutable`?

| Scenario | Suggestion | What to Add |
| --- | --- | --- |
| Country/reference code tables that are mostly read-only | `@Entity @Immutable` may fit | Out-of-ORM reference update process, cache invalidation |
| Read-only SQL views/summary tables | `@Entity @Immutable` and proper view/subselect mapping | Unique ID, DB permissions, refresh policy |
| Published releases with snapshotted tags/permissions | `@Immutable` on value collection | Mutation-free API, DB constraints if needed |
| Association set fixed after creation | `@Immutable` on `@OneToMany`/`@ManyToMany` collection | Check owning side, element entities, cascades |
| A `createdAt` column that should not update | `@Column(updatable=false)` or property `@Immutable` | Domain API and database enforcement if needed |
| Entity with DRAFT/PUBLISHED states where only PUBLISHED is locked | Do not mechanically apply class-wide `@Immutable` | Domain state machine, `@Version`, DB rules, or separate snapshot |
| Audit log requiring append-only behavior | `@Immutable` can assist at the ORM layer | DB permissions, transactions, retention, auditing |
| Order list needing frequent updates | Do not use immutable collections | Mutable mapping and validation |
| Optimizing a single report query | Read-only query/session may fit | Measure memory and throughput, transaction scope |

A question to ask before using it:

> "Do I want Hibernate to **ignore state changes**, **throw on membership changes**, or do I want the database to **reject all write SQL**?"

These are three different goals and cannot all be solved with a single annotation.

## 23. Case Exercises

**Exercise 1.** An `@Immutable AuditEvent` is loaded, then `setMessage("changed")` and `flush()` are called. Will Hibernate definitely throw an exception?

**Answer:** No. For an `@Immutable` entity, in-memory property changes are usually **ignored during dirty checking**, not throwing an error just for calling the setter. The Java object may hold the new value while the database keeps the old value.

**Exercise 2.** A `PolicySnapshot` has `@ElementCollection @Immutable Set<String> labels` saved in the DB. Code adds `"urgent"` and flushes. What result should be expected?

**Answer:** Hibernate may throw `HibernateException` because membership of an immutable collection was modified. If the Java getter returns an unmodifiable view, an exception may occur **earlier** as `UnsupportedOperationException` before Hibernate runs.

**Exercise 3.** `Catalog.items` is `@OneToMany @Immutable`, while `CatalogItem` remains mutable. Is `item.rename()` blocked?

**Answer:** Not automatically. The annotation on the collection restricts modifying **membership**; the state of item entities must be controlled via separate annotations/rules.

**Exercise 4.** A system on Hibernate 7.2 runs bulk HQL `update AuditEvent ...` on an immutable entity and gets an exception; an earlier Hibernate 6.x version only logged a warning. Is this a contradiction?

**Answer:** No. Hibernate 7.0 changed the default for bulk update/delete targeting immutable entities. The setting `hibernate.query.immutable_entity_update_query_handling_mode=allow` exists if relaxation is genuinely needed, but business rules must be reviewed.

**Exercise 5.** A database administrator runs direct SQL updating the `audit_events` table mapped as `@Immutable`. Does the annotation block it?

**Answer:** No. SQL executes under the database account's permissions; `@Immutable` is neither a trigger nor a database permission.

**Exercise 6.** You want to forbid edits after an invoice moves from DRAFT to ISSUED. Should you put `@Immutable` on the `Invoice` class directly?

**Answer:** Not if drafts still need updates. Design state-based checks, optimistic locking, transactions, and constraints, or separate an immutable published snapshot.

**Exercise 7.** An immutable entity is passed to `persist()` for the first time. Can it be INSERTed?

**Answer:** Yes, potentially. Immutability here concerns updating managed entity state; it does not mean forbidding new creation. If INSERT must be blocked in a flow, enforce corresponding permissions and APIs.

**Exercise 8.** An application uses `Collections.unmodifiableList()` on a getter. Is `@Immutable` still needed on the collection?

**Answer:** The two protect at different layers. An unmodifiable getter blocks edits via the Java view; internal code or ORM logic could still alter the collection. If the mapping needs to declare that persistent collection membership must never change after saving, `@Immutable` adds that meaning in Hibernate.

## 24. Official Documentation

When applying in real systems, consult **documentation matching the exact Hibernate version** your application runs:

- [Hibernate ORM User Guide 7.2 — Mutability / `@Immutable`](https://docs.hibernate.org/orm/7.2/userguide/html_single/#mapping-mutability-immutable): distinguishes immutable entities, basic attributes, and plural attributes; dirty checking optimizations.
- [Hibernate ORM 7.0 Javadoc — `org.hibernate.annotations.Immutable`](https://docs.hibernate.org/orm/7.0/javadocs/org/hibernate/annotations/Immutable.html): annotation targets, entity changes ignored, exceptions on modifying collections, and inheritance.
- [Hibernate ORM 7.0 Migration Guide](https://docs.hibernate.org/orm/7.0/migration-guide/): section *Update queries affecting immutable entities*, default change for bulk mutations in Hibernate 7.
- [Hibernate ORM User Guide — Persistence Context](https://docs.hibernate.org/orm/7.2/userguide/html_single/#pc): managed/detached, dirty checking, flush, and entity state transitions.
- [Hibernate ORM User Guide — `@Subselect`](https://docs.hibernate.org/orm/7.2/userguide/html_single/#mapping-entity-subselect): mapping entities from SQL queries and table synchronization considerations.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): foundational entity behavior, lifecycle, collection mapping, transactions, and JPQL.

`@Immutable` is a **Hibernate extension**; if switching providers is a requirement, re-evaluate it because it is not a portable Jakarta Persistence standard annotation.

## Conclusion

**`@Immutable` does not have a single uniform behavior across all targets.** On an entity, Hibernate typically ignores state changes during synchronization and saves some dirty-checking overhead; on a persistent collection, changing membership can raise `HibernateException`; on a basic attribute, changes to that field alone are ignored. The annotation helps **express mapping intent** and avoid unintended `UPDATE` statements, but it does not automatically make Java objects immutable or block all database writes.

To guarantee true immutability, determine **which data is immutable, from what point, and under which write paths**. Then combine Hibernate mappings with domain APIs, transactions, database privileges, constraints/triggers, concurrency controls, and cache policies as needed. In particular, check your **Hibernate version** when handling bulk HQL/JPQL mutations and **relationship scope** when placing `@Immutable` on collections.
