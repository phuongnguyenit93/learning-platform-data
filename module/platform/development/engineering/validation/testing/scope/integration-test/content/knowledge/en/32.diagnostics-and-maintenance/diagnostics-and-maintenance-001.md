# Classifying Failures by Context, Configuration, Data, Connectivity, and Behavior

An integration test boots Spring Boot, connects to a PostgreSQL Testcontainer, calls an HTTP endpoint, and waits for a Kafka consumer to update an order status. On the developer's machine the test passes; CI reports an error. The final stack trace contains only `AssertionFailedError: expected COMPLETED but was PENDING`. If you increase the timeout immediately, the test may still fail because migrations have not run. If you reset the database, the test may still fail because the Spring context is holding a datasource pointing to an old mapped port. If you retry the entire suite, the error may disappear while the root cause remains unknown.

**Classifying failures by context, configuration, data, connectivity, and behavior** is the core diagnostic skill of the **Diagnostics and Maintenance** chapter. In the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we verify real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI. When a test fails, the first task is to determine **which boundary failed to work and what kind of evidence distinguishes the hypotheses**, and only then fix it.

A test failure does not automatically mean production behavior is wrong. It can be an ApplicationContext initialization error, a wrong property/profile, a fixture/schema mismatch, an unready network/container, or the application genuinely violating a business contract. Conversely, a passing test does not by itself prove every dependency worked properly: the test might have accidentally called a stub, read stale data, failed to wait for an async effect, or checked only the response status.

**After this lesson, learners can:**

- Distinguish test assertion failure, test setup failure, infrastructure failure, timeout, flaky failure, and test harness defect.
- Classify symptoms into five primary categories: **context, configuration, data, connectivity, behavior**.
- Collect evidence in chronological order: test JVM, Spring context, container, database, HTTP client/server, broker, and consumer.
- Read stack traces, root cause chains, SQLState, HTTP status, broker errors, and container state at the right boundary.
- Use Spring TestContext, JUnit, Testcontainers, PostgreSQL, MockMvc/WebTestClient, and messaging test support to isolate the issue.
- Distinguish context load failure from bean wiring/property mismatch; DB schema/data error from network failure; broker publish from consumer processing.
- Verify transaction commit/rollback, async completion, retries, idempotency, and resource ownership.
- Write a failure report containing test ID, phase, correlation, environment, safe diagnostics, and reproduction command.
- Manage flaky tests, quarantine, retry policies, dependency upgrades, CI health, and runbooks.
- Perform controlled maintenance without masking defects by increasing timeouts, adding sleeps, or resetting all state.

## 1. Five Primary Failure Categories

| Category | Diagnostic Question | Common Symptoms |
|---|---|---|
| **Context** | Was the ApplicationContext/TestContext created properly and did it live long enough? | Bean creation failure, context cache, stale bean/container |
| **Configuration** | Did the test run with the right profile, properties, credentials, and endpoint? | Missing property, wrong URL, wrong active profile |
| **Data** | Are the schema, migrations, fixtures, and transaction state correct? | Missing table, constraint violation, stale rows, uncommitted fixture |
| **Connectivity** | Can the process connect to the dependency and protocol? | Connection refused, DNS/TLS timeout, broker unavailable |
| **Behavior** | Can the components connect, yet fail to fulfill the contract? | Wrong status, incorrect state transition, duplicate event |

These five categories are **classification starting points**, not mutually exclusive boxes. For example, the Spring context may load successfully while DataSource configuration is wrong, after which the test hits a connectivity failure. An HTTP request may receive `500` due to a behavior bug, while the root cause is a data constraint. Record the **primary failure category** and contributing factors rather than forcing a complex defect under a single label.

### 1.1. Extended Failure Taxonomy

| Additional Category | Example | What to Inspect |
|---|---|---|
| Lifecycle | Container stops before context | Compare context/container lifetimes |
| Concurrency/isolation | Fails only in parallel | Order, shared resources, lock/worker |
| Time/determinism | Flaky near deadline | Clock, scheduler, polling, seed |
| Resource capacity | Pool exhausted, OOM | CPU, memory, DB connections, thread pool |
| Test harness | Assertion runs too early/wrong fixture | Review test logic and observation boundary |

### 1.2. Distinguishing Symptom, Cause, and Contributing Factor

- **Symptom:** the test receives `Connection refused`.
- **Immediate cause:** no process is listening on the host/port being used.
- **Possible root causes:** container not started, container already stopped, stale mapped port, wrong service binding, or stale context cache.
- **Contributing factor:** parallel tests use different container lifecycles; logs do not record the JDBC endpoint alias.
- **Corrective action:** fix lifetime/property binding, add a diagnostic test for container readiness and context reuse.

Do not call "Docker failed" a root cause before knowing which address the test is connecting to and what state the container is in.

## 2. Triage Process: Moving from Failure Phase to Dependency Boundary

```mermaid
flowchart TD
    A["Test failed"] --> B{"Failure phase?"}
    B --> C["Context bootstrap"]
    B --> D["Before / fixture setup"]
    B --> E["Request / operation"]
    B --> F["Async wait / assertion"]
    C --> G["Inspect bean graph, profiles, properties"]
    D --> H["Inspect schema, migrations, fixture, transaction"]
    E --> I["Inspect HTTP, DB, broker and dependency boundary"]
    F --> J["Inspect completion signal, retries, clocks, consumers"]
    G --> K{"Evidence identifies cause?"}
    H --> K
    I --> K
    J --> K
    K -- Yes --> L["Fix root cause + focused regression"]
    K -- No --> M["Capture safe diagnostics / reproduce"]
    M --> K
```

Follow these steps in order:

1. Identify the **test method/class, phase, attempt, CI shard, and failure time**.
2. Read the first assertion and the entire root cause chain; do not look only at the last line.
3. Verify whether test setup completed: context, container, migrations, fixtures.
4. Inspect the nearest dependency boundary: endpoint/port, DB transaction, broker metadata, HTTP response.
5. Compare with a recent passing run: code revision, environment, seed, config, container image, test order.
6. Narrow down by running the test alone or a small scenario; preserve the conditions that may trigger the defect.
7. Fix the root cause, add a regression assertion/diagnostics, then re-run the target test and related suite.

### 2.1. Do Not Retry Before Recording Evidence

A retry may produce a new run with a different container port, fixture IDs, random seed, broker offset, or thread scheduling. If a failure appeared only once, a green second run does not prove the bug is gone. Before retrying, save at minimum:

- Git revision and test selector.
- Test ID, phase, attempt, shard/fork.
- Seed/case index if randomized fixtures are used.
- Active profiles and names of property sources (without secret values).
- Container image/tag, lifecycle state, and safe endpoint alias.
- DB migration/schema version and owned row counts.
- HTTP status/error code, broker topic/group aliases, event stage.
- CI resource limits and timing/timeout values.
- Sanitized logs/traces tagged with a correlation ID.

### 2.2. A Short but Useful Failure Report

```text
testId        = OrderFlowIT.publishesAfterCommit
phase         = ASYNC_ASSERTION
category      = BEHAVIOR / EVENT_NOT_OBSERVED
attempt       = 1
gitRevision   = 4b8f... (example)
profile       = integration-test
dbImage       = postgres:16-alpine
dbState       = READY
migration     = V042
httpStatus    = 201
outboxRows    = 1 (committed)
producerAck   = CONFIRMED
consumerState = NOT_OBSERVED
elapsedMs     = 15000
scenarioAlias = order-flow-17
```

This is an illustrative report. It helps distinguish that the service committed the outbox and the producer received an ack, yet the consumer was not observed. Do not conclude "Kafka failed to publish" solely from the consumer state.

## 3. Failure Phase: At Which Step Did the Test Fail?

| Phase | What the Test Is Doing | Category to Check First |
|---|---|---|
| Discovery | JUnit cannot find the test/engine | Build/test configuration |
| JVM bootstrap | Class loading, static initialization | Classpath, JDK, static initializer |
| Context bootstrap | Creating Spring beans | Context/configuration |
| Container startup | Starting Postgres/Kafka | Docker/runtime/connectivity |
| Schema setup | Running Flyway/Liquibase/DDL | Data/schema |
| Fixture setup | Inserting seed data, mock/stub | Data/transaction |
| Action | HTTP/service/message operation | Behavior/connectivity |
| Observation | Querying DB/receiving message | Transaction/async/connectivity |
| Assertion | Comparing actual vs expected | Behavior/oracle |
| Teardown | Stopping workers, deleting fixtures | Lifecycle/cleanup |
| Report/upload | Generating JUnit XML/artifacts | Test harness/CI permissions |

If the test fails in `@BeforeAll`, the business method never ran. If it fails in `@AfterEach`, the business assertion may have passed while the test is still reported as failed due to cleanup. The report should specify the **failure phase** to avoid debugging application code by mistake.

## 4. Diagnosing Spring TestContext and ApplicationContext Errors

