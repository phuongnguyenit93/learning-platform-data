# Core Terminology and Recommended Learning Sequence for JPA

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** ORM Fundamentals

When first learning JPA, the difficulty usually does not lie in `@Entity` or `@Id` syntax, but in distinguishing **Java objects**, **database rows**, **managed state**, and **when SQL actually runs**. This lesson builds a shared vocabulary, explains how the pieces connect, and then proposes a hands-on learning sequence from SQL/JDBC to plain JPA and Spring Data JPA.

## 1. What Should You Understand After This Lesson?

You should be able to:

- Distinguish ORM, JPA/Jakarta Persistence, Hibernate, JDBC, and Spring Data JPA; identify the role of each layer.
- Explain `Entity`, `EntityManager`, `persistence context`, `transaction`, `flush`, and `dirty checking` in a write operation.
- Recognize the four primary entity states: transient/new, managed, detached, and removed.
- Read simple mappings between class–table, field–column, and object association–foreign key.
- Explain how JPQL queries objects, why lazy loading exists, and how the N+1 problem arises.
- Know which concepts to learn and practice before moving to Spring Data JPA repositories.

**Starting point:** basic Java (classes, constructors, objects, collections, exceptions), basic SQL (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `JOIN`), and primary/foreign key concepts are required. If any of these are missing, review them first because JPA still runs on top of a relational database.

## 2. The Big Picture: From Java Object to Data Row

A Java application needs to save a `Customer` object into the `customers` table. With direct JDBC, the developer usually opens a connection, writes SQL, binds parameters, and maps `ResultSet` rows to objects manually. ORM (Object–Relational Mapping) provides a mechanism to describe how objects map to relational data and automates much of that repetitive work.

```text
Java Application (business logic)
             |
             v
JPA API: EntityManager, annotations, JPQL...
             |
             v
JPA provider: Hibernate / EclipseLink / ...
             |  maps object <-> table,
             |  tracks changes, builds SQL
             v
JDBC driver and database connection
             |
             v
RDBMS: PostgreSQL / MySQL / Oracle / ...
     tables, columns, keys, indexes, transactions
```

The flow above is conceptual: a JPA provider may also integrate caches, connection pools, or other tools, yet **the relational database remains responsible for storage and SQL execution**. ORM does not replace knowledge of SQL, transactions, indexes, or table design.

### 2.1. Distinguishing Easily Confused Names

| Term | Nature | When Should You Care? |
|---|---|---|
| **JDBC** (Java Database Connectivity) | Low-level Java API for sending SQL and handling results via a driver | When you need to understand SQL, connections, transactions, and query costs |
| **ORM** | Technique for mapping objects and relational data | When the Java model does not match tables one-to-one |
| **JPA** (Java Persistence API) | Familiar name for the standard persistence API in Java | When learning annotations, EntityManager, JPQL, and entity lifecycles |
| **Jakarta Persistence** | Current name of the successor specification to JPA; modern namespace is `jakarta.persistence` | When using Jakarta EE and Spring Boot 3+ |
| **Hibernate ORM** | A popular Jakarta Persistence implementation/provider, which also has its own API | When inspecting actual SQL, configuring the provider, or using Hibernate extensions |
| **EclipseLink** | Another provider implementing the Persistence specification | When ensuring a standard-compliant application is not tied to one provider |
| **Spring Data JPA** | Support layer for repositories, querying, and pagination built on JPA | After understanding persistence contexts and transactions |
| **Flyway/Liquibase** | Tools for version-controlled schema changes (migrations) | When schemas must evolve reliably across environments |

Regarding versions, older material typically uses `javax.persistence.*`, while modern Jakarta uses `jakarta.persistence.*`. Do not mix the two namespaces in the same setup if dependencies are incompatible. In this lesson, code examples use `jakarta.persistence`.

**An easy mental model:** *JPA is the contract; Hibernate is one party implementing the contract; Spring Data JPA is a convenience layer for calling that contract*. Writing a method in `JpaRepository` does not mean the repository removes JPA lifecycle, lazy loading, or transaction rules.

## 3. Core Glossary

### 3.1. Data Modeling and Mapping

