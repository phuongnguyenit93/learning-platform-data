# Real Data Stores in Test Environments When Query Behavior Affects Permissions

Not every authorization decision is determined solely by roles or authorities in the `SecurityContext`. In many applications, a user holds a broad `DOC_READ` authority yet may only view documents **they own**, belonging to a **tenant where they are still an active member**, not soft-deleted, and in an accessible state. In such cases, **database query results** become part of the security boundary.

If tests mock the repository to always return a valid document, tests can pass even when the production query omitted the `tenant_id` filter, skipped `owner_username`, or returned `deleted = true` rows. To properly verify data-driven security boundaries, you need a **real working data store in the test environment**, a schema with constraints and dialect close to production, and contrasting rows isolated across tests.

This lesson belongs to the **Data and Isolation** chapter of the `SPRING_SECURITY_TESTING` module. Within the scope of verifying authentication, authorization, and HTTP security on Servlet/Reactive, we will use `MockMvc`, a real Spring Security filter chain, Spring Data JPA, and PostgreSQL running via Testcontainers to prove allow/deny decisions come from **real queries**. The lesson also covers when to use `@WithMockUser` or mock JWT/OAuth2/OIDC, limits of rollback, caching, seed data, and how to translate these principles to `WebTestClient` with R2DBC.

> **Goal:** Do not stop at asserting HTTP 200, 403, or 404. Know which user was authenticated, what coarse authorities they hold, **which DB data caused them to be allowed or denied**, and whether the real query could leak another owner's or tenant's resources.

## 1. Why Is the Data Store Part of the Security Policy?

Suppose a document management system has these rules:

1. Endpoint `GET /api/documents/{id}` requires authority `DOC_READ`.
2. Users may only view documents where `documents.owner_username` equals the authenticated username.
3. Users must be an **active** member of the tenant holding the document, with read permission in that tenant.
4. Documents with `deleted = true` must never be returned, even when owner and tenant match.
5. A record denied by data conditions returns **404** per the illustrative API contract, avoiding disclosure that another tenant's document exists. Missing the coarse authority returns **403**; unauthenticated returns **401** under the example's HTTP Basic entry point.

```mermaid
flowchart TD
    A["GET /api/documents/101"] --> B{"Authenticated?"}
    B -- No --> C["401 (Basic entry point)"]
    B -- Yes --> D{"Has DOC_READ?"}
    D -- No --> E["403"]
    D -- Yes --> F["Query DB with id + owner + membership + deleted"]
    F --> G{Matching row returned?}
    G -- No --> H["404, no resource data disclosed"]
    G -- Yes --> I["200 + document content"]
```

These are **two complementary control layers**:

- **Coarse permissions in Spring Security:** `Authentication` and authorities checked by HTTP security or method security.
- **Data-state-dependent permissions:** the repository/service selects only rows matching owner, tenant membership, and document status **at query time**.

A test creating only `@WithMockUser(authorities = "DOC_READ")` does not prove the data conditions. A test calling `repository.findById(101)` directly with a test user does not prove HTTP filters protect the endpoint. Pick the right test layer and include integration cases connecting **authentication → authorization → query → response**.

## 2. Test Doubles and Real Databases Prove Different Things

| Test Approach | Executes Real SQL/Schema? | Catches Missing Owner/Tenant Filter in Query? | Suitable Goal |
|---|---|---|---|
| Mock repository returning `Optional.of(document)` | No | **No** | Unit testing service behavior once repository returns valid data. |
| Mock repository returning `Optional.empty()` | No | **No** | Unit testing mapping "not found" to 404/exception. |
| `@DataJpaTest` against real test DB | **Yes** | **Yes** if fixtures have contrasting rows | Testing JPQL/SQL, mappings, joins, soft deletes, query parameters. |
| `@SpringBootTest` + `MockMvc` + real repository | **Yes** | **Yes** and also tests HTTP authorization | End-to-end user → filter chain → service → repository → DB. |
| `@SpringBootTest` + real DB yet `@MockitoBean DocumentRepository` | **No** for that query | **No** | Testing other steps; cannot verify the data boundary. |
| `WebTestClient` + real R2DBC repository | **Yes**, if using real DB connection | **Yes** | Equivalent in WebFlux/Reactive. |

A **"real" database in tests** does not mean the production database. Normally run **the same database engine and compatible version as production** in a container with a controlled lifecycle. Never use real customer data and never let tests write to shared production/staging databases.

### Why Might H2 Not Be Enough?

H2 is useful for many simple unit/slice tests, yet it is not identical to PostgreSQL, MySQL, or SQL Server on syntax, data types, collation/case sensitivity, locks, RLS, JSON/arrays, indexes, transaction isolation, and native query behavior. When **query predicates affect authorization**, those differences can let tests pass while production returns wrong rows. This lesson's examples use PostgreSQL Testcontainers rather than in-memory H2 alone.

