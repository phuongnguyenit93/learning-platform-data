# Collection Tables, Join Columns, and Component Data Lifecycle

## 1. Why does a collection of values need a separate table?

In a Java object model, an entity can hold multiple values of the same type:

```java
private Set<String> phoneNumbers;
private List<SavedLocation> savedLocations;
private Map<String, String> preferences;
```

For example, a customer has multiple phone numbers, multiple saved locations, and multiple display preferences. These elements **belong to the customer**, and do not necessarily have independent business identity or exist apart from the customer. Hibernate ORM refers to this as a **collection of values** or **element collection**.

In a relational database, adding columns like `phone1`, `phone2`, `phone3` to the `customers` table caps the number of elements and makes querying very hard to scale. Therefore, a standard approach is placing the elements into a **separate table**, where each row represents one element and carries a **foreign key pointing to the owning entity**.

Example:

```text
customers                              customer_phone_numbers
┌────┬───────────────┐                 ┌─────────────┬────────────────┐
│ id │ full_name     │                 │ customer_id │ phone_number   │
├────┼───────────────┤                 ├─────────────┼────────────────┤
│  7 │ Lan Nguyen    │ ◄────────────── │      7      │ 0901234567     │
│  8 │ Minh Tran     │ ◄────────────── │      8      │ 0912345678     │
└────┴───────────────┘                 │      7      │ 0987654321     │
                                     └─────────────┴────────────────┘
```

Here, the `customer_phone_numbers` table has a **join column `customer_id`** and a value column `phone_number`. Hibernate can manage both through `@ElementCollection`, `@CollectionTable`, and `@JoinColumn` mappings.

This lesson explains how to configure those three annotations, the resulting table structure, the difference between value collections and entity collections, and what happens when elements are added, updated, or deleted within the owning entity's lifecycle.

## 2. Three foundational concepts

| Concept | Meaning | Typically declared with |
|---|---|---|
| **Owning entity (owner)** | Entity with its own identifier, e.g., `Customer` | `@Entity`, `@Id` |
| **Value element** | Data belonging to the owner, e.g., a `String` phone number or an `@Embeddable` address | `@ElementCollection` |
| **Collection table** | Table storing the elements, with a foreign key pointing to the owner | `@CollectionTable`, `@JoinColumn` |

In JPA/Hibernate, a value element is **not an independent entity**. It can be a basic type like `String`, `Integer`, `BigDecimal`, an enum, or an `@Embeddable` type. Elements are not managed like entities with their own primary keys; their lifecycle depends on the owner.

Diagram:

```mermaid
flowchart LR
    O["Customer @Entity<br/>id = 7"] --> P["customer_phone_numbers<br/>customer_id → customers.id"]
    O --> A["customer_saved_locations<br/>customer_id → customers.id"]
    P --> V1["String: 0901234567"]
    P --> V2["String: 0987654321"]
    A --> E1["SavedLocation @Embeddable"]
    A --> E2["SavedLocation @Embeddable"]
```

When the owner is persisted, modified, or removed, Hibernate uses the mapping to synchronize the corresponding rows in the collection table with the owner's lifecycle.

## 3. `@ElementCollection`: declaring a value collection

`@ElementCollection` belongs to Jakarta Persistence and is used on a collection-typed field or property containing **basic values or embeddable values**.

Simple example:

```java
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import java.util.HashSet;
import java.util.Set;

@Entity
public class Customer {
    @Id
    @GeneratedValue
    private Long id;

    @ElementCollection
    private Set<String> phoneNumbers = new HashSet<>();

    protected Customer() {}
}
```

Here, each phone number is just a `String` in a set belonging to `Customer`. They have no separate entity class and no `@Id`.

Per Jakarta Persistence, `@ElementCollection` defaults to `fetch = FetchType.LAZY`. Hibernate normally loads the collection when code actually accesses it; however, keep in mind this is a **fetch hint/contract implemented by the provider to the best of its ability**, and queries or fetch plans can cause it to be loaded eagerly.

Declaring `@ElementCollection` is not a way to turn every Java collection into a table. If the collection contains objects that must exist independently, have their own identifying keys, or are referenced by multiple owners, it may instead be an **entity relationship** such as `@OneToMany` or `@ManyToMany`.

