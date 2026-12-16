# Proxies, AOP, and Differences Between Calling Beans and Manual Object Creation

> **Chapter:** Spring TestContext  
> **Module Scope:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions across API, service, database, messaging, and external dependencies. Examples use Java, JUnit Jupiter, Spring TestContext, PostgreSQL Testcontainers, fixtures, transactions, data isolation, and stable CI execution.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain how Spring creates and manages beans; distinguish the **target object** from the **proxy** that external callers may be invoking.
2. Recognize behaviors provided by AOP such as `@Transactional`, `@Async`, `@Cacheable`, method validation, and retries, while understanding that each mechanism must be enabled/configured accordingly.
3. Explain why `new SomeService(...)`, `@InjectMocks`, or self-invocation can bypass transaction advice even when the method carries the annotation.
4. Write integration tests comparing the same PostgreSQL write flow through a **Spring-injected bean** versus a **manually constructed object**, using JUnit + Testcontainers to observe real commits and rollbacks.
5. Identify HTTP, thread, message listener, and transaction propagation boundaries to avoid false conclusions caused by default test rollbacks.
6. Structure test code appropriately: unit tests exercise logic directly; Spring integration tests verify proxies, transactions, and real dependencies.

## 2. Why Does the Same Method Yield Different Results in Tests?

Suppose a service has a method:

~~~java
@Transactional
public void createThenFail(String requestKey) {
    jdbc.update("insert into bookings ...");
    throw new IllegalStateException("Simulated failure");
}
~~~

Business expectation: if an exception occurs **before commit**, no booking remains in PostgreSQL. Yet the outcome depends on **the call path**:

~~~java
// Case A: obtain the Spring-managed bean (typically a proxy).
@Autowired BookingService bookingService;
bookingService.createThenFail(key);

// Case B: construct the Java object manually; no automatic Spring AOP.
BookingService manual = new BookingService(jdbcTemplate);
manual.createThenFail(key);
~~~

In standard **proxy-based transaction management**, call A passes through a transaction interceptor, so Spring opens/coordinates a transaction and rolls back when the method throws an unchecked exception. Call B executes directly on an object not post-processed by Spring; the annotation on the method **does not create a transaction by itself**. If the JDBC connection is in auto-commit mode with no enclosing transaction, the `INSERT` statement commits before the exception is thrown.

The difference lies not in `@Transactional` syntax, but in **the runtime mechanism actually activated by the Spring proxy**. A unit test using `new` can verify pure logic properly, yet **cannot prove** transactions, security, caching, or retries enforced by Spring AOP.

## 3. What Are Beans, ApplicationContext, and Proxies?

A **bean** is an object created or registered by the Spring container, which manages its lifecycle and dependency injection. Spring can apply `BeanPostProcessor`s and AOP infrastructure so the reference exposed to other beans is a **proxy** rather than the raw target.

A **proxy** sits between caller and target. It runs interceptors/advice before, around, or after invoking the target. For `@Transactional`, the interceptor determines the transaction manager, propagation, rollback rules, and transaction completion based on method outcome.

~~~mermaid
sequenceDiagram
    participant T as JUnit test / Controller
    participant P as Spring-managed proxy
    participant X as TransactionInterceptor
    participant S as Target BookingService
    participant DB as PostgreSQL
    T->>P: createThenFail(key)
    P->>X: intercept invocation
    X->>X: begin / join transaction
    X->>S: invoke target method
    S->>DB: INSERT booking (uncommitted)
    S--xX: IllegalStateException
    X->>DB: ROLLBACK
    X--xT: propagate exception
~~~

When constructed manually, the call path has no proxy:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as new BookingService(jdbc)
    participant DB as PostgreSQL
    T->>S: createThenFail(key)
    S->>DB: INSERT booking
    DB-->>S: commits per statement if auto-commit
    S--xT: IllegalStateException
    Note over DB: No transaction advice to roll back committed statement
~~~

