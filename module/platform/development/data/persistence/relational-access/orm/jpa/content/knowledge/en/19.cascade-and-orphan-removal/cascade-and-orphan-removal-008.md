# The Role of `orphanRemoval` in Appropriate JPA Relationships

In the **Jakarta Persistence (JPA)** ORM model, not every linked entity has an independent lifecycle. An **order** has **order lines**; an **account** may have a **dependent profile**; an **article** has many **comments**. When an element is removed from a relationship, the question is not just "does a foreign key link still exist?", but also:

> **Does the child entity still have independent meaning when it no longer belongs to the parent entity?**

The **`orphanRemoval = true`** annotation addresses the case where **a child entity depends on an owning relationship**: if a child entity is removed from an eligible `@OneToMany` or `@OneToOne` relationship, JPA applies a **remove** operation to the child entity when synchronizing the persistence context per specification rules.

For example: deleting the "Blue Pen" line from an order is not merely changing `order_id` to `NULL`; that line is no longer part of the order, so **the child row in the database must be deleted**.

This lesson focuses on business semantics, applicability scope, flush behavior, interactions with cascade, owning sides, foreign keys, moving entities between parents, and scenarios where orphan removal should not be enabled.

## 1. The orphan concept in parent–child relationships

Consider the model:

~~~text
PurchaseOrder #1001
      |
      +---- OrderLine #11: BOOK-01
      +---- OrderLine #12: PEN-02
      +---- OrderLine #13: BAG-03
~~~

An `OrderLine` is part of a `PurchaseOrder`. If a user deletes line `#12` from the order:

~~~text
Before:
PurchaseOrder #1001
      +---- OrderLine #11
      +---- OrderLine #12  <--- remove from collection
      +---- OrderLine #13

After:
PurchaseOrder #1001
      +---- OrderLine #11
      +---- OrderLine #13

OrderLine #12?
      └── No remaining business role: must DELETE.
~~~

In this context, **`OrderLine#12` becomes an orphan** because it was removed from the owning relationship it depends on. With `orphanRemoval = true`, the intent "remove child from aggregate" maps to the intent "delete child entity."

Compare with the case of **Employee** belonging to **Department**:

~~~text
Department A
    +--- Employee #7

Department transfer:
Department A            Department B
    (no longer #7)           +--- Employee #7
~~~

The employee is not deleted merely for changing departments. Here, the child entity has an **independent** identity and lifecycle, so `orphanRemoval = true` is usually **inappropriate**. The business wants to **UPDATE the foreign key**, not DELETE the employee.

### 1.1. Deciding questions

Before enabling orphan removal, answer:

1. Can the child validly exist without a parent?
2. Can the child be transferred to another parent while keeping the same identity?
3. When removing the child from the collection or replacing the association, does the business want to **delete the child** or simply **unlink it**?
4. Do other entities reference or use the child as independent data?
5. Is the parent responsible for managing the child's entire lifecycle?

If **the child has no independent meaning and leaving the parent must delete the child**, orphan removal usually fits.

## 2. Scope of applicability in JPA

Standard JPA allows configuring the `orphanRemoval` attribute on:

~~~java
@OneToOne(orphanRemoval = true)
private UserProfile profile;
~~~

and:

~~~java
@OneToMany(mappedBy = "order", orphanRemoval = true)
private List<OrderLine> lines;
~~~

**There is no `orphanRemoval` on `@ManyToOne` or `@ManyToMany`** in standard JPA.

| Relationship | Has `orphanRemoval` attribute? | Typical meaning |
| --- | --- | --- |
| `@OneToOne` | Yes | 1–1 dependent child is deleted when removed from association |
| `@OneToMany` | Yes | Child is deleted when leaving parent's collection |
| `@ManyToOne` | No | Many children may reference one parent; do not delete parent just because one child changes reference |
| `@ManyToMany` | No | Both sides may share entities; unlinking usually only deletes join table rows |
| `@ElementCollection` | No `orphanRemoval` attribute | Elements are basic/embeddable values, not separate entities; provider manages collection table rows per collection content |

Key distinction: orphan removal is a **target entity lifecycle policy** in one-to-one or one-to-many associations. It is not generic syntax for every kind of Java collection.

### 2.1. Appropriate examples

- `PurchaseOrder` contains `OrderLine`: removing a line from the order means deleting the line.
- `BlogPost` contains `PostRevisionDraft`: revision drafts belong solely to the post and lose meaning once discarded.
- `UserAccount` has `AccountPreferences` in a separate table yet dependent on the account: removing preferences can be defined as deleting the preference record.
- `Workflow` contains `WorkflowStep` with its own ID that cannot move to another workflow: removing a step deletes the step.

### 2.2. Inappropriate examples

- `Department` – `Employee`: employees transfer departments.
- `Category` – `Product`: products can be recategorized.
- `Teacher` – `Course`: courses can change instructors without being deleted.
- `Playlist` – `Song` as many-to-many: removing a song from a playlist must not delete the song from the library.
- `User` – `Role`: a role can be shared by many users.

**Evaluate by business lifecycle, not merely by "parent/child" names or relationship multiplicity.**

## 3. Database example: orders and order lines

Suppose the database has:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_code VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_lines_purchase_orders
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT ck_order_lines_quantity
        CHECK (quantity > 0)
);

CREATE INDEX idx_order_lines_order_id
    ON order_lines (order_id);
~~~

Data:

| `purchase_orders.id` | `order_code` |
| ---: | --- |
| 1001 | PO-1001 |

| `order_lines.id` | `order_id` | `product_code` | `quantity` |
| ---: | ---: | --- | ---: |
| 11 | 1001 | BOOK-01 | 2 |
| 12 | 1001 | PEN-02 | 4 |
| 13 | 1001 | BAG-03 | 1 |

