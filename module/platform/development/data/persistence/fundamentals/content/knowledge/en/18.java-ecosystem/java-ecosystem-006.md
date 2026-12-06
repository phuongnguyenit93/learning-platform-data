# Distinguishing the JPA Specification from Implementations Like Hibernate

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish **JPA/Jakarta Persistence as a specification** from **Hibernate ORM as an implementation library (persistence provider)**.
2. Identify the distinct roles of the Jakarta Persistence API, Hibernate ORM, Spring Data JPA, JDBC driver, and database management system.
3. Use standard concepts such as `@Entity`, `EntityManager`, persistence context, JPQL, `@Version`, and transactions without confusing them with Hibernate-specific APIs.
4. Spot where an application depends on a specific provider: extension annotations, HQL, caching, batching, fetch strategies, dialects, and SQL generation behavior.
5. Evaluate portability across providers/DBMSs using **empirical test evidence**, rather than assuming JPA guarantees identical SQL and performance everywhere.
6. Choose proper persistence boundaries in Java and verify N+1 queries, transactions, schema migrations, error handling, and data correctness.

This lesson belongs to the **Java Ecosystem** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module aims to build understanding of durable storage from data models, schemas, queries, and indexes to transactions, isolation, and concurrency. In Java systems, understanding the difference between a **standard contract** and a **concrete implementation** helps design maintainable repositories without hiding query costs, connection errors, security, or data recovery requirements.

## 1. Short Answer: JPA Is the Contract, Hibernate Is One Implementation

**JPA (Java Persistence API)** is the familiar name in the Java ecosystem for the object–relational mapping (ORM) and persistence access standard. In the modern Jakarta EE ecosystem, the official specification name is **Jakarta Persistence**, featuring APIs like `jakarta.persistence.EntityManager`, `jakarta.persistence.Entity`, and `jakarta.persistence.Query`.

**Hibernate ORM** is an ORM implementation that can act as a **Jakarta Persistence provider**. It reads mapping metadata, manages the persistence context, performs dirty checking, generates and sends SQL, coordinates JDBC, and translates between Java objects and database rows.

Put briefly:

- **Jakarta Persistence specification** defines the behaviors and APIs a compliant provider must support.
- **API artifact** supplies the standard interfaces, annotations, and classes compiled against by application code.
- **Provider** such as Hibernate ORM implements those behaviors at runtime.
- **JDBC driver** delivers commands to the database over the specific DBMS protocol.
- **Database** is what actually executes SQL, constraints, transactions, locks, isolation, and durability per configuration.

**You cannot simply add the Jakarta Persistence API artifact and expect persistence to run by itself.** You need a provider and compatible connection/database configuration.

### 1.1. Layer Diagram in an Application

~~~text
                        Java application
                 Controller / business service
                              |
                  Repository / persistence port
                              |
               +--------------+----------------+
               |                               |
          JPA EntityManager              Spring Data JPA
          (standard API)                 (repository convenience layer)
               |                               |
               +---------------+---------------+
                               |
                       Hibernate ORM
                 (Jakarta Persistence provider)
                               |
                       JDBC / JDBC driver
                               |
                  PostgreSQL / MySQL / ...
                               |
                  Tables, indexes, transactions,
                     WAL, durable storage
~~~

The diagram illustrates a stack **choosing Hibernate and Spring Data JPA**. Spring Data JPA is optional, not mandatory: applications can invoke `EntityManager` directly. Applications may also use plain JDBC, jOOQ, MyBatis, or another tool for specific use cases; choosing JPA does not force every data access path through entities.

### 1.2. Role Comparison Table

