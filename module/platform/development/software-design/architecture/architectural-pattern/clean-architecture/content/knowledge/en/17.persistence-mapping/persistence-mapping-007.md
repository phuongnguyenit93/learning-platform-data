# Managing Schema Changes and Storage Adapter Compatibility

## 1. Why Can Database Changes Disrupt Application Policy?

A sales system stores the recipient's name in a `customer_name` column. Over time, the business requires renaming it to `recipient_name` to distinguish the recipient from the account holder. A development team might think this is just a column rename:

```sql
ALTER TABLE orders RENAME COLUMN customer_name TO recipient_name;
```

If running application instances still query `customer_name`, order read requests will fail immediately after the migration. During a rolling update, multiple old instances may still serve traffic while new instances roll out. A migration valid for the new version is **not necessarily compatible with older versions still running**.

Schema changes can also affect:

- Historical data that has not been converted or contains invalid values.
- New columns with a `NOT NULL` constraint while old records lack values.
- New enums/statuses that old adapters cannot parse.
- Changes in money types, precision, timezones, or storage units.
- Indexes, foreign keys, or constraints slowing down or breaking writes.
- Application rollback capability once the new version has written under the new schema.

In **Clean Architecture**, the database is an outer-layer detail. The **persistence adapter** translates between the storage schema and the domain model; domain and use cases should not depend on table names, column names, ORM entities, or driver types. Therefore, schema changes should typically be handled at the adapter and migration pipeline so business policy continues operating under a stable contract.

This lesson belongs to the **Persistence Mapping** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module aims to separate business policy from UI, databases, and frameworks under the **Dependency Rule**, designing entities, use cases, boundaries, adapters, composition roots, and dependency tests so systems remain easier to change.

**After this lesson, you will be able to:**

1. Distinguish schema changes from domain model and use case contract changes.
2. Design migrations in **expand – migrate – contract** phases when multiple application versions run concurrently.
3. Maintain read/write compatibility during rolling deployments.
4. Plan backfills, data verification, rollbacks, and when to drop old columns.
5. Write clear adapter mappings without leaking ORM/SQL types into the domain.
6. Design unit tests, integration tests, migration tests, and compatibility matrix checks.

## 2. Schema Is a Storage Contract, Not the Domain Model

A database schema describes **how data is stored and constrained in a specific technology**. A domain model describes **business concepts and rules**. The two models may look similar on some fields, yet need not share identical structures.

For example, the domain may express:

```java
// Domain model: no JPA annotations or SQL column names.
public record RecipientName(String value) {
    public RecipientName {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid recipient name");
        }
        value = value.strip();
    }
}

public record Order(String id, RecipientName recipientName) {}
```

In the database, that data may be stored as:

```sql
CREATE TABLE orders (
    id VARCHAR(40) PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL
);
```

The domain calls the concept `RecipientName`, while the old schema names the column `customer_name`. The persistence adapter is responsible for mapping between the two representations.

### 2.1. Four Contract Layers to Distinguish

| Contract | Owner | Example | Reason to Change |
| --- | --- | --- | --- |
| **Domain model** | Domain | `Order`, `RecipientName` | Business rules and ubiquitous language |
| **Application port** | Application or domain per need | `OrderRepository.load(id)` | What use cases need from persistence |
| **Persistence mapping** | Persistence adapter | `customer_name` → `RecipientName` | Schema, ORM, driver, storage types |
| **Database schema** | Storage/database boundary | Columns, indexes, constraints, migrations | Performance, storage, data evolution |

**Renaming a column does not automatically mean changing the domain.** If the business concept is still the recipient's name, the adapter can simply map the new column into `RecipientName`.

### 2.2. Dependency Direction per the Dependency Rule

```mermaid
flowchart TB
    subgraph Inner["Inner Policies"]
      DOMAIN["Domain: Order / RecipientName"]
      APP["Application: OrderReader port / use case"]
    end
    subgraph Outer["Outer Details"]
      ADAPTER["Persistence adapter + Mapper"]
      DB["Database schema / SQL / ORM"]
      MIG["Migration scripts"]
    end
    APP --> DOMAIN
    ADAPTER -.->|"implements port"| APP
    ADAPTER --> DOMAIN
    ADAPTER --> DB
    MIG --> DB
```

Application defines read/write needs; the persistence adapter implements the port, maps data, and communicates with the database. Migration scripts alter the schema on the storage side. **Domain does not import migration tools, JDBC, JPA, or column names.**

If using JPA, you may have an `OrderJpaEntity` with `@Column(name = "recipient_name")` inside the adapter. Do not assume an `@Entity`-annotated class is the domain entity; that is a mapping choice to evaluate against dependency direction.

## 3. Types of Schema Changes and Compatibility Risks

Not all changes carry the same risk level.

