# Declaring Entity Classes, Mapping Files, and Data Sources

## 1. What Is a Persistence Unit?

In Jakarta Persistence (JPA), a **Persistence Unit (PU)** is a logical configuration unit that specifies **which classes are managed as entities, where their mapping metadata resides, and which data source JPA connects to**. When an application requests an `EntityManagerFactory` for a PU, the JPA provider (such as Hibernate) reads the configuration and builds the corresponding mapping model.

Three components to master when declaring a PU:

1. **Entity classes**: Java classes to be managed by JPA, identified with the `@Entity` annotation or XML configuration.
2. **Mapping files**: instructions for tables, columns, keys, relationships, and property access; annotations and/or `orm.xml` may be used.
3. **Data source**: where database connections are provided, via a `DataSource` or JDBC configuration, tied to how transactions are managed.

Relationship diagram:

```text
Java Application
    |
    |  Persistence.createEntityManagerFactory("shopPU")
    |  or @PersistenceContext(unitName = "shopPU")
    v
+--------------------------------------------------------+
| Persistence Unit: shopPU                               |
|                                                        |
|  Entity classes ── Product, Customer, ...              |
|  Mapping        ── @Entity/@Table/... + orm.xml        |
|  Provider       ── Hibernate or other JPA impl         |
|  Transaction    ── RESOURCE_LOCAL or JTA               |
|  Connection     ── JDBC properties / DataSource        |
+--------------------------------------------------------+
    |
    v
 EntityManagerFactory -> EntityManager -> SQL -> Database
```

**Distinguishing scopes:** A PU is configuration and a set of managed entities; `EntityManagerFactory` is created from a PU and is typically long-lived; `EntityManager` is the object that interacts with a persistence context within a unit of work. One database can serve multiple PUs, and one application can declare multiple PUs for different purposes.

## 2. The Central File: `META-INF/persistence.xml`

### 2.1. Location and Directory Structure

For a Java project using standard Maven/Gradle layout, a typical arrangement is:

```text
src/
└── main/
    ├── java/
    │   └── com/example/shop/
    │       ├── App.java
    │       └── domain/
    │           ├── Product.java
    │           └── Customer.java
    └── resources/
        └── META-INF/
            ├── persistence.xml
            └── orm.xml
```

When packaged, resources are placed on the classpath, for example `META-INF/persistence.xml`. JPA searches for PU configuration files at this location in appropriate artifacts. **`persistence.xml` is not an arbitrary Spring configuration file**: its name, location, namespace, and XML structure must conform to the corresponding Jakarta Persistence specification.

### 2.2. Example PU Running in Java SE with JDBC

Suppose a store application has `Product` mapped with annotations and `Customer` mapped with XML. In the learning example below, the H2 database runs in memory and the JPA provider is Hibernate.

**`src/main/resources/META-INF/persistence.xml`**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit name="shopPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <mapping-file>META-INF/orm.xml</mapping-file>
        <class>com.example.shop.domain.Product</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:shop;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>

            <!-- Only for temporary database example -->
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="create"/>
        </properties>
    </persistence-unit>
