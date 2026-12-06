# Syntax Differences in Pagination, Upsert, and Key Generation

Pagination, upserts, and retrieving generated keys are three groups of operations that readily expose differences across database management systems. In MyBatis, developers need to write the right SQL for each environment and keep the Java contract clear on the Mapper side.

`databaseIdProvider` can select the appropriate statement variant, but it does not automatically make syntax or results equivalent. You need to verify return values, concurrency behavior, key types, and when data is confirmed by a transaction.

## 1. Start from the Business Contract

Before choosing syntax, define what the application wants:

| Operation | Questions to Answer |
|---|---|
| Pagination | What unit is paged, what order, offset or cursor? |
| Upsert | If the key already exists, which fields are updated, ignored, or rejected as a conflict? |
| Key generation | Who generates the ID, is it returned via JDBC or a result set, which Java type holds it? |

For example, "save product if absent" differs from "always overwrite product name on duplicate code." These two operations should not be merged into the same method just because both can be written as a form of upsert.

Similarly, "fetch at most 20 rows" differs from "page 3 with a stable order." Short syntax does not replace the data contract.

## 2. Pagination with LIMIT/OFFSET and OFFSET/FETCH

Suppose you need 20 products after the first 40 rows by ID:

```sql
-- PostgreSQL or MySQL.
SELECT id, code, name
FROM product
ORDER BY id
LIMIT 20 OFFSET 40;
```

```sql
-- SQL Server or Oracle on versions supporting this syntax.
SELECT id, code, name
FROM product
ORDER BY id
OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY;
```

| Group | Points to Remember |
|---|---|
| `LIMIT count OFFSET offset` | Count comes first, offset comes second |
| MySQL `LIMIT offset, count` | Two-argument form has the opposite order from the form above |
| SQL Server `OFFSET/FETCH` | Requires `ORDER BY` in this pagination structure |
| Oracle row limiting support | Check version; older environments may need nested queries or row numbering |

PostgreSQL can also support writing in the corresponding standard syntax. You do not need to force each vendor to have only one way of writing; the goal is choosing a variant that is supported and verified within the project's scope.

### 2.1. Parameter Binding in MyBatis

```xml
<select id="findPage" databaseId="mysql"
        resultType="example.catalog.ProductRow">
    SELECT id, code, name
    FROM product
    ORDER BY id
    LIMIT #{limit} OFFSET #{offset}
</select>

<select id="findPage" databaseId="sqlserver"
        resultType="example.catalog.ProductRow">
    SELECT id, code, name
    FROM product
    ORDER BY id
    OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY
</select>
```

Statements reside in the appropriate Mapper namespace. Vendor IDs are conventions mapped by the provider, not automatic MyBatis keywords.

`limit` and `offset` are values bound via `#{...}`. Validate them at the application layer, cap page size, and use sufficiently wide numeric types when calculating offsets.

### 2.2. Different Syntax, Unchanged Requirements

Every variant needs the same ordering rule, such as `created_at DESC, id DESC` when timestamps can tie. Data changing between requests can still cause offset pagination to repeat or skip rows even when the syntax is valid.

Deep OFFSETs can be costly to scan or discard many rows. Switching from `LIMIT` to `FETCH NEXT` does not eliminate that cost; indexes, keyset queries, or another navigation model may be needed.

If a query JOINs one-to-many, SQL row limits do not automatically equal the number of root entities MyBatis constructs. The pagination contract must remain the same across vendors.

## 3. Upsert Needs a Clear Conflict Key

Suppose each product has a unique `code` and the business rule is: insert a new product; if the code already exists, update `name`.

The schema needs an appropriate constraint or unique index. Simply running a SELECT check first and then INSERT does not protect against two requests both seeing the row absent.

```text
Code absent  --> insert new row
Code present --> update name per policy
```

If uniqueness is scoped to a tenant, every variant must use the exact `(tenant_id, code)` scope. Do not let one vendor enforce uniqueness globally by code while another scopes by tenant.

## 4. PostgreSQL: ON CONFLICT Specifies the Conflict Target

```xml
<insert id="upsertByCode" databaseId="postgres">
    INSERT INTO product (code, name)
    VALUES (#{code}, #{name})
    ON CONFLICT (code)
    DO UPDATE SET name = EXCLUDED.name
</insert>
```

`EXCLUDED` references the row proposed for insertion in PostgreSQL's mechanism. The target `(code)` must match a unique constraint/index that the database can use for this operation.

If the goal is to leave an existing row unchanged, use a different policy:

```sql
ON CONFLICT (code) DO NOTHING
```

The two variants have different meanings. `DO NOTHING` does not assert that the old row has the same name or content as the new request.