## 4. `@CollectionTable`: specifying the collection storage table

`@CollectionTable` describes the table for an element collection, including its table name, schema/catalog, and link details to the owner.

Explicit declaration example:

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.UniqueConstraint;

import java.util.HashSet;
import java.util.Set;

@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "customer_phone_numbers",
    joinColumns = @JoinColumn(
        name = "customer_id",
        referencedColumnName = "id"
    ),
    uniqueConstraints = @UniqueConstraint(
        columnNames = {"customer_id", "phone_number"}
    )
)
@Column(name = "phone_number", nullable = false, length = 20)
private Set<String> phoneNumbers = new HashSet<>();
```

This snippet sits **inside the `Customer` entity**; the entity must have an `id` field mapped as its primary key.

Breakdown of each part:

- `@ElementCollection`: defines this as a value collection owned by `Customer`.
- `@CollectionTable(name = "...")`: elements reside in the `customer_phone_numbers` table.
- `@JoinColumn(name = "customer_id")`: the `customer_id` column sits **inside the collection table**; it stores the owner's ID.
- `referencedColumnName = "id"`: the referenced column on the owner's table is `customers.id`. If omitted, Hibernate typically references the owner's primary key by default.
- `@Column(name = "phone_number")`: the column for the **`String` element value** is `phone_number`.
- `@UniqueConstraint`: requests uniqueness on the `(customer_id, phone_number)` pair during schema generation; the same customer cannot store the same phone number twice.

**Distinguish the two column roles:** `@JoinColumn` points to the **owner**, whereas `@Column` on a basic element specifies the **element value**. Both columns live in the collection table, not in the `customers` table.

### Corresponding SQL

An illustrative PostgreSQL schema:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE customer_phone_numbers (
    customer_id BIGINT NOT NULL,
    phone_number VARCHAR(20) NOT NULL,
    CONSTRAINT fk_customer_phone_owner
        FOREIGN KEY (customer_id)
        REFERENCES customers(id),
    CONSTRAINT uk_customer_phone
        UNIQUE (customer_id, phone_number)
);
```

This is a **semantically equivalent schema design**. Exact constraint names, DDL order, column types, and whether a separate primary key is created for the collection table depend on schema migrations, the dialect, and how Hibernate generates DDL.

### Is `@CollectionTable` mandatory?

No. `@ElementCollection` can be used without declaring `@CollectionTable`; the provider applies default table/column naming rules based on metadata and the naming strategy. However, in real projects, **naming explicitly** usually makes the schema easier to read, reduces surprises during upgrades or naming strategy changes, and keeps migrations aligned.

## 5. `@JoinColumn`: the join column back to the owner

`@JoinColumn` inside `@CollectionTable(joinColumns = ...)` defines the foreign key from the collection table to the owning entity. Referring to it as a "join column" does not mean the elements are becoming separate entities.

```text
customer_phone_numbers.customer_id  ───►  customers.id
            foreign key                      primary key
```

Common attributes of `@JoinColumn`:

| Attribute | Purpose |
|---|---|
| `name` | Foreign key column name on the collection table |
| `referencedColumnName` | Referenced column name on the owner's table |
| `nullable` | Desired nullability of the join column in the schema |
| `foreignKey` | Declares FK constraint details during JPA schema generation |
| `columnDefinition` | Database-specific DDL syntax for the column, reducing portability |

In a normal collection table, the foreign key should be **NOT NULL** because a value should not exist without an owner. At the same time, the database should have an actual **foreign key constraint**; annotations do not replace the responsibility of ensuring schema migrations create the proper constraints.

### What if the owner has a composite primary key?

If the owner uses a multi-column primary key, the collection table may need multiple FK columns:

```java
@ElementCollection
@CollectionTable(
    name = "warehouse_tags",
    joinColumns = {
        @JoinColumn(
            name = "warehouse_region",
            referencedColumnName = "region"
        ),
        @JoinColumn(
            name = "warehouse_code",
            referencedColumnName = "code"
        )
    }
)
@Column(name = "tag")
private Set<String> tags = new HashSet<>();
```

This example assumes the owning entity `Warehouse` is mapped with a composite primary key consisting of `region` and `code`. Both join columns must reference the owner's key properly together. Wrong names or referenced columns will cause metadata/schema mismatches.

