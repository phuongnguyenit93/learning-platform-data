# Coordinating Multiple DataSources Without Assuming a Shared Transaction

## 1. The Practical Problem: Two Databases Do Not Automatically Share a Transaction

A Spring Boot application may access multiple relational data sources:

- An `orders` database storing orders and order lines.
- A `billing` database storing invoices and payment transactions.
- A `reporting` database serving reports or read replicas.
- A legacy system's database with its own schema and access permissions.

Declaring two `DataSource` beans inside the same Spring `ApplicationContext` **does not** place them in a single atomic transaction. Likewise, annotating a service with `@Transactional` does not guarantee all repositories invoked from that service commit or roll back together.

Business example:

```text
Requirement: Create Order in DB A, write BillingRecord in DB B.

DB A (orders)                    DB B (billing)
  INSERT order                     INSERT billing_record
      |                                   |
      v                                   v
  commit A                             commit B

Question: What if only one of the two commits succeeds?
```

If one transaction manager manages DB A and another manages DB B, each manager can only commit/roll back its own resource. DB B might commit first and then DB A rolls back; or DB A commits while DB B fails. This is a form of **dual write** requiring explicit consistency design, not merely injecting the right beans.

This lesson distinguishes multi-`DataSource` configurations, local transaction limits, coordination approaches with/without distributed transactions, and how to test real failure scenarios.

## 2. Concepts That Must Be Separated

| Concept | Role | Typical Scope |
|---|---|---|
| `DataSource` | Provides JDBC `Connection`s | One database/cluster or endpoint |
| `Connection` | Executes SQL in a JDBC transaction | Individual connection |
| `EntityManagerFactory` | Creates JPA `EntityManager`s for one persistence unit | Metadata/mappings of one persistence unit |
| `EntityManager` | Manages persistence context and JPA operations | Unit of work/transaction |
| Hibernate `SessionFactory` | Native implementation backing JPA factory | One set of mappings/cache/services |
| `PlatformTransactionManager` | Spring abstraction managing begin/commit/rollback | Resources that the manager knows how to control |
| `JpaTransactionManager` | Transaction manager for one JPA `EntityManagerFactory` | Normally one local JPA transaction |
| `DataSourceTransactionManager` | JDBC transaction manager over one `DataSource` | One local JDBC transaction |
| `JtaTransactionManager` | Spring adapter to a JTA coordinator | Can manage distributed transactions if XA is genuinely configured |

The misleading word is "transaction." Spring offers a unified API, yet that API **does not turn two local transactions into a distributed transaction**.

### 2.1. Three Distinct Layers

```text
Spring @Transactional
      |
      v
Spring PlatformTransactionManager
      |
      +-- JpaTransactionManager A --> EMF A --> DataSource A
      |
      +-- JpaTransactionManager B --> EMF B --> DataSource B

There is no atomic commit bridge between A and B
merely because both reside in ApplicationContext.
```

Achieving atomic commits across multiple resources requires an architecture supporting it, such as **XA/JTA with a transaction coordinator and resource managers supporting 2PC**, or redesigning so only a single database transaction is needed.

## 3. Common Multi-DataSource Patterns

Not every multi-`DataSource` problem needs distributed transactions.

| System Pattern | Example | Core Challenge |
|---|---|---|
| Two independent DBs both taking writes | Orders DB + Billing DB | Dual writes, partial commits |
| Write DB and read replica | Primary DB + replica | Replication lag, read-your-writes |
| Operational DB and reporting DB | Orders DB + Analytics DB | Eventual consistency, projections |
| Two bounded contexts' DBs | Catalog DB + Inventory DB | No shared FKs/transactions |
| Two schemas on the same DBMS | `orders` schema + `accounting` schema | Can share a transaction **if using the same connection/resource** |
| Multi-tenant with separate DSs | Each tenant uses a database | Tenant isolation, routing, resource management |
| Primary DB and legacy DB | New app + legacy system | Integration, reconciliation, idempotency |

Orders/reporting typically fits outbox and asynchronous processing. Moving funds between two ledgers may require stricter consistency design, and a reporting replica should never be treated as the source of truth.

## 4. A Local Transaction Is Bound to a Specific Resource

A local JDBC transaction performs operations on a single connection:

```java
connection.setAutoCommit(false);
try {
    // INSERT and UPDATE on this exact connection.
    connection.commit();
} catch (SQLException ex) {
    connection.rollback();
    throw ex;
}
```

This snippet illustrates raw JDBC; never manually call `commit()`/`rollback()` on connections managed by Spring/Hibernate.

If two connections are created from two `DataSource`s:

```text
Connection A -> BEGIN / COMMIT / ROLLBACK A
Connection B -> BEGIN / COMMIT / ROLLBACK B
```

their commit calls are independent. Once commit A succeeds, rolling back B cannot automatically undo A's committed transaction.

Even **two connection pools pointing to the same database server** do not automatically share a local transaction. What matters is the transaction scope and the actual participating connection/resource, not whether two JDBC URLs look identical.

## 5. Which Transaction Manager Does @Transactional Pick?

With a single persistence unit, code usually looks like:

```java
@Service
public class OrderService {
    @Transactional
    public void createOrder(...) {
        // ...
    }
}
```

Spring can pick the default transaction manager configured for the application. However, when multiple managers exist, leaving it implicit can be ambiguous or accidentally pick the wrong manager.

Specify explicitly:

```java
@Transactional(transactionManager = "ordersTransactionManager")
public void createOrder(...) {
    // Explicitly specifies the Orders persistence unit's transaction.
}
```

and:

```java
@Transactional(transactionManager = "billingTransactionManager")
public void postBillingRecord(...) {
    // Separate transaction for the Billing persistence unit.
}
```

Manager names are application-defined bean names. `@Primary` can help Spring choose a bean when injection expects a single candidate, yet **does not** turn that manager into a coordinator for other resources.

## 6. Risk of Calling Two Repositories from One Method

Suppose:

```java
@Service
public class CheckoutService {
    private final OrderRepository orders;
    private final BillingService billing;

    public CheckoutService(
            OrderRepository orders,
            BillingService billing) {
        this.orders = orders;
        this.billing = billing;
    }

    @Transactional("ordersTransactionManager")
    public void checkout(CheckoutCommand command) {
        Order order = orders.save(Order.from(command));
        billing.recordInvoice(order.getId(), command.amount());

        // An exception may occur afterward.
        performFinalOrderValidation(order);
    }
}
```

If `billing.recordInvoice()` runs via a Spring proxy with `@Transactional("billingTransactionManager")`, a separate billing transaction starts and commits as soon as that method returns.

