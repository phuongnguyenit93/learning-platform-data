# Limits of Mock Mappers and Substitute Databases

A unit test using a mock Mapper can verify that a service reacts properly when the mapper returns 0 or 1. It does not execute SQL, does not read mapper XML, and does not prove parameters were bound properly.

A test using a substitute database like H2 goes further: it has real JDBC, real queries, and real mapping if configured properly. However, that result still does not prove the SQL will behave the same on PostgreSQL, MySQL, SQL Server, or another target database.

With MyBatis, identify what each test is meant to prove, then choose the corresponding environment. Mocks, lightweight databases, and production-matching databases answer different sets of questions.

## 1. Three levels of evidence

| Test type | What actually runs | What it proves well | What it does not prove on its own |
|---|---|---|---|
| Service with mock Mapper | Java logic and stubbed contracts | Orchestration, business branches, reactions to results/errors | SQL, binding, `resultMap`, driver, real transactions |
| MyBatis with substitute database | Mapper and JDBC on substitute engine | Statement wiring, many mapping bugs, basic behavior on that engine | Full target dialect, data types, and concurrency |
| MyBatis with matching database engine | SQL and driver in a closer-to-target test setup | Target syntax, data types, constraints, keys, scenario transactions | All operational characteristics and production performance |

No test proves everything merely because it is named "integration test". Check whether it actually loads XML, uses the real mapper, which driver it uses, and which database it connects to.

## 2. Mock Mappers stop before the SQL boundary

Suppose a service cancels an order through a mapper:

```java
public class OrderService {
    private final OrderMapper mapper;

    public OrderService(OrderMapper mapper) {
        this.mapper = mapper;
    }

    public void cancel(long tenantId, long orderId) {
        int affectedRows = mapper.cancelIfCreated(tenantId, orderId);
        if (affectedRows != 1) {
            throw new IllegalStateException("Order cannot be cancelled");
        }
    }
}
```

