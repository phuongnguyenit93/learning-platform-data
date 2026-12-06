# Completing Integration Tests, Measurements, and Diagnostic Runbooks

A MyBatis module is not complete merely because a mapper works in a single manual call. You must prove that parameters and mappings are accurate, transactions preserve invariants under failure, performance is measured on a representative workload, and operators have concrete steps to investigate when runtime behavior diverges from expectations.

This exercise belongs to the **Integrated Practice** chapter of the **MYBATIS** module. The goal is to package three artifacts for a Java/Spring Boot service: integration tests, a measurement report, and a diagnostic runbook. The exercise uses an order-placement/stock-deduction workflow as a running example; the same structure applies to other modules.

## 1. Defining the Contract Before Writing More Tests

Assume the service exposes:

```java
OrderReceipt placeOrder(long trustedTenantId, PlaceOrderCommand command);
```

where `command` carries products, quantities, and unit prices determined by business logic. Workflow:

1. Create the order header and obtain its generated id.
2. Deduct stock conditionally on sufficient availability.
3. Insert the order lines.
4. Insert the stock-change audit records.
5. Complete everything inside one Spring-managed local transaction.

Corresponding tables:

| Table | Key fields used in this exercise |
| --- | --- |
| `inventory` | `tenant_id`, `product_id`, `available` |
| `purchase_order` | `id`, `tenant_id`, `total`, `status` |
| `order_line` | `tenant_id`, `order_id`, `line_no`, `product_id`, `quantity`, `unit_price` |
| `inventory_change` | `tenant_id`, `order_id`, `product_id`, `delta` |

The schema must have appropriate keys and constraints: non-negative stock, positive quantities, tenant/order relationships, and line identity. Project migrations are the authoritative schema definition for testing.

Failure contract: if any product has insufficient stock, the service throws the unchecked `InsufficientStockException` and the entire transaction rolls back. Every operation is scoped to a trusted tenant.

If the implementation follows a different contract, document it explicitly and test against that contract; never adjust test expectations just to mask undecided behavior.

## 2. Evidence Matrix

| Category | What to prove | Appropriate evidence |
| --- | --- | --- |
| Configuration loading | Right mappers, resultMaps, plugins, TypeHandlers | Context startup and inspection of key statement ids |
| Parameters | Consistent `@Param` and property paths | Queries with representative inputs |
| Mapping | Correct columns, types, nulls, and relation graph | DTO comparison against fixture data |
| Transactions | Multiple SQL statements commit/roll back together | Database reads from an independent scope |
| Dynamic SQL | Branch combinations yield valid SQL and results | Branch matrix + database tests |
| Performance | Query count, payload, and latency within budget | Measurements with manifest and workload |
| Diagnostics | Failures correlate to operations and root causes | Redacted sample logs/traces |
| Operations | Able to verify what an instance is actually running | Runtime config summary and smoke test |

Unit tests remain valuable for validation, normalization, and DTO assembly algorithms. However, mocked mappers cannot prove XML parses cleanly, SQL matches dialect, or real rollback takes effect.

## 3. What Must the Integration Environment Match?

Use a database matching the target engine, schema/migrations, and JDBC driver. An embedded database with different syntax or semantics may fail to verify identities, timestamp types, locking, and update counts accurately.

You can use a containerized database or a dedicated test environment. Specific provisioning depends on the project, but record:

- Database and JDBC driver versions.
- MyBatis, MyBatis-Spring, and Java versions.
- Migration version.
- Datasource, transaction manager, and executor type.
- Relevant Mapper XMLs, TypeHandlers, and plugins.
- Test dataset/seed.

Never let an integration profile silently point at a production database. Verify the effective datasource/factory and target label before running write tests.

Test data should be synthetic, isolated per run/test, and cleanly removable. Background tasks, emails, payments, or webhooks must route to safe test sinks if present in the application.

## 4. Transaction Tests Must Observe from Outside the Write Scope

An outer `@Transactional` on a test can cause the service to join the test transaction and delay real commit until after the method returns. Rollback at the end of the test can also mask misaligned production boundaries.

For service commit/rollback verification:

```text
seed fixture in a separate scope
  -> invoke real Spring service bean
  -> wait for call to return or throw
  -> read back from an independent scope
  -> assert invariants
```

Never treat an object held by the mapper, local cache, or a non-null id as proof of commit. Inspect database state outside the boundary owned by the service.

If tests intentionally use `TransactionTemplate`, clearly separate the setup scope, business scope, and verification scope so they do not accidentally collapse into a single transaction.

## 5. Example Integration Test for Success and Rollback

