# Requirements for a Class to Become an Entity in JPA

## 1. What Is an Entity, and Why Is a Java Class Not Automatically One?

In the **Data Persistence / Relational Access / ORM / JPA** architecture, an *entity* is a domain object with its **own identity** that can be managed, persisted, queried, or updated by JPA against relational data. The Java class that defines that kind of object is called an **entity class**.

For example, an e-commerce application has `Product`, `Customer`, and `Order`. A `Product` object can represent a product record in a database table. When the object becomes *managed* inside a **persistence context**, the JPA provider can track its changes and synchronize them to the database in the appropriate transaction.

However, simply creating a Java class with fields matching database columns does not make that class an entity:

```java
public class Product {
    private Long id;
    private String name;
}
```

The snippet above is merely a POJO (*Plain Old Java Object*). For JPA to recognize and manage the class, it must satisfy **requirements regarding declaration, class structure, identity, and mapping**.

> **Distinguish two things:** (1) A class is **valid under the specification** to serve as an entity; (2) that class is **actually registered/discovered by the application** in a persistence unit and has a provider to operate it. Both are required if you want to manipulate entities through `EntityManager`.

This article uses modern API names in the `jakarta.persistence` package. Older JPA documentation may use `javax.persistence`; when applying this to a project, use the exact API version and provider family configured in the project.

## 2. Mandatory Requirements Under Jakarta Persistence

For entity code written against **Jakarta Persistence 3.2**, the fundamental requirements of an entity class include:

| Requirement Group | Requirement | Reason |
|---|---|---|
| Entity declaration | Annotated with `@Entity` **or** declared as an entity in an XML ORM descriptor. | JPA must recognize the class as an entity, not just an ordinary POJO. |
| Class kind | Top-level class or `static` nested class; not an `interface`, `enum`, or Java `record`. | An entity needs an instance model and lifecycle managed by the provider. |
| Inheritability | The entity class must be **non-`final`**; persistent methods and fields must also not be `final`. | Satisfies the specification contract and the provider's state management capabilities. |
| Constructor | Has a **no-argument constructor** (`no-arg constructor`) with `public` or `protected` visibility. | The provider needs to instantiate the entity. |
| Identity | Has a primary identifier mapped with `@Id` or `@EmbeddedId`, which can be **inherited from an entity/mapped superclass**. | JPA needs to distinguish entities by their primary key. |
| Persistent state | Fields/properties to be persisted must have types and mappings supported by JPA. | The provider must convert Java state into relational data. |
| State access strategy | Consistent mapping via field access or property access, or a combination explicitly declared with `@Access`. | The provider needs to know where to read and write state. |

**Version note:** Jakarta Persistence 3.2 allows an entity to be a `static` nested class. Earlier versions, Jakarta Persistence 3.0/3.1, required entities to be **top-level classes**. If you want code that is broadly compatible across JPA versions, choosing a top-level class is the simplest approach.

Beyond the mandatory requirements, many commonly seen annotations such as `@Table`, `@Column`, `@GeneratedValue`, `@Version`, and `@OneToMany` are **situational** and not required for every entity.

## 3. Declaring an Entity with `@Entity` or XML Metadata

### 3.1. The Common Approach: `@Entity`

```java
package com.example.catalog;

import jakarta.persistence.Entity;

@Entity
public class Product {
    // Still requires a constructor, a primary key, and valid state.
}
```

`@Entity` belongs to the `jakarta.persistence` package. Adding the annotation informs the provider of the intent to map the class as an entity, but **adding `@Entity` alone is not enough**: the class must still satisfy the remaining requirements, especially identity.

By default, the *entity name* is the simple class name. The entity name is used in JPQL:

```java
@Entity
public class Product {
    // ...
}
```

Querying:

```java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p", Product.class
).getResultList();
```

You can specify an explicit JPQL name:

```java
@Entity(name = "CatalogItem")
@Table(name = "products")
public class Product {
    // ...
}
```

In this case:

- `Product` is the Java class name.
- `CatalogItem` is the **entity name** used in JPQL: `SELECT p FROM CatalogItem p`.
- `products` is the **SQL table name** specified by `@Table(name = "products")`.