## 3. Data Model and Fixtures with Negative Controls

We use two tables:

```text
documents
  id              BIGINT PRIMARY KEY
  tenant_id       VARCHAR NOT NULL
  owner_username  VARCHAR NOT NULL
  title           VARCHAR NOT NULL
  deleted         BOOLEAN NOT NULL

tenant_memberships
  id              BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
  username        VARCHAR NOT NULL
  tenant_id       VARCHAR NOT NULL
  can_read        BOOLEAN NOT NULL
  active          BOOLEAN NOT NULL
```

User `u`'s permission to view document `d` is expressed by:

\[
\operatorname{CanRead}(u,d) =
\operatorname{HasAuthority}(u,\text{DOC\_READ})
\land (d.owner = u)
\land \neg d.deleted
\land \exists m\,[m.user=u \land m.tenant=d.tenant \land m.active \land m.canRead].
\]

The fixture set should contain **at least one row rejected by each condition**:

| Record | Tenant | Owner | Deleted | Relevant Membership | Can Alice View It? |
|---|---|---|---|---|---|
| Document 101 | A | alice | false | alice/A: active, canRead | **Yes**, if Alice has `DOC_READ`. |
| Document 102 | A | bob | false | alice/A: active, canRead | **No**: different owner in same tenant. |
| Document 103 | A | alice | true | alice/A: active, canRead | **No**: soft-deleted. |
| Document 201 | B | alice | false | alice has **no** membership in B | **No**: wrong tenant scope. |
| Document 301 | A | carol | false | carol/A: inactive | Denied for Carol, even though Carol is owner. |

Additionally, Bob owns 102 yet has `canRead=false` in tenant A: Bob also **cannot** view it merely by ownership. Thus each negative branch has one clear cause, avoiding a single record failing three conditions at once and hiding a deleted predicate.

## 4. Entities and JPA Queries That Actually Scope Data

Examples use Java 17+, Spring Data JPA, PostgreSQL, and Spring Security 6.x. To keep examples concise, both entities include only fields needed for the policy; in production add unique/index constraints, validation, and real schema migrations.

### Document

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "documents")
public class DocumentEntity {
    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "owner_username", nullable = false)
    private String ownerUsername;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private boolean deleted;

    protected DocumentEntity() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getOwnerUsername() { return ownerUsername; }
    public String getTitle() { return title; }
    public boolean isDeleted() { return deleted; }
}
```

### Tenant Membership

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "tenant_memberships")
public class TenantMembershipEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String username;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "can_read", nullable = false)
    private boolean canRead;

    @Column(nullable = false)
    private boolean active;

    protected TenantMembershipEntity() {}
}
```

### Repository: Filtering by ID, Owner, Membership, and Soft Delete in One Query

```java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface DocumentRepository
        extends JpaRepository<DocumentEntity, Long> {

    @Query("""
        select d from DocumentEntity d
        where d.id = :id
          and d.deleted = false
          and d.ownerUsername = :username
          and exists (
              select 1 from TenantMembershipEntity m
              where m.username = :username
                and m.tenantId = d.tenantId
                and m.canRead = true
                and m.active = true
          )
        """)
    Optional<DocumentEntity> findVisibleTo(
            @Param("id") long id,
            @Param("username") String username);
}
```

Notice we **do not** merely call `findById(id)` and check broad roles. The real query predicates determine whether a document leaves the persistence layer. Using `exists` for membership also prevents joining multiple membership rows from duplicating documents when membership rows are non-unique. In production, still enforce a unique constraint on `(username, tenant_id)` if the model requires it.

When admin users need to view non-owned documents, never drop the owner condition globally. Build a separate tested rule, such as membership with `canReadAll` or a verified admin authority and tenant scope; every bypass path needs its own negative test so a "system-wide admin" does not spill into other tenants.

## 5. Passing Authenticated Identity to the Query, Never Trusting Client Tenant/Owner

An HTTP controller must never take a `username` from a query parameter and treat it as the owner to check:

```java
// PRINCIPALLY WRONG: caller can pass username=alice.
@GetMapping("/{id}")
DocumentResponse unsafe(
        @PathVariable long id,
        @RequestParam String username) {
    return reader.readFor(id, username);
}
```

The right example takes the username from the `Authentication` built by Spring Security:

```java
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

record DocumentResponse(Long id, String title) {}

@Service
class DocumentReader {
    private final DocumentRepository documents;

    DocumentReader(DocumentRepository documents) {
        this.documents = documents;
    }

    @Transactional(readOnly = true)
    public DocumentResponse readFor(long id, String username) {
        DocumentEntity d = documents.findVisibleTo(id, username)
                .orElseThrow(() ->
                        new ResponseStatusException(HttpStatus.NOT_FOUND));
        return new DocumentResponse(d.getId(), d.getTitle());
    }
}
```

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/documents")
class DocumentController {
    private final DocumentReader reader;