```text
CheckoutService.checkout()
  Orders transaction A begins
      |
      +-- orders.save()             (pending in A)
      |
      +-- billing.recordInvoice()
      |       Billing transaction B begins
      |       INSERT billing record
      |       COMMIT B
      |
      +-- performFinalOrderValidation() throws
      |
      ROLLBACK A

Result:
  Orders DB: order not committed
  Billing DB: billing record may already be committed
```

This is an example of **partial commit**. Spring does not automatically detect that transaction B must be "uncommitted" when A rolls back.

### 6.1. The Reverse Order Is Equally Dangerous

If Orders commits first and then Billing fails, Orders is already committed while Billing failed. The problem does not disappear by swapping the order of the two steps; order merely decides which kind of partial failure the system must handle.

## 7. Transaction Propagation Is Not Distributed Commit

Spring provides propagation modes such as `REQUIRED`, `REQUIRES_NEW`, `MANDATORY`, and `NESTED`.

- `REQUIRED` normally joins an existing transaction **managed by that exact transaction manager**, or starts a new one.
- `REQUIRES_NEW` requests an independent transaction and can suspend the current transaction **within the same selected transaction infrastructure**.
- `NESTED` relates to savepoint/transaction manager support.

Crucially: changing propagation does not allow `ordersTransactionManager` to control `billingTransactionManager`.

Example:

```java
@Transactional(
    transactionManager = "billingTransactionManager",
    propagation = Propagation.REQUIRES_NEW)
public void writeBilling(...) {
    // Still a transaction of the Billing manager.
}
```

`REQUIRES_NEW` is not a way to "combine multiple DBs into one transaction." It can even make independent commits more explicit, making simultaneous consistency harder to achieve.

### 7.1. Self-Invocation Can Lose Transaction Boundaries

In proxy-based Spring AOP, an `@Transactional` method invoked directly via `this.otherMethod()` on the same object may bypass the proxy and fail to activate the interceptor as expected.

When designing multiple transaction boundaries, use clear Spring-managed services, call through proxies, and test real commits/rollbacks. Never conclude a boundary is active just by seeing the annotation.

## 8. Configuring Two Separate DataSources in Spring Boot

Suppose an application has two persistence units:

```text
com.example.app
  ├── orders
  │    ├── entity
  │    ├── repository
  │    └── service
  ├── billing
  │    ├── entity
  │    ├── repository
  │    └── service
  └── config
       ├── OrdersJpaConfiguration
       └── BillingJpaConfiguration
```

Example YAML configuration:

```yaml
app:
  datasource:
    orders:
      url: jdbc:postgresql://orders-db:5432/orders
      username: orders_app
      hikari:
        maximum-pool-size: 12
    billing:
      url: jdbc:postgresql://billing-db:5432/billing
      username: billing_app
      hikari:
        maximum-pool-size: 8

spring:
  jpa:
    open-in-view: false
```

Passwords for each datasource should come from a secret manager/environment in production; examples never store real credentials in documentation or git.

When configuring multiple `DataSource`s manually, be explicit about:

- Bean name for each `DataSource`.
- Bean name for each `EntityManagerFactory`.
- Entity packages for each persistence unit.
- Repository packages for each factory.
- Bean name for the matching transaction manager.
- Migrations and schema validation for each database.

### 8.1. DataSourceProperties Helps Handle URLs

A common Spring Boot pattern:

```java
@Bean("ordersDataSourceProperties")
@Primary
@ConfigurationProperties("app.datasource.orders")
DataSourceProperties ordersDataSourceProperties() {
    return new DataSourceProperties();
}

@Bean("ordersDataSource")
@Primary
@ConfigurationProperties("app.datasource.orders.hikari")
HikariDataSource ordersDataSource(
        @Qualifier("ordersDataSourceProperties")
        DataSourceProperties properties) {
    return properties.initializeDataSourceBuilder()
        .type(HikariDataSource.class)
        .build();
}
```

`DataSourceProperties` adapts the `url` property to the datasource implementation; Hikari-specific properties are bound separately. This illustrates Spring Boot and HikariCP; matching imports/dependencies for your project version are required.

Billing `DataSource` similarly:

```java
@Bean("billingDataSourceProperties")
@ConfigurationProperties("app.datasource.billing")
DataSourceProperties billingDataSourceProperties() {
    return new DataSourceProperties();
}

@Bean("billingDataSource")
@ConfigurationProperties("app.datasource.billing.hikari")
HikariDataSource billingDataSource(
        @Qualifier("billingDataSourceProperties")
        DataSourceProperties properties) {
    return properties.initializeDataSourceBuilder()
        .type(HikariDataSource.class)
        .build();
}
```

Both method groups belong to `@Configuration` classes registered as Spring beans. Do not give both the same `dataSource` bean name or rely on unqualified injection hoping Spring guesses which DB belongs to which repository.

## 9. Mapping Each JPA Persistence Unit to the Right DataSource

In Spring Boot JPA with `EntityManagerFactoryBuilder` available in the configuration, a pattern:

```java
@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackages = "com.example.app.orders.repository",
    entityManagerFactoryRef = "ordersEntityManagerFactory",
    transactionManagerRef = "ordersTransactionManager")
class OrdersJpaConfiguration {

    @Bean("ordersEntityManagerFactory")
    @Primary
    LocalContainerEntityManagerFactoryBean ordersEntityManagerFactory(
            EntityManagerFactoryBuilder builder,
            @Qualifier("ordersDataSource") DataSource dataSource) {
        return builder
            .dataSource(dataSource)
            .packages("com.example.app.orders.entity")
            .persistenceUnit("ordersUnit")
            .build();
    }

    @Bean("ordersTransactionManager")
    @Primary
    PlatformTransactionManager ordersTransactionManager(
            @Qualifier("ordersEntityManagerFactory")
            EntityManagerFactory emf) {
        return new JpaTransactionManager(emf);
    }
}
```

Another configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackages = "com.example.app.billing.repository",
    entityManagerFactoryRef = "billingEntityManagerFactory",
    transactionManagerRef = "billingTransactionManager")
class BillingJpaConfiguration {

    @Bean("billingEntityManagerFactory")
    LocalContainerEntityManagerFactoryBean billingEntityManagerFactory(
            EntityManagerFactoryBuilder builder,
            @Qualifier("billingDataSource") DataSource dataSource) {
        return builder
            .dataSource(dataSource)
            .packages("com.example.app.billing.entity")
            .persistenceUnit("billingUnit")
            .build();
    }

