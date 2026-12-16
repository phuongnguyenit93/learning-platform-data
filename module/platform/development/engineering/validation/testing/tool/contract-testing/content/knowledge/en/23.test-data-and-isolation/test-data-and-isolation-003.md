# Isolating Databases and State Between Interactions

In contract testing, a provider may have to satisfy dozens of interactions across multiple consumers. Each interaction typically assumes a specific business state: an order is confirmed, a product is in stock, an account is locked, or a payment is completed. If data from an earlier interaction lingers, a later interaction can receive the wrong result even when provider code has not changed. Tests may pass or fail depending on execution order, parallelism, or leftover data from a previous CI run.

**Isolating data and state between interactions** is essential for trustworthy contract verification results. In Java/Spring, this covers database rows, transaction boundaries, caches, in-memory singletons, clocks, message brokers, file/object storage, and dependent services. The goal is for each interaction to be verified in a deterministic state, independent of other interactions, and reproducible both locally and in CI.

This lesson belongs to the **Test Data and Isolation** chapter of the module on practical contract testing with Java/Spring, Pact, Pact Broker, and Spring Cloud Contract. The focus is on provider verification: preparing provider states, resetting and seeding databases, handling transactions when requests execute on an HTTP server thread, isolating data during parallel runs, cleaning up state after tests, and controlling side effects outside the database. Consumer tests are also covered where needed to distinguish consumer mock data from the real state the provider must prepare.

## 1. Why Does Each Interaction Need Independent State?

Suppose `orders-api` has three interactions:

| Interaction | Desired Provider State | Outcome to Verify |
|---|---|---|
| Fetch confirmed order | Order `ord-100` exists with status CONFIRMED | HTTP 200, returns order details |
| Fetch non-existent order | Order `ord-404` does not exist | HTTP 404 |
| Cancel pending order | Order `ord-200` exists with status PENDING | HTTP 200/204, status transitions to CANCELLED |

If the first interaction creates `ord-100` without cleaning up, subsequent runs may hit duplicate data. If the second interaction merely assumes `ord-404` never existed while the test database retains data from an earlier run, the result may be 200 instead of 404. If the order-cancellation interaction runs before reading the order, the order's state may already have changed and broken expectations.

A contract verifier may run interactions in varying orders, rerun a single interaction on retry, or execute them in parallel depending on configuration. Therefore, never assume that:

- Interaction A always runs before B.
- Every build starts with a completely fresh database.
- A failing test automatically rolls back all side effects.
- Each provider state is invoked only once.
- Interactions within one Pact file always share a safe state.

**Each interaction must prepare all the state it requires on its own.** This is the most important principle of provider state isolation.

## 2. Provider State Is the Starting Point for Isolation

In Pact, a consumer can describe a provider state using `given`. Example:

```text
given("order ord-100 is confirmed")
uponReceiving("a request for a confirmed order")
GET /orders/ord-100
willRespondWith(200, confirmed order body)
```

`given` is not an SQL statement and does not create data by itself. It is the name of the state that provider verification must prepare before sending the request to the provider. On the provider side, a matching state handler/fixture must establish that exact precondition.

A good provider state has three properties:

1. **Specific enough:** specifies exactly which data must exist and which business state must hold.
2. **Reproducible:** running it multiple times yields the same observable result.
3. **Independent:** does not depend on whether other interactions have run.

For example, the state name `order ord-100 is confirmed` is more meaningful than `valid data`. Good state names help readers understand preconditions and locate the right setup code when verification fails.

### 2.1. Do Not Use Provider States to Mask Business Bugs

A state handler should only create the precondition required by the contract. If the contract says an order is confirmed, the handler can create the order directly in the CONFIRMED state. It should not call the application's own production endpoints to execute the entire checkout flow just to move the order into that state, unless that behavior itself is what the test targets.

Provider verification checks how the provider API responds given a prepared state. If setup invokes complex business workflows, tests may fail due to unrelated components or accidentally bypass the logic under test.

### 2.2. State Must Be Understood at Provider Scope

The state name in the Pact is part of the contract interaction, while the setup implementation lives on the provider. The consumer does not need to know whether the provider uses PostgreSQL, JPA, MongoDB, or a particular repository to build that state. The provider state handler maps the state name to internal fixtures.

This preserves the boundary: the contract expresses an observable condition, and provider tests handle preparing the corresponding internal infrastructure.

## 3. A Database Isolation Strategy for Provider Verification

An easy-to-control approach is to **reset relevant data and then seed fresh fixtures before each interaction**.

Example simple schema:

```sql
CREATE TABLE orders (
    id VARCHAR(40) PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    customer_id VARCHAR(40) NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL
);
```

