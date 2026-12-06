# Building a Compatibility Test Suite for Each Supported Database Engine

A mapper running on one database engine does not prove the application supports others. Differences can lie in SQL syntax, data types, generated keys, locking, transaction state after errors, or how drivers handle callables and cursors.

A compatibility test suite should apply the same business contract across supported vendors, running against real databases and JDBC drivers for each vendor. The goal is to prove promised behavior while clearly exposing parts that must be separated by dialect.

## 1. Define "Supported" with a Concrete Matrix

Do not just write "supports PostgreSQL, MySQL, Oracle, SQL Server" and run a single test on one arbitrary version.

Each matrix row should specify:

```text
Database vendor and version
JDBC driver and version
Test runtime JDK
MyBatis / MyBatis-Spring / starter line
Applied migration/schema
Timezone/collation or settings affecting semantics
Features claimed to be supported
```

Illustrative planning table, not a substitute for choosing exact project versions:

| Target | Selected Database Version | Selected Driver | Feature Scope |
|---|---|---|---|
| postgres-min | Lowest version supported by project | Verified driver build | Shared contract and PostgreSQL branches |
| postgres-current | Another target deployment version | Verified driver build | Paths used by application |
| mysql-target | Target version | Verified driver build | Shared contract and MySQL branches |
| oracle-target | Target version | Verified driver build | Supported Oracle features |
| sqlserver-target | Target version | Verified driver build | Supported SQL Server features |

Put only vendors actually meant to be supported in the matrix. If a feature is not tested on a target, do not use a broad "multi-DB" label to implicitly promise that feature works.

## 2. Shared Contract Tests and Vendor-Specific Tests

```mermaid
flowchart TD
    C[Shared Mapper/Service Contract] --> P[PostgreSQL Fixture]
    C --> M[MySQL Fixture]
    C --> O[Oracle Fixture]
    C --> S[SQL Server Fixture]
    P --> PC[PostgreSQL-Specific Tests]
    M --> MC[MySQL-Specific Tests]
    O --> OC[Oracle-Specific Tests]
    S --> SC[SQL Server-Specific Tests]
```

Shared contracts can cover:

- Write then read back preserves business values.
- Lookup by missing key returns expected result.
- Unique constraints protect business keys.
- Transactions roll back all changes in the same unit.
- Pagination stays within bounds and preserves specified ordering.

Vendor-specific parts can include `SKIP LOCKED` syntax, procedures with OUT cursors, or specific generated-key styles. Do not force a vendor-specific test to run as a shared contract if the application does not promise equivalent functionality on every DB.

Conversely, do not skip every failing test with a "this vendor is different" condition. Distinguish intentional design differences from unhandled bugs.

## 3. Use Real DBs for Vendor Verification

Test databases can be provisioned via containers, ephemeral instances, or dedicated test environments. How resources are provisioned depends on infrastructure; what matters is running the exact engine and configuration under test.

An embedded database can be helpful for fast tests, but syntax compatibility modes do not faithfully reproduce:

- Locking and deadlocks.
- Transaction isolation.
- Transaction state after SQL errors.
- Date/time types and timezones.
- Generated keys.
- JDBC metadata.
- Stored procedures and streaming.

Do not use passing results on a "compatibility" mode of another DB as the sole evidence for a claimed supported vendor.

Test databases must be isolated from production data. Supply credentials from CI environment/secrets; never commit live passwords into test sources.

## 4. Fixtures Must Create the Same Logical Model

DDL can differ across vendors, yet test schemas must express the same invariants.

Example model:

```text
catalog_item
  id: non-null identifier
  sku: unique business key
  amount: decimal with defined precision/scale
  enabled: nullable boolean per contract
  created_at: temporal type with defined meaning
```

Per-vendor migrations may use different types, but must enforce the same rules for nullability, uniqueness, and value ranges.

Verify migrations complete before running mapper tests. A test failing due to a missing table should not be reported as a BigDecimal mapping failure; separating setup errors aids diagnosis.

