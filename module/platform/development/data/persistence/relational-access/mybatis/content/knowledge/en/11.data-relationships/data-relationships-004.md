# Passing Single or Composite Keys to Child Queries

When `association` or `collection` uses the `select` attribute, MyBatis reads values from the parent result row to supply parameters to another statement. With a single key, `column` names the column label to read. With a composite key, `column` can describe how to pass multiple columns into the child query's parameter properties.

This lesson belongs to the **Data Relationships** chapter of the **MYBATIS** module. The focus is on passing the right data from the parent ResultSet to the child SQL, distinguishing column labels from parameter names, keeping all key components intact, and verifying results with data capable of exposing mismatched relationship joins.

## 1. Where Does the Child Query Receive Data From?

Conceptual example:

```xml
<collection property="orders"
            column="customer_id"
            select="selectOrders"/>
```

Processing flow:

```text
Parent query returns a row
           |
           v
Read column labeled customer_id
           |
           v
Prepare parameters for statement selectOrders
           |
           v
Execute child SQL or register lazy loading
           |
           v
Assign child results to orders
```

`column` is not a Java property name on the parent object and not a SQL expression re-run by MyBatis. It specifies data taken from the parent query's result to prepare parameters.

If the parent object has property `id` while the SQL returns `c.id AS customer_id`, the source configuration must still reference the matching `customer_id` label.

## 2. Single Keys and Composite Keys Differ in Parameter Contract

### Single Key

```xml
column="tenant_id"
```

If the child statement takes a single `Long` value, MyBatis can read the `tenant_id` column to supply that single parameter.

### Composite Key

```xml
column="{tenantId=tenant_id,customerId=customer_id}"
```

The syntax inside curly braces describes pairs:

```text
parameter property = source column label
```

Correspondingly:

| Left side | Right side | Meaning |
| --- | --- | --- |
| `tenantId` | `tenant_id` | Assigns the value of column `tenant_id` to parameter `tenantId` |
| `customerId` | `customer_id` | Assigns the value of column `customer_id` to parameter `customerId` |

The child SQL can then use:

```sql
WHERE tenant_id = #{tenantId}
  AND customer_id = #{customerId}
```

The `=` sign inside the `column` string is not a SQL join condition. It describes how Java parameters are prepared for the other statement.

## 3. Example with Both Single and Composite Keys

Suppose we have multiple tenants. Each tenant has many customers; customer IDs are unique only within a tenant. Each customer has many orders.

```text
CustomerDetail
├── tenantId
├── customerId
├── name
├── tenant          loaded via single key tenant_id
└── orders          loaded via pair tenant_id + customer_id
```

If you only use `customer_id` to fetch orders, two tenants with the same customer ID could have their data mixed together. The composite key is not merely a syntactic detail; it expresses the complete identity of the relationship.

### 3.1. Schema

```sql
CREATE TABLE tenant (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE customer (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    name VARCHAR(100) NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id) REFERENCES tenant(id)
);

CREATE TABLE purchase_order (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer(tenant_id, id)
);

CREATE INDEX idx_order_customer
    ON purchase_order(tenant_id, customer_id);
```

### 3.2. Tenant-Distinguishing Data

```sql
INSERT INTO tenant (id, name)
VALUES (1, 'Store A');

INSERT INTO tenant (id, name)
VALUES (2, 'Store B');

INSERT INTO customer (tenant_id, id, name)
VALUES (1, 101, 'Linh at A');

INSERT INTO customer (tenant_id, id, name)
VALUES (1, 102, 'An at A');

INSERT INTO customer (tenant_id, id, name)
VALUES (2, 101, 'Linh at B');

INSERT INTO purchase_order (
    tenant_id, id, customer_id, total_amount
)
VALUES (1, 1001, 101, 100.00);

INSERT INTO purchase_order (
    tenant_id, id, customer_id, total_amount
)
VALUES (2, 1001, 101, 900.00);
```

Both tenants have customer `101` and order `1001`, but with different amounts. This data helps catch a child SQL statement that omits the tenant condition, instead of letting a fixture with globally unique IDs hide the bug.

## 4. JavaBeans Used in the Example

### 4.1. Tenant

