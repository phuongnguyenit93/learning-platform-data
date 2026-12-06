# Using @MybatisTest When Appropriate for Project Configuration

`@MybatisTest` provides a focused test slice for the MyBatis data-access layer in Spring Boot applications. It helps when you want to call real mappers, run SQL, and verify mappings without booting the entire web tier or external application services.

However, a test slice is not automatically identical to production configuration. The datasource may be altered by test-database auto-configuration, some beans are omitted, and test transactions can mask real commit boundaries. Selecting this annotation must go hand in hand with confirming every piece the mapper actually depends on.

Code examples in this article illustrate API conventions commonly used with Spring Boot 3 and the matching MyBatis starter. For other Spring Boot generations, verify annotation packages, dependencies, and auto-configuration capabilities against your project's versions rather than copying imports verbatim.

## 1. What is this test slice good for proving?

Typical suitable goals:

- Mapper interfaces bind properly to XML/annotations/providers.
- SQL binds parameter names and types accurately.
- Result maps, constructor mappings, and TypeHandlers work.
- Dynamic SQL returns expected rows for chosen branches.
- Database constraints and data types behave as expected.
- Required plugins cooperate inside a defined persistence setup.

This is an integration test of the data layer, not a unit test mocking mappers. Real SQL still hits the test database whenever execution is not bypassed by caching or another mechanism.

It does not automatically verify authentication flows, HTTP endpoints, message brokers, service orchestration, or complex multi-datasource setups. Those goals call for a broader integration scope.

## 2. Components typically present vs. components to check

| Component | How to view it in the slice |
|---|---|
| DataSource and transaction infrastructure | Auto-configured for testing, yet you must verify the actual datasource |
| `SqlSessionFactory`, `SqlSessionTemplate` | Provided by the integration's auto-configuration |
| Mappers | Must be scanned/registered on the right package/factory |
| Mapper XMLs | Must reside in resources and match loading config |
| Ordinary services/controllers | Excluded by default slice filters; explicit imports/config can add them |
| Plugins/TypeHandlers/custom beans | Take effect only if the config loading them is actually present |
| Migrations | Must be orchestrated by an active mechanism configured in the current version/test |

Do not assume every `@Component` in the application loads. Conversely, do not assume nothing else can load: `@Import` or discovered configurations can still expand the context.

The goal is a small yet accurate context—not a small context achieved by stripping away conditions required for the mapper to function in the application.

## 3. Choose dependencies from the same generation as the app

The commonly used test artifact is:

```xml
<dependency>
  <groupId>org.mybatis.spring.boot</groupId>
  <artifactId>mybatis-spring-boot-starter-test</artifactId>
  <version>${mybatis-spring-boot.version}</version>
  <scope>test</scope>
</dependency>
```

The version property should be managed by the project and match the application's starter and Spring Boot generation. Never pull in an arbitrary version just because the IDE resolves the annotation.

Include the testing libraries used by your tests, such as JUnit Jupiter, Spring Test, and the test database JDBC driver. Inspect the dependency tree to see whether they arrive directly or transitively.

Do not mix multiple Boot/MyBatis starter generations on the classpath to fix individual imports. `NoSuchMethodError`, missing classes, or inactive auto-configuration can stem from version mismatches rather than mapper bugs.

## 4. A small mapper to test the right boundary

Java 17 example:

```java
package example.order;

public record OrderRow(Long id, String orderCode, String state) {
}
```

Mapper:

```java
package example.order.persistence;

@Mapper
public interface OrderMapper {
    OrderRow findById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

XML in resources:

```xml
<mapper namespace="example.order.persistence.OrderMapper">
  <resultMap id="orderRowMap"
             type="example.order.OrderRow"
             autoMapping="false">
    <constructor>
      <idArg column="id" javaType="java.lang.Long"/>
      <arg column="order_code" javaType="java.lang.String"/>
      <arg column="state" javaType="java.lang.String"/>
    </constructor>
  </resultMap>

  <select id="findById" resultMap="orderRowMap">
    SELECT id, order_code, state
    FROM purchase_order
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
  </select>
