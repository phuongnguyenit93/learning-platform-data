# Atomicity limits when updating multiple data sources

A use case writes an order into database A and reserves stock in database B. Both repositories work properly; each database supports transactions. However, if B commits and then A fails, the system can reserve stock for an order that does not exist. Two transactions working correctly in their own places do not automatically form a single atomic transaction for the entire use case.

In Spring Data JPA, configuring multiple data sources places repositories into the right persistence units and selects the right transaction managers. It does not automatically coordinate commits across sources. You must identify which resources actually join the same transaction, which steps can commit independently, and what the system does when only part of the work completes.

This lesson uses Spring Framework 6.2, Spring Data JPA 3.5, Java 17+, and JPA with `jakarta.persistence`. The experimental setup uses two local `JpaTransactionManager` beans, each managing an `EntityManagerFactory` pointing to a separate database. This model must be distinguished from JTA/XA and from eventual-consistency workflows.

## 1. Atomicity must be tied to a concrete scope

Transaction atomicity means changes belonging to that transaction are accepted together or canceled together per the resource and transaction manager mechanics. You cannot generalize this scope simply because multiple statements sit inside the same Java method.

| Case | What to determine |
| --- | --- |
| Two tables in the same database transaction | Can commit/roll back together within that database's scope |
| Two schemas on the same server | Do they really share the same transaction and does the database support that operation? |
| Two connections to the same URL | Must not be assumed to share the same transaction |
| Two persistence units with two local managers | Each manager has its own resource boundary |
| Multiple XA resources in one JTA transaction | Needs a coordinator and resources configured to participate together |
| Database alongside an HTTP call | JPA transactions do not automatically encompass HTTP side effects |

A business invariant might be: "Every confirmed order must have exactly one corresponding stock reservation." If that invariant spans two databases, A's local transaction alone cannot protect the entire condition.

Also distinguish the requirement "intermediate state must never be observable" from "a pending state may appear, after which the system must complete or compensate." The two requirements lead to different data structures, APIs, and operations.

## 2. JpaTransactionManager has resource limits

