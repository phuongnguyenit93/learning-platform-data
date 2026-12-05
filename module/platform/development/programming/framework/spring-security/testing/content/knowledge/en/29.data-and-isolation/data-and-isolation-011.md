# Choosing Between Data Reset and Creating a Fresh Context Based on the Isolation Boundary

In the **Data and Isolation** chapter of the **SPRING_SECURITY_TESTING** module, we verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. When using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, or mock JWT/OAuth2/OIDC to verify allowed or denied requests, a test is trustworthy only if its outcome **does not depend on whichever test ran before it**.

A classic bug: test A creates a report for tenant A, test B sends a request with tenant B's identity expecting `403` or `404`; yet test B passes only when run alone because tenant A's data was overwritten by an earlier test. Another bug: a test alters security configuration inside a singleton/cache and the next test sees stale roles, principals, or authorization outcomes. Both are **state leaks**, yet they cannot be solved the same way.

The core rule of this lesson is to **isolate at the exact layer that owns the state**. If the issue is purely database data, roll back or clean up the data; if the issue is session state, create independent sessions/requests; if the issue lies in a bean or configuration of a shared `ApplicationContext`, reset the relevant component or intentionally create a fresh context. `@DirtiesContext` is a useful tool, yet should not be the knee-jerk reaction to every failing test.

## 1. Four Commonly Confused State Boundaries

```mermaid
flowchart TD
    A["HTTP security test"] --> B["Request / Authentication / Session"]
    A --> C["Database data / transaction"]
    A --> D["Spring ApplicationContext / singleton / cache"]
    A --> E["External service / queue / file / token store"]
    B --> F["Fresh request or session; clear SecurityContext"]
    C --> G["Rollback or reset/seed data"]
    D --> H["Reset bean state or @DirtiesContext"]
    E --> I["Test doubles and dedicated resource cleanup"]
```

| Boundary | Example Mutated State | Typical Suitable Isolation | When Is It Insufficient? |
| --- | --- | --- | --- |
| **Request / identity** | Bearer header, `SecurityContext`, CSRF, session cookie, `MockHttpSession` | Build a fresh request, use per-test `mockUser()`/`jwt()`; never reuse sessions arbitrarily | When the app persists sessions or tokens outside the request |
| **Transaction / database** | Report rows, owner ID, tenant ID, permission tables | `@Transactional` rollback, `@Sql` seed/cleanup, controlled repository cleanup | When data commits in another transaction or another server thread |
| **Spring context** | Mutable singletons, bean caches, dynamic properties, mutated filter chain | Reset bean/cache or `@DirtiesContext` if context destruction is truly required | A fresh context does not automatically wipe an external database, queue, or file |
| **External system** | Mock HTTP server, Redis, message broker, object storage, OAuth2 test server | Dedicated fixture/namespace reset; clean side effects in that system | Spring rollback applies only to resources enlisted in that transaction |

**Selection mindset:** do not immediately ask "should I add `@DirtiesContext`?"; instead ask "which state let test B know test A just ran?". The answer determines the fix.

## 2. Why Does Spring Test Cache the `ApplicationContext`?

Spring Test commonly **caches and reuses the `ApplicationContext`** across tests sharing the same configuration cache key. This saves time booting the context, creating datasources, running auto-configuration, and building `SecurityFilterChain`.

For instance, two test classes with the same `@SpringBootTest`, profiles, and configuration can share one cached context. That is normal and usually worth keeping. Each `MockMvc` request can remain independent while beans inside the context remain **the same singleton instances**.

Elements that produce distinct cache keys include configuration classes, active profiles, property sources, context customizers, and certain other test settings. Switching `@ActiveProfiles("test")` to another profile can yield a separate context by cache key, yet **does not mean the real database or token store is automatically separated**.

```text
Test class A --------\
                      > ApplicationContext #1 --- Shared singletons/caches
Test class B --------/

Test class C (different config) --> ApplicationContext #2

External database / Redis / broker:
    May still be shared across both #1 and #2!
```

If a test modifies a table's contents, there is no need to reload the entire Spring context. If a test alters a bean's non-resettable state or mutates shared security configuration objects, a fresh context may fit—provided you understand the cost.

