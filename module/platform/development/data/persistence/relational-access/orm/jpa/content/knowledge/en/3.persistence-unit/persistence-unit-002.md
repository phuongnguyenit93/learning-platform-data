# Structure and Role of `persistence.xml` in JPA

`persistence.xml` is the standard configuration file of **Jakarta Persistence (JPA)**, used to declare one or more **persistence units**: the set of entities, mappings, and settings required for JPA to create an `EntityManagerFactory` and work with a relational database. Within a unit, an application can specify the JPA provider, connection source, transaction type, managed classes scope, along with cache, validation, and schema generation options.

This document explains the structure and usage of `persistence.xml` in the context of the ORM/JPA platform. The examples use **Jakarta Persistence 3.1** (`jakarta.persistence.*`), noting differences from legacy `javax.persistence.*` JPA and from Spring Boot's auto-configuration mechanism.

> **Distinction:** `persistence.xml` is a declarative persistence unit configuration file. It does not contain business logic, does not execute SQL directly, and does not replace database transactions. `EntityManagerFactory` is bootstrapped per unit; `EntityManager` is the API for working with entities inside a persistence context.

## 1. Role of `persistence.xml` in the ORM Flow

Suppose a program has the entities `Customer`, `Product`, and `Order`. JPA needs answers to:

1. **Which classes belong to this data model?** Are they listed explicitly, mapped via XML, or auto-discovered in the persistence-unit root?
2. **Who implements the JPA specification?** Hibernate, EclipseLink, or another provider will handle mapping, dirty checking, and SQL generation.
3. **What connects to the database?** Direct JDBC or an environment-managed `DataSource`?
4. **Who manages transactions?** Does the application control local transactions, or does a JTA transaction manager coordinate them?
5. **What are the additional policies?** Validation, shared cache, schema generation, logging, batching, and provider properties.

`persistence.xml` organizes these decisions into **named persistence units**, so the application can select them via API or injection.

~~~mermaid
flowchart TD
    XML["META-INF/persistence.xml"] --> PU["persistence-unit: catalogPU"]
    PU --> Provider["JPA Provider"]
    PU --> Classes["Entity + XML mapping"]
    PU --> Source["DataSource / JDBC"]
    PU --> Tx["JTA or RESOURCE_LOCAL"]
    PU --> Props["Properties + policies"]
    Provider --> EMF["EntityManagerFactory"]
    Classes --> EMF
    Source --> EMF
    Tx --> EMF
    Props --> EMF
    EMF --> EM["EntityManager"]
    EM --> DB[("Relational Database")]
~~~

JPA is the **API specification and persistence semantics**, while Hibernate/EclipseLink are implementations. Even when XML names a provider, the corresponding library still must be present on the runtime classpath or provided by the container.

## 2. Where Does the File Live in a Project?

The standard location is **`META-INF/persistence.xml` inside the persistence archive**. With a typical Maven/Gradle layout:

~~~text
catalog-app/
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/example/catalog/
│   │   │       ├── Product.java
│   │   │       └── Main.java
│   │   └── resources/
│   │       └── META-INF/
│   │           └── persistence.xml
│   └── test/
│       └── resources/
│           └── META-INF/
│               └── persistence.xml  # if separate test configuration is needed
└── build.gradle / pom.xml
~~~

When built, files in `src/main/resources` typically become:

~~~text
target/classes/META-INF/persistence.xml       # Maven
build/resources/main/META-INF/persistence.xml  # Gradle
~~~

In a JAR, the file is typically packaged at `META-INF/persistence.xml`. In a WAR, it can be placed at `WEB-INF/classes/META-INF/persistence.xml` or inside an appropriate JAR in `WEB-INF/lib`. With EAR/Jakarta EE, the **persistence-unit root** concept and the scope of considered classes also depend on archive type and deployment rules.

