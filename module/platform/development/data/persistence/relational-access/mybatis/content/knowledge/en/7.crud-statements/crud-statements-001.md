# Declaring select, insert, update, and delete in XML

## Lesson Objectives

MyBatis lets you write SQL directly and bind each statement to a Java method. In Mapper XML, the four fundamental elements are `<select>`, `<insert>`, `<update>`, and `<delete>`. Choosing the right element helps MyBatis handle the corresponding operation type, parameters, and results properly.

In the **CRUD Statements** chapter of the **MYBATIS** module, this lesson builds a product Mapper with full read, create, update, and delete operations. You will see how to explicitly write SQL in Java, bind values, and map results consistently. This provides the foundation for continuing with dynamic SQL, `TypeHandler`, transactions, caching, batching, testing, query optimization, and Spring Boot integration.

After this lesson, you can:

- Declare all four statement types in the same Mapper XML.
- Connect the namespace and statement IDs to a Java interface.
- Use `resultMap` for read data and placeholders for input parameters.
- Distinguish between result objects, result lists, affected row counts, and generated keys.
- Manage commit/rollback when performing write operations.
- Avoid updating or deleting outside the intended scope.

## 1. CRUD and the Contract of Each Statement Type

CRUD stands for Create, Read, Update, and Delete. For standard SQL operations, they map as follows:

| Need | XML Element | Common SQL | Common Java Return Type |
| --- | --- | --- | --- |
| Read data | `<select>` | SELECT | Object, `List<T>`, single value type |
| Create data | `<insert>` | INSERT | `int` as affected row count |
| Update data | `<update>` | UPDATE | `int` as affected row count |
| Delete data | `<delete>` | DELETE | `int` as affected row count |

The return type of an insert method is not by default the ID of the newly created record. Affected row count, generated keys, and a parameter object populated with keys are distinct concepts.

This example uses basic SQL operations and a standard execution mode such as `SIMPLE`. With `BATCH`, immediate update results behave differently: you must inspect the results after flushing rather than treating the immediate return value as the actual row count.

## 2. Linking the Interface with Mapper XML

Suppose the interface has the fully qualified name:

```text
vn.example.catalog.ProductMapper
```

The XML must have the corresponding namespace:

```xml
<mapper namespace="vn.example.catalog.ProductMapper">
```

The `findById` method links to the statement with local ID `findById`:

```text
vn.example.catalog.ProductMapper.findById
```

This is an identifier used to locate the statement, not a table name. A single Mapper can declare multiple operations on the same table and can also contain queries spanning multiple tables if the application design requires it.

```mermaid
flowchart LR
    A[ProductMapper method] --> B[namespace plus statement id]
    B --> C[Bind parameters via placeholders]
    C --> D[SQL executed via JDBC]
    D --> E{Operation type}
    E -- select --> F[Map results]
    E -- insert/update/delete --> G[Affected row count]
```

Registering an interface does not automatically generate CRUD SQL. Statements must be declared in XML or through another chosen SQL mechanism.

## 3. Practice Data

### 3.1. The product Table

The example uses PostgreSQL-compatible SQL and chooses application-assigned IDs so key generation does not need to be configured yet:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0)
);
```

Database constraints complement application-level validation. MyBatis does not automatically infer from a JavaBean that prices must be non-negative or stock must not be less than 0.

For other databases, verify data types, constraint syntax, and SQL differences before applying the example verbatim. Any optimizations or SQL extensions will need testing against the target DB/driver.

### 3.2. The Product JavaBean

```java
package vn.example.catalog;

import java.math.BigDecimal;

public class Product {
    private Long id;
    private String name;
    private BigDecimal unitPrice;
    private Integer stock;

    public Product() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }

    public Integer getStock() {
        return stock;
    }

    public void setStock(Integer stock) {
        this.stock = stock;
    }
}
```

`BigDecimal` is used for decimal prices. Wrapper types like `Long` and `Integer` can represent null in Java, whereas the schema requires all of these values when writing. The calling layer must validate input state before an insert or update operation.

### 3.3. The Mapper Interface

```java
package vn.example.catalog;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    List<Product> findByMinimumPrice(
        @Param("minimumPrice") BigDecimal minimumPrice
    );

    int insert(Product product);

    int update(Product product);

    int deleteById(@Param("id") long id);
}
```

Methods with `@Param` provide explicit parameter names. The two methods taking a single `Product` without `@Param` use the properties of `Product` directly as inputs, such as `#{name}` and `#{unitPrice}`.

