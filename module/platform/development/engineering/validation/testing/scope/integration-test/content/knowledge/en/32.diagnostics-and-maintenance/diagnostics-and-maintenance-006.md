# Updating Tests When API, Schema, or Business Behavior Changes

> **Chapter:** Diagnostics and Maintenance  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Learn integration test design to verify real interactions across API, service, database, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

A small API change can break a very long data path. For example, `customerId` is renamed to `customerReference`, the database adds a per-tenant unique constraint, and a new business rule requires customers to have only one open order for the same reference code. If you merely patch the DTO so the old test compiles, the suite may pass without proving the new contract. If you merely change the expected status from 200 to 202, the test may silently accept broken behavior. If migrations run only against an empty database, existing production data may fail to migrate.

**Test maintenance is part of a product change.** Whenever an API contract, schema, or business rule changes, identify which invariants remain, which are replaced, which consumers are affected, and what evidence must be updated. The goal is not keeping every old test alive at all costs; the goal is preserving still-valid evidence, intentionally updating obsolete oracles, and adding tests for newly introduced risks.

## Learning Objectives

After this lesson, you can:

1. Classify a change as API contract, persistence/schema, domain behavior, integration configuration, or test-only refactor.
2. Trace a change from entry point to DB, events, and external dependencies.
3. Build an impact map linking requirements, code, migrations, tests, and consumers.
4. Update request/response fixtures while preserving required backward/forward compatibility.
5. Design migrations using expand–migrate–contract and test against existing data.
6. Update assertions for new business invariants instead of relaxing assertions to turn CI green.
7. Distinguish a test failing due to a product regression from outdated fixtures, contracts, or setups.
8. Use JUnit 5, Spring TestContext, MockMvc, PostgreSQL Testcontainers, and contract fixtures at the right scope.
9. Test old consumer / new producer and old producer / new consumer during staggered rollouts.
10. Maintain builders, factories, SQL fixtures, test data, and snapshots without hiding bugs.
11. Handle flaky tests, shared state, parallel execution, and test migrations safely.
12. Establish a review/CI workflow so every API/schema/business rule change carries appropriate test evidence.

## 1. Tests Are Evidence of a Contract, Not a Mirror of the Implementation

A good integration test answers: **if a component changes, does the system still uphold the behavior promised to callers or business owners?**

Distinguish three things:

- **Implementation detail:** class names, internal methods, helper call order, variable names, package structure.
- **Observable contract:** HTTP method/path/status/schema, DB constraints and persisted state, message schemas, external requests, authorization results.
- **Business invariant:** domain truths, e.g., totals match line items, one idempotency key creates one logical operation, tenant A cannot modify tenant B's data.

If a refactor renames `OrderMapper` without altering outputs, tests should not need changes just for the class name. If the API changes `amount` from a JSON string to a number, consumers may break; contract fixtures and compatibility tests must be updated. If the business rule changes from "one open order" to "multiple open orders without duplicating idempotency keys," expected state must be updated and new scenarios must reflect that rule.

### Four Questions Before Modifying a Test

1. **What changed?** Contract, invariant, schema, or only implementation?
2. **Who depends on it?** API clients, database readers, message consumers, provider adapters, batch jobs?
3. **Which old evidence still holds?** Which assertions can remain unchanged?
4. **What new evidence is required?** Which test will fail if the implementation gets the change wrong?

Do not start by editing the red assertion. Start from the change description and acceptance criteria, and compare them against the failure.

## 2. Classifying Changes to Know Which Tests to Review

| Change Type | Example | Test Surface to Review |
|---|---|---|
| API request | Field rename, required/optional, type, validation | Controller, JSON binding, validation, client contracts |
| API response | Status code, pagination, error schema | HTTP integration, API consumer fixtures |
| API semantics | Idempotency, partial update, authorization | Service + HTTP + DB state |
| DB schema | Column type/scale, nullability, index, FK, unique | Migration, repository, transaction tests |
| Domain behavior | Pricing, eligibility, state transition | Unit + integration tests around the rule |
| Event schema | Field/version/header/partition key | Producer serializer, consumer compatibility, broker |
| External provider | URL, auth, timeout, amount unit | HTTP client, request/response contract, retries |
| Time policy | Expiry, business date, retention | Clock fixtures, SQL boundaries, scheduler |
| Security | Claims, tenant mapping, roles/permissions | Authentication + authorization + DB ownership |
| Test infrastructure | Container image, JDK, framework version | Test lifecycle, startup/readiness, CI reliability |
| Test-support refactor | Builders, fixture factories, cleanup helpers | All callers of helpers and isolation |

A single PR can span multiple change types. For instance, "add currency" simultaneously affects API validation, amount calculation, DB precision, event payloads, and provider adapters. Break it into owned boundaries rather than labeling everything generically "update integration tests."

## 3. Impact Map: Tracing from Requirement to Evidence

Before editing test files, construct a table:

| Requirement/Change ID | Contract/Invariant | Components | Existing Tests | Tests to Update/Add |
|---|---|---|---|---|
| API-014 | `customerReference` is the public field | Controller/DTO | `OrderApiIT` | Request fixture + validation |
| DB-022 | Unique per `(tenant_id, customer_reference)` | Migration/repository | `OrderRepositoryIT` | Legacy data migration + concurrent insert |
| BIZ-031 | Allow multiple open orders, but keys cannot repeat | Domain/service | `OrderServiceTest` | State transition + duplicate key |
| EVT-009 | Event v2 adds `customerReference` | Outbox/consumer | `OrderEventIT` | Producer JSON + old consumer fixture |
| AUTH-006 | Tenant derived from principal | Security/repository | `OrderSecurityIT` | Cross-tenant regression |

### A Change Can Have Indirect Ripple Effects

Renaming a schema column affects more than just the entity:

```mermaid
flowchart TD
    A["Requirement: rename customer_id"] --> B["HTTP request/response DTO"]
    A --> C["Domain model"]
    A --> D["JPA/JDBC mapping"]
    A --> E["DB migration + indexes"]
    A --> F["Outbox/event schema"]
    E --> G["Legacy data/backfill"]
    F --> H["Consumers and replay fixtures"]
    B --> I["API contract tests"]
    D --> J["PostgreSQL integration tests"]
    G --> J
    H --> K["Compatibility tests"]
```

This diagram is an impact map—it does not mean every field change requires changing every node. Record "not affected" with justification when a boundary is verified untouched; never overlook consumers merely because the compiler cannot see them.

## 4. Evaluating Old Tests: Keep, Update, Replace, or Remove

Every test affected by a change should receive one of four decisions:

| Decision | When | Example |
|---|---|---|
| **Keep** | Invariant unchanged, test still observes the right contract | Tenant A cannot read order B |
| **Update** | Contract/input/expected changed while test goal stays valid | Request fixture renames field |
| **Replace** | Old test is coupled to implementation or no longer proves invariant | Mock call-order test replaced by DB state assertion |
| **Remove** | Requirement retired with no remaining consumer/compatibility obligation | Test for endpoint sunset after migration completes |

**Never delete a test merely because it is hard to fix.** Before removing it, check whether it guards backward compatibility, data migration, rollback, or a past incident regression. If a test becomes redundant, document which other test provides equivalent evidence.

### When Is a Test "Obsolete"?

- The test expects an old response field after an approved version/breaking API change.
- The test asserts an internal call sequence that is no longer required.
- The test relies on a fake schema that diverged from real migrations.
- The test fixture represents a state no longer valid in the domain.
- The test verifies a replaced policy after its compatibility window has closed.

A test is not obsolete merely because a new implementation makes it fail. If the invariant still holds, a failure signals a bug in the code or test setup—not an automatic license to change expectations.

