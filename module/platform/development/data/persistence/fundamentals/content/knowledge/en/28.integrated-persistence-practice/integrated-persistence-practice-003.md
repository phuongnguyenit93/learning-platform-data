# Saving and Reading the Same Data Across Files and Databases for Reconciliation

An order record can be stored in a file on disk or in a relational table. Both approaches allow **writing data, closing the application, and reading it back**. However, being able to store a few values does not mean both approaches provide the same guarantees for transactions, querying, concurrency, integrity, and failure recovery.

In the **Integrated Persistence Practice** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson builds a verifiable lab exercise: **create a canonical dataset, save it to both a UTF-8 file and PostgreSQL, read the data back from both stores, normalize and compare field by field**, then test scenarios with modified data, corrupted files, rolled-back transactions, and concurrent updates. The exercise connects Java persistence decisions to data modeling, schemas, SQL, transaction boundaries, durability, and testing.

**Goal:** after this lesson, learners will not just see two methods “read back the same data,” but will be able to explain **why they match, when they diverge, how to detect divergence, and which guarantees reconciliation alone does not prove**.

## 1. Defining the Same Data and Correctness Criteria

Suppose an order management application needs to store the following fields:

| Field | Logical Type | Example | Rules |
| --- | --- | --- | --- |
| `orderId` | 64-bit integer | `101` | Unique identifier, greater than 0 |
| `customerId` | 64-bit integer | `501` | Greater than 0 |
| `status` | Status | `PENDING`, `PAID`, `CANCELLED` | Must be within the allowed set of values |
| `totalAmount` | Decimal | `125.50` | Non-negative, exactly two decimal places |
| `createdAt` | UTC instant | `2026-11-01T09:30:00Z` | Microsecond precision for the PostgreSQL example |
| `version` | 64-bit integer | `0`, `1` | Non-negative, increments on status change when using optimistic locking |

Three sample records:

```text
orderId customerId status     totalAmount createdAt               version
101     501       PENDING    125.50      2026-11-01T09:30:00Z      0
102     502       PAID        42.00      2026-11-01T09:31:00Z      1
103     501       CANCELLED    0.00      2026-11-01T09:32:00Z      2
```

We call this the **canonical fixture**. During testing, it is written to two independent stores; do not infer the canonical data from one store and assume that store is always right. Reconciliation must answer:

1. Do both stores contain the exact same **set of `orderId` keys**, including detecting missing or extra records?
2. For each shared key, does **every field** carry the same meaning?
3. Do money formatting, timezones, and record ordering create superficial differences?
4. If one write fails, is it mistakenly treated as a successful sync?
5. When multiple Java requests modify data concurrently, which store protects transactions and versions?

**Do not compare only row counts:** two sources can both have three rows while one has IDs `101,102,103` and the other has `101,102,999`. **Do not compare raw JSON/TSV strings verbatim:** row ordering, decimal formatting, or timestamp representations may differ even when business data is equivalent.

## 2. Practice Architecture and Boundaries of the Two Stores

```text
                     Canonical List<PracticeOrder>
                                   |
                    +--------------+---------------+
                    |                              |
                    v                              v
          FileSnapshotStore                JdbcOrderRepository
          write UTF-8 snapshot             INSERT/UPDATE transaction
                    |                              |
                    v                              v
            orders.snapshot                 PostgreSQL
         (file on file system)            practice_orders
                    |                              |
                    v                              v
             readSnapshot()                    readAll()
                    |                              |
                    +---------------+--------------+
                                    |
                                    v
                              OrderComparator
                              by orderId/field
                                    |
                                    v
                        PASS or report missing/extra/mismatch
```

The file and the database **do not share a single transaction**. This exercise deliberately writes to both stores to **observe and reconcile**. In a production application, if an operation must commit atomically, you cannot simply call `writeFile()` followed by `commitDatabase()` and expect both to succeed or roll back together.

### Choosing a File Format Fit for the Learning Objective

We use a **UTF-8 plain-text snapshot file** containing a version header, record count, and six tab-separated fields. This format is **strictly for datasets with controlled fields**: numbers, enum statuses, and ISO timestamps—no user-supplied strings containing tabs or newlines.

If you need to store customer names, free-form notes, images, or arbitrary JSON payloads, use **serialization with proper escaping and schema/versioning** (e.g., a battle-tested JSON/CSV library) or a length-prefixed binary format. Do not extend this example with ad-hoc string concatenation and treat it as a safe parser for arbitrary data.

```text
orders-snapshot-v1
count=3
101	501	PENDING	125.50	2026-11-01T09:30:00Z	0
102	502	PAID	42.00	2026-11-01T09:31:00Z	1
103	501	CANCELLED	0.00	2026-11-01T09:32:00Z	2
```

Data lines are written in **ascending `orderId` order**, since the filesystem does not provide key-based ordering for records. This v1 format is a **full snapshot**, not an append-only log. Continuously appending updates to the end of a file requires an event log design with checksums, record framing, and recovery for partially written trailing records—that is a separate problem.