| Term | Practical Meaning |
|---|---|
| **Entity** | A Java object of a class annotated with `@Entity`, having an identifier and a JPA-managed lifecycle |
| **Entity class** | Class describing an entity type; not every instance of the class is currently managed |
| **Table / Row / Column** | Table / record / column in the database where data is stored |
| **Mapping** | Rules linking classes to tables, attributes to columns, and associations to foreign keys or join tables |
| **Primary key (PK)** | Value uniquely identifying a row in a table |
| **Foreign key (FK)** | Column/constraint referencing a key in another table to maintain referential integrity |
| **Identifier** | Entity identity value (`@Id`), used to locate an entity in the persistence context and database |
| **Basic attribute** | Attribute storable in basic column types such as strings, numbers, dates/times |
| **Embeddable / Value object** | Value type embedded into an entity via `@Embeddable` and `@Embedded`, typically without its own identifier |
| **Association** | Relationship between entities, such as many-to-one or one-to-many |
| **Owning side** | Mapping side controlling how the link is written to the database, usually the side holding the foreign key |
| **Schema** | Structure of tables, columns, data types, constraints, and indexes in the database |

### 3.2. Object Management and Transactions

| Term | Practical Meaning |
|---|---|
| **Persistence unit** | Collection of configuration and entity classes belonging to a JPA unit of configuration |
| **EntityManagerFactory** | Object that creates `EntityManager` instances; usually shared because initialization is expensive and it is designed for concurrent use |
| **EntityManager** | API for working with entities and the persistence context; never share one instance arbitrarily across threads |
| **Persistence context** | Area managing entities, holding the identity map and tracking changes on managed entities |
| **First-level cache** | Context-scoped cache ensuring the same identifier in the same context maps to the same managed instance |
| **Transaction** | Commit/rollback boundary guaranteeing a group of operations remains consistent per database capabilities |
| **Dirty checking** | Provider detecting modified attributes on managed entities to emit update SQL at sync time |
| **Flush** | Synchronizing pending changes from the persistence context to the database via SQL; not synonymous with commit |
| **Commit / Rollback** | Confirming / discarding a transaction's changes |
| **Cascade** | Propagating certain persistence operations from a source entity to related entities |
| **Orphan removal** | Deleting a child entity when detached from a parent–child association configured with `orphanRemoval=true` |
| **Optimistic locking** | Concurrency conflict control using a version field, typically `@Version` |

### 3.3. Querying and Optimization

| Term | Practical Meaning |
|---|---|
| **JPQL** | Query language phrased in terms of Java entity and attribute names, translated to SQL by the provider |
| **Criteria API** | Java API for constructing queries via expression trees; useful when predicates are built dynamically |
| **Native SQL** | SQL written directly against table names, columns, and database syntax |
| **Fetch strategy** | How related data is loaded: eager or lazy |
| **Lazy loading** | Deferring loading of related data until accessed, subject to provider capabilities and context |
| **Fetch join** | Declaring that an association be loaded within the same JPQL query to load data proactively |
| **N+1 query** | One query loading N entities followed by many additional queries loading related data |
| **DTO projection** | Querying directly into an object carrying only the needed fields, avoiding loading a whole entity graph |

You do not need to memorize these tables all at once. Refer back to these definitions when encountering real running code.

## 4. A Small Mapping Example to Put Terms in Context

Suppose a customer and order management system has two tables:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

*The identity syntax above is illustrative; exact DDL depends on the database management system.*

Corresponding entity class:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    protected Customer() {
        // JPA requires a no-arg constructor.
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

    public void rename(String newName) {
        this.name = newName;
    }
}
```

Here:

1. `@Entity` indicates the class participates in JPA mapping; `@Table` picks the specific table.
2. `@Id` declares the identifier; `@GeneratedValue` requests value generation per the chosen strategy. `IDENTITY` typically relies on a database-generated identity column.
3. `@Column` describes the column and some mapping constraints; actual database constraints must still be enforced/managed in the database.
4. `protected Customer()` lets the provider instantiate objects; the business constructor taking `name` creates a valid customer.
5. Because the identifier annotation is placed on the **field**, JPA uses *field access* for persistent attributes in this class.

Note: a `new Customer("An")` object **does not automatically have a row in the database**. It is merely a Java instance. A persistence context and a persistence operation within an appropriate transaction are needed to write the data.

### 4.1. Creating and Updating an Entity via EntityManager

The snippet below illustrates **JPA with resource-local transactions** (not the pattern of calling `getTransaction()` inside a JTA container or a Spring method managed by `@Transactional`):

```java
EntityManager em = entityManagerFactory.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer customer = new Customer("An");
    em.persist(customer);           // customer becomes managed

    customer.rename("An Nguyen");  // JPA tracks changes on managed entity

    tx.commit();                    // flush and commit per transaction
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

