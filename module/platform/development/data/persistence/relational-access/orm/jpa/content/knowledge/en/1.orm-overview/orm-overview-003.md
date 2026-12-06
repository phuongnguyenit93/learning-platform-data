# Distinguishing Entities, Value Objects, DTOs, and Table Rows

In a Java application storing data in a relational database, the same information can appear in multiple forms: an **entity** managed by JPA, a **value object** inside an entity, a **DTO** sent over an API, and a **row** stored in an SQL table. These four concepts may contain similar-looking fields, yet they **differ in identity, responsibility, lifecycle, and update semantics**.

This lesson places them in the context of ORM (Object–Relational Mapping) with the Jakarta Persistence API (JPA). The goal is to understand the nature of each type, recognize the boundary between the object model and the relational model, and choose the right data representation when designing applications.

## 1. The Big Picture: One Customer, Four Perspectives

Suppose a system stores customer information:

- A customer has identifier `101`, name `An`, and address `12 Nguyễn Trãi, Hà Nội, 100000`.
- A customer remains **the same customer** when changing their name or moving house.
- An address can be described by the triplet `(street, city, postalCode)`.
- The customer list API returns only `id`, `name`, and `city`.
- In the database, these columns reside in one or more table rows.

Looking at the information above, we have:

| Concept | Example | Core Question |
|---|---|---|
| **Entity** | `Customer` with `id = 101` | **Which customer** is this, and how does the customer's state change? |
| **Value object** | `Address("12 Nguyễn Trãi", "Hà Nội", "100000")` | What is the **address value**? |
| **DTO** (*Data Transfer Object*) | `CustomerSummaryDto(101, "An", "Hà Nội")` | **Which fields** does the recipient need to exchange? |
| **Database row** | Row `id=101` of table `customer` | How is the data **stored as SQL columns and constraints**? |

A visual model:

```text
                  JAVA APPLICATION

     Customer (entity, id=101)
         |
         +-- name = "An"
         |
         +-- Address (value object)
               street, city, postalCode
         |
         +-- JPA manages state and mapping
                   |
                   v
              DATABASE
              customer table
             +-----+------+----------------+--------+-------------+
             | id  | name | street         | city   | postal_code |
             +-----+------+----------------+--------+-------------+
             | 101 | An   | 12 Nguyễn Trãi | Hà Nội | 100000      |
             +-----+------+----------------+--------+-------------+

     API can read Customer and create:
     CustomerSummaryDto(101, "An", "Hà Nội")
```

The diagram shows one common mapping; there is no rule forcing every entity to correspond to exactly one row, or every value object to reside in the same table as its owning entity.

## 2. Entity: Has Identity and Lifecycle

### 2.1. Identity Matters More Than the Set of Attributes

An **entity** is an object identified by its **identity**, typically persisting across many attribute changes.

For example, customer `101` is named `An` today and changes to `An Nguyễn` tomorrow. The state changed, yet from a business perspective it is still the same customer. Conversely, two customers with the same name and same address are still two distinct entities if their identities differ.

In JPA, a class mapped as an entity usually has:

- `@Entity` to declare the type of object that can be managed by a persistence provider.
- `@Id` or `@EmbeddedId` to describe the **identifier key in the JPA mapping**.
- `@Table`, `@Column`, `@ManyToOne`, `@OneToMany`, and other annotations when configuring mapping to the relational model.
- A no-arg constructor with `public` or `protected` visibility as commonly required by JPA; a standard entity class also cannot be declared `final`.

