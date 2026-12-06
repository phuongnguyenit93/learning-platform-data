# Designing Mapper Interfaces Based on Data Access Needs

## 1. A Mapper Is a Data Access Contract

In the MYBATIS module, developers actively write SQL, while MyBatis assists with parameter binding, execution, and mapping results back to Java objects. A Mapper interface is where the Java contract for those operations is declared: what inputs are required, what data shape is returned, and what the result means to the caller.

An interface with only `insert`, `select`, `update`, and `delete` methods may not serve an application well. A list screen needs a few columns and a row limit; a price adjustment feature needs stale-version detection; inventory deduction needs a conditional atomic update. Mapper design should start from the concrete data access needs of these scenarios.

This lesson belongs to the **Mapper** chapter and focuses on interface design and its relationship with SQL, parameters, result maps, sessions, and transactions. Cache, batch, TypeHandler, Spring Boot, and testing topics are mentioned where they directly affect the method contract.

After this lesson, you will be able to:

- Choose clear Mapper scopes and method names.
- Design single parameters, multiple parameters, or criteria objects.
- Choose return types based on row count and intended usage.
- Design conditional updates and interpret affected row counts.
- Maintain the boundary between Mapper SQL and service-level business/transaction orchestration.

## 2. Starting from Usage Scenarios

Suppose a retail application has the following needs:

| Need | Required Data / Operation | Suitable Mapper Contract |
| --- | --- | --- |
| Display product list | ID, name, price; with filters and limit | `search(criteria)` returning a projection list |
| Display a product summary | At most one row by key | `findSummaryById(productId)` |
| Check whether an SKU exists | Only a yes/no indicator | `existsBySku(sku)` |
| Count results matching filters | A single aggregate value | `countMatches(criteria)` |
| Adjust price when data has not been changed by someone else | Update by ID and version | `updatePriceIfVersionMatches(...)` returning affected row count |
| Decrease available quantity when stock is sufficient | Atomic update with stock condition | `decreaseAvailableIfEnough(...)` returning affected row count |

These methods describe the application layer's needs better than a generic method that accepts a table name, column list, and SQL condition string.

Do not pass an arbitrary `whereClause` string from a controller into a Mapper and concatenate it with `${whereClause}`. That approach destroys the type contract and introduces SQL injection risk. For optional conditions, use criteria objects and structured dynamic SQL.

### A Practical Design Sequence

1. Identify what data or state change the caller needs.
2. Determine the maximum row count, how missing data is represented, and the access scope.
3. Determine parameters and result shape.
4. Write a method signature with clear meaning.
5. Write SQL and mappings that accurately fulfill that signature.
6. Verify success behavior, missing-data behavior, and update conflicts.

It is not necessary to use one huge data type for every step just because the operations relate to the same table.

## 3. Choosing the Scope of a Mapper

### 3.1. By Data Group and Access Need

One way to split Mappers is:

```text
ProductQueryMapper
  → Queries for lists, details, and statistics serving products

ProductCommandMapper
  → Conditional updates of product attributes

InventoryMapper
  → Reading and modifying available quantities
```

This is an option, not a requirement that every project must separate reads and writes. For a small feature, a concise `ProductMapper` can be easier to manage than many interfaces with very few methods.

Splitting becomes necessary when the scope becomes hard to understand, query groups serve different purposes, or configuration policies need separate control. Avoid a `CommonMapper` containing SQL for every table, and also avoid splitting every single statement into its own interface without reason.

### 3.2. A Mapper Does Not Have to Correspond to a Single Table

A reporting query can join multiple tables and return a DTO serving a screen. That is still a valid data access operation. There is no need to call multiple Mappers sequentially just to manually recreate a clear SQL join.

Conversely, do not cram an entire business workflow into one Mapper just because the workflow touches multiple tables. Decisions such as whether an order is allowed, how prices are calculated, or when notifications are sent usually belong to the application/business layer.

```mermaid
flowchart TD
    A[Controller or background job] --> B[Service: business validation and orchestration]
    B --> C[Mapper: data access contract]
    C --> D[SQL and parameter/result mapping]
    D --> E[Database]
    B --> F[Transaction boundary for unit of work]
```

## 4. Naming Methods by Behavior