Do not create schemas with one mechanism in tests and use a completely different migration approach in deployment without extra verification. Tests should reflect the actual schema creation/upgrade path closely enough to be meaningful.

## 5. Record the Exact Vendor the Factory Uses

Before business assertions, verify target infrastructure:

```java
String databaseId = sqlSessionFactory.getConfiguration().getDatabaseId();
```

Compare against the target's expected ID, such as `postgres`, `mysql`, `oracle`, or `sqlserver` per project mapping.

You can log product name/version from JDBC metadata for test reports. Do not log URLs containing credentials, passwords, or full data-source configs.

This catches issues such as:

- Target profile not activated.
- Test data source accidentally replaced by an embedded DB.
- Provider bean not applied to a manually created factory.
- Vendor name mapping not matching metadata.
- Mapper pointing to the wrong factory when multiple data sources exist.

Having the right `_databaseId` is an entry condition, not proof that all vendor SQL executes properly.

## 6. Reusing One JUnit Contract Across Profiles

Example test architecture for a Spring Boot application with one factory/transaction manager per target:

```java
@org.springframework.boot.test.context.SpringBootTest
public abstract class CatalogMapperContract {
    @org.springframework.beans.factory.annotation.Autowired
    protected CatalogItemMapper mapper;

    @org.springframework.beans.factory.annotation.Autowired
    protected org.springframework.transaction.PlatformTransactionManager manager;

    @org.springframework.beans.factory.annotation.Autowired
    protected org.apache.ibatis.session.SqlSessionFactory factory;

    protected abstract String expectedDatabaseId();

    protected org.springframework.transaction.support.TransactionTemplate tx() {
        return new org.springframework.transaction.support.TransactionTemplate(
            manager
        );
    }

    @org.junit.jupiter.api.Test
    void usesExpectedVendor() {
        org.junit.jupiter.api.Assertions.assertEquals(
            expectedDatabaseId(),
            factory.getConfiguration().getDatabaseId()
        );
    }
}
```

Target classes:

```java
@org.springframework.test.context.ActiveProfiles("compat-postgres")
class PostgresCatalogContract extends CatalogMapperContract {
    @Override
    protected String expectedDatabaseId() { return "postgres"; }
}
```

```java
@org.springframework.test.context.ActiveProfiles("compat-mysql")
class MySqlCatalogContract extends CatalogMapperContract {
    @Override
    protected String expectedDatabaseId() { return "mysql"; }
}
```

Profiles must be configured with matching data sources/migrations. Profile names in the example do not automatically spin up containers or databases; the project's test fixture is responsible for provisioning resources and passing connection properties.

You can use parameterized tests or another test harness if suitable. What must be preserved is running the same contract against every target, rather than duplicating test files that gradually diverge.

## 7. Round-Trip Tests Across Commits and Fresh Sessions

Assume the contract mapper has operations:

```java
int insert(String sku, java.math.BigDecimal amount, Boolean enabled);
CatalogRow findBySku(String sku);
int deleteBySku(String sku);
long countBySku(String sku);
```

In real code, declare `@Param` and appropriate result mappings. `CatalogRow` provides accessors for inspected data. The test read path must control caching to actually observe values over JDBC.

A test added to the contract class:

```java
@org.junit.jupiter.api.Test
void roundTripsDecimalAndBoolean() {
    String sku = "ct-" + java.util.UUID.randomUUID();
    var amount = new java.math.BigDecimal("1234.50");

    try {
        tx().executeWithoutResult(status -> {
            mapper.insert(sku, amount, Boolean.TRUE);
        });

        CatalogRow actual = tx().execute(status -> mapper.findBySku(sku));

        org.junit.jupiter.api.Assertions.assertNotNull(actual);
        org.junit.jupiter.api.Assertions.assertEquals(
            0, amount.compareTo(actual.getAmount())
        );
        org.junit.jupiter.api.Assertions.assertEquals(
            Boolean.TRUE, actual.getEnabled()
        );
    } finally {
        tx().executeWithoutResult(status -> mapper.deleteBySku(sku));
    }
}
```

