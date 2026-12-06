# Testing Concurrent Requests and ApplicationContext Lifecycle

## 1. Why Test Both Concurrency and Lifecycle?

In **Spring Vault**, Java applications communicate with HashiCorp Vault through `VaultTemplate` (the `VaultOperations` interface), authenticating via workload identities and obeying Vault policies. A real service may handle hundreds of concurrent requests while tokens are refreshing, leased dynamic secrets are renewing/rotating, or Spring Boot is starting/closing its `ApplicationContext`.

Testing one passing `vaultOperations.read(...)` call **is not enough** to answer:

- Do multiple threads sharing **one** `VaultTemplate` return the right secrets without mixing request/tenant state?
- When a token expires and many threads call Vault concurrently, does the session manager execute login/renewal in a controlled way?
- Does the application cache prevent **cache stampedes** when many requests hit an expired secret simultaneously?
- Does a closed context cancel its owned schedulers/lease listeners, session tokens, and resources?
- Does Spring TestContext reuse contexts between two tests, leaking a previous test's singleton state or token into the next?
- When closing the context while requests are still running, does the system stop accepting new work and finish in-flight tasks under clear rules?

The topic **"Testing Concurrent Requests and ApplicationContext Lifecycle"** in the **Testing** chapter combines two orthogonal axes: correctness under **concurrent requests**, and correctness across **startup → running → shutdown**. Examples apply to KV v2, tokens/leases, Transit, PKI, error handling, and observability within Spring Vault.

After this lesson, you will know how to:

1. Design a concurrency/lifecycle test matrix separating unit tests, integration tests, and stress tests.
2. Use `ExecutorService`, `CountDownLatch`, and `Future.get(timeout, ...)` to create controlled concurrency.
3. Use Testcontainers Vault for real testing without touching production Vault.
4. Test cache synchronization, session/token refreshes, and non-idempotent APIs.
5. Observe Spring `SmartLifecycle`, `DisposableBean`, `ContextClosedEvent`, `@DirtiesContext`, and context caching.
6. Detect race conditions, thread/lease/token leaks, flakiness, and accidental secret logging.

> **Practice boundary:** All tokens/secrets in examples are test values inside an isolated Vault dev container. Never perform seal/unseal, root token creation, lease revocation, or load testing against a Vault cluster shared with production.

## 2. Understand the Architecture Before Spawning Threads

~~~mermaid
flowchart TD
    A[Spring ApplicationContext] --> B[VaultTemplate / VaultOperations]
    A --> C[SessionManager]
    A --> D[SecretLeaseContainer if declared]
    C --> E[ClientAuthentication / Workload Identity]
    D --> F[TaskScheduler + lease listeners]
    B --> C
    B --> G[HTTP Client + Connection Pool]
    B --> H[KV / Transit / PKI]
    A --> I[Application: cache, pool, readiness]
    J[Concurrent request threads] --> B
    J --> I
~~~

Per Spring Vault documentation, `VaultTemplate` is **thread-safe once configured** and can be shared as a singleton. That **does not automatically guarantee** every component you write around it is thread-safe:

| Component | What Can Be Guaranteed | What Still Must Be Tested |
| --- | --- | --- |
| Configured `VaultTemplate` | Safe to share across multiple threads | HTTP timeouts, connections, auth context, per-request outcomes |
| `LifecycleAwareSessionManager` | Synchronizes threads acquiring tokens on login; manages token renewals | Real configuration, token types, retries on auth failure, shutdown |
| `SecretLeaseContainer` | Manages leases/rotation, supports lifecycle and multithreading post-init | Listeners, credential-swapping consumers, stop/destroy, lease effects |
| HTTP client/connection pool | Depends on implementation and configuration | Pool limits, connection leaks, timeouts, TLS, high concurrency |
| Custom `Map` cache or holder | Zero guarantees if using unsynchronized collections | Atomic reads/writes, TTL expiry, concurrent reload, memory visibility |
| `@RequestScope`/tenant-context beans | Depends on bean scope | Avoiding token/path leakage across tenants or threads |

Do not turn a thread-safe client into one instance per request just to avoid writing thread-safe code yourself. Doing so multiplies connections, login tokens, schedulers, and resource overhead.

### 2.1. Two distinct kinds of race conditions

**Client-side races:** two threads observe an expired cache simultaneously and both call Vault; a rotation listener swaps pools while a request uses one; a mutable singleton holds `currentTenantPath` and gets overwritten by another thread.

**Vault-lifecycle races:** a token is renewed/revoked around the same instant, a lease expires, or a cluster leader changes; an in-flight request may or may not have been processed when the client times out. Such failures cannot be fixed solely by putting `synchronized` on a business service.

### 2.2. Lifecycle flow to test

~~~mermaid
sequenceDiagram
    participant Spring as ApplicationContext
    participant Session as SessionManager
    participant Lease as SecretLeaseContainer
    participant Vault as Vault test container
    Spring->>Session: Initialize bean/session config
    Spring->>Lease: afterPropertiesSet / start
    Lease->>Vault: Fetch leased secrets if registered
    Note over Spring,Vault: Context active, multiple concurrent requests
    Spring->>Session: Acquire session token as requests need
    Session->>Vault: Login / renew per auth strategy
    Spring->>Lease: Context close -> stop/destroy
    Lease->>Vault: Stop renewing; destroy may revoke leases
    Spring->>Session: destroy -> stop refresh / revoke token when applicable