**Note:** the second diagram assumes no outer transaction and JDBC auto-commit enabled. A manually constructed object can still participate in a transaction opened by a caller via `TransactionTemplate`, yet **the annotation on the manual object is not what started that transaction**. Always specify initial transaction conditions explicitly when designing tests.

### 3.1. How Does Spring Create Proxies?

Spring AOP typically uses one of two mechanisms:

| Mechanism | Characteristics | Testing implications |
|---|---|---|
| **JDK dynamic proxy** | Proxy implements interfaces exposed by the target | Callers usually depend on the interface; do not cast the proxy to the implementation class if it exposes only the interface |
| **Class-based proxy (CGLIB)** | Generates a subclass proxy of the target | `final` methods cannot be overridden for advice; `final` classes also face subclass-proxy restrictions |

Choosing interface vs. class proxies depends on Spring/AOP config and advisor settings. Do not assume every bean is a proxy, or that every proxy is a subclass. `private` methods cannot be standard proxy interception points; `public` service methods are the clearest choice for transactional examples. In Spring 6.x, certain non-public methods may be supported under class-based proxies with suitable config; do not extrapolate that all non-public methods are advised across all proxy modes.

Spring AOP proxies intercept only calls **passing through the proxy reference**. If an application uses AspectJ weaving instead of proxy mode, interception rules differ; this lesson focuses on **standard proxy-based AOP**.

### 3.2. `@SpringBootTest` Does Not Turn Every Object into a Bean

~~~java
@SpringBootTest
class ExampleIT {
    @Autowired BookingService managed;  // Reference provided by Spring.

    @Test
    void sample() {
        BookingService manual = new BookingService(jdbcTemplate);
        // manual is still just an object created with new.
    }
}
~~~

Even when a JUnit test runs inside Spring TestContext, an object created with `new` does not receive dependency injection, transaction advice, AOP proxies, or container lifecycle callbacks. The existence of a Spring context **does not mean** every object in the JVM is container-managed.

## 4. Behaviors Easily Bypassed When Not Going Through a Proxy

| Feature | Condition to take effect | Risk with `new` / self-invocation |
|---|---|---|
| `@Transactional` | Transaction management, advisors, and matching transaction manager enabled; call goes through proxy | Fails to open a transaction per annotation; `REQUIRES_NEW` and rollback rules are skipped on bypassed calls |
| `@Async` | Async execution enabled and configured, e.g., `@EnableAsync` in proxy mode | Method runs synchronously instead of dispatching to an executor |
| `@Cacheable` | Caching infrastructure enabled, e.g., `@EnableCaching` | Cache interceptor skipped; tests mismeasure cache hits/misses |
| `@Retryable` | Spring Retry and `@EnableRetry`/advisors configured | No retries or configured backoff policies applied |
| Method validation | Bean annotated and validation processor/config active, e.g., `@Validated` | Constraints on method arguments/return values may not be intercepted |
| Method security advice | Method security enabled with matching annotations and advisors | Authorization checks at method boundaries bypassed |
| Custom aspects | Matching pointcuts and Spring-proxied beans | Aspect logging, auditing, metrics, or policies never trigger |

No annotation in the table works automatically just because its dependency is on the classpath. Tests must verify **configuration is enabled**; for instance, `@Async` requires async support, `@Cacheable` requires caching support, and `@Retryable` requires Spring Retry. For transactions, Spring Boot auto-configures transaction management when conditions match, yet tests still need a transaction manager for the datasource under test.

**Pragmatic rule:** if the test target involves an advice, invoke **the Spring-managed bean along a production-equivalent path**. If a test only verifies in-method logic and advice is out of scope, plain Mockito or manual objects can be appropriate.

## 5. Integration Example: Same Code, Different Commit/Rollback Outcomes

### 5.1. Environment and Contract Assumptions

The example application uses:

- Java 17+, JUnit Jupiter, AssertJ, Spring Boot 3.1+, and Spring JDBC.
- Real PostgreSQL via Testcontainers; Docker daemon permits container startup.
- Spring Boot Test and `spring-boot-testcontainers` wiring the datasource with `@ServiceConnection`.
- Application migrations create the `bookings` table before tests run.
- The service uses plain JDBC and Spring's matching transaction manager. The test is **not** annotated with `@Transactional` and carries no ambient test transaction.

