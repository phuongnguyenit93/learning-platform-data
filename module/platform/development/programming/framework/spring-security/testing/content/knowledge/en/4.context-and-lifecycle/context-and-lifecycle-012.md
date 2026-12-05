# Keeping the SecurityContext Lifecycle Independent from Test Business Data

A test using `@WithMockUser(username = "lan")` may pass authorization, yet that does not automatically create an account for `lan` in the database. Conversely, a fixture may save accounts and reports successfully, yet a transaction rollback does not automatically remove `Authentication` from `SecurityContextHolder`. These two kinds of state serve different purposes and have separate lifecycle management mechanisms.

In the **SPRING_SECURITY_TESTING** module, this lesson belongs to the **Context and Lifecycle** chapter, focusing on keeping the `SecurityContext` lifecycle independent from the test's business data. Learners will distinguish contexts created by Spring Security Test from database entities, transaction rollbacks from security cleanup, and fixtures from non-transactional resources; then combine `@WithMockUser`, `@WithUserDetails`, `@BeforeEach`, `@AfterEach`, `@Transactional`, `@Sql`, and `MockMvc` to write reliable tests.

## 1. Two Distinct Lifecycles Within the Same Test

An integration test typically manages at least two groups of state:

- **Security state:** `Authentication`, principal, authorities, and `SecurityContext` attached to the test thread or request.
- **Business data:** user records, reports, orders, tenants, files, cache entries, or resources created by the test.

Each group has its own owner:

| State | Managing component | Typical lifecycle end |
| --- | --- | --- |
| Context created by `@WithMockUser`/`@WithUserDetails` | `WithSecurityContextTestExecutionListener` | Listener clears context after the test method |
| Test context set manually in code | Test code | `try/finally` or `@AfterEach` |
| Database rows inside a test transaction | Transaction manager / Spring Test | Rolled back after the test, unless configured to commit |
| Data created by `@Sql` | `SqlScriptsTestExecutionListener` with its transaction mode | Cleanup script or rollback depending on configuration |
| Files, messages, caches, or out-of-transaction services | Fixture/test code or integration utilities | Explicit delete/reset during cleanup |
| Session/HTTP request context | Security filter chain and repository | End of request, logout, or session expiration |

A common mistake is expecting one mechanism to do the other's job: expecting a transaction rollback to clear the security context, or expecting the security listener to delete user records from the database. Both assumptions are wrong.

## 2. How Is SecurityContext Created and Cleared?

When a test runs in Spring TestContext with `spring-security-test`, `WithSecurityContextTestExecutionListener` handles annotations such as `@WithMockUser`, `@WithAnonymousUser`, `@WithUserDetails`, and custom annotations meta-annotated with `@WithSecurityContext`.

With JUnit Jupiter, the general order is:

~~~text
Spring TestContext: beforeTestMethod
  ├─ TransactionalTestExecutionListener may start a test transaction
  └─ WithSecurityContextTestExecutionListener
       └─ builds SecurityContext from annotation (default TEST_METHOD)
JUnit Jupiter: @BeforeEach
JUnit Jupiter: @Test
JUnit Jupiter: @AfterEach
Spring TestContext: afterTestMethod
  ├─ WithSecurityContextTestExecutionListener clears context
  └─ TransactionalTestExecutionListener completes transaction
       └─ rolls back if the test is configured for rollback
~~~

The exact ordering among listeners depends on listener configuration and precedence; the diagram highlights the key milestones rather than asserting an absolute order for every custom callback. The two responsibilities remain independent: the security listener manages the context; the transaction listener manages the transaction.

Example test using an annotation:

~~~java
@Test
@WithMockUser(username = "lan", authorities = "report:read")
void readsReportAsLan() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.getName()).isEqualTo("lan");
}
~~~

The listener sets the context for the test and clears it according to its lifecycle. You do not need to add an `@AfterEach` just to call `SecurityContextHolder.clearContext()` for an ordinary `@WithMockUser` test. If test code manually overrides the context, make it clear which layer owns the new state and clean it up accordingly.

