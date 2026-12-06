# Mapping Embedded Object Collections with `@CollectionTable` in JPA

## 1. Why Map a Collection of Value Objects?

In **Data Persistence / Relational Access / ORM / JPA**, not every Java object needs to become an entity with its own primary key. Some objects are meaningful only as **values belonging to another entity**, for example:

- A customer has multiple shipping addresses.
- A product has size ranges or technical specifications.
- A profile has multiple phone numbers, each consisting of an area code and subscriber number.
- A configuration has a `Map` of labels and detailed configuration settings.

If there were only **one** address, you could embed the object using `@Embedded` and store its fields directly in the `customers` table. However, when a customer has **multiple addresses**, a single row in `customers` cannot hold a fixed number of columns sufficient for every case.

The standard Jakarta Persistence solution is:

- `@Embeddable`: describes an **embeddable value object type**.
- `@ElementCollection`: declares a collection of basic or embeddable elements.
- `@CollectionTable`: describes the **auxiliary table** storing those elements and the foreign key column linking to the owning entity.

Example:

```text
           Entity Customer
           id = 42
           name = "Lan"
           shippingAddresses: Set<ShippingAddress>
                |
                | @ElementCollection
                v
     customer_shipping_addresses
     +-------------+-------------------+--------+-------------+
     | customer_id | street            | city   | postal_code |
     +-------------+-------------------+--------+-------------+
     | 42          | 12 Nguyen Hue     | HCM    | 700000      |
     | 42          | 80 Le Loi         | HCM    | 700000      |
     +-------------+-------------------+--------+-------------+
         |
         +-- customer_id is an FK to customers.id
             (not an independent ID of ShippingAddress)
```

In Java, each row of the auxiliary table is represented by a `ShippingAddress`; in JPA, the **owner** of the address set remains `Customer`.

**Key takeaway:** `@CollectionTable` does not turn elements into separate entities. It only specifies where to store **elements** in a collection belonging to an entity.

## 2. Distinguishing Entity, Embeddable, and Element Collection

These concepts are related but cannot be substituted arbitrarily:

| Component | Role | Has its own `@Id`? | Can `em.persist(...)` directly? |
|---|---|---|---|
| `@Entity` | Object with its own persistence identity and lifecycle. | Has a valid identifier. | Yes. |
| `@Embeddable` | Value type embedded in an entity or in a collection element. | No separate `@Id` like an entity. | No. |
| `@Embedded` | Embeds **one** value object into an entity. | Uses the owning entity's identity. | Not applicable to embedded objects. |
| `@ElementCollection` | Maps **multiple** basic or embeddable values. | Elements are not independent entities. | Do not persist elements individually. |
| `@CollectionTable` | Configures the table storing an element collection and its FK to the owner. | Does not define a Java primary key for an element. | Not a persistable object. |
| `@OneToMany` | Relationship to **multiple entities** with their own identity. | Each target entity has its own ID. | Target entities can be persisted, depending on cascade. |

An address is typically a **value object**: two addresses with the same information can be treated as the same value without necessarily needing independent IDs. By contrast, an `Order` with a code, status, history, and separate lifecycle usually must be an **entity**, so `Customer.orders` fits `@OneToMany` better than `@ElementCollection`.

With `@ElementCollection`, elements **depend on the owning entity**. They have no entity identity and are not managed by JPA as a set of independent entities. Collection changes are detected and synchronized through the `managed` owner.

## 3. How Do the Three Annotations Work Together?

### 3.1. `@Embeddable`

This annotation is placed on the multi-attribute value class that JPA will persist:

```java
import jakarta.persistence.Embeddable;

@Embeddable
public class ShippingAddress {
    private String street;
    private String city;
    private String postalCode;

    protected ShippingAddress() {
        // JPA instantiates the object when reading data.
    }
}
```

`ShippingAddress` does not need `@Entity` or `@Id`. Its fields are treated as value components belonging to `Customer`; when used in an element collection, they generally become **columns in the collection table**.

### 3.2. `@ElementCollection`

This annotation is placed on the entity's collection attribute:

```java
@ElementCollection
private Set<ShippingAddress> shippingAddresses = new HashSet<>();
```

JPA knows the elements are not an entity relationship; they are managed under **element collection** semantics.

`@ElementCollection` supports collection types such as `Collection`, `List`, `Set`, and `Map` according to their key/value type rules. The default `fetch` for `@ElementCollection` is **`FetchType.LAZY`**, though `LAZY` execution may depend on the provider.

### 3.3. `@CollectionTable`

This annotation specifies the table and the columns joining to the owner:

```java
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "customer_shipping_addresses",
    joinColumns = @JoinColumn(name = "customer_id")
)
private Set<ShippingAddress> shippingAddresses = new HashSet<>();
```

Where:

- `name`: the table storing the elements.
- `joinColumns`: one or more columns **in the collection table** referencing the owner.
- `@JoinColumn(name = "customer_id")`: the FK column name inside `customer_shipping_addresses`; it points to `Customer`'s primary key under default mapping.
- `schema`, `catalog`, and `foreignKey`: additional options to specify table location and FK constraints.
- `uniqueConstraints` and `indexes`: metadata for schema generation when needed.

`@CollectionTable` only specifies **the table and the link to the owner**. Column names for `ShippingAddress` fields are usually defined with `@Column` inside the embeddable, or overridden at the collection usage site.

### 3.4. Diagram from Annotations to SQL

```text
Customer (@Entity)
  id: Long (@Id)
  name: String
  shippingAddresses: Set<ShippingAddress>
       |
       +-- @ElementCollection: elements are persisted values
       |
       +-- @CollectionTable(
       |       name="customer_shipping_addresses",
       |       joinColumns=@JoinColumn(name="customer_id"))
       |          |
       |          +-- separate table
       |          +-- FK customer_id -> customers.id
       |
       +-- ShippingAddress (@Embeddable)
               street     -> column street
               city       -> column city
               postalCode -> column postal_code
```

**Do not add `@JoinTable` to the same attribute.** `@JoinTable` is typically used to map entity associations via a join table, whereas `@CollectionTable` is designed for collections of basic/embeddable values.

## 4. Full Example: A Customer with Multiple Shipping Addresses

Problem: a customer can store multiple addresses, each containing street, city, postal code, and country code. Each address only makes sense within that customer's address set; there is no independent workflow for editing an address by its own ID.

### 4.1. Creating the `ShippingAddress` Value Class

```java
package com.example.customer;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.util.Objects;

@Embeddable
public class ShippingAddress {

    @Column(name = "street", nullable = false, length = 160)
    private String street;

    @Column(name = "city", nullable = false, length = 100)
    private String city;

    @Column(name = "postal_code", nullable = false, length = 20)
    private String postalCode;

    @Column(name = "country_code", nullable = false, length = 2)
    private String countryCode;

    protected ShippingAddress() {
        // No-arg constructor for JPA.
    }

    public ShippingAddress(
            String street,
            String city,
            String postalCode,
            String countryCode
    ) {
        this.street = requireText(street, "street");
        this.city = requireText(city, "city");
        this.postalCode = requireText(postalCode, "postalCode");
        this.countryCode = requireText(countryCode, "countryCode");
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value.trim();
    }

    public String getStreet() {
        return street;
    }

    public String getCity() {
        return city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public String getCountryCode() {
        return countryCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof ShippingAddress that)) {
            return false;
        }
        return Objects.equals(street, that.street)
                && Objects.equals(city, that.city)
                && Objects.equals(postalCode, that.postalCode)
                && Objects.equals(countryCode, that.countryCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, postalCode, countryCode);
    }
}
```