| Component | Nature | What Does It Define/Provide? | What Does It Not Do on Its Own? |
| --- | --- | --- | --- |
| Jakarta Persistence (JPA) | Standard specification | Mapping, entity lifecycle, `EntityManager`, JPQL, Criteria, lock/version, persistence contract | Not a standalone database or complete SQL engine |
| Jakarta Persistence API artifact | API library | Interfaces, annotations, enums, and types under `jakarta.persistence` | Does not implement the full ORM engine |
| Hibernate ORM | Provider and ORM library | Implements JPA, generates SQL, maps rows, caches/flushes, provides proprietary extensions | Does not replace the DBMS or DB constraints |
| EclipseLink | Another provider | Implements Jakarta Persistence with its own tooling and features | Does not guarantee identical config, extensions, or performance to Hibernate |
| Spring Data JPA | Data access support library | Repository interfaces, query derivation, `JpaRepository`, Spring integration | Not the JPA spec and cannot replace an ORM provider |
| Spring transaction manager | Transaction coordination infra | `@Transactional` boundaries, commit/rollback per config | Does not turn multi-DB writes into one atomic transaction automatically |
| JDBC driver | Java DB communication layer | Connections, statements, bound parameters, data transport | Does not dictate business rules or schemas |
| PostgreSQL/MySQL/... | DBMS | SQL, locking, indexes, WAL/redo, transactions, constraints | Does not automatically enforce invariants outside schemas/transactions |

A common question is: "Does this project use JPA or Hibernate?" In reality, the two are not opposites. A project can **program against the Jakarta Persistence API while selecting Hibernate as its provider**.

## 2. Naming Context: `javax.persistence` vs. `jakarta.persistence`

In older Java projects, JPA 2.x under Java EE used the namespace:

~~~java
import javax.persistence.Entity;
import javax.persistence.EntityManager;
~~~

In modern Jakarta Persistence 3.x releases, the standard namespace became:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.EntityManager;
~~~

This change stems from the transition from Java EE to Jakarta EE. **The two namespaces cannot be mixed arbitrarily within the same stack.** Providers, frameworks, dependencies, and mapping code must align.

For example, upgrading an older Spring Boot/Hibernate app using `javax.persistence` to a `jakarta.persistence` stack requires upgrading multiple dependencies together. Changing only entity imports while keeping an incompatible provider causes bootstrapping failures, missing classes, or unrecognized entities.

Avoid memorizing a fixed version table for every project. Always check **versions of the Jakarta Persistence API, Hibernate ORM, Spring Framework/Boot, and Java runtime** against your stack's compatibility matrix.

## 3. What Belongs to the Standard Jakarta Persistence API?

Representative components:

| Group | Standard API/Annotations | Meaning |
| --- | --- | --- |
| Entity mapping | `@Entity`, `@Table`, `@Id`, `@Column` | Maps classes/fields to relational structures |
| Associations | `@OneToMany`, `@ManyToOne`, `@OneToOne`, `@ManyToMany` | Describes links between entities |
| Keys and ID generation | `@GeneratedValue`, `@SequenceGenerator` | Describes key generation strategies |
| Version control | `@Version`, `LockModeType` | Supports optimistic/pessimistic locking per contract |
| Persistence access | `EntityManagerFactory`, `EntityManager` | Creates contexts, finds, saves, removes, queries entities |
| Queries | JPQL, Criteria API, `TypedQuery`, named/native queries | Expresses queries via object model or SQL |
| Lifecycle | `persist`, `find`, `merge`, `remove`, `flush`, `clear` | Transitions and synchronizes entity states |
| Transactions | `EntityTransaction` for resource-local; JTA integration | Binds operations to transactions |

The specification defines **expected outcomes/behaviors** under standard conditions. It does not force every provider to emit identical SQL, pick the same fetch plan, use the same dirty-checking algorithm, or exhibit identical performance.

### 3.1. A Pure Jakarta Persistence Entity

Suppose PostgreSQL has this table:

~~~sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0),
    status       VARCHAR(32) NOT NULL,
    version      BIGINT NOT NULL DEFAULT 0
);
~~~

Java 17 entity using standard APIs:

~~~java
package com.example.persistence;