Names like `findSummaryById`, `countMatches`, `existsBySku`, and `decreaseAvailableIfEnough` convey the condition and result shape. Names like `process`, `handleData`, and `query1` do not help callers understand the contract.

If a method returns a limited or ordered list, make that clear in the name, criteria object, or method documentation. Do not name a method `findAll` when it silently returns only one page without the caller knowing.

In standard Mappers, the namespace combined with the method name forms the statement ID. For example:

```text
example.shop.product.ProductQueryMapper.findSummaryById
```

Because parameter type signatures do not become part of the ID, avoid overloading:

```java
// Do not use this design expecting XML to distinguish the two statements.
ProductSummary find(long id);
ProductSummary find(String sku);
```

Replace them with distinct, meaningful names:

```java
ProductSummary findById(long id);
ProductSummary findBySku(String sku);
```

A generic interface like `BaseMapper<T>` also does not auto-generate SQL in MyBatis core. Reuse requires statement metadata or a real supplementary mechanism; merely declaring a generic interface does not generate corresponding `insert` and `select` statements.

## 5. Parameter Design

### 5.1. Single Parameter

For a simple key, you can use:

```java
ProductSummary findSummaryById(@Param("productId") long productId);
```

In XML:

```xml
WHERE id = #{productId,jdbcType=BIGINT}
```

`@Param` belongs to `org.apache.ibatis.annotations.Param`. An explicit name keeps XML independent of whether the compiler preserves Java parameter names.

### 5.2. Multiple Independent Parameters

```java
int updatePriceIfVersionMatches(
        @Param("productId") long productId,
        @Param("expectedVersion") long expectedVersion,
        @Param("unitPrice") BigDecimal unitPrice);
```

Parameter names are part of the contract with XML. Avoid relying on names like `param1` and `param2` when business names can be declared explicitly.

Changing `@Param("unitPrice")` to another name without updating XML is an unsynchronized change. Java may still compile, but parameter binding will fail at runtime.

### 5.3. Criteria Objects

When there are multiple filters that form a shared concept, use an object:

```java
List<ProductSummary> search(ProductSearchCriteria criteria);
```

With a single JavaBean not wrapped in `@Param`, XML can directly use `#{minPrice}` or `<if test="active != null">`.

If the signature is changed to:

```java
List<ProductSummary> search(@Param("criteria") ProductSearchCriteria criteria);
```

then XML must access properties through `criteria`, such as `#{criteria.minPrice}`. Do not treat adding `@Param` as a cosmetic change that has no effect on input structure.

### 5.4. Maps vs. Typed Objects

`Map<String, Object>` is flexible, but it pushes key names, value types, and typos to runtime. A criteria DTO lets both the IDE and readers see the contract.

A Map is still useful for genuinely dynamic reports or an infrastructure layer with its own contract. Do not use a Map for every query just to avoid defining a few clear properties.

### 5.5. Distinguishing No Filter from False or Zero

If `null` means skipping a condition, choose an appropriate wrapper type:

```java
private Boolean active;
private BigDecimal minPrice;
```

With `Boolean`, the three states `null`, `true`, and `false` can respectively mean no filter, active only, and inactive only. Using primitive `boolean` cannot represent the unfiltered state in this way.

For an ID list, you must specify whether an empty list means no results or skipping the condition. Do not let an `<if>` accidentally turn an empty ID set into a full-table query.

## 6. Choosing the Return Type

| Need | Commonly Used Type | Meaning to Clarify |
| --- | --- | --- |
| One row or none | Single DTO/object | Usually returns `null` if absent; more than one row is an error for the single-result path |
| Zero or one row, making absence explicit | `Optional<T>` when using corresponding MyBatis support | Does not turn multiple rows into a valid result |
| Multiple rows | `List<T>` | Empty result is usually an empty list |
| Total count | `long` | Suitable for counts larger than the `int` range |
| Yes/no | `boolean` | SQL should return a value representing existence, not load an entire object |
| Data modification | `int` | Affected row count in standard execution mode |
| Very large dataset | `Cursor<T>` in an appropriate design | Requires managing resources and the session throughout reading |

`List<ProductSummary>` in Java usually pairs with `resultType="...ProductSummary"` or an element-level result map. Do not use `resultType="list"` just because the method returns a list.

