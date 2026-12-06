# Testcontainers for Integration Dependencies with Real Data

## 1. Why Does a REST API Need Tests Against Real Dependencies?

Suppose **Orders API** is built with Java/Spring Boot, using PostgreSQL for orders, Redis for API rate limits, and a message broker for events. The team already has hundreds of unit tests, `MockMvc` controller tests, and H2 repository tests. Yet in production, failures occur:

- Two concurrent `POST /orders` requests with the same `Idempotency-Key` create two orders because PostgreSQL's unique constraint behavior differs from H2's emulation.
- A query using `jsonb`, `ON CONFLICT`, `FOR UPDATE SKIP LOCKED`, partial indexes, or row-level security breaks when moving from H2 to PostgreSQL.
- “Rollback after each test” tests all pass, yet over real HTTP servers data still commits because request transactions execute on separate threads.
- The app publishes events to a broker consumed separately; tests mocking only the publisher miss duplicate or dropped events.
- Tenant-scoped caching passes with fake objects yet uses flawed Redis keys, serving stale data to another tenant.

**Testcontainers** lets tests launch ephemeral containers running **real services**: PostgreSQL, Redis, Kafka, and more. The app connects via dynamic host/port details, and containers are cleaned up afterward. This tests **drivers, SQL dialects, schema migrations, transactions, caches, and protocols** far closer to production than mocks.

“Real data” here means **data written, read, locked, constrained, and processed by real storage engines**. Never copy real customer data into tests—create synthetic fixtures with known expectations covering multiple tenants, states, and error paths.

This lesson belongs to the **Testing** chapter of the **INTEGRATION_API_REST** module, focusing on REST APIs with URIs, methods, HTTP statuses, pagination, caching, idempotency, OpenAPI, auth/authz, and error handling in Java/Spring or equivalent stacks. Testcontainers is a core piece of testing those contracts.

### Learning Objectives

After this lesson, you will be able to:

1. Decide cleanly which components to **mock**, run in Testcontainers, or test end-to-end.
2. Configure JUnit 5, Spring Boot, and Testcontainers with real PostgreSQL; understand `@ServiceConnection` and `@DynamicPropertySource`.
3. Run schema migrations and fixtures on ephemeral databases without order dependencies or cross-test leakage.
4. Write integration tests for HTTP statuses, tenant access control, SQL/transactions, idempotency, and side effects.
5. Spin up Redis or broker containers when protocol behavior is under test.
6. Design reproducible CI pipelines with proper timeouts, diagnostic logs, and resource budgets.

## 2. Placing Testcontainers Properly in a Testing Strategy

| Test Type | Real Components | Replaceable Components | Catches Well | Limitations |
|---|---|---|---|---|
| **Unit test** | Functions/classes, pure policies | DB, network, clock, broker | Calculations, validation, state transitions | Does not prove real DB/driver behavior |
| **Controller/web slice test** | MVC validation/filters/serialization in configured slice | Services/repositories via mocks | HTTP binding, JSON, 400/401/403, app-level CORS | Does not prove SQL constraints, transactions, or containers |
| **Repository integration test** | JPA/JDBC, PostgreSQL container, migrations/schema | HTTP controllers, downstreams | Queries, unique/FK/indexes, locking, native SQL | Does not cover full HTTP path or auth |
| **Application integration test** | Spring context, HTTP layer, DB container, services | Some external partners via fakes | REST contract to DB commit, security/filters, errors, idempotency | Does not prove CDN, browsers, or real external providers |
| **Component integration test** | API + DB + Redis/broker, related workers | Hard-to-control third-party systems | Caching, message delivery, retries, outbox/inbox | Higher cost; requires concurrency management |
| **End-to-end/sandbox test** | Wired systems, optionally browser/provider sandboxes | Few components | Deployment integration, network, config, UX | Slow, externally coupled, harder to isolate |

Testcontainers **does not automatically turn a test into an E2E test**. A repository test against a PostgreSQL container still tests only the repository. A `MockMvc` test with a real DB covers MVC + service + DB without traversing real HTTP sockets. To verify ports, proxies, TLS, cookies, and real HTTP clients, run `@SpringBootTest(webEnvironment = RANDOM_PORT)` with `TestRestTemplate` or `WebTestClient`; to test browser CORS, add dedicated browser tests.

Conversely, avoid containers for every unit test. Retry/backoff policies, quota math, parsers, and state machines belong in fast tests with fake dependencies and controllable clocks. Reserve Testcontainers for boundaries where **real-dependency differences** determine correctness.

## 3. Example Architecture: Orders API with PostgreSQL

Illustrative contract:

| HTTP | Resource | What Must Be Proven |
|---|---|---|
| `POST /api/tenants/{tenantId}/orders` | Create order with `Idempotency-Key` | Unique key works; replay creates no duplicate; different body yields 409 |
| `GET /api/tenants/{tenantId}/orders/{orderId}` | Read order | Enforces `orders.read`, membership, owner, and tenant; outsiders get 403/404 per policy |
| `GET /api/tenants/{tenantId}/orders?page=...` | List orders | Pagination/totals count only rows caller may view |
| `PATCH /api/tenants/{tenantId}/orders/{orderId}` | Conditional update | State/version/owner checked at DB; prevents lost updates |
| `GET /api/orders/{id}/events` | View business changes | Outbox/inbox data matches each operation |