```java
package com.example.customer;

public class TenantView {
    private Long id;
    private String name;

    public TenantView() {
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
}
```

### 4.2. Order

```java
package com.example.customer;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private BigDecimal totalAmount;

    public OrderSummary() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 4.3. Customer

```java
package com.example.customer;

import java.util.ArrayList;
import java.util.List;

public class CustomerDetail {
    private Long tenantId;
    private Long customerId;
    private String name;
    private TenantView tenant;
    private List<OrderSummary> orders = new ArrayList<>();

    public CustomerDetail() {
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public TenantView getTenant() {
        return tenant;
    }

    public void setTenant(TenantView tenant) {
        this.tenant = tenant;
    }

    public List<OrderSummary> getOrders() {
        return orders;
    }

    public void setOrders(List<OrderSummary> orders) {
        this.orders = orders;
    }
}
```

In this example, parent keys use wrapper types so missing or absent values do not turn into zero. The collection is initialized so a customer without orders can be represented by an empty list.

## 5. Complete Mapper: Passing a Single Key and a Key Pair

Interface:

```java
package com.example.customer;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<CustomerDetail> findByTenant(
        @Param("tenantId") Long tenantId
    );
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <resultMap id="tenantResult"
               type="com.example.customer.TenantView"
               autoMapping="false">
        <id column="id" property="id"/>
        <result column="name" property="name"/>
    </resultMap>

    <resultMap id="orderSummaryResult"
               type="com.example.customer.OrderSummary"
               autoMapping="false">
        <id column="id" property="id"/>
        <result column="total_amount" property="totalAmount"/>
    </resultMap>

    <resultMap id="customerDetailResult"
               type="com.example.customer.CustomerDetail"
               autoMapping="false">
        <id column="tenant_id" property="tenantId"/>
        <id column="customer_id" property="customerId"/>
        <result column="customer_name" property="name"/>

        <association property="tenant"
                     column="tenant_id"
                     select="selectTenant"
                     fetchType="eager"/>

        <collection property="orders"
                    column="{tenantId=tenant_id,customerId=customer_id}"
                    select="selectOrders"
                    fetchType="eager"/>
    </resultMap>

    <select id="findByTenant"
            resultMap="customerDetailResult">
        SELECT c.tenant_id AS tenant_id,
               c.id AS customer_id,
               c.name AS customer_name
        FROM customer c
        WHERE c.tenant_id = #{tenantId}
        ORDER BY c.id
    </select>

    <select id="selectTenant"
            parameterType="java.lang.Long"
            resultMap="tenantResult">
        SELECT id, name
        FROM tenant
        WHERE id = #{id}
    </select>

    <select id="selectOrders"
            parameterType="map"
            resultMap="orderSummaryResult">
        SELECT id, total_amount
        FROM purchase_order
        WHERE tenant_id = #{tenantId}
          AND customer_id = #{customerId}
        ORDER BY id
    </select>
</mapper>
```

Both child statements are invoked by ID from the resultMap. It is not mandatory to add interface methods just for MyBatis to reference them in this configuration.

### Path of the Single Key

For `selectTenant`:

```text
Column tenant_id in parent row
        -> a Long value
        -> parameterType of selectTenant
        -> condition WHERE id = #{id}
```

With a scalar parameter that has an appropriate TypeHandler, the placeholder uses that scalar value directly. The name `id` in the placeholder is not a property looked up on the `Long` object.

### Path of the Composite Key

For `selectOrders`:

```text
Column tenant_id    -> key tenantId in parameter Map
Column customer_id  -> key customerId in parameter Map
                          |
                          v
                WHERE tenant_id = #{tenantId}
                  AND customer_id = #{customerId}
```

The child statement declares `parameterType="map"` to explicitly indicate the context receiving two values in the example.

## 6. When You Want Explicit Parameter Names Even for a Single Key

If you want the tenant query to receive a context with key `tenantId` instead of a scalar, you can also use the multi-column syntax with just one pair:

```xml
<association property="tenant"
             column="{tenantId=tenant_id}"
             select="selectTenantByNamedKey"
             fetchType="eager"/>
```

```xml
<select id="selectTenantByNamedKey"
        parameterType="map"
        resultMap="tenantResult">
    SELECT id, name
    FROM tenant
    WHERE id = #{tenantId}
</select>
```

Either approach can be appropriate, but the contract must stay consistent:

| Preparation style | Expected parameter shape |
| --- | --- |
| `column="tenant_id"` with an appropriate scalar type | A single value |
| `column="{tenantId=tenant_id}"` with an appropriate Map/bean type | An object having key/property `tenantId` |

Do not pick `parameterType` arbitrarily just so the statement parses. Decide explicitly whether the child query receives a scalar or an object carrying multiple properties.

## 7. Using a DTO for a Composite Key Instead of a Map

A DTO documents the type of each key component:

```java
package com.example.customer;

public class CustomerKey {
    private Long tenantId;
    private Long customerId;