Do not confuse the entity name with the table name. JPQL works with **entities/properties**, whereas SQL works with **tables/columns**.

### 3.2. Alternative Approach: XML Mapping

The specification also allows declaring an entity in an XML descriptor, such as `META-INF/orm.xml`, instead of relying solely on `@Entity`. Conceptual example:

```xml
<entity-mappings xmlns="https://jakarta.ee/xml/ns/persistence/orm"
                 version="3.2">
    <entity class="com.example.catalog.Product"
            access="FIELD">
        <attributes>
            <id name="id"/>
            <basic name="name"/>
        </attributes>
    </entity>
</entity-mappings>
```

The XML document must be recognized by the JPA system via appropriate configuration (such as the persistence unit), and the class must still satisfy the constructor, class kind, and identity requirements. Annotations and XML are **two mechanisms for supplying metadata**; they do not change the nature of an entity.

In typical projects, `@Entity` combined with explicit mapping annotations is usually easier to read and maintain.

## 4. The Entity Must Be a Suitable Java Class Kind

### 4.1. Regular Class, Inheritable, and Non-`final`

An entity can be a concrete class or an `abstract` class, and it can extend another entity or a non-entity class. However, **an entity class must not be declared `final`** per the specification, and it must not have persistent methods or fields declared `final`.

**Invalid under standard JPA:**

```java
@Entity
public final class Product {
    @Id
    private Long id;

    protected Product() {}
}
```

A `final` class prevents the provider from extending the class through standard mechanisms. Some providers may accept non-specification constructs in special cases, but relying on provider-specific behavior reduces portability.

**Example of an unsuitable field:**

```java
@Entity
public class Product {
    @Id
    private Long id;

    private final String name = "Unknown"; // Final persistent field: invalid.

    protected Product() {}
}
```

If you need immutability from a business perspective, **do not expose arbitrary setters** and instead update state through controlled business methods. Keeping a persistent field non-`final` does not mean allowing everywhere in the codebase to mutate that field.

### 4.2. Top-Level Class and Static Nested Class

The following types cannot directly be entities:

- `interface`: not an instance class as required for an entity.
- `enum`: can be the **type of a persisted attribute**, but an enum itself is not an entity.
- Java `record`: cannot be used as an entity in Jakarta Persistence 3.2. A `record` can be used for other purposes such as DTOs and, depending on version support, embeddables.
- **Non-static inner class**: holds an implicit reference to the outer class object, which does not satisfy the allowed entity class forms.

Therefore, a clear, version-independent declaration is:

```java
package com.example.catalog;

@Entity
public class Product {
    // Top-level, non-final.
}
```

### 4.3. `public` or `protected` No-Argument Constructor

JPA needs a no-argument constructor so the provider can instantiate the entity. Common form:

```java
@Entity
public class Product {
    @Id
    private Long id;
    private String name;

    protected Product() {
        // For the JPA provider.
    }

    public Product(String name) {
        this.name = name;
    }
}
```

- The no-argument constructor may be `public` or `protected`.
- Additional business constructors can be declared to ensure the entity is created in a valid state.
- **Having only parameterized constructors is not enough**: once a parameterized constructor is declared, Java no longer generates a default constructor automatically.

**Invalid under the specification:**

```java
@Entity
public class Product {
    @Id
    private Long id;

    public Product(String name) {
        // Missing no-argument constructor.
    }
}
```

You should also avoid relying on a `private` or package-private constructor just because one provider happens to handle it; the Jakarta Persistence contract requires `public` or `protected`.

If a class declares no constructors at all, Java generates a default constructor; however, explicitly declaring `protected Product() {}` generally makes the JPA intent clearer and prevents errors when parameterized constructors are added later.

## 5. The Entity Must Have an Identifier: `@Id` or `@EmbeddedId`

### 5.1. Single Primary Key

Every entity must have a **primary key** so JPA can identify each instance. For a single-value key, use `@Id`:

```java
@Entity
public class Product {
    @Id
    private Long id;

    protected Product() {}
}
```

The primary key typically corresponds to the table's `PRIMARY KEY` column. ID values of entities of the same type must uniquely distinguish each record within the scope of the mapping.