PostgreSQL schema example using real app migrations, illustrated via SQL:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_subject VARCHAR(160) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor >= 0),
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uk_orders_tenant_idempotency
        UNIQUE (tenant_id, owner_subject, idempotency_key)
);

CREATE INDEX idx_orders_tenant_owner_created
    ON orders (tenant_id, owner_subject, created_at DESC, id DESC);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
~~~

This schema is **illustrative**, not a full production app. Real systems bind users/tenants via verified principals, membership tables, richer state fields, and stricter foreign keys. DB unique constraints act as the multi-pod barrier against races; checking `SELECT ... WHERE key = ?` before `INSERT` **is insufficient** under concurrent requests.

**Value of real PostgreSQL:** verifies `JSONB`, constraints, time zones, `ON CONFLICT`, row locks, isolation levels, and extensions that H2 emulates incompletely.

## 4. Preparing JUnit 5, Spring Boot, and Testcontainers

### 4.1. Execution Prerequisites

Developer machines and CI runners need a Testcontainers-supported container runtime (typically Docker Engine/daemon or a properly configured compatible runtime). Testcontainers controls containers via the Docker API. Some CI runners deny container privileges; in that case tests should fail at setup rather than silently falling back to H2 and reporting green.

Verify upfront:

- The test JVM process can reach the container runtime.
- Runners can pull/start images; use internal registries or mirrors in restricted networks.
- Sufficient RAM, CPU, disk space, and startup timeout budget exist.
- Ports map dynamically; never assume test PostgreSQL listens on `localhost:5432`.
- Tests never depend on pre-running containers or leftover data from prior runs.
- Production credentials never appear in environment variables or fixtures.

For this module, prioritize **PostgreSQL containers** because SQL semantics matter. Simple validation-status handler tests need no PostgreSQL.

### 4.2. Gradle Dependencies

`build.gradle` example for Spring Boot 3.x, Java 17+, and JUnit Jupiter. Align versions via your project's **Spring Boot BOM / Testcontainers BOM** rather than mixing incompatible versions:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
    testImplementation 'org.springframework.security:spring-security-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

If production uses Flyway or Liquibase, include your project's migration dependency so **the exact same migrations** run in tests. Modern Flyway releases may require a PostgreSQL-specific Flyway module; check your BOM and config. Never replace real migrations with handwritten test-only SQL and claim deployment compatibility.

For Maven, declare equivalent dependencies in `test` scope with BOM-managed versions. In multi-module builds, ensure test modules see container dependencies without accidentally bundling Testcontainers into production runtime artifacts.

### 4.3. Two Ways to Wire the JDBC URL into Spring

**Option A — Spring Boot 3.1+ `@ServiceConnection`:** convenient with `spring-boot-testcontainers`. Spring Boot auto-generates connection details from supported container types, minimizing boilerplate:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class ApplicationDatabaseIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_test")
            .withUsername("orders_test")
            .withPassword("test-only-password");

    @Test
    void applicationContextStartsWithRealPostgres() {
        // Spring uses JDBC connection details from the PostgreSQL container.
        // Requires matching entities/migrations in the application.
    }
}
~~~