import java.math.BigDecimal;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "status", nullable = false, length = 32)
    private String status;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected OrderEntity() {
        // No-arg constructor for the JPA provider.
    }

    public OrderEntity(Long tenantId, BigDecimal totalAmount) {
        this.tenantId = tenantId;
        this.totalAmount = totalAmount;
        this.status = "PENDING";
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void markPaid() {
        this.status = "PAID";
    }
}
~~~

Annotations in this example come from `jakarta.persistence`; the class imports nothing from `org.hibernate.*`. It is **standard mapping code**. Even so, verifying whether the mapping works cleanly on the chosen DB, whether `IDENTITY` fits, whether schema matches, and what SQL is emitted still requires testing against the real provider/DBMS.

`@Version` lets the provider coordinate optimistic locking; when two transactions edit the same entity from a stale version, one may receive a conflict error per contract. The version column **does not** protect external non-ORM UPDATEs if they bypass version checking and incrementing.

### 3.2. `EntityManager` Is an API, Not Hibernate's Proprietary Name

An application can write:

~~~java
OrderEntity order = entityManager.find(
        OrderEntity.class, orderId);

entityManager.persist(new OrderEntity(tenantId, amount));
entityManager.flush();
~~~

These are operations defined by the JPA contract. When Hibernate is the provider, Hibernate implements them; with another provider, the implementation changes while the API called by application code remains `EntityManager`.

Do not infer from this snippet that `persist()` immediately issues INSERT or that `flush()` equals commit. For some ID strategies like `IDENTITY`, the provider may need an early INSERT to obtain the generated ID; for other strategies, SQL may wait until flush. Crucially, **never build business logic on assumptions about SQL execution timing if the contract does not guarantee it**.

## 4. Persistence Context and Entity Lifecycle

A central pillar of JPA is the **persistence context**: where the provider tracks entities currently under management.

Conceptual states:

~~~text
new/transient
      |
      | persist()
      v
managed  <-- find() / query
   |
   | mutate fields of managed entity
   | provider detects changes at an appropriate sync point
   v
flush SQL (not necessarily commit)
   |
   | transaction COMMIT succeeds
   v
changes committed by DB

managed -- detach()/clear()/close context --> detached
managed -- remove() --> removed (deleted upon flush/transaction)
~~~

`managed` means an entity belongs to an active persistence context — **not** that it always matches data just committed by another transaction. Isolation levels, snapshots, and first-level caches affect visible values.

### 4.1. Dirty Checking and Flush

Suppose inside a transaction the application runs:

~~~java
OrderEntity order = entityManager.find(
        OrderEntity.class, 501L);

order.markPaid();
// No call to entityManager.update(order) because JPA has no
// mandatory standard update operation for managed entities.
~~~

The provider can emit an UPDATE during flush if it detects modified state. How the provider stores snapshots, uses bytecode enhancement, or schedules batching is an **implementation detail**.

`flush()` synchronizes pending changes to the DB inside an active transaction, which **can still roll back**. Only `COMMIT` ends the transaction; post-commit durability also depends on WAL/redo, storage infrastructure, and DB settings.

### 4.2. `merge()` Is Not Simply "UPDATE Row"

Given a detached entity, `EntityManager.merge(detached)` returns a **managed instance** whose state is synchronized per JPA merge rules; the original detached argument does not automatically become managed.

Calling `merge()` indiscriminately on large entity graphs can trigger unexpected SELECTs and updates. For use cases editing only a few fields, it is usually better to identify the target row, transaction boundary, and version check explicitly. Nor does a repository method named `save()` **guarantee** executing a single INSERT or UPDATE.

### 4.3. Resource Sharing Limits

`EntityManagerFactory` is designed to be shared and creates `EntityManager` instances. Conversely, an `EntityManager`/persistence context **must not be shared arbitrarily across threads**; its lifecycle is normally bound to a transaction or request per framework/container policy.

A singleton service can be thread-safe if it is stateless and receives a framework-managed `EntityManager` proxy/injection; never assume a manually created `EntityManager` stored in a field can safely be called concurrently by multiple threads.

## 5. How Does JPQL Differ from SQL and HQL?

