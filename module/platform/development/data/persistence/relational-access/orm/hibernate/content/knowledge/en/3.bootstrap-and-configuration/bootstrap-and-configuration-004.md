# Configuration Using Properties, Configuration Files, and Deployment Environments

## 1. Why Must Hibernate Configuration Be Designed Deliberately?

In a Java application backed by a relational database, the same set of entities may run on a developer workstation, in automated tests, in staging, and in production. Each environment has different database addresses, credentials, schema creation policies, connection pool settings, and logging levels. **Bootstrapping Hibernate ORM** is therefore not just declaring a JDBC URL: you must determine **who creates the `EntityManagerFactory`/`SessionFactory`, where configuration is read from, which value takes final effect, and who manages resources**.

In this model:

- **Jakarta Persistence (JPA)** defines standard APIs such as `EntityManagerFactory`, `EntityManager`, and the `META-INF/persistence.xml` format.
- **Hibernate ORM** is a Jakarta Persistence provider, and also has its own APIs and configuration options, typically prefixed with `hibernate.`.
- **Spring Boot or Jakarta EE** can manage initialization, `DataSource`, transactions, and resource lifecycles instead of self-bootstrapping Java SE code.

High-level configuration flow:

```text
      Configuration files        Environment variables / secrets
    (XML, properties, YAML)           / deployment parameters
               \                             /
                \                           /
                 v                         v
                Bootstrap layer / framework
                             |
                             v
                  Hibernate / JPA provider
                             |
                    EntityManagerFactory
                     or SessionFactory
                             |
                         DataSource
                             |
                      JDBC / Database
```

**Lesson objectives:** read common configuration styles; choose an initialization approach suitable for Java SE, Spring Boot, or Jakarta EE; separate configurations by environment; understand property overriding and secret management; and diagnose configuration errors before diving into ORM logic.

## 2. Three Common Initialization Models

| Model | Initialization Entry Point | Typical Configuration Sources | Who Manages Resources? |
|---|---|---|---|
| Java SE via Jakarta Persistence | `Persistence.createEntityManagerFactory(...)` | `META-INF/persistence.xml`, `Map` of properties passed at bootstrap | Application closes `EntityManager` and `EntityManagerFactory` |
| Java SE via Hibernate native API | `Configuration` or Hibernate bootstrapping API creating `SessionFactory` | `hibernate.cfg.xml`, `hibernate.properties`, `Properties`, `Map`/builder | Application closes `Session` and `SessionFactory` |
| Spring Boot / Jakarta EE | Framework/container initializes provider | `application.properties`/`.yml`, deployment config, container-managed `DataSource` | Framework manages factory, transactions, pool, and shutdown |

These are **different ways of configuring the same ORM**, not three different databases or three different ORM systems. In a normal Spring Boot application, you should not create an extra `SessionFactory` via `new Configuration().buildSessionFactory()`: doing so can spin up extra connection pools, persistence contexts, and transaction policies outside framework control.

### Two Concepts to Distinguish

A **persistence unit** is the JPA unit of configuration: name, provider, entities, data source, and related properties. An **`EntityManagerFactory`** is built from a persistence unit configuration and is used to create `EntityManager` instances.

In the Hibernate native API, **`SessionFactory`** is the corresponding factory and holds mapping metadata and resources needed to create `Session` instances. A factory is typically long-lived, whereas `EntityManager`/`Session` is short-lived and bound to a transaction or unit of work. Do not share `EntityManager` or `Session` as a singleton concurrently across multiple threads.

## 3. Identifying the Exact Property Names

Multiple configuration layers have similar-looking keys that cannot be swapped arbitrarily:

| Purpose | Jakarta Persistence Property | Hibernate Native Property | Spring Boot Property |
|---|---|---|---|
| JDBC URL | `jakarta.persistence.jdbc.url` | `hibernate.connection.url` | `spring.datasource.url` |
| JDBC driver | `jakarta.persistence.jdbc.driver` | `hibernate.connection.driver_class` | `spring.datasource.driver-class-name` |
| DB username | `jakarta.persistence.jdbc.user` | `hibernate.connection.username` | `spring.datasource.username` |
| DB password | `jakarta.persistence.jdbc.password` | `hibernate.connection.password` | `spring.datasource.password` |
| JPA schema create/drop action | `jakarta.persistence.schema-generation.database.action` | No exact one-to-one native pair | Can pass JPA properties via `spring.jpa.properties.*` |
| Hibernate-style schema management | No standard `validate` equivalent | `hibernate.hbm2ddl.auto` | `spring.jpa.hibernate.ddl-auto` |
| Print SQL to console | No common standard JPA property for this | `hibernate.show_sql` | `spring.jpa.show-sql` or `spring.jpa.properties.hibernate.show_sql` |
| Format printed SQL | None | `hibernate.format_sql` | `spring.jpa.properties.hibernate.format_sql` |
| JDBC batch size | None | `hibernate.jdbc.batch_size` | `spring.jpa.properties.hibernate.jdbc.batch_size` |