### How does it differ from `@JoinTable`?

- `@CollectionTable` is used for **collections of basic or embeddable values**.
- `@JoinTable` is typically used for relationships between **entities**, such as many-to-many or associations mapped via a join table.

Both annotations can produce a table carrying an FK, but they express **different object semantics and lifecycles**.

## 6. Complete example with basic values and `@Embeddable`

A system stores customers with phone numbers and multiple preferred delivery locations:

### 6.1. Embeddable value object

```java
package com.example.customer;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class SavedLocation {
    @Column(name = "location_label", length = 60, nullable = false)
    private String label;

    @Column(name = "city", length = 100, nullable = false)
    private String city;

    protected SavedLocation() {}

    public SavedLocation(String label, String city) {
        this.label = label;
        this.city = city;
    }

    public String getLabel() {
        return label;
    }

    public String getCity() {
        return city;
    }
}
```

`SavedLocation` has two data fields but **no `@Entity` and no `@Id`**. It represents a component value within the customer structure.

### 6.2. Entity owning two collections

```java
package com.example.customer;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "customer_phone_numbers",
        joinColumns = @JoinColumn(name = "customer_id"),
        uniqueConstraints = @UniqueConstraint(
            columnNames = {"customer_id", "phone_number"}
        )
    )
    @Column(name = "phone_number", nullable = false, length = 20)
    private Set<String> phoneNumbers = new HashSet<>();

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "customer_saved_locations",
        joinColumns = @JoinColumn(name = "customer_id")
    )
    @OrderColumn(name = "sort_position")
    private List<SavedLocation> savedLocations = new ArrayList<>();

    protected Customer() {}

    public Customer(String fullName) {
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public Set<String> getPhoneNumbers() {
        return phoneNumbers;
    }

    public List<SavedLocation> getSavedLocations() {
        return savedLocations;
    }
}
```

Differences between the two collections:

| `phoneNumbers` | `savedLocations` |
|---|---|
| Simple `String` elements | `SavedLocation` elements are `@Embeddable` |
| `Set` represents unique values per `equals/hashCode` | `List` represents ordered locations |
| `@Column` defines the column holding the string | Fields inside `@Embeddable` define multiple columns |
| Has a unique constraint on owner and phone number | Has `@OrderColumn` storing element order |

### 6.3. Reference SQL schema

```sql
CREATE TABLE customer_saved_locations (
    customer_id BIGINT NOT NULL,
    sort_position INTEGER NOT NULL,
    location_label VARCHAR(60) NOT NULL,
    city VARCHAR(100) NOT NULL,
    CONSTRAINT fk_saved_location_owner
        FOREIGN KEY (customer_id)
        REFERENCES customers(id),
    CONSTRAINT pk_saved_location
        PRIMARY KEY (customer_id, sort_position)
);
```

`@OrderColumn` instructs Hibernate to store list positions in the `sort_position` column (usually 0-based by default). A schema with composite primary key `(customer_id, sort_position)` prevents two elements from occupying the same position for the same owner, though exact constraint details belong to actual DDL/migration design.

### Why not declare SavedLocation as an Entity?

In this example, a saved location only makes sense when belonging to a customer. If the customer is deleted, those addresses no longer have meaning. Conversely, if a location is a canonical record shared across thousands of customers, needs independent querying/updating, and requires its own ID, it usually fits as an **entity** with a `@OneToMany` or `@ManyToMany` association depending on the domain.

## 7. Mapping a Map to a collection table

`@ElementCollection` can also map `Map<K, V>` when keys/values are supported as basic or embeddable values under the corresponding mapping rules.

Example of a customer having preferences:

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.MapKeyColumn;
import java.util.HashMap;
import java.util.Map;

