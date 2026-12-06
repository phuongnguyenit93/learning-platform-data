# Testing That Services Prevent Duplicate Writes on Repeated Confirmations

In a multi-step registration journey, a user might click Confirm twice, open the same screen in two tabs, or resend a request after failing to receive a response. Web Flow orchestrates states, events, and transitions, yet the guarantee "only one registration is recorded" must be proven at the service and database layers.

This lesson belongs to the **Integration Testing** chapter of the **SPRING_WEB_FLOW** module. It focuses on building and verifying anti-duplicate contracts when a flow invokes a confirmation service, covering sequential retries, concurrent submits, lost responses after commit, and retries after rollback. Examples use a registration service, Spring JDBC, Spring transactions, and PostgreSQL to observe actually committed data.

## 1. Defining "No Duplicate Writes" Precisely

A service is idempotent for confirmation when calls representing **the same business intent** create no extra completed business side effects.

In this example, the same intent is identified by the key tuple:

```text
(tenantId, actorId, submissionId)
```

`submissionId` is a stable identifier for one logical confirmation, bound to the server-side draft or request. It must stay constant across retries. Never regenerate the key on every service call or button click.

Contract to verify:

| Case | Expected Outcome |
| --- | --- |
| Same key, same data, called twice | One record, same registration ID returned |
| Same key, same data, called concurrently | One record after commit; succeeding calls receive same ID |
| Same key, different data | Conflict reported; earlier confirmed result untouched |
| Different keys, two valid independent requests | Two records; second request is not wrongly collapsed |
| First attempt rolls back | No record exists; retry is allowed to create one result |
| First attempt commits yet response is lost | Retry returns existing result, creates no extra record |

This contract does not require the service to be called only once. Two valid requests may invoke the service twice while the count of completed business writes remains one.

If two different keys could still represent the same entity that must be confirmed only once, add an explicit business constraint such as uniqueness on `draftId`. An idempotency key alone does not automatically prevent every semantically duplicate record.

## 2. Distinguishing Execution Protection from Business Data Protection

`DefaultFlowExecutionRepository` cleans up an execution and its snapshot history when the execution ends. That stops old execution keys from continuing a completed journey. The repository also enforces locking contracts when accessing executions. See [DefaultFlowExecutionRepository API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.html) and [FlowExecutionRepository API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html).

However, the following situations still demand a service-layer contract:

- Business data committed, yet saving the execution or returning the response failed.
- Another endpoint also calls the same confirmation service.
- Two different executions confirm the same draft.
- A retry mechanism replays after a connection error.
- The application runs multiple instances and requests do not always hit the same local lock.

Three commonly confused identifiers:

| Identifier | Purpose |
| --- | --- |
| Execution key | Resumes the right Web Flow execution/snapshot |
| CSRF token | Protects requests via CSRF defense |
| Submission ID | Identifies the same business confirmation across retry attempts |

Never use an execution key as a submission ID: execution keys change across history and flow lifecycles. A CSRF token does not replace an idempotency key either.

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as Spring Web Flow
    participant S as Confirmation service
    participant D as Database
    U->>F: confirm, submissionId K
    F->>S: confirm(K, data)
    S->>D: Write with unique constraint
    D-->>S: Committed result R
    S-->>F: R
    Note over F,U: Response may be lost
    U->>F: Retry same intent K
    F->>S: confirm(K, same data)
    S->>D: Query result bound to K
    D-->>S: Still R
    S-->>F: R
```

This diagram illustrates application-permitted retry paths. Once an execution has ended, a request carrying an old key may be rejected before reaching the service; the app needs an appropriate lookup or recovery path. Never assume every stale request will continue into the flow.

## 3. Setting the Testing Boundary Deep Enough

A unit test asserting `verify(repository, times(1)).save(...)` only proves mock invocations in one scripted scenario. It does not prove unique constraints, transactions, or two competing connections work properly.

A service integration test should travel through:

```text
test
  -> service bean through Spring's transaction proxy
  -> real JDBC/repository
  -> database with real schema and constraints
  -> commit
  -> verification query outside the completed transaction