</mapper>
```

Actual files must include XML/DTD declarations matching your project's mapper conventions. This snippet focuses on namespace, statement, and mapping under test.

If XML files live under `src/main/resources/mapper`, loading config can be:

```yaml
mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
```

Paths must match the built artifact. Seeing a file in the IDE does not guarantee the XML was packaged and loaded into the test factory.

## 5. Basic test with an explicit fixture

Assume schema is prepared from appropriate migrations and fixture `db/test/orders-fixture.sql` contains:

```sql
INSERT INTO purchase_order (id, tenant_id, order_code, state) VALUES
    (101, 10, 'A-101', 'DRAFT'),
    (201, 20, 'B-201', 'PAID');
```

Fixtures must satisfy real columns and constraints from project migrations. Never replace the schema with an unconstrained table just to let this INSERT succeed.

Test:

```java
import org.junit.jupiter.api.Test;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.jdbc.Sql;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

@MybatisTest
@Sql("/db/test/orders-fixture.sql")
class OrderMapperTest {
    @Autowired
    private OrderMapper mapper;

    @Test
    void readsOrderInRequestedTenant() {
        OrderRow row = mapper.findById(10L, 101L);

        assertNotNull(row);
        assertEquals(101L, row.id());
        assertEquals("A-101", row.orderCode());
        assertEquals("DRAFT", row.state());
    }

    @Test
    void doesNotReadOrderFromAnotherTenant() {
        assertNull(mapper.findById(20L, 101L));
    }
}
```

This is an integration test piece requiring the test harness to supply the right database and schema. Annotations do not infer table structures from `OrderRow`.

Verify field contents and empty/non-matching cases, not just that the mapper is non-null. A test proving only "context starts" does not prove SQL and mappings work.

## 6. Verify which database the slice actually uses

The test slice includes test-database replacement support. Whether the datasource is swapped to an embedded database or kept as configured depends on annotations, properties, and integration version.

Never rely on an unverified default. Confirm the effective URL/vendor in the test environment, while never logging credentials.

An embedded database can fit when tested queries and types are vendor-neutral. It does not stand in for PostgreSQL, MySQL, or another engine just because simple SQL passed.

If the application relies on JSON, arrays, custom enums, upserts, vendor-specific pagination, or important transaction behaviors, using a representative database is usually essential to prove that contract.

## 7. Keep the real test datasource when needed

With the Spring Boot 3 API conventions shown here, you can write:

```java
@MybatisTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@ActiveProfiles("mybatis-test")
class OrderMapperDatabaseTest {
    // mapper tests
}
```

Import annotations from packages matching your project's versions; for example, Boot 3 uses its corresponding JDBC test auto-configuration and Spring Test packages.

`Replace.NONE` only tells Spring not to replace the datasource via that mechanism. It does not start a database, install drivers, or run migrations.

A dedicated profile can read connection settings from the test environment:

```yaml
spring:
  datasource:
    url: ${TEST_DB_URL}
    username: ${TEST_DB_USER}
    password: ${TEST_DB_PASSWORD}

mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
```

Never let test config silently fall back to a database holding data you must preserve when environment variables are unset. Ephemeral containers or dedicated CI database services must be initialized and wired before the context touches the datasource.

If sourcing the datasource from containers, pick the integration mechanism supported by your Boot/Testcontainers version and still verify that test-database replacement does not steer tests onto an unintended vendor.

## 8. Migrations must be ready before fixtures and mappers

The lifecycle must be clear:

```text
Test database ready
  -> migrations build expected schema version
  -> fixture loads
  -> test invokes mapper
```

Some slice versions include auto-configuration for migration tools; actual execution still depends on dependencies and properties. Verify this rather than assuming all app migrations automatically appear in every slice.

If migrations are outside the active bootstrap mechanism, the test harness must orchestrate them deliberately. Avoid both auto-running and invoking an extra redundant runner.

"Table does not exist" errors usually point to datasource/schema wiring or migration timing—not missing service beans in the slice.

Fixtures belong in test resources with small, deterministic rows. Under parallel runs, isolate databases/schemas or use a strategy that avoids resetting shared state mid-run.

## 9. Import only components needed for the mapper contract

If a mapper depends on an application `TypeHandler` or plugin, import a narrow configuration:

```java
@MybatisTest
@Import(OrderPersistenceTestConfiguration.class)
class OrderMapperWithExtensionsTest {
    // test mapper and required extensions
}
```

Example test configuration:

```java
@TestConfiguration(proxyBeanMethods = false)
class OrderPersistenceTestConfiguration {
    @Bean
    OrderMoneyTypeHandler orderMoneyTypeHandler() {
        return new OrderMoneyTypeHandler();
    }