    DocumentController(DocumentReader reader) {
        this.reader = reader;
    }

    @GetMapping("/{id}")
    DocumentResponse read(
            @PathVariable long id,
            Authentication authentication) {
        return reader.readFor(id, authentication.getName());
    }
}
```

Here `authentication.getName()` is the authenticated identity, not client-chosen `username` input. When apps use JWT/OIDC, pick a **stable identity claim** or internal account ID; never assume email, display name, or `preferred_username` is always unique and immutable. Mapping the principal to an internal user/tenant requires independent testing.

Never trust `X-Tenant-ID` or a URL `tenantId` as proof of authorization. Clients can propose the active tenant, yet the service must verify the corresponding membership in the DB (or a trusted policy service). When a user belongs to multiple tenants, tenant selection rules must be explicit and tested with both valid and out-of-scope tenants.

## 6. SecurityFilterChain Checks Coarse Authority Before Querying

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class DocumentSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(
                                HttpMethod.GET, "/api/documents/**")
                        .hasAuthority("DOC_READ")
                        .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

In this illustrative setup, unauthenticated requests typically get 401 via the Basic entry point; authenticated users missing `DOC_READ` get 403; users holding `DOC_READ` proceed to the query and get 200/404 depending on data. Holding the authority does not mean access to every document.

The examples only use `GET`; if adding `POST`/`PUT`/`DELETE`, account for CSRF policy and filter ordering so a 403 from missing CSRF is not confused with a 403 from missing permissions.

## 7. PostgreSQL Testcontainers: Real Yet Isolated Database

With Spring Boot 3.x, add test dependencies for `org.testcontainers:postgresql` and `org.testcontainers:junit-jupiter`; when using Spring Boot dependency management, let the framework manage compatible versions. Testcontainers requires a compatible Docker runtime on the test machine or CI.

Instead of sharing a dirty common database, start a PostgreSQL container and pass only the container URL/username/password into the test application. Example using `@DynamicPropertySource`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.not;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@Testcontainers
@SpringBootTest(properties = {
        "spring.jpa.hibernate.ddl-auto=create-drop",
        "spring.sql.init.mode=never"
})
@AutoConfigureMockMvc
class DocumentDatabaseAuthorizationTest {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired
    MockMvc mockMvc;

    @Autowired
    JdbcTemplate jdbc;

    @BeforeEach
    void resetAndSeed() {
        // No @Transactional on tests: fixtures are committed
        // before requests execute.
        jdbc.update("DELETE FROM documents");
        jdbc.update("DELETE FROM tenant_memberships");

        membership("alice", "A", true, true);
        membership("bob", "A", false, true);
        membership("carol", "A", true, false);

        document(101L, "A", "alice", "alice-own", false);
        document(102L, "A", "bob", "bob-secret", false);
        document(103L, "A", "alice", "deleted-secret", true);
        document(201L, "B", "alice", "tenant-b-secret", false);
        document(301L, "A", "carol", "inactive-secret", false);

        assertThat(jdbc.queryForObject(
                "SELECT COUNT(*) FROM documents",
                Integer.class)).isEqualTo(5);
    }

    private void membership(
            String userName,
            String tenant,
            boolean canRead,
            boolean active) {
        jdbc.update("""
                INSERT INTO tenant_memberships
                    (username, tenant_id, can_read, active)
                VALUES (?, ?, ?, ?)
                """, userName, tenant, canRead, active);
    }

    private void document(
            long id,
            String tenant,
            String owner,
            String title,
            boolean deleted) {
        jdbc.update("""
                INSERT INTO documents
                    (id, tenant_id, owner_username, title, deleted)
                VALUES (?, ?, ?, ?, ?)
                """, id, tenant, owner, title, deleted);
    }

    // Place the @Test methods from section 8 inside this class.
}
```

The member test methods below go **inside** `DocumentDatabaseAuthorizationTest`. The entities, repository, service, controller, and security config from earlier sections must lie within the Spring Boot test app's component scan. `@SpringBootTest` uses the real application context instead of creating `MockMvc` with `standaloneSetup` and bypassing production security/repositories.

**Schema note:** `spring.jpa.hibernate.ddl-auto=create-drop` is only suitable for examples on a test database with an isolated lifecycle. In real systems, use **production-like Flyway/Liquibase migrations** and verify schema/constraints via migrations instead of letting Hibernate generate them. Never configure `create-drop` against a database with data to keep.