**JPQL (Jakarta Persistence Query Language)** is the specification's query language; it targets **Java entities and properties** rather than physical table and column names directly.

Example:

~~~java
var query = entityManager.createQuery(
        """
        SELECT o
        FROM OrderEntity o
        WHERE o.tenantId = :tenantId
        ORDER BY o.id DESC
        """,
        OrderEntity.class);

query.setParameter("tenantId", 42L);
query.setMaxResults(20);

var orders = query.getResultList();
~~~

In JPQL, `OrderEntity` is the entity name and `tenantId` is the Java property. Executed under Hibernate, the provider translates it into SQL matching the database dialect. Generated SQL might resemble:

~~~sql
SELECT id, tenant_id, total_amount, status, version
FROM orders
WHERE tenant_id = ?
ORDER BY id DESC
LIMIT ?;
~~~

The SQL above **merely illustrates the idea**. Depending on mappings, provider, dialect, and version, actual SQL may use different syntax, aliases, joins, bindings, and paging strategies.

**HQL (Hibernate Query Language)** is Hibernate's query language. It overlaps heavily with JPQL and can include version-specific extensions. Valid HQL in Hibernate is not guaranteed to be portable JPQL. If provider portability matters, verify that queries stay strictly within standard JPQL.

### 5.1. Native SQL Queries Are Still Part of the JPA Ecosystem

JPA supports native SQL queries. When you need CTEs, window functions, JSONB operators, complex UPDATEs, or PostgreSQL-specific optimizations, choosing native SQL intentionally is completely valid.

~~~java
var rows = entityManager.createNativeQuery(
        """
        SELECT id, total_amount
        FROM orders
        WHERE tenant_id = ?
        ORDER BY id DESC
        LIMIT 20
        """)
    .setParameter(1, 42L)
    .getResultList();
~~~

The API invoking the native query belongs to JPA, yet the **SQL text remains DBMS-dependent**, and object array/scalar results may require custom type handling and mapping. "Running SQL via EntityManager" does not automatically make SQL syntax portable.

### 5.2. DTO Projections Instead of Returning Full Entities

A DTO for an order summary screen:

~~~java
package com.example.persistence;

import java.math.BigDecimal;

public record OrderSummary(Long id, BigDecimal totalAmount) {}
~~~

JPQL supports constructor expressions:

~~~java
var summaries = entityManager.createQuery(
        """
        SELECT new com.example.persistence.OrderSummary(
            o.id, o.totalAmount)
        FROM OrderEntity o
        WHERE o.tenantId = :tenantId
        ORDER BY o.id DESC
        """,
        OrderSummary.class)
    .setParameter("tenantId", tenantId)
    .setMaxResults(20)
    .getResultList();
~~~

This fetches only required fields and prevents serializers from traversing entity associations. When applying it, verify constructor/type mapping, row counts, real SQL, and null handling with your chosen provider. DTOs fit read paths; managed entities fit modifying aggregates through a persistence context.

## 6. Where Does Spring Data JPA Sit?

Spring Data JPA lets you declare interfaces like:

~~~java
package com.example.persistence;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, Long> {

    List<OrderEntity> findTop20ByTenantIdOrderByIdDesc(
            Long tenantId);
}
~~~

Spring Data JPA parses method names or uses `@Query` annotations to generate repository implementations backed by the **JPA provider** underneath. If Hibernate is the provider, Hibernate still generates the final SQL.

Therefore:

- **Spring Data JPA is not the JPA specification.**
- **`JpaRepository` is not a standard Jakarta Persistence API.**
- **Hibernate is not Spring Data JPA.**
- Using `JpaRepository` does not guarantee an endpoint runs only one SQL query or avoids N+1.
- A project using Spring Data JPA can swap providers architecturally if the stack supports it, but must inspect provider-specific assumptions and quirks.

`save()`, query derivation, paging abstractions, and `@EntityGraph` in Spring Data JPA are helpful conveniences. They cut boilerplate, yet SQL counts, flush timing, transaction settings, and fetch costs still need measurement.