```

Request tests supplement the path:

```text
request
  -> Spring MVC / FlowHandlerAdapter
  -> flow execution and confirm event
  -> real service
  -> real database
```

The two test layers answer different questions. The service layer proves duplicate prevention at the business boundary; the request layer proves events, sessions, and recovery paths wire properly to that boundary.

For the SQL examples below, use PostgreSQL matching your deployment environment. An in-memory substitute database does not necessarily share identical `ON CONFLICT` syntax, isolation levels, or concurrency handling.

## 4. Data Model: Using Constraints as the Arbiter

Here is an illustrative schema for a confirmation creating exactly one record. Payload columns retain confirmed data and are not overwritten by replays:

```sql
CREATE TABLE confirmed_registration (
    registration_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    actor_id UUID NOT NULL,
    submission_id UUID NOT NULL,
    product_code VARCHAR(80) NOT NULL,
    contact_email VARCHAR(320) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_registration_submission
        UNIQUE (tenant_id, actor_id, submission_id)
);
```

The constraint lives in the database, so it holds across multiple threads, connections, and application instances sharing that database.

"Read first, then write if absent" is insufficient:

```text
Request A: K does not exist yet
Request B: K does not exist yet
Request A: insert
Request B: insert
```

Without an appropriate constraint, both can succeed. With a constraint where the service handles conflicts poorly, data might stay non-duplicate while users still receive unhandled errors outside contract.

Chosen example:

```sql
INSERT ...
ON CONFLICT ON CONSTRAINT uq_registration_submission DO NOTHING;
```

Afterward, the service reads back the record by logical key and compares payloads. Only the designated constraint is treated as a replay; never swallow arbitrary integrity errors. See [PostgreSQL INSERT documentation](https://www.postgresql.org/docs/current/sql-insert.html).

This design suits an immutable single-record example. If an operation writes across multiple tables or tracks long-running statuses, you may need a dedicated idempotency table storing key, request fingerprint, state, and result. Completion marking and business writes must then be atomic within the protected scope.

## 5. Sample Service: Write or Return the Existing Result

The Java example uses records and text blocks, suitable for Java 17 and newer. Place the class in an appropriate package when applying to a project. There are no external service calls in the example; the protected side effect is the database registration row.

```java
package example.registration;

import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

public class RegistrationService {

    public record Actor(UUID tenantId, UUID actorId) {}

    public record Command(String productCode, String contactEmail) {}

    public record Receipt(UUID registrationId) implements Serializable {}

    private record StoredRegistration(
            UUID registrationId, String productCode, String contactEmail) {}

    public static final class ConfirmationConflict extends RuntimeException {
        public ConfirmationConflict() {
            super("Submission already confirmed with different data");
        }
    }

    private final JdbcTemplate jdbc;

    public RegistrationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public Receipt confirm(Actor actor, UUID submissionId, Command command) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(actor.tenantId());
        Objects.requireNonNull(actor.actorId());
        Objects.requireNonNull(submissionId);
        Objects.requireNonNull(command);

        String product = requiredText(command.productCode());
        String email = requiredText(command.contactEmail());

        jdbc.update("""
                INSERT INTO confirmed_registration (
                    registration_id, tenant_id, actor_id, submission_id,
                    product_code, contact_email
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT ON CONSTRAINT uq_registration_submission
                DO NOTHING
                """,
                UUID.randomUUID(), actor.tenantId(), actor.actorId(),
                submissionId, product, email);

        StoredRegistration stored = jdbc.queryForObject("""
                SELECT registration_id, product_code, contact_email
                FROM confirmed_registration
                WHERE tenant_id = ? AND actor_id = ? AND submission_id = ?
                """,
                (rs, rowNum) -> new StoredRegistration(
                        rs.getObject("registration_id", UUID.class),
                        rs.getString("product_code"),
                        rs.getString("contact_email")),
                actor.tenantId(), actor.actorId(), submissionId);

