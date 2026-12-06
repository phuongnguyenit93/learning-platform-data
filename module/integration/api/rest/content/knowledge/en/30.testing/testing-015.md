# Managing Isolated, Reproducible, and Clean Test Data in CI

## 1. The Problem: A Correct Test Must Never Depend on Earlier Tests

Suppose the Orders API accepts create-order commands, persists to PostgreSQL, uses Idempotency-Key against duplicates, writes a transactional outbox, and returns HTTP 201. When one test verifies a successful POST, it inserts an order, an idempotency record, and an outbox event. The next test submits a POST with the same reference expecting a clean slate. If both tests share a database without an explicit data lifecycle, the second test can receive **409 Conflict** even though the business logic is sound.

This is **test pollution**: leftover state from test A causes test B to fail—or worse, **pass falsely**. In CI, execution order, container speed, worker counts, clocks, and retries differ from local machines, turning pollution into *flaky tests*.

This lesson belongs to the **Testing** chapter of the **INTEGRATION_API_REST** module. The goal is testing REST contracts—resources/URIs, HTTP methods/statuses, validation, idempotency, caching, authentication, authorization, and error handling—using **Java/Spring or equivalent stacks**. Focus: **every test knows its exact inputs, post-run state, and isolation from other tests**; CI must provide reproducibility evidence and bounded cleanup.

After this lesson, you will be able to:

1. Distinguish isolation at **test, method, class, suite, job, database, and external-service** boundaries.
2. Design minimal, explicit, deterministic, clearly owned fixtures.
3. Choose transaction rollbacks, SQL cleanup, dedicated DBs/schemas, or ephemeral containers per context.
4. Use **JUnit 5, Spring Boot Test, Testcontainers, Flyway, MockMvc, and real HTTP**.
5. Prevent cross-test leaks across **caches, Redis, message brokers, files, clocks, and async processes**.
6. Run parallel CI without shared mutable data or accidentally wiping real environments.
7. Evaluate tests across HTTP status, database state, idempotency, multi-tenant security, and repeatability.

Examples use **Java 17+, Spring Boot 3.x, JUnit Jupiter, PostgreSQL, and Testcontainers**. Repository/entity/DTO names in code are hypothetical Orders domain contracts for learners to implement. Never run sample DB cleanup scripts against shared or production environments.

## 2. Three Invariants of Trustworthy Test Data

**Isolation:** every input and precondition test T relies on is created by T or fixtures owned by T. Never require “run the create-customer test first”.

**Repeatability:** identical code, schema, and seeds yield identical logical outcomes regardless of test order or machine clock. For randomness or time, inject controlled sources and assert invariants rather than guessing UUIDs.

**Cleanup:** once a test finishes, reused environments retain zero side effects beyond permitted bounds. With disposable containers/DBs, **destroying the environment** is valid cleanup. When reusing environments, clean DBs, caches, queues, object storage, filesystems, and background workers alike.

A well-structured test follows:

~~~text
Given  schema_version + seed_minimal + controlled_clock
When   send HTTP request (authentication, headers, JSON)
Then   assert status, headers, body, committed state and events
Finally cleanup owned data or discard isolated environment
~~~

Do not equate **idempotency** with cleanup: retrying the same key prevents duplicating a single business operation, yet separate test runs still need distinct namespaces and lifecycles.

### Cross-Contamination Sources Matrix

| State Source | Symptom | Isolation Boundary |
| --- | --- | --- |
| PostgreSQL rows / sequences | Unique conflicts, wrong counts, unexpected IDs | Dedicated DB/schema or transaction cleanup |
| Redis cache / rate limiter | Stale GETs, random HTTP 429s | Unique key prefix, scoped flush, ephemeral container |
| Kafka / RabbitMQ brokers | Old messages trigger consumers | Namespaced topics/consumer groups, test broker |
| Object storage / files | Exports see files from earlier tests | Isolated bucket/prefix/temp dir |
| Mock servers | Stubs from prior tests match wrongly | Reset expectations every test |
| App singletons / static state | Leftover counters/tokens/feature flags | Reset or avoid mutable globals |
| Clocks / time zones / randomness | Expired tokens, shifted dates | Inject Clock/Random/ID generators |
| Background jobs | Workers write rows after cleanup finishes | Stop/quiesce workers, bounded awaits, discard DB |
| Search indexes / CDNs | Eventual consistency, cross-tenant stale caches | Test namespaces and reconciliation |
| CI runners / jobs | Parallel runs share DBs or keys | Dedicated environment and credentials per job |

## 3. Choosing Isolation Strategies by Test Layer