If the database generates the key, `@GeneratedValue` can be used:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

`@GeneratedValue` is **not mandatory** to become an entity. If it is not used, the application needs a proper strategy to assign the key before saving. Choosing `IDENTITY`, `SEQUENCE`, `TABLE`, `UUID`, or another strategy depends on the key type, JPA version, provider, and database capabilities. For example, use `Long` and `IDENTITY` when the database supports auto-generated value columns.

**The primary key can be inherited.** For example:

```java
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;

@MappedSuperclass
public abstract class BaseEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    protected Long id;

    protected BaseEntity() {}

    public Long getId() {
        return id;
    }
}
```

And:

```java
import jakarta.persistence.Entity;

@Entity
public class Product extends BaseEntity {
    private String name;

    protected Product() {}

    public Product(String name) {
        this.name = name;
    }
}
```

`Product` still has a primary key because it inherits the `id` mapping. `BaseEntity` is a `@MappedSuperclass`: it contributes mappings to subclasses, but **it is not an independent entity** and does not have a lifecycle or JPQL queries as a separate entity.

### 5.2. Composite Primary Key

If the identifier consists of multiple components, JPA supports approaches such as `@EmbeddedId` or `@IdClass`. For example, an order line identified by order ID and line number:

```java
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {
    private Long orderId;
    private Integer lineNumber;

    protected OrderLineId() {}

    public OrderLineId(Long orderId, Integer lineNumber) {
        this.orderId = orderId;
        this.lineNumber = lineNumber;
    }

    @Override
    public boolean equals(Object o) {
        if (this == o) return true;
        if (!(o instanceof OrderLineId other)) return false;
        return Objects.equals(orderId, other.orderId)
                && Objects.equals(lineNumber, other.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}
```

Entity using the composite key:

```java
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;

@Entity
public class OrderLine {
    @EmbeddedId
    private OrderLineId id;

    private Integer quantity;

    protected OrderLine() {}

    public OrderLine(OrderLineId id, Integer quantity) {
        this.id = id;
        this.quantity = quantity;
    }
}
```

**Note:** Composite keys have additional requirements for the identifier class (such as equality of key components, `equals/hashCode`, and serializability when using class-based keys). Requirements for the **key class** should not be confused with requirements for the **entity class**.

If there is no primary key on the entity or in an inherited mapping, the class does not satisfy the standard JPA entity model.

## 6. Persistent State and Access Strategy

### 6.1. Two Valid Access Types

A JPA provider can read and write state in two ways:

1. **Field access:** accesses fields directly. Place `@Id` and mapping annotations on the fields.
2. **Property access:** accesses state via JavaBeans getters/setters. Place `@Id` and mapping annotations on the getters.

JPA infers the default access type of an entity hierarchy based on metadata placement—specifically the placement of `@Id` or `@EmbeddedId`—if `@Access` is not explicitly declared.

**Field access:**

```java
@Entity
public class Product {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Product() {}

    public String getName() {
        return name;
    }
}
```

The provider reads and writes **fields**, so getters/setters are not required for every field. The application should still provide methods to access state and execute business logic.

**Property access:**

```java
@Entity
@Access(AccessType.PROPERTY)
public class ProductView {
    private Long id;
    private String name;

    protected ProductView() {}

    @Id
    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    @Column(nullable = false)
    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

In this example, `@Id` and `@Column` are on the getters; the provider uses the accessor methods, and persistent accessors must have visibility appropriate under the specification.

**Avoid accidentally mixing metadata** between fields and getters within the same hierarchy. If mixing is needed for specific attributes, use `@Access(AccessType.FIELD)` or `@Access(AccessType.PROPERTY)` and understand JPA's mapping rules.

### 6.2. Which Fields Are Persisted to the Database?

In **field access**, instance fields that are not marked `transient` in Java and do not have `@Transient` are generally treated as persistent by default, provided their data types are mappable. `static` fields do not represent per-entity instance state and are not persisted as instance attributes.

Example:

```java
@Entity
public class Product {
    @Id
    private Long id;

    private String name;             // Persistent
    private java.math.BigDecimal price; // Persistent