Illustrative schema:

~~~sql
-- Example migration belonging to the application; not SQL to run manually in tests.
create table bookings (
    id uuid primary key,
    request_key varchar(120) not null unique,
    status varchar(40) not null
);
~~~

Exact observation goals:

1. Call the **advised Spring bean** → runtime exception → zero committed rows.
2. Call a **manually constructed object**, when `JdbcTemplate` has no active transaction and the datasource defaults to auto-commit → runtime exception, yet one row commits.

The second case is a **pitfall demonstration**, not recommended production behavior. The test must clean up its own row to avoid polluting other tests.

### 5.2. Production Service Under Test

~~~java
// src/main/java/com/example/booking/BookingService.java
package com.example.booking;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookingService {

    private final JdbcTemplate jdbc;

    public BookingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void createThenFail(String requestKey) {
        jdbc.update(
            "insert into bookings(id, request_key, status) values (?, ?, ?)",
            UUID.randomUUID(), requestKey, "PENDING");

        // Simulate failure after INSERT, before transaction commit.
        throw new IllegalStateException("forced failure before commit");
    }
}
~~~

In real production code, methods should not intentionally throw exceptions like this; this is an **illustrative service demonstrating transaction advice**. For real features, use controlled fault injection on dependencies or valid business error paths rather than planting deliberate faults in production.

### 5.3. PostgreSQL Testcontainers Configuration

~~~java
// src/test/java/com/example/booking/PgIntegrationConfig.java
package com.example.booking;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PgIntegrationConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

`@ServiceConnection` supplies connection details from the Spring-managed container instead of hardcoding `localhost:5432`. For other versions/configs, use `@DynamicPropertySource` and matching `@Container` lifecycles; what matters is that both the application datasource and test `JdbcTemplate` point to **the same test PostgreSQL instance**.

### 5.4. JUnit Integration Test Contrasting Bean vs. Manual Object

~~~java
// src/test/java/com/example/booking/BookingProxyIT.java
package com.example.booking;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
@Import(PgIntegrationConfig.class)
class BookingProxyIT {

    @Autowired BookingService managedService;
    @Autowired JdbcTemplate jdbc;

    private long bookingCount(String key) {
        Long count = jdbc.queryForObject(
            "select count(*) from bookings where request_key = ?",
            Long.class, key);
        return count;
    }

    @Test
    void springManagedBeanRollsBackOnRuntimeException() {
        String key = "it-proxy-" + UUID.randomUUID();

        // Given: no row exists for this test's unique key.
        assertThat(bookingCount(key)).isZero();
        assertThat(AopUtils.isAopProxy(managedService)).isTrue();

        // When: invoked through proxy, Spring creates a transaction.
        assertThatThrownBy(() -> managedService.createThenFail(key))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("forced failure");

        // Then: transaction rolled back, zero committed rows.
        assertThat(bookingCount(key)).isZero();
    }

    @Test
    void manuallyConstructedServiceBypassesTransactionalAdvice() {
        String key = "it-manual-" + UUID.randomUUID();
        BookingService manual = new BookingService(jdbc);

        // Given: no test-opened transaction;
        // assumes datasource uses JDBC auto-commit.
        assertThat(bookingCount(key)).isZero();
        assertThat(AopUtils.isAopProxy(manual)).isFalse();

        try {
            // When: annotation on target does not initiate a transaction.
            assertThatThrownBy(() -> manual.createThenFail(key))
                .isInstanceOf(IllegalStateException.class);

            // Then: INSERT may have committed before the exception.
            assertThat(bookingCount(key)).isEqualTo(1);
        } finally {
            // Clean up only this test's data, even if assertions fail.
            jdbc.update(
                "delete from bookings where request_key = ?", key);
        }
    }
}
~~~