## 3. Preparing PostgreSQL and the Lab Environment

Use a **dedicated, recreatable test database**. SQL example:

```sql
CREATE TABLE practice_orders (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    total_amount NUMERIC(18, 2) NOT NULL
                 CHECK (total_amount >= 0),
    created_at   TIMESTAMPTZ NOT NULL,
    version      BIGINT NOT NULL DEFAULT 0
                 CHECK (version >= 0),
    CHECK (order_id > 0),
    CHECK (customer_id > 0)
);

CREATE INDEX practice_orders_customer_recent
ON practice_orders (customer_id, created_at DESC, order_id DESC);
```

In real environments, schema changes must be managed by versioned migrations (Flyway, Liquibase, or an equivalent workflow). This `CREATE TABLE` is provided for a **recreatable lab**, not as a pattern for an application auto-creating production tables at startup.

| Prerequisite | Requirement |
| --- | --- |
| Java | Java 17+ for `record` and text blocks |
| JDBC | Environment-compatible PostgreSQL JDBC driver |
| Connection pool (example) | HikariCP, using `DataSource` and closing the pool on shutdown |
| Database | PostgreSQL in a container or isolated lab database |
| File system | Dedicated directory for `orders.snapshot`, with sufficient permissions and space |
| Configuration | Lab JDBC URL, role name, and credentials supplied outside source code |
| Safety | No production tables/accounts, no secrets in logs or commits |

When running this locally, ensure the datasource connects only to the lab. In particular, because the SQL writer below performs a **transaction that deletes the entire dedicated practice table**, never point it at a business table containing real data.

### Data Type Consistency Across Both Worlds

PostgreSQL uses `NUMERIC(18,2)` for money, so Java should use `BigDecimal` instead of `double`. For timestamps, PostgreSQL `TIMESTAMPTZ` stores an **absolute instant** (without preserving the original timezone name). JDBC can read it as `OffsetDateTime` and convert to `Instant`. This practice constrains timestamps to **microsecond precision** to avoid discrepancies when a Java source has nanosecond precision while PostgreSQL stores lower precision.

A trustworthy comparison **must never arbitrarily truncate decimals or round timestamps to hide discrepancies**. Choose a canonical standard upfront and reject non-conforming data, or explicitly document the accepted normalization policy.

## 4. Shared Java Model with Invariant Checks

Place the illustrative classes in a package of your choice; the snippets below omit the `package` declaration to focus on persistence mechanics. File `PracticeOrder.java`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Objects;
import java.util.Set;

