# Entity Registration, Packages, and Metadata Sources in JPA/Hibernate

When starting an application that uses JPA/Hibernate, having Java classes annotated with `@Entity` is only part of the configuration. The persistence layer needs to **know which classes participate in the data model**, read **mapping metadata** from annotations or XML, resolve associations between classes, and then build the machinery to interact with the database.

This lesson focuses on three questions: **how entities are registered**, **what role packages play in finding and organizing entities**, and **from which sources Hibernate/JPA obtains mapping metadata**. The examples use Jakarta Persistence with Hibernate ORM, suitable for modern Java projects using the `jakarta.persistence` namespace; older projects may still use `javax.persistence`.

## 1. What Does Entity Registration Mean?

An **entity** is a class with an identifier that is managed by a persistence provider according to a relational mapping. For example:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    protected Customer() {
        // No-arg constructor for JPA.
    }

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

The annotations declare that `Customer` is an entity, its corresponding table is `customers`, the `id` field is the primary key, and it uses identity key generation. However, **having annotations does not mean the class is included in the persistence unit**. Hibernate only manages an entity when it is located through registration or a class-discovery mechanism appropriate to the bootstrap environment.

We can separate two steps:

1. **Declaring the mapping:** specifying that `Customer` is an entity, its table name, primary key, columns, associations, and so on via annotations, XML, or metadata APIs.
2. **Including the mapping in the runtime configuration:** explicitly listing the class or enabling framework/provider discovery so it participates in the persistence model built at startup.

If step two is missing, operations like `entityManager.persist(customer)` can fail with an unmanaged entity error, even though `@Entity` is on the class.

## 2. From Source Code to the Metadata Model at Startup

Hibernate does not re-parse every annotation each time it runs SQL. When creating an `EntityManagerFactory` or `SessionFactory`, it gathers configuration and metadata, resolves related mappings, validates required constraints, and builds a shared model.

~~~mermaid
flowchart TD
    A["Java classes and annotations"] --> D["Gather metadata sources"]
    B["XML: orm.xml or Hibernate mappings"] --> D
    C["Class declarations, packages, and bootstrap config"] --> D
    D --> E["Build entity and relationship model"]
    E --> F["EntityManagerFactory / SessionFactory"]
    F --> G["EntityManager / Session handles data"]
~~~

Important distinctions:

| Term | Role |
| --- | --- |
| `@Entity`, `@Id`, `@Column`, `@ManyToOne` | Describe mappings in Java code |
| `persistence.xml` | Defines a JPA persistence unit; can list classes, mapping files, and provider config |
| `orm.xml` | Standard Jakarta Persistence XML mapping source |
| `hibernate.cfg.xml` | Native Hibernate bootstrap config; can declare mapping sources |
| `*.hbm.xml` | Hibernate-specific XML mapping format, common in legacy projects |
| `MetadataSources` | Hibernate API collecting metadata sources during native bootstrap |
| `Metadata` | Aggregated mapping model in Hibernate's bootstrap mechanism |
| `EntityManagerFactory` / `SessionFactory` | Factory built from config and metadata, serving many sessions |

**Metadata is not business data.** It describes how Java classes relate to SQL tables/columns/keys/relationships. For instance, "`Customer` maps to table `customers`" is metadata; "customer with `id=12`, `name='An'`" is data.

## 3. Running Example and Package Structure

Suppose a project stores customers and purchase orders:

~~~text
src/
  main/
    java/
      com/
        example/
          shop/
            ShopApplication.java
            domain/
              Customer.java
              PurchaseOrder.java
            legacy/
              LegacyProduct.java
    resources/
      META-INF/
        persistence.xml
        legacy-orm.xml
~~~

The purchase order class references `Customer`:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(Customer customer) {
        this.customer = customer;
    }
}
~~~

For `PurchaseOrder` to work properly, the metadata model must also know that `Customer` is a referenced entity type. If only one side is registered while the other entity class is omitted, building metadata can fail with an association mapping error.

In Java, a **package** such as `com.example.shop.domain` serves to organize class names, avoid name collisions, and locate classes on the classpath. A package itself **is not a table**, is not an entity, and is not necessarily a "unit of scanning" across every ORM configuration. How the application treats packages depends on the bootstrap mechanism.