Key points to understand:

- `@Embeddable` marks the class as an embedded value, **not an entity**.
- `@Column` defines the name, length, and nullability of each attribute; when `ShippingAddress` is used in a collection, these columns live in the **collection table**.
- The `protected` no-arg constructor lets the JPA provider instantiate the object.
- No public setters are exposed: business code creates a new address object rather than quietly mutating individual fields. This choice helps keep values stable in a `Set`.
- `equals/hashCode` uses the fields representing the value; this is especially important for `Set<ShippingAddress>`.

The `postalCode` check here only requires a non-blank string; different countries have different postal code rules, so a single simple regex should not be assumed universally valid.

### 4.2. Creating the `Customer` Entity Owning the Address Set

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
import jakarta.persistence.Table;

import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "customer_shipping_addresses",
        joinColumns = @JoinColumn(
            name = "customer_id",
            referencedColumnName = "id",
            nullable = false
        )
    )
    private Set<ShippingAddress> shippingAddresses =
            new LinkedHashSet<>();

    protected Customer() {
        // JPA constructor.
    }

    public Customer(String fullName) {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Invalid customer name");
        }
        this.fullName = fullName.trim();
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public Set<ShippingAddress> getShippingAddresses() {
        return Collections.unmodifiableSet(shippingAddresses);
    }

    public boolean addShippingAddress(ShippingAddress address) {
        return shippingAddresses.add(
                Objects.requireNonNull(address, "address")
        );
    }

    public boolean removeShippingAddress(ShippingAddress address) {
        return shippingAddresses.remove(address);
    }
}
```

Meaning of the mapping:

1. `Customer.id` is the **primary key** of the `customers` table.
2. `shippingAddresses` is a **collection belonging to `Customer`**.
3. `@ElementCollection` indicates `ShippingAddress` elements are stored as a value collection, not as an association to separate entities.
4. `@CollectionTable(name = "customer_shipping_addresses")` specifies that each element is stored in the `customer_shipping_addresses` table.
5. `joinColumns = @JoinColumn(name = "customer_id")` creates or describes the FK from each address row back to `Customer`.
6. The `@Column` annotations in `ShippingAddress` define the data columns of each row in the auxiliary table.

Choosing `LinkedHashSet` preserves insertion order **within the current Java collection**; it **does not guarantee storage/retrieval order from SQL**, because a `Set` has no default persistence order. If display order is a business requirement, see how to use `List` and `@OrderColumn` later.

**Note on JPA-managed collections:** The provider may replace the collection field with a change-tracking wrapper object. Do not assume the runtime implementation will always be `LinkedHashSet`. `getShippingAddresses()` returns an unmodifiable view, and business code mutates it through `addShippingAddress`/`removeShippingAddress`.

### 4.3. SQL Table Shape

Illustrative DDL matching the example:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE customer_shipping_addresses (
    customer_id BIGINT NOT NULL,
    street VARCHAR(160) NOT NULL,
    city VARCHAR(100) NOT NULL,
    postal_code VARCHAR(20) NOT NULL,
    country_code VARCHAR(2) NOT NULL,

    CONSTRAINT fk_shipping_address_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);
```

This DDL intentionally **does not add a separate ID for each address**. At the JPA level, an element has value semantics as a combination of attributes; at the SQL level, each row is data belonging to a customer. The provider may generate additional indexes or constraints depending on configuration.

Example data:

```text
customers
+----+----------------+
| id | full_name      |
+----+----------------+
| 42 | Nguyen Lan     |
+----+----------------+

customer_shipping_addresses
+-------------+---------------------+----------+-------------+--------------+
| customer_id | street              | city     | postal_code | country_code |
+-------------+---------------------+----------+-------------+--------------+
| 42          | 12 Nguyen Hue       | HCMC     | 700000      | VN           |
| 42          | 80 Le Loi           | HCMC     | 700000      | VN           |
+-------------+---------------------+----------+-------------+--------------+
```

Here `customer_id` identifies **the owner**, not a `ShippingAddress` entity. You cannot execute `em.find(ShippingAddress.class, ...)` because `ShippingAddress` has no entity identity.

### 4.4. Does the Collection Table Need a Primary Key?

A JPA element collection does not require a **separate `@Id` per element**, yet the database still needs to be designed to preserve data integrity. Depending on the purpose and collection type:

- For `Set`, a `UNIQUE` constraint on `(customer_id, street, city, postal_code, country_code)` can prevent duplicate rows if that matches the business rule.
- For `List` with `@OrderColumn`, the pair `(customer_id, sort_index)` can often serve as the key/unique constraint in the schema.
- For `Map`, the pair `(customer_id, map_key)` usually must be unique so there are not two values for the same key belonging to one owner.
- Some schemas allow the database to create a collection table without an explicit primary key; such a design can work, but locating rows during updates/deletes and preventing duplicates must be carefully evaluated.

`@CollectionTable(uniqueConstraints = ...)` lets you describe constraints for provider DDL generation; if the production database already exists, use separate migrations to ensure the constraints are actually present.

## 5. Saving and Reading an Element Collection

### 5.1. Persisting the Owner Together with Embeddable Elements

Suppose `EntityManagerFactory emf` has been initialized for a `RESOURCE_LOCAL` persistence unit containing `Customer`:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Customer customer = new Customer("Nguyen Lan");

        customer.addShippingAddress(new ShippingAddress(
            "12 Nguyen Hue", "HCMC", "700000", "VN"
        ));
        customer.addShippingAddress(new ShippingAddress(
            "80 Le Loi", "HCMC", "700000", "VN"
        ));

        em.persist(customer);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}
```

Importantly, the code **only calls `em.persist(customer)`**, not `persist` for each address. JPA tracks the managed owner's element collection and writes the associated rows within the transaction.

`@ElementCollection` does not need `cascade = PERSIST` like a `@OneToMany` relationship to save new values. The elements are not independent entities; they are saved **as part of the owner's state**.

The provider may execute statements such as:

```sql
INSERT INTO customers (full_name) VALUES ('Nguyen Lan');

-- Assuming customer is assigned id = 42.
INSERT INTO customer_shipping_addresses
    (customer_id, street, city, postal_code, country_code)
VALUES (42, '12 Nguyen Hue', 'HCMC', '700000', 'VN');

INSERT INTO customer_shipping_addresses
    (customer_id, street, city, postal_code, country_code)