If the same `ApplicationContext` is cached across multiple test classes while the PostgreSQL container stops after the first class, the next class may hold a disconnected `DataSource`. Design **a unified lifecycle for containers and Spring contexts**: keep a singleton container alive long enough, or isolate contexts accordingly. Never assume a per-class static container is automatically safe with Spring test context caching across classes.

### Why Seed via JDBC in This Example?

`JdbcTemplate` in setup confirms rows were actually written into PostgreSQL and makes contrasting data explicit. When tests are not wrapped in `@Transactional`, JDBC updates in typical autocommit environments commit before the request runs. If seeding with JPA, call `saveAndFlush(...)` or `EntityManager.flush()` when verifying real SQL and ensuring data is visible to other transactions.

In production, migrations, default values, unique constraints, and indexes can alter results. Tests should use the real schema and small fixtures that clearly distinguish each permission branch rather than huge snapshots where cause and effect are opaque.

## 8. MockMvc Cases Proving Real Queries Decide Access

The tests below use `.with(user(...))` to inject a mock `Authentication` into the Spring Security filter chain. Mocking **identity** at the HTTP layer is intentional; **the repository and PostgreSQL remain real**. These tests verify post-authentication data authorization, not HTTP Basic passwords, JWT signatures, or OIDC login protocols.

### 8.1. Same Authority Yet Valid and Invalid Documents Yield Different Outcomes

```java
private static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.UserRequestPostProcessor
        reader(String username) {
    return user(username).authorities(
            new SimpleGrantedAuthority("DOC_READ"));
}

@Test
void ownerWithActiveReadableMembership_receivesDocument()
        throws Exception {
    mockMvc.perform(get("/api/documents/101")
                    .with(reader("alice")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(101))
            .andExpect(jsonPath("$.title").value("alice-own"));
}

@Test
void sameTenantButDifferentOwner_isNotVisible()
        throws Exception {
    mockMvc.perform(get("/api/documents/102")
                    .with(reader("alice")))
            .andExpect(status().isNotFound())
            .andExpect(content().string(
                    not(containsString("bob-secret"))));
}

@Test
void ownDocumentInTenantWithoutMembership_isNotVisible()
        throws Exception {
    mockMvc.perform(get("/api/documents/201")
                    .with(reader("alice")))
            .andExpect(status().isNotFound())
            .andExpect(content().string(
                    not(containsString("tenant-b-secret"))));
}

@Test
void deletedOwnDocument_isNotVisible() throws Exception {
    mockMvc.perform(get("/api/documents/103")
                    .with(reader("alice")))
            .andExpect(status().isNotFound())
            .andExpect(content().string(
                    not(containsString("deleted-secret"))));
}
```

The tests isolate each condition:

- Document 101 satisfies owner, tenant membership, `can_read`, `active`, and `deleted=false`, returning 200.
- Document 102 differs only by owner within the same tenant; a query missing `d.ownerUsername=:username` leaks `bob-secret` and fails the test.
- Document 201 has the same owner, yet Alice lacks membership in tenant B; a query missing the membership subquery risks returning `tenant-b-secret`.
- Document 103 matches owner and tenant yet is soft-deleted; missing `d.deleted=false` leaks `deleted-secret`.

**Verifying no data leaks in the response** is a critical supplement to status checks. However, this test cannot guarantee zero leakage through timing/logs/metadata; those channels require separate evaluation.

### 8.2. Inactive Membership or Revoked Read Permission

```java
@Test
void ownerWithNoTenantReadPermission_isNotVisible()
        throws Exception {
    mockMvc.perform(get("/api/documents/102")
                    .with(reader("bob")))
            .andExpect(status().isNotFound());
}

@Test
void inactiveMembership_cannotReadOwnDocument()
        throws Exception {
    mockMvc.perform(get("/api/documents/301")
                    .with(reader("carol")))
            .andExpect(status().isNotFound());
}
```

Bob owns 102 yet his membership has `can_read=false`. Carol owns 301 with `can_read=true` yet `active=false`. These two cases catch omitting **either membership condition**.

### 8.3. Distinguishing Missing Coarse Authority from Query Exclusion

```java
@Test
void authenticatedWithoutDocRead_receives403()
        throws Exception {
    mockMvc.perform(get("/api/documents/101")
                    .with(user("alice").authorities(
                            new SimpleGrantedAuthority("DOC_WRITE"))))
            .andExpect(status().isForbidden());
}

@Test
void anonymousRequest_receives401() throws Exception {
    mockMvc.perform(get("/api/documents/101"))
            .andExpect(status().isUnauthorized());
}
```

Under this illustrative `httpBasic()` setup, an authenticated user lacking `DOC_READ` gets 403, and an anonymous request gets 401. If the project uses form login, unauthenticated callers may receive a 302 redirect; with a custom entry point, the HTTP code may differ. What must hold is **never returning protected data to unqualified callers**.

