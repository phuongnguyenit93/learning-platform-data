# Managing Multiple Persistence Units in the Same Application

> **Topic:** Data Persistence – Relational Access, ORM, JPA  
> **Knowledge Group:** Persistence Unit

A Java application is not restricted to having a single **persistence unit (PU)**. For example, a sales system might use one database for orders and another database for audit logs; the same application needs to access both, yet with different connection settings, entity sets, transactions, and operational policies. JPA allows declaring multiple persistence units, each having its own **EntityManagerFactory** and managing its own **EntityManager** instances.

This lesson guides you through designing, configuring, initializing, using, and operating multiple persistence units in one application. The material applies to **Jakarta Persistence (JPA)** and uses Java SE and Spring Boot examples. Particularly important points are **selecting the right unit when accessing data**, **ensuring entities belong to the right unit**, and **understanding transaction boundaries between units**.

## 1. What Is a Persistence Unit and Why Are Multiple Units Needed?

A persistence unit is a named collection of persistence configuration, including items such as:

- **Unit name:** logical name for the application to choose the right configuration, e.g., **salesPU**, **auditPU**.
- **Managed classes:** entities and mapped types managed by the provider within the unit.
- **Data source or connection settings:** where the ORM reads and writes data.
- **Transaction type:** resource-local or JTA.
- **Provider and vendor properties:** e.g., Hibernate, SQL logging, batching, caching, schema validation.
- **Mapping metadata:** annotations, XML mappings, and rules for tables, columns, and relationships.

When the application creates an **EntityManagerFactory** from the unit named **salesPU**, that factory is configured from **salesPU**'s metadata. **EntityManager** instances created from that factory manage entities belonging to the unit and work with the corresponding persistence resources.

Example application organization:

~~~text
                       Java Application
                              |
                +-------------+--------------+
                |                            |
            salesPU                       auditPU
                |                            |
     EntityManagerFactory A       EntityManagerFactory B
                |                            |
      EntityManager A1, A2...      EntityManager B1, B2...
                |                            |
         DataSource Sales             DataSource Audit
                |                            |
          sales_database               audit_database
                |                            |
      SalesOrder, OrderItem             AuditEvent
~~~

**Distinguishing the concepts:**

| Concept | Scope and Role |
|---|---|
| **Persistence unit** | Named logical configuration specifying the mapping set and persistence resources |
| **EntityManagerFactory (EMF)** | Factory creating EntityManager instances per unit config; normally created once and reused |
| **EntityManager (EM)** | API for working with entities, queries, and the persistence context; short-lived per unit of work |
| **Persistence context** | Tracks identity and state of currently managed entities |
| **DataSource / Connection pool** | Supplies JDBC connections to the database; not synonymous with persistence context |
| **Transaction** | Atomic boundary of data changes, managed by a resource-local transaction or transaction manager |

One **EMF** can create very many **EM** instances; do not create a new EMF per HTTP request. **EntityManagerFactory** is designed to be shared across threads; **EntityManager is not thread-safe** and should not be shared freely across requests or threads.

### 1.1. Scenarios Requiring Multiple Persistence Units

| Scenario | Reason to Split Units | Considerations |
|---|---|---|
| Orders and audit logs in two databases | Separate data sources, access permissions, and operational lifecycles | No atomic commit across two DBs by default |
| System integrating a new database and a legacy database | Two different schemas, drivers, and mapping styles | Managing migrations, data types, encoding |
| Two data domains using separate ORM providers/settings | Separate entity sets, caching, schemas, or settings | Increases number of EMFs, pools, configurations, and monitoring |
| App simultaneously accessing operational DB and reporting DB | Tune access configs, isolate workloads | Mind replication lag and data consistency |
| Select tenant groups with dedicated databases | Isolate resources and data | Many dynamic tenants usually fit multitenancy mechanisms better than manually declaring hundreds of units |

**Do not create multiple units simply because there are many tables or repositories.** One unit can manage many entities/tables in the same database. If modules share one transaction, one data source, and one ORM configuration, a single persistence unit is usually simpler.

Multiple units also do not necessarily imply multiple physical servers: two units can point to two schemas or the same database. However, when pointing to the same DB, there should be a concrete reason to accept separate persistence contexts, caches, and transaction configurations.

## 2. Boundaries Created by Each Unit

### 2.1. Managed Entities Are Scoped per Unit

Suppose:

- **salesPU** manages **SalesOrder**, **OrderItem**, **Customer**.
- **auditPU** manages **AuditEvent**.

An EntityManager from **salesPU** cannot automatically be used to persist **AuditEvent** simply because the class has **@Entity**. The entity must belong to the managed types declared/discovered by that unit. Otherwise, the provider may throw errors such as **Unknown entity**, **Not a managed type**, or **IllegalArgumentException** depending on the API/provider.

One entity class can be mapped in **multiple units** if configured to do so; even then, do not assume an object managed in unit A is also managed by unit B. Each persistence context still has its own identity map and lifecycle.

### 2.2. Entity Relationships Do Not Cross Two Independent Units

For example, **SalesOrder** belongs to **salesPU**, and **AuditEvent** belongs to **auditPU**. Do not write a direct mapping:

~~~java
// Incorrect idea if AuditEvent is only managed in auditPU.
@OneToMany
private List<AuditEvent> auditEvents;
~~~

JPA associations like **@OneToMany** or **@ManyToOne** must be resolved by the provider within the metadata scope of the unit containing the related entities. To link data across two databases, normally store a **business identifier**:

~~~java
@Entity
@Table(name = "audit_events")
public class AuditEvent {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_reference", nullable = false)
    private String orderReference; // Business ID; not a JPA association to salesPU

    // Other attributes...
}
~~~

The application explicitly queries by identifier and joins data at the service/DTO layer. An ordinary database foreign key cannot serve as a referential constraint across two independent databases in most RDBMSs; validation and compensation must be designed in the business layer.

### 2.3. Transactions Do Not Merge Automatically

Two resource-local EntityManagers belonging to two units have **two separate transactions**. Calling **begin** on both does not produce a distributed transaction.

~~~text
salesPU transaction:  BEGIN ── INSERT order ── COMMIT       ✓
auditPU transaction:  BEGIN ── INSERT audit ── COMMIT       ✗

Possible result: order exists, audit does not exist.
~~~

Even if both units point to the same database, two EntityManagers with two different connections/resource-local transactions do not automatically share one transaction. If atomicity across multiple resources is needed, use an appropriate transaction coordinator such as **JTA + XA** when environment and drivers support it, or design asynchronously with a **transactional outbox** when appropriate.

## 3. Declaring Multiple Units in persistence.xml

In standard JPA, the configuration file is normally placed at:

~~~text
src/main/resources/
└── META-INF/
    └── persistence.xml
~~~

One file can contain multiple **persistence-unit** elements, each with a different **name**. The following example uses **Jakarta Persistence 3.1**, Hibernate provider, and two in-memory H2 databases solely to illustrate independent initialization in Java SE. In a real application, replace URLs, accounts, and credential sources with environment-based configuration.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="https://jakarta.ee/xml/ns/persistence
                 https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">

    <persistence-unit name="salesPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>com.example.sales.SalesOrder</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:salesdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>

            <!-- For temporary example only; recreates schema at startup -->
            <property name="hibernate.hbm2ddl.auto" value="create"/>
            <property name="hibernate.show_sql" value="true"/>
        </properties>
    </persistence-unit>

    <persistence-unit name="auditPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>com.example.audit.AuditEvent</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:auditdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>

            <!-- For temporary example only; recreates schema at startup -->
            <property name="hibernate.hbm2ddl.auto" value="create"/>
            <property name="hibernate.show_sql" value="true"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

### 3.1. Explaining Each Element

| Configuration | Meaning |
|---|---|
| **name="salesPU"** | Logical name used in **Persistence.createEntityManagerFactory("salesPU")** |
| **transaction-type="RESOURCE_LOCAL"** | Each EntityManager controls transactions via **EntityTransaction** |
| **provider** | Explicitly specifies JPA implementation; bootstrap can pick a provider if the environment is configured appropriately |
| **class** | Lists entities belonging to the unit; not table names |
| **exclude-unlisted-classes=true** | Does not automatically include unlisted entity classes via the unit's discovery mechanism |
| **jakarta.persistence.jdbc.*** | Standard JDBC connection properties for Java SE configuration |
| **hibernate.hbm2ddl.auto** | Hibernate-specific property controlling DDL; **create** can drop/recreate tables |

The two units must be declared with different names so they can be selected unambiguously. In the example, **salesdb** and **auditdb** are two separate in-memory H2 databases. They require the **jakarta.persistence-api** dependency, a compatible **Hibernate ORM** implementation, and the **H2** driver on the runtime classpath. Package/class names must match the actual Java code.

**Specifically:** **hibernate.hbm2ddl.auto=create** is convenient for standalone examples, **not for data you need to preserve**. In real projects, manage schemas with migrations (Flyway/Liquibase or an equivalent tool); if using Hibernate to check schemas, **validate** is a common choice and still depends on provider capabilities.

### 3.2. Declaring with Container-Managed DataSources

When deployed in Jakarta EE, the server typically provides JNDI DataSources:

~~~xml
<persistence-unit name="salesPU" transaction-type="JTA">
    <jta-data-source>java:app/jdbc/SalesDS</jta-data-source>
    <class>com.example.sales.SalesOrder</class>
</persistence-unit>

<persistence-unit name="auditPU" transaction-type="JTA">
    <jta-data-source>java:app/jdbc/AuditDS</jta-data-source>
    <class>com.example.audit.AuditEvent</class>
</persistence-unit>
~~~

These are two illustrative **persistence-unit** fragments replacing the Java SE setup above. JNDI names and how DataSources are provided depend on the server. **jta-data-source** integrates with the JTA transaction manager; **non-jta-data-source** is for non-JTA access, common in resource-local or specialized needs. Do not mechanically change **transaction-type** without updating the transaction manager and matching DataSource configuration.

## 4. Complete Java SE Example: Two Databases, Two Units

Goal: save an order into **salesPU**, save a log entry into **auditPU**, and demonstrate two EntityManagers accessing two independent entity sets.

### 4.1. Entity for salesPU

File **com/example/sales/SalesOrder.java**:

~~~java
package com.example.sales;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "sales_orders")
public class SalesOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "reference_code", nullable = false, unique = true)
    private String referenceCode;

    @Column(name = "total_amount", nullable = false, precision = 19, scale = 2)
    private BigDecimal totalAmount;

    protected SalesOrder() {
        // JPA requires a no-arg constructor.
    }

    public SalesOrder(String referenceCode, BigDecimal totalAmount) {
        this.referenceCode = Objects.requireNonNull(referenceCode);
        this.totalAmount = Objects.requireNonNull(totalAmount);
    }

    public Long getId() { return id; }
    public String getReferenceCode() { return referenceCode; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}
