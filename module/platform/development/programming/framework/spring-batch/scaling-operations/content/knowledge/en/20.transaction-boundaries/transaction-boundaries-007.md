# Resource-Specific Transaction Managers in Spring Batch

A Spring Batch job reads data via JDBC, updates business entities with JPA, and then sends a message over RabbitMQ. A developer puts `@Transactional` on the service and assumes all three operations will commit or roll back together. When the database writes succeed yet the broker never receives the message, the job may restart and execute some side effects again. The root cause is not just retries: **each transaction manager has its own resource scope**, and a single annotation does not automatically create an atomic transaction across a database, a broker, and an HTTP API.

This lesson **“Resource-Specific Transaction Managers”** belongs to the **Transaction boundary** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models while measuring bottlenecks, ensuring thread safety, handling retries/restarts, operating jobs reliably, and choosing architectures based on real resources.

Lesson principle: **choose a transaction manager matching the actual resource that needs to commit/roll back**, never solely based on a bean name or framework in use. When work involves multiple resources not sharing a single transaction, design idempotency, durable state, and reconciliation instead of promising that all side effects are exactly-once.

Examples target **Spring Batch 5.2.x, Spring Framework 6.x, and Java 17+**. Java snippets are configuration/logic blocks with annotated dependencies, not full standalone applications.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the role of `PlatformTransactionManager` and the scope of resources managed by an implementation.
2. Distinguish transactions across **worker chunks**, **`JobRepository`**, **message listeners**, **broker producers**, and **external APIs**.
3. Choose appropriately between `JdbcTransactionManager`/`DataSourceTransactionManager`, `JpaTransactionManager`, `JmsTransactionManager`, `RabbitTransactionManager`, `KafkaTransactionManager`, or `JtaTransactionManager`.
4. Configure multiple datasources and explicitly assign transaction managers for a Spring Batch 5.2 Step.
5. Analyze the failure window between business DB commits and `JobRepository` checkpoints when the two use different managers.
6. Recognize traps such as wrong `@Transactional` bean selection, `REQUIRES_NEW`, `@Async`, checked exceptions, and self-invocation.
7. Compare local JDBC/JMS transactions, transaction synchronization, and JTA/XA against outbox/inbox and idempotency.
8. Design writers, listeners, and retries/restarts so replaying messages or chunks never produces duplicate business effects.
9. Write integration tests verifying real rollback on each resource and inspecting metadata after crashes.
10. Size concurrency, chunk size, and connection budgets to match SLAs and transaction boundaries.

## 2. What Is a Transaction Manager, and What Does It Manage?

`PlatformTransactionManager` is Spring's **imperative transaction management** interface, allowing callers to begin, commit, or roll back transactions via `TransactionDefinition` and `TransactionStatus`:

~~~java
// Conceptual illustration of key methods, not full Javadoc:
TransactionStatus status = manager.getTransaction(definition);
try {
    performBusinessWork();
    manager.commit(status);
} catch (RuntimeException error) {
    manager.rollback(status);
    throw error;
}
~~~

In Spring Batch, `StepBuilder.chunk(size, transactionManager)` or `StepBuilder.tasklet(tasklet, transactionManager)` typically coordinates this boundary. In application services, Spring AOP for `@Transactional` or `TransactionTemplate` performs a similar role.

However, **commit** applies only to the resources that the manager actually governs. For example:

- `JdbcTransactionManager` manages JDBC connections belonging to its specific `DataSource`.
- `JpaTransactionManager` manages the JPA persistence context/`EntityManager` belonging to its specific `EntityManagerFactory`.
- `JmsTransactionManager` manages local JMS Sessions belonging to a `ConnectionFactory`.
- `KafkaTransactionManager` manages transactions of a transactional Kafka producer factory.
- `JtaTransactionManager` delegates coordination to a global transaction coordinator when resources are configured for XA.

The bean name `transactionManager` is merely a convention, **not a guarantee that the manager covers every resource**. For SQL, messages, or persistence contexts to participate in a transaction, the API in use must acquire resources through a compatible factory/adapter.

### 2.1. Transaction Domains and Execution Scope

An imperative local transaction normally binds resource state to the **executing thread** via `TransactionSynchronizationManager`. If code spawns a new task via `@Async` or an executor, that task does not inherit the active transaction. If a Spring Batch worker runs in another JVM, no Java transaction object is transmitted over a message.

A transaction may begin logically before a physical JDBC connection is acquired, depending on the manager, lazy proxies, and database access. Therefore, distinguish **transaction lifetime** from **connection hold time**, although both can impact throughput and lock contention.

### 2.2. Diagram of Resource Boundaries

~~~mermaid
flowchart TB
    B["Spring Batch Worker Step"] --> T["Step PlatformTransactionManager"]
    T --> D[("Business DB/JPA Resource")]
    B --> R["JobRepository"]
    R --> RT["Repository Transaction Manager"]
    RT --> M[("Batch metadata DB")]
    B --> MQ["Message / Kafka / HTTP"]
    MQ -.-> X["Does not automatically join local DB transaction"]
~~~

The two paths from the Step to the metadata database and business database may share the same datasource/manager or belong to completely independent domains. Messaging/network calls are typically separate resources with their own ack/commit mechanisms.

## 3. Resource-to-Transaction-Manager Selection Table

| Primary resource | Common manager | Scope | Limitations to remember |
| --- | --- | --- | --- |
| Single JDBC `DataSource` | `JdbcTransactionManager` or `DataSourceTransactionManager` | SQL using that exact datasource and transaction-aware connection access | Does not automatically roll back a second datasource |
| JPA/Hibernate | `JpaTransactionManager` | Corresponding `EntityManagerFactory`/persistence context | Does not automatically transact with another JPA factory or broker |
| JMS | `JmsTransactionManager` | Local JMS Session/`ConnectionFactory` | Not atomic with a separate JDBC database |
| RabbitMQ | `RabbitTransactionManager` | Rabbit channel transaction | Spring AMQP **does not support XA** with DB |
| Kafka | `KafkaTransactionManager` | Transactional producer belonging to the matching producer factory | Not automatically atomic with JDBC commits |
| XA JDBC and XA JMS | `JtaTransactionManager` | Resources properly enlisted by a global coordinator | Requires XA-aware factories, coordinator, and recovery |
| In-memory/logic with no transactional resource | `ResourcelessTransactionManager` | Does not roll back JDBC/JPA data | Never use for writers needing DB atomicity |
| R2DBC/reactive processing | `R2dbcTransactionManager` | Reactive transaction bound to Reactor context | Not directly an imperative `PlatformTransactionManager` |

Common class/package names:

~~~text
org.springframework.jdbc.support.JdbcTransactionManager
org.springframework.jdbc.datasource.DataSourceTransactionManager
org.springframework.orm.jpa.JpaTransactionManager
org.springframework.jms.connection.JmsTransactionManager
org.springframework.amqp.rabbit.transaction.RabbitTransactionManager
org.springframework.kafka.transaction.KafkaTransactionManager
org.springframework.transaction.jta.JtaTransactionManager
org.springframework.batch.support.transaction.ResourcelessTransactionManager
org.springframework.r2dbc.connection.R2dbcTransactionManager
~~~