The example uses JUnit 5, AssertJ, Spring Boot Test, and `JdbcTemplate`. `OrderService`, `PlaceOrderCommand`, `OrderItem`, `OrderReceipt`, and `InsufficientStockException` are the business API implemented per the contract at the start. `PlaceOrderCommand` takes `List<OrderItem>`; each item takes product id, quantity, and `BigDecimal` unit price.

Test without an outer transaction annotation:

```java
@SpringBootTest
@ActiveProfiles("integration")
class OrderServiceIntegrationTest {
    private static final AtomicLong TENANTS = new AtomicLong(100_000L);

    @Autowired
    private OrderService orderService;

    @Autowired
    private JdbcTemplate jdbc;

    private long tenantId;

    @BeforeEach
    void allocateTenant() {
        tenantId = TENANTS.incrementAndGet();
    }

    @AfterEach
    void cleanTenant() {
        jdbc.update("DELETE FROM inventory_change WHERE tenant_id = ?", tenantId);
        jdbc.update("DELETE FROM order_line WHERE tenant_id = ?", tenantId);
        jdbc.update("DELETE FROM purchase_order WHERE tenant_id = ?", tenantId);
        jdbc.update("DELETE FROM inventory WHERE tenant_id = ?", tenantId);
    }

    @Test
    void commitsAllEffects() {
        seedInventory(101L, 10);
        seedInventory(202L, 8);

        OrderReceipt receipt = orderService.placeOrder(
            tenantId, commandForTwoProducts()
        );

        assertThat(receipt.orderId()).isPositive();
        assertThat(receipt.total()).isEqualByComparingTo("80.00");
        assertThat(available(101L)).isEqualTo(8);
        assertThat(available(202L)).isEqualTo(5);

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_order WHERE tenant_id = ?",
            Long.class, tenantId
        );
        Long lineCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM order_line WHERE tenant_id = ?",
            Long.class, tenantId
        );
        Long changeCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM inventory_change WHERE tenant_id = ?",
            Long.class, tenantId
        );
        assertThat(orderCount).isEqualTo(1L);
        assertThat(lineCount).isEqualTo(2L);
        assertThat(changeCount).isEqualTo(2L);
    }

    @Test
    void rollsBackEarlierEffectsWhenSecondProductHasInsufficientStock() {
        seedInventory(101L, 10);
        seedInventory(202L, 1);

        assertThatThrownBy(() -> orderService.placeOrder(
            tenantId, commandForTwoProducts()
        )).isInstanceOf(InsufficientStockException.class);

        assertThat(available(101L)).isEqualTo(10);
        assertThat(available(202L)).isEqualTo(1);
        assertThat(jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_order WHERE tenant_id = ?",
            Long.class, tenantId
        )).isZero();
        assertThat(jdbc.queryForObject(
            "SELECT COUNT(*) FROM order_line WHERE tenant_id = ?",
            Long.class, tenantId
        )).isZero();
        assertThat(jdbc.queryForObject(
            "SELECT COUNT(*) FROM inventory_change WHERE tenant_id = ?",
            Long.class, tenantId
        )).isZero();
    }

    private void seedInventory(long productId, int available) {
        jdbc.update(
            "INSERT INTO inventory (tenant_id, product_id, available) "
                + "VALUES (?, ?, ?)",
            tenantId, productId, available
        );
    }

    private int available(long productId) {
        return jdbc.queryForObject(
            "SELECT available FROM inventory "
                + "WHERE tenant_id = ? AND product_id = ?",
            Integer.class, tenantId, productId
        );
    }

    private PlaceOrderCommand commandForTwoProducts() {
        return new PlaceOrderCommand(List.of(
            new OrderItem(101L, 2, new BigDecimal("10.00")),
            new OrderItem(202L, 3, new BigDecimal("20.00"))
        ));
    }
}
```

Corresponding imports include `AtomicLong`, `List`, `BigDecimal`, JUnit/Spring annotations, `JdbcTemplate`, and AssertJ static assertions. The example assumes a dedicated test database per run; tenant allocation via `AtomicLong` only isolates within the same JVM, not across multiple CI jobs sharing one database.

The service must process products in deterministic order so the second-product failure genuinely happens after partial initial writes. If the contract does not guarantee such ordering, construct a controlled late-failure point in the fixture/test to prove rollback after prior writes.

Count assertions are a starting point. Add assertions checking individual lines, deltas, total, status, and order id so miswritten data is not missed just because row counts match.

## 6. Adding Mapper and Data-Type Tests

Beyond the business workflow above, verify key MyBatis contracts:

### Parameters and resultMaps