    @Bean("billingTransactionManager")
    PlatformTransactionManager billingTransactionManager(
            @Qualifier("billingEntityManagerFactory")
            EntityManagerFactory emf) {
        return new JpaTransactionManager(emf);
    }
}
```

These snippets are configuration skeletons assuming the `DataSource` beans from the previous section are defined and compatible Spring Boot/Spring ORM/Spring Data/Hikari imports exist. Whether Boot auto-provides `EntityManagerFactoryBuilder` depends on auto-configuration conditions and version. If the app lacks a builder bean, configure the builder/EMF explicitly for your version; never copy code while ignoring the condition report.

### 9.1. Why Must Both Factory and Manager Be Specified Explicitly?

`entityManagerFactoryRef` tells repositories which persistence unit manages their entities; `transactionManagerRef` tells repositories which transaction manager executes transactional methods.

Both references must align with the same database. If misconfigured, the application can:

- Report `Not a managed type` because the repository uses an EMF lacking the entity.
- Fail to find the declared transaction manager.
- Hit transaction mismatches or connection errors when running queries.
- Write to the wrong database, especially when both DBs share table names.

Marking one bean `@Primary` only helps certain injection/auto-configuration steps pick a default candidate; it does not prove repository mappings are right and does not create atomic transactions across two factories.

## 10. @PersistenceContext with Two EntityManagerFactories

When using DAOs instead of repositories alone:

```java
@Repository
public class CrossSourceReadDao {
    @PersistenceContext(unitName = "ordersUnit")
    private EntityManager ordersEm;

    @PersistenceContext(unitName = "billingUnit")
    private EntityManager billingEm;
}
```

The `unitName` value must match the configured persistence unit; do not confuse bean names with persistence unit names if custom naming is used.

In Spring, an injected `EntityManager` is normally a shared proxy routing to the scope-appropriate persistence context. Concrete `EntityManager`s are not thread-safe and must not be stored as global singletons. Having **two distinct EntityManagers** does not mean they share one persistence context or one database transaction.

With two factories, even entities sharing the same Java class name across packages or databases do not share a managed identity. Hibernate manages identity/cache per persistence unit.

## 11. Using the Right Transaction Manager in Each Service

Example:

```java
@Service
public class OrderWriteService {
    private final OrderRepository orders;

    public OrderWriteService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional("ordersTransactionManager")
    public Long createOrder(CreateOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);
        return order.getId();
    }
}
```

Billing:

```java
@Service
public class BillingWriteService {
    private final BillingRecordRepository records;

    public BillingWriteService(BillingRecordRepository records) {
        this.records = records;
    }

    @Transactional("billingTransactionManager")
    public void createRecord(BillingCommand command) {
        records.save(BillingRecord.from(command));
    }
}
```

Each service has a local transaction on its own resource. This is a good design **if** business rules accept that the two operations are independent, or if a workflow handles the case where only one succeeds.

If business logic demands cross-DB atomicity, merely adding two annotations does not satisfy that requirement.

## 12. Why Does JpaTransactionManager Manage Only One EMF?

`JpaTransactionManager` binds to a single `EntityManagerFactory`. It opens/joins JPA transactions and binds the appropriate `EntityManager` to Spring's execution context.

Example:

```text
ordersTransactionManager
    |
    +-- ordersEntityManagerFactory
             |
             +-- ordersDataSource

billingTransactionManager
    |
    +-- billingEntityManagerFactory
             |
             +-- billingDataSource
```

Even when both managers have active transactions on the same call stack, being managed by Spring does not create a shared coordinator ensuring both commit or roll back together.

Spring's `TransactionSynchronizationManager` can hold thread-bound resources so each manager recognizes its own transaction; this is **in-process** coordination, not a distributed atomic commit protocol across databases.

## 13. What About Using JDBC Alongside JPA?

A single `JpaTransactionManager` can coordinate JDBC calls accessing **the same DataSource/connection transaction** when properly configured with Spring transaction integration.

Example of a JPA repository and `JdbcTemplate` using the same Orders `DataSource`:

```text
Orders @Transactional
     |
     +-- JPA EntityManager (Orders EMF)
     |
     +-- JdbcTemplate (Orders DataSource)
     |
     +-- Same local resource, when configured and participating properly
```

This **differs** from:

```text
Orders @Transactional
     |
     +-- Orders EntityManager -> Orders DS
     |
     +-- Billing JdbcTemplate -> Billing DS
```

The Billing branch on a different `DataSource` does not automatically join the Orders transaction. Using JDBC outside Spring's transaction-aware mechanism or acquiring connections manually the wrong way can also accidentally auto-commit even on the same database.

**Same DBMS instance is not enough; they must share the exact transaction resource and proper transaction integration configuration.**

## 14. Commit and Rollback Scenario Table

Suppose logic writes A and then writes B:

| Event | DB A | DB B | What Needs Handling |
|---|---|---|---|
| Both A and B commit | Written | Written | Success |
| A rolls back before B runs | Not written | Not written | Entire workflow can retry |
| B commits, A rolls back | Not written | Written | Orphaned/inconsistent data |
| A commits, B fails | Written | Not written | Missing/inconsistent data |
| Network drops during commit | Unknown to caller | Maybe written/not written | Requires verifiable state and idempotency |
| Service crashes between steps | Depends on committed step | Depends on committed step | Requires durable recovery |

The "unknown whether commit succeeded" case is critical. A timeout does not prove the database rolled back; the commit may have succeeded while the client missed the response. Blind retries can create duplicate records without idempotency keys and unique constraints.

## 15. Why Sequential Commits Are Still Not Atomic

A common misconception is opening two transactions manually and committing them sequentially:

```java
TransactionStatus txA = ordersManager.getTransaction(definition);
TransactionStatus txB = billingManager.getTransaction(definition);

try {
    writeOrders();
    writeBilling();
    billingManager.commit(txB);
    ordersManager.commit(txA);
} catch (RuntimeException ex) {
    // Cannot roll back an already-committed transaction.
    throw ex;
}
```

This is an **anti-pattern illustration**, not production-ready code: it lacks complete rollback handling, completion-state checks, and lifecycle management. The goal is exposing the flaw: once `commit(txB)` succeeds, if `commit(txA)` fails, there is no way for the local transaction manager to roll back B.

"Chained transaction manager" utilities that appeared in some libraries simply commit/roll back multiple managers sequentially—**they do not provide 2-phase commit atomicity**. Some such APIs have been deprecated; never promote them as distributed transaction guarantees.

## 16. Classify Consistency Requirements Before Choosing a Solution

| Business Requirement | Required Consistency | Common Solutions to Consider |
|---|---|---|
| Writes inside one DB | Local atomicity | One `DataSource` + transaction manager |
| Write Orders, update reporting a few seconds later | Eventual consistency | Transactional outbox + idempotent consumer |
| Sync two systems with compensatable steps | Workflow consistency | Saga with state, retries, and compensation |
| Two DBs strictly must commit/roll back together | Distributed atomicity | XA/JTA/2PC if all resources support it |
| Call external payment API alongside DB write | No single SQL transaction covers API | Workflow with idempotency, state, and compensation |
| Read replica immediately after primary write | Read-your-writes consistency | Route read to primary or replication verification mechanism |

Not every scenario needs XA. If DB B is just a read/analytics model, temporary lag may be an acceptable property. If DB B holds financial data that cannot diverge, stricter invariants and failure recovery are needed.

## 17. Solution 1: Redesign to Use One Local Transaction

If two tables genuinely belong to the same aggregate and must change atomically, consider placing them in **the same database/persistence unit** when system boundaries permit.

```text
One DataSource
      |
      v