**How to read this table:** `spring.datasource.url` is used by Spring Boot to configure a `DataSource`, which is then passed to JPA/Hibernate. It is not a Hibernate native key. Similarly, `spring.jpa.hibernate.ddl-auto` is a Spring Boot configuration convenience, not a standard Jakarta Persistence property.

In older ecosystems, you may encounter `javax.persistence.jdbc.url`, `javax.persistence.EntityManager`, and Hibernate 5. The examples in this lesson use the **Jakarta** generation with `jakarta.persistence.*`. When upgrading, keep Hibernate, Jakarta Persistence, the framework, and the JDBC driver aligned; do not mix library generations arbitrarily.

## 4. Configuring JPA via `META-INF/persistence.xml`

For Java SE using the Jakarta Persistence API, a typical layout is:

```text
project/
└── src/
    └── main/
        ├── java/
        │   └── demo/
        │       ├── Product.java
        │       └── Main.java
        └── resources/
            └── META-INF/
                └── persistence.xml
```

`persistence.xml` resides on the **runtime classpath** under `META-INF`, not just anywhere in the project root directory. A minimal example using an in-memory H2 database for learning and testing:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="inventory-pu" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.Product</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:inventory;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>

            <!-- For lesson use only: create then drop test schema. -->
            <property name="hibernate.hbm2ddl.auto" value="create-drop"/>
            <property name="hibernate.show_sql" value="true"/>
            <property name="hibernate.format_sql" value="true"/>
        </properties>
    </persistence-unit>
</persistence>
```

Explanation:

- `inventory-pu` is the **persistence unit name** the application will request at initialization.
- `<provider>` selects Hibernate as the implementation; depending on the environment, the provider may also be auto-detected from dependencies.
- `<class>` lists the entity participating in the persistence unit; entity scanning also depends on the packaging environment and provider.
- `RESOURCE_LOCAL` means transactions are managed directly by the application in the Java SE example. In JTA environments, declaration and transaction management differ.
- `jakarta.persistence.jdbc.*` properties come from the specification; `hibernate.hbm2ddl.auto`, `hibernate.show_sql`, and `hibernate.format_sql` are Hibernate-specific properties.
- `create-drop` is included strictly to create disposable test data; never apply it to databases that store persistent data.

The XML version (`3.1` in the example) should match the selected Jakarta Persistence library family. For projects using another version, consult the specification documentation to select the matching schema.

### 4.1. A Small Entity for the Examples

```java
package demo;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import java.math.BigDecimal;

@Entity
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String sku;
    private BigDecimal price;

    protected Product() {} // Constructor for JPA

    public Product(String sku, BigDecimal price) {
        this.sku = sku;
        this.price = price;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public BigDecimal getPrice() { return price; }
}
```

Running the example requires Hibernate ORM, the matching Jakarta Persistence API, and the H2 JDBC driver on the runtime classpath. Real projects can use Maven or Gradle to manage these dependencies. If using Spring Boot, follow the compatible BOM/dependency management maintained by Spring Boot and avoid mixing multiple Hibernate versions.

### 4.2. Initialization and Resource Cleanup

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import java.math.BigDecimal;

public class Main {
    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("inventory-pu");

        try {
            EntityManager em = emf.createEntityManager();
            try {
                em.getTransaction().begin();
                em.persist(new Product("P-001", new BigDecimal("49.90")));
                em.getTransaction().commit();
            } catch (RuntimeException ex) {
                if (em.getTransaction().isActive()) {
                    em.getTransaction().rollback();
                }
                throw ex;
            } finally {
                em.close();
            }
        } finally {
            emf.close();
        }
    }
}
```

`Persistence.createEntityManagerFactory("inventory-pu")` looks up the persistence unit name in configuration. If the file is missing from the classpath, the name does not match, or no compatible provider exists, bootstrap can fail **before the program executes any business query**.

`EntityManagerFactory` should be reused for the lifetime of the running application; creating a new factory per query is expensive. `EntityManager` should be short-lived and must be closed. When a transaction fails, roll back before closing. Do not arbitrarily reuse an `EntityManager` left in an error state.

## 5. Overriding JPA Configuration with Java Properties

XML files work well for defining persistence unit structure. However, database addresses and deployment secrets should generally not be written directly into files committed to a repository. The standard API allows passing a property map when creating the factory:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import java.util.HashMap;
import java.util.Map;

Map<String, Object> overrides = new HashMap<>();
overrides.put("jakarta.persistence.jdbc.driver", "org.postgresql.Driver");
overrides.put("jakarta.persistence.jdbc.url", requiredEnv("DB_URL"));
overrides.put("jakarta.persistence.jdbc.user", requiredEnv("DB_USER"));
overrides.put("jakarta.persistence.jdbc.password", requiredEnv("DB_PASSWORD"));
overrides.put("hibernate.hbm2ddl.auto", "validate");
overrides.put("hibernate.show_sql", "false");

EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("inventory-pu", overrides);
try {
    // Create EntityManager and perform work here.
} finally {
    emf.close();
}

// Helper placed inside the class containing main or a configuration class.
private static String requiredEnv(String name) {
    String value = System.getenv(name);
    if (value == null || value.isBlank()) {
        throw new IllegalStateException("Missing environment variable: " + name);
    }
    return value;
}
```

The snippet illustrates pieces within a proper Java class; the `requiredEnv` method cannot sit loosely outside a class. When deployed alongside the `persistence.xml` from the previous section, the map passed to the factory **overrides properties with matching keys** in the persistence unit. Precedence and key handling per provider should be checked if the same setting also appears in framework-specific sources.

This example requires a compatible PostgreSQL JDBC driver in dependencies. Do not call `System.out.println(overrides)` because the map contains a password. `DB_URL`, `DB_USER`, and `DB_PASSWORD` here are **application-chosen variable names**, not names automatically read by the JPA standard.

> **Common pitfall:** putting `${DB_PASSWORD}` inside `persistence.xml` does not mean a plain Java SE JPA application will automatically substitute an environment variable. Placeholder interpolation depends on the tool or framework reading the file. The transparent way in Java SE is to read environment variables and pass a property map or provide a configured `DataSource`.

## 6. Native Hibernate Configuration with `hibernate.cfg.xml`

When using Hibernate directly through `SessionFactory`, you can place `hibernate.cfg.xml` in `src/main/resources`:

```text
src/main/resources/
└── hibernate.cfg.xml
```

Example for a learning environment:

```xml
<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE hibernate-configuration PUBLIC
        "-//Hibernate/Hibernate Configuration DTD 3.0//EN"
        "https://hibernate.org/dtd/hibernate-configuration-3.0.dtd">
<hibernate-configuration>
    <session-factory>
        <property name="hibernate.connection.driver_class">org.h2.Driver</property>
        <property name="hibernate.connection.url">
            jdbc:h2:mem:inventory;DB_CLOSE_DELAY=-1
        </property>
        <property name="hibernate.connection.username">sa</property>

        <property name="hibernate.hbm2ddl.auto">create-drop</property>
        <property name="hibernate.show_sql">true</property>
        <property name="hibernate.format_sql">true</property>

        <mapping class="demo.Product"/>
    </session-factory>
</hibernate-configuration>
```

And native bootstrap:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.cfg.Configuration;

try (SessionFactory factory = new Configuration()
        .configure("hibernate.cfg.xml")
        .buildSessionFactory()) {
    try (Session session = factory.openSession()) {
        // Work with entities and transactions here.
    }
}
```

`Configuration.configure()`, mapping declarations, and `buildSessionFactory()` belong to Hibernate. They are not guaranteed by Jakarta Persistence for other providers. Switching providers requires changing this bootstrap mechanism.

The XML file can be helpful when an application wants mappings and Hibernate parameters listed in one place, but it is optional if Java code, JPA, or a framework already manages configuration. Maintain **one unified bootstrap path** to avoid unintentionally creating multiple factories.

## 7. Configuring Hibernate with `Properties` and Java Code

When configuration comes from a secret management system, environment variables, or a `DataSource` object, Java code can build properties at startup:

```java
import java.util.Properties;
import org.hibernate.SessionFactory;
import org.hibernate.cfg.Configuration;

Properties props = new Properties();
props.setProperty("hibernate.connection.driver_class", "org.h2.Driver");
props.setProperty("hibernate.connection.url",
                  "jdbc:h2:mem:inventory;DB_CLOSE_DELAY=-1");
props.setProperty("hibernate.connection.username", "sa");
props.setProperty("hibernate.hbm2ddl.auto", "create-drop");
props.setProperty("hibernate.show_sql", "false");

try (SessionFactory factory = new Configuration()
        .addAnnotatedClass(Product.class)
        .addProperties(props)
        .buildSessionFactory()) {
    // Use the factory to open Sessions as needed.
}
```

In this example, entity metadata is registered via `addAnnotatedClass()` rather than `<mapping>` in a file. You can also combine a configuration file with runtime property adjustments, but be clear about the order of `configure()`, `addProperties()`, `setProperty()`, or corresponding builder calls: values supplied later can overwrite values loaded earlier.

Hibernate also supports reading `hibernate.properties` on the classpath in certain bootstrap paths. That file uses Java properties syntax:

```properties
# hibernate.properties - contains only non-sensitive values in this example
hibernate.show_sql=false
hibernate.format_sql=true
hibernate.jdbc.batch_size=25
```