**Critical condition:** the `manual` example predicts `count == 1` only when there is no outer transaction and the connection executes statements in auto-commit mode. If the application alters datasource/transaction settings or wraps the test in `@Transactional`, the outcome must be reinterpreted. The first test relies on a matching transaction manager and default rollback on unchecked exceptions. Never copy this assertion into an environment with an unknown transaction context and treat it as an invariant truth.

If classes sit in different packages or the application root does not scan `BookingService`, add proper `@Import`/component scanning. This article assumes a real Spring Boot application registers the service normally; the snippets are not a standalone runnable project without the corresponding application and migrations.

### 5.5. Evidence and Limitations of This Test

| Check | Evidence in example? | Limitations |
|---|---|---|
| Spring-managed bean is AOP-proxied | Yes: `AopUtils.isAopProxy` | Only shows a proxy exists, not that every desired advisor is attached |
| Runtime exception triggers rollback | Yes: PostgreSQL query after method finishes | Holds for the tested transaction manager, rollback rules, and call path |
| Manually created object has no proxy | Yes: `new` + `isAopProxy == false` | Object can still join a transaction opened externally by a caller |
| Spring JDBC interacts with real DB | Yes: SQL insert/query via PostgreSQL Testcontainers | Does not prove HTTP controller, Kafka, or consumers |
| Production business API behavior | Not yet | Requires testing via real controller/service with business errors and extra assertions |

## 6. Self-Invocation: Internal Calls Can Bypass Advice

Even when a service is a Spring bean, one method calling another **on the same object** via `this` typically does not pass back through the proxy:

~~~java
@Service
public class InventoryService {

    private final JdbcTemplate jdbc;

    public InventoryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void adjustThenFail(String sku) {
        // Self-invocation: does not go through the transactional proxy below.
        persistThenFail(sku);
    }

    @Transactional
    public void persistThenFail(String sku) {
        jdbc.update("update inventory set available = available - 1 " +
                    "where sku = ?", sku);
        throw new IllegalStateException("force failure");
    }
}
~~~

If a test injects the `InventoryService` proxy and calls `adjustThenFail(sku)`, the external call enters a **non-transactional** method. Inside, `persistThenFail` is invoked directly on the target, bypassing the transaction interceptor for that method. Under JDBC auto-commit with no enclosing transaction, the stock decrement can commit before the exception.

However, if the outer method **already holds a transaction** started by another proxy, inner JDBC calls can still run inside that transaction. What gets skipped is **advice on the inner call**, not every existing transaction. For instance, `@Transactional(propagation = REQUIRES_NEW)` on an inner method **will not open a new transaction** when called via self-invocation, even though an outer transaction may exist.

### 6.1. Preferred Fix: Extract Responsibility into Another Bean

~~~java
@Service
public class InventoryCoordinator {
    private final InventoryWriter writer;

    public InventoryCoordinator(InventoryWriter writer) {
        this.writer = writer;
    }

    public void adjustThenFail(String sku) {
        // Calls another bean through a Spring-injected reference.
        writer.persistThenFail(sku);
    }
}

@Service
public class InventoryWriter {
    private final JdbcTemplate jdbc;

    public InventoryWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void persistThenFail(String sku) {
        jdbc.update("update inventory set available = available - 1 " +
                    "where sku = ?", sku);
        throw new IllegalStateException("force failure");
    }
}
~~~

With transaction advice configured, `InventoryCoordinator` calls the Spring-injected `InventoryWriter` reference through its proxy, allowing `persistThenFail` to be intercepted. This design is generally cleaner to read and test than self-injection or calling `AopContext.currentProxy()`, which relies on proxy-exposure settings and couples code to the AOP framework.

### 6.2. Must Every Method Become Its Own Bean?

No. When internal helpers operate within **the same transaction** and only the public entry point defines the boundary, placing `@Transactional` on the entry-point method is simpler:

~~~java
@Transactional
public void adjustInventory(String sku) {
    validate(sku);      // self-call is helper logic, needs no separate advice.
    updateStock(sku);   // still participates in the transaction opened at entry point.
}
~~~