You do not need to call `em.update(customer)`. JPA has no mandatory "update managed entity" operation of that sort: when an entity is managed, *dirty checking* allows the provider to identify changes. Exact SQL and when SQL is issued depend on the provider, ID generation strategy, flush, and transaction; this example does not guarantee a single SQL statement or a fixed execution order on every database.

In typical Spring applications, transactions are managed by Spring via `@Transactional`; do not manually call `em.getTransaction()` while relying on the same Spring-managed transaction.

## 5. Entity Lifecycle: The Terms That Govern How JPA Works

An entity can change state when the application invokes JPA APIs or when the persistence context ends.

```text
new Customer(...)                  (transient / new)
       |
       | persist(entity)
       v
managed  <--------------------- merge(detached) returns managed object
   |                                      ^
   | remove(entity)                       |
   v                                      |
removed                                detached
   ^                                      ^
   |                                      |
   +-- managed -- detach / clear / close -+
```

The diagram shows common transitions; `merge` returns a **managed instance**, without turning the original detached object itself into a managed instance.

| State | Inside Persistence Context? | What Happens When Mutating Fields? |
|---|---|---|
| **New / transient** | No | Only mutates Java object; `persist` registers it for saving |
| **Managed** | Yes | Can be detected by dirty checking and synchronized at flush |
| **Detached** | No | Field edits are not auto-tracked by the old context; `merge` can copy state into a managed instance |
| **Removed** | Marked for deletion in context | Deletion is scheduled; SQL may execute at flush |

Example observing the identity map:

```java
Customer first = em.find(Customer.class, 7L);
Customer again = em.find(Customer.class, 7L);

boolean sameInstance = (first == again); // true if same managed entity/context
```

Within the same persistence context, the same entity type and identifier are represented by one managed instance. However, **first-level cache does not mean every query avoids hitting the database**; running a JPQL query in particular can still cause the database to execute SQL.

### 5.1. Operations Easily Confused

- `persist(entity)`: registers a new entity to be saved. The provider may execute SQL early if an ID needs to be fetched, so do not assume all `INSERT`s wait until commit.
- `find(Entity.class, id)`: locates an entity by primary key; the result is normally managed in the open context.
- `remove(entity)`: marks a managed entity for deletion. For detached objects, bring them back under management properly before removing.
- `detach(entity)` and `clear()`: stops managing a single entity or all entities in the context.
- `merge(detached)`: merges detached object state into a managed instance and **returns that instance**; avoid assuming the old detached reference became managed.
- `flush()`: sends pending changes to the database, **without confirming the transaction yet**.
- `refresh(entity)`: reloads state from the database, potentially overwriting unflushed changes on the entity.

Example showing the difference between flush and commit:

```java
tx.begin();

Customer c = new Customer("Binh");
em.persist(c);
em.flush();       // SQL may have executed within current transaction

tx.rollback();    // transaction changes are discarded
```

If the database and transaction support rollback normally, the inserted row will not become committed data. Do not use `flush()` as a way to "save for sure". Also distinguish an entity having an ID from a committed record: these two milestones are not synonymous.

## 6. Associations: Mapping Relationships and Understanding Foreign Keys

In a many-orders-to-one-customer relationship, each `purchase_orders` row holds a `customer_id` foreign key pointing to `customers.id`:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "total_amount", nullable = false,
            precision = 12, scale = 2)
    private java.math.BigDecimal totalAmount;

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer,
                         java.math.BigDecimal totalAmount) {
        this.customer = customer;
        this.totalAmount = totalAmount;
    }

    public Customer getCustomer() {
        return customer;
    }
}
```

`@ManyToOne` describes the **cardinality of the object relationship**; `@JoinColumn` specifies the foreign key column. The `PurchaseOrder.customer` side is the *owning side* of this relationship because it controls the foreign key.

If you want to navigate backward from `Customer` to its orders, you can add:

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders = new ArrayList<>();
```

In this bidirectional mapping, `mappedBy = "customer"` names the exact **Java field** on the owning side. Simply adding an order to `customer.getOrders()` without setting `order.customer` will not establish the foreign key as intended; keep both sides consistent using appropriate domain methods. To compile the example, remember to import `java.util.List` and `java.util.ArrayList`, and add the field to the `Customer` class above.

### 6.1. Four Common Relationship Types