Simplified example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    protected Customer() { } // For JPA

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        this.name = newName;
    }
}
```

Here, `id` identifies a persisted `Customer` instance. The `rename` method models a state change with business semantics; there is no need to expose arbitrary setters for every attribute.

**Distinguish three forms of identity that are easily confused:**

1. **Business identity:** the rule identifying a real-world entity, such as a system-issued customer code. It may or may not coincide with the storage key.
2. **JPA identifier:** the attribute marked `@Id`/`@EmbeddedId`, used to identify the entity in the persistence model.
3. **Java object identity:** reference comparison with `==`, which only answers whether two variables point to the same instance in memory.

Within a **persistence context**, JPA maintains a single managed instance per pair of entity type and identifier key. However, after detaching the entity from the context, in another transaction, or after reloading, multiple Java instances can represent the same data row. Hence, `==` is not a general check for whether two entities share the same business identity.

### 2.2. Entities Have JPA Management States

An entity can transition through common states:

| State | Meaning | Consequence to Remember |
|---|---|---|
| **New / transient** | Object just created with `new`, not yet managed by a persistence context | Changes to the object do not automatically generate SQL statements |
| **Managed / persistent** | Entity currently managed by a persistence context | JPA can detect changes and synchronize them via *dirty checking* |
| **Detached** | Entity was once managed but is no longer attached to that context | Direct edits do not automatically update the database |
| **Removed** | Entity marked for deletion in the context | Delete statement is synchronized per flush/transaction rules |

Example inside a transaction:

```java
Customer customer = entityManager.find(Customer.class, 101L);
customer.rename("An Nguyễn");

// customer is managed: JPA can detect that name changed.
entityManager.flush(); // Synchronize changes to DB inside the transaction.
```

You do not necessarily have to call `UPDATE` manually every time you modify a managed entity. However, **`flush()` does not mean `commit()`**: SQL may have been sent, yet transaction confirmation and visibility to other transactions still depend on commit and isolation levels.

After `entityManager.clear()` or when the persistence context ends, the object can become *detached*. Modifying a detached instance is not automatically saved; `merge` can copy the state of a detached entity into a managed instance and return that managed instance.

### 2.3. Entities Can Carry Business Behavior

An entity does not have to be just a data bag. For domains with rules, operations such as `cancelOrder()`, `changeShippingAddress()`, or `increaseQuantity()` can be encapsulated inside the entity to protect state validity.

In Domain-Driven Design (DDD), a *domain entity* is a business concept identified by identity. A **JPA entity** is a persistence technology concept. One class can fulfill both roles, though they are not always one and the same: complex systems may separate the domain model from persistence-layer entities.

## 3. Value Object: Defined by Attributes, Not Identity

### 3.1. Two Identical Addresses Can Be the Same Value

A **value object** describes a concept by the **set of attributes forming its value**. For example:

```text
Address("12 Nguyễn Trãi", "Hà Nội", "100000")
Address("12 Nguyễn Trãi", "Hà Nội", "100000")
                        => same address value
```

We usually do not care "whether address instance A is the exact same instance as address instance B"; what matters is whether they have the same street, city, and postal code.

A good value object typically:

- Has **clear business semantics**: `Money`, `Address`, `DateRange`, `EmailAddress`.
- Compares by **component values**, not by a database-assigned ID.
- Is treated as **immutable**: to change a value, create a new value and replace the old one.
- Enforces relevant invariants, such as a date range requiring `start <= end`.
- Has no independent lifecycle simply because it is part of its owning entity.

Not every class with a few fields or every immutable class is automatically a value object. What decides it is its **role and semantics in the business domain**.

### 3.2. Representing Value Objects with `@Embeddable`

JPA provides `@Embeddable` and `@Embedded` to map a group of attributes into an owning entity. Address example:

```java
package com.example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.util.Objects;

@Embeddable
public class Address {
    @Column(name = "street", nullable = false)
    private String street;

    @Column(name = "city", nullable = false)
    private String city;

    @Column(name = "postal_code", nullable = false)
    private String postalCode;

    protected Address() { } // JPA needs to instantiate the object

    public Address(String street, String city, String postalCode) {
        this.street = requireText(street, "street");
        this.city = requireText(city, "city");
        this.postalCode = requireText(postalCode, "postalCode");
    }