| Change | Example | Primary Risk | Approach to Consider |
| --- | --- | --- | --- |
| Add nullable column | Add `recipient_name` | Old code may ignore it; new code must handle null | Add first, deploy compatible code, backfill |
| Add column with default | `currency_code DEFAULT 'VND'` | Default may be wrong for some records; DDL cost depends on DB | Confirm legacy data meaning, check engine behavior |
| Rename column | `customer_name` → `recipient_name` | Old version can no longer find column | Expand/dual-write/backfill/switch-read/contract |
| Change data type | `VARCHAR` → `UUID` | Parse failures, data loss, or truncation | Add new column, controlled conversion, verify |
| Split/merge fields | `full_name` → `first_name` + `last_name` | Cannot reliably reconstruct from legacy data | Conversion rules, unparseable data handling, keep snapshot |
| Change nullability | nullable → `NOT NULL` | Old records and old writers supply no value | Backfill, verify, update writers, add constraint |
| Add enum/status | Add `REFUNDED` | Old adapter may fail parsing enum | Reader compatibility, versioned rollout |
| Drop column/table | Drop `customer_name` | Breaks rollbacks and old readers | Contract only after zero old consumers remain |
| Change key/index | Change primary key or unique key | Reference impact, concurrent writes, performance | Data migration plan and integrity checks |

### 3.1. Usually Compatible vs Incompatible Changes

A change is **backward compatible** when old code/consumers continue working against the new schema or data per defined contracts. It is **forward compatible** when new code/consumers can operate against the old schema or data within supported bounds.

Both concepts always apply to **specific version pairs**:

- An old adapter reading a schema with an added nullable column can usually keep working if it avoids `SELECT *` and is not blocked by new constraints on writes.
- A new adapter reading an old schema fails if it queries a new column that has not been created yet.
- An old adapter reading a new status code may throw if it uses `Enum.valueOf` without a defined fallback.
- A new schema may still accept writes from an old writer if new columns have defaults or remain nullable; that does not guarantee business-valid values are filled in.

**There is no universal rule that adding a column is always safe.** Triggers, views, stored procedures, ORM schema validation, `SELECT *`, constraints, and other apps sharing the database can all be affected.

### 3.2. Technical Compatibility vs Business Correctness

A migration can run cleanly and execute every SQL statement, yet still leave the data wrong. For example:

- `recipient_name` is backfilled from `customer_name`, when the old column actually held account names rather than recipients.
- All historical orders get `currency_code = 'VND'` even though some orders stored foreign currencies.
- Timestamps are converted from local time to UTC without knowing the source timezone.
- Unknown status codes are mapped by default to `DRAFT`.

Therefore, migration validation must cover **data semantics**: identify sources, units, conversion rules, unconvertible records, and exception handling. "DDL succeeded" is only part of correctness.

## 4. Expand – Migrate – Contract: Evolving Schemas Safely

Under rolling deployments, multiple application versions run concurrently. The **expand – migrate – contract** pattern breaks a large change into small steps so schema and code stay compatible throughout transition.

We use the column rename `customer_name` to `recipient_name`. Assumptions:

- Old version reads/writes `customer_name`.
- New version needs to read/write `recipient_name`.
- Both columns represent the same concept during transition.
- The app runs multiple instances with staggered rollouts.

### 4.1. Progression Diagram

```mermaid
flowchart LR
    A["1. Expand schema<br/>Add nullable recipient_name"] --> B["2. Deploy compatible adapter<br/>Read customer_name<br/>Write both columns"]
    B --> C["3. Drain old version<br/>No old writers remain"]
    C --> D["4. Backfill<br/>customer_name → recipient_name"]
    D --> E["5. Switch read<br/>Read recipient_name<br/>Still write both"]
    E --> F["6. Drain adapters reading old column"]
    F --> G["7. Contract<br/>Stop writing and drop customer_name"]
```

Advance each step only once **the transition precondition is verified**. Never run a rename/drop script at the start of a rollout while old instances can still access the schema.

### 4.2. Phase 1 — Expand: Add New Structure, Keep Old Structure

Add the new column without dropping the old one:

```sql
-- V001__add_recipient_name.sql
ALTER TABLE orders
    ADD COLUMN recipient_name VARCHAR(200) NULL;
```

At this stage:

- Old code keeps reading/writing `customer_name`.
- New code must not yet assume `recipient_name` is populated.
- The schema holds both columns, so compatible adapters can write both.
- The migration must not enforce `NOT NULL` immediately while old writers are unaware of the new column.

Evaluate actual DDL against the database engine: adding columns, defaults, indexes, or constraints can hold locks or rewrite tables. For large tables, check online/concurrent execution options and engine lock limits.

### 4.3. Phase 2 — Deploy Compatible Adapter

Deploy an intermediate application version that **writes both columns while still reading the old column**:

```sql
UPDATE orders
SET customer_name = ?,
    recipient_name = ?
WHERE id = ?;
```

Why not switch reads to the new column yet? During a rolling deployment, an old instance may still write `customer_name` without knowing `recipient_name`. If the new adapter reads the new column meanwhile, it can see stale or null values.

This order achieves:

1. New instances write both columns simultaneously.
2. Old instances still write the old column.
3. All instances keep reading the old column during the mixed phase, so writes from old instances remain visible.
4. Only after draining all old writers can the new column be trusted as the read source.

Dual-writes within the same database should occur inside **one transaction** so the two columns cannot diverge if one command fails. If writing across two independent systems, a single local transaction cannot guarantee both; design an outbox/saga or matching sync mechanism.

### 4.4. Phase 3 — Drain Old Versions and Verify Writers

Before backfilling or switching reads:

- Confirm all old instances have stopped receiving traffic and no old workers/jobs are running.
- Check other consumers, batch jobs, admin scripts, and services that might write `customer_name`.
- Monitor metrics/telemetry by application version and write errors.
- Never rely solely on "deployment reported success"; verify zero incompatible writers remain.

If an old nightly batch job still runs, finishing the web rollout is **not yet sufficient** to switch the read source. Writer inventory is a mandatory part of safe migrations.

### 4.5. Phase 4 — Backfill Legacy Data

Once writers that only update the old column are gone, copy historical data to the new column. For small tables, a single statement may work:

```sql
UPDATE orders
SET recipient_name = customer_name
WHERE recipient_name IS NULL;
```

The `IS NULL` predicate makes the operation safe to rerun without overwriting fresh values already written to the target column. However, that works only when `NULL` genuinely means "not yet backfilled" and source values are always valid.

For large tables, backfill in batches/key ranges:

```sql
-- Pseudocode SQL; pagination/key syntax depends on database.
UPDATE orders
SET recipient_name = customer_name
WHERE id > :last_id
  AND id <= :batch_end
  AND recipient_name IS NULL;
```

Backfills must:

- Run in bounded batches to control locks, WAL/transaction logs, and system load.
- Record progress, converted count, remaining count, and errors.
- Be resumable from a checkpoint if the job stops.
- Have idempotent predicates so reruns never produce bad data.
- Handle blank strings, nulls, unusual characters, or invalid values per business rules.
- Never overwrite newer data from an active writer.

**Do not blindly run** `recipient_name = customer_name` if the two fields carry different semantics. Data migrations must be approved by business owners and report unconvertible records.

### 4.6. Phase 5 — Switch Reads While Maintaining Dual-Write

Once data is backfilled and verified, deploy a new adapter that **reads `recipient_name`**, while continuing to write both columns during the rollback window:

```sql
SELECT id, recipient_name
FROM orders
WHERE id = ?;
```

```sql
UPDATE orders
SET customer_name = ?,
    recipient_name = ?
WHERE id = ?;
```

During the rolling deployment from the compatible adapter (read old, write both) to the new adapter (read new, write both), both versions still observe the same values. Once all old instances are drained, the new column becomes the primary read source.

Continuing dual-writes lets an **application rollback** to the compatible/old adapter still find up-to-date data in `customer_name`. However, it is safe only while both columns stay synchronized, no other writers break the rules, and two-way mapping logic remains valid.

### 4.7. Phase 6 — Contract: Stop Using and Drop the Old Column

After:

- No adapter reads `customer_name`.
- No old writer or external script writes the old column.
- Rollback to a version needing the old column is no longer needed.
- Data in the new column is verified and appropriate backups/recovery exist.

you can deploy a version that reads/writes only `recipient_name` and then drop the old column in a subsequent migration:

```sql
-- V003__drop_customer_name.sql
ALTER TABLE orders DROP COLUMN customer_name;
```

**Contract is an intentional breaking step.** Never bundle it into the initial expand migration before confirming every old consumer is gone.

## 5. Designing Adapter Mappings to Shield Schema Changes

The persistence adapter is where schema details belong. A separate mapper converts rows/ORM models into domain models and back, keeping column names and annotations out of entities.

### 5.1. Stable Domain Model

```java
// example/domain/RecipientName.java
package example.domain;

import java.util.Objects;

public record RecipientName(String value) {
    public RecipientName {
        Objects.requireNonNull(value, "value");
        value = value.strip();
        if (value.isBlank() || value.length() > 200) {
            throw new IllegalArgumentException("Invalid recipient name");
        }
    }
}
```

```java
// example/domain/Order.java
package example.domain;

import java.util.Objects;

public record Order(String id, RecipientName recipientName) {
    public Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }
        Objects.requireNonNull(recipientName, "recipientName");
    }
}
```

The domain knows neither the old nor the new column name. If name-length policy changes, that may be a domain change; if only the column name changes, there is no reason to touch `RecipientName`.

### 5.2. Dedicated Persistence Row for the Schema

Inside the adapter, a record can mirror data read from storage:

```java
// example/adapter/persistence/OrderRow.java
package example.adapter.persistence;

public record OrderRow(
        String id,
        String customerName,
        String recipientName) {}
```

This record is an **adapter-internal type**, not an application DTO. Once migration finishes and the old column is dropped, `customerName` can be removed from `OrderRow` without changing the domain.

### 5.3. Mapper During Transition