If the error occurs before the test method, start from the **root cause of context bootstrap**:

- Which bean failed to create? Read the deepest cause in the `Caused by` chain.
- Is there a missing constructor dependency or a circular dependency?
- Which active profiles are enabled? Do `@ActiveProfiles` and runtime properties match the intent?
- Was a conditional bean disabled due to a missing property/class/other bean?
- Did a test using `@MockBean`/`@MockitoBean` or a test configuration change the context cache key?
- Is the context being reused after an old dependency/container has already stopped?
- Did a test listener/initializer run before the bean was created?

### 4.1. Example of a Context Load Failure

```text
Failed to load ApplicationContext
  ...
Caused by: BeanCreationException:
  Error creating bean with name 'orderService'
  ...
Caused by: UnsatisfiedDependencyException:
  No qualifying bean of type 'PaymentGateway'
```

**Initial classification:** context/wiring. This is not an HTTP connectivity failure because the test has not made any request yet. Check component scan, configuration classes, profiles, conditional annotations, and bean overrides. Do not rush to add a global mock if the goal is to verify real integration between the service and the payment adapter.

### 4.2. Using Targeted Context Diagnostics

```java
@SpringBootTest
@ActiveProfiles("integration-test")
class OrderFlowIT {

    @Autowired ApplicationContext context;

    @Test
    void expectedAdaptersAreLoaded() {
        assertThat(context.containsBean("orderService"))
            .isTrue();

        assertThat(context.getBeanNamesForType(
            PaymentGateway.class
        )).isNotEmpty();
    }
}
```

This is a useful wiring check if bean presence is part of the test configuration contract; it does not replace testing the real gateway. When you need to inspect condition evaluation, use the Spring Boot condition evaluation report/logging at an appropriate level and attach only the safe portion; avoid dumping the entire environment containing secrets.

### 4.3. Context Cache: Cache Hit or Stale Reference?

The Spring TestContext cache reuses a context when the configuration metadata matches. When test class B fails while A passes, compare:

- Context ID or safe context alias.
- Active profiles and configuration classes.
- Property source names/overrides (without logging secret values).
- Bean overrides/mocks and dynamic property registrations.
- Container lifecycle/mapped port captured by the bean.
- Context close events and executor/listener shutdown.

A context cache hit itself is not a bug. If a mutable bean holds test-specific data, fix ownership/cleanup; if a reused context points to a stopped container, fix lifecycle alignment.

### 4.4. When to Use `@DirtiesContext` in Diagnostics

Use it intentionally to verify a hypothesis: "the error disappears when a fresh context is created." If there is a difference, that is evidence that context-level state/lifecycle is involved, not yet the complete root cause. `@DirtiesContext` does not clear static fields, external DB rows, Redis keys, Kafka offsets, or system properties. Do not keep the annotation as a permanent workaround without knowing which bean is polluting the context.

## 5. Classifying Configuration Errors

Configuration determines **where the test connects, with what credentials, which adapter is enabled, and which contract applies**. Common errors:

| Symptom | Likely Cause | Evidence to Inspect |
|---|---|---|
| Placeholder unresolved | Missing property/profile | Property key/source name |
| Connected to wrong database | Wrong URL/active profile | Host alias, database name alias |
| Production bean replaced by fake | Conditional/profile/mock config | Bean type/source |
| Container port hardcoded | Using default port instead of mapped port | Mapped endpoint |
| TLS handshake fails | Truststore/cert/protocol config | TLS error category, cert alias |
| Auth 401/403 | Token audience/scope/issuer | Auth mode, claim presence, safe error |
| Migration runs in wrong schema | Schema/search_path config | Schema alias, migration target |
| Test fails only on CI | Different env vars/secret injection | Config source precedence |

### 5.1. Property Precedence and Profiles

An application can receive properties from defaults, profile-specific files, environment variables, system properties, command line, test annotations, and dynamic properties. Exact ordering depends on the framework/version/context; do not assume `application-test.yml` always overrides every other source.

Example test configuration:

```java
@SpringBootTest(properties = {
    "feature.order-events=true",
    "spring.jpa.hibernate.ddl-auto=validate"
})
@ActiveProfiles("integration-test")
class OrderFlowIT {
}
```

When a test needs a dynamic container endpoint, use `@DynamicPropertySource` or the corresponding integration mechanism to inject the runtime URL into the context. Do not hardcode `localhost:5432` when Testcontainers maps a different port.

### 5.2. Checking Property Sources Without Printing Secrets

You can log/attach **source names** and existing key names, without dumping the entire `Environment` or `System.getenv()`:

```java
@Test
void requiredIntegrationPropertiesArePresent() {
    assertThat(environment.containsProperty(
        "spring.datasource.url"
    )).isTrue();

    assertThat(environment.containsProperty(
        "spring.datasource.username"
    )).isTrue();

    assertThat(environment.containsProperty(
        "spring.datasource.password"
    )).isTrue();
}
```

Presence checks do not verify that the endpoint or credentials are valid. Use a connection health/readiness probe to verify further; do not print the password or the full JDBC URL if it contains userinfo/query secrets. If you need to compare configurations, compare secret values in memory and record a boolean.

### 5.3. Avoiding Test Profiles That Accidentally Bypass the Integration Path

`@Profile("!integration-test")`, conditional properties, and fake adapters can cause tests to run the wrong implementation. Verify bean types/qualifiers and the dependency graph during test bootstrap. If the test intends to verify real PostgreSQL/Kafka, confirm the datasource/broker actually points to the Testcontainer rather than an embedded DB or mock.

## 6. Diagnosing Data, Schema, and Migrations

A reachable database can still make a test fail due to schema or fixtures. Distinguish:

- **Schema mismatch:** missing table/column/index/constraint or different type.
- **Migration failure:** version checksum, ordering, lock, permissions.
- **Fixture failure:** wrong FK insert, duplicate business key, invalid domain state.
- **Transaction visibility:** uncommitted data or unexpected rollback.
- **Stale state:** leftover rows/cache/outbox from a previous test.
- **Query/oracle defect:** missing ORDER BY, wrong assertion scope, or miscalculated expected value.

### 6.1. Reading SQLState and Constraint Names

PostgreSQL SQLState codes help classify errors without dumping full SQL values:

| SQLState | Common Category | What to Check |
|---|---|---|
| `23502` | NOT NULL violation | Required field/fixture |
| `23503` | Foreign key violation | Insert order/parent fixture |
| `23505` | Unique violation | Duplicate key/isolation |
| `23514` | Check constraint violation | Domain bounds |
| `42P01` | Undefined table | Migration/schema/search_path |
| `42703` | Undefined column | Migration/version mismatch |
| `40001` | Serialization failure | Transaction retry/isolation |
| `40P01` | Deadlock detected | Lock order/concurrent transactions |
| `08001` / `08006` | Connection exception class | Connectivity/session |

SQLState is a code class; check the vendor error/constraint name and context to pinpoint the exact cause. Do not put SQL bind values into CI logs.

### 6.2. Migration Diagnostics

Check:

1. Database/container image and version.
2. Migration tool version/configuration.
3. Current schema/history table version.
4. Checksum mismatch or unapplied migration.
5. Search path/current schema and role permissions.
6. Locks held on the migration table/schema.
7. Whether the test accidentally enabled `ddl-auto=create`/`create-drop` and masked real migrations.

An integration test should use production-like schema setup (Flyway/Liquibase migrations) if the goal is to verify compatibility. `ddl-auto=update` can produce a schema different from production migrations; a passing test does not guarantee deployment will pass.

### 6.3. Fixtures and Transaction Visibility

```java
@Test
void workerCanReadCommittedFixture() throws Exception {
    UUID tenantId = createTenantAndCommit();
    UUID orderId = createOrderAndCommit(tenantId);

    Future<?> future = executor.submit(
        () -> orderService.process(orderId)
    );

    future.get(10, TimeUnit.SECONDS);

    assertThat(readCommittedStatus(orderId))
        .isEqualTo("PROCESSED");
}
```

The helpers in this example must commit in a separate transaction before submitting the worker. `@Transactional` on the JUnit thread does not propagate the transaction to an executor worker. If the fixture remains uncommitted, the worker may not see the row; if the test rolls back at the end of the method, committed worker writes still remain. Queries after worker completion must read from a new committed transaction/connection.

### 6.4. Checking Data Contamination by Owner

Do not query only `COUNT(*)` across the whole table. Use the test-owned `tenantId`/`scenarioId`/business key to check exact records. If there is a unique constraint duplicate, distinguish a deliberate idempotency test from a namespace collision across CI shards. Clean up by owner and FK order; do not truncate a shared DB.

### 6.5. Time-Dependent Data

Rows with `created_at DEFAULT now()` or DB-clock-based expiry are not controlled by Java `Clock.fixed`. Check app clock, DB clock, timezone, and transaction timestamp semantics separately. Do not assert exact timestamps if the contract requires only a range or ordering; if time is the subject under test, inject/control the exact clock boundary.