## 5. Step-by-Step Workflow for Updating Tests per Change

A repeatable workflow:

1. **Read the change contract:** ticket, spec, ADR, migration, or provider release notes.
2. **Define before/after invariants:** write concrete input → expected output/state examples.
3. **Build the impact map:** list callers, DB readers/writers, event consumers, and external dependencies.
4. **Run the baseline:** run relevant tests before editing, recording current failures and reports.
5. **Update fixtures/contracts:** change formats/schemas intentionally; keep old fixtures where compatibility applies.
6. **Update unit tests:** verify pure logic, edge cases, and business decisions.
7. **Update integration tests:** verify real boundaries, migrations, transactions, and persisted state.
8. **Add compatibility/regression tests:** old/new versions, old/new data, retries, or rollbacks.
9. **Run tests in expanding scopes:** focused class → module suite → required CI pipeline.
10. **Review the test diff:** verify no assertions were deleted/weakened and fixtures are authoritative.
11. **Record residual risk:** dependencies/consumers not verifiable within the PR.

### You Do Not Always Need the Full Suite After Every Tiny Edit

After changing a fixture helper, run all callers of that helper and the related suite. After changing a migration/DB type, run migration + repository/transaction tests against the real DB engine. When changing a public API contract, run provider/consumer contract tests and needed smoke tests. Select tests by impact map, while still satisfying repository CI policy before merging.

## 6. Changing API Requests: Field Renames Can Be Breaking Changes

Suppose API v1 accepts:

```json
{
  "customerId": "CUS-100",
  "items": [
    {"sku": "SKU-A", "quantity": 2}
  ]
}
```

API v2 wants a clearer name:

```json
{
  "customerReference": "CUS-100",
  "items": [
    {"sku": "SKU-A", "quantity": 2}
  ]
}
```

If you change the DTO directly without a compatibility layer, v1 clients sending `customerId` get 400, or Jackson ignores unknown fields so `customerReference` becomes null and fails elsewhere. Decide:

- Is a new API version required?
- During migration, should both field names be accepted?
- If both fields are present with different values, reject or prefer one?
- When is support for the old name retired?
- Do responses/events use the same name or a separate contract?

### Controlled Compatibility DTO

A temporary approach is accepting both fields and canonicalizing to one domain value. The example below illustrates a **conflict-rejection policy**; aliases should not linger indefinitely:

```java
public record CreateOrderV1CompatibleRequest(
    String customerId,
    String customerReference,
    List<LineRequest> items
) {
    public String canonicalCustomerReference() {
        if (customerId != null
                && customerReference != null
                && !customerId.equals(customerReference)) {
            throw new IllegalArgumentException(
                "Conflicting customer identifiers");
        }
        String value = customerReference != null
            ? customerReference
            : customerId;
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "customerReference is required");
        }
        return value;
    }
}
```

In production code, avoid naming a long-lived v2 API DTO "V1Compatible"; use appropriate DTO/version adapter naming and add metrics/logs to track whether any clients still send the old alias. Avoid logging PII values unnecessarily.

### Tests to Update

| Scenario | Expected |
|---|---|
| Only `customerReference` | Accept |
| Only `customerId` during compatibility window | Accept and canonicalize |
| Both with same value | Accept per policy |
| Both with different values | 400/validation error |
| Both absent/null/blank | Reject |
| Old alias after sunset | Reject per API version policy |

Do not merely rewrite one JSON fixture to the new field; keep old fixtures for compatibility tests until the obligation ends.

## 7. API Responses: Status, Field Presence, and Semantics

Response changes can break existing callers even when the server compiles and controller tests pass.

| Change | Compatibility Question |
|---|---|
| 200 → 202 | Do callers understand async/polling semantics? |
| Required field → optional | Will old consumers dereference null? |
| Number → string | Do client deserializers accept the new type? |
| Rename/remove field | Is there a versioning/deprecation window? |
| Error body schema change | Can SDKs/clients still parse error codes? |
| Pagination cursor change | Will consumers duplicate or miss records? |

### Response Contract Fixture

Maintain sample responses as versioned fixtures:

```json
{
  "apiVersion": "2",
  "orderId": "00000000-0000-0000-0000-000000000123",
  "customerReference": "CUS-100",
  "status": "PENDING_PAYMENT",
  "total": {
    "amount": "309999.50",
    "currency": "USD"
  }
}
```

Contract tests should verify field names/types, nullability, status semantics, and published invariants. If `total.amount` is a decimal string, consumers must parse it as decimal rather than converting to binary float. Fixtures must not be copied verbatim from a test run's own output and pasted back as expected; expected values must be reviewed contracts.

