# Avoiding Assertions Overly Coupled to Implementation Details

> **Chapter:** Assertions and Evidence  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Scope:** Learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **observable contract**, **business invariants**, **verifiable side effects**, and **internal implementation details**.
2. Identify assertions that break easily during refactoring: counting internal method calls, matching exact SQL/stack-trace strings, unspecified ordering, random UUIDs/timestamps, or full-response snapshots.
3. Design **JUnit + Spring TestContext + MockMvc + PostgreSQL Testcontainers** tests verifying HTTP contracts, real transactions, and committed data without coupling to the chosen JPA/JDBC implementation.
4. Choose assertions strong enough to catch real bugs: stable status and error codes, required fields, entity relationships, response–database consistency, idempotency, rollback, tenant isolation, and absence of unexpected side effects.
5. Test HTTP dependencies, Kafka/outbox, caches, time, ordering, and concurrency according to **committed semantics**, without forcing frameworks to follow an imagined internal schedule.
6. Understand the boundary: **less implementation-coupled assertions do not mean loose assertions**. You still must verify user-meaningful changes, preserve evidence, and produce diagnostic failure messages.
7. Build an evidence matrix, refactoring exercises, checklists, and CI strategies that reduce flaky tests while still catching regressions.

## 1. The Problem: Code Improves After Refactoring, Yet Tests Break

Suppose a Spring Boot application handles inventory reservations. Public contract:

~~~http
POST /v1/reservations
Authorization: Bearer <valid-token>
Idempotency-Key: d65a1931-9954-4807-a682-2c24d144a8ca
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
~~~

If stock is available, the server creates a reservation, decrements stock, and returns a receipt:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "12345678-aaaa-4aaa-8aaa-000000000001",
  "sku": "SKU-42",
  "quantity": 2,
  "status": "RESERVED"
}
~~~

The team's initial implementation uses Spring Data JPA:

~~~java
stockRepository.findBySku(sku);
stockRepository.save(stock);
reservationRepository.save(reservation);
~~~

A test might have written:

~~~java
verify(stockRepository, times(1)).findBySku("SKU-42");
verify(stockRepository, times(1)).save(any(Stock.class));
verify(reservationRepository, times(1)).save(any());
~~~

Later, the team improves concurrency with a single conditional **PostgreSQL UPDATE**, removing the old lookup/save. The API still returns the right receipt, stock still decrements accurately once, and the database no longer has a lost-update bug—yet the test above **FAILS** because the repository call count changed.

**This is a sign of implementation coupling**: the test treats a particular way of doing things as a business requirement even though the requirement never mandated it.

A more useful integration test verifies:

- The request is accepted per the API contract, HTTP **201**, and the receipt has the required fields.
- The real database contains **one reservation** for the requestId/tenant.
- Stock for that tenant/SKU decreased from 5 to **3**.
- Replaying the same idempotency key creates no extra reservation and does not decrement stock again.
- Requests exceeding stock receive a business error and the transaction leaves no orphaned row.

These assertions **continue to pass** when the team switches from JPA to JDBC, renames repositories, restructures services, adds caching, or optimizes SQL queries, provided the committed behavior and invariants remain intact.

### 1.1. Illustrating Coupling and Evidence Strength

| Assertion | What it actually checks | Brittle on refactor? | Proves business correctness? |
|---|---|---|---|
| **verify(repo).save()** | A mock method was called | High | Does not prove commit |
| **verifyNoMoreInteractions(repo)** | No other methods called on mock | Very high | Usually not |
| **Exact SQL string** | Implementation uses a specific SQL string | High | Does not prove outcome |
| **HTTP 201** | Contract status | Low | Insufficient if DB state is wrong |
| **HTTP fields sku/quantity/status** | Contract response | Low when fields are stable | Yes, partially |
| **Stock reduced by 2 and reservation written** | Persisted business effect | Low on schema changes if query adapter updated | Yes |
| **Stock + reservation conservation** | System invariant | Low relative to implementation | Stronger than checking counts separately |
| **Replay keeps same reservationId** | Idempotency contract | Low | Strong |
| **No row written on rejection** | Transaction/rollback behavior | Low | Strong |

When table schemas change, direct SQL tests may need updating of their **evidence query adapter**. What matters is that the **meaning of the assertion** stays intact; it does not promise test code is completely immune to every schema migration.

### 1.2. Separating Contract-Protecting Tests from Internal-Detail Tests

Not every assertion about interactions is useless. If there is a requirement **not to call the payment provider a second time** on retry, the number of **remote charge** calls is a side-effect business contract worth verifying. However, how many times a private helper is called is rarely a contract.

Rule:

> Assert what users, dependent systems, or operators **have the right to rely on**, not how a class happens to achieve that result today.

## 2. Three Observation Layers: Response, Persisted State, and External Effects

An integration test often needs evidence at multiple layers:

~~~mermaid
flowchart TD
    A[HTTP request with identity and requestId] --> B[Spring MVC + Security]
    B --> C[Business service]
    C --> D[PostgreSQL transaction]
    C --> E[HTTP dependency / Kafka / object store]
    D --> F[Committed state]
    E --> G[Observed side effect]
    B --> H[HTTP response]
    F --> I[Assertion by business invariant]
    H --> I
    G --> I
~~~

### 2.1. Response Evidence

Verify what the caller sees:

- HTTP status, content type, required headers.
- Semantic fields, types, and values in the response.
- Stable error codes without exposing sensitive info.
- Idempotency or pagination contract.
- Ordering **only if** specified by the contract.

Do not check JSON property order, whitespace, stack traces, or specific auto-generated request IDs when they are not requirements.

### 2.2. Persisted Evidence

Verify the authoritative store:

- Reservation row count scoped to tenant/requestId.
- Receipt quantity and DB row quantity match.
- Stock is non-negative and conservation holds.
- Business rejections roll back properly.
- Same idempotency key creates no duplicates.
- Migrations/constraints actually ran on PostgreSQL.

Read results **after the transaction commits**. Do not call a mock repository and pretend durable data exists.

### 2.3. External-Effect Evidence

If the workflow has external effects:

- One unique payment charge per paymentId/idempotency key.
- One durable outbox intent per eventId and semantic payload.
- Consumer receives and applies the event once in terms of side effects despite broker redelivery.
- Real S3 object bytes/checksum match metadata, not just mock PutObject success.

**Ask which layer you are proving.** A MockMvc test + mock payment only protects HTTP mapping; it does not prove the payment provider executes charges once.

### 2.4. Checking More Fields Is Not Always Better

Overly tight assertions often inspect fields outside the contract:

~~~java
assertEquals(
    "{\"reservationId\":\"123\","
    + "\"status\":\"RESERVED\",\"createdAt\":1700000000000}",
    response.getContentAsString()
);
~~~

It breaks when a framework changes key order, timestamps format as ISO 8601 instead of epoch when allowed by contract, or the ID is a different UUID.

Replace with JSON field assertions (after knowing the actual contract):

~~~java
mockMvc.perform(request)
    .andExpect(status().isCreated())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON
    ))
    .andExpect(jsonPath("$.status").value("RESERVED"))
    .andExpect(jsonPath("$.sku").value("SKU-42"))
    .andExpect(jsonPath("$.quantity").value(2))
    .andExpect(jsonPath("$.reservationId").isNotEmpty());
~~~

**Checking only `isNotEmpty` can also be too weak**: if the contract requires a UUID, parse the UUID and compare it against the DB row rather than accepting any non-empty string.

## 3. Choosing Assertions at the Right Contract Boundary

### 3.1. Contract Assertion: External Requirements

An API promises **201** for a new reservation and **409** for insufficient stock. These statuses are worth checking exactly. If one accidentally changes to 200 or 500, that is a regression, not a harmless refactor.

~~~java
assertEquals(201, response.getStatus());
assertEquals("RESERVED", json.path("status").asText());
~~~

Yet you do not need to know which private method `ReservationController` called to reach that result.

### 3.2. Invariant Assertion: Rules That Must Always Hold

For a set of requests containing only reservations, with no restock/cancellations:

\[
\text{initialStock}=\text{availableAfter}
 +\sum_{\text{committedReservations}}\text{quantity}
\]

The equation's assumptions must be explicit. If the workflow includes returns, manual adjustments, or restocking, include those terms in the conservation equation; do not apply the formula outside its valid scope.

### 3.3. Relation Assertion: Relationships Stronger Than Literals

Do not hardcode server-generated UUIDs:

~~~java
UUID returnedId = UUID.fromString(
    json.readTree(responseBody)
        .path("reservationId").asText()
);

UUID persistedId = jdbc.queryForObject(
    """
    SELECT reservation_id FROM reservations
    WHERE tenant_id = ? AND request_id = ?
    """,
    UUID.class, tenant, requestId
);

assertEquals(persistedId, returnedId);
~~~

This assertion survives changes to UUID generation algorithms while staying strong: it stops the API from returning another reservation's receipt.

### 3.4. Absence Assertion: No Unintended Effects

For a pre-transaction validation error:

~~~java
assertEquals(400, response.getStatus());
assertEquals(0, reservationCount(tenant, requestId));
assertEquals(5, remainingStock(tenant, sku));
~~~

However, **absence is time-bound**. If an asynchronous worker is still running, "no row seen after 100 ms" does not prove no row will appear afterward. In async workflows, wait for a terminal state/checkpoint or control all relevant writers.

### 3.5. Interaction Assertion: Only When Interaction Is the Contract

For payment retries, a business requirement may be **the provider is not double-charged**. Checking the number of payment operations by idempotency key against a fake server/provider sandbox is reasonable. Yet **verify(paymentAdapter).createRequestDto()** proves neither real side effects nor exactly-once behavior.

**Coupling level should be intentional**, not a blanket ban on all interaction tests.

## 4. Matrix: Which Assertions Should Stay Unchanged Across Refactors?

| Refactor | Assertions that should keep PASSING | Assertions needing review |
|---|---|---|
| Spring Data JPA → JdbcTemplate | HTTP contract, committed business state, idempotency | Mock repository calls, ORM-specific flush |
| Rename service method | Response + persisted invariants | Verify private/helper method |
| Optimize 2 SQL statements → 1 guarded UPDATE | Stock/reservation correctness | Exact SQL, statement count |
| Add read-only caching | Status, result values, authorization | Repository find count |
| Swap UUID generator | Valid UUID + response–DB identity relation | Hardcoded UUID literal |
| Swap JSON serializer | Contract fields/types, content type | Raw JSON ordering/whitespace |
| Add dependency GET retries | One user operation/committed side effect | Exact outbound request count if unpromised |
| Change Kafka consumer scheduler | Eventually expected projection IDs, dedup | Sleep duration, global partition assignment/order |
| Modify migration/schema | Business invariants and semantics | Direct SQL evidence query adapter |
| Optimize locks/transactions | No oversell, no duplicates, rollback | Lock acquisition ordering/timing |

**The goal** is not to keep tests green regardless of code changes. If a refactor breaks a contract—for instance, losing idempotency—the test **must turn red**, even if method calls didn't change.

## 5. Running Example: Designing an API and Database Ready to Test

### 5.1. Business Rules and Observation Points

The system has:

- **POST /v1/reservations** accepts SKU, quantity, and `Idempotency-Key`.
- Tenant comes from the **authenticated JWT principal**, not from the JSON body.
- A new successful reservation returns **201**; replay with same key/payload returns **200** with the same receipt.
- If stock is insufficient, return **409** with stable code **STOCK_NOT_AVAILABLE**.
- Same key with different payload returns **409 IDEMPOTENCY_CONFLICT**.
- Invalid validation returns **400**; missing authorization must be rejected by `SecurityFilterChain`.
- After a successful new request, stock decreases once and one reservation commits; on failure, no partial reservation remains.

This is an **illustrative contract**; real APIs may pick different statuses when documented consistently. Integration tests protect that chosen design rather than asserting every system must return 409 when out of stock.

### 5.2. PostgreSQL Schema

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(30) NOT NULL DEFAULT 'RESERVED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_tenant_request UNIQUE (tenant_id, request_id),
    CONSTRAINT fk_reservation_stock FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock(tenant_id, sku)
);
~~~

Place migrations in the migration directory managed by your Spring Boot/Flyway/Liquibase build. **Do not substitute H2 for PostgreSQL** and assume SQL locking/unique-conflict and transaction isolation were verified.

These constraints are **correctness safeguards** worth testing in the integration suite:

- One tenant cannot create two reservations for the same `requestId`.
- Stock cannot commit a negative value.
- A reservation must belong to an existing SKU/tenant.
- Quantity must be positive.

Yet `CHECK available >= 0` alone does not prove conservation. Code could decrement stock twice while creating only one reservation; the remaining count would still be positive. Cross-check against committed rows.

### 5.3. DTOs and Domain Exceptions

~~~java
import java.time.Instant;
import java.util.UUID;

record ReserveRequest(String sku, int quantity) {}

record ReservationReceipt(
    UUID reservationId,
    String sku,
    int quantity,
    String status,
    Instant createdAt
) {}

record ReserveResult(
    ReservationReceipt receipt,
    boolean newlyCreated
) {}

class InvalidReservationException extends RuntimeException {}
class StockUnavailableException extends RuntimeException {}
class IdempotencyConflictException extends RuntimeException {}
~~~

These exceptions carry domain meaning for public mapping; do not use internal exception messages as stable error codes.

### 5.4. Separating Request Identity from Server-Generated ID