## 3. Decision Tree: Rollback, Data Reset, or Fresh Context?

```mermaid
flowchart TD
    A{"What state is leaking?"} -->|Only data inside test transaction| B["Use @Transactional rollback"]
    A -->|DB commits outside test transaction| C["Seed/cleanup via @Sql or dedicated fixtures"]
    A -->|Session / SecurityContext| D["Create fresh request/session; clear context"]
    A -->|Mutable singleton / cache| E{"Can it be safely reset?"}
    E -->|Yes| F["reset/clear bean in BeforeEach or AfterEach"]
    E -->|No| G["@DirtiesContext and rebuild context"]
    A -->|External service| H["Reset in test server / namespace / broker"]
    C --> I["Do not default to @DirtiesContext"]
    G --> J["Do not assume external DB is wiped"]
```

Two criteria guide the choice:

1. **Blast radius of change:** is the data confined to a single test, or does it affect whole beans, filter chains, or config keys?
2. **Actual transaction scope:** does code run on the same thread/transaction opened by Spring Test, or on a real servlet server, async executor, `REQUIRES_NEW`, or another data source?

Tests for **data-driven authorization** normally need precise seeding and database cleanup. Tests **mutating security configuration** or non-reversible singleton beans typically warrant a fresh context.

## 4. Use Rollback When All Operations Truly Share One Transaction

For direct repository/service tests, Spring Test supports test-managed transactions. When managed by a `PlatformTransactionManager` and not manually committed, the test transaction rolls back after each method:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest
class ReportRepositoryIsolationTest {

    @Autowired
    ReportRepository reports;

    @Test
    void queryReturnsOnlyDataForSelectedTenant() {
        ReportRecord a = reports.saveAndFlush(
                new ReportRecord("tenant-a", "alice", "Report A"));
        ReportRecord b = reports.saveAndFlush(
                new ReportRecord("tenant-b", "bob", "Report B"));

        assertThat(reports.findByIdAndTenantId(
                a.getId(), "tenant-a")).isPresent();
        assertThat(reports.findByIdAndTenantId(
                b.getId(), "tenant-a")).isEmpty();
    }
}
```

This example assumes `ReportRecord` is a JPA entity and `ReportRepository` defines `findByIdAndTenantId(Long id, String tenantId)`. `@DataJpaTest` defaults to transactional tests with rollback in typical configurations, so rows inserted in the test vanish once the test transaction ends.

### What Rollback Does Not Guarantee

- Code opening a new transaction via `REQUIRES_NEW` commits independently, outside the test transaction's rollback.
- Code calling external services or writing to queues/files outside the JPA transaction does not roll back automatically.
- When tests send HTTP via `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the server runs on another thread; the client test transaction does **not** wrap the server request transaction.
- `@Async` tasks, `CompletableFuture`, or self-managed workers can execute outside the test transaction.
- Some tests write data in lifecycle callbacks running before the test transaction opens; verify Spring Test callback rules.

Never just slap `@Transactional` onto a class and declare all side effects isolated. Identify the exact transaction containing each write.

## 5. When HTTP Tests Modify the Database: Explicit Seeding and Cleanup

For `MockMvc` tests making data-mutating requests, a straightforward approach is **seeding a fixed dataset and cleaning before/after each method**. You can use `@Sql` with inline `statements` right inside the test without creating extra SQL files.