A JUnit 5 and Mockito test:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class OrderServiceTest {
    private final OrderMapper mapper = mock(OrderMapper.class);
    private final OrderService service = new OrderService(mapper);

    @Test
    void acceptsSuccessfulCancellation() {
        when(mapper.cancelIfCreated(7L, 10L)).thenReturn(1);

        assertDoesNotThrow(() -> service.cancel(7L, 10L));

        verify(mapper).cancelIfCreated(7L, 10L);
    }

    @Test
    void rejectsCancellationWhenNoRowWasUpdated() {
        when(mapper.cancelIfCreated(7L, 10L)).thenReturn(0);

        assertThrows(
            IllegalStateException.class,
            () -> service.cancel(7L, 10L)
        );
    }
}
```

These tests are meaningful if the service contract is to handle update counts as shown. They do not confirm that the real UPDATE statement is right; they only assume the mapper returns the stubbed values.

If the XML is deleted, the namespace is wrong, or the SQL updates every order, both tests can still pass. Mockito does not need to open XML files to return stubbed values.

The example assumes the executor executes immediately so the returned row count has the expected meaning. With BATCH, service contracts and when update counts become available must be designed differently; mocks do not catch that shift either.

## 3. Bugs that mocks cannot see

### Statements and resources

- XML namespace does not match the interface.
- Statement ID does not match the method.
- XML is not packaged onto the classpath.
- Mapper is bound to the wrong `SqlSessionFactory`.
- Two resources declare duplicate mapped statements.

### Parameters and dynamic SQL

- `@Param("criteria")` is declared, but XML uses a property without the matching prefix.
- Null or empty collections generate invalid SQL.
- `<foreach>` and additional parameters are mishandled by an extension.
- Mapping order differs from `?` placeholder order.
- `${...}` receives uncontrolled input.

### Results and types

- Column alias does not match `resultMap`.
- `TypeHandler` writes or reads the wrong value.
- Primitive type is incompatible with a nullable column.
- Nested mapping merges objects wrongly or duplicates items.
- Generated key is not populated into the expected property.

### Execution mechanics

- No transaction wraps the real use case.
- Local cache or second-level cache changes behavior from expectations.
- Batch errors only surface on flush.
- Cursor requires the session to stay open while iterating.
- Plugin is not registered or runs in a different order.

You can write many stubs to simulate those cases, but the result still only proves how Java reacts to the simulation. It does not replace verifying the real mechanism.

## 4. Substitute databases test more, but remain a different system

H2 or a lightweight database can be useful for fast tests. It provides a real SQL engine and JDBC, catching many bugs mocks miss.

The limitation is that the engine and driver are not the target engine/driver. Compatibility modes can support part of familiar syntax or behavior, but are not a complete implementation of every feature of the emulated database.

| Aspect | Differences that can affect MyBatis |
|---|---|
| Dialect | Pagination, upsert, functions, JOIN/UPDATE syntax, CTEs |
| Data types | JSON/JSONB, arrays, UUID, enums, binary, timezone |
| JDBC metadata | Column names/types, aliases, generated keys, return value types |
| Null and ordering | Comparisons, unique with null, null ordering, sort expressions |
| Identifiers | Case sensitivity, quoting, schemas, and search path |
| Numbers and time | Precision/scale, rounding, timestamps, timezone/session settings |
| Constraints | Check timing, error codes, driver messages |
| Concurrency | Locks, isolation, deadlocks, timeouts, update contention |
| DDL and migrations | Syntax and transactional semantics of schema changes |

Avoid stating broadly that a feature is "never supported" in substitute databases; support depends on version and mode. What you need to verify is whether the test relies on a difference that matters to production.

## 5. Two directions of misleading test outcomes

### Test passes, yet target database can fail

Examples:

- The substitute database accepts a type conversion that the target driver does not handle the same way.
- SQL uses unquoted identifiers that happen to match case handling in tests.
- Generated-key retrieval works in tests, but target driver metadata differs.
- A concurrency test does not reproduce the locking or contention of the target engine.
- Migrations are rewritten for tests, failing to verify the real deployment scripts.

### Test fails even though target SQL is valid

A query using a target-specific database feature may be rejected by the substitute engine. Modifying business SQL just to satisfy a substitute test can strip away valid features or optimizations the product needs.

When a failure happens, classify it first: is this a mapper bug, a target SQL bug, or a test-environment limitation? Do not enable a compatibility mode and assume all remaining differences have disappeared.

## 6. Example that requires testing real SQL

Real mapper:

```java
package com.example.order.persistence.mybatis;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    int cancelIfCreated(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId
    );
}
```

XML:

```xml
<mapper namespace="com.example.order.persistence.mybatis.OrderMapper">
  <update id="cancelIfCreated">
    UPDATE shop.orders
    SET status = 'CANCELLED',
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND id = #{orderId}
      AND status = 'CREATED'
  </update>
</mapper>
```

For meaningful testing, the fixture should create two orders with the same local ID in two tenants, with appropriate data keys:

| tenant_id | id | status | version |
|---|---|---|---|
| 7 | 10 | CREATED | 0 |
| 8 | 10 | CREATED | 0 |

After cancelling order `(7, 10)`, verify:

- One row was updated.
- Tenant 7's order has status CANCELLED and version 1.
- Tenant 8's order is unchanged.
- Cancelling again under the same condition returns 0.

This fixture catches both a missing tenant predicate and a missing status predicate. Creating only a single order and checking that the mapper returns 1 is significantly weaker.

## 7. Integration test pattern without accidentally replacing the datasource

The following example uses the MyBatis Spring Boot test slice, Spring JDBC, and JUnit 5. The test database is a separately provisioned PostgreSQL instance, supplied by a container, CI service, or another test mechanism.

Prerequisites:

- Compatible test dependencies and Spring Boot/MyBatis integration.
- Datasource pointing to an isolated test database.
- Project migrations have created `shop.orders` with the example columns and `(tenant_id, id)` key.
- XML is at the configured resource location.

```java
package com.example.order.persistence.mybatis;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.sql.Connection;
import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mybatis.spring.annotation.MapperScan;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.jdbc.core.JdbcTemplate;