@ElementCollection
@CollectionTable(
    name = "customer_preferences",
    joinColumns = @JoinColumn(name = "customer_id")
)
@MapKeyColumn(name = "preference_key", length = 50)
@Column(name = "preference_value", length = 200)
private Map<String, String> preferences = new HashMap<>();
```

DDL could be:

```sql
CREATE TABLE customer_preferences (
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    preference_key VARCHAR(50) NOT NULL,
    preference_value VARCHAR(200),
    CONSTRAINT uq_customer_preference_key
        UNIQUE (customer_id, preference_key)
);
```

`@MapKeyColumn` specifies **the column holding the key**, while `@Column` specifies **the column holding the value**. Because a Java `Map` holds one value per key, database design typically needs uniqueness on `(owner_id, map_key)` to avoid two conflicting rows for the same key.

Sample data:

```text
customer_preferences
customer_id | preference_key | preference_value
------------|----------------|-----------------
7           | language       | vi
7           | theme          | dark
8           | language       | en
```

When calling `customer.getPreferences().put("theme", "light")` inside a Session managing the owner, Hibernate can update the collection table to reflect the new value. Specific SQL depends on collection type, row keys, mapping, and dirty checking strategy.

## 8. Component data lifecycle depends on the owner

**Value elements have no independent lifecycle like entities.** When the owner is persisted, values in `@ElementCollection` are saved alongside the owner in the appropriate transaction. When the owner is removed, collection rows attached to the owner also fall within the scope of rows to be deleted. That is the most important lifecycle semantics of a value collection.

Consider a snippet using native Hibernate:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public class CustomerService {

    private final SessionFactory sessionFactory;

    public CustomerService(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public Long createCustomer() {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                Customer customer = new Customer("Lan Nguyen");
                customer.getPhoneNumbers().add("0901234567");
                customer.getPhoneNumbers().add("0987654321");
                customer.getSavedLocations().add(
                    new SavedLocation("Home", "Hanoi")
                );

                session.persist(customer);
                tx.commit();

                return customer.getId();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        }
    }
}
```

On commit, Hibernate synchronizes the customer data and the necessary component rows. In the illustrative schema, the result could be:

```text
customers:
  id = 7, full_name = 'Lan Nguyen'

customer_phone_numbers:
  (7, '0901234567')
  (7, '0987654321')

customer_saved_locations:
  (7, 0, 'Home', 'Hanoi')
```

ID `7` is illustrative; actual values depend on key generation.

### Adding an element

While `Customer` is managed:

```java
Customer customer = session.find(Customer.class, customerId);
customer.getPhoneNumbers().add("0933000000");
```

Hibernate tracks collection changes and on flush writes the necessary changes to the database per the mapping. With a `Set<String>` having an explicit value key, the ORM can handle the addition as an insert of the corresponding row.

### Removing an element

```java
Customer customer = session.find(Customer.class, customerId);
customer.getPhoneNumbers().remove("0987654321");
```

This operation means **removing the value from the owner's collection**. It does not call `entityManager.remove(...)` on a child entity, because `String` is not an entity.

### Modifying an attribute inside an embeddable

With `SavedLocation`, Hibernate can detect changes to component values inside the collection:

```java
Customer customer = session.find(Customer.class, customerId);
SavedLocation location = customer.getSavedLocations().get(0);

// If SavedLocation provides a valid mutation method:
location.setCity("Da Nang");
```

This example assumes the application added `setCity(...)` to `SavedLocation`. For value objects favoring immutability, you can **replace the element with a new instance** instead of mutating in place:

```java
customer.getSavedLocations().set(
    0,
    new SavedLocation("Home", "Da Nang")
);
```

Whether the final SQL is a row `UPDATE`, a `DELETE` followed by `INSERT`, or other statements depends on the mapping, element identifiability, and Hibernate implementation. Do not assume a small change on a Java collection always produces a single SQL statement.

### Clearing the entire collection

```java
Customer customer = session.find(Customer.class, customerId);
customer.getPhoneNumbers().clear();
```

Inside a transaction, this empties the collection and Hibernate synchronizes the persisted state. This operates on **rows of the value table**, not deleting the owning entity.

### Deleting the owner

```java
Customer customer = session.find(Customer.class, customerId);
session.remove(customer);
```

By mapping semantics, element collections depend on the owner and are not retained as independent entities. Hibernate typically orders the deletion of collection rows appropriately to avoid violating foreign keys. If you need the database to delete rows automatically when the owner is deleted via direct SQL, verify that **`ON DELETE CASCADE` actually exists in the database** or have another cleanup procedure; JPA annotations alone do not guarantee every SQL operation outside Hibernate cascades the same way.

## 9. Why doesn't `@ElementCollection` have `cascade` and `orphanRemoval` like `@OneToMany`?

For an entity association:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