### Controller Integration Test

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderApiContractIT {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    @Test
    void v2RequestUsesCanonicalCustomerReference()
            throws Exception {
        String body = """
            {
              "customerReference": "CUS-100",
              "items": [
                {"sku":"SKU-A","quantity":2}
              ]
            }
            """;

        var result = mvc.perform(post("/api/v2/orders")
                .with(user("tenant-a"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andReturn();

        JsonNode response = mapper.readTree(
            result.getResponse().getContentAsString());
        assertThat(response.path("orderId").asText())
            .isNotBlank();
    }
}
```

This is a skeleton: it needs Spring Security Test/MockMvc/AssertJ imports, appropriate test auth, and the real endpoint. It verifies a Spring MVC entry point; if you must prove TCP/proxy/gateway behavior, add an HTTP test with `RANDOM_PORT` or gateway-layer tests. Never let test requests write shared data without cleanup.

## 8. API Versioning: Maintaining Time-Bounded Compatibility

An API change can be rolled out in two ways:

- **In-place compatible change:** add optional fields, retain old fields, extend enums under an agreed policy.
- **Breaking/versioned change:** change types, rename/remove fields, or alter semantics or status codes under a new version.

There is no rule that "adding a field is always backward-compatible." Some consumers use strict JSON schemas, positional constructors, generated SDKs, or reject unknown fields. Check actual consumers.

### Consumer Compatibility Matrix

| Producer | Consumer | Question to Test |
|---|---|---|
| v1 | v1 | Does the old baseline still work? |
| v2 | v1 | Can old consumers read new payloads? |
| v1 | v2 | Can new consumers read old payloads during rollout? |
| v2 | v2 | Is the current flow correct? |
| v2 | v1 after sunset | Are expired compatibility obligations blocked cleanly? |

### Versioned Fixtures

Store fixtures with explicit version/contract names, for example:

```text
src/test/resources/contracts/order-created/
  producer-v1/
    order-created-minimal.json
    order-created-with-nullable-fields.json
  producer-v2/
    order-created-minimal.json
    order-created-with-reference.json
```

Do not overwrite v1 fixtures with v2 payloads and erase history. Old fixtures prove new consumers can still read data published before rollout; retain them per contract policy and remove them only once the old version is verified sunsetted.

### Unknown Fields and New Enums

If consumers are designed to ignore unknown JSON fields, test v2 payloads against v1 consumer logic and assert v1 business fields remain accurate. When new enum values can appear, enforce an explicit policy:

- Reject the message and route to a dead-letter queue for investigation.
- Map to a safe unknown state with defined semantics.
- Represent extensible values as strings instead of closed Java enums.

Never silently default an unrecognized status to `PENDING` or `PAID`; that dangerous fallback can corrupt the state machine.

## 9. Database Schema Changes: Migrations Must Run on Existing Data

A migration test that boots an empty database and runs all migrations from scratch proves only "the fresh schema can be created." It does **not** prove a database full of old-version rows migrates safely.

### Example: Renaming `customer_id` to `customer_reference`

Old schema:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id TEXT NOT NULL
);
```

Target schema:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_reference TEXT NOT NULL
);
```

Do not simply write:

```sql
ALTER TABLE orders RENAME COLUMN customer_id
    TO customer_reference;
```

and declare it safe if the app rolls out via rolling deployment where v1 instances still read/write `customer_id`. An immediate rename breaks running old instances. Confirm deployment strategy and compatibility windows first.

### Expand–Migrate–Contract

1. **Expand:** add the new nullable/compatible column plus needed indexes/constraints; transitional code can read/write both columns under clear rules.
2. **Migrate:** backfill legacy data, verify mismatches/nulls/duplicates, switch readers to the new column.
3. **Contract:** drop the old column only after old writers/readers are verified gone.

### Sample Migration with Backfill

```sql
ALTER TABLE orders
    ADD COLUMN customer_reference TEXT;

UPDATE orders
   SET customer_reference = customer_id
 WHERE customer_reference IS NULL;

-- After backfill and validation complete in the appropriate phase:
ALTER TABLE orders
    ALTER COLUMN customer_reference SET NOT NULL;
```

This example fits a database during downtime or when no old app writes concurrently during backfill. For large tables, production migrations may need batched backfills, dual-writes, triggers, or separate jobs to avoid long locks. Tests must run the real production migration scripts—never copy similar SQL into tests just to build the target schema.

### Testing Migrations on Legacy Data

A Testcontainers workflow:

1. Start the target PostgreSQL major/minor version.
2. Create schema and seed data at the old migration version (or restore a versioned fixture snapshot).
3. Run the new migrations via Flyway/Liquibase exactly as the application runs them.
4. Query old rows and verify backfill accuracy.
5. Verify nulls, duplicates, foreign keys, indexes, and constraints.
6. Start the new repository/application version and perform reads/writes.
7. For rolling deployments, run compatibility tests with app v1 + expanded schema and app v2 + expanded schema in the same phase.

**Never mock Flyway/Liquibase** in tests meant to prove migrations. Mocking proves only that the app invoked an interface, not that the DDL executes cleanly on PostgreSQL.

### Test Data Needed Before Migration

| Legacy Row | Purpose | Expected After Migration |
|---|---|---|
| Normal `customer_id` | Basic backfill | New column equals old value |
| Unicode/accented reference | Encoding | Canonical string preserved |
| Duplicate values within same tenant | New unique constraint | Approved deduplication policy applied beforehand |
| Null/blank if old schema allowed | Data cleanup | Planned backfill, repair, or rejection |
| Row with related FKs | Referential integrity | Relationships unchanged |
| Very long / max-length row | Column size | No silent truncation |

### Migration Tests Must Cover Failure Paths Too

If a new unique index cannot be created due to legacy duplicates, the migration should fail clearly or run an approved deduplication step. Never swallow exceptions in migrations and let the app boot against a half-migrated schema. Seed duplicates, run the migration, assert the expected error/diagnostic, and verify transaction/DDL behavior per database engine.

## 10. Updating Repository Tests When Column Types Change

Suppose `total_amount` changes from `DOUBLE PRECISION` to `NUMERIC(18,2)`. Tests to review:

- Entity/JDBC mapping from `Double` to `BigDecimal`.
- SQL projections/casts and return types of aggregates (`SUM`).
- Precision/scale on insert, update, and read-back.
- Sorting, filtering, and range queries on the new column.
- Migration of legacy values (rounding policy, overflow).
- Event/provider adapters expecting canonical decimals.

### Integration Test with PostgreSQL

```java
@SpringBootTest
@Testcontainers
class OrderAmountRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired JdbcTemplate jdbc;
    @Autowired OrderRepository repository;

    @Test
    void amountRoundTripsUsingNumericPrecision() {
        UUID id = UUID.randomUUID();
        BigDecimal expected = new BigDecimal("1234567890123.45");

        jdbc.update("""
            INSERT INTO orders
              (id, tenant_id, customer_reference, total_amount)
            VALUES (?, ?, ?, ?)
            """, id, "tenant-it", "AMOUNT-" + id, expected);

        BigDecimal actual = jdbc.queryForObject("""
            SELECT total_amount FROM orders WHERE id = ?
            """, BigDecimal.class, id);

        assertThat(actual.compareTo(expected)).isZero();
    }
}
```

This skeleton assumes migrations/schema and `OrderRepository` are configured; imports, container properties, and transaction fixtures must be added per project. Values like `1234567890123.45` must fit within the declared column precision; verify total digit counts against `NUMERIC(18,2)`. When scale is part of the contract, assert `actual.scale()` explicitly; when only numeric value is invariant, use `compareTo` so tests do not depend unnecessarily on representation.

### Do Not Just Swap Java Types

If an old test used `Double` expected values, changing the type to `BigDecimal` while still constructing expected values via `new BigDecimal(doubleValue)` introduces binary floating-point inaccuracy into the test. Use decimal strings or integer minor units per contract, e.g., `new BigDecimal("123.45")`.

## 11. Unique Constraints and Concurrency Changes

Changing a schema from globally unique `customer_reference` to unique `(tenant_id, customer_reference)` changes data validity:

- Two tenants can use the same reference.
- One tenant cannot create duplicate references.
- Races between two concurrent inserts must still be handled by the DB constraint or concurrency strategy, not merely an in-service pre-check.

### Testing Two Tenants and Same-Tenant Duplicates

```java
@Test
void referenceIsUniqueWithinTenantOnly() {
    repository.save(order("tenant-a", "REF-100"));
    repository.save(order("tenant-b", "REF-100"));

    assertThat(repository.findByTenantAndReference(
        "tenant-a", "REF-100")).isPresent();
    assertThat(repository.findByTenantAndReference(
        "tenant-b", "REF-100")).isPresent();

    assertThatThrownBy(() ->
        repository.saveAndFlush(order("tenant-a", "REF-100")))
        .isInstanceOf(DataIntegrityViolationException.class);
}
```

This is a JPA skeleton; `saveAndFlush` and exception wrapping depend on the repository/provider. With plain JDBC, assert SQLState/constraint name at the adapter boundary. Query the DB after exceptions to verify the transaction/test fixture rolled back or reset cleanly.

### Race Tests Must Actually Be Concurrent

Two threads both call `existsByTenantAndReference()` before inserting nearly simultaneously. A sequential test proves only the unique constraint, not race handling. Use a barrier/latch so both reach the insert phase across two separate transactions/connections with a finite deadline; expect one logical success and one conflict per contract. Never assert which thread "always wins."

## 12. Business Behavior Changes: Update the Invariant, Not the Answer to Fit the Test

Suppose previously the system allowed only one `OPEN` order per customer. A new business rule allows multiple `OPEN` orders, while requiring one idempotency key to create at most one order.

Old test:

```java
@Test
void secondOpenOrderIsRejected() {
    service.create(orderRequest("CUS-1", "KEY-1"));

    assertThatThrownBy(() ->
        service.create(orderRequest("CUS-1", "KEY-2")))
        .isInstanceOf(ActiveOrderExistsException.class);
}
```

Once the new rule is approved, replace it with:

```java
@Test
void differentIdempotencyKeysCanCreateTwoOpenOrders() {
    service.create(orderRequest("CUS-1", "KEY-1"));
    service.create(orderRequest("CUS-1", "KEY-2"));

    assertThat(repository.countOpenOrders("CUS-1"))
        .isEqualTo(2);
}
```

And add a test protecting the remaining invariant:

```java
@Test
void sameIdempotencyKeyDoesNotCreateAnotherOrder() {
    var first = service.create(orderRequest("CUS-1", "KEY-1"));
    var second = service.create(orderRequest("CUS-1", "KEY-1"));

    assertThat(second.id()).isEqualTo(first.id());
    assertThat(repository.countByIdempotencyKey("KEY-1"))
        .isEqualTo(1);
}
```

This code is directional: real idempotency must scope keys by tenant, operation, and request fingerprint, persist results, and handle concurrency. Do not assume global keys if the contract requires per-tenant uniqueness. Do not simply flip the old test's expected exception to no-exception; add the replacement invariant so duplicates remain blocked.

### Policy Transition Table

| Condition | Old Rule | New Rule | New Test |
|---|---|---|---|
| Customer has one OPEN order | Reject | Allow | Two keys create two rows |
| Same idempotency key | Unspecified | Same logical request | Return same logical result |
| Same key, different payload | Unspecified | Conflict | 409/no extra row |
| Different tenants, same key | Unspecified | Scoped per tenant | Tenant isolation |
| Concurrent same key | Possible duplicate | One logical operation | DB unique/atomic claim |

A business rule change requires updating **domain tests, integration tests, and database constraints** in sync. If code allows two open orders while a DB partial unique index still permits only one, service tests pass while PostgreSQL integration fails—providing valuable mismatch evidence.

## 13. Updating Event Schemas and Consumer Tests

A producer changes an event:

```json
{
  "eventId": "evt-100",
  "schemaVersion": 1,
  "orderId": "ord-100",
  "customerId": "CUS-100",
  "amount": "309999.50"
}
```

New version:

```json
{
  "eventId": "evt-100",
  "schemaVersion": 2,
  "orderId": "ord-100",
  "customerReference": "CUS-100",
  "total": {
    "amount": "309999.50",
    "currency": "USD"
  }
}
```

This is not just a field rename: `amount` now lives inside `total` alongside `currency`. Consumers may need updated mapping, validation, database projections, and invoice calculations.

### Producer Tests

- Verify event type, schema version, key/partition key, and headers.
- Verify canonical amount/currency come from committed business state.
- Verify events publish only after commit per outbox flow.
- Keep v1 fixtures to prove compatibility where required.

### Consumer Tests

- Parse v1 and v2 events per compatibility policy.
- Reject/DLQ/park unknown schema versions per policy without defaulting silently.
- Define clear semantics for missing/null fields.
- Duplicate `eventId` must create no duplicate business effects.
- Replaying old events must not overwrite original business timestamps.

### Contract Fixtures Should Not Use Production DTOs as Expected Values

If producer and consumer import the same shared DTO and test serialization/deserialization round-trips, both can change together and pass even though the external wire contract broke. Maintain reviewed, independently versioned **serialized JSON fixtures** and run the real serializer/parser over those bytes/JSON. Shared schema artifacts help, yet do not replace testing real payload bytes.

## 14. Updating Testcontainers and Spring TestContext When Schema Changes

When a new migration is added, integration tests typically need one of two strategies:

1. **Fresh schema:** start a PostgreSQL Testcontainer and run all migrations from scratch to verify the final state.
2. **Upgrade path:** initialize a database at an older migration version, seed legacy data, and then migrate to the new version.

A fresh schema does not replace upgrade-path tests whenever a migration performs backfills, renames, unique constraints, or data transformations.

### Testing an Upgrade Path with Flyway

Skeleton using the Flyway Java API:

```java
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;

class CustomerReferenceMigrationIT {
    @Test
    void backfillsExistingCustomerReferences() {
        try (PostgreSQLContainer<?> postgres =
                new PostgreSQLContainer<>("postgres:16-alpine")) {
            postgres.start();

            Flyway oldVersion = Flyway.configure()
                .dataSource(postgres.getJdbcUrl(),
                    postgres.getUsername(), postgres.getPassword())
                .locations("classpath:db/migration/legacy-fixture")
                .load();
            oldVersion.migrate();

            // Seed a row using the legacy schema/column.
            try (var connection = java.sql.DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(), postgres.getPassword());
                 var statement = connection.prepareStatement("""
                    INSERT INTO orders(id, customer_id)
                    VALUES (?, ?)
                    """)) {
                statement.setObject(1, UUID.randomUUID());
                statement.setString(2, "CUS-LEGACY-01");
                statement.executeUpdate();
            } catch (java.sql.SQLException ex) {
                throw new IllegalStateException(ex);
            }

            Flyway newVersion = Flyway.configure()
                .dataSource(postgres.getJdbcUrl(),
                    postgres.getUsername(), postgres.getPassword())
                .locations("classpath:db/migration/upgrade-fixture")
                .load();
            newVersion.migrate();

            // Query customer_reference and assert the legacy value survived.
        }
    }
}
```

**This illustrates splitting migration locations**, not every project's default Flyway config. Never point two Flyway instances at the same schema history table carelessly; configure version/history and migration artifacts to match the real production upgrade path. Another practical option is creating a DB from an older Git tag/release or checksummed snapshot fixture and running the new migrations on top. Always execute the **exact deployed migration files**.

### Configuring DataSource in Spring TestContext

When using a Spring Boot context, inject the container JDBC URL via `@DynamicPropertySource` (or `@ServiceConnection` when supported by your Spring Boot/Testcontainers version). Ensure:

- The container outlives every context holding its DataSource.
- Migrations execute under the right profile/schema.
- Tests never connect to a developer's local database if the container has not started.
- Parallel classes do not share the same schema if cleanup can collide.
- Container image tags/versions are pinned per policy to prevent unexpected behavior shifts.

### After Changing Schema, Update SQL Fixtures Thoroughly

Do not simply find-and-replace column names across SQL strings. Audit:

- Insert fixtures and newly required columns.
- Query projections, joins, sorts, group-bys, and aggregates.
- FK/unique/index assumptions.
- Default values and triggers.
- Test cleanup queries and builders.
- Legacy fixtures preserved for upgrade-path tests.

## 15. Fixtures, Builders, and Factories: Update Once Without Hiding Semantics

Large test suites often construct orders in many ways: JSON fixtures, Java builders, SQL seeds, object mothers, and factories. When the schema or domain changes, helpers can retain stale defaults and create objects that **compile yet violate domain validity**.

### Distinguishing Three Kinds of Test Data Helpers

| Helper | Purpose | When Changing |
|---|---|---|
| **Builder** | Customize objects per test | Defaults cover only minimal valid fields |
| **Mother/factory** | Create well-known business states | Factory names state exact semantics clearly |
| **Fixture file** | Preserve a concrete serialized contract/version | Versioned; never bulk-edit blindly |

### Illustrative Builder

```java
public final class OrderTestData {
    private String tenantId = "tenant-it";
    private String customerReference =
        "REF-" + UUID.randomUUID();
    private String currency = "USD";
    private BigDecimal total = new BigDecimal("10.00");
    private OrderStatus status = OrderStatus.PENDING_PAYMENT;