## 7. Connectivity: Identifying Which Process Cannot Connect Where

A `Connection refused` or timeout message does not tell you which dependency failed. Identify the **client process, destination alias, port/protocol, timestamp, and readiness state**.

### 7.1. Classifying Connection Errors

| Symptom | Usual Meaning | Next Check |
|---|---|---|
| Connection refused | Host reachable, no listener/port rejected | Service/container state, port binding |
| DNS resolution failure | Hostname does not resolve | Network alias, resolver |
| Connect timeout | TCP handshake did not complete within deadline | Route, firewall, overload |
| Read timeout | TCP connected but response is slow | Server processing, pool, dependency |
| TLS handshake failure | TCP established but TLS negotiation failed | Truststore, hostname, cert, protocol |
| Authentication failure | Reached service but credentials/policy invalid | User/role/scope |
| Connection reset | Peer/proxy closed connection | Server logs, idle timeout, restart |
| Pool timeout | Client could not acquire connection from pool | Leaked/long-held connections, pool capacity |

**Connect timeout** and **read timeout** are different; raising both timeouts together can mask a hung server or an exhausted pool. Record the exact timeout layer (DNS, TCP, TLS, pool acquisition, response) in the failure report.

### 7.2. Testcontainers Readiness and Mapped Ports

```java
@Testcontainers
@SpringBootTest
class DatabaseConnectivityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration_test");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }
}
```

Testcontainers typically maps the container port to a runtime host port; `getJdbcUrl()` is the proper source of truth for the address. Do not hardcode a host port. A container being "running" does not guarantee the database is **ready to accept connections**; use an appropriate wait strategy/health check and JDBC connection probe. Ensure the Spring context does not reuse a DataSource pointing to a stopped container.

### 7.3. Verifying Readiness at the Right Protocol Layer

- Docker container running: the process/container exists.
- TCP port open: a listener accepts connections.
- PostgreSQL ready: server accepts connections and completed startup.
- Application query ready: credentials, schema, and permissions suffice for the test.
- Broker ready: broker metadata/cluster state is ready.
- Consumer ready: group/member/subscription is stable and can receive records.

A health endpoint may confirm only that the process is alive; it does not prove schema migrations finished or consumers are subscribed.

### 7.4. Do Not Print Secrets When Diagnosing Connections

Keep host/service alias, port, database name alias, connection attempt count, and exception category. Do not log a JDBC URL with a password, SASL JAAS string, bearer token, private key, truststore password, or full environment variables. If you need to verify that a password is valid, attempt the connection and log a success/failure boolean.

## 8. Diagnosing HTTP and External Dependencies

When an HTTP integration test fails, distinguish client connection failure, server request rejection, upstream error, and wrong assertion:

| HTTP/Network Result | Interpretation | Evidence |
|---|---|---|
| DNS/TCP/TLS exception | Request never reached application handler | Client exception category, destination alias |
| `401 Unauthorized` | Authentication missing/invalid | Auth scheme/presence, safe error code |
| `403 Forbidden` | Identity recognized but lacks policy permission | Principal/tenant alias, authorization outcome |
| `404 Not Found` | Route or resource does not exist | Route template, operation key alias |
| `409 Conflict` | Business version/idempotency conflict | Stable error code, current state version |
| `422 Unprocessable Entity` | Validation/domain input rejected | Field path/error category |
| `429 Too Many Requests` | Rate limit/quota | Retry-After category, attempt |
| `5xx` | Server/upstream failure | Request ID, server error category |
| Read timeout | Request sent but response did not arrive in time | Connect vs response duration |
| Connection reset | Peer/proxy closed socket | Server restart/proxy logs |

Do not treat every `500` as a controller bug; the exception may come from the DB pool, migration/schema, downstream HTTP, or serializer. Trace from the request ID through server logs, DB transactions, and downstream calls.

### 8.1. MockMvc and RANDOM_PORT Answer Different Questions

- `MockMvc` runs through Spring MVC test infrastructure in the same process; useful for routing, filters, serialization, and controller/service integration without needing a real TCP socket.
- `webEnvironment=RANDOM_PORT` starts a real web server on a dynamic port; useful for testing the HTTP stack, server/client codecs, network binding, TLS/filter behavior, and request concurrency.
- `WebTestClient` can be used with WebFlux or bound to an application context/server; verify the actual mode before drawing network conclusions.

If MockMvc passes while RANDOM_PORT fails, suspect server startup, port binding, client networking, different TLS/filter behavior, or real thread/transaction boundaries. Do not automatically conclude controller code is wrong.

### 8.2. External HTTP Service: Stub or Real Provider?

A stub test verifies mapping, timeout, retry, error translation, and request contract according to predefined scenarios. It does not prove the real provider is healthy or that production responses have not changed. Use separate sandbox/smoke tests when needed; do not make the full CI suite depend on unstable public APIs.

### 8.3. DNS, Proxy, and TLS

When CI behaves differently from local, check:

- Hostname used from the **test runner/container network**; `localhost` inside an application container points only to that container itself.
- Docker network aliases/service names and network attachment.
- Proxy env/config, `NO_PROXY`, and certificate chain.
- Hostname verification/SAN, expiry, intermediate CA, truststore.
- TLS protocol/cipher compatibility between JDK and server.
- Clock skew if certificate validity/token expiry depends on time.

Do not disable TLS hostname verification or use a trust-all manager to "fix the test"; if the test uses a self-signed cert, configure a test-only trust anchor properly.

## 9. PostgreSQL: Diagnosing Pools, Transactions, and Locks

A successful connection does not prove the transaction path is right. Distinguish:

- Pool acquisition timeout: client waiting for a connection from Hikari.
- TCP/DB connect error: session not yet established.
- Authentication/permission error: session/login or query rejected.
- SQL execution error: query/schema/constraint.
- Lock wait/deadlock: multiple transactions contending for resources.
- Serialization failure: transaction isolation requires retry.
- Commit failure: error occurs at transaction completion, possibly after the last statement.
- Visibility issue: query in another transaction does not yet see committed state.

### 9.1. Hikari Diagnostics

Useful signals (when metrics are enabled):

| Metric | Signal |
|---|---|
| Active connections | Connections currently borrowed |
| Idle connections | Connections available |
| Pending threads | Threads waiting for a connection |
| Connection acquisition time | Time to acquire a connection |
| Usage duration | How long a connection is held |
| Timeout count | Pool failed to grant a connection within deadline |

If active always hits max and pending rises, check connection leaks, long transactions, test parallelism, and pool sizing. Increasing `maximumPoolSize` can shift the bottleneck to PostgreSQL max connections or mask an unclosed transaction.

### 9.2. Transaction Rollback and Commit

```java
@Transactional
public void createOrder(CreateOrderCommand command) {
    Order order = repository.save(map(command));
    outboxRepository.save(OrderCreated.from(order));
}
```

If a test checks only the repository inside the caller's own transaction, it may see uncommitted state. To prove commit, invoke the business call through the proxy/transaction boundary and then query using an independent transaction. If the test method itself is `@Transactional`, remember that a test-managed transaction may roll back at the end; assertions must reflect which transaction actually committed.

### 9.3. Lock and Deadlock Diagnostics

When a test hangs on an update:

- Check which query/transaction holds the lock and which transaction is waiting.
- Record table/constraint/operation alias; avoid logging bind values.
- Verify the test is not holding an open transaction while waiting on a worker that needs the same row/connection.
- Check whether lock order is consistent across service paths.
- Use a bounded timeout so the test exits and reports the lock category.
- Do not add a sleep before the query as a way to "let the lock clear on its own."

`SELECT ... FOR UPDATE` can be valid if transactions are short and lock order is stable. Integration tests should set up two explicitly coordinated operations to verify behavior, without relying on random scheduling.

### 9.4. SQLState Is a Clue, Not the Complete Diagnosis

A `23505` can be a duplicate bug, a fixture collision, or a non-idempotent retry; inspect the constraint name and test-owned business key. A `40001` can be an expected outcome under serializable isolation if the application retries according to contract. Separate **expected concurrency outcome** from unexpected failure before modifying code.

## 10. Kafka and Messaging: Separating Broker, Producer, Consumer, and Business Effect

An event flow has multiple boundaries:

```mermaid
flowchart LR
    APP["Application transaction"] --> OUT["Committed outbox"]
    OUT --> RELAY["Outbox relay"]
    RELAY --> PROD["Producer send"]
    PROD --> BROKER["Broker append/ack"]
    BROKER --> CONS["Consumer poll"]
    CONS --> HANDLER["Handler transaction"]
    HANDLER --> EFFECT["Committed business effect"]
```

Tests must identify which boundary they are verifying. `outboxRows=1` proves intent was committed; producer future success proves ack per configuration; consumer poll proves the record was received; processed ledger/business row proves the effect was committed.