**Option B — `@DynamicPropertySource`:** flexible when `@ServiceConnection` is unavailable or custom properties are needed. Pick **one approach** per datasource so configuration origin stays clear:

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PostgresPropertiesExample {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
~~~

Option B only illustrates property registration: running a Spring test still requires `@SpringBootTest` or a Spring test slice. `@DynamicPropertySource` requires the static container field to be started by the JUnit extension before Spring reads properties. `@ServiceConnection` supports JDBC and other Boot-supported connections depending on container type and Spring Boot version.

**Never hardcode mapped ports**: Testcontainers maps container port `5432` to a random host port. Always use `getJdbcUrl()` / `getMappedPort(...)` or connection details.

## 5. Running Real Migrations and Managing Fixtures

### 5.1. Migrations Must Match the Application

When Spring Boot initializes the DataSource from the container, Flyway/Liquibase (if enabled) runs migrations before service tests hit the DB:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
~~~

`ddl-auto: validate` fits **migration-managed schemas**: Hibernate verifies mappings without auto-creating tables that would hide missing migrations. Adjust accordingly for Liquibase, and never enable competing schema generators simultaneously.

Why run real migrations?

- Verifies `UUID`, `JSONB`, `TIMESTAMPTZ`, defaults, and unique constraints.
- Proves migrations execute cleanly on an **empty** DB without manual fixes.
- Confirms JPA entities/repositories align with the physical schema.
- Catches PostgreSQL syntax unsupported by H2 and vice versa.
- Simplifies schema evolution by re-running clean environment bootstrapping.

Testcontainers **does not run migrations automatically**; Spring/Flyway/Liquibase configuration handles that. A started container with unconfigured migrations proves nothing about schema compatibility.

### 5.2. Small, Explicit, Independent Fixtures

Design fixtures around the exact scenarios to prove:

| Tenant | Subject | Order | Status | Test Purpose |
|---|---|---|---|---|
| A | `alice` | A-101 | NEW | Valid owner |
| A | `bob` | A-102 | PAID | Another user in same tenant |
| B | `charlie` | B-201 | NEW | Different tenant |
| A | `alice` | A-103 | CANCELLED | Terminal state blocking updates |

Use fixed valid UUIDs or builder-generated IDs; avoid wall-clock dependencies unless needed. Test data must contain zero production PII. Fresh databases per test class or isolated schemas prevent cross-case coupling.

Parameterized SQL seeding with `JdbcTemplate`:

~~~java
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

class OrderDataFixture {
    static final UUID TENANT_A = UUID.fromString(
        "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");
    static final UUID TENANT_B = UUID.fromString(
        "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb");
    static final UUID ORDER_A = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");
    static final UUID ORDER_B = UUID.fromString(
        "22222222-2222-4222-8222-222222222222");

    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void seed() {
        jdbc.update("DELETE FROM outbox_events");
        jdbc.update("DELETE FROM orders");
        jdbc.update("""
            INSERT INTO orders(
                id, tenant_id, owner_subject, idempotency_key,
                request_hash, amount_minor, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ORDER_A, TENANT_A, "alice", "seed-a", "hash-a",
            320_000L, "NEW");

        jdbc.update("""
            INSERT INTO orders(
                id, tenant_id, owner_subject, idempotency_key,
                request_hash, amount_minor, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ORDER_B, TENANT_B, "charlie", "seed-b", "hash-b",
            450_000L, "NEW");
    }
}
~~~

This class is an **illustrative fixture**, not a standalone test: in real projects, place `@BeforeEach` in the Spring-enabled test class or call a fixture helper component from setup. Delete `outbox_events` before `orders` to satisfy foreign keys. For larger schemas, clean in dependency order or use scoped truncation; avoid reckless `TRUNCATE ... CASCADE` when tests share a DB.

### 5.3. Watch Out for `@Transactional` in Integration Tests

Common misconceptions:

- Repository tests running on the test thread can use Spring Test's `@Transactional` rollback for isolation.
- `MockMvc` typically runs synchronously on the test thread, yet `REQUIRES_NEW`, async tasks, or separate workers commit independently.
- `@SpringBootTest(webEnvironment = RANDOM_PORT)` sends HTTP over a **separate server thread/transaction**. Rolling back the test method **never rolls back commits made by HTTP requests**.
- Message consumers, schedulers, outbox publishers, and async callbacks run their own transactions outside the test-method annotation.

For real-port HTTP tests, design explicit cleanup for committed rows, isolated DBs/schemas, unique tenants/keys, or scoped container lifecycles rather than relying on test rollback.

### 5.4. Data Isolation Levels

| Strategy | Pros | Cost / Risk |
|---|---|---|
| Fresh PostgreSQL container per test class | Simple control, zero cross-class leakage | Container startup overhead |
| Shared container across classes, per-test cleanup | Faster on large suites | Leaks if cleanup incomplete; parallel execution hard |
| Separate database/schema per test | Safer parallel runs | More complex migration/schema/context management |
| Transaction rollback in repository tests | Very fast and convenient | Does not cover multi-thread or async requests |
| Unique fixture IDs per test | Reduces collisions | Needs cleanup or TTL to prevent bloat |

Never enable global **container reuse** in CI purely for speed: reproducibility and clean lifecycles outweigh a few saved seconds. Testcontainers offers reuse as a local optimization, not a substitute for fixture isolation.

## 6. REST Integration Tests with a PostgreSQL Container

### 6.1. Spring Boot + MockMvc + Real DB

Suppose `GET /api/tenants/{tenantId}/orders/{orderId}` requires `SCOPE_orders.read`, maps `sub` to owner, and returns 404 when unauthorized. The test below uses a real PostgreSQL container for service/repository and `MockMvc` for HTTP/filter chains. Matching entities/controllers/services must exist in the app; this is an **integration test skeleton** seeding fixtures directly.

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderIsolationIT {
    private static final UUID TENANT_A = UUID.fromString(
        "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");
    private static final UUID TENANT_B = UUID.fromString(
        "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb");
    private static final UUID ORDER_A = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");
    private static final UUID ORDER_B = UUID.fromString(
        "22222222-2222-4222-8222-222222222222");

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void seedOrders() {
        jdbc.update("DELETE FROM outbox_events");
        jdbc.update("DELETE FROM orders");
        insert(ORDER_A, TENANT_A, "alice", "fixture-a");
        insert(ORDER_B, TENANT_B, "charlie", "fixture-b");
    }

    void insert(UUID id, UUID tenantId, String owner, String key) {
        jdbc.update("""
            INSERT INTO orders(
                id, tenant_id, owner_subject, idempotency_key,
                request_hash, amount_minor, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, id, tenantId, owner, key, "fixture-hash", 320_000L, "NEW");
    }

    @Test
    void ownerCanReadOwnOrder() throws Exception {
        mvc.perform(get("/api/tenants/{t}/orders/{o}",
                TENANT_A, ORDER_A).with(jwt()
                .jwt(j -> j.subject("alice")
                           .issuer("https://login.example.test"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(ORDER_A.toString()));
    }

    @Test
    void callerCannotReadOtherTenantsOrder() throws Exception {
        mvc.perform(get("/api/tenants/{t}/orders/{o}",
                TENANT_B, ORDER_B).with(jwt()
                .jwt(j -> j.subject("alice")
                           .issuer("https://login.example.test"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
            .andExpect(status().isNotFound());
    }

    @Test
    void missingScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/tenants/{t}/orders/{o}",
                TENANT_A, ORDER_A).with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_profile"))))
            .andExpect(status().isForbidden());
    }
}
~~~

To run this test, provide the domain implementation matching the contract and seed `tenant_memberships` if the API enforces membership via a separate table. The sample uses `owner_subject` directly to focus on Testcontainers DB wiring; never omit membership or identity mapping in production.

**Crucial distinction:** `spring-security-test`'s `.with(jwt())` injects a synthetic `JwtAuthenticationToken`, so this test **does not verify** real signatures, issuers, audiences, expirations, or JWKS via a decoder. It verifies scope rules, controller/service logic, and real PostgreSQL queries. To prove the resource server rejects ID tokens, wrong audiences, or forged signatures, write dedicated tests passing `Authorization: Bearer <real-signed-token>` against a test JWKS and real `JwtDecoder`. Testcontainers supplies a real DB, not real JWT auth tests automatically.

### 6.2. Repository Slice Tests Using PostgreSQL Instead of H2

When verifying JPA repositories alone with `@DataJpaTest`, Spring Boot replaces the DataSource with an embedded DB by default unless disabled:

~~~java
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class OrderRepositoryIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // @Autowired OrderRepository repository;
    // @Autowired TestEntityManager entityManager;
    // Test concrete SQL/constraints/locking here.
}
~~~

Depending on Spring Boot version and slice config, migrations/beans may need explicit enabling. Check DataSource logs to confirm the JDBC URL points to the container rather than H2 or a local DB. If migrations do not run automatically in the slice, configure them appropriately instead of generating a different schema.

### 6.3. When to Use RANDOM_PORT?

To test headers and serialization over a real HTTP socket:

~~~java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
class OrdersHttpIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;

    // http.exchange(...) sends through the real HTTP server.
    // If the API requires access tokens, issue proper test tokens
    // and test the real SecurityFilterChain/JwtDecoder.
}
~~~

`RANDOM_PORT` binds the **Spring application port**, whereas `getMappedPort(5432)` is the **PostgreSQL container port**—two completely separate ports. Real-port tests verify the full HTTP stack, yet require cleaning committed rows. Never run parallel classes against a shared DB doing `DELETE FROM orders` in `@BeforeEach` or they will wipe each other's data.

## 7. Where Testcontainers Shines

### 7.1. Database-Level Constraints and Idempotency

On `POST /orders`, application code often checks whether an operation exists before inserting. Two concurrent requests can both observe it missing; the DB unique constraint is the final guard against duplicates.

Tests must prove:

1. Same tenant + caller + key + fingerprint: single order/logical effect, replayed response points to the same resource/operation.
2. Same key, different fingerprint: returns 409 without altering the initial order.
3. Different tenant or caller: keys remain scoped per contract, never returning someone else's cached outcome.
4. Concurrent threads/pods inserting: unique violations are handled at the transaction boundary without executing further queries inside a rollback-only transaction.
5. With an outbox, both order and outbox intent commit or roll back atomically.

Direct SQL verification of uniqueness:

~~~sql
INSERT INTO orders(
    id, tenant_id, owner_subject, idempotency_key,
    request_hash, amount_minor, status
) VALUES (
    '11111111-1111-4111-8111-111111111111',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    'alice', 'create-001', 'hash-1', 320000, 'NEW'
);

-- Second insert with identical tenant, owner, and key
-- but different id must violate uk_orders_tenant_idempotency.
~~~

To test real races, synchronize callers with a `CountDownLatch`/barrier, hit the service or HTTP endpoint, and collect outcomes rather than running two sequential calls and assuming race safety. Finally query the DB to assert **`COUNT(*)=1`** and exact outbox count—2xx statuses alone are not enough.

### 7.2. Transactions and Rollback/Commit

Inject a fault after inserting the order and before inserting the outbox to prove the local transaction rolls back both. Inject a fault after commit and before the publisher sends the event to prove the outbox still holds the event for redelivery. Inject a fault after sending the event and before marking `published_at` to prove consumer deduplication works.

These tests carry far greater weight on real PostgreSQL because transaction isolation, locking, and unique constraints match production. Testcontainers **does not make broker and DB operations into one distributed transaction**; outbox/inbox/idempotency and side-effect counts remain essential.

### 7.3. PostgreSQL-Specific Syntax and Semantics

Patterns best tested against real PostgreSQL:

~~~sql
-- Claim outbox batch across workers without contending on the same rows.
SELECT id
FROM outbox_events
WHERE published_at IS NULL
ORDER BY created_at, id
FOR UPDATE SKIP LOCKED
LIMIT 50;
~~~

~~~sql
-- Conditional upsert by business key.
INSERT INTO orders(
    id, tenant_id, owner_subject, idempotency_key,
    request_hash, amount_minor, status
)
VALUES (?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (tenant_id, owner_subject, idempotency_key)
DO NOTHING;
~~~

`SELECT ... FOR UPDATE SKIP LOCKED` must run inside a transaction with an appropriate claim/lease step; selecting and immediately committing releases the lock. `ON CONFLICT DO NOTHING` alone does not solve **same key, different fingerprint**: after a skipped insert, read the committed record and compare fingerprints to return 409 or replay properly.

### 7.4. Row-Level Security and Tenant Isolation

If production relies on PostgreSQL RLS, test against real PostgreSQL:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy ON orders
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

ALTER TABLE orders FORCE ROW LEVEL SECURITY;
~~~

Inside the test transaction, set the server-verified tenant context:

~~~sql
SELECT set_config(
    'app.tenant_id',
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    true
);
~~~

Then `SELECT * FROM orders` (without WHERE) must return only Tenant A rows. After the transaction ends, reuse the pooled connection for Tenant B and verify only B rows appear; with missing context, verify fail-closed behavior. **DB roles with BYPASSRLS or superuser bypass RLS**, so test using a non-bypass application role. RLS scopes only by tenant; ownership, membership, and scopes still require service or deeper DB policy checks.

### 7.5. Pagination and Deterministic Ordering

With multiple rows sharing `created_at`, `ORDER BY created_at DESC` alone yields unstable pages. Seed two rows with identical timestamps to prove `id DESC` is needed as a tie-breaker. For keyset cursors:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenantId
  AND owner_subject = :subject
  AND (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
~~~

Test SQL tuple comparisons, sorting, indexes, and time zones on real PostgreSQL. Verify `COUNT(*)` or total metadata never leaks foreign tenants. Clients can tamper with cursors; bind filters/tenants inside cursors or re-check authorization rather than trusting parameterized queries alone.

## 8. Redis in Testcontainers: Testing Caching and Rate Limiting

When apps use Redis for order caching, sessions, idempotency caches, or distributed rate limits across instances, in-memory mocks miss TTLs, key collisions, atomic scripts, and connection failures.

Starting Redis with `GenericContainer` and `@DynamicPropertySource`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class RedisCacheIT {
    @Container
    static GenericContainer<?> redis = new GenericContainer<>(
        DockerImageName.parse("redis:7.2-alpine"))
        .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    @Test
    void cacheUsesRedisConnection() {
        // Test through Spring's real RedisTemplate/CacheManager.
        // Seed key, read back, and assert TTL or invalidation.
    }
}
~~~

Match the production Redis version and pin image tags. Include `spring-boot-starter-data-redis` in the app when Redis is used. `GenericContainer` supplies only the container and port; the app still needs real clients, serializers, and Redis configuration.

Key cases to test:

- Two tenants sharing an order ID or relative URI: cache keys must include tenant and permission scope to prevent cross-tenant leaks.
- TTL expiration and invalidation after PATCH/DELETE: never serve stale data.
- Concurrent quota requests from two clients sharing a key: token-bucket/Lua operations must be atomic without “double-counting” or bypassing quota.
- Redis unavailable: verify fail-open/fail-closed policy; never falsely claim callers exceeded quota when the store failed unless configured to fail closed.
- Never reuse keys across tests; clean up scoped Redis namespaces or use dedicated test DBs.

**Never test GET cache hits alone:** verify DB side effects, TTLs, role-change invalidation, and Redis restart behavior if required by the product.

## 9. Broker Containers, Outbox, and Consumers

For Kafka/RabbitMQ, pick the **dedicated Testcontainers module** and matching image version. Real broker containers verify serializers, keys/partitions, consumer groups, and pub/sub protocols. Testcontainers Kafka APIs evolve across versions—follow your project's documented version rather than copying deprecated classes.

Illustrative flow:

~~~mermaid
sequenceDiagram
    participant T as Integration test
    participant A as Orders API
    participant D as PostgreSQL container
    participant O as Outbox publisher
    participant B as Broker container
    participant C as Consumer
    T->>A: POST /orders + Idempotency-Key K
    A->>D: TX: order + outbox
    D-->>A: COMMIT
    A-->>T: 202 or 201 per contract
    O->>D: Claim outbox
    O->>B: Publish OrderCreated
    B->>C: Deliver event
    C->>D: Deduplicate and update projection
    T->>D: Await final state condition with deadline
~~~

For outbox consumers:

1. Seed order/outbox or call the REST API to create real rows.
2. Wait on a concrete condition (event processed, projection row exists)—never sleep a fixed 5 seconds.
3. Redeliver the same event ID to verify inbox/deduplication keeps logical side effects at 1.
4. Crash the publisher **after broker receipt and before marking published**; allow duplicate publishes while proving the consumer executes business logic once.
5. Verify events carry correct tenant, correlation ID, schema version, and zero sensitive data.
6. Namespace topics/consumer groups or clean up explicitly so parallel tests do not collide.

Use bounded condition waits (e.g., Awaitility) instead of blind `Thread.sleep`. Testcontainers supplies a real broker without magically verifying third-party REST APIs or external provider state.

### 9.1. When to Mock External Providers

Never hit live payment or email providers in integration tests. For external systems:

- Use **fake adapters / WireMock / MockWebServer** returning controlled outcomes: success, post-effect timeout, HTTP 429/503, duplicate webhooks.
- Use provider sandboxes in a separate contract suite when verifying real third-party semantics.
- Store sandbox tokens/secrets in CI secret stores; never commit them to tests.
- Test HTTP request/response mapping, idempotency keys, retries, and timeouts in the adapter.

Dependencies whose **data and lifecycle we own** (DB, Redis, brokers) suit Testcontainers. Dependencies with external real-world side effects (payment gateways) suit mocks and bounded sandbox contract tests.

## 10. Structuring Suites to Stay Fast and Reliable

### 10.1. Avoid Starting Containers on Every Method Unnecessarily

`@Container static` with `@Testcontainers` gives **class-level** lifecycle: started before the class's tests and stopped afterward. Instance `@Container` fields restart per method, impacting suite speed dramatically.

Organize by layer:

- Unit tests: numerous, run continuously, zero containers.
- Web slice tests: fast, focused on auth/validation/serialization.
- Repository integration tests: grouped by feature against real PostgreSQL.
- Application integration tests: REST → DB → outbox flows.
- Broker/Redis tests: only where those features are truly exercised.
- Sandbox E2E: minimal set, separate job when operationally required.

**Spring ApplicationContext caching vs container lifecycle:** if multiple test classes share a cached Spring context while each class starts and stops its own static container, a reused context can hold stale JDBC URLs pointing to a **stopped** container. Align container and context lifecycles: share one suite/context-scoped container, differentiate context configs deliberately, or avoid caching contexts bound to short-lived resources. Never mask lifecycle bugs with infinite test retries.

### 10.2. Images, Ports, and Wait Strategies

Pin production-compatible image tags such as `postgres:16-alpine` (or immutable digests for strict reproducibility) rather than `latest` in CI. `PostgreSQLContainer` ships with built-in DB readiness waits; `GenericContainer` needs an explicit wait strategy suited to the real service.

~~~java
import java.time.Duration;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> service = new GenericContainer<>(
    DockerImageName.parse("redis:7.2-alpine"))
    .withExposedPorts(6379)
    .waitingFor(Wait.forListeningPort())
    .withStartupTimeout(Duration.ofSeconds(90));
~~~

`container started` does not mean every internal subsystem is ready. For brokers or migrating DBs, wait on real readiness or seeded conditions. Never mask design bugs with huge timeouts. On CI failures, archive container logs, app logs, exception causes, and **redacted** connection URLs.

### 10.3. Parallel Tests and Isolation

Running parallel tests against shared DBs/containers requires planning:

- Unique tenant/user/key per test with scoped cleanup.
- Or separate schemas/databases per test suite.
- Never let one test run `TRUNCATE orders` while another reads/writes it.
- Isolate Kafka topics/consumer groups and Redis key prefixes.
- Cap test concurrency to CI CPU/RAM and DB pool sizes; resource-starved slowdowns are not necessarily business bugs.

When testing races, **trigger contention explicitly inside one test** using barriers/latches and private fixtures—never rely on random parallel test execution hoping to reproduce a bug.

### 10.4. Cleanup and Resource Lifecycles

Testcontainers manages container lifecycles, yet DB fixtures, messages, cache keys, and external artifacts still require per-test cleanup. Never default to `withReuse(true)` in CI or tests expecting blank state. On failures, collect container logs and stack traces before tearing down resources.

## 11. CI/CD for Container-Backed Integration Tests

Typical CI pipeline:

~~~text
Checkout source
    |
    v
Setup JDK/Gradle + cache dependencies (never cache test databases)
    |
    v
Verify runner access to container runtime
    |
    v
Unit tests / web slice tests
    |
    v
Testcontainers integration tests
    |- Pull and start PostgreSQL image
    |- Run schema migrations on clean DB
    |- Seed controlled test fixtures
    |- Run REST/JPA/security tests
    |- Cleanup + archive logs on failure
    v
Report JUnit XML + coverage + build status
~~~

On managed CI runners, configure Docker socket/daemon access according to runner security policy; some containerized executors omit Docker API access by default. Never “fix” it by exposing Docker sockets publicly or granting reckless privileges. In air-gapped CI, mirror images into internal registries. Testcontainers also uses helper lifecycle containers (e.g., cleanup sidecars); configure runners so they operate securely rather than disabling protections blindly.

### 11.1. Splitting Test Commands by Purpose

Gradle can define separate `integrationTest` tasks with dedicated source sets or tags depending on project setup. A simple approach uses JUnit tags:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class PostgresOrderIT {
    @Test
    void queryUsesRealDatabase() {
        // Testcontainers + application configuration.
    }
}
~~~

Configure JUnit Platform/Gradle to filter tags accordingly: fast unit tests on every edit, integration tests on PRs, and sandbox/E2E tests on schedule. Testcontainers suites **must actually execute in CI** before merge if they guard migrations and data integrity.

### 11.2. Diagnosing Test Failures by Root Cause

| Symptom | Likely Cause | Where to Check |
|---|---|---|
| `Could not find a valid Docker environment` | Runner lacks Docker API access | Runtime/permissions/socket, not repository bug |
| Cannot pull `postgres:...` | Registry/network/auth | Network/mirror/pinned image tag |
| `Connection refused` during Spring boot | Container not started, wrong port, or stale cached context | Startup logs, connection details, lifecycle |
| `relation orders does not exist` | Migrations skipped, wrong schema/search_path | Flyway/Liquibase logs, active DB/schema |
| Unexpected unique constraint behavior | Migration or business key mismatch | Constraint name, actual DDL, fixtures |
| Passes solo, fails in suite | Shared data/container/context, race, parallel cleanup | Isolate fixtures, context lifecycle, clocks |
| Async test intermittently fails | Fixed sleep, consumer/worker still running | Bounded condition waits + diagnostics |
| Passes locally, times out in CI | Weak runner resources, slow image pull, CPU throttling | Startup timings, memory/CPU, wait strategy |
| Security test using `jwt()` stays green with broken decoder | Authentication bypassed by mock | Add signed bearer JWT + real JWKS tests |

Distinguish **container infrastructure unready** from **data/HTTP assertion failures**. Never disable integration tests simply because CI is slow; improve suite structure, dependency caching, and controlled image mirrors.

## 12. Security and Data Hygiene in Test Environments

A test PostgreSQL container can hold sensitive debug state. Even locally or in CI, uphold baseline rules:

- **Never copy production data** into images/fixtures; generate synthetic or properly anonymized datasets.
- **Never commit production credentials**, JWT secrets, client secrets, or payment tokens into tests.
- **Never expose fixed DB ports publicly** unnecessarily; let Testcontainers bind ephemeral ports locally.
- **Never log raw access tokens, cookies, or PII**, even in shared CI output.
- **Test tenant isolation and BOLA** using A/B fixtures; an unguessable ID is not authorization.
- **Run with production-like DB roles**, especially for RLS and permissions; never test RLS as superuser and declare policies working.
- **CORS is browser-enforced**; `MockMvc` or `curl` inspects headers without proving full browser security.
- **Test real error codes**: 401 bad token, 403 missing scope, 404 unauthorized resource, 409 idempotency conflict, 429 quota, 503 overload—not only 200 happy paths.
- **Emit zero real external side effects**: use fake adapters or quota-protected sandboxes for payments/emails.

Testcontainers builds a trustworthy environment for **data**, yet does not automatically verify the entire security model. Tests carry value only when assertions express the permissions, data, and behaviors you intend to protect.

## 13. REST Testing Matrix with Testcontainers

| Scenario | Required Real Dependency | Key Assertions |
|---|---|---|
| PostgreSQL migrations on empty DB | PostgreSQL | Schema, indexes, constraints, JPA mappings |
| `POST /orders` replay same key | PostgreSQL | Single order/operation, identical resource ID |
| Two concurrent create-order requests | PostgreSQL | Unique business key, zero duplicate effects |
| Same key, different body | PostgreSQL | HTTP 409, DB unchanged |
| GET order across tenants | PostgreSQL + Spring web/security | 403/404, zero B data returned |
| GET paginated list | PostgreSQL | Stable order, counts scoped to tenant/owner |
| PATCH with stale ETag | PostgreSQL | 412 when using `If-Match`, version not overwritten |
| Worker using `SKIP LOCKED` | PostgreSQL | Two workers never claim the same row simultaneously |
| RLS across pooled connections | PostgreSQL | Tenant context never bleeds across transactions |
| Cache key collision across tenants | Redis + PostgreSQL if fallback exists | A never receives B's JSON |
| Distributed rate limiter | Redis, simulated concurrent callers/instances | Atomic quota, 429 scoped to right consumer |
| Outbox publish & duplicate events | PostgreSQL + broker | Zero lost intents; consumer creates zero duplicate side effects |
| Timeout after provider committed effect | Stateful fake provider | Reconciles with identical idempotency key |
| Access token wrong audience | Spring Resource Server + test JWT/JWKS | 401 from real decoder |
| Preflight and ACAO | Spring MVC/Security | Accurate CORS headers; never confuse with browser E2E |
| API during real DB outage | PostgreSQL container with fault injection | Mapped error response; no infinite retries |

Avoid the trap of “we have a container so let's test everything in one giant test”. Keep **one primary invariant** and clean fixtures per test, layering suites to cover the full API contract.

## 14. Practice Exercises

### Exercise 1 — Migrate Repository Tests from H2 to PostgreSQL

An existing `@DataJpaTest` uses H2. The repository relies on native `ON CONFLICT`, `JSONB`, and a unique index on tenant/idempotency key.

Requirements: declare `PostgreSQLContainer`, `@ServiceConnection`, `@AutoConfigureTestDatabase(replace = NONE)`, and required dependencies. Enable real migrations, write a test inserting the same key twice to verify unique violation, and test native `JSONB` queries in PostgreSQL.

**Criteria:** JDBC URL points to the container rather than H2; schema comes from migrations; tests fail if the unique constraint is dropped or native SQL breaks.

### Exercise 2 — Verify BOLA Against Real Data

Set up two tenants: A (An/Bình) and B (Chi). Seed an order for An and one for Chi. The API requires `orders.read`.

Requirements: use `MockMvc` + PostgreSQL container to verify An reads A's order (200), gets 404 on B's order per policy, 403 when missing scope, and 401 without a token. Then explain why `jwt()` does not verify signatures/audiences and design a real decoder test.

**Criteria:** multi-tenant records live in a real DB, cross-tenant access fails, and a separate auth integration test is planned.

### Exercise 3 — Concurrent Order Creation with Same Idempotency-Key

Fire 20 concurrent requests sharing `tenant, subject, key, fingerprint`. The current service checks `findByKey` then `save`, producing duplicates under load.

Requirements: design a unique constraint, transaction conflict handling, same-key replay, and a barrier-synchronized multi-thread test. Verify `COUNT(*)=1`, identical operation responses, and a single logical outbox effect. Also verify same key + different fingerprint returns 409.

**Criteria:** test reproduces real races without relying on single-JVM `synchronized`.

### Exercise 4 — Redis Cache Must Not Leak Tenants

The app caches `GET /orders?page=1` under key `orders:page:1`. Source data sits in PostgreSQL while Redis holds cached responses.

Requirements: run PostgreSQL + Redis containers; seed tenants A/B; call the API as A then B on the same path; prove the old key leaks, fix keys to include tenant/caller/permission/filter, and test that B never sees A's data. Add invalidation tests after PATCH.

**Criteria:** real cache hits/misses and DB state are tested end-to-end rather than asserting key strings in Java alone.

### Exercise 5 — Testing Outbox and Duplicate Messages

The app writes order + outbox in one PostgreSQL transaction, a publisher sends to a broker, and a consumer updates a projection.

Requirements: start PostgreSQL and broker containers, simulate publisher crash after sending and before setting `published_at`, redeliver the event, and verify the consumer produces one side effect. Use bounded condition waits instead of fixed sleeps.

**Criteria:** real DB/broker evidence demonstrating resilience to at-least-once delivery.

### Exercise 6 — Designing Reliable CI and Runtime Budgets

A pipeline has 180 integration tests. Every test method launches a new PostgreSQL container on tag `latest`, runs `TRUNCATE` under parallel execution, and frequently fails with `Connection refused`.

Requirements: redesign around class/suite container lifecycles, pinned images, fixture isolation, context-caching policies, concurrency limits, logs, and CI failure reporting. Separate infrastructure errors from assertion errors, and state which cases belong in unit tests without containers.

**Criteria:** deterministic execution on Docker-enabled runners without order dependence, cross-test wipes, or missing diagnostic logs.

### Exercise 7 — Why Test-Method Rollback Is Insufficient

A `@SpringBootTest(webEnvironment = RANDOM_PORT)` class puts `@Transactional` on a test method sending `POST /orders`, yet the order remains in the DB afterward.

Requirements: explain server-thread transactions vs `MockMvc`, propose cleanup or isolated schemas/databases, and account for outbox and async workers. Write a second test proving prior-case data never alters outcomes.

**Criteria:** never assumes test-thread rollback covers separate HTTP or consumer threads.

## 15. Self-Check Questions

1. **Does Testcontainers use production data?** Neither required nor recommended; it runs real engines with synthetic fixtures.
2. **Does adding Testcontainers turn unit tests into E2E?** No; test level depends on the actual code and boundaries exercised.
3. **Why avoid hardcoding `localhost:5432`?** Hosts/mapped ports are dynamically allocated; use connection details or `getJdbcUrl()`.
4. **Difference between `@ServiceConnection` and `@DynamicPropertySource`?** One lets Boot auto-wire connection details while the other sets dynamic properties explicitly; use only one per datasource.
5. **Why does `@DataJpaTest` care about `@AutoConfigureTestDatabase`?** Slices replace DataSources with embedded DBs by default.
6. **Does test-method rollback undo a POST sent over `RANDOM_PORT`?** Not guaranteed; the server handles requests in separate threads/transactions.
7. **How do you verify idempotency under races?** Fire concurrent requests and check DB unique constraints plus side-effect counts, not just two sequential calls.
8. **Does `jwt()` in MockMvc check real JWT signatures?** No; test real Bearer tokens through a trusted decoder/JWKS.
9. **When is real Redis needed?** When TTLs, atomic operations, serialization, key collisions, or caching semantics must be proven.
10. **Does Testcontainers run migrations and enforce RLS automatically?** No; migrations and DB roles/permissions are app/test responsibilities.
11. **Why do tests pass solo yet fail as a full suite?** Usually shared state, incomplete cleanup, container lifecycle mismatches, context caching, or uncontrolled concurrency.
12. **Should tests use fixed sleeps waiting on consumers?** No; poll business conditions with deadlines and diagnostics on timeout.

## 16. References and Implementation Checklist

References to verify APIs for your exact versions:

- **Testcontainers for Java — Getting Started:** https://java.testcontainers.org/quickstart/junit_5_quickstart/
- **Testcontainers — JUnit 5 Jupiter:** https://java.testcontainers.org/test_framework_integration/junit_5/
- **Testcontainers — PostgreSQL module:** https://java.testcontainers.org/modules/databases/postgres/
- **Testcontainers — Networking and ports:** https://java.testcontainers.org/features/networking/
- **Spring Boot — Testcontainers support, service connections:** https://docs.spring.io/spring-boot/reference/testing/testcontainers.html
- **Spring Boot — Testing slices:** https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html
- **Spring Framework — Dynamic Property Sources:** https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html
- **Spring Security — Testing:** https://docs.spring.io/spring-security/reference/servlet/test/index.html
- **PostgreSQL — Transactions, Constraints and Row Security:** https://www.postgresql.org/docs/current/

Before treating an integration test as proof of REST API protection, confirm:

- Did tests run the **real dependency type/version** (PostgreSQL, Redis, broker) without silently falling back to mocks/H2?
- Were schemas initialized via **real migrations**, with independent fixtures and synthetic data?
- Do connections use dynamic Testcontainers hosts/ports rather than pre-seeded local DBs?
- Do assertions verify **HTTP responses and DB/side-effect state** rather than status 200 alone?
- Were failure paths tested: unique conflicts, foreign tenants, missing scopes, timeouts, duplicate messages, and transaction rollbacks?
- Do tests separate `jwt()` security mocks from real JWT decoder checks?
- Are container lifecycles compatible with cached Spring contexts, and do parallel tests avoid deleting each other's data?
- Can CI runners execute containers with proper logs, reports, timeouts, and pinned images?
- Are non-DB/non-protocol rules still covered by fast unit tests?
- Are Testcontainers tests paired with needed contract and end-to-end tests rather than replacing them?

**Key takeaway:** Testcontainers brings **real integration dependencies** into Java/Spring test loops to prove invariants mocks cannot: schemas, constraints, transactions, queries, caching, and events. Maximum value comes from choosing the right boundaries, seeding purposeful fixtures, verifying real side effects, and keeping suites repeatable both locally and in CI.