The test has no enclosing transaction, so the two callbacks create independent boundaries under standard configuration. The write completes before the read, testing actual conversions rather than fetching an object still sitting in the write's local cache.

Comparing with `BigDecimal.compareTo` in the example checks numeric value. If scale is part of the contract, add a separate scale assertion instead of ignoring that difference.

With second-level caching, use a cache-bypassing read statement or a cache-controlled fixture. A round-trip test should not pass merely by returning cached Java objects without proving DB representation.

## 8. Verifying Rollback with a Real Transaction Manager

A rollback test can use an intentional exception:

```java
@org.junit.jupiter.api.Test
void rollsBackInsertWhenAttemptFails() {
    String sku = "rb-" + java.util.UUID.randomUUID();

    org.junit.jupiter.api.Assertions.assertThrows(
        DeliberateFailure.class,
        () -> tx().executeWithoutResult(status -> {
            mapper.insert(sku, new java.math.BigDecimal("10.00"), Boolean.FALSE);
            throw new DeliberateFailure();
        })
    );

    Long remaining = tx().execute(status -> mapper.countBySku(sku));
    org.junit.jupiter.api.Assertions.assertEquals(Long.valueOf(0L), remaining);
}

static class DeliberateFailure extends RuntimeException {
}
```

Using `TransactionTemplate` gives the test clear transaction ownership. When using a factory with `SpringManagedTransactionFactory`, do not open a raw session assuming `openSession(false)` always sets up an independent manual transaction across all data-source configurations.

Besides mapper-level transaction tests, test services through proxies when verifying `@Transactional`, self-invocation, propagation, and the transaction manager selected by the service. The two test levels serve different goals.

## 9. Type-Based Boundary Data Matrix

| Group | Important Test Cases |
|---|---|
| Boolean | true, false, null if allowed; invalid 0/1 or Y/N codes when schema uses encoding |
| Strings | Empty, null, Unicode, boundary lengths, case-comparison rules per contract |
| Exact numbers | Boundary precision/scale, out-of-range values, rounding or rejection per policy |
| Dates | Month-end dates, leap years, no unintended date shifts |
| Timestamp/offset | Same instant across differing timezones; declared precision |
| Generated keys | ID populated accurately after insert/flush per supported strategy |
| JDBC nulls | Null bound/read with right type, never converted to 0/false against contract |

Do not use only a record full of simple values like 1, true, and a date with no fractional part. Those values may fail to expose driver or schema differences.

Assertions must test promised semantics. For example, if the DB does not store original offsets, do not assert offset preservation just because the input object carried an offset; check the instant and separate region data if that is the design.

## 10. Verifying Dynamic SQL and Statements by databaseId

Each target must execute at least the statements that have vendor branches. Merely confirming the factory has the right database ID does not prove generated SQL branches are valid.

You can combine:

1. Checking the statement ID is registered.
2. Inspecting BoundSql or JDBC traces to verify which branch was chosen.
3. Executing on a real DB with verifiable data.

Areas that commonly need dedicated cases:

```text
LIMIT/OFFSET/FETCH/TOP
Upsert and insert-if-absent
Sequence/identity/generated keys
Boolean literals and date/time operations
Locking clauses
Stored procedures/callable parameters
```

Do not mutate `Configuration.databaseId` on the same shared factory across concurrent tests. Specific statement definitions may already have been chosen at load time; an isolated test factory per target is easier to control.

## 11. Testing Errors and Post-Error Transaction State

A compatibility suite must also cover failure paths:

- Are duplicate keys classified accurately?
- Are foreign-key / NOT NULL errors mistaken for duplicates?
- After an error, must the transaction roll back before further use?
- Do deadlocks or serialization failures carry error codes recognized by retry policies?
- How are OUT parameter errors, type mismatches, or prematurely closed cursors reported?

Do not catch any exception and merely assert "an error occurred." If the service needs to distinguish a specific conflict kind, tests must check enough detail to ensure that classification works.

Also do not depend on an English driver message string when the contract can use error codes, SQLState, or properly translated exception types. Messages can vary by driver/configuration.