Column `order_lines.order_id` is a **NOT NULL FK**. If child `#12` were removed from the order while remaining in `order_lines` with `order_id = NULL`, the database would reject it due to the `NOT NULL` constraint. In the example domain, an orderless child state is also invalid.

With orphan removal, the desired operation is:

~~~sql
DELETE FROM order_lines WHERE id = 12;
~~~

This keeps the other children and preserves parent `PurchaseOrder#1001`.

### 3.1. Orphan removal is not a database FK condition

An FK constraint enforces "the parent referenced by child exists." It **does not decide** that removing a child from a Java collection must delete the child. It is the JPA `orphanRemoval` mapping that connects a relationship change in the object model with the target entity's removal lifecycle.

Thus, a schema can have proper PKs/FKs while the application still misbehaves if it fails to sync the owning side, omits orphan removal when business rules need it, or mutates detached entities outside context.

## 4. Mapping @OneToMany with orphanRemoval

Java 17+ examples use Jakarta Persistence 3.x. Legacy JPA 2.x projects have corresponding annotations in the `javax.persistence.*` namespace.

### 4.1. Parent entity: PurchaseOrder

~~~java
package com.example.shop.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @OneToMany(
        mappedBy = "order",
        cascade = {CascadeType.PERSIST, CascadeType.MERGE},
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderCode) {
        this.orderCode = Objects.requireNonNull(orderCode);
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line, "line");

        if (line.getOrder() != null && line.getOrder() != this) {
            throw new IllegalStateException(
                "Line already belongs to a different order");
        }

        if (!lines.contains(line)) {
            lines.add(line);
        }
        line.attachToOrder(this);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.detachFromOrder();
        }
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}
~~~

Meaning of the mapping:

- `@OneToMany` expresses that parent manages a collection of children.
- `mappedBy = "order"` designates `OrderLine.order` as the **owning side** of the bidirectional relationship.
- `cascade = {PERSIST, MERGE}` lets selected operations on parent propagate to children per chosen cascades.
- `orphanRemoval = true` states that **a target entity removed from the association must be processed under remove lifecycle**.
- Omitting `CascadeType.REMOVE` in the example **does not negate orphan removal semantics**.

The `getLines()` method returns an unmodifiable view so external code cannot accidentally call `getLines().remove(...)` and forget to update the other side of the association. Expose clear business operations such as `addLine` and `removeLine`.

### 4.2. Child entity: OrderLine

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_code", nullable = false, length = 80)
    private String productCode;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(String productCode, int quantity) {
        this.productCode = Objects.requireNonNull(productCode);
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be greater than zero");
        }
        this.quantity = quantity;
    }

    void attachToOrder(PurchaseOrder parent) {
        this.order = Objects.requireNonNull(parent);
    }

    void detachFromOrder() {
        this.order = null;
    }

    public Long getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public String getProductCode() {
        return productCode;
    }

    public int getQuantity() {
        return quantity;
    }

    public void changeQuantity(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be greater than zero");
        }
        this.quantity = value;
    }
}
~~~

`OrderLine.order` is the **owning side** because it contains `@JoinColumn(name = "order_id")`. This field supplies the FK value to the DB. `PurchaseOrder.lines` is the inverse side because it uses `mappedBy`.

`@ManyToOne` itself **has no `orphanRemoval` attribute**. That attribute belongs on the `@OneToMany` relationship on the parent.

### 4.3. Why synchronize both sides?

A bidirectional relationship has **two references in Java** yet **one foreign key in SQL**:

~~~text
PurchaseOrder.lines ------------> OrderLine
                                      |
                                      | OrderLine.order
                                      v
                                 PurchaseOrder

DB: order_lines.order_id  ------> purchase_orders.id
~~~

If you only remove from `lines` while keeping `line.order = parent`, the two sides of the object graph become inconsistent. If you only set `line.order = null` without removing from `lines`, the parent's collection still contains the child; the provider may fail to recognize the orphan action per mapping or attempt to write a null FK.

Use the helper:

~~~java
order.removeLine(line);
~~~

to update **both the collection and the owning-side field** in memory.

In the example, `line.detachFromOrder()` temporarily sets `order` to null on the removed object. With orphan removal, the ultimate semantics is **deleting the child from the DB**. Do not infer that the provider must emit `UPDATE order_lines SET order_id = NULL` followed by `DELETE`. Exact SQL generation and operation ordering depend on provider, mapping, flush, and DB constraints.

## 5. Performing orphan deletion inside a transaction

Assume `EntityManagerFactory emf` is configured with `RESOURCE_LOCAL` transactions. We need to delete line `#12` from order `#1001` without deleting the parent.

~~~java
import jakarta.persistence.EntityManager;
import java.util.Objects;

EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    PurchaseOrder order =
        em.find(PurchaseOrder.class, 1001L);

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    OrderLine target = order.getLines()
        .stream()
        .filter(line -> Objects.equals(line.getId(), 12L))
        .findFirst()
        .orElseThrow(() ->
            new IllegalArgumentException("Order line not found"));

    order.removeLine(target);

    // No need to call em.remove(target) as well:
    // orphanRemoval = true expresses deleting target.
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

The provider detects `OrderLine#12` was removed from the association. On context synchronization and successful transaction completion, the logical operation equates to:

~~~sql
DELETE FROM order_lines
WHERE id = 12;
~~~

`PurchaseOrder#1001` continues to exist. Lines `#11` and `#13` continue to exist and still reference `order_id = 1001`.

### 5.1. DELETE timing can differ from when removeLine is called

Inside the transaction:

~~~text
begin transaction
     |
     | order.removeLine(line)
     v
Java collection no longer has element
     |
     | JPA detects relationship change
     |
     | flush (explicit or automatic)
     v
SQL DELETE orphan if within applicable scope
     |
     | commit
     v
Deletion confirmed if transaction succeeds
~~~

Calling `order.removeLine(line)` **does not automatically commit**. The provider may defer SQL until flush/commit. If the transaction rolls back, the uncommitted deletion does not become a durable DB change.