Not every test needs real PostgreSQL. Place isolation at the **lowest layer that still proves the target behavior**.

| Test Type | Data & Infrastructure | Confidence Achieved |
|---|---|---|
| **Unit** | In-RAM object factories, fake clocks, stub repositories | Pure logic; proves neither SQL nor HTTP |
| **MVC slice** (`@WebMvcTest`) | Mocked services, Spring MVC/Security filters | Routing, validation, JSON, status/headers |
| **Repository slice** (`@DataJpaTest`) | Real or test DB, per-test transaction | Entity mappings, queries, constraints; watch rollbacks |
| **Spring Boot integration** | App context + PostgreSQL Testcontainers | HTTP → service → transaction → DB |
| **Multi-service integration** | Real broker/Redis/DB, dedicated namespaces | Async delivery, dedup, caching, retries |
| **End-to-end** | Isolated deployment/test-run systems | Cross-service flows and recovery |
| **Contract test** | Mock provider or real provider sandbox | Request/response schemas without production data |

**Rules:** SQL unique constraint failures cannot be proven by having Mockito throw an exception. Optimistic locking and concurrent commits require a DB with production-like semantics. JWT signature checks cannot be proven via Security Test's **jwt()**, which synthesizes a mock Authentication.

Common traps:

- **`@DataJpaTest`** usually rolls back each test transaction; fine for query tests, yet hides bugs triggered only at real commit.
- **`MockMvc`** calls Spring MVC **without HTTP sockets**; synchronous calls can share the test thread and roll back with the test context. With real servers using **`RANDOM_PORT` / `TestRestTemplate` / `WebTestClient`**, requests run on separate server threads/transactions; test-thread rollbacks **do not erase** server commits.
- Async listeners, schedulers, and outbox relays run independent transactions outside the test thread's rollback.
- **`@DirtiesContext`** rebuilds the Spring context—it never resets shared PostgreSQL/Kafka/Redis; overusing it slows CI while leaving external state polluted.
- Always verify tests run **individually**, **per class**, and **as an arbitrarily ordered full suite**.

## 4. Fixtures Are Minimal Business Specifications, Not Production Dumps

A fixture should explain **why records exist**, rather than stuffing every field with arbitrary values:

~~~text
tenant-a has buyer-1 with scope orders:write
tenant-b has buyer-2 forbidden from reading tenant-a orders
cart-42 belongs to tenant-a with one in-stock item
addr-8 belongs to buyer-1
order ord-501 is COMMITTED with one OrderCreated outbox row
~~~

Never copy production databases into CI: they may hold **PII, tokens, passwords, card numbers, audit logs**, and excessive volume. Use **synthetic** data such as `example.invalid` emails, non-production IDs, fake amounts, and test-key-signed access tokens.

### Object Mother, Builders, and Factories

Illustrative test fixture factory:

~~~java
public final class OrderFixtures {
    private OrderFixtures() {}

    public static final UUID TENANT_A = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");
    public static final UUID TENANT_B = UUID.fromString(
        "22222222-2222-4222-8222-222222222222");

    public static CreateOrderRequest validCreateOrder() {
        return new CreateOrderRequest("cart-42", "addr-8");
    }

    public static OrderEntity committedOrder(
            UUID id, UUID tenantId, String reference) {
        return OrderEntity.testCreated(
            id, tenantId, reference,
            "CREATED", 180000L, "VND");
    }
}
~~~

`OrderEntity.testCreated` is domain/test factory code to implement, not a Spring API. When tests vary one field, use builders with **minimal valid defaults** (e.g., a cart in tenant A). Never let a fixture factory silently populate 20 tables or call external APIs, which wrecks reproducibility and cleanup.

**Fixed vs random IDs?** When tests assert exact IDs or wire FKs across fixtures, fixed UUIDs **inside an isolated DB** keep failures readable. When multiple jobs share a sink that cannot be isolated, **namespace by run ID** or mint per-run unique IDs and assert against returned IDs. Never treat unique IDs as a substitute for isolation.

### Seeds and Migrations Serve Different Roles

- **Migrations** define structure and invariants: tables, indexes, unique constraints, enums, FKs.
- **Reference seeds** define immutable app config data (e.g., currencies), versioned alongside migrations.
- **Test fixture seeds** create per-scenario tenants, users, carts, and orders; never embed test fixtures inside production migrations.
- **Expected results / golden files** capture contracted outputs; never blindly “update snapshots” to silence broken code.

Every test should depend solely on **properly migrated schemas** and declared fixtures—never run tests against manually tweaked dev databases.

## 5. Spinning Up Disposable PostgreSQL with Testcontainers