## 4. Complete Mapper XML

Assume the resource `mybatis/catalog/ProductMapper.xml` is registered in the MyBatis configuration and present on the runtime classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.catalog.ProductMapper">
    <resultMap id="productResult" type="vn.example.catalog.Product">
        <id property="id" column="id" />
        <result property="name" column="name" />
        <result property="unitPrice" column="unit_price" />
        <result property="stock" column="stock" />
    </resultMap>

    <select id="findById" resultMap="productResult">
        SELECT id, name, unit_price, stock
        FROM product
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

    <select id="findByMinimumPrice" resultMap="productResult">
        SELECT id, name, unit_price, stock
        FROM product
        WHERE unit_price &gt;= #{minimumPrice,jdbcType=DECIMAL}
        ORDER BY unit_price ASC, id ASC
    </select>

    <insert id="insert" parameterType="vn.example.catalog.Product">
        INSERT INTO product (id, name, unit_price, stock)
        VALUES (
            #{id,jdbcType=BIGINT},
            #{name,jdbcType=VARCHAR},
            #{unitPrice,jdbcType=DECIMAL},
            #{stock,jdbcType=INTEGER}
        )
    </insert>

    <update id="update" parameterType="vn.example.catalog.Product">
        UPDATE product
        SET name = #{name,jdbcType=VARCHAR},
            unit_price = #{unitPrice,jdbcType=DECIMAL},
            stock = #{stock,jdbcType=INTEGER}
        WHERE id = #{id,jdbcType=BIGINT}
    </update>

    <delete id="deleteById">
        DELETE FROM product
        WHERE id = #{id,jdbcType=BIGINT}
    </delete>
</mapper>
```

To register the resource in standalone MyBatis, the mappers section of the configuration can contain:

```xml
<mappers>
    <mapper resource="mybatis/catalog/ProductMapper.xml" />
</mappers>
```

This is an addition to an existing configuration that already has a suitable DataSource and transaction mechanism, not a complete standalone configuration file.

Placeholders keep data separate from SQL. Do not wrap `#{name}` in single quotes and do not change it to `${name}` to interpolate the product name directly into the statement.

## 5. Declaring select: Data Shape and Result Cardinality

### 5.1. Select Returning a Single Object

```java
Product findById(@Param("id") long id);
```

For a standard mapped select returning a single `Product`:

- No matching row: the result is null.
- One matching row: returns the mapped `Product`.
- Multiple result rows exceeding the single-object contract: MyBatis may raise a too-many-results error instead of arbitrarily picking one row.

Querying by primary key in the example guarantees at most one row. Do not use a single-object return type to mask a query whose actual business semantics allow multiple rows.

### 5.2. Select Returning a List

```java
List<Product> findByMinimumPrice(BigDecimal minimumPrice);
```

In XML, the mapping type is still the **Product element**, described by `productResult`. Do not set `resultType="java.util.List"` intending to tell MyBatis that each row should become a list of `Product`.

With a standard list-returning flow, no matching rows produces an empty list. Result ordering is declared with `ORDER BY`, rather than relying on the physical storage order of records in the table.

The example reads multiple products for a small learning dataset. In real features, appropriate data limits or pagination are needed; a `List` return type does not automatically cap the number of rows the DB returns.

### 5.3. resultMap and resultType

`resultMap` is appropriate when you want to explicitly declare how the `unit_price` column maps to the `unitPrice` property. A simple select can also use `resultType` if aliases or name-mapping settings are sufficient.

Alternative example:

```xml
<select id="findById" resultType="vn.example.catalog.Product">
    SELECT id, name, unit_price AS "unitPrice", stock
    FROM product
    WHERE id = #{id}
</select>
```

This is an alternative replacing the select with the same ID in the main Mapper, not a second definition added alongside it. The quoted alias in the example fits the chosen PostgreSQL context.

Choose `resultMap` or `resultType` for the corresponding mapping purpose; do not declare both on the same select expecting them to complement each other automatically.

## 6. Declaring insert: New Data and Keys