~~~

### 4.2. Entity for auditPU

File **com/example/audit/AuditEvent.java**:

~~~java
package com.example.audit;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "audit_events")
public class AuditEvent {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "event_type", nullable = false)
    private String eventType;

    @Column(name = "entity_reference", nullable = false)
    private String entityReference;

    @Column(name = "occurred_at", nullable = false)
    private Instant occurredAt;

    protected AuditEvent() {
    }

    public AuditEvent(String eventType, String entityReference, Instant occurredAt) {
        this.eventType = Objects.requireNonNull(eventType);
        this.entityReference = Objects.requireNonNull(entityReference);
        this.occurredAt = Objects.requireNonNull(occurredAt);
    }

    public Long getId() { return id; }
    public String getEventType() { return eventType; }
    public String getEntityReference() { return entityReference; }
}
~~~

Here **entityReference** is a string used to correlate the audit event with the order, not a **@ManyToOne** to an entity belonging to another unit.

### 4.3. Bootstrapping Two EntityManagerFactories

File **com/example/MultipleUnitDemo.java**:

~~~java
package com.example;

import com.example.audit.AuditEvent;
import com.example.sales.SalesOrder;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public class MultipleUnitDemo {
    public static void main(String[] args) {
        // Two independent bootstraps, each selecting the right persistence-unit name.
        EntityManagerFactory salesEmf =
                Persistence.createEntityManagerFactory("salesPU");
        EntityManagerFactory auditEmf = null;

        try {
            auditEmf = Persistence.createEntityManagerFactory("auditPU");

            writeSalesOrder(salesEmf);
            writeAuditEvent(auditEmf);
            readBack(salesEmf, auditEmf);
        } finally {
            if (auditEmf != null) {
                auditEmf.close();
            }
            salesEmf.close();
        }
    }

    private static void writeSalesOrder(EntityManagerFactory factory) {
        EntityManager em = factory.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();
            em.persist(new SalesOrder(
                    "ORDER-2026-001", new BigDecimal("150000.00")));
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }

    private static void writeAuditEvent(EntityManagerFactory factory) {
        EntityManager em = factory.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();
            em.persist(new AuditEvent(
                    "ORDER_CREATED", "ORDER-2026-001", Instant.now()));
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }

    private static void readBack(
            EntityManagerFactory salesEmf,
            EntityManagerFactory auditEmf
    ) {
        EntityManager salesEm = salesEmf.createEntityManager();
        EntityManager auditEm = auditEmf.createEntityManager();
        try {
            List<SalesOrder> orders = salesEm.createQuery(
                    "select o from SalesOrder o", SalesOrder.class)
                    .getResultList();

            List<AuditEvent> events = auditEm.createQuery(
                    "select a from AuditEvent a", AuditEvent.class)
                    .getResultList();

            System.out.println("salesPU orders: " + orders.size());
            System.out.println("auditPU events: " + events.size());
        } finally {
            auditEm.close();
            salesEm.close();
        }
    }
}
~~~

This illustrative program prints the count of orders and events per unit if classpath/H2/Hibernate configuration and schemas are set up as above. JPA does not mandate that **EntityManagerFactory** implements **try-with-resources**, so the example closes factories explicitly in **finally**.

**Important observation:** **writeSalesOrder** already committed before **writeAuditEvent** started. If creating the audit record fails, the order remains saved. That is a consequence of independent transactions, not a JPA bug.

### 4.4. Common Mistakes When Self-Bootstrapping

- Calling **Persistence.createEntityManagerFactory("salePU")** when the file declares **salesPU**: the unit is not found.
- Placing **persistence.xml** in the wrong location, e.g., **src/main/java/persistence.xml** instead of **META-INF/persistence.xml** on the classpath.
- Having only **jakarta.persistence-api** without a JPA provider or JDBC driver.
- Declaring **javax.persistence** entities while using Jakarta bootstrap or vice versa; API/provider versions must be consistent.
- Declaring an entity class in unit A while creating an EntityManager from unit B to persist it.
- Creating an EMF inside every method/request, inflating metadata/bootstrap cost and exhausting connection pools.
- Sharing one EntityManager across threads or holding a persistence context open too long, increasing memory usage and stale-state risk.

## 5. Java SE: Reasonable Source Organization and Lifecycles

A project structure that separates boundaries:

~~~text
src/main/java/com/example/
├── sales/
│   ├── SalesOrder.java
│   ├── SalesOrderRepository.java
│   └── SalesService.java
├── audit/
│   ├── AuditEvent.java
│   ├── AuditEventRepository.java
│   └── AuditService.java
├── persistence/
│   └── PersistenceFactories.java
└── MultipleUnitDemo.java

src/main/resources/META-INF/persistence.xml
~~~

You can group bootstrapping into one class managing both factories:

~~~java
public final class PersistenceFactories implements AutoCloseable {
    private final EntityManagerFactory sales;
    private final EntityManagerFactory audit;

    public PersistenceFactories() {
        this.sales = Persistence.createEntityManagerFactory("salesPU");
        try {
            this.audit = Persistence.createEntityManagerFactory("auditPU");
        } catch (RuntimeException ex) {
            this.sales.close();
            throw ex;
        }
    }

    public EntityManager openSales() {
        return sales.createEntityManager();
    }