For Spring Data JPA REST APIs, containerized PostgreSQL tests **UNIQUE constraints, JSONB, locking, transaction isolation, and SQL** that H2 often misses. One container per class/suite can be shared **within a single test run**; never point multiple CI jobs at one shared database just for speed.

Typical Spring Boot 3.x / JUnit 5 dependencies include **spring-boot-starter-test**, **org.testcontainers:junit-jupiter**, **org.testcontainers:postgresql**, PostgreSQL JDBC driver, and Flyway if used. The setup below uses **`@DynamicPropertySource`** without requiring `@ServiceConnection`.

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
class OrdersPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("orders_it")
            .withPassword("test-only-password");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void databaseIsAvailable() {
        assertTrue(postgres.isRunning());
    }
}
~~~

Imports come from Spring Test, JUnit Jupiter, and Testcontainers. **Testcontainers requires Docker/container runtime on CI runners**, image-pull access, and startup time within CI timeouts; example passwords apply strictly to isolated test DBs—never production credentials.

Because `@Container` is **static**, its lifecycle follows the test class via the JUnit extension. When classes share Spring's ApplicationContext cache, align datasource/container lifecycles so cached contexts never retain JDBC URLs to stopped containers. Use **suite/context-scoped containers** or constrain context caching intentionally. Never enable **reusable containers** in CI by default: cross-run reuse breaks clean-slate assumptions without strict resets.

### Using Flyway/Liquibase for Schemas

Run **the same migrations as production (same version)** rather than letting Hibernate `ddl-auto=create` skip real unique indexes and check constraints.

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
~~~

This YAML assumes Flyway and JPA are present; dependencies are not auto-installed. Hibernate `validate` catches entity/schema drift without replacing migration tests. **Reference data** may live in standard migrations; **scenario fixtures** should never pollute production migrations.

### Speed vs Reuse Scope

- **Per-method container:** maximal isolation, heavy startup cost; makes sense for DB upgrade tests.
- **Per-class container + cleanup:** balanced speed and isolation.
- **Per-suite container + per-class schema/DB:** faster, yet complicates pool/schema management and parallelism.
- **Per-CI-job container:** prevents cross-job pollution; containers/volumes disappear on job end.

Track runtime, flakiness rates, debugging friction, and SQL fidelity to production.

## 6. Transaction Rollbacks: Useful, Yet Not Universal

A `@DataJpaTest` with `@Transactional` rolls back after each test, discarding changes made **within the Spring Test-managed transaction**:

~~~java
@DataJpaTest
class OrderRepositoryTest {
    @Autowired OrderRepository orders;

