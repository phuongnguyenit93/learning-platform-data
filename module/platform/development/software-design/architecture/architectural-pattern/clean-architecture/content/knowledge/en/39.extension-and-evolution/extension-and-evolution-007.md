# Replacing Storage Technology or Integration Protocols with a Concrete Migration Plan

## 1. Technology changes require a data plan and rollback capability

An application may have relied on MySQL for years, or integrated a partner through an older REST API version. When storage technology or protocols must be replaced, swapping the adapter is only part of the job; the harder part is migrating data, preserving equivalent behavior, coordinating cutover, and protecting newly arriving data.

This case study uses migrating persistence from MySQL to PostgreSQL. The exact same principles apply when replacing REST with gRPC: keep internal contracts stable, add the new adapter, shift traffic under control, and verify compatibility.

In Clean Architecture, use cases depend on ports owned by the application. Both the old adapter and the new adapter implement that port; the Composition Root decides which implementation is active. Consequently, business policies never need to know the specific database or protocol.

This lesson belongs to the **Extension and Evolution** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module applies Clean Architecture to separate business policies from UI, databases, and frameworks under the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency tests.

## 2. Define boundaries before migrating

Suppose an order management system has a create-order use case. Before migration, the application uses a MySQL adapter; the goal is to switch to PostgreSQL without changing order creation rules.

The domain model contains no JDBC or ORM types:

```java
// domain/OrderId.java
package com.acme.orders.domain;

import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}
```

```java
// domain/Order.java
package com.acme.orders.domain;

import java.util.Objects;

public record Order(
    OrderId id,
    long amountMinor,
    String currency,
    long version
) {
    public Order {
        Objects.requireNonNull(id);
        Objects.requireNonNull(currency);
        if (amountMinor <= 0 || version < 1
                || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
    }
}
```

Application defines the port according to business needs:

```java
// application/port/out/OrderRepository.java
package com.acme.orders.application.port.out;

import com.acme.orders.domain.Order;
import com.acme.orders.domain.OrderId;
import java.util.Optional;

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

The use case depends solely on the port:

```java
// application/CreateOrder.java
package com.acme.orders.application;

import com.acme.orders.application.port.out.OrderRepository;
import com.acme.orders.domain.Order;
import java.util.Objects;

public final class CreateOrder {
    private final OrderRepository orders;

    public CreateOrder(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public Order execute(Order order) {
        orders.save(order);
        return order;
    }
}
```

In this example, `version` is the monotonically increasing version of the aggregate. When updating an order, application/domain must increment `version` within the same business operation. CDC uses `version` to detect stale or replayed events; do not rely on machine timestamps for version ordering because clocks can skew and two updates can share the same timestamp.

The port should express the semantics that must survive migration. If the existing repository provides transaction, optimistic locking, or uniqueness guarantees, document them explicitly in contracts and integration tests before swapping adapters.

## 3. Two adapters, one contract

Current MySQL adapter:

```java
// adapter/out/mysql/MySqlOrderRepositoryAdapter.java
package com.acme.orders.adapter.out.mysql;

import com.acme.orders.application.port.out.OrderRepository;
import com.acme.orders.domain.*;
import org.springframework.jdbc.core.JdbcTemplate;
import java.util.Optional;
import java.util.UUID;

public final class MySqlOrderRepositoryAdapter implements OrderRepository {
    private final JdbcTemplate jdbc;

    public MySqlOrderRepositoryAdapter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Order order) {
        jdbc.update(
            """
            INSERT INTO orders (id, amount_minor, currency, version)
            VALUES (?, ?, ?, ?)
            """,
            order.id().value().toString(),
            order.amountMinor(),
            order.currency(),
            order.version()
        );
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jdbc.query(
            "SELECT id, amount_minor, currency, version FROM orders WHERE id = ?",
            rs -> rs.next()
                ? Optional.of(new Order(
                    new OrderId(UUID.fromString(rs.getString("id"))),
                    rs.getLong("amount_minor"),
                    rs.getString("currency"),
                    rs.getLong("version")
                ))
                : Optional.empty(),
            id.value()
        );
    }
}
```

New PostgreSQL adapter implementing the exact same port:

```java
// adapter/out/postgres/PostgresOrderRepositoryAdapter.java
package com.acme.orders.adapter.out.postgres;