If the XML is placed at `src/main/java/persistence.xml`, `config/persistence.xml`, or the project root without a step packaging it into `META-INF/persistence.xml`, standard bootstrap usually **will not find** the persistence unit.

A single `persistence.xml` can declare multiple units. An application can also carry multiple persistence archives; in that case, give units clear names and avoid duplicate names that cause ambiguity at bootstrap.

## 3. Overall Structure and XML Example

A Jakarta Persistence 3.1 example with one unit using Hibernate, H2, and resource-local transactions:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit name="catalogPU" transaction-type="RESOURCE_LOCAL">
        <description>Catalog domain persistence unit</description>
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>com.example.catalog.Product</class>
        <class>com.example.catalog.Category</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:catalog;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
            <property name="hibernate.show_sql" value="true"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

This is a **learning configuration**, requiring the Hibernate and H2 dependencies along with the declared classes. `drop-and-create` can destroy existing data/schemas and is only suitable for demo or test environments that intentionally recreate state.

### Three Structural Layers

| Component | Purpose |
|---|---|
| `<persistence>` | Root element, containing namespace, schema, version, and persistence units. |
| `<persistence-unit name="...">` | A JPA configuration unit with its own identifier. |
| Child tags inside the unit | Specify provider, DataSource, mappings, classes, cache, validation, and properties. |

### Namespace, Schema, and Version

- `xmlns="https://jakarta.ee/xml/ns/persistence"`: namespace of the Jakarta Persistence document.
- `xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"`: enables declaring schema location.
- `xsi:schemaLocation`: binds the namespace to the corresponding XSD address so XML parsers/IDEs can validate structure.
- `version="3.1"`: XML schema version used; must match the runtime and namespace.

The version in XML is the JPA specification/schema version, **not** the database or Hibernate version. Do not pair the Jakarta 3.x namespace with a `javax`-era XSD like `persistence_2_2.xsd`.

Because XSD enforces element ordering, tags should appear in standard order when present:

~~~text
persistence-unit
  ├── description
  ├── provider
  ├── jta-data-source
  ├── non-jta-data-source
  ├── mapping-file       (repeatable)
  ├── jar-file           (repeatable)
  ├── class              (repeatable)
  ├── exclude-unlisted-classes
  ├── shared-cache-mode
  ├── validation-mode
  └── properties
        └── property name="..." value="..." (repeatable)
~~~

You do not need to declare every element; however, the **order** of declared elements must be XSD-compatible. Incorrect order can cause parse or validation errors when creating the factory.

## 4. Meaning of `persistence-unit` Elements

| Element / attribute | Meaning | Notes |
|---|---|---|
| `name` | Persistence unit identifier name, required | Used in `Persistence.createEntityManagerFactory` or `unitName` when injecting. |
| `transaction-type` | Selects transaction model | `JTA` or `RESOURCE_LOCAL`; default depends on the environment. |
| `<description>` | Human-readable description | Does not affect entity mapping or SQL. |
| `<provider>` | JPA implementation provider | Can be selected by bootstrap mechanism if omitted. |
| `<jta-data-source>` | Managed data source for JTA | Usually a JNDI name supplied by the container. |
| `<non-jta-data-source>` | DataSource used outside JTA | Used for local or non-JTA operations depending on the runtime. |
| `<mapping-file>` | References XML mapping metadata | For example `META-INF/orm.xml`. |
| `<jar-file>` | Adds archives related to managed classes/mappings | Path resolution depends on packaging environment. |
| `<class>` | Explicitly declares a managed class | Value is a fully-qualified class name. |
| `<exclude-unlisted-classes>` | Controls auto-discovery of unlisted classes in the unit root | `true` restricts scanning of unlisted classes. |
| `<shared-cache-mode>` | Standard shared/second-level cache policy | For example `NONE`, `ALL`, `ENABLE_SELECTIVE`. |
| `<validation-mode>` | Bean Validation integration at lifecycle callbacks | `AUTO`, `CALLBACK`, or `NONE`. |
| `<properties>` | Key/value configuration | Contains standard JPA properties and provider extensions. |

