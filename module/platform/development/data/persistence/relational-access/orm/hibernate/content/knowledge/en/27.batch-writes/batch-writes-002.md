# Configuring JDBC Batch Size and Verifying Driver Support

## 1. The problem: do 10,000 `persist()` calls become 10,000 SQL round trips?

Suppose a data import program creates 10,000 products:

~~~java
for (ProductInput input : inputs) {
    entityManager.persist(Product.from(input));
}
~~~

These are 10,000 operations at the ORM layer. How many times the JDBC driver sends SQL also depends on **JDBC statement batching** configuration, SQL shape, primary key mapping, transactions, how Hibernate flushes, and JDBC driver capabilities.

When batching is enabled, Hibernate can use the same `PreparedStatement` for multiple parameter sets:

~~~text
Java / Hibernate                    JDBC driver                   Database
------------------------------      -------------------------     --------
persist(A) -------------------\
persist(B) --------------------+---> PreparedStatement INSERT
persist(C) -------------------/      addBatch(params A)
                                     addBatch(params B)
                                     addBatch(params C)
                                     executeBatch() ------------> execute group
~~~

The commonly observed benefit is reduced overhead and fewer client–server round trips. However, **a single `executeBatch()` does not guarantee only one network round-trip**: the driver may send multiple individual commands or rewrite them into a multi-values INSERT; this depends on the driver/database/options.

**Lesson goal:** configure Hibernate's JDBC batch size and **verify that the driver genuinely supports it**, without stopping at merely seeing a property set. This lesson belongs to the **Batch Writes** chapter, **Data Persistence Relational Access ORM Hibernate** module.

The content will clarify:

- JDBC `addBatch()`/`executeBatch()` and Hibernate `hibernate.jdbc.batch_size`.
- Project-wide configuration and per-`Session` overrides.
- `DatabaseMetaData.supportsBatchUpdates()` and testing a real batch.
- Conditions that prevent INSERTs/UPDATEs from being grouped (especially IDENTITY).
- Driver rewrite options, update counts, optimistic locking, and error handling.
- Flush/clear intervals, transaction chunks, SQL ordering, logging, and benchmarking.
- Distinguishing JDBC write batching from batch fetching and bulk HQL DML.

> Examples focus on Jakarta Persistence and Hibernate ORM 6.6. Similar APIs/configs exist in other versions, but details of `StatelessSession`, metadata, driver behavior, and API versions must be verified against actual dependencies.

## 2. What is a JDBC batch actually?

### 2.1. PreparedStatement with multiple parameter sets