## 4. Explicit Registration via JPA `persistence.xml`

In traditional Jakarta Persistence configuration, `META-INF/persistence.xml` contains one or more **persistence units**. Each unit is an independent configuration specifying the provider, managed classes, mapping sources, and connection or behavior properties.

Typical path in a Maven/Gradle project:

~~~text
src/main/resources/META-INF/persistence.xml
~~~

Example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="shopPU"
        transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>com.example.shop.domain.Customer</class>
        <class>com.example.shop.domain.PurchaseOrder</class>

        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property
                name="jakarta.persistence.jdbc.driver"
                value="org.postgresql.Driver"/>
            <property
                name="jakarta.persistence.jdbc.url"
                value="jdbc:postgresql://localhost:5432/shop"/>
            <property
                name="jakarta.persistence.jdbc.user"
                value="shop_user"/>
            <property
                name="hibernate.hbm2ddl.auto"
                value="validate"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

The example intentionally omits a password in XML: in real deployments, sensitive values should come from the environment or a secret manager and be passed through runtime configuration. `validate` requires the tables to already exist with matching structure; if the schema is not present yet, create it via migrations or a schema management tool before running the example.

Meaning of the elements:

| Element | Meaning |
| --- | --- |
| `name="shopPU"` | Name used by the application to select the persistence unit at bootstrap |
| `transaction-type="RESOURCE_LOCAL"` | Transactions managed by the application using `EntityTransaction` in Java SE examples |
| `<provider>` | Selects Hibernate as the Jakarta Persistence implementation |
| `<class>...Customer</class>` | Explicitly registers the `Customer` class |
| `<class>...PurchaseOrder</class>` | Explicitly registers the `PurchaseOrder` class |
| `<exclude-unlisted-classes>true</exclude-unlisted-classes>` | Prevents unlisted classes from being added to the unit merely because unit scanning finds them |
| `<properties>` | JDBC properties and provider-specific configuration |

To open this unit:

~~~java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

public class Main {
    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("shopPU");

        try {
            // Create EntityManager and work with entities here.
        } finally {
            emf.close();
        }
    }
}
~~~

Calling `createEntityManagerFactory("shopPU")` looks up the unit by **name**, reads its configuration, and uses the matching provider to build the factory. Mismatched names, a file missing from the classpath, or a missing provider can cause bootstrap to fail.

### When Should `<class>` Be Listed Explicitly?

Explicit listing helps to:

- Control precisely which classes participate in a persistence unit.
- Avoid depending on whether the runtime environment supports classpath scanning.
- Fit small Java SE programs, CLI tools, and units needing strict boundaries.
- Spot missing classes easily when refactoring modules or packages.

On the other hand, whenever a new entity is added, developers must update the list. In projects with many modules or hundreds of entities, frameworks can provide more convenient discovery mechanisms.

## 5. Package-Based Entity Discovery: Do Not Confuse the Mechanisms

Three different mechanisms are often lumped together as "package scanning", yet they work differently.

### 5.1. Class Scanning Supported by the JPA Environment or Provider

A persistence provider can discover classes annotated with `@Entity`, `@Embeddable`, `@MappedSuperclass`, and related mapping annotations within the defined deployment/persistence unit scope. The degree of automatic discovery depends on the environment, archive packaging, and configuration.

In Java SE, **explicitly listing classes with `<class>` is predictable and highly portable**. Do not assume that every entity anywhere on the classpath will automatically be discovered by Hibernate.

Several `persistence.xml` elements affect this scope:

| Configuration | Effect |
| --- | --- |
| `<class>com.example.shop.domain.Customer</class>` | Specifies a managed persistence class |
| `<mapping-file>META-INF/legacy-orm.xml</mapping-file>` | Adds a standard JPA XML mapping file |
| `<jar-file>...jar</jar-file>` | References an archive containing persistent classes per persistence unit path rules |
| `<exclude-unlisted-classes>true</exclude-unlisted-classes>` | Prevents unlisted classes from being included via automatic scanning within that scope |

When splitting an application across multiple JARs, verify the persistence unit location and how JARs are packaged; you cannot look at a package name alone and conclude the provider found the class.

### 5.2. Entity Scanning in Spring Boot