    @Test
    void findOrderByTenantAndReference() {
        OrderEntity seeded = orders.save(
            OrderFixtures.committedOrder(
                UUID.fromString(
                    "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
                OrderFixtures.TENANT_A, "fixture-order-1"));

        assertThat(orders.findByTenantIdAndExternalReference(
            OrderFixtures.TENANT_A, "fixture-order-1"))
            .contains(seeded);
        // Data inside the test transaction rolls back.
    }
}
~~~

**Critical exceptions:**

1. **`RANDOM_PORT` + `TestRestTemplate`** communicates over sockets; servers run on separate threads/transactions, so test-thread rollback **never removes** server commits.
2. **`@Async`, schedulers, broker consumers, and external HTTP clients** run in separate transactions/processes.
3. **`REQUIRES_NEW`** commits independent transactions outside test rollback scope.
4. **Redis, caches, brokers, files, and object storage** never roll back with JDBC.
5. Deferred constraints, commit-time triggers, and post-commit event dispatch fire only on **real commits**, which rollback tests miss.

**Never slap `@Transactional` onto full HTTP integration tests just for “auto-cleanup”.** Clean up at the actual boundary under test.

## 7. Controlled SQL Data Cleanup

When databases are reused across methods, treat **reset-before** as the primary guarantee: each test begins clean even if the previous test skipped teardown. **Reset-after** helps tidy up, yet will not run if the JVM/container crashes. Both can be combined when appropriate.

Spring Test supports `@Sql`:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Sql(
    scripts = "/sql/clean-owned-fixtures.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED))
class OrdersHttpIT {
    // Database is reset before each test.
}
~~~

That SQL file is a **project-owned test resource**, not generated by this lesson. On a **fully isolated** test PostgreSQL instance, an example script looks like:

~~~sql
-- Run ONLY on dedicated test containers/databases.
TRUNCATE TABLE
    order_items,
    outbox_events,
    idempotency_records,
    orders,
    carts,
    addresses
RESTART IDENTITY;
-- Preserve reference tables and Flyway schema history.
~~~

**Never add `TRUNCATE ... CASCADE` recklessly** to bypass FK errors: CASCADE can wipe out-of-scope tables like user permissions or reference data. Fix deletion order/scope or separate DBs instead of widening blind wipes.

**Safety rules:** run cleanup only with test credentials on unmistakably test-scoped DBs; check endpoints/DB names; never touch staging/production; preserve migration metadata. If tests run **in parallel on one DB**, global cleanup wipes sibling tests' fixtures—use **isolated schemas/DBs** or run global-cleanup tests sequentially.

`@Sql` **`ISOLATED` transaction mode** requires a compatible transaction manager. If another test transaction holds locks, isolated cleanup can block; execute resets **before business transactions open**, never mid-flight with active async writers.

When global DB resets are impossible, use **tracked cleanup**: record created row IDs or test-run namespaces per fixture, delete child-to-parent, and assert zero leftover test rows. Combine TTLs and periodic sweepers for off-DB artifacts rather than relying solely on `@AfterEach` when processes can crash.

## 8. HTTP Tests Must Verify Committed Data

Sending **`POST /api/v1/orders`** over real HTTP and reading back DB state:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderCreateHttpIT {
    @Autowired TestRestTemplate http;
    @Autowired OrderRepository orders;
    @Autowired OutboxRepository outbox;

    @Test
    void createPersistsOrderAndOutbox() {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.setBearerAuth("signed-test-token");
        headers.set("Idempotency-Key", "order-create-it-1");

        HttpEntity<CreateOrderRequest> request =
            new HttpEntity<>(
                OrderFixtures.validCreateOrder(), headers);

        ResponseEntity<OrderResponse> reply =
            http.postForEntity(
                "/api/v1/orders", request, OrderResponse.class);

        assertThat(reply.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        UUID id = reply.getBody().id();
        assertThat(reply.getHeaders().getLocation().getPath())
            .isEqualTo("/api/v1/orders/" + id);
        assertThat(orders.findById(id)).isPresent();
        assertThat(outbox.countByAggregateIdAndEventType(
            id, "OrderCreated")).isEqualTo(1L);
    }
}
~~~

This is a **skeleton**: supply cart/address fixtures, DTOs/repositories, cleanup, and a test issuer/keys. **The string `"signed-test-token"` is not valid by itself**; replace it with a token signed by a test issuer or scoped test auth without disabling SecurityFilterChain.

With **`MockMvc`**, spring-security-test's **`jwt()`** tests 201/401/403 without a real issuer, yet **verifies neither signature, issuer, nor audience**. Add separate tests with real Bearer tokens against mock JWKS/introspection when security verification is required.

**Never rely on auto-increment IDs** to assume clean state; assert by business key/tenant, related counts, and real commits. Read back from the DB in a fresh transaction so test persistence-context caches do not mislead assertions.

## 9. Fixtures Must Represent All HTTP States

| Test Case | Seeded Data | Expectation |
|---|---|---|
| GET existing | Order in tenant A | 200 + contracted DTO |
| GET missing | Uncreated ID | 404, zero data leaked |
| GET unauthorized | Order in tenant B | 403/404 per policy |
| POST missing field | JSON omitting shippingAddressId | 400 validation |
| POST duplicate external reference | Committed order with same tenant/reference | 409, zero new rows/outbox |
| POST retry same key | Stored idempotency result with same fingerprint | Replay same ID, zero new events |
| PATCH stale If-Match | Order with higher version | 412, no overwrite |
| GET matching If-None-Match | Current representation's ETag | 304, empty JSON body |
| Rate limiter | User A bucket empty, user B has tokens | 429/200 isolated per user |
| Async operation | PENDING job / unready output | 202 / GET status per contract |

Avoid dumping every scenario into one global database. Each test should own purposeful fixtures with clear ownership and cleanup boundaries.

Two-tenant example:

~~~text
tenant A: buyer-1, cart-42, addr-8, order ord-a
tenant B: buyer-2, cart-77, addr-9, order ord-b

caller A GET /orders/ord-a => 200
caller A GET /orders/ord-b => 404 (resource-hiding policy)
caller B GET /orders/ord-a => 404
~~~

Tenant IDs must come from verified principals/memberships, never JSON body fields. If the API specifies 403 instead of 404 for unauthorized access, align fixtures and tests with that contract.

### A Reproducible HTTP Contract

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <signed-test-access-token>
Idempotency-Key: it-run42-create-1
Content-Type: application/json
Accept: application/json

{"cartId":"cart-42","shippingAddressId":"addr-8"}
~~~

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
Content-Type: application/json

{"id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","status":"CREATED"}
~~~

IDs and tokens above are **illustrative**, not server-mandated IDs. Real tests extract the ID from the response to check Location, JSON schema, and DB persistence. Retrying with the **same Idempotency-Key and body** replays the same resource; **same key, different body** returns 409 per contract with zero new outbox rows. Pair test assertions with an **OpenAPI contract validator** in CI—keeping in mind OpenAPI neither creates nor cleans up fixtures.

## 10. IDs, Idempotency Keys, and Namespaces in Parallel Tests

When suites touch shared resources, values like `orderRef`, `idempotencyKey`, Redis keys, and filenames must not collide. A **test run namespace** such as **`it-run42-shard2`**:

~~~text
orderRef     = testRun + ":checkout-create"
idempotency  = testRun + ":POST:/orders:case-1"
redisKey     = "it:" + testRun + ":tenant-a:orders-read"
objectPrefix = "it/" + testRun + "/exports/"
brokerGroup  = "it-" + testRun + "-inventory"
~~~

This is a naming pattern, not built-in Spring syntax. Validate run ID characters/lengths and never concatenate untrusted input into paths, SQL, or Redis keys. **Unique IDs prevent collisions without replacing isolation or cleanup**: old DB rows, broker messages, and Redis keys still linger until TTL/cleanup.

For **retrying a single request**, keep Idempotency-Key and payload identical; across **two independent tests**, use distinct keys or isolated DBs. Never mint a new key on every retry and falsely report duplicate-order bugs.

### Clocks, Time Zones, and Randomness

Token-expiration or billing-date tests can fail when CI host clocks/time zones differ. Inject clocks and use fixed values:

~~~java
@Configuration
class ClockConfiguration {
    @Bean
    Clock appClock() {
        return Clock.systemUTC();
    }
}

@TestConfiguration
class FixedClockTestConfiguration {
    @Bean
    @Primary
    Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC);
    }
}
~~~

Services call **`Instant.now(clock)`**; tests explicitly import the fixed clock without letting `@Primary` leak into production. JWT decoders may use their own validator clock, so freezing the domain `Clock` **does not automatically** keep JWTs unexpired. Control **Locale, ZoneId, JSON formatting, sorting, and PRNG seeds** as well. For rate limiters, use monotonic `TimeSource` for elapsed durations rather than wall-clock time.

## 11. Redis, Caches, and Limiters Are Test Data Too

A GET test can hit a **cached response from an earlier test** even after PostgreSQL was truncated. A user's rate limiter bucket may still be depleted, causing sporadic HTTP 429s.

- Use a **dedicated Redis container per CI job** or prefix keys with **`it:<testRun>:`**, cleaning only keys matching that prefix.
- Never run **`FLUSHALL`/`FLUSHDB` on shared Redis**. Not even staging is a free-for-all sandbox.
- TTLs expire old keys yet **provide zero immediate isolation**; reset state or namespace per test.
- Reset in-memory caches, circuit breakers, counters, and mutable test singletons involved in requests.
- For multi-tenancy, verify cache/limiter keys scope by principal + tenant + route group; **never use raw Bearer tokens as keys**.

Prefix-scoped cleanup:

~~~text
prefix = "it:" + testRun + ":"
SCAN matching prefix + "*", delete verified keys in batches
ensure background writers are stopped from creating new keys
never call KEYS * or FLUSHALL on shared Redis
~~~

SCAN is not an atomic snapshot; active workers can write keys mid-cleanup. Quiesce writers or destroy ephemeral containers to guarantee clean state.

**HTTP caching** involves ETag, If-None-Match, Cache-Control, and Vary: 304s are valid only for the caller/tenant's matching representation/validator, never serving tenant B's cached payload to A.

## 12. Brokers, Outbox, and Off-Database Resources

Transactional outbox tests leave **order rows, outbox events, inbox records, and broker messages**. After DB cleanup, a still-running relay can publish old messages and repopulate consumer tables. Always **quiesce → verify → clean up**, or use disposable environments.

| Component | Strategy |
| --- | --- |
| Kafka / RabbitMQ broker | Ephemeral instance or `testRun`-prefixed topics/queues |
| Consumer group | Dedicated group per suite; never reuse offsets |
| EventId | One ID per fact; **redelivery preserves ID** |
| Inbox dedup | Dedicated DB or cleanup scoped by consumer/`testRun` |
| DLQ | Dedicated test queue, permissions, and retention |
| Scheduled relay | Stop / bounded await before cleanup |
| Object storage | Test bucket or `runId` prefix with verified cleanup |
| Mock HTTP server | Reset stubs and request journal after every test |

Never assert fixed Kafka **offsets**, which depend on topic history. Assert **eventId, aggregate ID/version, and final side effects**. For async checks, use Awaitility instead of `Thread.sleep`:

~~~java
await().atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> assertThat(inventoryRepository
        .countReservationsFor(orderId)).isEqualTo(1L));