**Do not assume all bootstrap paths read `hibernate.properties` the same way.** When using `Persistence.createEntityManagerFactory`, Spring Boot, or a container, prefer the configuration mechanism documented by that environment and verify which values actually take effect. Modern Hibernate bootstrap APIs also use `StandardServiceRegistryBuilder` and `MetadataSources` to declare settings and metadata explicitly, suitable for applications needing fine-grained control.

### When to Choose XML vs. Java Code?

| Configuration Style | Strengths | Concerns to Manage |
|---|---|---|
| `persistence.xml` | JPA standard, clear persistence unit and provider | Classpath location; vendor-specific properties still depend on Hibernate |
| `hibernate.cfg.xml` | Centralizes Hibernate mappings and parameters | Tied to native API, does not solve deployment secret handling by itself |
| `hibernate.properties` | Concise, easy to declare simple parameters | Loading behavior and precedence depend on bootstrap path |
| Java `Properties`/`Map` | Easy to assemble runtime values and secret manager inputs | Avoid hard-coding secrets and scattered bootstrap calls |
| Spring Boot config | Integrates with profiles, DataSource, pools, transactions, and lifecycle | Must understand auto-configuration, property binding, and precedence |

## 8. Configuring with Spring Boot

In a Spring Boot application using Spring Data JPA, Spring Boot normally initializes `DataSource`, `EntityManagerFactory`, and the transaction manager from application configuration. Hibernate is selected as the JPA provider via dependencies. Example `src/main/resources/application.properties`:

```properties
# Database connection supplied from deployment environment
spring.datasource.url=${DB_URL}
spring.datasource.username=${DB_USER}
spring.datasource.password=${DB_PASSWORD}

# JPA/Hibernate layer
spring.jpa.hibernate.ddl-auto=validate
spring.jpa.show-sql=false
spring.jpa.open-in-view=false

# Pass provider-specific settings directly to Hibernate
spring.jpa.properties.hibernate.format_sql=false
spring.jpa.properties.hibernate.jdbc.batch_size=30
spring.jpa.properties.hibernate.default_batch_fetch_size=20
```

Meaning:

- `spring.datasource.*` defines how Spring Boot creates or configures a `DataSource`; in projects with a connection pool (typically HikariCP), the pool manages opening and reusing connections.
- `spring.jpa.hibernate.ddl-auto=validate` asks Hibernate to verify mappings against the existing schema; it is not a migration tool.
- `spring.jpa.open-in-view=false` disables keeping the persistence context open throughout HTTP response rendering under the Open Session in View pattern. When disabled, you must deliberately design fetching and DTOs within proper transaction boundaries.
- `spring.jpa.properties.*` passes remaining properties through to the provider. For Hibernate, the key suffix after the prefix must match the exact Hibernate property key.

Here, `${DB_URL}`, `${DB_USER}`, and `${DB_PASSWORD}` are resolved by the **Spring Environment**. They are not built-in interpolation features of plain Jakarta Persistence XML. With the configuration above, you do not need to add `persistence.xml` unless there is a special JPA requirement Spring Boot does not cover.

### 8.1. Equivalent YAML Example

`src/main/resources/application.yml`:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}

  jpa:
    open-in-view: false
    show-sql: false
    hibernate:
      ddl-auto: validate