**requestId** (`Idempotency-Key`) is the caller-sent operation ID. **reservationId** is the server-generated resource ID. They can differ:

~~~text
requestId=K → reservationId=R
first POST K → 201 receipt R
retry POST K → 200 same receipt R
POST K with different payload → 409 conflict
~~~

Do not assert `R` against a hardcoded UUID literal in tests; assert it is a valid UUID and that **R is stored in the DB specifically for K**. Conversely, `K` generated by the test can be asserted for **exact equality** because it is the test's stable input.

## 6. Reference Implementation: Protecting Invariants Without Dictating Details

The following snippet uses Spring JDBC as one testable implementation. It is **not something tests are required to preserve across refactors**.

### 6.1. Short Transaction with Idempotency and Guarded UPDATE

~~~java
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReservationService {
    private final JdbcTemplate jdbc;

    ReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReserveResult reserve(
            String tenant, UUID requestId, ReserveRequest command) {
        if (tenant == null || tenant.isBlank()
                || requestId == null
                || command == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new InvalidReservationException();
        }

        UUID reservationId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations (
                reservation_id, tenant_id, request_id,
                sku, quantity, status
            )
            VALUES (?, ?, ?, ?, ?, 'RESERVED')
            ON CONFLICT (tenant_id, request_id) DO NOTHING
            """,
            reservationId, tenant, requestId,
            command.sku(), command.quantity()
        );

        if (inserted == 0) {
            ReservationReceipt previous =
                loadReceipt(tenant, requestId);
            if (!previous.sku().equals(command.sku())
                    || previous.quantity() != command.quantity()) {
                throw new IdempotencyConflictException();
            }
            return new ReserveResult(previous, false);
        }

        int changed = jdbc.update(
            """
            UPDATE inventory_stock
            SET available = available - ?,
                version = version + 1
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            """,
            command.quantity(), tenant, command.sku(),
            command.quantity()
        );
        if (changed != 1) {
            // Roll back reservation INSERT in the same transaction.
            throw new StockUnavailableException();
        }

        return new ReserveResult(
            loadReceipt(tenant, requestId), true
        );
    }

    private ReservationReceipt loadReceipt(
            String tenant, UUID requestId) {
        return jdbc.query(
            """
            SELECT reservation_id, sku, quantity,
                   status, created_at
            FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            (rs, row) -> new ReservationReceipt(
                rs.getObject("reservation_id", UUID.class),
                rs.getString("sku"),
                rs.getInt("quantity"),
                rs.getString("status"),
                rs.getTimestamp("created_at").toInstant()
            ),
            tenant, requestId
        ).stream().findFirst().orElseThrow(
            () -> new IllegalStateException(
                "Committed reservation not found"
            )
        );
    }
}
~~~

**Why INSERT first, then UPDATE?** The unique constraint prevents two transactions for the same tenant/requestId from deducting stock twice. If the UPDATE modifies 0 rows due to insufficient stock, Spring rolls back the INSERT via RuntimeException. Tests check **committed results and rollbacks**, without depending on the service using these exact two statements forever.

Implementation limitations:

- Assumes PostgreSQL **READ COMMITTED** and appropriate unique constraint semantics. Under REPEATABLE READ/SERIALIZABLE, serialization conflicts may require retry handling at the right transaction boundary.
- With real payloads having more fields, the idempotency fingerprint must include every business-relevant field, not just SKU/quantity.
- With outbox/payment, this JDBC transaction **does not roll back non-DB side effects**; separate design is required.
- Switching to JPA/Hibernate changes transaction management and flush timing, while the commit/rollback contract stays unchanged.

### 6.2. Do Not Let Framework Implementation Dictate Test Specifications

Tests should not require all of the following:

~~~java
verify(transactionManager).getTransaction(any());
verify(stockRepository).saveAndFlush(any());
verify(entityManager).clear();
verify(sqlLogger).log(any());
~~~

These methods reflect how Spring/JPA operates internally today, not rules users rely on. Instead assert:

~~~text
HTTP success receipt
  ↔ exactly one reservation for tenant/requestId
  ↔ stock reduced by exact quantity
  ↔ no duplicate on replay
~~~

Only when a **SQL count or performance budget requirement** is measured and published should tests verify SQL behavior in a dedicated suite, rather than forcing every integration test to execute exactly N statements.

## 7. API Controller and Error Contract: Which Fields Are Worth Asserting?

### 7.1. Controller with Authenticated Tenant

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationService reservations;

    ReservationController(ReservationService reservations) {
        this.reservations = reservations;
    }

    @PostMapping
    @PreAuthorize("hasAuthority('SCOPE_reservations.write')")
    ResponseEntity<ReservationReceipt> reserve(
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody ReserveRequest command,
            @AuthenticationPrincipal Jwt principal) {
        String tenant = principal.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException(
                "Verified tenant is required"
            );
        }
        ReserveResult result =
            reservations.reserve(tenant, requestId, command);
        return ResponseEntity
            .status(result.newlyCreated()
                ? HttpStatus.CREATED : HttpStatus.OK)
            .body(result.receipt());
    }
}
~~~

The observable contract includes HTTP status, response JSON, identical `reservationId` on replay, and tenant isolation. It does **not** include local variable names, constructor injection, how services are layered, or how many intermediate DTOs the controller allocates.

### 7.2. Error Handler Using Problem Details

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ReservationErrorAdvice {

    @ExceptionHandler(InvalidReservationException.class)
    ResponseEntity<ProblemDetail> invalid(
            InvalidReservationException e) {
        return error(
            HttpStatus.BAD_REQUEST,
            "INVALID_RESERVATION",
            "Reservation request is invalid"
        );
    }

    @ExceptionHandler(StockUnavailableException.class)
    ResponseEntity<ProblemDetail> outOfStock(
            StockUnavailableException e) {
        return error(
            HttpStatus.CONFLICT,
            "STOCK_NOT_AVAILABLE",
            "Requested quantity is unavailable"
        );
    }

    @ExceptionHandler(IdempotencyConflictException.class)
    ResponseEntity<ProblemDetail> conflict(
            IdempotencyConflictException e) {
        return error(
            HttpStatus.CONFLICT,
            "IDEMPOTENCY_CONFLICT",
            "Request key was used for a different operation"
        );
    }

    private ResponseEntity<ProblemDetail> error(
            HttpStatus status,
            String stableCode,
            String safeDetail) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(
                status, safeDetail
            );
        body.setProperty("code", stableCode);
        return ResponseEntity
            .status(status)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(body);
    }
}
~~~

**RFC 9457 Problem Details** defines standard fields like type/title/status/detail/instance and permits extensions like **code**. If the API promises a stable code, assertions should check **code** exactly. There is no need to pin exact **title/detail** wording if they may be localized or rephrased.

Conversely, if **detail** is part of a contract parsed by clients (discouraged), changing it is a contract change and tests should reflect that reality. Do not delete assertions just out of fear of red tests.