    @Transient
    private String displayLabel;     // Not saved to DB

    private transient String token;  // Not saved to DB

    private static final String TYPE = "PRODUCT"; // Class constant

    protected Product() {}
}
```

Mappable attribute kinds include:

- Basic types such as `String`, numeric types, `boolean`, `BigDecimal`, `LocalDate`, `Instant` (depending on version and mapping).
- Enum types when mapped according to specification rules.
- `@Embeddable` classes, used to embed value groups into an entity.
- Associations to other entities: `@ManyToOne`, `@OneToOne`, `@OneToMany`, `@ManyToMany`.
- Collections of basic values or embeddables via `@ElementCollection`.

A field with an arbitrary Java type **is not automatically persisted** if the provider does not know how to map it to the database. When custom type conversion is needed, `AttributeConverter` / `@Convert` or an appropriate mapping can be used.

### 6.3. Table and Column Names Are Not Mandatory Declaration Requirements

`@Table` and `@Column` help control SQL mapping, but **they do not necessarily have to be present**.

```java
@Entity
@Table(name = "catalog_products")
public class Product {
    @Id
    @Column(name = "product_id")
    private Long id;

    @Column(name = "product_name", nullable = false, length = 200)
    private String name;

    protected Product() {}
}
```

If `@Table` and `@Column` are omitted, JPA uses default naming rules (along with provider/configuration naming rules). Whether the default names match an existing schema is a **mapping configuration** issue, not a reason to say that a class without `@Table` cannot be an entity.

## 7. Complete Entity Example

Here is a typical `Product` entity using **field access** and an auto-generated primary key. This example illustrates a valid structure that an e-commerce application might use:

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity(name = "Product")
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 150)
    private String name;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Version
    private Long version;

    @Transient
    private String formattedPrice;

    protected Product() {
        // So the provider can instantiate the entity.
    }

    public Product(String name, BigDecimal price) {
        changeName(name);
        changePrice(price);
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void changeName(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Product name must not be blank");
        }
        this.name = newName;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Product price must be >= 0");
        }
        this.price = newPrice;
    }
}
```

Each part of the code has a specific role:

| Component | Purpose | Mandatory for Every Entity? |
|---|---|---|
| `@Entity` | Declares the class as an entity via annotation. | **Yes**, unless declared equivalently in XML. |
| `@Table(name = "products")` | Specifies the database table name. | No. |
| `@Id` | Identifies the primary key. | **Yes** (or `@EmbeddedId`; may be inherited). |
| `@GeneratedValue` | Requests the provider/database to generate the ID. | No. |
| `@Column` | Customizes column mapping and metadata such as nullable, length, precision. | No. |
| `@Version` | Used to support optimistic locking. | No. |
| `@Transient` | Excludes non-persistent state. | No; only needed when there are fields/properties to exclude. |
| `protected Product()` | No-argument constructor for JPA. | **Yes**, unless the class already has a valid public/protected no-arg constructor. |
| Parameterized constructor | Validates inputs when creating the entity from business code. | No. |
| Getters and `change...` methods | Provides a business API to read/modify state in a controlled manner. | Not strictly required for field access, though usually recommended. |

`@Version` is a mechanism to detect concurrent updates to the same entity under **optimistic locking**. It is a design choice for conflict management, not a requirement for a class to be recognized by JPA as an entity.

### Example Usage via `EntityManager`

Assuming the persistence unit has registered `com.example.catalog.Product` and the provider/database is configured:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Product product = new Product(
                "Mechanical Keyboard",
                new BigDecimal("1290000.00")
        );

        em.persist(product);

        // While product is managed, JPA tracks changes.
        product.changePrice(new BigDecimal("1190000.00"));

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

The `EntityTransaction` pattern above is for **`RESOURCE_LOCAL`** persistence units. If the application uses JTA/container-managed transactions, transactions are coordinated by the corresponding mechanism and `em.getTransaction()` is not used to begin/commit.

The requirements to become an entity are **distinct** from entity state: `new Product(...)` creates a Java object in the *new/transient* state; `em.persist(product)` puts the object into the persistence context so it becomes *managed* (in the appropriate operation context); only transaction commit confirms the database changes.