## 3. @WithMockUser Does Not Create Database Entities

`@WithMockUser` creates a mock principal based on the annotation attributes. The principal is typically a Spring Security `User` object, not an application-defined `AppUser` or `Account` entity.

Example:

~~~java
@Test
@WithMockUser(username = "lan", roles = "READER")
void authenticationHasLanButDatabaseMayNot() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.getName()).isEqualTo("lan");
    assertThat(authentication.getPrincipal())
            .isInstanceOf(org.springframework.security.core.userdetails.User.class);
}
~~~

This test does not invoke any repository and inserts no rows. If a service merely reads `authentication.getName()` and uses that string as a lookup parameter, the test may work without a user record. However, if the service must load an entity, check account status, inspect tenant membership, or verify ownership, the business fixture must be created separately.

~~~java
@Service
class ReportService {

    private final AccountRepository accounts;
    private final ReportRepository reports;

    ReportService(AccountRepository accounts, ReportRepository reports) {
        this.accounts = accounts;
        this.reports = reports;
    }

    @PreAuthorize("hasAuthority('report:read')")
    public Report readOwnReport(String reportId) {
        String username = SecurityContextHolder.getContext()
                .getAuthentication().getName();

        Account account = accounts.findByUsername(username)
                .orElseThrow();

        return reports.findByOwnerAndId(account, reportId)
                .orElseThrow();
    }
}
~~~

In this case, `@WithMockUser(username = "lan")` only supplies the principal name and authority. The test must also create the `lan` account and a report owned by that account. Otherwise, the test can fail with `NoSuchElementException` or a domain error even though authorization permitted the call.

## 4. Creating Separate Business Fixtures with @Transactional

When test data lives in a transactional database, `@Transactional` on the test class or method is usually a convenient way to roll back data after each test.

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Transactional
class ReportAuthorizationIntegrationTest {

    @Autowired
    AccountRepository accounts;

    @Autowired
    ReportRepository reports;

    @Autowired
    ReportService reportService;

    @BeforeEach
    void createBusinessFixture() {
        Account lan = accounts.save(new Account("lan", true));
        reports.save(new Report("report-1", lan, "Quarterly summary"));
    }

    @Test
    @WithMockUser(username = "lan", authorities = "report:read")
    void readerCanReadOwnReport() {
        Report report = reportService.readOwnReport("report-1");

        assertThat(report.getOwner().getUsername()).isEqualTo("lan");
    }
}
~~~

This example assumes the application's entities and repositories have matching constructors and methods. `@Transactional` starts a test transaction; data created in `@BeforeEach` and repository calls inside the service participate in that transaction when using the same transaction manager. By default, the test transaction rolls back when finished.

Crucial points:

- Rollback reverts database changes belonging to that transaction.
- Rollback does not call `SecurityContextHolder.clearContext()`.
- The security listener does not delete accounts or reports from the database.
- If code opens a separate transaction, uses `REQUIRES_NEW`, calls an external service, or writes over another connection, the test transaction rollback may not revert those changes.

There is no need to both roll back a transaction and manually delete the same record in `@AfterEach` if both target the same data. Pick one clear cleanup owner to avoid deleting the wrong data or introducing order dependencies.

## 5. Mock Principals vs. UserDetails from Application Data

When a service only needs a username and authorities, `@WithMockUser` is usually sufficient. When a test needs the principal returned by the application's `UserDetailsService`, use `@WithUserDetails`.

~~~java
@Test
@WithUserDetails(
        value = "lan",
        userDetailsServiceBeanName = "accountDetailsService"
)
void principalComesFromApplicationUserDetailsService() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.getName()).isEqualTo("lan");
    assertThat(authentication.getPrincipal())
            .isInstanceOf(AccountUserDetails.class);
}
~~~

`@WithUserDetails` calls `UserDetailsService` to load the user at the moment the listener builds the context. It does not insert database records and does not perform form login or password authentication. The user data must already exist before the factory runs.

If the account is created inside `@BeforeEach`, the default `setupBefore = TEST_METHOD` may be too early because the listener loads the user in `beforeTestMethod`, before JUnit's `@BeforeEach`. You can defer context creation:

~~~java
@Test
@WithUserDetails(
        value = "lan",
        userDetailsServiceBeanName = "accountDetailsService",
        setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void loadsUserAfterBeforeEachCreatesFixture() {
    assertThat(SecurityContextHolder.getContext()
            .getAuthentication().getName()).isEqualTo("lan");
}
~~~

With `TEST_EXECUTION`, the listener builds the context after `@BeforeEach` and before the `@Test` body. Use this mode when the factory depends on fixtures created in setup. If the user is already pre-seeded before the test method starts, keeping the default is simpler.

## 6. Separating Context Cleanup from Database Cleanup

Cleanup responsibilities can be categorized by resource type:

| Resource created by the test | Appropriate cleanup | What not to expect |
| --- | --- | --- |
| Manually set `SecurityContextHolder` | `SecurityContextHolder.clearContext()` in `finally` or `@AfterEach` | Transaction rollback automatically clearing ThreadLocal |
| `TestSecurityContextHolder` | `TestSecurityContextHolder.clearContext()` | Clearing only the security holder clearing the test holder |
| Database rows inside a test transaction | Transaction rollback | Security listener deleting records |
| Database rows outside a transaction | Explicit script/repository cleanup | Another transaction's rollback reverting them |
| Temporary files | Delete files in `@AfterEach` or resource helper | Database rollback deleting files |
| Cache / message broker / external API | Delete keys, purge queues, or use test namespaces | Database rollback reverting external services |
| Test-created executor/tasks | Shut down executor and await task completion | Context listener shutting down workers |

Example test that sets a context manually and creates a temporary file:

~~~java
class ManualContextAndFileTest {

    private Path temporaryFile;

    @BeforeEach
    void setUp() throws IOException {
        temporaryFile = Files.createTempFile("report-test-", ".txt");

        Authentication authentication =
                new UsernamePasswordAuthenticationToken(
                        "lan", "N/A",
                        AuthorityUtils.createAuthorityList("report:read"));

        TestSecurityContextHolder.setAuthentication(authentication);
    }

    @Test
    void processesReportForCurrentUser() {
        // Invoke service with principal "lan" and the temporary file.
    }

    @AfterEach
    void tearDown() throws IOException {
        try {
            TestSecurityContextHolder.clearContext();
        } finally {
            if (temporaryFile != null) {
                Files.deleteIfExists(temporaryFile);
            }
        }
    }
}
~~~

In this example, the test owns both the test context and the file. `finally` ensures file deletion is attempted even if context cleanup throws an exception. In real projects, JUnit's `@TempDir` can manage temporary directories automatically; the principle remains that files and security contexts have two separate cleanup mechanisms.

If you only use `@WithMockUser` without modifying the context, let the security listener handle cleanup. If the test manually calls `TestSecurityContextHolder.setAuthentication(...)`, call `TestSecurityContextHolder.clearContext()` because it clears both the test holder and the security holder. If you only called `SecurityContextHolder.setContext(...)`, the matching cleanup is `SecurityContextHolder.clearContext()`.

## 7. @Sql and Database Fixtures

`@Sql` runs SQL scripts before or after a test. It fits well when a fixture spans multiple tables or requires well-structured seed data.

~~~java
@SpringBootTest
@Transactional
@Sql(
    scripts = "/sql/report-fixture.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class SqlFixtureSecurityTest {

    @Test
    @WithMockUser(username = "lan", authorities = "report:read")
    void readsSeededReport() {
        // SQL data is ready; security listener supplies principal "lan".
    }
}
~~~

SQL scripts and security annotations serve two separate purposes: `@Sql` prepares the database; `@WithMockUser` prepares the test identity. With `@Transactional`, the script can join the test transaction depending on the configured transaction mode. If the script runs standalone or uses a separate transaction, the data may not roll back with the test.

A post-test cleanup script can also be used:

~~~java
@Sql(
    scripts = "/sql/cleanup-report-fixture.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD
)
~~~

If you already use transaction rollback and the script runs in the same transaction, an extra cleanup script may be unnecessary. Conversely, if data is committed or created outside the transaction, explicit cleanup is required. Check `@Sql`'s transaction mode rather than assuming every script always runs in the same transaction.

## 8. Do Not Use @DirtiesContext as a Catch-All Cleanup Mechanism

`@DirtiesContext` marks the Spring `ApplicationContext` to be closed and evicted from the test context cache. It is not a general-purpose tool for:

- Rolling back database rows.
- Deleting files or cache entries.
- Stopping executors created by tests.
- Clearing `SecurityContextHolder` across all worker threads.
- Removing sessions or tokens created in external systems.

Use `@DirtiesContext` only when a test genuinely mutates `ApplicationContext` state so it can no longer be safely reused. For the security context, use the listener or the proper clear API. For databases, use transaction rollback or fixture cleanup. For external resources, clean up using that resource's API.

## 9. Example Combining MockMvc, Business Data, and Context

An HTTP test may need both a mocked user and a database fixture. Prepare the two parts separately:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class ReportEndpointFixtureTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    AccountRepository accounts;

    @Autowired
    ReportRepository reports;

    @BeforeEach
    void seedReport() {
        Account lan = accounts.save(new Account("lan", true));
        accounts.save(new Account("mai", true));
        reports.save(new Report("r-100", lan, "Test report"));
    }

    @Test
    @WithMockUser(username = "lan", authorities = "report:read")
    void readerCanReadExistingBusinessRecord() throws Exception {
        mockMvc.perform(get("/api/reports/r-100"))
                .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "mai", authorities = "report:read")
    void anotherUserCannotReadLansPrivateReport() throws Exception {
        mockMvc.perform(get("/api/reports/r-100"))
                .andExpect(status().isForbidden());
    }
}
~~~