</persistence>
```

This example uses **Jakarta Persistence 3.1**. If a project uses a different specification version, it must use the matching schema/version and compatible libraries; do not mix the `jakarta.persistence` namespace with `javax.persistence` packages from older JPA generations.

Explanation of elements:

| Element | Meaning |
|---|---|
| `<persistence>` | Root element containing one or more PUs. |
| `version="3.1"` and `xsi:schemaLocation` | Specify XML format version and schema for structure validation. |
| `<persistence-unit name="shopPU">` | Gives a unique name for the application to choose which PU to initialize. |
| `transaction-type="RESOURCE_LOCAL"` | `EntityManager` uses `EntityTransaction` to manage transactions itself, suitable for Java SE examples. |
| `<provider>` | JPA provider class name; can be omitted if the environment has a mechanism to pick a suitable provider. |
| `<mapping-file>` | Registers an XML mapping metadata file on the classpath. |
| `<class>` | Explicitly registers a managed class. |
| `<exclude-unlisted-classes>` | When `true`, restricts automatically including classes not explicitly listed/discovered via appropriate metadata in the PU. |
| `<properties>` | JDBC parameters and standard or provider-specific options. |

The `jakarta.persistence.jdbc.*` properties configure a direct JDBC connection. The application also needs the **H2 JDBC driver** and the corresponding **JPA provider** on the classpath/runtime. Declaring the driver name in XML **does not automatically download or load the driver library**.

> **Note on schema:** `jakarta.persistence.schema-generation.database.action=create` is only suitable for test environments where data can be recreated. In real environments, control schema changes with migrations and avoid settings that could drop/recreate tables unintentionally.

## 3. Declaring Entity Classes

### 3.1. Annotated Entity

Create the `Product` class in the package matching the `<class>` value above:

**`src/main/java/com/example/shop/domain/Product.java`**

```java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "product_name", nullable = false, length = 150)
    private String name;

    @Column(name = "price", nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    protected Product() {
        // No-arg constructor for JPA to instantiate the entity.
    }

    public Product(String name, BigDecimal price) {
        this.name = name;
        this.price = price;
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

    public void changePrice(BigDecimal newPrice) {
        this.price = newPrice;
    }
}
```

Here:

- `@Entity` marks the class as a JPA-managed entity.
- `@Table(name = "products")` declares the table; if omitted, the table name is derived by default rules and may be affected by the provider's naming strategy.
- `@Id` identifies the entity's primary key. An entity usually has a single primary key or a composite primary key (`@EmbeddedId`, `@IdClass`).
- `@GeneratedValue` indicates how keys are generated; `IDENTITY` relies on column identity mechanisms and database capabilities.
- `@Column` customizes column name, nullability, and precision/scale.
- A `public` or `protected` no-arg constructor lets JPA instantiate objects.
- Annotations are placed on **fields** in the same position as `@Id`, so the example uses **field access**: JPA reads/writes fields directly rather than calling getters/setters to access persistence state.

In the standard JPA model, an entity must be a class manageable under the specification's constraints; do not declare an entity class as `final` or treat it like an immutable Java record. Depending on the provider, optimizations such as proxies and lazy loading also rely on the ability to subclass/extend the class and methods.

### 3.2. How Must an Entity Be Included in a PU?

Marking `@Entity` and declaring `<class>` are two different things:

- **`@Entity`** describes the role and mapping of the class.
- **`<class>com.example.shop.domain.Product</class>`** adds that class to the managed list in the corresponding PU.
- Some environments can automatically scan classes annotated with `@Entity`. Scanning scope depends on packaging and bootstrap approach; **explicit listing makes Java SE examples reproducible and avoids relying on specific scanning behavior**.
- `<exclude-unlisted-classes>true</exclude-unlisted-classes>` clarifies the intent to manage explicitly registered classes or those mapped through mapping files. It does not mean classes in `orm.xml` are excluded.

If an entity has relationships with other entities, ensure all participating entity types are properly managed by the PU. A plain Java class lacking valid entity mapping does not automatically become a table merely because another entity references it.

### 3.3. Related Class Types That Are Not Entities

| Type | Common Annotation | Role |
|---|---|---|
| Entity | `@Entity` | Has its own identity; managed and has a persistence lifecycle. |
| Embedded value object | `@Embeddable`; used via `@Embedded` | Attributes embedded into the owning entity, usually without independent identity. |
| Shared mapping superclass | `@MappedSuperclass` | Shares mappings across inheriting entities; not an independently queryable entity. |
| DTO/projection | No JPA annotation needed | Used to transfer data or receive query results; not tracked by dirty checking. |

A PU manages multiple kinds of metadata, but only classes with **entity** mapping have an entity lifecycle with `persist`, `find`, and `remove` as independent entities.

## 4. Declaring XML Mapping Files

### 4.1. Why Use `orm.xml`?

Although annotations are convenient because they live right in code, XML mapping remains useful when:

- You do not want or are unable to modify the Java class source code.
- Mapping metadata must reside outside application code.
- You want to explicitly specify table/column names or mapping configuration for a PU.
- Integrating with legacy systems where some entities are defined as plain Java classes.

JPA can use **annotations, XML, or a combination of both**. You need to understand how metadata is merged or overridden; if the same attribute is declared differently in multiple places without intent, configuration becomes hard to control.

### 4.2. Declaring an Entity Entirely via XML

Suppose `Customer` is an ordinary Java class **without `@Entity`**:

**`src/main/java/com/example/shop/domain/Customer.java`**

```java
package com.example.shop.domain;

public class Customer {
    private Long id;
    private String fullName;

    public Customer() {
    }

    public Customer(String fullName) {
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public void rename(String newName) {
        this.fullName = newName;
    }
}
```

Create the mapping file at the exact location declared in `persistence.xml`:

**`src/main/resources/META-INF/orm.xml`**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence/orm
        https://jakarta.ee/xml/ns/persistence/orm/orm_3_1.xsd"
    version="3.1">

    <entity class="com.example.shop.domain.Customer"
            access="FIELD">
        <table name="customers"/>
        <attributes>
            <id name="id">
                <generated-value strategy="IDENTITY"/>
            </id>
            <basic name="fullName">
                <column name="full_name" nullable="false"
                        length="150"/>
            </basic>
        </attributes>
    </entity>
</entity-mappings>
```

Meaning:

- `<entity class="...Customer">` tells JPA that this Java class has entity metadata, even though the class has no `@Entity` annotation.
- `access="FIELD"` requests field-based mapping.
- `<table>` and `<column>` link class/field names to tables and columns.
- `<id>` declares the identifier attribute and `<generated-value>` declares the ID generation strategy.
- `<mapping-file>META-INF/orm.xml</mapping-file>` in `persistence.xml` makes this mapping part of the PU.

Because `orm.xml` can register a class as an entity itself, you do not necessarily have to repeat `Customer` in `<class>`. What matters is that the mapping file is loaded properly and contains the exact fully qualified class name.

### 4.3. Combining Annotations with XML

A class with `@Entity` can still be customized via XML. Under JPA metadata rules, XML declarations can override parts of corresponding annotations; depending on configuration, XML metadata can be used as the complete source instead of annotations at the entity or persistence unit level.

Options such as `metadata-complete` should only be used when you truly want to **stop applying mapping annotations** for that scope. This is an important difference from cases where XML merely supplements or adjusts a few properties.

A maintainable way to organize this is to agree on a convention, for example:

1. Most classes use annotations as the primary mapping source.
2. Classes whose source cannot be modified use XML completely.
3. Exceptions overridden via XML must explicitly document their reason and scope.

When issues arise, inspect both annotations and `orm.xml` before concluding the provider is using default table/column names.

### 4.4. Note on File Paths

In `persistence.xml`, the value:

```xml
<mapping-file>META-INF/orm.xml</mapping-file>
```

is a resource path within the classpath/Persistence Unit; it is not an absolute path to `src/main/resources` on the developer's machine. After building, think of it as a resource JPA can locate inside the packaged artifact.

If you place the XML elsewhere, such as `META-INF/mappings/customer-orm.xml`, you must update the path in `<mapping-file>` to match the actual resource. Do not enter Windows paths or relative paths depending on the program's working directory.

## 5. Declaring Data Sources for a Persistence Unit

### 5.1. Distinguishing Connections and Transactions

**Connection** answers the question "where does JPA get a `Connection` from?". **Transaction** answers "who begins, commits, rolls back, and coordinates work?". They are related, but they are not the same configuration.

There are three common forms:

| Model | Connection Source | Who Manages Transactions? | Suitable Context |
|---|---|---|---|
| `RESOURCE_LOCAL` + JDBC properties | Driver, URL, user/password configured by PU | Application calls `EntityTransaction` | Java SE, demos, small tools |
| `RESOURCE_LOCAL` + `non-jta-data-source` | Already provided/registered `DataSource` | Application controls local transactions | Environment with an existing connection pool, no JTA needed |
| `JTA` + `jta-data-source` | JTA-integrated `DataSource` provided by environment | JTA/container transaction manager | Jakarta EE or runtimes designed for JTA |

Do not mix `RESOURCE_LOCAL`'s `em.getTransaction()` calls into an entity manager participating in a JTA transaction.

### 5.2. Direct JDBC Source: `RESOURCE_LOCAL`

The `shopPU` example in section 2 uses:

```xml
<persistence-unit name="shopPU" transaction-type="RESOURCE_LOCAL">
    <class>com.example.shop.domain.Product</class>
    <properties>
        <property name="jakarta.persistence.jdbc.driver"
                  value="org.h2.Driver"/>
        <property name="jakarta.persistence.jdbc.url"
                  value="jdbc:h2:mem:shop;DB_CLOSE_DELAY=-1"/>
        <property name="jakarta.persistence.jdbc.user"
                  value="sa"/>
        <property name="jakarta.persistence.jdbc.password"
                  value=""/>
    </properties>
</persistence-unit>
```

This is an **illustrative snippet focused on the data source**, not a replacement for the full `persistence.xml` of the example using `Customer` from XML.

The advantage is self-contained configuration, easy to understand in Java SE. The drawback is that writing URLs/accounts in XML is inflexible; pooling, securing connection secrets, and managing multiple environments usually require application/provider-specific configuration mechanisms or a `DataSource`.

**Do not put real passwords into the repository.** Deployment environments should supply credentials through a secret manager, environment variables, or runtime-supported secure configuration mechanisms. The JDBC properties above use passwordless H2 solely for illustration.

### 5.3. Non-JTA `DataSource`

When the runtime already has a non-JTA `DataSource` registered, the PU can use `<non-jta-data-source>`:

```xml
<persistence-unit name="shopLocalPU" transaction-type="RESOURCE_LOCAL">
    <class>com.example.shop.domain.Product</class>
    <non-jta-data-source>java:comp/env/jdbc/ShopLocalDS</non-jta-data-source>
</persistence-unit>
```

`java:comp/env/jdbc/ShopLocalDS` is only a **sample JNDI name**. It must be declared/bound using the runtime environment's mechanism. Writing the name into `persistence.xml` **does not automatically create a connection pool, schema, or database account**.

Using `DataSource` separates connection management from entity mapping. If the runtime does not provide JNDI for the configuration above, choose a `DataSource` bootstrap/configuration approach supported by the runtime or provider.

### 5.4. `JTA` with `jta-data-source`

In a Jakarta EE environment with JTA, a PU can declare:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit name="shopServerPU" transaction-type="JTA">
        <jta-data-source>java:app/jdbc/ShopDS</jta-data-source>

        <mapping-file>META-INF/orm.xml</mapping-file>
        <class>com.example.shop.domain.Product</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>
    </persistence-unit>
</persistence>
```

`java:app/jdbc/ShopDS` is also an illustrative name; the application or server must register a `DataSource` with the matching name, driver, URL, credentials, and pooling properties. In Jakarta EE, the runtime typically manages `EntityManager` lifecycles and transactions; business code can use:

```java
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

@ApplicationScoped
public class ProductService {

    @PersistenceContext(unitName = "shopServerPU")
    private EntityManager em;

    @Transactional
    public void add(Product product) {
        em.persist(product);
    }
}
```

In the example, `Product` must be imported from the project's actual package. `@PersistenceContext` requires an environment that supports persistence context injection, and `@Transactional` requires appropriate JTA integration. You cannot take this snippet and run it as plain Java SE without a container/framework providing the corresponding services.

With JTA, the application usually does not directly call `EntityTransaction.begin()/commit()`; transactions are coordinated by the transaction manager.

### 5.5. Which Source Should You Choose?

- **Standalone Java SE exercises:** `RESOURCE_LOCAL` with a JDBC URL is easy to start and observe.
- **Server applications with a connection pool:** use a runtime-managed `DataSource` to avoid duplicating connection configuration.
- **Jakarta EE with container-managed transactions:** choose `JTA` and a JTA-participating data source.
- **Spring Boot applications:** typically configure `spring.datasource.*` and let Spring/JPA create or manage `EntityManagerFactory`; writing `persistence.xml` yourself is not always necessary. The configuration shown here illustrates **standard JPA**, helping you understand what frameworks do behind the scenes.

You must distinguish a data source's local transaction capability from its ability to actually participate in a JTA transaction; merely changing an XML tag name does not turn a JDBC source into a JTA-capable source.

## 6. Initializing a Persistence Unit and Using EntityManager

### 6.1. Java SE: `Persistence.createEntityManagerFactory`

For `shopPU` declared with `RESOURCE_LOCAL`, the application can use:

```java
package com.example.shop;

import com.example.shop.domain.Product;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import java.math.BigDecimal;

public class App {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("shopPU");

        try {
            EntityManager em = emf.createEntityManager();
            try {
                EntityTransaction tx = em.getTransaction();

                try {
                    tx.begin();
                    em.persist(new Product(
                        "Mechanical keyboard",
                        new BigDecimal("890000.00")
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
        } finally {
            emf.close();
        }
    }
}
```

Key points:

1. The string `"shopPU"` must match the `persistence-unit`'s `name` attribute **exactly**.
2. `EntityManagerFactory` is tied to the PU's metadata/config, typically created once for the application's lifetime rather than per query.
3. `EntityManager` must not be shared arbitrarily across multiple threads; in Java SE it is usually created/closed per unit of work, or managed by the container.
4. `RESOURCE_LOCAL` uses `EntityTransaction` to wrap write operations. `commit()` ends the transaction; on error, roll back while the transaction is still active.
5. `em.persist(...)` requires an instance of an entity managed by the PU. If JPA does not recognize that class, an error may appear when calling `persist` or when initializing metadata, depending on the situation.

The example creates the EMF inside `main` for illustration; real applications should manage the EMF lifecycle in startup/shutdown layers. One PU and one database do not prevent creating many different `EntityManager` instances.

### 6.2. One PU Is Not a Single Persistence Context

Two `EntityManager` instances created from `shopPU` use **the same mapping set and configured data source**, but each `EntityManager` typically has its **own persistence context**. An entity managed in one context does not automatically become managed in another context.

That explains why code reading an entity with EntityManager A, closing A, and then operating further in B must understand the `detached` state and how to use `merge` or reload properly. Do not assume that "same PU" means "all Java objects are tracked identically by JPA".

### 6.3. Multiple Persistence Units in One Application

A single `persistence.xml` can contain multiple `<persistence-unit>` elements:

```xml
<persistence-unit name="shopPU" transaction-type="RESOURCE_LOCAL">
    <!-- Mappings and data source for sales domain -->
</persistence-unit>

<persistence-unit name="auditPU" transaction-type="RESOURCE_LOCAL">
    <!-- Mappings and data source for audit logs -->
</persistence-unit>
```

These two snippets illustrate element structure; to run, complete the necessary settings inside a valid `persistence.xml` file.

When calling `Persistence.createEntityManagerFactory("auditPU")`, JPA selects the `auditPU` configuration. Two PUs may access the same database or different databases, but **they do not automatically share persistence contexts, entity metadata, or a distributed transaction**. Boundaries must be designed explicitly if a business operation writes simultaneously to multiple sources.

## 7. Principles for Organizing Configuration in Real Projects

### 7.1. Clarifying the Source of Truth for Metadata

An entity may be declared in several places: annotations in the class, `<class>` in `persistence.xml`, or `<entity>` in `orm.xml`. Those are different layers of information. To reduce confusion:

- Explicitly register managed classes when classpath scanning is uncertain.
- Name tables, columns, and relationships intentionally; inspect generated SQL and actual schemas.
- When using XML to supplement annotations, clearly document overridden attributes and their impact.
- Do not place an entity into multiple PUs just because they share a package name; consider each PU's lifecycle and transactions.

### 7.2. Separating dev, test, and production Environments

An example of settings that typically vary by environment:

| Aspect | Development/test | Production |
|---|---|---|
| Database | Temporary H2, test container, or isolated database | Operational database with backups |
| Schema | Can be recreated from scratch in exercises | Controlled migrations; avoid automatic table creation/deletion |
| Credentials | Test data | Secret store or runtime security configuration |
| Connection pooling | Simple or framework-created | Limits tuned for real workload |
| SQL logging | Can be enabled for learning and debugging | Controlled for sensitive data, noise, and overhead |
| Transactions | Can experiment with RESOURCE_LOCAL | Matches runtime architecture: appropriate RESOURCE_LOCAL or JTA |

`persistence.xml` defines metadata and PU configuration; do not turn it into a place to store production passwords or an ad-hoc schema deployment mechanism.

### 7.3. Choosing Compatible Versions

JPA moved its APIs from `javax.persistence.*` to `jakarta.persistence.*` in modern Jakarta Persistence generations. Therefore, synchronize:

- Imports in Java code (`jakarta.persistence.Entity`, `jakarta.persistence.Persistence`, ...).
- Namespaces/schemas of `persistence.xml` and `orm.xml`.
- Versions of Jakarta Persistence API and the ORM provider.
- Runtime/Jakarta EE or integration frameworks if using a container.

When upgrading an older project, changing only a few imports while leaving the provider or XML version mismatched can cause bootstrap failure. Library and driver configuration are the responsibility of the build/runtime system; `persistence.xml` does not replace dependency management.

## 8. Common Errors and How to Identify Them

| Symptom | Causes to Check | Resolution |
|---|---|---|
| `No Persistence provider for EntityManager named shopPU` | `persistence.xml` not found, wrong PU name, provider missing from classpath, or invalid config | Check `META-INF/persistence.xml` packaging path, name, and runtime libraries |
| `Not a managed type` / `Unknown entity` | Class not included in PU or missing valid entity metadata | Check `@Entity`, `<class>`, XML mappings, and scanning behavior |
| `META-INF/orm.xml` not found | `<mapping-file>` points to wrong path or file not packaged in artifact | Check `src/main/resources` structure and post-build contents |
| SQL auth/connection failure | Wrong driver, URL, credentials, JNDI name; data source not registered | Check DataSource/JDBC config and DB connectivity |
| `TransactionRequiredException` on write | No active suitable transaction | Set up local transaction or JTA appropriately |
| Table/column mapping error | Annotations, XML, and schema mismatch; unexpected naming strategy | Compare mappings, generated SQL, and actual schema |
| Application fails to run after JPA upgrade | Mixing `javax.*` and `jakarta.*` or incompatible provider/XML versions | Align library versions and namespaces/schemas |
| Tables recreated and data lost | Inappropriate schema generation enabled | Disable automatic create/drop actions in environments with data to preserve |

When encountering an error, identify whether it occurs **when creating the EntityManagerFactory, when creating a connection, when starting a transaction, or when processing an entity**. The failure point usually indicates whether to inspect metadata, data source, or transaction setup first.

## 9. Practice Exercise: Configuring Two Entity Styles in One PU

The goal is to understand the relationships between parts rather than merely copying configuration:

1. Create `Product` with `@Entity` and `@Id`; register it with `<class>` inside `shopPU`.
2. Create `Customer` without `@Entity` but declared via `<entity>` in `META-INF/orm.xml`; register the file via `<mapping-file>`.
3. Configure an H2 JDBC source and `transaction-type="RESOURCE_LOCAL"`, adding the required provider/driver dependencies.
4. Call `Persistence.createEntityManagerFactory("shopPU")`, create an `EntityManager`, open a transaction, and save a `Product`.
5. Save a `Customer` using an `EntityManager` from the same PU. Then read each entity back via `find` with the ID obtained after saving.
6. Try changing `shopPU` at the bootstrap call without changing XML to observe the PU lookup error. Restore it and try removing `<mapping-file>` to see the difference when `Customer` loses its metadata.

During practice, try explaining three questions:

- Why does `Product` need entity metadata and registration in the PU, while `Customer` can still be managed without `@Entity`?
- Why cannot `<jta-data-source>` be replaced with an arbitrary JNDI name if the runtime has not registered the corresponding data source?
- Why do two `EntityManager` instances created from the same `shopPU` not automatically share a single persistence context?

## 10. Summary

A Persistence Unit is a **configuration contract between the application, the JPA provider, the mapping metadata set, and the data source**. When declaring one, clearly specify:

- **Which entities** are managed: via `@Entity` annotations, `<class>` declarations, or XML metadata.
- **Which mappings** apply: annotations and/or `orm.xml`, located via valid resource paths.
- **Which connection and transactions** are used: direct JDBC, `non-jta-data-source`, or `jta-data-source`; `RESOURCE_LOCAL` or `JTA`.
- **Who manages the lifecycle**: `EntityManagerFactory`, `EntityManager`, and transactions in Java SE or through a container environment.

Understanding these boundaries prevents three common classes of bugs: **unrecognized entities, unloaded metadata, and inaccessible databases/transactions**.