Extract a separate bean only when a method needs **an independent interceptor or propagation**, such as `REQUIRES_NEW`, caching, retries, async execution, or boundary-level security checks. Avoid overusing AOP to obscure complex business flows.

## 7. Common Pitfalls When Using AOP in Tests

| Situation | Common misconception | Explanation and verification |
|---|---|---|
| Test uses `@InjectMocks` on a service | `@Transactional` still rolls back automatically | Mockito instantiates the object without Spring transaction proxies; fine for unit tests of logic |
| Test calls `new Service(repository)` | Spring booted, so AOP applies everywhere | `new` bypasses the Spring container; inject the bean to test advice |
| `@Transactional` placed on a `private` method | Method gets its own transaction | Private methods are not intercepted by standard proxies |
| Transactional method called from the same class | Spring intercepts all calls on the object | Self-invocation bypasses the proxy; fix entry point or extract bean |
| `final` method/class with class-based proxy | Proxy can override any method | `final` methods cannot be overridden; adjust proxy/design |
| Test mocks transaction manager or datasource | Verified PostgreSQL rollback | Mock verification is not proof of real DB transactions |
| Catching exception inside transactional method and returning | Any runtime exception always triggers rollback | If caught without marking rollback-only, the interceptor may commit |
| Checked exceptions | All exceptions roll back by default | Common default rolls back on `RuntimeException`/`Error`; specify `rollbackFor` when contracts require rollback on checked exceptions |
| `@Transactional(REQUIRES_NEW)` on self-invoked method | Always starts a new transaction | Self-invocation ignores propagation on the inner method |
| `@PostConstruct` calls transactional method on same bean | Transaction advice is ready for self-calls | Lifecycle/self-invocation is not an external call through the proxy |

Rollback rules can be customized, and newer Spring versions support changing default rollback policies. Tests must follow **the project's actual configuration and contracts** rather than inferring behavior solely from annotations or exception classes.

## 8. Spring TestContext and Mockito: Choosing the Right Test Level

### 8.1. Unit Test Calling Plain Objects

~~~java
@ExtendWith(MockitoExtension.class)
class BookingServiceUnitTest {
    @Mock JdbcTemplate jdbc;
    @InjectMocks BookingService service;

    @Test
    void writesThenThrows() {
        assertThatThrownBy(() -> service.createThenFail("key-1"))
            .isInstanceOf(IllegalStateException.class);
        verify(jdbc).update(anyString(), any(), any(), any());
    }
}
~~~

This is a **unit test** relying on `MockitoExtension` and Mockito matchers/imports. It verifies the JDBC call and exception, yet does not prove SQL validity in the database, statement commit/rollback, or active proxies. Having `@Transactional` on the class does not turn it into an integration test.

### 8.2. Spring Integration Test Obtaining Beans from the Context

~~~java
@SpringBootTest
@Import(PgIntegrationConfig.class)
class BookingServiceIntegrationIT {
    @Autowired BookingService service;
    @Autowired JdbcTemplate jdbc;

    // Invoke service; query real PostgreSQL before concluding.
}
~~~

In Spring TestContext, dependency injection via `@Autowired` (or equivalent) retrieves beans from the container; advisors, proxies, and transaction managers operate per application configuration. Tests should still confirm the datasource was not swapped for a mock or an in-memory database differing from production when targeting PostgreSQL.

**Mocks inside a Spring context** (such as bean override mechanisms using Mockito) fit **out-of-scope dependencies**, yet overriding the target service itself with a mock removes its transaction code from execution. Whenever using mock beans, explicitly state which boundaries are real and which are simulated.

### 8.3. Test Annotations Are Not Interchangeable