### 7.3. Spring Security: A Separate Layer of the Contract

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ReservationSecurity {
    @Bean
    SecurityFilterChain security(HttpSecurity http)
            throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/v1/reservations")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
~~~

Configuring **csrf.disable()** is purely illustrative for a Bearer-token API that does not use session cookies for authentication. Do not copy it into cookie-based browser apps without CSRF analysis. Production requires JWT issuer/audience/signature validation and tenant policies. The test using **spring-security-test jwt()** below **does not prove cryptographic verification**; that belongs in a separate suite boundary.

### 7.4. Choosing Status Codes per Contract

| Case | Example public status | Code worth asserting | Side effect worth asserting |
|---|---:|---|---|
| New reservation | 201 | No business error | One row; stock decremented accurately |
| Replay same key/payload | 200 | No business error | Row/stock unchanged |
| Quantity 0 | 400 | INVALID_RESERVATION | No row, no stock change |
| Insufficient stock | 409 | STOCK_NOT_AVAILABLE | Rollback INSERT |
| Key used with different payload | 409 | IDEMPOTENCY_CONFLICT | No new operation |
| Missing authentication | 401 | Security entry point per contract | No side effect |
| Principal missing scope | 403 | Access denied per contract | No side effect |
| DB unavailable | 5xx | Separate infrastructure code per policy | Do not turn into out-of-stock |

Do not collapse all negative paths into a single **is4xxClientError** assertion if callers must distinguish 400/403/409. Conversely, asserting responses **byte-for-byte** including reason phrases or auto-generated server headers is usually unnecessary.

## 8. Testcontainers and Spring TestContext: Ground Truth, Not Mocks

### 8.1. Minimal Infrastructure Set

To test atomicity and races on PostgreSQL:

- Spring Boot Web, JDBC, Spring Security Resource Server.
- JUnit Jupiter and **spring-boot-starter-test**.
- **spring-security-test**.
- **org.testcontainers:postgresql** and **org.testcontainers:junit-jupiter**.
- PostgreSQL JDBC driver.
- Migrations via Flyway/Liquibase or explicitly configured test SQL init.

Do not spin up Kafka or MinIO if the scenario has no messaging/storage side effects. Do not add containers just to look more "integrated"; pick real components based on the question you need to prove.

### 8.2. Controlled Test JWT Principal Stub

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtException;

@TestConfiguration(proxyBeanMethods = false)
class StubJwtDecoderForMvcTest {
    @Bean
    @Primary
    JwtDecoder jwtDecoder() {
        // MockMvc security-test jwt() creates the principal directly;
        // this is not a cryptographic JWT decoding test.
        return token -> {
            throw new JwtException(
                "Token decoding not under test"
            );
        };
    }
}
~~~

This bean allows OAuth2 Resource Server configuration to initialize in tests without a real issuer URI. To test signed JWTs, configure a **real JwtDecoder** and send an `Authorization` header through the security filter chain; do not use the stub bean.

### 8.3. Integration Test Class

~~~java
import java.util.UUID;
import java.util.Set;
import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@Import(StubJwtDecoderForMvcTest.class)
class ReservationEvidenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void jdbcProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    private String tenant;
    private String sku;
    private UUID requestId;

    @BeforeEach
    void fixture() {
        tenant = "tenant-it-" + UUID.randomUUID();
        sku = "sku-it-" + UUID.randomUUID();
        requestId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available, version
            ) VALUES (?, ?, 5, 0)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanupOwnedFixture() {
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    MvcResult reserve(UUID key, String targetSku, int qty)
            throws Exception {
        return mvc.perform(post("/v1/reservations")
            .with(jwt()
                .jwt(jwt -> jwt.claim("tenant_id", tenant))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reservations.write"
                    )
                ))
            .header("Idempotency-Key", key.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(json.writeValueAsBytes(
                new ReserveRequest(targetSku, qty)
            ))
        ).andReturn();
    }

    int available() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    int rowsFor(UUID key) {
        return jdbc.queryForObject(
            """
            SELECT count(*) FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            Integer.class, tenant, key
        );
    }

    JsonNode body(MvcResult r) throws Exception {
        return json.readTree(
            r.getResponse().getContentAsString()
        );
    }

    // Add tests from sections 9–13 into this class.
}
~~~

**Note:** Examples in this lesson are code fragments within one project, not separate standalone Java files per block. When practicing, combine imports and methods into the right classes/packages, and add a Spring Boot application main and migrations. **Do not run Gradle during this knowledge-authoring step**; the code supports test design, while build validation and content QA are separate processes.

### 8.4. Why Avoid `@Transactional` on the Test Method?

In a full integration test, the service manages its own transactions. Annotating the test method with **@Transactional** can leave test-managed fixtures uncommitted or cause the test to roll back state you thought was durable. If the test calls HTTP via **RANDOM_PORT**, the request runs on another thread and does not share the test transaction anyway.

In this example:

1. Seed DB with `JdbcTemplate` outside a test transaction → commits immediately.
2. Call MockMvc through real Spring service + real transaction.
3. After the response, query DB again with `JdbcTemplate`.
4. Clean up test-owned data after no workers can mutate it.

**Reading the DB from the same uncommitted transaction does not prove durability.** Where scenarios include async Kafka/HTTP or external storage, test-managed rollback does not roll them back either.

### 8.5. TestContext Cache and `PostgreSQLContainer` Lifecycle

Spring TestContext may cache `ApplicationContext` across classes; Testcontainers **@Container static** fields follow class lifecycle. If a context is reused after an earlier class's container stopped, the DataSource may still point to the old JDBC URL. Coordinate container/context lifecycles, use `@DynamicPropertySource` properly, and evict context only when genuinely needed.

Do not use **@DirtiesContext** as a substitute for cleaning tenant data; it does not clean DB rows, Kafka messages, or object stores. Never hardcode host ports or point tests at production databases.

## 9. JUnit: Verifying Results and Response ↔ Database Relationships

Test methods in this section belong inside **ReservationEvidenceIT**, before the closing brace in section 8's example.

### 9.1. Success: Check Meaningful Fields and Committed Data

~~~java
@Test
void createReservationReturnsReceiptMatchingCommittedRow()
        throws Exception {
    MvcResult response = reserve(requestId, sku, 2);

    assertEquals(201, response.getResponse().getStatus());
    assertTrue(MediaType.APPLICATION_JSON.isCompatibleWith(
        MediaType.parseMediaType(
            response.getResponse().getContentType()
        )
    ));

    JsonNode payload = body(response);
    assertEquals("RESERVED",
        payload.path("status").asText());
    assertEquals(sku, payload.path("sku").asText());
    assertEquals(2, payload.path("quantity").asInt());

    // Server generates ID; validate type + DB relationship.
    UUID returnedId = UUID.fromString(
        payload.path("reservationId").asText()
    );

    UUID persistedId = jdbc.queryForObject(
        """
        SELECT reservation_id FROM reservations
        WHERE tenant_id = ? AND request_id = ?
        """,
        UUID.class, tenant, requestId
    );

    assertEquals(persistedId, returnedId);
    assertEquals(1, rowsFor(requestId));
    assertEquals(3, available());

    int persistedQuantity = jdbc.queryForObject(
        """
        SELECT quantity FROM reservations
        WHERE tenant_id = ? AND request_id = ?
        """,
        Integer.class, tenant, requestId
    );
    assertEquals(2, persistedQuantity);
}
~~~

**Strength:** If the controller returns another row's receipt UUID, the test FAILS. If the service returns success without committing to DB, the test FAILS. If the team renames repository/save methods or splits the service into two beans while preserving the contract, the test is unaffected.

**No need to assert** the response JSON has exactly five properties in a fixed order unless the API contract **forbids** extra properties. If strict schema compliance is required, use versioned OpenAPI/JSON Schema validation instead of relying on serializer ordering.

### 9.2. Check Timestamps Semantically, Not as Fixed Strings

~~~java
@Test
void createdAtIsParseableAndConsistentWithDatabase()
        throws Exception {
    MvcResult response = reserve(requestId, sku, 1);
    assertEquals(201, response.getResponse().getStatus());

    java.time.Instant returned =
        java.time.Instant.parse(
            body(response).path("createdAt").asText()
        );
    java.time.Instant persisted = jdbc.queryForObject(
        """
        SELECT created_at FROM reservations
        WHERE tenant_id = ? AND request_id = ?
        """,
        (rs, i) ->
            rs.getTimestamp("created_at").toInstant(),
        tenant, requestId
    );

    assertNotNull(persisted);
    assertTrue(
        java.time.Duration.between(
            returned, persisted
        ).abs().compareTo(
            java.time.Duration.ofMillis(1)
        ) <= 0,
        "Receipt timestamp must represent committed row time"
    );
}
~~~

This tolerates up to 1 ms representation precision difference per the illustrative contract while still tying **the exact same event** together. If the API mandates microsecond precision or exact UTC ISO-8601 format, tests must enforce that contract.

Avoid:

~~~java
assertEquals(
    "2026-12-12T04:00:00Z",
    body.path("createdAt").asText()
);
~~~

in a test using real clock/database time, because that value is not fixed. When a business rule is "expires in exactly 30 minutes", **inject a fixed Clock** to test the calculation—this is controlled dependency injection, not brittle coupling.

### 9.3. Count Rows Within Scope and Use Conservation

~~~java
@Test
void successfulRequestPreservesInventoryConservation()
        throws Exception {
    assertEquals(201,
        reserve(requestId, sku, 2)
            .getResponse().getStatus());

    long reserved = jdbc.queryForObject(
        """
        SELECT COALESCE(SUM(quantity), 0)
        FROM reservations
        WHERE tenant_id = ? AND sku = ?
        """,
        Long.class, tenant, sku
    );

    assertEquals(2L, reserved);
    assertEquals(3, available());
    assertEquals(5L, available() + reserved);
}
~~~

**Do not** use database-wide `COUNT(*)`: parallel tests have their own tenants/SKUs, and fixtures from other suites may exist. Read only test-owned data. When restocking/cancellations exist, include those ledger entries in the equation; never drop valid operations from accounting just to keep a simplified formula.

### 9.4. Verify Semantic Representation Instead of Exact Serializer Layout

These two JSON payloads are equivalent if the contract only specifies field names/values:

~~~json
{
  "status": "RESERVED",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

~~~json
{"quantity":2,"sku":"SKU-42","status":"RESERVED"}
~~~

String comparison FAILS unnecessarily if the serializer changes property order. JSON/JsonPath parsing stays GREEN. However, if the contract specifies **quantity is a number**, do not turn it into a string and accept it anyway:

~~~java
JsonNode quantity = payload.path("quantity");
assertTrue(quantity.isIntegralNumber());
assertEquals(2, quantity.intValue());
~~~

Similarly, for monetary amounts, use **BigDecimal/currency precision** or minor units per contract; avoid exact `double` comparisons on rounding-sensitive calculations.

## 10. JUnit: Business Errors and Rollbacks Without Pinning Specific SQL

### 10.1. Insufficient Stock Must Roll Back the Reservation INSERT

~~~java
@Test
void insufficientStockRejectsWithoutPartialCommit()
        throws Exception {
    MvcResult response = reserve(requestId, sku, 9);

    assertEquals(409, response.getResponse().getStatus());
    assertEquals(
        "STOCK_NOT_AVAILABLE",
        body(response).path("code").asText()
    );
    assertEquals(5, available());
    assertEquals(0, rowsFor(requestId));
}
~~~

What matters is **no committed business side effect**. If the team switches from INSERT-before-UPDATE to UPDATE-before-INSERT while preserving atomicity, the test still passes. If `@Transactional` is accidentally removed and leaves an orphaned row, the test FAILS.

### 10.2. Validation Failure Must Create Zero Side Effects

~~~java
@Test
void invalidQuantityIsRejectedBeforeWritingAnything()
        throws Exception {
    MvcResult response = reserve(requestId, sku, 0);

    assertEquals(400, response.getResponse().getStatus());
    assertEquals(
        "INVALID_RESERVATION",
        body(response).path("code").asText()
    );
    assertEquals(5, available());
    assertEquals(0, rowsFor(requestId));
}
~~~

For endpoints with downstream HTTP, Kafka, or S3, add assertions verifying **no side effects there**, provided the test has a real observer or meaningful boundary mock. Counting internal validator method calls does not replace verifying no payment was recorded.

### 10.3. Do Not Pin Exact Error Detail When Only Code Is Contracted

~~~java
JsonNode problem = body(response);
assertEquals(409, problem.path("status").asInt());
assertEquals(
    "STOCK_NOT_AVAILABLE", problem.path("code").asText()
);
assertFalse(problem.path("detail").asText()
    .contains("jdbc:postgresql"));
~~~

In this example the API can localize wording into Vietnamese or English while clients rely on **code**. **Detail** must not leak infrastructure info, yet tests do not need to pin every punctuation mark. If business requires a fixed message string (rare), mark it explicitly as a managed/versioned contract.

### 10.4. Do Not Confuse Database Outages with Insufficient Stock

If the PostgreSQL connection pool is exhausted or the network drops, SQL gives no valid answer about stock. The API must not catch every `DataAccessException` and return **STOCK_NOT_AVAILABLE**.

A dedicated fault-injection suite can:

1. Intentionally prevent the `DataSource` from acquiring connections in an isolated test context.
2. Send a reserve request.
3. Assert a public **5xx infrastructure error per contract**, not a 409 business error.
4. Verify no partial commit occurred or reconcile if commit ACK was lost.
5. Restore the dependency and query by `requestId`.

Do not claim the test in 10.1 proves full error classification—it only verifies a business case while PostgreSQL is healthy.

## 11. JUnit: Idempotency and Relations Resilient to Internal Optimization

### 11.1. Replaying the Same Key Preserves Receipt and State

~~~java
@Test
void replayReturnsSameReservationWithoutSecondWrite()
        throws Exception {
    MvcResult first = reserve(requestId, sku, 2);
    assertEquals(201, first.getResponse().getStatus());

    UUID originalId = UUID.fromString(
        body(first).path("reservationId").asText()
    );
    assertEquals(3, available());

    MvcResult second = reserve(requestId, sku, 2);

    assertEquals(200, second.getResponse().getStatus());
    UUID replayId = UUID.fromString(
        body(second).path("reservationId").asText()
    );

    assertEquals(originalId, replayId);
    assertEquals(3, available());
    assertEquals(1, rowsFor(requestId));
}
~~~

The test does not assert **`stockRepository.save()` was called once**. It checks meaningful outcomes: stock decremented once, one row exists, and the ID is invariant across replays. Whether the code implements replay via cache or DB lookup, the contract holds.

### 11.2. Same Key with Different Payload Must Be Rejected

~~~java
@Test
void sameKeyDifferentQuantityCannotOverwriteOriginal()
        throws Exception {
    MvcResult first = reserve(requestId, sku, 2);
    UUID id = UUID.fromString(
        body(first).path("reservationId").asText()
    );

    MvcResult conflict = reserve(requestId, sku, 3);

    assertEquals(409, conflict.getResponse().getStatus());
    assertEquals(
        "IDEMPOTENCY_CONFLICT",
        body(conflict).path("code").asText()
    );
    assertEquals(1, rowsFor(requestId));
    assertEquals(3, available());

    UUID persistedId = jdbc.queryForObject(
        """
        SELECT reservation_id FROM reservations
        WHERE tenant_id = ? AND request_id = ?
        """,
        UUID.class, tenant, requestId
    );
    assertEquals(id, persistedId);
}
~~~

If the idempotency check only compares quantity and ignores SKU, a `requestId` could replay under a different SKU. In real systems, compare a **canonical fingerprint** of all operation-affecting fields—e.g., tenant/owner/SKU/quantity/currency/destination when applicable. Expand tests as the contract expands.

### 11.3. When Is Verifying Zero External Calls Right?

Suppose the service only calls **PaymentChargeClient** once a reservation is authorized for payment. For a request rejected due to negative quantity, the requirement is **zero money charged**. An interaction assertion at the **outbound payment boundary** is meaningful:

~~~java
assertEquals(
    0,
    fakePaymentProvider.chargesFor(operationId).size()
);
~~~

However, **verify(paymentFacade).buildPayload()** proves neither presence nor absence of a charge. Inspect **real or stateful simulated side-effect boundaries**, rather than freezing internal helpers.

### 11.4. Avoid Checking IDs by Assumed Sequential Counters

~~~java
// Brittle: UUIDs, sequences, or DB ID allocations
// are not commit order unless contracted.
assertEquals("RES-000001", firstId);
assertEquals("RES-000002", secondId);
~~~

Replace with:

~~~java
assertNotEquals(firstId, secondId);
assertEquals(firstId, persistedIdFor(firstRequestId));
assertEquals(secondId, persistedIdFor(secondRequestId));
~~~

With PostgreSQL sequences, a rolled-back transaction still consumes sequence numbers; do not demand gap-free sequential IDs when the business contract only requires uniqueness. If IDs truly are legally mandated sequential invoice numbers, that is a **separate business requirement** needing its own algorithm and tests.

## 12. Authorization, Tenant Isolation, and Negative Assertions

### 12.1. Anonymous Requests Must Never Reach the Service

~~~java
@Test
void anonymousRequestIsUnauthorizedAndDoesNotMutateDb()
        throws Exception {
    MvcResult response = mvc.perform(
        post("/v1/reservations")
            .header("Idempotency-Key", requestId.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(json.writeValueAsBytes(
                new ReserveRequest(sku, 2)
            ))
    ).andReturn();

    assertEquals(401, response.getResponse().getStatus());
    assertEquals(5, available());
    assertEquals(0, rowsFor(requestId));
}
~~~

There is no need to assert **`SecurityFilterChain` ran exactly four filters**. Filter counts change across Spring Security upgrades. The business/security contract is **401 with zero side effects**; framework-level filter ordering belongs in a separate security-config suite if required.

### 12.2. Valid JWT Principal Missing Required Scope

~~~java
@Test
void authenticatedUserWithoutWriteScopeIsForbidden()
        throws Exception {
    MvcResult response = mvc.perform(
        post("/v1/reservations")
            .with(jwt()
                .jwt(jwt -> jwt.claim("tenant_id", tenant))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reservations.read"
                    )
                ))
            .header("Idempotency-Key", requestId.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(json.writeValueAsBytes(
                new ReserveRequest(sku, 1)
            ))
    ).andReturn();

    assertEquals(403, response.getResponse().getStatus());
    assertEquals(5, available());
    assertEquals(0, rowsFor(requestId));
}
~~~

Tests using mock JWT principals **do not prove JWT signature/issuer/audience verification**. The evidence gathered covers method authorization and side effects with/without the target scope. To test signed JWTs, send a signed Bearer token through the filter chain with a real decoder/keys in a test profile.

### 12.3. Isolating Two Tenants Sharing the Same SKU

~~~java
@Test
void sameSkuAcrossTenantsUsesDistinctInventory()
        throws Exception {
    String otherTenant = "tenant-it-" + UUID.randomUUID();
    UUID otherRequestId = UUID.randomUUID();

    jdbc.update(
        """
        INSERT INTO inventory_stock(tenant_id, sku, available)
        VALUES (?, ?, 9)
        """,
        otherTenant, sku
    );

    try {
        MvcResult first = reserve(requestId, sku, 2);
        assertEquals(201, first.getResponse().getStatus());

        MvcResult second = mvc.perform(
            post("/v1/reservations")
                .with(jwt()
                    .jwt(jwt -> jwt.claim(
                        "tenant_id", otherTenant
                    ))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_reservations.write"
                        )
                    ))
                .header(
                    "Idempotency-Key",
                    otherRequestId.toString()
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(
                    new ReserveRequest(sku, 4)
                ))
        ).andReturn();

        assertEquals(201, second.getResponse().getStatus());
        assertEquals(3, available());
        int otherAvailable = jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, otherTenant, sku
        );
        assertEquals(5, otherAvailable);
        assertEquals(1, rowsFor(requestId));
    } finally {
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            otherTenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            otherTenant
        );
    }
}
~~~

**Do not** treat `stock A + B == 8` as sufficient: a bug could deduct twice from tenant A while crediting tenant B. Assert **per tenant and per SKU** within scope. If the real system relies on PostgreSQL row-level security, add a suite verifying RLS policies under the corresponding roles/connection settings.

### 12.4. Error Responses Must Not Leak Infrastructure Details

Check **what must not be exposed** when handlers return 5xx:

~~~java
String publicBody = response.getContentAsString();
assertFalse(publicBody.contains("jdbc:postgresql"));
assertFalse(publicBody.contains("Bearer "));
assertFalse(publicBody.contains("stackTrace"));
assertFalse(publicBody.contains("10.0."));
~~~

Simple markers are supplementary checks, not a substitute for redaction policies, Problem Details reviews, or logging/security testing. **Do not** assert stack traces have a specific line count since production should not return them at all.

### 12.5. When Auth Error Codes Are Not Yet Contracted

One application leaves Spring Security `AuthenticationEntryPoint` returning 401 with an empty body, while another returns Problem Details. Where no body format is contracted, assert only **401 + no side effects**. Do not pin an imagined JSON format that the security filter chain does not implement.

If clients need stable error codes even on 401/403, configure `AuthenticationEntryPoint`/`AccessDeniedHandler` appropriately and add specific contract tests.

## 13. Request/Response Assertions: Specific Enough Without Rigidity

### 13.1. Verify Types Instead of Stringifying Everything

~~~java
JsonNode responseBody = body(response);
assertTrue(responseBody.path("quantity").isIntegralNumber());
assertEquals(2, responseBody.path("quantity").intValue());

assertTrue(responseBody.path("status").isTextual());
assertEquals(
    "RESERVED", responseBody.path("status").textValue()
);

UUID id = UUID.fromString(
    responseBody.path("reservationId").asText()
);
assertNotNull(id);
~~~

**Never** assert only that the JSON body is non-empty or status is 2xx; that misses wrong types, wrong quantities, or mismatched receipts.

### 13.2. Optional and Nullable Fields

Suppose the receipt adds an optional **note** field:

- If the contract permits **omitted field or null**, tests should not force both forms to behave identically.
- If the contract distinguishes **absent field** from **null field**, tests must check specifically.
- If the field is required, use **hasNonNull** or `JsonPath.exists` per semantics.

~~~java
assertTrue(responseBody.hasNonNull("reservationId"));
assertEquals("RESERVED",
    responseBody.path("status").asText());
~~~

Do not abandon response schema validation just because one optional field may vary. Use OpenAPI/JSON Schema compatibility checks to validate required properties, enum values, and types at the API boundary.

### 13.3. BigDecimal and Monetary Units

A quote costs **1.50 USD**. You can represent it with:

~~~java
new java.math.BigDecimal("1.50")
~~~

If the contract uses minor units, the response must have **150 cents** as an integer. Do not assert prices via **`double == 1.5`** after rounding arithmetic; do not pin exact scale unless the contract mandates a fixed numeric format. **Monetary semantics** are worth protecting; exact formatting is only worth pinning when clients rely on it.

### 13.4. Do Not Use `containsString` as a Primary Assertion

~~~java
assertTrue(responseText.contains("RESERVED"));
~~~

This PASSES even when the response is:

~~~json
{"status":"NOT_RESERVED","message":"Cannot return RESERVED"}
~~~

Parse the field and assert exact **status=RESERVED**. Substring checks are only appropriate when genuinely verifying a text pattern per contract.

### 13.5. Do Not Lock Uncontracted Headers or Framework Versions

Normally there is no reason to pin **Server**, **Date**, auto-generated correlation headers, or exact HTTP header name casing. Yet you must assert **Cache-Control: no-store** if errors/receipts are sensitive per security contract; **Location** if POST creation promises a resource URL; **Content-Disposition** if downloads must be attachments; and **Retry-After** if throttling contracts require it.

The line lies in **meaning and impact on the client**, not whether a header happens to appear in today's response.

### 13.6. Match at the Right Strictness Level

| Level | Example | When appropriate |
|---|---|---|
| Status only | 201 | Smoke test, insufficient for business logic |
| Required fields | status=RESERVED | Public JSON contract |
| Field type + valid format | UUID/Instant/integer | API schema |
| Cross-fact relation | response.reservationId = DB.reservationId | Integration consistency |
| Invariant set | available + sum(reserved) = initial | Business safety |
| Full schema + constraints | OpenAPI/JSON Schema | Versioned API compatibility |
| Byte-for-byte | File digest, cryptographic signature | Only when exact bytes are the contract |

For most JSON APIs, **parse + type + field + relationship** is the sweet spot. For images, zip archives, signed CSVs, or legal documents, **bytes/order may be the contract**; byte-exact assertions are not wasted coupling there.

### 13.7. Do Not Blindly Ignore Every Unknown Field

If clients perform **strict schema validation**, adding an uncontracted field can be backward-incompatible. If the contract permits forward-compatible additional properties, full-JSON matching causes false failures. Decide based on schema/API version and consumer expectations.

For security-sensitive responses, accidentally adding **passwordHash**, **tenantSecret**, or **internalObjectKey** is a critical regression to catch. Use an **allowlist of public fields** or verify public DTO serialization per policy, rather than checking three fields and ignoring leaks.

## 14. Mocks vs. Integration: When Is Interaction Verification Valid?

### 14.1. Unit Tests May Mock to Isolate Algorithms

In a unit test of **DiscountCalculator**, mocking `RateProvider` to return a fixed rate isolates discount math. Yet a service unit test calling:

~~~java
verify(repository).save(any());
~~~

only shows an invocation happened—it does **not** prove the transaction committed, database constraints fired, or concurrent updates avoided overselling.

Mocks are valuable for controlling inputs/fault points, provided conclusions stay scoped to the evidence level:

| Test setup | What it proves | What remains unproven |
|---|---|---|
| Mockito mock repository | Service picks code path/calls under assumptions | SQL, transactions, constraints, DB isolation |
| @WebMvcTest + mocked service | Routing, binding, validation, response mapping | Real business DB writes |
| @SpringBootTest + PostgreSQL Testcontainers | Spring wiring, SQL, transactions, persisted state | External HTTP dependencies if mocked |
| RestClient + MockWebServer TCP | HTTP request/response over sockets, parsing, errors | Production gateway, all network partitions |
| Kafka Testcontainers + real consumer | Broker publish/consume, dedup/projection | Production throughput/failover outside test |
| Full e2e with provider sandbox | Part of real provider contract | Every region/capacity/failure mode |

### 14.2. Overused Mockito Assertions

~~~java
verifyNoMoreInteractions(
    inventoryRepository,
    reservationRepository,
    mapper,
    clock,
    metrics
);
~~~

This test breaks simply because the team added metrics, auditing, or an optimization query. If there is a requirement "never call PaymentCharge when validation fails", verify only the **PaymentCharge boundary** in unit tests or check fake payment server state, rather than forbidding unrelated interactions.

### 14.3. For External Effects, Interaction Can Be the Business Contract

Some observations truly matter:

- **Charge count** per payment operation ID: no double charging.
- **Email count sent to a user** in a workflow if the contract specifies a single email.
- **No webhook sent** when the transaction has not committed.
- **No S3 object written** when the request lacks permissions.

These are valuable external-effect assertions. Still, implementations may add retries, so sometimes asserting **HTTP POST count == 1** is too strict; better to assert **one unique charge** at the provider with a stable idempotency key.

### 14.4. Avoid Verifying Private Helpers or ORM Lifecycle as Specifications

Do not require:

~~~java
verify(entityManager).flush();
verify(entityManager).clear();
verify(hibernateSession).evict(any());
~~~

in an API integration test that only needs committed state. **Flush does not equal commit**: SQL may be sent to the database and then rolled back. Durable state evidence must be read after the commit boundary, not from Mockito invocations.

### 14.5. One Exception: Performance/Nonfunctional Requirements

If a requirement states **one request must not cause N+1 database queries**, checking query counts makes sense in a performance/instrumentation suite. Even then, do not pin exact SQL strings (column aliases, whitespace, join order) in functional tests. Use reasoned budgets/upper bounds:

~~~text
For 20 invoices:
  SQL statements must remain bounded
  compared with 1 invoice.
No N+1 linear explosion.
~~~

Tests must control environment, fetch plans, and fixtures; such measurements are **nonfunctional contracts**, not assertions about business amounts.

## 15. Testing HTTP Dependencies: Endpoint Contract Over HTTP Client Implementation

### 15.1. Read-Only Shipping Quote Service Example

The Reservation API may call a quote service before recording an order. To test the adapter, use a real socket HTTP server such as **OkHttp MockWebServer**, rather than mocking `RestClient` to return a hand-picked DTO.

Contract:

~~~http
GET /internal/quotes?sku=SKU-42&quantity=2
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"shippingCents":490}
~~~

When refactoring from `RestClient` to `WebClient` or another HTTP client, business semantics must remain identical: GET with exact SKU/quantity, parse valid quote, handle errors/statuses per policy. No need to assert the HTTP client class name or how many builder methods were called.

### 15.2. HTTP Boundary Adapter

~~~java
import org.springframework.web.client.RestClient;

record ShippingQuote(long shippingCents) {}

class ShippingQuoteClient {
    private final RestClient http;

    ShippingQuoteClient(RestClient http) {
        this.http = http;
    }

    long quote(String sku, int quantity) {
        ShippingQuote response = http.get()
            .uri(b -> b.path("/internal/quotes")
                .queryParam("sku", sku)
                .queryParam("quantity", quantity)
                .build())
            .retrieve()
            .body(ShippingQuote.class);

        if (response == null
                || response.shippingCents() < 0) {
            throw new IllegalStateException(
                "Invalid quote response"
            );
        }
        return response.shippingCents();
    }
}
~~~

This is a read-only adapter demonstrating the contract; production needs finite timeouts, exception translation, retry budgets, and proper service-to-service auth. Do not treat this adapter's `IllegalStateException` as a public error contract. Spring `RestClient` requires Spring Framework 6.1+; projects must use a compatible Spring Boot version.

### 15.3. Integration Test Parses Query Parameters Instead of Raw URLs

~~~java
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.*;

class ShippingQuoteHttpContractIT {

    @Test
    void sendsCorrectSemanticsWithoutPinningQueryOrder()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(
                new MockResponse()
                    .setResponseCode(200)
                    .addHeader(
                        "Content-Type", "application/json"
                    )
                    .setBody("{\"shippingCents\":490}")
            );

            ShippingQuoteClient client =
                new ShippingQuoteClient(
                    RestClient.builder()
                        .baseUrl(server.url("/").toString())
                        .build()
                );

            assertEquals(490L,
                client.quote("SKU-42", 2));

            RecordedRequest outbound =
                server.takeRequest(3, TimeUnit.SECONDS);
            assertNotNull(outbound);
            assertEquals("GET", outbound.getMethod());
            assertEquals(
                "/internal/quotes",
                outbound.getRequestUrl()
                    .encodedPath()
            );
            assertEquals(
                "SKU-42",
                outbound.getRequestUrl()
                    .queryParameter("sku")
            );
            assertEquals(
                "2",
                outbound.getRequestUrl()
                    .queryParameter("quantity")
            );
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Do not** check the raw URL string:

~~~java
assertEquals(
    "/internal/quotes?sku=SKU-42&quantity=2",
    recordedRequest.getPath()
);
~~~

because query parameters can reorder without changing the HTTP contract. **Only when request signing/canonical URL ordering is genuinely part of the contract** should exact bytes/order be pinned.

### 15.4. HTTP 429/503 and Network Errors Have Their Own Requirements

If Quote Service returns **429** or **503**, Inventory API should classify it as dependency throttling/unavailability per policy. Tests verify:

- Downstream stub returns real HTTP status.
- Public API returns the **stable dependency error code** per contract.
- Database reservations/stock remain unmutated if the call occurs before the transaction.
- No raw downstream auth tokens, hosts/IPs, or HTML debug bodies are reflected.

If the TCP stream breaks before a response, the client may see a **transport error** instead of HTTP 503. Avoid tying tests to the exact lowest-level exception class of an HTTP client that might be swapped; verify typed error classification and committed business state at the service boundary.

### 15.5. Do Not Assert Attempt Counts When Retries Are Not Part of the Contract

An implementation might perform:

~~~text
Quote GET attempt 1 → 503
Backoff per policy
Quote GET attempt 2 → 200
API returns quote successfully
~~~

If the API contract allows safe retries, tests should not force the Quote client to send **exactly one HTTP request**. Instead check:

- Every attempt carries allowed SKU/quantity/auth scope.
- Maximum N attempts or total deadline in a resilience suite.
- No unexpected POST mutations.
- Final quote/receipt and DB state are correct.

Only if a requirement forbids retries due to rate limits or side effects is asserting **attempts == 1** a justified contract rather than arbitrary coupling.

## 16. Kafka and Outbox: Verify What Was Promised, Not the Scheduler Timing

### 16.1. Source Transaction vs. Asynchronous Timing

Suppose `ReservationService` also writes a **ReservationCreated** outbox event in the same PostgreSQL transaction. A publisher reads the outbox and sends to Kafka; a consumer updates a projection in a separate database:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Reservation API
    participant D as Source PostgreSQL
    participant K as Kafka
    participant P as Projection consumer
    participant R as Read-model DB
    C->>A: Reserve request K
    A->>D: INSERT reservation + outbox event E
    D-->>A: COMMIT
    A-->>C: 201 receipt R
    D->>K: Event E, retries possible
    K->>P: E, redelivery possible
    P->>R: Inbox dedup + projection
    Note over C,R: Read model eventually catches up to source
~~~

Immediately after 201, **source DB** has committed while the **Kafka consumer** may not have processed the event yet. Never assert the projection already has the row in the same millisecond as the HTTP response unless the contract explicitly promises synchronous read-your-writes at that layer.

### 16.2. Outbox Schema and Durable Intent

~~~sql
CREATE TABLE reservation_outbox (
    event_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    reservation_id UUID NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    CONSTRAINT uq_outbox_intent UNIQUE (
        tenant_id, request_id, event_type
    ),
    CONSTRAINT fk_outbox_reservation
        FOREIGN KEY (reservation_id)
        REFERENCES reservations(reservation_id)
);
~~~

This is an **architectural extension**, not a table created in section 8's test. To practice it, extend migrations and service: insert the outbox row **after the guarded stock update succeeds and before transaction commit**; on insufficient stock, roll back both reservation and outbox. What matters is one durable intent per successful operation, not a specific **`kafkaTemplate.send()`** call.

### 16.3. Assert Source DB Immediately After Commit

~~~sql
SELECT event_id, reservation_id, request_id, event_type, payload
FROM reservation_outbox
WHERE tenant_id = :tenant
  AND request_id = :requestId;
~~~

Assertions:

- Exactly one **ReservationCreated** intent for a successful request.
- **reservation_id** in the event matches the committed row and HTTP receipt.
- Payload business fields match SKU/quantity/tenant per the event contract.
- No outbox event for business rejections.
- Replaying the same idempotency key does not create a new **eventId** for the same business intent.

Do not hardcode outbox timestamps, `event_id` literals, or JSON property ordering inside `JSONB` unless required.

### 16.4. Consumer Projection Uses Eventual Assertions

Illustrative snippet for a dedicated suite with **Kafka Testcontainers + real consumer + real read-model DB**:

~~~java
// Variables/repos belong to MessagingIntegrationIT:
// committedReceipts, projectionRepository, inboxRepository.

Set<UUID> expectedIds = committedReceipts.stream()
    .map(ReservationReceipt::reservationId)
    .collect(java.util.stream.Collectors.toSet());

org.awaitility.Awaitility.await()
    .atMost(java.time.Duration.ofSeconds(20))
    .pollInterval(java.time.Duration.ofMillis(100))
    .untilAsserted(() -> {
        Set<UUID> actualIds =
            projectionRepository.reservationIdsForTenant(tenant);
        assertEquals(expectedIds, actualIds);
        assertEquals(
            expectedIds.size(),
            inboxRepository.distinctAppliedEventCountForTenant(
                tenant
            )
        );
    });
~~~

**Do not** treat this snippet as runnable unless your project already has those repositories, consumer schema, and `KafkaContainer`. It purely illustrates **how to pick assertions** once real components exist.

Deadline-bounded polling is better than `Thread.sleep(500)` followed by a count check, yet you still need **consumer progress/offset/checkpointing** when proving all events in the test window were handled. Reaching expected IDs once does not prove delayed duplicates won't occur; add a replay test with the same `eventId`.

### 16.5. At-Least-Once May Have Multiple Records Yet One Side Effect

~~~text
Publisher sends eventId E
Kafka appends E
Publisher loses ACK
Publisher retries same eventId E
Kafka may hold two records carrying E
Consumer receives twice
Inbox unique (consumerName, eventId)
Projection applies business effect only once
~~~

If the system's contract is **at-least-once delivery + idempotent consumer**, tests should not assert the Kafka topic always contains **exactly one record**. The right invariant is **one unique business effect** in the projection/ledger for `eventId` E.

A test can intentionally send duplicate E, wait for the consumer checkpoint, and assert:

~~~text
events physically delivered >= 2
inbox unique applied events == 1
projection business side effects == 1
~~~

Pin **exact physical delivery count** only when it is explicitly part of a configured transport contract (e.g., specific transactional producer semantics). Never claim end-to-end exactly-once solely because one integration test PASSED.

### 16.6. Event Ordering: Assert Only Where Ordering Is Guaranteed

Kafka only guarantees ordering **within a single partition** in record order, with no default total order across partitions. If two reservations for different customers/aggregate keys land on two partitions, tests must not assert **consumer A finishes before consumer B**. If business requires ordered state changes for the same aggregate, partition key/sequence/version is part of the contract to verify.

Tests should assert:

- Each event carries aggregate ID and valid version/sequence if specified by contract.
- Consumer applies versions per rule; stale versions do not overwrite newer versions.
- Final projection holds the right state for the aggregate.
- Duplicate events produce no duplicate side effects.

## 17. Time, UUIDs, Randomness, and Nondeterministic Values

### 17.1. Injectable Clock When Rules Depend on Time

If business defines a reservation as expiring after 30 minutes, an implementation can use:

~~~java
class ReservationExpiry {
    private final java.time.Clock clock;

    ReservationExpiry(java.time.Clock clock) {
        this.clock = clock;
    }

    java.time.Instant expiresAt() {
        return clock.instant()
            .plus(java.time.Duration.ofMinutes(30));
    }
}
~~~

Test:

~~~java
Clock frozen = Clock.fixed(
    Instant.parse("2026-01-01T12:00:00Z"),
    ZoneOffset.UTC
);
ReservationExpiry expiry = new ReservationExpiry(frozen);

assertEquals(
    Instant.parse("2026-01-01T12:30:00Z"),
    expiry.expiresAt()
);
~~~

In unit/domain tests, **injecting Clock** makes rules deterministically testable. In integration tests using **DB `clock_timestamp()`**, do not assume the database clock matches a frozen Java `Clock` unless the DB design synchronizes with the same time source. When timestamps only need to be near creation time, verify a **reasonable window** or cross-check against the persisted timestamp.

### 17.2. UUIDs Are Identities, Not Random Literals to Guess

Do not check:

~~~java
assertEquals("00000000-0000-0000-0000-000000000001",
    receipt.reservationId().toString());
~~~

when the production service uses `UUID.randomUUID()`. Replace with:

~~~java
assertNotNull(receipt.reservationId());
assertEquals(
    receipt.reservationId(),
    persistedReservationId
);
~~~

If **UUID v7/ULID sortability** is required, checking its specific version/format/order can be a valid contract, provided it is documented in the specification. **Parseable UUID** alone is not enough to prove UUID v7.

### 17.3. Randomized Tests Must Have Reproducible Seeds

A test generating hundreds of random requests can uncover corner cases, yet on failure you need the **random seed** and inputs used. If every rerun picks a new seed and the bug disappears, the report prevents debugging.

~~~java
long seed = 123456789L;
java.util.Random random = new java.util.Random(seed);
int qty = 1 + random.nextInt(4);
~~~

The seed is a **test input to preserve**, not an implementation detail. For property-based tests, the framework should report the minimal counterexample and seed. Never draw a random seed from the clock without logging it.

### 17.4. Finite Deadlines and Avoiding Overly Tight Timing Checks

If the business contract states **the API must respond within 2 seconds**, that deadline can be checked in an appropriate environment. Functional integration tests, however, normally should not assert "PostgreSQL transaction under 37 ms" on shared CI. Container cold starts, JIT, CPU contention, GC, and disk I/O cause timing jitter.

Separate:

- **Functional correctness:** values/statuses/DB invariants, with timeouts generous enough to catch hangs.
- **Performance/SLO suite:** P95/P99, throughput, concurrency, and resource budgets in a representative measurement environment.

Never bump a test timeout from 100 ms to 20 seconds to hide a deadlock; when timeouts happen, gather diagnostics on threads/connection pools/DB waits and fix the root cause.

## 18. Ordering: Do Not Assert Guarantees the System Never Made

### 18.1. Lists Without `ORDER BY` Have No Promised Order

SQL:

~~~sql
SELECT reservation_id, status
FROM reservations
WHERE tenant_id = :tenant;
~~~

Without **ORDER BY**, the database promises no row order. Index changes, execution plans, PostgreSQL upgrades, or parallel queries can change order. A test asserting **the first element** must be the earliest-created reservation is wrong coupling when the API specifies no sort.

If the contract only specifies the **result set**, use an order-independent comparison that **still verifies all elements**:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

assertThat(returnedIds)
    .containsExactlyInAnyOrderElementsOf(expectedIds);
~~~

This catches missing or extra elements. If duplicates are permitted by business rules, use **multiset/frequency comparison** instead of coercing to a `Set`, which would hide duplicate bugs.

### 18.2. If the API Promises Sorting, Ordering Is the Contract

Example:

~~~http
GET /v1/reservations?sort=createdAt,desc
~~~

If the contract mandates descending by `createdAt`, tests **must** assert it. Still, when two rows share the same timestamp, sorting only by `createdAt` creates nondeterministic ties. Designs should add a stable tie-breaker, e.g.:

~~~sql
ORDER BY created_at DESC, reservation_id DESC
~~~

With cursor pagination, tests must verify **no skipped or duplicated items** while paging across a stable sort key and cursor semantics, rather than snapshotting only the first ten rows in one run.

### 18.3. Distinguish List Order, DB Commit Order, and Kafka Order

These are not necessarily equivalent:

~~~text
Order client sends requests
Order server receives requests
Order SQL transactions commit
Order Kafka records are appended
Order consumers finish side effects
Order API list returns results
~~~

If the business contract does not require FIFO, integration tests should not expect task A to always win a race. When priority/sequence processing is mandatory, specify the protocol and assert the **committed sequence/version**, rather than using wall-clock logs across hosts as proof of total ordering.

### 18.4. Asserting Collection Contents Must Not Become Too Weak

Wrong:

~~~java
assertTrue(actualIds.contains(expectedId));
~~~

If the response leaks 100 extra IDs from another tenant, the test still PASSES. Better:

~~~java
assertEquals(
    Set.copyOf(expectedIds),
    Set.copyOf(actualIds)
);
assertEquals(expectedIds.size(), actualIds.size());
~~~

This verifies both the set and size to catch duplicates when IDs must be unique. Where duplicates are valid, use proper multiset semantics rather than blindly converting to a `Set`.

## 19. Concurrency: Verify Per-Task Outcomes and Invariants, Not Scheduler Order

### 19.1. Scenario: Eight Requests Competing for Three Units of Stock

~~~text
Inventory initial available = 3
Eight distinct request IDs
Every request quantity = 1

Expected:
  3 COMMITTED
  5 BUSINESS_REJECTED
  0 unexpected errors/timeouts
  final available = 0
  reservation count = 3
  sum(reservation quantity) = 3
  successfulRequestIds == persistedRequestIds
~~~

A test asserting only **available=0** can PASS if four requests reported success while stock deducted three times. A test counting only 3 HTTP 201s can PASS if the database wrote the wrong rows. You need **per-task outcomes + final DB invariant + cross-checks**.

### 19.2. Direct JUnit Test via Spring-Managed Service

Example added to **ReservationEvidenceIT** by injecting **ReservationService** and importing **java.util.concurrent** and **java.util.ArrayList**:

~~~java
@Autowired ReservationService service;

record TaskOutcome(
    UUID requestId,
    String kind,
    UUID reservationId,
    Throwable failure
) {}

@Test
void concurrentReservationsPreserveContractAndInvariant()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock
        SET available = 3
        WHERE tenant_id = ? AND sku = ?
        """,
        tenant, sku
    );

    List<UUID> ids = java.util.stream.IntStream
        .range(0, 8)
        .mapToObj(i -> UUID.randomUUID())
        .toList();

    ExecutorService pool = Executors.newFixedThreadPool(8);
    CountDownLatch ready = new CountDownLatch(8);
    CountDownLatch start = new CountDownLatch(1);
    List<Future<TaskOutcome>> futures = new ArrayList<>();
    List<TaskOutcome> observed = new ArrayList<>();

    try {
        for (UUID id : ids) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                try {
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        return new TaskOutcome(
                            id, "TIMEOUT", null,
                            new TimeoutException("Start barrier")
                        );
                    }
                    ReserveResult result = service.reserve(
                        tenant, id, new ReserveRequest(sku, 1)
                    );
                    return new TaskOutcome(
                        id, "COMMITTED",
                        result.receipt().reservationId(), null
                    );
                } catch (StockUnavailableException rejected) {
                    return new TaskOutcome(
                        id, "BUSINESS_REJECTED", null, rejected
                    );
                } catch (Exception unexpected) {
                    return new TaskOutcome(
                        id, "UNEXPECTED", null, unexpected
                    );
                }
            }));
        }

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        long deadline = System.nanoTime()
            + TimeUnit.SECONDS.toNanos(15);
        for (int i = 0; i < futures.size(); i++) {
            Future<TaskOutcome> future = futures.get(i);
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0 && !future.isDone()) {
                future.cancel(true);
                observed.add(new TaskOutcome(
                    ids.get(i), "TIMEOUT", null, null
                ));
                continue;
            }
            try {
                observed.add(future.get(
                    Math.max(0, remaining),
                    TimeUnit.NANOSECONDS
                ));
            } catch (TimeoutException timeout) {
                future.cancel(true);
                observed.add(new TaskOutcome(
                    ids.get(i), "TIMEOUT", null, timeout
                ));
            } catch (ExecutionException | CancellationException e) {
                observed.add(new TaskOutcome(
                    ids.get(i), "UNEXPECTED", null, e
                ));
            }
        }
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertTrue(
            pool.awaitTermination(5, TimeUnit.SECONDS),
            "Workers must stop before final DB readback"
        );
    }

    assertEquals(8, observed.size());
    assertEquals(3, observed.stream().filter(x ->
        x.kind().equals("COMMITTED")
    ).count(), observed.toString());
    assertEquals(5, observed.stream().filter(x ->
        x.kind().equals("BUSINESS_REJECTED")
    ).count(), observed.toString());
    assertFalse(observed.stream().anyMatch(x ->
        x.kind().equals("UNEXPECTED")
            || x.kind().equals("TIMEOUT")
    ), observed.toString());

    Set<UUID> successfulIds = observed.stream()
        .filter(x -> x.kind().equals("COMMITTED"))
        .map(TaskOutcome::requestId)
        .collect(java.util.stream.Collectors.toSet());

    Set<UUID> persistedIds = jdbc.query(
        """
        SELECT request_id FROM reservations
        WHERE tenant_id = ? AND sku = ?
        """,
        (rs, i) -> rs.getObject(
            "request_id", UUID.class
        ),
        tenant, sku
    ).stream().collect(java.util.stream.Collectors.toSet());

    assertEquals(successfulIds, persistedIds);
    assertEquals(3, persistedIds.size());
    assertEquals(0, available());
}
~~~