### 10.1. Common Kafka Errors

| Symptom | Category | What to Check |
|---|---|---|
| Bootstrap server unreachable | Connectivity/config | Container readiness, advertised listeners |
| Metadata timeout | Broker/advertised address | Listener mapping and network |
| Serialization exception | Configuration/data/behavior | Serializer/schema compatibility |
| Authorization failure | Configuration/security | ACL, SASL, principal |
| Consumer receives nothing | Subscription/group/offset | Group ID, assignment, start offset |
| Duplicate event | Behavior/delivery semantics | Retry, idempotency, event ID |
| Unexpected partition | Key/partitioner | Key contract, partition count |
| Continuous rebalance | Lifecycle/timeout | Session/poll interval, worker health |
| Offset commit failed | Consumer lifecycle/transaction | Ack mode, group generation |
| DLQ growing | Consumer behavior/schema | Error category, retry policy |

### 10.2. Advertised Listeners and Docker Networks

In Testcontainers, the host-side test JVM and a container-side application may need **different broker addresses**. `localhost` from inside a container does not point to the host test JVM; the broker may advertise a listener that the client cannot resolve. Use a compatible Testcontainers Kafka module/version and wire endpoints according to where the client runs. Log endpoint alias/port (no credentials) and client location.

### 10.3. Consumer Groups and Offsets

A test may miss an event because the offset is already at the end, the consumer group is shared, `auto.offset.reset` is inappropriate, or the consumer has not joined the group yet. Create a new group ID only when the goal is an independent consumer test; if testing replay semantics, use an intentional group and record offset state. Do not reset a shared topic/group belonging to other tests.

### 10.4. Retries and Idempotency

Producer retries can cause duplicate delivery depending on delivery semantics/configuration. Consumers need idempotency/deduplication by event/business key. Tests should verify the **logical business effect** and durable inbox/processed ledger, not just the number of times the handler was invoked. Record attempt, event alias, and terminal state to distinguish a successful retry from a duplicate effect.

### 10.5. RabbitMQ and Other Brokers

RabbitMQ diagnostics add exchange/queue/binding, routing key, consumer ack/nack, redelivery flag, and DLQ. Do not lump every broker error into "Kafka-style timeout"; use protocol-specific evidence. Queues can be auto-delete/exclusive tied to connection lifecycle, so verify consumer connection and queue declaration in the proper order.

## 11. Diagnosing Behavior: Dependencies Work, Contract Is Wrong

Once context, configuration, data, and connectivity are verified, shift focus to business behavior:

- Do HTTP status/body/error mappings match the contract?
- Did the service use the right tenant, authorization, and idempotency key?
- Did the transaction commit the required records within the same atomic boundary?
- Does the outbox event have the right type/schema/version and get emitted after commit?
- Does the consumer process events per ordering/duplicate policy?
- Does retry repeat side effects or swallow errors?
- Does cache invalidation update the right tenant/version?
- Does the response return state before the async job completes according to contract?

### 11.1. Do Not Stop at HTTP Status

```java
mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated());
```

A 201 status is a necessary assertion, but it does not prove the DB row committed, the outbox was written, or the message was applied by the consumer. Add committed-state queries and event-specific completion markers matching the test scope.

### 11.2. Assertions Must Reflect the Contract and the Right Timing

- `202 Accepted` typically confirms the request was accepted for processing, not necessarily that the effect completed.
- `201 Created` typically requires verifying the created resource per contract; if persistence is synchronous, query the committed row.
- An HTTP timeout does not tell you whether the server failed to commit or committed and lost the response.
- A message poll does not prove the handler transaction committed.
- An outbox row does not prove the broker received the message.
- A DB count without `WHERE scenario_id` may include stale rows.

Write assertions for the defined state; do not infer more than the observed evidence supports.

### 11.3. Comparing Expected/Actual Without Losing Diagnostic Value

Failure messages should include test ID, operation alias, status, stable error code, tenant alias, row count, and expected/actual predicate. Avoid printing full DTOs, tokens, SQL bind values, or message bodies. When exact payload replay is needed, use synthetic fixture artifacts under access/retention policies.

## 12. Async Processing, Timeouts, and Eventual Consistency

A test waiting on a consumer or background worker may fail because:

- The worker has not started or has not subscribed yet.
- The message has not been appended/acknowledged by the broker.
- The consumer polled the record but the handler has not committed yet.
- The event was retried or sent to the DLQ.
- The test is observing the wrong tenant/event ID.
- The test deadline is shorter than the actual SLA.
- The async worker died without propagating the exception to the test.
- Test cleanup ran before the worker finished.

### 12.1. Identifying the Timeout Layer

| Timeout | What It Waits For | Symptom on Expiration |
|---|---|---|
| Test method timeout | Entire method | Test interrupted/timed out |
| Future timeout | Worker result | Task not terminal or blocked |
| Pool acquisition timeout | Connection from pool | Pending threads |
| TCP connect timeout | Socket connect | Network/listener issue |
| HTTP response timeout | Server response | Slow handler/upstream |
| Kafka delivery timeout | Producer delivery | Broker/metadata/ack |
| Consumer poll/processing timeout | Consumer progress | Group/handler/DB |
| Awaitility deadline | Business condition | Condition remained false until deadline |

Do not raise all timeouts at once. Find which layer expires first, measure elapsed times across stages, and inspect resource saturation. A 30-second test timeout may be caused by Hikari waiting 30 seconds, not Kafka.

### 12.2. Awaitility on a Business Condition

```java
await()
    .alias("order event applied")
    .pollInterval(Duration.ofMillis(100))
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        assertThat(readCommittedProcessedCount(
            scenarioId, expectedEventId
        )).isEqualTo(1);
    });
```

The query must filter by test-owned scenario/event IDs and read committed state. Awaitility polling does not replace terminal conditions; if a consumer can retry after count=1, a deduplication test must also wait for retry attempts to finish or use a processed ledger/worker completion marker.

### 12.3. Recording a Stage-by-Stage Timeline

```text
t+000 ms  request submitted
t+024 ms  HTTP 202 received
t+041 ms  outbox transaction committed
t+116 ms  relay picked event
t+173 ms  producer ack confirmed
t+240 ms  consumer poll observed
t+312 ms  handler transaction committed
```

The timeline above is illustrative. In real tests, record in-process monotonic elapsed time for durations; use wall-clock timestamps only to correlate logs across services, accounting for timezone/clock synchronization and correlation IDs. Do not infer causal order solely from timestamps subject to clock skew.

## 13. Flaky Tests: Distinguishing Instability from Reproducible Defects

A **flaky test** is a test that, given the same code and test intent, passes or fails inconsistently due to an uncontrolled or unobserved condition. Not every intermittent failure is harmless: it may reflect a real race or production defect.

### 13.1. Symptoms and Hypotheses

| Symptom | Hypothesis | How to Verify |
|---|---|---|
| Fails only in parallel runs | Shared state/cleanup race | Same-JVM A/B, resource ownership |
| Fails only on CI | Resource limits/config/network | Compare environment, pool metrics |
| Passes on second retry | Different timing/state/seed | Preserve exact first-attempt evidence |
| Fails near a fixed deadline | Timeout too tight or slow dependency | Stage timing and capacity |
| Fails after a specific test | Contamination/order dependency | Run A→B, B→A |
| Fails randomly with same seed | Thread scheduling/external state | Operation trace, worker state |
| Fails only after upgrade | Compatibility/regression | Dependency diff, minimal reproducer |
| Assertion order changes | SQL/collection ordering | Explicit ORDER BY/canonical set |

### 13.2. Distinguishing a Flaky Harness from a Real Concurrency Bug

If production can receive two concurrent requests, a failure that appears only when tests run in parallel may be a **real bug**. Do not label it flaky and quarantine it indefinitely. Create a reproduction with proper synchronization, verifying committed effects, idempotency, and tenant boundaries. If the test harness itself causes the race via a global fixture/reset, fix the harness.

### 13.3. Do Not Fix with Sleeps or Unlimited Retries

`Thread.sleep(1000)` only alters scheduling probabilities; it does not prove a completion condition. Unlimited test retries mask failures and prolong CI. If a retry policy exists for transient infrastructure, record every attempt, bound the retry count, preserve the first-attempt result, and never retry deterministic business assertions such as wrong totals or authorization.

### 13.4. Random Seeds and Replay

For randomized fixtures, record the master seed, case seed, case index, and generator revision. The same seed reproduces inputs only when the algorithm, call order, and configuration match; it does not reproduce thread interleaving, broker offsets, DB sequences, or provider responses. Save a minimized counterexample or synthetic request when long-term replay is needed.

## 14. Collecting Safe, Structured Diagnostics

A failure bundle can include:

```text
failure.json
  testId, phase, category, attempt
  gitRevision, JDK, build tool version
  active profile, safe config source names
  container image/tag, state, startup duration
  schema/migration version
  request/response status and safe error code
  DB committed counts for scenario
  broker topic/group aliases and stage
  elapsed timeline, timeout layer
  seed/case/reproduction selector
  sanitized exception category

logs/
  application-sanitized.log
  container-sanitized.log
  broker-sanitized.log
  junit-report.xml

NOT included:
  passwords, tokens, private keys, PII,
  raw SQL bind values, full message bodies,
  complete environment dumps
```

### 14.1. Structured Log Fields

Use fields with a stable schema such as `test_id`, `scenario_alias`, `phase`, `dependency`, `attempt`, `duration_ms`, `outcome`, `error_category`. Avoid putting raw URLs/queries, Authorization headers, request bodies, SQL parameters, or exception messages from untrusted input into logs.

### 14.2. Cross-Boundary Correlation IDs

A test-owned scenario ID can be propagated via HTTP headers, outbox metadata, and message headers to link logs. Validate format/length and never include PII or secrets in the ID. If the service generates its own trace ID, log a safe alias mapping. Ensure async tasks propagate context properly and clean it up upon completion.

### 14.3. Exception Chains and Suppressed Exceptions

Read all of the following:

- Outermost test framework exception.
- Cause chain (bean, SQL, socket, serializer).
- Suppressed exceptions from cleanup/close.
- Worker future cause (exception wrapped in ExecutionException/CompletionException).
- Teardown failure occurring after the assertion.

A test can fail on the initial assertion and then fail again during cleanup; reports should preserve both categories rather than letting the cleanup exception hide the original root failure.

### 14.4. Redaction Is Part of Diagnostics

Do not attach raw `Environment`, full JDBC URLs, JWTs, Kafka headers, or HTTP payloads just for debugging. Use allowlisted projections, presence flags, safe error codes, and owner aliases. If the sanitizer/collector fails, drop the sensitive artifact rather than falling back to raw output. A good failure report must **distinguish hypotheses without leaking data**.

## 15. Testcontainers: Diagnostics and Lifecycle

When a container-based integration test fails, verify:

1. Is the Docker daemon/engine available on the runner?
2. Was the container created/started, and what is its exit code/state?
3. Do startup logs indicate the service process is ready or crashed?
4. Is the wait strategy waiting for the right readiness condition?
5. Which host mapped port/advertised listener is the client using?
6. Is the Spring context holding the endpoint of an old container?
7. Is the container image tag/version pinned?
8. Are resource limits, disk, memory, and parallel containers sufficient?

### 15.1. Useful Container Logs with Proper Boundaries

```java
@Container
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");

@Test
void databaseIsReady() throws SQLException {
    try (Connection connection =
             DriverManager.getConnection(
                 postgres.getJdbcUrl(),
                 postgres.getUsername(),
                 postgres.getPassword()
             )) {

        assertThat(connection.isValid(2)).isTrue();
    }
}
```

This example checks direct container connectivity; in application integration tests, Spring DataSource wiring typically goes through `@DynamicPropertySource`/`@ServiceConnection`. Do not print credentials. PostgreSQL logs may contain SQL errors or statement values depending on configuration; attach them only under a safe policy.

### 15.2. Pin Image Versions to Avoid Unintended Tag Changes

`postgres:16-alpine` fixes the major/minor family without necessarily pinning an immutable digest. For high reproducibility, use a version/tag/digest managed by the organization; upgrade intentionally and verify compatibility. Avoid `latest` in CI because behavior can change without any application source diff.

### 15.3. Container Reuse and Test Contamination

Testcontainers reuse (when enabled/configured) can retain data across runs; static containers can be shared across a class/suite. Do not assume a fresh DB merely because `@Container` is present. Create separate schemas/databases/tenants or reset by owner. Ensure the test context does not outlive the backend it references.

### 15.4. When Testcontainers Are Not Needed

- Unit tests for pure mapping/business logic: no real database needed.
- Repository SQL/constraint/transaction behavior: Testcontainers are appropriate.
- HTTP adapter mapping: a stub server may suffice.
- Kafka serialization/partition/retry semantics: a test broker is appropriate.
- Real provider uptime/credentials: dedicated smoke tests in a controlled environment.
- Full application workflow: use full stack only when that integration boundary provides clear value.

Choose real dependencies for the specific question being verified; do not turn every test into full-stack, as cost, flakiness, and diagnostic complexity will grow.


## 16. Maintaining an Integration Test Suite as a System

A suite can be green today and degrade over time: runtimes climb, tests become flaky, container images grow stale, fixtures become order-dependent, mocks drift from contracts, and failure reports lack detail. Maintenance requires **cadence, ownership, metrics, and action** rather than waiting for CI to turn red across the board.

### 16.1. Health Metrics to Track

| Metric | Meaning | How to Use |
|---|---|---|
| Pass rate per test and suite | Pass/fail frequency | Spot intermittent tests |
| First-attempt failure rate | Failures before retry | Prevent retries from masking instability |
| Flake rate | Fail then pass under same revision/conditions | Prioritize triage |
| Median/p95 duration | Typical/tail runtime | Detect slow suites |
| Setup vs action vs assertion time | Time by phase | Locate bottlenecks |
| Context cache hit/miss | Spring bootstrap cost | Spot context churn |
| Container startup duration | Test infrastructure | Pin images/readiness/resources |
| DB pool pending/timeouts | Saturation/leak | Pool/transaction diagnostics |
| Quarantined tests count/age | Technical debt | Owner and deadline |
| Failure category distribution | Context/config/data/connectivity/behavior | Guide remediation investment |
| Test retries per build | Instability level | Track trends |
| Cleanup failures/resource leaks | Lifecycle quality | Prevent contamination |
| Dependency upgrade lead time | Update lag | Schedule maintenance |
| Artifact size/retention | Cost and privacy | Bound evidence size |

Do not optimize purely for pass rate. A disabled test or 5x retry can make the final pass rate look good while hiding regressions. Track **first-attempt results**, retry counts, and quarantine age.

### 16.2. Do Not Apply One Flake Threshold to Every Test Type

A property-based stress test with probabilistic coverage differs from a deterministic smoke test; thresholds and interpretation must match intent. A deterministic regression test failing once must be treated as a serious signal. A load/stress test may need repeated statistics, but should not be mixed with the correctness suite.

## 17. Failure Ownership and Triage Workflow

Every test or test group needs an accountable owner when a failure occurs:

- Owner of application behavior (service/API).
- Owner of test fixtures/harness.
- Owner of infrastructure/dependencies.
- Owner of CI workflow/artifacts.
- Owner of schema/migrations and contract versions.

### 17.1. A Triage Workflow with Clear States

```mermaid
stateDiagram-v2
    [*] --> NewFailure
    NewFailure --> Classified
    Classified --> Reproducible
    Classified --> FlakySuspected
    Classified --> InfrastructureIncident
    Reproducible --> RootCauseFound
    FlakySuspected --> Reproduced
    FlakySuspected --> Quarantined
    Reproduced --> RootCauseFound
    InfrastructureIncident --> Mitigated
    RootCauseFound --> Fixed
    Mitigated --> Fixed
    Fixed --> RegressionAdded
    RegressionAdded --> Monitored
    Monitored --> [*]
```

Quarantine is not an end state. A quarantined test needs an owner, issue/reference, reason, review deadline, risk note, and exit criteria to return to CI. Never leave tests quarantined indefinitely or delete tests without documenting the coverage gap.

### 17.2. Quarantine Only with Specific Justification

A release-blocking test may be temporarily quarantined while the root cause is being fixed, provided you:

- Keep the failure report and reproduction steps.
- Document the behavior/risk the test protects.
- Assign an owner and due date.
- Run the test in a separate job if possible so it remains observed.
- Do not quarantine unrelated tests just because the suite is slow.
- Remove quarantine after the regression fix and verify stability in the relevant environment.

Do not retry a test that failed on a deterministic assertion and treat a later pass as green evidence.

## 18. Maintaining Dependencies, Container Images, and Test Harness

Integration tests depend on many versions: JDK, Gradle/Maven, Spring Boot/TestContext, JUnit, Testcontainers, PostgreSQL/Kafka images, JDBC driver, broker client, migrations, Awaitility, and test stubs.

### 18.1. Upgrade with a Compatibility Matrix

| Component | What to Verify |
|---|---|
| JDK | Runtime/bytecode, TLS defaults, classloading |
| JUnit Jupiter/platform | Extension lifecycle, parallel behavior, engine discovery |
| Spring Boot/Framework | TestContext cache, bean overrides, transaction behavior |
| Testcontainers | Docker API, module/image support, wait strategy |
| PostgreSQL image/driver | SQL semantics, authentication, defaults, JDBC |
| Kafka client/broker | Protocol, advertised listeners, group/rebalance |
| Flyway/Liquibase | Migration discovery, checksum, locking |
| Gradle/Maven | Test forks, system properties, report formats |
| JSON/HTTP libraries | Serialization, exception diagnostics, client timeouts |