        Objects.requireNonNull(stored);
        if (!stored.productCode().equals(product)
                || !stored.contactEmail().equals(email)) {
            throw new ConfirmationConflict();
        }

        return new Receipt(stored.registrationId());
    }

    private static String requiredText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing confirmation data");
        }
        return value.trim();
    }
}
```

### 5.1. Why Are There Two SQL Statements?

Under PostgreSQL `READ COMMITTED`, `INSERT ... ON CONFLICT DO NOTHING` may skip inserting because a competing transaction just won, even though that row was not yet in the snapshot when the insert started. A subsequent `SELECT` receives a fresh snapshot and reads the committed result. See [PostgreSQL Transaction Isolation docs](https://www.postgresql.org/docs/current/transaction-iso.html).

The sample design assumes confirmed records are neither deleted nor mutated in key/payload during replay windows. Never blindly merge insert and select into a single statement sharing one snapshot and assume all concurrency scenarios behave identically. When switching to `REPEATABLE READ`, `SERIALIZABLE`, or another database, re-evaluate both algorithm and retry policy.

### 5.2. Transaction Boundaries Must Actually Take Effect

The service must be a Spring bean invoked through a transaction proxy, backed by a transaction manager matching `JdbcTemplate`. Instantiating the service via `new` inside a test and calling it directly fails to test transaction wiring. Self-invocation can also bypass advice in default proxy mode. See [@Transactional usage guide](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

In the main tests below, there is no outer transaction, so each service call starts and completes its own transaction. The declared isolation applies only when a fresh transaction is created; do not assume it alters the isolation of any outer transaction the service joins.

### 5.3. Scope of This Example

- Compared data consists of two fields normalized with `trim`; if the command adds more business-significant fields, include them in the comparison contract.
- `Actor` must be resolved server-side from authenticated context and authorization-checked. Never bind `tenantId` or `actorId` freely from forms.
- `submissionId` must be tied to a valid intent/draft owned by that actor. Unique constraints do not replace authorization checks or rules ensuring a draft is confirmed only once.
- Validation on product, email, and registration eligibility is still needed at appropriate layers. `requiredText` merely keeps the example compact.
- If registration records can be edited later, keep the original confirmation payload or a stable fingerprint separately so replays are not compared against mutated data.

## 6. Preparing a Test Environment with Real Commits

Assume the project includes Spring Context, Spring JDBC/Tx, Spring Test, PostgreSQL JDBC driver, and JUnit Jupiter. The schema from Section 4 is created in the test database by migrations or fixtures prior to running the suite.

The minimal configuration below connects to a dedicated test database. Properties `it.jdbc.url`, `it.jdbc.user`, and `it.jdbc.password` come from the test runtime environment; never put production credentials in fixtures.

```java
package example.registration;

import javax.sql.DataSource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class RegistrationJdbcTestConfig {

    @Bean
    DataSource dataSource(
            @Value("${it.jdbc.url}") String url,
            @Value("${it.jdbc.user}") String user,
            @Value("${it.jdbc.password}") String password) {
        return new DriverManagerDataSource(url, user, password);
    }

    @Bean
    JdbcTemplate jdbcTemplate(DataSource dataSource) {
        JdbcTemplate jdbc = new JdbcTemplate(dataSource);
        jdbc.setQueryTimeout(5);
        return jdbc;
    }

    @Bean
    PlatformTransactionManager transactionManager(DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }

    @Bean
    RegistrationService registrationService(JdbcTemplate jdbcTemplate) {
        return new RegistrationService(jdbcTemplate);
    }
}
```

`DriverManagerDataSource` is simply a lightweight choice for the test example, not a production pool configuration. When using a connection pool, size it with enough connections for concurrent transactions; a pool of size one can inadvertently serialize concurrency tests.

Do not annotate this test class with `@Transactional`. Default test transactions typically roll back after each test; that hides commit paths, forces calls into the same transaction, and fails to mirror independent requests. Spring test transactions are bound to the current thread, so worker threads do not automatically join the test thread's transaction. See [Transaction Management in Spring TestContext](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

Each test uses a unique random tenant/actor to query and clean up only its own rows. Never run an unconditional `DELETE FROM confirmed_registration` in a suite running in parallel.

## 7. Integration Tests: Sequential, Concurrent, and Conflicting Payloads

The class below calls the real service and queries the real database. No mock repositories or mock services are used.

```java
package example.registration;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import example.registration.RegistrationService.Actor;
import example.registration.RegistrationService.Command;
import example.registration.RegistrationService.ConfirmationConflict;
import example.registration.RegistrationService.Receipt;