**Key point:** The test does not assert **which three `requestId`s win**, because scheduler and PostgreSQL lock order are not specified as FIFO. It asserts exact counts of three commits and five business rejections. Switching from JDBC to JPA changes transaction mechanics while preserving business invariants.

### 19.3. Limitations of This Concurrency Test

- It invokes the service via Spring bean, not HTTP ingress/sockets or JWT.
- It does not prove every interleaving; the latch only aligns start times closely.
- It does not prove fairness, starvation freedom, or throughput SLOs.
- On Future timeout, **`cancel(true)` does not guarantee the DB transaction rolled back immediately**; the test must fail if workers fail to finish and reconcile by `requestId` if timeouts happen after commit.
- No restock/cancellations happen during the test; if they did, the stock equation must expand.
- Never annotate the JUnit method with `@Transactional` expecting that transaction to cover worker threads.

### 19.4. Cross-Checking Stronger Than Counts

In a deeper test, verify for every `COMMITTED` outcome:

~~~text
Task requestId == row request_id
Returned reservationId == row reservation_id
Returned quantity == row quantity
Tenant and SKU also match
~~~

And for `BUSINESS_REJECTED`, no row exists for that `requestId`. This catches **a task mistakenly receiving another task's receipt**, even when total counts and stock look right.

### 19.5. When Execution Order Itself Is the Contract