VALUES (42, '80 Le Loi', 'HCMC', '700000', 'VN');
```

The SQL above is only to illustrate the result. During actual execution, the provider may reorder columns, use bind parameters, batch `INSERT`s, or defer statements until flush/commit.

### 5.2. Reading the Entity and Collection

```java
EntityManager em = emf.createEntityManager();

try {
    Customer customer = em.find(Customer.class, customerId);

    if (customer != null) {
        for (ShippingAddress address : customer.getShippingAddresses()) {
            System.out.println(
                address.getStreet() + ", " + address.getCity()
            );
        }
    }
} finally {
    em.close();
}
```

`Customer` may be loaded first, while `customer_shipping_addresses` is only queried when the collection is actually accessed if the provider performs `LAZY` loading. That is why the example iterates over the collection **before closing the entity manager**.

An error-prone pattern is:

```java
Customer customer = em.find(Customer.class, customerId);
em.close();

// If the collection has not been loaded, accessing it can fail
// once the persistence context is gone:
customer.getShippingAddresses().size();
```

In providers like Hibernate, this situation can lead to a lazy initialization error. Do not solve this by forcing every collection to `EAGER`; instead, use queries that fetch what is needed or copy data into DTOs within the persistence context scope.

### 5.3. Adding or Removing Addresses on a Managed Entity

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Customer customer = em.find(Customer.class, customerId);

        customer.addShippingAddress(new ShippingAddress(
            "14 Hai Ba Trung", "HCMC", "700000", "VN"
        ));

        customer.removeShippingAddress(new ShippingAddress(
            "80 Le Loi", "HCMC", "700000", "VN"
        ));

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}
```

Because `Customer` is managed, the provider detects collection changes and synchronizes them via `INSERT`/`DELETE` or another SQL strategy on flush/commit. The code does not call `em.remove(address)`, because `ShippingAddress` is not an entity.

**Do not infer that the provider always emits exactly one DELETE and one INSERT.** For collection forms without individually identifiable rows, the provider may delete multiple rows and recreate them to synchronize state. The number of SQL statements depends on the collection type, mapping, database constraints, and implementation.

## 6. Why Do `Set` and `equals/hashCode` Matter?

### 6.1. `Set` Expresses Value Uniqueness

With:

```java
Set<ShippingAddress> shippingAddresses;
```

Java `Set` uses `equals()` and `hashCode()` to check for duplicate elements. If two addresses have the same `street`, `city`, `postalCode`, and `countryCode`, the `ShippingAddress` example treats them as equal:

```java
ShippingAddress first = new ShippingAddress(
    "12 Nguyen Hue", "HCMC", "700000", "VN"
);

ShippingAddress sameValue = new ShippingAddress(
    "12 Nguyen Hue", "HCMC", "700000", "VN"
);

Set<ShippingAddress> addresses = new HashSet<>();

addresses.add(first);      // true
addresses.add(sameValue);  // false, equivalent value already present
```

If `ShippingAddress` does not implement value-based `equals/hashCode`, two distinct object instances may be treated as different by `Set` even though their data is identical.

### 6.2. Avoid Mutating Hash-Contributing Fields While in a Set

A major hazard:

```java
Set<ShippingAddress> addresses = new HashSet<>();
ShippingAddress a = new ShippingAddress(...);
addresses.add(a);

// If a.setCity(...) is allowed to mutate a hashCode component,
// Set may fail to find or remove `a` as expected.
```

Therefore, for an embeddable used in a `Set`, a simple design is **not exposing public setters**, and when modifying an address, **removing the old value and adding a new value**:

```java
customer.removeShippingAddress(oldAddress);
customer.addShippingAddress(revisedAddress);
```

JPA can still instantiate and populate fields when reading from the database using field access. Omitting public setters mainly protects the business API; it does not require Java fields to be `final`.

### 6.3. `Set` Does Not Automatically Create a SQL UNIQUE Constraint

At the Java layer, `HashSet` prevents equal elements from existing twice. However, the database can be written to via SQL from other sources; if the schema lacks a `UNIQUE` constraint, duplicate rows can still appear.

You can declare the constraint if required:

```java
@ElementCollection
@CollectionTable(
    name = "customer_shipping_addresses",
    joinColumns = @JoinColumn(name = "customer_id"),
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_address",
        columnNames = {
            "customer_id",
            "street",
            "city",
            "postal_code",
            "country_code"
        }
    )
)
private Set<ShippingAddress> shippingAddresses = new HashSet<>();
```

This is a uniqueness rule **across the entire address**. It may be unsuitable if the business allows the same address to appear multiple times with different labels or purposes. With multi-column constraints, consider index size, string comparison rules, collation, and database nullability.

## 7. Using `List<Embeddable>` When Order and Duplicate Elements Matter

A `List` differs from a `Set` in two main ways:

- `List` has a **logical order**.
- `List` can contain **duplicate values**.

Suppose a customer needs to save an ordered list of addresses by priority. We want that order to persist across application restarts.

### 7.1. `@OrderColumn`: Storing List Positions

```java
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "customer_preferred_addresses",
    joinColumns = @JoinColumn(name = "customer_id")
)
@OrderColumn(name = "sort_index")
private List<ShippingAddress> preferredAddresses =
        new ArrayList<>();
```

`@OrderColumn` asks the provider to maintain a position column for elements. Diagram:

```text
customer_preferred_addresses
+-------------+------------+--------------------+----------+-------------+
| customer_id | sort_index | street             | city     | postal_code |
+-------------+------------+--------------------+----------+-------------+
| 42          | 0          | 12 Nguyen Hue      | HCMC     | 700000      |
| 42          | 1          | 80 Le Loi          | HCMC     | 700000      |
| 42          | 2          | 12 Nguyen Hue      | HCMC     | 700000      |
+-------------+------------+--------------------+----------+-------------+
```

Two rows with identical address content can still be **two distinct `List` elements** because their positions differ.

`@OrderColumn` does not mean `ShippingAddress` owns a `sortIndex` field. The order column is metadata managed by the provider in the collection table; Java code simply uses `List`.

### 7.2. Changing Order Can Generate Multiple UPDATEs

If you call:

```java
Collections.swap(preferredAddresses, 0, 2);
```

the provider must ensure `sort_index` reflects the new positions. A small change near the beginning of a `List` can affect many rows, depending on the SQL strategy.

`@OrderColumn` fits when **user/application-controlled order** must be persisted. If the application only needs to display items sorted by an attribute value, `@OrderBy` may be more appropriate.

### 7.3. `@OrderBy`: Sorting by Attribute

Example:

```java
@ElementCollection
@CollectionTable(
    name = "customer_shipping_addresses",
    joinColumns = @JoinColumn(name = "customer_id")
)
@OrderBy("city ASC, street ASC")
private List<ShippingAddress> addressesByCity =
        new ArrayList<>();
```

`@OrderBy` requests sorting on retrieval based on mapped attributes. It **does not store drag-and-drop user positions**. Two addresses with the same city/street may need an extra criterion to make the result order completely deterministic.

Comparison:

| Requirement | Solution |
|---|---|
| No order needed, no duplicate values | `Set<ShippingAddress>`, value-based `equals/hashCode`. |
| User-chosen positions that can be reordered | `List<ShippingAddress> + @OrderColumn`. |
| Always sort results by city/street | `@OrderBy` on an appropriate collection. |
| Lookup by unique label such as `home`, `office` | `Map<String, ShippingAddress>` and `@MapKeyColumn`. |

Do not assume a `List` without `@OrderColumn`/`@OrderBy` will restore insertion order from the database. SQL does not guarantee row order without an ordering clause.

## 8. Mapping `Map<String, Embeddable>` with `@CollectionTable`

Since this topic belongs to the **Collections and Maps** chapter, note that an element collection can also be a `Map`: each owner holds **multiple embeddable values, looked up by a basic key**.

Problem: a customer has multiple addresses labeled `"home"`, `"office"`, `"pickup"`.

### 8.1. Mapping the Map

```java
@Entity
@Table(name = "customer_profiles")
public class CustomerProfile {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "customer_address_book",
        joinColumns = @JoinColumn(name = "customer_id")
    )
    @MapKeyColumn(name = "address_label", length = 30, nullable = false)
    private Map<String, ShippingAddress> addressBook =
            new LinkedHashMap<>();

    protected CustomerProfile() {}

    public void putAddress(String label, ShippingAddress address) {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException("Invalid address label");
        }
        addressBook.put(label, Objects.requireNonNull(address));
    }

    public ShippingAddress getAddress(String label) {
        return addressBook.get(label);
    }
}
```

Required imports include `jakarta.persistence.*`, `java.util.LinkedHashMap`, `java.util.Map`, and `java.util.Objects`.

Role of each annotation:

- `@ElementCollection`: the **Map values** are of type `ShippingAddress`, not entities.
- `@CollectionTable`: the `customer_address_book` table holds the elements.
- `@MapKeyColumn(name = "address_label")`: a column in the table holds the `String` **Map key**.
- `ShippingAddress` fields are stored in the remaining columns of the table.

### 8.2. Corresponding SQL Structure

```sql
CREATE TABLE customer_address_book (
    customer_id BIGINT NOT NULL,
    address_label VARCHAR(30) NOT NULL,
    street VARCHAR(160) NOT NULL,
    city VARCHAR(100) NOT NULL,
    postal_code VARCHAR(20) NOT NULL,
    country_code VARCHAR(2) NOT NULL,

    CONSTRAINT pk_customer_address_book
        PRIMARY KEY (customer_id, address_label),

    CONSTRAINT fk_address_book_customer
        FOREIGN KEY (customer_id)
        REFERENCES customer_profiles(id)
);
```

This table can contain:

```text
+-------------+---------------+-------------------+--------+
| customer_id | address_label | street            | city   |
+-------------+---------------+-------------------+--------+
| 42          | home          | 12 Nguyen Hue     | HCMC   |
| 42          | office        | 80 Le Loi         | HCMC   |
+-------------+---------------+-------------------+--------+
```

Two records for the same owner cannot share the same `address_label` when a primary key or `UNIQUE` constraint exists on `(customer_id, address_label)`. `Map.put("home", newAddress)` replaces the value for key `home` instead of creating two entries with the same key.

`@MapKeyColumn` is used for basic key types like `String`. For complex keys or keys derived from an entity attribute, JPA has different rules and annotations; do not confuse `@MapKeyColumn` with `@MapKey(name = "...")`.

### 8.3. Difference Between Map Key and Map Value

An entry:

```java
addressBook.put(
    "home",
    new ShippingAddress(
        "12 Nguyen Hue",
        "HCMC",
        "700000",
        "VN"
    )
);
```

is decomposed into:

```text
"home"                     -> @MapKeyColumn address_label
ShippingAddress.street     -> column street
ShippingAddress.city       -> column city
ShippingAddress.postalCode -> column postal_code
ShippingAddress.countryCode-> column country_code
CustomerProfile.id         -> join column customer_id
```

The map key and value live in **the same collection table**; no intermediate entity is needed just to label an address, unless each entry truly has its own identity/lifecycle.

## 9. Adjusting Column Names with `@AttributeOverride`

An `@Embeddable` class can be reused in multiple places. However, not every place wants the same column names.

For example, the same `ShippingAddress` type is used:

- In `customer_shipping_addresses`, you want the name `postal_code`.
- In `supplier_delivery_places`, a legacy schema wants the name `zip_code`.

You can customize the mapping for a specific collection using `@AttributeOverride` or `@AttributeOverrides` on the collection field.

A conceptual example:

```java
@ElementCollection
@CollectionTable(
    name = "supplier_delivery_places",
    joinColumns = @JoinColumn(name = "supplier_id")
)
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "street_address", length = 160)
    ),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(name = "zip_code", length = 20)
    )
})
private Set<ShippingAddress> deliveryPlaces = new HashSet<>();
```

Here:

- `@CollectionTable` specifies the auxiliary table name and FK to the owner.
- `@AttributeOverride` adjusts the column of **an attribute inside the embeddable**, not the FK to the owner.
- `name = "postalCode"` specifies the **Java attribute name** in `ShippingAddress`, not the `postal_code` column name.
- For nested mappings or `Map`s, the attribute path must follow the specification's attribute-naming rules, including prefixes for Map keys/values where applicable.

When overriding a `@Column`, redeclare important schema metadata (such as `nullable`, `length`, `precision`), because the override defines a column mapping for that usage site.

If the same set of column names is needed everywhere, placing `@Column` inside `ShippingAddress` as in the main example is enough; no override is needed.

### 9.1. Nested Embeddables

A value type can contain another embeddable:

```java
@Embeddable
public class GeographicPoint {
    private BigDecimal latitude;
    private BigDecimal longitude;

    protected GeographicPoint() {}
}

@Embeddable
public class ShippingAddress {
    private String street;
    private String city;

    @Embedded
    private GeographicPoint point;

    protected ShippingAddress() {}
}
```

Nested attributes remain **data of the collection element** and are usually flattened into columns in the same collection table. When renaming columns for nested attributes, the attribute path can use forms like `point.latitude` and `point.longitude` per JPA mapping rules.

When two embedded objects produce colliding column names after flattening, use valid overrides to avoid collisions. Prefixing columns from the start is an easy-to-maintain practice.

## 10. `@CollectionTable` When the Owner Has a Composite Primary Key

An owner does not always have just `Long id`. Suppose `Warehouse` uses a composite key:

```text
WarehouseId = (companyId, warehouseCode)
```

The collection table needs enough FK columns to reference **the owner's entire key**.

```java
@ElementCollection
@CollectionTable(
    name = "warehouse_contact_points",
    joinColumns = {
        @JoinColumn(
            name = "owner_company_id",
            referencedColumnName = "company_id"
        ),
        @JoinColumn(
            name = "owner_warehouse_code",
            referencedColumnName = "warehouse_code"
        )
    }
)
private Set<ContactPoint> contactPoints = new HashSet<>();
```

Conceptual DDL:

```sql
CREATE TABLE warehouse_contact_points (
    owner_company_id BIGINT NOT NULL,
    owner_warehouse_code VARCHAR(30) NOT NULL,
    contact_type VARCHAR(20) NOT NULL,
    contact_value VARCHAR(120) NOT NULL,

    FOREIGN KEY (owner_company_id, owner_warehouse_code)
        REFERENCES warehouses(company_id, warehouse_code)
);
```

Key points:

- `joinColumns` has **multiple `@JoinColumn`s** because the owner has a composite primary key.
- Each `referencedColumnName` points to the corresponding column in the owner table.
- The order and types of FK columns must match the referenced key.
- `ContactPoint` remains an embeddable even though the auxiliary table uses a multi-column FK.

Do not confuse `joinColumns` inside `@CollectionTable` with `@JoinColumns` on an entity association: the general concept is describing an FK, but the metadata belongs to different mapping types.

## 11. Fetch Options When Reading Multiple Customers

### 11.1. LAZY Default

`@ElementCollection` defaults to `FetchType.LAZY`. Example:

```java
@ElementCollection
@CollectionTable(
    name = "customer_shipping_addresses",
    joinColumns = @JoinColumn(name = "customer_id")
)
private Set<ShippingAddress> shippingAddresses = new HashSet<>();
```

A query retrieving a list of customers:

```java
List<Customer> customers = em.createQuery(
    "SELECT c FROM Customer c", Customer.class
).getResultList();
```

may not yet load all rows in `customer_shipping_addresses`. As the application iterates over each collection, the provider may issue secondary queries.

### 11.2. N+1 Queries

```text
SELECT * FROM customers;                -- 1 query

SELECT * FROM customer_shipping_addresses
 WHERE customer_id = 1;                 -- extra query

SELECT * FROM customer_shipping_addresses
 WHERE customer_id = 2;                 -- extra query

SELECT * FROM customer_shipping_addresses
 WHERE customer_id = 3;                 -- extra query
...
```

If fetching N customers and iterating each collection triggers a separate query, the application can hit **N+1**. Measure provider behavior and choose a query strategy based on the use case.

### 11.3. `JOIN FETCH` When the Collection Is Needed

When a service genuinely needs addresses along with customers, you can use JPQL:

```java
List<Customer> customers = em.createQuery(
    """
    SELECT DISTINCT c
    FROM Customer c
    LEFT JOIN FETCH c.shippingAddresses
    WHERE c.id IN :ids
    """,
    Customer.class
)
.setParameter("ids", customerIds)
.getResultList();
```

`LEFT JOIN FETCH` preserves customers without addresses. `DISTINCT` expresses the requirement for non-duplicate owner entities in the result, since the join can produce multiple SQL rows per customer; SQL/in-memory deduplication details depend on the provider and version.

**Do not overuse collection fetch joins with pagination** (`setFirstResult`, `setMaxResults`), because the join multiplies row counts and the provider may have to paginate in memory or warn. For large paginated lists, a common strategy is:

1. Query the page of customer IDs first.
2. Query customers for those IDs together with the needed collection.
3. Convert results into DTOs and preserve the desired display order.

Entity graphs, batch fetching, or subselect fetching can also be used depending on the provider. These options optimize **reading** without changing the nature of the element collection.

### 11.4. DTOs and API Responses

If an API only needs the address count, there is no need to load the entire object graph:

```java
List<Object[]> counts = em.createQuery(
    """
    SELECT c.id, COUNT(a)
    FROM Customer c
    LEFT JOIN c.shippingAddresses a
    GROUP BY c.id
    """,
    Object[].class
).getResultList();
```

The returned data contains the customer ID and the number of associated elements. If you need to check a specific condition in an address, you can use a join and embeddable attribute paths in JPQL.

## 12. Querying Attributes of an Embeddable Collection

### 12.1. Finding Customers by City in Their Addresses

```java
List<Customer> customers = em.createQuery(
    """
    SELECT DISTINCT c
    FROM Customer c
    JOIN c.shippingAddresses a
    WHERE a.city = :city
    """,
    Customer.class
)
.setParameter("city", "HCMC")
.getResultList();
```

In JPQL:

- `c.shippingAddresses` is the collection name in the Java entity.
- `a.city` is the attribute on `ShippingAddress`.
- `customer_shipping_addresses` and `customer_id` are SQL names and must not be written directly in place of entity paths in JPQL.

This is a benefit of mapping an element collection: even though elements are not entities, you can still filter on **basic attributes of the embeddable**.

### 12.2. Finding Customers with an Address in a Specific Country

```java
List<Customer> customers = em.createQuery(
    """
    SELECT DISTINCT c
    FROM Customer c
    JOIN c.shippingAddresses a
    WHERE a.countryCode = :country
    """,
    Customer.class
)
.setParameter("country", "VN")
.getResultList();
```

If a customer has three addresses in Vietnam, the join can produce three SQL result rows for the same customer. `DISTINCT` expresses the requirement to return each customer once.

### 12.3. `MEMBER OF` with Value Collections

With embeddable values, membership can be expressed using a value object:

```java
ShippingAddress address = new ShippingAddress(
    "12 Nguyen Hue", "HCMC", "700000", "VN"
);

List<Customer> customers = em.createQuery(
    """
    SELECT c FROM Customer c
    WHERE :address MEMBER OF c.shippingAddresses
    """,
    Customer.class
)
.setParameter("address", address)
.getResultList();
```

For multi-column embeddables, support for whole-value comparisons in queries can depend on provider and database dialect support. When high portability is required, querying **attribute by attribute** using `JOIN ... WHERE a.street = ... AND a.city = ...` is usually more transparent and easier to index.

### 12.4. Criteria API

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Customer> query =
        cb.createQuery(Customer.class);

Root<Customer> customer = query.from(Customer.class);
SetJoin<Customer, ShippingAddress> address =
        customer.joinSet("shippingAddresses");

query.select(customer)
        .distinct(true)
        .where(cb.equal(address.get("city"), "HCMC"));

List<Customer> result = em.createQuery(query).getResultList();
```

The corresponding imports live in `jakarta.persistence.criteria`. When using a typed static metamodel, the strings `"shippingAddresses"` and `"city"` can be replaced with metamodel attributes.

## 13. Lifecycle, Data Deletion, and Transactions

### 13.1. Elements Have No Separate Entity Lifecycle

With `@OneToMany`, each element is an entity that can be `persist`ed, `merge`d, and `remove`d via JPA APIs by its identity. In `@ElementCollection`:

```java
Customer customer = em.find(Customer.class, id);
customer.addShippingAddress(new ShippingAddress(...));
```

`ShippingAddress` is a **value** in `Customer`'s state. There is no `EntityManager.remove(shippingAddress)` and no entity ID of its own.

When code modifies the collection of a **managed `Customer`** inside a transaction, the JPA provider is responsible for synchronizing collection state. When `Customer` is detached, modifying the collection does not automatically write to the database unless the entity is brought back under management via an appropriate mechanism.

### 13.2. Deleting the Owner

If `Customer` is deleted inside a transaction:

```java
Customer customer = em.find(Customer.class, customerId);