JMS/AMQP/Kafka/JPA/R2DBC dependencies are **optional**: simply having Spring Batch does not mean all classes in the table above are on the classpath.

### 3.1. Local Transactions, Global Transactions, and Eventual Consistency

A **local transaction** typically protects only one transactional resource or transaction domain. Two local managers committing sequentially still leave a failure window between commits.

A **global transaction/JTA XA** can coordinate multiple XA-capable resources via **two-phase commit**, provided they are configured for XA and genuinely enlisted. You cannot put HTTP APIs, RabbitMQ, or Kafka into a shared XA transaction simply by calling them inside one method.

**Eventual consistency** uses outbox/inbox, durable state, replay, and idempotency so each resource commits independently while retaining a recovery path. This is usually the practical choice when services communicate over HTTP or publish to brokers outside a shared XA domain.

## 4. How Does a JobRepository Transaction Differ from a Step Transaction?

A Spring Batch chunk-oriented step takes two key dependencies:

~~~java
@Bean
public Step processStep(
        JobRepository jobRepository,
        @Qualifier("businessTxManager") PlatformTransactionManager businessTx,
        ItemReader<OrderRow> reader,
        ItemWriter<OrderRow> writer) {

    return new StepBuilder("processStep", jobRepository)
            .<OrderRow, OrderRow>chunk(200, businessTx)
            .reader(reader)
            .writer(writer)
            .build();
}
~~~

- `JobRepository` manages `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`.
- `businessTx` coordinates the **chunk processing** transaction: read/process/write and metadata updates across the step lifecycle.

In Spring Batch 5.2, the Step's transaction manager **can differ** from the manager used by `JobRepository`. The official documentation specifically warns about this case: the business database and batch metadata will **not automatically participate in the same transaction**, so a failure after processing can cause items to be reprocessed on restart.

### 4.1. Chunk Transactions and Checkpoints

~~~mermaid
sequenceDiagram
    participant S as Chunk Step
    participant T as Step TX Manager
    participant D as Business DB
    participant R as JobRepository
    S->>T: BEGIN
    S->>D: Read / Process / Write chunk
    S->>R: Persist StepExecution + ExecutionContext
    S->>T: COMMIT (or ROLLBACK)
    Note over D,R: Atomic only when metadata and business truly share a transaction
~~~

In a default chunk-oriented step, the framework updates checkpoints/status before committing the chunk per `TaskletStep` lifecycle. If the repository and writer share **one datasource and one transaction manager**, repository operations can join the same properly configured local transaction.

If the repository lives on a different datasource, scenarios like this can happen:

~~~text
Business database A: chunk data COMMITTED
Metadata database B: checkpoint still reflects old state
Process: JVM crash / metadata update failure
Restart: reader may reprocess items already in A
~~~

Conversely, if metadata advances while the business write rolls back, records risk being skipped. Exact order and state depend on propagation, failure point, and configuration; **never build designs relying on an implicit commit order**.

### 4.2. Why Must Checkpoints Be Durable?

`ExecutionContext` stores reader position/step state for restarts. If metadata is lost or out of sync with business commits, restart logic cannot guess which data was already processed in another resource.

Protect with **immutable source snapshots, idempotent business keys, tested transaction boundaries, and reconciliation**. Never manually update `BATCH_STEP_EXECUTION` status to `COMPLETED` to hide discrepancies.

## 5. JDBC: Choosing a Transaction Manager by DataSource

For business writers using `JdbcTemplate`/`JdbcBatchItemWriter` on a single datasource, a typical configuration is:

~~~java
@Bean("ordersTxManager")
public PlatformTransactionManager ordersTxManager(
        @Qualifier("ordersDataSource") DataSource dataSource) {
    return new JdbcTransactionManager(dataSource);
}
~~~

`JdbcTransactionManager` is a subclass of `DataSourceTransactionManager` that adds exception translation at commit/rollback. Both manage local JDBC transactions on the supplied datasource.

For resources to truly participate:

- `JdbcTemplate`/`NamedParameterJdbcTemplate` must use that exact datasource.
- Code must obtain connections via Spring-aware mechanisms such as `DataSourceUtils`, rather than opening standalone connections via `DriverManager`.
- If using a routing datasource, verify which datasource is selected per thread/context and check read/write routing.
- A different driver, reader cursor, or transaction manager may hold a separate connection; measure actual lifetimes.
- Having the same JDBC URL across two separate pools/connections **does not mean sharing the same local transaction**.

### 5.1. `TransactionTemplate`: Intentional Boundaries

~~~java
@Service
public class OrderOrchestrator {
    private final TransactionTemplate tx;
    private final OrderDao orders;
    private final RemoteService remote;

    public OrderOrchestrator(
            @Qualifier("ordersTxManager") PlatformTransactionManager tm,
            OrderDao orders,
            RemoteService remote) {
        this.tx = new TransactionTemplate(tm);
        this.orders = orders;
        this.remote = remote;
    }

    public void process(long orderId) {
        tx.executeWithoutResult(s -> orders.markPending(orderId));

        // First transaction already COMMITTED, provided the caller
        // does not hold an outer transaction across this method.
        remote.callWithIdempotencyKey(orderId, "op-" + orderId);

        tx.executeWithoutResult(s -> orders.markReady(orderId));
    }
}
~~~

`OrderDao` and `RemoteService` are illustrative application types. This pattern must run **outside an outer chunk/tasklet transaction**; if a `REQUIRED` transaction from the same manager already wraps it, default `TransactionTemplate` calls may join that outer transaction and put the network call back inside a long transaction. You also need durable work state, retries, fencing, and reconciliation to recover crashes across the three steps—not just three lines of code.

### 5.2. Reader on DB A and Writer on DB B

A Step can read from datasource A and write to datasource B. If the chunk manager governs B, reading A **does not automatically join transaction B**. Never assume rolling back B precisely “rewinds” A's cursor/snapshot.

For large data migrations, you can often use **an immutable snapshot on A + idempotent upserts on B + `JobRepository` checkpoints**, rather than demanding XA across two databases when strict point-in-time atomicity is not truly required.

## 6. JPA/Hibernate: Match the Manager to the `EntityManagerFactory`

When a Step writes entities with JPA, the transaction manager should normally be a `JpaTransactionManager` for the exact `EntityManagerFactory`:

~~~java
@Bean("billingJpaTxManager")
public PlatformTransactionManager billingJpaTxManager(
        @Qualifier("billingEntityManagerFactory") EntityManagerFactory emf) {
    return new JpaTransactionManager(emf);
}

@Bean
public Step billingJpaStep(
        JobRepository repository,
        @Qualifier("billingJpaTxManager") PlatformTransactionManager tm,
        ItemReader<BillingEntity> reader,
        JpaItemWriter<BillingEntity> writer) {

    return new StepBuilder("billingJpaStep", repository)
            .<BillingEntity, BillingEntity>chunk(100, tm)
            .reader(reader)
            .writer(writer)
            .build();
}
~~~