If business requires a strict single FIFO queue, assert ordering via **sequence numbers, commit logs, or FIFO queue events**, rather than claiming total order from Future submission order or thread timestamps. Place barriers carefully; a barrier after acquiring a row lock can deadlock the test itself.

## 20. ORM, JDBC, Migrations: Verify Transactions and Data Instead of SQL Text

### 20.1. Swap Persistence Implementations While Protecting the Same Behavior

A team can replace:

~~~text
@Transactional service
  → Spring Data JPA Repository
  → Hibernate
  → JDBC driver
  → PostgreSQL
~~~

with:

~~~text
@Transactional service
  → JdbcTemplate / NamedParameterJdbcTemplate
  → JDBC driver
  → PostgreSQL
~~~

Tests must still catch:

- New reservations commit and can be read back.
- Transactions roll back on insufficient stock.
- Unique constraints/idempotency block duplicates.
- Concurrent requests do not oversell.
- Tenant isolation stays intact.

They do not need to assert the same Entity class name, Hibernate dialect, statement count, or `repository.save()` call count.

### 20.2. Note: Hibernate Flush Differs from Commit

A test doing:

~~~java
entityManager.persist(reservation);
entityManager.flush();
assertNotNull(reservation.getId());
~~~

does not prove **the transaction committed and data is durable**. Flush sends SQL before commit; the transaction can still roll back. Under Spring Data **@DataJpaTest**, tests run inside a test-managed transaction that rolls back after the method. That slice test fits mapping/repository checks, not full integration verification of post-HTTP commits.