    public EntityManager openAudit() {
        return audit.createEntityManager();
    }

    @Override
    public void close() {
        try {
            audit.close();
        } finally {
            sales.close();
        }
    }
}
~~~

This snippet illustrates lifecycle management; it needs **import jakarta.persistence.EntityManager**, **EntityManagerFactory**, and **Persistence**. Use one **PersistenceFactories** instance for the application lifecycle, create EntityManagers within operation scopes, and close them after completion. When the application shuts down, close each EMF in turn to release resources.

If the application has a dependency injection container like Spring or Jakarta EE, let the container manage factories and transactions rather than managing the entire lifecycle manually.

## 6. Spring Boot with Two Persistence Units

Spring Boot normally auto-configures one **DataSource**, one **EntityManagerFactory**, and one **transaction manager** for single-database scenarios. With multiple data sources, the application must explicitly specify:

1. Which **DataSource** belongs to sales and audit.
2. Which **EntityManagerFactory** contains which entities.
3. Which **JpaTransactionManager** attaches to which factory.
4. Which **repository package** uses which factory and transaction manager.
5. Which transaction manager services select when executing operations.

The following example uses Spring Boot 3.x (Jakarta Persistence), Spring Data JPA, and PostgreSQL. Expected package structure:

~~~text
com.example
├── config/
│   ├── DataSourceConfig.java
│   ├── SalesJpaConfig.java
│   └── AuditJpaConfig.java
├── sales/
│   ├── SalesOrder.java
│   └── repository/SalesOrderRepository.java
└── audit/
    ├── AuditEvent.java
    └── repository/AuditEventRepository.java
~~~

### 6.1. Connection Properties

**application.yml**:

~~~yaml
app:
  datasource:
    sales:
      url: jdbc:postgresql://localhost:5432/salesdb
      username: sales_app
      password: replace-with-secret
      driver-class-name: org.postgresql.Driver
    audit:
      url: jdbc:postgresql://localhost:5432/auditdb
      username: audit_app
      password: replace-with-secret
      driver-class-name: org.postgresql.Driver
~~~

Credentials in the example are placeholders; real projects use a secret manager or environment variables. You need the PostgreSQL JDBC driver, two corresponding databases, and tables created via separate migrations. Do not put real passwords into the repository.

### 6.2. Creating Two DataSources

**DataSourceConfig.java**:

~~~java
package com.example.config;

import javax.sql.DataSource;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.jdbc.DataSourceProperties;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
public class DataSourceConfig {
    @Bean("salesDataSourceProperties")
    @Primary
    @ConfigurationProperties("app.datasource.sales")
    public DataSourceProperties salesDataSourceProperties() {
        return new DataSourceProperties();
    }

    @Bean("salesDataSource")
    @Primary
    public DataSource salesDataSource(
            @Qualifier("salesDataSourceProperties") DataSourceProperties props) {
        return props.initializeDataSourceBuilder().build();
    }

    @Bean("auditDataSourceProperties")
    @ConfigurationProperties("app.datasource.audit")
    public DataSourceProperties auditDataSourceProperties() {
        return new DataSourceProperties();
    }

    @Bean("auditDataSource")
    public DataSource auditDataSource(
            @Qualifier("auditDataSourceProperties") DataSourceProperties props) {
        return props.initializeDataSourceBuilder().build();
    }
}
~~~

**@Primary** selects a default bean when multiple candidates of the same type exist; it does not link transactions together. Using **DataSourceProperties** lets Spring Boot process the **url** property before building the pool (e.g., Hikari). With multiple data sources, you can add separate pool settings, health checks, and metrics per source.

### 6.3. EntityManagerFactory and Repository for Sales

**SalesJpaConfig.java**:

~~~java
package com.example.config;

import com.example.sales.SalesOrder;
import jakarta.persistence.EntityManagerFactory;
import javax.sql.DataSource;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.orm.jpa.EntityManagerFactoryBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.orm.jpa.JpaTransactionManager;
import org.springframework.orm.jpa.LocalContainerEntityManagerFactoryBean;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableJpaRepositories(
    basePackages = "com.example.sales.repository",
    entityManagerFactoryRef = "salesEntityManagerFactory",
    transactionManagerRef = "salesTransactionManager"
)
public class SalesJpaConfig {
    @Bean("salesEntityManagerFactory")
    @Primary
    public LocalContainerEntityManagerFactoryBean salesEntityManagerFactory(
            EntityManagerFactoryBuilder builder,
            @Qualifier("salesDataSource") DataSource dataSource) {
        return builder
                .dataSource(dataSource)
                .packages(SalesOrder.class)
                .persistenceUnit("salesPU")
                .build();
    }

    @Bean("salesTransactionManager")
    @Primary
    public PlatformTransactionManager salesTransactionManager(
            @Qualifier("salesEntityManagerFactory") EntityManagerFactory emf) {
        return new JpaTransactionManager(emf);
    }
}
~~~

**.packages(SalesOrder.class)** points to the package containing `SalesOrder` to locate managed types; in a real project ensure all needed entities, embeddables, and converters are discovered. **.persistenceUnit("salesPU")** sets the unit name created by Spring. **EntityManagerFactoryBuilder** is supplied by Spring Boot's JPA auto-configuration when conditions are met; depending on version and customization level, an application may need to construct the builder or vendor adapter bean itself.

### 6.4. EntityManagerFactory and Repository for Audit

**AuditJpaConfig.java**:

~~~java
package com.example.config;

import com.example.audit.AuditEvent;
import jakarta.persistence.EntityManagerFactory;
import javax.sql.DataSource;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.orm.jpa.EntityManagerFactoryBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.orm.jpa.JpaTransactionManager;
import org.springframework.orm.jpa.LocalContainerEntityManagerFactoryBean;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableJpaRepositories(
    basePackages = "com.example.audit.repository",
    entityManagerFactoryRef = "auditEntityManagerFactory",
    transactionManagerRef = "auditTransactionManager"
)
public class AuditJpaConfig {
    @Bean("auditEntityManagerFactory")
    public LocalContainerEntityManagerFactoryBean auditEntityManagerFactory(
            EntityManagerFactoryBuilder builder,
            @Qualifier("auditDataSource") DataSource dataSource) {
        return builder
                .dataSource(dataSource)
                .packages(AuditEvent.class)
                .persistenceUnit("auditPU")
                .build();
    }

    @Bean("auditTransactionManager")
    public PlatformTransactionManager auditTransactionManager(
            @Qualifier("auditEntityManagerFactory") EntityManagerFactory emf) {
        return new JpaTransactionManager(emf);
    }
}
~~~

Now repositories under **com.example.sales.repository** use the sales factory and sales transaction manager; repositories under **com.example.audit.repository** use the audit factory and audit transaction manager. Avoid overlapping scanned packages or letting default scanning create duplicate repository beans.

Unlike the Java SE example, Spring configuration uses **LocalContainerEntityManagerFactoryBean**, which can build a unit from annotation/package scanning; creating an additional **persistence.xml** is not mandatory. If a project also has a legacy `persistence.xml`, understand which metadata/config source Spring picks to avoid unintended units or entity mappings.

### 6.5. Repositories and Transactions in Services

~~~java
package com.example.sales.repository;

import com.example.sales.SalesOrder;
import org.springframework.data.jpa.repository.JpaRepository;

public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, Long> {
}
~~~

~~~java
package com.example.audit.repository;

import com.example.audit.AuditEvent;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AuditEventRepository
        extends JpaRepository<AuditEvent, Long> {
}
~~~

On the service side, select the named transaction manager:

~~~java
@Service
public class SalesService {
    private final SalesOrderRepository orders;

    public SalesService(SalesOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional("salesTransactionManager")
    public Long createOrder(String ref, BigDecimal amount) {
        SalesOrder saved = orders.save(new SalesOrder(ref, amount));
        return saved.getId();
    }
}
~~~

~~~java
@Service
public class AuditService {
    private final AuditEventRepository audit;

    public AuditService(AuditEventRepository audit) {
        this.audit = audit;
    }

    @Transactional("auditTransactionManager")
    public void record(String eventType, String reference) {
        audit.save(new AuditEvent(eventType, reference, Instant.now()));
    }
}
~~~

The service snippets are **illustrative code excerpts**: add matching packages/imports such as **@Service**, **@Transactional**, **BigDecimal**, and **Instant**. Spring normally starts transactions when calls pass through a managed proxy; calling a method inside the same object (**self-invocation**) normally bypasses Spring's transaction advice in standard proxy mode.

**@Transactional("salesTransactionManager")** only binds the transaction to the sales manager; calling **AuditService.record(...)** inside it does not turn audit and sales into one global transaction. `AuditService` can open/commit its own audit transaction.

### 6.6. Injecting EntityManager for the Right Unit

When not using a Spring Data repository, you can inject `EntityManager` by **unitName**:

~~~java
@Repository
public class SalesQueryDao {
    @PersistenceContext(unitName = "salesPU")
    private EntityManager salesEntityManager;