@SpringJUnitConfig(RegistrationJdbcTestConfig.class)
class RegistrationServiceIntegrationTest {

    @Autowired RegistrationService service;
    @Autowired JdbcTemplate jdbc;

    private final Actor actor = new Actor(UUID.randomUUID(), UUID.randomUUID());
    private final Command command = new Command("JAVA-TRACK", "learner@example.test");

    @BeforeEach
    void requireIndependentServiceTransactions() {
        assertFalse(TransactionSynchronizationManager.isActualTransactionActive());
    }

    @AfterEach
    void cleanOwnRows() {
        jdbc.update("""
                DELETE FROM confirmed_registration
                WHERE tenant_id = ? AND actor_id = ?
                """, actor.tenantId(), actor.actorId());
    }

    @Test
    void repeatedConfirmationReturnsTheCommittedResult() {
        UUID key = UUID.randomUUID();

        Receipt first = service.confirm(actor, key, command);
        Receipt second = service.confirm(actor, key, command);

        assertEquals(first.registrationId(), second.registrationId());
        assertEquals(1L, count(key));
        assertEquals(first.registrationId(), persistedId(key));
    }

    @Test
    void concurrentConfirmationCreatesOneRegistration() throws Exception {
        UUID key = UUID.randomUUID();
        CyclicBarrier start = new CyclicBarrier(2);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        Future<Receipt> first = null;
        Future<Receipt> second = null;
        try {
            first = workers.submit(() -> {
                start.await(5, TimeUnit.SECONDS);
                return service.confirm(actor, key, command);
            });
            second = workers.submit(() -> {
                start.await(5, TimeUnit.SECONDS);
                return service.confirm(actor, key, command);
            });

            Receipt a = first.get(10, TimeUnit.SECONDS);
            Receipt b = second.get(10, TimeUnit.SECONDS);

            assertEquals(a.registrationId(), b.registrationId());
            assertEquals(1L, count(key));
            assertEquals(a.registrationId(), persistedId(key));
        } finally {
            if (first != null) first.cancel(true);
            if (second != null) second.cancel(true);
            workers.shutdownNow();
            assertTrue(workers.awaitTermination(10, TimeUnit.SECONDS));
        }
    }

    @Test
    void changedPayloadWithSameKeyIsRejectedWithoutChangingTheRow() {
        UUID key = UUID.randomUUID();
        Receipt first = service.confirm(actor, key, command);

        assertThrows(ConfirmationConflict.class, () ->
                service.confirm(actor, key,
                        new Command("OTHER-TRACK", "other@example.test")));

        assertEquals(1L, count(key));
        assertEquals(first.registrationId(), persistedId(key));
        assertEquals("JAVA-TRACK", jdbc.queryForObject("""
                SELECT product_code FROM confirmed_registration
                WHERE tenant_id = ? AND actor_id = ? AND submission_id = ?
                """, String.class, actor.tenantId(), actor.actorId(), key));
        assertEquals("learner@example.test", jdbc.queryForObject("""
                SELECT contact_email FROM confirmed_registration
                WHERE tenant_id = ? AND actor_id = ? AND submission_id = ?
                """, String.class, actor.tenantId(), actor.actorId(), key));
    }