Spring Boot normally auto-configures JPA and scans for entities in the application's package and its subpackages. For example, if the main class is in `com.example.shop`, entities in `com.example.shop.domain` are typically discovered by convention.

~~~java
package com.example.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.SpringApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

If entities live outside the default scope, declare `@EntityScan`:

~~~java
package com.example.shop;

import com.example.shop.domain.Customer;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.boot.SpringApplication;

@SpringBootApplication
@EntityScan(basePackageClasses = Customer.class)
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

`basePackageClasses = Customer.class` specifies the package in a type-safe Java way rather than fragile string paths during refactoring. If entities reside in multiple independent packages, you can supply multiple marker classes or declare `basePackages` as appropriate.

Note the scopes of Spring annotations:

- `@EntityScan` controls the **entity** scan scope for Spring Boot auto-configuration.
- `@ComponentScan` or `@SpringBootApplication(scanBasePackages = ...)` controls the **Spring bean** scan scope.
- `@EnableJpaRepositories`, when needed, controls the **Spring Data repository** scan scope.

These three scans serve distinct purposes. Placing a bean under component scan does not automatically make that class a JPA entity.

### 5.3. `MetadataSources.addPackage(...)` in Native Hibernate

Hibernate has the API:

~~~java
sources.addPackage("com.example.shop.domain");
~~~

The method name often misleads newcomers into thinking Hibernate will find and register every entity in the package. **That is not the primary purpose of `addPackage`.** This method adds metadata declared at the **package level**, such as annotations in `package-info.java` supported by Hibernate. It **does not replace registering classes via `addAnnotatedClass`** and does not imply recursive scanning of classes underneath.

Therefore, in native bootstrap, an explicit approach is:

~~~java
sources.addAnnotatedClass(Customer.class);
sources.addAnnotatedClass(PurchaseOrder.class);

// Only add when actually using package-level metadata:
sources.addPackage("com.example.shop.domain");
~~~

The next section shows how to build `sources` and a complete factory.

## 6. Native Hibernate Bootstrap with `MetadataSources`

Beyond `persistence.xml` and JPA APIs, Hibernate provides its own initialization API. This is the choice when an application uses `SessionFactory` directly or needs full control over the list of mapping sources.

~~~java
import com.example.shop.domain.Customer;
import com.example.shop.domain.PurchaseOrder;
import org.hibernate.SessionFactory;
import org.hibernate.boot.Metadata;
import org.hibernate.boot.MetadataSources;
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;

public class HibernateBootstrap {
    public static SessionFactory buildFactory() {
        StandardServiceRegistry registry =
            new StandardServiceRegistryBuilder()
                .configure("hibernate.cfg.xml")
                .build();

        try {
            MetadataSources sources = new MetadataSources(registry)
                .addAnnotatedClass(Customer.class)
                .addAnnotatedClass(PurchaseOrder.class);

            Metadata metadata = sources.buildMetadata();
            return metadata.buildSessionFactory();
        } catch (RuntimeException e) {
            StandardServiceRegistryBuilder.destroy(registry);
            throw e;
        }
    }
}
~~~

This snippet assumes `hibernate.cfg.xml` is a valid configuration resource containing required database connection properties. The caller is responsible for **closing `SessionFactory`** when the application stops. On bootstrap failure, the example destroys the registry; once the factory builds successfully, Hibernate manages the lifecycle of resources it owns.

Bootstrap progression:

1. `StandardServiceRegistryBuilder` sets up Hibernate's configured services: connection, dialect, transactions, and others.
2. `MetadataSources` collects annotated classes and other mapping sources.
3. `buildMetadata()` synthesizes them into a model of entities, attributes, and relationships.
4. `buildSessionFactory()` builds the shared factory, from which `Session` instances can be opened for data operations.

Typical registration methods:

| Method | What It Registers | Notes |
| --- | --- | --- |
| `addAnnotatedClass(Customer.class)` | A Java class with mapping annotations | Clearest way to add individual entities |
| `addAnnotatedClassName("com.example.shop.domain.Customer")` | A class via its fully qualified name | Requires exact class name on classpath |
| `addPackage("com.example.shop.domain")` | Package-level annotation metadata | Does not scan all entities in the package |
| `addResource("mappings/legacy.hbm.xml")` | An XML mapping resource on the classpath | Format must be supported by Hibernate |
| `addFile(...)` | XML mapping from a filesystem file | Different from classloader resource loading |