### 8.4. Revoked Data: Subsequent Requests Must Reflect Updated Policy

```java
@Test
void membershipRevokedBetweenRequests_takesEffect()
        throws Exception {
    mockMvc.perform(get("/api/documents/101")
                    .with(reader("alice")))
            .andExpect(status().isOk());

    jdbc.update("""
            UPDATE tenant_memberships
               SET active = false
             WHERE username = ? AND tenant_id = ?
            """, "alice", "A");

    mockMvc.perform(get("/api/documents/101")
                    .with(reader("alice")))
            .andExpect(status().isNotFound());
}
```

This test proves that in the sample config, updating `active` in the DB affects the next request rather than staying stale behind a hardcoded mock repository. It is also an important regression check if the app adds `@Cacheable` or permission caching: once membership is revoked, authorization data must refresh or caches must invalidate per contract.

### 8.5. Client Cannot Pick the Owner via Query Parameters

```java
@Test
void forgedOwnerParameter_doesNotExpandAccess()
        throws Exception {
    mockMvc.perform(get("/api/documents/102")
                    .param("username", "bob")
                    .header("X-Tenant-ID", "A")
                    .with(reader("alice")))
            .andExpect(status().isNotFound());
}
```

In the example `DocumentController`, client-supplied username/headers are ignored; only `authentication.getName()` passes down to the repository. If a project accepts a tenant ID header, tests must prove the server **verifies membership for that tenant** rather than blindly trusting the header.

## 9. Testing Queries Separately with `@DataJpaTest` for Fast Diagnosis

`@SpringBootTest` + `MockMvc` verifies full HTTP authorization and data, but when a test fails it may be unclear whether the bug sits in filters, controller, entity mapping, or JPQL. Adding a `@DataJpaTest` class using **test PostgreSQL** isolates repository issues:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE)
class DocumentRepositoryQueryTest {
    @Autowired
    DocumentRepository documents;

    // DataSource points to PostgreSQL Testcontainers
    // via @DynamicPropertySource or @ServiceConnection.
    // Insert fixtures via TestEntityManager/JdbcTemplate,
    // flush so real SQL executes, then assert:
    // findVisibleTo(101, "alice") -> present
    // findVisibleTo(102, "alice") -> empty
    // findVisibleTo(201, "alice") -> empty
    // findVisibleTo(103, "alice") -> empty.
}
```

This is a **descriptive skeleton** requiring container and data setup, not a runnable standalone test without fixtures. Spring Boot normally configures `@DataJpaTest` to roll back after each test, which suits testing the repository at one layer; however, that rollback **does not isolate all behavior** when real HTTP hits another thread/transaction.

Before concluding repository logic is sound, gather both layers of evidence:

- **Repository tests:** queries on real data return the right result set and enforce owner/tenant/soft-delete predicates.
- **HTTP integration tests:** the right `Authentication` reaches the query, 200/403/404 responses are accurate, and another tenant's data never leaks.

## 10. Isolating Data, Transactions, and Spring Security Contexts

A test suite backed by a real database can flake or pass falsely due to **state left over from an earlier test**. Separate the types of isolation:

| State | Where It Lives | How to Control in Tests |
|---|---|---|
| Business data rows | PostgreSQL / MySQL / ... | Seed small sets with clear IDs; clean before/after tests, or use isolated schemas/DBs. |
| Transactions and connections | JDBC/JPA or R2DBC | Know commit/rollback points; flush/commit data before requests when needed. |
| Authentication / `SecurityContext` | Request/session, `ThreadLocal`, or Reactor context | Use per-request post-processors; prevent prior test users from leaking. |
| Spring `ApplicationContext` | Test context cache | Ensure beans/security configs and container connections are not improperly reused. |
| Business/permission caches | `@Cacheable`, Redis, 2nd-level cache, local cache | Disable or reset caches per contract; test revocation after data updates. |
| HTTP session / cookies | MockMvc or real server | Give each user their own session; never reuse an admin session for another user. |
| Out-of-transaction events/jobs | Queues, background workers, email, audit | Controlled fake/test brokers; await processing if asserting side effects. |

### 10.1. `@Transactional` on Tests Is Not the Answer for Every Case

A typical `@DataJpaTest` runs inside a transaction and rolls back after the test, fitting repository slices. For HTTP integration tests, however:

- Synchronous `MockMvc` may run on the same thread/test transaction depending on setup, letting the controller see **uncommitted** data; a server handling real HTTP may use another thread and transaction and miss that data.
- `@SpringBootTest(webEnvironment = RANDOM_PORT)` runs a real server; server transactions do not roll back just because the test method has `@Transactional`.
- Reactive execution, async dispatch, and background jobs may not share the test thread's transaction.
- Non-DB side effects like message queues or emails do not roll back with a JDBC transaction unless coordinated.

Hence the example in section 7 **does not** put `@Transactional` on the test class. Data is created via JDBC before requests and cleaned per test. If the system relies on commits/after-commit events, write dedicated tests proving side-effect timing instead of relying on rollback tests.

### 10.2. Never Run Tests in Parallel That Delete/Mutate the Same Dataset

`@BeforeEach` with `DELETE FROM documents` is only safe when tests sharing the database run **sequentially** or are otherwise partitioned. In parallel runs, test A can delete data test B just seeded.

Strategies by scale:

1. **Dedicated database/schema per parallel test group:** strong isolation, low interference; higher environment setup cost.
2. **Namespaced data per test:** independent IDs/tenant IDs and scoped cleanup; still requires handling unique constraints and caches.
3. **Run schema-sharing tests sequentially:** simple, suits small integration suites.
4. **Transactional rollback in repository slices:** fast, yet subject to the limits in section 10.1.

Do not rely on `@DirtiesContext` as a default data cleanup mechanism: that annotation refreshes the Spring context without **deleting committed rows in an external PostgreSQL instance**. To clean the DB, clean at the DB layer.

### 10.3. Cache State Can Mask Database Decisions

Suppose `DocumentReader` has `@Cacheable` keyed by `documentId` without principal/tenant; Alice's request caches the document and Bob's request reads that cached entry without running the query. This is a severe data risk.

Even when cache keys include username/tenant, revoked memberships can keep stale entries until TTL expires or invalidation runs. The suite should verify:

- Initial request is allowed.
- Membership updates in DB to `active=false` and commits.
- Subsequent request is denied per revocation policy (immediately or within a defined, tested window).
- If a test requires "immediate" revocation, never leave an uncontrolled lagging cache in place.

Clearing the cache before every request may catch query bugs yet **fail to test production caching paths**. Keep a dedicated test group for permission cache behavior after data updates.

## 11. Checking Data in `@PreAuthorize` and Time-of-Check/Time-of-Use Risks

Some applications invoke an authorization bean from SpEL:

```java
@PreAuthorize(
    "hasAuthority('DOC_READ') and " +
    "@documentAccessPolicy.canRead(authentication.name, #id)")