While needing to read either the old or new schema, the mapper can support both shapes:

```java
// example/adapter/persistence/OrderMapper.java
package example.adapter.persistence;

import example.domain.Order;
import example.domain.RecipientName;

public final class OrderMapper {

    public Order toDomain(OrderRow row) {
        if (row == null) {
            throw new IllegalArgumentException("Missing order row data");
        }

        // Use fallback only during the defined migration window.
        String rawName = row.recipientName() != null
                ? row.recipientName()
                : row.customerName();

        if (rawName == null || rawName.isBlank()) {
            throw new InvalidStoredOrder("Missing recipient name");
        }
        return new Order(row.id(), new RecipientName(rawName));
    }

    public OrderRow toTransitionRow(Order order) {
        String name = order.recipientName().value();
        return new OrderRow(order.id(), name, name);
    }

    public static final class InvalidStoredOrder extends RuntimeException {
        public InvalidStoredOrder(String message) {
            super(message);
        }
    }
}
```

The fallback `recipientName != null ? recipientName : customerName` is valid only during the **schema transition phase** and under the assumption both columns share semantics. After contract, the new adapter should read only the new column; leaving the fallback permanently can mask migration errors.

`toTransitionRow` illustrates dual-write in the adapter. In real JDBC, the SQL update must write both columns; the mapper does not provide transaction boundaries itself. The method name `toTransitionRow` also signals **temporary logic** that must be retired post-rollout.

### 5.4. JDBC Adapter Uses Explicit Columns Instead of `SELECT *`

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String id);
}
```

```java
// example/adapter/persistence/JdbcOrderReader.java
package example.adapter.persistence;