This example assumes the endpoint checks report ownership and returns `403` when the principal is not the owner. Account/report rows are created inside the test transaction; the security listener supplies the principal for each test method. When the test finishes, the transaction rolls back the data and the listener clears the context. Neither cleanup depends on the other.

If endpoints require CSRF only on state-changing requests like POST/PUT/DELETE, there is no need to add `csrf()` on GET. When testing POST, include `.with(csrf())` for valid cases and keep a missing-token case to verify CSRF protection.

## 10. Business Data and Principal Need Not Share the Same Type

One test design mistake is comparing `authentication.getPrincipal()` directly against a database entity:

~~~java
assertThat(authentication.getPrincipal()).isEqualTo(accountEntity);
~~~

With `@WithMockUser`, the principal is usually the default `UserDetails`, not the `Account` entity. If the application requires a custom principal, use `@WithUserDetails` with a `UserDetailsService` returning that custom principal, or write a custom annotation/factory based on `@WithSecurityContext`.

A better expression when linking only by username:

~~~java
assertThat(authentication.getName()).isEqualTo(accountEntity.getUsername());
~~~

If business logic needs a tenant ID, account ID, or dynamic permissions from the database, create the matching fixture and let the service load it via a repository or use a structured custom principal. Avoid stuffing mutable database entities directly into a mocked authentication unless the test specifically requires it.

## 11. Threads, Async Execution, and Out-of-Transaction Data

In Servlet applications, `SecurityContextHolder` is bound to the thread by default. Test transactions are also typically bound to the test execution thread. When a test submits a task to an executor:

- The security context does not automatically propagate to the worker unless a security-context propagation mechanism is used.
- The test transaction does not automatically propagate to the worker thread.
- The worker may execute after the test transaction has already rolled back.
- Files/caches/messages created by the worker may remain after the test unless cleaned up.

If you need to test asynchronous tasks, await task completion before the test ends, use `DelegatingSecurityContextExecutorService` or a corresponding wrapper for the security context, and design separate transaction handling for the worker. Do not assume the test thread's transaction rollback will undo operations committed by a worker in another transaction.

For parallel tests, give fixture data unique identifiers or isolated namespaces. Do not share a mutable `SecurityContext` across tests, and avoid hard-coding static usernames if parallel database tests could hit unique constraint conflicts.