```

YAML is convenient for deeply nested structures and grouping related settings. For Hibernate keys containing dots or underscores such as `hibernate.jdbc.batch_size`, verify how Spring Boot binds `Map` properties in the version you use. A `.properties` file with explicit full keys is often easier to cross-reference against Hibernate documentation when configuring many vendor-specific settings.

### 8.2. Dependencies and Auto-Configuration

A Spring Boot application using JPA typically needs the appropriate starter (e.g., `spring-boot-starter-data-jpa`), a database driver, and `DataSource` configuration. If the starter/framework already manages the Hibernate version, forcing another Hibernate version can cause compatibility errors with Jakarta Persistence, transactions, queries, or bytecode enhancement.

In business code, use `@Transactional` and repositories/`EntityManager` injected by Spring; do not call `entityManager.getTransaction().begin()` manually or create a new factory just to participate in a Spring-managed transaction.

## 9. Separating Dev, Test, Staging, and Production Configurations

No single connection and schema configuration fits every environment. Useful conventions:

| Aspect | Development | Automated Test | Staging | Production |
|---|---|---|---|---|
| DB source | Local DB / container | Isolated, easily reset DB | Dedicated DB close to production | Managed, backed-up, monitored DB |
| Schema | `create-drop` possible for short-lived scratch DB | Recreated or migrated on test DB | Migrations + `validate` | Controlled migrations + `validate`/`none` |
| Secrets | Local dev values, never committed | Test credentials only in test environment | Secret manager/deployment | Secret manager/deployment, least privilege |
| SQL logging | Enabled for targeted debugging | Enough detail when tests fail | Per diagnostic need | Minimal, avoid sensitive bind values |
| Pool | Small, suited for local concurrency | Isolated per test context | Similar to production usage | Monitored connection count and DB limits |

### 9.1. Spring Profiles

Spring Boot supports separating configurations by profile. Example:

```text
src/main/resources/
├── application.properties
├── application-dev.properties
├── application-test.properties
└── application-prod.properties
```

`application.properties` holds shared settings, such as:

```properties
spring.jpa.open-in-view=false
spring.jpa.show-sql=false
```

`application-dev.properties` uses a local DB **for development only**:

```properties
spring.datasource.url=jdbc:h2:mem:localdb;DB_CLOSE_DELAY=-1
spring.datasource.username=sa
spring.jpa.hibernate.ddl-auto=create-drop
```

`application-prod.properties` receives connection details from deployment:

```properties
spring.datasource.url=${DB_URL}
spring.datasource.username=${DB_USER}
spring.datasource.password=${DB_PASSWORD}
spring.jpa.hibernate.ddl-auto=validate
spring.jpa.show-sql=false
```

A profile can be activated via the `SPRING_PROFILES_ACTIVE=prod` environment variable or the `--spring.profiles.active=prod` startup argument. Note that Spring Boot property precedence depends on its configuration hierarchy (files, profiles, environment variables, command-line arguments, etc.); check the rules for your actual Boot version, especially when importing multiple files.

**Do not confuse profiles with a security boundary.** Profiles only select configuration; database permissions, network policies, secret managers, and deployment pipelines must still protect production. A `prod` profile provides no safety if the URL points to the wrong database or the DB account has overly broad privileges.

### 9.2. Without Spring Boot

Plain Java SE can still separate configurations by:

1. Keeping shared entity and provider definitions in `persistence.xml` or native Hibernate configuration.
2. Providing endpoints and credentials via environment variables, secret managers, or mounted deployment files.
3. Reading those values at bootstrap, validating required ones, and passing a `Map`/`Properties` or configuring a `DataSource`.
4. Allowing only permitted schema actions for the active environment.

If environment-specific filenames (e.g., `db-dev.properties`) are needed, the application must implement file loading and explicit precedence rules; **do not assume Hibernate automatically discovers** arbitrary custom filenames.

## 10. Environment Variables, External Configuration, and Secret Management

A good deployment setup lets the same build run across multiple environments without modifying the artifact. Example environment variables:

```text
DB_URL=jdbc:postgresql://db.example.internal:5432/inventory
DB_USER=inventory_app
DB_PASSWORD=<supplied-by-deployment-secret-manager>
```

These values are **illustrative placeholders**, not usable credentials. `DB_URL` must point to the exact server/database intended for the deployment. Secrets can be supplied via environment variables, mounted secret files, or a secret manager retrieval mechanism, depending on the deployment platform and organizational policy.

With Docker/Compose/Kubernetes or CI/CD pipelines, the desired flow is typically:

```text
Build application once
        |
        v
Artifact (jar/image) with shared configuration
        |
        +-- Dev deployment  --> Dev DB  + dev secrets
        |
        +-- Test deployment --> Test DB + test secrets
        |
        +-- Prod deployment --> Prod DB + prod secrets
```

### 10.1. Rules for Sensitive Data

- Never commit database passwords, tokens, or URLs containing embedded passwords to `application.properties`, `persistence.xml`, `hibernate.cfg.xml`, scripts, or log screenshots.
- Provision a dedicated database account for the application with appropriate permissions; migration accounts may require different privileges than request-handling accounts.
- Never log entire property maps, sensitive connection strings, environment dumps, or bind parameters containing personal data.
- Plan secret rotation and how the application acquires new secrets; many connection pools retain existing connections, so consider how credential updates take effect.
- Do not treat masking passwords in a UI as sufficient protection: control storage, transmission, read permissions, and deployment logs.

### 10.2. How Do Plain Java and Spring Boot Environment Variables Differ?

In plain Java, `System.getenv("DB_URL")` returns a string or `null`; there is no automatic mapping from arbitrary environment variable names to Hibernate properties. In Spring Boot, `SPRING_DATASOURCE_URL` can be bound via Spring's externalized configuration mechanism, while `${DB_URL}` is a placeholder referencing a deployment-supplied variable. Both approaches are valid, but pick a consistent convention and avoid defining two variables for the same purpose with different values.

## 11. `DataSource`, JDBC Pools, and Connection Ownership

A long-running application should not open a new `DriverManager.getConnection()` for every ORM operation and skip pool management. Hibernate can accept direct connection properties in demos, but production applications should prefer a **managed connection-pooled `DataSource`**.

```text
    Business service
          |
    @Transactional
          |
 EntityManager / Session
          |
      Hibernate
          |
     DataSource
          |
      JDBC Pool
      /  |  \
    Conn Conn Conn
          |
        Database