    @Test
    void independentSubmissionsAreNotCollapsedIntoOne() {
        UUID firstKey = UUID.randomUUID();
        UUID secondKey = UUID.randomUUID();

        Receipt first = service.confirm(actor, firstKey, command);
        Receipt second = service.confirm(actor, secondKey, command);

        assertNotEquals(first.registrationId(), second.registrationId());
        assertEquals(1L, count(firstKey));
        assertEquals(1L, count(secondKey));
    }

    private long count(UUID key) {
        return jdbc.queryForObject("""
                SELECT COUNT(*) FROM confirmed_registration
                WHERE tenant_id = ? AND actor_id = ? AND submission_id = ?
                """, Long.class, actor.tenantId(), actor.actorId(), key);
    }

    private UUID persistedId(UUID key) {
        return jdbc.queryForObject("""
                SELECT registration_id FROM confirmed_registration
                WHERE tenant_id = ? AND actor_id = ? AND submission_id = ?
                """, UUID.class, actor.tenantId(), actor.actorId(), key);
    }
}
```

### Interpreting the Strength of Concurrency Tests Accurately

The barrier releases both workers close together; each worker invokes the service proxy in its own transaction. Both `Future` results must succeed before evaluating row counts. Checking only `COUNT(*) = 1` could miss an unexpected error thrown by the second request.

A barrier at service entry does not deterministically prove both inserts collided right at the unique index. To verify deterministic lock contention schedules, add a test using a latch to hold one uncommitted transaction after writing, start the second transaction's confirmation, and then explicitly commit or roll back the first. Synchronize at concrete points instead of guessing timing with `sleep`.

Bounded timeouts help the suite catch deadlocks or leaked connections. Set connection and query timeouts appropriate to the test environment, and ensure workers terminate before data cleanup runs. Never use timeouts that abandon background threads and assume transactions and cleanup behave like the main test thread.

## 8. Two Mandatory Recovery Scenarios: Rollback and Lost Response

### 8.1. Rollback Must Allow Retrying

Add the field and corresponding imports to the test class:

```java
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

@Autowired PlatformTransactionManager transactionManager;
```

Add the following test and helper/nested class to `RegistrationServiceIntegrationTest`:

```java
@Test
void rollbackDoesNotLeaveACompletedSubmission() {
    UUID key = UUID.randomUUID();
    TransactionTemplate transaction = new TransactionTemplate(transactionManager);
    transaction.setIsolationLevel(TransactionDefinition.ISOLATION_READ_COMMITTED);

    assertThrows(ForcedRollback.class, () ->
            transaction.executeWithoutResult(status -> {
                service.confirm(actor, key, command);
                throw new ForcedRollback();
            }));

    assertEquals(0L, count(key));

    Receipt retry = service.confirm(actor, key, command);

    assertEquals(1L, count(key));
    assertEquals(retry.registrationId(), persistedId(key));
}

private static final class ForcedRollback extends RuntimeException {}
```

This test deliberately wraps execution in an outer transaction managed by `TransactionTemplate`. The service joins that transaction under default propagation; an exception is thrown after the service call and before commit to prove the row rolls back.

If your design uses a separate idempotency table, also verify no `"COMPLETED"` row remains for a rolled-back business operation. Never record idempotency locks inside an independent transaction that permanently blocks retries. A `REQUIRES_NEW` transaction has its own commit/rollback lifecycle independent of the outer transaction, as described in [Transaction Propagation guide](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html).

### 8.2. Lost Response After Commit Must Return the Same Result

Add the illustrative test and exception:

```java
@Test
void retryAfterCommittedResponseIsLostReturnsExistingRegistration() {
    UUID key = UUID.randomUUID();

    assertThrows(SimulatedResponseLoss.class, () -> {
        service.confirm(actor, key, command);
        // No outer transaction: service proxy already committed before returning.
        throw new SimulatedResponseLoss();
    });

    assertEquals(1L, count(key));
    UUID committedId = persistedId(key);

    Receipt retry = service.confirm(actor, key, command);

    assertEquals(committedId, retry.registrationId());
    assertEquals(1L, count(key));
}