~~~

This diagram shows **responsibilities**, not a guaranteed fixed callback order across all beans. Actual shutdown ordering depends on bean dependencies, `SmartLifecycle` phases, schedulers, and bean declarations.

## 3. Minimum Test Matrix

| Test Axis | Condition | Primary Assertion |
| --- | --- | --- |
| Concurrent KV reads | 32–100 calls to same path | All read accurately, zero concurrency errors, no token leaks |
| Multi-tenant | Thread A reads path A, B reads path B under valid permissions | Never cross-return data between tenants |
| Cache cold start | N requests hit one cache key simultaneously | Single load if contract requires single-flight |
| Concurrent token login | N threads call Vault when session has no token yet | Login count bounded per real SessionManager |
| Token renew/fail | Token near expiry while Vault returns transient auth errors | Re-login/renew per policy; no infinite loops |
| Conflicting KV writes | Two writers edit the same key concurrently | CAS/versioning prevents silent overwrites |
| PKI/SecretID issuance | N intentional requests | Each result has distinct identity; no blind retries on timeout |
| Lease listener | Renew/rotate/expire happens near read time | Consumer sees valid snapshot; never uses expired credentials |
| Startup | Freshly created context, valid workload identity | Beans ready before traffic; no infinite login loops |
| Shutdown | Context closes while idle | Schedulers/listeners stop; owned resources released |
| Shutdown under load | Request awaiting I/O | Graceful close within deadline; no deadlocks |
| TestContext cache | Two tests share identical config | Context reuse understood; never assume double initialization |
| Test isolation | Tests mutate singletons/Vault state | State cleaned up; isolated context used when truly required |
| Load/performance | Raise concurrency to target load | p95/p99, timeouts, pool saturation, login and retry counts acceptable |

Separate **correctness** from **load**: a 48-task concurrency test can find data races, yet is not a throughput benchmark. Load tests require dedicated environments, warm-ups, multiple iterations, ramp-ups, and resource bounds.

## 4. Setting Up Integration Tests with Testcontainers Vault

Use **Testcontainers for Java** to run HashiCorp Vault dev mode in Docker for test environments. Docker must be available locally and in CI. Dependencies typically include JUnit Jupiter, Spring Vault, Spring Test or Spring Boot Test, Testcontainers `testcontainers-vault`, and `junit-jupiter`; lock versions via your project BOM rather than copying arbitrary versions from examples.

Example test container provisioning a root token **strictly inside an isolated test container** and writing KV v2 under default mount `secret/`:

~~~java
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.vault.VaultContainer;

import java.net.URI;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Testcontainers
class VaultConcurrentReadIT {

    private static final String TOKEN = "test-only-root-token";
    private static final String PATH = "secret/data/race";

    @Container
    static final VaultContainer<?> VAULT =
            new VaultContainer<>("hashicorp/vault:1.20")
                    .withVaultToken(TOKEN)
                    .withInitCommand(
                            "kv put secret/race value=expected");

    private static VaultOperations operations;

    @BeforeAll
    static void createClient() {
        URI baseUri = URI.create(VAULT.getHttpHostAddress());

        // TokenAuthentication uses a fixed test token;
        // does not measure real workload login/renewal.
        operations = new VaultTemplate(
                VaultEndpoint.from(baseUri),
                new TokenAuthentication(TOKEN));
    }

    // Concurrent test method shown in the next section.
}
~~~

**Conditions for using this example:**

- `VaultContainer` in dev mode uses the token for setup. **Never use root tokens in real applications**; auth/ACL tests must create dedicated workload roles/tokens and verify `403`.
- `hashicorp/vault:1.20` is an **illustrative tag**—pin a Vault and Testcontainers version supported in your CI; never use `latest` for reproducible tests.
- `VaultContainer.getHttpHostAddress()` usually returns HTTP because it is a dev container. **Production must use HTTPS and trusted CAs.** Never put test HTTP endpoints into production application configuration.
- `kv put secret/race ...` runs at container startup to seed data. For KV v2, the Java read path is `secret/data/race`; if the KV mount is not v2, adjust setup accordingly.
- `VaultTemplate(endpoint, TokenAuthentication)` is a lightweight setup for testing data operations; it **is not** a dedicated test of `LifecycleAwareSessionManager`, token rotation, or AppRole/Kubernetes auth.
- With `@SpringBootTest`, you can use `@DynamicPropertySource` or `@ServiceConnection` depending on Boot version to supply endpoints, accounting for whether the app uses Spring Vault directly or Spring Cloud Vault Config Data. Never mutate global system properties to swap endpoints between parallel tests.

### 4.1. Isolation and cleanup

**Never share the same secret path between concurrent write tests and read tests** if those tests assume immutable data. When running JUnit in parallel mode, use per-test paths, per-class containers, or strictly ordered cleanup.

Testcontainers manages container lifecycles via the JUnit extension when using `@Container`. If calling `start()` manually, ensure `stop()` runs in `finally` or `@AfterAll`. Never push test tokens into CI logs or artifacts just because they are non-production: lax logging habits bleed into real environments.