### 6.1. `@Transactional` Is a Framework/Transaction-Infrastructure Contract

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PayOrderService {
    private final OrderRepository orders;

    public PayOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void markPaid(Long orderId) {
        OrderEntity order = orders.findById(orderId)
                .orElseThrow();
        order.markPaid();
    }
}
~~~

In a standard Spring transaction manager configuration, the transaction wraps calls routed through the proxy; the ORM provider flushes and commits in integration order. **Jakarta Persistence itself does not define `org.springframework.transaction.annotation.Transactional`**.

Other transaction APIs exist in the ecosystem as well, such as Jakarta Transactions (`jakarta.transaction.Transactional`, JTA). Know which transaction manager your system uses rather than assuming all annotations share identical defaults.

Note: self-invocation under Spring proxies typically bypasses the interceptor; checked exceptions have distinct rollback defaults. Putting `@Transactional` on a method does not turn two separate datasources into a distributed transaction.

## 7. What Does Hibernate Provide Beyond JPA?

A provider can expose proprietary APIs to solve problems not fully standardized or to optimize on a specific stack.

Examples in Hibernate:

| Extension Type | Illustration | Accompanying Cost |
| --- | --- | --- |
| Native API | `org.hibernate.Session`, `SessionFactory` | Source code couples to Hibernate |
| Specialized mapping | `org.hibernate.annotations.BatchSize`, `Filter` | Other providers may ignore or fail on them |
| Extended HQL | Syntax/features outside standard JPQL | Harder to switch providers |
| Batching config | Properties like `hibernate.jdbc.batch_size` | Depends on provider and workload |
| Cache and fetch tuning | Fetch profiles, cache regions, batch/subselect strategies | Must measure consistency, memory, and query count |
| Specialized data types | JSON, arrays, or user-defined types per Hibernate/DBMS | Can couple to both dialect and schema |

Example proprietary annotation:

~~~java
import org.hibernate.annotations.BatchSize;
import jakarta.persistence.OneToMany;

// Placed inside an entity with a properly declared association field:
@OneToMany(mappedBy = "order")
@BatchSize(size = 25)
private java.util.List<OrderItemEntity> items;
~~~

Here `@OneToMany` is standard JPA; `@BatchSize` is a Hibernate extension. Size 25 is an example and not a promise of exactly one SQL query per 25 collections. Inspect actual SQL, caching, accessed relations, and Hibernate's batch-fetch behavior.

You can deliberately access the native API when truly needed:

~~~java
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);
~~~

From this line onward, code depends on the underlying provider supporting unwrapping to a Hibernate `Session`. With another provider, that call can fail. Portability is no longer "just swap dependencies" — dependent code must be rewritten.

### 7.1. Using Extensions Does Not Mean Bad Design

Real-world applications sometimes need provider-specific features to hit requirements:

- Large batches or fine-grained fetch control.
- DBMS-specific JSON/array storage.
- Full-text search or specialized query features.
- Bulk operations, stateless processing, or caching for specialized workloads.

When an extension is justified, **isolate it inside the persistence adapter**, document the dependency, and write integration tests. Do not force domain services to import `Session` or proprietary annotations for a minor repository optimization.

## 8. Things the JPA Specification Does Not Eliminate

### 8.1. SQL and Execution Plans Still Have Real Costs

A short JPQL query can trigger many SQL statements. Example:

~~~java
var orders = entityManager.createQuery(
        "SELECT o FROM OrderEntity o WHERE o.tenantId = :tenant",
        OrderEntity.class)
    .setParameter("tenant", 42L)
    .getResultList();

for (OrderEntity order : orders) {
    // If items is an uninitialized LAZY collection, access can
    // trigger an extra SQL query per order.
    int itemCount = order.getItems().size();
}
~~~

If the initial query fetches N orders and each collection access issues a separate SELECT, the system incurs **N+1 queries**. Actual counts can vary thanks to caching, batch fetching, fetch joins, or provider strategies. Never guess by intuition; count real SQL statements in an integration test.