~~~

Requires Awaitility and a running consumer. On timeout, log **eventId, outbox status, attempts, consumer lag/error category** without dumping tokens/PII. Never stretch timeouts endlessly to hide design bugs.

### Testing Duplicate Delivery

~~~text
1. Seed committed order + outbox event E.
2. Relay sends E; consumer inserts inbox(E) and reserves stock.
3. Consumer DB commits, yet broker ACK is lost.
4. Redeliver E; consumer sees inbox(E) and skips second reservation.
5. Assert inbox(E) = 1, reservation(order) = 1.
6. Clean up DB and topic under the same test-run ID.
~~~

If consumers call Payment APIs or send emails **outside** the inbox transaction, use downstream idempotency or a secondary outbox; an inbox row alone cannot guarantee external side effects execute only once.

### Mocking External Services and Files

- Use **WireMock/MockWebServer** for 200/404/429/503, timeouts, malformed JSON, and retries; reset stubs and recorded requests.
- CI must never hit live payment, SMS/email, or external providers. Restrict outbound test calls to allowlisted hosts using sandbox credentials.
- For files, use JUnit **`@TempDir`** or isolated object prefixes. Cleanup must verify paths reside under the test root—never delete parent directories computed from untrusted input.
- For external sandboxes, mint unique external references, cap rates, and invoke the sandbox's cleanup API without creating user-visible side effects.