    private static String requireText(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return text;
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
    public String getPostalCode() { return postalCode; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Address that)) return false;
        return Objects.equals(street, that.street)
            && Objects.equals(city, that.city)
            && Objects.equals(postalCode, that.postalCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, postalCode);
    }
}
```

The class above is **immutable at the business API level**: it exposes no setters, and all required values are passed through the constructor. However, to support JPA mapping portably across providers, fields are not declared `final`, a no-arg constructor is provided, and JPA can populate values via its persistence mechanism. If you want to use a Java `record` or a strictly immutable class as an embeddable, check the Jakarta Persistence version and the capabilities of your specific provider.

An entity can contain this value object:

```java
package com.example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 150)
    private String name;

    @Embedded
    private Address address;

    protected Customer() { }

    public Customer(String name, Address address) {
        rename(name);
        moveTo(address);
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public Address getAddress() { return address; }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.name = newName;
    }

    public void moveTo(Address newAddress) {
        if (newAddress == null) {
            throw new IllegalArgumentException("Address is required");
        }
        this.address = newAddress; // Replace with a new value
    }
}
```

Example:

```java
Customer customer = entityManager.find(Customer.class, 101L);
Address newAddress = new Address("5 Lê Lợi", "Đà Nẵng", "550000");
customer.moveTo(newAddress);

// JPA records the change on the managed Customer entity.
// Address is not an independently persisted entity in this example.
```

In the default mapping just shown, the fields of `Address` become the `street`, `city`, and `postal_code` columns in the `customer` table. There is no separate `address` table just because we created an `Address` class.

### 3.3. Where Do Value Objects Differ from Entities?

Consider two cases:

- **Shipping address** of an order: the value can be captured at order placement time and replaced if the user changes address. A value object design is usually suitable.
- **Warehouse** with a warehouse code, staff, inventory, and its own lifecycle: even if two warehouses sit at the same street address, they are still two distinct objects. A warehouse should be an entity.

The same data—"street name, city"—can belong to a value object or an entity depending on requirements. **Having a separate table is not enough to conclude it is a business entity**; conversely, an entity can map across multiple tables.

Besides `@Embeddable`, simple values can be mapped via `@Convert`/`AttributeConverter` (e.g., `EmailAddress` ↔ a string column). A collection of value objects can be mapped via `@ElementCollection`, in which case JPA typically uses a separate collection table. Different storage layouts do not remove the meaning of being "identified by value".

## 4. DTO: Data Designed for a Communication Boundary

### 4.1. DTOs Exist to Transfer Data

A **DTO (Data Transfer Object)** is a data type used to transfer information across layers, processes, or systems, for example:

- A controller returning JSON data to a browser.
- A service receiving parsed data from a request.
- Two services exchanging messages.
- A query layer returning a *projection* containing only the fields needed for display.

A DTO does not have to reflect the full structure of an entity or table. It is dictated by the **communication contract** between sender and receiver.

For example, a customer list page only needs ID, name, and city:

```java
package com.example.api;

public record CustomerSummaryDto(
    Long id,
    String name,
    String city
) { }
```

`CustomerSummaryDto` here is a Java `record`, yet **a Java record is not an "SQL record/row"**. It is Java syntax for creating a data-carrier type with a constructor, accessors, `equals`, `hashCode`, and `toString` based on the declared components. The name `record` in Java and "row/record" in relational SQL are merely homonyms; they are two different concepts.

A DTO can use a `record`, a regular class, or another type suitable for the serialization/transport library. **DTO is an architectural role, not a JPA annotation.**

### 4.2. Building DTOs from Entities or Direct Queries

There are two common ways to construct `CustomerSummaryDto`.

**Approach 1: mapping from a loaded entity.**

```java
Customer customer = entityManager.find(Customer.class, 101L);

CustomerSummaryDto dto = new CustomerSummaryDto(
    customer.getId(),
    customer.getName(),
    customer.getAddress().getCity()
);
```

The advantage is simplicity and the ability to reuse entity logic. The drawback is that if a screen only needs three fields and loads a large graph, fetching the entity may waste queries or memory unnecessarily.

**Approach 2: JPQL constructor projection, creating DTOs directly from query results.**

```java
var result = entityManager.createQuery(
    """
    select new com.example.api.CustomerSummaryDto(
        c.id, c.name, c.address.city
    )
    from Customer c
    where c.address.city = :city
    """,
    CustomerSummaryDto.class
)
.setParameter("city", "Hà Nội")
.getResultList();
```

In this query, JPA instantiates `CustomerSummaryDto` via the matching constructor. The returned list **does not contain managed `Customer` entities** simply because the data originates from the entity's table.

Note: `CustomerSummaryDto` requires its fully qualified class name in a JPQL constructor expression and a constructor matching the selected data types. When using native SQL queries, mapping to a DTO depends on a different API or mapping configuration; it does not automatically behave like a JPQL constructor projection.

### 4.3. Input DTOs and Output DTOs Can Differ

Example:

```java
public record CreateCustomerRequest(
    String name,
    String street,
    String city,
    String postalCode
) { }