A `@ManyToOne` association defaults to **EAGER** in JPA; `@OneToMany` defaults to **LAZY**. That does not mean EAGER is guaranteed to execute as one SQL JOIN, nor that LAZY can never be loaded early. Fetch strategies are semantic hints to evaluate alongside mappings and the provider.

Fixes for N+1 by use case: DTO projections, controlled join fetch, entity graphs, batch fetching, or two-step queries by ID list. Be careful with **collection JOIN FETCH plus pagination**: SQL results multiply rows and providers may warn or paginate in memory under certain configs.

### 8.2. Transactions and Isolation Are Still Enforced by the Runtime/DBMS

JPA supports entity lifecycles and lock modes, while transaction isolation, row locks, deadlocks, MVCC, and durability remain the responsibility of the transaction environment and DBMS.

For instance, **READ COMMITTED** in PostgreSQL lets two ordinary SELECTs inside one transaction observe different snapshots if another transaction commits in between. Using `EntityManager` does not turn those SELECTs into a fixed snapshot.

A JPA transaction hitting `OptimisticLockException` or another transaction error may have to roll back and retry the **entire business operation** in a fresh transaction. Calls to external systems do not roll back alongside the database.

### 8.3. Schemas and Migrations Are Not Automatically "Right" Because of Annotations

In development, a provider can generate or validate schemas from mappings. In production, however, table/column/index changes, constraints, data migrations, and rollback paths require a controlled process.

JPA example:

~~~java
@Column(name = "total_amount", nullable = false, precision = 14, scale = 2)
private BigDecimal totalAmount;
~~~

This describes the mapping and can guide schema generation, yet **does not replace**:

- Real constraints in the database.
- Ordered migrations compatible with running code versions.
- Indexes tailored to real workloads and queries.
- Verification of data types, collations, timezones, and sequences/identities.
- Backups, restores, and security policies.

Tools like Flyway or Liquibase typically manage migrations; they are **not part of the JPA specification**. Never enable automatic schema alteration in production simply because new entity annotations were committed.

### 8.4. JDBC Connections and Resources Still Exist

Hibernate borrows connections from a datasource/pool and sends SQL via JDBC. Long JPA calls, long transactions, or serializing lazy entities can hold DB resources and exhaust the pool.

A connection pool (such as HikariCP) is distinct from the ORM. Hibernate does not eliminate connect timeouts, query timeouts, deadlocks, transaction timeouts, leaks, or ambiguous commit outcomes. Inspect pool settings, transaction manager configuration, and failure modes.

## 9. When to Code to Standard JPA vs. Hibernate-Specific Features?

Use this decision framework:

1. **Start from business requirements:** does the system need simple CRUD, relational aggregates, analytical queries, or bulk processing?
2. **Choose the least coupled API sufficient for the job:** standard `EntityManager` and JPQL suit CRUD paths with entity lifecycles.
3. **Measure real costs:** SQL count, row counts, execution plans, p95/p99 latency, memory, connection hold time, and write throughput.
4. **If a proprietary extension is needed**, identify the gain and isolate it: mapping, repository adapter, query helper, or DB-specific module.
5. **Document migration/provider contracts:** if switching Hibernate to another provider, what must be rewritten? If switching PostgreSQL to another DB, which native SQL/indexes change?
6. **Test transactions and failures:** `@Version`, concurrent updates, lazy loading, rollbacks, deadlocks, retries, and ambiguous COMMIT outcomes.
7. **Prioritize correctness:** enforce critical invariants via atomic SQL/DB constraints rather than assuming the ORM protects every concurrency edge case.

For example, a catalog service might use JPA for entities and Spring Data JPA repositories, while an analytics report over tens of millions of rows uses hand-tuned SQL, projections, or a dedicated pipeline. Both can coexist behind **a clean persistence boundary**.

### 9.1. Portability Has Multiple Levels

