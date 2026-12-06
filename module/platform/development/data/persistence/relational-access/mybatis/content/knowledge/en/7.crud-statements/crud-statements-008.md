# Distinguishing Upsert from Pure Insert or Pure Update

## 1. Three Operations Have Three Distinct Contracts

In the **MYBATIS** module, the Java application explicitly writes SQL while MyBatis binds parameters and maps results per configuration. Choosing `INSERT`, `UPDATE`, or upsert is therefore a choice about data and business contracts, not merely renaming a Mapper method.

This lesson belongs to the **CRUD Statements** chapter and focuses on three intents:

- **INSERT:** creates a new record; key/constraint conflicts are handled under a creation contract.
- **UPDATE:** modifies existing records matching `WHERE` conditions; does not create a record when none is found.
- **Upsert:** attempts to create a record, and when a defined conflict occurs, handles it via the corresponding update branch.

Upsert is often called "insert or update," yet that does not mean every `INSERT` failure should become an `UPDATE`. You must clearly define **which key marks a record as already existing** and **which columns are allowed to change on conflict**.

After this lesson, you should choose the operation matching business requirements, write clear Mappers, and test creation, update, conflict, and concurrency paths.

## 2. Behavior Comparison Table

| Scenario | Pure INSERT | Pure UPDATE | Upsert with Update Branch |
| --- | --- | --- | --- |
| No record exists for the business key | Creates record if data is valid | Affects zero rows | Creates record if data is valid |
| Record already exists matching key/condition | May fail due to unique constraint | Updates per `WHERE` | Runs update branch on conflict key |
| `CHECK` or foreign key violation | May fail | May fail | Can still fail |
| Creation must not be allowed | Usually unsuitable | Fits an update-only contract | May violate contract since it has a creation branch |
| Duplicate creation must be detected | Keeps creation intent explicit | Does not represent creation | Can hide duplicate signals if misused |
| Syncing a record by a stable key | Must handle existing case | Must handle missing case | Suitable if update policy is clear |

The table describes semantics and does not assume every database engine shares the same syntax or reports affected row counts identically.

## 3. MyBatis Does Not Turn a Method into Upsert Automatically

Naming a Mapper method like this does not determine its behavior:

```java
int saveProduct(ProductWrite item);
```

The underlying SQL could be an `INSERT`, an `UPDATE`, or an upsert. MyBatis does not check existence and pick a statement based on the name `saveProduct` or whether an `id` field is null.

For an upsert written using `INSERT` conflict-handling syntax, you can use the `<insert>` element in Mapper XML:

```xml
<insert id="upsertProduct">
    INSERT ... ON CONFLICT ... DO UPDATE ...
</insert>
```

The XML tag name does not make SQL portable across databases. MyBatis sends the syntax written by the application to the underlying engine.

Some engines have syntax like `ON CONFLICT`, some have `ON DUPLICATE KEY UPDATE`, and some support forms of `MERGE`. Do not treat those names as completely identical contracts regarding conflict keys, concurrency, affected row counts, or generated-key retrieval.

Runnable syntax examples in this lesson use **PostgreSQL**. On another database engine, redesign the SQL according to that environment's capabilities and contract.

## 4. Identify the Right Business Key Before Writing SQL

Consider a multi-tenant product catalog:

```text
id        → technical key of the record
tenantId  → tenant scope
sku       → product code within the tenant
```

Two records with the same SKU in different tenants can be two distinct products. Thus, the identifying key of a product in this example is `(tenant_id, sku)`, not `sku` alone.

PostgreSQL schema for a test database:

```sql
CREATE TABLE product_catalog (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, sku)
);
```

The script assumes the table does not yet exist and is for a test environment. Tenant authentication, SKU normalization, and timestamp contracts must be designed in a real application.

A `UNIQUE` constraint is the foundation for the database to detect business-key conflicts. Checking duplicates only in Java does not provide equivalent protection when multiple requests execute concurrently.

Making key components `NOT NULL` avoids ambiguity over "duplicate key" records with null values. String comparison rules, case sensitivity, and SKU normalization must also align with the application's uniqueness requirements.

## 5. Pure INSERT: Create New and Detect Duplicates

```sql
INSERT INTO product_catalog (
    tenant_id, sku, display_name, unit_price
)
VALUES (?, ?, ?, ?);
```

If `(tenant_id, sku)` does not exist, the statement creates a record. If it already exists and violates `UNIQUE`, `INSERT` does not turn into an `UPDATE`.

Pure `INSERT` fits when:

- The task intends to create a new product.
- A duplicate product is an error that must be reported to the caller.
- Silently modifying an existing product is not permitted.

For example, a "Create Product" screen submitting a duplicate SKU may need to report a conflict. Switching it to upsert could let a user accidentally overwrite an existing product's name and price, altering the feature's contract.

Do not use upsert merely to make duplicate errors vanish. First decide whether duplicates are a normal sync scenario or a business error that must be preserved.

## 6. Pure UPDATE: Modify Existing Records

```sql
UPDATE product_catalog
SET display_name = ?,
    unit_price = ?,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = ?
  AND sku = ?;
```

If no matching record exists, `UPDATE` does not create one automatically. The caller can handle the not-found case per contract, such as reporting an error or finishing with no change.

Pure `UPDATE` fits when:

- The feature is only allowed to modify an existing product.
- Absence must be distinguished from creation.
- Status or version preconditions must hold during the update.

For example, a "change approved product price" request should not create a new product just because the SKU no longer exists. Creating a product may require additional fields and approval steps that a price-update request lacks.

`UPDATE` row counts must be interpreted per SQL, driver, and engine. Do not blindly apply another environment's row-counting rule, especially when new values equal old values or triggers/settings affect behavior.

## 7. Upsert: Define the Conflict Resolution Branch

In PostgreSQL:

```sql
INSERT INTO product_catalog (
    tenant_id, sku, display_name, unit_price
)
VALUES (?, ?, ?, ?)
ON CONFLICT (tenant_id, sku)
DO UPDATE SET
    display_name = EXCLUDED.display_name,
    unit_price = EXCLUDED.unit_price,
    updated_at = CURRENT_TIMESTAMP;
```

Semantics:

1. Attempt to insert a record with the new values.
2. On conflict over `(tenant_id, sku)`, update the matching record.
3. Update only the columns listed in the `DO UPDATE` branch.

`EXCLUDED` represents the values of the proposed row in PostgreSQL's `ON CONFLICT` mechanism. It is not a separate table the application needs to create.

In the example:

- The existing record's technical `id` is preserved.
- `created_at` on the existing record is not overwritten because it is not in `SET`.
- `display_name` and `unit_price` are replaced with input values.
- `updated_at` is updated using the chosen expression.

This expresses a policy where **incoming input is allowed to replace name and price by product key**. It does not yet determine which input is newer in business terms or prevent a stale late-arriving message from overwriting newer data.

### Upsert Does Not Ignore All Errors

The statement can still fail due to invalid data, other constraint violations, insufficient permissions, connection errors, lock waits, or deadlocks. The conflict target resolves only the defined conflict type, not a catch-all block for every database error.

## 8. Mapper Example Clearly Separating All Three Operations

### 8.1. Write Input Object

```java
package example.mybatis;

import java.math.BigDecimal;

public final class ProductWrite {
    private final long tenantId;
    private final String sku;
    private final String displayName;
    private final BigDecimal unitPrice;

    public ProductWrite(long tenantId, String sku,
                        String displayName, BigDecimal unitPrice) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("tenantId phải dương");
        }
        if (sku == null || sku.trim().isEmpty()) {
            throw new IllegalArgumentException("SKU không được rỗng");
        }
        if (displayName == null || displayName.trim().isEmpty()) {
            throw new IllegalArgumentException("Tên không được rỗng");
        }
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Giá phải không âm");
        }
        this.tenantId = tenantId;
        this.sku = sku.trim();
        this.displayName = displayName.trim();
        this.unitPrice = unitPrice;
    }

    public long getTenantId() { return tenantId; }
    public String getSku() { return sku; }
    public String getDisplayName() { return displayName; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

The tenant ID must come from a trusted access scope. Checking for a positive number does not replace authorization. Real applications also need length rules, precision/scale checks, SKU normalization, and feature-specific constraints.

### 8.2. Interface

```java
package example.mybatis;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface ProductWriteMapper {
    int insertProduct(@Param("item") ProductWrite item);
    int updateProductBySku(@Param("item") ProductWrite item);
    int upsertProductBySku(@Param("item") ProductWrite item);

    Long findIdBySku(@Param("tenantId") long tenantId,
                     @Param("sku") String sku);
    BigDecimal findPriceBySku(@Param("tenantId") long tenantId,
                              @Param("sku") String sku);
}
```

Method names make the create, update, or upsert policy explicit. Do not overload the same method name expecting MyBatis to pick SQL by input type.

### 8.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.ProductWriteMapper">
    <insert id="insertProduct">
        INSERT INTO product_catalog (
            tenant_id, sku, display_name, unit_price
        )
        VALUES (
            #{item.tenantId}, #{item.sku},
            #{item.displayName}, #{item.unitPrice}
        )
    </insert>

    <update id="updateProductBySku">
        UPDATE product_catalog
        SET display_name = #{item.displayName},
            unit_price = #{item.unitPrice},
            updated_at = CURRENT_TIMESTAMP
        WHERE tenant_id = #{item.tenantId}
          AND sku = #{item.sku}
    </update>

    <insert id="upsertProductBySku">
        INSERT INTO product_catalog (
            tenant_id, sku, display_name, unit_price
        )
        VALUES (
            #{item.tenantId}, #{item.sku},
            #{item.displayName}, #{item.unitPrice}
        )
        ON CONFLICT (tenant_id, sku)
        DO UPDATE SET
            display_name = EXCLUDED.display_name,
            unit_price = EXCLUDED.unit_price,
            updated_at = CURRENT_TIMESTAMP
    </insert>

    <select id="findIdBySku" resultType="java.lang.Long">
        SELECT id
        FROM product_catalog
        WHERE tenant_id = #{tenantId}
          AND sku = #{sku}
    </select>

    <select id="findPriceBySku" resultType="java.math.BigDecimal">
        SELECT unit_price
        FROM product_catalog
        WHERE tenant_id = #{tenantId}
          AND sku = #{sku}
    </select>
</mapper>
```