public record CustomerDetailResponse(
    Long id,
    String name,
    String street,
    String city,
    String postalCode
) { }
```

A creation request does not contain the server-generated ID; the response includes the ID exposed to the client. An admin endpoint may return extra fields that a public endpoint does not. Having DTOs tailored to each use case helps control accepted/exposed data and avoids coupling clients tightly to the persistence structure.

When creating a record, the service translates the DTO into an entity and value object:

```java
public CustomerDetailResponse create(
    CreateCustomerRequest request,
    EntityManager entityManager
) {
    Address address = new Address(
        request.street(), request.city(), request.postalCode()
    );
    Customer customer = new Customer(request.name(), address);
    entityManager.persist(customer);

    // Assumes the method runs within an appropriate transaction;
    // when the ID becomes available depends on the key generation strategy/provider.
    return new CustomerDetailResponse(
        customer.getId(),
        customer.getName(),
        customer.getAddress().getStreet(),
        customer.getAddress().getCity(),
        customer.getAddress().getPostalCode()
    );
}
```

This illustrates the conversion; in real applications, transaction boundaries are typically placed at the service layer and input validation is performed at the API boundary. With different key generation strategies or providers, a flush may be needed before the ID is guaranteed to be available.

### 4.4. Why Not Return JPA Entities Directly from an API?

Returning entities directly may still work in small examples, but it carries concrete design risks:

- **Exposing data outside the contract:** entities may hold internal fields clients must not see.
- **Bidirectional relationships and serialization loops:** `Customer -> orders -> customer` can create circular references.
- **Lazy loading:** a serializer touching an unloaded relationship after the persistence context closes can fail; if the context stays open, it may trigger unintended queries.
- **Coupling the API to persistence:** renaming a mapped column, changing a relationship, or splitting an entity can accidentally alter JSON output.
- **Over-posting / mass assignment:** binding a request directly to an entity can allow internal attributes to be modified without control.

DTOs establish a clear boundary. Even if a DTO has an `id`, it **does not become an entity**: JPA does not dirty-check a DTO object and does not automatically save changes made to a DTO back to a table.

## 5. Table Row: Relational Representation at the Storage Layer

### 5.1. A Row Is a Tuple of Column Values

In a relational database, a table consists of columns and rows. A **row** is a tuple of values conforming to the table schema; it has no Java methods, Java constructors, or JPA `managed/detached` state.

With the `Customer` + `Address` mapping above, an illustrative schema is:

```sql
CREATE TABLE customer (
    id          BIGINT PRIMARY KEY,
    name        VARCHAR(150) NOT NULL,
    street      VARCHAR(255) NOT NULL,
    city        VARCHAR(255) NOT NULL,
    postal_code VARCHAR(30) NOT NULL
);
```

Sample data:

| id | name | street | city | postal_code |
|---:|---|---|---|---|
| 101 | An | 12 Nguyễn Trãi | Hà Nội | 100000 |
| 102 | Bình | 8 Trần Phú | Huế | 530000 |

The DDL is simplified for structural clarity; auto-generated ID syntax differs across PostgreSQL, Oracle, MySQL, and other DBMSs. When using `@GeneratedValue(strategy = IDENTITY)`, configure the generated column appropriately for the DBMS/provider.

In this table:

- Column `id` is the primary key of the `customer` table.
- The three columns `street`, `city`, and `postal_code` represent the `Address` value object embedded inside `Customer`.
- JPA reads column values to reconstruct the entity and embedded object.
- SQL queries can select a subset of columns, join multiple tables, or compute derived fields; a query result does not have to correspond to a whole entity.

### 5.2. One Entity Does Not Always Equal One Row

For example, an `Order` entity with multiple `OrderLine` items:

```text
Java:
Order(id=500)
    -> OrderLine(id=1, product="Sách", quantity=2)
    -> OrderLine(id=2, product="Bút",  quantity=3)