public record PracticeOrder(
        long orderId,
        long customerId,
        String status,
        BigDecimal totalAmount,
        Instant createdAt,
        long version) {

    private static final Set<String> STATUSES =
            Set.of("PENDING", "PAID", "CANCELLED");

    public PracticeOrder {
        if (orderId <= 0 || customerId <= 0 || version < 0) {
            throw new IllegalArgumentException("Invalid ID/version");
        }
        if (!STATUSES.contains(Objects.requireNonNull(status))) {
            throw new IllegalArgumentException("Invalid status");
        }
        totalAmount = Objects.requireNonNull(totalAmount)
                .setScale(2, RoundingMode.UNNECESSARY);
        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException("Amount must be >= 0");
        }
        Objects.requireNonNull(createdAt);
        if (!createdAt.equals(
                createdAt.truncatedTo(ChronoUnit.MICROS))) {
            throw new IllegalArgumentException(
                    "Timestamp must have microsecond precision");
        }
    }
}
```

The `record`'s compact constructor normalizes `totalAmount` to **scale 2**, because `new BigDecimal("42.0").equals(new BigDecimal("42.00"))` returns `false` (different scales) even though `compareTo()` returns 0. This policy fits the lab's `NUMERIC(18,2)` but is not a universal rule for exchange rates, measurements, or currencies needing more decimal places.

A `record` is immutable across its fields and convenient as a reconciliation DTO. It does not automatically protect data if another object holds a mutable reference; in this example, `BigDecimal` and `Instant` are immutable. Java checks **complement**, not replace, `CHECK`/`PRIMARY KEY` constraints in PostgreSQL.

## 5. Saving a Snapshot to a File with Java NIO

For a file holding an entire dataset, do not write directly over `orders.snapshot` from the beginning: if the JVM dies mid-write, the old file may be truncated while the new file is incomplete. A safer pattern is:

1. Prepare the snapshot content in memory.
2. Write the content to a **temporary file in the same directory/volume** as the target file.
3. Request flushing the temporary file's data and required metadata via `FileChannel.force(true)`.
4. Rename the temporary file to the target file using an **atomic move** if supported by the filesystem.
5. If any step fails, report an error instead of marking the save successful.

File `FileSnapshotStore.java`:

```java
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class FileSnapshotStore {
    private static final String HEADER = "orders-snapshot-v1";

    public void save(Path destination, List<PracticeOrder> source)
            throws IOException {
        Path target = destination.toAbsolutePath().normalize();
        Path parent = target.getParent();
        Files.createDirectories(parent);

        List<PracticeOrder> rows = new ArrayList<>(source);
        rows.sort(Comparator.comparingLong(PracticeOrder::orderId));

        Set<Long> ids = new HashSet<>();
        StringBuilder text = new StringBuilder();
        text.append(HEADER).append('\n');
        text.append("count=").append(rows.size()).append('\n');

        for (PracticeOrder row : rows) {
            if (!ids.add(row.orderId())) {
                throw new IllegalArgumentException(
                        "Duplicate orderId: " + row.orderId());
            }
            text.append(row.orderId()).append('\t')
                .append(row.customerId()).append('\t')
                .append(row.status()).append('\t')
                .append(row.totalAmount().toPlainString()).append('\t')
                .append(row.createdAt()).append('\t')
                .append(row.version()).append('\n');
        }

        Path temporary =
                Files.createTempFile(parent, "orders-", ".tmp");
        try {
            Files.writeString(
                    temporary, text.toString(), StandardCharsets.UTF_8,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING);

            try (FileChannel channel = FileChannel.open(
                    temporary, StandardOpenOption.WRITE)) {
                channel.force(true);
            }

            // Attempt atomic replacement; if FS does not support it, fail.
            Files.move(
                    temporary, target,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } finally {
            Files.deleteIfExists(temporary);
        }
    }

    public List<PracticeOrder> read(Path source) throws IOException {
        List<String> lines =
                Files.readAllLines(source, StandardCharsets.UTF_8);
        if (lines.size() < 2 || !HEADER.equals(lines.get(0))
                || !lines.get(1).startsWith("count=")) {
            throw new IOException("Invalid snapshot header or version");
        }

        try {
            int expected = Integer.parseInt(lines.get(1).substring(6));
            if (expected < 0 || expected != lines.size() - 2) {
                throw new IOException("Actual row count differs from count header");
            }
            List<PracticeOrder> result = new ArrayList<>();
            Set<Long> ids = new HashSet<>();

            for (int lineNo = 2; lineNo < lines.size(); lineNo++) {
                String[] field = lines.get(lineNo).split("\t", -1);
                if (field.length != 6) {
                    throw new IOException(
                            "Missing/extra columns on line " + (lineNo + 1));
                }
                PracticeOrder row = new PracticeOrder(
                        Long.parseLong(field[0]),
                        Long.parseLong(field[1]),
                        field[2],
                        new BigDecimal(field[3]),
                        Instant.parse(field[4]),
                        Long.parseLong(field[5]));
                if (!ids.add(row.orderId())) {
                    throw new IOException(
                            "Duplicate orderId on line " + (lineNo + 1));
                }
                result.add(row);
            }
            return List.copyOf(result);
        } catch (IllegalArgumentException | DateTimeException ex) {
            throw new IOException("Snapshot contains invalid data", ex);
        }
    }
}
```

### What Is and Is Not Guaranteed When Writing Files

**Better than overwriting in place:** when atomic move works properly, a reader opening the target file before or after the rename generally sees a complete version rather than a half-written file. Keeping the temp file in the same directory reduces the risk of cross-filesystem moves.

**Still not equivalent to a database transaction:**

- `ATOMIC_MOVE` depends on the filesystem/provider; if unsupported, this example **fails**. Do not silently fall back to a non-atomic move and claim the same guarantees.
- `force(true)` syncs the temporary file per environment semantics, but **does not automatically guarantee the directory entry after rename is flushed** across all OS/filesystems. Systems requiring power-loss durability must add platform-appropriate directory sync/recovery procedures and test via fault injection.
- This snapshot file has no writer lock. Two JVMs calling `save()` concurrently can overwrite one another in turn; **last writer wins** without version checking. Atomic rename does not solve lost updates.
- A plain file does not provide customer indexes, foreign keys, SQL JOINs, or multi-file transactions.
- `readAllLines()` and building content in a `StringBuilder` suit small lab datasets; millions of rows require streaming, memory management, snapshot protocols, and different validation.
- The `count` header detects some truncation cases, **not cryptographic tampering or corruption**. You can add digests, manifests, signatures, and independent backups depending on security goals.

**Important:** never equate “`Files.move()` returned” with “protected against every power loss/hardware failure.” Define the failure model and test on the actual storage system.

## 6. Saving the Same Data to PostgreSQL with a JDBC Transaction

On the database side, the application uses `PreparedStatement` to bind each field with the proper type. For this exercise, we **replace all data in the dedicated `practice_orders` table** inside a single PostgreSQL transaction, then read it back with an `ORDER BY order_id` query.

File `JdbcOrderRepository.java`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class JdbcOrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // ONLY use on a lab database and dedicated practice_orders table!
    public void replaceLabSnapshot(List<PracticeOrder> orders)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (Statement statement = connection.createStatement()) {
                    statement.executeUpdate("DELETE FROM practice_orders");
                }

                String sql = """
                    INSERT INTO practice_orders
                        (order_id, customer_id, status,
                         total_amount, created_at, version)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """;
                try (PreparedStatement ps =
                             connection.prepareStatement(sql)) {
                    for (PracticeOrder row : orders) {
                        ps.setLong(1, row.orderId());
                        ps.setLong(2, row.customerId());
                        ps.setString(3, row.status());
                        ps.setBigDecimal(4, row.totalAmount());
                        ps.setObject(5, OffsetDateTime.ofInstant(
                                row.createdAt(), ZoneOffset.UTC));
                        ps.setLong(6, row.version());
                        ps.addBatch();
                    }
                    ps.executeBatch();
                }
                connection.commit();
            } catch (SQLException | RuntimeException ex) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }

    public List<PracticeOrder> readAll() throws SQLException {
        String sql = """
            SELECT order_id, customer_id, status,
                   total_amount, created_at, version
            FROM practice_orders
            ORDER BY order_id
            """;
        List<PracticeOrder> result = new ArrayList<>();
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setQueryTimeout(10);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    result.add(new PracticeOrder(
                            rs.getLong("order_id"),
                            rs.getLong("customer_id"),
                            rs.getString("status"),
                            rs.getBigDecimal("total_amount"),
                            rs.getObject(
                                    "created_at", OffsetDateTime.class)
                              .toInstant(),
                            rs.getLong("version")));
                }
            }
        }
        return List.copyOf(result);
    }
}
```

Here `DELETE` and the `INSERT` statements run in the **same transaction on one connection**. If one insert fails and the transaction rolls back cleanly, the old table data remains intact; other readers under appropriate isolation never see uncommitted new rows. This differs sharply from deleting a file and writing line by line.

**Never apply `replaceLabSnapshot()` to production data.** In production, you typically need `INSERT ... ON CONFLICT ...` with business rules, `UPDATE ... WHERE version = ?`, bounded batches, modifying only validated rows, and proper transaction boundaries. Deleting and re-inserting an entire table can break foreign keys/triggers, generate massive WAL, and cause heavy contention.

Java integration points:

- `DataSource` should be created once per service lifecycle, usually via a pool; every `Connection` borrowed from the pool must be closed/returned promptly.
- Never concatenate user values into SQL; bind via `PreparedStatement`.
- When using JPA/Hibernate or a framework with `@Transactional`, **only one layer should own the transaction**; never nest manual `commit()` calls inside a managed transaction.
- In PostgreSQL, `TIMESTAMPTZ` stores an instant; when fetching as `OffsetDateTime` and converting to `Instant`, compare UTC instants rather than timezone-formatted strings.
- Do not read from an asynchronous replica immediately after a write and mistake stale results for lost data; this reconciliation step reads from the lab primary DB to avoid replication lag.

## 7. Comparing by Key and Field, Not by Row Position

A proper comparison should distinguish three kinds of differences:

1. **File-only:** ID exists in the snapshot, missing from the DB.
2. **DB-only:** ID does not exist in the snapshot, present in the DB.
3. **Same ID, differing fields:** status, amount, timestamp, version, or customer differs.

Convert each source into a `Map<orderId, PracticeOrder>`; if a source contains duplicate IDs, throw an error instead of letting `Map.put()` silently overwrite entries. File `OrderComparator.java`:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeSet;

public final class OrderComparator {
    private OrderComparator() {}

    public record Difference(
            long orderId, String field, String fileValue, String dbValue) {}

    public static List<Difference> compare(
            List<PracticeOrder> fromFile,
            List<PracticeOrder> fromDb) {
        Map<Long, PracticeOrder> file = byId(fromFile);
        Map<Long, PracticeOrder> db = byId(fromDb);
        TreeSet<Long> allIds = new TreeSet<>(file.keySet());
        allIds.addAll(db.keySet());

        List<Difference> diff = new ArrayList<>();
        for (long id : allIds) {
            PracticeOrder left = file.get(id);
            PracticeOrder right = db.get(id);
            if (left == null) {
                diff.add(new Difference(id, "missing-in-file",
                        "<absent>", "present"));
                continue;
            }
            if (right == null) {
                diff.add(new Difference(id, "missing-in-db",
                        "present", "<absent>"));
                continue;
            }

            addIfDifferent(diff, id, "customerId",
                    left.customerId(), right.customerId());
            addIfDifferent(diff, id, "status",
                    left.status(), right.status());
            addIfDifferent(diff, id, "totalAmount",
                    left.totalAmount(), right.totalAmount());
            addIfDifferent(diff, id, "createdAt",
                    left.createdAt(), right.createdAt());
            addIfDifferent(diff, id, "version",
                    left.version(), right.version());
        }
        return List.copyOf(diff);
    }

    private static Map<Long, PracticeOrder> byId(
            List<PracticeOrder> rows) {
        Map<Long, PracticeOrder> index = new HashMap<>();
        for (PracticeOrder row : rows) {
            if (index.putIfAbsent(row.orderId(), row) != null) {
                throw new IllegalArgumentException(
                        "Duplicate orderId: " + row.orderId());
            }
        }
        return index;
    }

    private static void addIfDifferent(
            List<Difference> diff, long id, String field,
            Object fileValue, Object dbValue) {
        if (!Objects.equals(fileValue, dbValue)) {
            diff.add(new Difference(id, field,
                    String.valueOf(fileValue),
                    String.valueOf(dbValue)));
        }
    }
}
```

**Why not compare by position?** PostgreSQL does not guarantee row order if a `SELECT` omits `ORDER BY`; even with `ORDER BY`, a file might be exported in a different order. Key-based comparison distinguishes **reordering** from **missing records**.

**Why normalize before comparing?** Strings `2026-11-01T09:30:00Z` and `2026-11-01T16:30:00+07:00` represent the same `Instant`. Amounts `42.0` and `42.00` have the same numeric value but different string representations. `PracticeOrder` normalizes scale and timestamp, so `Objects.equals` in the comparator has consistent meaning within the lab scope.

**Note:** if normalization strips away business-critical detail (for instance, a digital signature that must match byte-for-byte), use a dedicated comparator for that field; never ignore differences arbitrarily.

## 8. Putting the Steps Together in an Actual Run

File `PracticeRunner.java` creates a HikariCP pool for the lab database, writes the fixture to both stores, and reads them back. Credentials come from **lab-only** environment configuration, never hardcoded in the repository:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.time.Instant;
import java.util.List;

public final class PracticeRunner {
    public static void main(String[] args) throws Exception {
        List<PracticeOrder> fixture = List.of(
            new PracticeOrder(101, 501, "PENDING",
                    new BigDecimal("125.50"),
                    Instant.parse("2026-11-01T09:30:00Z"), 0),
            new PracticeOrder(102, 502, "PAID",
                    new BigDecimal("42.00"),
                    Instant.parse("2026-11-01T09:31:00Z"), 1),
            new PracticeOrder(103, 501, "CANCELLED",
                    new BigDecimal("0.00"),
                    Instant.parse("2026-11-01T09:32:00Z"), 2)
        );

        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl(required("LAB_DB_JDBC_URL"));
        cfg.setUsername(required("LAB_DB_USER"));
        cfg.setPassword(required("LAB_DB_PASSWORD"));
        cfg.setMaximumPoolSize(3);
        cfg.setConnectionTimeout(5_000);

        Path filePath = Path.of("lab-data", "orders.snapshot");
        FileSnapshotStore fileStore = new FileSnapshotStore();

        try (HikariDataSource dataSource = new HikariDataSource(cfg)) {
            JdbcOrderRepository dbStore =
                    new JdbcOrderRepository(dataSource);

            fileStore.save(filePath, fixture);
            dbStore.replaceLabSnapshot(fixture);

            List<PracticeOrder> fromFile = fileStore.read(filePath);
            List<PracticeOrder> fromDb = dbStore.readAll();
            List<OrderComparator.Difference> differences =
                    OrderComparator.compare(fromFile, fromDb);

            if (!differences.isEmpty()) {
                differences.forEach(System.err::println);
                throw new IllegalStateException(
                        "Reconciliation FAILED: " + differences.size()
                                + " differences");
            }
            System.out.println(
                    "PASS: both stores have the same " + fromFile.size()
                            + " orders by key and values");
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + key);
        }
        return value;
    }
}
```

Before running, create the lab database, grant necessary privileges to the test role, apply the schema from section 3, add PostgreSQL JDBC and HikariCP dependencies via your project build tool, and supply `LAB_DB_JDBC_URL`, `LAB_DB_USER`, and `LAB_DB_PASSWORD` **via your environment's secret mechanism**. Environment variables are only an illustration of externalized config; credentials can still leak through logs or process diagnostics, so never log the full environment or keep production credentials in the lab.

**Expected output** with three valid records and no errors:

```text
PASS: both stores have the same 3 orders by key and values
```

This is the **expected result**, not an execution claimed to have run inside this text. The sample code omits tenant authentication, business authorization, migration runners, metrics, and backup schedules; it illustrates only a bounded reconciliation loop.

### How Much Does Execution Order Matter?

If `fileStore.save()` succeeds and `dbStore.replaceLabSnapshot()` then fails, the file contains the new fixture while the DB still holds old data. The next comparison will report **failure**. Yet that does not mean both stores broke: it proves **the two systems do not commit atomically together**.

In a real system, designate a clear **source of truth** (such as the database), and generate file exports/snapshots **after commit** from a consistent read snapshot. If state must be distributed across a DB and object storage, use versions/manifests, idempotency, and a reconciliation workflow or coordination protocol rather than relying on method call order as a distributed transaction.

## 9. Deliberately Introducing Discrepancies to Prove the Comparator Works

After a successful run, modify one row in the **lab database** and run only the read/compare portion (do not re-run `replaceLabSnapshot`, which resets the data):

```sql
-- Run ONLY on practice_orders in the LAB DB.
UPDATE practice_orders
SET total_amount = 126.50,
    version = version + 1
WHERE order_id = 101;
```

The comparator must detect at least:

```text
Difference[orderId=101, field=totalAmount,
           fileValue=125.50, dbValue=126.50]
Difference[orderId=101, field=version,
           fileValue=0, dbValue=1]
```

Similarly, inserting `order_id=999` into the lab DB produces `missing-in-file`; deleting a record from the DB produces `missing-in-db`. **When altering the file** to test the parser, edit only the test snapshot copy **inside the lab**: a corrupted header, wrong column count, or duplicate ID must throw a read error rather than being silently ignored.

To avoid confusion in tests, keep the **input fixture immutable** and never overwrite it right before negative comparisons. A test cannot prove it catches stale data if it unconditionally overwrites both stores with identical data immediately prior to checking.

## 10. Comparing Consistency, Atomicity, and Durability Boundaries

| Aspect | Example Snapshot File | Example PostgreSQL |
| --- | --- | --- |
| Write unit | Entire snapshot file | Multiple rows in a single DB transaction |
| Rollback capability | Prior to atomic rename, old target usually remains; after rename, no SQL `ROLLBACK` | Full `ROLLBACK` of transaction before commit |
| Concurrency control | No writer lock/version in sample code | DB provides row locking, isolation, and version/constraints |
| Durable writes | Depends on filesystem, `force`, rename, directory sync, and device | Depends on WAL, commit durability, and engine config |
| Consistent reads | Single file has atomic replacement per FS support; multiple files do not share a snapshot | MVCC snapshots and transactions per isolation level |
| Indexing/querying | Must read/parse or build custom indexes | SQL, indexes, planner, aggregates, joins |
| Constraints | Constructor/parser and author logic | PK, CHECK, FK, UNIQUE, and transactions |
| Schema evolution | `v1` header + reader/migration format code | DDL migrations and compatibility across app versions |
| Backup/recovery | Must design backup schedule, retention, and verification | Logical/physical backups, WAL/PITR per DB capabilities |
| Access control | File/volume/OS permissions | DB roles, table privileges, TLS, and network policies |

**Both files and databases can lose data** if the application acknowledges before durable writes, disks fail, or backups are missing. PostgreSQL offers stronger tools to manage complex guarantees, yet merely calling `commit()` does not complete a recovery strategy. You must know actual WAL, backup, HA, and recovery settings.

### What If the Two Snapshots Were Read at Different Times?

Suppose the file is exported at 10:00; PostgreSQL is queried for comparison at 10:10 after an order was paid. The comparator reporting mismatched `status` and `version` is **correct**. It cannot by itself distinguish:

- The file wrote bad data.
- The DB wrote bad data.
- Both stores reflect **two different valid points in time**.

Therefore, production exports used for reconciliation must record a **version/watermark, snapshot timestamp, or appropriate commit position**, paired with a matching DB read protocol. Never try to make every diff vanish by continuously “fetching the latest” while live transactions are running.

## 11. Concurrent Updates: How Files and DBs Diverge

For the same order, two workers both read `version=0`, `status=PENDING` and both decide to change its status:

```text
T1 reads version 0 ----+
                       +---- T1 wants to write PAID
T2 reads version 0 ----+
                       +---- T2 wants to write CANCELLED
```

**Current snapshot file:** if each worker builds a complete file and executes an atomic rename, one file wins last; the other worker's update is silently overwritten. Atomic rename **is not optimistic locking**.

**In PostgreSQL:** state transitions can be guarded conditionally:

```sql
UPDATE practice_orders
SET status = 'PAID', version = version + 1
WHERE order_id = 101
  AND status = 'PENDING'
  AND version = 0;
```

The application checks affected rows. If `T1` already incremented `version`, `T2` using the stale version updates **0 rows**; `T2` must then handle the conflict or start a new transaction to re-read state rather than blindly overwriting. If multiple tables must change atomically, run all statements in the same transaction and roll back if any invariant fails.

To achieve versioned concurrency on files, you must build dedicated mechanisms: reliable inter-process locks, expected-version checks, atomic full-file updates, and crash recovery. `synchronized` on a Java object only coordinates threads sharing **the same lock inside one JVM**, not two JVMs or multiple hosts.

## 12. Failure Testing: Reconcile Only After Step Outcomes Are Clear

At minimum, test the following scenarios:

| Scenario | Safe Way to Trigger in Lab | Expected Outcome |
| --- | --- | --- |
| Unwritable file path | Restricted test directory or injected I/O error | Error returned; new snapshot not reported as saved |
| Temp file written, rename aborted | Inject error before `Files.move()` | Old target file intact; temp file cleaned up per policy |
| Bad file header/version | Modify test snapshot copy | Reader rejects; does not return partial data as success |
| Missing trailing line | Truncate a line after generating test snapshot | `count` check reports row count mismatch |
| Wrong field value, valid line count | Edit `totalAmount` on one order | Reader succeeds, comparator pinpoints the diff |
| SQL insert fails mid-batch | Duplicate PK / `CHECK` violation in lab fixture | Transaction rolls back; no partial state left |
| JDBC disconnect before commit | Test proxy / controlled session drop | Command not marked successful; read back to classify |
| JDBC lost ACK on commit | Fault injection at appropriate network boundary | Commit outcome may be unknown; reconcile via request ID |
| Two writers updating same order | Barrier in DB/container test | DB guard prevents lost update; file needs custom lock/version |
| DB backup/restore | Restore in isolated environment with synthetic data | Readability, schema, roles, and business data preserved |

Never use commands like `kill -9` on production PostgreSQL or accidentally wipe data directories to “test durability.” When testing crash durability, use a lab DB with a dedicated volume, prepared fixtures, and a rollback runbook; distinguish **killing a client session**, **server crash**, and **power loss**, because they are not equivalent.

**When `commit()` throws an exception**, never assume the transaction rolled back: the database may have committed while the response was lost. An application needs a request ID/idempotency receipt or consistent reconciliation so a command is not executed twice.

## 13. Automated JUnit 5 Tests: What Should Be Asserted?

Split tests into two groups: **serializer/comparator unit tests needing no database** and **integration tests against real PostgreSQL**.

Unit tests can verify every critical difference without a container:

```java
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class FileAndCompareTest {
    private static PracticeOrder order(long id, String amount) {
        return new PracticeOrder(id, 501, "PENDING",
                new BigDecimal(amount),
                Instant.parse("2026-11-01T09:30:00Z"), 0);
    }

    @Test
    void roundTripFileAndCompareSemantics() throws Exception {
        Path directory = Files.createTempDirectory("orders-lab-");
        Path file = directory.resolve("orders.snapshot");
        try {
            FileSnapshotStore store = new FileSnapshotStore();
            List<PracticeOrder> initial =
                    List.of(order(102, "42.0"), order(101, "125.50"));

            store.save(file, initial);
            List<PracticeOrder> restored = store.read(file);
            assertTrue(OrderComparator.compare(initial, restored).isEmpty());
            assertEquals(101, restored.get(0).orderId()); // sorted

            List<PracticeOrder> changed =
                    List.of(order(101, "126.50"), order(102, "42.00"));
            var differences =
                    OrderComparator.compare(restored, changed);
            assertEquals(1, differences.size());
            assertEquals("totalAmount", differences.get(0).field());
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }
}
```

This test uses a temporary directory and cleans up afterward; if the test filesystem does not support `ATOMIC_MOVE`, it **fails**, exposing platform limitations rather than silently passing. For larger suites, use JUnit 5 `@TempDir` for more consistent path management.

**Integration tests** should launch the appropriate PostgreSQL version via Testcontainers or an isolated test database, apply DDL/fixtures, and:

1. Write three identical `PracticeOrder` records to both the file and the table.
2. Read both back and assert `OrderComparator.compare(...).isEmpty()`.
3. Modify a field in the DB inside a transaction and assert the comparator reports the exact ID and field.
4. Include a fixture violating `CHECK`/`PRIMARY KEY` inside a DB transaction and verify rollback preserves prior data.
5. For concurrent updates, run two barrier-synchronized workers and assert only one `WHERE version = ?` write succeeds from the initial version.

These tests are **implementation targets**, not proof that they have already been run. Never swap PostgreSQL for an embedded database and assume locking, isolation, and `SQLSTATE` behave identically.

## 14. Format and Schema Evolution: Advanced Practice

Over time, the business needs to add `currency` or `updatedAt`. Both stores evolve through different mechanisms:

| Issue | Snapshot File | PostgreSQL |
| --- | --- | --- |
| Adding fields | Create `orders-snapshot-v2`, define defaults/upgrades from v1 | DDL migration `ADD COLUMN`/backfill/constraints |
| Old readers | Only understand v1; must reject v2 or have designed backward compatibility | Old queries/ORM must stay compatible during rolling deploy |
| Live writes | Format change needs atomic replacement and concurrent-writer guards | DDL locks, backfill, index builds, migration plan |
| Reconciliation | Define a shared canonical schema and v1/v2 mappings | Map SQL rows to the canonical version |

Never add a column and silently let old readers ignore it, or default `currency='USD'` for all historical orders without a business rule. In migrations, specify the **data source for the new field** and how old-format snapshots can be restored accurately.

With multiple sources and versions, the comparator report should include `snapshot_format_version`, `schema_migration_version`, and capture timestamp—never just print “PASS” or “FAIL.”

## 15. Practice Exercises and Self-Check Questions

### Exercise 1: Same Count, Different Keys

The file has IDs `101, 102, 103`; PostgreSQL has `101, 102, 999`. Both sources have three rows. Where would comparing `COUNT(*)` go wrong?

**Answer:** equal counts do not prove two datasets are identical. The comparator must report `orderId=103` missing in the DB and `orderId=999` missing in the file.

### Exercise 2: Different Representations, Same Meaning

The file contains amount `42.0` and timestamp `2026-11-01T09:31:00Z`; the DB reads `42.00` and `2026-11-01T16:31:00+07:00`. Should these be flagged as mismatched?

**Answer:** no, if the data contract treats those two amounts as equivalent and both timestamps represent the same instant. Normalize `BigDecimal` to the approved scale and convert timestamps to `Instant` before comparing. Never round or ignore differences outside the contract.

### Exercise 3: JVM Dies While Writing a File

A program calls `Files.writeString(destination, veryLargeContent)` directly and dies halfway through writing. What is a better design?

**Answer:** write to a temporary file on the same filesystem, sync contents, use atomic move if supported, and have platform-appropriate directory sync/recovery. With multiple writers, add synchronization/versioning. Even then, this does not automatically provide multi-file transactions.

### Exercise 4: Database Batch Fails Midway

A fixture of three valid-looking rows is inserted into PostgreSQL after `DELETE FROM practice_orders` in the same transaction. The third row violates a constraint so `executeBatch()` throws an error. Does the old data survive?

**Answer:** if all operations genuinely share one transaction and the application rolls back on error, old data remains intact via atomicity. If auto-commit was enabled, partial commits may have occurred; inspect transaction boundaries rather than relying on the number of JDBC calls.

### Exercise 5: Comparing Across Two Points in Time

The file is exported at 10:00. The DB updates an order's version at 10:05. The comparator runs at 10:10 and detects a version mismatch. Can you conclude the database wrote bad data?

**Answer:** not yet. Both sources were captured at different times. You need snapshot/watermark markers, consistent reads, and time-alignment criteria before blaming the storage engine.

### Exercise 6: Two JVMs Writing Snapshots

Two JVMs both read snapshot version 0, update order 101 in different ways, and each `ATOMIC_MOVE`s its own file onto the same target name. Is conflict detection guaranteed?

**Answer:** no. Atomic move protects the integrity of each individual replacement, not against last-writer-wins. You need a version check under a reliable inter-process lock or a DB with `WHERE version = ?` and transactions.

### Exercise 7: Disconnecting During `COMMIT`

JDBC `commit()` throws a network error. The program generates a new `orderId` and retries writing the order from scratch. What is the risk?

**Answer:** the earlier commit may have succeeded even though the client lost the ACK; retrying with a new ID can create two orders or double effects. Keep a stable request/idempotency key and reconcile against a sufficiently consistent DB.

### Exercise 8: If We Have a Snapshot File, Do We Still Need Backups?

Every night a team writes a new `orders.snapshot` into the same directory, replacing the previous file each time. When an accidental deletion from two days ago is discovered, can the current file restore to the right point?

**Answer:** not reliably. Once all earlier files are overwritten without retention, the latest snapshot contains the deletion too. You need independent historical backups, version retention policies, checksum/restore drills, and WAL/PITR when required.

### Practice Completion Checklist

- Is there **one canonical model** for both file and DB, with clear rules for types, scales, and timezones?
- Does the file have a version header, record count, validation, deterministic ordering, and proper temp-file/atomic replacement?
- Does PostgreSQL have PK/CHECK constraints, transaction boundaries, JDBC parameter binding, and primary readback?
- Does the comparator detect **missing/extra IDs, duplicate IDs, and per-field diffs**, rather than just row counts or positions?
- Have you tested intentional discrepancies, corrupted files, transaction rollbacks, and concurrent writers?
- Does the reconciliation report record **snapshot point, schema version, source of truth, and dataset scope**?
- Do you handle partial failure where file save succeeds and DB write fails without claiming atomic commit across both?
- Are the lab DB isolated from production, credentials protected, PII/secrets kept out of logs, and connections returned to the pool?
- Is there a backup/restore plan for both live data and file formats instead of relying solely on the latest snapshot?

**Conclusion:** Saving and reading the same dataset across files and databases is a hands-on way to see that **persistence is more than serialization**. Snapshot files reveal bytes, formats, and atomic replacement; PostgreSQL provides transactions, constraints, SQL, and configurable concurrency control. Key- and normalized-value reconciliation exposes divergences, yet it is meaningful only when you know the data belongs to the **same point in time and scope**. From this practice, learners gain the foundation to choose sources of truth, design exports, place transaction boundaries, and build reliable recovery tests for Java applications.