Do not choose `Map<String, Object>` for a row with a stable structure if a DTO makes the contract clearer. A method returning `Map` also does not automatically build a multi-row map keyed by ID; if a keyed result is needed, it must be designed with a mechanism such as `@MapKey` and an appropriate unique-key rule.

If querying one row by SKU, the database should have a unique constraint when business rules require SKU uniqueness. Do not use `LIMIT 1` to silently hide duplicate data that ought to be detected.

## 7. Projections Instead of Loading All Columns

If a product list only needs ID, name, and price, it can return `ProductSummary` instead of an object containing long descriptions, administrative metadata, and every related attribute.

Explicit projections provide three benefits:

- SQL selects only the columns needed for the usage scenario.
- The result map accurately reflects the returned data.
- Callers do not confuse a partially populated object with a full object.

Do not name a type `Product` and use it for both the full version and an ID/name-only version without distinction. A `null` attribute then makes it hard to tell whether the database actually holds `NULL` or the query simply omitted that column.

For monetary data, `BigDecimal` is generally more appropriate than `double` when exact decimal representation is required. If using a domain-specific type like `Money`, choosing a DTO is not enough; appropriate conversion such as a TypeHandler or suitable mapping must be configured.

## 8. Example: Designing a Product Mapper Group

The example below uses PostgreSQL, SQL `LIMIT/OFFSET`, and three Mappers. The code snippets describe the contract and mappings; to execute them in a standalone application, MyBatis, the JDBC driver, DataSource, and factory must be appropriately configured.

### 8.1. Illustrative Schema

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(60) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY REFERENCES product(id),
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

INSERT INTO product (id, sku, name, unit_price, active)
VALUES
    (1, 'KB-001', 'Keyboard', 450000.00, TRUE),
    (2, 'MS-001', 'Mouse', 200000.00, TRUE);

INSERT INTO inventory (product_id, available_qty)
VALUES (1, 10), (2, 5);
```

### 8.2. Result Projection

```java
package example.shop.product;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String name;
    private BigDecimal unitPrice;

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
}
```

This type serves summary information only and does not hold the full state needed to update a product.

### 8.3. Criteria Object

```java
package example.shop.product;

import java.math.BigDecimal;

public class ProductSearchCriteria {
    private Boolean active;
    private BigDecimal minPrice;
    private int offset;
    private int limit = 20;

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }

    public BigDecimal getMinPrice() {
        return minPrice;
    }

    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public int getOffset() {
        return offset;
    }

    public void setOffset(int offset) {
        this.offset = offset;
    }

    public int getLimit() {
        return limit;
    }

    public void setLimit(int limit) {
        this.limit = limit;
    }
}
```

The `search` contract requires non-null criteria, non-negative offset, and a positive limit not exceeding the application's allowed maximum. Validation belongs in the request-handling or service layer before calling the Mapper.

### 8.4. Query Mapper

```java
package example.shop.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductQueryMapper {
    ProductSummary findSummaryById(@Param("productId") long productId);

    List<ProductSummary> search(ProductSearchCriteria criteria);

    long countMatches(ProductSearchCriteria criteria);

    boolean existsBySku(@Param("sku") String sku);
}
```

`search` and `countMatches` share the same filters, while count does not apply limit/offset. If an application continually mixes up these properties, the filter object can be separated from the pagination request. For a small example, clearly documenting each method's meaning is sufficient.

Mapper XML, placed at `mapper/ProductQueryMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.product.ProductQueryMapper">
  <resultMap id="productSummaryMap"
             type="example.shop.product.ProductSummary">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
    <result property="unitPrice" column="unit_price"/>
  </resultMap>

  <sql id="criteriaConditions">
    <if test="active != null">
      AND active = #{active,jdbcType=BOOLEAN}
    </if>
    <if test="minPrice != null">
      AND unit_price &gt;= #{minPrice,jdbcType=DECIMAL}
    </if>
  </sql>

  <select id="findSummaryById" resultMap="productSummaryMap">
    SELECT id, name, unit_price
    FROM product
    WHERE id = #{productId,jdbcType=BIGINT}
  </select>

  <select id="search" resultMap="productSummaryMap">
    SELECT id, name, unit_price
    FROM product
    <where>
      <include refid="criteriaConditions"/>
    </where>
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
    OFFSET #{offset,jdbcType=INTEGER}
  </select>

  <select id="countMatches" resultType="long">
    SELECT COUNT(*)
    FROM product
    <where>
      <include refid="criteriaConditions"/>
    </where>
  </select>

  <select id="existsBySku" resultType="boolean">
    SELECT EXISTS (
      SELECT 1 FROM product WHERE sku = #{sku,jdbcType=VARCHAR}
    )
  </select>