if (customer != null) {
    em.remove(customer);
}
```

The provider must handle the dependent collection rows to preserve mapping semantics, using appropriate SQL and constraints. In the example where the auxiliary table has an FK to customer, the address rows no longer have a parent and must be deleted/resolved within the same unit of work.

No `cascade = REMOVE` is needed on `@ElementCollection`; this is not an association to independent entities. Execution may involve deleting element by element, deleting by `customer_id`, or using database mechanisms depending on configuration.

### 13.3. Changing the Owner of a Value

A `ShippingAddress` has no separate ID to "transfer ownership" like an entity. If customer A's address is also needed for customer B, create an equivalent value object and add it to B's collection:

```java
customerB.addShippingAddress(new ShippingAddress(
    source.getStreet(),
    source.getCity(),
    source.getPostalCode(),
    source.getCountryCode()
));
```

There is no concept of a single independent `ShippingAddress` row referenced by both customers via foreign key. If the domain needs **one address entity shared by multiple customers**, the appropriate model is different, such as `@Entity Address` combined with entity associations.

### 13.4. Flush and Rollback

When using a transaction:

```text
tx.begin()
  |
  +-- customer.addShippingAddress(address)
  |
  +-- em.flush()  -> SQL may be sent to the database
  |
  +-- business error
  |
tx.rollback()
```

Even though `flush()` sent SQL, the transaction can still roll back; uncommitted new rows do not become durable data. An element collection follows the owner's transaction; it does not create separate transactions per element.

After a rollback, Java entities/objects in the persistence context may not accurately reflect database state. With an application-managed entity manager, the straightforward approach is to close the entity manager from the failed unit of work and use a fresh one on retry.

## 14. `@ElementCollection` Compared to `@OneToMany`

The similarity of "having multiple elements" easily causes confusion.

| Criterion | `@ElementCollection` with `@Embeddable` | `@OneToMany` to `@Entity` |
|---|---|---|
| Element | Value without its own entity identity. | Entity with its own identity. |
| Storage table | `@CollectionTable`. | Target entity table; may involve FK or join table depending on mapping. |
| Element primary key | No `@Id` needed in embeddable. | Target entity has `@Id`/`@EmbeddedId`. |
| Management via `EntityManager` | Operated through the owner's collection. | Target entities can be persisted/found/removed independently. |
| Lifecycle | Depends on owner; synchronized as owner state. | Depends on cascade/orphanRemoval and business rules. |
| Sharing elements | Values can be equal, but not the same referenced entity row. | An entity can participate in associations per valid cardinality/mapping. |
| Querying | Join and filter on basic attributes of the embeddable; cannot root-query as an entity. | Target entity can be queried directly in JPQL. |
| Editing an element | May require replacing the value or updating the collection; SQL depends on provider. | Has entity identity, so target row updates are usually located by PK. |
| Use when | Addresses, value-style phone numbers, parameters attached to owner. | Orders, business line items with independent identity, history, and access control. |

### 14.1. When Should You Convert an Embeddable to an Entity?

Consider `@Entity` for elements when:

- You need endpoints like `GET /addresses/{addressId}` with a stable identifier per address.
- An address is shared across multiple customers via a shared reference.
- Elements have independent state and history, such as address verification, approval, or expiration.
- Multiple other tables need foreign keys pointing to the element itself.
- You need to update individual rows by independent ID to reduce the cost of modifying large collections.
- The collection value has become a key business entity with its own lifecycle.

Having multiple fields in a value type **does not automatically force** it to become an entity. The deciding question is: **Does it have independent identity and lifecycle?**

### 14.2. Intermediate Case: Association Entity

If each customer has multiple addresses and each address link also has relationship attributes such as `isDefault`, `verifiedAt`, `createdBy`, while addresses themselves may be shared, an intermediate entity `CustomerAddress` may be more suitable. It represents a relationship with its own identity and metadata, rather than a pure value `Set<ShippingAddress>`.

Do not overuse `@ElementCollection` merely to reduce class count when the domain genuinely has independent entities.

## 15. Data Constraints and Validation

### 15.1. `@Column(nullable = false)` on Embeddable Fields

As in `ShippingAddress`:

```java
@Column(name = "city", nullable = false, length = 100)
private String city;
```

This attribute describes constraints at the mapping/schema-generation layer. If the real database was created manually, ensure the corresponding DDL has `NOT NULL` and matching lengths.

However, `@Column` **does not replace** validating all inputs. `ShippingAddress`'s constructor is where domain rules can be checked before putting values into the collection.

### 15.2. Bean Validation with Embeddables

If the project includes Jakarta Bean Validation and appropriate integration, you can use:

```java
@Embeddable
public class ShippingAddress {

    @NotBlank
    @Size(max = 160)
    private String street;

    @NotBlank
    @Size(max = 100)
    private String city;

    @NotBlank
    @Size(max = 20)
    private String postalCode;

    protected ShippingAddress() {}
}
```

`@NotBlank` and `@Size` belong to `jakarta.validation.constraints`, not JPA. To cascade validation into an element collection, declare `@Valid` in the position supported by Bean Validation:

```java
@Valid
@ElementCollection
private Set<ShippingAddress> shippingAddresses = new HashSet<>();
```

Actual validation execution depends on the Bean Validation provider, integration, and validation timing. Database constraints remain essential to protect data written outside the Java application.

### 15.3. Null Elements and Null Fields

Different scenarios:

- `Customer.shippingAddresses == null`: usually undesirable; initialize an empty collection so business code is easy to work with.
- **Empty** collection: the customer has no addresses, and the collection table has no matching rows.
- A `null` `ShippingAddress` element: do not rely on consistent mapping behavior for null elements in an embeddable collection. Proactively reject null in the add method.
- A field `ShippingAddress.city == null`: if the column is `NOT NULL`, the database will reject the write; validate early in the domain.

Because an element collection maps across multiple columns, a row where **all** embeddable columns are `NULL` can have provider/mapping-dependent semantics; avoid unstructured data and model absence with an empty collection when required by the business.

## 16. Mutating Embeddables and SQL Efficiency

Because embeddable elements have no entity primary key, updating an element can be more complex than updating a regular entity.

### 16.1. Mutating an Object Directly vs. Replacing the Value

If an embeddable has setters:

```java
ShippingAddress address = ...;
address.setCity("Hanoi");
```

the provider may detect changes on the managed value, though dirty checking and the SQL used to update the element depend on the implementation, especially with `Set` and `equals/hashCode`.

If the object is currently inside a `HashSet`, mutating a hash-contributing field is **dangerous**: the Java container may no longer locate the element properly.

A clearer approach:

```java
customer.removeShippingAddress(oldAddress);
customer.addShippingAddress(new ShippingAddress(
    "12 Nguyen Hue", "Hanoi", "100000", "VN"
));
```

At the value model level, this is **replacing the old value with a new value**, not changing an entity's ID.

### 16.2. Why Can a Provider Execute DELETE Then INSERT?

Suppose the collection table has rows containing only `customer_id` and value columns, **without an independent row key**. To identify the exact row to update, the provider must rely on the owner and previous values, or delete and recreate part of the collection.

Hence, a provider may choose:

```sql
DELETE FROM customer_shipping_addresses
WHERE customer_id = ?;