One JDBC transaction
      |
      +-- UPDATE orders
      +-- INSERT order_audit
      +-- INSERT outbox_events
      |
      v
COMMIT all or ROLLBACK all
```

This is usually the simplest way to guarantee local invariant atomicity. For example, `Order` and `OutboxEvent` should be saved in the same Orders transaction so an `Order` can never commit without its outbox event.

Two schemas in the same DBMS can be accessed with one connection and one local transaction **if the DBMS/configuration truly permits it**. However, if you still create two independent `DataSource`s and two managers, do not assume they share a transaction just because they point to the same host.

The cost of merging DBs must be weighed against ownership, scaling, security, and bounded contexts. Do not merge every system just to avoid integration design.

## 18. Solution 2: Transactional Outbox for One Primary Source of Truth

Suppose Orders DB is the source of truth, and Reporting DB is an aggregated replica. We need to:

1. Write the `Order`.
2. Write an event about the `Order` inside **the same Orders transaction**.
3. After commit, a relay reads the message and updates Reporting DB.

```text
           Orders DB (A)
        +------------------+
        | BEGIN TX A       |
        | INSERT orders    |
        | INSERT outbox    |
        | COMMIT TX A      |
        +------------------+
                 |
                 v
          Outbox relay
      polling / CDC / broker
                 |
                 v
           Reporting DB (B)
        +------------------+
        | BEGIN TX B       |
        | update projection|
        | INSERT inbox     |
        | COMMIT TX B      |
        +------------------+
```

Strength: there is no gap between committing the `Order` and recording the **integration intent** in the outbox. If the relay fails, the event remains in DB A for reprocessing. B can lag temporarily yet will catch up.

Point to state clearly: an Outbox **does not** make both DBs commit at the exact same instant; it provides reliable eventual consistency, provided the relay, retries, and consumers are implemented properly.

## 19. A Simple Outbox Model

Example tables in Orders DB:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    external_request_id VARCHAR(100) NOT NULL UNIQUE,
    status VARCHAR(32) NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(60) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP NULL
);
```

This SQL illustrates the model on a DBMS with compatible `UUID` support, such as PostgreSQL. On other DBMSs, `UUID` types and timestamp syntax may differ. In practice, add appropriate indexes for unpublished events and an ordering/claim strategy so multiple relay workers do not contend over the same events.

A service writes both `Order` and `OutboxEvent` using **the same repository/EMF of Orders DB**:

```java
@Service
public class PlaceOrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public PlaceOrderService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional("ordersTransactionManager")
    public Long placeOrder(CreateOrderCommand command) {
        Order order = Order.from(command);
        orders.save(order);

        OutboxEvent event = OutboxEvent.orderCreated(
            UUID.randomUUID(), order.getId(), command);
        outbox.save(event);

        return order.getId();
    }
}
```

The example assumes `Order`'s identifier is available when creating the event per the configured generator; if needed, flush to assign the ID, remembering `flush()` is not commit. The outbox entity and repository must belong to the Orders persistence unit. If `outboxRepository` accidentally points to the Billing EMF, it is **no longer a true transactional outbox**.

### 19.1. Outbox Guarantees

An outbox only closes the source-side dual-write gap if:

- Business entity and outbox row share the same local transaction.
- The outbox record is durable, not just an in-memory event.
- The relay retries on failure and does not mark success before destination/broker acknowledgment per policy.
- Consumers process events idempotently.
- Monitoring tracks backlog size, event age, and retry failures.

Do not use `@TransactionalEventListener(AFTER_COMMIT)` as a direct substitute for a durable outbox. Post-commit callbacks may never run if the process crashes right after commit; in-memory events can be lost.

## 20. Relays Can Deliver Duplicates: At-Least-Once and Idempotency

A relay scenario:

```text
1. Relay reads event E from outbox.
2. Relay sends E to destination.
3. Reporting DB processes and COMMITs.
4. Relay crashes before marking E published.
5. Relay restarts and resends E.
```

If the destination is not idempotent, a single `OrderCreated` could add revenue twice. Therefore:

- Each event needs a stable, unique `eventId`.
- The destination has a unique constraint on processed event IDs.
- The business operation and inbox/dedup marker write must happen in **the same destination transaction**.
- Redeliveries return "already processed" without reapplying side effects.

```text
Outbox relay: at-least-once delivery
                   |
                   v
Destination consumer:
  BEGIN TX B
  check/claim event_id under unique constraint
  apply business projection
  persist processed event marker
  COMMIT TX B
```

"At-least-once delivery + idempotent consumption" typically achieves business semantics equivalent to applying once—it **does not** mean the network delivers only once.

## 21. Inbox Pattern and Duplicate Handling

Example in Reporting DB:

```sql
CREATE TABLE processed_events (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);

CREATE TABLE order_projection (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    source_version BIGINT NOT NULL
);
```

Illustrative consumer:

```java
@Service
public class OrderProjectionConsumer {
    private final ProcessedEventRepository inbox;
    private final OrderProjectionRepository projections;

    public OrderProjectionConsumer(
            ProcessedEventRepository inbox,
            OrderProjectionRepository projections) {
        this.inbox = inbox;
        this.projections = projections;
    }

    @Transactional("reportingTransactionManager")
    public void handle(OrderChangedEvent event) {
        if (inbox.existsById(event.eventId())) {
            return;
        }

        projections.apply(event);
        inbox.save(new ProcessedEvent(event.eventId()));
    }
}
```

This is an easy-to-read illustration, yet **insufficient to handle races between two concurrent consumers** if relying solely on `existsById()`. Both consumers can simultaneously see no existing row; a database unique constraint and a duplicate-key handling, rollback/retry, or atomic insert/claim strategy are required. Claiming may use `INSERT ... ON CONFLICT DO NOTHING` or equivalent per DBMS, which is vendor-specific SQL.

The business projection and dedup marker must commit in the same Reporting transaction. If the projection update succeeds yet the marker fails and the transaction rolls back, retries reprocess from the prior state rather than leaving half-committed work.

### 21.1. Ordering Across Events

With multiple events on the same Order:

```text
OrderCreated (version=1)
OrderPaid    (version=2)
OrderShipped (version=3)
```

If event 3 arrives before event 2, blindly updating the projection could regress status from `SHIPPED` back to `PAID`. You need:

- Monotonically increasing sequence/aggregate versions.
- Partition/ordered routing by aggregate ID when supported by the broker.
- Consumers ignoring stale events or buffering until predecessors arrive.
- Reconciliation/snapshots when lost events or backlogs cannot self-heal.

Idempotency stops duplicates; **ordering is a separate problem** requiring its own solution.

## 22. Outbox Does Not Mean Immediate Readability in DB B

After the Orders transaction commits, Reporting DB may not have received the event yet:

```text
T0: Orders COMMIT
T1: API returns "Order accepted"
T2: Reporting still does not see Order
T3: Relay processes event
T4: Reporting COMMITs, projection appears
```

If an API must read the Order immediately after creation, read from Orders DB (the source of truth) or return a pending status/controlled re-read. Do not force users onto an eventually consistent reporting projection without defining freshness.

An API response might return:

```json
{
  "orderId": 12345,
  "status": "ACCEPTED",
  "projectionStatus": "PENDING"
}
```

This is an example response model, not a promise that Reporting has already updated. In API design, distinguish "command committed at source" from "all downstream views have caught up."

## 23. Solution 3: Sagas for Multi-Step Business Workflows

Outbox fits propagating changes to read models or event subscribers. For multi-step workflows creating business effects across multiple bounded contexts, a **Saga** may be required.

Example:

```text
1. Orders DB: create Order in PENDING status
2. Inventory DB: reserve stock
3. Payment system: authorize payment
4. Orders DB: transition Order to CONFIRMED
```

If step 3 fails:

```text
Payment authorization failed
           |
           v
Release inventory reservation
           |
           v
Mark Order CANCELLED
```

This is **compensation**, not a cross-system database rollback. Previously committed steps do not "turn back time"; the system executes new business operations to reach a policy-compliant consistent state.

### 23.1. Two Coordination Styles

| Style | Description | Risks / Considerations |
|---|---|---|
| Choreography | Services react to events and trigger next steps independently | Logic scatters easily, hard to observe whole workflow |
| Orchestration | A coordinator/state machine decides the next step | Clear progress tracking, requires durable orchestrator implementation |

Sagas require state and correlation IDs, timeout handling, retries, idempotency, compensation, and dead-letter/manual intervention when self-recovery fails.

### 23.2. Compensation Is Not Always Perfect

If an email was sent, goods were shipped, or funds were transferred, "cancelling" does not always undo the side effect. You may only perform a compensating action such as issuing a refund or posting an adjustment entry. Therefore, Saga design must start from business semantics—do not call every compensation a "rollback."

## 24. Solution 4: XA/JTA and Two-Phase Commit

When business rules **genuinely require atomic commits across multiple transactional resources**, one option is a JTA transaction coordinator with XA-capable resources.

Conceptual two-phase commit (2PC):

```text
Application
     |
     v
JTA Transaction Coordinator
     |
     +-------------------------+
     |                         |
     v                         v
XA Resource A              XA Resource B
     |                         |
Phase 1: PREPARE           Phase 1: PREPARE
     |                         |
     +-----------+-------------+
                 |
          All prepared?
            /        \
           NO        YES
           |          |
           v          v
         ROLLBACK   Phase 2: COMMIT
                       both resources
```

The coordinator needs durable transaction logs/recovery. Resource managers and drivers must properly support XA. Spring's `JtaTransactionManager` is merely a bridge to the coordinator; **adding a `JtaTransactionManager` bean to the context does not automatically turn every `DataSource` into an XA resource**.

### 24.1. What Is Required for XA to Actually Work?

- A JTA-capable transaction coordinator, such as a suitable product/implementation.
- Properly configured `XADataSource`/`XAConnection` or resource adapters.
- Both DBMSs/drivers supporting the protocol and its operational constraints.
- Durable recovery logs and handling for in-doubt transactions.
- Proper configuration for connection pooling and enlistment.
- Integration tests covering prepare, commit, crashes, and recovery.

XA can add latency, hold locks longer, hurt availability when one resource is unreachable, and produce heuristic outcomes requiring resolution. It does not turn HTTP calls or emails into XA resources if the remote side does not support the protocol.

### 24.2. When to Consider XA?

Only when invariants strictly require multiple transactional resources to commit/roll back together and the architecture, DBMSs, and operations can bear the cost. Whenever invariants fit inside a single local DB transaction or outbox/eventual workflows, those options are usually simpler to operate.

## 25. Misconceptions About XA/JTA

| Misconception | Reality |
|---|---|
| Having `@Transactional` gives a distributed transaction | Only binds a transaction to the chosen manager |
| Two running `JpaTransactionManager`s coordinate automatically | No shared atomic coordinator exists |
| Using `REQUIRES_NEW` for DB B protects DB A | Creates a separate transaction, no shared commit |
| A `JtaTransactionManager` bean alone enables XA | Resources must be XA-capable and enlisted; coordinator needs recovery |
| 2PC never suffers partial failure | Prepare/commit errors, in-doubt/heuristic states, and recovery still happen |
| Chained managers equal 2PC | Sequential commits have no prepare phase guaranteeing atomicity |
| Outbox is a distributed transaction | Outbox provides durable intent and eventual delivery, not simultaneous commit |
| Sagas roll back everything like an SQL transaction | Sagas use compensation and business state transitions |

## 26. When One DB Is Read-Only

Not every service writes to both DBs. For instance, Orders DB handles write workloads while Analytics DB serves reporting:

```java
@Service
public class OrderSummaryService {
    private final OrderRepository orders;
    private final ReportingRepository reporting;

    public OrderSummaryService(
            OrderRepository orders,
            ReportingRepository reporting) {
        this.orders = orders;
        this.reporting = reporting;
    }

    public OrderSummary getSummary(Long orderId) {
        OrderInfo order = orders.findSummary(orderId);
        ReportingInfo metrics = reporting.findMetrics(orderId);
        return new OrderSummary(order, metrics);
    }
}
```

The two queries may run in separate local read transactions or without a service-level write transaction depending on repository/configuration. Yet the result is not a **cross-DB consistent snapshot**: data A may reflect T2 while B still reflects T1.

If the UI requires a logical snapshot, consider:

- Projections carrying version/timestamp and displaying freshness.
- Reading strictly consistent data from the same source of truth.
- Indicating a "syncing" status clearly.
- Business-level snapshot/reconciliation protocols.

Do not put `@Transactional(readOnly = true)` on one manager and claim both DBs are read within the same snapshot.

## 27. Primary and Read Replica: DataSource Routing Does Not Erase Replication Lag