## 5. Testing Concurrent Requests on One Shared `VaultTemplate`

Add the following test method to `VaultConcurrentReadIT` from section 4. It uses **one** singleton `operations`, a pool of 12 workers, 48 KV v2 read tasks, a latch to start near-simultaneously, and a timeout on every `Future`.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.springframework.vault.support.VaultResponse;

// Method inside VaultConcurrentReadIT from section 4:
@Test
void readsFromSharedVaultTemplateAreConsistent() throws Exception {

    int tasks = 48;
    ExecutorService pool = Executors.newFixedThreadPool(12);
    CountDownLatch gate = new CountDownLatch(1);
    List<Future<String>> results = new ArrayList<>();

    try {
        for (int i = 0; i < tasks; i++) {
            results.add(pool.submit(() -> {
                gate.await();

                VaultResponse response = operations.read(PATH);
                assertNotNull(response);
                assertNotNull(response.getData());

                // KV v2: response.data.data.value
                Object nested = response.getData().get("data");
                assertInstanceOf(Map.class, nested);

                Map<?, ?> values = (Map<?, ?>) nested;
                return String.valueOf(values.get("value"));
            }));
        }

        gate.countDown();

        for (Future<String> result : results) {
            assertEquals(
                    "expected",
                    result.get(10, TimeUnit.SECONDS));
        }
    } finally {
        pool.shutdownNow();
        assertTrue(
                pool.awaitTermination(5, TimeUnit.SECONDS),
                "Worker pool leaked threads");
    }
}
~~~

**What this test actually proves:** one `VaultOperations` instance handles concurrent reads and all receive the right value at the test path; tasks complete within deadlines. It **does not prove** production throughput, custom cache safety, or login counts for TTL-bounded tokens since it uses fixed `TokenAuthentication`.

Notes on determinism:

- `CountDownLatch(1)` releases tasks waiting on workers; with 48 tasks and 12 workers, **it does not mean 48 requests are truly simultaneous**. To measure 48 true in-flight requests, use 48 workers or non-blocking design verified with server-side instrumentation.
- Do not count submitted tasks and call it concurrency. Measure start times, peak in-flight concurrency, and per-task outcomes.
- `Future.get(timeout, ...)` protects the test from hanging forever at the test layer, yet **does not replace HTTP connect/read timeouts** on the Spring Vault client. `shutdownNow()` does not guarantee immediately interrupting blocked I/O.
- To reduce flakiness, choose timeouts wider than expected CI container latency and report failures via safe metadata; never log raw Vault responses or tokens on assertion failures.
- To measure throughput, run a separate benchmark with warm-up and recorded pool/Vault CPU limits.

## 6. Single-Flight Caching: Testing Application-Layer Races Without Blaming Vault

A familiar issue: many requests see an expired cache simultaneously and all call `vault.read(...)`. `VaultTemplate` remains thread-safe, yet the resulting **cache stampede** spikes Vault load and latency.

Suppose a class is responsible for loading a value once:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

public final class LoadOnce<T> {

    private final Supplier<T> loader;
    private volatile T value;

    public LoadOnce(Supplier<T> loader) {
        this.loader = Objects.requireNonNull(loader);
    }

    public T get() {
        T snapshot = value;
        if (snapshot != null) {
            return snapshot;
        }

        synchronized (this) {
            if (value == null) {
                T loaded = Objects.requireNonNull(
                        loader.get(), "Secret loader returned null");
                value = loaded;
            }
            return value;
        }
    }
}
~~~

This is strictly a **load-once** example with no TTL/rotation. Use it for static KV in tests; **never** cache leased credentials, expiring certificates, or mutable secrets indefinitely.

Concurrency test verifying single-flight loading:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class LoadOnceConcurrencyTest {

    @Test
    void concurrentFirstUseLoadsExactlyOnce() throws Exception {
        AtomicInteger loads = new AtomicInteger();
        CountDownLatch release = new CountDownLatch(1);

        LoadOnce<String> secret = new LoadOnce<>(() -> {
            loads.incrementAndGet();
            return "test-only-value";
        });

        ExecutorService pool = Executors.newFixedThreadPool(16);
        List<Future<String>> results = new ArrayList<>();

        try {
            for (int i = 0; i < 64; i++) {
                results.add(pool.submit(() -> {
                    release.await();
                    return secret.get();
                }));
            }

            release.countDown();

            for (Future<String> result : results) {
                assertEquals("test-only-value",
                        result.get(5, TimeUnit.SECONDS));
            }
            assertEquals(1, loads.get());
        } finally {
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
        }
    }
}
~~~

**Why is `volatile` needed?** One thread writing `value` and another reading without proper synchronization can hit *memory visibility* bugs. Double-checked locking with `volatile` and synchronization guarantees a single valid load is published safely to all threads.

If the loader fails, `value` remains `null`, allowing subsequent attempts to retry loading. With real secrets, define clear error policies, timeouts, jitter/backoff, and cache TTL/refresh rules. When secrets rotate, publish **the new snapshot atomically** rather than mutating individual fields and exposing mixed credentials to consumers.

### 6.1. Testing invalidation and TTL

For cache TTLs, use `Clock.fixed(...)` or a controllable fake `Clock` instead of `Thread.sleep`. Key assertions:

1. Before TTL: concurrent threads see only the valid snapshot without redundant reads.
2. At expiration: at most one refresh per key/JVM when the contract is single-flight.
3. Refresh failure: does the cache retain the stale entry? **Only if a stale-if-error policy explicitly permits it**, never silently extending TTL.
4. On invalidation: subsequent requests load the exact new version.
5. Tenant A and B: cache keys and Vault permissions never mix; never store mutable `currentTenant` fields on singletons.

## 7. SessionManager: Concurrent Login, Renewal, and Re-Auth

Spring Vault uses `SessionManager` to supply tokens for Vault commands. `LifecycleAwareSessionManager` is designed to be **thread-safe**, synchronizing threads requesting tokens when no session token exists yet and scheduling renewals when tokens carry suitable TTL/renewability. It also handles cleanup and revokes eligible token types when the context closes.

**Two different kinds of tests:**

| Test | Authentication Used | Expectation |
| --- | --- | --- |
| Concurrent KV reads with fixed token | `TokenAuthentication("test-token")` | HTTP/reads stay accurate under load; **does not** prove login/renewal |
| Concurrent initial login | Test AppRole/Kubernetes auth issuing `LoginToken` | N concurrent threads do not trigger N redundant logins when configured properly |
| Token renewal | Short-TTL renewable `LoginToken` | Renews near expiry; lifetime does not drop to 0 while renewable |
| Expired/revoked token | Token expired/revoked during test | Re-authenticates per strategy or returns controlled error |
| Session shutdown | Context owning session manager closes | Scheduler stops; token revoked if token type and config permit |

**Token type note:** `TokenAuthentication` returns a general `VaultToken`, whereas login methods can return `LoginToken`. Under session manager lifecycle management, eligible login-created tokens may be revoked on session shutdown. Do not assume **every** static token is revoked; production tokens must follow real authentication mechanisms.

### 7.1. Designing a login-count test

To observe login concurrency accurately:

1. Configure dev/test Vault with a **dedicated test AppRole**, short-lived SecretID, and policy restricted to test KV.
2. Create **one** `LifecycleAwareSessionManager` and one `VaultTemplate` in the test context.
3. Wrap `ClientAuthentication` with a test wrapper incrementing `AtomicInteger loginAttempts` on `login()` and delegating to real auth. Never log RoleID, SecretID, or tokens.
4. Use a latch so N workers call `getSessionToken()` or read a secret simultaneously on a fresh context.
5. Verify valid tokens are returned and `loginAttempts` does not scale linearly with N during normal initialization.
6. Repeat with an expiring token; await conditions with Awaitility and deadlines instead of arbitrary `Thread.sleep`.
7. Close the context and confirm schedulers/workers emit no further renewal calls.

Do not hardcode "exactly one login in all scenarios" when tests simulate logouts, auth error retries, revoked tokens, or multiple independent sessions. Set expectations based on the number of **session managers** under test, token types, and actual error paths.

### 7.2. Concurrency races during token rotation

Verify these state transitions:

- An old token is still in flight on some requests right as a new token is published.
- A token expires right as a burst of requests arrives.
- Vault temporarily seals or undergoes HA failover causing renewal failures; the app does not enter an unbounded login loop.
- Client attempts a read with a token lacking policy: receives 403 and **does not** loop retrying with identical credentials.
- When context closes, renewal tasks stop running and no unintended tokens are minted.

Testing concurrency solely through a static dev-mode root token misses almost all of these cases.

## 8. LeaseContainer and Listeners Running on Different Threads

For dynamic credentials, Spring Vault provides `SecretLeaseContainer`, handling leased secret requests, renewals/rotations, and event delivery via `LeaseListener`/`LeaseErrorListener`. Listeners may execute on the startup thread or a background refresh worker thread; consumers must never assume callbacks always run on request threads.

Example holder publishing snapshots atomically:

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class DatabaseIdentityHolder {

    private final AtomicReference<Identity> current =
            new AtomicReference<>();

    public void install(Identity next) {
        current.set(Objects.requireNonNull(next));
    }

    public Identity requireCurrent(Instant now) {
        Identity snapshot = current.get();

        if (snapshot == null || !snapshot.expiresAt().isAfter(now)) {
            throw new IllegalStateException(
                    "No valid database credential available");
        }

        return snapshot;
    }

    public record Identity(
            String username,
            String password,
            Instant expiresAt) {

        @Override
        public String toString() {
            return "Identity[REDACTED]";
        }
    }
}
~~~

**Do not use this holder to replace full pool rotation mechanics.** When credentials change, reconfigure or rebuild the `DataSource`/connection pool cleanly; already-open connections may still use the old account. Snapshot TTL and `expiresAt` here are illustrative test checks; actual expiration must rely on lease metadata and revoke/renew status.

### 8.1. Testing callback data integrity and thread-safety

In unit tests, use a fake event publisher and two threads: one calling `install(newIdentity)` repeatedly, the other calling `requireCurrent(...)`. Expect to always observe **one coherent snapshot**—never a new username paired with an old password.

In integration tests with a test Vault/DB:

1. Create a database secrets engine and test role with a short TTL and connection cap.
2. Register `RequestedSecret` with the container and listen for created/renewed/expired/error events.
3. Wait for events via `CountDownLatch`/Awaitility with deadlines, **never infinite waits**.
4. Verify the consumer/pool installed valid credentials before reporting readiness.
5. Close the context and verify no renewal schedules remain and listeners receive no new events.
6. Check leases in Vault via audit/test endpoints; **never log** passwords or lease tokens.

Distinguish `stop()` from `destroy()`: per Spring Vault APIs, `stop()` halts renewal/rotation and event publishing without **automatically expiring active leases**; `destroy()` stops and **can revoke leases managed by the container**. Thus closing a context can invalidate issued credentials—ensure leases are never accidentally shared across running contexts.

## 9. `ApplicationContext` Lifecycle: Create, Start, Close

Spring Vault can operate without a Spring context, yet when `VaultTemplate`, `SessionManager`, and `SecretLeaseContainer` are registered as **Spring-managed beans**, they participate in the IoC lifecycle: initialization, start, stop, and destruction.

| Phase | Spring Mechanism | What to Observe |
| --- | --- | --- |
| **Bean construction** | Constructors, `@Bean` factories | Endpoints, TLS, auth, schedulers, and secrets engines configured accurately |
| **Initialization** | `@PostConstruct`, `InitializingBean.afterPropertiesSet()` | No duplicate background schedules or premature bean usage |
| **Start** | `Lifecycle`/`SmartLifecycle` | Lease container starts when context starts |
| **Running** | Threads/requests, schedulers, events | All requests and callbacks are thread-safe |
| **Context closing** | `ContextClosedEvent`, `SmartLifecycle.stop()` | Stop accepting new work; manage in-flight requests |
| **Bean destruction** | `@PreDestroy`, `DisposableBean.destroy()`/destroy method | Stop schedulers, close HTTP resources, revoke when policy permits |

**Do not manually invoke `afterPropertiesSet()`, `start()`, or `destroy()` on Spring-managed beans in normal tests** without accounting for the container lifecycle: doing so can double-start or prematurely revoke leases/tokens before the context actually closes.

### 9.1. A standalone lifecycle test without Vault

Example using a `SmartLifecycle` bean to prove `start` on context refresh and `stop` on context close. Decoupling from Vault keeps the test deterministic, verifying Spring mechanics before testing real resources:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.context.SmartLifecycle;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

class ContextLifecycleUnitTest {

    @Test
    void closesLifecycleBeansExactlyOnce() {
        TestProbe probe;

        try (AnnotationConfigApplicationContext context =
                new AnnotationConfigApplicationContext(TestConfig.class)) {

            probe = context.getBean(TestProbe.class);

            assertTrue(probe.isRunning());
            assertEquals(1, probe.starts.get());
            assertEquals(0, probe.stops.get());
        }

        assertFalse(probe.isRunning());
        assertEquals(1, probe.starts.get());
        assertEquals(1, probe.stops.get());
    }

    @Configuration
    static class TestConfig {
        @Bean
        TestProbe probe() {
            return new TestProbe();
        }
    }

    static class TestProbe implements SmartLifecycle {

        final AtomicInteger starts = new AtomicInteger();
        final AtomicInteger stops = new AtomicInteger();
        private volatile boolean running;

        @Override
        public void start() {
            starts.incrementAndGet();
            running = true;
        }

        @Override
        public void stop() {
            running = false;
            stops.incrementAndGet();
        }

        @Override
        public boolean isRunning() {
            return running;
        }
    }
}
~~~

`SmartLifecycle` auto-starts by default in matching contexts; this example declares no custom phase. In Spring Framework, `AnnotationConfigApplicationContext` refreshes when constructed with a config class, and `close()` via try-with-resources triggers lifecycle stop.

**Limitation:** this test verifies Spring callbacks on a dummy bean, **not** that Vault tokens were revoked, leases cancelled, or HTTP connection pools released. Real integration tests are needed for those resources.

### 9.2. Real Spring Vault bean lifecycle

A clean lease management configuration (enable only when the test environment has provisioned the database secrets engine):

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;

@Configuration
class LeaseIntegrationConfiguration {

    @Bean
    ThreadPoolTaskScheduler vaultLeaseScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("vault-lease-test-");
        return scheduler;
    }

    @Bean
    SecretLeaseContainer secretLeaseContainer(
            VaultOperations operations,
            ThreadPoolTaskScheduler vaultLeaseScheduler) {

        SecretLeaseContainer container = new SecretLeaseContainer(
                operations, vaultLeaseScheduler);

        // Exists only if test Vault has the database role configured!
        container.requestRotatingSecret("database/creds/orders-test");
        return container;
    }
}
~~~

When Spring manages the bean, it runs `InitializingBean`/`SmartLifecycle`/`DisposableBean` hooks automatically—no manual calls from tests needed. When the context closes, the container can revoke its leases; if the test role/database does not yet exist, bean startup will fail, and you should **never "fix" that by skipping test cleanup**.

Use this configuration in a dedicated test with Vault and database test fixtures. Do not put it into basic KV concurrency tests because Testcontainers Vault dev mode does not automatically provision a database secrets engine/role.

### 9.3. SessionManager must be owned by the right context