INSERT INTO customer_shipping_addresses (...);
INSERT INTO customer_shipping_addresses (...);
```

for what looks like a tiny change in Java. This example illustrates one possible strategy, not behavior JPA mandates in every case. For `List` with `@OrderColumn` or `Map` with an explicit key, the provider may locate rows and optimize differently.

When a collection is very large or elements are frequently edited one by one, evaluate whether `@ElementCollection` is still suitable or if moving to an entity with its own ID is better.

### 16.3. Do Not Arbitrarily Replace the Whole Collection

Some providers wrap collections to track changes. Replacing a managed field with a brand-new `HashSet` can affect dirty checking, orphan handling, or generate large amounts of SQL.

It is usually easier to control via an entity helper:

```java
public void replaceAllAddresses(Set<ShippingAddress> replacement) {
    Objects.requireNonNull(replacement);
    this.shippingAddresses.clear();
    replacement.forEach(this::addShippingAddress);
}
```

When replacing all data is intended, `clear`/add is deliberate. However, it can also cause the provider to emit many SQL statements, so avoid using it as a minor-update strategy when only one element changes.

## 17. Schema Configuration and Persistence Unit Example

A Java SE project using a compatible Hibernate/EclipseLink setup and H2 can register the `Customer` entity in `META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="customersPU"
                      transaction-type="RESOURCE_LOCAL">
        <class>com.example.customer.Customer</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:customers;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>
            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

`ShippingAddress` is an `@Embeddable` used in `Customer`'s mapped element collection; the provider needs the corresponding metadata when processing the entity. Depending on the environment, managed classes and embeddables may be discovered via scanning or configured explicitly. In Spring Boot projects, entity scanning scope and bootstrap are typically configured by the framework, while the meaning of `@ElementCollection`/`@CollectionTable` remains the same.

To create the factory in Java SE:

```java
EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("customersPU");

try {
    // Perform persist/find operations inside EntityManager.
} finally {
    emf.close();
}
```

`drop-and-create` in the example is only for practice exercises because it can **wipe existing data**. In production, use controlled schema migrations (Flyway, Liquibase, or SQL scripts) to create the collection table, FKs, `UNIQUE`/indexes, and columns matching the mapping.

**Note on default table names:** If `@CollectionTable(name=...)` is omitted, JPA/the provider may apply default naming rules based on the entity and collection attribute. For schemas requiring long-term compatibility, specifying explicit names avoids depending on naming strategies, dialects, and provider versions.

## 18. Designing Schemas for Large Data

### 18.1. Indexing by Owner

The most common access path is retrieving a customer's addresses:

```sql
SELECT street, city, postal_code, country_code
FROM customer_shipping_addresses
WHERE customer_id = ?;
```

An index on `customer_id` is usually helpful:

```sql
CREATE INDEX ix_customer_addresses_customer
ON customer_shipping_addresses(customer_id);
```

Some databases automatically have an index for a composite unique/primary key starting with `customer_id`; others do not automatically create an index solely because a foreign key exists. Check your actual schema rather than adding redundant indexes blindly.

### 18.2. Indexing for Queries by City

If the application frequently searches for customers with an address in a specific city:

```sql
SELECT DISTINCT c.id
FROM customers c
JOIN customer_shipping_addresses a
  ON a.customer_id = c.id
WHERE a.city = ?;
```

Evaluate an index on `(city, customer_id)` if the workload and data size justify it. Choose indexes based on query plans, value distribution, update frequency, and database capabilities; not every `city` field automatically needs an index.

### 18.3. Collection Scale

Element collections fit when the number of elements per owner is modest and they are primarily read/written as **part of an aggregate**. With thousands or millions of elements that have their own lifecycle and independent update operations, keeping a collection on the entity can cause:

- High cost to load many rows.
- Expensive dirty checking and collection synchronization.
- Many `DELETE`/`INSERT`s for small changes.
- Lock/contention issues when multiple transactions edit the same owner's collection.
- Difficulty paginating individual elements in APIs.

In those cases, consider an independent entity and a repository/query directly against the element table.

## 19. Common Errors When Mapping `@CollectionTable`

| Symptom | Possible Cause | Fix |
|---|---|---|
| Provider treats `ShippingAddress` as an unmappable type | Missing `@Embeddable` or `@ElementCollection`. | Place both annotations properly on the class and collection field. |
| Provider tries to create a column holding the entire `Set` in the owner table | Collection not recognized as an element collection. | Use `@ElementCollection` and `@CollectionTable` properly. |
| Auxiliary table references the wrong FK name | Confusing owner column name with collection table column name, or naming strategy differences. | Explicitly declare `@JoinColumn(name=..., referencedColumnName=...)`. |
| `Not an entity` error on `em.persist(address)` | `ShippingAddress` is an embeddable, not an entity. | Only persist `Customer`; add addresses to the collection. |
| Duplicate records despite field being `Set` | `equals/hashCode` not value-based, or DB missing `UNIQUE` with other write paths. | Define proper equality and DB constraints if needed. |
| `HashSet.remove(oldAddress)` fails after editing address | Mutated a field contributing to `hashCode` while inside the `Set`. | Avoid mutation; remove old value then add new value. |
| `List` order changes after reload | Missing `@OrderColumn` or `@OrderBy`. | Choose an explicit ordering persistence/sorting approach. |
| `Map` overwrites entries unexpectedly | Same key such as `"home"` reused. | Clarify key semantics; add `(owner_id, key)` constraint where appropriate. |
| `LAZY` collection throws exception after closing `EntityManager` | Collection not loaded before leaving persistence context. | Fetch as needed in service and map to DTOs. |
| Reading customer list causes N+1 | Accessing each owner's `LAZY` collection. | Use fetch join carefully, batch fetching, entity graph, or DTO queries. |
| Editing one element emits many `DELETE`/`INSERT`s | Provider lacks independent row identity for the collection table. | Evaluate update pattern, collection type, schema, or switch to an entity. |
| Data lost when deleting `Customer` | Collection depends on owner, so collection rows are also deleted. | If elements must survive independently, use an entity instead of an element collection. |
| Schema lacks expected column names | Omitted `@Column` or `@AttributeOverride`; provider used defaults. | Declare columns explicitly and use migrations. |
| Added `@CollectionTable` but table missing in production DB | Schema not auto-created/updated on deploy. | Create tables/FKs/indexes via properly versioned migrations. |
| Map key column missing or unsure which annotation to use | Missing `@MapKeyColumn` for basic map key. | Use `@MapKeyColumn`, check key type and constraints. |
| Embeddable value has null field violating DDL | `NOT NULL` column but object unvalidated. | Validate in constructor/methods and use Bean Validation if needed. |
| Two collections share the same default table name | Dependent on naming strategy or legacy schema. | Specify distinct `@CollectionTable(name=...)` per collection. |
| Used `@OneToMany` for embeddable and got mapping error | `@OneToMany` target must be an entity; embeddable is not an entity. | Replace with `@ElementCollection` or promote elements to `@Entity`. |