The example assumes a `report_record(id, tenant_id, owner_id, title)` table and a `GET /api/tenants/{tenantId}/reports/{id}` endpoint enforcing role/scope checks and tenant-scoped data constraints:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.context.jdbc.SqlConfig;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Sql(
    statements = {
        "DELETE FROM report_record WHERE id IN (91001, 91002)",
        "INSERT INTO report_record (id, tenant_id, owner_id, title) "
            + "VALUES (91001, 'tenant-a', 'alice', 'A')",
        "INSERT INTO report_record (id, tenant_id, owner_id, title) "
            + "VALUES (91002, 'tenant-b', 'bob', 'B')"
    },
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
    config = @SqlConfig(transactionMode =
            SqlConfig.TransactionMode.ISOLATED)
)
@Sql(
    statements =
        "DELETE FROM report_record WHERE id IN (91001, 91002)",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD,
    config = @SqlConfig(transactionMode =
            SqlConfig.TransactionMode.ISOLATED)
)
class ReportTenantIsolationHttpTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void tenantA_readsOwnReport() throws Exception {
        mockMvc.perform(get("/api/tenants/tenant-a/reports/91001")
                .with(jwt().jwt(token -> token
                    .subject("alice")
                    .claim("tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void tenantA_cannotReadTenantBData() throws Exception {
        mockMvc.perform(get("/api/tenants/tenant-b/reports/91002")
                .with(jwt().jwt(token -> token
                    .subject("alice")
                    .claim("tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports.read"))))
            .andExpect(status().isForbidden());
    }
}
```

**Premise:** the endpoint enforces the example's rule—the token holds `SCOPE_reports.read`, yet may only request data matching its `tenant_id`. If the API intentionally returns `404` to conceal another tenant's resources, change the `403` assertion to `404` per the app contract; it must **never** return tenant B's data. This test mocks JWT authentication via `jwt()` to focus on roles/claims and the database; it does not verify signatures or real Bearer token validity.

The `@Sql` snippet uses `ISOLATED` so fixtures are committed in a dedicated transaction, visible outside a test transaction if the app handles requests in another transaction. It requires a compatible datasource and transaction manager. If multiple datasources exist, specify the matching transaction manager/dataSource; if foreign keys apply, delete in dependency order.

This illustrates the described table/resource. **Never reuse two fixed IDs across multiple tests running in parallel** or run `DELETE` against a production table. In parallel suites, use per-test IDs/namespaces, fixture builders, and isolated databases/schemas, or run resource-sharing tests sequentially.

## 6. Why Doesn't `@DirtiesContext` Replace Database Cleanup?

`@DirtiesContext` tells Spring Test that the `ApplicationContext` is "dirty" and must be evicted from the cache and closed so subsequent tests do not reuse it. Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(AppSecurityConfig.class)
class SecurityConfigurationMutationTest {

    @Test
    @DirtiesContext(methodMode = DirtiesContext.MethodMode.AFTER_METHOD)
    void mutatesBeanThatCannotBeSafelyReset() {
        // Test modifies a shared bean without a reliable way to revert it.
    }
}
```

Common modes:

| Usage | Effect | Appropriate When |
| --- | --- | --- |
| `@DirtiesContext(methodMode = AFTER_METHOD)` | Evict/close context after one method | One method dirties a config bean that cannot be reset |
| `@DirtiesContext(classMode = AFTER_CLASS)` | Evict/close context after the whole class | Multiple methods dirty the context; discarding after the class is acceptable |
| `@DirtiesContext(classMode = BEFORE_EACH_TEST_METHOD)` | Create a fresh context before each method per Spring Test lifecycle | Truly fresh bean/config state needed per test; high cost |
| Omit `@DirtiesContext` | Continue benefiting from context caching | State can be reset independently and tests stay reliable |

**There is no guarantee that closing the context deletes data in an external database.** If two contexts connect to the same PostgreSQL instance, committed rows persist after the first context closes. The same holds for Redis, Kafka, file directories, message queues, and other external systems.

Conversely, `@DirtiesContext` can force dozens of tests to restart the Spring context, slowing CI without fixing the underlying data leak. Use it only when **the problem genuinely resides in context state or a test strictly requires an unmutated context**.

## 7. Resetting Singletons/Caches Instead of Reloading the Entire Context

If a stateful bean can be safely cleared, resetting state is much faster than rebuilding the context. Example in-memory permission cache for testing:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
final class TestableAuthorizationCache {

    private final Map<String, Boolean> decisions =
            new ConcurrentHashMap<>();

    boolean allowed(String key) {
        return decisions.getOrDefault(key, false);
    }

    void record(String key, boolean allowed) {
        decisions.put(key, allowed);
    }

    void clear() {
        decisions.clear();
    }
}
```

Tests can reset both before and after in case a failing earlier test skipped teardown:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CachePermissionTest {

    @Autowired
    TestableAuthorizationCache cache;

    @BeforeEach
    void before() {
        cache.clear();
    }

    @AfterEach
    void after() {
        cache.clear();
    }
}
```

Resetting like this works when **no asynchronous requests are still reading the cache** and tests are not running in parallel against the same instance with other test data. Under parallel execution, partition the cache by key/namespace or use proper resource locks. Calling `clear()` on a shared singleton while another test runs can break the other test; not all state-clearing operations are concurrency-safe.

For Caffeine/Redis caches, session stores, or other app-level caches, use the matching invalidation API rather than mutating beans via reflection. Never wipe an entire Redis/database shared with another environment.

## 8. `SecurityContext`, Principals, and Sessions Must Be Isolated per Request

HTTP security tests commonly leak state when sharing a `MockHttpSession` or accidentally reusing a `WebTestClient` carrying cookies/sessions from an earlier case. Distinguish clearly:

- `SecurityContextHolder` uses a context bound to the Servlet thread/request. Spring Security Test normally sets up and clears mock contexts per lifecycle, yet test code setting context manually must clean it up properly.
- `MockHttpSession` is an object meant to be reused deliberately across multiple `MockMvc.perform(...)` calls—for example testing login + logout; never reuse it across unrelated cases.
- `@WithMockUser` and `SecurityMockMvcRequestPostProcessors.user()/jwt()` build mock authentications for testing rules; each case should declare its needed principal and authorities transparently.
- `csrf()` supplies a CSRF test fixture for token-requiring requests. Session-bound CSRF state must likewise be isolated across multi-session tests.

Example two independent requests:

```java
mockMvc.perform(get("/api/admin")
        .with(user("admin").roles("ADMIN")))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/admin"))
    .andExpect(status().isUnauthorized());
```

The second outcome assumes the security chain requires authentication and the entry point returns `401` (such as HTTP Basic or Bearer). With form login, the response may be a redirect. **Never** reuse the `admin` user's `MockHttpSession` on the second request when the goal is testing anonymous access.

If a unit test touches `SecurityContextHolder` directly (bypassing the test listener), clean up in `@AfterEach`:

```java
import org.junit.jupiter.api.AfterEach;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.TestSecurityContextHolder;

@AfterEach
void clearAuthentication() {
    TestSecurityContextHolder.clearContext();
    SecurityContextHolder.clearContext();
}
```

This is a cleanup measure for **tests managing context manually**; it is not advice to drop these two calls into every Spring Security test without checking the active lifecycle. Never use a global security context strategy to "carry" identity from one test to another.

## 9. Example Verifying Neither Identity Nor Data Leaks Across Cases

A security and isolation test should assert **both the response** and **data state**, not merely HTTP status codes.

Example where a tenant-B report creation endpoint rejects a caller from tenant A:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Assumes the test seeded tenant-a/tenant-b, and endpoint
// POST /api/tenants/{tenantId}/reports rejects wrong-tenant callers.
long before = countReportsOfTenant("tenant-b");

mockMvc.perform(post("/api/tenants/tenant-b/reports")
        .with(jwt().jwt(token -> token
            .subject("alice")
            .claim("tenant_id", "tenant-a")))
        .with(csrf())
        .contentType("application/json")
        .content("{\"title\":\"should-not-exist\"}"))
    .andExpect(status().isForbidden());

long after = countReportsOfTenant("tenant-b");
assertEquals(before, after);
```

`countReportsOfTenant(...)` is a test helper implemented by the app (e.g., counting by tenant with `JdbcTemplate`). This snippet is illustrative and fits inside a suitable test context; grant any other required scopes/roles so the request is not denied for an unrelated reason. Passing `csrf()` avoids confusing a `403` from missing CSRF with a `403` from tenant policy when CSRF is enabled.

An endpoint can return `403` yet still have written data before checking permissions—a critical bug. Asserting that row counts and contents stay unchanged catches unauthorized side effects. For workflows emitting audit events or messages, verify non-DB side effects as well.

## 10. Choosing Between Shared Test Contexts and Distinct Configurations

When two tests genuinely need **different security configurations**—such as one running a stateless JWT policy and another running form login/sessions—configure them explicitly using separate test configurations, profiles, or properties. Spring Test resolves contexts by configuration:

```java
@SpringBootTest
@ActiveProfiles("jwt-test")
class JwtResourceServerIT {
    // Tests filter chain for JWT.
}

@SpringBootTest
@ActiveProfiles("session-test")
class SessionLoginIT {
    // Tests filter chain for form login/session.
}
```

This example only shows configuration separation; matching profiles must exist and conflicting chains must not be active together. This produces two distinct context cache keys, yet **does not automatically create two independent databases**. Never use `@DirtiesContext` to simulate "switching profiles" inside one running context; beans and security chains are normally built at startup.

When the goal is merely **switching users/authorities** per request, no fresh context is needed:

```java
mockMvc.perform(get("/api/reports")
        .with(user("alice").roles("READER")))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/reports")
        .with(user("bob").roles("GUEST")))
    .andExpect(status().isForbidden());
```

Spinning up a new `ApplicationContext` just to switch from `alice` to `bob` wastes time without adding verification value.

## 11. With Reactive and Real HTTP Servers, Transaction Boundaries Differ

In WebFlux, `ReactiveSecurityContextHolder` uses **Reactor Context**, not thread-local storage as in Servlet. To test rules, derive per-request client variants:

```java
WebTestClient viewer = webTestClient.mutateWith(
        SecurityMockServerConfigurers.mockUser("bob").roles("VIEWER"));

WebTestClient analyst = webTestClient.mutateWith(
        SecurityMockServerConfigurers.mockUser("alice").roles("ANALYST"));

viewer.get().uri("/api/reports")
        .exchange().expectStatus().isForbidden();

analyst.get().uri("/api/reports")
        .exchange().expectStatus().isOk();
```

This assumes `webTestClient` is bound to `SecurityWebFilterChain` and the endpoint requires `ROLE_ANALYST`. Each mutated client serves a group of requests with that principal; never store a client mutated with admin privileges in a shared variable and later treat it as an "anonymous test".

With `@SpringBootTest(webEnvironment = RANDOM_PORT)` and `WebTestClient.bindToServer()`, HTTP requests hit a real server. Client-side test transactions do not wrap server database writes. Likewise, reactive work through `R2dbcTransactionManager` may need its own reactive transaction rather than inheriting rollback from a JPA `@Transactional` test.

When testing DB state across real Reactive/Servlet HTTP servers, prepare committed fixtures, use independent cleanup, and assert zero leaked data after each test. With Testcontainers, a container may be scoped per suite or per test class; each test still needs isolated data or bounded cleanup. **A new container does not guarantee isolation if tests still share Redis, an event broker, or a filesystem.**

## 12. Parallel Tests: Isolate by Namespace Instead of "Wiping Everything"

A common cleanup statement looks like:

```sql
DELETE FROM report_record;
```

In parallel environments or with multiple workers, this statement can erase fixtures currently used by another test. A safer strategy creates data **with explicit ownership**:

```text
testRunId = "run-7f2c"
reportId = "run-7f2c-report-1"
tenantId = "run-7f2c-tenant-a"
```

After the test, clean up by `testRunId`/tenant ID/test-owned fixture IDs instead of deleting everything. If the schema does not support namespacing, consider separate databases/schemas or running table-sharing tests sequentially. For mock HTTP servers, Redis, or brokers, use per-test keys, topics, queues, or prefixes whenever possible.

Furthermore, tests modifying system properties, global clocks, static singletons, or `SecurityContextHolder` strategies cannot be "isolated" by transactions alone. Restore global state in `finally`/`@AfterEach`, or avoid sharing/parallelizing within that scope. `@DirtiesContext` only closes the Spring context and does not automatically reset JVM static/global variables.

## 13. Scenario-Based Selection Matrix

| Symptom or Goal | Preferred Approach | Misuse to Avoid |
| --- | --- | --- |
| Repository unit test creating a few entities | `@DataJpaTest` / rollback | `@DirtiesContext` just to delete rows |
| Synchronous MockMvc, service joins test transaction | `@Transactional` rollback once same transaction confirmed | Assuming no new/async transactions exist |
| MockMvc or real server commits data outside test transaction | `@Sql` seed/cleanup or fixture builder + cleanup | Relying solely on `@Transactional` on the test |
| Tenant A/B tests must be independent | Seed data by tenant/test ID; check responses and DB invariants | Reusing shared record IDs or old tokens/sessions |
| Authenticated vs. anonymous across two requests | Independent requests and sessions; per-request mock identity | Creating a new context for every principal |
| Mutable singleton cache with a clear API | `@BeforeEach`/`@AfterEach` clear | Restarting the whole context every time |
| Singleton bean/config mutated irreversibly | `@DirtiesContext` per method/class | Trying to reset the DB to fix a bean |
| Genuinely different profiles, properties, or filter chains needed | Separate context config; Spring Test caches by key | Mutating runtime config after the chain is built |
| Redis/broker/mock server holds state | Clean up in external system or use dedicated namespaces | Assuming Spring rollback/fresh context clears external state |
| Parallel tests sharing one database | Dedicated fixtures/namespaces or serial coordination | `DELETE FROM all_tables` after every test |

## 14. Common Mistakes in Spring Security Testing

**Adding `@DirtiesContext` because a `403` test flakes.** The bug may stem from leftover authorization rows in the database, reused sessions, or unreset mocks. Pinpoint the leaking state before discarding the context.

**Assuming `@Transactional` rolls back every HTTP request.** With real-port servers or tasks running in another transaction/thread, data may have committed. Always verify the real transaction boundary.

**Resetting the database without resetting the permission cache.** Rows change while the `user → authorities` cache or `permission` decisions stay stale. Clean every component holding state.

**Creating a new context while keeping the old Redis or database tables.** The new context connects to the same external resource, so the leak persists.

**Sharing `MockHttpSession` across unrelated cases.** A logged-in principal from a prior request can make an anonymous test return `200`. Share a session only when testing session lifecycle itself.

**Using `jwt()` and thinking real identity provider data is being tested.** `jwt()` and `opaqueToken()` mock authentication on the request. They help test authorization/tenant mapping, not decoders/introspection or real IdP data.

**Asserting only status without asserting side effects.** A `403` request may still have written rows, emitted events, or mutated state if authorization runs too late. Check both the database and external dependencies on write paths.

**Wiping entire tables during parallel runs.** That can delete another test's fixtures and introduce flakiness. Isolate by ID/namespace or coordinate execution.

**Using a shared test context yet mutating singletons without restoring them.** Spring caching speeds things up, yet mutable singletons cause test-order dependencies. Reset beans or mark the context dirty when required.

**Assuming WebFlux shares the same transaction and `SecurityContext` mechanics as Servlet.** Reactor context and reactive transactions propagate differently. Verify against the exact WebTestClient/R2DBC stack in use.

## 15. Checklist Before Finalizing Your Isolation Strategy

- Identify whether the state to isolate belongs to **request/session, DB transaction, Spring context, or external systems**.
- Use rollback only when writes certainly join the test transaction; verify `REQUIRES_NEW`, async, and real-server branches.
- For write-performing HTTP integration tests, use explicit fixtures/cleanup that never delete other tests' data.
- Never use `@DirtiesContext` to paper over DB leaks; use it only when the context itself is dirty or config needs a separate context.
- Check whether singletons, caches, static fields, token stores, or sessions require independent resets.
- Allowed/denied tests use **per-request authentication**, and sessions are shared only intentionally.
- Include tenant/owner data tests and verify zero side effects after unauthorized requests.
- When multiple profiles/filter chains exist, build distinct configured contexts instead of mutating chains at runtime.
- For WebFlux / real HTTP servers, ensure server DB writes are covered by your cleanup strategy.
- When running in parallel, use test-owned data or coordination so cleanup never affects other tests.
- Tests using `MockMvc`, `WebTestClient`, `@WithMockUser`, or mock JWT/OAuth2/OIDC state their verification scope accurately.

**Conclusion:** **resetting data** and **creating a fresh `ApplicationContext`** are not interchangeable tricks. Reset or rollback addresses transactional data and cleaned resources; a fresh context addresses beans and configuration inside Spring Test's cache. By identifying the exact state boundary and asserting both access decisions and side effects, your Spring Security test suite becomes more stable, runs faster, and catches cross-case data and identity leaks.