`OrderLine` is an **entity** with its own ID and lifecycle. Thus, `cascade` and `orphanRemoval` are options controlling how operations propagate and how entities detached from the relationship are handled.

By contrast:

```java
@ElementCollection
private Set<String> phoneNumbers;
```

`String` is a **component value**. `@ElementCollection` has no `cascade` or `orphanRemoval` attributes; when a value is removed from the collection, Hibernate manages the corresponding row data according to the owner's lifecycle. You do not need, and cannot directly apply, `orphanRemoval = true` to `@ElementCollection`.

This distinction matters greatly when migrating a design from a **value collection** to an **entity association**. As soon as an element becomes an entity with an ID, link rules, cascading, orphan removal, and relationship ownership must all be re-evaluated.

## 10. How `Set`, `List`, bag, and `Map` affect schema and SQL

The Java collection type tells Hibernate the rules for elements, ordering, and duplicates.

| Collection | Java characteristic | Mapping consideration |
|---|---|---|
| `Set<E>` | No duplicate elements per `equals/hashCode` | Uniqueness in the database should still be declared if it is an invariant |
| `List<E>` with `@OrderColumn` | Persists element positions | Table needs position column; inserting/removing in the middle can update many positions |
| `List<E>` without an order column | May be treated by Hibernate as a bag or follow configuration semantics | Does not guarantee preserving database order as expected without explicit mapping |
| `Map<K,V>` | Each key maps to one value | Key column via `@MapKeyColumn`; `(owner, key)` uniqueness |
| `Collection<E>` / bag | May allow duplicate elements without separate positions | ORM may need to delete and recreate rows on change to synchronize |

### `@OrderColumn` vs. `@OrderBy`

**`@OrderColumn`** stores **the actual position in the list**:

```java
@ElementCollection
@CollectionTable(
    name = "customer_saved_locations",
    joinColumns = @JoinColumn(name = "customer_id")
)
@OrderColumn(name = "sort_position")
private List<SavedLocation> savedLocations = new ArrayList<>();
```

If elements are swapped using `Collections.swap(...)`, Hibernate must reflect the new order into the `sort_position` column on flush.

**`@OrderBy`** describes **query-time sorting** by an attribute/value of the element, not persisting arbitrary user-defined positions:

```java
@ElementCollection
@CollectionTable(
    name = "customer_saved_locations",
    joinColumns = @JoinColumn(name = "customer_id")
)
@OrderBy("city ASC")
private List<SavedLocation> savedLocations = new ArrayList<>();
```

If the requirement is "users drag and drop addresses in priority order", `@OrderColumn` usually fits better. If the requirement is "always display sorted by city name", `@OrderBy` expresses that intent more accurately.

### Note on fetch-joining multiple bags

When join-fetching two multi-element collections simultaneously, SQL results can create a **Cartesian product** of rows and sharply increase row counts. Hibernate may also throw `MultipleBagFetchException` when simultaneously fetching multiple bags. To avoid this cost and limitation, you can:

- Query collections individually as needed instead of fetching all at once.
- Use DTO/projection queries for read screens needing only a few fields.
- Choose suitable collection types, batch fetching, or fetch plans.

Do not switch from `List` to `Set` merely to "silence a fetch error" if the domain genuinely needs ordering or duplicate elements.

## 11. `@AttributeOverride` for `@Embeddable` in a collection table

An `@Embeddable` can be reused in multiple places. When each table needs different column names, override the mapping at the usage site.

Value object example:

```java
@Embeddable
public class Address {
    private String street;
    private String city;

    protected Address() {}

    public Address(String street, String city) {
        this.street = street;
        this.city = city;
    }
}
```

Inside the entity:

```java
@ElementCollection
@CollectionTable(
    name = "customer_addresses",
    joinColumns = @JoinColumn(name = "customer_id")
)
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "address_street", length = 150)
    ),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "address_city", length = 100)
    )
})
private Set<Address> addresses = new HashSet<>();
```

The element's `street` and `city` fields are mapped to `address_street` and `address_city` in the `customer_addresses` table. This adjusts the **value columns**; `customer_id` remains the owner column declared via `@JoinColumn`.

With `Set<Address>`, the value object's `equals()` and `hashCode()` must be defined consistently with value semantics and immutability rules. If the project needs to keep multiple identical addresses or edit addresses independently, `Set<Embeddable>` may not be the right choice.