### 5.2. Verifying data after commit

To verify inside a fresh transaction/EntityManager:

~~~java
EntityManager verifyEm = emf.createEntityManager();

try {
    OrderLine deleted = verifyEm.find(OrderLine.class, 12L);
    PurchaseOrder remaining =
        verifyEm.find(PurchaseOrder.class, 1001L);

    System.out.println(deleted == null);   // true if deletion succeeded
    System.out.println(remaining != null); // true
} finally {
    verifyEm.close();
}
~~~

This illustrates expected outcomes; actual data must have existed beforehand as in the example. Never rely solely on an old Java reference after `remove` to conclude the database committed.

## 6. How do `CascadeType.REMOVE` and `orphanRemoval` differ?

Both concepts can lead to deleting the target entity, yet **their triggers differ**.

- **CascadeType.REMOVE**: when the application calls `em.remove(parent)`, the remove operation can **propagate to children** if the relationship declares cascade REMOVE.
- **orphanRemoval = true**: when a child **no longer belongs to the owning relationship** because it was removed from the collection or association, JPA applies remove to the child at synchronization per orphan removal semantics.

Example:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
~~~

This declaration handles the scenario of **deleting the entire parent**. It **does not replace** `orphanRemoval` for simply removing one child from `lines` while the parent remains alive.

Conversely:

~~~java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

allows a child to be deleted when removed from the association. Under JPA rules, if remove is applied to a **managed source entity**, remove is also cascaded to targets of an `orphanRemoval = true` relationship per corresponding semantics, **even without separately declaring `cascade = REMOVE`**.

Therefore, do not say "orphanRemoval only works when removing an element and never applies when deleting the parent." What is accurate is that **orphan removal adds semantics to delete children when the relationship is broken, and also carries cascade rules when the parent is removed**.

### 6.1. Decision table

| Use case | `cascade=REMOVE`, no orphanRemoval | `orphanRemoval=true` |
| --- | --- | --- |
| Remove one child from List while parent exists | Does not guarantee child is DELETEd solely via cascade REMOVE | Child within orphan removal scope will be removed |
| Delete a managed parent | Remove cascades to related children | Remove also cascades per orphan removal semantics |
| Only edit a field on child | Unrelated to deletion | Does not delete child |
| Transfer child to another parent | Not solved by cascade REMOVE alone | **Unsuitable** if child is treated as orphan; do not rely on reparenting |
| JPQL bulk DELETE query | Does not apply standard lifecycle cascade | Does not apply standard orphan detection |
| Delete child via `em.remove(child)` | Deletes directly per call | May not need orphan detection, yet must keep object graph consistent |

### 6.2. Does CascadeType.ALL contain orphanRemoval?

No. `CascadeType.ALL` equates to the group of JPA cascade types (`PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, `DETACH`), yet **is not the orphanRemoval attribute**.

~~~java
// Cascade ALL does not automatically enable orphanRemoval.
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private List<OrderLine> lines;
~~~

If business rules want both full cascade and orphan deletion:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

However, **`ALL` is not a mandatory default**. Declare cascade types per business lifecycle and use orphanRemoval independently when needed. Overly broad cascades can cause unintended data deletion, especially on relationships that do not truly own the child's lifecycle.

## 7. Orphan removal is not the same as database ON DELETE CASCADE

A database constraint may declare:

~~~sql
ALTER TABLE order_lines
ADD CONSTRAINT fk_order_lines_order_cascade
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE;
~~~

This is a **schema variant**. If using this example, replace the old FK constraint rather than adding two duplicate constraints for the same purpose.

`ON DELETE CASCADE` makes the database delete children **when the parent row is DELETEd**. However, it has no idea the Java program just called `order.getLines().remove(line)` to remove an element from a collection. That call is not a parent SQL DELETE to trigger DB cascade.

| Mechanism | Where defined | Typical trigger |
| --- | --- | --- |
| `orphanRemoval = true` | JPA mapping | Child is removed from owning relationship |
| `CascadeType.REMOVE` | JPA mapping | Source entity has `em.remove(...)` called |
| `ON DELETE CASCADE` | Database constraint | Database executes DELETE on parent |
| `ON DELETE SET NULL` | Database constraint | Database deletes parent and sets child FK to NULL, if schema allows |

The mechanisms do not fully substitute for one another:

- Database cascade can delete child rows without running full JPA entity callbacks like a separate `em.remove(child)` call.
- Provider cascade remove may execute SQL deleting children before parent to satisfy FKs.
- Mixing ORM cascade and DB cascade requires evaluating caching, callbacks, managed entity state, and SQL ordering.

**Never enable `ON DELETE CASCADE` hoping an element removal from a Java collection will synchronize.** That is the job of ORM mapping/business logic.

## 8. @OneToOne and orphanRemoval

Orphan removal also fits **1–1 relationships where the dependent entity has a single owner**.

Example of an account and extended profile:

~~~text
UserAccount #42
     |
     +--- AccountProfile #42

user_accounts           account_profiles
-------------           ----------------
id (PK) <-------------- user_id (PK + FK)
email                   display_name
~~~

When the user decides to delete the extended profile while keeping the account, the business wants to delete `AccountProfile#42`.

### 8.1. Bidirectional relationship with shared primary key

Suppose `UserAccount` is the main entity with `Long id`:

~~~java
@Entity
@Table(name = "user_accounts")
public class UserAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(
        mappedBy = "account",
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    private AccountProfile profile;

    protected UserAccount() {
    }

    public void setProfile(AccountProfile next) {
        if (this.profile == next) {
            return;
        }

        if (this.profile != null) {
            this.profile.unlinkAccount();
        }

        this.profile = next;

        if (next != null) {
            next.linkAccount(this);
        }
    }

    public Long getId() {
        return id;
    }

    public AccountProfile getProfile() {
        return profile;
    }
}
~~~

Dependent entity:

~~~java
@Entity
@Table(name = "account_profiles")
public class AccountProfile {

    @Id
    @Column(name = "user_id")
    private Long id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "user_id", nullable = false)
    private UserAccount account;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected AccountProfile() {
    }

    public AccountProfile(String displayName) {
        this.displayName = displayName;
    }

    void linkAccount(UserAccount account) {
        this.account = account;
    }

    void unlinkAccount() {
        this.account = null;
    }

    public Long getId() {
        return id;
    }
}
~~~