SQL:
orders
  id=500
order_line
  id=1, order_id=500, product="Sách", quantity=2
  id=2, order_id=500, product="Bút",  quantity=3
```

`Order` is represented by one row in the `orders` table, while its collection links to multiple rows in `order_line`. With `@SecondaryTable`, one entity can draw attributes from multiple tables. With `@ElementCollection`, a collection of value objects can have its own table. With entity inheritance strategies, data can also be distributed across one or more tables depending on the mapping.

**Do not assume "every Java object corresponds to one SQL row".** ORM translates between two models with different rules, where object relationships, collections, inheritance, and identity must be expressed as columns, keys, and inter-table relationships.

### 5.3. When Does a Row Change?

Suppose we have a managed entity:

```java
Customer customer = entityManager.find(Customer.class, 101L);
customer.rename("An Nguyễn");
```

In memory, the `name` attribute has changed. JPA typically detects the change during *flush* and issues an equivalent SQL statement:

```sql
UPDATE customer
SET name = 'An Nguyễn'
WHERE id = 101;
```

The SQL here is merely an illustration of intent; the provider may update multiple columns, batch statements, or emit different SQL depending on configuration. If the transaction rolls back, that synchronization does not become a committed change. Conversely, an SQL statement executed outside the persistence context can modify a row without entities already loaded in the context **automatically knowing about it**; in that case you need to consider state refreshing, caching, and consistency.

### 5.4. A Row Does Not Carry the Full Semantics of an Entity

The database protects data via primary keys, foreign keys, unique constraints, `NOT NULL`, check constraints, and transactions. An entity can add business behaviors and invariants that a single standalone row cannot fully express.

For example, the rule "a shipped order cannot be cancelled" can be a `cancel()` method in the domain model, while also requiring an appropriate transaction strategy and storage constraints to avoid violations under concurrency. Looking solely at an `orders` row cannot reveal all operational rules of the application.

## 6. Comparison by Decision Criteria

| Criterion | Entity | Value Object | DTO | Table Row |
|---|---|---|---|---|
| **Purpose** | Models an object with identity and state | Models a meaningful value | Transfers data across a boundary | Stores a tuple of values per relational schema |
| **Identity** | Has stable identity per domain/mapping | No separate identity needed; identified by value | No JPA identity, even if it has an `id` field | Identified by keys/attributes in the relational model |
| **Comparison** | According to an appropriate identity policy | Typically by component values | Per contract needs; Java `record` compares components | Column value comparison per SQL/key rules |
| **Mutation** | Keeps identity, changes state | Usually replaces the whole value with a new instance | Creates another transfer object or updates DTO data | `INSERT`, `UPDATE`, `DELETE` in a transaction |
| **JPA lifecycle management** | Yes: managed, detached, removed… | Part of owner's mapping when embedded | No, if purely a DTO | No; managed by the DBMS |
| **Mapping** | `@Entity`, `@Id`, associations… | `@Embeddable`, `@Convert`, `@ElementCollection`… | Manual mapping or projection | Table schema, columns, keys, constraints |
| **Example** | `Customer`, `Order` | `Address`, `Money` | `CustomerSummaryDto` | A row in `customer` |

A practical question for choosing:

> **If all attributes change, is the object still "itself"?** If yes, you likely need an entity. If changing an attribute means having a different value, consider a value object. If you only need to carry data across a boundary, use a DTO. If you are referring to data residing in physical database columns, that is a row.

This is a heuristic for thinking, not an automatic algorithm: business requirements and storage strategy ultimately determine the final design.

## 7. Tracing a Request End-to-End: From Request to Database and Back to DTO

Suppose a client calls an API to create a customer. The flow might look like:

```text
HTTP POST /customers
{
  "name": "An",
  "street": "12 Nguyễn Trãi",
  "city": "Hà Nội",
  "postalCode": "100000"
}
        |
        v
CreateCustomerRequest        <-- Input DTO
        |
        | validate input, construct domain values
        v
Address                      <-- Value object
        |
        | new Customer(name, address)
        v
Customer                     <-- Unmanaged entity
        |
        | entityManager.persist(...) inside transaction
        v