### 6.1. Explicitly Specifying Columns and Value Order

```xml
INSERT INTO product (id, name, unit_price, stock)
VALUES (#{id}, #{name}, #{unitPrice}, #{stock})
```

An explicit column list makes intent clear and keeps the SQL independent of the full column order of the table. Placeholders in `VALUES` must match each column in position and data type.

Do not infer bind order from field order in the JavaBean. MyBatis builds parameter mappings from the declared SQL.

### 6.2. The Return Value Is Not the Primary Key

With a standard single-row insert and immediate execution:

```java
int affected = mapper.insert(product);
```

`affected` is the affected row count provided by the execution path, normally expected to be 1 for the illustrated statement. It does not automatically take the value of `product.id`.

Duplicate primary keys, `NOT NULL` violations, or `CHECK` violations normally cause the DB/driver to raise an error; they are not always represented as a silent 0.

### 6.3. Switching to Database-Generated Keys

An insert variant may use:

```xml
<insert id="insert"
        parameterType="vn.example.catalog.Product"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO product (name, unit_price, stock)
    VALUES (#{name}, #{unitPrice}, #{stock})
</insert>
```

This variant requires **the schema and driver to support the corresponding key generation/retrieval mechanism**. The lesson's primary table only has `id BIGINT PRIMARY KEY` and does not auto-generate IDs, so do not apply the replacement snippet directly while keeping the original DDL unchanged.

In PostgreSQL, a different schema design can use an identity column or another appropriate mechanism. After a successful insert, MyBatis can populate the key into the specified property; a Java method returning `int` still represents the affected row count.

`keyProperty` is a Java property path, not merely a DB column name. If the object is wrapped with `@Param`, the key path must account for the actual parameter structure. Generated key strategies and `selectKey` will need to be tested per database.

## 7. Declaring update: Specifying Modified Fields and Affected Rows

### 7.1. Update in the Example Rewrites the Listed Fields

```xml
UPDATE product
SET name = #{name},
    unit_price = #{unitPrice},
    stock = #{stock}
WHERE id = #{id}
```

This statement writes all three fields from the `Product` object. It does not automatically detect which fields changed in Java to update only those fields.

If you call a setter on a `Product` that was read without calling the Mapper write method, database data does not change on its own. MyBatis does not rely on a persistence context dirty-checking mechanism like some ORM usages.

Because the update writes all listed fields in full, the calling layer must supply valid values. A null field is bound according to the mapping and may be rejected by DB constraints; it does not automatically mean "skip this field."

If business logic requires partial updates, design a separate patch contract and dynamic SQL, and especially distinguish "field omitted" from "explicitly set field to NULL."

### 7.2. WHERE Must Express the Exact Scope

Omitting `WHERE` in an `UPDATE` can modify the entire table. Having a `WHERE` with an incorrect condition can also modify many unintended rows.

For primary-key updates as in the example, verify the affected row count against the contract. However, how matched rows vs. actually modified rows are counted can differ by DB/driver/configuration; for multi-DB applications, test rather than assuming every case behaves like a single environment.

### 7.3. Concurrent Updates Require Appropriate Business Conditions

Reading stock in Java and writing back a precomputed value can overwrite changes from another transaction. For deducting stock, a dedicated statement may be more suitable:

```xml
<update id="decreaseStock">
    UPDATE product
    SET stock = stock - #{quantity,jdbcType=INTEGER}
    WHERE id = #{id,jdbcType=BIGINT}
      AND stock &gt;= #{quantity,jdbcType=INTEGER}
</update>
```

The corresponding method takes ID and quantity named via `@Param`; positive quantity must be validated before running. This is an optional extension and is not part of the main interface yet.

If 0 rows are affected, the product may not exist or stock may be insufficient. Related business logic still needs proper transactions, conflict handling, and appropriate policies; a conditional `UPDATE` statement does not by itself complete an entire ordering workflow.

## 8. Declaring delete: Deleting Records and Interpreting the Result

```xml
<delete id="deleteById">
    DELETE FROM product
    WHERE id = #{id,jdbcType=BIGINT}
</delete>
```

With the example table and statement:

- Existing ID: expected to delete one row.
- Non-existent ID: may return a row count of 0 without an SQL error.
- If another table references it via a foreign key, deletion may be rejected or trigger configured constraint behavior.