- Single bean, multiple `@Param`s, and nested paths if used by mappers.
- Underscored column names map to the right properties per result map.
- Valid nulls, 0 values, and empty strings preserve distinct meanings.
- Enums/JSON/timestamps with TypeHandlers tested with representative values.
- Generated keys match the exact record, not merely non-null.

### Dynamic SQL

- No optional conditions, first branch only, later branch only, and branch combinations.
- Null, empty, single-element, and multi-element collections per contract.
- UPDATE with no changed fields if the API supports partial updates.
- All `<include>` sites preserve aliases, commas, and joins.
- Ordering and pagination do not truncate collections during JOINs.

You can inspect `BoundSql` to check structure, though that neither executes JDBC nor fully validates dialect/schema/TypeHandlers. Select integration cases must run against the target database.

Do not write assertions brittle to every whitespace character in SQL when what matters is predicates, placeholder counts, or results. Format-coupled tests hinder refactoring without improving reliability.

## 7. Testing Errors and Resources by Actual Mechanism

| Mechanism | Required cases |
| --- | --- |
| Transactions | Failure after several successful SQLs; checked/unchecked per rollback rules |
| Batch | Mid-group failure, flush distinct from commit, generated keys after flush |
| Cursor | Full iteration, early break, consumer exception, resource closing |
| Lazy loading | When queries fire; whether DTOs outside the service trigger queries |
| Cache | Cold/warm cache, invalidation, and read-after-write per contract |
| Multiple datasources | Mappers bound to right factory and transaction manager |
| Concurrency | Concurrent updates, locks, versions, or guard predicates |

Do not try to test every framework combination if the project does not use them. Focus on mechanisms actually participating in the use case and risks with clear evidence or impact.

An indeterminate commit failure where the response is lost must be separated from a confirmed rollback. If the system retries write jobs, test idempotency keys and reconciliation rather than merely testing "retry calls the method again".

## 8. Creating a Performance Measurement Manifest

A measurement report must record enough detail for someone else to reproduce it:

```text
Build: immutable artifact identifier
Runtime: Java, MyBatis, driver, database
Configuration: executor, pool, timeouts, relevant plugins
Dataset: generator/version/seed, scale, and distribution
Workload: use case, read/write ratio, concurrency/rate
Boundary: start and end timestamps of each measurement
Warm-up/cache: preparation steps and state to account for
Samples: sample count, duration, errors, and aggregated raw metrics
```

Synthetic data must preserve key characteristics such as skewed tenants, status ratios, large collections, and row widths. Matching total row count alone is not enough for query plans and mapping costs to match.

Never use real user data simply for convenience in generating volume. If real source data is genuinely needed, minimize and transform it per policy, and govern logs, dumps, traces, and output artifacts as well.

## 9. Measuring the Full Scope of Work

Minimum measurements per use case:

| Subject | What to measure |
| --- | --- |
| API/job | Completion latency, throughput, error rate |
| Mapper/JDBC | Execution count, duration, SQL shape |
| Pool | Connection wait time, active/pending, hold time |
| Results | Row/column counts, object count, response size |
| Java | Allocation/GC or CPU profiles when explanation is needed |
| Database | Execution plans, rows processed, I/O/lock/wait when relevant |

Understand measurement boundaries:

- A mapper timer may include pool wait, execution, and result mapping.
- JDBC execute may not have fetched all rows yet.
- Cursors must be measured across consumption, not just cursor creation.
- Batches must include flush and commit, not only the enqueue loop.
- Lazy loading may run during post-service serialization.
- Cache hits do not correspond to SQL executed on the database.

Never sum parent timers with child timers or sum percentiles to derive whole-request percentiles. Keep representative traces to explain execution paths and aggregated metrics to track trends.

## 10. Setting Performance Criteria Before Reading Results

Criteria should tie to the workload, for example:

```text
Given the defined dataset and load level:
- query count does not grow linearly with page elements when grouping is required;
- latency and error rate remain within use-case targets;
- no sustained upward trend in pending pool waiters;
- memory stays within budget without growing across iterations due to retained results;
- data correctness remains intact.
```

Specific numeric thresholds are chosen by the project from requirements and capacity, never taken as universal constants for every MyBatis mapper.

Compare before/after on identical data, inputs, load, logging, and transaction boundaries. Changing executor, SQL, commit size, and driver simultaneously makes it hard to isolate what caused an improvement.

If measurements were taken on a single machine, dataset, or load level, state those limits explicitly. Never turn a local benchmark into a production guarantee without proper validation.

## 11. Short, Evidence-Backed Report Template

A report can follow this structure:

```text
Problem:
  Which use case, impact, and triggering conditions.

Contract:
  Required outputs, tenant scope, transactions, and pagination.

Method:
  Manifest, workload, measurement points, and limitations.

Results:
  Sample count, p50/p95, throughput, errors, query count, measured data/memory.

Explanation:
  Which traces/plans/profiles support each conclusion.

Decision:
  Chosen change, trade-offs, and scope of applicability.
```

Never fill fabricated numbers just to make tables look complete. If bytes transferred or retained heap were not measured, state "not measured" and draw no conclusions from those quantities.

Result tables should distinguish observed facts from explanatory hypotheses. For instance, "JDBC execution count dropped" is an observation; "network was the primary bottleneck" requires additional timing/network evidence.

## 12. Writing Symptom-Driven Diagnostic Runbooks

Runbooks should lead to concrete verification actions:

| Symptom | Evidence to collect | Check first |
| --- | --- | --- |
| Statement not found | Full id, factory, packaged resources | Namespace/id, mapperLocations, scan |
| Missing getter/parameter | Property, runtime class, method signature | `@Param`, bean paths, and SQL branches |
| Value fails to map | Column/property/type/cause | ResultMap, setter/constructor, TypeHandler |
| SQL fails only for some inputs | Final SQL, branch state | WHERE/SET/IN, includes, aliases, dialect |
| Queries repeat per element | Count per trace and page size | Nested select, mapper loops, lazy loading |
| Waiting for connections | Pool wait, active/pending, hold time | Long transactions, server capacity, leaks |
| Error at flush/commit | Phase, batch group, JDBC cause | Counts/next exception, transaction outcome |
| Inconsistency across replicas | Build and runtime summary | Config source, artifact, datasource binding |

Each entry should state who or which tool can gather the evidence, where to look, and what cannot yet be concluded. Never write just "check logs" or "try restarting".

Restarting can destroy state needed for investigation or mask symptoms temporarily without explaining the root cause. If operational recovery procedures apply, capture minimum evidence first and verify afterward.

## 13. Reading Exception Chains in the Runbook

An exception may traverse Spring, MyBatis, and JDBC. The runbook should remind operators to:

- Read the outer wrapper for business context and statement id.
- Follow `getCause()` to locate the failing mechanism.
- Check `SQLException.getNextException()` for JDBC/batch errors.
- Inspect suppressed exceptions to spot close/rollback errors without assuming they are the primary cause.
- Capture SQLState/vendor codes when available, not just the outermost exception class name.

Error messages can contain real data. The runbook must direct operators to collect appropriately scoped records, keeping trace ids and error codes without copying arbitrary payloads.

When wrapping exceptions in application code, preserve `cause`. When logging, never log only `getMessage()` and discard stack traces and causal chains.

## 14. Post-Deployment Verification

Handover packages should include a small smoke check:

1. Verify the build/artifact on target instances.
2. Check key factories, datasources, templates, and transaction managers.
3. Verify required statements, result maps, handlers, and plugins.
4. Confirm database/schema/migration compatibility.
5. Run a canary query representative of parameters and mapping.
6. Monitor latency, errors, pool metrics, and queries during the post-deploy window.

`SELECT 1` only proves one trivial execution path. It does not verify business XML, table permissions, or TypeHandlers.

Never run test writes against production data assuming rollback guarantees zero side effects. If a write canary is needed, it must be a dedicated procedure with designed test data, permissions, scope, and reconciliation.

## 15. Deliverable Bundle for Handoff

Complete these deliverables within the existing project layout:

- Repeatable integration tests and fixtures/generators.
- Environment, data, and measurement manifest.
- Results report with real measurements and stated limits.
- Symptom-driven runbook with redacted sample logs/traces.
- Runtime configuration inventory and post-deploy smoke checks.

There is no need to scatter loose documents if the repository already has standard locations. The goal is for someone else to locate, reproduce, and understand the scope of evidence.

Ensure test artifacts, dumps, and logs retain no out-of-policy data. Cleaning up test resources and tasks is part of finishing the work.

## 16. Practice Module Completion Checklist

1. Tests execute through real mappers and a test database, not only mocks.
2. Parameter contracts, result maps, data types, and dynamic SQL have representative cases.
3. Commit/rollback are verified outside the write scope, including late-failure paths.
4. Actively used mechanisms like batch/cursor/cache have lifecycle tests.
5. Measurements document workload, cache/warm-up, boundaries, and sample counts.
6. Performance conclusions connect query counts, data volume, and end-to-end latency.
7. Runbooks map symptoms to concrete evidence and inspection steps.
8. Post-deploy checks verify active configuration and canary behavior.

A well-engineered MyBatis data-access layer contains more than valid SQL. It carries proof of correctness, explainable measurements, and concrete diagnostic guidance when environments, data, or load change.