`BillingEntity`/`JpaItemWriter` and the factory are configured elsewhere. `JpaTransactionManager` understands the JPA persistence context and flushing; mistakenly picking `JdbcTransactionManager` for a JPA writer can keep JPA operations out of the intended transaction, trigger `TransactionRequiredException`, or commit at the wrong boundary.

A `JpaTransactionManager` can coordinate a `JdbcTemplate` using **the same JDBC datasource** under compatible provider/dialect setups; this still does not combine multiple distinct persistence units into a single atomic transaction.

### 6.1. Flushing and Memory Inside a Chunk

- `persist/merge` can retain entities in the persistence context until flush.
- Constraint errors sometimes surface at flush/commit rather than immediately upon `save()`.
- If the persistence context retains many entities, heap/GC pressure grows with chunk size.
- A JPA `EntityManager` is not safe when shared across multiple chunk threads; use properly scoped/transaction-bound `EntityManager` instances.
- Tune chunk size and batching/flush/clear according to your writer implementation and real benchmarks rather than merely adding threads.

## 7. Two DataSources: Metadata and Business Use Two Transaction Managers

Many applications separate batch metadata from business data:

~~~text
batchDataSource:
  BATCH_JOB_INSTANCE
  BATCH_JOB_EXECUTION
  BATCH_STEP_EXECUTION
  BATCH_STEP_EXECUTION_CONTEXT

businessDataSource:
  source_orders
  normalized_orders
  business_outbox
~~~

When the two datasources/transaction managers differ, **there is no shared transaction coordinator** by default.

### 7.1. Spring Batch 5.2 Configuration with Explicit Qualifiers

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableBatchProcessing(
        dataSourceRef = "batchDataSource",
        transactionManagerRef = "batchTxManager")
public class BatchResourceConfig {

    // batchDataSource/businessDataSource must be defined in a separate
    // datasource configuration with drivers, credentials, and pools.

    @Bean("batchTxManager")
    public PlatformTransactionManager batchTxManager(
            @Qualifier("batchDataSource") DataSource ds) {
        return new JdbcTransactionManager(ds);
    }

    @Bean("businessTxManager")
    public PlatformTransactionManager businessTxManager(
            @Qualifier("businessDataSource") DataSource ds) {
        return new JdbcTransactionManager(ds);
    }

    @Bean
    public Step ordersStep(
            JobRepository repository,
            @Qualifier("businessTxManager") PlatformTransactionManager tm,
            ItemReader<OrderRow> reader,
            ItemWriter<OrderRow> writer) {
        return new StepBuilder("ordersStep", repository)
                .<OrderRow, OrderRow>chunk(250, tm)
                .reader(reader)
                .writer(writer)
                .build();
    }
}
~~~

`OrderRow` and datasource beans are application-supplied components, not a complete copy-run program. When using Spring Boot, `@EnableBatchProcessing` can interact with Boot auto-configuration; verify which beans are actually created and which transaction manager backs the repository. `@Qualifier` prevents injecting the wrong bean when multiple `PlatformTransactionManager` beans exist.

### 7.2. Failure Window Between Two Commits

| Crash state | Business data | `JobRepository` checkpoint | Consequence |
| --- | --- | --- | --- |
| Neither committed | No new chunk | Old | Normal retry if input is stable |
| Business committed, old checkpoint | Written | Not advanced | **Replay/duplicates** if writer is not idempotent |
| Checkpoint advanced, business rolled back | Not written | Appears advanced | **Skipped** data without special recovery |
| Both committed | Written | Advanced | Expected state |
| Uncertain | Unknown | Unknown | Use audit/reconciliation; never blindly edit metadata |

Spring Batch 5.2 official documentation explicitly notes: a Step manager differing from the repository manager is valid, yet the two DBs no longer share a transaction. Do not design assuming “business definitely commits before metadata” or vice versa; actual failure paths depend on transaction participation and flush/commit timing.

### 7.3. When Metadata and Business Share a DataSource

You can configure the same datasource **and the same transaction manager** for both Step and `JobRepository` so chunk metadata updates participate in the same local transaction. Verify resource binding, repository advice, propagation, and actual writer transaction participation.

Sharing a server/URL/username **is not enough** if two separate pools/connections/managers are used. Furthermore, message/file/HTTP side effects still remain outside the JDBC transaction boundary.

## 8. Multiple Managers and `@Transactional`

With multiple managers in a Spring context, specify the target manager explicitly on services:

~~~java
@Service
public class DomainServices {

    private final OrdersDao orders;
    private final AuditDao audit;

    public DomainServices(OrdersDao orders, AuditDao audit) {
        this.orders = orders;
        this.audit = audit;
    }

    @Transactional("businessTxManager")
    public void updateBusiness(long id) {
        orders.update(id);
    }

    @Transactional("auditTxManager")
    public void appendAudit(long id) {
        audit.insert(id);
    }
}
~~~

The two methods commit independently; if you call `updateBusiness` then `appendAudit`, an audit failure does not automatically roll back the already-committed business update. Never add an outer annotation and claim atomicity if the outer manager governs only one resource.

### 8.1. Propagation Across Different Transaction Domains

- `REQUIRED`: joins an active transaction of **the matching manager**, if one exists.
- `REQUIRES_NEW`: opens an independent transaction; may hold/suspend outer resources and require another connection.
- `NESTED`: depends on resource savepoint support; not available by default in JPA/JTA.
- `NOT_SUPPORTED`: suspends a matching transaction; does not necessarily commit or release prior locks/connections.

If a method inside a chunk selects a **different manager**, two concurrent transaction domains can exist on the same thread. That is not a single global transaction.

### 8.2. Spring Proxies and Self-Invocation

In default proxy mode, `@Transactional` triggers only when calls **pass through the Spring proxy**. Calling `this.appendAudit(...)` within the same bean can bypass the callee's annotation. Integration tests must fetch beans from the Spring context and test real rollbacks rather than directly instantiating with `new`.

### 8.3. `@Async`/Executors Do Not Inherit Local Transactions

~~~java
@Transactional("businessTxManager")
public void updateThenDispatch() {
    orders.update(...);
    executor.execute(() -> publishEvent(...));
    // New thread may run before DB commit and
    // does not automatically inherit the current transaction.
}
~~~

This is pseudocode for an anti-pattern. Even `@TransactionalEventListener(phase=AFTER_COMMIT)` does not make events durable if the JVM dies right after DB commit; for critical data, use a transactional outbox.

## 9. Transaction Attributes and Rollback Rules

Spring Batch allows configuring timeout, isolation, and propagation on chunk transactions:

~~~java
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.interceptor.DefaultTransactionAttribute;

DefaultTransactionAttribute txAttributes =
        new DefaultTransactionAttribute();
txAttributes.setPropagationBehavior(
        TransactionDefinition.PROPAGATION_REQUIRED);
txAttributes.setIsolationLevel(
        TransactionDefinition.ISOLATION_READ_COMMITTED);
txAttributes.setTimeout(30);

Step step = new StepBuilder("updateStep", jobRepository)
        .<OrderRow, OrderRow>chunk(200, businessTxManager)
        .reader(reader)
        .writer(writer)
        .transactionAttribute(txAttributes)
        .build();
~~~