Whether a row count of 0 is treated as safe idempotent success or as a "not found" error depends on the application contract. Do not let an uninterpreted `int` turn into an implicit business decision.

In multi-tenant applications, `WHERE` must typically also include the authorized data partition condition, not just the record key. Proper parameter binding does not replace authorization.

Soft delete is a different design, usually using `UPDATE` to change a status or deletion timestamp. Renaming a method to `delete` does not automatically turn a `DELETE` statement into a soft delete; the SQL must express the chosen mechanism.

## 9. Performing Write Operations Inside a Transaction

### 9.1. Example: Insert Then Update Price

The code below uses MyBatis directly, with a configured factory and an immediate executor such as `SIMPLE`. ID 101 does not exist prior to running:

```java
Product product = new Product();
product.setId(101L);
product.setName("Ban phim");
product.setUnitPrice(new BigDecimal("500000.00"));
product.setStock(10);

try (SqlSession session = factory.openSession(false)) {
    try {
        ProductMapper mapper = session.getMapper(ProductMapper.class);

        if (mapper.insert(product) != 1) {
            throw new IllegalStateException("Không thêm được sản phẩm");
        }

        Product saved = mapper.findById(101L);
        if (saved == null) {
            throw new IllegalStateException("Không đọc được sản phẩm vừa thêm");
        }

        saved.setUnitPrice(new BigDecimal("550000.00"));
        if (mapper.update(saved) != 1) {
            throw new IllegalStateException("Không cập nhật được sản phẩm");
        }

        List<Product> matches = mapper.findByMinimumPrice(
            new BigDecimal("500000.00")
        );
        System.out.println(matches.size());

        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

Required imports include `java.math.BigDecimal`, `java.util.List`, `org.apache.ibatis.session.SqlSession`, and the example classes.

`openSession(false)` disables auto-commit. After a successful commit, the sample product has price `550000.00` and stock 10. You should read it back in a new session to verify the post-transaction data.

Being able to read data within the same transaction does not prove it is committed for other transactions. Closing the session should also not be treated as a commit request.

This is a basic flow template. In complete infrastructure code, if rollback also fails, preserve the original error alongside the rollback failure for diagnostics.

### 9.2. Deleting in Another Unit of Work

After verifying the product exists, you can practice deletion:

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        int affected = mapper.deleteById(101L);
        if (affected != 1) {
            throw new IllegalStateException("Không tìm thấy sản phẩm cần xóa");
        }
        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

The example chooses a "not found is an error" contract to illustrate row-count checking. If the application wants idempotent deletion without failing, document that behavior explicitly in the service layer.

### 9.3. When Integrating with Spring

In a MyBatis–Spring or Spring Boot application, Mappers are typically injected and transactions are managed by Spring. In that setup, place transaction boundaries on the service using the integration mechanism, rather than copying the pattern of manually opening a session and manually committing in the middle of a managed transaction.

One invariant remains unchanged: writes belonging to the same business operation must actually participate in the same appropriate transaction. Calling multiple Mappers consecutively does not automatically guarantee atomicity.

## 10. Attributes Worth Reading Accurately from the Start

| Attribute | Meaning Within This Lesson |
| --- | --- |
| `id` | Local statement ID within the namespace |
| `parameterType` | Input type when declared; does not create aliases for Java variable names |
| `resultType` | Result type or element type for simple selects |
| `resultMap` | Reference to a result mapping definition |
| `statementType` | Selects how JDBC statement is used; typically prepared statement |
| `useGeneratedKeys` | Requests JDBC-provided generated key handling when appropriate |
| `keyProperty` | Java property receiving the key |
| `keyColumn` | Relevant key column in generated key results |

Normal selects use data results, whereas normal inserts/updates/deletes use update results. Do not add `resultType` to an update just because you want to receive an `int`; update return types are handled according to the Mapper method contract.

Some databases support DML that returns data rows, such as `RETURNING` syntax. Those cases require dedicated configuration and mapping approaches; do not extrapolate every variant simply by arbitrarily changing tag names from the basic CRUD example.

Cache options such as `useCache` and `flushCache` have default behaviors tied to statement types. Do not misuse statement types to bypass cache invalidation, and do not rely on cache as a consistency guarantee in place of transactions.

## 11. Common Mistakes When Writing CRUD XML

| Symptom | What to Check |
| --- | --- |
| Bound statement not found | Namespace, ID, interface, and loaded resources |
| Parameter not found | `@Param`, bean structure, and placeholder names |
| `unitPrice` missing after select | `resultMap`, aliases, or name-mapping settings |
| Select returns multiple rows when method returns one `Product` | Query conditions and result cardinality contract |
| Insert reports missing ID | Schema does not generate keys yet, but insert omitted the ID column |
| Insert returns 1 and is mistaken for ID 1 | Confusing affected row count with primary key |
| Update wipes data in other fields | Using a full-write statement with an incomplete input object |
| Update/delete affects too many rows | Missing or wrong `WHERE`, missing business scope conditions |
| SQL cannot be parsed from XML | Special characters, tag structure, or SQL syntax |
| Write succeeded but another connection cannot see it | Uncommitted transaction, rollback, or checking the wrong DB/visibility scope |

Do not assume every write error is bad input data. It could be a Mapper configuration error, data type mismatch, DB constraint, deadlock, or connection issue. Inspect the root cause of the exception as well as the SQL and parameters against test data.

## 12. Meaningful CRUD Testing

A baseline test suite should include:

1. **Valid insert:** expected row count and accurate physical data after commit.
2. **Select with and without data:** single object or null per contract.
3. **Select empty and multi-row lists:** accurate content, order, and price filter.
4. **Update a product:** right fields, right ID, other products unchanged.
5. **Update non-existent ID:** row count 0 interpreted clearly by the service.
6. **Delete with and without a record:** behavior matches the chosen contract.
7. **Constraint violation:** duplicate key or negative price fails appropriately.
8. **Rollback:** an error after a write leaves no uncommitted changes behind.

Tests must use an appropriate DB/driver to verify SQL, parameter bindings, and constraints. Mocking the Mapper can test service flow, but does not prove the XML actually executes.

After write operations, verify using an independent session or connection when confirming post-commit state. Do not rely solely on a `Product` held in memory or a result that might be cached in the same context.

For stock updates or competing operations, add concurrency scenarios. A CRUD sequence working in isolation does not prove overwrites or overselling are prevented.

## 13. Self-Check Exercises

### Exercise 1 — Choosing Tag and Result Type

A method finding multiple products returns `List<Product>`. What tag should the XML use, and is the mapping type `Product` or `List`?

**Answer guide:** use `<select>`, mapping each element to `Product` via an appropriate `resultMap` or `resultType`. Do not use `List` as the row type just to represent the output list.

### Exercise 2 — Interpreting Insert

A product has ID 101, and `mapper.insert(product)` returns 1. What do the two numbers represent?

**Answer guide:** 101 is the product key supplied by the application in the example; 1 is the affected row count. They do not substitute for one another.

### Exercise 3 — Distinguishing Setters from SQL

After reading a `Product`, you call `setStock(5)` and close the session without calling update. Does the DB automatically update stock?

**Answer guide:** no. Setters modify the Java object. Appropriate write statements and transaction management are required to change the DB.

### Exercise 4 — Checking Delete Scope

Why might `DELETE FROM product` run successfully yet still be a critical bug for a delete-by-ID feature?

**Answer guide:** valid SQL does not equate to correct business behavior. Missing `WHERE` makes the delete scope the entire table instead of the single requested ID.

### Exercise 5 — Checking Transactions

A flow succeeds on insert and then fails on update due to a constraint. If both operations must succeed together, what must the application do?

**Answer guide:** place them in the same appropriate transaction, roll back on error, and do not treat an executed insert as independently committed. If the insert was already committed earlier, rolling back a later transaction cannot undo the earlier commit.

## 14. Key Takeaways

`<select>`, `<insert>`, `<update>`, and `<delete>` describe distinct operation types in Mapper XML. Match namespace/IDs accurately to Java methods, bind values via `#{...}`, map read results, and interpret write row counts according to contract.

For every statement, you should be able to answer **what data it receives, which rows it affects, what it returns, and which transaction it belongs to**. These questions turn CRUD XML into a clear, testable, and consistently extensible data access layer.