| Instantiation style | Spring-managed bean/proxy? | Real database? | Suitable goal |
|---|---|---|---|
| `new Service(...)` | No, unless caller manually wraps in a proxy | Only if real DB dependencies are passed manually | Isolated logic or manual checks |
| Mockito `@InjectMocks` | No automatic Spring proxy | Usually no; mocked dependencies | Unit tests |
| `@SpringBootTest` + `@Autowired` | Yes, if beans/advisors configured | Not automatically; depends on test datasource | Spring context integration |
| `@DataJpaTest` with Testcontainers | JPA/repository beans in slice; services may not load | Can use real PostgreSQL | Repositories and persistence transactions |
| `@SpringBootTest(RANDOM_PORT)` | Controller/service beans in server context | Yes, if real datasource configured | Networked HTTP + service/DB |

**Never treat `@SpringBootTest` as a guarantee that everything runs for real.** Mocking beans, slicing contexts, test profiles, test rollbacks, and HTTP stubs all alter verified boundaries.

## 9. Test Transactions vs. Service Transactions

A major Spring TestContext trap is placing `@Transactional` on a test method:

~~~java
@SpringBootTest
@Transactional
class OrderIntegrationIT {
    // Test-managed transaction may roll back when the test finishes.
}
~~~

Test-managed transactions help clean up certain repository tests, yet can obscure the goal **"the service truly committed"**. With in-process `MockMvc` requests, application work can join the test thread's transaction depending on propagation; test queries see uncommitted state before Spring rolls back at the end. The test can PASS even when post-commit behavior never ran.

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, requests execute on a **server thread**; the test thread's transaction **does not wrap** the server's transaction. The same holds for Kafka listeners and `@Async`: thread-local transactions do not automatically cross threads.

### 9.1. Choosing a Strategy Aligned with Your Goal

| Goal | Suggested transaction / fixture setup | Observation point |
|---|---|---|
| Test repository queries/constraints | Test-managed rollback transaction works when appropriate | Query within repository test scope |
| Prove service rolls back on exception | Do not wrap test in a rollback transaction hiding outcomes | Query via independent connection/transaction after method |
| Prove API committed an order | Seed fixtures committed before request; call through real service | Query after request completes |
| Prove `AFTER_COMMIT` event | Transaction actually commits; do not roll back whole test before event fires | Outbox/broker/consumer per oracle |
| Prove consumer idempotency | Real broker and downstream database | Final side effects after duplicate delivery |

`@TransactionalEventListener(phase = AFTER_COMMIT)` requires a genuine transaction commit to trigger meaningfully. A test that rolls back at the end may never fire the listener as production does; do not conclude the listener is broken from a test setup with mismatched boundaries.

### 9.2. `@Transactional` Is Not a Distributed Transaction

A database transaction does not automatically roll back HTTP calls, Kafka messages, emails, or writes in another service. If you publish to a broker before DB commit and then roll back, the broker already received the event. The transactional outbox pattern—writing events in the same DB transaction and publishing after commit—prevents non-atomic dual writes, yet still requires tests for at-least-once delivery and idempotent consumers.

## 10. From Bean Calls to Testing APIs and Messaging

### 10.1. APIs Must Call Spring-Injected Beans

~~~java
@RestController
@RequestMapping("/bookings")
class BookingController {
    private final BookingService bookingService;