    public OrderTestData tenant(String value) {
        this.tenantId = value;
        return this;
    }

    public OrderTestData reference(String value) {
        this.customerReference = value;
        return this;
    }

    public OrderTestData total(String value) {
        this.total = new BigDecimal(value);
        return this;
    }

    public Order build() {
        return new Order(
            UUID.randomUUID(), tenantId, customerReference,
            currency, total, status);
    }
}
```

This example assumes `Order` has a matching constructor; adapt to your aggregate. Builders should not bypass validation or call production business methods to compute expected values. If a builder's default status changes from `DRAFT` to `PENDING_PAYMENT`, audit every test relying on that default and decide whether each test should specify its status explicitly.

### Do Not Let Fixture Factories Undermine Test Meaning

A test claiming "expired order" whose factory defaults to `Clock.systemUTC()` and computes expiry relative to real now can turn flaky. Pass explicit timestamps/Clocks or use fixed test instants. A `validOrder()` factory must specify valid under which rules; never hide critical defaults behind generic names.

### Contract Fixtures Are Not Builders

A v1 JSON fixture should keep `customerId` to test old consumers. Never run a script replacing every occurrence with `customerReference`; domain builders can use the canonical new field. The two data sources serve different purposes and have different lifecycles.

## 16. Assertion Maintenance: Change in the Right Place Without Weakening

When a test fails after a feature change, inspect the assertion and determine what it protects:

- Exact contract (status, field, schema version).
- Business invariant (counts, totals, state transitions).
- Persistence guarantee (constraints, transactions, ordering).
- Security guarantee (tenant/resource ownership).
- Implementation detail (call counts, ordering, private helpers).

### Example of Dangerous Relaxation

Old test:

```java
assertThat(response.statusCode()).isEqualTo(201);
assertThat(response.body().total()).isEqualByComparingTo("100.00");
```

Changed to:

```java
assertThat(response.statusCode()).isBetween(200, 299);
assertThat(response.body().total()).isNotNull();
```

just to make the suite pass destroys the contract. If the API genuinely changed status or amount semantics, write exact assertions for the new contract and verify DB/event/provider consistency. If only the implementation changed, keep the original expected behavior.

### Assertions Should Check Meaning

- For `BigDecimal`, use `compareTo` when numeric value is the invariant; check `scale` separately when scale is contracted.
- For timestamps, compare `Instant` values or stored DB precision rather than formatted strings unless formatting is the contract.
- For unordered result sets, compare by key/set when ordering is unguaranteed.
- For ordered streams/pagination, keep ordering assertions because ordering is contracted.
- For errors, assert stable error codes/categories rather than full stack traces or internal technical messages unless messages are public.
- For security, assert both status **and** that no DB/outbox state changed.

### Test Snapshots

Snapshots help with large payloads, provided diffs are reviewed carefully. Never bulk-update snapshots to "accept current output." Before accepting:

1. Cross-check against spec/ADR.
2. Inspect every changed field and why it changed.
3. Keep backward fixtures if compatibility requires them.
4. Assert critical invariants explicitly, since large snapshots easily obscure subtle changes.

## 17. Updating Mocks and Stubs When Contracts Change

Mocks go stale when method signatures still compile after an adapter refactor yet stubs return old responses.

### Classifying Test Doubles

| Test Double | Update When | What It Does Not Prove |
|---|---|---|
| Mockito mock | Service port/API changes | Network/serialization/provider |
| HTTP stub (WireMock/MockWebServer) | External JSON/status/headers change | Live provider behavior |
| Fake repository | Domain port changes | SQL/constraints/transactions |
| In-memory broker | Event model changes | Kafka partitions/acks/rebalances |
| PostgreSQL Testcontainer | DB schema/migrations change | Production DB data/traffic if unrepresentative |

### Never Mock a Dependency in a Test Whose Purpose Is to Verify That Dependency

If a test is named `OrderRepositoryPostgresIT` yet `@MockBean OrderRepository` replaces the real repository, the test no longer proves persistence. If the goal is service orchestration, mocking may be fine; rename the test and do not count it as database integration evidence.

### HTTP Stubs Should Verify Raw Requests

When a provider switches outbound `amount` from string to integer minor units, stub tests must assert exact method, path, headers, and raw bytes/JSON body. A stub returning 200 without inspecting requests will miss an adapter still sending the old format.

## 18. Diagnosing Red Tests After a Change

A failing test does not automatically mean production code is broken. Classify the cause before editing:

| Category | Symptoms | How to Verify |
|---|---|---|
| Product regression | Invariant/contract no longer holds | Reproduce with minimal input, inspect DB/HTTP/event state |
| Stale test expectation | Requirement changed intentionally | Cross-check ticket/spec/ADR and owner approval |
| Stale fixture | Missing new required field/default/schema | Validate fixture against new contract, audit helpers |
| Migration/schema mismatch | Column/index/constraint differs from code | Run real migrations on target DB engine |
| Environment failure | Docker/network/port/credentials | Check health/readiness; do not edit assertions |
| Order/concurrency flake | Fails only in parallel/retries | Rerun isolated, inspect shared resources/races |
| Async timing | Unbounded poll/sleep or not awaiting terminal state | Use event IDs, Awaitility, and deadlines |
| Stale test double | Mock response no longer matches provider contract | Compare against captured raw request/fixture version |
| Test harness regression | Filters/discovery/context cache changed | Check executed counts and lifecycles |

### A Short Diagnostic Sequence

1. Read the **first failure** and full stack trace; later failures may just be fallout.
2. Identify which assertion failed and its actual/expected values.
3. Verify whether the new requirement actually changed expected behavior.
4. Rerun the single test class with identical DB, migrations, and fixtures.
5. Capture persisted state, event/request payloads, and transaction outcomes across the boundary.
6. If failing only in parallel, check ownership, shared contexts, test IDs, clocks, and external resources.
7. Edit the test only after confirming which invariant the old test guarded.

### Never Edit Tests Before Reading the Report

Do not do the following merely upon seeing a red CI run:

- Increase timeouts without knowing what the test is waiting for.
- Wrap assertions in retries to hide a race.
- Guess at removing `@Transactional` or adding `@DirtiesContext`.
- Delete DB assertions because the endpoint returned the expected status.
- Update all snapshots/fixtures without reviewing diffs.
- Disable parallel execution or Docker reuse suite-wide before understanding impact.

## 19. Flaky Tests After Refactoring: Finding Sources of Non-Determinism

A test turning flaky after fixture/service refactors often stems from:

- Default timestamps reading the system clock.
- Random IDs/references colliding or omitted from cleanup manifests.
- Test classes sharing tenants, schemas, or topics.
- Async consumers running late after teardown.
- Parallel tests sharing mutable singletons, Clocks, or executors.
- Tests relying on unguaranteed execution ordering.
- Container/DB startup readiness checking only open ports.
- Test rollbacks failing to cover HTTP server threads.

### Collecting Evidence

| Evidence | Question |
|---|---|
| Test run ID/attempt | Are artifacts from a prior run mixed in? |
| Test method timestamps | Fails in the same phase or randomly? |
| Thread dump | Which threads are BLOCKED/WAITING? |
| DB rows/locks | Data collisions or unclosed transactions? |
| Kafka group/offsets | Consumer lag, rebalance, or redelivery? |
| Container state/logs | Restart, OOM, or readiness failure? |
| Fixture IDs | Do two tests share the same keys? |
| Test parallel config | Race from shared state? |

### Purposeful Reruns

A test failing 1/20 times should be investigated, not tagged "flaky, ignore." Run a reproducible stress loop on the **isolated test**, recording seeds, random inputs, and concurrency schedules. Never bump CI retry counts and mistake lower failure visibility for a fix.

## 20. Domain State Machine Changes: Update the Transition Matrix

When business behavior changes, update the transition matrix before editing tests:

| Current State | Command | Old Rule | New Rule | Test |
|---|---|---|---|---|
| DRAFT | submit | → PENDING | → REVIEW_REQUIRED | Unit + repository state |
| PENDING | approve | → APPROVED | → APPROVED if within limit | Positive + boundary |
| PENDING | reject | → REJECTED | Unchanged | Regression |
| APPROVED | cancel | Reject | Allowed before capture | State + outbox |
| CAPTURED | cancel | Unchanged | Refund workflow | Provider/compensation |

### Testing Transitions at Two Levels

- Unit tests check rules, transitions, and error conditions.
- Integration tests check persistence, versions, optimistic locking, DB constraints, transactions, and event side effects.

Not every state/command pair needs Testcontainers when transitions are pure domain logic. Yet whenever a transition emits events or updates multiple tables, at least one integration test must prove **committed state and side effects stay consistent**.

### Optimistic Locking / Version Changes

If the schema adds `version` for optimistic locking, test two transactions reading the same version: one commits, and the second update must fail with conflict. Assert the DB state was not overwritten and the conflict maps to the expected response/domain error per contract. A unit test mocking the repository to throw only checks mapping; a PostgreSQL integration test proves the version column and SQL actually work.

## 21. Data Migrations: Fixtures Must Simulate Real-World State

Migrations may run across millions of rows containing imperfect data. A fixture with one pristine row cannot validate backfills or constraints.

### Data Dimensions to Seed

- Valid legacy rows under the old schema.
- Duplicate keys that the new schema will forbid.
- Null/empty values if previously allowed.
- Unicode, whitespace, and legacy encodings.
- Boundary timestamps and timezone offsets.
- Numeric values near precision/scale limits.
- Foreign-key linked rows, soft-deleted records, and archived data.
- New rows written during backfill if rollout uses dual-writes.

### Migration Tests Must Not Hand-Edit Legacy Fixtures

Maintain a fixture/snapshot matching the **exact source schema version**. Run migrations against a database/container copy and compare results against a reviewed expected transformation. Editing the legacy fixture to fit the new schema destroys the migration evidence you need to protect.

### Idempotency of Data Repairs

If a backfill job can run more than once, test it twice:

1. Run backfill the first time; verify row counts and values.
2. Run it again; verify no duplicates, no overwriting of user-modified values, and no duplicate events emitted.

Migration/job idempotency is a critical contract whenever deployments or retries can be interrupted.

## 22. Consumer-Driven Contracts and Compatibility Gates

When multiple consumers depend on an API or event, the producer team cannot declare safety from internal tests alone. Verify contracts on the consumer side too.

### Options

| Mechanism | Best For | Limitation |
|---|---|---|
| Versioned JSON fixtures | Small contracts, stable payloads | Requires owner updates/reviews |
| OpenAPI schema validation | HTTP request/response structure | Does not prove full business semantics |
| Consumer-driven contract tools | Independent producer/consumer | Requires publishing/versioning contracts |
| Avro/Protobuf/Schema Registry compatibility | Registry-backed event schemas | Compatibility rules do not replace behavior tests |
| Provider sandbox | External API semantics | Can be slow/unstable; not all failures deterministic |

### Pre-Rollout Compatibility Gate

- New producers must satisfy contracts of all active consumers.
- New consumers must parse old payloads within the retention/replay window.
- Breaking changes must specify versioning, rollout ordering, and deprecation deadlines.
- Schema registry compatibility modes must match actual rollout order (backward, forward, full).
- Consumers have owners/telemetry to track whether old versions remain active.

**Do not confuse schema compatibility with business compatibility.** Two payloads sharing a schema can alter amount units, timezones, or status meanings; semantic assertions remain essential.

## 23. Updating Tests When External Providers/APIs Change

A provider version upgrade can alter:

- Endpoint paths, API versions, auth scopes.
- Request field names, enum values, decimal units.
- Error statuses, codes, retryability.
- Idempotency retention windows.
- Timeout and rate-limit semantics.
- Optionality of response fields or async operation models.

### Adapter Checklist

1. Store the provider contract/version and secret-scrubbed sample payloads.
2. Update HTTP stub fixtures for success and error responses.
3. Assert outbound method, path, headers, and body—especially idempotency keys and amounts/currencies.
4. Test deserialization with optional fields and unknown enums.
5. Verify retry policies never retry unsafe mutations.
6. Verify timeouts when the provider may already have committed side effects.
7. Run provider sandbox/contract smoke tests when verifying live compatibility.
8. Update monitoring, error mapping, and runbooks.

### Never Update Stubs Blindly to Match New Responses

If a provider renames status `PENDING` to `PROCESSING`, first confirm whether both states share identical semantics. If they differ, update the domain state machine, polling, webhooks, and invoicing logic; merely changing strings in fixtures makes tests pass while leaving logic broken.

## 24. Test Naming and Ownership After Contract Changes

Test names should describe **protected behavior**, not lock onto implementation details:

| Vague Name | Contract-Expressive Name |
|---|---|
| `testCreateOrder` | `createsOrderUsingCanonicalCustomerReference` |
| `testMigration` | `backfillsLegacyCustomerIdBeforeNewColumnBecomesRequired` |
| `testPayment` | `sendsProviderAmountInConfiguredMinorUnits` |
| `testEvent` | `consumerV2ReadsLegacyOrderCreatedPayload` |
| `testUpdate` | `sameIdempotencyKeyReturnsExistingLogicalOrder` |

Moderately descriptive names express **given / action / expected behavior**. Avoid naming tests after temporary ticket numbers when tests outlive the ticket.

### Assigning Owners per Test Boundary

Critical tests should identify which team updates them when contracts change:

- API owner: request/response fixtures, OpenAPI, status/error semantics.
- Database owner: migrations, constraints, query/persistence tests.
- Domain owner: business invariants and state machines.
- Event owner: schemas, versioning, consumer compatibility.
- Platform/CI owner: Testcontainers, lifecycles, test execution.

A boundary can involve multiple owners; designate a primary owner per test/contract so nothing falls through the cracks during team reorganizations.

## 25. Updating CI Test Selection by Impact, Not Gut Feel

When a PR modifies an API, schema, or business rule, CI can run tiered suites:

| Tier | When It Runs | Appropriate Tests |
|---|---|---|
| Unit/fast | Every PR | Domain rules, mappers, validation |
| Serialization/contract | When API/event schemas change | JSON fixtures, OpenAPI/schema checks |
| PostgreSQL integration | When migrations/repositories/transactions change | Testcontainers, migration upgrades, constraints |
| Broker/provider integration | When message/client contracts change | Kafka Testcontainers, HTTP stubs/sandboxes |
| Full module suite | Before merge per policy | Full module regression |
| Release/nightly | Long compatibility/upgrade paths | Old/new apps, data snapshots, external providers |

### Impact-Based Selection Must Not Skip Critical Smoke Coverage

Change detection speeds up relevant suites, yet dependency graphs are rarely complete: a shared DTO can break downstream consumers outside the module. Keep critical boundary tests on PR/main to catch indirect regressions.

### Test Results Must Reflect Actually Executed Tests

After updating fixtures or test filters:

- Confirm executed counts did not drop to 0.
- Confirm tests were not accidentally annotated `@Disabled`.
- Confirm migration tests actually ran on a PostgreSQL container.
- Confirm test classes were not excluded by source-set or tag filters.
- Inspect reports from the exact run/attempt rather than stale artifacts.
- Confirm failures were not retried/ignored into green.

### When Upgrading Test Runner or Dependency Versions

JUnit, Spring Boot, Hibernate, PostgreSQL images, or Testcontainers upgrades can alter lifecycle, driver, or dialect behavior. During upgrades, do not blindly update expected values; run a baseline, read release notes, isolate the behavioral delta, and add a focused test preserving required semantics.

## 26. Refactoring the Test Suite to Reduce Maintenance Cost

If one API change forces edits across 70 files due to inline JSON construction, improve your fixture strategy—without collapsing everything into an unreadable mega-builder.

### Improvements to Consider

- Shared request factories for stable fields, with each test overriding the fields under test.
- Versioned fixture files for public contracts.
- Test data builders for domain objects, without replacing serialized wire fixtures.
- SQL fixture/migration helpers backed by the real schema.
- A `@TestConfiguration` for deterministic Clock/ID generation when shared by many tests.
- Resource extensions to provision and clean up owned resources by test/run ID.
- Contract tests using centralized assertion helpers for status/schema while keeping expected values visible in the test.

### Avoid Excessive Abstraction

A helper named `prepareEverythingAndRun()` can hide requests, DB setup, auth, clocks, brokers, and assertions. On failure, reviewers cannot tell which boundary failed. Prefer small, action-named helpers while keeping stimulus and oracle readable in the test body.

### Shared Helpers Need Their Own Tests When Non-Trivial

If a builder canonicalizes inputs, a migration helper computes versions, or a fixture loader switches payloads by compatibility mode, that helper itself can contain bugs. Unit-test the helper/contract selector and keep minimal integration tests verifying the real path.

## 27. Code Review Rules for Test Diffs on API/Schema/Behavior Changes

Reviewers should inspect changes in this order:

1. **Spec/ADR:** what is the new contract/invariant?
2. **Production diff:** where did API, domain, persistence, migrations, or events/providers change?
3. **Test diff:** which old tests were kept, updated, replaced, or removed, and why?
4. **Fixture diff:** were legacy payloads overwritten? Does legacy data remain?
5. **Assertion diff:** were status/range/count checks weakened or DB oracles dropped?
6. **Test level:** was any required real dependency replaced with a mock?
7. **Compatibility:** were old consumer/new producer and old data/new schema checked?
8. **CI evidence:** which tests executed, against which DB engine/version, and what residual gaps remain?

### PR Red Flags

- Updating sample JSON requests without updating API contract tests.
- Deleting v1 fixtures immediately upon adding v2.
- Replacing `assertEquals(expected, actual)` with `isNotNull()` to stop failures.
- Swapping H2 for PostgreSQL on migrations/JSONB/constraints without justification.
- Mocking the repository in a test named `RepositoryIT`.
- Dropping rollback/unique tests during a schema change.
- Testing migrations only against an empty database.
- Updating stub responses without asserting outbound requests.
- Adding retries to mask flaky tests instead of fixing shared state/races.
- Deleting old tests without equivalent replacement evidence.

## 28. Release and Deprecation Lifecycle

When an old API, event, or schema is slated for removal, old fixtures and tests must not vanish the moment new code merges.

### A Verifiable Lifecycle

1. **Announce:** mark the old field/version deprecated; identify consumers/owners.
2. **Observe:** add safe metrics/logging to confirm whether legacy traffic/payloads remain.
3. **Dual support:** producer/consumer support both versions during the compatibility window.
4. **Migrate:** consumers upgrade and data backfills finish.
5. **Gate:** verify zero remaining active legacy consumers/writers over a sufficient window.
6. **Contract:** drop the old alias/column/schema via its own migration/release.
7. **Retire fixtures:** archive compatibility evidence per retention policy; retire active tests once obligations are confirmed closed.

### Deprecation Tests

When an old alias must be retired at a specific version/date, tests should cover:

- Old alias accepted during the compatibility window.
- Old alias rejected after sunset/version bump.
- New field continues working.
- Error responses/codes stay stable per contract.
- Migration/consumer tests prove legacy data and payloads are handled.

Never rely on the current system date in deprecation tests. Inject a Clock, config version, or explicit API version so tests stay deterministic.

## 29. Practice Exercises with Guided Answers

**Context:** An order/payment platform is upgrading its API from v1 to v2, renaming column `customer_id` to `customer_reference`, changing the rule to allow multiple open orders while keeping idempotency, and upgrading events from schema v1 to v2. PostgreSQL is the primary database, outbox publishes to Kafka, and the payment provider uses HTTP.

### Exercise 1 — Build an Impact Map for the API Rename

API v1 accepts `customerId`; API v2 accepts `customerReference`. List the components and tests to review.

**Guided Answer:** Controller/DTO/Jackson, validation, service canonicalization, repository/DB column, request fixtures, response schema, outbox events, consumer fixtures, and SDK/contracts. State explicitly whether compatibility aliases apply, conflict policy when both fields appear, and sunset criteria.

### Exercise 2 — Distinguish Implementation Refactor from Contract Change

A developer renames `OrderMapper` to `OrderAssembler` without changing JSON or DB behavior. Should API integration tests be updated?

**Guided Answer:** No, if observable contracts and business invariants are unchanged. Unit tests coupled directly to the old class name may need updating, while API expected results should never change purely for an internal rename. API tests must continue verifying responses and persisted state.

### Exercise 3 — Update Request Fixtures While Preserving Backward Compatibility

Create fixtures for:

- API v1 with `customerId` only.
- API v2 with `customerReference` only.
- Compatibility payload with both fields matching.
- Conflict payload with two different values.

**Guided Answer:** Keep v1 fixtures versioned; test v2 separately; canonicalize via compatibility adapter; reject conflicts per policy. Never overwrite v1 fixtures with v2.

### Exercise 4 — Response Type Change

The `total` field changes from a JSON number to a decimal string. Update provider/consumer contract tests and identify affected consumers.

**Guided Answer:** Check generated SDKs, mobile/web clients, downstream parsers, and event consumers if sharing schemas. Test that strings preserve exact decimal precision without converting through `double`. If breaking, version the API or provide a migration window.

### Exercise 5 — Migration on Legacy Data

The old schema has `customer_id`; the new schema adds `customer_reference` and unique `(tenant_id, customer_reference)`. Seed normal rows, duplicates, nulls, and Unicode. Write an upgrade-path test.

**Guided Answer:** Run real migrations from the old version on PostgreSQL Testcontainers; verify backfill, duplicate handling, null policy, constraint creation, and new-app reads/writes. Fresh-database tests do not substitute for upgrade tests.

### Exercise 6 — Precision Update from `Double` to `BigDecimal`

An old test uses `new BigDecimal(12.34d)`. Why is that wrong? Write the right expected value and a PostgreSQL round-trip test.

**Guided Answer:** The `double` constructor captures binary floating-point approximation. Use `new BigDecimal("12.34")`, store in `NUMERIC(p,s)`, query as `BigDecimal`, and assert `compareTo`/`scale` per contract.

### Exercise 7 — Business Rule Change

Previously one `OPEN` order per customer; now multiple `OPEN` orders are permitted while a shared idempotency key must yield one logical operation. Identify which old tests to replace and which new tests to add.

**Guided Answer:** Replace "second open order rejected" with a test creating two rows from two distinct keys. Add same-key retry returns same result, same key with different payload conflicts, tenant scoping, and concurrent duplicate-key tests.

### Exercise 8 — Event v2 and Consumer v1

The producer changes `amount` string to `total.amount` + `currency`. Consumer v1 remains active during rollout. Design compatibility tests.

**Guided Answer:** Keep independent serialized v1/v2 fixtures; verify new consumers read v1 and v2; verify new producers against old consumer fixtures or contract validators; coordinate rollout via versioning/dual support. Passing schema parsing alone does not prove amount/currency semantics.

### Exercise 9 — Unique Constraint Migration Failure

Legacy data contains duplicate references within the same tenant, blocking creation of the new unique index. Propose a failure policy and test.

**Guided Answer:** The migration must fail cleanly or apply an approved deterministic, auditable deduplication policy. Seed duplicates, execute real migrations, assert expected failure diagnostics or canonical survivor + audit, and never swallow exceptions.

### Exercise 10 — Stale Mock/Stub

The payment provider switched outbound amount from decimal string to integer minor units, yet the HTTP stub always returns 200. What test is missing?

**Guided Answer:** Assert raw outbound method, path, headers, and body, currency-specific scale, exact integer conversion, and error/retry semantics. A stub blindly returning 200 without inspecting requests misses contract drift.

### Exercise 11 — Test Failure After Refactor

A PostgreSQL IT fails with `column customer_id does not exist`. How do you distinguish a stale test, unrun migration, and un-updated code?

**Guided Answer:** Inspect migration version/history, live schema metadata, app SQL/entity mappings, and test profile/container. Verify the approved contract. Never alter assertions or drop the test before pinpointing the app/schema mismatch.

### Exercise 12 — Flaky Duplicate Test

An idempotency duplicate test passes alone yet fails in parallel.

**Guided Answer:** Check hardcoded keys/tenants, shared schemas/cleanup, transaction isolation, races, and unique constraints. Use unique IDs, barriers to synchronize concurrency, two real DB connections, and assert one logical result.

### Exercise 13 — API Deprecation

Twenty percent of clients still send the old field. When can you remove the compatibility alias and v1 fixtures?

**Guided Answer:** Never rely on elapsed time since merge alone. Require owner/consumer inventory, telemetry over a sufficient window, deprecation communication, confirmation of zero active callers, and a rollout plan. Keep archived fixtures per policy where audit requires them.

### Exercise 14 — Test Tier Selection

One PR changes only a UI label; another changes `NUMERIC` precision and outbox schema. Select suites for each PR.

**Guided Answer:** UI label changes mainly need unit/snapshot/UI display-boundary tests. DB precision and outbox schema changes need migration upgrade + PostgreSQL IT + producer/consumer compatibility tests, plus critical smoke gates in the PR.

### Exercise 15 — Writing a Test Maintenance Report

Complete the template:

```text
Change: API-014 / DB-022 / EVT-009
Contract before:
  customerId, customer_id, event schema v1
