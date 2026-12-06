# Relationship Between Persistence Unit, Data Source, and Entity Model in JPA

In Jakarta Persistence (JPA), the **persistence unit (PU)**, **data source (DataSource/JDBC)**, and **entity model** are three interconnected concepts with distinct responsibilities:

- **Persistence unit:** a named set of persistence configurations specifying which classes are managed, which connection is used, and how transactions are coordinated.
- **Data source:** provides JDBC connections to the relational database.
- **Entity model:** describes how Java objects, properties, and relationships between objects map to tables, columns, and foreign keys.

The JPA provider (for example, Hibernate ORM) uses **entity metadata** to understand *what structure to read/write data with* and uses the **data source** to know *which database to read/write against*. The persistence unit is the hub that ties those configurations together so the application works cohesively.

## 1. Viewing the full path from Java to the database

~~~text
                         JAVA APPLICATION
                                |
                     EntityManagerFactory
                      (PU named "storePU")
                                |
                          EntityManager
                     + persistence context
                                |
                           JPA provider
                     (e.g., Hibernate)
                        /            \
                       /              \
               Entity metadata     DataSource / JDBC
               Customer, Order...         |
               @Table, @Column...     Connection
                       \              /
                        \            /
                           DATABASE
                   tables, columns, indexes,
                       primary/foreign keys
~~~

| Component | Question it answers | Role |
| --- | --- | --- |
| Persistence unit | "Which set of entities and persistence configuration should be used?" | Identifies metadata set, selects provider/connection/transactions |
| DataSource or JDBC properties | "Where are connections obtained from?" | Provides `java.sql.Connection` to DB; may use a connection pool |
| Entity model | "Which object corresponds to which table/column/relationship?" | Supplies ORM mapping via annotations or XML |
| EntityManagerFactory | "How are EntityManager instances created based on this PU?" | Initialized once for the PU configuration and creates `EntityManager` |
| EntityManager + persistence context | "Which entity instances are currently managed in the unit of work?" | Reads/writes entities, tracks changes, synchronizes with DB |

**Especially important distinction:** the *persistence unit* describes the set of configurations and mappings used for persistence; the *persistence context* tracks specific **instances** currently in the managed state. A persistence unit is not a session, not a physical database, and not a fixed connection.

## 2. What does a persistence unit actually define?

In JPA, each PU has a name, for example `storePU`. Depending on deployment, it contains:

1. **Set of managed classes:** entity classes, metadata from `@Embeddable`, `@MappedSuperclass`, converters, XML mappings, and related persistence components.
2. **Connection acquisition method:** JTA DataSource, non-JTA DataSource, or JDBC properties in Java SE applications.
3. **Transaction type:** `JTA` or `RESOURCE_LOCAL`.
4. **Provider properties:** options for SQL handling, schema, logging, caching, etc.; many options are specific to Hibernate or another provider, not all properties belong to the JPA standard.

One explicit way to declare it is the `META-INF/persistence.xml` file. In Spring Boot, the framework can auto-configure `EntityManagerFactory`, the data source, and entity scanning, so an XML file is not necessarily present; the architectural roles of the components remain similar.

Registering a class in a PU **does not mean** the table will automatically appear. A schema matching the mapping must be prepared, typically via SQL migrations (Flyway/Liquibase) or schema generation when explicitly configured.

## 3. Running example: customers and orders

Suppose there is a PostgreSQL database `store_db`. Java has two object types: `Customer` and `PurchaseOrder`. A customer has many orders; an order belongs to one customer.

~~~text
Java domain model                  Relational schema

Customer                            customers
  id: Long             ---------->   id BIGINT PRIMARY KEY
  name: String         ---------->   name VARCHAR(255)

PurchaseOrder                       purchase_orders
  id: Long             ---------->   id BIGINT PRIMARY KEY
  total: BigDecimal    ---------->   total NUMERIC(12,2)
  customer: Customer   ---------->   customer_id BIGINT
                                     FOREIGN KEY -> customers.id
~~~

### 3.1. Declaring the entity model

Example using Jakarta Persistence 3.x with the `jakarta.persistence` package:

~~~java
package com.example.store;

import jakarta.persistence.Column;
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

    @Column(nullable = false)
    private String name;

    protected Customer() {
        // JPA requires a no-argument constructor.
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

~~~java
package com.example.store;

import java.math.BigDecimal;
import jakarta.persistence.Column;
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

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal total;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(Customer customer, BigDecimal total) {
        this.customer = customer;
        this.total = total;
    }

    public Long getId() {
        return id;
    }
}
~~~

- `@Entity` marks a class as manageable by JPA, provided the class is in the PU's managed classes set.
- `@Table` and `@Column` define the table and column; `@Id` is the entity identifier key; `@GeneratedValue` requests a key generation mechanism.
- `@ManyToOne` represents a relationship where many orders reference one customer; `@JoinColumn` specifies the `customer_id` column holding the foreign key.
- `FetchType.LAZY` is a hint-level request to defer loading the relationship; the actual time data is accessed still depends on the provider and query.