Register the XML in MyBatis configuration with a namespace matching the interface, a PostgreSQL DataSource, and an appropriate driver. All values use `#{...}` binding; `${...}` is not needed to decide whether a record exists.

The selects return scalars to stay focused on the differences among the three write styles. If you need multiple columns mapped into a DTO, choose `resultType` or `resultMap` based on the data shape.

## 9. Executing Upsert in a Standalone Java Transaction

```java
public static void saveProduct(
        SqlSessionFactory factory, ProductWrite item) {
    if (item == null) {
        throw new IllegalArgumentException("item không được null");
    }
    try (SqlSession session =
             factory.openSession(ExecutorType.SIMPLE, false)) {
        try {
            ProductWriteMapper mapper =
                    session.getMapper(ProductWriteMapper.class);
            int affectedRows = mapper.upsertProductBySku(item);
            if (affectedRows != 1) {
                throw new IllegalStateException(
                        "Số dòng tác động ngoài hợp đồng: " + affectedRows);
            }
            session.commit();
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

`SqlSessionFactory`, `SqlSession`, and `ExecutorType` belong to `org.apache.ibatis.session`. The example uses the single-row PostgreSQL upsert declared above, with no skip condition on the update branch and `SIMPLE` executor for direct result reading.

In that example context, the affected row count is normally 1 for both the insert branch and the update branch. **Do not use the value 1 to conclude which branch ran.** That check must also be adjusted if a no-op branch, `WHERE` condition, or environment with different behavior is introduced.

An upsert statement with database-level conflict resolution does not automatically make a multi-step business operation transactional. If related tables are also written, wrap all operations within appropriate commit/rollback boundaries.

## 10. Why `SELECT` Then `INSERT`/`UPDATE` Is Not Equivalent to an Upsert

Splitting in Java:

```text
SELECT by tenant and SKU
  ├─ absent  → INSERT
  └─ present → UPDATE
```

Can encounter this schedule:

| Time | Request A | Request B |
| --- | --- | --- |
| 1 | `SELECT` sees absent | |
| 2 | | `SELECT` also sees absent |
| 3 | `INSERT` succeeds | |
| 4 | | `INSERT` hits `UNIQUE` conflict |

A prior `SELECT` does not reserve a future record across all isolation/locking mechanisms. A unique constraint must still exist to protect the data.

An upsert based on a conflict target lets the database resolve insert/update contention within the statement's own mechanism. Still, it can wait on locks and must handle concurrency errors per the engine's contract.

Do not claim every `MERGE` statement or "insert then catch error" pattern has identical concurrency semantics to PostgreSQL's `ON CONFLICT`.

### Do Not Catch Every INSERT Error and Run UPDATE

Flawed reasoning example:

```text
try INSERT
catch any error:
    run UPDATE