If an application constructs `LifecycleAwareSessionManager` via `new` outside Spring and passes it into `VaultTemplate`, the context may not know to call `destroy()`. Conversely, registering the session manager as a standalone bean allows lifecycle hooks to manage token renewal/revocation properly.

Assertions to include:

- Each fresh context uses **its own** session manager (never share a global mutable manager across test classes or tenants).
- Context close cancels renewal schedules/tokens per token type and config, making no Vault calls post-shutdown.
- If `SecretLeaseContainer` is present, its context-owned scheduler shuts down and schedules no further tasks.
- Never instantiate multiple session managers just because multiple threads or beans inject `VaultOperations`.

Do not expect a static token from `TokenAuthentication` to always be revoked on context close. Token type and `ClientAuthentication` govern that behavior.

## 10. Spring TestContext Caching Can Break Test Assumptions

With `@SpringBootTest`, Spring TestContext **caches `ApplicationContext` instances** and reuses them across tests with equivalent configuration. That saves startup cost but has consequences:

- Methods in the same test class normally share one context.
- Two classes with identical context configs **may** share the same bean instances; they do not automatically create fresh session managers.
- Contexts close only when marked dirty via `@DirtiesContext`, evicted from cache (LRU), or at JVM shutdown.
- Therefore, `@AfterEach` is **not** when the context automatically closes; tests asserting "destroy happened after method" are usually wrong.
- Mutations to singletons/static state, fake schedulers, Vault paths, and test tokens can leak into subsequent tests.

### 10.1. Using `@DirtiesContext` at the right time

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;