    public List<SalesOrder> findAll() {
        return salesEntityManager.createQuery(
                "select o from SalesOrder o", SalesOrder.class)
                .getResultList();
    }
}
~~~

In a Spring environment, the injected reference is usually a proxy adapting to the `EntityManager` bound to the current transaction/thread. Never call **close()** on a container-injected proxy. Write operations require an active matching transaction; specify **unitName** matching the configured unit name.

### 6.7. Hibernate Properties and Schema Migrations per Unit

When two `EntityManagerFactory` instances exist, properties like **hibernate.default_schema**, **hibernate.jdbc.batch_size**, **hibernate.show_sql**, caching, DDL, and table naming strategies may need to be applied per factory. If you only configure **spring.jpa.properties.***, check whether those settings are actually passed to both manually built factories. For intricate setups, pass specific properties to the builder:

~~~java
Map<String, Object> salesJpaProperties = Map.of(
        "hibernate.hbm2ddl.auto", "validate",
        "hibernate.jdbc.batch_size", 30
);

return builder
        .dataSource(dataSource)
        .packages(SalesOrder.class)
        .persistenceUnit("salesPU")
        .properties(salesJpaProperties)
        .build();
~~~

This replaces the **return builder...** section in the sales factory and needs `import java.util.Map`. The corresponding config for audit can differ.

Migrations must also run against **the right DataSource**: for example, **sales migrations** target `salesdb` and **audit migrations** target `auditdb`. Do not assume Spring Boot automatically runs every migration against every DataSource without explicit configuration. For multi-source Flyway/Liquibase, create separate migration beans or configs and specify each script schema/location.

## 7. Choosing the Right Transaction Setup with Multiple Units

### 7.1. Resource-Local Transactions: Separate Units of Management

In Java SE, each EM created from a resource-local EMF has **getTransaction()**:

~~~java
EntityManager salesEm = salesEmf.createEntityManager();
EntityTransaction salesTx = salesEm.getTransaction();

try {
    salesTx.begin();
    salesEm.persist(order);
    salesTx.commit();
} catch (RuntimeException ex) {
    if (salesTx.isActive()) {
        salesTx.rollback();
    }
    throw ex;
} finally {
    salesEm.close();
}
~~~

**Do not call `getTransaction()` on a JTA-managed EntityManager** to coordinate transactions yourself; in the JTA model, transactions are managed by JTA/container.

If a business operation must write to both sales and audit, running two sequential resource-local transactions does not provide atomicity across two databases. Clarify the business requirement:

| Requirement | Approach |
|---|---|
| Only need each database to be consistent independently | Separate transactions per unit; handle failures and retries intentionally |
| Need to sync two databases with eventual consistency | Transactional outbox + idempotent consumer or saga workflow |
| Need atomic commit across multiple transactional resources and infrastructure supports it | JTA/XA with a transaction manager and genuinely enlisted XA resources |
| Possible to keep all changes in one database/transaction | Consider designing one shared unit/DB transaction to simplify |

### 7.2. JTA and Distributed Transactions (XA)

**JTA** lets a transaction manager coordinate resources participating in the same transaction. Across two databases, cross-resource atomicity usually requires:

1. A **JTA transaction manager** capable of coordinating distributed transactions.
2. **XA-capable DataSources/drivers**, properly declared and enlisted in the transaction.
3. Two persistence units with **transaction-type=JTA**, using compatible managed DataSources.
4. A shared transaction boundary; providers and containers participate in that same transaction.

Merely adding **@Transactional** or setting **transaction-type=JTA** is not enough for atomic commits across two databases. XA systems add overhead, lock contention, recovery logs, and distributed failure modes. Choose based on real consistency requirements and available infrastructure.

### 7.3. Outbox Pattern When Data Must Sync Between Two Units

Suppose an order is created in **salesdb** and an event must be recorded in **auditdb**. One way to avoid losing events when `auditdb` is temporarily unavailable:

~~~mermaid
flowchart LR
    A["Checkout request"] --> B["Sales transaction"]
    B --> C["INSERT sales_orders"]
    B --> D["INSERT outbox_events"]
    C --> E["COMMIT salesdb"]
    D --> E
    E --> F["Outbox publisher"]
    F --> G["Audit consumer"]
    G --> H["INSERT audit_events (auditdb)"]
~~~

Within **one `salesdb` transaction**, save both the order and an outbox record. After commit, a worker reads the outbox and sends/applies the event to `auditdb`. If delivery fails, the worker retries; the audit side must handle **idempotency** so receiving an event multiple times does not create duplicate records.

Example outbox structure:

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL,
    aggregate_reference VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    published_at TIMESTAMP WITH TIME ZONE
);
~~~

If `auditdb` has a **UNIQUE `source_event_id`** column, the consumer can ignore duplicate events via upsert/constraints. Outbox guarantees no order commits without the data needed to emit the event, yet **`auditdb` may update with delay**; UI and business logic must accept or handle that latency.

### 7.4. Distinguishing Read-Only from True Transactions

Adding **@Transactional(readOnly = true)** to a method is typically an optimization hint for the transaction/provider, not a database permission enforcement mechanism. To ensure a reporting source cannot be modified, use read-only credentials and corresponding DB privileges. Moreover, queries needing consistent multi-read views must still account for database isolation levels.

## 8. Managing Shared or Co-Located Entity Classes

### 8.1. Separating Packages Is the Cleanest Measure

To prevent accidental scanning, organize as:

~~~text
com.example.sales.entity.*
com.example.sales.repository.*
com.example.audit.entity.*
com.example.audit.repository.*
~~~

Each EMF scans the right entity package; each **@EnableJpaRepositories** scans the right repository package. If a single package contains mixed entities, you can list specific classes in **persistence.xml** or configure package scanning carefully, though the risk of mix-ups is higher.

### 8.2. Same Class in Two Persistence Units

Syncing two databases with identical schemas might reuse a **CustomerSnapshot** class in both units. This is valid if both units include the class mapping and matching schemas. However:

- A **CustomerSnapshot** managed by the sales EM is not automatically managed in the audit EM.
- Equal **entity.getId()** values do not prove data in the two databases is synchronized.
- Calling **merge** into the other unit can cause unintended effects if IDs, versions, or target data differ from the source.
- First-level persistence context caches and second-level caches are scoped per factory; do not expect one unit to refresh the other.
- Use explicit DTOs, snapshots, or events to transfer data between domains instead of passing managed entities directly between factories.

### 8.3. One Unit Is Not a Default Tenant Strategy

If there are 10,000 tenants, creating 10,000 EMFs can consume excessive memory, metadata, and connection pools. Many providers support **multitenancy** via discriminator, schema, or database resolvers. Distinguish:

- **Multiple fixed units:** small, known number of data sources, each with explicit configuration.
- **Dynamic multitenancy:** large or constantly changing tenant counts, resolving tenant per request/context in a controlled way.

In multitenant systems, controlling tenant context, connections, and caches is critical to avoid returning data from the wrong tenant. Design decisions must reflect isolation requirements, scale, and operability.

## 9. Typical Errors and Root-Cause Diagnosis