A provider state may need order `ord-100` in CONFIRMED status. During setup, the test deletes dependent data in the proper order and inserts a deterministic fixture:

```java
@Component
class OrderProviderStates {

    private final JdbcTemplate jdbc;

    OrderProviderStates(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void resetAndSeedConfirmedOrder() {
        jdbc.update("DELETE FROM order_items");
        jdbc.update("DELETE FROM orders");

        jdbc.update(
            """
            INSERT INTO orders
                (id, status, customer_id, total_amount)
            VALUES (?, ?, ?, ?)
            """,
            "ord-100",
            "CONFIRMED",
            "customer-10",
            new BigDecimal("12500.00")
        );
    }
}
```

This example uses JDBC to illustrate the sequence. In real projects, repositories, SQL fixtures, migration-based test databases, or factories can be used. Deletions must respect foreign keys and only touch an isolated test database.

### 3.1. Reset First, Seed Second

The sequence should be:

1. Delete or reset data within test scope.
2. Clear caches holding related data.
3. Create parent rows.
4. Create child rows and relationships.
5. Configure auxiliary state such as outbox or test clock if needed by the interaction.
6. Verify the fixture can be read through the application path the contract will invoke.

Do not seed first and then delete parent tables; cleanup may wipe out the fixture you just created. With multi-table schemas, cleanup order must respect foreign keys or use an appropriate transaction/constraint strategy.

### 3.2. Delete Only Test-Owned Data

Do not run full-database wipe statements against a shared database used by other tests. If a test database is shared across multiple jobs or developers, running `DELETE FROM orders` without a tenant/test namespace can delete another run's data.

Safer options:

- A dedicated database per test worker or CI job.
- A dedicated schema per test worker.
- A dedicated tenant/test-run identifier in fixtures.
- A dedicated database container per suite.
- Serialization when resources cannot be partitioned, combined with controlled state resets.

Choose a strategy based on concurrency needs and infrastructure cost.

## 4. Pact JVM Provider State Handlers in Java

With Pact JVM JUnit 5, provider tests can bind provider states to methods annotated with `@State`. Skeleton example:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("orders-api")
@PactBroker
class OrdersProviderPactTest {

    @Autowired
    OrderProviderStates states;

    @State("order ord-100 is confirmed")
    void confirmedOrder() {
        states.resetAndSeedConfirmedOrder();
    }