| Annotation | Example | Meaning and Key Points |
|---|---|---|
| `@ManyToOne` | Many Orders belong to one Customer | Usually mapped via FK on the "many"-side table |
| `@OneToMany` | Customer has many Orders | When bidirectional, `mappedBy` names the inverse; collections are lazy by default |
| `@OneToOne` | User has one Profile | Must decide which side holds the FK, uniqueness, and optionality |
| `@ManyToMany` | Student takes many Courses and vice versa | Typically uses a join table; if the join table has its own attributes, model it as an intermediate entity |

Two concepts easily confused:

- **Cascade** controls propagating JPA operations to related entities, such as `PERSIST`, `MERGE`, or `REMOVE`. Cascade only when a genuine lifecycle ownership exists; reckless cascading deletes across many-to-many can wipe shared data.
- **Orphan removal** fits parent–child lifecycle ownership: when a child is removed from a managed association, the provider can delete the child record. It does not mean deleting every object referenced by an entity.

## 7. JPQL, Querying Data, and Relationship Loading Issues

SQL operates on tables/columns. JPQL operates on **entity names, fields/properties, and associations**.

```java
List<Customer> customers = em.createQuery(
        "select c from Customer c " +
        "where c.name like :prefix order by c.id",
        Customer.class)
    .setParameter("prefix", "An%")
    .setMaxResults(20)
    .getResultList();
```

The query above uses `Customer` and `name` instead of `customers` and physical column names. The provider translates JPQL into SQL tailored to the mapping and database dialect. Key querying options:

- **JPQL:** suits queries with relatively stable structure modeled over entities.
- **Criteria API:** supports composing dynamic conditions via a Java API; more verbose, yet programmatically controllable.
- **Native SQL:** useful when DB-specific features, complex queries, or specific optimizations are needed; you must manage table/column names and compatibility yourself.
- **DTO projection:** selects exact fields needed for display, such as customer name and order total, rather than pulling an entire object graph automatically.

### 7.1. Eager, Lazy, and N+1

`FetchType.EAGER` expresses a requirement to load the association together with the entity; **it does not mean the provider always uses a single SQL JOIN**. `FetchType.LAZY` aims to defer loading the association until needed. By JPA defaults, `@ManyToOne` and `@OneToOne` are eager; `@OneToMany` and `@ManyToMany` are lazy. When designing applications, set fetch strategies deliberately per use case rather than assuming defaults are optimal.

Suppose a query loads 100 `PurchaseOrder` entities. When looping through `order.getCustomer().getName()`, the provider may have to fetch each customer not yet in the context. One list query plus many individual queries to fetch relationships is the **N+1** pattern (exact SQL count depends on cache, duplicate references, and provider).

One deliberate solution is a **fetch join** when the screen needs each order's customer:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select o from PurchaseOrder o " +
        "join fetch o.customer " +
        "where o.totalAmount >= :min",
        PurchaseOrder.class)
    .setParameter("min", new java.math.BigDecimal("100.00"))
    .getResultList();