A common architecture:

```text
                  Primary DB
                     |
           asynchronous replication
                     |
                     v
                  Read Replica

Write DataSource -> Primary
Read DataSource  -> Replica
```

If the application writes and immediately reads the replica:

```text
T0: UPDATE Primary COMMIT
T1: Replica has not yet replayed WAL/binlog
T2: SELECT Replica returns stale state
T3: Replica catches up
```

This is replication lag, not a bug in `@Transactional`. To ensure read-your-writes, you can:

- Route post-write reads to primary for an explicit window/flow.
- Use database-specific replication position/LSN waits when needed.
- Return the updated snapshot directly in the write response instead of immediately re-reading the replica.
- Accept eventual consistency and surface freshness policies.

`@Transactional(readOnly=true)` is only a framework transaction hint/semantic; it does not automatically route to replicas in all setups. Explicit routing logic and testing are required.

## 28. AbstractRoutingDataSource: Useful Yet Limited

Spring provides `AbstractRoutingDataSource` to select a target `DataSource` based on a lookup key:

```java
public final class TenantRoutingDataSource
        extends AbstractRoutingDataSource {

    @Override
    protected Object determineCurrentLookupKey() {
        return TenantContext.currentTenantKey();
    }
}
```

This is an illustrative skeleton; `TenantContext` and target mappings are built by the application. Never trust tenant IDs blindly from untrusted requests.

Crucial point: routing is normally resolved **when acquiring the JDBC connection**, and the transaction manager may keep/bind that connection until the transaction finishes. Changing the routing key mid-transaction does not guarantee switching to a different DB:

```text
BEGIN transaction
   |
getConnection() -> route to DB A -> connection A bound
   |
change routing key to B
   |
reuse bound connection A (does not necessarily re-route)
```

Thus `AbstractRoutingDataSource` is a connection selector, **not** a distributed transaction coordinator. Take extra care when routing on the `readOnly` transaction flag, as route evaluation timing and thread-bound transaction state timing can differ by configuration.

## 29. Do Not Map @ManyToOne Across Two Persistence Units

Suppose `Order` lives in Orders EMF and `Invoice` lives in Billing EMF:

```text
Orders persistence unit:
  Order(id, status, ...)

Billing persistence unit:
  Invoice(id, orderId, amount, ...)
```

Do not declare JPA associations across two EMFs like:

```java
// Anti-pattern: Invoice does not belong to the same persistence unit.
@ManyToOne
private Invoice invoice;
```

if `Invoice` is managed only by the other factory. Orders EMF's Hibernate mappings lack metadata/transactions for Billing's `Invoice`; such association mappings are typically invalid or architecturally wrong.

Instead, store an identifier/value:

```java
@Entity
public class Order {
    @Id
    private Long id;

    private Long billingRecordId;
}
```

Or keep an explicit external reference on Billing:

```java
@Entity
public class BillingRecord {
    @Id
    private Long id;

    @Column(nullable = false)
    private Long orderId;
}
```

The service/query layer can combine DTOs from both repositories. Cross-DB referential integrity is not enforced like single-database FKs, requiring appropriate idempotency, validation, and reconciliation.

## 30. Do Not Query-JOIN Two DBs via JPA Like One Database

HQL/JPQL queries operate on one `EntityManagerFactory`'s mappings. If `Customer` lives in Customer DB and `Order` lives in Orders DB, you cannot assume a JPQL query:

```hql
select o, c
from Order o
join Customer c on c.id = o.customerId
```

will perform a distributed join across two independent persistence units. Hibernate does not issue queries across two JDBC connections and merge them as one JPQL join.

Options:

- Run two queries and join DTOs in the application with size limits.
- Build a read model/materialized projection in one database.
- Use a data warehouse/reporting pipeline for large analytics.
- Use federated database features if the DBMS supports them and you accept the coupling/consistency/performance trade-offs—though that is not standard cross-EMF JPQL.

Never load entire tables into memory just to join them; bound/paginate results or adjust the data model.

## 31. Manage Schema Migrations Separately per DataSource

Each database has an independent schema lifecycle:

```text
Orders DataSource
  -> Orders Flyway/Liquibase migrations
  -> Orders EntityManagerFactory validates schema

Billing DataSource
  -> Billing Flyway/Liquibase migrations
  -> Billing EntityManagerFactory validates schema
```

Spring Boot's default schema initializer/migration auto-configuration may target one matching `DataSource` conditionally rather than inferring that both databases must be migrated. When configuring multiple `DataSource`s, define migration strategies per database and dependencies between migration beans and EMF beans.

Example two directories:

```text
db/migration/orders/
    V001__create_orders.sql
    V002__create_outbox.sql

db/migration/billing/
    V001__create_billing_records.sql
    V002__create_processed_events.sql
```

When using separate Flyway instances, create two Flyway configurations bound to the two `DataSource`s and ensure migrations run before Hibernate `validate`. How bean initialization/`depends-on` is configured depends on Spring Boot/Flyway version; never assume a single `spring.flyway.*` block migrates every custom `DataSource`.

**Do not use `ddl-auto=update` on both production databases to patch migration errors**, as it causes schema drift and loss of version control.

## 32. Pool Sizing and Connection Pressure with Multiple DBs

If one application instance has:

```text
Orders Hikari pool: 12 connections
Billing Hikari pool: 8 connections
Reporting Hikari pool: 10 connections
```

the theoretical total concurrent connections per instance across resources is 30, allocated per pool. With 10 application instances, total connection pressure increases substantially. Account separately for each DBMS's max connections and traffic distribution.

A request holding an Orders connection while waiting for a Billing connection lengthens transaction duration and lock contention. To reduce risk:

- Avoid slow API/network calls while holding DB transactions whenever possible.
- Bound timeouts, pool waits, and connection acquisition times appropriately.
- Track active/idle/pending connection metrics by pool name.
- Use outbox/async workflows for integrations not needing synchronous responses.
- Split bounded contexts and retry by state rather than holding multiple long transactions.

**Large pool sizes do not create atomicity**; they only change concurrency capacity and database pressure.

## 33. Security and Tenant Isolation per Data Source

Two `DataSource`s normally have distinct credentials and permission boundaries:

| Resource | Example Least-Privilege Access |
|---|---|
| Orders DB application user | Read/write required Orders tables |
| Billing DB user | Read/write relevant Billing tables |
| Reporting DB user | Read-only if strictly serving reports |

Do not reuse one superuser credential across all pools just to "save config." Separating permissions limits blast radius if a repository or query has a bug.

With multi-tenancy:

- Tenant context must come from trusted authentication/session context.
- Query paths in **every DB** must scope data by tenant, or use properly configured database isolation/RLS.
- When events cross an outbox/broker, tenant IDs must be verified rather than blindly trusted from untrusted messages.
- Connection/session context used for RLS must be properly reset when returned to the pool.
- Avoid putting credentials or unnecessary sensitive PII in event payloads/logs.

Having the right transaction manager does not solve cross-tenant authorization bugs.

## 34. Second-Level Caches Are Also Separate per Factory

Each `EntityManagerFactory`/Hibernate `SessionFactory` owns separate entity metadata and cache infrastructure. If Orders and Billing use two factories:

```text
Orders EMF:
   PersistenceContext A
   Hibernate L2/query cache regions A

Billing EMF:
   PersistenceContext B
   Hibernate L2/query cache regions B
```

Do not assume updating an entity in Orders DB automatically invalidates a Billing read model cache, or that a Spring `@Cacheable` method refreshes when another DB changes.

When syncing via outbox:

- Consumers updating Billing DB need a consistency policy for Billing caches.
- Event replays must be idempotent for both data and cache invalidation.
- Cache TTL does not replace recovery when synchronization fails.
- For sensitive data, stale caches can cause wrong access decisions or wrong amounts.

When using native SQL/JDBC outside Hibernate, cache synchronization must be handled explicitly.

## 35. Monitoring Must Reflect Both Individual DBs and the Workflow

Do not measure only a single aggregate API p95. Track:

| Metric | Role |
|---|---|
| Active/idle/pending connections per DS pool | Detect pool saturation |
| DB query latency and error rate per resource | Identify which DB is slow |
| Transaction commit/rollback counts per manager | Distinguish A vs B failures |
| Deadlocks/lock waits per database | Assess contention |
| Outbox pending count and oldest pending age | Detect relay backlogs |
| Relay publish attempts/failures/retries | Detect delivery issues |
| Inbox duplicates/skipped events | Measure replay/idempotency |
| Saga pending/failed/compensating states | Spot stuck workflows |
| Projection lag by aggregate/event version | Measure eventual-consistency delay |
| Reconciliation mismatches | Catch data drift |

Traces should carry correlation IDs, order IDs, and event IDs to follow one logical workflow across transactions. Avoid raw payloads or user credentials in log fields; keep metric label cardinality bounded.

### 35.1. Do Not Mistake a Trace Span for a DB Transaction

Distributed tracing links multiple spans under one trace ID, yet a trace ID is an observability correlation, not a transaction coordinator. A trace containing "Orders commit" and "Billing commit" can still suffer a partial commit if one step fails.

## 36. Failure Handling: Timeout Does Not Mean Rollback

When calling DB B:

```text
Client sends INSERT/COMMIT
          |
          v
Database may have committed
          |
     response lost
          |
          v
Client sees timeout
```

If a retry creates a new `BillingRecord` with a newly generated ID, it can produce a duplicate. Therefore:

- Every logical command needs a stable idempotency key.
- Destination needs a unique constraint.
- Retries must check outcomes or execute idempotent commands.
- Distinguish "definitely failed" from "unknown outcome."
- Never blindly run compensation without knowing whether the prior step succeeded.

Example column:

```sql
CREATE TABLE billing_records (
    id BIGINT PRIMARY KEY,
    source_order_id BIGINT NOT NULL,
    request_key VARCHAR(120) NOT NULL UNIQUE,
    amount NUMERIC(19, 2) NOT NULL
);
```

If a command is resent with the same `request_key`, the destination must deduplicate per contract. Upsert mechanisms can help, though they are vendor-specific SQL and must ensure retried values do not overwrite newer data unexpectedly.

## 37. Reconciliation Is Not Just Manual Error Fixing

In eventually consistent systems, retries and idempotency handle many transient errors, yet do not guarantee automatic synchronization in every scenario:

- Events fail deserialization after a schema change.
- Consumers stay down too long.
- Poison messages fail repeatedly.
- An old bug wrote corrupt projections.
- Retries exhaust max attempts.
- An out-of-band writer bypasses event emission.

A reconciliation process is needed:

1. Identify the source of truth.
2. Reconcile by aggregate ID and source version/checksum.
3. Detect missing/outdated destination rows.
4. Re-emit events or rebuild projections safely.
5. Record outcomes while avoiding duplicate side effects.
6. Alert when drift exceeds freshness/correctness SLOs.

A system can run smoothly for months and still require reconciliation for rare failures that retries cannot fix.

## 38. Integration Testing with Two Real DBs

A test using only default H2 or only Orders DB cannot prove boundaries between two transactions. Test using the actual DBMS/versions each `DataSource` uses, such as two PostgreSQL containers.

Testcontainers skeleton:

```java
@Testcontainers
@SpringBootTest
class TwoDatabaseIntegrationTest {

    @Container
    static PostgreSQLContainer<?> orders =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_test");

    @Container
    static PostgreSQLContainer<?> billing =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("billing_test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("app.datasource.orders.url", orders::getJdbcUrl);
        registry.add("app.datasource.orders.username", orders::getUsername);
        registry.add("app.datasource.orders.password", orders::getPassword);

        registry.add("app.datasource.billing.url", billing::getJdbcUrl);
        registry.add("app.datasource.billing.username", billing::getUsername);
        registry.add("app.datasource.billing.password", billing::getPassword);
    }

    // Inject services/repositories.
    // Test independent commit/rollback per DB and outbox recovery.
}
```

This example assumes JUnit 5, Spring Boot Test, Testcontainers, and a Docker runtime; real imports/test methods/fixtures are needed to run. Each container runs its own schema migrations. If production uses two different DBMSs, test with each real engine rather than forcing both to PostgreSQL out of convenience.

### 38.1. Do Not Wrap the Test in a Single Shared @Transactional

If a test method carries `@Transactional("ordersTransactionManager")` and Spring Test rolls back at test end, that **does not prove** the Billing transaction rolled back. It can mask partial commits or skew observation timing.

For commit/rollback integration tests:

- Call services via Spring proxies.
- Let services start and finish real transactions.
- Re-read databases using independent transactions/connections.
- Clean up fixtures explicitly between tests.

## 39. Fault-Injection Matrix to Test

| Scenario | What to Prove |
|---|---|
| Orders `INSERT` fails before commit | No durable outbox event emitted |
| Outbox `INSERT` fails | Order and outbox roll back together in Orders DB |
| Orders commits, Billing DB down | Event persists, relay retries, Order not lost |
| Relay delivers then crashes before marking | Duplicate delivery occurs, yet consumer is idempotent |
| Consumer fails between projection and inbox save | Both roll back together in Billing transaction |
| Two consumers receive the same event | Unique constraint prevents double effect |
| Events arrive out of order | Projection version does not regress |
| DB B recovers after extended downtime | Backlog clears and reconciliation matches |
| Client times out after destination commit | Retry with request key creates no duplicate |
| Orders/read replica lag | API honors read-your-writes contract |
| Misbound transaction manager/EMF | Tests catch accidental writes to wrong database |
| Migration runs only on DB A | Tests catch missing schema on DB B |