In native bootstrap, multiple sources can be added before calling `buildMetadata()`:

~~~java
MetadataSources sources = new MetadataSources(registry);

sources.addAnnotatedClass(Customer.class);
sources.addAnnotatedClass(PurchaseOrder.class);

// If the project has compatible Hibernate XML mappings:
// sources.addResource("mappings/legacy.hbm.xml");

// If valid annotations exist in package-info.java:
// sources.addPackage("com.example.shop.domain");

Metadata metadata = sources.buildMetadata();
~~~

Native Hibernate APIs and Hibernate-specific configuration properties may change across major versions. They are Hibernate extensions; application code needing portability across JPA providers should prefer Jakarta Persistence APIs and configuration.

## 7. Primary Mapping Metadata Sources

### 7.1. Annotations on Entities and Related Types

The most common source is annotations directly in Java code:

~~~java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 120)
    private String name;

    protected Customer() {}
}
~~~

Common annotations:

| Group | Typical Annotations | Meaning |
| --- | --- | --- |
| Object kind | `@Entity`, `@MappedSuperclass`, `@Embeddable` | Role of the Java type in the persistence model |
| Identifier | `@Id`, `@EmbeddedId`, `@GeneratedValue` | Primary key and key generation strategy |
| Tables, columns | `@Table`, `@Column`, `@AttributeOverride` | Names and mapping attributes |
| Associations | `@ManyToOne`, `@OneToMany`, `@OneToOne`, `@ManyToMany`, `@JoinColumn` | Entity relationships |
| Conversion | `@Convert`, `@Converter`, `@Enumerated` | Converting between Java values and SQL columns |
| Named queries | `@NamedQuery` | Defines reusable queries |
| Hibernate-specific | Annotations in `org.hibernate.annotations` | Extends capabilities beyond the JPA standard |

Not every persistence-annotated class creates an independent table. `@Embeddable` describes embedded value objects; `@MappedSuperclass` shares mappings with subclasses; `@Converter` handles attribute conversion. These types may be discovered or registered in context, but **do not confuse them with standalone entities having an `@Id` and independent lifecycle**.

### 7.2. Standard Jakarta Persistence XML: `orm.xml`

Mappings can be described in XML, which is useful when externalizing configuration from Java source or keeping a domain model with minimal JPA annotation coupling.

Example Java class without `@Entity`:

~~~java
package com.example.shop.legacy;

public class LegacyProduct {
    private Long id;
    private String title;

    protected LegacyProduct() {}

    public Long getId() { return id; }
    public String getTitle() { return title; }
}
~~~