To prove commit, cross a real boundary ending the transaction and read the result **outside** that transaction. Never treat Hibernate statistics alone as proof of business state.

### 20.3. Reading the Real DB Can Still Be Brittle If Tests Expose Schema Details

A direct SQL query can break when a migration renames table **reservations** to **reservation_records** even though business behavior didn't change. Two options:

1. Treat **physical schema** as a contract if data warehouses/ETLs/other services read the table directly; migrations then carry explicit compatibility requirements.
2. If schema is internal implementation, encapsulate **business evidence retrieval** behind a test evidence adapter/repository reading authoritative state; when schema changes, update one place.

Example:

~~~java
record ReservationEvidence(
    UUID reservationId,
    UUID requestId,
    String sku,
    int quantity
) {}

interface ReservationEvidenceReader {
    List<ReservationEvidence> committedFor(
        String tenant, String sku
    );
}
~~~

An implementation of the reader uses `JdbcTemplate`/SQL, while assertions speak in terms of **ReservationEvidence**. **Never mock the reader to return hardcoded expected values**, or the integration test loses real database evidence.

### 20.4. If N+1 Matters, Measure Performance Contracts Separately

Suppose listing 50 reservations also returns SKU metadata. If ORM lazy loading triggers 51 SQL queries, functional tests still pass while performance suffers. Add a dedicated suite measuring query counts/latency/query plans with representative fixtures and **justified thresholds**. Do not force an idempotency test to execute exactly one flush and two SELECTs merely because Hibernate happens to do so today.

### 20.5. Migration Verification Needs Its Own Target

A migration may:

- Add a unique index preventing duplicate request IDs.
- Add `CHECK available >= 0`.
- Change column types/numeric precision.
- Create triggers or deferred constraints.

If the requirement is that the DB rejects duplicates or negative stock, test **real interactions** against PostgreSQL—e.g., running two inserts with the same unique key in proper transactions and asserting constraint violation; that is a data contract, not implementation coupling. Do not assert exact migration filenames in every HTTP test.

### 20.6. Constraint Exceptions May Vary by Driver/Framework

If the test goal is **public API must return 409 IDEMPOTENCY_CONFLICT**, do not assert the implementation throws Hibernate's **ConstraintViolationException**. Spring/JPA/JDBC may translate exceptions differently. Assert exact exception classes only in a **database adapter test** where error classification itself is under test.

## 21. Snapshot/Golden Tests: Pin What Was Promised, Do Not Rubber-Stamp Noise

### 21.1. When Full-Response Snapshots Break Easily

A JSON snapshot containing:

~~~json
{
  "reservationId": "cba7a135-58b9-48e7-a3d0-405a5c19a10c",
  "sku": "SKU-42",
  "quantity": 2,
  "status": "RESERVED",
  "createdAt": "2026-12-12T02:00:01Z",
  "debugRequestCounter": 41
}
~~~

When **reservationId, createdAt, debugRequestCounter** vary every run, raw snapshots fail constantly without catching real bugs. A bad habit is blindly running **update snapshots** in CI and approving every diff.

### 21.2. Separate Dynamic Values from Contract Structure

Process:

1. Parse response JSON.
2. Assert **reservationId** parses as a UUID and matches the DB row.
3. Assert **createdAt** parses as an `Instant` and aligns with the persisted timestamp.
4. Assert **sku, quantity, status** accurately.
5. If snapshotting is still desired, snapshot **stable schema/contract fields** without random literals or debug fields.
6. Verify no sensitive internal fields leak.

A normalized snapshot might look like:

~~~json
{
  "reservationId": "<valid UUID checked separately>",
  "sku": "SKU-42",
  "quantity": 2,
  "status": "RESERVED",
  "createdAt": "<valid timestamp checked separately>"
}
~~~

Yet **never normalize away fields meant to catch regressions**: normalizing `quantity` to ANY prevents the test from catching wrong quantities. Maintain an explicit list of normalized fields with reasons.

### 21.3. When Full Snapshots Make Sense

- Approved email templates/layouts per contract.
- CSV export files with fixed columns, ordering, and escaping.
- Canonical JSON/bytes used for digital signatures/hashing.
- Version-controlled public OpenAPI schema diffs.
- UI accessibility trees or rendered artifacts when comparing against an approved policy baseline.

A snapshot has value when reviewers understand what a diff means, not just "update baseline to turn tests green".

### 21.4. Contract Tests Are Not Always Lenient

**Consumer-driven contracts** can mandate:

- Required fields and types.
- Valid enum values.
- Backward-compatible optional fields.
- Stable error codes/headers.
- Endpoint/version compatibility.

If the contract disallows `additionalProperties`, strict schemas are appropriate. Strictness must originate from the contract, **not from whichever property order `ObjectMapper` happens to emit**.

### 21.5. Separate Byte Snapshots from Semantic Equivalence

A PDF or image can be produced with different encoders/metadata while representing equivalent content, whereas digitally signed files need **byte-for-byte** equality. Choose the right equivalence notion:

- **Semantic JSON:** parse and compare values/required fields.
- **Visual image equality:** check content or diffs with reasoned tolerances, never accepting mismatches unconditionally.
- **Standardized CSV export:** byte-level or parsed columns/order per contract.
- **Cryptographically signed payloads:** canonical bytes must be exact.

There is no rule saying "fewer assertions = more stable". The rule is **assert at the right semantic layer**.

## 22. Evidence Matrix: Every Requirement Needs a Strong Observation

### 22.1. Turning Acceptance Criteria into Test Evidence

Before writing assertions, build a table:

| Business requirement | Appropriate observation | Avoid using as sole evidence |
|---|---|---|
| Reserve 2 units when stock suffices | HTTP 201, receipt qty=2, DB stock reduced by 2 | verify(repository).save() |
| Never oversell stock | Guarded transaction and sum of committed qty ≤ stock | available >= 0 after one request |
| No duplicate on replay | Same receipt; one row; stock decremented once | Internal method call counts |
| Out-of-stock rolls back | HTTP 409 + code; no row; stock unchanged | Exception class named StockException |
| Tenant A cannot read/write B | API authorization + tenant-scoped SQL rows, no cross-side-effects | Whole-DB row count |
| Quote 429 writes no reservation | Real outbound HTTP status, public error, DB unchanged | Mockito throwing synthetic 429 |
| Charge never doubled | Provider operations by idempotency key, amount | One call to PaymentDtoMapper |
| Outbox commits with business | Source DB receipt ↔ event intent with eventId | verify(kafkaTemplate).send() |
| Kafka projection correct | Unique event IDs and projection at checkpoint | Thread.sleep(500) then count |
| File upload correct | S3 GET bytes/hash + DB metadata | Mock PutObject success |
| Pagination stably sorted | Sort key + tie-breaker + no duplicates across pages | Arbitrary row order returned by SELECT |
| No private field leaks | Public schema/allowlist + negative security assertions | Raw JSON contains "RESERVED" |

A test may need **multiple complementary assertions**. One assertion does not have to map 1:1 to a requirement; value comes from independence and ability to catch relevant regressions.

### 22.2. Evidence Strength Scale

| Evidence level | Example | Limitation |
|---|---|---|
| **E0 — No assertion** | Call endpoint and exit test | Unknown pass/fail |
| **E1 — Status only** | HTTP 201 | Can return false success |
| **E2 — Status + response semantics** | 201, sku, qty, valid ID | Unclear if DB committed |
| **E3 — Response + authoritative state** | Receipt matches DB, stock right | Strong for sync DB workflows |
| **E4 — Cross-boundary/invariants** | DB + external effect/outbox/consumer + idempotency | Stronger, requires async control |
| **E5 — Fault/race/temporal evidence** | Lost response after commit, duplicate events, controlled interleavings | Covers special failure windows |

These levels are a **learning framework**, not an official certification standard. A read-only query may not need E4; a payment workflow may be unsafe at only E3. Choose the level matching the cost of failure.

### 22.3. Assertions Have Value When They Discriminate Bugs

Ask for each assertion: **If the code has bug X, does the test turn red?**

Examples:

- Code always returns **status=RESERVED** without writing a row → status assert misses it, DB readback catches it.
- Code writes row under another tenant → total count misses it, per-tenant requestId matching catches it.
- Code decrements stock twice → row count looks right, conservation catches it.
- Code returns 409 on DB outage → HTTP 4xx-only test PASSES, fault-injection classification test catches it.
- Consumer applies duplicate event twice → Kafka send count says nothing, projection/ledger unique-effect assertion catches it.

If an assertion stays green even when core behavior breaks, it is **too weak** even if uncoupled from implementation.

### 22.4. Reporting on Assertion Failure

A helpful failure message:

~~~text
Scenario: reserve-2-from-stock-5
tenant: tenant-it-<test-id>
requestId: <uuid>
expected: HTTP 201 + one reservation + stock available=3
observed: HTTP 201 + zero reservation rows + stock=5
evidence boundary: Spring MockMvc and PostgreSQLContainer
failure: receipt returned without committed business state
~~~

On failure, include fixture correlation IDs, HTTP status/code, and DB readback. Avoid printing entire framework stack traces when a clear invariant fails, while keeping **root causes** of unexpected exceptions in safe internal logs/JUnit reports.