## 8. The Entity Must Be Discovered by the JPA Provider in the Persistence Unit

A class with a valid `@Entity` may still fail to be used successfully by the application if it is **not in the set of managed classes** known to the provider.

For example, Java SE can register entities in `META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="catalogPU"
                      transaction-type="RESOURCE_LOCAL">
        <class>com.example.catalog.Product</class>
        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:catalog;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

Then create the factory using the exact persistence unit name:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("catalogPU");
```

The example requires the Jakarta Persistence API, a compatible provider, and the H2 JDBC driver on the appropriate classpath/module path. `drop-and-create` is for test environments only because it can delete existing data.

Depending on the platform, the provider may discover entities via package scanning, classpath scanning, or container/framework configuration. For example, in a Spring Boot application, entities are typically found within the package-scanning scope configured by the framework. Therefore, check the **persistence unit configuration and entity scanning scope**, rather than assuming `@Entity` is automatically discovered everywhere.

Some errors manifest with messages like `Not a managed type`, `Unknown entity`, or `EntityManagerFactory` initialization failures. Causes can include missing metadata, unscanned classes, `javax`/`jakarta` version mismatches, a missing provider, or invalid mappings.

## 9. Distinguishing `@Entity`, `@Embeddable`, and `@MappedSuperclass`

All three annotations are used in persistence modeling, but **they cannot be interchanged arbitrarily**:

| Declaration | Meaning | Has Independent Entity Identity/Lifecycle? | Directly Queryable in JPQL as a Separate Entity? |
|---|---|---|---|
| `@Entity` | An entity with identity, mapped to relational data. | Yes. | Yes. |
| `@Embeddable` | A value group embedded into another entity, such as an address or money range. | No independent entity identity. | Not by embeddable name as an entity. |
| `@MappedSuperclass` | A base class providing inherited mappings for child entities. | No. | No; child entities can be queried. |

Example where an address is merely a component of a customer:

```java
@Embeddable
public class Address {
    private String city;
    private String street;

    protected Address() {}
}

@Entity
public class Customer {
    @Id
    private Long id;

    @Embedded
    private Address address;

    protected Customer() {}
}
```

`Address` does not need `@Id` because it is not an independent entity. `Customer` needs an identifier because it is an entity. A **record** in Jakarta Persistence 3.2 can be used as an embeddable according to that version's rules, but still **cannot be used as an entity**.

## 10. Examples That Do Not Meet the Requirements

### 10.1. Having `@Table` Without an Entity Declaration

```java
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    protected Product() {}
}
```

`@Table` only supplies table name metadata; by itself it does not declare an entity. `@Entity` or equivalent XML metadata is required.

### 10.2. Having `@Entity` Without a Primary Key

```java
@Entity
public class Product {
    private String name;

    protected Product() {}
}
```

The class has neither `@Id` nor `@EmbeddedId`, nor does it inherit an identifier mapping; this is not a valid entity mapping in JPA.

### 10.3. `record` Class

```java
@Entity
public record Product(Long id, String name) {}
```

Invalid: a record is not an entity form permitted by the specification. Records are useful as DTOs (for example, query results), but a DTO is not a managed entity.

### 10.4. `private` No-Argument Constructor

```java
@Entity
public class Product {
    @Id
    private Long id;

    private Product() {}
}
```

Does not satisfy the portable JPA requirement: the no-argument constructor must be `public` or `protected`.

### 10.5. Inconsistent Mixing of Field/Property Annotations

```java
@Entity
public class Product {
    @Id
    private Long id;

    private String name;

    @Column(name = "product_name")
    public String getName() {
        return name;
    }

    protected Product() {}
}
```

`@Id` on the field establishes default field access, while `@Column` on the getter may cause unexpected mapping or fall into unspecified behavior when mixing without `@Access`. Place `@Column` on the `name` field, or define the access type explicitly.

### 10.6. Valid Entity Not Managed by the Application

```java
@Entity
public class Product {
    @Id
    private Long id;
    protected Product() {}
}
```