    @Bean
    OrderTraceInterceptor orderTraceInterceptor() {
        return new OrderTraceInterceptor();
    }
}
```

Classes in the example are application components implemented per their own contracts. Beans take effect only when factory creation actually wires them according to the configured integration.

Never define a fake tenant plugin with altered behavior just to help the slice boot, and then treat that test as proof the production plugin works. If an out-of-scope dependency must be substituted, document which part of the contract is preserved and which part remains untested.

## 10. Inspect the final configuration when extensions matter

A configuration check can inspect the real factory:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

List<Interceptor> interceptors = configuration.getInterceptors();
```

If plugin ordering matters, verify the list and runtime execution path rather than checking only that a bean exists in the Spring context.

Similarly, a `TypeHandler` can load via beans, package scanning, or explicit mapping attributes. Test with a real value flowing through the mapper to prove the handler is selected where expected.

Configuration checks aid diagnostics, yet do not replace data tests. An interceptor appearing in the list does not prove it matches the right signature or keeps caches/SQL consistent.

## 11. Mapper scanning and root config can affect the slice

`@MybatisTest` still requires discovering a valid application or test bootstrap configuration under Spring Boot's bootstrap rules.

Situations to check:

| Situation | How to handle |
|---|---|
| Boot configuration not found | Check test package placement and bootstrap configuration |
| Mapper not registered | Check `@Mapper`, `@MapperScan`, packages, and target factory |
| Scanning too broad | Narrow scan packages or extract focused persistence config |
| Root config pulls in unrelated beans | Separate config by responsibility or pick a different test scope |
| Imported bean pulls deep dependencies | Check whether it is truly needed for the mapper contract under test |

When using `@MapperScan`, remember that specifying a marker package scans the associated packages—it does not register only one interface by itself.

Never patch the app by duplicating scan annotations across multiple places just to silence a test error. Maintain one mapper registration path explainable in both tests and runtime.

## 12. Default transactions are convenient but have limits

Tests annotated with `@MybatisTest` usually run inside a test-managed transaction that rolls back after each test under Spring Test defaults. That is convenient for CRUD tests because mutations do not leak across methods.

Still, verify actual propagation and annotations on the test class. Extra annotations can alter that lifecycle.

Post-test rollback does not prove:

- Service commits actually occurred.
- Deferred constraints or commit-time batch failures were caught.
- Cross-session caches retain accurate data after commit.
- Sequences/identities and out-of-transaction side effects reverted.

A SELECT inside the same transaction also sees its own uncommitted changes. Never treat it as proof that data persisted outside the transaction.

## 13. Commit or service-transaction tests need a different scope

If the goal is testing service-owned commits or rollbacks, an outer test transaction can cause the service to merely join an unfinished transaction.

Separate a test class without an outer test transaction—such as adjusting test propagation appropriately—and invoke the service through its real Spring proxy bean. Ensure seed data is prepared properly and cleanup targets an isolated database.

An illustrative Spring Test option:

```java
@MybatisTest
@Import(OrderImportService.class)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class OrderImportTransactionTest {
    // invoke service via Spring bean and inspect after the call finishes
}
```

This fits only when the service and its needed dependencies are supplied and transaction behavior is genuinely what is under test. It does not turn complex services into a good fit for a mapper slice.

Once test transactions are turned off, direct mapper calls may no longer roll back automatically like basic CRUD tests. Never apply that setting suite-wide without adapting the data strategy.

`@Rollback(false)` also does not place assertions after commit by itself. Commit can occur after the test method body exits, so errors surfacing there require separate orchestration or observation.

## 14. Batches, cursors, and lazy loading need realistic lifecycles

### Batch

If the application uses a batch executor, tests must configure the matching template/session. Mapper calls may only enqueue; flush or complete the transaction at the milestone under verification.

Do not mix executor types casually inside a transaction that already bound a session. A SIMPLE mapper used for verification can conflict with a batch transaction instead of showing committed data.