This code is a configuration fragment and does not declare `JobRepository`, `businessTxManager`, reader, or writer. Transaction timeout **does not** automatically abort blocking HTTP calls; network client request deadlines are still required.

### 9.1. Exceptions Do Not Always Roll Back Automatically

With Spring `@Transactional`, by default `RuntimeException` or `Error` triggers rollback; checked exceptions may require `rollbackFor`. Spring Batch also applies rollback/retry/skip logic per Step policy, so test final behavior rather than guessing from a single annotation.

~~~java
@Transactional(
        transactionManager = "businessTxManager",
        rollbackFor = ExternalValidationException.class)
public void writeValidated(OrderRow row)
        throws ExternalValidationException {
    validate(row);
    repository.save(row);
}
~~~

If code swallows an exception and returns normally, the interceptor may commit. With `REQUIRES_NEW`, an inner transaction can commit before the outer chunk rolls back; avoid independent “commit per item” inside a chunk when atomic chunk writes are the goal.

## 10. Resource Transactions in Messaging: JMS, RabbitMQ, and Kafka

Distinguish **message transport transactions/acks** from **database transactions**.

### 10.1. JMS: Local JMS Session

`JmsTransactionManager` manages local Session transactions for a JMS `ConnectionFactory`:

~~~java
@Bean("jmsTxManager")
public PlatformTransactionManager jmsTxManager(
        jakarta.jms.ConnectionFactory cf) {
    return new JmsTransactionManager(cf);
}
~~~

Listeners/containers/templates must be configured to use the transactional session properly. JMS messages can be redelivered when a session rolls back, yet SQL on a separate JDBC datasource **does not automatically roll back** when the JMS transaction rolls back.

If atomicity between JMS and a database is required, consider `JtaTransactionManager` with an **XA-capable JMS `ConnectionFactory` and XA JDBC datasource** enlisted by a coordinator. Otherwise, use at-least-once delivery, idempotent JDBC writes, and durable inbox/outbox.

### 10.2. RabbitMQ: Local Channel, No XA

`RabbitTransactionManager` manages local transactions on Rabbit connections/channels:

~~~java
@Bean("rabbitTxManager")
public PlatformTransactionManager rabbitTxManager(
        org.springframework.amqp.rabbit.connection.ConnectionFactory cf) {
    return new RabbitTransactionManager(cf);
}
~~~

Spring AMQP explicitly states this manager **does not support XA** to share an atomic transaction between Rabbit and JDBC. Durable queues, message persistence, publisher confirms, acknowledgements, and local channel transactions address different failure modes. Never treat them as a “business exactly-once” button.

### 10.3. Kafka: Producer Transactions Are Not JDBC Transactions

`KafkaTransactionManager` manages Kafka producer transactions for a `ProducerFactory` configured as transactional:

~~~java
@Bean("kafkaTxManager")
public KafkaTransactionManager<String, String> kafkaTxManager(
        ProducerFactory<String, String> pf) {
    return new KafkaTransactionManager<>(pf);
}
~~~

The producer requires an appropriate `transactionIdPrefix`, and each application instance must respect Kafka's uniqueness/fencing requirements. `KafkaTemplate` must use the matching factory to participate in the transaction.

Spring Kafka supports **transaction synchronization** when a JDBC transaction manager is active. In some flows, the DB commits first and then the Kafka transaction commits. If the Kafka commit fails **after the DB has committed**, synchronization cannot undo the DB. Commit ordering across transaction boundaries can be adjusted in some setups, yet **two local commits still leave a failure window**.

~~~text
DB:     BEGIN -> UPDATE -> COMMIT OK
Kafka:  BEGIN -> SEND   -> COMMIT FAIL

Result: DB committed, Kafka did not commit.
You cannot invoke Kafka rollback to reverse the DB.
~~~

If you need “when DB commits, the message is eventually published”, prefer a **transactional outbox** in the same database as the business write, then publish to Kafka with retries/deduplication.

### 10.4. Kafka Consumer Offsets Are Not Spring Batch Checkpoints

Kafka offsets, `JobRepository` checkpoints, and business DB rows belong to separate state systems. A JDBC rollback does not automatically roll back committed offsets unless the pipeline uses explicit coordination. For Kafka readers in batch jobs, define source cutoffs, end offsets, redelivery handling, and idempotent writers; never assume reading a live topic equals an immutable snapshot.

## 11. When Do You Need JTA/XA Across Multiple Resources?

`JtaTransactionManager` is Spring's adapter to a **global transaction coordinator**. Achieving an atomic transaction across two XA-capable databases or an XA JDBC resource and XA JMS requires all of the following simultaneously:

1. An active JTA transaction coordinator with proper transaction logs and recovery.
2. Both resource factories configured as **XA-capable**; never use non-XA JDBC pools or JMS factories and assume XA works.
3. Operations genuinely enlisted in the same global transaction; verify via integration tests.
4. Drivers/providers, isolation levels, and timeouts supporting the required configuration.
5. Runbooks for coordinator crashes, heuristic outcomes, and in-doubt transactions.
6. Two-phase commit (2PC) overhead acceptable within SLA and lock budgets.

~~~mermaid
flowchart TB
    C["JTA Coordinator"] --> XA["XA JDBC Resource A"]
    C --> XB["XA JDBC Resource B"]
    C --> JM["XA JMS Resource (if any)"]
    XA --> P["Prepare / vote"]
    XB --> P
    JM --> P
    P --> F["Commit / rollback / recovery"]
~~~

Two conceptual phases:

- **Prepare:** the coordinator asks resources whether they are ready to commit and persists recovery state.
- **Commit/rollback:** the coordinator makes the final decision and must be able to recover in-flight transactions after a crash.

### 11.1. XA Is Not Free

- Adds round trips, transaction logging, longer lock retention, and operational complexity.
- Introduces **in-doubt** states or heuristic mixed outcomes when resources/coordinators fail.
- Not all drivers, pools, or cloud infrastructures properly support XA.
- External HTTP APIs and many brokers do not support XA.
- Database rollback does not undo an already-sent email or payment charge.
- Must test **coordinator** failover/recovery, not just Step restarts.

**JTA/XA is worth considering** when atomicity across multiple XA-capable resources is strictly mandatory and operations teams can manage it. Otherwise, staging + outbox/inbox + idempotency usually rely far less on distributed locks.

### 11.2. `ChainedTransactionManager` Does Not Provide Atomicity

A “chained transaction manager” that sequentially commits local manager A and then local manager B lacks real prepare/commit coordination. If A commits and B fails, A cannot be rolled back simply by calling `rollback()` afterward.

Several chained managers in the Spring ecosystem have been deprecated. **Never treat chaining or transaction synchronization as a substitute for XA** when business rules demand “both commit or neither commits”.

## 12. Transactional Outbox: Using One JDBC Transaction to Avoid Dual Writes

When Spring Batch must update a business DB **and** publish Kafka/Rabbit events, a robust solution is writing **business state + outbox event in the same DB transaction**. After commit, a separate dispatcher sends messages outside the database transaction.