Here `@MapsId` indicates `AccountProfile.id` shares the same identity as `UserAccount.id`. `orphanRemoval` sits on the parent side `UserAccount.profile` because profile's lifecycle depends on account.

### 8.2. Deleting profile while keeping account

~~~java
em.getTransaction().begin();

UserAccount account = em.find(UserAccount.class, 42L);

if (account != null && account.getProfile() != null) {
    account.setProfile(null);
}

em.getTransaction().commit();
~~~

Meaning:

- Reference `account.profile` no longer points to profile.
- Owning side `profile.account` is also synced in the object graph.
- Orphan removal asks the provider to delete profile on synchronization.
- `UserAccount#42` continues to exist.

Logical SQL:

~~~sql
DELETE FROM account_profiles WHERE user_id = 42;
~~~

### 8.3. Be cautious when replacing profile with another instance

With a shared primary key, replacing a profile may involve **DELETEing the old profile and then INSERTing the new profile with the same primary key**. If the provider runs insert before delete, a unique/PK constraint error can occur.

Do not treat:

~~~java
account.setProfile(new AccountProfile("New profile"));
~~~

as a replacement operation that is always portable and safe in the same flush, especially when two entities share an identity. If you only want to change content, **update the existing managed profile**. If replacing the record is genuinely required, transaction boundaries, delete/create ordering, and schema must be tightly controlled.

Furthermore, after orphan removal has applied to a profile, never "reuse" that object by immediately assigning it to another parent as if it were still a new entity.

## 9. Why doesn't @ManyToMany have orphanRemoval?

Suppose a song can be used across many playlists:

~~~text
Playlist A ----\
                \---- Song #7
Playlist B ----/
~~~

Mapping:

~~~java
@ManyToMany
@JoinTable(
    name = "playlist_songs",
    joinColumns = @JoinColumn(name = "playlist_id"),
    inverseJoinColumns = @JoinColumn(name = "song_id")
)
private Set<Song> songs = new HashSet<>();
~~~

If calling:

~~~java
playlistA.getSongs().remove(song7);
~~~

the business logic is usually **deleting the link row** between playlist A and song 7 from `playlist_songs`, not deleting `Song#7`. Because playlist B and other entities may still use that song.

~~~sql
DELETE FROM playlist_songs
WHERE playlist_id = :playlistA
  AND song_id = 7;
~~~

**Never indiscriminately put `CascadeType.REMOVE` on many-to-many** to simulate orphan removal. It can make the ORM attempt to delete shared `Song` records, causing data loss or FK violations.

If you genuinely need "removing the link deletes a link object with its own ID and data," model the join table as an **association entity**:

~~~text
Playlist 1--N PlaylistEntry N--1 Song
                 |
                 +-- entryId, position, addedAt
~~~

`PlaylistEntry` can belong to `Playlist`'s lifecycle and use `@OneToMany(orphanRemoval=true)`. `Song` stays independent and is not deleted when PlaylistEntry disappears.

## 10. @ElementCollection already manages elements as values

Suppose an entity has a set of tag strings:

~~~java
@Entity
public class Customer {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "customer_tags",
        joinColumns = @JoinColumn(name = "customer_id")
    )
    @Column(name = "tag_value")
    private Set<String> tags = new HashSet<>();
}
~~~

`String` is a **basic value** in an element collection, not an entity with `@Id`. When a value is removed from the collection, JPA synchronizes the collection table data per mapping, which can DELETE the corresponding row.

You do not need and cannot write:

~~~java
// @ElementCollection has no orphanRemoval attribute.
// @ElementCollection(orphanRemoval = true)  // Invalid API
~~~

`orphanRemoval` is for relationships to **entities** via `@OneToOne` and `@OneToMany`, not a required mechanism for every collection-table row deletion.

## 11. Unlinking, deleting an entity, and transferring owner are three different use cases

Consider three operations on `OrderLine#12`:

### 11.1. Removing an order line from an order

~~~java
order.removeLine(line);
~~~

With `orphanRemoval=true`: the intent is **DELETE child**.

### 11.2. Deleting an entire order

~~~java
em.remove(order);
~~~

With an appropriate orphanRemoval relationship: remove propagates to children per JPA semantics; SQL DELETEs for children may be needed before parent if the FK lacks database cascade.

### 11.3. Transferring an employee to another department

~~~java
employee.changeDepartment(newDepartment);
~~~

With `Department.employees` having **no orphanRemoval**, the intent is **UPDATE employees.department_id**, keeping the employee intact.

Comparison table:

| Use case | Does child still exist afterward? | Logical SQL change form |
| --- | --- | --- |
| Remove `OrderLine` from order | No | DELETE child |
| Delete order along with dependent lines | No | DELETE children and parent |
| Transfer `Employee` from A to B | Yes | UPDATE FK from A to B |
| Remove `Song` from playlist | Yes | DELETE a join-table row |
| Remove `String` from `@ElementCollection` | Not a separate entity | Sync collection table |

**Do not choose orphanRemoval just because the relationship is 1–N.** Choose it when leaving the association genuinely means deleting the child.

## 12. Do not "reparent" an entity that has become an orphan

Under JPA rules, once an entity has been processed under orphan removal, the application should not reassign it to another relationship or try "keeping it alive" by persisting it again. With certain entity states, attempting to transfer an orphan may have undefined portable behavior.