### Cursor

Cursors require an active session and valid resources throughout iteration. A long-lived test transaction can make cursor code appear valid even if production services return a cursor after closing the session.

Test using the exact lifecycle the application relies on, not merely iterating within a broader test scope.

### Lazy loading

Accessing relationships in a test while the test transaction/session stays open does not prove those relationships work at the serialization layer after a service returns.

These limitations are not flaws in the slice; they are reasons to match test boundaries to real contracts.

## 15. Multiple datasources or routing: do not assume the slice replicates enough

Simple MyBatis auto-configuration usually relies on single-datasource/candidate conditions. Once an application has multiple factories, templates, and transaction managers, custom configuration decides which datasource each mapper hits.

Verify:

- Which mapper binds to which factory/template.
- Test databases for each datasource.
- Migrations/resources loaded onto the right datasource.
- Which transaction manager applies.
- When routing context is set relative to connection acquisition.
- Which plugins/TypeHandlers exist on each factory.

A slice with only one default datasource can verify SQL while failing to prove application routing.

If you have to import many configurations to replicate wiring, a dedicated full-persistence integration test or `@SpringBootTest` may state the goal more clearly. Never stack `@MybatisTest` and `@SpringBootTest` together on the same class as if adding two bootstrap scopes.

## 16. When to use the slice vs. widen scope

| Goal | Suitable scope |
|---|---|
| XML, binding, resultMaps of a mapper group | `@MybatisTest` |
| TypeHandlers/plugins with small persistence config | Slice with targeted imports |
| Thin service coordinating mappers with few dependencies | Can import into slice if contracts stay clear |
| Multiple datasources/routing/custom transactions | Dedicated integration config or broader app scope |
| HTTP authentication through database | Full-stack integration test |
| Pure Java logic needing no SQL | Plain unit test without Spring context |

You do not need the widest scope for every mapper. Conversely, never cling to a slice if doing so forces replacing the exact configuration carrying the risk.

A test suite can combine layers: keep most mapper tests small, and add targeted integration tests proving real application wiring and transactions.

## 17. Keep assertions and fixtures meaningful

A solid mapper test verifies contract points:

- Result values and types, including nulls and monetary/temporal fields where relevant.
- Zero-row and multi-row outcomes.
- Important dynamic SQL branches.
- Tenant/record scoping if enforced by the mapper.
- Write impacts and out-of-scope rows remaining untouched.
- Expected constraints or exceptions.

Never assert only that the context started or the mapper was injected. For sorted queries, give fixtures at least two rows exercising ordering and tie-breakers.

Avoid shared data mutated by earlier tests. Rollback is handy, yet you still must know which transaction holds seeds and whether any tests commit or run asynchronously.

## 18. Diagnosing common issues

| Symptom | What to inspect |
|---|---|
| `@MybatisTest` not found | Test starter, test scope, and version alignment |
| Missing service bean in context | Services lie outside default slice; consider import or wider scope |
| Mapper fails to inject | Scanning, packages, and factories |
| Invalid bound statement | XML/resources, namespace, statement ID, and mapper registration |
| Tests hit unintended embedded DB | Test-database replacement settings and effective datasource |
| Missing table | Migrations, schema, or wrong datasource |
| TypeHandler/plugin never runs | Bean/config not loaded or not attached to active factory |
| Tests pass yet production hits SQL error | Vendor mismatch or untested SQL branch |
| Batch/commit errors never surface | Test transaction has not ended or flushed at right point |
| Cursor test passes yet runtime closes early | Test holds session/transaction open longer than real contract |
| Context bloats with many imports | Re-evaluate test goal and boundaries |

When troubleshooting, check in order: database, migrations, mapper resources, factory configuration, and transaction milestones. Randomly adding beans usually bloats the context without explaining the root cause.

## 19. Principles to apply

Use `@MybatisTest` when you need a focused integration scope for mappers and closely related persistence components. Pick compatible dependencies, verify the active database, and load the right migrations, XMLs, and extensions.

Use rollback for routine CRUD checks, while separating commit, batch, cursor, and routing tests along real lifecycles. A slice is useful when small and faithful to the contract; when application wiring is what needs proving, widen test scope deliberately.