## 12. Performance issues and SQL behavior when collections change

Hibernate does not always have a stable identifying key for **each element** in a value collection. For a bag lacking an order column or separate key columns, the ORM can struggle to pinpoint which exact row matches a modified element. In some mappings, Hibernate chooses to **delete all collection rows for the owner and reinsert the remaining elements**.

Example:

```text
Before:
  (customer_id=7, value=A)
  (customer_id=7, value=B)
  (customer_id=7, value=C)

After removing B:
  Collection in Java: [A, C]

Some mappings may generate:
  DELETE FROM collection_table WHERE customer_id=7
  INSERT (7, A)
  INSERT (7, C)

Other mappings can delete B's row directly.
```

Therefore, evaluate **element counts**, **collection type**, **row-identifying columns**, and actual SQL. For thousands of frequently updated elements, a child entity table with stable IDs is often more efficient and easier to query than an element collection.

### Some practical strategies

1. **Small collections tightly owned by the owner:** `@ElementCollection` is usually suitable and keeps the domain readable.
2. **Very large collections or frequent per-element updates:** evaluate creating a child `@OneToMany` entity with its own key, indexes, and appropriate transactions.
3. **Display-only lists:** consider query projections instead of always loading the entity and entire collections.
4. **Frequent queries by element value:** create indexes in the collection table, e.g., on `customer_id` or `(customer_id, phone_number)`.
5. **Writing many rows:** observe SQL, JDBC batching, and transaction size; do not assume a collection API call maps to a single statement.

### N+1 and lazy fetching

With default LAZY fetching, the following code can issue one collection query for **each** customer:

```java
List<Customer> customers = session.createQuery(
    "from Customer",
    Customer.class
).getResultList();

for (Customer c : customers) {
    System.out.println(c.getPhoneNumbers().size());
}
```

This is a form of N+1 query when iterating over multiple owners. It can be addressed with selective fetch joins, batch fetching, subselect fetching, or specialized queries depending on context.

Example fetch-joining one collection:

```java
Customer customer = session.createQuery(
    "select distinct c from Customer c " +
    "left join fetch c.phoneNumbers " +
    "where c.id = :id",
    Customer.class
).setParameter("id", customerId)
 .getSingleResult();
```

This query loads `phoneNumbers` within the Session scope, which is useful when a service needs to copy data into a DTO before closing the Session. Avoid join-fetching multiple collections en masse if you do not need them.

## 13. Sessions, transactions, and detached entities

An `@ElementCollection` belongs to its owner's persistence context. Once the Session closes, the collection may still be uninitialized if mapped as LAZY.

Example:

```java
Customer customer;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        customer = session.find(Customer.class, customerId);
        tx.commit();
    } catch (RuntimeException e) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw e;
    }
}

// Session is closed; if the collection was not loaded,
// the line below may throw LazyInitializationException:
int count = customer.getPhoneNumbers().size();
```

The safe approach is to access the collection while the transaction/session is still open or return a DTO:

```java
public record CustomerContactDto(
    Long id,
    Set<String> phoneNumbers
) {}

public CustomerContactDto findContacts(long customerId) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            Customer customer = session.find(Customer.class, customerId);
            if (customer == null) {
                throw new IllegalArgumentException(
                    "Customer not found: " + customerId
                );
            }

            CustomerContactDto dto = new CustomerContactDto(
                customer.getId(),
                Set.copyOf(customer.getPhoneNumbers())
            );

            tx.commit();
            return dto;
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
```

The DTO copies data out of the persistence context, preventing the HTTP/serialization layer from inadvertently triggering SQL when building the response. The snippet uses a Java version with `record` and `Set.copyOf`; in older Java environments, replace with a DTO class and `new HashSet<>(...)`.

## 14. Database constraints: FK, uniqueness, indexes, and deletes

Annotations express mapping intent, while **the actual schema** determines how the database protects data when writers outside Hibernate act on it.

### Foreign key

```sql
ALTER TABLE customer_phone_numbers
ADD CONSTRAINT fk_customer_phone_owner
FOREIGN KEY (customer_id)
REFERENCES customers(id);
```

This constraint prevents a phone number row from referencing a nonexistent customer.

### Uniqueness