Change one dependency at a time when possible; record versions and run targeted tests before the broader suite. When multiple components must be upgraded together, split into steps with separate commits/reviews to pinpoint any regression source.

### 18.2. Pin Images and Versions Deliberately

Use managed container tags and avoid `latest`. When updating an image, check startup/readiness, migrations, SQLState, timezone/locale, default auth, and resource requirements. If using digest pinning, the digest refresh process must have an owner and cadence; pinning does not mean skipping maintenance.

### 18.3. Contract Tests and Real Integration Tests Complement Each Other

Mock/stub tests are fast for checking consumer/provider contracts, but can drift from real behavior. Integration tests with PostgreSQL/Kafka verify concrete engine/protocol semantics, at a higher runtime cost. Maintain both: contract tests catch mismatches early, while real dependency tests verify semantics that mocks cannot simulate.

### 18.4. Test Fixtures Are Also Code That Needs Versioning

- Schema migrations and test data builders must evolve alongside the domain model.
- Factories must not silently generate invalid records for happy-path tests.
- Golden fixtures require review when serializers/schemas change.
- Seeded generators must record revision and replay cases.
- Synthetic datasets must not contain production data.
- Cleanup/reset helpers must be verified when adding tables/outbox/side effects.

## 19. Refactoring the Suite Without Losing Coverage

When the suite becomes too slow, do not mass-delete integration tests. Start from duration breakdown and failure value:

1. Remove duplicate setups/test cases only with evidence that the same contract is verified elsewhere.
2. Share a cached Spring context when configuration and lifecycle are genuinely identical.
3. Separate fast unit/adapter tests from full end-to-end scenarios.
4. Share Testcontainers per class/suite when data namespaces and lifecycles are safe.
5. Trim unnecessary fixture size while preserving boundary cases.
6. Parallelize independent tests once ownership/cleanup are sound.
7. Keep selected end-to-end tests for high-risk transaction/outbox/consumer paths.
8. Re-measure p50/p95 and first-attempt failures after refactoring.

### 19.1. Choosing the Right Layer for Each Failure

If the bug is in a SQL constraint, a repository integration test gives a faster signal than a full HTTP+Kafka test. If the bug is in HTTP auth/filter mapping, MockMvc or RANDOM_PORT is more appropriate. If the bug is in outbox-to-consumer delivery, you need a real broker and committed DB effects. Place the test at the **lowest layer that still verifies the relevant contract**; keep E2E where proving the full chain matters.

### 19.2. Do Not Cram Too Many Assertions into One Vague Test

A workflow test can verify multiple stages, but on failure it must show which stage failed. Use assertion messages/step labels and per-boundary evidence; avoid one huge assertion comparing a giant object or a 500-line test with no phase diagnostics. Conversely, do not split one business transaction into independent tests that rely on each other's state.

## 20. CI Pipeline and Test Reporting

A CI job should separate phases so failures can be classified:

```text
1. Checkout / dependency resolution
2. Compile / test discovery
3. Start external test dependencies
4. Spring context bootstrap
5. Database migrations / fixture setup
6. Unit + integration test execution
7. Async completion / committed state assertions
8. Teardown / resource cleanup
9. JUnit XML and sanitized diagnostics
10. Artifact upload with explicit paths and retention
```

### 20.1. JUnit XML Is Not Just for Red Counts

Reports should retain test name, class, duration, failure type, and safe stack trace. If assertion messages include raw DTOs or credentials, JUnit XML can also leak sensitive data. Treat report files as an output channel to inspect, not just the console.

### 20.2. Separating Test Results from Infrastructure Results

A pipeline can distinguish:

- **FAILED:** assertion/behavior contract failed.
- **ERROR:** test setup/teardown/exception outside the assertion path.
- **SKIPPED/QUARANTINED:** not executed in the main job by policy.
- **INFRASTRUCTURE FAILURE:** Docker daemon, runner network, dependency unavailable.
- **CANCELLED/TIMEOUT:** deadline/hard cancellation, requiring layer identification.

Exact mapping depends on the CI platform; what matters is not turning every failure into "flaky test" and not retrying an application regression as an infrastructure blip.

### 20.3. Explicit and Safe Artifact Paths

Upload only sanitized directories with bounded size, retention, and ACLs. Do not zip the entire workspace, raw database dumps, environment files, HAR/PCAPs, or unfiltered Testcontainers logs. If artifact creation fails, preserve the test failure and safe diagnostic metadata; never fall back to raw logs.

## 21. Runbook: From First Failure to Regression Fix

A runbook usable for any integration test failure:

### 21.1. Step 1 — Record Failure Identity

```text
test selector:
git revision:
build/job ID:
shard/fork:
attempt:
failure phase:
first exception:
root cause:
seed/case (if applicable):
```

### 21.2. Step 2 — Choose the Primary Category

```text
[ ] CONTEXT
[ ] CONFIGURATION
[ ] DATA / SCHEMA / TRANSACTION
[ ] CONNECTIVITY / INFRASTRUCTURE
[ ] BEHAVIOR / CONTRACT
[ ] LIFECYCLE / CONCURRENCY
[ ] TEST HARNESS / ASSERTION
```

You can mark contributing categories, but choose one primary category so ownership and dashboards remain unambiguous.

### 21.3. Step 3 — Capture Evidence Before Retrying

- Spring context ID/profile/config source names.
- Container state/image/readiness/mapped endpoint alias.
- DB migration version, SQLState/constraint alias, committed row counts.
- HTTP status/error code, connect/response durations.
- Broker topic/group alias, producer/consumer stage and attempts.
- Worker/pool/resource metrics, phase timing.
- Sanitized logs/traces and test-owned scenario alias.

### 21.4. Step 4 — Narrow Down Reproduction

Run the test selector alone, then the related test group; keep code revision, seed/case, profile, container images, and fixtures unchanged. If contamination is suspected, run A→B/B→A and in parallel. If network is suspected, probe directly from the process/container where the client runs. If transactions are suspected, read committed state from an independent connection.

### 21.5. Step 5 — Fix and Verify

- Fix the root cause.
- Add a focused regression test.
- Run the target test and dependency boundary tests.
- Run the related suite and parallel mode if the issue involved isolation.
- Verify cleanup/resources after both success and failure.
- Monitor first-attempt stability across CI runs.
- Close/unquarantine the issue with owner and evidence.

## 22. Complete Diagnostic Example: HTTP 201 Yet Consumer Does Not Update

**Symptom:** `OrderFlowIT` sends a request, receives `201`, but after waiting 10 seconds still sees the order in `PENDING` state.

### 22.1. Do Not Start by Increasing the Awaitility Timeout

Initial classification is behavior/async observation. Separate the stages:

```text
HTTP request accepted?
Order transaction committed?
Outbox row committed?
Relay selected row?
Producer received broker ack?
Consumer group subscribed/polled?
Handler completed?
Handler DB transaction committed?
```

### 22.2. An Illustrative Evidence Table

| Stage | Observation | Preliminary Conclusion |
|---|---|---|
| HTTP | 201 | API accepted request and returned success |
| DB order | 1 committed row | Order transaction committed |
| DB outbox | 1 pending row | Event intent committed |
| Relay | No attempt | Relay is not processing the row |
| Broker | No producer ack | No evidence broker received it |
| Consumer | No record | Has not reached consumer |
| Business state | PENDING | Consistent if event is unprocessed |

The root cause could be the relay scheduler disabled in the test profile, a wrong query filter, an unstarted relay thread, or a held lease. Increasing the timeout while the relay is not running only makes the test slower.

### 22.3. Another Case: Broker Received, Consumer Has Not Applied

```text
HTTP = 201
Order row = COMMITTED
Outbox = PUBLISHED
Producer ack = CONFIRMED
Consumer poll = OBSERVED
Handler = RETRYING
Processed ledger = absent
Business state = PENDING
```

At this point broker connectivity is no longer the primary hypothesis. Check handler exceptions, schema compatibility, DB transactions/permissions, retry policy, and DLQ. The test should attach the error category and attempt count without dumping raw events.

### 22.4. Choosing the Terminal Assertion

If the contract requires eventual processing within 5 seconds, the test must wait for the processed ledger/business state by event ID with a 5-second deadline, and on timeout attach the stage timeline. If the contract requires only outbox intent after the HTTP response, do not assert the consumer effect in the same test. Assertion scope must match the contract.

## 23. Example: Distinguishing Context/Config/Data/Connectivity in a DB Failure

All of these can surface as "cannot query orders":