public DocumentResponse get(long id) {
    // ...
}
```

`DocumentAccessPolicy.canRead(...)` may query the database to check ownership/membership. If tests only mock the policy bean to return `true`/`false`, they test `@PreAuthorize` wiring but **never test the SQL** inside the policy. When the query is the security boundary, add integration tests with the real policy/repository and contrasting data.

When referencing `#id` in SpEL, ensure method parameter names are visible to Spring Security (for example compiling with `-parameters` or using parameter-name annotations); never mistake a failure caused by an unresolved parameter name for a valid authorization denial.

### Avoid "Check First, Then Run an Unscoped Query"

Pattern vulnerable to race conditions:

```java
// Unsafe if permissions/data can change between statements.
if (policy.canEdit(currentUser, documentId)) {
    DocumentEntity d = documents.findById(documentId).orElseThrow();
    d.setTitle(newTitle);
}
```

Between `canEdit` and `findById`/`save`, membership or ownership can change, especially under concurrent transactions. For sensitive writes, consider an **UPDATE statement carrying permission predicates directly in the WHERE clause**, or transaction/locking/isolation levels matching business needs.

Example conditional update query (placed in the appropriate repository):

```java
import org.springframework.data.jpa.repository.Modifying;

@Modifying(clearAutomatically = true, flushAutomatically = true)
@Query("""
    update DocumentEntity d
       set d.title = :newTitle
     where d.id = :id
       and d.deleted = false
       and d.ownerUsername = :username
       and exists (
           select 1 from TenantMembershipEntity m
           where m.username = :username
             and m.tenantId = d.tenantId
             and m.canRead = true
             and m.active = true
       )
    """)
int renameIfAllowed(
        @Param("id") long id,
        @Param("username") String username,
        @Param("newTitle") String newTitle);
```

`@Modifying` requires an active transaction. For real document edits, check a dedicated `canEdit`/`DOC_WRITE` permission instead of reusing `canRead` as in this illustration. Returning `0` means no row qualified for update; map to HTTP 403/404 per API contract. JPA bulk updates bypass entities already loaded in the persistence context, so handle flush/clear and re-read from the DB in tests.

### How to Test Sensitive Write Operations

For denied paths, beyond HTTP status, **re-read from the database** to prove titles, statuses, or balances did not change:

```java
String before = jdbc.queryForObject(
        "SELECT title FROM documents WHERE id = ?",
        String.class, 102L);

// Send write request as a user who does not own document 102.
// If CSRF is enabled, supply valid CSRF so the error isn't masked.

String after = jdbc.queryForObject(
        "SELECT title FROM documents WHERE id = ?",
        String.class, 102L);

assertThat(after).isEqualTo(before);
```

This is a skeleton for a write endpoint to be defined. Never mock the data store and conclude "no side effects" when real SQL UPDATEs did not run. For multi-step operations with non-DB side effects, verify queues/audits/events in a controlled way as well.

## 12. Row-Level Security (RLS) and Database-Specific Mechanisms

If production PostgreSQL enforces **Row-Level Security**, Spring repository queries can see different rows depending on database role/session settings. A `@DataJpaTest` running as PostgreSQL superuser or a `BYPASSRLS` role bypasses policies and produces non-representative results.

When permissions depend on RLS, verify **two parts**:

1. SQL/JPA tests run under a **database role subject to production-equivalent RLS policies**, without bypass privileges.
2. The tenant/user context used by RLS is properly set on the **connection and transaction executing the query**, for instance via a trusted session/transaction-local setting.

With connection pools, prevent tenant values from leaking across consecutive requests. PostgreSQL `SET LOCAL` is transaction-scoped, fitting certain models only when transactions and connections are tightly controlled—never simply execute `SET` on one connection and assume others won't inherit or miss it.

If the app uses native queries, views, functions, triggers, partitioning, or collations to govern row visibility, tests must run against the **matching dialect and schema** rather than substituting H2 and assuming equivalence. Migrations and DB permissions are also part of what must be tested.

## 13. Reactive: WebTestClient with R2DBC and Real Data

In WebFlux, `WebTestClient` sends requests through `SecurityWebFilterChain`, while `R2dbcEntityTemplate` or `DatabaseClient` runs non-blocking queries. **Never mix blocking JPA repositories onto Reactor event-loop threads** just to reuse Servlet examples; if the app truly uses R2DBC, test that exact R2DBC repository/query.

An equivalent conditional query can be written as:

```java
import org.springframework.http.HttpStatus;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

class ReactiveDocumentReader {
    private final DatabaseClient db;

    ReactiveDocumentReader(DatabaseClient db) {
        this.db = db;
    }

    Mono<DocumentResponse> readFor(long id, String username) {
        return db.sql("""
                    SELECT d.id, d.title
                    FROM documents d
                    WHERE d.id = :id
                      AND d.owner_username = :username
                      AND d.deleted = FALSE
                      AND EXISTS (
                          SELECT 1
                          FROM tenant_memberships m
                          WHERE m.username = :username
                            AND m.tenant_id = d.tenant_id
                            AND m.can_read = TRUE
                            AND m.active = TRUE
                      )
                    """)
                .bind("id", id)
                .bind("username", username)
                .map((row, metadata) -> new DocumentResponse(
                        row.get("id", Long.class),
                        row.get("title", String.class)))
                .one()
                .switchIfEmpty(Mono.error(
                        new ResponseStatusException(HttpStatus.NOT_FOUND)));
    }
}
```

This Reactive example uses the same policy and SQL schema; depending on the driver, `Long`/`BIGINT` mappings and column names may need adjustment. The controller reads the username from `Authentication`/`ReactiveSecurityContextHolder` supplied by Spring Security WebFlux, **never** from client query parameters.

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

webTestClient
        .mutateWith(mockJwt()
                .jwt(jwt -> jwt.subject("alice"))
                .authorities(new SimpleGrantedAuthority("DOC_READ")))
        .get()
        .uri("/api/documents/101")
        .exchange()
        .expectStatus().isOk();