| Symptom | Common Cause | What to Check |
|---|---|---|
| **No Persistence provider for EntityManager named salesPU** | Wrong unit name, wrong `persistence.xml` path, missing provider | Classpath, `META-INF/persistence.xml`, exact name, dependencies |
| **Not a managed type: SalesOrder** | Repository wired to an EMF that does not contain `SalesOrder` | `packages()`, `@EnableJpaRepositories`, unit class list |
| **No qualifying bean of type EntityManagerFactory/TransactionManager** | Multiple candidate beans, missing qualifier/primary | Bean names, `@Primary`, `@Qualifier`, `transactionManagerRef` |
| **No bean named 'entityManagerFactory'** | Framework/bean expects default name while config uses another | Injection/auto-config sites; assign matching bean or explicit reference |
| **Table not found / relation does not exist** | Connected to wrong DB/schema, unapplied migrations | URL, user, default schema, actual DB, migrations per source |
| **TransactionRequiredException** | Write operation outside a matching transaction | Which manager `@Transactional` picks, resource-local/JTA |
| **LazyInitializationException** (Hibernate) | Accessing lazy relationship after context closes | Fetch locations, DTO/projections, transaction scope |
| Sales written but no audit record | Two independent transactions, audit failed or ran on wrong unit | Commit order, logs/metrics, retry/outbox |
| Duplicate repository declarations / bean conflicts | Overlapping repository package scans or auto-config collision | `basePackages`, package layout, bean names |
| Too many connections, slow startup | Too many EMFs/pools, oversized pools | EMF count, pool size per DataSource, lifecycle, metrics |

When investigating errors, trace from configuration down to the actual execution path of an operation:

~~~text
Service method
  └── @Transactional(managerName)
        └── Repository or @PersistenceContext(unitName)
              └── EntityManagerFactory(beanName / persistenceUnitName)
                    └── Entity package/mapping
                    └── DataSource(beanName)
                          └── JDBC URL / schema / DB user
~~~

Logging DataSource names, credential-free URLs, unit names, and SQL per source helps catch misconfigurations. Avoid enabling SQL logs with sensitive parameters in production; focus on per-pool logs/traces and queries tagged with their data source.

## 10. Operations: Resources, Migrations, Permissions, and Performance

### 10.1. Initialization Cost and Connection Pools

Each `EntityManagerFactory` typically holds ORM metadata and possibly caches, query-management structures, and references to a connection pool. Two factories, each with a maximum pool of 20 connections, can create demand for up to 40 connections from a single application instance if both pools peak. With multiple replicas, connection counts multiply by replica count.

Example with three app instances and two pools configured with max 10 and max 8:

~~~text
Theoretical maximum by pool config
= 3 instances × (10 sales connections + 8 audit connections)
= 54 connections
~~~

This is the **theoretical upper bound by pool settings**, not the number of connections always kept open. Account for migration tools, monitoring, batch jobs, and other apps before choosing pool sizes.

### 10.2. Migrations and Schema Control

Each database must have a clear migration lifecycle:

- **salesdb:** `order`, `order_item`, `payment` tables and sales indexes/constraints.
- **auditdb:** `audit_event` table, retention policy, and indexes for audit lookups.

Do not use **hibernate.hbm2ddl.auto=create/update** as a replacement for migrations on production data. When deploying multiple units, a common mistake is running migrations only against the **@Primary DataSource**, leaving secondary databases missing tables.

### 10.3. Access Permissions and Security

Use independent credentials for sales and audit, granting only necessary DB privileges. A reporting unit can use a `SELECT`-only account; an audit writer may need only `INSERT` and restricted `SELECT`. Secrets must be managed per environment and never logged.

Application-level unit boundaries do not automatically build database security walls. If two units share one over-privileged user on the same server, code hitting the wrong source can still touch unintended data. Combine database **roles/privileges** with application controls.

### 10.4. Caching, Fetching, and Metrics to Monitor

A persistence context belongs to one EntityManager; second-level cache (if enabled) normally belongs to one EMF/provider configuration. Do not expect updates in `auditPU` to invalidate `salesPU`'s cache. If two units share the same tables, define cache invalidation and consistency rules before enabling second-level caching.

Useful metrics per unit:

- Active/waiting connections, pool timeouts, connection acquisition times.
- Query latency, SQL statement counts, and N+1 rates.
- Successful/rolled-back transaction counts, deadlocks, serialization failures.
- Table/index/log growth and migration durations.
- Outbox/event lag if the two sources use eventual consistency.

## 11. Testing Applications with Multiple Persistence Units

Tests must confirm not only that "data is saved", but also **the right database and right transaction boundaries**.

### 11.1. Important Test Cases

| Test | Expectation |
|---|---|
| Persist `SalesOrder` via sales repository | Row appears only in `salesdb` |
| Persist `AuditEvent` via audit repository | Row appears only in `auditdb` |
| Query repositories when both DBs share identical IDs | No querying the wrong table/source |
| Attempt to persist audit entity via sales EntityManager | Provider reports not a managed type (if class is absent from `salesPU`) |
| Audit transaction rolls back after sales committed | Sales retains data, reflecting independent transactions |
| Migrations run on both sources | Both `salesdb`/`auditdb` have exact tables and constraints |
| `auditdb` unreachable | App raises error or applies retry/outbox strategy as designed |
| Redeliver the same outbox event | Audit records only one logical result thanks to idempotency |