Example to avoid:

~~~java
// Mapping on Order A enables orphanRemoval=true.
orderA.removeLine(line);

// Do not try "saving" the same line instance via:
orderB.addLine(line);
~~~

The snippet implies **transferring ownership** while Order A's mapping says removed children must be **deleted**. These are two conflicting intents.

If the business genuinely needs transfers:

1. **Do not use orphan removal** for relationships with independent children.
2. Keep the child managed and change owning-side `line.parent` to the new parent.
3. Update both parents' collections consistently.
4. Evaluate NOT NULL, FKs, unique keys, and concurrency.

If a child is identified by a composite key containing the parent's ID, switching owners can also mean **changing the primary key**, which is not a normal managed-entity update. In that case, revisit the identity model or create a new child per business rules.

## 13. Flush, transactions, and when orphans are deleted

Calling:

~~~java
order.removeLine(line);
~~~

initially only modifies managed graph state. JPA can execute DELETE at:

- Explicit `em.flush()`.
- Provider auto-flush when needed before executing an appropriate query.
- Transaction commit while pending changes await sync.

Example:

~~~java
em.getTransaction().begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

OrderLine toRemove =
    order.getLines().get(0);

order.removeLine(toRemove);

em.flush(); // Requests syncing orphan deletion operation.

em.getTransaction().commit();
~~~

**Flush does not commit.** If the transaction rolls back after SQL DELETE ran, the uncommitted deletion can be undone by the DB.

### 13.1. What if a newly created child is removed right away?

The JPA specification notes that orphan removal semantics apply to **eligible target entities**, and **are not required** to apply identically to **new, detached, or already removed** entities. For objects in those states, do not rely on a specific delete behavior to design portable business logic.

Example:

~~~java
OrderLine draft = new OrderLine("DRAFT-SKU", 1);

order.addLine(draft);
order.removeLine(draft);

// Do not write business logic depending on a SQL DELETE
// for a draft that may never have been INSERTed into the database.
~~~

If draft was never persisted, there may be no DB row to DELETE. The goal here is a sound business outcome, not "every collection remove always emits a DELETE."

### 13.2. What to do if flush fails?

Orphan removal can fail because the child is still referenced by another table:

~~~text
order_lines.id = 12
shipment_items.order_line_id = 12 (FK NOT NULL)
~~~

When JPA deletes `OrderLine#12` while a referencing `ShipmentItem` remains, the database can raise a **foreign key violation**. Never resolve this by disabling the FK or leaving a "ghost" child detached from any order.

Business decisions needed:

- Is deleting an order line that already generated a shipment allowed?
- Must dependent entities be deleted/adjusted first?
- Should deletion be prevented via validation, order state, or permissions?
- Does `OrderLine`, once shipped, effectively have a more independent lifecycle/identity than anticipated?

If flush fails, the transaction may be marked rollback-only; roll back or let the transaction manager handle it, rather than continuing to write blindly in the same transaction.

## 14. Orphan removal with lazy collections

A `@OneToMany` is **LAZY** by default. When a service loads the parent:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);
~~~

`order.lines` may not be initialized yet. Code like:

~~~java
OrderLine line = order.getLines().stream()
    .filter(x -> java.util.Objects.equals(x.getId(), lineId))
    .findFirst()
    .orElseThrow();

order.removeLine(line);
~~~

can force the provider to load the collection before finding the element. This is valid, yet for an order with thousands of lines, loading everything just to delete one item can be costly.

Options depending on use case:

1. Query the child by ID, verify it belongs to the right parent, and delete the child using appropriate lifecycle APIs.
2. Intentionally query to fetch the parent and the subset of elements needed.
3. If the operation is bulk delete, recognize that bulk JPQL does not apply orphan detection/callbacks like managed association operations.
4. Consider batching, query strategy, and data access permissions when deleting.

Orphan removal is **lifecycle semantics**; it does not automatically guarantee single-element deletion queries are optimal across every workload.

### 14.1. Finding the child scoped to the right owner

In multi-user applications, never look up any `OrderLine` purely by ID and delete it without verifying it belongs to the authorized order.

Example query:

~~~java
List<OrderLine> matches = em.createQuery(
    """
    SELECT l
    FROM OrderLine l
    WHERE l.id = :lineId
      AND l.order.id = :orderId
    """,
    OrderLine.class
)
.setParameter("lineId", lineId)
.setParameter("orderId", orderId)
.getResultList();
~~~

Querying by both parent and child restricts data to the right aggregate. Access permissions must still be checked against the security context, not merely by trusting client-sent IDs.

Once the matching child is obtained, if performing **orphanRemoval through the collection**, you still must update the association on the managed parent in a way the provider tracks. If logic decides to call `em.remove(child)` directly, that is **explicit remove**, not "auto-triggering orphanRemoval without changing the association."

## 15. Bulk JPQL DELETE does not trigger orphanRemoval like collection mutation

Example:

~~~java
int deleted = em.createQuery(
    """
    DELETE FROM OrderLine l
    WHERE l.order.id = :orderId
    """
)
.setParameter("orderId", orderId)
.executeUpdate();
~~~

This is a **bulk JPQL DELETE**, not calling `order.removeLine(line)` on individual managed entities.

Under JPA semantics, bulk DML acts directly on the database and does not operate like standard entity lifecycle/cascade removal. Therefore:

- Do not expect `orphanRemoval` to auto-apply to other associations.
- Do not expect lifecycle callbacks like `@PreRemove` on each child to execute as when the provider removes individual managed entities.
- Managed entities already loaded before bulk delete may hold stale state in the persistence context.
- Consider `flush()` before bulk operations and `clear()`/refresh or using a clean context afterward.

For example, if the parent's `lines` collection was loaded prior to a bulk DELETE, that Java collection does not automatically drop its elements just because bulk SQL deleted the DB rows. This is why you should not carelessly mix bulk deletes with orphan removal operations on the same object graph without a synchronization strategy.