private static final class SimulatedResponseLoss extends RuntimeException {}
```

This test simulates a caller failing to receive the result after the service already committed. It tests the service's recovery contract without simulating sockets, reverse proxies, or real Web Flow snapshot errors.

For deeper Web Flow integration testing, induce an error right at the boundary **after business commit yet before response/execution storage completes**, then replay the same intent. Final evidence remains the stable result ID and committed row count, even when the flow's response path changes.

## 9. Wiring the Service Contract into Web Flow's Confirmation State

The XML snippet below is an excerpt from a flow that already performed input and validation steps. `submissionId` was obtained from the current user's draft; `registrationForm.toCommand()` builds the command from the bound/validated model.

```xml
<view-state id="review"
            view="/WEB-INF/views/registration/review.jsp">
    <transition on="confirm" to="persistConfirmation"
                bind="false" validate="false"/>
</view-state>

<action-state id="persistConfirmation">
    <evaluate
        expression="registrationService.confirm(currentActor.require(), flowScope.submissionId, flowScope.registrationForm.toCommand())"
        result="flowScope.confirmation"/>
    <transition on="success" to="done"/>
</action-state>

<end-state id="done"/>
```

This is not a complete flow file; namespaces, model declarations, draft initialization, and error branches belong to the application configuration. The `currentActor` bean is provided by the application, not a built-in Web Flow variable with that name.

`bind="false"` and `validate="false"` fit only a review screen accepting no further edits whose model was already validated earlier. If the confirmation screen allows editing fields or has re-validation conditions, configure binding/validation accordingly. The service must still enforce business invariants independently of the UI.

Place confirmation actions in event-handling steps, avoiding write operations inside `on-render` where re-rendering a view can re-run them. Invoking POJO services via `evaluate`, capturing results, and transitioning states are standard Web Flow action mechanics. See [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html).

Submission ID lifecycle requirements:

- Present before the first confirm attempt.
- Unchanged across validation failures, Back/Refresh, or retries of the same request.
- Passed explicitly if a subflow participates in confirmation.
- Recoverable from the draft if the app supports recovery after an execution is lost.
- Replaced only when the server accepts a new business intent.

Keeping the key only in `requestScope` fails across multi-request journeys. Keeping it in `flowScope` works for the active execution, whereas recovering after session/flow expiry requires a durable link on the draft or business entity.

## 10. Testing Resubmitted Requests Through Spring MVC and Web Flow

The service tests above should be supplemented by targeted request scenarios. `MockMvc` runs through `DispatcherServlet` with mock Servlet APIs, verifying MVC configuration without a running server. See [MockMvc Overview](https://docs.spring.io/spring-framework/reference/testing/mockmvc/overview.html).

With Web Flow, the test context must contain real runtime components: flow registry, executor, handler mapping, `FlowHandlerAdapter`, service, and transaction manager. A slice containing only controllers or mock services fails to prove the flow's write path.

### 10.1. Scenario: Replaying the Same Confirmation Request

```text
1. Create a draft and log in as the test actor.
2. Open the flow, keeping the same session/cookie.
3. Complete input steps; capture the real review screen URL/key.
4. Confirm fixture reached review; database has no registration yet for submissionId.
5. Send POST confirm with review's execution key.
6. Verify success contract; query shows one record and capture registrationId.
7. Replay the exact confirm request captured in step 5.
8. Verify response for stale execution/key matches application policy.
9. Re-query: still one record, same registrationId and original payload.
```

Replaying the old request in step 7 differs from using the newest key returned in step 5. Know whether the test verifies replaying an old key, replaying a valid event, or retrying via a dedicated recovery path.

Never hardcode keys like `e1s1`; extract keys from actual responses/redirects/models per project config. Never blindly auto-follow every redirect and miss inspecting the POST result itself.

### 10.2. Assert the Response Too, Not Just Row Count

Once an execution has ended, stale requests might never invoke the service. The application may show a "journey already completed" message or navigate to an authorization-checked result page. Tests must verify the exact chosen policy.

There is no single universal HTTP status every Web Flow app must return on replay. Never accept arbitrary 4xx/5xx errors just because the database count stayed at one. An unexpected HTTP 500 is still an integration bug even if the constraint blocked duplicate data.

Conversely, if the second request is blocked before reaching the service, that test alone does not prove the service is idempotent. That is why you need both two-call service tests and request-replay tests.

### 10.3. Keep Requests Valid According to Test Goal

When testing anti-duplicate writes, requests need a valid session, principal, and CSRF token per config. In MockMvc with Spring Security, use `with(csrf())` on POSTs when CSRF is enabled. See [Testing with CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html).

A request rejected due to missing CSRF, unauthenticated user, or failed validation is poor evidence of duplicate prevention on valid confirmations. Keep those rejection paths in separate tests asserting zero records created.

## 11. Other Side Effects Also Need Separate Evidence

A registration might create audit rows, emails, events, or external system calls. `COUNT(*) = 1` in the registration table only proves no second registration exists; it does not prove other side effects ran only once.

| Side Effect | Appropriate Verification Evidence |
| --- | --- |
| Business record | Row count by logical key, ID, and committed payload |
| Audit record of successful confirmation | Business event count per registration/submission, distinct from per-attempt logs |
| Outbox event | One logical event written in the same transaction as registration |
| Consumer receiving duplicate events | Same event ID never re-applies completed side effects |
| External system call | Deduplication key passed consistently and retry outcome tested at integration boundary |

If adding an outbox to the sample design, only the branch actually creating the registration writes the business event, inside the same transaction. The replay branch returning the existing result creates no extra confirmation event.

An outbox event may still be published more than once if the publisher fails after sending but before marking sent. Consumers need appropriate deduplication policies. Never infer "exactly-once" guarantees for emails or external systems from a local database unique constraint.

Per-attempt audit trails may intentionally contain multiple rows. Distinguish "received a request" from "confirmed a registration" so assertions do not reject valid observability data.

## 12. Common Pitfalls and Practice Exercise

### Pitfalls That Turn Tests Green Without Proof

- Disabling the button only in JavaScript without testing direct duplicate HTTP requests.
- Generating a fresh submission ID on every retry, so tests no longer test the same intent.
- Using a mock service in a test intended to prove duplicate write protection.
- Counting `save` invocations without reading committed database rows.
- Asserting only one row after a concurrency test while ignoring exceptions in the other worker.
- Running two tasks on one thread or one connection and claiming concurrency was tested.
- Relying on `synchronized` in a service to protect multi-instance deployments.
- Catching all constraint errors and returning success without comparing logical key and payload.
- Using `ON CONFLICT DO UPDATE` to overwrite old payloads, letting replays mutate confirmed outcomes.
- Letting an outer test transaction hide commits or reading unflushed JPA state instead of real DB state.
- Testing only the active session while ignoring retries after execution/session expiry.

### Practice Exercise

Apply to a `details -> review -> persistConfirmation -> done` flow:

1. Define a stable submission ID and its actor scope.
2. Add a real unique constraint in a test database matching deployment type.
3. Run sequential, concurrent, conflicting-payload, and two-independent-intent tests.
4. Trigger a rollback before commit, confirm zero rows remain, and confirm retry creates one result.
5. Simulate a lost response after commit, and confirm retry returns the persisted ID.
6. Replay the confirm request via MVC/Web Flow with a valid session and token; check both HTTP response and database rows.
7. If using an outbox or external system, extend assertions to those side effects.

Done when the same confirmation intent produces one committed business result, every retry obeys an explicit contract, and independent requests still succeed. Proof rests in persisted data and tested recovery paths alongside state, event, and transition rules guiding users properly through the journey.