```sql
ALTER TABLE customer_phone_numbers
ADD CONSTRAINT uq_customer_phone
UNIQUE (customer_id, phone_number);
```

It protects value uniqueness per owner, even when data is inserted via direct SQL. A Java `Set` only guarantees non-duplication inside **the Java collection per equality rules**; it does not universally create database uniqueness.

### Index

```sql
CREATE INDEX ix_customer_phone_owner
    ON customer_phone_numbers(customer_id);
```

An index on the FK column helps when frequently loading phone numbers by customer ID. Note that an existing unique index/constraint on `(customer_id, phone_number)` can already serve many queries filtering by `customer_id`; adding a separate index should be based on query plans and workload to avoid redundancy.

### ON DELETE CASCADE

```sql
ALTER TABLE customer_phone_numbers
ADD CONSTRAINT fk_customer_phone_owner
FOREIGN KEY (customer_id)
REFERENCES customers(id)
ON DELETE CASCADE;
```

This is an **alternative when creating the FK**—do not run it alongside the `ADD CONSTRAINT fk_customer_phone_owner` above if that constraint already exists. When `ON DELETE CASCADE` is enabled in the schema, the database deletes collection rows when the owner is deleted, even via direct SQL. Hibernate still has its own collection management rules; verify how the ORM coordinates with actual DDL to avoid wrong assumptions about the timing or origin of DELETE statements.

## 15. When to choose a child entity instead of an element collection?

Suppose an order has a list of line items with quantity, unit price, delivery status, and edit history. Even though `OrderLine` might look like a "component of Order", it usually needs to be identified individually for updating, auditing, or referencing.

| Criterion | `@ElementCollection` | `@OneToMany` to child entity |
|---|---|---|
| Does the element have its own `@Id`? | No | Yes |
| Manage element lifecycle independently? | No, depends on owner | Possible; use cascade/orphan removal as needed |
| Query directly by element ID? | No entity ID | Yes |
| Data shared across multiple owners? | Not a suitable model | Can design an appropriate entity relationship |
| Modifying one element in a large collection | Can trigger lots of SQL depending on mapping | Can update the entity identified by ID |
| Small value model without identity | Suitable | Can overcomplicate the domain |
| Needs auditing, soft delete, separate element version | Usually unsuitable | More suitable |

**Good examples for element collections:** secondary phone numbers, small label strings, language/display preferences, user-specific value-object addresses.

**Good examples for entities:** `OrderLine` needing its own ID; `Comment` with author and moderation status; `Attachment` with lifecycle, URL, access permissions, and soft delete; a `Category` shared across many products.

Do not decide solely by the number of columns on an element: an embeddable with five columns can still be a value object; an element with only a name and ID that needs independent querying can still be an entity.

## 16. Common pitfalls and how to spot them

### "Using `@OneToMany` to store `Set<String>`"

`@OneToMany` is for relationships with a **target entity**, not a set of plain strings. For `Set<String>`, use `@ElementCollection`.

### "Having `@CollectionTable` means `@ElementCollection` isn't needed"

`@CollectionTable` is only metadata for the collection table; you must explicitly declare this as an **element collection** with `@ElementCollection`.

### "`@JoinColumn` is created in the `Customer` table"

No. In `@CollectionTable`, the `customer_id` column lives **inside the collection table** and points to the owner.

### "Deleting a phone number with `entityManager.remove(phone)`"

Wrong object model: `String` is not an entity. Modify the managed collection using `remove(...)` and commit the transaction.

### "Element collection needs `orphanRemoval=true`"

There is no `orphanRemoval` attribute on `@ElementCollection`. The lifecycle of value elements depends on the owner by definition of the mapping.

### "`Set` guarantees UNIQUE in the database"

You cannot rely on Java's `Set` properties to replace a DB unique constraint; data may be written by other programs. Place constraints according to invariants that need protection.

### "`List` always keeps the exact order after reading back"

Not guaranteed. If order is part of the data that must be persisted, declare `@OrderColumn`. `@OrderBy` specifies query-time sorting by value, which carries different semantics.

### "Changing one value only emits a single UPDATE"

SQL may be UPDATE, DELETE/INSERT, or deleting and reinserting multiple rows depending on collection structure. Inspect actual SQL/logs when tuning performance.