~~~mermaid
sequenceDiagram
    participant W as Spring Batch Writer
    participant D as Business DB
    participant X as Outbox Dispatcher
    participant B as Broker / Downstream
    W->>D: BEGIN business JDBC TX
    W->>D: UPSERT business data
    W->>D: INSERT outbox event
    W->>D: COMMIT
    X->>D: Claim pending event, COMMIT
    X->>B: Publish event (outside DB TX)
    B-->>X: Confirm / response
    X->>D: Mark SENT in short TX
    Note over X,B: Crash after publish before SENT can resend event
~~~

**Prerequisite:** business rows and outbox rows must reside in the same transactional resource managed by the Step writer's manager. If the outbox table is on another datasource or messages are published inside a pre-commit callback, the atomicity gap remains.

### 12.1. Example PostgreSQL Schema

~~~sql
CREATE TABLE order_projection (
    order_id BIGINT PRIMARY KEY,
    source_version BIGINT NOT NULL,
    normalized_amount NUMERIC(18,2) NOT NULL
);

CREATE TABLE order_outbox (
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'NEW',
    PRIMARY KEY (order_id, source_version, event_type)
);
~~~

The key `(order_id,source_version,event_type)` is a viable **idempotency key** for this example. If payloads differ at the same version, raise a conflict; `ON CONFLICT DO NOTHING` does not automatically verify identical payload contents.

### 12.2. `ItemWriter` Writing Two Tables in One Transaction

~~~java
import java.math.BigDecimal;

import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Component;

record ProjectedOrder(
        long orderId, long sourceVersion, BigDecimal amount) {}

@Component
public class ProjectionAndOutboxWriter
        implements ItemWriter<ProjectedOrder> {

    private final NamedParameterJdbcTemplate jdbc;

    public ProjectionAndOutboxWriter(
            @Qualifier("businessJdbcTemplate")
            NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends ProjectedOrder> chunk) {
        for (ProjectedOrder row : chunk) {
            MapSqlParameterSource p = new MapSqlParameterSource()
                    .addValue("id", row.orderId())
                    .addValue("ver", row.sourceVersion())
                    .addValue("amount", row.amount())
                    .addValue("payload", makePayload(row));

            jdbc.update("""
                INSERT INTO order_projection(
                    order_id, source_version, normalized_amount)
                VALUES (:id, :ver, :amount)
                ON CONFLICT (order_id)
                DO UPDATE SET
                    source_version = EXCLUDED.source_version,
                    normalized_amount = EXCLUDED.normalized_amount
                WHERE order_projection.source_version
                       < EXCLUDED.source_version
                """, p);

            jdbc.update("""
                INSERT INTO order_outbox(
                    order_id, source_version, event_type, payload)
                VALUES (
                    :id, :ver, 'ORDER_PROJECTED', CAST(:payload AS jsonb))
                ON CONFLICT (order_id, source_version, event_type)
                DO NOTHING
                """, p);
        }
    }

    private String makePayload(ProjectedOrder row) {
        // Illustrative JSON; production uses a serializer/versioned schema.
        return "{\"orderId\":" + row.orderId()
                + ",\"version\":" + row.sourceVersion() + "}";
    }
}
~~~

The writer does not open transactions itself: the Spring Batch Step must pass **`businessTxManager` sharing the same datasource as `businessJdbcTemplate`**.

~~~java
@Bean
public Step projectAndNotifyStep(
        JobRepository repository,
        @Qualifier("businessTxManager") PlatformTransactionManager tm,
        ItemReader<ProjectedOrder> reader,
        ProjectionAndOutboxWriter writer) {

    return new StepBuilder("projectAndNotifyStep", repository)
            .<ProjectedOrder, ProjectedOrder>chunk(250, tm)
            .reader(reader)
            .writer(writer)
            .build();
}
~~~

With the right resource and local transaction, if the writer throws an exception between the projection upsert and the outbox insert, **both changes in the chunk roll back**. If an update is a no-op due to replaying the same/older version, outbox uniqueness still guards the logical event ID; add rules to detect version conflicts.

### 12.3. Dispatcher Publishes Messages After Commit

The dispatcher reads unsent outbox rows, claims them via lease/`SKIP LOCKED` in a **short DB transaction**, commits, publishes to the broker, and then marks `SENT` in another transaction.

If publishing succeeds yet the process dies **before marking `SENT`**, the message may be sent again. Therefore:

- Use a stable event identity derived from business keys/versions.
- Consumers must support deduplication or idempotency.
- Outbox retention/cleanup must not purge rows before proper processing evidence exists.
- Monitor pending event age, retry counts, DLQs, publisher confirm errors, and ETAs.
- Never hold DB connections/row locks while waiting on slow brokers.

### 12.4. Receiver-Side Inbox/Deduplication

~~~sql
CREATE TABLE consumed_event (
    consumer_name VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (
        consumer_name, order_id, source_version, event_type)
);
~~~

The consumer must insert the dedupe marker **in the same transaction as the DB side effects it protects**. If the marker commits first while the business write rolls back, the system can mark an event processed while outputs are missing. If the business write commits while the marker does not, redelivery can double the effect. Inside the same database transaction, unique keys and business writes commit/roll back together.

For emails, payment HTTP calls, object storage, or other databases, a local inbox table **does not carry atomicity to the target system**: matching idempotency keys or reconciliation remain necessary.

## 13. Resources That Do Not Roll Back with JDBC: Files, Object Storage, HTTP

Not every `ItemWriter` participates in JDBC-style transactions:

- File writers may append bytes that do not vanish when a JDBC transaction rolls back.
- Succeeded object storage uploads are not undone by `JdbcTransactionManager.rollback()`.
- An HTTP POST may already create a charge even if the worker times out and the chunk rolls back.
- Kafka/Rabbit publishes may reach the broker even if the DB writer fails.
- A second datasource may commit independently when the Step uses a different local manager.

### 13.1. Pattern for Files/Object Storage

- Write to a **temporary object/path** named with the `JobExecution`/partition or run version.
- Verify counts, checksums, schemas/manifests, and business invariants.
- Publish via a **commit marker/manifest version** once all outputs are valid.
- Base retry/idempotency on stable object keys or source versions.
- Clean up failed temporary outputs via a retention runbook, never confusing temporary artifacts with published data.

Never assume `@Transactional` around a file-writing method makes the filesystem roll back automatically.

### 13.2. Never Hold a Transaction Across a Network Call

If `ItemProcessor` or `ItemWriter` calls an external API **inside a chunk transaction**, the DB transaction can stretch to HTTP p99 latency, holding connections/locks and worsening contention as concurrency grows.

A better design in many cases:

~~~text
Short TX #1: Claim + persist operation key -> COMMIT
No DB TX:    Call HTTP/gRPC with deadline and idempotency key
Short TX #2: Persist result / check lease token -> COMMIT
Batch step:  Process immutable staged data + DB chunk TX
~~~

This is an eventual-consistency state machine, not a system-wide transaction. Calling the network inside an outer chunk transaction—even via a `NOT_SUPPORTED` helper—can still leave outer resources/locks held; separate it **genuinely** from any open transaction.

## 14. `ResourcelessTransactionManager` and R2DBC: Choosing the Right Model

### 14.1. `ResourcelessTransactionManager`

