# Choosing Test Data and Cleaning Up State After Each Case

A Spring Web Flow integration test case can pass in isolation yet fail when run as part of the full suite. The cause usually lies in shared state: leftover drafts in the database, lingering flow executions in the session, reused login cookies, or service stubs holding failure settings from a prior case.

Within the **Integration Testing** chapter of the **SPRING_WEB_FLOW** module, this lesson presents how to select meaningful data and manage its entire lifecycle. The goal is to test journeys across states, events, transitions, and subflows with realistic form binding, validation, scopes, and sessions while keeping every test case independent and repeatable.

## 1. Start with State Scope, Not Just a Single Record

An order entry and confirmation journey can touch many stateful stores:

| State Store | Example | Isolation and Cleanup Approach |
| --- | --- | --- |
| Database | Accounts, drafts, orders, order lines | Create per-case owned data; delete along ownership relations |
| HTTP session | Login and configured flow repository | Fresh session per case; invalidate session when finished |
| Flow execution | Flow scope, view scope, snapshots | Never reuse execution keys across cases |
| Conversation/subflow | Shared data across parent/child journeys | Create new executions; check outputs and corresponding lifecycles |
| Client | Cookies, local storage, old execution URLs | Fresh client or browser context; discard stale session data |
| Stateful cache or singleton | Inventory, pricing, counters | Use distinct keys or reset only the test's own slice |
| External service stub/mock | Timeout scripts, request history | Clear scripts and history scoped to the case |
| Background jobs, messages, files | Outbox, fake emails, file uploads | Distinct IDs; wait for completion or controlled cancel then clean up |

Deleting a draft in the database does not make the DTO held in `flowScope` vanish. Conversely, ending a flow does not delete a committed order. Both kinds of state must be managed separately.

With typical session-based repository configs, executions attach to the user session; execution and snapshot limits can also affect tests spawning multiple flows. Check your real config instead of assuming every repository shares the same storage mechanics. See the Flow Execution Repository section in [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html).

## 2. Choose Minimal Data Sufficient to Prove Behavior

A good fixture contains just enough data to walk the branch under test. You do not need to load a giant copy of production data merely to test a confirm button.

For instance, for an ordering flow, data might include:

- One account owning the draft.
- One draft with deterministic quantity and status.
- One product or base price list created by stable migrations/seeds.
- An inventory or payment service response matching the scenario.

Shared data should consist only of rarely changing reference data that tests never mutate, such as country codes. Drafts, orders, and inventory mutated by tests should belong exclusively to each case or a clearly isolated environment.

### Data Matrix by Scenario Type

| Scenario | Selected Data | What to Observe |
| --- | --- | --- |
| Success | Valid draft, orderable product | Flow completes; exact expected order created |
| Validation | Quantity 0 or empty required field | No order created; form and messages match |
| Binding | String unconvertible to number | Rejected input remains displayed for editing |
| Go back | Entered draft, then modify one attribute | Confirmation uses the updated value |
| Cancel | Draft on a cancellable screen | No side effects outside cancel contract |
| Business rejection | Inventory/price rule no longer satisfied | Does not report success; editable data retained |
| Unknown outcome | Stable request key, service returns timeout | Correlation key preserved; no automatic duplicate send |
| Cross-owner | Two accounts and two distinct drafts | Neither accesses nor updates the other's draft |
| Expired session | Existing draft and old session | Does not silently continue using stale execution |

For binding, pass raw values into the request or interact with the form. Assigning an integer directly onto a DTO and firing an event only tests behavior with an already converted model, not the data converter.

With `LANG=vi`, include cases where the UI displays Vietnamese messages and formatting per configured locale. Do not assume decimal separators or date formats just because the lesson is written in Vietnamese; that contract belongs to the application's formatters and locale settings.

## 3. Keep Data Deterministic; Randomize Only Identifiers

You can generate a unique UUID for each case's account and draft. Business-meaningful values should stay fixed so failures are easy to explain.