| Level | Examples | Migration Risk Level |
| --- | --- | --- |
| Java source using standard annotations/APIs | `@Entity`, `EntityManager.find()`, basic JPQL | Usually lower provider coupling |
| Provider features | `@BatchSize`, `Session`, HQL extensions | Must inspect and possibly rewrite |
| Behavior/performance | Flush timing, fetch strategies, batching, caching | Can shift even when source compiles |
| SQL/dialect | `jsonb`, upserts, window functions, sequences/identities | Depends on DBMS, dialect, and version |
| Data semantics | Isolation, deadlocks, locking, timestamps, collations | Must test on real DB |
| Operations | Migrations, backups, driver timeouts, pools, replicas | Depends on infrastructure and config |

**API portability does not imply performance or operational portability.** An application may compile and run on another provider yet run slower or exhibit different query and locking behavior in edge cases.

## 10. Java SE and Container-Managed Transactions: Two Deployment Models

Outside Spring, JPA is also used directly in Java SE or Jakarta EE containers.

Conceptual example for **resource-local transactions** in Java SE:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public final class ExampleApplication {
    public static void main(String[] args) {
        // Assumes persistence unit "shop-pu" is configured
        // with a compatible provider and valid DB connection.
        try (EntityManagerFactory emf =
                     Persistence.createEntityManagerFactory("shop-pu")) {

            EntityManager em = emf.createEntityManager();
            try {
                EntityTransaction tx = em.getTransaction();
                try {
                    tx.begin();
                    em.persist(new OrderEntity(42L,
                            new java.math.BigDecimal("250000.00")));
                    tx.commit();
                } catch (RuntimeException failure) {
                    if (tx.isActive()) {
                        try {
                            tx.rollback();
                        } catch (RuntimeException rollbackFailure) {
                            failure.addSuppressed(rollbackFailure);
                        }
                    }
                    throw failure;
                }
            } finally {
                em.close();
            }
        }
    }
}
~~~

This example targets stacks where `EntityManagerFactory` implements `AutoCloseable`; on older versions, close the factory via `close()` in `finally`. To run across more JPA versions, `try/finally` works for the factory too. This demonstrates API usage **without including persistence unit XML, JDBC driver, or connection settings**.

In Spring/Jakarta EE container-managed transactions, avoid calling `em.getTransaction()` and `commit()` manually on a container-managed entity manager. Let the transaction manager own commit/rollback boundaries to avoid conflicting coordination.

### 10.1. Commit Errors Can Have Unknown Outcomes

If the connection drops during `commit()`, the client may receive no reply even though the DB committed. Never retry order creation with a new business key without idempotency. An ORM specification does not replace request keys, UNIQUE constraints, and database reconciliation.

## 11. Verification Workflow: Are You Really Using Standard JPA?

In a real Java project, you can check:

1. **Inspect imports and dependencies:** `jakarta.persistence.*` or `javax.persistence.*`? Is `org.hibernate.*` used outside the persistence adapter?
2. **Confirm provider at startup:** is the framework booting Hibernate, EclipseLink, or another implementation? Does its version match the Jakarta Persistence API?
3. **Capture real SQL:** enable SQL statistics/logging in tests; check which `persist`, flush, lazy load, or repository method generates extra SQL.
4. **Test queries by workload:** small vs. large tenant data, cold vs. warm caches, multi-row reads, and contended writes.
5. **Measure on the DB:** on PostgreSQL, run `EXPLAIN (ANALYZE, BUFFERS)` on real SQL and check index conditions, sorts, row counts, and I/O.
6. **Test optimistic locking:** have two transactions read the same `@Version` entity and update concurrently; verify conflict detection and no lost updates.
7. **Test rollback paths:** constraint violations, deadlocks, ambiguous COMMIT outcomes, transaction timeouts, and connection pool exhaustion.
8. **Check migrations:** do mappings match the deployed schema, do constraints and indexes truly exist, and can old/new code run together during rollout?
9. **If planning a provider switch:** run the same integration suite, catalog extension usages, and evaluate semantic and query-plan differences before committing.