Contract after:
  customerReference, customer_reference, event schema v2
Preserved invariants:
  tenant ownership, exact amount, idempotency
Changed behavior:
  multiple open orders per customer
Tests kept:
  cross-tenant authorization, money precision
Tests updated:
  request/response fixtures, repository mapping
Tests replaced:
  single-open-order rejection
Tests added:
  same-key idempotency, migration backfill,
  v1/v2 consumer compatibility
Evidence:
  JUnit + Spring TestContext + PostgreSQL Testcontainers
Residual:
  old external consumers not yet verified
Owner:
  Orders API / DB / Events teams
```

**Acceptance criteria:** Reviewers can see which invariants still hold, what behavior changed, which tests were kept/replaced/added, and which consumers retain risk.

## 30. Acceptance Checklist When API, Schema, or Behavior Changes

### Scope and Contract

- [ ] Change classified clearly: API, schema, domain behavior, event/provider, or test infrastructure.
- [ ] Acceptance criteria/ADR define before and after contracts.
- [ ] Preserved business invariants and replaced invariants listed separately.
- [ ] Impact map traces from API to service, DB, outbox, broker, and external consumers.
- [ ] Sources of truth for tenant, IDs, amounts, currency, and timestamps identified.
- [ ] Internal/external consumers and active deployed versions reviewed.
- [ ] Compatibility/deprecation window has an owner and exit criteria.

### Tests and Fixtures

- [ ] Every impacted test has a documented keep/update/replace/remove decision and rationale.
- [ ] Old regression tests are never deleted without replacement evidence.
- [ ] Request/response fixtures reflect the new contract.
- [ ] Old-version fixtures remain while compatibility/replay requires them.
- [ ] Missing/null/empty/default/unknown enum cases tested per semantics.
- [ ] Decimal/precision/timezone/Unicode tested across conversion boundaries.
- [ ] Expected values are independent of production calculations.
- [ ] Builders/factories use valid defaults without hiding hidden assumptions.
- [ ] Snapshot diffs reviewed manually; never bulk auto-accepted.
- [ ] Mocks/stubs updated without replacing real dependencies at boundaries under proof.
- [ ] Outbound HTTP requests asserted directly, not just stub response status.
- [ ] Event fixtures/consumer contracts explicitly versioned.

### Database and Transactions

- [ ] Real migrations run cleanly on the target database engine/version.
- [ ] Both fresh-schema and upgrade-path tests exist when migrations demand them.
- [ ] Legacy data fixtures include nulls, duplicates, Unicode, and boundary values.
- [ ] Backfills/repairs verify expected transformations and idempotency.
- [ ] Constraints, indexes, FKs, defaults, and query projections audited.
- [ ] Numeric types/precision/scale and JDBC/JPA mappings match the domain.
- [ ] Unique/concurrency changes have race tests where invariants require them.
- [ ] Transactions, rollbacks, and outbox tested against a real DB.
- [ ] Test data isolation and cleanup scoped by tenant/run ID.
- [ ] Never mock Flyway/Liquibase for migration behavior tests.

### Business Behavior and Security

- [ ] State transition matrix updated.
- [ ] Positive, negative, and boundary scenarios reflect the new rule.
- [ ] Idempotency for same-key/same-payload and same-key/different-payload verified.
- [ ] Tenant ownership/authorization verified through DB state.
- [ ] Event/provider side effects match post-commit business state.
- [ ] External retry/timeout semantics create no duplicate side effects.
- [ ] Optimistic locking/concurrency behavior verified when schema/rules change.

### CI and Review

- [ ] Test scope selected by impact map and risk, not merely filename.
- [ ] Critical boundary tests continue running at the right CI tier.
- [ ] Test reports confirm tests actually executed, not skipped or 0 tests.
- [ ] No assertions weakened purely to turn the suite green.
- [ ] Failures classified as product regression, stale test/fixture, migration, infra, or flake.
- [ ] Parallel/repeated runs checked if shared state or fixtures changed.
- [ ] Residual compatibility risks have owners and verification plans.
- [ ] PR description states which tests were kept, updated, replaced, added, or removed.
- [ ] Test names describe observable behavior rather than implementation details.
- [ ] Release/deprecation evidence verified before retiring old-version fixtures/tests.

## 31. Summary

**Updating tests when APIs, schemas, or business behavior changes** is the discipline of preserving contract and invariant evidence across the product lifecycle. A red test may signal a real regression, or an outdated fixture, unrun migration, or shifted test harness. A green test achieved by weakening assertions may no longer protect anything important.

Start from the change contract, define before/after invariants, and map impact across API, service, database, messaging, and providers. Classify every existing test as keep, update, replace, or remove with rationale. For APIs, keep versioned fixtures and verify missing/null/type/status semantics. For databases, run real migrations over legacy data with PostgreSQL Testcontainers, checking backfills, constraints, precision, and rollbacks. For business rules, update the transition matrix and add tests for replacement invariants. For events/providers, verify cross-version compatibility alongside outbound requests and consumer behavior.

JUnit and Spring TestContext run boundary tests inside the real application; Testcontainers proves SQL, migrations, and transactions on the real database engine; versioned fixtures preserve compatibility evidence; CI confirms the right tests executed. Not every change demands a heavy end-to-end test. Choose the smallest layer that proves the risk, without mocking away the very dependency the test exists to verify.

**Self-assessment question:** If an API field is renamed, which old tests still protect compatibility? If a DB column changes type, do migrations run against old data? If a business rule permits an additional state, are DB constraints and consumer events aligned? If a test passes only because assertions were relaxed, what invariant is still proven? A sound test update answers with **before/after contracts, an impact map, versioned fixtures, cross-boundary oracles, and explicitly documented residual risks**.