## 12. Testing Concurrency with Real Transactions

Contracts around locking, versions, or quotas need at least two independent transactions, coordinated with latches/barriers and bounded timeouts.

Example:

```text
A acquires lock on row X
B attempts to update/lock X
Verify B waits or fails per policy
A completes
B proceeds or is retried
Verify final invariants
```

Each thread must have its own proper session/transaction. Do not share a manual `SqlSession` to build a "two-thread" test using a single non-thread-safe resource.

Concurrency tests should generally run on every vendor because isolation, gap/range locks, and error states can differ. Using `sleep` hoping two transactions interleave at the right instant produces flaky tests.

## 13. Testing Batch, Procedures, and Streaming per Claimed Capabilities

Do not cram every feature into one hard-to-diagnose omnibus test. Split into groups:

| Group | Required Evidence |
|---|---|
| Batch | Proper flushing, partial failure rolled back per boundary, accurate generated keys if used |
| Procedure | IN/OUT/INOUT, null types, result sets/update counts, and transactions |
| Cursor/handler | Consumed within valid lifecycle, closed on error/stop, driver-appropriate fetching |
| Cache | Local vs. second-level separation, post-commit invalidation, and cross-process limits |

If a vendor does not support a capability, reflect that in the matrix and API. Do not mark a test as passing when the driver throws unsupported unless the contract genuinely requires rejecting the feature in the tested manner.

## 14. Isolating Fixtures When Running in Parallel

To prevent tests from interfering with one another:

- Use separate databases/schemas or data partitions per worker/target.
- Use data keys tagged with a run identifier.
- Clean up committed data owned by the test.
- Do not let one test drop/reset a schema that another test is using.
- Control factory caches or use isolated contexts when needed.

DDL operations have different transaction semantics across DBs; do not assume test rollback undoes every schema change. Let fixture provisioning/migration manage schemas explicitly.

Spring can reuse application contexts across tests. Organize profiles/properties and target resources so contexts do not keep using an old data source when tests think they switched DBs. You do not need to disable context caching everywhere without reason; control fixture boundaries properly.

The number of databases/containers and parallel tests must match CI resources. Too many targets contending for CPU/IO can cause environment timeouts rather than logic bugs, though timeouts should not be ignored without finding the root cause.

## 15. Tiering CI by Risk and Cost

A possible structure:

```text
Every change:
  fast checks + primary target for affected mappers

Before accepting changes affecting multiple vendors:
  full contract across all supported targets

When changing driver/JDK/Boot/MyBatis or migrations:
  affected compatibility group + key capabilities
```

Tiering provides fast feedback, but must not degrade into running secondary vendors only at a time nobody looks at. Before declaring a release still supports a target, suitable test evidence must exist.

Results should record:

```text
Commit/artifact under test
Actual database and version
Actual driver/JDK/library stack
Applied migration
Test groups run, pass/fail/skipped and reasons
Timings and diagnostic details free of secrets
```

Do not use a single green badge to hide that a target was not run or was skipped entirely.

## 16. Classifying Failures to Fix in the Right Place

| Failure Category | Example | Remediation Path |
|---|---|---|
| Fixture infrastructure | DB not ready, missing permissions to create schema | Fix provisioning/readiness/test permissions |
| Migration | Wrong type/constraint or missing table | Fix target migration |
| Wiring | Wrong factory/provider/mapper scan | Fix Spring/MyBatis configuration |
| SQL dialect | Unsupported syntax or function | Split/adjust vendor statement |
| Mapping/JDBC | Wrong null, precision, timezone, generated keys | Fix types/TypeHandler/driver contract |
| Transaction/concurrency | Missing rollback, unexpected locking | Fix boundaries and protocol per DB |
| Wrong test expectation | Asserting original offset in an instant-only type | Clarify contract without masking real data bugs |

A compatibility test suite delivers value when it makes clear which parts of the contract work on which targets and gives enough evidence to diagnose failures. Keeping tests shared by business meaning, fixtures per vendor, and observing real resources lets a MyBatis application maintain verifiable multi-engine support.