import example.application.OrderReader;
import example.domain.Order;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcOrderReader implements OrderReader {
    private final DataSource source;
    private final OrderMapper mapper;

    public JdbcOrderReader(DataSource source, OrderMapper mapper) {
        this.source = source;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(String id) {
        String sql = """
                SELECT id, customer_name, recipient_name
                FROM orders
                WHERE id = ?
                """;
        try (var connection = source.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) return Optional.empty();
                OrderRow row = new OrderRow(
                        rows.getString("id"),
                        rows.getString("customer_name"),
                        rows.getString("recipient_name"));
                return Optional.of(mapper.toDomain(row));
            }
        } catch (SQLException ex) {
            throw new PersistenceFailure("Failed to read order", ex);
        }
    }

    public static final class PersistenceFailure extends RuntimeException {
        public PersistenceFailure(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

This illustrates a reader during the two-column window. The old version may select only `customer_name`; the post-contract version selects only `recipient_name`. **Listing columns explicitly** catches schema changes and avoids depending on column order or unwanted new columns.

`OrderReader` is an output port owned by application; `JdbcOrderReader` implements it. The adapter returns `Order`, never `ResultSet` or `OrderRow` across the boundary.

## 6. Building Safe Migration Scripts

Migration scripts belong to **schema management**, not a place to encode new business policy. A migration suite is typically numbered or versioned, executed sequentially, and tracked by applied version.

Example migration sequence:

```text
V001  Add recipient_name nullable
V002  Backfill recipient_name from customer_name
V003  Add/check constraints after data validation
V004  Drop customer_name (contract, later release)
```

Not every project must split into exactly four files; what matters is ordering, idempotency/resumability of backfills, and compatibility preconditions before contract.

### 6.1. Migration Versions Differ from Application Versions

| Version | Description | Managed By |
| --- | --- | --- |
| **Schema migration version** | DDL/data changes applied to the database | Migration tool / DB deployment |
| **Application release version** | Running binary/container version | CI/CD and deployment platform |
| **Domain policy version** | Active business rule version, if history is stored | Domain/application and business process |
| **API contract version** | Wire contract with external consumers | API owner |

Do not infer which application version is running from migration version alone. A schema may be expanded before the new app deploys; multiple app versions may share one schema during rolling updates.

### 6.2. Already-Applied Migrations Should Be Treated as Immutable History

Many migration tools store checksums or applied version numbers. Once a migration has been applied to a shared/production environment, **do not edit old migration files to produce divergent history**. If a bug is discovered, write a new forward-fixing migration, unless project process explicitly covers unreleased changes.

Benefits:

- Every environment reproduces the exact same sequence of changes.
- CI/staging/production never silently run different contents under the same version.
- Easy to audit history and trace why data changed.

### 6.3. Defaults and Nullability Must Reflect Real Data

Adding `currency_code` with default `VND` is valid only if **all legacy records are genuinely known to be in VND**. If foreign currencies exist or units are unknown, a default silently corrupts data.

A controlled rollout:

1. Add the column as nullable.
2. Deploy writers supplying explicit currencies.
3. Backfill from verifiable sources.
4. Verify no nulls or invalid values remain.
5. Add `NOT NULL` or matching check constraints.

Some databases optimize adding columns with defaults, yet locks and cost depend on engine version, table size, and default expression. **Never assume DDL is instantaneous or lock-free**; check documentation and test on production-scale data.

## 7. Data Backfill: Quality Control, Not Just Running `UPDATE`

Backfilling converts existing records to the new representation. On large tables, it can run for hours or days and compete for resources with live traffic.

### 7.1. Define Conversion Rules Before Running

For `customer_name` to `recipient_name`, answer:

- Can the source be null or empty?
- Are length limits different?
- Is trimming or Unicode normalization needed?
- Does old data truly mean "recipient"?
- Will unconvertible records be quarantined, errored, or manually fixed?
- Could fresh values written during backfill be overwritten?

Never run an expression like `COALESCE(recipient_name, customer_name)` before understanding each field's true meaning.

### 7.2. Rerunnable Backfills

A batch update should have clear predicates so it never overwrites newly updated data:

```sql
UPDATE orders
SET recipient_name = customer_name
WHERE recipient_name IS NULL
  AND customer_name IS NOT NULL
  AND id > :last_id
  AND id <= :batch_end;
```

After each batch, save checkpoint `last_id` and processed counts. If the job stops, resume from checkpoint or rerun idempotently. Keyset pagination, batch syntax, and isolation levels must fit the database engine; avoid blind large offsets on mutating tables.

### 7.3. Measuring Quality After Backfill

Example verification queries:

```sql
-- Count records still missing the new value.
SELECT COUNT(*)
FROM orders
WHERE recipient_name IS NULL;

-- Count records where the two columns disagree during dual-write.
SELECT COUNT(*)
FROM orders
WHERE recipient_name IS DISTINCT FROM customer_name;
```

`IS DISTINCT FROM` exists in some databases (e.g., PostgreSQL); other engines may need equivalent NULL-safe expressions. **Do not copy syntax verbatim across every DBMS.**

Check total counts, null rates, over-limit lengths, unusual duplicates, and representative samples. For sensitive data, reports should use counts, technical IDs, or masked values instead of dumping full recipient names into logs.

### 7.4. Never Backfill Unboundedly in One Transaction

An oversized transaction can hold locks, bloat transaction logs/WAL, cause replication lag, and make rollbacks expensive. Tune batch sizes, sleep intervals, load caps, checkpoints, and pause/resume controls from real observations.

If the table sees concurrent writes, prevent the backfill from overwriting newer values. Options include:

- Predicates updating only rows lacking the new value.
- `version`/`updated_at` checks so backfill runs only when source is unchanged.
- Batch-level locking or appropriate transactions.
- Dual-write and rollout ordering per expand–contract.

No single batch size or isolation level fits every database.

## 8. Managing Data Type and Semantic Changes

Renaming a column is relatively simple. The following changes often require more intricate conversions.

### 8.1. From One Money Column to Amount + Currency

Old schema:

```sql
CREATE TABLE orders (
    id VARCHAR(40) PRIMARY KEY,
    total_vnd BIGINT NOT NULL
);
```

New schema:

```sql
CREATE TABLE orders (
    id VARCHAR(40) PRIMARY KEY,
    amount_minor BIGINT,
    currency_code CHAR(3)
);
```

You cannot just rename `total_vnd` to `amount_minor` if data may hold multiple currencies or differing minor units. Determine:

- Is the old column guaranteed to be integer VND?
- What is the minor unit for each currency?
- Is decimal rounding or conversion needed?
- What precision must historical data preserve?
- Which values cannot convert and who signs off on handling them?

The adapter can map to domain `Money`:

```java
public record Money(long minorUnits, String currencyCode) {
    public Money {
        if (currencyCode == null
                || !currencyCode.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code");
        }
    }
}
```

This example checks only three-letter syntax—**it does not prove the currency code exists or that minor units are right**. A full `Money` domain type needs defined currency and precision rules. The adapter handles mapping from the two columns; use cases continue using `Money` without knowing whether storage uses one column or two.

### 8.2. Changing Enums / Statuses

An old adapter might use:

```java
Order.Status status = Order.Status.valueOf(row.status());
```

If `REFUNDED` appears in the database before the old enum has it, `valueOf` throws an exception. Never automatically map unknown statuses to `DRAFT` or `CONFIRMED`, as that can drive wrong decisions.

Approaches chosen by business need:

- Deploy readers that understand the new status before writers begin emitting it.
- Represent status as a VO/code and handle unsupported statuses explicitly where use cases tolerate it.
- Define a business-approved safe fallback rather than guessing.
- Decouple new enum rollouts from compatibility-breaking migrations.

**Reader-before-writer** is a helpful principle: every consumer must understand the new representation before producers begin writing it.

### 8.3. Changing Timestamps / Time Zones

Changing `timestamp without time zone` to `timestamp with time zone` is not a mere type change. Know what old data represents:

- A UTC instant without an explicit zone?
- Store local time?
- A wall-clock appointment whose instant is not yet fixed?

Without knowing the source timezone, you cannot accurately convert every record by slapping on `Z`. Define conversion rules by source, keep raw values if needed, and test ambiguous or non-existent DST transitions.

## 9. Rollback and Recovery: Not Every Migration Is Reversible

Adding a column can be rolled back cleanly via DDL if no new data needs to be kept. Yet once data has been written into a new column and the old column dropped, reversing it may lose data or prove impossible.

### 9.1. Application Rollback Differs from Schema Rollback

| Action | Meaning | Question to Answer |
| --- | --- | --- |
| Application rollback | Re-run old binary | Can the old binary read/write the current schema? |
| Migration rollback | Reverse DDL/data change | Can new data convert backward without losing information? |
| Forward fix | Deploy new code/migration to fix bug | Can we keep current data and repair state going forward? |
| Restore backup / PITR | Restore database to earlier point | How many transactions after backup point would be lost? |

Never assume `DROP COLUMN` can be rolled back just with `ADD COLUMN`. New columns may hold data irreproducible from old columns.

### 9.2. Maintaining Compatibility Within the Rollback Window

In the column rename example:

1. Keep both columns throughout the rollout window.
2. New adapter reads the new column yet keeps dual-writing for the allowed rollback window.
3. If rolling back to the old adapter, the old column still has synchronized data.
4. Stop writing the old column only after deciding against rolling back to versions needing it.
5. Drop the old column in a dedicated contract migration.

If a writer that writes only the new column is already live, rolling back to an old reader can read stale values in the old column. You then need **reverse reconcile/backfill** before rolling back, or a forward fix. Rollback plans must include **data state**, not just commands to revert container images.

### 9.3. Destructive Migrations Need Extra Safeguards

Before dropping columns/tables, reducing precision, changing primary keys, or deleting data:

- Tested backups and restore procedures are verified.
- Counts and scope of affected records are reported.
- Business owner sign-off is obtained if information is lost or transformed.
- An observation soak period passes after new code stops reading old data.
- A forward-fix/restore plan and named owner are ready.

For irreversible changes, **roll-forward** is usually more realistic than DDL rollback. Clearly state recovery limits and RPO/RTO per system requirements.

## 10. Deployment Ordering in Multi-Version Environments

A new schema and a new application release need a compatibility matrix:

| Application | Old Schema | Expanded Schema | Contracted Schema |
| --- | --- | --- | --- |
| Old app (read/write old column) | Works | Can work if no breaking constraints | **Incompatible** |
| Transition app (read old, write both) | Unusable until new column exists | Works | Incompatible |
| Read-new, write-both app | Incompatible until new column exists | Works | Incompatible while still writing old column |
| New app (new column only) | Incompatible | Works | Works |

This matrix drives ordering:

1. **Expand schema first** to add the new column.
2. Deploy the transition adapter compatible with the expanded schema.
3. Drain all old apps and workers.
4. Backfill and verify data.
5. Deploy the adapter reading the new column while still dual-writing.
6. Drain old adapters still reading the old column.
7. Once past the rollback window, deploy the new writer using only the new column.
8. Contract the schema after verifying zero old consumers remain.

Exact sequencing can vary if using feature flags, shadow reads, or specialized migration tools. **Do not follow this table as a rigid mechanical script**; use it as a model to verify every app/schema version pair.

### 10.1. Multiple Services Sharing One Database

If multiple services read/write the same table, each service is a schema consumer. Before contracting:

- Inventory all writers and readers: services, batch jobs, BI jobs, reports, and admin tools.
- Agree on schema ownership and change authority.
- Confirm every consumer has migrated to the new contract.
- Prevent one service from altering columns without notifying other consumers.

Long term, **database-per-service or data boundaries aligned to bounded contexts** reduce coupling. Where a shared database is an existing constraint, manage the schema as an integration contract rather than one service's private detail.

## 11. Testing Adapter and Migration Compatibility

A mapper unit test alone does not prove migrations work on a real database. Multiple testing layers with distinct goals are required.

### 11.1. Mapper Unit Tests

```java
// example/adapter/persistence/OrderMapperTest.java — JUnit 5
package example.adapter.persistence;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderMapperTest {
    private final OrderMapper mapper = new OrderMapper();

    @Test
    void prefersNewColumnWhenBothArePresent() {
        var row = new OrderRow("O-1", "Old Name", "New Recipient");

        var order = mapper.toDomain(row);

        assertEquals("New Recipient", order.recipientName().value());
    }

    @Test
    void fallsBackToOldColumnDuringTransition() {
        var row = new OrderRow("O-2", "Old Name", null);

        var order = mapper.toDomain(row);

        assertEquals("Old Name", order.recipientName().value());
    }

    @Test
    void rejectsRowsWithoutAnyName() {
        var row = new OrderRow("O-3", null, null);

        assertThrows(OrderMapper.InvalidStoredOrder.class,
                () -> mapper.toDomain(row));
    }

    @Test
    void writesBothColumnsDuringTransition() {
        var order = new example.domain.Order(
                "O-4", new example.domain.RecipientName("Recipient"));

        var row = mapper.toTransitionRow(order);

        assertEquals("Recipient", row.customerName());
        assertEquals("Recipient", row.recipientName());
    }
}
```

These tests verify **mapping rules** during transition. Once contraction finishes, remove fallback and dual-write paths; update tests too so the new adapter cannot silently keep depending on the old column.

### 11.2. Repository Integration Tests Against a Real Database

Integration tests should apply migrations to a database matching the production engine and version (e.g., via CI containers), then verify:

- Reading pre-migration rows and post-migration rows.
- Writing through the adapter and confirming both columns stay synced during dual-write.
- Transaction rollback when part of a write fails.
- Unique/check/foreign-key constraints behaving properly.
- `NULL` values, over-length strings, and unknown statuses handled per contract.
- SQL queries listing columns explicitly without relying on column order.

In-memory mock databases help for fast checks yet cannot guarantee identical syntax, locks, constraints, or DDL semantics to the production engine. For critical migrations, **testing on the exact target engine** is far more valuable.

### 11.3. Migration Tests from the Previous Schema Version

A migration test should:

1. Create the schema at the pre-migration version.
2. Seed fixtures representing real data: complete, missing, null, special characters, boundary values, and corrupt records.
3. Run the migration using the actual deployment tool.
4. Verify the new structure, migrated data, and constraints.
5. Run the new adapter reading and writing data.
6. Verify backfill scripts can resume and rerun as designed.

Never test migrations only against an empty database; many bugs appear only when historical data contains unusual values.

### 11.4. Compatibility Matrix Tests Across Versions

If rolling deployments support two active versions, test every pair that can actually coexist:

- Old app against expanded schema.
- Transition app against expanded schema.
- New app against expanded schema.
- New app after contract.
- Rollback scenario within the rollback window.

Not every theoretical pair needs support. Yet any pair that **can occur during rollout** must be tested or prevented by deployment preconditions.

### 11.5. Performance and Operational Checks

Migration tests check more than final correctness. On large tables, observe:

- DDL runtime and lock-hold duration.
- Batch duration, rows/sec, and checkpoints.
- Replication lag, WAL/transaction log growth, and temp space.
- CPU/I/O, connection pool impact, and request latency impact.
- Unbackfilled row counts or dual-write mismatches.
- Post-rollout mapping/constraint error rates.

Alert thresholds depend on workload and SLOs. Never take a single universal threshold and apply it to every system.

## 12. Observability and Migration Operations

A safe migration requires visible progress and a way to stop safely.

### 12.1. What to Record?

- Applied migration versions and tool checksums.
- Running app versions and adapter modes per instance.
- Backfill checkpoints, total processed, remaining, and error counts.
- Count of fallbacks from new column to old column.
- Count of rows where both columns mismatch during dual-write.
- Constraint errors, timeouts, lock waits, and query latency.

Rising fallback metrics after switching reads can signal incomplete backfill or a lingering incompatible writer. Never log a single `"migration success"` line and stop watching.

### 12.2. Pausing or Resuming a Migration

A backfill job should have:

- Durable checkpoints.
- Small batches and short transactions.
- Rate limits or sleep intervals.
- Pause/resume controls.
- Error record reporting and manual remediation steps.

If metrics show target data mismatches, halt switch-read/contract, trace the bad writer, and run reconciliation. **Never drop the old column to hide divergent data.**

### 12.3. Data Privacy in Logs and Fixtures

Recipient names can be personal data. Production-like fixtures must be anonymized or synthesized; logs should record technical IDs, counts, and error codes rather than dumping raw personal data. Migration reports must also follow system access controls and retention rules.

## 13. Common Anti-Patterns

### 13.1. Renaming or Dropping in the Same Deploy

```sql
ALTER TABLE orders RENAME COLUMN customer_name TO recipient_name;
```

This can be valid during a maintenance window after stopping all old consumers, yet is unsafe by default for rolling deployments. Without proving zero old code reads the column, the migration breaks running instances.

### 13.2. Using `SELECT *` in Adapters

```sql
SELECT * FROM orders WHERE id = ?;
```

The adapter becomes coupled to table layout and can break when columns are added, reordered, or ORM mappings shift. Use explicit column lists, deliberate projections, and schema tests.

### 13.3. Putting Column Names or ORM Annotations in the Domain

```java
// Anti-example: domain knows schema and framework.
@Entity
class Order {
    @Column(name = "recipient_name")
    private String recipientName;
}
```

Sharing a persistence/domain class can be chosen in a small system, yet is a coupling tradeoff that must be acknowledged. When the goal is a framework-independent domain, keep ORM entities/annotations inside the adapter and map to the domain.

### 13.4. Unobserved Giant-Statement Backfills

A single `UPDATE` touching millions of rows can hold locks, generate huge transaction logs, impact replication, and resist resumption. Use batching, checkpoints, idempotency, and metrics; test at near-production scale.

### 13.5. Using Defaults to Mask Unknown Data

`COALESCE(currency_code, 'VND')` or mapping unknown statuses to `PENDING` makes corrupt data look technically valid. Determine legacy data meaning; unknown values must be reported/quarantined or transformed under approved rules.

### 13.6. Dropping Old Columns Immediately After New Code Runs

Old instances, scheduled jobs, BI reports, or rollback paths may still depend on that column. Contract only after gathering evidence across all consumers, rollback windows, and recovery readiness.

### 13.7. Assuming Code Rollback Is Data Rollback

The old binary may start cleanly yet read stale data in the old column. Maintain dual-writes or prepare a reverse-backfill/reconciliation plan prior to rollback.

### 13.8. Using Migrations to Quietly Rewrite Business Policy

Changing shipping fee formulas or status interpretations is a policy change. Migrations may transform data, yet must not silently apply new rules retroactively without a business decision. Separate **schema migration**, **data migration**, and **domain policy change**.

## 14. Practical Workflow for a Schema Change

When altering a table/column already in use:

1. **Clarify reason and semantics.** Is it a rename, unit change, added information, or rule change? Identify data sources and business owners.
2. **Inventory all readers/writers.** Apps, workers, batch jobs, reports, scripts, other services, and deployed versions.
3. **Define the compatibility matrix.** Which app/schema pairs can coexist during rolling deployment and rollback.
4. **Design the expanded schema.** Add new structures that coexist safely; do not drop or add breaking constraints yet.
5. **Design the compatible adapter.** Decide which columns to read, how to dual-write, bounded fallbacks, and error handling.
6. **Deploy in safe sequence.** Compatible readers/adapters first, drain old writers, backfill, switch reads, pass rollback window, then contract.
7. **Test on representative data and the real engine.** Migrations, mappers, repositories, constraints, transactions, performance, and version pairs.
8. **Monitor and verify.** Backfill complete, zero unexpected mismatches/fallbacks, zero old consumers remaining.
9. **Prepare recovery.** Backup/restore, forward-fix, reverse backfill if needed, abort criteria, and owners.
10. **Remove transition code/schema.** Remove fallbacks, dual-writes, and old columns in separate releases/migrations; add tests preventing old dependencies from returning.

## 15. Self-Assessment Exercises

### Exercise A — Column Rename Under Rolling Deployment

An application has three instances running a version that reads/writes `customer_name`. The new version needs `recipient_name`.

**Requirement:** write the migration/deployment sequence without breaking old instances. Explain why reads must stay on the old column while old writers exist and when to switch reads.

*Hint:* Expand new nullable column; deploy dual-write/read-old adapter; drain old writers; backfill and verify; switch reads to new column while keeping dual-write; drain old readers; contract only after rollback window expires.

### Exercise B — Legacy Data with Nulls and Invalid Values

Backfill finds 3% of `customer_name` rows are null/blank and several names exceed the new length limit.

**Requirement:** define reporting, remediation, and preconditions before adding `NOT NULL`. Why shouldn't `"Customer"` be assigned automatically to every missing row?

*Hint:* Needs business rules on alternate sources, quarantine, or manual repair; verify zero missing values remain and all new writers supply values before adding the constraint.

### Exercise C — Changing Currency Units

Old schema stores `total_vnd BIGINT`. New schema wants `amount_minor` and `currency_code` to support foreign currencies.

**Requirement:** list facts required before backfilling, design domain `Money` and adapter mapping. Analyze how to handle legacy records with undetermined currency.

*Hint:* Confirm each record's unit, precision/rounding, historical data, and currency source; never default all rows to VND without evidence.

### Exercise D — Old Adapter Encounters a New Status

The database begins storing `REFUNDED`, while an old adapter using `Order.Status.valueOf` knows only `DRAFT` and `CONFIRMED`.

**Requirement:** propose deployment ordering for readers/writers, handling of unknown statuses, and required tests.

*Hint:* Readers must understand the new status before writers emit it; never map unknown statuses onto states that cause wrong actions; test old/new adapters against the compatibility matrix.

### Exercise E — Rollback After Stopping Dual-Write

The new version writes only `recipient_name`, then a bug is found requiring rollback to the old app reading only `customer_name`.

**Requirement:** explain why rolling back the binary loses visibility into recent data and propose reconciliation steps before reverting.

*Hint:* Check old column staleness, reverse-backfill from the authoritative source, reconcile mismatches, verify transactions, and only then let old adapters read. If reversing is unsafe, choose a forward fix.

## 16. Key Takeaways

**Database schemas are contracts of the persistence adapter and storage, not the domain model.** When changing a schema, establish data semantics, inventory all readers and writers, verify app/schema version compatibility, and roll out in expand, migrate/backfill, switch, and contract phases.

Adapter mappings hide column names, storage types, and ORMs from domain and use cases. Safe migrations require data validation, proper transactions and concurrency, observability, data-aware rollback plans, and testing against real databases. **Remove old schema elements only once zero consumers or rollback paths depend on them**; storage can then evolve without forcing unrelated business policies to change.