</mapper>
```

The shared fragment helps `search` and `count` maintain the same conditions. It does not automatically guarantee synchronization if one method is later modified with extra conditions outside the fragment.

`existsBySku` is useful for early feedback, but it does not replace the `UNIQUE` constraint. Two transactions can still both check that an SKU does not exist and then both attempt to insert; the database must enforce uniqueness.

### 8.5. Mapper for Updating Price with Optimistic Locking

```java
package example.shop.product;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface ProductCommandMapper {
    int updatePriceIfVersionMatches(
            @Param("productId") long productId,
            @Param("expectedVersion") long expectedVersion,
            @Param("unitPrice") BigDecimal unitPrice);
}
```

XML at `mapper/ProductCommandMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.product.ProductCommandMapper">
  <update id="updatePriceIfVersionMatches">
    UPDATE product
    SET unit_price = #{unitPrice,jdbcType=DECIMAL},
        version = version + 1
    WHERE id = #{productId,jdbcType=BIGINT}
      AND version = #{expectedVersion,jdbcType=BIGINT}
  </update>
</mapper>
```

In normal row-count update mode:

- `1`: a row matched both ID and version, and the update affected that row in the current transaction.
- `0`: no row matched both conditions; either the product does not exist or the version has changed.

Do not conclude with certainty that "someone else modified it" from `0` alone. Reporting a detailed cause requires designing an additional read or error convention, while also accounting for the possibility that data continues to change between operations.

The service validates that the price is non-null and non-negative before calling. The check constraint in the schema is an additional safeguard, not a replacement for application error reporting.

### 8.6. Mapper for Conditional Available-Stock Deduction

```java
package example.shop.product;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    int decreaseAvailableIfEnough(
            @Param("productId") long productId,
            @Param("quantity") int quantity);
}
```

XML at `mapper/InventoryMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.product.InventoryMapper">
  <update id="decreaseAvailableIfEnough">
    UPDATE inventory
    SET available_qty = available_qty - #{quantity,jdbcType=INTEGER}
    WHERE product_id = #{productId,jdbcType=BIGINT}
      AND available_qty &gt;= #{quantity,jdbcType=INTEGER}
      AND #{quantity,jdbcType=INTEGER} &gt; 0
  </update>
</mapper>
```

The sufficiency check and subtraction reside in the same statement. This avoids the race gap of reading inventory in the application, checking it, and then running an unconditional update.

`0` means no row satisfied all conditions, including insufficient stock, missing inventory row, or invalid quantity. The service must still validate a positive quantity before calling and interpret the result appropriately.

An atomic UPDATE statement does not mean the entire order placement workflow is already transactionally sound. If creating an order, writing order lines, or deducting multiple products is also involved, the service must coordinate them within an appropriate transaction boundary.

### 8.7. Registering the Mappers

In a plain Java configuration that already has a DataSource and environment, add the exact resources:

```xml
<mappers>
  <mapper resource="mapper/ProductQueryMapper.xml"/>
  <mapper resource="mapper/ProductCommandMapper.xml"/>
  <mapper resource="mapper/InventoryMapper.xml"/>
</mappers>
```

Place this section in a valid position inside `mybatis-config.xml`. Resources under `src/main/resources/mapper` are referenced by the classpath name `mapper/...`, not the source tree path.

Use the same namespace as the interface and the same ID as the method name. The existence of the interface does not prove that the XML has been loaded into the factory in use.

## 9. Placing Transaction Boundaries at the Unit of Work

A plain Java example that deducts available quantities of two products so both succeed or both roll back:

```java
package example.shop.product;