import com.acme.orders.application.port.out.OrderRepository;
import com.acme.orders.domain.*;
import org.springframework.jdbc.core.JdbcTemplate;
import java.util.Optional;
import java.util.UUID;

public final class PostgresOrderRepositoryAdapter implements OrderRepository {
    private final JdbcTemplate jdbc;

    public PostgresOrderRepositoryAdapter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Order order) {
        jdbc.update(
            """
            INSERT INTO orders (id, amount_minor, currency, version)
            VALUES (?, ?, ?, ?)
            """,
            order.id().value(),
            order.amountMinor(),
            order.currency(),
            order.version()
        );
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jdbc.query(
            "SELECT id, amount_minor, currency, version FROM orders WHERE id = ?",
            rs -> rs.next()
                ? Optional.of(new Order(
                    new OrderId(UUID.fromString(rs.getString("id"))),
                    rs.getLong("amount_minor"),
                    rs.getString("currency"),
                    rs.getLong("version")
                ))
                : Optional.empty(),
            id.value()
        );
    }
}
```

This is the minimal structure showing two adapters can substitute for one another; production adapters must also implement full transaction handling, updates, optimistic locking, timeouts, and error translation per the existing contract. Do not treat two classes implementing the same interface as sufficient proof of equivalent behavior.

The Composition Root chooses the adapter. Before cutover:

```java
OrderRepository repository = new MySqlOrderRepositoryAdapter(mysqlJdbc);
CreateOrder createOrder = new CreateOrder(repository);
```

After cutover:

```java
OrderRepository repository = new PostgresOrderRepositoryAdapter(postgresJdbc);
CreateOrder createOrder = new CreateOrder(repository);
```

The `CreateOrder` use case does not change. If you have to modify the use case merely because the SQL dialect, JDBC driver, or connection pool changed, persistence details have likely leaked across the boundary.

## 4. Plan for migrating MySQL to PostgreSQL

Use the **Expand – Migrate – Contract** strategy. The migration is broken into observable, pausable phases.

### Phase A — Survey and prepare

Before writing migrations:

- List relevant tables, indexes, unique constraints, foreign keys, triggers, stored procedures, and jobs.
- Identify data type differences: `DATETIME`/`TIMESTAMP WITH TIME ZONE`, `AUTO_INCREMENT`/sequences, collations, JSON, decimals, and booleans.
- Record baselines for row counts, storage size, query latency, transaction duration, error rates, and RPO/RTO targets.
- Determine which data can be backfilled, which data has TTLs, or which no longer needs retention.
- Define owners, cutover windows, stop criteria, and who holds authority to trigger rollback.

Normalize data semantics prior to migration. For instance, store absolute points in time as UTC/`Instant`; do not reinterpret an old `DATETIME` as UTC if the source data was actually local time. Monetary values should be stored in minor units or exact decimals, never converted through floating point.

### Phase B — Expand: prepare the target and compatibility

1. Create the PostgreSQL schema and corresponding indexes/constraints.
2. Add `version` or CDC-required metadata to the source if missing; deploy compatible writes so every update increments `version`.
3. Build the PostgreSQL adapter and run contract tests against the target database.
4. Configure CDC to read the MySQL binlog in row-based mode, storing offsets/checkpoints durably.
5. Prepare dashboards for replication lag, failed events, dead-letter queues, and data discrepancies.

During this phase, MySQL remains the authoritative data source. The application writes only to MySQL; do not implement two independent writes from the use case to both databases because one side may commit while the other fails.

### Phase C — Migrate: snapshot and replay changes

A typical flow:

1. Start CDC and record the starting watermark/offset `W0`.
2. Take a consistent snapshot of MySQL at the corresponding point.
3. Backfill the snapshot in partitions/chunks to limit load.
4. Transform rows to the PostgreSQL schema and upsert by primary key along with `version`.
5. Replay CDC from `W0` preserving ordering per aggregate.
6. Save checkpoints after batches write successfully; retries must be safe.

Example upsert in PostgreSQL:

```sql
INSERT INTO orders (id, amount_minor, currency, version)
VALUES (:id, :amount_minor, :currency, :version)
ON CONFLICT (id) DO UPDATE
SET amount_minor = EXCLUDED.amount_minor,
    currency = EXCLUDED.currency,
    version = EXCLUDED.version