    BookingController(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    @PostMapping("/simulate-failure")
    ResponseEntity<Void> fail(@RequestBody BookingRequest request) {
        bookingService.createThenFail(request.requestKey());
        return ResponseEntity.status(201).build();
    }
}

record BookingRequest(String requestKey) {}
~~~

In this illustration, the controller injects the bean via constructor; the exception occurs before `return` and propagates into Spring MVC error handling. **The actual HTTP status depends on the application's exception handler**; never hardcode an asserted status without an established error-mapping contract. HTTP tests can use `MockMvc` or `RANDOM_PORT`, then query the database by `requestKey` to confirm rollback.

If the controller manually called `new BookingService(jdbc)`, it would skip the Spring-injected reference; transaction advice would not apply to the new object, and HTTP-boundary tests would expose unexpected side effects after exceptions.

### 10.2. Messaging Listeners and Async Boundaries

~~~mermaid
flowchart LR
    API[Controller / API] --> Proxy[Spring proxy]
    Proxy --> Service[Order service]
    Service --> DB[(PostgreSQL)]
    DB --> Outbox[(Outbox)]
    Outbox --> Broker[Kafka]
    Broker --> Listener[Consumer bean]
    Listener --> PayProxy[Payment service proxy]
    PayProxy --> PayDB[(Payment DB)]
~~~

Spring-managed listeners and services are beans, yet the API thread's transaction does not propagate to the consumer thread. To test consumer transactions, invoke along the real listener → service proxy boundary or run a broker Testcontainer and inspect the database after listener completion.

**Do not use mock invocation counts in place of real side effects.** For instance, `verify(paymentService).save(...)` does not prove payment committed; querying the payment database by event/order ID provides real consumer-integration evidence.

## 11. Inspecting Proxies and Advisors Without Over-Coupling to Implementation Details

Spring provides `AopUtils` for diagnostics:

~~~java
assertThat(AopUtils.isAopProxy(service)).isTrue();
assertThat(AopUtils.isJdkDynamicProxy(service)).isFalse();
// isCglibProxy should only be asserted when config mandates class-based proxies.
~~~

These checks report **proxy structure**, not that a specific `@Transactional` advisor wraps a particular method. Stronger evidence is **behavior**: runtime failures roll back DB writes, cached methods hit per contract, or retries call dependencies the expected number of times.

When debugging in a test environment:

- Check the actual injected bean instance, transaction manager, and advisor infrastructure.
- Check which method holds the annotation, whether the class is `final`, and whether callers traverse the proxy.
- Check propagation and how exceptions cross boundaries.
- Observe SQL state/row counts after commit/rollback rather than relying solely on "transaction started" logs.

Avoid coupling tests to exact proxy types when production only cares about transactional behavior; Spring or configuration may switch proxy mechanisms while preserving identical behavior.

## 12. Scenario Matrix for an Integration Suite

Assuming an ordering app using Spring Boot + PostgreSQL and outbox, tests can be structured as:

| Case | Given / When | Observed Then | Boundary |
|---|---|---|---|
| AOP-01 | Call injected `BookingService` bean, fail before commit | Zero bookings for key | Spring bean proxy + PostgreSQL |
| AOP-02 | Call object created with `new` under auto-commit | Row may commit despite thrown error | Control case demonstrating proxy bypass |
| AOP-03 | Non-annotated method calls `@Transactional(REQUIRES_NEW)` in same class | No new transaction opened as annotation implies | Self-invocation |
| AOP-04 | Coordinator calls another transactional writer bean | Transaction/advice applied per config | Bean-to-bean call + PostgreSQL |
| AOP-05 | HTTP controller calls service proxy, dependency fails | Error HTTP response per contract; no unintended order/outbox commit | MVC/API + service + PostgreSQL |
| AOP-06 | Service commits outbox, publisher runs | Event with matching correlation received by broker | Transaction + broker |
| AOP-07 | Consumer receives duplicate event | Single downstream business effect | Consumer proxy + database |

Do not cram everything into one E2E test. Pick the **narrowest boundary that observes the target failure**. AOP-02 is a control example, not an ongoing test forcing production code to omit transactions. AOP-03 should verify actual implemented behavior rather than asserting "no self-invocation ever uses a transaction" when an outer transaction exists.

## 13. Keeping Tests Stable in CI

1. **Real database:** use PostgreSQL Testcontainers when verifying commits, FKs, unique constraints, isolation, or dialects. Never mock repositories and claim rollback is verified.
2. **Owned fixtures:** each test uses its own `requestKey`/UUID; query and clean up by owner rather than `TRUNCATE`ing shared tables under parallel runs.
3. **Clear transactions:** avoid `@Transactional` on entire test classes meant to verify post-commit state. Seed data before requests and observe after transactions complete.
4. **Stable contexts:** Spring TestContext caches contexts across equivalent configurations; avoid misusing `@DirtiesContext` for data cleanup. Container lifecycles and datasources must stay valid for the entire context lifetime.
5. **Proxies enabled:** transaction/advisor configurations and bean scans in the test profile should mirror production boundaries; never mock the service under verification.
6. **Controlled faults:** use fault injection or conditional HTTP stubs rather than relying on live Internet/network flakiness.
7. **Bounded async waits:** use correlation IDs, finite timeouts, and condition polling instead of guesswork `Thread.sleep`.
8. **Diagnostic logs:** on failure, log request keys, event IDs, exceptions, transaction/SQL states, and relevant container logs; never log tokens or sensitive data.
9. **Verify execution tasks:** ensure Maven/Gradle actually discovers `*IT` classes; never mistake a "green build" for "the integration suite ran."
10. **Classify failures:** Docker startup/image pull errors are environment failures; proxy bypasses/wrong rollbacks are configuration or behavioral defects requiring separate analysis.

## 14. Practice Exercises

### Exercise A — Tracing Call Paths

Given the service:

~~~java
@Service
class PaymentService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void saveAudit(String eventId) { /* insert audit */ }