```

The error could be a lost connection, negative price, or missing privilege, not an existing record. Furthermore, in PostgreSQL, a statement error in a regular transaction can put the transaction into an aborted state; you must roll back or use an appropriate savepoint rather than assuming you can run `UPDATE` right away in the same transaction.

If choosing an intentional error-catching strategy, classify errors accurately and manage transactions explicitly. Do not use it as a casual substitute for upsert without testing.

## 11. Affected Row Count Is Neither Generated Key Nor Business Outcome

Three distinct result types to separate:

1. Affected row count reported by the driver.
2. Technical key of the record.
3. Business outcome such as "created," "updated," or "ignored stale message."

The `int` returned from a normal write Mapper method represents the count from the corresponding JDBC/MyBatis path; it is not automatically the new ID and does not always distinguish insert vs. update branches.

Across database engines or driver settings, upsert row-count reporting can vary. Do not copy one engine's row-count interpretation table onto another engine.

If using generated keys, test both the insert branch and update branch with the actual driver. An immutable input object like `ProductWrite` in the example is not designed for MyBatis to assign an `id` field back into it.

Some databases support returning data from writes via syntax such as `RETURNING`. If using that path, declare a Mapper compatible with returned result sets, write-behavior settings, and your MyBatis version. Do not just add `resultType` to `<insert>` assuming `int` will turn into an ID.

In a practice project, you can read back the ID by `(tenant_id, sku)` within a suitably scoped transaction to inspect. Be clear what that read verifies; it does not automatically provide a "just inserted" label under all concurrency cases.

## 12. No-op, DO NOTHING, and Updating Only When Actually Changed

### 12.1. DO NOTHING Is Not an UPDATE Branch

```sql
INSERT INTO product_catalog (
    tenant_id, sku, display_name, unit_price
)
VALUES (?, ?, ?, ?)
ON CONFLICT (tenant_id, sku) DO NOTHING;
```

On key conflict, existing data stays untouched. This is a "create if absent, skip if present" policy, different from "sync new name and price."

Do not name a method so callers think it updates data if the SQL actually uses `DO NOTHING`.

### 12.2. Avoiding Unnecessary Updates When Allowed by Contract

You can add a condition to the PostgreSQL update branch:

```sql
ON CONFLICT (tenant_id, sku)
DO UPDATE SET
    display_name = EXCLUDED.display_name,
    unit_price = EXCLUDED.unit_price,
    updated_at = CURRENT_TIMESTAMP
WHERE product_catalog.display_name IS DISTINCT FROM EXCLUDED.display_name
   OR product_catalog.unit_price IS DISTINCT FROM EXCLUDED.unit_price;
```

When no values changed under that condition, the update branch may affect zero rows. Callers must accept and interpret the no-op outcome per contract; do not keep the previous example's `affectedRows != 1` check unmodified.

Suppressing unnecessary updates can reduce side effects and write work, though you must account for triggers, audits, and actual timestamp update requirements.

## 13. Idempotency: Same Key Alone Does Not Mean Safe Retry

Resending the same data to an upsert may avoid creating extra records because the business key is protected. However:

- `updated_at` may change on every execution.
- Triggers or audits may record extra events.
- The update branch may increment counters.
- The application may emit extra notifications or external tasks.

For example, adding to stock inside the update branch lacks the properties of replacing a stock snapshot. If the same "add 5" event is sent twice, addition can raise stock by 10 even with only one row per key.

If duplicate processing must be prevented, design a request/event key, a processed-events table, or an equivalent mechanism within appropriate transaction boundaries. Do not treat a product's unique key as proof that all business side effects are idempotent.

Also do not use delete-then-reinsert as an equivalent to upsert. That can change IDs, affect foreign keys, triggers, and data history. Engine-specific features named replace must be evaluated by their own semantics.

## 14. Out-of-Order Messages and Versioning

The initial upsert lets whatever input is executing overwrite name/price. If an older message arrives late, it can still overwrite newer data unless versioning rules exist.

For a dedicated snapshot table with key `(tenant_id, sku)` and column `source_version`, a policy could accept only higher versions:

```sql
INSERT INTO product_snapshots (
    tenant_id, sku, display_name, unit_price, source_version
)
VALUES (?, ?, ?, ?, ?)
ON CONFLICT (tenant_id, sku)
DO UPDATE SET
    display_name = EXCLUDED.display_name,
    unit_price = EXCLUDED.unit_price,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > product_snapshots.source_version;