Do not define "using standard JPA" merely by the absence of Hibernate imports in one class. Configurations, query extensions, annotations, native SQL, provider hints, and schema dialects elsewhere can still create coupling.

## 12. Common Misconceptions

**"JPA is a full ORM framework like Hibernate."** JPA/Jakarta Persistence is a specification and API; Hibernate is an implementation.

**"Spring Data JPA is Hibernate."** Spring Data JPA provides repository support, whereas Hibernate is a provider often used underneath; they serve different roles.

**"You have to pick either JPA or Hibernate."** An application can code to the JPA API backed by the Hibernate provider.

**"Just replacing `javax` with `jakarta` completes the upgrade."** You must verify compatible provider, framework, dependencies, and runtime.

**"Writing JPQL means you don't need to understand SQL."** The provider still emits SQL and the DB still executes joins, indexes, sorts, locks, and transactions.

**"One repository method always equals one SQL statement."** Lazy loading, cascades, flushes, and fetch strategies can emit extra SQL.

**"Setting `@OneToMany(fetch = EAGER)` always fixes N+1."** EAGER does not guarantee a single JOIN or single SQL query; it can cause over-fetching.

**"`entityManager.flush()` means a durable commit."** Flush syncs state to the DB inside a transaction; it can still roll back.

**"`@Version` protects every UPDATE across the system."** Non-ORM write paths must follow the same version/constraint rules to preserve invariants.

**"Using JPA means switching PostgreSQL to MySQL needs no testing."** Dialects, native SQL, isolation, sequences, types, and performance can differ.

**"Annotations replace migrations."** Production schemas need controlled change processes, constraint verification, and recovery plans.

**"Using a Hibernate extension violates architecture."** Extensions can be sensible when gains are measured, isolated, and explicitly documented.

## 13. Practice Exercises

**Exercise 1 — Identify the layers.** Classify `@Entity`, `EntityManager`, `JpaRepository`, `Session`, `PreparedStatement`, and `PostgreSQL` into Jakarta Persistence API, Hibernate-specific API, Spring Data, JDBC, or DBMS. Explain their roles and relationships.

**Exercise 2 — Check imports.** A Spring project has entities using `javax.persistence.Entity` while the rest upgrades to a Jakarta Persistence 3.x stack. Why might mappings fail to register? List dependencies/versions to align and propose a safe migration step.

**Exercise 3 — Distinguish API from execution.** Write an entity with `@Id`, `@Column`, and `@Version`, then run two transactions updating the same row. Observe optimistic locking conflicts on your provider. Explain why errors may surface at flush or commit rather than on the setter call.

**Exercise 4 — Read query costs.** Create an `OrderEntity` with `@OneToMany` to `OrderItemEntity`; load 20 orders and call `items.size()` in a loop. Count SQL queries with default config and compare against a DTO projection or batch fetching. Never assume query counts without measuring.

**Exercise 5 — Portability.** A repository uses standard JPQL, except the search screen uses HQL extensions and PostgreSQL JSONB operators. Build a table comparing what must be checked/edited if switching providers vs. switching DBMSs. Why do the two migrations carry different risks?

**Exercise 6 — Choose tools.** For three use cases — simple entity management, a multi-million-row report, and conditional stock deduction — pick JPA entity lifecycle, DTO/native SQL, or atomic JDBC SQL as needed. State transaction boundaries, indexes to measure, and invariants to protect.

## Remember

**Jakarta Persistence (JPA) is a specification and API; Hibernate ORM is an implementation library that can act as a persistence provider; Spring Data JPA is a higher-level repository support library.** Coding to `EntityManager`, entity mappings, and JPQL reduces proprietary API coupling, yet never removes dependence on the database, real SQL, transactions, caching, migrations, or provider-specific behaviors.

When designing Java persistence, choose abstractions per use case, isolate extensions when needed, verify SQL and performance on a real DB, protect data with appropriate transactions/constraints/locking, and handle commit outcomes and connection errors at proper business boundaries.