| Evidence | Classification | Remediation Path |
|---|---|---|
| ApplicationContext fails to load due to missing DataSource bean | Context | Wiring/conditional bean |
| DataSource URL property absent | Configuration | Profile/property source |
| `Connection refused` to mapped port | Connectivity/lifecycle | Container/port/readiness |
| Login role lacks SELECT | Configuration/authorization | DB role grants |
| `relation "orders" does not exist` | Data/schema | Migration/schema/search_path |
| `duplicate key violates unique constraint` | Data/behavior | Fixture/idempotency |
| Query sees no uncommitted worker row | Transaction/data visibility | Commit boundary |
| Query waits then times out | Lock/pool/connectivity | DB lock/pool evidence |

The same final symptom ("query failed") has many root causes. Error categories must be based on **exception + boundary evidence**, not merely the test name.

## 24. Building a Bounded Diagnostic Probe

A diagnostic probe is a quick check of a dependency at the right boundary. It should be **small, bounded by timeout, produce no business side effects, and return a clear category**. Example PostgreSQL probe:

```java
record DependencyProbe(
    String dependency,
    String outcome,
    long elapsedMillis
) {}

DependencyProbe probeDatabase(
        DataSource dataSource) {

    long start = System.nanoTime();

    try (Connection connection =
             dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement("SELECT 1");
         ResultSet result = statement.executeQuery()) {

        boolean valid = result.next()
            && result.getInt(1) == 1;

        return new DependencyProbe(
            "postgresql",
            valid ? "READY" : "UNEXPECTED_RESULT",
            TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start
            )
        );
    } catch (SQLException e) {
        return new DependencyProbe(
            "postgresql",
            classifySqlException(e),
            TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start
            )
        );
    }
}
```

`classifySqlException` is a helper to implement based on SQLState/category without serializing raw exception messages. Connection acquisition and query execution must be bounded by pool/driver/network timeouts; the method above illustrates a probe and does not itself set portable timeouts for every driver.

### 24.1. A Probe Does Not Prove Business Readiness

`SELECT 1` proves basic connection/query execution works; it does not prove migrations are complete, the role has permissions on target tables, transactions commit, or application repositories work. Probes can add test-only schema version/permission queries, while clearly stating what each probe verifies.

### 24.2. Health Checks Should Not Create Real Data

Do not use a probe that submits a payment, publishes a production-like event, or creates an order just to check whether a dependency is alive. If you need end-to-end readiness verification, use a test-owned tenant/resources with controlled cleanup; that is typically a separate smoke test, not a continuously running health probe.

## 25. Failure Category and Evidence Map

This table links each failure category to its priority evidence:

| Category | Minimum Evidence | Appropriate Regression |
|---|---|---|
| Context | Root cause bean, context alias, active profile | Context bootstrap/wiring test |
| Configuration | Property source names, safe endpoint alias, bean type | Config binding/condition test |
| Data/schema | Migration version, SQLState, constraint alias | Repository/schema integration |
| Connectivity | Destination alias, protocol stage, timeout layer | Dependency readiness/adapter test |
| Behavior | Expected/actual predicate, committed state, error code | Business integration regression |
| Lifecycle | Container/context/worker start-stop sequence | Lifecycle test |
| Concurrency | Scenario IDs, operation trace, lock/worker outcomes | Controlled concurrent scenario |
| Test harness | Test phase, assertion setup, fixture ownership | Harness unit test |
| Resource capacity | Pool/thread/container metrics and duration | Capacity-focused test/CI tuning |
| Time/determinism | Clock/zone/seed, polling timeline | Fixed-clock/replay test |

Do not collect every diagnostic for every failure. Pick the **category first**, then attach the fields needed to distinguish hypotheses. This keeps reports concise and avoids sensitive logging.

## 26. Scheduled Runbook Maintenance and Dependency Readiness

A maintenance cadence can be structured as:

| Cadence | Tasks | Output |
|---|---|---|
| Every PR | Run focused integration tests and safe diagnostics | JUnit report |
| Daily/nightly | Rotating seeds, parallel/order campaigns, quarantined tests | Flake trend |
| Weekly | Review first-attempt failures, p95 duration, cleanup errors | Triage actions |
| Monthly | Review JDK/framework/Testcontainers/container image updates | Upgrade plan |
| Per schema change | Migration + rollback/compatibility test | Schema evidence |
| Pre-release | Critical E2E, provider sandbox smoke, runbook check | Release readiness |
| Post-incident | Root cause, regression, evidence gaps, owner | Post-incident actions |

This cadence is an example; tailor it to deploy frequency, domain risk, and CI duration. What matters is that test failures do not become ignored noise.

### 26.1. Owners and Service-Level Expectations for the Test Suite

Every suite should have an owner, target runtime, reliability target, escalation route, and quarantine policy. If integration tests serve as a release gate, a flaky test can erode trust in the entire gate; reliability must be treated as part of product quality.

### 26.2. Do Not Let Retries Hide First-Attempt Failures

If policy allows retrying transient infrastructure failures, the report must still record the first attempt. Dashboards should display first-attempt pass rate and retry recovery rate separately. Never treat "passed after 3 attempts" as green equivalent to passing on the first attempt.

## 27. Walkthrough: Triaging a CI Failure End to End

**Context:** `OrderFlowIT.publishesOrderEvent` passes locally and fails in CI with `ConditionTimeoutException`. The HTTP response is `201`, the database contains the order row, yet the test sees no consumer effect before the deadline.

### 27.1. Collect Failure Identity

```text
testId          = OrderFlowIT.publishesOrderEvent
phase           = async-observation
attempt         = 1
profile         = integration-test
dbContainer     = postgres:16-alpine
brokerContainer = kafka-test-image-pinned
httpStatus      = 201
orderRows       = 1 committed
outboxRows      = 1 committed
consumerApplied = 0 observed
deadlineMs      = 10000
```

This is illustrative fixture data. Do not attach raw requests/tokens/messages.

### 27.2. Classify Hypotheses

| Hypothesis | Required Evidence | Example Finding |
|---|---|---|
| Context relay bean missing | Bean presence/context report | Bean exists |
| Profile disables relay | Effective condition/property | `relay.enabled=false` |
| Outbox uncommitted | Committed DB query | 1 committed row |
| Broker unreachable | Producer metadata/send error | Not attempted because relay disabled |
| Consumer group did not join | Group membership/assignment | Not reached at current step |
| Handler failed | Consumer error/DLQ | No event received |

**Example root cause:** the `integration-test` profile disabled the outbox relay, while the test expected event publication. This is a configuration/behavior contract mismatch, not a Kafka connectivity failure.

### 27.3. Fix and Verify

1. Decide whether the test targets outbox intent or the full publish-to-consumer flow.
2. If full flow, enable a test-owned relay in the profile or trigger the relay fixture explicitly.
3. If testing only transaction/outbox, adjust the test expectation so it does not wait on the consumer.
4. Add a config assertion/probe verifying relay mode matches test intent.
5. Re-run the target test, suite sharing the Spring context, and parallel execution.
6. Record the new stage timeline; do not raise the timeout to mask a disabled relay.

### 27.4. Different Root Causes with the Same Symptom

If the relay is enabled but producer ack fails because the advertised listener points to a container-only hostname, the category shifts to connectivity/configuration. If producer ack is confirmed yet the consumer fails to join the group, check group/offset/lifecycle. If the consumer polls and the handler rolls back due to a missing FK, the category shifts to data/behavior. **Keep the category tied to new evidence**, rather than defending the initial label.

## 28. Extended Practice Exercises

### 28.1. Lab A — Context Bootstrap Failure

Create a test configuration missing an adapter bean; record the failure phase and root cause bean. Fix via the appropriate profile/configuration or bean registration. Criteria: the test checks only context/wiring without mocking the entire application and eliminating the integration path.

### 28.2. Lab B — Property Precedence

Create two property sources with different endpoint values and verify which source wins under your Spring version's configuration. Record source names without printing secrets. Criteria: the test does not hardcode wrong precedence assumptions; runtime endpoints are bound via dynamic properties when using containers.

### 28.3. Lab C — Migration/Schema Mismatch

Intentionally omit a column-adding migration or run an older migration version. Classify the SQLState/undefined column and history version. Criteria: the test fails at the schema setup/repository phase with sufficient evidence, without fixing via `ddl-auto=update` if production uses Flyway/Liquibase.

### 28.4. Lab D — Connection Refused vs Pool Timeout

Stop the PostgreSQL container in one test and create another test that holds connections too long. Compare error categories and Hikari metrics. Criteria: the report distinguishes TCP connect from pool acquisition; timeouts are bounded and resources are cleaned up.

### 28.5. Lab E — Kafka Producer/Consumer Stages

Simulate outbox commit, broker unavailable, and then broker available while the consumer group has not subscribed yet. Criteria: the report separates outbox intent, producer ack, consumer poll, and committed handler effect; does not collapse them into `messageSent`.

### 28.6. Lab F — Flaky Test Reproduction

Run tests sequentially, A→B/B→A, in parallel, and repeated with the same seed. Criteria: save first-attempt evidence, identify the shared state/timing source, and do not add sleeps or unlimited retries.