## 16. Operations on detached entities and merge

Suppose a `PurchaseOrder` is loaded and then the `EntityManager` closes. The collection may have been loaded, and a controller edits the List on the detached object:

~~~java
PurchaseOrder detached = loadOrderAndCloseEntityManager();

// Mutating a detached object, with no managed context tracking:
detached.removeLine(detached.getLines().get(0));
~~~

Modifying a detached object **does not automatically generate SQL DELETEs**. To sync a detached graph, `merge` can be used inside a transaction with suitable cascades:

~~~java
em.getTransaction().begin();

PurchaseOrder managedCopy = em.merge(detached);

em.getTransaction().commit();
~~~

However, keep cautions in mind:

- `merge` returns a **managed copy**, without making the detached instance itself managed.
- Collection and orphan handling results depend on mapping, fetch state, cascade, identity, and provider.
- For large graphs, merging a stale collection can accidentally delete children created by someone else after the graph was loaded.
- Do not rely on new or detached entity behavior as if orphanRemoval always emits identical SQL on every provider.

For critical collection-editing APIs, the more controllable approach is usually **inside a transaction, loading the managed parent by ID and executing the exact domain operation**:

~~~java
@Transactional
public void removeLine(Long orderId, Long lineId) {
    PurchaseOrder managed = repository.findById(orderId)
        .orElseThrow();

    OrderLine line = managed.getLines().stream()
        .filter(item -> java.util.Objects.equals(item.getId(), lineId))
        .findFirst()
        .orElseThrow();

    managed.removeLine(line);
}
~~~

This snippet assumes `repository` is a Spring Data JPA repository for `PurchaseOrder`; authorization and business condition checks must be added in a real service.

## 17. Set, List, Map, and identifying removed children

`@OneToMany` can use JPA-supported collection types. With orphan removal, what matters is that **the provider can identify which elements were removed from the association**.

### 17.1. List

~~~java
@OneToMany(mappedBy = "order", orphanRemoval = true)
private List<OrderLine> lines = new ArrayList<>();
~~~

`List.remove(index)` or `List.remove(object)` removes the element from the collection. If the application needs to persist positional ordering as data, `@OrderColumn` can be used per mapping, though updating indexes is a separate concern from orphan deletion.

Removing an item can trigger:

- `DELETE` child via orphan removal.
- `UPDATE`s to the position column of remaining items if an order column is used.

`orphanRemoval` does not manage List order and is not synonymous with `@OrderColumn`.

### 17.2. Set

~~~java
@OneToMany(mappedBy = "order", orphanRemoval = true)
private Set<OrderLine> lines = new HashSet<>();
~~~

`Set` relies on `equals/hashCode` to manage membership. If an entity is placed in a `HashSet` while its ID is null, and `hashCode` changes after JPA assigns the ID, `remove` may fail to find the element as expected.

Design stable equality/hashing compatible with entity lifecycles and proxies, or avoid late-assigned IDs changing hash codes while objects sit in Sets.

**If `remove(child)` on a Set fails to actually remove the element from the collection**, the child cannot be treated as orphaned merely because the application "called remove."

### 17.3. Map

Entity collections can be mapped as `Map<K,V>` when mapping is valid. If an entry's value is a **lifecycle-dependent child entity**, `@OneToMany(orphanRemoval=true)` can be used per entity relationship semantics. When the application removes an entry and the **value entity** is no longer in the association, it can become an orphan.

Do not confuse `Map` values or `@MapKeyColumn` with entity identity; the map key is an entry lookup mechanism, whereas `orphanRemoval` applies to the corresponding **target entity**.

## 18. Concurrency: when two users edit the child list concurrently

Suppose user A deletes `OrderLine#12` while user B concurrently edits the quantity of that same line.