File `src/main/resources/META-INF/legacy-orm.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.1">

    <entity
        class="com.example.shop.legacy.LegacyProduct"
        access="FIELD">

        <table name="legacy_products"/>

        <attributes>
            <id name="id">
                <generated-value strategy="IDENTITY"/>
            </id>

            <basic name="title">
                <column name="product_title"
                        nullable="false"
                        length="200"/>
            </basic>
        </attributes>
    </entity>
</entity-mappings>
~~~

Register the file in `persistence.xml` inside `<persistence-unit>`:

~~~xml
<mapping-file>META-INF/legacy-orm.xml</mapping-file>
~~~

When the XML mapping is valid and loaded, the provider treats `LegacyProduct` as an entity even though the class does not declare `@Entity`. This is an example of **registering mappings via an XML metadata source**.

When using annotations and `orm.xml` together, metadata merging and overriding rules are defined by the Jakarta Persistence specification. XML can replace or partially override annotations; `metadata-complete` mode ignores annotations within its scope according to descriptor rules. When changing a mapping, evaluate the **final merged metadata**, not just Java or XML in isolation.

### 7.3. Hibernate XML Mapping: `*.hbm.xml`

Hibernate has a historical XML mapping format commonly seen in applications built before JPA annotations became standard. It expresses entities, properties, and associations using **Hibernate-specific** syntax. Such a mapping resource can be registered via `MetadataSources.addResource(...)` or declared in native configuration.

Conceptual example:

~~~java
MetadataSources sources = new MetadataSources(registry);
sources.addResource("mappings/legacy.hbm.xml");
~~~

The file must exist on the classpath and contain valid mapping markup for the Hibernate version in use. **`hbm.xml` and `orm.xml` are not the same format**: you cannot rename the file and assume the parser and mapping rules match. During major Hibernate upgrades, legacy mappings may need adjustments or gradual migration to annotations/`orm.xml`.

### 7.4. Package-Level Metadata Declarations

Java allows creating `package-info.java` to hold annotations targeting `PACKAGE`, for example:

~~~java
@SomePackageLevelAnnotation
package com.example.shop.domain;
~~~

The snippet above only illustrates syntax: `SomePackageLevelAnnotation` represents an actual annotation defined and supported at package level, **not a built-in JPA/Hibernate annotation**.

In Hibernate, certain Hibernate-specific annotations are permitted at package level. When using them with native bootstrap, `sources.addPackage("com.example.shop.domain")` adds the package metadata source. That is why `addPackage` exists in the API.

Three easily confused operations:

- `@Entity` on `Customer`: declares the class as an entity at the Java level.
- `addAnnotatedClass(Customer.class)`: brings that class's mapping into Hibernate native bootstrap.
- `addPackage("com.example.shop.domain")`: brings **package-level annotations** into metadata sources; it is not a command to scan every entity inside.

Not every annotation can be placed in `package-info.java`: Java checks the annotation's `@Target` at compile time.

## 8. How Do `persistence.xml` and `hibernate.cfg.xml` Differ?

Both can appear in Hibernate projects, yet they belong to **two different bootstrap paths**:

| Aspect | JPA with `persistence.xml` | Native Hibernate with `hibernate.cfg.xml` |
| --- | --- | --- |
| Bootstrap API | `Persistence.createEntityManagerFactory("shopPU")` | `StandardServiceRegistryBuilder` + `MetadataSources` + `buildSessionFactory()` |
| Configuration unit | `<persistence-unit>` | Configuration of Hibernate services and mappings |
| Entity registration | `<class>`, `<mapping-file>`, environment scanning | `addAnnotatedClass`, `addResource`, `<mapping ...>` in native config |
| Typical factory | `EntityManagerFactory` | `SessionFactory` |
| Provider coupling | Standard JPA API, optional Hibernate properties | Direct Hibernate API |

A Spring Boot project using auto-configuration normally does not need `persistence.xml` or manual `StandardServiceRegistryBuilder` calls. Datasource, JPA, and entity scanning are assembled by Spring Boot for the `EntityManagerFactory` based on conventions/application configuration.

Choose **one primary bootstrap path** for a given set of entities and datasource. If you both let a framework build a factory and manually create another `SessionFactory`, the application can end up with two metadata contexts, two pools, or inconsistent transaction handling.

## 9. Scope of Persistence Units, Modules, and Packages

A persistence unit has its own name, managed classes, mapping files, and configuration properties. Within one application, there can be multiple persistence units to work with independent datasources or models. The same class can appear in multiple units under different management contexts, though each factory operates solely on the metadata of the unit from which it was created.

Example:

~~~text
com.example.shop.customer.Customer
com.example.shop.order.PurchaseOrder
com.example.shared.audit.AuditRecord
~~~

If scanning only `com.example.shop`, `AuditRecord` under `com.example.shared` may not be found. Approaches depend on the environment:

- In JPA XML, list `com.example.shared.audit.AuditRecord` in `<class>` or configure the appropriate archive/mapping.
- In Spring Boot, configure `@EntityScan` to include the corresponding package.
- In native Hibernate, call `addAnnotatedClass(AuditRecord.class)`.

Conversely, do not broaden scanning to the entire application just because one entity sits outside the original location. Clear entity boundaries prevent accidentally registering classes meant for another module, causing duplicate entity names, or pulling unintended tables into a persistence unit.

### Entity Name and Table Name Are Two Distinct Concepts

~~~java
@Entity(name = "CustomerRecord")
@Table(name = "customers")
public class Customer {
    // ...
}
~~~

- `CustomerRecord` is the **entity name** used in JPQL, e.g., `SELECT c FROM CustomerRecord c`.
- `customers` is the **SQL table name**.
- `com.example.shop.domain.Customer` is the **fully qualified class name** registered via `<class>` or `addAnnotatedClass`.

If two entities share the same entity name within one persistence unit, mapping conflicts can occur. Two classes can also share the same simple class name across different packages; their fully qualified class names differ during class registration, yet their default entity names can still collide.

## 10. From Registration to Querying: When Are Misconfigurations Detected?

Startup can fail at different points:

~~~text
1. Load configuration files and classpath
       ↓
2. Collect entity classes and mapping files
       ↓
3. Parse annotations/XML, build metadata
       ↓
4. Validate associations and key/relationship info
       ↓
5. Build EntityManagerFactory / SessionFactory
       ↓
6. Open session, execute queries/SQL
~~~

For instance, `PurchaseOrder` references `Customer` via `@ManyToOne`. If `PurchaseOrder` is added to metadata while `Customer` is not a registered entity, Hibernate can catch the issue right at the metadata-building stage. If entities are fully registered but the actual table name is wrong, the problem may surface during schema validation (if enabled) or when querying/writing data.

To inspect which entities are actually registered in a JPA factory, use the **JPA Metamodel**:

~~~java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import jakarta.persistence.metamodel.EntityType;

public class InspectEntities {
    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("shopPU");

        try {
            for (EntityType<?> type : emf.getMetamodel().getEntities()) {
                System.out.println(
                    type.getName() + " => " +
                    type.getJavaType().getName()
                );
            }
        } finally {
            emf.close();
        }
    }
}
~~~

Expected output if the unit registered the two example entities:

~~~text
Customer => com.example.shop.domain.Customer
PurchaseOrder => com.example.shop.domain.PurchaseOrder
~~~

Print order is not guaranteed. If `LegacyProduct` is included in the same unit via `legacy-orm.xml`, it can appear in this set as well.

`getMetamodel().getEntities()` reflects **the entities actually managed by the current factory**. It helps distinguish "Java file has an annotation" from "entity is present at runtime".

## 11. Common Errors and Locating Their Root Causes

| Symptom | Common Cause | Resolution Path |
| --- | --- | --- |
| `Not a managed type` in Spring Data JPA | Entity missed by entity scan, missing `@Entity`, or wrong namespace | Check `@EntityScan`, main class package, `jakarta.persistence` imports |
| `Unknown entity` / entity mapping not found | Class not registered in unit or `MetadataSources` | Check `<class>`, `addAnnotatedClass`, XML mapping files |
| `No Persistence provider for EntityManager named ...` | Wrong unit name, missing `META-INF/persistence.xml` on classpath, or missing provider | Check `shopPU` name, resource path, runtime dependencies |
| `@Entity` present but JPQL reports unknown entity name | Used table name instead of entity name, or entity unregistered | Check `@Entity(name = ...)` and metamodel |
| Mapping resource not found | Wrong classpath path or resource not packaged | Check location in `src/main/resources` and `<mapping-file>`/`addResource` name |
| Association references unknown entity | Target class of `@ManyToOne`/`@OneToMany` missing from model | Include all related entity classes in the unit |
| XML namespace/version error | Mixing legacy `javax.persistence` with `jakarta.persistence` or wrong descriptor schema | Align API, provider version, and XML namespace |
| Duplicate entity name or duplicate mapping | Reused entity name, or one class defined conflictingly across multiple sources | Check entity names and all loaded annotations/XML |
| Startup succeeds but table does not exist | Metadata points to a different table/schema than the actual database | Check `@Table`, naming strategy, schema, and migrations |

### Relationship Between Packages and the Classpath

A correctly named package only resolves the logical address of a class. For bootstrap to load a class or XML file, **the class/resource must actually exist on the runtime classpath**. For example, `src/main/resources/META-INF/persistence.xml` is normally copied into the resources output by the build tool; placing it in an unpackaged directory makes the unit name unfindable.

If the entity model resides in another JAR module, the application needs a dependency on that JAR. After adding the dependency, you must still ensure entity registration or scanning covers the required classes.

### Do Not Rely on Auto-Generating Tables to Validate Configuration

`hibernate.hbm2ddl.auto` supports modes like `validate`, `update`, and `create`. Having Hibernate attempt to create tables helps inspect mappings during practice, but **is not proof that the configuration is right for production**. In environments with real data, manage schemas via explicit migrations. Avoid `create`/`create-drop` on databases where data must be preserved.

## 12. Choosing an Appropriate Registration Method

| Scenario | Typically Appropriate Method | Reason |
| --- | --- | --- |
| Small Java SE app needing portable JPA | `persistence.xml` with `<class>` | Clear entity set and persistence unit boundaries |
| Standard Spring Boot app | Convention-based entity scan or `@EntityScan` | Integrates with Spring's factory configuration |
| Standalone/native Hibernate | `MetadataSources.addAnnotatedClass` | Actively collects metadata before creating `SessionFactory` |
| Externalized mapping outside annotations | `orm.xml` + `<mapping-file>` | Standard JPA XML mapping description or override |
| Legacy Hibernate project | `hbm.xml` + corresponding mapping source | Preserves existing mappings when supported |
| Hibernate package-level annotations | `package-info.java` + matching package metadata loading | Provides package-level metadata, distinct from entity registration |

There is no single "package scanning" recipe identical across every project. First determine whether the project uses **plain JPA, Spring Boot, or native Hibernate**, then choose how to feed classes, XML, and package metadata into bootstrap.

## 13. Applied Exercise

Given the structure:

~~~text
com.acme.sales.domain.Invoice
com.acme.sales.domain.InvoiceLine
com.acme.identity.domain.Account
com.acme.sales.SalesApplication
~~~

Assume all three classes are `@Entity` and `Invoice` has a `@ManyToOne` association to `Account`.

**Task 1 — Plain JPA:** Create persistence unit `salesPU` containing all three entities without relying on automatic scanning.

Suggested declaration:

~~~xml
<persistence-unit name="salesPU" transaction-type="RESOURCE_LOCAL">
    <class>com.acme.sales.domain.Invoice</class>
    <class>com.acme.sales.domain.InvoiceLine</class>
    <class>com.acme.identity.domain.Account</class>
    <exclude-unlisted-classes>true</exclude-unlisted-classes>
    <!-- Add appropriate provider and datasource configuration. -->
</persistence-unit>
~~~

**Task 2 — Spring Boot:** Because `Account` is outside package `com.acme.sales`, widen the entity scan:

~~~java
@SpringBootApplication
@EntityScan(basePackageClasses = {
    Invoice.class,
    Account.class
})
public class SalesApplication {
}
~~~

This example assumes imports and Spring Boot configuration are in place; `InvoiceLine` shares the same package as `Invoice`, so it is covered by that scan.

**Task 3 — Native Hibernate:** If code only executes:

~~~java
sources.addPackage("com.acme.sales.domain");
~~~

can you conclude that `Invoice` and `InvoiceLine` are both registered?

**Answer:** No. `addPackage` does not scan all entities in a package. Register each class explicitly, for example:

~~~java
sources.addAnnotatedClass(Invoice.class);
sources.addAnnotatedClass(InvoiceLine.class);
sources.addAnnotatedClass(Account.class);
~~~

**Task 4 — Runtime Observation:** After the factory initializes, list `emf.getMetamodel().getEntities()`. From the output, identify which classes are actually managed. If `Account` is missing, revisit registration scope before looking for SQL errors.

## 14. Key Boundaries to Remember

- **Annotations define mappings**; **registration/discovery feeds mappings into the factory**. The two are related, not identical.
- **Package names organize classes**; package scanning depends on the environment; **`MetadataSources.addPackage` collects package-level metadata**, and is not automatically equivalent to entity scanning.
- **Metadata sources** can be Java annotations, Jakarta Persistence XML, Hibernate XML, or programmatic registration. `persistence.xml` and `hibernate.cfg.xml` mainly orchestrate bootstrap and reference those sources.
- **`EntityManagerFactory`/`SessionFactory` is the bootstrap output** holding the metadata model used when working with entities. Every query and association operates only on entities and mappings known to that factory.
- When encountering "unknown entity", "not a managed type", or mapping errors, trace the chain: **classpath → bootstrap config → class list/scan/XML → factory metadata → table names and schema**.

Understanding this chain helps you organize packages sensibly, add new entities intentionally, safely combine annotations with XML, and diagnose Hibernate configuration errors right at application startup.