### 28.7. Lab G — CI Maintenance Dashboard

Build a summary table of p50/p95 duration, first-attempt failures, retry counts, failure categories, and quarantine age. Criteria: the report separates flaky/infrastructure/behavior; assigns owners and actions for each quarantined test.

### 28.8. Lab H — Safe Diagnostics

Inject a synthetic canary into the JDBC URL, HTTP headers/body, and Kafka message; inspect console/JUnit XML/artifacts. Criteria: diagnostics contain only safe aliases/categories, with no raw canary or secrets; artifact write failures do not fall back to raw output.

## 29. Self-Assessment Questions

1. Why does an integration test failure not automatically prove production behavior is wrong?
2. What are the five primary failure categories in this lesson?
3. How does a context bootstrap failure differ from a connectivity failure?
4. Why should the failure phase be recorded before modifying code?
5. How is a root cause chain more useful than the final exception line?
6. Under what circumstances can the Spring TestContext cache leave a context stale?
7. Why does a passing context load not prove all configuration is correct?
8. How do property precedence and active profiles affect integration tests?
9. Why should the entire Spring Environment not be dumped into CI logs?
10. What problem does `@DynamicPropertySource` solve when Testcontainers uses mapped ports?
11. How can a SQLState `23505` indicate either a fixture collision or a behavior bug?
12. What schema errors do `42P01` and `42703` indicate?
13. Why can `ddl-auto=update` mask migration defects?
14. Does a test-managed transaction on the JUnit thread automatically commit fixtures for a worker thread?
15. Why can a query in the same transaction see state that another transaction does not see yet?
16. What is the difference between connection refused, connect timeout, and pool timeout?
17. Is a running container enough to prove PostgreSQL is ready?
18. How does a process liveness health check differ from schema/application readiness?
19. Why should TLS hostname verification not be disabled to make a test pass?
20. How do MockMvc and RANDOM_PORT test different boundaries?
21. What does HTTP `202` prove and what does it not prove?
22. How do outbox committed, producer ack, and consumer applied differ?
23. How do Kafka advertised listeners cause errors inside a Docker network?
24. How can consumer group offsets cause a test to miss an event?
25. Why does polling an event not prove the handler committed?
26. When is SQLState `40001` an expected concurrency outcome?
27. Which timeout can fire first: pool, TCP, HTTP, or test method?
28. Why does raising all timeouts simultaneously degrade diagnosis?
29. What business condition should Awaitility wait on instead of waiting purely for elapsed time?
30. How do you distinguish a flaky harness from a real concurrency bug?
31. Why does passing on a second retry not erase the significance of a first-attempt failure?
32. Does a fixed seed reproduce thread interleaving or Kafka offsets?
33. What fields belong in a safe failure bundle?
34. Why might an exception message contain credentials or payloads?
35. When should you use Testcontainers vs a stub/smoke test?
36. What maintenance risks does the `latest` container image tag create?
37. What owner, deadline, and criteria does a quarantined test require?
38. Why does a dashboard need a separate first-attempt pass rate?
39. When can refactoring a suite with context reuse cause state contamination?
40. How do you preserve coverage while reducing full-stack test runtime?
41. Why is CI JUnit XML also a potential data leak channel?
42. How do you distinguish context/config/data/connectivity in a DB failure?
43. How do you prove a test failed during cleanup rather than in the business assertion?
44. When should a test check only outbox intent instead of consumer effect?
45. What evidence must be saved before retrying a flaky test?
46. How does a long-lived quarantined test affect trust in a release gate?
47. Who should own a failure: the application team, test harness team, or platform team?
48. Why should dependency upgrades have focused tests and a version matrix?
49. What activities can a maintenance cadence include?
50. When the root cause changes with new evidence, why must the failure category be updated?

## 30. Integration Test Diagnostics and Maintenance Checklist

- [ ] Every failure report records test ID, phase, attempt, shard/fork, and code revision.
- [ ] Read the root cause chain, suppressed exceptions, and worker future causes.
- [ ] Classify the primary category: context, configuration, data, connectivity, or behavior.
- [ ] Record contributing factors such as lifecycle, concurrency, time, capacity, and test harness.
- [ ] Do not retry before saving first-attempt evidence.
- [ ] Spring context failures are separated from test method assertion failures.
- [ ] Active profiles, property source names, and bean wiring are verified.
- [ ] Do not dump secrets from Environment/system properties.
- [ ] Context cache key/reuse and context ID are inspected when tests depend on order.
- [ ] `@DirtiesContext` is used only when context-level state intentionally requires resetting.
- [ ] Dynamic container endpoints are injected properly through supported mechanisms.
- [ ] Testcontainers container state, readiness, image tag, and mapped ports are recorded.
- [ ] Context does not reuse a DataSource pointing to a stopped container.
- [ ] Migration tool/version/history/schema/search_path are verified.
- [ ] SQLState and constraint names are logged safely.
- [ ] Do not use `ddl-auto=update` to mask migration failures.
- [ ] Fixture IDs/tenant/scenario belong to the test; queries use exact ownership filters.
- [ ] Fixtures for async workers are committed before workers read them.
- [ ] Commit assertions read across an independent transaction boundary when required.
- [ ] Test thread rollback is not assumed to roll back worker commits.
- [ ] Cleanup follows tenant/scenario/FK order; never truncate a shared database.
- [ ] Connect timeout, read timeout, pool timeout, and test timeout are distinguished.
- [ ] Destination alias/client location/protocol stage are logged safely.
- [ ] DNS/proxy/TLS/hostname/truststore are checked when CI differs from local.
- [ ] Do not use trust-all TLS or disable hostname verification to bypass errors.
- [ ] Health/readiness are verified at the right protocol and business dependency layer.
- [ ] Hikari active/idle/pending/timeout metrics are inspected when the pool saturates.
- [ ] PostgreSQL lock/deadlock/serialization failures are classified accurately.
- [ ] HTTP MockMvc and RANDOM_PORT are chosen according to the boundary under test.
- [ ] HTTP status is supplemented with committed DB/business assertions.
- [ ] HTTP 202 is not interpreted as async processing completion.
- [ ] External stubs are distinguished from real provider/sandbox smoke tests.
- [ ] Kafka outbox intent, producer ack, consumer poll, and consumer commit are separated.
- [ ] Kafka advertised listeners, group ID, offsets, partitions, and schemas are checked.
- [ ] RabbitMQ exchange/queue/binding/ack/DLQ are checked per protocol.
- [ ] Retries/idempotency are asserted via logical business effects.
- [ ] Awaitility/Future waits have deadlines and terminal business conditions.
- [ ] Do not use `Thread.sleep` or unlimited retries as workarounds.
- [ ] Flaky tests are reproduced across ordering, repeat, and parallel modes.
- [ ] Random seeds/generator revisions/counterexamples are saved for randomized fixtures.
- [ ] Test evidence uses an allowlist; no PII, credentials, or raw messages are logged.
- [ ] CI console, JUnit XML, traces, and artifacts are all classified.
- [ ] Artifact uploaders use explicit safe paths, ACLs, and clear retention.
- [ ] Failure categories have owners and regression actions.
- [ ] Quarantine records have an issue, owner, deadline, risk, and exit criteria.
- [ ] Dashboards track first-attempt results, retries, flake rate, and p95 duration.
- [ ] Dependency/image upgrades have a compatibility matrix and focused tests.
- [ ] Test fixture builders/migrations/cleanup helpers are maintained alongside the schema.
- [ ] Suite refactoring is driven by duration/failure value, not blind coverage deletion.
- [ ] Runbooks document how to reproduce, capture evidence, fix, and verify.
- [ ] After a fix, run the target test, boundary tests, and relevant suite/parallel modes.
- [ ] Test reports clearly state what was observed and what remains unknown.

## Conclusion

**Good diagnostics begin by identifying which phase and which dependency boundary a test failed at, and then classifying by context, configuration, data, connectivity, or behavior.** A failed `ApplicationContext` load, a DataSource pointing to the wrong port, an unapplied migration, a PostgreSQL lock timeout, and an uncommitted consumer can all manifest as "integration test failed," yet require completely different remedies.

In **JUnit, Spring TestContext, and Testcontainers**, preserve failure identity before retrying, read the root cause chain, verify profiles/properties/container readiness/migrations/transactions, and trace the request through HTTP, outbox, broker, consumer, and committed business effect. Use layer-appropriate timeouts, scenario correlation, redacted evidence, and assertions at the true terminal boundary. For long-term suite health, track first-attempt pass rate, flake rate, duration, cleanup/resource leaks, quarantine age, and dependency upgrades; every failure needs an owner, root cause, and regression coverage.

A reliable integration test suite does not merely answer "green or red." It helps the team know **what happened, where it happened, based on what evidence, how to reproduce it, and what needs maintenance** — without hiding defects behind sleeps/retries and without turning diagnostics into a data leak vector.