~~~java
String sql = """
    INSERT INTO products(id, sku, name)
    VALUES (?, ?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (ProductInput p : products) {
        ps.setLong(1, p.id());
        ps.setString(2, p.sku());
        ps.setString(3, p.name());
        ps.addBatch();
    }

    int[] updateCounts = ps.executeBatch();
}
~~~

Each `addBatch()` stores a parameter set for the same SQL template. `executeBatch()` asks the driver to execute the queued items.

Example with 12 compatible INSERTs, batch size 5:

~~~text
BATCH 1: 5 executions -> executeBatch()
BATCH 2: 5 executions -> executeBatch()
BATCH 3: 2 executions -> executeBatch() at flush/transaction boundary
~~~

**Batch size is an upper limit**, not a promise that every batch is full. Changes in SQL template, mid-way flushes, FK dependencies, or identifier generation can all make batches smaller.

### 2.2. Do not confuse JDBC batching with other techniques

| Concept | Purpose | Is it JDBC write batching? |
|---|---|---|
| Multiple `persist()` calls then Hibernate groups DML | Multiple entity actions with same SQL | Potentially |
| `PreparedStatement.addBatch/executeBatch` | Multiple parameter sets over JDBC | Yes |
| HQL bulk `update Product p set ...` | One set-based UPDATE at DB | No |
| SQL `INSERT ... SELECT ...` | One statement inserting from query | Not necessarily |
| SQL multi-values INSERT | One INSERT containing multiple rows | Not necessarily JDBC addBatch |
| `@BatchSize` | Loading entities/associations in groups | No |
| `hibernate.default_batch_fetch_size` | Batch fetching during SELECT | No |
| `hibernate.jdbc.fetch_size` | Hint for number of rows fetched from ResultSet | No |

When saying "batch size 30", be clear that this is `hibernate.jdbc.batch_size` for grouping **writes**, not `@BatchSize(30)` for optimizing **reads**.

### 2.3. Why must SQL be compatible?

A JDBC batch relies on multiple executions sharing the same statement structure. If the write flow interleaves:

~~~text
INSERT INTO products(...)
INSERT INTO audit_logs(...)
INSERT INTO products(...)
INSERT INTO prices(...)
INSERT INTO products(...)
~~~

the product INSERTs may not sit consecutively to group effectively. Hibernate has `hibernate.order_inserts` to help reorganize INSERT actions when possible.

Similarly, if `@DynamicUpdate` causes each entity's UPDATE SQL to contain different columns, the SQL template may differ and make batching ineffective. No setting of 50 can force a driver to combine SQL of different structures into an identical PreparedStatement.

## 3. Configuring Hibernate JDBC batch size

### 3.1. Main setting

~~~properties
hibernate.jdbc.batch_size=30
~~~

Per Hibernate ORM 6.6, the default value is **0**, meaning **JDBC statement batching is disabled**; a positive value activates grouping for compatible statements. Earlier Hibernate guides suggest starting tests in the **10–50** range, then measuring on real workloads.

Related options:

~~~properties
hibernate.jdbc.batch_size=30
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

- `hibernate.jdbc.batch_size`: maximum number of executions Hibernate groups into a batch.
- `hibernate.order_inserts=true`: sorts INSERTs by entity/statement type to increase batching opportunities.
- `hibernate.order_updates=true`: sorts UPDATEs by entity and identifier, which can increase batching and reduce some deadlocks.
- Both `order_*` options add CPU/sort overhead, so benchmark instead of enabling them blindly for every workload.

### 3.2. Spring Boot configuration

`application.properties`:

~~~properties
spring.jpa.properties.hibernate.jdbc.batch_size=30
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
spring.jpa.properties.hibernate.generate_statistics=true
~~~

Equivalent `application.yml`:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        jdbc:
          batch_size: 30
        order_inserts: true
        order_updates: true
        generate_statistics: true
~~~

Properties under `spring.jpa.properties` are passed to Hibernate. `hibernate.generate_statistics` should only be enabled intentionally during inspection or measurement, because statistics/logging have a cost.

Check the **effective configuration**: environment variables, Spring profiles, or a config server can override the default file. If the provider is not Hibernate, Hibernate properties will have no effect.

### 3.3. Plain Hibernate configuration

In `hibernate.cfg.xml`:

~~~xml
<hibernate-configuration>
  <session-factory>
    <property name="hibernate.jdbc.batch_size">30</property>
    <property name="hibernate.order_inserts">true</property>
    <property name="hibernate.order_updates">true</property>
  </session-factory>
</hibernate-configuration>
~~~

This is a fragment; a real application also declares DataSource/connection settings, entity mappings, dialect, and bootstrap.

### 3.4. Related settings and limits

| Property | Role | Notes |
|---|---|---|
| `hibernate.jdbc.batch_size` | Limits number of DML executions in a batch | Default 0 |
| `hibernate.order_inserts` | Groups compatible INSERTs together | Can change execution order |
| `hibernate.order_updates` | Orders UPDATEs by entity/PK | Adds sorting cost |
| `hibernate.jdbc.batch_versioned_data` | Batching UPDATEs of versioned entities | Depends on driver update count accuracy/dialect |
| `hibernate.jdbc.batch.builder` | Selects BatchBuilder implementation | Usually kept default |
| `hibernate.generate_statistics` | Enables Hibernate statistics | Does not directly count network trips |
| `hibernate.default_batch_fetch_size` | Batch loading on reads | Completely different from write batching |

`hibernate.jdbc.batch_versioned_data` must be understood alongside `@Version`: Hibernate relies on the updated row count to detect optimistic locking failures. If the driver does not return accurate counts in a batch, you need to check workarounds or disable batching of versioned data depending on version/dialect. Do not blindly copy a value from a Hibernate 5 tutorial to every Hibernate 6/7 setup.

### 3.5. Configuration only *allows*, it does not guarantee effectiveness

If the application only INSERTs a single entity, Hibernate has no compatible commands to group. If the ID generator requires immediate insertion or the mapping generates multiple SQL templates, batching can be disabled for those INSERTs. This must be verified at the mapping and driver layers.

## 4. Overriding batch size per Session

Hibernate `Session` has a dedicated API:

~~~java
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);
session.setJdbcBatchSize(50);
~~~

`setJdbcBatchSize` is a Hibernate-specific API; the standard JPA `EntityManager` does not declare this method.

Import job example:

~~~java
@Transactional
public void importProducts(List<ProductInput> inputs) {
    Session session = entityManager.unwrap(Session.class);
    session.setJdbcBatchSize(50);

    for (ProductInput input : inputs) {
        entityManager.persist(Product.from(input));
    }

    entityManager.flush();
}
~~~

In Spring, proper transaction boundaries are needed, and you must not manually close a Session unwrapped from a framework-managed EntityManager. With `SessionFactory.openSession()` opened by the application itself, the application is responsible for lifecycle/transactions.

When temporarily overriding on a Session shared within a transaction, understand that the override remains in effect for subsequent operations. In APIs/versions that have `getJdbcBatchSize()` and `setJdbcBatchSize(Integer)`, you can save the old value and restore it after flushing the intended changes:

~~~java
Session session = entityManager.unwrap(Session.class);
Integer previous = session.getJdbcBatchSize();

try {
    session.setJdbcBatchSize(50);
    // persist/update ...
    entityManager.flush();
} finally {
    session.setJdbcBatchSize(previous);
}
~~~

Overloads/nullable semantics may vary by Hibernate version; consult the Javadoc. Only use an override when measurements show a specific workload needs a size different from the default.

## 5. Three different limits: JDBC batch, flush/clear, and transaction

In a job importing 50,000 rows, distinguish:

| Limit type | Example | What it controls |
|---|---:|---|
| **JDBC batch size** | 30 | Number of compatible DML executions grouped per batch |
| **Flush/clear interval** | 300 entities | Number of managed objects held before flush/detach |
| **Transaction chunk size** | 3,000 rows/commit | Scope of atomicity, locks, undo/WAL, rollback |

They **do not need to be equal**. One transaction can flush 10 times; each flush can produce multiple JDBC batches. A large batch size does not solve persistence context memory retention.

Conversely, flushing/clearing after every single entity destroys the opportunity to form large batches. Choose an interval large enough for batches to form, yet not so large that the context exceeds the memory budget.

## 6. Verifying that the driver advertises batching support

### 6.1. Standard JDBC API

~~~java
boolean supported =
    connection.getMetaData().supportsBatchUpdates();
~~~

`DatabaseMetaData.supportsBatchUpdates()` is the standard check to ask whether the driver/database advertises batch update support.

Returning `true` only proves **the driver reports supporting the JDBC batch API**. It does not guarantee:
- Whether the driver rewrites INSERTs into multi-values.
- Accurate generated keys and update counts in all situations.
- That Hibernate actually groups SQL given your mapping/ID generator.
- Better performance as size increases.
- That one `executeBatch()` requires only one network round-trip.

### 6.2. Reading metadata via Hibernate Session

~~~java
import java.sql.DatabaseMetaData;
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);

BatchDriverInfo info = session.doReturningWork(connection -> {
    DatabaseMetaData md = connection.getMetaData();
    return new BatchDriverInfo(
        md.getDriverName(),
        md.getDriverVersion(),
        md.getDatabaseProductName(),
        md.getDatabaseProductVersion(),
        md.supportsBatchUpdates()
    );
});

System.out.println(info);
~~~

Record:

~~~java
public record BatchDriverInfo(
    String driverName,
    String driverVersion,
    String databaseName,
    String databaseVersion,
    boolean supportsBatchUpdates
) {}
~~~

`Session.doReturningWork` obtains the Session's connection within the callback scope. **Do not close, commit, or roll back a connection managed by Hibernate/the transaction manager**.

### 6.3. Checking DataSource directly

~~~java
public BatchDriverInfo inspect(DataSource dataSource)
        throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData md = connection.getMetaData();

        return new BatchDriverInfo(
            md.getDriverName(),
            md.getDriverVersion(),
            md.getDatabaseProductName(),
            md.getDatabaseProductVersion(),
            md.supportsBatchUpdates()
        );
    }
}
~~~

This connection is opened separately, so try-with-resources is appropriate. However, if the application has multiple DataSources, tenant routing, primary/replica, or different connection pools, inspect **the exact driver/connection used for writes**.

### 6.4. Reporting environment details when benchmarking

~~~text
Hibernate ORM:          6.6.x (or deployed version)
JDBC driver:            name + exact version
Database:               engine + server version
supportsBatchUpdates:   true/false
hibernate.jdbc.batch_size: 30
hibernate.order_inserts:    true/false
hibernate.order_updates:    true/false
Identifier strategy:    SEQUENCE / IDENTITY / ASSIGNED
Driver rewrite option:  enabled/disabled
Rows/transaction:       ...
Observed executeBatch:  ...
Throughput / p95:       ...
~~~

The accuracy of empirical information matters more than simply screenshotting the property `batch_size=30`.

## 7. Verifying `executeBatch()` actually runs: metadata is not enough

A driver reporting `supportsBatchUpdates() == true` can still yield unexpected performance, or only support certain statement/bind parameter types. A better check is to **test a controlled batch against the actual database**.

### 7.1. Prepare a dedicated test table

Use a table reserved solely for integration testing:

~~~sql
CREATE TABLE jdbc_batch_probe (
    id BIGINT PRIMARY KEY,
    payload VARCHAR(100) NOT NULL
);
~~~

Do not test by INSERTing/DELETEing directly in production business tables. If the test runs with rollback inside a transaction, ensure the DB/driver actually participates in the same transaction and does not use DDL that auto-commits unintentionally.

### 7.2. Test addBatch/executeBatch and read update counts

~~~java
import java.sql.*;
import java.util.Arrays;

public void probeJdbcBatch(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        boolean originalAutoCommit = connection.getAutoCommit();

        try {
            connection.setAutoCommit(false);

            boolean supports = connection
                .getMetaData()
                .supportsBatchUpdates();

            System.out.println("supportsBatchUpdates=" + supports);

            if (!supports) {
                throw new UnsupportedOperationException(
                    "JDBC driver does not advertise batch update support"
                );
            }

            try (PreparedStatement ps = connection.prepareStatement(
                    """
                    INSERT INTO jdbc_batch_probe(id, payload)
                    VALUES (?, ?)
                    """
                )) {

                for (long id = 101L; id <= 105L; id++) {
                    ps.setLong(1, id);
                    ps.setString(2, "probe-" + id);
                    ps.addBatch();
                }

                int[] counts = ps.executeBatch();
                System.out.println(Arrays.toString(counts));
            }

            // This is a probe that does not leave permanent DB changes.
            connection.rollback();
        } catch (SQLException | RuntimeException ex) {
            connection.rollback();
            throw ex;
        } finally {
            connection.setAutoCommit(originalAutoCommit);
        }
    }
}
~~~

The snippet above is for a **connection opened directly from DataSource**, not a connection provided by Hibernate `Session.doWork` and managed by Hibernate. If the environment uses connection pooling/a transaction manager, do not manually change autocommit on a connection already enlisted by the framework in an outer transaction. In integration tests with `@Transactional`, the transaction manager can handle rollback.

If the fixture might already contain IDs 101–105, use dedicated guaranteed test IDs or appropriate cleanup. Rerunning should not cause tests to fail due to unintended key collisions.

### 7.3. Meaning of the update counts array

A successful `executeBatch()` returns an `int[]` in the order the commands were passed to `addBatch()`. Elements can be:

- A non-negative number: the number of affected rows reported by the driver.
- `Statement.SUCCESS_NO_INFO` (value -2): the command succeeded, but the driver does not provide an exact row count.
- In situations where the driver **continues processing after an error** and throws `BatchUpdateException`, the exception's counts array may contain `Statement.EXECUTE_FAILED` (value -3).

Do not interpret `SUCCESS_NO_INFO` as failure; it means no exact update count is available. Do not automatically treat a value of 0 as success for a statement that must affect exactly one row; it may indicate the WHERE predicate matched nothing.

For optimistic locking, Hibernate may need **exact row counts** to detect version update failures. Thus, even if a driver supports batching, if counts are inaccurate, batching versioned DML may need tuning via settings/provider.

### 7.4. This test still does not prove Hibernate is batching

A JDBC test proves the driver accepts `addBatch/executeBatch`. To prove **Hibernate** is batching:
1. Enable `hibernate.jdbc.batch_size`.
2. Run an ORM workload with an eligible mapping.
3. Use a JDBC proxy/driver trace/ORM metrics to observe `addBatch` and `executeBatch` calls.
4. Check the number of SQL templates, batch sizes, and actual timings.
5. Compare against `batch_size=0` while keeping other factors identical.

Distinguish testing **capability** from testing **actual use**.

## 8. The most critical condition for INSERTs: primary key generation strategy

### 8.1. Why can `GenerationType.IDENTITY` disable INSERT batching?

With IDENTITY, the database usually determines the ID after the INSERT. Hibernate needs to know the identifier to manage entity identity and references/associations. This can force the INSERT to happen early, losing the ability to group multiple INSERTs.

The Hibernate User Guide 6.6 explicitly states that Hibernate **does not perform JDBC INSERT batching for entities using the IDENTITY generator** in the described processing path.

~~~java
@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    protected Product() {}
}
~~~

Even with configuration:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
~~~

INSERTs for an entity using IDENTITY as above may still not be grouped as expected. **Do not just increase the batch size when you see individual INSERTs; check the ID generator first.**

### 8.2. `GenerationType.SEQUENCE` is generally more favorable

On DBs supporting sequences, Hibernate can obtain identifiers before issuing INSERTs, creating favorable conditions for grouping multiple entity inserts:

~~~java
@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_seq"
    )
    @SequenceGenerator(
        name = "product_seq",
        sequenceName = "product_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    protected Product() {}

    public Product(String name) {
        this.name = name;
    }
}
~~~

`allocationSize = 50` is an example of an identifier allocation/optimizer strategy, **not** the JDBC batch size. It can reduce the number of sequence calls needed, depending on generator/provider config.

Verify against the real DB sequence and migration/schema; do not arbitrarily change `allocationSize` on a running system without evaluating impacts on ID allocation, sequence increments, and multiple application instances.

### 8.3. Assigned IDs can also batch, but uniqueness must be managed

~~~java
@Entity
public class Product {
    @Id
    private Long id;

    private String name;

    // Constructor/getters ...
}
~~~

If the application assigns valid IDs before persist and the INSERTs use the same SQL template, Hibernate can group them. However, the application must ensure ID uniqueness and handle concurrency itself. Choosing assigned IDs solely for a benchmark may not be a sound design decision.

### 8.4. `GenerationType.AUTO` does not specify the batching path

AUTO depends on the Hibernate version, dialect, and database capabilities. It may choose sequence, table, or another mechanism. You cannot conclude an entity will definitely batch just because the annotation is AUTO.

Inspect the actual SQL, the generator Hibernate actually uses, and the Javadoc/dialect.

### 8.5. Summary table

| ID Strategy | Typical behavior | Impact on INSERT batching |
|---|---|---|
| `IDENTITY` | ID must be retrieved from INSERT result | Hibernate ORM usually does not batch these inserts |
| `SEQUENCE` | ID can be allocated before INSERT | Usually favorable for batching |
| Assigned ID | ID provided by code | Can batch if SQL is compatible |
| `AUTO` | Provider/dialect choice | Must verify actual generator used |
| UUID/application-generated | ID known in Java before INSERT | Can be favorable, still depends on mapping/SQL |

Do not switch IDENTITY to SEQUENCE purely for throughput when the DB does not support sequences or migration is unsafe. Benchmarks and architectural constraints decide.

## 9. Hibernate INSERT pattern: configuration + EntityManager + flush/clear

### 9.1. Example Entity for batch demo

~~~java
@Entity
@Table(name = "imported_products")
public class ImportedProduct {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "import_product_seq")
    @SequenceGenerator(
        name = "import_product_seq",
        sequenceName = "import_product_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    protected ImportedProduct() {}

    public ImportedProduct(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }
}
~~~

### 9.2. Single transaction, chunked flush and clear

~~~java
@Transactional
public void importProducts(List<ProductInput> inputs) {
    final int flushInterval = 250;

    for (int i = 0; i < inputs.size(); i++) {
        ProductInput input = inputs.get(i);

        entityManager.persist(
            new ImportedProduct(input.sku(), input.name())
        );

        if ((i + 1) % flushInterval == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
~~~

Assuming the project configured a batch size of 25 or 50. In the example:
- **JDBC batch size** might be 25.
- **Flush/clear interval** is 250.
- **Transaction size** is all of `inputs` (since `@Transactional` wraps the whole method).

Hibernate can send multiple batches during each flush. `clear()` helps reduce the number of managed objects held in the persistence context, without committing the transaction. If `inputs` is very large, the transaction can still hold locks/undo/WAL and a connection for a long time; consider splitting into multiple transaction chunks according to atomicity requirements.

### 9.3. Why not flush/clear after every entity?

~~~java
for (ProductInput input : inputs) {
    entityManager.persist(
        new ImportedProduct(input.sku(), input.name())
    );

    entityManager.flush();
    entityManager.clear();
}
~~~

This keeps the context small, but each flush usually has only one entity INSERT to execute, losing the opportunity to group 25 INSERTs into one JDBC batch. The flush/clear interval must be chosen large enough to let batching form, yet not so large that the context exceeds the memory budget.

### 9.4. Why not persist 500,000 entities and flush at the end?

The persistence context must retain managed objects, the identity map, snapshots/actions, and possibly collections. When it grows too large:
- JVM memory/GC increases.
- Flushing/dirty checking takes a long time.
- Connection/transaction is held too long.
- On error, rollback must undo a massive amount of work.
- A batch size of 50 does not automatically release already-persisted Java objects.

Both **batch size** and **flush/clear policy** are needed; they do not replace each other.

### 9.5. Caution when clearing in a large unit of work

`entityManager.clear()` detaches **all** managed entities in the context, not just the newly added ImportedProducts. If the transaction still has entities in another domain being modified that have not been flushed, clearing can discard pending changes. Therefore, import jobs should use a dedicated transaction/context when appropriate, or manage flushing/detaching deliberately.

When building parent/child graphs, clear can detach a parent that subsequent code still needs as a managed reference. Plan entity lifecycles and cascades; do not copy-paste a single snippet blindly across all relationships.

## 10. UPDATE and DELETE: batching depends on SQL template, version, and ordering

### 10.1. Entity-level UPDATE can batch

~~~java
@Transactional
public void increasePrices(List<Long> productIds) {
    List<ImportedProduct> products = entityManager.createQuery(
        "select p from ImportedProduct p where p.id in :ids",
        ImportedProduct.class
    ).setParameter("ids", productIds)
     .getResultList();

    for (ImportedProduct p : products) {
        p.raisePrice(...); // Assuming entity has corresponding domain method.
    }

    entityManager.flush();
}
~~~

This is an illustration with a placeholder for the domain method; when entity SQL UPDATEs have the same shape and belong to the same transaction, Hibernate can batch them. In real code, a price field must be declared and the corresponding domain method implemented. Do not treat this example as a standalone compilable class.

### 10.2. ORDER_UPDATES

~~~properties
hibernate.order_updates=true
~~~

Hibernate can order entity UPDATE actions by entity type/identifier. This can:
- Increase the number of statements with the same SQL sitting next to each other.
- Reduce some deadlock scenarios when multiple transactions update the same keys in different orders.
- Add CPU/memory cost for sorting.

Do not enable it merely because "it might reduce deadlocks"; benchmark with real contention and throughput.

### 10.3. Versioned entities and update counts

Entity:

~~~java
@Version
private long version;
~~~

An entity-level optimistic update usually takes the form:

~~~sql
UPDATE imported_products
SET name = ?, version = ?
WHERE id = ? AND version = ?;
~~~

If the SQL statement updates 0 rows because the version has changed, Hibernate needs to detect the conflict. When the driver processes a batch and returns `SUCCESS_NO_INFO` or inaccurate counts, Hibernate may struggle to determine which statement failed.

The `hibernate.jdbc.batch_versioned_data` setting in supported versions controls whether DML of versioned entities is batched. Hibernate ORM 6.6 `BatchSettings` notes the default is usually true but can vary by dialect. When driver counts are unreliable, consider appropriate configuration/version settings and test optimistic-lock conflicts against the target DB; do not drop optimistic locking checks for throughput.

### 10.4. @DynamicUpdate can make SQL less uniform

If an entity has `@DynamicUpdate`, Hibernate generates an UPDATE depending on which columns actually changed. Two Products:
- A changes only `name`.
- B changes only `price`.

Different SQL shapes:

~~~sql
UPDATE products SET name = ? WHERE id = ?;
UPDATE products SET price = ? WHERE id = ?;
~~~

They may not belong to the same PreparedStatement batch. `@DynamicUpdate` helps in some workloads to avoid updating unchanged columns, but can reduce batching opportunities. Evaluate the trade-off rather than removing the annotation by default.

### 10.5. DELETE and cascade

Deleting multiple entities with the same SQL DELETE shape can batch. However:
- FK relationships dictate parent/child ordering.
- Cascades can generate multiple SQL templates and small batches.
- Callbacks, orphanRemoval, and version checks affect the entity lifecycle.
- There is no general `order_deletes` setting that guarantees grouping all cascade deletes as desired.
- DB cascade and entity-level cascade have different semantics.

If the goal is solely conditional bulk deletion, HQL bulk DELETE or set-based SQL may be more suitable, though it **bypasses entity lifecycle/cascade semantics**; that is a separate decision, not "a larger batch size".

## 11. The JDBC driver can optimize batches in its own way

Hibernate decides **when to call JDBC batching**; the driver decides **what to send down to the database**. A driver may send multiple executions in a single protocol request, rewrite SQL into a multi-values INSERT, or keep them as separate commands.

Hence there are two different questions:

1. Does Hibernate actually call `PreparedStatement.addBatch()/executeBatch()`?
2. Does the driver/database turn those calls into an operation with fewer round trips and better efficiency?

### 11.1. PostgreSQL JDBC: `reWriteBatchedInserts`

pgJDBC has a connection option with the exact name:

~~~properties
reWriteBatchedInserts=true
~~~

Illustrative JDBC URL example:

~~~text
jdbc:postgresql://db-host:5432/catalog?reWriteBatchedInserts=true
~~~

Per pgJDBC documentation, this option allows rewriting eligible batched INSERTs into multi-values SQL when the driver can. Conceptually:

~~~sql
-- Executions using the same SQL shape:
INSERT INTO products(sku, name) VALUES (?, ?);
INSERT INTO products(sku, name) VALUES (?, ?);
INSERT INTO products(sku, name) VALUES (?, ?);

-- May be rewritten by the driver equivalently to:
INSERT INTO products(sku, name)
VALUES (?, ?), (?, ?), (?, ?);
~~~

That is a **logical example**, not meaning Hibernate directly generates multi-values statements across all versions. SQL characteristics, generated keys, RETURNING clauses, statement types, and driver versions can restrict rewriting.

pgJDBC documentation also mentions `reWriteBatchedInsertsSize` to cap how many rows are combined; this is a **driver-level rewrite cap**, completely distinct from `hibernate.jdbc.batch_size`. The driver must respect PostgreSQL/protocol bind parameter limits.

**Note the property spelling:** `reWriteBatchedInserts` has a capital `W` in the middle. Do not rename it to `rewriteBatchInserts` and assume the driver understands it.

### 11.2. MySQL Connector/J: `rewriteBatchedStatements`

MySQL Connector/J has the option:

~~~properties
rewriteBatchedStatements=true
~~~

Illustrative JDBC URL:

~~~text
jdbc:mysql://db-host:3306/catalog?rewriteBatchedStatements=true
~~~

When eligible, Connector/J can rewrite prepared batched INSERT/REPLACE statements into multi-values queries. Driver docs note that rewriting can affect generated keys/update counts in special cases, especially `INSERT ... ON DUPLICATE KEY UPDATE`.

Do not view this option as a "toggle to enable Hibernate batching". All of the following are needed:

1. Hibernate actually creates JDBC batches for the workload.
2. The JDBC driver supports it and the option is active on the right DataSource.
3. The SQL statement shape satisfies rewrite conditions.
4. The database has sufficient capacity for the number of rows/packet/parameters.

A prepared statement batch written using proper JDBC API can still run when the rewrite option is off; only how the driver sends requests and performance differ.

### 11.3. SQL Server, Oracle, H2, and other drivers

There is no uniform rewrite property across all JDBC drivers. Each vendor/version has its own behavior regarding batch updates, statement caching, array binding, generated keys, server protocols, and update counts.

For non-PostgreSQL/MySQL databases:

- Read the official JDBC driver documentation.
- Run `DatabaseMetaData.supportsBatchUpdates()` on the right connection.
- Run an `addBatch/executeBatch` probe with realistic SQL workload patterns.
- Compare driver versions and options.
- Check DB query/protocol metrics and execution plans if available.
- Pay attention to generated keys, optimistic locking, and batch partial-failure semantics.

Do not copy `rewriteBatchedStatements=true` to PostgreSQL or `reWriteBatchedInserts=true` to Oracle expecting it to work.

### 11.4. Driver options do not solve IDENTITY in Hibernate

If Hibernate must INSERT immediately to obtain the IDENTITY value, the driver has no pending insert executions to rewrite. Enabling a driver option cannot automatically turn INSERTs that Hibernate did not batch into an effective batch.

The verification chain should be:

~~~text
Hibernate mapping / ID generator eligible?
              |
             yes
              v
hibernate.jdbc.batch_size > 0 ?
              |
             yes
              v
Multiple SQL executions with same shape?
              |
             yes
              v
Driver supportsBatchUpdates()?
              |
             yes
              v
Does Hibernate actually call executeBatch()?
              |
             yes
              v
Driver rewrite/protocol options & DB performance
~~~

## 12. Batch size limits and payload size

### 12.1. Why is a larger size not necessarily faster?

Suppose 100,000 INSERTs and batch sizes of 1, 10, 25, 50, 200, 1,000. Initially, increasing batch size can reduce overhead; beyond a threshold, however:
- The driver must hold many parameter sets in memory.
- The DB takes longer to process a large batch, increasing latency/lock wait.
- Packet/bind parameter limits can be hit.
- Generated keys/update count mapping can become complex.
- When an execution fails, pinpointing the failing row becomes harder.
- Too large a batch can make retries/rollbacks heavy and reduce fairness between requests.

**Choose batch size by benchmarking**, there is no universal "best" value of 1,000 or 10,000 across all databases.

### 12.2. Batch size and parameter count

Suppose an INSERT has 12 bind parameters and the driver rewrites 400 rows into one multi-values SQL; a rough calculation is:

~~~text
12 parameters / row × 400 rows = 4,800 bind parameters
~~~

Some databases/protocols limit the number of bind parameters per statement. The driver may split the batch internally, but you should not rely on that and ignore the limits.

If each row contains CLOB/BLOB or large JSON, a batch size of 50 can create a much heavier payload than a batch size of 50 with three numeric columns.

### 12.3. Batch size differs from bulk commit size

Example:
- Batch size = 50.
- Flush interval = 500.
- Transaction chunk = 5,000.

One transaction has 10 flush intervals, and each flush can contain roughly 10 batches when SQL is uniform. Naturally, actual numbers also depend on mapping and driver.

Choose transaction chunk based on:
- Business atomicity: must an import be all-or-nothing or can chunks commit separately?
- Lock duration, WAL/undo size, and statement timeout.
- Connection pool availability.
- Retry semantics.
- Checkpoint size and idempotency on crash.
- Ability to reconcile committed record counts.

Do not "reduce batch size" to solve every long-transaction problem; sometimes you need to reduce the **transaction chunk**, not the JDBC batch.

### 12.4. Create a minimal benchmark table

| Batch size | Driver rewrite | Flush interval | Transaction chunk | Rows/s | p95 latency | JVM heap/GC | DB CPU |
|---:|---|---:|---:|---:|---:|---|---|
| 0 | off | 250 | 2,500 | measure | measure | measure | measure |
| 10 | off | 250 | 2,500 | measure | measure | measure | measure |
| 25 | off | 250 | 2,500 | measure | measure | measure | measure |
| 50 | off | 250 | 2,500 | measure | measure | measure | measure |
| 25 | on | 250 | 2,500 | measure | measure | measure | measure |
| 50 | on | 250 | 2,500 | measure | measure | measure | measure |

This is a collection template, **not actual experimental figures**. If a driver does not support rewrite, record "not applicable" instead of on/off.

### 12.5. Do not assume batching improves single-row latency

Batching typically suits the throughput of multi-row jobs. For a REST endpoint that creates only a single entity, batching may not help, and waiting too long to group operations is counterproductive. Optimizing endpoint latency and batch-import throughput may require separate configurations or processing paths.

## 13. How to tell if Hibernate is actually calling executeBatch?

### 13.1. SQL logging has limitations

Enabling Hibernate SQL logging may show multiple identical INSERT lines:

~~~sql
insert into products (name, sku, id) values (?, ?, ?)
insert into products (name, sku, id) values (?, ?, ?)
insert into products (name, sku, id) values (?, ?, ?)
~~~

**Seeing multiple INSERT lines in logs is not enough to conclude batching is off.** Hibernate still executes multiple logical SQL statements, while the driver may receive them via `addBatch` rather than individual `executeUpdate` calls.

Similarly, seeing one SQL template line does not prove there was only one network request. Different layers of observation require corresponding tools.

### 13.2. Hibernate statistics and session metrics

You can enable:

~~~properties
hibernate.generate_statistics=true
~~~

Hibernate provides the Statistics API and session/event logs depending on version. You can observe entity inserts/updates/deletes, prepared statements, flushes, and in some session metrics, JDBC batch counts/total batching time.

However:
- `Statistics.getEntityInsertCount()` counts entity inserts, not network round-trips.
- `getPrepareStatementCount()` does not necessarily equal the number of batch executions.
- Metric names/units and log categories vary across Hibernate versions.
- Logging/statistics have overhead, so use them purposefully in tests/benchmarks.

Example code reading a few Hibernate counters:

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory factory = entityManagerFactory.unwrap(
    SessionFactory.class
);

Statistics stats = factory.getStatistics();

System.out.println("Entity inserts = " + stats.getEntityInsertCount());
System.out.println("Prepared statements = " +
                   stats.getPrepareStatementCount());
~~~

Read counters right after the benchmark window, avoiding interference from other traffic or prior transactions. A low counter does not by itself verify the number of `executeBatch` calls sent.

### 13.3. JDBC proxy or driver-level tracing

To verify JDBC methods directly:
- Use an appropriate `DataSource` proxy/instrumentation that can log/count `PreparedStatement.addBatch()`, `executeBatch()`, and sizes.
- Or use official JDBC driver tracing if the driver supports it.
- Or use a profiler/APM instrumenting JDBC at the method level.
- Combine with DB monitoring to inspect request counts and execution times.

**Illustrative** observed output example:

~~~text
PreparedStatement:
  INSERT INTO imported_products (name, sku, id) VALUES (?, ?, ?)

addBatch calls:     25
executeBatch calls: 1
batch size observed:25
~~~

If in reality there is only 1 `addBatch()` per `executeBatch()`, look for causes in ID generation, SQL shape, flush interval, or action ordering.

Do not enable full SQL/bind-value tracing in production if sensitive data/PII is present; logs can contain SKUs, emails, tokens, or business data.

### 13.4. Database-side query metrics

When driver rewrite is enabled, a DB monitor may see multi-values statements or a packaging format different from Hibernate's SQL logger. Combine:
1. Hibernate action counts.
2. JDBC `executeBatch` counts.
3. Driver rewrite/protocol info.
4. DB CPU/IO/locks/statement duration.
5. End-to-end job duration.

Each layer answers a different question.

### 13.5. Testing via proxy does not replace DB integration tests

A proxy recording `executeBatch()` proves the ORM used JDBC batching, but does not prove the database committed the right number of rows, that row counts work with `@Version`, or that driver rewrite did not break generated keys. Results and transaction behavior must be verified against a real DB.

## 14. Controlled benchmarking plan

To decide production configuration, design an experiment on the same DB schema and a representative dataset:

### 14.1. Independent variables

Try changing **one parameter at a time**:
- `hibernate.jdbc.batch_size`: 0, 10, 25, 50...
- `hibernate.order_inserts`: false/true.
- `hibernate.order_updates`: false/true.
- Driver rewrite option: off/on if available.
- Identifier strategy: SEQUENCE/IDENTITY only when design-meaningful and supported by the real schema.
- Flush interval and transaction chunk, keeping them fixed while investigating batch size alone.

### 14.2. What must be kept constant

- Record count and column count.
- Payload size.
- SQL type (INSERT or UPDATE; with/without `@Version`).
- Indexes, triggers, FK constraints.
- Cache, Hibernate statistics/logging settings.
- Connection pool size and concurrent job level.
- Warm-up/JVM/driver connection conditions.
- Database server load/latency.
- Transaction isolation and commit frequency.

If a test turns on driver rewrite while simultaneously increasing transaction size, the gain cannot be attributed solely to batch_size.

### 14.3. Metrics to collect

| Metric | Meaning |
|---|---|
| Rows committed / second | True job throughput |
| End-to-end total duration | Total import time |
| `executeBatch()` calls | Number of batches received by driver |
| Average/percentile observed batch size | Whether enough SQLs are grouped |
| SQL errors/retries | Reliability |
| DB CPU, IO, locks/WAL | Database-side impact |
| Heap/GC and entity count | Java-side impact |
| Connection hold time | Connection pool impact |
| p95/p99 if serving online requests | Tail latency |
| Optimistic-lock conflicts | Correctness of versioned UPDATE |

### 14.4. Verify business outcomes too

After benchmarking, do not just measure time: verify committed row count, unique constraints, generated IDs, version increments, FK relationships, and data accuracy. A configuration that is very fast but drops rows, returns wrong counts, or loses optimistic-lock conflicts is not a good configuration.

### 14.5. Benchmark conclusions must include context

Example of proper reporting:

> With Hibernate X, driver Y, PostgreSQL Z, and the test INSERTing 100,000 products without LOBs, batch size 25 achieved higher throughput than the baseline under A/B test conditions.

Do not generalize this conclusion into "batch size 25 is always optimal for every database and every workload".

## 15. Errors in JDBC batches and the meaning of BatchUpdateException

A batch can contain many parameter sets. If one row violates a unique constraint, foreign key, NOT NULL, or has invalid data, the issue is not merely "SQL failed": the application must also understand **transaction state, update counts, and retry policy**.

### 15.1. When an execution fails

JDBC has `java.sql.BatchUpdateException`, a subclass of `SQLException`. Inside the exception you can find:
- SQLState and vendor error code.
- DB error message.
- `getUpdateCounts()` or `getLargeUpdateCounts()`.
- Nested SQL exceptions via `getNextException()`.

The driver may stop at the failing item or continue processing remaining items in the batch, depending on contract/driver behavior. Therefore, the update-count array on exception **does not always have the same length or shape** across all drivers.

### 15.2. Exception handling in plain JDBC

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "insert into jdbc_batch_probe(id, payload) values (?, ?)"
    )) {

    for (ProbeRow row : rows) {
        ps.setLong(1, row.id());
        ps.setString(2, row.payload());
        ps.addBatch();
    }

    ps.executeBatch();

} catch (BatchUpdateException ex) {
    int[] counts = ex.getUpdateCounts();
    System.err.println("Batch failed, counts length=" + counts.length);
    System.err.println("SQLState=" + ex.getSQLState());

    SQLException nested = ex.getNextException();
    while (nested != null) {
        System.err.println("DB error: " + nested.getMessage());
        nested = nested.getNextException();
    }

    throw ex; // Transaction owner will roll back.
}
~~~

In real applications, do not log all SQL bind values containing sensitive data. Keep SQLState/vendor code and correlation ID for diagnosis. Do not catch the exception and proceed to commit as if the batch succeeded.

### 15.3. Why must the entire transaction be rolled back after an error?

Some DBs like PostgreSQL mark the current transaction as aborted after an SQL error; subsequent commands will fail until rollback. Other DBs/drivers have different details, but the safe rule is:

- Establish clear transaction boundaries.
- When batch flush/executeUpdate fails, **roll back** that transaction.
- Do not continue using a failed Hibernate `Session` as if its state were consistent.
- Record which chunks succeeded/committed.
- Retry in a **new transaction/session** when the error is classified as retryable.

If a batch has 50 elements and element 23 fails, do not assume the preceding 22 elements have **committed**. They may only have been executed while the transaction still awaits commit; rollback can undo all of them.

### 15.4. Retrying requires idempotency

If a job receives data from a queue/file:
- Have a clear business key/unique key, such as `external_id` or `sku`.
- Record checkpoints after transaction commit, not after `flush()`.
- Avoid infinite retries on unrecoverable data constraint errors.
- Deadlock/serialization failures can be retried with limits/backoff.
- If using upsert, check driver/DB semantics and update counts.
- If commit result is uncertain due to timeout/connection drop, reconcile using the idempotency key instead of inserting duplicates.

A large batch can make the retry scope heavier; this is a factor to weigh alongside throughput.

### 15.5. Identifying the failing row in a batch

`BatchUpdateException.getUpdateCounts()` can help identify succeeded/failed executions, though not every driver returns exact indexes when rewriting into multi-values. Drivers may even report `SUCCESS_NO_INFO` for many items.

If per-record diagnosis is required:
- Attach input index/business ID to application-level logs, avoiding logging secrets.
- When a chunk fails, roll back and try splitting the chunk/group into smaller pieces in an appropriate environment if cost allows.
- Staging tables with SQL validation can be used to isolate errors.
- Do not attempt to commit "rows that look like they succeeded" if the transaction is already in an invalid state.

### 15.6. Optimistic locking errors in a batch

When updating managed entities with `@Version`, if a row no longer has the expected version, Hibernate may throw an exception during flush/executeBatch/commit depending on timing.

Do not disable optimistic locking or accept unknown counts for performance without evaluating lost-update risks. Run an integration test with competing updates on the exact deployed JDBC driver/version.

## 16. A practical job: choosing batch size, flush interval, and independent transaction chunks

Suppose 100,000 products need to be loaded. Goals:
- An error in a 2,000-record group does not cancel all already-committed groups.
- The persistence context does not hold more than 200 entities at a time.
- Experimental JDBC batch size is 25.
- The job has checkpoints and idempotency keys for retries.

### 16.1. Configuration

~~~properties
spring.jpa.properties.hibernate.jdbc.batch_size=25
spring.jpa.properties.hibernate.order_inserts=true
~~~

### 16.2. Splitting transactions per chunk using a separate service

Guided example:

~~~java
@Service
public class ProductImportJob {

    private final ProductImportChunkService chunkService;

    public ProductImportJob(ProductImportChunkService chunkService) {
        this.chunkService = chunkService;
    }

    public void importAll(List<ProductInput> all) {
        final int transactionChunkSize = 2_000;

        for (int start = 0; start < all.size();
             start += transactionChunkSize) {

            int end = Math.min(
                start + transactionChunkSize, all.size()
            );

            List<ProductInput> chunk = all.subList(start, end);

            chunkService.persistChunk(chunk);

            // Update checkpoint only after the persistChunk
            // transaction has committed successfully.
        }
    }
}
~~~

Chunk service:

~~~java
@Service
public class ProductImportChunkService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void persistChunk(List<ProductInput> chunk) {
        final int flushInterval = 200;

        for (int i = 0; i < chunk.size(); i++) {
            ProductInput input = chunk.get(i);

            em.persist(new ImportedProduct(
                input.sku(), input.name()
            ));

            if ((i + 1) % flushInterval == 0) {
                em.flush();
                em.clear();
            }
        }

        em.flush();
        em.clear();
    }
}
~~~

Key takeaways:

- `ProductImportJob` and `ProductImportChunkService` are two distinct Spring beans, so calls go through the proxy and trigger the transaction interceptor.
- In this example, the outer job does **not** have `@Transactional` wrapping all chunks; if it did, default `REQUIRED` on the inner method would join the outer transaction and stop committing per chunk.
- If the program runs inside an existing outer transaction, use appropriate propagation/design (e.g., `REQUIRES_NEW` carefully evaluated) to ensure independent transaction chunks.
- The `inputs` data held in memory still occupies its own heap; flush/clear only releases managed ORM state, not the entire input list.
- Checkpoints must be recorded safely in case a crash occurs between DB commit and saving the checkpoint. Use idempotency keys to avoid duplicate inserts on rerun.
- With entity graphs having cascades, clearing every 200 may detach objects still needed by code; design around aggregate boundaries.

This is an illustrative architecture, not a mandatory rule to split every import into 2,000 rows/transaction. If the entire file must be atomic, a single full transaction or staging/activation design is required.

### 16.3. Sample configuration table

| Setting | Initial value | What to measure/evaluate |
|---|---:|---|
| JDBC batch size | 25 | How many executions are grouped, throughput |
| Flush/clear interval | 200 | JVM memory, dirty checking, batch fullness |
| Transaction chunk | 2,000 | Locks, WAL/undo, retry, atomicity |
| `order_inserts` | true | Sort cost vs actual batches |
| `order_updates` | Per workload | Deadlock/throughput on UPDATE |
| Driver rewrite | Per driver, test enabling | Generated keys and DB protocol |
| Connection pool | Per concurrency | Connection wait and DB capacity |
| Entity generator | SEQUENCE when design fits | INSERT grouping ability, sequence allocation |

## 17. Scenarios where batching is ineffective despite batch size being enabled

### 17.1. Hibernate does not emit enough compatible executions

For example, saving only 8 products in a transaction with batch size 50. There may only be one batch of 8 elements; that is not a bug just because it did not reach 50.

If each request saves only one entity, the benefit of batching will be minimal compared to a large import job.

### 17.2. IDENTITY generator

Even when the driver has `supportsBatchUpdates=true`, Hibernate ORM does not group INSERTs of IDENTITY entities in the standard processing path because it needs the identifier after INSERT. Check actual annotations/SQL.

### 17.3. Too many SQL templates

Entity inheritance mappings, audit rows, secondary tables, cascade association tables, dynamic INSERTs/UPDATEs, or interleaved entity types fragment batches.

`hibernate.order_inserts`/`order_updates` help in some cases, but do not turn every SQL statement into the same template.

### 17.4. Flushing too frequently

If you do `persist → flush → clear` on every row, Hibernate must execute SQL when the batch has only 1 entry. Choose a flush interval large enough relative to batch size.

### 17.5. Driver metadata is true, but driver does not rewrite

`supportsBatchUpdates()` only confirms JDBC batch capability. To achieve multi-values INSERT on PostgreSQL/MySQL, you need the right driver option/version/SQL shape; without rewrite, it can still batch at the protocol level. Compare execution metrics rather than relying on option names.

### 17.6. LOBs, generated keys, triggers, upserts, and vendor-specific SQL

Certain SQL needing generated keys/RETURNING, BLOB streaming, ON CONFLICT/ON DUPLICATE KEY, or stored procedures can cause the driver to limit batching/rewriting or change update-count semantics. Read vendor docs and probe with real queries.

### 17.7. Large batches, but the database is already saturated

When the DB is bottlenecked on CPU/IO/locks, increasing batch size may not improve things and may even increase tail latency. Use server-side metrics; do not "blame Hibernate" if database capacity is the main bottleneck.

### 17.8. Transactions are too long

Even with effective batching, a transaction holding connections/locks/undo for a long time can still slow the system down. Tune transaction chunk independently from JDBC batch size.

### 17.9. Misinterpreted SQL logs

Many INSERT lines in Hibernate's SQL log **do not prove** the driver is not batching. JDBC-level instrumentation or appropriate metrics are needed to confirm `executeBatch` counts.

## 18. Troubleshooting table

| Symptom | Common cause | Verification step |
|---|---|---|
| Set `batch_size=50` yet still individual INSERTs | IDENTITY generator | Check `@GeneratedValue`, dialect |
| Only batch size 1 | Flush every entity, changing SQL shape | Check flush interval and JDBC instrumentation |
| `supportsBatchUpdates() = false` | Driver/DB does not advertise support | Check driver version, DB capabilities |
| `supportsBatchUpdates() = true` yet slow | Driver rewrite off or DB bottleneck | Benchmark and EXPLAIN/DB metrics |
| PgJDBC does not rewrite INSERTs | Wrong option, ineligible statement | `reWriteBatchedInserts`, generated keys, driver version |
| MySQL does not rewrite INSERTs | Wrong option or statement shape | `rewriteBatchedStatements`, driver docs |
| Log shows many identical SQLs | SQL log records logical executions | Use proxy to measure `executeBatch` |
| INSERTs don't batch despite SEQUENCE | Cascades/different SQL, missing config | Entity SQL shape/ordering/statistics |
| UPDATE batching ineffective | `@DynamicUpdate`, versioned DML, ordering | Compare SQL templates and counts |
| Optimistic-locking error appears at flush | Batched UPDATE version mismatch | Check concurrent writers, transactions |
| Versioned UPDATE batching has inaccurate counts | Driver returns `SUCCESS_NO_INFO`/wrong counts | Test driver/version, configure accordingly |
| Import hits OutOfMemory | L1 context holds too many entities | Chunked flush/clear |
| Import holds connection too long | Transaction too large | Reduce transaction chunk |
| Lost pending modifications after clear | Clear before flush | Flush before clear when needed |
| Huge batch throws packet/parameter error | DB/driver limits | Reduce size, check bind params/LOBs |
| Duplicate key error mid-batch | Input has duplicates, not idempotent | Unique validation, rollback chunk, replay-safe |
| Partial counts make failing row hard to find | Driver continue/stop/rewrite behavior | `BatchUpdateException`, isolate chunk |
| Upsert counts don't match row count | Vendor-specific DML/rewrite semantics | Read driver docs, inspect DB |
| JDBC probe passes yet Hibernate doesn't batch | Ineligible ORM mapping | Check ID generator, flush, SQL shape |
| Hibernate stats show huge INSERT count | Entity action count is not batch count | Count JDBC executeBatch separately |
| Raising size from 25 to 500 lowers throughput | DB/driver/heap/retry overhead | Benchmark by throughput/latency |
| Cache/triggers cause wrong results | External writes, post-insert generated data | Design appropriate refresh/invalidation |
| SQL batch fails yet code commits | Incorrect exception handling | Roll back transaction, do not reuse failed session |

## 19. Practice exercises

### Exercise 1 — Batch size is off

~~~properties
hibernate.jdbc.batch_size=0
~~~

**Question:** Is Hibernate's default JDBC statement batching enabled?

**Answer:** No. A value of 0 disables this mechanism.

### Exercise 2 — Supported or not?

~~~java
boolean supported =
    connection.getMetaData().supportsBatchUpdates();
~~~

**Question:** Does returning `true` prove Hibernate called `executeBatch`?

**Answer:** Not yet. It only means the driver advertises support. You need to test the Hibernate workload with instrumentation.

### Exercise 3 — 12 commands, batch size 5

**Question:** With 12 compatible executions, how many batches might there be when everything is flushed?

**Answer:** In a simple model: 5 + 5 + 2 forming three batches; in practice the ORM/driver might split differently.

### Exercise 4 — 100,000 INSERTs without batching

Entity uses `@GeneratedValue(strategy = GenerationType.IDENTITY)`.

**Question:** Will increasing `batch_size` from 20 to 200 definitely solve it?

**Answer:** No. IDENTITY can force immediate INSERT execution to retrieve the key, preventing Hibernate from grouping INSERTs in the standard way.

### Exercise 5 — SEQUENCE and allocationSize

Entity uses `@SequenceGenerator(allocationSize = 50)`; Hibernate batch size = 25.

**Question:** Do the two values 50 and 25 mean the same thing?

**Answer:** No. 50 relates to the sequence identifier allocation range; 25 is the JDBC statement batch size.

### Exercise 6 — Flush/clear every entity

A job persists each row and immediately calls `flush(); clear();`.

**Question:** Why are the actual batches small?

**Answer:** There are too few pending executions at each flush. A larger interval is needed when memory/transactions permit.

### Exercise 7 — Three different limits

Batch size 25, flush interval 250, transaction chunk 2,500.

**Question:** Does one transaction correspond to one JDBC batch?

**Answer:** No. One transaction can encompass many flushes and many JDBC batches.

### Exercise 8 — Wrong driver property

Configuring a PostgreSQL URL with `rewriteBatchedStatements=true`.

**Question:** Will pgJDBC definitely understand this option?

**Answer:** No. pgJDBC uses `reWriteBatchedInserts` for the described rewrite capability; `rewriteBatchedStatements` is a MySQL Connector/J option.

### Exercise 9 — Logging many INSERTs

The Hibernate SQL log displays 30 identical INSERT lines.

**Question:** Is each line definitely a separate network round-trip?

**Answer:** No. JDBC driver instrumentation/metrics are required.

### Exercise 10 — Driver counts

`executeBatch()` returns `[-2, -2, -2]`.

**Question:** Are these three errors?

**Answer:** No. `-2` represents `Statement.SUCCESS_NO_INFO`; the driver reports success without knowing the exact row count.

### Exercise 11 — Optimistic locking

The driver returns inaccurate update counts when batching UPDATEs with `@Version`.

**Question:** What can this affect?

**Guidance:** Hibernate may fail to properly verify row-level version conflicts. Test and adjust versioned DML batching according to Hibernate/dialect.

### Exercise 12 — Concurrent requests

`hibernate.order_updates=true` is enabled.

**Question:** Does this guarantee zero deadlocks?

**Answer:** No. Ordering can reduce certain deadlock patterns, but does not replace transaction/locking design.

### Exercise 13 — Batch fails mid-way

The driver throws `BatchUpdateException` after the 23rd statement.

**Question:** Should you continue and commit the whole chunk?

**Answer:** You should not. Roll back the transaction, diagnose the failure, and retry under an idempotent policy.

### Exercise 14 — Huge batch

An INSERT has 50 fields and the driver rewrites 1,500 rows into a single SQL statement.

**Question:** What needs attention?

**Hint:** 75,000 bind parameters if rewritten into one statement; this can exceed driver/DB limits. Check splitting/caps and reduce batch size.

### Exercise 15 — Fair benchmark

Comparing batch size 0 vs 50, except in the 50 run you also enable the rewrite option and increase transaction chunk.

**Question:** Can the benefit be attributed solely to batch size?

**Answer:** No. Other variables must be held constant or multiple isolated comparisons run.

### Exercise 16 — Batching with a REST API

An endpoint creates only one row.

**Question:** Does setting batch size 500 guarantee a faster endpoint?

**Answer:** No. There are not enough compatible operations to group.

### Exercise 17 — Batch vs bulk HQL

Need to update 2 million rows matching a condition without invoking the entity lifecycle.

**Question:** Is it strictly necessary to load 2 million entities to batch UPDATEs?

**Answer:** No. Consider set-based HQL/SQL bulk DML, accepting different semantics regarding persistence context/cascades/versioning.

### Exercise 18 — Driver metadata from replica

The application checks `supportsBatchUpdates` on a read replica, while the import writes to a primary using a different driver/config.

**Question:** Is the conclusion reliable?

**Answer:** Incomplete. Check the exact DataSource/driver/DB endpoint executing the job.

## 20. Summary: configure properly and verify with evidence

A practical workflow:

1. Identify the real JDBC driver and database version, and check `supportsBatchUpdates()`.
2. Enable `hibernate.jdbc.batch_size` with a moderate value, e.g., 25.
3. Inspect entity generators: specifically avoid assuming IDENTITY INSERTs are batched by Hibernate.
4. Consider `hibernate.order_inserts`/`hibernate.order_updates` when workloads have interleaved SQL.
5. Choose flush/clear intervals and transaction chunks **independently** of batch size.
6. If driver-specific rewrite options exist, enable them purposefully and test generated keys/update counts.
7. Observe `addBatch/executeBatch` directly via JDBC instrumentation; do not just count Hibernate SQL log lines.
8. Run integration tests with realistic data and verify constraints, optimistic locking, commit/rollback.
9. Measure throughput, tail latency, memory, and DB capacity across multiple batch sizes.
10. Keep the optimal configuration for the **specific workload**, without extrapolating a single best number for every project.

You can remember the three decision layers:

~~~text
Hibernate ORM
  - batch_size + SQL shape + identifier strategy + ordering + flush
            |
            v
JDBC driver
  - supportsBatchUpdates + addBatch/executeBatch
  - rewrite options + generated keys + update counts
            |
            v
Database
  - bind/packet limits + locks + indexes + constraints + WAL/undo
  - throughput + transaction isolation + execution plan
~~~

**Key takeaway:** Setting `hibernate.jdbc.batch_size=30` only **allows** Hibernate to group compatible DML. To confirm batching works and is worthwhile, you must **verify driver support, observe actual `executeBatch()` calls, and benchmark against the real database**.

### Official references

- [Hibernate ORM 6.6 User Guide — Batching](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#batch) — JDBC batching, session batching, identifier strategies, flush/clear.
- [Hibernate ORM 6.6 BatchSettings Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/BatchSettings.html) — setting names and defaults.
- [Hibernate ORM 6.6 Introduction — Statement Batching](https://docs.hibernate.org/orm/6.6/introduction/html_single/) — configuring statement batching.
- [Hibernate ORM 6.6 Session Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Session.html) — `setJdbcBatchSize` and Session lifecycle.
- [Oracle Java SE 21 DatabaseMetaData](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/DatabaseMetaData.html) — `supportsBatchUpdates()`.
- [Oracle Java SE 21 Statement](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Statement.html) — `addBatch()`, `executeBatch()`, update counts.
- [Oracle Java SE 21 BatchUpdateException](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/BatchUpdateException.html) — partial failures, update counts.
- [pgJDBC Configuration](https://jdbc.postgresql.org/documentation/use/) — `reWriteBatchedInserts` and `reWriteBatchedInsertsSize`.
- [MySQL Connector/J Performance Extensions](https://dev.mysql.com/doc/connector-j/en/connector-j-connp-props-performance-extensions.html) — `rewriteBatchedStatements`.
- [Spring Data JPA Documentation](https://docs.spring.io/spring-data/jpa/reference/) — repositories and transaction integration.

> Size examples like 25/50/200/2,000 are illustrative starting points, not benchmark results. Actual batching eligibility and measured effectiveness depend on Hibernate version, JDBC driver/version, database dialect, SQL shape, identifier generator, indexes, payload, and application transactions/concurrency.