Managed Customer             <-- Persistence context
        |
        | flush / SQL INSERT / commit
        v
row in customer table        <-- Database
        |
        | query/map result
        v
CustomerDetailResponse       <-- Output DTO
        |
        v
HTTP response JSON
```

Key observations:

1. **The request DTO is not saved as-is:** the service interprets input per business rules and creates `Address` and `Customer`.
2. **Address has no separate ID:** it contributes values to the customer's state.
3. **Customer has an ID and is managed by JPA:** saving involves the persistence context and transaction.
4. **The row is the storage outcome:** the database stores the columns and constraints specified by the mapping.
5. **The response DTO is the output contract:** it can differ from the request DTO, the entity, and the physical column list.

When a customer moves house, the flow can be shorter:

```java
Customer customer = entityManager.find(Customer.class, 101L);
customer.moveTo(new Address("5 Lê Lợi", "Đà Nẵng", "550000"));
// On appropriate flush/commit: address columns are synchronized.
```

In this example, the customer keeps `id = 101`; the old `Address` is replaced by the new value; the corresponding row is updated according to the transaction. If a DTO was previously sent to a client, **the old DTO does not update itself** when the entity or row changes: the client must fetch fresh data per the application protocol.

## 8. Common Confusions

### 8.1. "If it has an `id`, it must be an entity"

Incorrect. `CustomerSummaryDto` has an `id` because the client needs to know which customer it refers to, yet it is not managed by JPA. Conversely, many value objects can also contain reference code strings such as `currencyCode` without having an independent identity. Role is what distinguishes them.

### 8.2. "`@Embeddable` is a child entity"

Inaccurate. An `@Embeddable` object has no JPA identifier or independent entity lifecycle of its own. It contributes attributes to the owning entity that holds it. If it needs independent persistence, independent querying, separate access control, or separate history, consider an entity model.

### 8.3. "Every table corresponds to one entity; every row is one object"

Not mandatory. One entity can span multiple tables; a collection can produce multiple rows; a join table merely describes an association; native queries can return rows not mapped to any entity. The relationship between the object and relational models is a **mapping**, not a strict one-to-one correspondence.

### 8.4. "Modifying a DTO automatically updates the database"

No. DTOs do not participate in *dirty checking*. To change data, the service must find or create the appropriate entity, apply changes per business rules, and synchronize within a transaction.

```java
CustomerSummaryDto dto = new CustomerSummaryDto(101L, "New Name", "Huế");
// Only creates a new data object; no UPDATE statement is issued.
```

### 8.5. "An entity just needs `equals` comparing all fields"

This is error-prone. Unlike a value object, an entity has an identity that persists across attribute changes. Using all mutable fields or collections in `equals`/`hashCode` can cause results to change when the entity is edited, break `HashSet`/`HashMap`, trigger lazy loading, or enter infinite loops in bidirectional relationships.

Implementing equality for entities requires considering auto-generated IDs (which can be `null` before `persist`), stable business keys, Hibernate/JPA provider proxies, and detached states. Do not mechanically copy value object `equals` logic onto entities. Also be cautious with annotations that auto-generate `equals`, `hashCode`, and `toString` across all entity fields, such as certain uses of Lombok `@Data`.

### 8.6. "Value objects are always technically immutable"

**Immutability** is a commonly recommended design choice to avoid uncontrolled mutations, yet JPA mapping has constraints. An `@Embeddable` may require a default constructor and non-`final` fields; the ORM is allowed to assign fields when hydrating data. Therefore, distinguish **immutability at the API and business-behavior level** from strict language-level immutability in Java.

If a value object is used as a key in a `HashMap` or placed in a `HashSet`, avoid mutating the components included in `equals/hashCode`. The practice of replacing the entire value object with a new instance is usually safer and clearer.

### 8.7. "A Java `record` means an SQL row"

No. A Java `record` such as `CustomerSummaryDto` is a Java data type; an SQL row is a tuple of data in a table or result set. Java records fit many immutable DTOs well, but they do not automatically carry `@Entity`, transactions, or JPA identity.

### 8.8. "`flush` means the data is permanently saved"

No. `flush` synchronizes persistence context changes into database operations within the transaction; **commit** is what confirms the transaction. A rollback can cancel flushed operations. Additionally, in many JPA configurations, flushing can occur automatically before queries or at commit.

## 9. Choosing a Model in Practical Scenarios

| Problem | Usually Suitable Choice | Reason |
|---|---|---|
| Customer changes name while keeping order history | `Customer` is an entity | Needs stable identity and mutable state |
| Monetary price with amount and currency | `Money` is a value object | Comparisons and arithmetic are value-based |
| Shipping address captured at order placement | `ShippingAddress` is a value object of `Order` | Value tied to the order, replaceable by another copy |
| Shared pickup location with code and schedule | `PickupLocation` is an entity | Has independent identity and lifecycle |
| Return customer list with only name and city | `CustomerListItemDto` | Minimal contract for the UI |
| Client sends an address change request | `ChangeAddressRequest` DTO | Represents input data; service must validate and apply |
| Store foreign key `customer_id` in `orders` | SQL column, inter-table relationship | Storage structure and referential integrity |
| Read order counts per customer from a `GROUP BY` query | DTO/projection from query result | Aggregated data, not necessarily an entity |

Some value objects need a separate table because they are collections; some DTOs have dozens of fields due to reporting export contracts. Thus, deciding **entity / value object / DTO** is based on the object's role, whereas deciding **table / column / relationship** is based on the storage model and query requirements.

## 10. Check Your Understanding

**Scenario 1.** Two customers have the same name and same address, but different customer IDs. Are they one entity or two?

<details>
<summary>Suggested answer</summary>

They are **two entities** if the customer ID is the chosen identifier. Matching display attributes does not give two entities the same identity.

</details>

**Scenario 2.** Two `Address` objects are created separately with the same `street`, `city`, and `postalCode`. Can they be considered equal?

<details>
<summary>Suggested answer</summary>

Yes. Under value object semantics, they represent the same value; `equals/hashCode` should be based on the corresponding value components.

</details>

**Scenario 3.** An API returns `CustomerSummaryDto(101, "An", "Hà Nội")`. Afterward, you change `name` in the DTO. Does the database update automatically?

<details>
<summary>Suggested answer</summary>

No. DTOs are not managed by JPA. The service must apply the change to the appropriate entity inside a transaction and let JPA synchronize it.

</details>

**Scenario 4.** `Customer` has `@Embedded Address`. Does that require an `address` table to exist?

<details>
<summary>Suggested answer</summary>

No. Standard embedded mapping flattens the attributes of `Address` into columns of the owning entity's table. `@ElementCollection` and other mappings may use an additional table.

</details>

**Scenario 5.** An `Order` entity has 15 order lines. In the database, must all data of `Order` reside in a single row?

<details>
<summary>Suggested answer</summary>

No. `Order` can be mapped to one table while the order lines live in a related table, or another mapping strategy can be used.

</details>

**Scenario 6.** You called `flush()` after modifying an entity. Are other users guaranteed to see the new data yet?

<details>
<summary>Suggested answer</summary>

Not necessarily. The transaction may not have committed yet; visibility also depends on transaction isolation. A rollback will discard the changes.

</details>

## 11. Takeaways When Designing with JPA

- Use an **entity** when an object needs its own identity and lifecycle. With JPA, pay attention to IDs, persistence contexts, and transactions.
- Use a **value object** when meaning lies in its component values. Enforcing invariants and replacing the value on change are recommended; `@Embeddable` is a common mapping approach.
- Use a **DTO** to define data exchanged per use case. A DTO can be a Java `record`, which does not make it an entity or an SQL row.
- Understand a **row** as the data representation in the relational model. The database stores columns, keys, and constraints and executes SQL; ORM is responsible for converting between the two models.
- Do not equate an **in-memory object**, a **managed entity**, **data sent over an API**, and a **committed row**. They can represent the same information at different points in time without sharing the same behavior.

When encountering a new Java class in a persistence project, ask in order: **Does it have a business identity? Does it represent a value or an object with a lifecycle? Is its purpose data transfer? How is it managed by JPA mapping? Which columns and tables actually store that information?** Answering these questions prevents most confusion among entities, value objects, DTOs, and table rows.