```

`JOIN FETCH` illustrates one option, not a default cure-all for every screen. With large collections, multiple collections, or pagination, fetch joins can cause row multiplication and limit efficient pagination. In those cases, consider projections, entity graphs, batch fetching, or splitting queries as needed.

Accessing a lazy association after the required `EntityManager`/persistence context has closed can fail because the data was never loaded. Good practice is to identify needed data for the use case upfront and load it inside a valid transaction, rather than keeping the context open indefinitely.

## 8. Transactions, Concurrency, and Consistency

The persistence context manages objects; **the transaction defines the scope of operations committed/rolled back**. These two concepts are related, not identical. A transaction typically pairs with a persistence context in common setups, though the specification supports other context management modes.

When two users update the same row simultaneously, unintended overwrites can happen. JPA supports **optimistic locking** via a version field:

```java
@Version
private Long version;
```

The provider uses the version to detect whether data was updated by someone else in the meantime; on conflict, an optimistic locking exception can occur and the transaction must be handled properly. At the business level, the application must decide how to notify, retry, or ask the user to reconcile changes; JPA does not choose conflict resolution semantics for you.

Keep boundaries clear:

- The database manages isolation, locks, constraints, and transaction durability.
- JPA manages identity, entity state, mappings, and SQL synchronization.
- The service layer decides which operations form a business unit that must succeed or fail together.
- Spring `@Transactional` (if used) manages transaction scope; repositories are merely one way to access persistence.

## 9. Recommended Learning Sequence for JPA

Learn in an order where **each step answers a question raised by the previous step**. Use the same customer–order mini project so behavior is easy to observe rather than constantly switching domains.

| Stage | Focus | Practice Exercise | Sign of Understanding |
|---|---|---|---|
| **0. Solidify SQL/JDBC** | PK, FK, JOIN, transactions, parameterized SQL | Create two tables, insert/delete/update in SQL then read via JDBC | Can explain which SQL mutates which row and why transactions are needed |
| **1. Understand technology layers** | ORM, JPA spec, provider, Spring Data JPA | Draw the path from a Java method to SQL | Can state which component defines the API and which executes it |
| **2. Entities and basic mapping** | `@Entity`, `@Table`, `@Id`, `@Column`, ID generation | Map `Customer` and read/write one row | Distinguishes object, entity instance, identifier, and row |
| **3. EntityManager and lifecycle** | `persist`, `find`, `remove`, managed/detached, dirty checking | Read the same ID twice, mutate field, `flush` then roll back | Can explain when SQL can appear |
| **4. JPQL and reading data** | Parameterized queries, sorting, limiting results, projections | Find customers by name prefix, filter orders by amount | Does not confuse entity/field names with table/column names |
| **5. Mapping associations** | Many-to-one, one-to-many, owning side, FK, cascade | Create `PurchaseOrder` and link `Customer` properly | Knows which side governs the FK; knows when not to cascade |
| **6. Transactions and errors** | Commit/rollback, constraints, optimistic locking | Intentionally violate FK/unique; test two concurrent updates | Distinguishes flush from commit and handles rollbacks |
| **7. Fetching and performance** | Lazy/eager, N+1, fetch join, pagination | Enable SQL logging, load order list with customer names | Spots unintended data loading from SQL counts |
| **8. Spring Data JPA integration** | Repositories, derived queries, `@Query`, `@Transactional` | Migrate use cases from EntityManager to repositories/services | Sees that convenience layers still follow JPA rules |
| **9. Production operations** | Migrations, indexes, batching, integration tests, concurrency errors | Use schema migrations and an appropriate test DB | Can explain data behavior via SQL, logs, and transactions |

### Stages 0–2: Build Foundations Before Using Conveniences

Start with minimal SQL and JDBC to understand what an operation like `INSERT INTO customers ...` does. Next, try plain JPA: configure a provider, create `EntityManagerFactory`/`EntityManager`, map an entity, and perform `persist` followed by `find`. When reading code, always be able to point out the corresponding table, columns, keys, and SQL operations.

If you jump straight to `repository.save(entity)`, you can scaffold CRUD quickly yet struggle to explain why an object did not update or why a query spawned extra SQL.

### Stages 3–4: Learn State Before Complex Queries

Test the same entity in three scenarios:

1. Instantiated with `new` without calling `persist`.
2. Loaded with `find` and renamed inside a transaction.
3. Calling `detach` and renaming again.

Predict which states JPA tracks. Next, use JPQL with bound parameters instead of concatenating user strings into queries. Try both entity-returning queries and field-minimal projections.

### Stages 5–6: Go from Database Relationships to Object Associations

Sketch the FKs on paper before adding `@ManyToOne`. When using bidirectional mappings, identify the owning side before mutating collections. Intentionally trigger an FK violation, call `flush`, and observe when the error surfaces. Finally, place `@Version` on an entity subject to concurrent updates to see why "read-then-write" is insufficient under concurrent requests.

### Stages 7–8: Observe SQL First, Then Introduce Spring Data JPA

Enable SQL statement logging and, if available, a query-counting tool. Build an endpoint/list view returning orders with customer names. Compare normal association traversal against fetch joins or DTO projections. Once you understand that path, move CRUD/querying to `JpaRepository` and `@Query`, keeping transactions at the right service layer.

When a repository method returns wrong data or runs slowly, ask in order: **is the mapping right → where is the transaction → is the entity managed → what SQL was generated → how many queries/rows were produced?**

### Stage 9: Place JPA in a System with Realistic Data

Practice schema migrations, add indexes on FKs and appropriate filter columns, and test transactions against a database matching your deployment engine if possible. Write integration tests for critical queries/constraints. Choose transaction sizes and pagination strategies for real data volumes; do not treat annotations as a substitute for inspecting SQL execution plans.

## 10. Mini Project Running Through the Lessons

Build a **customer and order** management application supporting:

1. Creating a customer (name required).
2. Creating a purchase order linked to an existing customer; non-negative total amount.
3. Listing orders by amount range, returning customer names as well.
4. Renaming a customer inside a transaction; verifying data after commit.
5. Fetching a paginated list of orders and inspecting SQL.
6. Testing two concurrent updates on the same versioned customer; describing the conflict result.

Suggested code structure by responsibility:

```text
domain/
    Customer.java
    PurchaseOrder.java