`ResourcelessTransactionManager` provides no real DB transaction rollback for JDBC, JPA, or message brokers. It can be useful for pure in-memory steps, file tasks, or non-transactional resources when the architecture accepts the corresponding restart semantics.

**Never** replace `JdbcTransactionManager` with a resourceless manager merely to cut overhead while expecting chunk writers to roll back on failure. Non-transactional steps require explicit business compensation/idempotent outputs and careful checkpoints.

### 14.2. `ReactiveTransactionManager` and R2DBC

`R2dbcTransactionManager` is a `ReactiveTransactionManager` operating via Reactor contexts and resource binding distinct from the imperative thread-bound model. It is **not** a `PlatformTransactionManager` passed directly to Spring Batch 5.2's `StepBuilder.chunk(size, txManager)`.

If an application mixes imperative Spring Batch with reactive services, define boundaries, cancellation, and retries explicitly. Never assume a `Mono`/`Flux` created inside imperative `@Transactional` automatically joins a JDBC transaction or vice versa.

## 15. Resource Transactions in Multi-Threading and Distributed Execution

A Step running across multiple threads/pods does not mean all workers share one physical transaction.

| Model | Concurrency unit | Transaction guarantees to verify |
| --- | --- | --- |
| Single chunk step | One chunk stream | Each chunk transaction governed by chosen manager |
| Multi-threaded step | Multiple chunk threads in one `StepExecution` | Transactions typically thread-bound; shared reader/writer thread safety |
| Parallel steps | Multiple independent `StepExecution`s | Each Step can pick a different manager; resource pools add up |
| Local partitioning | Per-partition worker `StepExecution`s | `@StepScope` readers, separate transaction per worker chunk |
| Remote partitioning | Worker `StepExecution`s across multiple JVMs | Each JVM configures its own manager/resources, shared `JobRepository` |
| Remote chunking | Chunk messages sent to workers | Worker DB transaction separate from broker ACK/reply; replay/idempotency |

### 15.1. `@StepScope` Does Not Replace a Transaction Manager

`@StepScope` scopes reader/writer beans to a `StepExecution`, not to a new transaction manager. In a multi-threaded step, multiple chunk threads can share one `StepExecution` and shared reader state. In partitioning, each partition gets its own context, aiding shard-level checkpoints; however, singleton services and DB pools can still be shared across multiple workers.

### 15.2. Pool Size and Transaction Duration

Suppose 8 worker pods each have a Hikari pool capped at 10 connections, and the manager pool is capped at 6:

\[
C_{\mathrm{configured}}=8\times10+6=86.
\]

This is the **configured ceiling** across those illustrative pools, excluding online applications or separate repositories. If every worker holds a JDBC connection while waiting on HTTP, `Hikari pending` can climb even while database CPU stays low. Raising the connection pool may relieve short-term waits yet worsen DB lock/IO contention.

Measure **transaction duration, connection hold time, p95/p99 chunk latency, rollback rate, and committed throughput**, not just active thread count.

### 15.3. Concurrency Does Not Create New Atomicity

If a Step updates database A and database B without XA, running 32 partitions only creates more opportunities for partial commits. Before scaling, prove writers have idempotent business keys/versions and recovery paths for both resources.

## 16. Retry and Restart When Two Resources Commit Independently

A chunk can be reprocessed due to exceptions, restarts, broker redeliveries, or missing checkpoints even when an external effect already completed.

### 16.1. Representative Failure Windows

~~~text
Case A: DB committed, stale metadata
  businessDB COMMIT
  JobRepository has not durably persisted checkpoint
  JVM crash
  restart -> chunk replay -> writer must be idempotent

Case B: DB rolled back, event already published
  broker receives event
  businessDB transaction rolls back
  consumer sees data that does not exist

Case C: Outbox event published, not yet marked SENT
  broker receives event
  dispatcher crashes
  dispatcher restarts -> republishes
  consumer uses inbox/dedupe
~~~

| Crash point | Business data | Metadata / broker | Action |
| --- | --- | --- | --- |
| Before DB commit | Rolled back if matching manager | Old checkpoint | Retry chunk if inputs are stable |
| After business commit, before checkpoint | Written | Metadata lags behind | Upsert/dedupe and reconciliation |
| After DB + outbox commit, before publish | Written | Outbox `NEW` | Dispatcher recovers and publishes |
| After publish, before mark `SENT` | Written | Broker may have received | Consumer dedupe, dispatcher retries |
| After JMS ACK, before DB commit | May be missing | Message may not redeliver | Exact ACK/transaction/recovery design |
| Remote worker still `STARTED` after manager fails | May still be writing | Stale metadata | Liveness/fencing before restart |
| Swallowed checked exception | May commit unexpectedly | Misleading batch status | Error handling/rollback rules |

### 16.2. Fault-Tolerant Steps Roll Back Only Actually Participating Resources

~~~java
return new StepBuilder("retryStep", repository)
        .<OrderRow, OrderRow>chunk(100, businessTxManager)
        .reader(reader)
        .writer(writer)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .build();
~~~

This is a snippet: `TransientDataAccessException` is a Spring JDBC exception hierarchy; configure exact readers/writers and suitable skip/retry policies. An external API call or broker publish that completed before failure **is not rolled back by the JDBC transaction manager**.

### 16.3. Restarting the Right `JobInstance`

- Preserve identifying `JobParameters`, snapshot version, partition names, and `ExecutionContext`.
- Never change `run.id` to create a new `JobInstance` and call that a restart.
- Never re-split partition ranges/files within the same `JobInstance` while old checkpoints exist.
- For remote workers, confirm stale-generation workers have stopped before re-running a `StepExecution`.
- Never manually edit `BATCH_STEP_EXECUTION` metadata to “turn it green”.
- After failure/restart, compare outputs by business keys, versions, and checksums rather than relying only on `BatchStatus.COMPLETED`.

## 17. Calculating Transaction and Connection Budgets by SLA

Suppose we need to process **1,200,000 items** within a **30-minute processing window**, reserving another 10 minutes for setup and reconciliation. Required commit throughput is:

\[
R_{\mathrm{required}}
=\frac{1{,}200{,}000}{30\times60}
\approx667\ \text{items/s}.
\]

If one worker empirically achieves 140 committed items/s without contention, the ideal count is:

\[
N_{\mathrm{ideal}}
=\left\lceil\frac{667}{140}\right\rceil=5.
\]

However, adding workers increases connections, DB locks, broker requests, and JPA persistence contexts. If a transaction holds a connection for 250 ms per chunk and must complete 30 chunks/s, Little's law gives roughly:

\[
L_{\mathrm{DB}}\approx30\times0.25=7.5
\]

connections **busy on average** for that measured boundary, excluding metadata, reader cursors, and pool contention. This is a **hypothetical estimate**, not an exact Hikari configuration.

### 17.1. Why Choosing the Right Manager Alone Is Not Enough

- Right JDBC manager, yet writer calls HTTP inside transaction: connection holds stretch out.
- Right JPA manager, yet chunks are too large: persistence context/locks grow.
- Right JMS manager, yet DB writes are independent: redelivery causes duplicates if non-idempotent.
- Right transactional Kafka producer, yet DB already committed: partial failures still exist.
- Right JTA XA, yet concurrency/locks/2PC overhead blows past SLA: job runs slowly and is hard to operate.