@SpringBootTest
@DirtiesContext(
        classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class VaultSessionLifecycleIT {

    @Test
    void canUseVaultSessionWithinContext() {
        // Execute requests/tests with simulated workload auth or test Vault.
        // Context will be evicted/closed AFTER this test class.
    }
}
~~~

`@DirtiesContext` marks the context "dirty", forcing the framework to close it and create a fresh one for the next test needing that configuration. **Do not overuse it**, because restarting Vault-integrated contexts can be slow, mint extra tokens/leases, and destabilize test suites.

When a test must **prove exact close/destroy ordering**, use `AnnotationConfigApplicationContext` inside `try-with-resources` as in section 9 or manage the context explicitly in an isolated integration test. For full Spring Boot contexts with many beans, check external side effects (lease scheduler stopped, tokens invalidated when expected) rather than only counting callbacks on a mock.

### 10.2. Context cache and Testcontainers lifecycle

A classic failure:

- Test class A declares a **static `VaultContainer`** and Spring caches the context.
- Test class A finishes, stopping the container per JUnit lifecycle.
- Test class B reuses the old cached Spring context, whose Vault endpoint is now dead.
- The result is timeouts/connection refused unrelated to `VaultTemplate` race conditions.

Solution: **align container lifetimes with cached context lifetimes**. Use one suite-wide container with unified startup/shutdown, or separate context configs/test classes and apply `@DirtiesContext` when endpoints change. Never mutate `spring.cloud.vault.uri` or static connection properties after context creation expecting every bean to refresh automatically.

## 11. Closing Context Under Active Requests: Defining the Graceful Shutdown Contract

This is a step beyond closing an idle context. A Java request may be awaiting a Vault HTTP response when Spring receives a shutdown signal.

~~~text
T0: Request A begins reading KV via VaultTemplate
T1: Spring receives shutdown; readiness stops accepting new requests
T2: Request A is still awaiting network I/O
T3: SecretLeaseContainer.stop() / session cleanup begins
T4: Request A finishes or times out within limits
T5: Bean destruction completes, process exits
~~~

**The ordering of T3/T4 is part of application design**, with no universal guarantee that all in-flight requests always finish before session manager destruction. It depends on web server graceful shutdown, `SmartLifecycle` phases, dependency graphs, HTTP client timeouts, and framework versions.

Tests should verify the policy:

1. Once shutdown starts, readiness stops accepting new traffic.
2. In-flight requests either **finish within deadline** or fail cleanly.
3. No scheduled renew/rotate tasks run after resources are destroyed.
4. No double-revocations or duplicate logins occur from overlapping stop/destroy callbacks and retry handlers.
5. Thread pools, connection pools, and schedulers do not keep the JVM alive indefinitely.
6. Timeout/shutdown errors never log tokens, SecretIDs, or database passwords.

**Avoid** calling `context.close()` concurrently on multiple threads in tests without good reason and expecting deterministic callback ordering. To prove safe shutdown, use a fake blocking resource with latches, open a dedicated test context, launch tasks, signal close, and assert deadlines/cleanup.

### 11.1. Coordinating tests with latches

A pattern:

~~~java
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

// Fake HTTP client/secret loader:
// entered.countDown();
// release.await();

// Test:
// 1. Start worker -> assertTrue(entered.await(2, SECONDS));
// 2. Close context on a separate thread with a deadline.
// 3. release.countDown() in finally so the test never hangs.
// 4. Await both worker and context-close Futures.
// 5. Verify no leaked callbacks/events/threads.
~~~

Use **latches and timeouts** instead of `Thread.sleep(1000)` to create race windows; a test that passes only by luck of thread scheduling on a dev laptop is unreliable. If intentionally triggering Vault crashes/timeouts, do so strictly against test containers without affecting real services.

## 12. Preserving Vault Operation Consistency Under Concurrency

Not all Vault commands share the same idempotency properties:

| Operation Type | Under Concurrent Threads | Test Criterion |
| --- | --- | --- |
| KV v2 **GET** | Threads can read concurrently | Returns expected value/version |
| KV v2 **write** | Two writers can create two versions and overwrite unexpectedly | Use CAS to check versions and conflict errors |
| Transit encrypt | Repeated encryptions usually yield different ciphertext | Round-trip decrypt matches; never assert ciphertext strings equal |
| Transit decrypt | Same ciphertext and context yield same plaintext | No cross-context/tenant mixing; never log plaintext |
| AppRole SecretID issue | Each request may generate a new SecretID | Track issuance, audit, and cleanup; no blind retries |
| PKI issue | Each request may generate a new key pair/cert with distinct serial | Cert/key matches each request; never share private keys across threads |
| Dynamic database credentials | Each issuance may create a new user/lease | Do not multiply issuances via retries/cache stampede |
| Response wrapping unwrap | Token is single-use | Exactly one consumer gets payload; others fail cleanly |

**KV v2 conflict example:** two threads both read version 7 and both submit writes with CAS=7. Under CAS rules, only one write can succeed while the other is rejected because the version changed. That is **expected behavior**, not a Spring Vault thread-safety bug. With Spring Vault, use the versioned KV API or HTTP requests with CAS options; assert conflict errors are distinguished from Vault sealed/auth errors.

**Transit example:** when using `context` for key derivation, concurrent requests must never share a mutable `currentContext` field; context must travel per request. For PKI, an issue call returns the private key for that exact issued certificate; never log or store another request's private key in a singleton.

## 13. Keeping Tests Stable: Avoiding Flakiness and Resource Leaks

### 13.1. Common anti-patterns

| Anti-Pattern | Problem | Replace With |
| --- | --- | --- |
| `Thread.sleep(...)` to "wait a bit" | CI speeds vary unpredictably | Latches, Awaitility, deadline-bounded checks |
| `ConcurrentHashMap` storing mutable non-thread-safe objects | Thread-safe map does not make values thread-safe | Immutable snapshots / atomic publication |
| Creating a new `VaultTemplate` per request | Unbounded growth of pools/sessions/tokens | Reuse appropriately scoped singleton |
| Testing concurrency with one request/thread | Never triggers races | N tasks with start gate and in-flight tracking |
| Calling `Future.get()` without timeout | Test can hang forever | `get(timeout, unit)` + HTTP timeouts |
| Static/shared secrets across tests | Tests interfere with each other | Isolated KV paths / test namespaces |
| Disabling `@DirtiesContext` after corrupting singleton state | Later tests inherit stale state | Isolate state; use `@DirtiesContext` when needed |
| Putting `@DirtiesContext` on every method | Context churn, slow runs, extra tokens/leases | Use only when a fresh context is truly required |
| Testing leases/renewal with a static root token | Never covers login/renewal | Workload auth + short-TTL `LoginToken` |
| Failing to stop `ExecutorService` | Leaked threads; JVM may not exit | `shutdownNow()`/`awaitTermination()` in `finally` |
| Logging raw `VaultResponse` on assertion failures | Leaks tokens/private keys/test secrets | Assert on metadata and dummy markers |
| Retrying every operation during failover | Allocates duplicate credentials/PKI certs | Retry strictly by idempotency and deadlines |

### 13.2. Controlling timeouts

Set deadlines across the **HTTP client** (connect/read timeout), **tasks** (`Future.get` or Awaitility), and **test methods** (JUnit `@Timeout`) when appropriate. Each layer plays a different role:

- HTTP timeouts keep requests from holding connections indefinitely.
- Future timeouts catch blocking/infinite waits in tests.
- `@Timeout` lets the test suite exit if coordination code deadlocks.
- Clean up resources after timeouts; cancelling a `Future` alone does not prove underlying I/O stopped.

For stress tests, run across varying thread counts (1, 2, 8, 32), repeat multiple times, and record failures, p50/p95/p99 latencies, and login/lease counts. If a test flakes occasionally, capture **thread dumps and redacted telemetry** rather than raising timeouts endlessly and calling the race fixed.

### 13.3. Tracking resource leaks

Useful checks after each test or context close:

- Zero remaining `vault-lease-test-...` threads or custom schedulers **owned by the closed context**.
- Zero login/renewal requests occurring after destroying the session manager.
- Open HTTP connections return to baseline after graceful close and idle timeout.
- Listeners stop receiving callbacks after container stop/destroy.
- Vault tokens/leases are revoked per **exact configuration**, without accidentally revoking shared static tokens or another context's credentials.
- No orphaned test containers holding resources post-suite; CI logs contain zero secrets.
- Context cache retains no Spring beans pointing to stopped containers.

Do not assert "every thread in the JVM must vanish": JUnit, Spring, and Testcontainers maintain valid global/worker threads. Count only threads/resources **created and owned by the test/application**.

## 14. Security and Observability in Concurrency Tests

Concurrency tests generate far more logs and exceptions than single-threaded tests. Safe observability signals:

| Signal | Meaning | Avoid Logging |
| --- | --- | --- |
| `vault_request_duration_seconds{operation}` | Latency of KV/Transit/PKI | Plaintext, keys, tenant paths |
| `vault_inflight_requests` | Active concurrent requests, measuring real concurrency | Tokens or internal identities |
| `vault_auth_login_attempts_total` | Detects login storms | Client tokens / SecretIDs |
| `vault_token_renew_errors_total` | Auth/renewal failures | Raw auth responses |
| `vault_lease_events_total{type}` | Created, renewed, expired, error | Lease IDs / passwords |
| `vault_context_close_duration_seconds` | How long shutdown took | Raw exceptions/bodies |
| `vault_cache_loads_total` | Detects cache stampedes | Cached values/secrets |
| `vault_retry_attempts_total{operation}` | Retry storms during failover | Raw HTTP bodies |

Tags like `operation`, `outcome`, and `event_type` should come from enums/allowlists; never use tokens, usernames, SecretIDs, Transit contexts, or private keys as metric labels. Spring Vault can emit auth/lease events on background threads, so recording metrics and updating state inside listeners must also be thread-safe.

## 15. Comprehensive Hands-On Exercise

### 15.1. Prerequisites

Docker, JUnit Jupiter, Spring Vault, Testcontainers Vault, and a test Java application not pointing to production. Start with the fixture from section 4, then add isolated workload-auth/role/database configs when moving to token/lease tests.

### 15.2. Steps

1. Run `VaultConcurrentReadIT` from section 5 with 48 tasks; confirm all results match and the pool terminates cleanly.
2. Increase pool size from 12 to 24 threads while keeping 48 total tasks; compare latency and peak in-flight requests without confusing task count with real concurrency.
3. Swap an unsynchronized cache into `LoadOnceConcurrencyTest` and observe loader invocations climbing; fix with double-checked locking + `volatile` and prove it loads exactly once.
4. Create another KV v2 secret for tenant B; run 2 concurrent flows under verified identities/paths and confirm zero cross-tenant leaks.
5. Set up a test AppRole issuing a short-lived `LoginToken`; have multiple threads enter `getSessionToken()` concurrently before login and count login invocations.
6. Simulate token expiry or temporary Vault unreachability; confirm retries are bounded with no infinite login loops.
7. Run `ContextLifecycleUnitTest`; prove `start()` then `stop()` fire once each on close.
8. With a test DB fixture, start `SecretLeaseContainer`; observe created/renew/expire events using latches and stop the container via context close.
9. Enable Spring TestContext caching across two identically configured classes; observe bean reuse. Apply `@DirtiesContext` to verify fresh context creation and destruction timing.
10. Simulate a blocked request during shutdown; verify graceful stop and deadlines per defined rules.
11. Simulate two KV v2 writers using CAS on the same version; verify exactly one write is accepted.
12. Collect metrics for in-flight requests, auth login counts, pool saturation, and leaked tasks; confirm zero tokens/secrets in logs.

### 15.3. Completion checklist

- [ ] Tests use an independent Vault container/dev instance, never touching production clusters.
- [ ] `VaultTemplate` is shared as one configured instance, never rebuilt per request.
- [ ] Tests generate controlled concurrency via latches, measure in-flight work, and enforce timeouts.
- [ ] All requests receive accurate data; tenant tests isolate contexts/paths/tokens.
- [ ] Single-flight caching prevents read storms; TTL/refresh behavior has dedicated tests.
- [ ] Login/renewal are tested via lifecycle-managed auth, not static root tokens alone.
- [ ] Dynamic lease tests verify consumer updates and stop/destroy lifecycles.
- [ ] Bean lifecycle tests confirm start/stop; integration tests confirm real token/lease cleanup.
- [ ] `@DirtiesContext` is used only when needed; TestContext cache and Vault container lifecycles stay aligned.
- [ ] Shutdown enforces deadlines and explicit in-flight handling with zero deadlocks/leaks.
- [ ] PKI/SecretID/dynamic credential issuance is never blindly retried during stress tests.
- [ ] Assertions and logs use metadata only; zero private keys, passwords, tokens, or plaintexts leaked.
- [ ] Tests clean up `ExecutorService`, containers, temporary paths, and external resources.
- [ ] p95/p99 latencies and login/lease/refresh counts are evaluated rather than inferring performance solely from green tests.

## 16. References

- Spring Vault, [Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html) — thread-safety and bean/session manager lifecycles.
- Spring Vault, [Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html) — token renewal and `LifecycleAwareSessionManager`.
- Spring Vault, [LifecycleAwareSessionManager Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html) — login synchronization, token renewal, and destruction.
- Spring Vault, [SecretLeaseContainer Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html) — thread-safety, `start`, `stop`, `destroy`, and lease listeners.
- Spring Vault, [VaultTemplate Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html) — client constructors and `VaultOperations`.
- Testcontainers for Java, [HashiCorp Vault Module](https://java.testcontainers.org/modules/vault/) — `VaultContainer`, init commands, and HTTP API testing.
- Spring Framework, [TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html) — caching, context closing, and reuse.
- Spring Framework, [`@DirtiesContext`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html) — context invalidation and closing in tests.
- Spring Framework, [Lifecycle and SmartLifecycle](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html) — bean initialization and destruction callbacks.
- HashiCorp Vault, [Lease, Renew, and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease) and [KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2) — lease behavior and concurrency with versions/CAS.