```

This case assumes a WebFlux Resource Server configured to require `DOC_READ`, a controller querying real R2DBC, and `WebTestClient` bound with `apply(springSecurity())`. `mockJwt()` only constructs a mock `Authentication`; tests must still use real PostgreSQL/R2DBC to protect **data conditions**. It does **not** test JWT signatures or production converters. For real decoder tests, send signed Bearer JWTs with a test JWKS server instead of relying solely on `mockJwt()`.

In Reactive code, DB setup/cleanup operations must complete (subscribe and await terminal signals) **before** sending requests. Creating `Mono<Void> seed = ...` without subscribing seeds nothing, causing denied tests to return 404 and creating a false sense of security.

## 14. Regression Protection Matrix When Queries Affect Permissions

| Case | Authority | DB Data | Expected HTTP in Example |
|---|---|---|---|
| A. Alice reads 101 | `DOC_READ` | Owner matches, tenant A active/canRead, not deleted | **200**, returns exact document 101. |
| B. Alice reads 102 | `DOC_READ` | Same tenant, different owner | **404**, no Bob document disclosed. |
| C. Alice reads 201 | `DOC_READ` | Same owner, different tenant with no B membership | **404**. |
| D. Alice reads 103 | `DOC_READ` | Soft-deleted | **404**. |
| E. Bob reads 102 | `DOC_READ` | Valid owner yet `can_read=false` | **404**. |
| F. Carol reads 301 | `DOC_READ` | Valid owner yet inactive membership | **404**. |
| G. Alice reads 101 | Only `DOC_WRITE` | DB permits yet HTTP lacks read authority | **403**. |
| H. Anonymous reads 101 | Unauthenticated | DB has valid row | **401** via example Basic entry point. |
| I. Forged username/tenant header | `DOC_READ` | Client declares another owner | Must not alter query results. |
| J. Membership revoked after 200 | `DOC_READ` | `active` updated to false, committed | Next request **404** per example immediate policy. |
| K. Denied write | `DOC_WRITE` or missing permission | Different owner/tenant | No DB row changes or side effects. |
| L. DB query error | `DOC_READ` | DB unavailable/constraint error | Never grants access; handles error per config without leaking data. |

**Never write only negative tests.** An application or query that always returns empty makes many 404 tests pass while blocking legitimate users. Case A and state-change tests serve as positive controls.

## 15. Mistakes to Avoid

1. **Mocking the repository inside tests intended to verify security queries.** Mocks cannot catch missing `tenant_id`/owner/soft-delete predicates in real SQL.
2. **Using fixtures containing only valid documents.** Without contrasting rows in other tenants/owners, a query missing predicates still passes tests.
3. **Using H2 and assuming PostgreSQL RLS/native SQL is verified.** Database engine and schema must match the policy under test.
4. **Using client username/tenant headers in permission predicates without checking membership.** Callers can forge those values.
5. **Conflating 403 and 404 without a clear contract.** Missing coarse authority and hidden data are distinct mechanisms; avoid leaking document existence in responses.
6. **Relying on test transaction rollback to claim all state was cleaned.** Real server transactions and non-DB side effects do not necessarily roll back with the test.
7. **Running parallel tests that DELETE/TRUNCATE the same schema.** Other tests can lose fixtures; use proper isolation.
8. **Failing to flush/commit seeds before requests in other transactions.** Controllers can see an empty DB because writes are not visible yet.
9. **Mocking a service annotated with `@PreAuthorize`.** Doing so bypasses the method-security proxy; keep the secured bean real and mock downstream dependencies.
10. **Asserting only response status.** Add assertions that content does not leak, mutated rows remain unchanged, and caches do not serve stale permissions.
11. **Reading then unconditionally writing after a permission check.** Risks TOCTOU races; control transactions/locking or use conditional update statements.
12. **Ignoring principal/tenant in caches.** Wrong cache keys or missing invalidation after membership revocation can leak data.
13. **Testing RLS with a database role that bypasses policies.** Results do not prove production RLS works.
14. **Using `mockJwt()`/`@WithMockUser` to claim signatures or OIDC flows were tested.** They only mock identity for authorization; write dedicated protocol tests.

## 16. Completion Checklist

- [ ] Clearly identify DB columns/states affecting permissions: owner, tenant, membership, active, soft delete, tenant-scoped roles.
- [ ] Data-checking repositories/policy services are **real beans** in integration tests; never mock the query layer under verification.
- [ ] Positive fixtures and negative fixtures differ by **exactly one critical condition** so omitted predicates are caught.
- [ ] Tests use a database with the required dialect/schema; production migrations and constraints apply where appropriate.
- [ ] `MockMvc` or `WebTestClient` runs a real security chain, injects mock principals at the right layer, and never claims login/JWT signatures were tested.
- [ ] 200/403/404/401 responses match the entry point/API contract with zero cross-tenant content leaks.
- [ ] Every test has isolated fixtures and cleanup; parallel runs cannot delete another test's data.
- [ ] Seeds flush/commit before requests in separate transactions; no blind reliance on `@Transactional` test rollback.
- [ ] Includes membership revocation / state-change tests verifying caches/policies update on time.
- [ ] For mutations, verifies DB stays unchanged on denial; avoids time-of-check/time-of-use flaws.
- [ ] For RLS/Reactive, verifies the exact DB role/connection context or real query subscription/transaction.
- [ ] Never uses production data or credentials in tests; Testcontainers/test schemas have controlled lifecycles.

**Conclusion:** When a `SELECT`, `JOIN`, `EXISTS`, or database policy directly decides access, **the test data store is itself part of the security test**. Mocking `Authentication` remains useful, yet repositories must run against real contrasting rows and real queries. Only by combining **security chain + accurate identity + isolated data + post-request DB verification** do you obtain trustworthy proof that a broad authority like `DOC_READ` does not inadvertently expose another owner's or tenant's data.