## 13. Security and Multi-Tenant Authorization Fixtures

Fixtures need **at least two principals, two tenants, distinct scopes, and an unauthorized resource**. Testing only with an all-powerful admin misses BOLA/IDOR and cross-tenant cache leaks.

~~~java
@Test
void tenantCannotReadOtherTenantOrder() throws Exception {
    mockMvc.perform(get("/api/v1/orders/{id}", orderOfTenantB)
            .with(jwt()
                .jwt(j -> j.subject("buyer-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders:read"))))
        .andExpect(status().isNotFound());
}
~~~

**`jwt()` in spring-security-test creates a synthetic Authentication**, skipping signatures, issuers, audiences, and expiry. To test decoders, pass **test-key-signed** Bearer tokens against a mock JWKS/introspection server and assert 401 + `WWW-Authenticate` on invalid tokens. Never disable SecurityFilterChain to pass tests.

Security fixtures also need session/CSRF state for cookie routes; Bearer-only APIs must test unauthenticated OPTIONS preflight and tokenless POST returning 401. Interleave two callers in tests to catch tokens/tenants mistakenly cached in singletons.

Never record access tokens or personal data in HTTP snapshots or CI logs; use stable error codes instead of localized prose assertions.

## 14. Parallel CI: Isolate Before Increasing Concurrency

If test A inserts an order in a shared DB while test B runs **`TRUNCATE`**, flakiness is guaranteed. Partition cleanly:

| Execution Scope | Required Independent Boundary |
| --- | --- |
| CI jobs / shards | Separate DB/container/queue namespaces and credentials |
| JVM forks | Separate schema/DB/key prefix, or sequential suite |
| Classes sharing context cache | Never mutate global beans or test singletons |
| Parallel methods | Per-method fixtures; never wipe each other's DB |
| Async workers | Correlation/operation scope; stop/await before cleanup |

**Pragmatic split:** run unit/slice tests in parallel; run full-DB-cleanup integration tests sequentially **within each job**, while running multiple CI jobs in parallel when each owns its own container. Increase intra-job parallelism only after proving namespaces, dedup, and cleanup never collide.

JUnit 5 **`@ResourceLock`** coordinates within one JVM/JUnit engine—it **cannot lock** a database shared across two independent CI runners. `@DirtiesContext` slows startup and **never resets shared brokers/DBs**. Do not serialize an entire suite just to work around an unowned shared fixture.

## 15. Designing a Reproducible, Safe CI Pipeline

A trustworthy pipeline starts from **exact schema versions, controlled test data, isolated environments, and pinned toolchains**. Failures must distinguish **code, data, infrastructure, and timeout** causes instead of simply saying “test failed”.

Recommended flow:

~~~mermaid
flowchart TD
    A[Checkout exact commit] --> B[Pin JDK, build tool, dependency versions]
    B --> C[Unit tests without DB]
    C --> D[Start Testcontainers / mock servers]
    D --> E[Run schema migrations]
    E --> F[Seed per-test fixtures]
    F --> G[HTTP, security, integration, concurrency tests]
    G --> H[Check for leaks and assert cleanup]
    H --> I[Destroy containers and test resources]
    I --> J[Archive redacted reports and diagnostics]
~~~

Illustrative GitHub Actions workflow for fast tests (runner container support still must be verified):

~~~yaml
name: REST tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    timeout-minutes: 25
    env:
      SPRING_PROFILES_ACTIVE: test
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: gradle
      - name: Unit and standard integration tests
        run: ./gradlew --no-daemon test
~~~

**Note:** this lesson **does not run Gradle or generate workflow files**. If your project separates an **`integrationTest`** task, define the suite/task in the build file and wire it explicitly rather than assuming it exists. Set build timeouts, pin dependency/container versions, and for stricter supply-chain security use **action SHA pinning**, image digests, and least-privilege permissions.

### Data and Secrets in CI

- CI uses **test-only credentials and isolated endpoints**, never exposing production secrets to untrusted pull requests.
- Every job/shard owns its DB, Redis namespace, broker group, and object prefix. **Run IDs are not secrets**, yet must be validated.
- Container startups require clear timeouts; never fall back to a shared DB when Docker fails.
- Run teardown even on failure, while never assuming teardown survives **runner kills**—use disposable infrastructure and TTL cleanup for artifacts.
- Test reports/logs must **redact Authorization, cookies, tokens, and PII**, with restricted retention and download access.
- Never dump full PostgreSQL tables or raw broker payloads into public CI artifacts for debugging.
- If seeds ever derive from real environments, enforce strict **data anonymization** and approvals; synthetic fixtures remain the default.

### Guaranteeing Local Reproducibility

Any test should be reproducible from **the same commit, JDK/dependencies, and container images** using versioned fixture inputs. Log CI run ID, test class/method, PRNG seed, DB/schema version, and broker topic **without logging secrets**. A failure appearing only in full-suite runs points to **shared state**—never paper over it with sleeps or three automatic retries.

## 16. Diagnosing Flaky Tests by Root Cause

| Symptom | Common Root Cause | How to Verify |
|---|---|---|
| Passes solo, fails in suite | Shared fixtures, order dependence | Run in reverse order; inspect setup/cleanup |
| Random 409 on POST | Duplicate external reference / idempotency key | Check tenant/key, DB uniqueness, test namespace |
| 429 during GET-only test | Rate-limiter cache not reset | Check prefix/key/TTL and identity |
| 404 right after 201 create | Async TX / replica / cache lag | Read primary DB, bounded await, check consistency |
| Duplicate outbox events | Retry/ACK loss, broken dedup | Compare eventId and business state; fault inject |
| Sudden invalid JWT | Expired token, key/time skew | Fixed clock/issuer, test JWKS rotation |
| Fails in CI, passes locally | Different PostgreSQL/locale/timezone/JDK | Pin versions, export safe metadata |
| Cleanup hangs | Worker holding DB lock, `@Sql` isolated lock | Inspect active TXs/locks; stop workers |
| Random port collision | Fixed port or shared mock server | `RANDOM_PORT`, ephemeral ports, per-test servers |
| Leaked files/cache | Cleanup wipes PostgreSQL only | Inventory all external side effects |
| Rollback test passes, prod fails | Commit-time bug or separate HTTP server thread | Real HTTP + commit test + DB readback |

**Invariant-driven debugging:** before a test, assert expected fixture/row counts; afterward, assert outcomes and zero leftover test-owned rows. Retain **safe diagnostics** briefly for triage rather than blindly increasing timeouts, adding retries, or deleting assertions.

For concurrency bugs, rerun suites repeatedly or randomize order **in an isolated environment** to reproduce—one pass does not prove flakiness is gone. When simulating crashes/failovers, distinguish “test-injected fault” from “unintended runtime instability” using correlation-ID logs.

## 17. Matrix for Verifying Cleanliness and Correctness of REST APIs