```

In Spring Boot, `spring.datasource.*` and `spring.datasource.hikari.*` (when using HikariCP) are common places to control connectivity and pooling:

```properties
# Illustrative values only; tune according to DB capacity and actual load
spring.datasource.hikari.maximum-pool-size=10
spring.datasource.hikari.minimum-idle=2
spring.datasource.hikari.connection-timeout=30000
```

HikariCP's `connection-timeout` unit is **milliseconds**. An oversized pool can saturate the database; an undersized pool can cause requests to wait for connections. There is no single optimal number for every system. Observe concurrent transactions, connection hold times, database thresholds, and traffic characteristics.

When a container provides a `DataSource` via JNDI or injects it into the framework, **do not simultaneously force Hibernate to open another connection source** using `hibernate.connection.url` without deliberate intent. Doing so can cause Hibernate to hit the wrong database, allocate duplicate resources, or bypass managed transaction participation.

## 12. Transactions: `RESOURCE_LOCAL`, JTA, and Framework-Managed

Transaction setup is directly tied to the deployment model, not just choosing a property name.

### 12.1. Java SE Using Resource-Local

```xml
<persistence-unit name="inventory-pu" transaction-type="RESOURCE_LOCAL">
    ...
</persistence-unit>
```

The application uses `EntityTransaction`:

```java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();
    // persist / update / remove / queries requiring consistency
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) em.getTransaction().rollback();
    throw ex;
} finally {
    em.close();
}
```

### 12.2. Container Using JTA

A Jakarta EE application can use a JTA persistence unit and a container-registered `DataSource`:

```xml
<persistence-unit name="orders-pu" transaction-type="JTA">
    <jta-data-source>java:comp/DefaultDataSource</jta-data-source>
</persistence-unit>
```

The JNDI address above is illustrative: actual datasources depend on the server, permissions, and deployment configuration. With container-managed transactions, the application uses appropriate container/JTA mechanisms instead of calling `getTransaction().begin()` on a container-managed `EntityManager`.

### 12.3. Spring Using Transaction Manager

Spring Boot typically provides transaction management through `@Transactional`:

```java
@Service
public class ProductService {
    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void register(Product product) {
        products.save(product);
    }
}
```

Here `ProductRepository` is an application repository, such as a properly declared Spring Data JPA repository. Transactions are handled by Spring via proxies/transaction managers; exact behavior depends on call patterns (such as self-invocation), rollback configuration, and database access outside transactions. Do not create manual JPA transactions inside a flow already managed by the framework.

## 13. Schema Creation, Update, and Validation Modes

One of the configuration groups with the greatest impact on data is schema management.

### 13.1. Hibernate `hibernate.hbm2ddl.auto` Property

| Value | General Behavior | Typical Suitable Environment |
|---|---|---|
| `none` | Does not instruct Hibernate to manipulate the schema | When schema is managed externally |
| `validate` | Partially checks compatibility between mappings and schema, failing on detected mismatches | Staging/production paired with migrations |
| `update` | Attempts to alter the schema to match mappings | Demos or controlled scenarios; not a safe migration tool |
| `create` | Creates schema from mappings, potentially dropping/recreating existing objects | Disposable test DBs |
| `create-drop` | Creates schema at startup and attempts to drop it when the factory closes | Tests or demos needing temporary DBs |

Do not put `create`, `create-drop`, or `update` into production configuration just to "avoid writing migrations". `update` cannot substitute for controlled column renames, data transformations, custom indexes, rollbacks, ordered migrations, or audited changes. `validate` helps catch some mismatches, **not every index, constraint, or business invariant**.

### 13.2. Standard Jakarta Persistence Property

Jakarta Persistence includes a schema-generation property group, such as:

```properties
jakarta.persistence.schema-generation.database.action=none
```

Common standard values are `none`, `create`, `drop`, and `drop-and-create`. They **do not map one-to-one** with all Hibernate-specific values: for instance, `validate` is a `hibernate.hbm2ddl.auto` mode, not a standard value of `jakarta.persistence.schema-generation.database.action`.

Do not configure both mechanisms with conflicting intentions—for example, requesting `create-drop` in one place and `validate` in another. When that happens, determine which effective configuration the provider applies and fix the conflicting source rather than relying on assumed precedence.

### 13.3. Independently Managed Migrations

Common production workflow:

```text
Modify entity/mapping
         |
         v
Write and review SQL migration / migration tool scripts
         |
         v
Execute controlled migration deployment
         |
         v
Start Hibernate application with validate or none
         |
         v