WHERE orders.version < EXCLUDED.version;
```

This upsert allows replaying older events without overwriting newer versions. Consumers must handle non-updating outcomes: if the target already holds the same version with the same payload, it is a duplicate replay; if it has the same version with a different payload, route to an error queue for investigation; if the target has a higher version, the event arrived late and can be skipped per ordering rules.

If the source deletes records, represent deletes using tombstones/versions or an equivalent CDC mechanism. Simply ignoring deletes allows deleted records to resurrect during backfill/replay. If multiple changes occur for the same order, preserve ordering by aggregate ID; do not rely on global parallel processing order.

### Phase D — Verify: prove data and behavioral equivalence

Do not compare total row counts alone. Verify:

- Counts per table and partition.
- Checksums on normalized data, excluding meaningless columns like technical timestamps.
- Nullability, unique constraints, foreign keys, and orphan records.
- Monetary totals per currency, order statuses, and business invariants.
- Representative queries, pagination, sort order, and timezones.
- CDC lag at zero or below an acceptable threshold at cutover time.
- Shadow reads: execute queries against both sources and compare results while returning only MySQL results to users.

Shadow reads are appropriate only for safe read operations. Never invoke side-effecting commands twice just to compare outcomes.

### Phase E — Cutover: switch the authoritative source

A controlled cutover:

1. Announce the cutover window and pause or throttle write commands.
2. Record the final watermark `W1`; wait until CDC processes all changes up to `W1`.
3. Run final discrepancy checks and verify constraints.
4. Switch Composition Root/configuration so all reads and writes use PostgreSQL.
5. Run smoke tests: create, read, update, and query critical flows.
6. Monitor errors, latency, connection pools, locks, and replication/CDC during the stabilization window.
7. Keep MySQL in read-only mode for the planned rollback window.

After the switchover point, PostgreSQL is the authoritative source. Never allow some instances to write to MySQL while other instances write to PostgreSQL.

### Phase F — Contract: clean up the old path

Only after the rollback window closes and stability criteria are met:

- Stop CDC and retain necessary checkpoints/audit records.
- Remove the MySQL adapter, driver, credentials, and unused configuration.
- Drop transitional schemas/columns in a separate migration.
- Update runbooks, diagrams, and ADRs.
- Retain backups/archives per data retention policy.

Do not delete the old source immediately after shifting traffic; keep it long enough to investigate issues and recover as planned.

## 5. Rollback must account for post-cutover writes

Before cutover, rollback usually means halting migration and continuing on MySQL because the old source is still authoritative.

Once PostgreSQL accepts new writes, merely flipping configuration back to MySQL is **unsafe**: new orders or updates will not exist in MySQL.

Before deployment, explicitly choose one of these strategies:

- **Reverse replication:** during the rollback window, sync changes from PostgreSQL back to MySQL using controlled CDC/outbox.
- **Write freeze and reconcile:** stop writes, extract all changes after cutover, apply and verify them in MySQL, and only then switch back.
- **Forward-fix:** keep PostgreSQL as the authoritative source, fix the bug in the adapter/schema, and roll forward.

If neither reverse replication nor a tested reconciliation procedure exists, state explicitly that rolling back after new writes requires downtime and may not be feasible within RTO. Never claim "we can roll back with a feature flag" if data is not synced back.

## 6. Testing adapters against the same contract

Share a contract test suite to verify MySQL and PostgreSQL enforce the same semantics. Each adapter runs the suite against its own target database:

```java
import com.acme.orders.application.port.out.OrderRepository;
import com.acme.orders.domain.*;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