If true XA is required, add tests for coordinator crashes after prepare, mid-commit crashes, and recovery. If using Sagas, test compensation failures and resuming from durable saga state.

## 40. Concise Decision Table

| Need | Initial Choice | Must Not Assume |
|---|---|---|
| Two operations in one database needing atomicity | Single DS/transaction manager | Two pools with same URL automatically share TX |
| Two independent DBs writing separately | Two local TMs | One `@Transactional` covers both |
| Orders -> Reporting | Outbox + idempotent consumer | Reporting updates the instant Orders commits |
| Cross-service workflow with compensation | Saga | Compensation equals DB rollback |
| Two DBs strictly must commit/roll back together | XA/JTA if resources support | Simply changing Spring annotations suffices |
| Reads from replica | Routing + lag policy | `readOnly=true` guarantees fresh reads |
| Multi-tenant databases | Routing/EMF strategy + tenant isolation | Changing routing key mid-tx switches connections |
| Queries joining two sources | Read model or service aggregation | JPA joins run across two EMFs |
| Sync after prolonged failures | Retries + inbox + reconciliation | Having an outbox guarantees instant sync |

## 41. Common Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| `NoUniqueBeanDefinitionException` | Two DS/TM/EMF beans of same type without qualifier/default | Name beans, `@Qualifier`/`@Primary`, pick manager explicitly |
| `Not a managed type` | Repository uses wrong EMF or entity packages | Check `entityManagerFactoryRef` and `packages(...)` |
| Repository writes to wrong DB | Wrong scan/transaction manager ref | Separate packages and explicit bindings, integration test |
| Only one DB rolls back | Two independent local transactions | Pick outbox/saga/XA or single DB |
| `@Transactional` has no effect | Self-invocation or bean bypasses Spring proxy | Design proper service boundaries |
| Using `REQUIRES_NEW` yet still partial commit | `REQUIRES_NEW` is not 2PC | Define consistency architecture |
| Outbox event sent twice | Relay crashed before marking | Idempotent consumer / unique inbox |
| Events out of order | Parallel consumers, unguaranteed broker order | Aggregate version / partitioning |
| Reporting missing data | Relay errors, backlog, or schema mismatch | Monitoring, retries, reconciliation |
| Stale state read after write | Replica lag or stale cache | Route to primary or freshness policy |
| Migrations run on only one DB | Boot auto-init picked one `DataSource` | Configure separate migrations |
| Routing key changed yet query hits old DB | Connection already bound in TX | Resolve route before acquisition, test |
| Pool timeout | Holding multiple connections, poor sizing | Limit TX duration, metrics, tune |
| Cross-tenant leak | Missing tenant predicates/routing validation | Trusted context and DB permissions |
| Inconsistent reads across two DBs | No distributed snapshot | Versioning/freshness/read model |
| JTA configured yet still non-atomic | DataSources not XA-enlisted or recovery broken | Verify real XA coordinator/resources |

## 42. Design Workflow Before Writing Code

**Step 1 — Draw data boundaries.** Which entities/tables belong to which DB, and which bounded context owns them?

**Step 2 — List required consistency.** Which steps must be atomic? Which can be eventual? What freshness do post-write reads need?

**Step 3 — Choose the smallest transaction scope preserving invariants.** Grouping critical changes into one local DB transaction is usually simplest when possible.

**Step 4 — Define integration protocols.** Outbox for durable change events, Sagas for multi-step workflows, XA/JTA if atomic distributed commits are needed and supported.

**Step 5 — Configure bean boundaries.** Name every DS/EMF/TM clearly; wire repositories to exact factories and managers; never rely on ambiguous defaults.

**Step 6 — Specify idempotency and ordering.** Stable request/event IDs, unique constraints, aggregate versions, retries, and compensation.

**Step 7 — Define source of truth and recovery.** Reconciliation, dead-letter handling, replay, manual intervention, backlog monitoring.

**Step 8 — Manage schemas/migrations separately.** Never let one initializer migrate only the default DS accidentally.

**Step 9 — Test real failures.** Two DB instances, forced rollbacks, post-commit timeouts, duplicate deliveries, failovers, restarts.

**Step 10 — Observe operations.** Per-resource pool/transaction metrics, tracing/correlation IDs, outbox age, and consistency lag.

## 43. Transaction Strategy Selection Diagram

```text
          Need to write or read multiple DataSources?
                       |
                       v
            Must changes be atomic?
                /                 \
               NO                 YES
               |                   |
               v                   v
        Can it be eventual?    Can they share
            /   \              one DB transaction?
          YES    NO               /     \
           |      |             YES     NO
           v      v              |       |
       Outbox/  Define           v       v
       Saga/    freshness    One DS    Do resources
       read     or workflow  local TX  support XA/2PC?
       model       |                     /     \
                   |                   YES     NO
                   |                    |       |
                   |                    v       v
                   |               JTA/XA    Redesign architecture /
                   |               with      business compensation
                   |               recovery
                   +-------------+------------------+
                                 |
                                 v
                      Idempotency, retries, tests
                                 |
                                 v
                      Monitoring + reconciliation
```

## 44. Summary

In Spring Boot integrating Hibernate/JPA, **multiple DataSources do not automatically share a transaction**. Each `DataSource` can pair with its own `EntityManagerFactory` and `JpaTransactionManager`. `@Transactional` only controls the resources of the selected transaction manager, never automatically coordinating atomic commits across two databases. `@Primary`, `@Qualifier`, and `@EnableJpaRepositories` help select the right beans, yet do not solve the dual-write problem.

When data across two DBs must stay synchronized, define explicit consistency contracts. If a shared invariant requires atomicity, prefer a single local transaction where architecture permits, or consider XA/JTA/2PC if distributed atomic commit is genuinely needed and supported by all resources. When eventual consistency is acceptable, transactional outbox, idempotent inbox, retries, and reconciliation are essential tools. For multi-step workflows, Sagas provide compensation and durable state—**not** cross-system rollbacks.

Coordinating multiple data sources also involves read replica lag, routing keys, schema migrations, caching, tenant isolation, pool sizing, and observability. Tests must exercise genuinely independent databases/transactions and actively inject failures at commit, event emission, consumption, and recovery boundaries.

**Final principle:** document explicitly which resource owns which transaction, which states may be temporarily asynchronous, and how the system recovers if only one step succeeds. That is how to use multiple `DataSource`s safely rather than expecting a single annotation to create a shared transaction.