    @State("order ord-404 does not exist")
    void missingOrder() {
        states.resetOrders();
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a skeleton; imports, Broker configuration, test dependencies, and target setup must match your Pact JVM version. With `RANDOM_PORT`, the provider runs inside a real Spring Boot test context HTTP server. Provider state callbacks must complete before the interaction request is sent.

When using `HttpTestTarget`, configure the target to point to the actual server port. State handlers only prepare data; they do not replace the target or verify the endpoint.

### 4.1. Every State Handler Must Be Self-Contained

Incorrect example:

```java
@State("order ord-100 is confirmed")
void confirmedOrder() {
    // Only updates status, assuming the row was created by another test.
    jdbc.update(
        "UPDATE orders SET status = ? WHERE id = ?",
        "CONFIRMED", "ord-100"
    );
}
```

If the row does not exist yet, the update affects zero records. The test ends up depending on another interaction or leftover data from a previous run.

A better approach is to reset and create the full record:

```java
@State("order ord-100 is confirmed")
void confirmedOrder() {
    states.resetOrders();
    states.insertOrder(
        "ord-100",
        "CONFIRMED",
        "customer-10",
        new BigDecimal("12500.00")
    );
}
```

Not every state needs to wipe the entire database. If fixtures are partitioned by test-run ID or dedicated databases, you can reset only the relevant scope. What is mandatory is that **a state handler never relies on data it does not control**.

### 4.2. State Teardown When Needed

Some states create resources that need cleanup after the interaction, such as uploaded files, temporary objects, leases, or test tenants. Pact JVM supports setup/teardown state callbacks depending on the API/version. Separate teardown logic can be organized, keeping in mind:

- Teardown is not the sole safeguard for isolation.
- If a process is killed or a test crashes, teardown might not execute.
- Subsequent setup must still be able to reset required data.
- Teardown must delete only resources owned by that test.
- Never delete shared data based on a common ID that another test may be using.

**Independent setup is the primary safeguard; teardown is an additional cleanup layer.**

## 5. Why @Transactional on Tests Is Not Always Enough

A common pattern in Spring integration tests:

```java
@SpringBootTest
@Transactional
class OrdersProviderPactTest {
    // ...
}
```

Spring Test can open a transaction bound to the test thread and roll it back when the test finishes. However, when the provider verifier sends an HTTP call to a Spring Boot server running on **another thread**, the request handler typically opens its own transaction via the transaction manager. The test thread's transaction does not automatically encompass the server thread's transaction.

Possible outcomes:

1. The state handler inserts data inside the test transaction.
2. The transaction is not yet committed.
3. The HTTP request on the server thread uses a different connection/transaction.
4. The server cannot see the uncommitted data.
5. The interaction returns 404 even though fixture setup just succeeded.

Or the reverse: the server thread request commits its own data, and rolling back the test thread's transaction does not remove those changes. This can leave data behind between interactions.

### 5.1. When Is Transaction Rollback Useful?

Rollback works well when all database operations execute inside the same transaction context managed by the test—such as direct service/repository calls or MockMvc executions configured within the same transaction boundary. However, do not assume it applies to every provider target type.

For provider verification over `RANDOM_PORT` or an external process, use explicit database cleanup/reset or database/schema isolation. If you want to use transactions, prove that requests genuinely participate in the same transaction boundary; do not rely on annotations blindly.

### 5.2. Business Request Transactions Still Need Testing

Do not disable transactions in the application just to make contract tests easier. Contract tests should observe provider behavior close to production. If a business operation is designed to be transactional, requests should execute through real transactions in the test context. Test data isolation is a separate layer from application transaction semantics.

## 6. Using Testcontainers or Dedicated Databases

To match real PostgreSQL/MySQL engines, Testcontainers provides ephemeral databases for the test suite. Skeleton example:

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersProviderPactTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

This requires Testcontainers PostgreSQL/JUnit Jupiter dependencies and corresponding migration/schema configuration. Pin image versions/digests per project policy; do not rely on unexpectedly changing tags for release verification.

### 6.1. One Container per Suite or per Test?

| Strategy | Advantages | Risks / Trade-offs |
|---|---|---|
| One container for the suite, reset before each interaction | Faster startup, fewer resources | Must control cleanup and concurrency |
| Dedicated container per test class | Strong isolation between classes | Higher startup and resource overhead |
| Dedicated database/schema per worker | Enables parallel execution | More complex schema management and cleanup |
| Shared database with test-run namespace | Reuses infrastructure | Every query/cleanup must scope to namespace |

There is no single best strategy for every project. What matters is that interaction A's data cannot affect interaction B or other test workers.

### 6.2. Using the Same Database Engine as Production When Needed

H2 can be convenient for unit/integration tests, but it differs from PostgreSQL/MySQL in SQL dialects, constraints, isolation levels, JSON types, and locking. If the provider relies on those behaviors, Testcontainers with a production-like engine reduces discrepancies. However, a production-like database engine does not automatically guarantee data isolation; you still need reset/seed and concurrency management.

## 7. Isolating Between Interactions and Between Test Workers

There are two levels:

- **Isolation between interactions within the same verification run.**
- **Isolation between multiple concurrent verification runs/test workers.**

For example, two CI jobs sharing one database:

```text
Job A: Pact verification for checkout-service
  setup order ord-100 -> CONFIRMED

Job B: Pact verification for shipping-service
  setup order ord-100 -> SHIPPED

Shared database:
  both jobs write orders.id = ord-100
```

If both jobs use the same primary key, one job can overwrite or delete the other job's data. Even if each job cleans up before its test, a race condition still occurs.

### 7.1. Namespacing Fixtures by Run

One option is generating unique IDs per test run:

```text
runId = ci-482-worker-3
orderId = runId + "-ord-100"
tenantId = runId + "-tenant"
```

However, if the contract request path hard-codes `/orders/ord-100`, changing the ID arbitrarily may not work. In that case, you can:

- Create a dedicated database/schema per worker.
- Use tenant routing configurable by provider state.
- Serialize tests that share a resource.
- Run each provider verification in its own container stack.

Do not modify the Pact interaction to dodge a race condition if the ID is part of the contract; isolate the infrastructure on the provider side.

### 7.2. Avoiding Static Mutable State

Some tests use static variables to hold fixtures or state maps. When JUnit runs in parallel, state can be overwritten across interactions. Similarly, Spring singleton beans with mutable fields such as `currentOrder` or `lastRequest` can make tests order-dependent.

Business data should live in a partitioned database/test store or managed fixture instances. Never use static variables as the source of truth for provider state when tests can run in parallel.

### 7.3. Configuring Parallel Execution Intentionally

Enable parallel execution only when:

- Databases/schemas are isolated per worker or fixtures cannot collide.
- Caches/keys and message destinations are partitioned.
- Ports and test servers are managed separately.
- Shared external mocks can handle concurrent requests.
- Cleanup never deletes resources belonging to other workers.

If those conditions are not guaranteed, running sequentially is the better choice. Speeding up CI with parallelism is pointless if verification results cannot be trusted.

## 8. Isolating Caches and In-Memory State

Databases are not the only place state lives. A provider may use:

- Caffeine/Guava caches.
- Redis.
- Spring singleton services with mutable state.
- Session stores.
- In-memory maps.
- Idempotency key stores.
- Rate limiter or circuit breaker state.

One interaction populates cache entry `order:ord-100`. The next interaction seeds the database with new data, yet the cache still returns the stale data. The database was reset, but the response is still wrong.

### 8.1. Ways to Reset Caches

Depending on the application, you can:

1. Evict relevant cache keys during provider state setup.
2. Namespace cache keys by test run.
3. Instantiate separate cache instances in the test profile.
4. Disable caching in certain tests when caching is not the behavior being verified.
5. Test cache behavior separately when it directly affects contract responses.

Do not disable caching globally if the contract's goal is to verify API behavior with cache semantics or stale-data policies. Determine whether the cache is an internal dependency or part of observable behavior.

### 8.2. Redis and External Caches

If the provider uses real Redis in tests, use distinct key prefixes, separate database indexes/containers, or run-scoped namespaces. Never run `FLUSHALL` on a shared Redis instance. Cleanup must delete only keys owned by the test.

If Redis runs in a suite-dedicated container, you can reset the container/database between test groups. With parallel workers, each worker needs an independent namespace/database.

## 9. Isolating Message Brokers and Outbox State

Message provider contract testing typically verifies generated payloads/metadata, yet state can remain in outbox tables, Kafka topics, or RabbitMQ queues.

For instance, an earlier interaction emits `order.confirmed`, and a later interaction expects `order.cancelled`. If the test reads the first message from the queue without properly resetting or consuming, it can pick up the stale event.

### 9.1. Separating Message Content Tests from Transport Tests

Pact message verification can often check provider-generated message content without a real broker. However, if tests use broker integration:

- Topics/queues must be partitioned per test run.
- Consumer groups must be dedicated to avoid shared offsets.
- Offset/queue state must be established before the interaction.
- Outbox rows must be reset or tagged with a run ID.
- Message keys, headers, and schema versions must be verified at the proper layer.
- Cleanup must wait for consumers/producers to finish to avoid races.

Pact content verification does not by itself prove delivery, retries, ordering, or exactly-once semantics. Those behaviors require dedicated integration tests.

### 9.2. Outbox Pattern

If the application writes both the order and an outbox event in the same transaction, provider states must seed/reset both parts. Deleting only the order while leaving an old outbox row can cause a background publisher to emit unexpected events during the next test.

One strategy is disabling background schedulers during contract tests when scheduler behavior is not under test, or using dedicated test clocks/queues. If the contract verifies the event factory, call the factory directly; if it verifies outbox integration, test against a real outbox/broker with proper isolation.

## 10. Isolating Clocks, Random Values, and External Services

### 10.1. Clock

Providers produce responses with `createdAt` or messages with `occurredAt`. If tests use the real system clock, timestamps vary and can fail Pact equality checks or make boundary tests flaky.

In Spring, inject `Clock`:

```java
@Configuration
class TimeConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

In the test profile, provide a fixed or controllable Clock:

```java
@TestConfiguration
class FixedClockConfiguration {

    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T09:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

Ensure only one matching Clock bean is injected; actual configuration depends on the application context. With Pact matchers for dynamic timestamps, equality may not be needed, yet business tests for cutoffs/expiries should still use a fixed clock.

### 10.2. Random IDs

Random UUIDs should not be locked to equality if the consumer only needs a formatted string. Still, random IDs can make fixtures and cleanup harder to control. You can inject an ID generator or use deterministic fixtures in provider states. Do not alter production ID logic if ID generation itself is under test; replace the dependency deliberately via a test profile.

### 10.3. External Services

A provider may call payment gateways, email services, tax services, or inventory APIs. These external calls can:

- Create real side effects.
- Be slow or unavailable.
- Return changing data.
- Send external emails/webhooks.
- Incur charges or create transactions.

In contract tests, replace out-of-scope dependencies with controlled stubs/mock servers or dedicated sandboxes. Ensure every interaction resets expectations, request history, and mock server state. Never let interaction A register an expectation that interaction B accidentally matches.

## 11. Spring Transactions and Test Targets: Choosing the Right Isolation

There are several provider target types:

| Target | Characteristics | Isolation Notes |
|---|---|---|
| MockMvc | Requests go through Spring MVC test infrastructure | May run on the test thread depending on setup; verify actual transaction boundary |
| WebTestClient bound to application context | Invokes reactive/test context | Reactive transaction context differs from thread-local JDBC transactions |
| RANDOM_PORT HTTP server | Requests go through server threads and sockets | Test-thread transactions usually do not span request transactions |
| Explicit/custom target | Depends on how the project invokes the provider | Transaction and lifecycle boundaries must be explicitly defined |

Do not apply a single transaction rule to every target. For a real HTTP server, the most predictable pattern is usually **a dedicated database per test run + reset/seed before each interaction**. With MockMvc, rollback can work in certain setups, but still verify whether async operations, schedulers, event listeners, or executors escape the test thread's transaction.

### 11.1. Async Event Listeners

A request writes to the database and publishes a Spring application event. A listener running on another executor may commit data or update a cache after the interaction ends. Rolling back the request/test transaction does not automatically undo side effects on another thread.

In contract tests, you can:

- Await event processing completion using test synchronization.
- Use a synchronous executor in the test profile when appropriate.
- Reset state after background work has stopped.
- Disable schedulers unrelated to the behavior under test.
- Move asynchronous behavior checks to dedicated integration tests.

Do not use long fixed sleeps as synchronization. Use conditions/latches/awaits with clear timeouts to prevent races and slow CI.

## 12. Cleanup: Before Each Interaction Matters More Than End-of-Suite Only

Data cleanup occurs at two points:

- **Before each interaction:** guarantees the interaction starts from a clean state.
- **After the suite/run:** releases test resources, containers, schemas, queues, and temporary files.

End-of-suite cleanup alone does not prevent later interactions from seeing earlier interactions' data. Pre-interaction cleanup alone can still leave resources behind if a job is aborted mid-run. Both layers are needed.

Workflow:

```text
Start verification run
  -> create isolated test resources
  -> for each interaction:
       reset state owned by this worker
       prepare provider state
       execute interaction
       optionally teardown interaction-specific resources
  -> stop background tasks
  -> clean temporary resources
  -> destroy database/schema/container
End verification run
```

### 12.1. Idempotent Cleanup

Cleanup should be repeatable without corrupting state:

- Delete by run ID or test namespace.
- If a fixture does not exist, cleanup still succeeds.
- Never delete resources not owned by the worker.
- Clean child records before parents when foreign keys exist.
- Wait for background processes to release resources.
- Provide TTL/garbage collection for leftover resources if CI is killed.

Do not rely on a single final teardown callback. Job runners can time out or processes can be killed, preventing teardown from running.

### 12.2. Cleanup Must Not Hide Errors

If an interaction fails, do not let a cleanup exception completely overwrite the original mismatch error. Record both the primary failure and any cleanup failure; retain enough details for investigation without logging secrets/PII.

## 13. Fixture Data: Small, Deterministic, and Semantically Valid

Good fixtures do not need to copy the production database. They only need enough data to produce the response/message verified by the contract.

Example:

```java
record OrderFixture(
    String id,
    String status,
    String customerId,
    BigDecimal total
) {}

OrderFixture confirmedOrder() {
    return new OrderFixture(
        "ord-100",
        "CONFIRMED",
        "customer-10",
        new BigDecimal("12500.00")
    );
}
```

Rules:

- Use meaningful, stable IDs within test scope.
- Seed only fields required for the behavior under test.
- Maintain consistent relationships between parent/child rows.
- Avoid unnecessary timestamps/random data.
- Never use real PII or production data.
- Each provider state creates its full fixture independently.
- When multiple states are needed, name states specifically rather than building one giant fixture for every test.

### 13.1. Shared Builders/Factories

Fixture factories can be reused to reduce duplication, provided factories hold no mutable global state. For instance, builders should create fresh objects each time rather than mutating a shared static entity. Even when factories supply defaults, tests should explicitly override key fields to avoid implicit assumptions.

### 13.2. Avoid Oversized Fixtures

A production-like dataset with thousands of rows makes tests slow and hard to understand. Contract tests usually need only a few rows to verify boundaries. Save large datasets for performance/load/data-migration tests; keep contract provider states small, deterministic, and focused.

## 14. Isolating Databases Across Interactions from Multiple Pact Files

A provider may receive Pacts from multiple consumers:

- `checkout-service` reads order details.
- `shipping-service` reads delivery addresses.
- `billing-service` reads total amounts.

Interactions may touch the same `orders` table while requiring different states. Do not create one generic `some order exists` state for every interaction if each consumer depends on different conditions.

Example:

| Consumer Interaction | Provider State | Fixture |
|---|---|---|
| Checkout reads order | `order ord-100 is confirmed` | Order CONFIRMED, has total |
| Shipping reads address | `order ord-200 is ready for shipping` | Order READY_TO_SHIP, has address/items |
| Billing reads amount | `order ord-300 is invoiced` | Order INVOICED, accurate currency/amount |
| Search checks missing order | `order ord-404 does not exist` | Ensure no row exists |

Each state handler must reset/seed what it needs so there is no dependence on Pact file order. If consumers share colliding fixture IDs, use separate namespaces/schemas or ensure cleanup before every interaction.

## 15. Isolation During Parallel Verification

Parallel verification shortens CI runs, but it is only safe when resource isolation is designed upfront.

### 15.1. Resource Matrix

| Resource | Risk When Shared | Strategy |
|---|---|---|
| Database rows | Primary key collisions, cleanup deletes another worker's data | Separate DB/schema/run namespace |
| Redis/cache | Key collisions or accidental flushes | Prefix by run/worker |
| Kafka topic | Cross-polluted offsets/messages | Separate topic/group or dedicated broker container |
| RabbitMQ queue | Consumers competing for messages | Separate queue/vhost |
| Filesystem | Overwriting the same paths | Dedicated temp directories |
| Object storage | Colliding object keys | Dedicated bucket/prefix |
| Mock server | Interleaved request history/expectations | Dedicated server instances or safe resets |
| Clock/ID generator | Shared mutable state | Dependency injection per test context |
| Static singleton | Shared mutable fields | Avoid mutable globals or serialize |
| External sandbox | Colliding transactions/test accounts | Dedicated accounts/tenants or fake services |

### 15.2. One Worker, One Namespace

A practical pattern:

```text
CI run: build-482
  worker-1 -> schema pact_w1, cache prefix w1, topic w1
  worker-2 -> schema pact_w2, cache prefix w2, topic w2
  worker-3 -> schema pact_w3, cache prefix w3, topic w3
```

When each worker owns a distinct namespace, worker-1's reset does not affect worker-2. If the application does not support namespaces or separate schemas, run verification jobs sequentially or spin up dedicated container stacks.

### 15.3. Do Not Use Locks to Hide Unclear State Design

A global lock prevents two tests from running concurrently, but it does not solve interaction B depending on interaction A's data. Once the lock is removed or order changes, tests turn flaky again. Locks should only protect genuinely unpartitionable resources; every interaction must still perform independent setup.

## 16. Database Isolation Levels vs. Test Cleanup

Database isolation levels (READ COMMITTED, REPEATABLE READ, SERIALIZABLE) control transaction visibility and concurrency, but they do not replace resetting fixtures between interactions.

For example, two tests updating the same row can encounter lost updates or lock timeouts. Raising the isolation level does not make two tests independent; it can even slow down the suite and cause more deadlocks.

Distinguish between:

- **Transaction isolation:** how concurrent transactions see and modify data.
- **Test data isolation:** which test data belongs to which interaction/run.
- **Environment isolation:** whether tests use dedicated or shared databases/containers/services.
- **Contract isolation:** ensuring an interaction does not rely on other tests having run.

A suite with strict transaction isolation can still flake if every interaction shares `ord-100` and cleanups delete each other's data.

## 17. Isolation in Consumer Contract Tests

Consumer Pact tests typically use a mock server and do not need a real provider database. However, consumers can still hold internal state:

- Client response caches.
- Retry counters.
- Circuit breakers.
- Local databases.
- Sessions/contexts.
- Message listener state.

If a consumer test runs multiple Pact interactions, reset client state and test fixtures between tests. Do not let a response from an earlier Pact interaction satisfy assertions in a later interaction.

For example, a consumer test might use a singleton client bean. If the client caches `sku-42`, a later test changing expectations still reads the stale cached entry. Disable or reset caches in the test profile, or use distinct keys/instances depending on the behavior under verification.

Isolated consumer tests do not prove provider database isolation; that belongs to provider verification. Both sides need isolation within their respective scopes.

## 18. Spring Cloud Contract: Provider States and Test Data

Spring Cloud Contract generated provider tests also require deterministic data/fixtures. The plugin generates tests from the contract DSL, but **it does not automatically know how to seed your database**. Your project's base test class or setup methods bear that responsibility.

Example base class:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    protected JdbcTemplate jdbc;

    @BeforeEach
    void resetDatabase() {
        jdbc.update("DELETE FROM order_items");
        jdbc.update("DELETE FROM orders");
    }

    protected void insertConfirmedOrder() {
        jdbc.update(
            """
            INSERT INTO orders(id, status, total_amount)
            VALUES (?, ?, ?)
            """,
            "ord-100",
            "CONFIRMED",
            new BigDecimal("12500.00")
        );
    }
}
```

This is an illustrative base class; if generated tests require multiple provider states, add corresponding callbacks/setup methods to seed the exact data for each contract. A `@BeforeEach` that wipes the database without inserting required state can cause every endpoint to return 404; ensure fixtures are prepared at the right time before each interaction.

When using `RANDOM_PORT`, keep the same transaction thread-boundary caveats in mind as with Pact. SCC generated tests also invoke the provider via a test target; how the target is configured determines the transaction and cleanup strategy.

## 19. Message Providers and Out-of-Database State

With Pact asynchronous message verification, a provider state may need to prepare an order, an outbox row, and a message factory. Message content verification typically invokes producer callbacks/factories directly without sending through a real broker. If tests must verify transport, use a dedicated integration suite.

A state setup may:

1. Reset run-owned order and outbox records.
2. Seed the order in CONFIRMED status.
3. Invoke the message factory or provider callback.
4. Assert payload/metadata.
5. Clean up outbox/test resources.

If a background publisher is still running, it may emit messages while verification also calls the factory. Disable schedulers or use dedicated brokers/topics if the scheduler is not under test. Never allow a message from an earlier interaction to be consumed as the output of the current interaction.

## 20. Common Failures and How to Recognize Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Passes in isolation, fails in full suite | State leaks between interactions | Reset/seed independently before each interaction |
| Second CI run fails | Database/cache retains previous run data | Fresh DB/container or run-scoped cleanup |
| RANDOM_PORT request misses newly inserted fixture | Test-thread transaction not committed | Commit setup or reset/seed in separate transaction |
| Interaction returns previous test's data | Cache/static state not reset | Clear cache or partition keys |
| Parallel tests pass/fail intermittently | Shared DB IDs/queues/topics | Dedicated namespace/schema/container |
| Fixture deletion fails due to FK | Wrong cleanup order | Delete children before parents or use controlled cascades |
| Message provider returns stale event | Outbox/topic/offset has leftover data | Reset outbox, use dedicated topics/queues |
| Test hangs during cleanup | Background tasks still hold connections/resources | Synchronize and stop tasks before cleanup |
| Teardown skipped on job timeout | Cleanup relied solely on final callback | Idempotent setup, run namespaces, and TTLs |
| Provider state only UPDATEs without INSERT | Depends on pre-existing data | State handler creates full fixture |
| Pact state callback calls live API | Setup depends on many side effects | Seed via appropriate fixture/repository |
| H2 database passes, PostgreSQL fails | Differing engine semantics | Testcontainers with production-like engine |
| Spring transaction rolls back yet row remains | Server-thread transaction is independent | Explicit database cleanup/reset |
| Contract passes yet sensitive test data leaks | Fixtures copied production data | Synthetic data and secret/PII scanning policy |

### 20.1. Investigation Runbook

```text
Does the interaction PASS in isolation?
  |
  +-- No -> check contract/endpoint/provider state
  |
  +-- Yes -> Does the full suite FAIL?
               |
               +-- Yes -> check leftover data/state/cache
               |
               +-- No -> Do repeated CI runs FAIL?
                             |
                             +-- Yes -> check cross-run/container cleanup
                             |
                             +-- No -> Do parallel runs FAIL?
                                           |
                                           +-- Yes -> check namespaces/shared resources
                                           |
                                           +-- No -> examine other boundary conditions
```

When debugging, record the interaction description, provider state, test worker/run ID, and resource namespace. Do not log full customer data or credentials just to track down a race condition.

## 21. Designing a Reproducible Provider Verification Suite

A well-designed suite can follow this flow:

```text
Initialize isolated test environment
  -> run database migrations
  -> initialize test cache/broker/mocks
  -> for each Pact interaction:
       reset only resources owned by this worker
       apply provider state fixture
       wait for required async setup
       execute provider interaction
       capture verification result
       cleanup interaction-specific side effects
  -> stop schedulers/listeners
  -> clean worker namespace
  -> destroy container/schema
```

Principles:

- Every interaction has independent state setup.
- Test data is small, meaningful, and deterministic.
- Database resets never impact other workers.
- No dependence on interaction order.
- External side effects are faked or sandboxed.
- Background tasks are properly synchronized/stopped.
- Cleanup is repeatable and never deletes unowned resources.
- Test reports retain enough detail to trace mismatches.

If parallel execution is needed, prove isolation first before increasing concurrency. Do not treat a passing sequential run as proof of proper state setup; sequential suites can still hide order dependencies.

## 22. Exercise: Diagnosing State Leakage

### Scenario A — Missing-Order Interaction Returns 200

Interaction A creates `ord-404` because test setup uses a shared fixture. Interaction B requires a non-existent order, yet only checks that no order exists at the start of the suite without resetting before the interaction.

**Cause:** data from interaction A persists.  
**Fix:** the `order ord-404 does not exist` state must reset/delete the exact row and related cache before the request.

### Scenario B — Setup Insert Succeeds Yet RANDOM_PORT Returns 404

The test class has `@Transactional`. The state handler inserts the row without committing; the HTTP server thread uses a different transaction and cannot see the row.

**Cause:** differing transaction boundaries.  
**Fix:** use a setup transaction committed before the request, or database reset/seed independent of the test thread's transaction.

### Scenario C — Parallel Execution Corrupts State

Two workers both seed `ord-100`. Worker A truncates the table to set up a confirmed order while worker B is verifying a shipped order.

**Cause:** shared database and fixture key.  
**Fix:** dedicated database/schema/namespace, or serialize if partitioning is not possible. Generate distinct IDs only if the contract permits; do not alter the request contract merely to dodge a race.

### Scenario D — Database Was Reset Yet Response Is Stale

The provider caches order details by ID. The test seeds fresh database rows, yet the cache retains the old object.

**Cause:** isolated only the database while overlooking the cache.  
**Fix:** evict cache keys or namespace caches in provider state setup; test cache semantics separately if needed.

### Scenario E — Message Verification Receives Previous Run's Event

An old outbox row remains, and a scheduler publishes it just as the new interaction begins.

**Cause:** outbox/background publisher state is not isolated.  
**Fix:** reset the outbox by run, stop unrelated schedulers, or use dedicated brokers/topics.

### Scenario F — Suite Passes Locally, Fails in Repeated CI Runs

Developers use fresh local databases, whereas CI reuses service containers and database volumes across jobs.

**Cause:** differing test database lifecycles.  
**Fix:** create dedicated databases/schemas/containers per CI job, or clean up by run ID and verify cleanup completes.

## 23. Checklist for Isolating Data and State Between Interactions

- [ ] Each Pact/SCC interaction has a specific, understandable provider state.
- [ ] State handlers prepare full data independently without relying on earlier interactions.
- [ ] Test databases are separated from production.
- [ ] Fixtures use synthetic, deterministic, minimal required data.
- [ ] Reset/seed runs before every interaction needing distinct state.
- [ ] Cleanup respects foreign keys and deletes only test-owned resources.
- [ ] Transaction boundaries are properly understood per provider target.
- [ ] Do not rely blindly on `@Transactional` when requests run on another server thread.
- [ ] Testcontainers/database engines match the behavior under verification.
- [ ] Caches, Redis, and mutable singleton state are reset/partitioned.
- [ ] Outbox, Kafka/RabbitMQ topics, consumer groups, and offsets are isolated if used by tests.
- [ ] Clocks and random IDs are controlled when they affect assertions.
- [ ] External services are faked or sandboxed to avoid real side effects.
- [ ] Teardown is not the only safeguard; subsequent setup still resets independently.
- [ ] Parallel workers have dedicated DB/schema/key/topic/file namespaces or are intentionally serialized.
- [ ] Global locks are not used to mask state dependencies across interactions.
- [ ] Async listeners/schedulers are synchronized and cleaned up properly in lifecycle hooks.
- [ ] Consumer Pact tests also reset their own consumer caches/sessions/client state.
- [ ] SCC generated tests have appropriate base classes/state fixtures.
- [ ] The suite can run repeatedly, in reordered sequence, and on clean CI with deterministic results.
- [ ] Test reports record interaction, provider state, and run/worker ID for debugging.
- [ ] Cleanup failures never mask original mismatches.

## Conclusion

Isolating databases and state between interactions is the foundation of trustworthy provider contract verification. Each interaction must independently prepare its provider state; databases must be reset/seeded within owned boundaries; and caches, message brokers, clocks, background tasks, and external services must also be accounted for. In particular, test-thread transaction rollbacks do not implicitly cover HTTP requests running on another server thread, so explicit database cleanup or namespace isolation is usually more predictable for `RANDOM_PORT` provider targets.

With Java/Spring, Pact `@State`, SCC generated tests, and Spring test base classes provide hooks to prepare fixtures, yet the project itself must design the data lifecycle. When each interaction is independent, test workers never overwrite each other's resources, and cleanup reflects strict resource ownership, contract verification becomes reproducible, far less flaky, and a reliable source of evidence for provider compatibility.