Monitor queries, data errors, and application health
```

Flyway or Liquibase are commonly used migration tools; tool selection and deployment workflow depend on the system. Hibernate's generated DDL can serve as a reference during initial design, but production schemas must be controlled as part of database change management.

## 14. Dialect, SQL Logging, and Performance Properties

### 14.1. Hibernate Dialect

Hibernate uses a dialect to generate SQL tailored to a DBMS, such as pagination syntax or data type names. In many modern Hibernate setups, the provider can auto-detect the dialect from JDBC metadata when a valid connection is available, so **you do not always need to set `hibernate.dialect`**.

If explicit specification is needed, use the dialect class matching **the Hibernate version and database in use**. Do not copy dialect class names from very old articles without checking the current library. Dialect configuration also cannot fix a wrong URL, bad credentials, or an unreachable DB server.

### 14.2. Logging SQL at an Appropriate Level

Hibernate provides:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
```

`show_sql` is mainly for simple observation during learning; operational applications should use a structured logger with appropriate log levels. In Hibernate 6 and later, common loggers include:

```text
org.hibernate.SQL           DEBUG  # generated SQL statements
org.hibernate.orm.jdbc.bind TRACE  # bind parameter values; enable only with strict control
```

The `TRACE` level for bind parameters can log sensitive values such as emails, identifiers, and business data, so avoid enabling it in production unless scope, duration, and log access are tightly controlled. Log-level configuration syntax depends on the framework/logging backend (Spring Boot typically uses `logging.level...`).

### 14.3. Selected Performance Options

| Hibernate Property | Role | Caveats |
|---|---|---|
| `hibernate.jdbc.batch_size` | Groups eligible JDBC operations into batches | Some ID generation strategies like `IDENTITY` limit insert batching |
| `hibernate.order_inserts` | Orders insert operations to assist batching | Adds ordering overhead; enable only with clear benefit |
| `hibernate.order_updates` | Orders update operations to assist batching | Measure effectiveness and verify transaction behavior |
| `hibernate.default_batch_fetch_size` | Hints batch size for loading related lazy associations | Helps reduce some N+1 cases, does not replace proper query design |
| `hibernate.generate_statistics` | Collects internal Hibernate statistics | Useful for diagnostics, may introduce overhead |

Do not turn on every performance flag simultaneously expecting the application to become faster. Row counts, primary keys, associations, query plans, DB characteristics, and transaction patterns determine actual effectiveness.

## 15. Configuration Precedence and Resolving Conflicts

Different configuration sources can define the same property:

```text
persistence.xml:                hibernate.show_sql=true
Java bootstrap overrides:       hibernate.show_sql=false
Spring application.properties:  spring.jpa.show-sql=false
Deployment environment:         DB_URL=...
```

There is no single **universal precedence order** across every combination of Java SE JPA, native Hibernate, Spring Boot, and Jakarta EE. Practical rules:

1. **Choose a single configuration owner:** in Spring Boot, let the Spring Environment and auto-configuration manage Spring-owned values; in plain Java SE, clearly define the file and bootstrap override map.
2. **Separate property groups:** standard JPA, Hibernate vendor-specific, DataSource/pool, and deployment secrets. Avoid repeating DB URLs across unnecessary layers.
3. **Designate one place for sensitive or high-impact settings:** DB URL, schema action, transaction mode, SQL bind logging, and pool size.
4. **Verify at initialization:** configuration should reflect the intended persistence unit, provider, datasource, and schema mode. When inspecting startup, log the environment name and non-sensitive settings; never dump passwords or the entire property map.
5. **Prefer explicit configuration when conflicts arise:** remove duplicate declarations rather than relying on complex override ordering that is hard to maintain.

Specifically, with `Persistence.createEntityManagerFactory(name, properties)`, the map passed at bootstrap normally overrides matching keys declared in `persistence.xml`. With Hibernate `Configuration`, the order of `configure()`, `addProperties()`, or `setProperty()` affects the outcome. With Spring Boot, `PropertySource`, profiles, and deployment config sources follow Boot's precedence rules for that specific Boot version.

### Example Hard-to-Spot Bug: Two Different DB Sources

Suppose `hibernate.cfg.xml` points to local H2, while Spring `application-prod.properties` points to production PostgreSQL. If a class executes `new Configuration().configure().buildSessionFactory()` inside the Spring application, that class may connect to H2 while Spring repositories use PostgreSQL. Data operations appear "lost" or inconsistent. The proper fix is to unify the bootstrap path and `DataSource` according to the chosen architecture.

## 16. Common Startup Configuration Errors