A class in `<class>` can be an entity, embeddable, mapped superclass, or converter compatible with the persistence model. However, listing a class does not turn an ordinary POJO into an entity on its own: the class still needs valid mapping via annotations/XML.

## 5. Persistence Unit and JPA Runtime Lifecycle

A **persistence unit** defines the metadata scope and configuration used by an `EntityManagerFactory`. After bootstrap, the factory can create many `EntityManager` instances; each `EntityManager` works with a persistence context according to the lifecycle defined by the application or container.

~~~mermaid
flowchart LR
    PU["persistence-unit catalogPU"] --> EMF["EntityManagerFactory"]
    EMF --> E1["EntityManager 1"]
    EMF --> E2["EntityManager 2"]
    E1 --> DB[("Database")]
    E2 --> DB
~~~

`EntityManagerFactory` is usually expensive to initialize and should be reused throughout the application lifecycle, then closed when no longer used. `EntityManager` usually lives for a single unit of work and **must not be treated as a thread-safe object** to share arbitrarily across threads. In Jakarta EE/Spring, injecting a runtime-managed proxy or context follows its own lifecycle rules.

In Java SE, the unit name is passed directly:

~~~java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("catalogPU");
~~~

In environments supporting injection, it can be selected with annotations:

~~~java
@PersistenceContext(unitName = "catalogPU")
private EntityManager entityManager;

@PersistenceUnit(unitName = "catalogPU")
private EntityManagerFactory entityManagerFactory;
~~~

`@PersistenceContext` requests an environment-managed `EntityManager`; `@PersistenceUnit` requests the factory. Both use the **persistence unit name**, not a Java class name or SQL table name.

### Multiple Persistence Units in One Application

~~~xml
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">
    <persistence-unit name="catalogPU" transaction-type="RESOURCE_LOCAL">
        <class>com.example.catalog.Product</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>
        <properties>
            <property name="jakarta.persistence.jdbc.driver" value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:catalog"/>
        </properties>
    </persistence-unit>

    <persistence-unit name="reportPU" transaction-type="RESOURCE_LOCAL">
        <class>com.example.report.ReportSnapshot</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>
        <properties>
            <property name="jakarta.persistence.jdbc.driver" value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:reports"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

The snippet above shows two units with different names, classes, and JDBC URLs; missing dependencies, classes, and configuration must be added in a real deployment. One unit does not automatically manage entities declared only in another unit. Multiple units may access the same database or different databases. **Declaring multiple units does not automatically create distributed transactions** between databases.

## 6. Complete Example: Java SE, Hibernate, and H2

This example shows how XML is loaded during bootstrap and how an entity is persisted in a resource-local transaction. Running it requires compatible libraries: Jakarta Persistence API, Hibernate ORM 6.x, H2 JDBC driver, and appropriate logging; use your project's dependency management/BOM to select compatible versions.

### 6.1. `Product` Entity