| Test | Input Data Condition | Required Evidence |
|---|---|---|
| GET 200 | Entity in tenant A exists | Contracted DTO/status, right tenant |
| GET 404 | Missing ID or unauthorized | Zero owner/foreign resource leaked |
| POST 201 | Valid cart/addr | One order + one outbox committed |
| POST 400 | Missing/invalid JSON field | Zero business data written |
| POST 401/403 | Missing auth/scope | Zero order/idempotency/outbox rows |
| POST 409 | Same key, different fingerprint | Zero new events/rows |
| Retry same key/payload | Prior stored outcome | Replays same order, outbox count = 1 |
| PATCH 412 | Stale ETag/revision | No overwrite |
| GET 304 | Valid validator for caller | Empty body, cache headers per contract |
| Rate 429 | Principal bucket empty | Valid Retry-After, other users unaffected |
| Lost broker ACK | Event published, producer unaware | Redelivery with same eventId, side effect = 1 |
| Consumer fails pre-commit | Inbox and mutation roll back | Retry succeeds cleanly |
| Parallel CI shards | Dedicated namespace/DB per job | Zero order dependence, zero cross-truncates |
| Redis/broker unavailable | Explicit failure policy | No infinite retries or silent limit bypass |
| Test killed mid-run | Old run artifacts may remain | New run stays isolated; TTL/reaper cleans later |
| Cleanup finished | Workers quiesced, owned data deleted | Zero test fixtures left in reused resources |

Never rely solely on HTTP status codes to assume commits succeeded. For transactions and async flows, always perform **state readbacks** from the source of truth and test boundary failures. Cover **negative scenarios**, not just happy paths.

## 18. Exercise: Turning an Orders API Suite into Hermetic CI

Suppose a legacy test suite suffers from: all tests sharing `orders_dev`, fixed user/cart IDs, class-wide `@Transactional` combined with `RANDOM_PORT` HTTP calls, stale Redis keys, a background Kafka consumer, and 4 CI shards. Full-suite runs intermittently hit 409 on order POSTs or 429 on GETs.

Practice tasks:

1. Build an **inventory of all state**: PostgreSQL tables/transactions, idempotency, outbox, inbox, Redis, Kafka, files, clocks, static fields, and external APIs.
2. Assign boundaries for **unit, MVC slice, repository, HTTP integration, and async integration**. Specify where real PostgreSQL is needed vs mocks.
3. Set up PostgreSQL Testcontainers, run production migrations, and build minimal **tenant A/B** fixtures and Order/Cart/Address factories.
4. Implement **reset-before** or disposable DBs/schemas; prove cleanup affects only the test environment without breaking sibling shards.
5. Inject **`Clock.fixed`** for ETag/cache expiry and order timestamps; add separate decoder tests with signed test JWTs.
6. Write HTTP 201 + DB readback tests, plus 400/401/403/404/409/412 verifying zero outbox events on denied requests.
7. Test Idempotency-Key retries and consumer redelivery asserting **business side effect = 1** under concurrency and lost broker ACKs.
8. Run 4 CI shards with isolated namespaces; kill/restart one shard and confirm sibling jobs stay unaffected while stale artifacts expire via TTL.
9. Build a flakiness/error/latency report recording run IDs and schema versions while **excluding tokens/PII**.
10. Compare pre/post CI duration and flakiness rates: reuse contexts/containers only **where isolation remains proven**.

**Deliverables:** test data plan, fixture factories, SQL/migration strategy, Spring/JUnit tests, resource lifecycle spec, CI workflow, and before/after matrix proving order-independent execution.

## 19. Checklist and Conclusion

- **Input data:** minimal, synthetic, scenario-clear fixtures with explicit ownership and zero cross-test dependencies.
- **Schema:** versioned migrations; never tweak dev DBs by hand.
- **Isolation:** explicitly pick rollbacks, scoped cleanup, or disposable DBs/containers.
- **Commits:** test real HTTP and async at actual transaction boundaries; never expect test-level rollbacks to clean everything.
- **Off-DB:** Redis, brokers, caches, files, external mocks, and workers each have explicit lifecycles.
- **Time/IDs:** Clock/Random/namespaces are controlled; never assert arbitrary auto-increments or offsets.
- **Security:** two tenants, distinct permissions, test JWT issuer/audience; never use production data or leak CI secrets.
- **Parallelism:** every shard owns isolated resources; never truncate or `FLUSHALL` shared stores.
- **Cleanup:** reset-before, teardown/TTL, crash tolerance, and verified empty test-owned scope.
- **Reproducibility:** identical commit + toolchain + migrations + seeds yield identical invariants, with safe failure diagnostics.

**Conclusion:** Test data management is system design, not a couple of table-delete lines after `@Test`. A trustworthy REST API suite requires **purposeful fixtures, transaction/infrastructure-accurate isolation boundaries, clearly owned cleanup, reproducible clocks and namespaces, and shared-nothing CI**. Only once those guarantees hold can tests reliably protect HTTP contracts, access control, and business consistency free from execution-order bias.