`JpaTransactionManager` fits transactional access through a single `EntityManagerFactory`. For multiple transactional resources to participate in one transaction, Spring describes coordinating via JTA with a matching provider setup. [Spring Framework: JpaTransactionManager](https://docs.spring.io/spring-framework/docs/6.0.0/javadoc-api/org/springframework/orm/jpa/JpaTransactionManager.html)

A JPA manager can also coordinate JDBC access on the same datasource given matching configuration and connection retrieval. That does not mean it arbitrarily covers every other datasource in the application.

Suppose there are two independent configuration chains:

```text
SalesOrderRepository
        |
        v
ordersEntityManagerFactory
        |
        v
ordersDataSource -> Database A
        ^
        |
ordersTransactionManager

StockReservationRepository
        |
        v
inventoryEntityManagerFactory
        |
        v
inventoryDataSource -> Database B
        ^
        |
inventoryTransactionManager
```

One thread can perform work against both chains. Being on the same thread, same request, or same application context does not create a coordinator for both commits.

`@Primary` only helps resolve the default bean in Spring's context; it does not turn the chosen manager into a coordinator across all databases. Similarly, a bean named `transactionManager` is not a sign of a global transaction.

## 3. Selecting the right manager differs from coordinating managers

Spring lets you pick a transaction manager by bean name or qualifier in `@Transactional`. [Spring Framework: Multiple Transaction Managers](https://docs.spring.io/spring/reference/6.2/data-access/transaction/declarative/annotations.html)

```java
@Transactional(transactionManager = "ordersTransactionManager")
public void updateOrder() {
    // Giao dịch được điều khiển bởi manager của orders.
}
```

This declaration selects the manager for the method boundary. It does not enlist `inventoryTransactionManager` into a shared transaction.

Repositories also must be bound to the right `EntityManagerFactory` and manager. With Java configuration, the matching attributes are `entityManagerFactoryRef` and `transactionManagerRef` on `@EnableJpaRepositories`. [Spring Data JPA: repository configuration](https://docs.spring.io/spring-data/jpa/reference/repositories/create-instances.html)

Example mapping two repository groups once the EMFs are already configured with the right datasources:

```java
@Configuration
@EnableJpaRepositories(
    basePackageClasses = SalesOrderRepository.class,
    entityManagerFactoryRef = "ordersEntityManagerFactory",
    transactionManagerRef = "ordersTransactionManager"
)
class OrdersRepositoryConfiguration {
}
```

```java
@Configuration
@EnableJpaRepositories(
    basePackageClasses = StockReservationRepository.class,
    entityManagerFactoryRef = "inventoryEntityManagerFactory",
    transactionManagerRef = "inventoryTransactionManager"
)
class InventoryRepositoryConfiguration {
}
```

The annotations belong to `org.springframework.context.annotation.Configuration` and `org.springframework.data.jpa.repository.config.EnableJpaRepositories`. The two marker repositories must reside in separate packages, such as `com.example.multidb.orders` and `com.example.multidb.inventory`, to avoid cross-scanning.

Two local managers can be created from the two EMFs:

```java
@Bean("ordersTransactionManager")
PlatformTransactionManager ordersTransactionManager(
        @Qualifier("ordersEntityManagerFactory") EntityManagerFactory emf) {
    return new JpaTransactionManager(emf);
}

@Bean("inventoryTransactionManager")
PlatformTransactionManager inventoryTransactionManager(
        @Qualifier("inventoryEntityManagerFactory") EntityManagerFactory emf) {
    return new JpaTransactionManager(emf);
}
```

The types are `jakarta.persistence.EntityManagerFactory`, `org.springframework.orm.jpa.JpaTransactionManager`, `org.springframework.transaction.PlatformTransactionManager`, plus Spring's `@Bean` and `@Qualifier`. This is the manager-wiring piece; each EMF still needs its own datasource, entity scan, and provider settings.

Correct wiring prevents writing to the wrong database. Even after wiring everything right, the atomicity limits of two local transactions remain.

## 4. Experimenting with a partial commit

### 4.1. Conditions of the example

Prepare two independent test databases and two resource-local EMFs per the diagram above. The orders EMF manages only order entities; the inventory EMF manages only inventory entities. Each datasource has privileges and schemas matching its entities.

The example writes only one order and one stock reservation, without implementing a full inventory algorithm. The same `operationId` is used to correlate both records. Holding a business ID as a value aids matching across sources; it is not a cross-persistence-unit JPA relationship.

### 4.2. Orders entity and repository

```java
package com.example.multidb.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.UUID;

@Entity
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    private UUID operationId;

    @Column(nullable = false)
    private String status;

    @Version
    private Long revision;

    protected SalesOrder() {
    }

    public SalesOrder(UUID operationId) {
        this.operationId = operationId;
        this.status = "PENDING";
    }

    public UUID getOperationId() { return operationId; }
    public String getStatus() { return status; }
}
```

```java
package com.example.multidb.orders;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, UUID> {
}
```

### 4.3. Inventory entity and repository

```java
package com.example.multidb.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.UUID;

@Entity
@Table(name = "stock_reservation")
public class StockReservation {

    @Id
    private UUID operationId;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Version
    private Long revision;

    protected StockReservation() {
    }

    public StockReservation(UUID operationId, String sku, int quantity) {
        this.operationId = operationId;
        this.sku = sku;
        this.quantity = quantity;
    }

    public UUID getOperationId() { return operationId; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
}
```

```java
package com.example.multidb.inventory;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface StockReservationRepository
        extends JpaRepository<StockReservation, UUID> {
}
```

A wrapper-type `revision` starting as null lets Spring Data recognize new entities via its default version strategy when the ID is application-assigned. Each entity's version only guards concurrent updates at that source; it does not create a shared optimistic lock across the two-database use case.

### 4.4. Driving two local transactions explicitly

Using `TransactionTemplate` makes each manager's scope clear without mixing in self-invocation issues. The following method deliberately throws an error after the inventory source has committed:

```java
package com.example.multidb.service;

import com.example.multidb.inventory.StockReservation;
import com.example.multidb.inventory.StockReservationRepository;
import com.example.multidb.orders.SalesOrder;
import com.example.multidb.orders.SalesOrderRepository;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class LocalDualWriteDemo {

    private final SalesOrderRepository orders;
    private final StockReservationRepository reservations;
    private final TransactionTemplate ordersTx;
    private final TransactionTemplate inventoryTx;

    public LocalDualWriteDemo(
            SalesOrderRepository orders,
            StockReservationRepository reservations,
            @Qualifier("ordersTransactionManager")
                PlatformTransactionManager ordersManager,
            @Qualifier("inventoryTransactionManager")
                PlatformTransactionManager inventoryManager) {
        this.orders = orders;
        this.reservations = reservations;
        this.ordersTx = new TransactionTemplate(ordersManager);
        this.inventoryTx = new TransactionTemplate(inventoryManager);
    }

    public void demonstratePartialCommit(UUID operationId) {
        ordersTx.executeWithoutResult(orderStatus -> {
            orders.saveAndFlush(new SalesOrder(operationId));

            inventoryTx.executeWithoutResult(inventoryStatus -> {
                reservations.saveAndFlush(new StockReservation(
                    operationId, "SKU-17", 2));
            });

            throw new IllegalStateException(
                "Lỗi thực nghiệm sau commit inventory");
        });
    }
}
```

Call from outside with no wrapping outer transaction. Both templates use different managers and independent local resources. Expected sequence:

```text
ordersTx bắt đầu
    |
    +-- Ghi đơn hàng vào A, chưa commit A
    |
    +-- inventoryTx bắt đầu
    |       |
    |       +-- Ghi giữ hàng vào B
    |       |
    |       +-- COMMIT B thành công
    |
    +-- Ném IllegalStateException
    |
    +-- ROLLBACK A
```

After the call, re-read using a fresh transaction on each source:

| Source | Expected state |
| --- | --- |
| Orders A | No order with that operation ID |
| Inventory B | Stock reservation record exists with that operation ID |

This outcome is accurate for each local transaction's scope, yet fails the atomicity requirement of the entire use case. `saveAndFlush()` on A only sends SQL inside transaction A; it does not commit A and cannot create the ability to roll back an already-completed commit on B.

If you reverse the order to commit A first and then write B, the inconsistency direction reverses too: an order can exist without a stock reservation. Choosing which side commits first does not eliminate the failure window; it merely selects which partial state can appear.

### 4.5. Using annotations does not change this nature

An orders service with `@Transactional("ordersTransactionManager")` calling an inventory bean with `@Transactional("inventoryTransactionManager")` must likewise be understood through actual managers and resources. Do not infer that `REQUIRED` propagation merges all managers into a single global transaction.

`REQUIRED` applies within the transaction mechanism managed by the selected manager. A local inventory transaction can still complete independently even if invoked in the middle of an open orders transaction.

When investigating, trace managers, EMFs, datasources, and commit points rather than counting how many `@Transactional` annotations appear in the call chain.

## 5. Approaches commonly mistaken for creating atomicity

### 5.1. Wrapping an extra annotation on an outer method

```java
@Transactional("ordersTransactionManager")
public void placeOrder() {
    // Gọi repository của orders và inventory.
}
```

An outer annotation does not absorb every repository's transaction into a shared commit decision. An inventory repository configured with its own manager can still open and complete work for that source. You must know repository wiring, not just the outer service manager.

### 5.2. Adding rollbackFor or calling setRollbackOnly

`rollbackFor` alters rollback-marking rules for the applied transaction. `setRollbackOnly()` marks the corresponding transaction not to commit. Neither has the ability to rewind a different source's already-committed transaction.

If an exception fires before B commits and goes uncaught, both paths might roll back together in one test run. That does not prove full atomicity: you must also test the case where B committed before A failed.

### 5.3. Using REQUIRES_NEW or NESTED

`REQUIRES_NEW` intentionally creates an independent transaction boundary under its manager, so it is not a way to merge two writes into one shared commit. Even with a single datasource, a committed inner transaction remains when the outer transaction rolls back.

`NESTED` involves nested/savepoint mechanisms when supported by the manager and resource. A savepoint on connection A cannot roll back an already-committed connection B. You should also not assume JPA supports full nested-transaction semantics for entity state.

### 5.4. Flushing both first before committing

Flushing can surface certain SQL errors early, yet constraint checks or connection failures can still happen at commit. After the first side's commit succeeds, the second side's commit can still fail.

A manual loop calling `commit(A)` then `commit(B)` shares this exact gap. Reordering commits, catching exceptions, or trying to roll back the other side does not turn it into an atomic commit protocol.

### 5.5. Synchronizing a code block or running on the same thread

`synchronized` can coordinate threads within one process at the Java lock scope. It does not preserve transactional intent if the process stops and does not coordinate other instances or commits of two databases.

Sharing one thread lets infrastructure bind resources to context, yet is not proof that resources share a coordinator. Atomicity depends on the transaction protocol, not on two statements sitting next to each other in code.

## 6. When can a single database transaction be used?

Before choosing a distributed solution, verify whether the data truly needs to reside in two independent resources. If both tables belong to the same business boundary and can live in the same database transaction, a single write source can simplify invariants substantially.

A DBMS may support updating multiple schemas or databases within one connection/transaction under specific rules. Yet that must be verified against the DBMS, topology, and how the application acquires connections. Two datasources pointing to the same server do not automatically qualify.

If using JPA and JDBC on the same datasource, acquire connections through the manager-supported mechanism so they genuinely participate together. Opening a fresh connection separately can create an isolated transaction even with the same URL.

Do not split data across two sources and then expect service-layer annotations to restore all properties of a single database transaction. Data boundaries are a decision directly affecting consistency requirements the application must handle itself.

## 7. JTA/XA: coordinating multiple resources in one transaction

If requirements demand a shared commit decision and resources support it, JTA with XA is one coordination path. Spring requires XA-capable pools/resources, integration with a coordinator, and EMFs configured to join JTA. Simply renaming manager beans is insufficient. [Spring Framework: JPA with JTA](https://docs.spring.io/spring-framework/reference/6.2/data-access/orm/jpa.html)

Conceptual model:

```text
Một transaction JTA
        |
        v
Coordinator
        |
        +-- XA resource A
        |
        +-- XA resource B
```

Conceptually, a two-phase commit protocol consists of a prepare phase across resources and a commit/rollback decision phase by the coordinator. Resources participate in that shared decision, instead of the application committing two local transactions sequentially.

Spring Boot can integrate a JTA environment and promote properly configured components to participate in distributed transactions. Exact auto-configuration support depends on versions and deployment environments; follow the documentation for your stack. [Spring Boot: Distributed Transactions With JTA](https://docs.spring.io/spring-boot/reference/io/jta.html)

### 7.1. What must be verified for an XA setup

- Are all mandatory resources truly XA-capable and enlisted in the same transaction?
- Do repositories and EMFs use JTA mode properly, or is one source still committing resource-locally?
- Does the coordinator persist needed recovery info and can it resume after restart?
- How does the system handle heuristic/in-doubt transactions, timeouts, and coordinator failures?
- Does the coordinated scope cover all side effects needing protection?

These points belong to operational viability, not a config checklist inferable from `@Transactional`.

### 7.2. XA does not eliminate other limits

Resources may hold locks or prepared states while awaiting decisions, affecting availability during failures. Test recovery paths, not only happy paths. In-doubt states and coordinator exception handling must also be recognized operationally.

JTA/XA also does not automatically cover arbitrary HTTP APIs, sent emails, or written files. A shared commit protocol for A and B does not mean everything invoked inside the method is a participating resource.

Furthermore, atomicity and isolation are different properties. Do not infer from "a single commit decision" that external readers see a global snapshot across arbitrary queries. Read and isolation requirements still require stack-specific design.

## 8. Eventual consistency: accepting multiple commits and managing progress

If data must live in independent sources and distributed transactions are not chosen, organize the use case into stateful steps. This changes the business contract: intermediate states may exist, yet the system must have ways to complete, retry, or compensate.

Example order moving through states:

```text
PENDING_STOCK
      |
      +-- Giữ hàng thành công --> CONFIRMED
      |
      +-- Không đủ hàng ------> REJECTED
      |
      +-- Chưa rõ kết quả ----> Chờ xác minh / thử lại có kiểm soát
```

The API must not return "confirmed" when it has only committed a `PENDING_STOCK` order. Users and downstream components must understand the pending state and conditions for advancing to the next step.

### 8.1. Persisting intent with an outbox at the initiating source

One design writes inside transaction A:

```text
Database A, transaction cục bộ
    |
    +-- INSERT đơn hàng PENDING_STOCK
    |
    +-- INSERT yêu cầu giữ hàng vào outbox
    |
    v
Commit cùng nhau
```

A worker or relay reads committed requests and sends them to inventory. B processes inside B's local transaction and records results per contract. Results flow back to A to update the order.

The outbox protects persisting data and emission intent together inside source A. It does not turn updating B into part of transaction A. The gap between committing A and processing B still exists, yet becomes a persisted state recoverable from data rather than a step living solely on the call stack.

An in-memory-only event or `AFTER_COMMIT` callback does not replace an outbox record. The process can stop after commit yet before the callback. If intent must coexist with the order, write it inside the initiating transaction.

### 8.2. Handling duplicates with stable business keys

A relay may deliver successfully and stop before marking completion. On recovery, the same request may be resent. Inventory needs a way to recognize that the reservation request for that operation was already processed.

`operationId` in the example is a starting point for correlation. A real design must define keys per business scope: does one operation have one reservation, multiple reservation lines, or multiple adjustments? Unique constraints must reflect that exact scope.

When storing processed markers and inventory changes together in B, commit both atomically inside transaction B. Marking success first and reserving stock in a separate transaction still allows failures between steps to lose work.

Retries must preserve the exact same key for the same processing intent. Generating a fresh UUID on every retry defeats deduplication based on the original UUID.

### 8.3. Timeouts do not prove rollback at the other source

Suppose B committed yet the response back to A was lost. A sees a timeout; B may already have reserved stock. Retrying without idempotency can double-reserve stock. Compensating blindly without checking can cancel an outcome still needed.

Provide a way to query or re-process by operation ID to determine the outcome. A `UNKNOWN` or `PENDING_CONFIRMATION` state can be more truthful than a definitive failure state when proof is absent.

Connection errors at commit time must also be distinguished from errors where the database confirmed rollback. Application exceptions do not always reveal final state on remote resources.

## 9. Business compensation differs from database rollback

In the experiment, B committed the stock reservation while A rolled back the order. A compensating action might release that reservation via a new transaction on B.

```text
B đã commit RESERVATION_CREATED
        |
        v
Quy trình xác định cần hủy
        |
        v
Transaction mới ở B: RESERVATION_RELEASED
```

This is not rewinding old transaction B. Other processes may already have read the record or taken next steps. Compensating actions must inspect current state and business rules.

For example, if goods already moved to physical shipping, deleting a reservation row does not restore the original state. Another workflow may be required. Calling every compensation a "rollback" easily obscures this difference.

Compensation itself can also time out or fail. Therefore, designs must persist pending-compensation states, retry idempotently, and provide escalation for cases that cannot finish automatically. A `catch` block calling an undo function once is insufficient to guarantee crash recovery.

If using a saga to orchestrate steps, specify:

- Which step commits on which source and produces which state.
- Conditions for advancing, halting, or switching to compensation.
- Identifying keys so retries do not duplicate side effects.
- Durable state enabling resumption after restart.
- Rules when a late response arrives after compensation already began.

A saga does not provide the same semantics as a global database transaction. It manages a multi-transaction workflow and the intermediate states observable between them.

## 10. Choosing solutions from invariants, not annotations

| Requirement or condition | Approaches to consider | Limits to recognize clearly |
| --- | --- | --- |
| Tables can share a single database transaction | Place within the same write-source boundary and manager | Verify connection handling and DBMS capabilities |
| Mandatory joint commit, supported resources, operational readiness | JTA/XA with coordinator | Coordination overhead, in-doubt states, and recovery |
| Pending states acceptable, recovery needed across sources | Outbox and stateful processing workflows | No instantaneous atomicity between A and B |
| Multiple steps may require reversing business effects | Saga and compensating actions | Compensation has its own semantics and can fail |
| Second dataset is a rebuildable copy | Single source of truth, syncing or rebuilding the copy | Replication lag and read quality must be specified |

A replica serving search or reporting does not necessarily need to commit together with the primary source. However, if the second source enforces a mandatory invariant, you cannot ignore its failures and treat the use case as fully successful.

Clarify what system users are allowed to see while waiting. If data in A is used for immediate shipping, `PENDING_STOCK` must block shipping before proper confirmation arrives. Adding a status field that consumers ignore leaves the invariant unprotected.

## 11. Testing atomicity using actual persisted states

### 11.1. Reading each source with a fresh transaction

Do not use data still sitting in the failed operation's persistence context to conclude database state. Once the write boundary finishes, open a new transaction with the right manager for each source and re-read.

Tests must also not pre-open an encompassing transaction that alters the example's scope. `@DataJpaTest`, a `@Transactional` annotation on the test, or automatic datasource replacement can alter the topology away from the two-source setup under test.

### 11.2. Test reproducing partial commit

The test below requires a working app configured with both EMFs, both managers, and the example beans. The class has no `@Transactional` on the class or methods.

```java
package com.example.multidb;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.multidb.inventory.StockReservationRepository;
import com.example.multidb.orders.SalesOrderRepository;
import com.example.multidb.service.LocalDualWriteDemo;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class MultipleSourcesAtomicityTest {

    @Autowired LocalDualWriteDemo demo;
    @Autowired SalesOrderRepository orders;
    @Autowired StockReservationRepository reservations;

    @Autowired
    @Qualifier("ordersTransactionManager")
    PlatformTransactionManager ordersManager;

    @Autowired
    @Qualifier("inventoryTransactionManager")
    PlatformTransactionManager inventoryManager;

    @Test
    void inventoryCommitSurvivesOrdersRollback() {
        UUID operationId = UUID.randomUUID();
        TransactionTemplate ordersTx = new TransactionTemplate(ordersManager);
        TransactionTemplate inventoryTx =
            new TransactionTemplate(inventoryManager);

        try {
            assertThatThrownBy(() -> demo.demonstratePartialCommit(operationId))
                .isInstanceOf(IllegalStateException.class);

            Boolean orderExists = ordersTx.execute(status ->
                orders.existsById(operationId));
            Boolean reservationExists = inventoryTx.execute(status ->
                reservations.existsById(operationId));

            assertThat(orderExists).isFalse();
            assertThat(reservationExists).isTrue();
        } finally {
            inventoryTx.executeWithoutResult(status ->
                reservations.deleteById(operationId));
            ordersTx.executeWithoutResult(status ->
                orders.deleteById(operationId));
        }
    }
}
```

The `finally` block cleans up fixtures using each source's own transaction, not as a production compensation algorithm. The expected test outcome is demonstrating the limits of two local transactions, not verifying the system satisfies ordering invariants.

If the test unexpectedly sees both rows roll back, check whether the environment truly uses two independent local managers, whether a wrapping test transaction exists, and whether both repositories were mistakenly bound to one EMF. A test running on a simplified topology misrepresenting production does not prove real deployment behavior.

### 11.3. Key failure matrix

| Failure point | What to verify in a local-transaction design |
| --- | --- |
| A fails before calling B | No unexpected changes in B |
| B fails before commit and exception escapes | A and B roll back per their respective boundaries |
| B commits, then A throws | B can still retain data even though A rolled back |
| A commits, then B fails | A can still retain data even though B did not complete |
| Response lost from B after commit | Do not conclude B failed to process solely from timeout |
| Process stops between two steps | Does data exist to recover the workflow? |
| Retrying same operation | No extra side effects beyond contract |
| Compensation fails or re-runs | Compensation states and actions can resume safely |

For JTA/XA, replace expectations according to the coordinator contract and include tests verifying recovery after resource/coordinator failures. Passing only a happy-path test does not confirm resources actually enlisted in a shared transaction.

For outbox, verify atomicity on A between business data and outbox, then independently verify the relay, duplicate handling on B, and applying results back to A. Never call the whole workflow one transaction simply because it started from one request.

### 11.4. Simulated exceptions vs commit-time failures are two test levels

Throwing an exception after B as in the example is a controlled way to reproduce partial state. It does not cover all commit-time errors, network partitions, or abrupt process termination.

When evaluating recovery mechanisms, test the exact scenarios you need to guarantee on a representative stack. A Java catch block may execute while the thread is alive yet never run when a process is killed abruptly.

## 12. Operational monitoring and design self-checks

Use operation IDs to correlate steps across A, B, relays, and compensation actions. Distinguish initiated, confirmed-committed, unknown-outcome, awaiting-retry, and completed states. Never log "rolled back everything" when in reality only the orders transaction rolled back.

For multi-commit workflows, monitor time spent in pending states, retry counts, and cases awaiting compensation or verification. Logs aid diagnosis yet do not replace durable workflow state that workers can resume.

These questions help audit a multi-source design:

1. What concrete business invariant must hold, and which resources does it span?
2. Which EMF and manager does each repository use?
3. Is there proof the resources share one transaction, or merely one Java method?
4. If the first source commits and the next fails, what state remains?
5. Why can `rollbackFor`, `setRollbackOnly()`, or `flush()` not undo an already-completed commit on another source?
6. If using XA, where does the coordinator recover decisions from after a restart?
7. If using an outbox, does the intent record commit together with source data?
8. If a timeout occurs, how does the system determine the outcome on the other source?
9. Which key remains stable so retries do not duplicate stock reservations or side effects?
10. If compensation fails or arrives late, what state is the workflow in?
11. Do tests re-read each source using a fresh context and the right manager?
12. Does the API promise immediate completion or only accept pending work?

The critical limit is resource boundaries. Two local transactions protect two local scopes; correctly configuring multiple datasources does not automatically extend atomicity across the whole use case. Stronger guarantees require choosing a supported shared transaction or explicitly designing a multi-commit workflow with durable recovery data, deduplication, and appropriate compensation.