~~~java
// src/main/java/com/example/catalog/Product.java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Product() {} // No-arg constructor required by JPA

    public Product(String name) {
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

### 6.2. `META-INF/persistence.xml` Configuration

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit name="catalogPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>com.example.catalog.Product</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>
        <properties>
            <property name="jakarta.persistence.jdbc.driver" value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:catalog;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
            <property name="hibernate.show_sql" value="true"/>
            <property name="hibernate.format_sql" value="true"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

Because `<exclude-unlisted-classes>true</exclude-unlisted-classes>`, only the explicitly specified class and other validly declared classes/mappings in the unit are considered under the corresponding rules. `jdbc:h2:mem:catalog` creates an in-memory database. `DB_CLOSE_DELAY=-1` keeps the database alive for the demo JVM lifetime after connections close; data is not persisted durably to disk. `drop-and-create` fits a demo, but can destroy data in other environments.

### 6.3. Bootstrap and Execute a Transaction

~~~java
// src/main/java/com/example/catalog/Main.java
package com.example.catalog;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class Main {
    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("catalogPU");

        try {
            EntityManager em = emf.createEntityManager();
            try {
                EntityTransaction tx = em.getTransaction();
                try {
                    tx.begin();
                    em.persist(new Product("Notebook"));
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

            EntityManager reader = emf.createEntityManager();
            try {
                long count = reader.createQuery(
                    "select count(p) from Product p", Long.class
                ).getSingleResult();
                System.out.println("Product count = " + count);
            } finally {
                reader.close();
            }
        } finally {
            emf.close();
        }
    }
}
~~~

Sequence of events:

1. `Persistence.createEntityManagerFactory("catalogPU")` asks the provider to find unit `catalogPU`, read its configuration, and prepare metadata/connections.
2. `emf.createEntityManager()` creates an `EntityManager` managing a persistence context.
3. `tx.begin()` starts a resource-local transaction.
4. `em.persist(...)` transitions the new entity to managed state; the provider queues an `INSERT` in the synchronization flow.
5. `tx.commit()` flushes if needed and commits the transaction. With `IDENTITY` keys, the `INSERT` may happen earlier to retrieve the ID.
6. `reader` is another `EntityManager` running a query to verify the committed record, expected to print `Product count = 1`.
7. `em.close()` and `emf.close()` release the respective resources.

`persistence.xml` is mainly involved **when creating the persistence unit/factory**. Subsequent entity field changes and dirty checking happen via `EntityManager`; the XML file is not re-read for each `persist` call.

## 7. RESOURCE_LOCAL and JTA: Choosing the Right Transaction Type

The two standard values of the `transaction-type` attribute:

| Aspect | `RESOURCE_LOCAL` | `JTA` |
|---|---|---|
| Who manages transactions? | Application or framework coordinating local transactions | JTA transaction manager/container |
| Typical API | `em.getTransaction().begin()/commit()/rollback()` | Transactions coordinated by container, `UserTransaction`, or corresponding framework mechanism |
| Common DataSource | Direct JDBC or non-JTA DataSource | JTA DataSource in a container |
| Common environment | Java SE, self-managed transactions | Jakarta EE/container with JTA integration |
| What to avoid | Forgetting `begin` or `commit` | Using `EntityTransaction` directly on a JTA EntityManager |

### Persistence Unit Example in Jakarta EE

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit name="ordersPU" transaction-type="JTA">
        <jta-data-source>java:app/jdbc/OrdersDS</jta-data-source>
        <class>com.example.orders.Order</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>
        <properties>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="none"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

`java:app/jdbc/OrdersDS` is an **illustrative DataSource name**; the server/application must actually declare this data source. `<jta-data-source>` holds the data source name, not directly a JDBC URL, user, or password.

Jakarta Enterprise Beans code illustrating container-managed entity manager and transactions:

~~~java
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class OrderService {
    @PersistenceContext(unitName = "ordersPU")
    private EntityManager entityManager;

    public void createOrder(Order order) {
        entityManager.persist(order);
        // Container coordinates the transaction for the business call.
    }
}
~~~

`Order` is assumed to be an entity validly declared in the unit. `@Stateless` is only one Jakarta EE example; Jakarta Transactions or CDI mechanisms in other environments have corresponding configurations.

A JTA unit can sometimes also have `<non-jta-data-source>` for operations outside JTA transactions, so you should not simplify this to mean the two DataSource tags are always mutually exclusive. Most importantly, the data source and transaction manager must be compatible with the deployment environment.

If `transaction-type` is omitted, the default is typically **JTA in Jakarta EE** and **RESOURCE_LOCAL in Java SE**. Declare it explicitly for readability and to avoid differing behavior across environments.

## 8. Listing Entities, Scanning, and Mapping Files

### Explicit Class Declaration

~~~xml
<class>com.example.catalog.Product</class>
<class>com.example.catalog.Category</class>
<class>com.example.catalog.MoneyConverter</class>
<exclude-unlisted-classes>true</exclude-unlisted-classes>
~~~

`<class>` takes a **fully qualified class name**, not a file path. You can declare entities, mapped superclasses, embeddables, or converters with valid mappings. This is easy to control when running Java SE, in multi-module deployments, or when restricting auto-discovered classes.

### Scanning Unlisted Classes

~~~xml
<persistence-unit name="autoPU">
    <exclude-unlisted-classes>false</exclude-unlisted-classes>
</persistence-unit>
~~~

When scanning unlisted classes is permitted, the provider/container inspects eligible classes in the **persistence-unit root** according to deployment rules. This does **not** mean JPA scans every JAR on the classpath, nor does it use Spring's `@EntityScan` rules. In Java SE, explicitly listing classes or configuring supported discovery usually makes the program more predictable across packaging/provider changes.

`exclude-unlisted-classes=true` affects the set of auto-discovered classes. It does not remove classes explicitly declared via `<class>` in the unit, nor does it disable validly configured XML mappings.

### `<mapping-file>` and `orm.xml`

~~~xml
<persistence-unit name="catalogPU">
    <mapping-file>META-INF/orm.xml</mapping-file>
    <class>com.example.catalog.Product</class>
    <exclude-unlisted-classes>true</exclude-unlisted-classes>
</persistence-unit>
~~~

`persistence.xml` indicates **which unit uses which metadata file**; `orm.xml` describes entity/table/column/relationship mappings, named queries, and related mapping details. Annotations and XML mappings can work together; the degree to which XML supplements or overrides annotations depends on mapping rules and settings such as `metadata-complete`.

Example excerpt illustrating the role of `orm.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.1">
    <entity class="com.example.catalog.Product">
        <table name="products"/>
    </entity>
</entity-mappings>
~~~

This is only an example of tag names; in real use, the class, schema, ID mapping, and `orm.xml` namespace/version must be compatible with each other. **Do not copy `<entity>` directly into `persistence.xml`**: they are two documents with different responsibilities.

### What Does `<jar-file>` Add?

`<jar-file>` references additional archives to consider when assembling managed classes/mappings. Path interpretation can depend on JAR/WAR/EAR structure, the persistence-unit root location, and runtime support. In multi-module projects, verify actual packaging and how the provider/container processes JARs instead of guessing an arbitrary relative path.

## 9. `<properties>` and the Boundary Between Standard JPA and Providers

Each `<property>` element is a `name`/`value` pair:

~~~xml
<properties>
    <property name="jakarta.persistence.jdbc.url"
              value="jdbc:postgresql://localhost:5432/catalog"/>
    <property name="hibernate.show_sql" value="true"/>
</properties>
~~~

| Group | Property | Function |
|---|---|---|
| JPA JDBC | `jakarta.persistence.jdbc.driver` | JDBC driver class name. |
| JPA JDBC | `jakarta.persistence.jdbc.url` | Database URL. |
| JPA JDBC | `jakarta.persistence.jdbc.user` and `jakarta.persistence.jdbc.password` | Credentials when using JDBC connections. |
| JPA Schema | `jakarta.persistence.schema-generation.database.action` | Schema action: `none`, `create`, `drop-and-create`, `drop`. |
| JPA DDL script | `jakarta.persistence.schema-generation.scripts.action` | Controls generating schema scripts; does not mean applying schema to DB. |
| JPA Validation | `jakarta.persistence.validation.mode` | Sets Bean Validation mode. |
| JPA Shared cache | `jakarta.persistence.sharedCache.mode` | Shared cache usage policy. |
| Hibernate | `hibernate.show_sql`, `hibernate.format_sql` | Prints and formats SQL during development. |
| Hibernate | `hibernate.hbm2ddl.auto` | Hibernate-specific schema strategy, e.g., `validate` or `update`. |
| Hibernate | `hibernate.jdbc.batch_size` | JDBC batching when mapping/driver allows. |

The `jakarta.persistence.*` prefix generally denotes standard Jakarta Persistence properties. The `hibernate.*` prefix specifies **Hibernate-only** settings; switching providers to EclipseLink does not guarantee these properties remain effective. Some standard properties are only meaningful with a particular bootstrap mode: for instance, JDBC connection properties are not necessarily the primary connection source for a persistence unit using a container-provided JTA DataSource.

### Passing Sensitive Configuration at Runtime

Do not commit production passwords into XML. Java SE has a bootstrap overload accepting a `Map`:

~~~java
Map<String, Object> overrides = new HashMap<>();
overrides.put("jakarta.persistence.jdbc.url", jdbcUrl);
overrides.put("jakarta.persistence.jdbc.user", jdbcUser);
overrides.put("jakarta.persistence.jdbc.password", jdbcPassword);

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("catalogPU", overrides);
~~~

Here `jdbcUrl`, `jdbcUser`, and `jdbcPassword` are retrieved from runtime configuration or a secret store. When using a container or Spring, a centrally managed `DataSource` is usually preferable to each unit holding passwords directly. Precedence rules when a property exists in multiple sources must be checked against the bootstrap/provider in use.

### Caution with Schema Generation

~~~xml
<property name="jakarta.persistence.schema-generation.database.action"
          value="drop-and-create"/>
~~~

This value requests dropping/creating the schema, suitable for tests that recreate data, but can **erase data** if pointed at the wrong database. In production, use migrations with clear history (Flyway, Liquibase, or an equivalent workflow) and avoid having JPA alter schema structure automatically. `persistence.xml` is not a versioned migration tool.

## 10. Shared Cache and Bean Validation

Two optional elements can be placed before `<properties>`:

~~~xml
<persistence-unit name="catalogPU">
    <class>com.example.catalog.Product</class>
    <exclude-unlisted-classes>true</exclude-unlisted-classes>
    <shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
    <validation-mode>AUTO</validation-mode>
</persistence-unit>
~~~

### `shared-cache-mode`

| Value | General Meaning |
|---|---|
| `ALL` | Attempts to cache entities under an all-inclusive policy. |
| `NONE` | Do not use shared cache for entities. |
| `ENABLE_SELECTIVE` | Cache only selected entities, e.g., via `@Cacheable(true)`. |
| `DISABLE_SELECTIVE` | Cache by default, except entities disabling caching. |
| `UNSPECIFIED` | Let the provider decide using its default policy. |

**First-level cache** is part of the persistence context for managing entities by identity; it differs from **second-level/shared cache**, which spans contexts/factories depending on configuration and provider. Declaring `<shared-cache-mode>` alone does not create a distributed cache backend or cache every query.

### `validation-mode`

`AUTO` applies Bean Validation integration when a suitable validation provider is available; `CALLBACK` specifies executing validation callbacks according to environment conditions; `NONE` disables this automatic validation mechanism. Example on a field:

~~~java
@jakarta.validation.constraints.NotBlank
private String name;
~~~

The annotation requires Bean Validation API and implementation dependencies. Pre-write validation **does not replace** physical database constraints such as unique constraints, foreign keys, or not-null. Validation groups per lifecycle can be configured via standard `jakarta.persistence.validation.group.*` properties.

## 11. `persistence.xml` in Spring and Spring Boot

In Java SE or Jakarta EE, XML is usually the direct configuration input. By contrast, **Spring Boot + Spring Data JPA** usually does not need `persistence.xml` because Boot auto-configures `DataSource`, `EntityManagerFactory`, package scanning, and JPA properties from `application.yml`/`application.properties`.

Spring Boot example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/catalog
    username: catalog_user
    password: ${DB_PASSWORD}
  jpa:
    hibernate:
      ddl-auto: validate
    properties:
      hibernate:
        format_sql: true
~~~

`${DB_PASSWORD}` is Spring placeholder syntax; the actual password value should come from an environment variable or secret manager. The `spring.*` keys are Spring Boot configuration, **not `persistence.xml` elements**.

| Application Type | Common JPA Configuration | Who Bootstraps the Factory? |
|---|---|---|
| Standard JPA Java SE | `META-INF/persistence.xml` | Code calling `Persistence.createEntityManagerFactory`. |
| Jakarta EE | `persistence.xml` + DataSource/container config | Container/JPA integration. |
| Spring Boot auto-config | `application.yml` + classpath/entity scan | Spring Boot/Spring ORM. |
| Self-configured Spring ORM | `LocalContainerEntityManagerFactoryBean`, may use an XML persistence unit | Spring context. |

Therefore, adding `persistence.xml` to a Spring Boot project **does not automatically ensure** an XML unit replaces all Boot configuration. When multiple factories exist, inspect bean wiring, persistence unit names, and package scanning to know which configuration actually takes effect.

## 12. Migrating from `javax.persistence` to `jakarta.persistence`

A legacy JPA 2.2 project might look like:

~~~xml
<persistence xmlns="http://xmlns.jcp.org/xml/ns/persistence"
             version="2.2">
    <persistence-unit name="legacyPU">
        <properties>
            <property name="javax.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/legacy"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

When moving to Jakarta Persistence 3.x, align all of the following:

- Java imports/annotations from `javax.persistence.*` to `jakarta.persistence.*`.
- XML namespace/XSD/version from the legacy line to `https://jakarta.ee/xml/ns/persistence` and the matching schema.
- Standard properties from `javax.persistence.*` to `jakarta.persistence.*`.
- `orm.xml` files, Bean Validation, and Jakarta-compatible provider/runtime libraries.
- Hibernate/Spring/Jakarta EE extensions evaluated according to actual versions.

Renaming packages in XML **is not enough** to migrate an application if entity bytecode, provider, and framework still depend on `javax` libraries. Do not pair a legacy provider with `jakarta` entities and expect automatic mapping discovery to succeed.

## 13. Common Configuration Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| `No Persistence provider for EntityManager named catalogPU` | Missing unit with matching name; `META-INF` in wrong location; missing provider | Check artifact classpath, unit name, runtime dependencies. |
| XML parser reports schema/element error | Mismatched namespace/version or wrong element order | Check XML well-formedness, XSD, and tag order. |
| `Not a managed type` / `Unknown entity` | Entity not in unit or metadata not found | Check `@Entity`, `<class>`, mapping files, scanning, and archives. |
| Driver not found | Missing JDBC driver at runtime | Check dependency for H2/PostgreSQL/MySQL accordingly. |
| Cannot obtain connection | Wrong JDBC URL/credentials/JNDI DataSource or database not running | Check DataSource type and deployment environment. |
| `TransactionRequiredException` or no commit | Wrong JTA/local model or operation outside transaction | Check `transaction-type` and transaction boundary. |
| `Table not found` | Missing schema, wrong database/schema, wrong table name mapping | Check migrations, schema action, and actual datasource. |
| Wrong table or wrong entity selected | Bootstrapped wrong unit or overlapping archives/configs | Verify persistence unit name, packages, and factory in use. |
| Cache not working as expected | Enabled mode without configuring provider/cache backend | Check second-level cache integration and mapping. |
| Spring Boot appears to ignore XML | Factory built by Spring from other configuration | Check Spring ORM config, `packagesToScan`, and unit name. |
| Data lost during tests/startup | Left `drop-and-create`/`create` enabled | Separate test/prod configs; use safe migrations. |

A useful diagnostic sequence when `EntityManagerFactory` fails to initialize:

~~~mermaid
flowchart TD
    A["Is META-INF/persistence.xml on runtime classpath?"] -->|No| B["Check resources and packaging"]
    A -->|Yes| C["Are XML/XSD and element order valid?"]
    C -->|No| D["Fix namespace, version, and structure"]
    C -->|Yes| E["Does persistence unit name match?"]
    E -->|No| F["Fix name / unitName"]
    E -->|Yes| G["Are provider and JDBC driver available?"]
    G -->|No| H["Check dependencies/runtime"]
    G -->|Yes| I["Are managed classes and mappings correct?"]
    I -->|No| J["Check class, mapping-file, scanning"]
    I -->|Yes| K["Are DataSource, transaction, and schema right?"]
    K -->|No| L["Check connection/JTA/local/schema"]
    K -->|Yes| M["Persistence unit bootstrap succeeds"]
~~~

Even when bootstrap succeeds, a transaction can still fail due to constraints, deadlocks, database permissions, or business errors. `persistence.xml` determines **how ORM is configured**, not that every SQL statement will commit successfully.

## 14. Organizing Configuration in Real Projects

### When Should `persistence.xml` Be Used?

This file is useful when bootstrapping with standard JPA in Java SE, when a Jakarta EE container discovers persistence units, when explicit class/mapping declarations are needed, or when an application has multiple units that must be selected explicitly. With Spring Boot auto-configuration, `application.yml` may already suffice and avoids maintaining two competing configuration sources.

### Key Principles

1. **Place the file accurately** at `META-INF/persistence.xml` inside the archive that actually runs.
2. **Name units clearly**, using the exact same name when creating the factory or injecting.
3. **Keep XML and dependencies in the same generation**: namespace, XSD, provider, and `javax`/`jakarta`.
4. **Choose transaction type deliberately** alongside a matching DataSource/JDBC setup.
5. **Control the managed classes set** via `<class>` and understand discovery properly.
6. **Distinguish standard properties from vendor-specific ones** when switching providers or upgrading.
7. **Protect secrets** and avoid destructive schema actions outside demo/test environments.
8. **Check the framework's bootstrap mechanism** before adding an XML unit to Spring.

### How Does `persistence.xml` Differ from Other Files?

| File | Role |
|---|---|
| `persistence.xml` | Defines persistence units, provider, transaction, DataSource, classes, and JPA properties. |
| `orm.xml` | Maps entities, tables, columns, and relationships as XML metadata. |
| `application.yml`/`application.properties` | Spring application configuration, often including DataSource and JPA auto-config. |
| Flyway/Liquibase/SQL migrations | Track and apply schema changes across application versions. |

## 15. Summary of the Flow from XML File to SQL

~~~text
META-INF/persistence.xml
        │
        ├── persistence-unit name
        ├── provider
        ├── managed classes + mapping
        ├── DataSource / JDBC
        ├── transaction type
        └── options/properties
                   │
                   ▼
           EntityManagerFactory
                   │
                   ▼
               EntityManager
                   │
         find / persist / merge / remove
                   │
                   ▼
          JPA Provider + JDBC SQL
                   │
                   ▼
          Database + transaction
            commit / rollback
~~~

When inspecting a project that has `persistence.xml`, the five most important questions are:

- **"Which entities does JPA manage?"** Check `<class>`, XML mappings, `<jar-file>`, and scanning.
- **"Which database does JPA use?"** Check DataSource/JDBC properties and cross-check container/Spring configuration.
- **"Who commits/rolls back?"** Check `transaction-type` and how the runtime coordinates transactions.
- **"Who generates SQL?"** Check the selected provider and actual dependencies.
- **"Why did initialization fail?"** Check path, XML schema, unit name, provider, mappings, and connection.

`persistence.xml` is **the specification of a persistence unit's scope and initialization**. Understanding its structure lets you trace the flow from entity metadata to `EntityManagerFactory`, `EntityManager`, SQL statements, and transaction boundaries, while avoiding confusion between standard JPA configuration and framework or provider settings.