```text
customerId: per-case unique UUID
   draftId: per-case unique UUID
     email: it-<customerId>@example.invalid
  quantity: 2
    status: EDITING
business time: 2026-11-01T03:00:00Z, if the scenario tests time rules
```

Random quantities, expiration dates read directly from the wall clock, or arbitrary record names easily make tests flaky. For time-dependent logic, prefer injecting a controllable `Clock` into services and pinning it in relevant tests.

When testing expired quotes, choose data clearly straddling both sides of the boundary. For example, with an expiration rule at `expiresAt`, test just before expiration and right at expiration per contract, rather than sleeping until a live price expires.

### Anti-Duplicate Keys Must Have Their Own Lifecycle

A test case ID and an idempotency key do not have to be the same value. One case may simulate two ordering intents, each with its own key. Conversely, retries of the same intent must reuse the exact same key to test duplicate prevention.

Never generate a fresh key on every submit in a recovery test and then claim idempotency works. Test data must preserve the true relationship between the initial request and retried requests.

### Never Depend on Specific Sequential Generated IDs

Do not expect a new order to always get ID `1` or reset sequences just to pass that assertion. Capture the ID returned by the fixture or service and query by the case's owner or business key.

Likewise, avoid `select count(*) from purchase_order` on a database shared by multiple cases. The right question is usually "how many orders belong to this case's account or request?".

## 4. Choose Transaction Strategy Based on How Tests Call the App

Integration tests can run in several environment styles, with different transaction boundaries.

| Test Style | Usable Assumption | What Must Be Verified |
| --- | --- | --- |
| Synchronous service call in test-managed transaction | Operations join a transaction rollable at case end | Right transaction manager, thread, and propagation |
| Synchronous MockMvc | Request usually executes on the test calling thread | Are there async dispatches, independent transactions, or multiple datasources? |
| HTTP against a live running server | Client and server have separate threads/transactions | Needs committed seeds and cleanup of server-committed data |
| Background jobs or message consumers | Work can continue outside the test call | Must manage both job completion and generated data |