### "Deleting the owner via SQL deletes values just like Hibernate remove"

Only true if the schema has **ON DELETE CASCADE** or the app/DB performs other cleanup. Hibernate cannot manage lifecycle for a direct DELETE executed outside Hibernate without a coordination mechanism.

### "Collections can lazy load after closing the Session"

If the collection is uninitialized, accessing it outside the Session usually leads to `LazyInitializationException`. Load needed data inside the service and return DTOs or use a clear fetch plan.

## 17. Practice exercise: accounts and contact methods

Requirements:

- `Account` has a numeric ID, username, and multiple secondary emails.
- Secondary emails exist only within the scope of the account.
- Storing two identical secondary emails for the same account is not allowed.
- Emails are stored in the `account_emails` table, with FK column `account_id` and value column `email_address`.
- When removing an email from the Set inside a transaction, the related row no longer exists in the table after changes are synchronized.

A reference mapping:

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "accounts")
public class Account {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "username", nullable = false, unique = true)
    private String username;

    @ElementCollection
    @CollectionTable(
        name = "account_emails",
        joinColumns = @JoinColumn(
            name = "account_id",
            referencedColumnName = "id"
        ),
        uniqueConstraints = @UniqueConstraint(
            columnNames = {"account_id", "email_address"}
        )
    )
    @Column(name = "email_address", nullable = false, length = 254)
    private Set<String> secondaryEmails = new HashSet<>();

    protected Account() {}

    public Account(String username) {
        this.username = username;
    }

    public Set<String> getSecondaryEmails() {
        return secondaryEmails;
    }
}
```

A transaction interacting with the collection:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Account account = session.find(Account.class, accountId);
        if (account == null) {
            throw new IllegalArgumentException("Account not found");
        }

        account.getSecondaryEmails().add("support@example.test");
        account.getSecondaryEmails().remove("old@example.test");

        tx.commit();
    } catch (RuntimeException e) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw e;
    }
}
```

Suitable database schema:

```sql
CREATE TABLE account_emails (
    account_id BIGINT NOT NULL,
    email_address VARCHAR(254) NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(id),
    UNIQUE (account_id, email_address)
);
```

The DDL example assumes `accounts(id)` already exists with type `BIGINT` and a unique constraint on `username` is set as required. Practical verification should cover paths for creating the owner, adding emails, removing emails, and deleting the account; when schemas are managed by migrations, do not rely entirely on DDL auto-generation.

## 18. Design principles to remember

1. **Use `@ElementCollection` for collections of basic or `@Embeddable` types** when elements are values belonging to the owner and lack independent identity.
2. **`@CollectionTable` defines the storage table; `@JoinColumn` defines the FK from that table to the owner; `@Column` or the embeddable's columns describe element values.**
3. **A collection table is a real relational table:** consider foreign keys, uniqueness, indexes, nullability, list positioning, and schema migrations.
4. **Modify collections inside a Session managing the owner**, then flush/commit per transaction; value elements have no standalone `EntityManager.remove()`.
5. **Collection lifecycle is bound to the owner.** Deleting the owner via ORM triggers collection cleanup; deleting via external SQL requires database cascades or appropriate cleanup.
6. **Collection type affects semantics.** `Set` controls duplicates via Java equality, `List` may need `@OrderColumn`, and `Map` needs a key column.
7. **Do not guess SQL from a Java operation.** Hibernate can emit multiple DELETE/INSERT/UPDATE statements, especially with bags or structures lacking stable row keys.
8. **Consider a child entity when the component grows in domain complexity.** If it needs an ID, auditing, soft delete, independent updates, or sharing across multiple owners, evaluate an entity relationship.

The most important distinction is that **a collection table is simply a storage mechanism for values belonging to one entity**, whereas **an entity association represents a relationship between entities with their own identities and lifecycles**. Once you separate these two cases, you will choose the right mapping and gain better control over data integrity, transactions, and Hibernate ORM performance.

### Official references for further reading

- [Hibernate ORM User Guide — Collections](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#collections)
- [Hibernate ORM User Guide — Collections of basic values and embeddables](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#collections-value)
- [Hibernate ORM User Guide — Embeddable values](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#embeddables)
- [Jakarta Persistence — specification](https://jakarta.ee/specifications/persistence/)