import java.util.Objects;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class InventoryService {
    private final SqlSessionFactory factory;

    public InventoryService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void decreaseTwoProducts(
            long firstProductId, int firstQuantity,
            long secondProductId, int secondQuantity) {
        if (firstQuantity <= 0 || secondQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (firstProductId == secondProductId) {
            throw new IllegalArgumentException(
                    "This example requires two different products");
        }

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                InventoryMapper mapper = session.getMapper(InventoryMapper.class);

                if (mapper.decreaseAvailableIfEnough(
                        firstProductId, firstQuantity) != 1) {
                    throw new IllegalStateException(
                            "Could not deduct the first product");
                }
                if (mapper.decreaseAvailableIfEnough(
                        secondProductId, secondQuantity) != 1) {
                    throw new IllegalStateException(
                            "Could not deduct the second product");
                }

                session.commit();
            } catch (RuntimeException failure) {
                session.rollback();
                throw failure;
            }
        }
    }
}
```

Both calls share the same session and transaction. If each Mapper opened its own session and committed independently, the service could no longer guarantee that both updates are atomic together.

The example explicitly chooses `ExecutorType.SIMPLE` to interpret row counts immediately on each call. In a real multi-product workflow, a consistent update ordering policy and conflict handling tailored to load requirements are also needed; transactions can still experience contention in the database.

When Spring Boot integrates MyBatis, Mappers are typically injected and `@Transactional` is placed on the service via Spring's transaction mechanism. The Mapper must be bound to the proper factory/DataSource and transaction manager. The annotation takes effect only when calls go through the corresponding transaction management mechanism; do not manually open another plain Java session and assume it participates in the current Spring transaction.

## 10. Update Contracts, Generated Keys, and Batch

### 10.1. Affected Row Count Is Not the Auto-Generated Key

An insert method typically has the form:

```java
int insert(NewProduct command);
```

This is an illustrative signature; `NewProduct` is an application input DTO. If SQL enables generated keys with `keyProperty="id"`, that DTO needs an appropriate property to receive the key. The returned `int` value is still the update result according to the execution mechanism, not the new ID.

Do not name a method `createAndReturnId` when it returns `int` and actually returns the affected row count. If the application layer wants an ID, it can read the ID populated into the DTO and expose a separate service contract.

### 10.2. Do Not Use void If the Caller Needs to Detect No-Op Updates

If business logic needs to know whether an update actually matched any row, `void` discards critical information. Returning the row count lets the service detect missing data or unmet conditions.

A `boolean` return type for updates may indicate whether there was an effect according to the Mapper mechanism, but it loses the exact count. When exactly one row must be guaranteed, `int` usually expresses the contract better.

### 10.3. Batch Changes When Results Become Available

With the `BATCH` executor, updates may only be queued. The immediate return value from a Mapper call must not be interpreted as the number of database rows executed; actual results must be handled at flush/commit time via the batch mechanism.

Therefore, methods used for optimistic locking checks or stock deduction that make immediate decisions based on `rows == 1` need an execution mode that supports that contract. Do not switch the entire application to BATCH just for optimization while leaving all result-checking branches unchanged.

Generated keys in batch mode also depend on execution timing and driver support. Do not promise callers that an ID is definitely available immediately after each batched insert call.

## 11. Pagination, Sorting, and Large Queries

### 11.1. Pagination Must Have Clear Limits and Ordering

The example criteria object includes offset and limit, and the SQL sorts by the `id` key. The service must reject excessively large limits and negative offsets. Do not let a search method default to returning the entire table when inputs are omitted.

`ORDER BY` defines the expected order; if sorting by a non-unique column, add a stable secondary key when needed. For large datasets, keyset pagination such as `findAfterId(lastSeenId, limit)` can be designed instead of large offsets, depending on navigation needs.

### 11.2. Do Not Accept Arbitrary Sort Column Names

`ORDER BY #{sortColumn}` binds a value; it does not turn it into a column identifier. Using `${sortColumn}` with an external string introduces SQL injection risk.

Design a controlled set of sort choices, using an enum or criterion code to select valid SQL branches. The final column name must be decided by the application from a known set.

### 11.3. Count and List Can Observe Data at Two Different Points in Time

Even within the same session, `countMatches` followed by `search` does not automatically guarantee a consistent snapshot across all isolation levels. For instance, under `READ COMMITTED`, the two statements may observe different committed data.

If the UI tolerates minor discrepancies between count and page results, document that explicitly. If business rules require a consistent snapshot, design an appropriate transaction or query rather than merely changing the Mapper signature.