    public void processEvent(String eventId) {
        saveAudit(eventId);
        throw new IllegalStateException("payment failed");
    }
}
~~~

Questions:

1. If a controller calls `paymentService.processEvent(...)`, does `saveAudit` automatically create a `REQUIRES_NEW` transaction?
2. If the controller already runs inside an outer transaction, what changes?
3. How do you intentionally persist the audit record in an independent transaction and verify the outcome in PostgreSQL?

**Hint:** in proxy mode, `saveAudit` is self-invoked, so its `REQUIRES_NEW` advice does not apply. If an outer transaction exists, SQL inside the method joins it; if none exists, SQL may auto-commit. To start a genuinely new transaction by design, extract `AuditWriter.saveAudit` into a separate bean and invoke it via a Spring-managed reference, or use `TransactionTemplate` with matching propagation. In tests, assert which audit row committed after the outer flow failed; always clean up data by event ID.

### Exercise B — Choosing the Right Test Type

| Requirement | Minimum test type needed | Oracle |
|---|---|---|
| Accurate fee calculation from quantity/price | Plain unit test | Expected amount |
| Runtime exception rolls back order/outbox | Spring integration + PostgreSQL | Zero committed rows |
| HTTP error mapping inside a transaction | API integration | Status/error body + SQL query |
| HTTP dependency retries per policy | HTTP client integration + stub (and AOP if applicable) | Request count, outcome, no duplicate side effects |
| Kafka consumer persists payment idempotently | Broker + consumer + database | Single payment effect per event ID |

**Hands-on task:** write one test using an `@Autowired` service, one using `new`, then replace self-invocation with a call to an `AuditWriter` bean. For each step, explain **which transaction exists, when commit/rollback occurs, and which query proves it**. Never use "service method was called" as an oracle for atomicity.

### Self-Assessment Checklist

- [ ] Test invokes the right Spring-managed bean across the target boundary.
- [ ] AOP/transaction manager configuration and proxy mode are confirmed.
- [ ] Services are never instantiated with `new` when testing transaction/async/cache/retry/security advice.
- [ ] Checked self-invocation, method visibility, `final` methods, and interface/class proxies on unexpected behavior.
- [ ] Knows whether an ambient transaction exists, its propagation, and its rollback rules.
- [ ] Negative assertions inspect the database after transaction completion and before cleanup.
- [ ] Fixtures, connections, and Testcontainers target the same test DB environment.
- [ ] Async/messaging tests use completion criteria and correlation IDs rather than fixed sleeps.
- [ ] Test results do not depend on run order, leftover data, or reused contexts.

## 15. Summary

In Spring TestContext, **calling a bean through a Spring proxy** and **calling an object manually constructed with `new`** can yield different outcomes despite identical method bodies and annotations. Proxies/AOP are where behaviors like transactions, retries, caching, or async execution take effect under matching configs; self-invocation, `final`/`private` methods, and test-managed transactions easily cause misleading conclusions. Follow production-equivalent call paths, verify PostgreSQL state **after commit/rollback boundaries**, isolate fixtures and messaging side effects, and use Testcontainers with unique keys so your integration suite stays reliable in CI.