## 12. Lifecycle Troubleshooting Table

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `@WithMockUser` runs yet the service cannot find the account | Annotation does not create database entities | Seed the account in the fixture or use `@WithUserDetails` |
| Database rolled back yet the next test still reads the old user | Security context is not part of the transaction | Check the listener or clear the right holder if set manually |
| Security context is cleared yet the record remains | Data was committed or created outside the test transaction | Use transaction rollback or explicit database cleanup |
| `@WithUserDetails` cannot find the user created in `@BeforeEach` | Factory ran under `TEST_METHOD` before setup | Use `setupBefore = TEST_EXECUTION` or seed the user earlier |
| Files or caches remain after the test | Transaction rollback does not manage those resources | Use `@TempDir`, `@AfterEach`, or service cleanup |
| Test passes alone, fails in suite | Shared data or uncleaned manual context | Isolate fixtures, clear holders, avoid static state |
| `@DirtiesContext` does not clear test data | Annotation only manages `ApplicationContext` | Use transaction/script/repository cleanup |
| Async worker does not see the principal | `SecurityContext` was not propagated across threads | Use `DelegatingSecurityContext` wrappers |
| Data written by async worker is not rolled back | Worker ran in another thread/transaction | Manage worker transactions and cleanup explicitly |

## 13. Process for Designing a Test with Clear Lifecycles

Before writing a test, clarify:

1. **Identity:** use `@WithMockUser`, `@WithUserDetails`, or manually created authentication?
2. **Business data:** does the test need real accounts/reports/entities, or only a principal and authorities?
3. **Fixture setup:** is data created by `@BeforeEach`, `@Sql`, a factory, or a fixture builder?
4. **Transactions:** does the data live inside a test transaction and get rolled back?
5. **Security cleanup:** managed by the listener, or manually set and needing explicit clearing?
6. **External resources:** which files/caches/messages/executors require dedicated cleanup?
7. **Parallelism:** could fixtures collide when multiple tests run concurrently?

A well-designed test has a clear starting point, isolated data, an explicit identity, and an end point that cleans up every resource it owns. You do not need a single cleanup mechanism for everything; choose the right mechanism for each kind of state the test creates.

## 14. Practice Exercise

Create `ReportService.readOwnReport(reportId)` requiring authority `report:read` and verifying report ownership:

1. Write a test using `@WithMockUser(username = "lan", authorities = "report:read")` without seeding an account. Observe how the service fails while loading the entity even though authorization succeeded.
2. Add account `lan` and a report owned by that account in `@BeforeEach`. Use `@Transactional` to roll back data after the test.
3. Write a second test using principal `mai` trying to read `lan`'s report; verify the ownership policy denies access.
4. Switch to `@WithUserDetails` so the principal is loaded via `UserDetailsService`; compare the principal against a custom principal/entity.
5. Create a test using `@Sql` to seed data and verify how the transaction mode affects cleanup.
6. Create a temporary file or cache key in a test; verify database rollback does not remove that resource and add dedicated cleanup.
7. Set context manually with `TestSecurityContextHolder` and clear it with `TestSecurityContextHolder.clearContext()`; try calling only `SecurityContextHolder.clearContext()` and explain the leftover test holder state.
8. If using an executor, await worker completion, propagate the security context intentionally, and clean up resources created by the worker.

The outcome should prove two separate things: **whether the current user is permitted by authorization, and whether the business data required by the action exists within the test's lifecycle.** Then identify which mechanism clears the context and which mechanism rolls back or deletes the fixture. Separating these two lifecycles makes tests far less order-dependent and much easier to diagnose.

## References

- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security API — WithSecurityContextTestExecutionListener](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithSecurityContextTestExecutionListener.html)
- [Spring Security API — TestSecurityContextHolder](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/TestSecurityContextHolder.html)
- [Spring Security — SecurityContextHolder](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework — Executing SQL Scripts](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/executing-sql.html)
- [Spring Framework — @TestExecutionListeners](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tel-config.html)