With Spring, **@DataJpaTest** is a slice test typically optimized for single-datasource cases and can replace the DataSource with an embedded database. Testing multiple factories/transaction managers is usually easier to control with **@SpringBootTest** or dedicated test configuration creating both databases properly. Do not assume a single repository test covers multi-unit wiring.

### 11.2. Integration Test Example Confirming the Right Source

Suppose test config initializes two empty databases and two repositories:

~~~java
@SpringBootTest
class MultiplePersistenceUnitsIT {
    @Autowired
    SalesOrderRepository salesOrders;

    @Autowired
    AuditEventRepository auditEvents;

    @Test
    void eachRepositoryWritesToItsOwnDatabase() {
        SalesOrder order = salesOrders.save(
                new SalesOrder("TEST-ORDER-001", new BigDecimal("500.00")));

        AuditEvent event = auditEvents.save(
                new AuditEvent("ORDER_CREATED", "TEST-ORDER-001", Instant.now()));

        assertNotNull(order.getId());
        assertNotNull(event.getId());
        assertEquals(1L, salesOrders.count());
        assertEquals(1L, auditEvents.count());
    }
}
~~~

The example requires importing JUnit, Spring Test, repositories/entities, and corresponding Java types; each repository is expected to use its configured transaction manager. To prove **two physical databases** are completely isolated, use two Testcontainers PostgreSQL instances or two separate databases/schemas, and query each DataSource directly to verify. Matching IDs are not proof of hitting the wrong database, because each database has its own sequence.

If a test simulates a failure between two transactions, create controlled failure conditions. The key observation is that **partial commit** can occur with local transactions, which informs whether outbox, retries, or distributed transactions are needed.

## 12. Practice Exercises

### Exercise 1: Identify Unit Boundaries

An application has **inventorydb** and **billingdb**:

- **inventoryPU:** `Product`, `StockMovement`.
- **billingPU:** `Invoice`, `Payment`.
- Requirement: when purchasing, deduct inventory and create an invoice.

Answer:

1. Can an EntityManager from `billingPU` persist **StockMovement** if that class is not mapped in `billingPU`?
2. If deducting inventory commits successfully and then creating the invoice fails, does data automatically roll back in `inventorydb`?
3. Can **@ManyToOne** be used from `Invoice` to `Product` when `Product` belongs only to one unit and `Invoice` belongs only to the other?
4. If the business accepts eventual consistency, where do you place the outbox and what does the consumer do?

**Hint:** Two units have separate metadata and transactions; a local transaction does not roll back an already committed transaction in another unit. You can record the invoice and outbox in `billingdb` and have a consumer update inventory idempotently, or deduct stock and record outbox in `inventorydb` depending on the business confirmation point.

### Exercise 2: Spot Misconfiguration

~~~java
@EnableJpaRepositories(
    basePackages = "com.example.audit.repository",
    entityManagerFactoryRef = "salesEntityManagerFactory",
    transactionManagerRef = "salesTransactionManager"
)
class AuditConfig { }
~~~

While **AuditEvent** exists only in `auditPU`, what problem will the audit repository face? Fix **entityManagerFactoryRef** and **transactionManagerRef** to point to **auditEntityManagerFactory** and **auditTransactionManager**.

### Exercise 3: Is the Transaction Truly Atomic?

~~~java
@Transactional("salesTransactionManager")
public void createOrderWithAudit() {
    salesRepository.save(new SalesOrder("A-1", amount));
    auditService.record("ORDER_CREATED", "A-1");
}
~~~

Suppose **auditService.record** is invoked through a Spring proxy and uses **@Transactional("auditTransactionManager")**:

- Are the sales and audit transactions the same transaction?
- If audit commits first and then sales rolls back later, does the audit record automatically disappear?
- What solution is needed if you want to avoid writing an audit event for an uncommitted order?

**Hint:** Two local transaction managers are separate; audit can commit first and then sales rolls back, leaving an orphan event. Saving an outbox record in the same sales transaction ensures the event is only published after the order commits; the consumer must be idempotent.

### Exercise 4: Design Multi-Unit Testing

Write an integration test that saves a **SalesOrder** into `salesdb`, saves an **AuditEvent** into `auditdb`, queries both DataSources directly, and verifies each table resides in the right database. Try stopping connections to `auditdb` and observe how the app handles it per design. With in-memory H2, use **two different JDBC URLs** and do not accidentally recreate schemas with **create** after the test has written data.

## 13. Decision Checklist Before Implementation

When preparing to split persistence units, answer in sequence:

1. **Why split?** Different databases, schemas, providers, security policies, ownership, or merely different repository groups?
2. **Which entities belong to which unit?** Do object relationships need to sit in the same unit to be mapped?
3. **Who creates factories?** Self-bootstrapped Java SE or container/Spring-managed lifecycles?
4. **Who manages transactions?** Resource-local, Spring `JpaTransactionManager`, or JTA? Is atomic commit across resources required?
5. **How is the right unit chosen?** Persistence-unit names, bean qualifiers, repository packages, `transactionManagerRef`, and **@PersistenceContext(unitName)** must align.
6. **How does data cross between units?** Business identifiers, DTOs/events, outbox, or distributed transaction mechanisms explicitly implemented.
7. **Who manages schemas and operations?** Migrations, connection pools, DB privileges, logs, metrics, backups, and recovery per source.

Mastering these questions helps you use multiple persistence units for their intended purpose: **each unit has clear mapping configuration, EntityManager lifecycle, and database access path**, while cross-source consistency is always addressed through deliberate transaction design.