Resource optimization must start from **correct transaction boundaries**, and only then tune chunk size, worker concurrency, DB pools, and broker consumers.

## 18. Design Selection Matrix by Resource

| Step requirement | Recommendation | What to verify |
| --- | --- | --- |
| Write to one JDBC datasource | `JdbcTransactionManager`/`DataSourceTransactionManager` | SQL on same datasource, real rollback |
| Write JPA entities | `JpaTransactionManager` for matching factory | `EntityManager`/flush/rollback |
| Read DB A, write DB B | Manager for B; stable snapshot on A | Reader restarts, idempotent writer |
| Separate metadata DB | Separate repository manager | Business–metadata crash window |
| JMS receive + DB write | JMS transaction + idempotent DB, or JTA XA if qualified | ACK/rollback/redelivery |
| RabbitMQ + DB | Business DB TX + outbox | Rabbit manager lacks XA, replay-safe |
| Kafka + DB | DB TX + outbox/inbox | Synchronized commits still have failure window |
| Two XA databases needing atomicity | JTA XA | XA factories, coordinator, recovery |
| File/object storage output | Temp/immutable output + commit marker | JDBC rollback does not delete files |
| HTTP creating business effects | Durable work state + idempotency keys | Timeouts after remote success and replay |
| Reactive R2DBC pipeline | Dedicated `ReactiveTransactionManager` | Do not pass into imperative chunk builder |
| Purely non-transactional work | `ResourcelessTransactionManager` if appropriate | Accepted rollback/restart semantics |

A sound decision starts with the question: **which resources truly must commit together, and which transactions can they participate in?** Never choose a manager solely by application type.

## 19. Monitoring and Detecting Wrong Transaction Manager Selection

| Layer | Useful metrics | What to diagnose |
| --- | --- | --- |
| Spring Batch | read/write/commit/rollback/skip counts | Are chunks advancing durably? |
| Transaction manager | Begin/commit/rollback, duration, timeouts | Long transactions or wrong nesting? |
| JDBC/Hikari | Active/idle/pending, connection hold/acquire, timeouts | Is the writer on the right pool/transaction? |
| JPA | Flush failures, entity counts, dirty checking, SQL volume | Context bloat, late commit errors? |
| JMS/Rabbit | Unacked, redelivery, DLQ, publish confirms | Are ACKs and business DB diverging? |
| Kafka | Transaction aborts, producer fencing, offset lag | Are transaction/offset semantics right? |
| `JobRepository` | Update latency, stale `STARTED`, checkpoint mismatch | Is metadata still recoverable? |
| Outbox/inbox | Pending age, retry count, dedupe hits | Are messages lost or replayed? |
| Output | Unique business keys, source versions, totals | Is data intact after crash/restart? |
| SLA | Committed items/s, p99 chunk latency, ETA | Meeting deadline with headroom? |

### 19.1. Practical Investigation Procedure

1. Identify the transaction manager bean passed into `StepBuilder.chunk(...)`.
2. Inspect which `DataSource`/`EntityManagerFactory`/`ConnectionFactory` backs that bean.
3. Inspect **which** factory reader/writer/templates actually use, verifying it matches the manager's resource.
4. Deliberately inject an error **after a DB update and before commit** to verify real rollback.
5. Inspect transaction propagation, nested managers, self-invocation, and swallowed exceptions.
6. Identify which datasource/manager `JobRepository` uses; test failures between business commit and metadata update.
7. With brokers, drop responses/ACKs and verify idempotency/outbox/deduplication.
8. Reconcile outputs by keys/versions, not just Batch metadata.

If `@Transactional` “appears to work” yet rollback never happens, it is rarely a framework bug. Check bean selection, resource participation, transaction context, proxy boundaries, and exception rules.

## 20. Integration Testing and Fault Injection

Avoid merely mocking a transaction manager and asserting `rollback()` was called; mocks do not prove the database or broker actually rolled back.

| Scenario | How to test | Expected outcome |
| --- | --- | --- |
| JDBC rollback | Update then throw `RuntimeException` in writer | Matching datasource rolls back |
| Wrong manager | Step uses manager A, writer uses datasource B | Test exposes failure to roll back as expected |
| JPA flush failure | Violate unique key at flush/commit | Chunk fails, metadata/restart accurate |
| Checked exception | Throw checked exception through service | Rolls back per rule, no accidental commit |
| Self-invocation | Call `@Transactional` method in same bean | Test detects bypassed interceptor |
| Two DBs | Business commits then metadata fails | Idempotent writer replay, no lost/duplicate data |
| JMS redelivery | Kill worker before JMS session commit | Message redelivered per policy |
| Rabbit publish outage | DB commits while broker unreachable | Outbox stays pending and retries |
| Kafka commit fails | DB committed, Kafka commit errors | Outbox/reconciliation preserves eventual delivery |
| Outbox dispatcher crash | Kill after publish before `SENT` | Consumer deduplicates properly |
| Kafka/JMS duplicate | Redeliver same message ID | Zero duplicate business effects |
| Multi-threaded step | Scale executor 1/4/8 | Thread-safe reader/writer, identical output |
| Local partitioning | Fail one partition then restart | Only needed slice reruns; accurate context |
| Remote partitioning | Kill worker after commit | Metadata and outputs reconciled |
| HTTP timeout after success | Drop partner response | Stable idempotency key prevents double charge |
| Pool saturation | Lower Hikari limit, raise workers | Backpressure, zero retry storms |

### 20.1. Acceptance Invariants

~~~text
1. Rollback of the chosen resource manager genuinely undoes uncommitted writes.
2. Metadata checkpoints and business commits honor the recovery contract.
3. Business output after crash/restart == clean-run reference.
4. Zero duplicate external business effects.
5. Every expected business key from the snapshot appears per policy.
6. Outbox/inbox entries are never silently lost.
7. Message redelivery never increases the number of business transactions.
8. Job publishes results only after reconciliation passes.
~~~

A `JobExecution` ending `COMPLETED` can still contain business bugs if databases and brokers are poorly coordinated. Across multiple resources, rely on **final data evidence**, not batch status alone.

## 21. Common Misconceptions

| Claim | Correction |
| --- | --- |
| “`@Transactional` rolls back DB and broker together.” | It selects one transaction manager; other resources do not enlist automatically. |
| “A bean named `transactionManager` controls every datasource.” | A manager binds to specific factories/resources. |
| “The Step manager is always the repository manager.” | The two dependencies can differ, creating non-atomic checkpoints. |
| “Two JDBC pools with the same URL share one transaction.” | Different connections/managers do not share transactions automatically. |
| “A JDBC manager suffices for `JpaItemWriter`.” | JPA normally requires a manager matching its `EntityManagerFactory`. |
| “A JMS transaction rolls back the DB automatically.” | Local JMS managers only govern JMS Sessions. |
| “`RabbitTransactionManager` supports XA.” | Spring AMQP does not support XA via this manager. |
| “Kafka transaction sync with JDBC is atomic.” | A failure window still exists between commits. |
| “`ChainedTransactionManager` replaces XA.” | Sequential commits lack atomic coordination. |
| “A `REQUIRES_NEW` commit gets undone by outer rollback.” | Independent inner commits can still survive. |
| “`@Async` inherits local transactions.” | Imperative transactions are thread-bound. |
| “A resourceless manager rolls back JDBC.” | No real JDBC rollback occurs. |
| “Chunk size 1000 is one transaction for the whole job.” | Each chunk has its own transaction. |
| “Outbox guarantees once-only broker delivery.” | Redelivery can occur; consumers must deduplicate. |
| “Transaction timeout automatically cancels HTTP calls.” | Does not automatically enforce network deadlines. |
| “Batch `COMPLETED` proves side effects ran once.” | Reconcile data, versions, and messages. |