**Object relationships and database relationships differ in representation:** code holds a `PurchaseOrder.customer` reference, whereas the database holds the foreign key value `purchase_orders.customer_id`. The provider applies the mapping to convert in both directions.

If creating the PostgreSQL schema manually for the example, you can use:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    total NUMERIC(12, 2) NOT NULL,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

A real schema may add indexes, business constraints, and migrations. JPA mappings must match the deployed structure.

### 3.2. Declaring the persistence unit connecting entities to the data source

In Java SE, place the file at `src/main/resources/META-INF/persistence.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="https://jakarta.ee/xml/ns/persistence
                                 https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">

    <persistence-unit name="storePU" transaction-type="RESOURCE_LOCAL">
        <class>com.example.store.Customer</class>
        <class>com.example.store.PurchaseOrder</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.postgresql.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/store_db"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="app_user"/>
            <property name="jakarta.persistence.jdbc.password"
                      value="YOUR_PASSWORD"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

| Configuration | Meaning |
| --- | --- |
| `name="storePU"` | PU name used by code when creating `EntityManagerFactory` |
| `transaction-type="RESOURCE_LOCAL"` | Transactions managed by the application via `EntityTransaction` |
| Two `<class>` tags | The two entities in the model managed by the PU |
| `<exclude-unlisted-classes>true</exclude-unlisted-classes>` | Limits picking up additional classes outside the list in this example |
| `jakarta.persistence.jdbc.*` | Database address, JDBC driver, and credentials |

The example assumes the project has added the Jakarta Persistence API, a JPA provider, and the PostgreSQL JDBC driver to the classpath. The password `YOUR_PASSWORD` is just an illustrative placeholder; real systems should obtain sensitive information from environment configuration or a secret manager, rather than putting real passwords in source control.

~~~text
                 PU "storePU"
                /             \
               /               \
      Managed classes         JDBC config
      - Customer                   |
      - PurchaseOrder             v
                               store_db
                                /   \
                         customers  purchase_orders
~~~

Changing the JDBC URL can switch where data is written without changing entity annotations, **provided the schema at the new location is compatible**. Conversely, changing `@Table(name = ...)` only changes the table mapping, not the connection source.

### 3.3. Application using the persistence unit

~~~java
import java.math.BigDecimal;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import com.example.store.Customer;
import com.example.store.PurchaseOrder;

public class StoreExample {
    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("storePU");

        try {
            EntityManager em = emf.createEntityManager();
            try {
                em.getTransaction().begin();

                Customer customer = new Customer("Mai");
                em.persist(customer);

                PurchaseOrder order =
                    new PurchaseOrder(customer, new BigDecimal("125.00"));
                em.persist(order);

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
~~~

Data flow:

1. `Persistence.createEntityManagerFactory("storePU")` locates the matching PU, reads configuration, loads entity metadata, and initializes the provider.
2. `emf.createEntityManager()` creates an `EntityManager` associated with a persistence context to manage instances.
3. `begin()` starts a local transaction. `persist(customer)` and `persist(order)` cause both objects to become managed and scheduled to be written to the database.
4. The provider looks up metadata to know the tables/columns/foreign keys; acquires a connection from the PU's JDBC source; executes SQL INSERTs at the appropriate time.
5. `commit()` synchronizes pending changes and completes the transaction; `close()` releases resources.

With `GenerationType.IDENTITY`, the provider may need to execute INSERT early to obtain the ID; therefore, one cannot conclude that SQL only runs on `commit()`, or that every `persist()` runs SQL immediately.

Typically, one `EntityManagerFactory` is reused for the application's runtime, while `EntityManager` is shorter-lived and **not thread-safe**. JDBC connections can be acquired and returned to the pool as needed; there is no rigid "one EntityManager = one JDBC connection" relationship.

## 4. When the data source is provided by a Jakarta EE container

In Jakarta EE, the container can configure a `DataSource` with a JNDI name and manage JTA transactions. The PU can then declare:

~~~xml
<persistence-unit name="storeJtaPU" transaction-type="JTA">
    <jta-data-source>java:comp/env/jdbc/StoreDS</jta-data-source>
    <class>com.example.store.Customer</class>
    <class>com.example.store.PurchaseOrder</class>
</persistence-unit>
~~~

`java:comp/env/jdbc/StoreDS` must be defined by the deployment environment and point to a real data source. A container-managed component can use:

~~~java
@PersistenceContext(unitName = "storeJtaPU")
private EntityManager entityManager;
~~~

With JTA, transactions are typically controlled by the container or `jakarta.transaction.Transactional` boundaries. Do not call `entityManager.getTransaction().begin()` on a container-managed JTA entity manager as in the `RESOURCE_LOCAL` example.

| Aspect | RESOURCE_LOCAL | JTA |
| --- | --- | --- |
| Illustrative connection source | `jakarta.persistence.jdbc.*` or non-JTA DataSource | `<jta-data-source>` |
| Transaction manager | Application via `EntityTransaction` | Transaction manager/container |
| Typical way to obtain EntityManager | `EntityManagerFactory.createEntityManager()` | `@PersistenceContext` or container mechanism |
| Entity model | `@Entity` classes | Can use the same `@Entity` classes |

In advanced JTA configurations, a PU may also have a non-JTA DataSource for certain accesses. Thus, one should not equate one PU with exactly one physical connection. Connection count, pooling, and hold duration depend on the provider, DataSource, and transaction manager.

## 5. Relationships among PU, database, and entities are not always one-to-one

| Scenario | Architectural meaning |
| --- | --- |
| **One PU manages multiple entities** | `Customer`, `PurchaseOrder`, `Product` can share a single connection/transaction configuration set. |
| **One entity maps to multiple tables** | May result from entity inheritance, `@SecondaryTable`, or more complex mapping styles. |
| **Multiple entities share a table** | Can occur with inheritance mapping and some special cases. |
| **One PU accesses multiple schemas** | Can map entities to tables in different schemas when DB and permissions allow. |
| **Two PUs share one DataSource** | Still two distinct `EntityManagerFactory`/metadata sets with separate persistence contexts. |
| **Two PUs use two DataSources** | Typically separates entity groups and data access responsibilities; a local transaction of one PU does not automatically span both. |

Example of a system separating operational and reporting data:

~~~text
                    Application
                     /      \
                    /        \
              ordersPU    reportsPU
                 |            |
           Order entities  Report entities
                 |            |
             OrdersDS      ReportsDS
                 |            |
             orders_db      reports_db
~~~

Regular JPQL queries run within one `EntityManager` of one PU. You cannot naturally write a JPQL join between entities belonging to two PUs on two databases and expect JPA to merge the results automatically. An explicit solution at the service layer, data integration layer, or database infrastructure is required.

## 6. Where does the persistence context sit?

This is a boundary you must grasp firmly when learning JPA architecture:

- **The PU** provides definitions: `Customer` maps to `customers` and which connection source is used.
- **The persistence context** stores state: the `Customer` instance with ID 10 is managed, whether any properties were modified, and whether it needs flushing.
- **The database** stores durable data after a transaction is committed.

Example in the same persistence context:

~~~java
Customer c1 = em.find(Customer.class, 10L);
Customer c2 = em.find(Customer.class, 10L);
boolean sameInstance = (c1 == c2); // true
~~~

Two separate `EntityManager`/persistence contexts can create two different Java objects for the same DB row. The provider maintains instance identity *within a single persistence context*; a PU is not a global cache of managed entities. If an entity is detached or the context is closed, accessing unloaded lazy relationships can fail; transactions and data reading scopes must be designed accordingly.

## 7. Common errors and how to identify the faulty layer

| Symptom | First check | Explanation |
| --- | --- | --- |
| Persistence provider not found or factory creation fails | Provider dependency, `META-INF/persistence.xml` location, PU name | The JPA API does not implement ORM itself |
| "Not a managed type" / "Unknown entity" | `@Entity`, `<class>`, entity scanning scope, selected PU | Class is not yet in the managed entity set |
| Cannot connect, wrong user/password | JDBC URL, driver, port, DB, DataSource/JNDI, credentials | The data source layer cannot supply a valid connection |
| Writing to the wrong database | PU, environment configuration, actual connection source | Entity annotations do not determine the DB host |
| Missing table/column or wrong foreign key | `@Table`, `@Column`, `@JoinColumn` and schema/migration | ORM metadata and relational structure do not match |
| Transaction required or write not persisted | `JTA` vs `RESOURCE_LOCAL`, transaction boundaries | Entity operations need an appropriate transaction |
| Cannot lazy-load outside transaction/context | Persistence context scope, `JOIN FETCH`/entity graph when needed | Follow-up query no longer has an active access context |

To find the root cause, trace the chain **PU name -> entity set -> data source configuration -> transaction -> SQL/schema**. SQL logging can be helpful, though passwords and sensitive data must be kept out of logs.

## 8. Three design changes to test your understanding

**A. Moving from a test database to a production database:** if both databases have compatible schemas, you can keep the entity model and change the data source parameters per environment. Migrations, access permissions, and proper secrets configuration are still required.

**B. Adding a `Product` entity:** create the entity mapping, register or ensure it is scanned into the right PU, then add the necessary tables/columns. Adding the Java class or adding the SQL table *alone* is not enough to ensure JPA can manage the entity.

**C. Splitting into two data sources:** determine which entity group belongs to which PU, which factory and DataSource each PU uses, and how to ensure consistency across transactions if an operation involves both sources.

## 9. Summary through an order-saving operation

With `em.persist(new PurchaseOrder(customer, total))`, the provider combines:

1. **The persistence unit** to identify the active metadata set and configuration.
2. **The entity model** to derive `purchase_orders`, the `total` column, the `customer_id` foreign key, and identifier management rules.
3. **The data source** to obtain a connection to `store_db`.
4. **The persistence context and transaction** to manage object state, emit SQL at the appropriate time, and write data consistently.

For a system to store/retrieve relational data accurately, the three components **PU — data source — entity model** must be configured consistently. Each component has its own responsibility yet collaborates with the others in every JPA operation.