### 22.5. Using `assertAll` to Surface Multiple Violations at Once

~~~java
org.junit.jupiter.api.Assertions.assertAll(
    "Reservation business evidence",
    () -> assertEquals(201,
        response.getResponse().getStatus()),
    () -> assertEquals(3, available()),
    () -> assertEquals(1, rowsFor(requestId))
);
~~~

**assertAll** collects multiple failures in a group instead of stopping at the first, aiding diagnostics. Apply it only when all checks read **stable post-commit state**, not a DB still being mutated by workers mid-group.

### 22.6. Avoid Assertions Validating Data the Test Itself Mocked

Wrong:

~~~java
ReservationReceipt fake =
    new ReservationReceipt(
        testId, sku, 2, "RESERVED", fixedInstant
    );
when(repository.find(any())).thenReturn(fake);
assertEquals(fake, service.fetch(...));
~~~

This unit test checks that `fetch` calls the mock as expected, not that DB/API works. Used inside an **integration suite**, the test manufactures its own "evidence" from mocks, creating false confidence.

## 23. Fixtures and Test Data Determine Assertion Trustworthiness

### 23.1. Tests Must Know Exact Starting State

~~~text
tenant = unique test tenant
sku = unique test SKU
stock available = 5
requestId = unique UUID
other reservations for tenant+sku = 0
background restock/cancel jobs = disabled or controlled
~~~

Only then is initial conservation of 5 valid. If sharing a database with an active restocking job, **`available + reserved = 5`** can fail even when reservation code works. Control all writers or expand the equation to include ledger movements.

### 23.2. Do Not Use Sleep to Create "Long Enough" States

Wrong:

~~~java
Thread.sleep(100);
assertEquals(3, projectionRowCount());
~~~

For async consumers:

- Wait for the projection to match the exact **set of IDs** via deadline-bounded polling.
- Use consumer checkpoints/offset progress when guaranteeing past-event coverage.
- Test **duplicate replay** in its own test.
- Do not treat absence before the checkpoint as proof of no side effect.

If a background writer can commit after the test finishes, fixture cleanup races with it. Await terminal state before cleaning up.

### 23.3. Do Not Wrap Every Integration Test in Default Rollback

**@Transactional** on JUnit methods automatically rolls back test writes. That helps repository slice tests, yet fails to prove API behavior **after commit** if everything stays in the test transaction. With `RANDOM_PORT` HTTP servers, worker threads, or Kafka consumers, the test-thread transaction never propagates there.

Appropriate strategy:

- Seed committed fixtures.
- Execute operations across real boundaries.
- Read back authoritative state after completion.
- Clean up test-owned rows/objects/events without `TRUNCATE`-ing the whole schema.

### 23.4. What Happens When Two Test Classes Run in Parallel?

If both use `tenant=TEST/SKU=SKU-1`, assertions see each other's rows. If one `@AfterEach` runs `TRUNCATE`, it wipes out the other test's fixtures. Use:

- Per-test-run UUID namespaces.
- SQL queries scoped by tenant/SKU/requestId.
- Dedicated keys/prefixes for Redis/Kafka/S3.
- Dynamic ports and containers with explicit lifecycles.
- Never reset shared `MockWebServer` scenarios while another test uses them.

### 23.5. MockWebServer/Testcontainers and Context Cache

Spring TestContext caches beans created while `PostgreSQLContainer`/`MockWebServer` were running; if the next class reuses a context after the server stopped, tests fail with connection refused. That is a **lifecycle mismatch**, not a business-logic bug. Align container lifecycle with context caching, use dynamic properties, and reset only test-owned state.

### 23.6. Use Test Data Builders Without Hiding Important Inputs

Explicit:

~~~java
ReserveRequest request =
    new ReserveRequest(sku, 2);
~~~

is clearer than a builder with hidden defaults where the test forgets quantity is 1. If using factories, name them after the behavior:

~~~java
ReserveRequest reserveTwoUnits(String sku) {
    return new ReserveRequest(sku, 2);
}
~~~

Tests must make assertion-determining facts easy to read without hunting through ten defaults in helper files.

### 23.7. Attach Reproducibility Metadata When Randomness Exists

For concurrency/property-based tests:

~~~text
randomSeed
iterationNumber
initialStock
requestIds / requestedQuantities (test-safe)
PostgreSQL image/version
isolation level
executor size
timeouts/deadlines
observed outcomes
~~~

If a run fails without recording inputs/scheduling clues, reruns may not reproduce it. Do not turn this metadata into hardcoded literal expectations across runs; it exists for diagnostics.

## 24. Mutation Thinking and Negative Controls: Assertions Must Not Be Too Weak

### 24.1. Practical Question: If We Intentionally Break Logic, Does the Test Turn Red?

To evaluate test quality, introduce controlled mutations in dev/QA:

| Hypothetical mutation or bug | Which test must catch it? | Why loose asserts miss it |
|---|---|---|
| Always return HTTP 201 without committing | Response ↔ DB row matching | Status-only stays GREEN |
| Deduct stock twice for one reservation | Conservation + persisted quantity | `Count(rows)=1` stays GREEN |
| Drop `available >= qty` guard | Stock CHECK + no-oversell concurrency | Normal single request passes |
| Change `tenant_id` in UPDATE | Tenant isolation + per-tenant readback | System-wide total stock unchanged |
| Drop `UNIQUE(tenant, requestId)` | Replay + concurrent same-key test | Single happy path passes |
| Skip rollback of reservation when out of stock | Negative DB row assertion | HTTP 409 still looks right |
| Return previous request's `reservationId` | Response–DB identity relation | `UUID-is-not-empty` passes |
| Change quantity from 2 to 1 in response | Exact quantity semantic assertion | `JSON-not-empty` passes |
| Remove await consumer checkpoint | Eventual projection assertion | May pass by luck on fast laptops |
| Apply duplicate Kafka event twice | Consumer inbox/projection dedup test | `Kafka-send-success` passes |
| Reflect SQL/JWT in error body | Public schema/redaction tests | HTTP 500-only passes |

You do not need to run a mutation tool on **every integration test**. Most mutation tools target unit tests and carry high container-startup cost. Yet **mutation thinking** effectively uncovers weak tests: name a concrete bug each assertion is expected to catch.

### 24.2. False Green from Checking Row Counts Only

~~~text
Initial stock = 5
One request qty=2

Bug:
  INSERT one reservation qty=2
  UPDATE stock available = 1 (should be 3)

Weak test:
  assertEquals(1, reservationCount) → PASS

Strong test:
  assertEquals(3, available) → FAIL
  assertEquals(5, available + reservedQty) → FAIL
~~~

A bug caught by multiple independent invariants provides stronger proof, especially when test helpers/mappers themselves could contain bugs.

### 24.3. False Green from Verifying Your Own Mock Return Values

~~~text
Test mocks repository.save() to return Reservation R.
Service calls save and returns R.
Test asserts service result == R.
~~~

If the real repository has broken SQL/transactions, this test knows nothing. Its proper name is **orchestration unit test**, not database correctness integration test. For this lesson, assert after querying a real database.

### 24.4. False Red from Pinning Details Replaced by Better Code

~~~text
Before refactor:
  1 repository.find()
  2 repository.save()
  output correct

After refactor:
  1 guarded SQL UPDATE
  1 INSERT
  output correct

Mockito verify find/save → FAIL
HTTP contract + committed state → PASS
~~~

When the **old implementation** caused a race condition, tests coupled to it block fixing the bug. That is a false red—tests report regression even though user-visible/committed behavior improved.

### 24.5. Separate "Catches Bugs" from "Runs Reliably"

A strong test can still flake due to:

- Races created with `Thread.sleep` instead of barriers/hooks.
- Asserting absolute timestamps across clocks.
- Relying on row order without `ORDER BY`.
- TestContext reusing a stopped container.
- Kafka consumer not reaching its checkpoint.
- Shared fixtures in parallel CI.

Fix **observation conditions and synchronization**; never strip out important business assertions just to make tests pass.

### 24.6. When Keeping Implementation-Specific Tests Makes Sense

Implementation-level tests are not always wrong. Examples:

- An adapter must call S3 **AbortMultipartUpload** to clean incomplete parts rather than DeleteObject.
- A database migration must create a **unique index** to guard cross-process idempotency.
- A cache implementation must set a TTL per security contract.
- A retry decorator must bound **max attempts** and backoff budget.

In those suites, the implementation mechanic itself is the **direct subject under test** and adds value. Just keep those assertions out of general HTTP business tests so valid refactors do not break hundreds of unrelated tests.

## 25. CI and Code Review: Keep Tests Stable Without Weakening Requirements

### 25.1. Choosing the Right Suite

| Suite | Real components | Primary assertions | Avoid |
|---|---|---|---|
| Unit/domain | JUnit + immutable inputs/doubles | Pure business rules | Claiming DB commit |
| @WebMvcTest | Spring MVC slice + mocked boundary | Routing/validation/headers/errors | Claiming full transaction tested |
| @DataJpaTest | ORM/repository + configured DB | Mapping/constraints/queries/flush | Claiming external HTTP/Kafka tested |
| Full DB integration | Spring TestContext + PostgreSQLContainer | HTTP + SQL commit/rollback + invariants | Verifying private method counts |
| Outbound HTTP integration | RestClient/WebClient + MockWebServer | Request semantics + response/status handling | Pinning query parameter order |
| Messaging integration | PostgreSQL + Kafka + consumer | Intent IDs + eventual projection + dedup | Asserting consumer done after sleep |
| Storage integration | DB + S3-compatible Testcontainers | Metadata + exact bytes/hash + cleanup | Mocking PutObject ACK only |
| Resilience/chaos | Fault proxy, circuit/bulkhead, real deps | Failure outcomes/deadlines/idempotency | Arbitrary timing expectations |
| Performance | Controlled load/metrics environment | Latency/throughput/capacity budgets | Mixing perf SLAs into unit tests |

### 25.2. Valid Changes Can Still Require Test Updates—In the Right Place

When physical schemas change, an **evidence reader** may need updated SQL. When public JSON fields change, API contract tests must update if the change is approved. Yet internal service/repository refactors should never force changes to acceptance criteria or business I/O tests everywhere.

Review process:

1. Identify **which contract changed** vs. implementation only.
2. If implementation-only, which business test broke? Is it false coupling?
3. If contract changed, are migration/versioning and consumer notices in place?
4. Verify positive, negative, idempotency, and tenant paths are covered.
5. Run integration tests against real dependencies within defined scope.
6. Inspect failure diagnostics rather than blindly updating snapshots/expected values.
7. Explicitly note boundaries left unbuilt/unverified.

### 25.3. Gradle and JUnit Tasks Must Actually Run Integration Tests

Example layout:

~~~text
src/test/java/
  ReservationDomainTest.java
  ReservationControllerWebSliceTest.java

src/integrationTest/java/
  ReservationEvidenceIT.java
  ShippingQuoteHttpContractIT.java
  ReservationMessagingEvidenceIT.java

src/main/resources/db/migration/
  V1__inventory_and_reservations.sql
~~~

If the build configures an **integrationTest** task:

~~~bash
./gradlew test integrationTest
~~~

Remember this task is **not present out of the box in every Gradle project**. Configure JVM Test Suites/source sets/tasks, or run integration tests through your project's test task. Never treat an **unexecuted suite** as PASS. Do not run Gradle under this lesson-authoring workflow; the command is purely an operational example for learners later.

### 25.4. Docker, Spring Context Caching, and Parallel CI

- Runners need a Testcontainers-compatible container runtime.
- Use dynamic mapped ports; never hardcode PostgreSQL 5432 on the host.
- Pin image versions verified to exist and be compatible.
- Never point at production databases/Kafka/S3 buckets.
- Balance container lifecycles with Spring TestContext caching.
- Isolate tenants/fixtures/namespaces per test.
- Never clean up objects/rows owned by another test.
- Limit forks/parallel methods when each test spawns multiple concurrent tasks.

These environmental issues cause false reds; never mask them by throwing in arbitrary **Thread.sleep** calls or disabling critical assertions.

### 25.5. Use Meaningful Failures Instead of Comparing Full Logs

An HTTP test failure should report:

~~~text
expected status=201, actual status=409
expected persisted reservation requestId K, found none
expected available stock=3, actual=5
~~~

No need to snapshot thousands of lines of startup logs, Hibernate init order, or random trace IDs. Keep stack traces of unexpected exceptions in a safe diagnostics channel.

### 25.6. Risk-Based Release Gates

For changes touching **reservation/stock/idempotency**, minimum release gates:

- Business happy path.
- Out-of-stock/invalid input rollback.
- Idempotent replay and conflict.
- Tenant authorization/isolation.
- Concurrent race/guarded stock update.
- Transactions/migrations on real PostgreSQL.
- Outbox/consumer/payment/storage if the feature touches those side effects.
- Contract versioning for API clients if responses/statuses changed.

Do not force a pure validation feature to spin up Kafka when unrelated; equally, never skip Kafka tests when changes impact publish deduplication.

## 26. Hands-On Exercises

### Exercise A — Choosing Assertions Before and After Refactoring

Initially the app uses:

~~~java
Stock stock = stockRepository.findBySku(sku);
stock.decrease(quantity);
stockRepository.save(stock);
reservationRepository.save(reservation);
~~~

After refactoring, it uses one guarded SQL UPDATE and INSERT transaction.

Do the following:

1. List Mockito assertions that break from the refactor without indicating a regression.
2. Write HTTP 201 + receipt assertions.
3. Write PostgreSQL readback for stock and reservation.
4. Assert replaying the same `requestId` does not decrement again.
5. Assert insufficient stock rolls back the row.
6. Name a bug that keeps HTTP 201 right while breaking DB state.

**Pass criteria:** Tests still catch oversells/duplicates without pinning repository method names.

### Exercise B — Dynamic UUIDs and Timestamps

An old test asserts:

~~~java
assertEquals(
    "00000000-0000-0000-0000-000000000001",
    receipt.getReservationId()
);
assertEquals(
    "2026-01-01T00:00:00Z",
    receipt.getCreatedAt()
);
~~~

Convert it to:

- Parse and validate UUID.
- Cross-check UUID against DB row for `requestId`.
- Parse timestamp per API schema.
- Compare against persisted time within contracted tolerance.
- If business rules require `expiry = createdAt + 30m`, use an injected `Clock` or fixed inputs to assert the relation.

Do not replace with a lone **notNull** assertion and call it done.

### Exercise C — JSON Different Key Order, Same Contract

Two responses:

~~~json
{"sku":"S","quantity":2,"status":"RESERVED"}
~~~

~~~json
{"status":"RESERVED","quantity":2,"sku":"S"}
~~~

If the public contract does not promise property ordering:

1. Write JsonPath/ObjectMapper assertions so both responses PASS.
2. Change `quantity` to string `"2"`; test must FAIL if schema requires number.
3. Change `status` to `NOT_RESERVED`; test must FAIL.
4. Add field `passwordHash`; security schema/allowlist test must catch it.

**Pass criteria:** Neither raw JSON string comparison nor merely checking the body contains `"RESERVED"`.

### Exercise D — Transaction Rollback and Fake 409

Given `stock=1`, `request quantity=3`:

~~~text
INSERT reservation first
UPDATE inventory_stock WHERE available >= 3 → 0 rows
throw business exception
~~~

Verify:

- HTTP 409 code `STOCK_NOT_AVAILABLE`.
- Database stock remains 1.
- No reservation row for `requestId`.
- No outbox event if the workflow uses an outbox.
- If `DataSource` connection times out, do not return a fake business 409.

Explain why **`verify(repository.save())`** does not prove the INSERT rolled back.

### Exercise E — Idempotency and Payment Side Effects

Client sends the same `paymentId` twice after the first hit a read timeout following provider commit.

Do the following:

1. Distinguish client `TIMEOUT` outcome from remote committed outcome.
2. Keep the same idempotency key on retry.
3. Verify the remote fake provider has **one unique charge**.
4. Verify amount, currency, and owner match.
5. Explain why HTTP POST attempt count may exceed one while double-charging must not occur.
6. Pick one meaningful interaction assertion and one internal DTO mapper assertion to drop.

**Pass criteria:** Never assume timeout means payment was not executed.

### Exercise F — Kafka: One Event Intent, Multiple Deliveries

Outbox publisher sends E, Kafka receives it, ACK is lost, publisher retries E, consumer may receive E twice.

Do the following:

- Assert source DB has one outbox intent linked to `reservationId`.
- Assert `eventId` E stays unchanged across retries.
- Verify consumer inbox dedup by `eventId`.
- Assert projection has only one business effect.
- Use progress/offset checkpoint before final assertion.
- Explain why asserting Kafka record count == 1 is overly strict under at-least-once semantics.

### Exercise G — Collection Ordering and Pagination

An API returns a list of reservations without a specified order. Old test asserts:

~~~java
assertEquals(List.of(idA, idB, idC), actualIds);
~~~

Do the following:

1. Switch to full-element set/multiset comparison.
2. Insert an extra ID for another tenant; test must FAIL.
3. Add a contract sort by `createdAt desc, reservationId desc`.
4. Write strict ordering tests under the new sort contract.
5. Design cursor pagination tests ensuring no skipped or duplicate IDs.

**Pass criteria:** No forced ordering without a contract; no ignoring duplicates if they are a bug.

### Exercise H — Concurrency with Eight Tasks Competing for Three Units

Given `stock=3`, eight distinct `requestId`s, `quantity=1`:

~~~gherkin
When all tasks pass start barrier
Then 3 tasks are committed
And 5 tasks are business rejected
And zero tasks are unexpected failures or timeouts
And available stock is 0
And persisted request IDs equal successful request IDs
~~~

Do the following:

- Use `CountDownLatch` and an `ExecutorService` with enough threads.
- Call `Future.get` and preserve exception causes.
- Enforce a global deadline.
- Shutdown/awaitTermination before DB readback.
- Do not assert task A or B specifically wins.
- Do not use `Thread.sleep` as proof tasks ran.

If the outcome is 3 successes, 5 `SQLException`s, and `stock=0`, the test must **FAIL**—never count `SQLException` as a stock rejection.

### Exercise I — Testing HTTP Dependencies Without Locking Query Order

Shipping Quote GET takes `sku` and `quantity`. During refactoring from `RestClient` to `WebClient`, query param order flips.

Do the following:

1. Start `MockWebServer` and return `shippingCents` JSON.
2. Verify method GET, path, `sku`, and `quantity` as parsed parameters.
3. Do not compare exact raw URI unless order is specified.
4. Test HTTP 429/503 errors with typed boundary semantics.
5. Verify SQL reservation is not written when Quote fails.
6. State when exact canonical URL bytes are a real contract (e.g., signatures).

### Exercise J — Snapshot Test Breaking Every Run

A receipt snapshot includes random `reservationId`, `createdAt`, `traceId`, `SKU`, `quantity`, and `status`.

Do the following:

- Select fields requiring exact equality.
- Select fields requiring type/format/relationship assertions.
- Select fields safe to normalize in snapshots.
- Explain why `quantity` and `status` must not be normalized to ANY.
- Add a test ensuring `internalObjectKey`/`passwordHash` never leak.
- Propose a review process when snapshot baselines change.

### Exercise K — Mutation Testing Your Own Test Suite

Deliberately introduce these faults:

~~~text
Mutation 1: skip stock UPDATE
Mutation 2: create two reservations for same requestId
Mutation 3: return another reservation's UUID
Mutation 4: skip rolling back INSERT on insufficient stock
Mutation 5: consumer applies duplicate event twice
Mutation 6: include credentials in error body
~~~

For each mutation, identify an assertion that must turn the test RED. If a mutation still PASSES, add an assertion checking **observable effects or invariants**, not extra method-call verifications.

### Exercise L — Reviewing a "Green Yet Meaningless" Test

~~~java
@Test
void weakTest() {
    when(repository.save(any()))
        .thenAnswer(inv -> inv.getArgument(0));
    service.reserve(...);
    verify(repository).save(any());
}
~~~

Answer:

- Is this a unit test or an integration test?
- What remains unproven regarding SQL commit, transaction isolation, unique constraints, and HTTP responses?
- Name at least three business bugs under which it still PASSES.
- Propose a JUnit + Spring TestContext + PostgreSQL Testcontainers version with response/DB cross-checks.
- Explain when keeping the Mockito test makes sense.

**Pass criteria:** Do not simply delete `verify` to stay green; replace with strong evidence at the right boundary.

## 27. Checklist: Business-Strong, Implementation-Light Assertions

### 27.1. Define the Contract Before Choosing Matchers

- [ ] Clearly documented what clients/consumers rely on: HTTP status, error codes, fields, resource identity, authorization, idempotency.
- [ ] Separated **business contract** from unpromised **method call counts, class names, SQL aliases, stack traces, and serialization order**.
- [ ] Every assertion maps to a specific regression it catches.
- [ ] Detailed assertions are not replaced with **notNull/2xx-only** checks that drop required evidence.
- [ ] Clearly identified whether each test is unit, web slice, DB integration, HTTP dependency, messaging, or e2e.
- [ ] Exact bytes/order asserted only when genuinely contracted (signatures/files/canonical encoding/sorting).
- [ ] Intentional contract changes update versions/schemas/tests properly rather than silently editing expected values.

### 27.2. HTTP/API Response Evidence

- [ ] Exact status asserted when client behavior depends on it.
- [ ] Stable machine-readable error code asserted instead of exact `detail`/stack trace when wording can evolve.
- [ ] JSON property order/whitespace left unpinned unless required by contract.
- [ ] Required fields verified for types and semantic values.
- [ ] UUIDs parsed and cross-checked against real resources, not hardcoded server literals.
- [ ] Timestamps parsed and cross-checked against persisted events/Clock per contract, not hardcoded wall times.
- [ ] Optional/null fields verified per semantics, not forced to always appear.
- [ ] Extra fields leaking secrets or internal metadata rejected against public schema.
- [ ] Critical headers (`Cache-Control`/`Location`/`Retry-After`) verified when contracted.
- [ ] Framework-generated `Server`/`Date` headers or reason phrases unpinned when irrelevant to clients.

### 27.3. PostgreSQL/Transaction Evidence

- [ ] Real `PostgreSQLContainer` and real migrations/schemas used when concluding about SQL transactions/concurrency.
- [ ] Seed fixtures committed before invoking service/HTTP workers.
- [ ] Test-managed transaction rollback not used to fake production durability.
- [ ] Post-commit state asserted: stock, rows, quantities, tenant, resource IDs.
- [ ] Receipt `reservationId` matches row for same tenant/`requestId`.
- [ ] Out-of-stock rollback leaves no orphaned rows.
- [ ] Idempotent replay executes one business operation and preserves original receipt.
- [ ] Database constraints/unique keys tested when they act as invariants.
- [ ] Conservation equations state assumptions and all operations affecting stock.
- [ ] Queries scope strictly to tenant/`testRunId`/SKU, never `COUNT(*)` across the whole schema.
- [ ] On internal schema changes, update the evidence reader without weakening assertions.
- [ ] Hibernate flush/SQL logs not treated as proof of transaction commit.

### 27.4. External HTTP, Kafka, and Object Storage

- [ ] HTTP dependency tests verify method, path, query values, and semantic body/headers without pinning uncontracted query order.
- [ ] 429/503/timeouts classified at HTTP/transport boundary, not lumped into business rejections.
- [ ] Exact outbound attempt counts not pinned when retries are allowed; budgets/max attempts checked in resilience suites.
- [ ] Double-charge prevention verified via unique charges at provider boundary, not just mapper calls.
- [ ] Outbox `eventId` and `reservationId` cross-checked with business commit.
- [ ] Consumer projections checked after checkpoint/polling deadline, not just sleeps.
- [ ] Kafka at-least-once duplicates not treated as violations if unique business effect holds.
- [ ] When Kafka ordering is asserted, partition/aggregate/sequence guarantees are specified.
- [ ] File uploads compare real object bytes/hashes and metadata when storage correctness is required.
- [ ] Unknown outcomes after network timeout distinguished from business failures, using idempotency/status lookups when needed.

### 27.5. Nondeterminism, Concurrency, and Fixtures

- [ ] Row/list ordering not asserted without DB `ORDER BY` or sort contract.
- [ ] Collection results verified completely, not just `contains` a single item.
- [ ] When duplicates are bugs, `Set` is not used to mask duplicate counts.
- [ ] Random seeds/iterations/inputs recorded for reproducibility.
- [ ] Injectable `Clock` or contract time-window assertions used instead of current wall time.
- [ ] Future results/errors/timeouts/cancellations collected and classified completely.
- [ ] Executors/barriers have deadlines, with workers stopped before final DB assertions/cleanup.
- [ ] `Future.cancel(true)` not treated as DB rollback.
- [ ] Concurrent tests assert per-task outcomes and final invariants without pinning which worker wins.
- [ ] Fixture namespaces and teardown isolated from parallel tests.
- [ ] Arbitrary `Thread.sleep` not used in place of synchronization/progress signals.

### 27.6. CI, Diagnostics, and Review

- [ ] Integration tests actually run via Gradle/Maven tasks; `NOT RUN` never reported as `PASS`.
- [ ] Container lifecycles aligned with Spring TestContext caching and dynamic endpoints.
- [ ] No production credentials, DBs, buckets, topics, or sensitive data in tests.
- [ ] Assertion failures preserve `requestId`/test-safe diagnostics and root causes without leaking JWT/PII.
- [ ] Snapshots never blindly updated on every failure; distinguish contract changes from dynamic noise.
- [ ] At least one negative/fault path catches a critical business/data regression.
- [ ] Concrete mutation identified for each assertion to catch.
- [ ] Performance/SQL-count assertions placed in nonfunctional suites when explicitly required, not forced on every business test.
- [ ] Reports distinguish real executed components from unverified boundaries.
- [ ] Implementation-only refactors do not break acceptance criteria, while broken behavior turns tests red.

**Key Takeaway:** A good assertion is neither the one with the most lines of code nor one so loose it always PASSES. It is **strong evidence at the exact contract boundary**. For a Spring Boot API integration test, verify **HTTP status and public data**, **committed/rolled-back PostgreSQL transactions**, **business invariants**, **`requestId`–`reservationId` relationships**, and **real HTTP/Kafka/storage side effects when in scope**. Avoid coupling tests to **helper call counts, unspecified JSON/SQL ordering, random UUIDs/timestamps, noisy snapshots, and unpromised scheduler timings**. When the implementation changes while behavior stays right, tests keep PASSING; when important behavior breaks, tests FAIL and pinpoint **which piece of evidence broke**. That is how to write stable, diagnostic, trustworthy integration test suites for CI.