A conflict on a different constraint is also not automatically handled like the specified conflict. Identify all keys that could be violated.

## 5. MySQL: ON DUPLICATE KEY UPDATE

For a single input row, you can write:

```xml
<insert id="upsertByCode" databaseId="mysql">
    INSERT INTO product (code, name)
    VALUES (#{code}, #{name})
    ON DUPLICATE KEY UPDATE name = #{name}
</insert>
```

The example rebinds the same name value in the update clause, avoiding reliance on a new-value reference syntax available only in a specific subset of versions.

Note that MySQL's mechanism reacts to conflicts on any relevant unique key according to its own rules, rather than specifying a single conflict target like the PostgreSQL example above. When a table has multiple unique keys, check cases where each key collides with a different row or carries a different meaning.

Do not assume every MySQL Connector/J syntax or option applies identically to MariaDB. Although much is similar, they are still distinct server-and-driver combinations that must be verified separately.

### 5.1. Update Count Does Not Have the Same Meaning Across Vendors

The affected row count of an upsert can differ across the insert branch, update branch, and no-change branch. Some driver options also affect how matched rows are reported versus actually modified rows.

Do not use a universal rule like `affected == 1` to assert "created" across all database engines. If the service needs to distinguish created/updated/unchanged, design a clear business result and implement it according to each vendor's capabilities.

If distinguishing branches is unnecessary, a Mapper returning `void` can show that the caller does not rely on immediate update counts. Errors and transaction state must still be handled, however.

## 6. Oracle MERGE and SQL Server Patterns

Oracle example:

```xml
<update id="upsertByCode" databaseId="oracle">
    MERGE INTO product target
    USING (
        SELECT #{code,jdbcType=VARCHAR} AS code,
               #{name,jdbcType=VARCHAR} AS name
        FROM dual
    ) source
    ON (target.code = source.code)
    WHEN MATCHED THEN
        UPDATE SET target.name = source.name
    WHEN NOT MATCHED THEN
        INSERT (code, name)
        VALUES (source.code, source.name)
</update>
```

Oracle `MERGE` expresses two branches based on a match condition, but you should not infer that all concurrent insert races are turned into updates identically to `ON CONFLICT`. Unique constraints and concurrency error-handling policies are still required.

SQL Server also has `MERGE` and can use UPDATE/INSERT patterns designed around appropriate transactions, locking, and constraints. The choice should consider concurrency behavior, triggers, and characteristics of the supported version.

An unprotected two-statement pattern still has a race:

```text
UPDATE matches no row
    --> another transaction INSERTs the same key
    --> current transaction's INSERT hits a conflict
```

Do not call an operation "upsert" and assume atomicity and wait/lock behavior are automatically identical across vendors. Test two transactions operating concurrently on the same key against each target engine.

## 7. Upsert Does Not Automatically Prevent All Lost Updates

An upsert handles whether a row exists yet, but the update branch can still overwrite a newer value depending on the written policy.

If the requirement is "update only when the version still matches," include the version condition or an appropriate concurrency mechanism in the design. If the requirement is "insert only," do not choose an overwriting branch just as a shortcut to handle duplicate keys.

Collation, null rules, and code normalization also affect conflict detection. SQL variants are equivalent only when schemas express the exact uniqueness semantics the business requires.

## 8. Key Generation: Schema and Retrieval Are Two Decisions

| Database Engine | Common Key Generation Mechanism | Retrieval Approach to Consider |
|---|---|---|
| PostgreSQL | Identity or sequence | JDBC generated keys, `RETURNING` |
| MySQL | `AUTO_INCREMENT` | JDBC generated keys |
| SQL Server | `IDENTITY` or sequence | JDBC generated keys, `OUTPUT` |
| Oracle | Identity in supported versions or sequence | Driver-specific JDBC generated keys, sequence/selectKey, appropriate RETURNING mechanism |

These mechanisms do not share completely identical syntax and driver contracts. Choose a Java type wide enough for the column's value range; do not assume every numeric database column always fits in `Integer` or `Long`.

A Mapper insert returning `int` normally returns the affected row count, not the generated ID. To retrieve the ID, configure a key-return path or use a statement that explicitly returns data.

## 9. JDBC Generated Keys with MyBatis

Suppose model `ProductRow` has `Long id`, `String code`, `String name`, and appropriate accessors; the Mapper method takes the model directly:

```java
int insert(ProductRow product);
```

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO product (code, name)
    VALUES (#{code}, #{name})
</insert>
```

MyBatis asks JDBC to return the generated key and assigns it to `product.id` per configuration, provided the driver/statement properly supports this contract.

```java
ProductRow product = new ProductRow();
product.setCode("P-100");
product.setName("Notebook");

int affected = mapper.insert(product);
Long generatedId = product.getId();
```

If the method accepts the model via `@Param("product")`, the property path may need to be `keyProperty="product.id"`, with SQL parameters using the matching structure as well. Property name is the path in the Java object, whereas `keyColumn` is the column name returned by the driver.

Do not use `SELECT MAX(id)` to find the newly created row. Another transaction could generate a larger key in between steps, causing the caller to receive another row's ID.

For batch or multi-row inserts, check the number of returned keys and how they are matched to input objects. Do not assume single-row insert behavior automatically extends cleanly to every batch/driver combination.

## 10. PostgreSQL RETURNING: Write Statement Returning a Result Set

Another approach is returning data directly from the write command:

```xml
<select id="insertReturning"
        resultType="example.catalog.ProductRow"
        affectData="true"
        flushCache="true"
        useCache="false">
    INSERT INTO product (code, name)
    VALUES (#{code}, #{name})
    RETURNING id, code, name
</select>
```

Mapper:

```java
ProductRow insertReturning(ProductRow input);
```

The `<select>` tag here serves to receive a result set; the statement inside still modifies data. The `affectData` attribute must be supported by the MyBatis version in use and set properly to describe the write effect to session/transaction management.

`flushCache` and `useCache` are set explicitly so an insert returning data is not treated as a read query eligible to be served from cache.

SQL Server has `OUTPUT INSERTED...` for corresponding needs, though syntax, triggers, and statement limits must be checked separately. Oracle `RETURNING ... INTO` has a different value-retrieval contract; do not copy PostgreSQL's `RETURNING` syntax directly into a `<select>` expecting equivalence.

## 11. Oracle Sequences and selectKey

If the application uses a sequence to obtain an ID before inserting:

```xml
<insert id="insertWithSequence" parameterType="example.catalog.ProductRow">
    <selectKey keyProperty="id" resultType="long" order="BEFORE">
        SELECT product_seq.NEXTVAL FROM dual
    </selectKey>

    INSERT INTO product (id, code, name)
    VALUES (#{id}, #{code}, #{name})
</insert>
```

The example assumes the sequence already exists, the model has property `id`, and the schema allows the application to supply the ID via this mechanism. It is a key-design choice, not a mandatory add-on for an identity column configured under another policy.

`selectKey` runs beforehand to populate the ID; the insert uses that exact ID. For other vendors, sequence queries and syntax must be adjusted accordingly.

An issued ID does not prove the insert succeeded or the transaction committed. A rollback also does not mean sequence/identity values will be reused contiguously, and MyBatis does not automatically clear every ID already populated on Java objects.

Do not use ID contiguity to count records or infer commit ordering across transactions.

## 12. Keeping the Mapper Contract Consistent Across Variants

When a method is supported across multiple vendors, align on:

- Required input fields and null handling.
- Ordering, limits, and result shape of pagination.
- Whether upsert may modify an existing row or only ignore conflicts.
- Whether the service needs to know the insert vs. update branch.
- Whether the ID is populated on the parameter or returned in a result object.
- Error categories and transaction policies under concurrency.

If the same contract cannot be maintained with a simple mapped statement, split an appropriate persistence orchestration layer. Do not force every dialect into an `int` return type and interpret that number uniformly even though drivers report it under different conventions.

An unsupported variant should be detected clearly. Fallback SQL should exist only when it is genuinely valid for the environments where that fallback can be selected.

## 13. Test Matrix Covering Behavior

| Group | Important Cases |
|---|---|
| Pagination | First/last page, tied sort keys, deep offset, invalid parameters |
| Upsert | Row absent, row present, unchanged data, multiple unique keys, two transactions on the same key |
| Key generation | Single row, multi-row/batch, key type, keyProperty with parameter wrapper |
| Transaction | Failure before commit, rollback after ID populated, failure at flush/commit |
| Mapping | Same result fields and same numeric/temporal semantics across vendors |
| Configuration | Correct database ID, specific statement selected, valid fallback or unsupported failure |

Tests must use server versions and JDBC drivers representative of supported environments. A compatibility mode in a test database does not prove every syntax, generated-key behavior, or locking behavior of the target database engine.

For concurrent upserts, inspect the final state and result contract after transactions complete, rather than merely checking that SQL executes without error in a single-threaded run.

## 14. Implementation Principles

Separate the business contract from vendor syntax, write the needed variants, and select them intentionally via MyBatis configuration. Pagination needs the same ordering, upserts need the same conflict policy, and key generation needs a driver-supported ID-retrieval path.

Verify every variant using real queries and transactions. When these differences are made explicit, the application can keep a consistent Java API while maintaining precise control over SQL on each database engine.