## 22. Pre-Production Checklist

- [ ] Mapped every resource: metadata DB, business DB/JPA, brokers, files, object storage, HTTP.
- [ ] Every Step chooses a `PlatformTransactionManager` matching the writer's resource.
- [ ] `JobRepository` uses an explicit datasource/manager with durable metadata.
- [ ] No implicit manager selection when multiple beans of the same type exist.
- [ ] Readers/writers/templates use the exact matching datasource/entity manager/connection factory.
- [ ] Verified real rollbacks on databases/brokers via integration tests.
- [ ] Checked exceptions, propagation, self-invocation, and timeouts are handled properly.
- [ ] Evaluated the business commit–`JobRepository` checkpoint failure window if managers differ.
- [ ] Never claim two DBs are atomic when backed only by two local managers.
- [ ] If using JTA/XA, resources are XA-capable and coordinator/recovery have been tested.
- [ ] For JMS/Rabbit/Kafka, ACK/transaction/redelivery/retry/DLQ behavior is properly designed.
- [ ] For DB + broker, outbox/inbox or equivalent idempotency/reconciliation exists.
- [ ] External APIs enforce deadlines/idempotency keys without holding DB transactions over network waits.
- [ ] Data snapshots/partition plans remain immutable across restarts.
- [ ] Writers resist replay by business key/version.
- [ ] Combined JDBC pools, locks, and broker quotas are budgeted across the entire worker cluster.
- [ ] Chunk size/transaction duration benchmarked under peak volume and skew.
- [ ] Tested crashes at multiple points before/after commit and message publishing.
- [ ] Monitoring covers commits/rollbacks, Hikari pending, outbox age, redeliveries, and business outputs.
- [ ] Runbook exists for `UNKNOWN`/`STARTED` `JobRepository` states requiring reconciliation.

## 23. Self-Check Questions

1. Why cannot a `JdbcTransactionManager` bean automatically roll back a Rabbit message?
2. Which two dependencies does Spring Batch `StepBuilder` use to coordinate chunks and persist checkpoints?
3. When `JobRepository` and the business DB use two different local transaction managers, what can a mid-commit crash cause?
4. Do two datasources pointing to the same JDBC URL automatically form one local transaction?
5. Which resource's manager should `JpaItemWriter` normally use?
6. What resource does `JmsTransactionManager` protect? What is required for atomicity with JDBC?
7. Why is `RabbitTransactionManager` not an XA manager?
8. Does Kafka transaction synchronization completely eliminate the failure window with JDBC?
9. What must an outbox write inside the same DB transaction?
10. Why do outbox dispatchers/consumers need event IDs and deduplication?
11. `REQUIRES_NEW` commits and then the outer chunk rolls back: what happens to the inner changes?
12. Why does `@Async` fail to carry a transaction from a chunk thread to a new task?
13. With 8 worker pods, pool max 10 connections/pod, and manager pool max 6, what is the configured pool ceiling?
14. Does a Step's transaction timeout abort blocking HTTP calls by default?
15. Can an R2DBC transaction manager be passed directly to `chunk(size, PlatformTransactionManager)`?
16. Which test proves a writer participates in the intended transaction manager?
17. When two XA-capable databases truly require atomic commits, what must be prepared beyond instantiating `JtaTransactionManager`?
18. Why is `BatchStatus.COMPLETED` insufficient to prove broker messages were never sent twice?

**Hints:** (1) The manager only knows about JDBC resources. (2) `JobRepository` and `PlatformTransactionManager`. (3) Duplicate replays or skipped items if checkpoints and business commits diverge. (4) No, if connections/pools/managers differ. (5) `JpaTransactionManager` for the matching `EntityManagerFactory`. (6) Local JMS Sessions; XA requires XA JDBC/JMS and a coordinator. (7) Rabbit local transactions are not XA. (8) No, partial commits remain possible. (9) Business state and outbox events. (10) Publish/reply can repeat after crashes. (11) Inner changes can persist. (12) Transactions are thread-bound. (13) `8×10+6=86`. (14) No; configure HTTP deadlines. (15) No; reactive managers differ from imperative `PlatformTransactionManager`. (16) Inject an error after write and verify data rolls back on the right resource. (17) XA factories, coordinator, recovery, fault tests, and 2PC overhead. (18) Consumer deduplication and reconciliation are required.

## References

- [Spring Batch 5.2 — Configuring a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring.html): Step manager can differ from repository manager and warning on non-atomic checkpoints.
- [Spring Batch 5.2 — Commit Interval](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/commit-interval.html): chunk-level transactions.
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html): metadata transactions and `@EnableBatchProcessing`.
- [Spring Batch 5.2 — Transaction Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/transaction-attributes.html): propagation, isolation, timeout.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `ExecutionContext`, restarts.
- [Spring Framework — Transaction Strategies](https://docs.spring.io/spring-framework/reference/data-access/transaction/strategies.html): resource-specific managers and JTA.
- [Spring Framework — @Transactional / Multiple Transaction Managers](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html): selecting managers by bean name/qualifier.
- [Spring Framework — JDBC Connection Management](https://docs.spring.io/spring-framework/reference/data-access/jdbc/connections.html): `JdbcTransactionManager`, resource binding.
- [Spring Framework — JPA Integration](https://docs.spring.io/spring-framework/reference/data-access/orm/jpa.html): `JpaTransactionManager`, JTA.
- [Spring Framework — JMS Transactions](https://docs.spring.io/spring-framework/reference/integration/jms/using.html): `JmsTransactionManager` and JMS XA.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): non-XA Rabbit local manager.
- [Spring Kafka — Transactions](https://docs.spring.io/spring-kafka/reference/kafka/transactions.html): `KafkaTransactionManager` and DB commit synchronization.

**Key takeaway:** In Spring Batch, **the transaction manager must match the actual resource that needs to commit/roll back**. A chunk's manager may differ from `JobRepository`'s manager, yet business data and checkpoints are not automatically atomic when two databases are separate. Use a JDBC manager for the exact `DataSource`, a JPA manager for the exact `EntityManagerFactory`, and a messaging manager for its broker resource; use JTA only when resources are genuinely XA-capable with a coordinator and recovery. Without a shared transaction, **idempotency, transactional outbox/inbox, immutable snapshots, checkpoints, and reconciliation** form the foundation for scaling multiple workers while restarting safely.