## 20. Three Practical Scenarios

### Scenario A: Phone Numbers with Country Calling Code

A `PhoneNumber` consists of `countryCallingCode` and `localNumber`, without its own ID. Each employee has multiple contact numbers:

```java
@Embeddable
public class PhoneNumber {
    @Column(name = "calling_code", length = 8, nullable = false)
    private String callingCode;

    @Column(name = "local_number", length = 30, nullable = false)
    private String localNumber;

    protected PhoneNumber() {}

    // Constructors, getters, and value-based equals/hashCode.
}
```

```java
@ElementCollection
@CollectionTable(
    name = "employee_phone_numbers",
    joinColumns = @JoinColumn(name = "employee_id")
)
private Set<PhoneNumber> phoneNumbers = new HashSet<>();
```

Schema:

```sql
employee_phone_numbers (
    employee_id,
    calling_code,
    local_number
)
```

Each phone number is **a value belonging to the employee**. If the system needs to manage verification status per number, track number-change history, or reference a number by ID, consider an `EmployeePhone` entity.

### Scenario B: Value-Based List of Milestones

A campaign has a list of stages, each with a title and planned date, and users need to reorder them:

```java
@Embeddable
public class CampaignMilestone {
    private String title;
    private LocalDate plannedDate;

    protected CampaignMilestone() {}
}
```

```java
@ElementCollection
@CollectionTable(
    name = "campaign_milestones",
    joinColumns = @JoinColumn(name = "campaign_id")
)
@OrderColumn(name = "position")
private List<CampaignMilestone> milestones = new ArrayList<>();
```

The `position` column stores user-chosen order; this is why `List + @OrderColumn` is used instead of `Set`. If each milestone had an assignee, approval status, comments, and an API ID, an entity might fit better.

### Scenario C: Multi-Field Configuration Map

Each feature flag has policies keyed by environment label:

```java
@Embeddable
public class PolicyValue {
    private String rule;
    private Integer timeoutSeconds;

    protected PolicyValue() {}
}
```

```java
@ElementCollection
@CollectionTable(
    name = "feature_policies",
    joinColumns = @JoinColumn(name = "feature_id")
)
@MapKeyColumn(name = "environment_name")
private Map<String, PolicyValue> policies = new HashMap<>();
```

One owner's data might look like:

```text
environment_name = dev   -> (rule="allow", timeoutSeconds=10)
environment_name = prod  -> (rule="deny",  timeoutSeconds=30)
```

`environment_name` is the `Map` key in the collection table. `rule` and `timeoutSeconds` are columns of the embeddable value. If each policy needs separate auditing and versioning, consider an independent entity.

## 21. Self-Check Questions

**1. What is the most important difference between `@ElementCollection` and `@OneToMany`?**

`@ElementCollection` holds basic/embeddable values **without their own entity identity**; `@OneToMany` holds entities with their own identity and lifecycle.

**2. Which table does `@CollectionTable(joinColumns = @JoinColumn(name = "customer_id"))` create the column in?**

The `customer_id` column lives in the **collection table**, e.g., `customer_shipping_addresses`, and references the `Customer` entity's key.

**3. Do you need to place `@Id` inside `ShippingAddress`?**

No. `ShippingAddress` is an embeddable, and element collection rows belong to `Customer`; elements do not have separate entity IDs.

**4. To store multiple addresses without value duplicates, should you choose `Set` or `List`?**

Usually `Set<ShippingAddress>` with value-semantic `equals/hashCode`. To prevent duplicates from writes outside JPA, also add an appropriate `UNIQUE` constraint in the database.

**5. Does `Set` guarantee addresses are returned in insertion order?**

No. Java collection order may differ from SQL order on reload. If order must be persisted, consider `List + @OrderColumn`.

**6. How do `@OrderColumn` and `@OrderBy` differ?**

`@OrderColumn` stores **positions** managed by a `List` collection; `@OrderBy` requests sorting by one or more **stored attributes** at query time.

**7. For `Map<String, ShippingAddress>` with keys like `"home"`, which annotation maps the key?**

`@MapKeyColumn(name = "address_label")` specifies the column storing the basic `Map` key in the collection table.

**8. When removing a `ShippingAddress` from a customer, do you need `em.remove(address)`?**

No. `ShippingAddress` is not an entity. Modify the collection on the managed `Customer` inside a transaction, and the provider synchronizes the corresponding rows.

**9. Why might updating one element emit multiple `DELETE`/`INSERT` statements?**

Elements lack separate entity identity; the provider may need to synchronize the collection depending on collection type, schema, and dirty-checking algorithm.

**10. Does `@CollectionTable` automatically create production tables once the annotation is added?**

There is no general guarantee. It is metadata for JPA/schema generation; for existing databases, manage migrations and verify actual tables, FKs, indexes, and constraints.

**11. Why shouldn't `ShippingAddress` have setters for fields used in `hashCode` when used in a `Set`?**

Because changing values after placing the object in a hash-based `Set` can break `remove`/`contains` due to the changed hash.

**12. If an address must be referenced by multiple customers as the same object with an ID, should you still use `@ElementCollection`?**

No, that is unsuitable. When shared identity and references are needed, model `Address` as an entity and use corresponding entity associations.

## 22. Summary

**`@CollectionTable` maps an auxiliary table storing a collection of basic values or `@Embeddable` objects belonging to an entity.** The complete mechanism has three layers:

1. **Java domain:** `Customer` holds `Set<ShippingAddress>`, `List<ShippingAddress>`, or `Map<String, ShippingAddress>`; `ShippingAddress` is a value type without its own ID.
2. **JPA metadata:** `@ElementCollection` declares the value collection, `@CollectionTable` selects the table and FK to the owner, and `@Column` / `@AttributeOverride` map the embeddable's fields. For `List` and `Map`, `@OrderColumn` or `@MapKeyColumn` adds the necessary metadata.
3. **Database:** the collection table has an FK to the owner, columns representing element values, plus constraints/indexes needed to protect data and optimize queries.

Memorable configuration pattern:

```java
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "customer_shipping_addresses",
    joinColumns = @JoinColumn(name = "customer_id")
)
private Set<ShippingAddress> shippingAddresses =
        new HashSet<>();
```

A value collection fits when elements **have no independent lifecycle or identity** and can be managed as part of the owner's state. When requirements shift toward querying/editing/deleting elements by their own ID, sharing across multiple owners, or independent auditing, consider migrating to an entity with `@OneToMany` or another appropriate relationship.

### References

- [Jakarta Persistence — Official Specification Page](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — `@ElementCollection`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/elementcollection)
- [Jakarta Persistence API — `@CollectionTable`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/collectiontable)
- [Jakarta Persistence API — `@Embeddable`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/embeddable)