@MybatisTest(properties = {
    "mybatis.mapper-locations=classpath*:mybatis/order/**/*.xml"
})
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@MapperScan("com.example.order.persistence.mybatis")
class OrderMapperIntegrationTest {
    @Autowired
    private OrderMapper mapper;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private DataSource dataSource;

    @BeforeEach
    void prepareRows() {
        jdbc.update("DELETE FROM shop.orders");
        jdbc.update(
            "INSERT INTO shop.orders "
                + "(tenant_id, id, status, version) "
                + "VALUES (?, ?, ?, ?)",
            7L, 10L, "CREATED", 0L
        );
        jdbc.update(
            "INSERT INTO shop.orders "
                + "(tenant_id, id, status, version) "
                + "VALUES (?, ?, ?, ?)",
            8L, 10L, "CREATED", 0L
        );
    }

    @Test
    void usesTheExpectedDatabaseEngine() throws Exception {
        try (Connection connection = dataSource.getConnection()) {
            assertEquals(
                "PostgreSQL",
                connection.getMetaData().getDatabaseProductName()
            );
        }
    }

    @Test
    void cancelsOnlyTheCreatedOrderInTheRequestedTenant() {
        assertEquals(1, mapper.cancelIfCreated(7L, 10L));

        assertEquals(
            "CANCELLED",
            jdbc.queryForObject(
                "SELECT status FROM shop.orders "
                    + "WHERE tenant_id = ? AND id = ?",
                String.class,
                7L, 10L
            )
        );
        assertEquals(
            Long.valueOf(1L),
            jdbc.queryForObject(
                "SELECT version FROM shop.orders "
                    + "WHERE tenant_id = ? AND id = ?",
                Long.class,
                7L, 10L
            )
        );
        assertEquals(
            "CREATED",
            jdbc.queryForObject(
                "SELECT status FROM shop.orders "
                    + "WHERE tenant_id = ? AND id = ?",
                String.class,
                8L, 10L
            )
        );
        assertEquals(0, mapper.cancelIfCreated(7L, 10L));
    }
}
```

This is a minimal fixture for the example table. If the real schema has additional required columns or constraints, the fixture must provide valid data accordingly.

`replace = NONE` expresses the intent not to let the test slice replace the configured datasource with an embedded database. How URLs/credentials are supplied and migrations are run must be designed explicitly in test infrastructure; this annotation does not start PostgreSQL by itself.

Table cleanup in the example is meant only for an isolated test database. With parallel test execution, each group needs proper data, schema, or database isolation so tests do not wipe each other's fixtures.

### What does this test prove?

It runs real statements through MyBatis, checking tenant, status, and version on the verified engine. It does not yet prove the full transaction boundary of `OrderService`, because the service is not invoked in this test.

Using JDBC directly to verify state observes stored data directly rather than calling another read mapper that might share the same faulty assumption or unintended caching.

## 8. Matching-engine containers narrow the gap, without creating mini production

A PostgreSQL or MySQL container with an explicitly chosen version is usually much closer to target behavior than a different database engine. It can run real migrations and the matching driver, while allowing CI environments to reproduce runs.

Still, you must pin down:

- Engine version and JDBC driver.
- Required extensions.
- Charset, collation, timezone, and relevant session settings.
- Runtime account permissions.
- Schema, migrations, and indexes.
- Pool and transaction manager configuration.

A lightly populated container on a test machine does not automatically reproduce network latency, resource limits, replica lag, skewed data distributions, or production contention.

Do not use a floating image tag that shifts to newer versions without an upgrade process when reproducibility is a goal. Likewise, do not treat an older engine version as equivalent to production when the project relies on newer features.

## 9. Transactions are where tests easily create false confidence

An integration test is often wrapped by the framework in a transaction and rolled back afterward. This is useful for data isolation, but can mask an architectural bug:

```text
The real service lacks a proper transaction boundary.
The test opened an outer transaction on its own.
Operations inside the test still roll back together.
The test passes, but production can partially commit.
```

To prove a use case's transaction, call the managed component through the real transaction trigger path and observe data at appropriate boundaries. You may need to avoid wrapping the test in an outer transaction that hides service behavior.

Several scenarios need dedicated design:

- Step 1 write succeeds, step 2 fails; verify data rolls back per contract.
- Events or work that must only happen after commit.
- Two transactions contending on the same row.
- Deadlock/timeout or optimistic locking.
- Batch failure at flush/commit.

Using two mocks or two sequential method calls does not create two genuinely concurrent transactions. You need separate connections, execution scheduling, and synchronization conditions if the test aims to prove concurrency behavior.

## 10. Cache, cursors, and plugins also need real execution paths

### Cache

A mock returning a fixed object does not simulate local cache or second-level cache. Cache tests need control over sessions, transactions, data updates, and relevant namespaces.

Two calls in the same session and two calls across different sessions are not the same scenario. Do not conclude caching was tested just because a method was called twice.

### Cursor

A mock returning a list does not prove a cursor can be iterated after a method returns. Streaming checks must consider when rows are read, who holds the session, and who closes resources.

### Plugin

Test configuration must genuinely register the interceptor into the active factory. An interceptor with its own unit tests can still be missing from the real application context.

Final SQL, parameter bindings, and cache keys can be altered by a combination of plugins. Even a matching database engine is insufficient if the test omits the plugin chain production relies on.

## 11. Choose strategy by risk and scope

| What to verify | Suitable starting approach |
|---|---|
| Service handling mapper returning 0, 1, or error | Unit test with appropriate mock or fake |
| Dynamic SQL branches, parameters, resultMap | Real MyBatis test; prefer target engine where relevant differences exist |
| Queries using JSON, arrays, upsert, or vendor syntax | Integration test on target engine |
| Migrations and historical data | Run migrations on corresponding database, verify upgrade path |
| Use-case commit/rollback | Integration test of real transaction boundary |
| Locking and contention | Multiple transactions on target engine |
| Query performance | Representative data and setup, proper execution-plan analysis |

You can keep H2 for a fast test set if its limitations are accepted and compensating tests cover risk areas. There is no need to ban substitute databases in every case.

Conversely, when a query depends deeply on a specific database, using that engine directly for integration tests can be simpler than maintaining two SQL variants and multiple compatibility settings.

## 12. Avoid building a different product just for testing

Signs to review:

- Tests use a hand-written schema different from real migrations.
- Tests use a different mapper XML from runtime without clear justification.
- Custom `TypeHandler` is replaced by a mock so conversion is never tested.
- Constraints or indexes are dropped to make fixtures easier to insert.
- Substitute engine uses VARCHAR for data stored as JSON/UUID in production where type behavior is what needs verification.
- Every driver error is simulated by a generic Java exception, even though the service categorizes specific errors.

Every substitution makes tests easier to run, but narrows what they prove. Keep substitutions when they serve unit-test goals, and use the real integration path when you need database evidence.

Also avoid tests overly coupled to whitespace or the entire SQL string when the goal is business outcome. Trivial formatting differences can make tests brittle without increasing bug detection.

## 13. Read test results according to their actual scope

A useful report can distinguish:

```text
Service unit tests:
    Verified reaction branches for mapper outcomes.

PostgreSQL mapper integration tests:
    Verified SQL, binding, and updated data for selected scenarios.

Transaction tests:
    Verified use-case rollback when a subsequent write step fails.
```

Do not call all of that evidence "database tested" if in reality only a mock ran.

Mock Mappers are valuable for isolating Java logic. Substitute databases are valuable for checks aligned with their semantics. Matching-engine databases prove the behaviors determined jointly by MyBatis, the driver, and the target engine. Picking the right test boundary gives every passing result concrete meaning and surfaces bugs that still sit outside the verified scope.