~~~text
Transaction A                     Transaction B
--------------------------        --------------------------
LOAD Order #1001, Lines          LOAD Line #12
removeLine(Line #12)             changeQuantity(10)
FLUSH / DELETE #12               FLUSH / UPDATE #12
COMMIT?                           COMMIT?
~~~

The outcome depends on isolation level, lock order, optimistic locking, and provider. One transaction may fail due to optimistic locking, deadlock, or a missing row.

If business rules need to detect concurrent edits, consider:

~~~java
@Version
@Column(name = "version")
private Long version;
~~~

placed on appropriate entities with controlled transaction boundaries.

Notes:

- `@Version` on parent does not default to incrementing on every collection change across all mappings/providers.
- `@Version` on child helps catch conflicts when updating/deleting the child itself.
- **Deleting and updating the same child** needs an explicit business rule: let delete win, or reject delete if the child was already processed?
- FKs/unique constraints are still needed in the database to protect integrity, not replaced by optimistic locking.

### 18.1. Can an order line with a shipment still be deleted?

If an order line has already been used in an invoice or shipment, physical deletion can erase business history. In that case, an **`orphanRemoval=true`** model allowing free deletion may no longer fit.

Options:

1. Allow line deletion only while the order is `DRAFT`.
2. Mark the line `CANCELLED` instead of physically deleting it.
3. Separate draft-line and finalized-line models.
4. Keep audit/history in a separate table/aggregate as required.
5. Prevent deletion if other children reference it via FKs and domain validation.

**Orphan removal is a data lifecycle and retention decision, not merely a convenience saving one `em.remove` call.**

## 19. Soft delete does not come automatically from orphanRemoval

Some systems use **soft delete**:

~~~text
order_lines:
  id
  order_id
  product_code
  deleted_at
~~~

Instead of `DELETE FROM order_lines`, business logic only updates `deleted_at` to keep history.

Under JPA semantics, `orphanRemoval = true` means **remove entity**. It **does not automatically turn into updating `deleted_at`** portably.

Some providers have soft-delete features or SQL delete customization, yet those are provider-specific configurations with implications for query filters, uniqueness, cascades, caches, and FKs. Without a controlled provider-specific solution, implement explicit `cancelLine`/`archiveLine` business operations instead of enabling orphanRemoval and expecting a soft delete.

| Need | Design direction |
| --- | --- |
| Remove child and permanently delete record | `orphanRemoval = true` if relationship fits |
| Remove child yet keep record as history | Intentional soft delete or archival |
| Transfer child to another owner | Do not use orphan removal for transfers |
| Only unlink; child still lives | Nullable FK or join table, no orphan removal |
| Delete parent along with all dependent children | Cascade remove/orphanRemoval or appropriate DB policy |

## 20. Case of OneToMany with a join table

A one-to-many relationship can be mapped through a **join table**, especially when unidirectional:

~~~java
@OneToMany(
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
@JoinTable(
    name = "order_line_links",
    joinColumns = @JoinColumn(name = "order_id"),
    inverseJoinColumns = @JoinColumn(name = "line_id")
)
private List<OrderLine> lines = new ArrayList<>();
~~~

Here the association is stored via `order_line_links` instead of a direct `order_id` column on `OrderLine`.

With `orphanRemoval = true`, an `OrderLine` target removed from the association is treated as an orphan per mapping: the intent is **deleting the target entity** as well as cleaning up link rows. If you only want to **delete the link row while keeping OrderLine**, do not enable orphan removal.

Consider a `UNIQUE(line_id)` constraint or another schema design to enforce true one-to-many cardinality: one child must not link to multiple parents if that is an invariant. If children can be shared by multiple parents, that is normally many-to-many and children should not be treated as owned orphans.

## 21. Verifying SQL matches business intent

A log may show:

~~~text
DELETE FROM order_lines WHERE id = ?
~~~

when removing a line from an order with orphanRemoval.

Or you might see:

~~~text
UPDATE order_lines SET order_id = NULL WHERE id = ?
~~~

when unlinking **without orphanRemoval** and with a nullable FK. If the FK is `NOT NULL`, the UPDATE NULL statement may be rejected.

Steps to investigate unexpected behavior:

| What to check | Question to answer |
| --- | --- |
| `@OneToMany` / `@OneToOne` | Does the relationship actually have orphanRemoval? |
| `mappedBy` | Which field is the owning side? |
| Helper methods | Are both sides updated consistently? |
| Entity state | Is the child managed, new, detached, or removed? |
| Persistence context | Are parent/collection managed inside a transaction? |
| Flush | When does the provider synchronize changes? |
| FK | Is the column nullable, and do other tables reference child? |
| Cascade | Are PERSIST/MERGE/REMOVE aligned with lifecycle? |
| Bulk SQL | Are direct deletes/updates bypassing ORM lifecycle? |
| Concurrency | Is another transaction modifying the child? |

Do not read annotations alone and guess exact SQL or SQL timing. JPA defines semantics, while providers have latitude to choose synchronization strategies within those bounds.

## 22. Common bugs

| Bug or symptom | Possible cause | Remedy |
| --- | --- | --- |
| Removed from List yet row remains | Missing orphanRemoval, child not truly detached, or non-managed state | Check mapping, helpers, and transaction |
| `UPDATE order_id = NULL` throws error | FK is NOT NULL yet logic only unlinks | If child must delete, use proper lifecycle; if transferring owner, UPDATE FK to new owner |
| Deleting parent fails FK due to remaining children | Missing cascade remove or appropriate DB policy | Design deletion lifecycle and matching constraints |
| `CascadeType.ALL` present, yet removing child does not delete | ALL does not enable orphanRemoval | Add orphanRemoval if child depends on lifecycle |
| `orphanRemoval` declared on `@ManyToMany` | Annotation lacks that attribute | Do not use; delete join link or model an association entity |
| Removing item from Playlist deletes Song | Erroneous cascade REMOVE on shared entity | Remove cascade remove to Song; only unlink association |
| `remove(child)` on Set fails to find element | Unstable `equals/hashCode` or different instance | Design stable membership/equality |
| Child transferred to new parent gets deleted | Reparenting conflicts with orphan semantics | Never reparent orphans; change model or create new entity |
| Deleting line with shipment hits FK error | Child referenced by another entity | Evaluate historical/dependent deletion rules |
| Editing collection after `EntityManager` closed | Entity detached; edits not tracked automatically | Operate on managed graph inside transaction |
| Collection still holds children after bulk DELETE | Stale persistence context | Sync context; use bulk operations deliberately |
| Orphan DELETE emits many SQLs | Provider handles collections/indexes/FKs/callbacks | Measure actual SQL and optimize mapping/workload |
| With `@OrderColumn`, removing from middle of List updates many rows | Must reindex remaining positions | Weigh reordering cost and schema |
| Enabling orphanRemoval expecting soft delete | JPA remove does not auto-become UPDATE deleted_at | Design separate soft-delete logic |
| Flushed DELETE yet transaction rolls back | Flush is not commit | Verify transaction commits successfully |
| Concurrent delete/edit on one child conflicts | Concurrency, locking, isolation | `@Version`/transactions/DB constraints and proper error handling |

## 23. Practice exercises with solutions

### Exercise 1. Removing an order line

Entity `PurchaseOrder` has:

~~~java
@OneToMany(mappedBy = "order", orphanRemoval = true)
private List<OrderLine> lines;
~~~

The application calls `order.removeLine(line)` on a managed parent in a transaction.

**Question:** What is the intended database change?

**Answer:** Delete the child `OrderLine` removed from the association upon synchronization; the parent and remaining children continue to exist. Actual SQL DELETE timing may be at flush or commit.

### Exercise 2. Is cascade REMOVE enough?

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
~~~

The application removes an element from the List without calling `em.remove(order)`.

**Question:** Is the child guaranteed to be deleted?

**Answer:** No. Cascade REMOVE propagates when the parent is removed, and does not carry orphan removal semantics when a single child is removed from the collection.

### Exercise 3. Does orphan removal delete children when deleting the parent?

**Answer:** It carries cascade remove semantics when a managed source is removed per JPA rules, even without separately declaring `CascadeType.REMOVE`. Thus it is incorrect to claim orphanRemoval "only applies when removing elements."

### Exercise 4. Transferring an employee to another department

`Department.employees` is `@OneToMany`; employees can transfer to another department.

**Question:** Should `orphanRemoval = true` be set?

**Answer:** Usually no. Removing an employee from Department A does not mean deleting `Employee`. Business logic needs to update `employee.department` to Department B and keep the object graph consistent.

### Exercise 5. Playlists and songs

`Playlist` links to `Song` with `@ManyToMany`. A user removes `Song#9` from a playlist.

**Answer:** Delete the corresponding join-table link, not `Song#9`. Standard JPA has no `orphanRemoval` for many-to-many.

### Exercise 6. `@ElementCollection List<String>`

A `Customer` has `@ElementCollection List<String> notes`. Does removing a note from the collection require `orphanRemoval = true`?

**Answer:** No. Notes are basic values in a collection table, not separate entities; `@ElementCollection` has no orphanRemoval attribute.

### Exercise 7. OrphanRemoval and NOT NULL FK

Child has `order_id NOT NULL`. Why can enabling orphanRemoval fit better than setting `order_id = NULL` when removing a child?

**Answer:** Because the domain defines that the child cannot exist after leaving the parent. Deleting the child is the valid end state and requires no row with a null FK. Still, mapping and provider must properly handle SQL and other FKs.

### Exercise 8. Detached entity

A `PurchaseOrder` object was loaded in a previous request, then detached; code removes a child from the List on the detached object without running a new transaction.

**Answer:** Mutating a detached object does not auto-delete rows in the DB. Handle changes in a managed context/transaction, or use merge with full understanding of graph and cascades rather than blindly merging a stale graph.

### Exercise 9. Deleting an already shipped OrderLine

An order has created a `ShipmentItem` record referencing `OrderLine`; deleting OrderLine causes an FK violation.

**Answer:** The database is protecting related data. Design a business policy: disallow deleting shipped lines, handle dependents controllably, or soft-delete/archive when appropriate. Never drop FKs to "make orphanRemoval work."

### Exercise 10. Orphan or just unlinking?

A `Document` has many `Attachment`s, yet attachments can be reused across other documents.

**Answer:** If attachments are genuinely shared or transferable, do not delete an attachment merely for leaving a document. Use an appropriate linking model; if link metadata exists, model an association entity with a document-dependent lifecycle.

### Exercise 11. `@OneToOne` with AccountProfile

`UserAccount.profile` is `@OneToOne(mappedBy="account", orphanRemoval=true)`. Service calls `account.setProfile(null)`.

**Answer:** If profile is an eligible managed target and the object graph is updated consistently, the provider deletes AccountProfile on flush. Account stays alive; do not use cascade REMOVE from profile to account.

### Exercise 12. Moving a removed orphan to another parent

Code removes a child from parent A (with orphanRemoval) and adds the same instance to parent B before flush.

**Answer:** Not portable reparenting behavior; JPA does not require providers to "cancel orphan deletion" when a target is moved like this. If owner transfer is valid in the domain, change the mapping or identity management approach.

## 24. Guide to choosing orphanRemoval by domain

A quick design rule:

~~~text
       When child is removed from parent, should child still exist?
                           |
                  +--------+--------+
                  |                 |
                  No               Yes
                  |                 |
                  v                 v
     Child belongs to        Child has independent
     parent/aggregate        lifecycle or can be
     lifecycle               shared/transferred
                  |                 |
                  v                 v
         @OneToMany or        No orphanRemoval
         @OneToOne entity           |
         relationship?              +--- update FK / remove join row
              |                         / use business status
         +----+----+
         |         |
        Yes        No
         |         |
         v         v
    Consider    Choose suitable
    orphan      relationship/value
    Removal     model
         |
         v
    Helper methods + transaction
    + FKs/constraints + verify
    entity lifetime
~~~

Do not stop at "Does JPA allow placing this annotation here?". Check **lifecycle ownership rules**: which entity is responsible for creating, updating, and deleting the child; whether the child may be referenced by another aggregate; and whether the business needs to preserve history.

## 25. Key takeaways

- **`orphanRemoval = true`** is a policy deleting **target entities removed from an owning relationship**, designed for `@OneToOne` and `@OneToMany`.
- **CascadeType.REMOVE** triggers when the source entity is removed; **orphanRemoval** also handles a child removed from the association while the parent stays alive.
- **CascadeType.ALL does not automatically enable orphanRemoval**. The two configurations govern different mechanisms.
- When a managed source is removed, JPA has rules cascading removal to targets of an orphanRemoval relationship, even without declaring cascade REMOVE separately.
- In bidirectional relationships, **keep owning side and inverse side synchronized** via helper methods so the object graph reflects business intent.
- **Do not use orphanRemoval for shared or transferable entities** such as employees changing departments or songs shared across playlists.
- **There is no orphanRemoval on `@ManyToMany` and `@ElementCollection`**; those relationships have their own link/value semantics.
- **Orphan removal is not synonymous with `ON DELETE CASCADE`**; DB cascade only triggers on matching SQL actions in the database.
- **DELETE usually happens at flush**, still inside the transaction and rollbackable; do not treat List mutation as commit.
- **New/detached/removed targets must not be assumed to have the same portable orphan removal behavior** as managed targets.
- **Soft delete, bulk JPQL DELETE, and concurrency** need dedicated strategies; this annotation does not solve those problems automatically.

Core of the lesson: **enable `orphanRemoval` when a child entity is a dependent component of its parent and removing it from the relationship must mean deleting it from storage**. If the child still has an independent life, update the link instead of deleting the entity.