| Symptom | Likely Cause | What to Check |
|---|---|---|
| `No Persistence provider for EntityManager named ...` | `persistence.xml` missing from classpath, wrong unit name, missing compatible provider | Check `META-INF/persistence.xml`, unit name, dependencies, and `jakarta`/`javax` family |
| Cannot load `org.h2.Driver` or `org.postgresql.Driver` | Missing JDBC driver at runtime | Check runtime dependencies and classpath |
| `Unable to determine Dialect without JDBC metadata` or metadata error | JDBC not configured/connected, wrong URL or datasource | Verify URL, driver, DB status; set dialect explicitly only when warranted |
| `Connection refused`, timeout, authentication failed | DB unavailable, wrong network/DNS/port, wrong password, missing permissions | Test connectivity from the exact deployment environment and check DB account privileges |
| Schema validation failure | Entity and actual table/column/type do not match | Check migrations, naming strategy, schema/catalog, and dialect |
| Hibernate creates/drops tables unexpectedly | `hbm2ddl.auto=create` or `create-drop` applied to a persistent DB | Inspect effective config, prevent dangerous schema actions in production |
| `No CurrentSessionContext configured` | Calling `getCurrentSession()` without matching context/transaction configuration | Use sessions/transactions according to the chosen framework or native bootstrap mechanism |
| Multiple connections/pools appear | Initializing multiple factories, setting separate connection properties alongside a `DataSource` | Identify the owner of the factory and pool; create only genuinely needed resources |
| SQL does not appear where expected | SQL logging configured at the wrong layer or wrong log level | Check `show_sql`, logging backend, logger category, and active profile |

When debugging startup errors, inspect in order: **loaded configuration → persistence unit/provider name → JDBC driver → URL, permissions, and DB connectivity → transaction/data source → schema and dialect**. This sequence isolates configuration faults before changing entities or business queries.

## 17. Practice Exercise: Running the Same Model in Two Environments

### Context

The application uses the `Product` entity with Hibernate as the JPA provider. The goal is to run the same business code locally for testing, then deploy against PostgreSQL without placing passwords in source code.

### Phase A: Local Development

1. Create `Product` and `META-INF/persistence.xml` as in Section 4.
2. Use in-memory H2, `RESOURCE_LOCAL`, and `hibernate.hbm2ddl.auto=create-drop` on the test DB.
3. Initialize `EntityManagerFactory("inventory-pu")`, open a transaction, `persist()` a product, commit, and query it back.
4. Close `EntityManager` and `EntityManagerFactory` according to their lifecycles.

At this stage, the goal is to observe entity persistence and avoid confusing configuration errors with CRUD errors. Do not use a database containing important data for experiments with `create-drop`.

### Phase B: Environment with PostgreSQL

1. Provision PostgreSQL access and a compatible JDBC driver for the application.
2. Provide `DB_URL`, `DB_USER`, and `DB_PASSWORD` from the deployment mechanism.
3. Build a `Map<String,Object>` and pass it via `createEntityManagerFactory("inventory-pu", overrides)` as in Section 5.
4. Override the schema mode to `validate`; prepare the schema with migrations before starting the application.
5. Verify connectivity, transactions, table/column structure, migration order, and keep only necessary logging enabled.

If switching to Spring Boot, use `spring.datasource.*`, `spring.jpa.hibernate.ddl-auto`, profiles, and `@Transactional` instead of manual factory bootstrapping. The end result must guarantee that **business logic does not need to change simply because environments have different URLs and secrets**.

### Self-Check Questions

1. Why can `hibernate.hbm2ddl.auto=validate` not replace Flyway/Liquibase?
2. Does a string `${DB_PASSWORD}` inside `persistence.xml` in plain Java SE automatically read an environment variable? If not, how should the value be passed?
3. Why is `spring.datasource.url` not equivalent to `hibernate.connection.url`, even though both relate to JDBC?
4. Once Spring has created an `EntityManagerFactory`, what can happen if other code separately creates a `SessionFactory` from `hibernate.cfg.xml`?
5. If an application works on H2 but fails on PostgreSQL, which differences in drivers, dialects, schemas, constraints, and data types should be checked?

## 18. Summary and Reference Documentation

Hibernate allows configuration through Java properties, XML/properties files, and deployment environment sources. The key decision is **choosing one consistent bootstrap mechanism**: JPA with `persistence.xml` and `EntityManagerFactory`; native Hibernate with `Configuration`/`SessionFactory`; or a framework managing `DataSource`, transactions, and the factory.

Key settings generally fall into four groups: **connectivity**, **lifecycle/transactions**, **schema management**, and **logging/performance**. Keep URLs and secrets outside source code, separate configurations per environment, be cautious with `create`/`create-drop`/`update`, and verify effective property sources before diagnosing entity bugs.

Official references to consult for your exact version:

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — standard API and `persistence.xml`.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/) — bootstrapping, settings, schema generation, logging, and native APIs.
- [Hibernate ORM Configuration properties](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/cfg/AvailableSettings.html) — catalog of Hibernate settings and exact key names.
- [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — placeholders, profiles, property sources, and precedence.
- [Spring Boot Data Access](https://docs.spring.io/spring-boot/reference/data/sql.html) — `DataSource`, SQL, and JPA/Hibernate configuration.

> **Version note:** these examples belong to the Jakarta Persistence and modern Hibernate ORM family. Property names, driver support, bootstrap methods, native settings handling, and framework defaults can change across Hibernate 5/6/7 and Spring Boot generations. Align dependencies, the `jakarta.persistence.*` namespace, and version-specific reference documentation before applying configurations to a live system.