abstract class OrderRepositoryContractTest {
    protected abstract OrderRepository repository();
    protected abstract void resetDatabase();

    @BeforeEach
    void reset() {
        resetDatabase();
    }

    @Test
    void savesAndReadsOrder() {
        var order = new Order(
            new OrderId(UUID.fromString(
                "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
            )),
            1250,
            "USD",
            1
        );

        repository().save(order);

        assertEquals(
            Optional.of(order),
            repository().findById(order.id())
        );
    }

    @Test
    void returnsEmptyForUnknownOrder() {
        var missing = new OrderId(UUID.fromString(
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        ));

        assertTrue(repository().findById(missing).isEmpty());
    }
}
```

Concrete test classes provide an adapter wired to a test database/container:

```java
import com.acme.orders.application.port.out.OrderRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class PostgresOrderRepositoryContractTest
        extends OrderRepositoryContractTest {
    @Autowired
    private JdbcTemplate jdbc;

    @Override
    protected OrderRepository repository() {
        return new PostgresOrderRepositoryAdapter(jdbc);
    }

    @Override
    protected void resetDatabase() {
        jdbc.update("DELETE FROM orders");
    }
}
```

The Spring test context must be configured to use a PostgreSQL test container; never run tests against a production database. Create an equivalent class for MySQL. A real contract suite must also cover updates/version conflicts, unique constraints, transaction rollbacks, timestamps, and precision.

## 7. Testing replay and use cases

CDC consumers must be idempotent. A small fake target can maintain the latest version of each order:

```java
import java.util.HashMap;
import java.util.Map;

record OrderChange(
    String orderId,
    long version,
    long amountMinor,
    String currency,
    boolean deleted
) {}

final class InMemoryVersionedOrderWriter {
    private final Map<String, OrderChange> rows = new HashMap<>();

    void apply(OrderChange change) {
        var current = rows.get(change.orderId());
        if (current == null || change.version() > current.version()) {
            rows.put(change.orderId(), change);
        }
    }

    int countById(String id) {
        return rows.containsKey(id) && !rows.get(id).deleted() ? 1 : 0;
    }

    long versionOf(String id) {
        return rows.get(id).version();
    }
}
```

Test replaying the same event twice and late arrival of an older event:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class VersionedReplayTest {
    @Test
    void replayingSameChangeTwiceDoesNotDuplicateOrder() {
        var target = new InMemoryVersionedOrderWriter();
        var change = new OrderChange("order-42", 3, 1250, "USD", false);

        target.apply(change);
        target.apply(change);

        assertEquals(1, target.countById("order-42"));
        assertEquals(3, target.versionOf("order-42"));
    }

    @Test
    void olderChangeDoesNotOverwriteNewerVersion() {
        var target = new InMemoryVersionedOrderWriter();
        target.apply(new OrderChange("order-42", 4, 1500, "USD", false));
        target.apply(new OrderChange("order-42", 3, 1250, "USD", false));

        assertEquals(4, target.versionOf("order-42"));
        assertEquals(1, target.countById("order-42"));
    }

    @Test
    void deleteTombstoneIsNotUndoneByOlderSnapshot() {
        var target = new InMemoryVersionedOrderWriter();
        target.apply(new OrderChange("order-42", 5, 1500, "USD", true));
        target.apply(new OrderChange("order-42", 4, 1500, "USD", false));

        assertEquals(0, target.countById("order-42"));
        assertEquals(5, target.versionOf("order-42"));
    }
}
```