Spring binds test-managed transactions to the current thread. Switching threads or using independent propagation can put operations outside the transaction the test rolls back. In particular, test-runner timeouts executing tests on another thread can break this assumption. See [Transaction Management in Spring TestContext](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

With `@SpringBootTest(webEnvironment = RANDOM_PORT)` or `DEFINED_PORT`, HTTP requests run on server threads; server-side transactions do not automatically roll back with the test method's transaction. This boundary is noted in [Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html).

### Two Symmetric Common Pitfalls

**Uncommitted seed:** the test inserts a draft inside its own transaction, then calls the live server. Server requests may not see the draft because the seed transaction never committed.

**Cleanup thought complete yet rolled back:** teardown deletes orders inside the test's transaction, and then the framework rolls that transaction back. Server-committed data stays behind because the delete never committed independently.

For cases observing committed data, a clear strategy is: seed in a separate committed transaction, run the journey, assert data, and clean up in a separate committed transaction. Never mix this strategy with expecting "everything rolls back automatically" in the same case.

## 5. Example Fixture with Explicit Ownership

The example below illustrates a PostgreSQL schema of a test application:

| Table | Relevant Columns |
| --- | --- |
| `customer_account` | `id` UUID, `email` |
| `order_draft` | `id` UUID, `customer_id`, `quantity`, `status` |
| `purchase_order` | `id`, `customer_id` |
| `purchase_order_line` | `id`, `order_id` |

Table names and relationships are examples, not a schema provided by Spring Web Flow. Every order created during a case is assumed linked to the fixture's `customerId`; if the system writes additional tables, include them in the cleanup contract.

The Java snippet uses text blocks, suitable for Java 17 and newer. `JdbcTemplate` and `PlatformTransactionManager` must manage the same test datasource being seeded/cleaned. With multiple datasources, select beans with appropriate qualifiers.

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

public final class CheckoutFixture implements AutoCloseable {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate independentTx;
    private final UUID customerId = UUID.randomUUID();
    private final UUID draftId = UUID.randomUUID();

    public CheckoutFixture(JdbcTemplate jdbc,
                           PlatformTransactionManager transactionManager) {
        this.jdbc = jdbc;
        this.independentTx = new TransactionTemplate(transactionManager);
        this.independentTx.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    public UUID customerId() {
        return customerId;
    }

    public UUID draftId() {
        return draftId;
    }

    public void seed() {
        independentTx.executeWithoutResult(status -> {
            jdbc.update("""
                    insert into customer_account(id, email)
                    values (?, ?)
                    """, customerId, "it-" + customerId + "@example.invalid");

            jdbc.update("""
                    insert into order_draft(id, customer_id, quantity, status)
                    values (?, ?, ?, ?)
                    """, draftId, customerId, 2, "EDITING");
        });
    }

    public int countOrders() {
        Integer count = jdbc.queryForObject("""
                select count(*) from purchase_order where customer_id = ?
                """, Integer.class, customerId);
        return count == null ? 0 : count;
    }

    @Override
    public void close() {
        independentTx.executeWithoutResult(status -> {
            jdbc.update("""
                    delete from purchase_order_line
                    where order_id in (
                        select id from purchase_order where customer_id = ?
                    )
                    """, customerId);

            jdbc.update("delete from purchase_order where customer_id = ?",
                    customerId);
            jdbc.update("delete from order_draft where customer_id = ?",
                    customerId);
            jdbc.update("delete from customer_account where id = ?",
                    customerId);
        });
    }
}
```

`TransactionTemplate` manages the callback's transaction lifecycle and lets you configure propagation; see [TransactionTemplate API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionTemplate.html). Here, a successful seed commits before returning; cleanup also commits independently once the callback completes.

Never wrap an entire HTTP journey in an outer transaction and then use `REQUIRES_NEW` as a cure-all. Long transactions hold locks and block independent operations. This sample fixture is designed for tests without an outer transaction spanning the whole test method.

### Key Properties of Cleanup

- Delete child tables before parent tables along foreign-key relationships.
- Delete only data owned by the case's dedicated account.
- Calling `close()` again after data is already gone remains valid; a `DELETE` matching 0 rows succeeds cleanly.
- Never swallow SQL exceptions: cleanup failures must surface in test results.
- Seed rows inside a single transaction so a mid-seed error rolls back the callback's seed work.

`countOrders()` is meaningful only when it reads the state under observation. If an outer holder keeps a transaction with an older snapshot or unflushed ORM state, pick an appropriate read boundary; never assume every query sees the latest committed results automatically.

This fixture does not yet manage caches, messages, outboxes, or background jobs. Do not use it to conclude all application state has been cleaned.

## 6. Pairing Fixtures with Session Lifecycles in MVC Integration Tests

A Web Flow test requires real wiring for handler mappings, handler adapters, flow registries, executors, and corresponding view infrastructure. MockMvc built from `WebApplicationContext` is well suited to testing the loaded MVC configuration; setting up a single standalone controller does not bring Web Flow configuration along automatically. See [Configuring MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc/hamcrest/setup.html).

The skeleton below uses JUnit Jupiter. `CheckoutIntegrationTestConfig` is an application-provided configuration containing MVC/Web Flow and the test datasource; it is not a built-in Spring class.

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.junit.jupiter.web.SpringJUnitWebConfig;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.web.context.WebApplicationContext;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringJUnitWebConfig(CheckoutIntegrationTestConfig.class)
@ActiveProfiles("test")
class CheckoutIntegrationTests {
    @Autowired WebApplicationContext applicationContext;
    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactionManager;

    private CheckoutFixture fixture;
    private MockHttpSession session;
    private MockMvc mvc;

    @BeforeEach
    void prepare() {
        fixture = new CheckoutFixture(jdbc, transactionManager);
        fixture.seed();
        session = new MockHttpSession(applicationContext.getServletContext());
        mvc = MockMvcBuilders.webAppContextSetup(applicationContext).build();
    }

    @Test
    void startsCheckoutFromOwnDraft() throws Exception {
        // Assumes application contract: launching flow returns redirect
        // to execution URL and authentication is configured appropriately.
        MvcResult result = mvc.perform(get("/orders/checkout")
                        .session(session)
                        .param("draftId", fixture.draftId().toString()))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        String executionUrl = result.getResponse().getRedirectedUrl();
        assertNotNull(executionUrl);
        assertTrue(executionUrl.contains("execution="));
        assertEquals(0, fixture.countOrders());
    }

    @AfterEach
    void cleanUp() {
        try {
            if (session != null && !session.isInvalid()) {
                session.invalidate();
            }
        } finally {
            if (fixture != null) {
                fixture.close();
            }
        }
    }
}
```

This is an illustrative skeleton for an app following the path and redirect conventions noted in the comment. If the app renders directly, uses different URL rewriting, or requires login, adapt requests and assertions to the real contract. Never treat checking the substring `execution=` as a strong enough assertion for the entire screen.

In follow-up steps, extract the URL/key from the real response and keep the same session within the test case; never hardcode `e1s1`. If authentication rotates the session or a response creates a new session, track the active session so teardown invalidates the right instance.

MockMvc must attach the corresponding security filters and integration if test scope includes Spring Security. Never skip CSRF or login and call that a complete test of a protected journey.

### Why Clean Up Session Before Database in the Example?

The example assumes synchronous requests finished and no background jobs are running. Invalidating the session stops reuse of session state before deleting the case's owned database records. `finally` guarantees database cleanup still attempts to run even if session invalidation throws an error.

`MockHttpSession.invalidate()` invalidates the session; its API and state-checking methods are documented in [MockHttpSession](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/mock/web/MockHttpSession.html). If the app's flow repository or session store uses an external store, verify expiration/eviction behavior in that store; a mock session does not prove how Redis or a real servlet container behaves.

With session destruction listeners or externally stored session data, cleanup order may need adjustment per application contract. The principle is preventing active work from writing back into data that was just deleted.

## 7. With Real HTTP and Browsers, Create Isolated Client Scopes

Against a real server, the client cannot directly call `invalidate()` on a server session like `MockHttpSession`. Distinguish:

- Clearing cookies client-side stops the next step from sending that cookie, yet does not immediately destroy the server session.
- Logout only destroys the session if the application is configured per that contract; verify real effect.
- Ending a flow cleans up execution state per config, yet may still leave the login session and business data intact.

Use a dedicated client/cookie jar or browser context per case. If you use one browser context to test multiple tabs in one session, make that an intentional scenario rather than an accident of shared fixtures.

Against an isolated test server, manage session lifecycles via designed test hooks, timeouts, or scoped environment teardown. Never merely drop cookies and conclude the server-side repository is clean.

An execution key identifies a single execution instance, not reusable sample data across tests. When testing an expired execution, generate the key inside that exact case, expire it per scenario, and inspect the response.

## 8. Choosing Among Rollback, SQL Scripts, and Ephemeral Environments

No single cleanup technique fits every test level.

| Technique | Best When | Limitations to Remember |
| --- | --- | --- |
| Test-managed transaction rollback | Synchronous tests sharing one transaction boundary | Does not automatically cover server threads, jobs, or independent transactions |
| Per-ID fixtures with conditional cleanup | Real HTTP/server commits, parallel execution | Must track all generated rows and ownership relations |
| `@Sql` before/after case | Fixed seeds easily expressed in SQL | Must pick the right transaction mode and listener ordering |
| Per-worker schema/database | Many cases mutating large datasets | Must manage migrations, creation cost, and worker lifecycle |
| Ephemeral database/container | Strict environment isolation needed | Sharing one instance across cases still requires per-case isolation |

You can use `@Sql` with setup scripts before test methods and cleanup scripts after test methods. When scripts need their own transaction, review `@SqlConfig(transactionMode = ISOLATED)` and transaction manager/datasource wiring. Never assume `AFTER_TEST_METHOD` alone guarantees every cleanup change committed as intended. See [Executing SQL Scripts in Spring TestContext](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/executing-sql.html).

Static scripts truncating whole tables are safe only when the database/schema exclusively belongs to the scope being cleaned and no other case accesses it. With shared databases, prefer owned-ID predicates or separate schemas to avoid breaking parallel cases.

### `@DirtiesContext` Is Not a Data-Deletion Command

`@DirtiesContext` evicts the modified `ApplicationContext` from cache and closes it for rebuild next time. It does not automatically wipe external databases, external session stores, or message queues. Use it when a test dirtied context/singleton state without another clean reset hook, per [@DirtiesContext docs](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html).

Never tear down and rebuild the entire Spring context on every test just to compensate for fixtures lacking clear ownership. That wastes time and still leaves committed rows sitting in external stores.

## 9. Cleaning Asynchronous State and Handling Failing Cases

A typical order for a case involving background work is:

1. Capture necessary case evidence: responses, correlation keys, and relevant records.
2. Wait for the case's background jobs to reach completion, or cancel via application-supported hooks.
3. End session/execution reusability per configuration.
4. Clean up external resources, caches, and records along dependency order.
5. Verify clean state appropriate to the case's scope.

Never use `Thread.sleep(5000)` as proof all work finished. Wait for an observable condition with a bounded timeout, such as job status, processed message count, or completion event.

If a job keeps running after cleanup, it might recreate deleted rows or crash because parent rows vanished. That is a job lifecycle management bug, not merely a bad SQL delete.

### Failed Assertions Must Still Clean Up

Teardown must run even when assertions fail. Logging and ignoring cleanup errors makes subsequent cases hard to diagnose. The test framework should report both the original failure and cleanup errors; when writing custom wrappers, preserve cleanup errors as supplementary info rather than masking the primary failure.

When preserving evidence, capture responses, screenshots, or filtered data extracts before cleaning up. Never leave a dirty database behind as a default debugging strategy.

`@AfterEach` cannot guarantee execution if the process is killed or power fails. In long-lived environments, provide a way to identify orphaned test resources and sweep them by defined scope/age. Unique UUIDs prevent collisions; they do not reclaim leaked storage on their own.

## 10. Checking Whether Fixtures Are Sufficiently Independent

These symptoms indicate data or cleanup design needs review:

| Symptom | Cause to Investigate |
| --- | --- |
| Test passes only after another case runs | Depends on previous case's seed or login |
| Passes alone, fails unique key in suite | Shared ID/email or uncleaned old records |
| Request cannot see freshly seeded draft | Uncommitted seed, wrong datasource, or wrong tenant |
| Cleanup hits foreign-key violation | Missing child table or background job still writing rows |
| Test observes stale model | Reused session, execution, or client |
| Unexpected fluctuations in order counts | Global count query or unfinished background work |
| Fails when run in parallel | Global resets, shared cache keys, or shared stubs |
| Flow cancelled yet order still exists | Confusing execution lifecycle with committed business records |

When building the suite, verify these properties within scope: runs standalone, rerunnable, order-independent, and never deletes another case's data. Parallel execution is meaningful only when datasources, sessions, caches, and test doubles each have an isolation strategy.

## 11. Practice Exercise

Design fixtures for two cases of the same ordering flow:

1. The first case completes confirmation, verifies exactly one order belonging to the case's account, and cleans up the session and generated records.
2. The second case edits quantity, returns to the input screen, and cancels; verifies zero orders are created and none of the first case's data was reused.

Then extend with a two-user case: user A launches the flow using user B's draft. Data must include two clear owners and two clear session scopes; teardown must clean up both, even if the application rejects the request right away.

When reviewing your design, write down three answers: **who owns each piece of data, how long must it exist, and which component is responsible for cleaning it up**. These three answers keep test data serving the exact behavior under test while keeping Spring Web Flow integration cases independent and reproducible.