### 11.4. Cursors Require Their Own Resource Boundary

If returning `Cursor<T>`, reading may span a longer period and requires the session/connection to remain open. Do not create a cursor inside a session's try-with-resources block and close the session before the caller finishes reading.

This is why return type selection depends on more than row count. It also declares resource ownership to the caller or orchestration layer.

## 12. Data Scope and Access Conditions

In multi-tenant or multi-user applications, access needs usually carry an ownership scope. A method like `findOrderById` may fail to express that mandatory condition.

A clearer contract example:

```java
OrderView findByIdAndCustomerId(
        @Param("orderId") long orderId,
        @Param("customerId") long customerId);
```

This is an example signature for an application `OrderView` DTO. The SQL must include both conditions:

```sql
WHERE id = #{orderId}
  AND customer_id = #{customerId}
```

The service obtains the customer ID from a verified access context; do not trust a customer ID supplied directly by the client while bypassing authorization policies. The Mapper places the required scope into SQL conditions, while deciding who is allowed to do what remains part of application design.

A method returning too many columns can also expose unnecessary data. Task-specific projections help reduce that exposure, though they do not replace authorization policies.

## 13. Session, Cache, and Mapper Proxy Lifetime

In plain Java, a Mapper obtained from `session.getMapper(...)` is tied to that session. Do not keep the proxy in a singleton after the session has closed, and do not share a `DefaultSqlSession` across threads.

Sharing the factory and opening a session per unit of work is the standard approach. In Spring, Mapper beans coordinate with integration-managed sessions; this lifecycle differs from manually retaining a proxy from a plain Java session.

Caching also does not change the meaning of the contract. Two identical query calls within the same session may be served from local cache depending on configuration and state. Do not infer that "calling a Mapper method" always equals "sending another SQL query to the database."

When separating read and write Mappers into different namespaces, if second-level caching is enabled for queries, evaluate invalidation when data is written from the other namespace. Cleanly splitting interfaces does not automatically coordinate caches; `cache-ref` or another suitable consistency strategy may be needed.

## 14. Evaluating Design by Behavior

A good interface must be verified with representative data and scenarios, not just compilation:

| Behavior to Verify | Concrete Example |
| --- | --- |
| Result shape | `unit_price` maps accurately to `unitPrice` |
| Missing data | A non-existent summary and an empty list are handled properly |
| Three-state filter | `active=null`, `true`, `false` produce their three defined meanings |
| Count and search | Use the same conditions; count is not truncated by pagination |
| Conditional update | Matching version affects one row; stale version does not overwrite |
| Inventory | Sufficient stock deducts properly; insufficient stock never makes quantity negative |
| Transaction | Second update failure rolls back the first update |
| Concurrency | Competing requests cannot collectively consume stock beyond SQL conditions |
| Binding | `@Param` names, namespace, and IDs match XML declarations |

Mocking a Mapper is useful for testing how a service interprets `0`/`1` results, but it does not prove that SQL, result maps, or update atomicity are correct. Those properties must be verified against the real MyBatis path and an appropriate database.

Optimize only after the contract is right: fetch only needed columns, bound result sizes, avoid per-row repeated queries, and inspect execution plans for critical queries. Do not trade away SQL clarity and input control for an overly generic method.

## 15. Practice Exercises

1. From a product list screen, list the data genuinely needed and design a projection and Mapper signature. Explain why loading all columns is unnecessary.
2. Write criteria cases for `active=null`, `true`, and `false`; verify that search and count use the same rules.
3. Add a lookup method by SKU assuming SKU uniqueness. Identify the database constraint needed instead of merely adding `LIMIT 1`.
4. Run two price updates with the same expected version in a test environment. Explain why both cannot succeed with the same version.
5. Send two concurrent requests to deduct from low stock. Compare a conditional update with read-then-unconditional-update.
6. Describe what must change to run an update workflow under the BATCH executor, especially checking row counts and obtaining generated keys.
7. Design an order-read method with a mandatory owner condition, and identify where the owner comes from in the application context.

Your work is complete when each method clearly answers: what it accesses, under what conditions, what the returned data or row count means, and what transaction/resource scope it belongs to. That contract forms the foundation for SQL, mappings, and the service layer to work together consistently.