The fake above illustrates ordering rules; production consumers also need durable checkpoints, retries, dead-letter handling, and handling for same-version differing-payload conflicts. Same-version differing-payload cases must raise an error, never silently overwrite.

Use case tests continue using fake repositories:

```java
import com.acme.orders.application.CreateOrder;
import com.acme.orders.application.port.out.OrderRepository;
import com.acme.orders.domain.*;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CreateOrderTest {
    @Test
    void createOrderUsesApplicationPort() {
        var saved = new AtomicReference<Order>();
        OrderRepository repository = new OrderRepository() {
            @Override
            public void save(Order order) {
                saved.set(order);
            }

            @Override
            public Optional<Order> findById(OrderId id) {
                return Optional.ofNullable(saved.get());
            }
        };
        var useCase = new CreateOrder(repository);
        var order = new Order(
            new OrderId(UUID.fromString(
                "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
            )),
            1250,
            "USD",
            1
        );

        var result = useCase.execute(order);

        assertEquals(order, result);
        assertEquals(Optional.of(order), repository.findById(order.id()));
    }
}
```

Use case tests do not change between MySQL and PostgreSQL. Contract tests verify adapters; integration/migration tests verify CDC, schemas, constraints, and data; architecture tests protect dependency direction. Never substitute one test type for another.

## 8. Protecting the Dependency Rule with architecture tests

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme.orders",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class PersistenceDependencyTest {
    @ArchTest
    static final ArchRule application_does_not_depend_on_database_adapters =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..adapter.out.mysql..",
                "..adapter.out.postgres..",
                "org.springframework.jdbc.."
            );
}
```

After cutover, application still does not need to import the PostgreSQL adapter. The Composition Root chooses the implementation. Architecture tests prevent future changes from pulling JDBC or adapter packages back into use cases.

## 9. When replacing an integration protocol instead of a database

The same approach applies to replacing REST API v1 with gRPC v2:

1. Keep the internal output port, such as `FraudCheckGateway`.
2. Write a gRPC adapter translating requests/responses, deadlines, metadata, authentication, and error statuses to the internal contract.
3. Run contract tests for both REST and gRPC adapters with the same set of business cases.
4. Deploy consumers able to invoke the old or new protocol via Composition Root configuration.
5. For read-only requests, shadow calls and compare normalized responses. For commands, never send twice without an idempotency contract.
6. Shift traffic by cohort/percentage while monitoring timeouts, latency, error codes, and indeterminate outcomes.
7. Remove the REST adapter only after legacy consumers stop and the rollback window closes.

A new protocol often differs in semantics, not just serialization. Verify timeouts/deadlines, retries, ordering, idempotency, authentication, pagination, error mapping, and schema compatibility. If the internal contract cannot represent a new capability, modifying the port is an intentional application decision; do not let gRPC types leak directly into the domain.

## 10. Migration checklist

- [ ] Internal ports are stable and contain no types from the old or new technology.
- [ ] Contract tests run against both the old and new adapters.
- [ ] The target schema has equivalent constraints, indexes, and data types.
- [ ] Snapshot watermarks and CDC checkpoints are stored durably.
- [ ] Chunked backfill supports retries and idempotency.
- [ ] Updates are ordered per aggregate/version; deletes use tombstones.
- [ ] Counts, checksums, and business invariants are compared.
- [ ] Shadow reads cause no duplicate side effects.
- [ ] Cutover includes a write barrier, final verification, and smoke tests.
- [ ] Post-cutover rollback has reverse sync/reconciliation or is documented as infeasible.
- [ ] The old source is removed only after the rollback window ends.
- [ ] The Composition Root selects the adapter; application does not depend on database/protocol SDKs.

**Conclusion:** Replacing storage or integration protocols is a multi-stage migration, not merely swapping a driver or endpoint. Keep internal ports stable, add the new adapter, migrate data and traffic using a checkpointed plan, verify equivalence, and define rollback around actual writes committed. Once complete, remove the old adapter and uphold the Dependency Rule so the next change stays small in scope.