The class above can be completely valid, yet if the application does not register/discover it in the persistence unit, `EntityManager` still cannot interact with it as a managed entity. Check bootstrap configuration, package scanning, class names, and dependencies.

## 11. Things That Are Not Mandatory Requirements

Many rules mentioned in ORM guides are **design recommendations** or **technology-specific conventions**, not mandatory requirements for a class to become a JPA entity:

- **Not every entity is required to declare `@Table`**: JPA has default table-naming rules.
- **Not every attribute is required to declare `@Column`**: many basic attributes are persisted according to access rules.
- **`@GeneratedValue` is not mandatory**: primary keys can be assigned by the application.
- **Not every field requires public getters/setters** under field access: the provider reads/writes fields directly; business methods are still recommended to protect validity.
- **Entities are not always required to have custom `equals()` and `hashCode()`**: however, if an entity participates in a `Set`, serves as a `Map` key, or requires identity-based comparison, the implementation must be carefully considered. **Composite key** classes have their own value equality requirements.
- **Entities are not required to implement `Serializable` in all cases**. Passing detached entities by value across remote boundaries, session serialization, or distributed mechanisms may require `Serializable`; composite key classes also have their own requirements.
- **Not every entity must have `@Version`**: consider it if optimistic locking is needed to detect concurrent updates.
- **Entities do not have to extend a framework class**: a valid POJO and JPA metadata are sufficient to describe an entity.
- **Entities do not have to be identical to DTOs**: an entity is managed by a persistence context; a DTO is a data transfer structure that does not inherently have managed identity and lifecycle.

A specific note regarding **Hibernate**: some constructs outside portable JPA boundaries may still work with Hibernate through its proprietary mechanisms, such as relaxing constructor visibility in certain situations. When the goal is to **write specification-compliant JPA code with low provider lock-in**, follow the standard requirements outlined above.

## 12. Checking Real-World Scenarios

**Scenario A — The class has `@Entity` and `@Id`, yet throws `Not a managed type`.**  
Review package scanning, the list of classes in the persistence unit, package names, the `persistence.xml` path, and alignment between the `jakarta.persistence` API and the actual provider.

**Scenario B — The provider cannot instantiate the entity.**  
Check whether the class has a `public`/`protected` no-argument constructor, whether the class is `final` or a non-static inner class, and whether entity metadata has conflicts.

**Scenario C — It runs, but SQL writes to the wrong column name.**  
Check `@Table`, `@Column`, naming strategy, and access type. This is different from a "not an entity" error.

**Scenario D — An attribute meant not to be persisted is mapped by the provider anyway.**  
Under field access, instance fields without `transient` or `@Transient` are usually persistent by default. For state used only for calculation, explicitly mark it as non-persistent.

**Scenario E — The Java object changes, but the database is not updated.**  
Even with a valid entity class, the object might still be `new` or already `detached`, or the transaction may not have committed. Check managed state and transaction boundaries rather than randomly adding annotations to the entity.

**Scenario F — Wanting the entity not to be modifiable from the outside.**  
There is no need to use a `final` class or `final` persistent fields. You can keep fields `private`, make the JPA constructor `protected`, expose only appropriate business methods, and validate invariants inside application operations.

## 13. Conclusion on Requirements for a Class to Be an Entity

A Java class is managed by JPA as an entity when it **is declared with `@Entity` or equivalent XML metadata**, **satisfies the specification's class shape and constructor rules**, **has a valid primary key**, and **has consistent state mapping**; at the same time, the application must include the class in the set of managed classes processed by the provider.

For a typical entity, remember the minimal structure:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class SampleEntity {
    @Id
    private Long id;

    protected SampleEntity() {}
}
```

This simple class already demonstrates the key components: **entity declaration, primary key, non-final class, and a no-argument constructor with valid visibility**. Additional annotations are added based on actual mapping and business needs.

### Official References

- [Jakarta Persistence 3.2 Specification — Chapter 2: Entities](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html#entities)
- [Jakarta Persistence 3.2 API — `@Entity`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/Entity.html)
- [Jakarta EE Tutorial — Introduction to Jakarta Persistence](https://jakarta.ee/learn/docs/jakartaee-tutorial/current/persist/persistence-intro/persistence-intro.html)