    public CustomerKey() {
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }
}
```

The collection can reference another statement:

```xml
<collection property="orders"
            column="{tenantId=tenant_id,customerId=customer_id}"
            select="selectOrdersByKey"
            fetchType="eager"/>
```

Child statement:

```xml
<select id="selectOrdersByKey"
        parameterType="com.example.customer.CustomerKey"
        resultMap="orderSummaryResult">
    SELECT id, total_amount
    FROM purchase_order
    WHERE tenant_id = #{tenantId}
      AND customer_id = #{customerId}
    ORDER BY id
</select>
```

MyBatis can instantiate the appropriate parameter object and assign values according to the property names on the left-hand side of the `column` string.

With this composite parameter preparation mechanism, use a type that can be instantiated by `ObjectFactory` and has matching writable properties. Do not replace the DTO with a record or an immutable type lacking a matching construction path and expect it to still be populated like a JavaBean.

Benefits of a DTO:

- Property names express the contract more clearly than arbitrary string keys.
- Each component's `Long` type is preserved when reading data.
- It can be reused in direct calls needing the same identifier.

A Map remains suitable for small configurations or when a dedicated type is unnecessary. Choose based on contract clarity rather than just fewer lines of code.

## 8. Source Names Are Column Labels, Not SQL Expressions

In the parent query:

```sql
SELECT c.tenant_id AS tenant_id,
       c.id AS customer_id
FROM customer c;
```

the configuration matching the returned labels is:

```xml
column="{tenantId=tenant_id,customerId=customer_id}"
```

Do not use:

```xml
column="{tenantId=c.tenant_id,customerId=c.id}"
```

intending to re-reference SQL expressions. MyBatis reads from the ResultSet; it does not send those two expressions `c.tenant_id` and `c.id` into a new query.

Nor should you use Java property names of the parent object on the source side if the SQL has no matching label.

If you rename alias `customer_id` to `customer_key`, you must update every place reading that label, including parent property mappings and child key-passing configurations. The SQL might still run even after key passing has gone out of sync.

`mapUnderscoreToCamelCase` does not automatically rewrite pairs inside an explicit `column` attribute. Keep parameter names and column names explicit on both sides.

## 9. Parent Method `@Param` Does Not Automatically Propagate to Child Statements

The root method has:

```java
List<CustomerDetail> findByTenant(@Param("tenantId") Long tenantId);
```

This `tenantId` name serves the `findByTenant` statement.

Nested select does not receive the parent method's full argument set by default. It prepares parameters from the ResultSet row according to the `column` configuration.

Therefore, even though the parent method already receives the tenant in its input, the parent query must still return the needed column if the nested select uses that column to prepare keys.

Similarly, the left-hand names in:

```xml
column="{tenantId=tenant_id,customerId=customer_id}"
```

are the names used by the child statement. They are not generated just because some interface method happens to have a `@Param` with the same name.

If the child statement is also called directly via a Mapper elsewhere, keep the direct-call contract consistent with the context prepared by the nested select. In particular, a direct call may use a Map/DTO or named parameters, whereas a nested select invokes the statement by ID without going through the same method-annotation processing step.

## 10. Handling `NULL` Key Components

### 10.1. Null Single Key

When a single source key value is SQL `NULL`, MyBatis has no non-null key to load the relationship along that path; the nested query may be skipped depending on parameter preparation.

The final shape of the property also depends on the model and mapping: an association may stay `null`, while an initialized collection may stay empty. Test the exact contract you intend to return.

### 10.2. A Composite Key Must Not Be Treated as Valid When Only Partial

With composite parameters, do not assume MyBatis only invokes the child query when **all** components are non-null. Parameter preparation may retain a parameter object whenever at least one source value is present, even if another component is null.

For example:

```text
tenantId = null
customerId = 101
```

is not a complete key in the sample schema. If this is a required relationship, the projection and data must guarantee both values are present.

The keys in the sample tables are all `NOT NULL`, so a parent query directly on the customer table has complete sources. If a key comes from a `LEFT JOIN` or an optional expression, explicitly design the semantics for a partially missing key.

### 10.3. Do Not Drop Key Conditions with Dynamic SQL

A dangerous pattern for correctness is:

```xml
WHERE customer_id = #{customerId}
<if test="tenantId != null">
    AND tenant_id = #{tenantId}
</if>
```

If tenant is missing due to a projection bug, the query suddenly widens across multiple tenants.

In a relationship identified by a mandatory key pair, keep all required conditions:

```sql
WHERE tenant_id = #{tenantId}
  AND customer_id = #{customerId}
```

and define a policy for detecting invalid inputs/sources. Do not treat a missing key part as an automatic signal to drop a query constraint.

Using wrapper types in key DTOs prevents confusing an unassigned component with a valid `0` or another default value.

## 11. Composite Keys Must Be Complete Across Schema, SQL, and Mapping

Correctness must be maintained simultaneously:

```text
Schema:
    PRIMARY KEY (tenant_id, id)
    FOREIGN KEY (tenant_id, customer_id)

Parent projection:
    includes tenant_id and customer_id

column string:
    passes both tenantId and customerId

Child SQL:
    filters by both tenant_id and customer_id
```

If any layer drops a component, the remaining layers cannot fix it automatically.

For instance, passing a Map with both keys while the child SQL only has:

```sql
WHERE customer_id = #{customerId}
```

means the tenant in the Map goes unused. The Mapper may run without error while returning orders from different customers into the same collection.

Conversely, child SQL with all placeholders can still receive missing or wrong parameters if the parent query fails to return the right source columns.

Do not concatenate keys into a single string like `1:101` just to pass them through one column when the two components have distinct types and meanings. Composite column syntax keeps the contract clearer and avoids unnecessary splitting and casting.

## 12. Query Cost, Caching, and Lazy Loading

Passing keys accurately does not mean the read path is optimal.

With many customers, the nested order query can emit one query per customer. The tenant relationship may reuse the same key within a session, but actual execution counts depend on caching, configuration, and session lifecycle.

Do not use caching as an excuse to skip checking for N+1. Observe distinct keys and cold-cache behavior when evaluating a read path.

If `fetchType="lazy"` is set, the parameters prepared for the relationship still must be right. Lazy loading only changes when loading happens; it does not supply a missing key component and does not automatically group keys into an `IN` clause.

For larger datasets, consider:

- A JOIN with appropriate identity mappings.
- Fetching a parent page and batch-loading children.
- Fetching only an aggregate projection if the full collection is not needed.

When batch-loading in a composite-key model, you must still preserve key pairs. A list of `customer_id` values without tenants can lose the identity protection that the nested select configuration provides.

## 13. Session Scope and Transactions

With eager loading, child queries execute during the result-loading flow according to configuration. With lazy loading, subsequent access may require session resources and appropriate integration mechanisms.

When using `SqlSession` directly, do not close the session and assume unread lazy relationships can still load properly anywhere.

In Spring Boot, Mappers must participate in the right DataSource and transaction manager. If multiple queries must observe a consistent data state, evaluate transaction boundaries and isolation levels according to business requirements.

Nor should a manual `SqlSession` be shared across multiple threads to load relationships in parallel. Session lifecycles must be managed according to the appropriate MyBatis usage model.

## 14. Testing with Colliding IDs Across Scopes

With the sample fixture, JUnit assertions can be:

```java
List<CustomerDetail> tenantA = mapper.findByTenant(1L);
assertEquals(2, tenantA.size());

CustomerDetail linhA = tenantA.get(0);
assertEquals(Long.valueOf(1L), linhA.getTenantId());
assertEquals(Long.valueOf(101L), linhA.getCustomerId());
assertEquals(Long.valueOf(1L), linhA.getTenant().getId());
assertEquals("Store A", linhA.getTenant().getName());
assertEquals(1, linhA.getOrders().size());
assertEquals(
    0,
    new BigDecimal("100.00").compareTo(
        linhA.getOrders().get(0).getTotalAmount()
    )
);

CustomerDetail anA = tenantA.get(1);
assertEquals(Long.valueOf(102L), anA.getCustomerId());
assertNotNull(anA.getOrders());
assertTrue(anA.getOrders().isEmpty());

List<CustomerDetail> tenantB = mapper.findByTenant(2L);
assertEquals(1, tenantB.size());
assertEquals(1, tenantB.get(0).getOrders().size());
assertEquals(
    0,
    new BigDecimal("900.00").compareTo(
        tenantB.get(0).getOrders().get(0).getTotalAmount()
    )
);
```

This test requires a real Mapper, the fixture, JUnit, `BigDecimal`, and an established `SqlSession` lifecycle or Spring context. Positional assertions rely on `ORDER BY c.id`.

Checking only `customerId == 101` or `orderId == 1001` would be insufficient in this fixture because both tenants share those values. The amounts and tenant verify the right relationship.

Additional cases worth adding as the application grows:

- Parent query returns no results.
- Single key points to an absent optional relationship.
- One composite key component is null due to an optional projection.
- A source column alias is intentionally renamed.
- Both Map and key DTO for the same query, if both are supported.
- Lazy access within an appropriate session scope.
- Query counts per distinct key when evaluating performance.

Mocking a Mapper does not prove the `column` string passes the right parameters. Integration tests must run through a real parent ResultSet and child statement.

## 15. Common Pitfalls

| Symptom | What to check |
| --- | --- |
| Child query does not load even though the relationship exists | Does the source column have a value, do aliases match, fetch type, and timing of access |
| Child query reports missing parameter | Left-hand names in composite column, parameterType, and placeholders |
| Loads data from another tenant by mistake | Are all key components passed and used? |
| SQL uses `c.id` but MyBatis fails to read source | Must use ResultSet labels, not SQL table expressions in the column string |
| Key DTO cannot be created or populated | Do constructors, setters, and property types match parameter creation? |
| Partial null key makes query return overly broad data | Dynamic SQL is dropping a mandatory condition |
| Renamed parent `@Param` yet child query stays broken | Nested select has its own parameter contract from `column` |
| Reading a list triggers many queries | N+1 from nested select; read strategy needs evaluation |

When diagnosing, write down two things separately:

```text
Parent row values:
    tenant_id = 1
    customer_id = 101

Expected child query parameters:
    tenantId = 1
    customerId = 101
```

Then verify whether the child SQL actually uses both. Do not tweak caches or TypeHandlers before knowing the key-passing path is right.

## 16. Practice Exercises

1. Create the schema and data with colliding customer IDs between two tenants.
2. Load the tenant using a single key from the `tenant_id` column.
3. Load the orders collection using a Map containing `tenantId` and `customerId`.
4. Switch the orders query to the `CustomerKey` DTO while keeping results unchanged.
5. Intentionally omit the tenant condition in a trial run to explain how incorrect data surfaces.
6. Rename a source alias and update the mapping and tests accordingly.
7. Record query counts when reading multiple customers and propose a batch-loading approach if needed.

You have completed this lesson when you can distinguish source columns, parameter property names, parameter object types, and the SQL conditions that consume the keys.

## 17. Key Takeaways

- Nested select's `column` reads from the parent result to prepare parameters for the child statement.
- For composite keys, use `{paramName=columnLabel,...}` and keep all identifying components intact.
- Parameter Maps or key DTOs must match the child query's `parameterType` and placeholders.
- Source names are ResultSet labels, not SQL expressions or arbitrary Java property names.
- A parent method's `@Param` does not automatically forward the entire input to nested queries.
- A partially null key must not become an excuse to drop mandatory conditions.
- Passing keys accurately still requires controlling N+1, session lifecycles, and transactions.
- Tests should include colliding IDs across scopes to detect missing key components.