persistence/
    CustomerRepository (or plain JPA DAO)
    PurchaseOrderRepository
service/
    CustomerService
    OrderService
api/
    CustomerController
    OrderController
db/migration/
    V1__create_customer_and_order_tables.sql
```

**Self-explanation questions after each feature:** Which table holds the data? Which entities are managed? Where does the transaction begin/end? Which SQL commands must run? Which associations need loading? Which constraints are checked by the database?

If you can answer these questions regardless of whether plain JPA or Spring Data JPA is used, you have built a solid foundation for advanced topics.

## 11. Misconceptions That Commonly Cause Bugs

| Misconception | Accurate Understanding |
|---|---|
| "Adding `@Entity` automatically saves data." | Annotations only configure mapping; persistence calls and proper transactions are still required. |
| "Having an `id` means the record is committed." | IDs can be assigned before commit; the transaction can still roll back. |
| "`flush()` is the same as `commit()`." | Flush synchronizes SQL within the transaction; commit is what confirms the transaction. |
| "Modifying any entity object makes JPA save it." | Dirty checking works on **managed** entities inside an appropriate context. |
| "`merge` reattaches the old detached object itself." | `merge` returns a managed instance; the original detached reference still needs careful handling. |
| "`FetchType.EAGER` always runs exactly one query." | Eager specifies loading intent, not a guarantee on SQL statement count. |
| "Lazy is always faster." | Misused lazy loading can trigger N+1 queries or out-of-context access failures. |
| "Just put `CascadeType.ALL` on every relationship." | Cascades must follow lifecycle ownership; wrong cascading deletes can destroy data. |
| "Bidirectional relationships auto-sync both objects in memory." | Application code usually must keep both sides consistent; the owning side controls FK changes. |
| "`@Column(nullable=false)` replaces constraints/migrations." | Database constraints and schema management remain vital safeguards and deployment steps. |
| "Sharing one EntityManager across threads saves resources." | EntityManager is not designed for concurrent cross-thread sharing; scope it properly. |
| "Spring Data JPA eliminates the need to understand JPA." | Repositories are an abstraction layer; lifecycles, transactions, fetching, and SQL still remain. |

Be careful when implementing `equals()`, `hashCode()`, and `toString()` on entities, especially with post-persist generated IDs or bidirectional relationships. Auto-generating them across all fields (e.g., via Lombok `@Data`) easily leads to unintended lazy loading, infinite recursion, or hash changes inside collections. For APIs, consider returning DTOs rather than serializing full entity graphs directly to JSON.

## 12. Readiness Checklist Before Advancing to Advanced JPA

Answer in your own words without memorizing definitions:

- Why can `new Customer("An")` and `em.find(Customer.class, id)` differ in how JPA tracks changes?
- Why can `em.flush()` emit SQL yet `rollback()` still discard the changes?
- When `PurchaseOrder.customer` holds the foreign key, which side is the owning side and what name goes in `mappedBy`?
- Under what circumstances can one query fetching 100 orders produce many extra SQL statements?
- Why must the return value of `merge(detached)` be used?
- When two requests edit the same customer concurrently, what does `@Version` help detect?
- When using Spring Data JPA, around which business unit should transactions be scoped?
- When a listing returns slowly, how do you inspect SQL, mappings, indexes, query counts, and row counts to pinpoint the cause?

If unsure, revisit the corresponding stage in section 9 and run a small experiment. The most valuable foundational skill is **predicting entity state and SQL/transaction behavior from Java code**, then verifying it against the database and logs.

## 13. Compact Reference Glossary

```text
ORM                 = Object-Relational Mapping
JPA                 = Java Persistence API (historical, widely used name)
Jakarta Persistence = modern Jakarta persistence specification
JDBC                = Java Database Connectivity
Entity              = object with identity mapped by JPA
EM                  = EntityManager
EMF                 = EntityManagerFactory
PC                  = Persistence Context
PK / FK             = Primary Key / Foreign Key
JPQL                = Jakarta Persistence Query Language
DTO                 = Data Transfer Object
DDL / DML           = Data Definition / Data Manipulation Language
N+1                 = one list load + many related loads
```

**Next steps:** after completing the mini project and being able to explain the glossary above, dive deeper into each branch: entity lifecycle/dirty checking, locking and concurrency, association mapping, high-performance query design, and then Spring Data JPA and production database operations.