```

This example targets a schema with `source_version`, not a statement runnable verbatim on the initial `product_catalog` table. Define the version source, comparison domain, and null rules explicitly.

Cases to specify:

- Higher version: accept update.
- Lower version: skip or report status per contract.
- Same version, same content: likely duplicate delivery.
- Same version, different content: possible upstream data bug to detect.

The `>` condition does not automatically detect content conflicts at the same version. It also differs from optimistic locking for user actions requiring updates against an exact expected version; distinguish those two contracts.

## 15. When Not to Replace INSERT/UPDATE with Upsert

| Requirement | Option to Consider |
| --- | --- |
| Create new and report duplicate to user | Pure `INSERT` with business conflict handling |
| Modify a resource that must already exist | Conditional `UPDATE` |
| Update only at an exact status or expected version | `UPDATE` enforcing status/version |
| Sync data by stable key | Upsert with explicit ordering policy and update columns |
| Create only if absent, keeping existing record | Intentional conflict-ignoring mechanism |
| Process additive events | Idempotency design with suitable atomic updates |

In particular, a deleted or deactivated record should not always be resurrected just because an old request arrives late. Review soft-delete policies, statuses, and update sources before turning upsert into a universal write path.

Do not let a "price edit" method accidentally create a product missing required fields from the creation flow.

## 16. Batch, Cache, and Spring Boot Integration

### Batch

When using `ExecutorType.BATCH`, the immediate `int` returned from each Mapper call is not the final count as in the `SIMPLE` example. Errors may surface during flush or commit, and per-group outcomes must be checked via `BatchResult` and driver behavior.

A single SQL multi-row upsert and multiple upsert calls via JDBC batch are two different organizations. Both must be tested with duplicate keys in the input and partial-failure behavior in the target environment.

Flushing is not committing. Committing per batch allows earlier batches to persist when a later batch fails; when doing so, design appropriate re-run mechanisms.

### Cache

Upsert is a write operation. Mapped statement and cache settings must reflect that nature. Do not assume caches in other namespaces or external systems automatically know data changed.

When testing read-backs, use a fresh session or explicit cache control to observe post-transaction state rather than an object already cached in an old session.

### Spring Boot

In MyBatis-Spring, use injected Mappers and Spring transaction boundaries per project configuration. Do not manually commit/roll back managed sessions as in standalone Java snippets.

An atomic upsert statement does not replace `@Transactional` or an equivalent mechanism for multi-table writes. Retrying after timeouts or commit errors must still consider whether the work already executed and its side effects.

## 17. Required Test Matrix Based on the Chosen Contract

| Scenario | What to Verify |
| --- | --- |
| `INSERT` new key | Creates exactly one record with accurate values |
| `INSERT` existing key | Reports duplicate per contract, does not silently edit |
| `UPDATE` missing key | Does not create a record |
| Upsert new key | Creates new row and accurate default columns |
| Upsert existing key | Preserves `id`/`created_at` if policy requires, edits right columns |
| Same SKU, different tenant | Two data scopes are not conflated |
| Negative price or constraint violation | Raises error, does not turn every error into update |
| Two concurrent requests, same key | Unique constraint preserves correctness; wait/error handled clearly |
| Repeated identical input | Matches timestamp, audit, and side-effect policies |
| Late-arriving stale message | Matches `source_version` policy if present |
| Failure mid-multi-step flow | Data rolls back per designed boundaries |
| Batch failure | Flush/commit results and remaining data are explainable |

Do not check only affected row counts. Read back key columns and technical keys in an appropriate session after the transaction ends.

In concurrency tests, compare final results against business policy. If two inputs have different prices without a source version or precedence rule, do not assume the final price is always predictable solely from client send order.

## 18. Practice Exercises and Self-Check Questions

In a dedicated test database:

1. Register the example Mapper and `INSERT` a new SKU.
2. Try `INSERT`ing the same key again, observe the error, and end the failed transaction properly.
3. `UPDATE` a non-existent SKU and verify no new record is created.
4. Upsert twice on the same key with two prices; check that `id` and `created_at` are preserved and price updates accurately.
5. Test the same SKU in another tenant.
6. Add a no-op branch or `source_version` model following an explicit contract.
7. Run two concurrent tasks and a multi-step business rollback scenario.

Before finishing, make sure you can answer:

- How does a technical key differ from a business conflict key?
- Why can `SELECT` followed by `INSERT` still suffer from race conditions?
- What data does `EXCLUDED` represent in PostgreSQL?
- Why should upsert not replace every create or update operation?
- Does affected row count reliably reveal whether the insert or update branch ran, or the new ID?
- How does `DO NOTHING` differ from `DO UPDATE`?
- Why does a single record under a unique key not guarantee duplicate event processing is safe?
- Which contract prevents late stale messages from overwriting newer data?

Choose `INSERT` to create, `UPDATE` to edit, or upsert to resolve conflicts under an explicit policy. When keys, updated columns, transaction boundaries, and return values are accurately described, MyBatis can execute SQL consistently without obscuring the business intent of the write operation.