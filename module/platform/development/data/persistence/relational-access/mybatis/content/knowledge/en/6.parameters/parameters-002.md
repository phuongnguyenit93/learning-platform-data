# Passing JavaBean Objects and Accessing Nested Properties

## Lesson Objectives

A real-world query often has several related conditions: the tenant owning the data, customer name, amount range, or shipping address. Instead of passing a string of loose parameters, you can group them into a JavaBean and let MyBatis read each property, including properties of child objects.

In the **Parameters** chapter of the **MYBATIS** module, this lesson guides you through identifying the root object and writing accurate property paths. Organizing parameters this way helps Java applications write SQL deliberately while mapping parameters and results consistently across Mappers, `SqlSession`, `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, batching, and Spring Boot integration.

After this lesson, you will be able to:

- Pass a JavaBean as a Mapper parameter.
- Access direct and nested properties with `#{...}`.
- Explain the difference when adding `@Param` to an object parameter.
- Combine property paths with dynamic SQL conditions.
- Handle `null`, zero, empty strings, and required conditions according to business contracts.
- Diagnose errors caused by wrong property names or the wrong root object.

## 1. A JavaBean Is a Data Contract with Named Properties

A typical JavaBean represents state through fields and corresponding accessors:

```java
public class CustomerFilter {
    private String namePattern;

    public String getNamePattern() {
        return namePattern;
    }

    public void setNamePattern(String namePattern) {
        this.namePattern = namePattern;
    }
}
```

The property that the Mapper uses is `namePattern`, not the method name `getNamePattern`:

```xml
WHERE customer_name LIKE #{namePattern}
```

Public accessors, clear names, and concrete data types make the contract easy to read. MyBatis also has reflection mechanisms that can access fields directly in appropriate cases, so you should not conclude every object strictly requires getters and setters to work. However, a standard JavaBean is an easy-to-control choice for this learning example.

On the input side, MyBatis needs to **read** the object's data for binding. It does not automatically invoke setters to fill in missing conditions according to business rules.

## 2. A Single JavaBean Without @Param Is the Root Object

Consider the interface:

```java
List<OrderSummary> search(OrderSearchCriteria criteria);
```

With a single ordinary JavaBean parameter without `@Param`, the bean's properties are accessed directly from the root:

```xml
WHERE tenant_id = #{tenantId}
```

Do not manually prepend the Java variable name `criteria` to the path:

```xml
<!-- Incorrect for the single-root-bean contract without @Param above. -->
WHERE tenant_id = #{criteria.tenantId}
```

The variable name in the method signature does not implicitly become a wrapper around the JavaBean. If you rename the Java parameter from `criteria` to `query` while keeping the same type and passing style, the root path `#{tenantId}` still refers to the bean's property.

This is a key distinction to grasp before adding child objects. The right path always starts from **the parameter structure MyBatis receives**, not by blindly copying expressions you usually write in a service.

## 3. Accessing Nested Properties with Dot Notation

Suppose the root bean has a `customer` property, and the customer object has a `namePattern` property:

```text
OrderSearchCriteria
    tenantId
    customer
        namePattern
    amount
        minimum
        maximum
```

The corresponding expressions are:

```xml
#{tenantId}
#{customer.namePattern}
#{amount.minimum}
#{amount.maximum}
```

`customer.namePattern` means navigating from the root bean to the `customer` property, then reading the `namePattern` property of that object. It is not a dotted SQL column name.

This can extend across multiple levels:

```text
customer.address.city
```

To use this path, the Java model must actually have the corresponding `customer`, `address`, and `city` properties. Simply writing a path in XML does not make MyBatis instantiate missing objects or relationships.

```mermaid
flowchart LR
    A[Root Bean: OrderSearchCriteria] --> B[customer]
    B --> C[namePattern]
    A --> D[amount]
    D --> E[minimum]
    D --> F[maximum]
    C --> G[Bind value to JDBC]
    E --> G
    F --> G
```

Nested objects are purely a way to organize input data. They do not mean MyBatis automatically joins tables, persists child objects, or infers foreign-key relationships. You still write the SQL yourself.

## 4. Complete Example: Order Search Filter

### 4.1. Sample Table

The example stores the customer name at order creation time directly in the order table to stay focused on parameters:

```sql
CREATE TABLE sales_order (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_name VARCHAR(200) NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL
);

INSERT INTO sales_order (id, tenant_id, customer_name, total_amount)
VALUES (1001, 7, 'An', 500000.00);

INSERT INTO sales_order (id, tenant_id, customer_name, total_amount)
VALUES (1002, 8, 'An', 600000.00);
```

`tenant_id` is a required condition to restrict data to the active tenant. The example only demonstrates keeping this condition in SQL; the application must still obtain the tenant from an authenticated context rather than blindly trusting user-submitted values.

### 4.2. Child Object Holding Customer Filter

```java
package vn.example.order;

public class CustomerFilter {
    private String namePattern;

    public String getNamePattern() {
        return namePattern;
    }

    public void setNamePattern(String namePattern) {
        this.namePattern = namePattern;
    }
}
```

`namePattern` is a SQL `LIKE` pattern. For example, `An%` searches for patterns starting with `An`, depending on the database's collation rules. It is not named `name` while secretly carrying a different search semantic.

### 4.3. Child Object Holding Amount Range

```java
package vn.example.order;

import java.math.BigDecimal;

public class AmountRange {
    private BigDecimal minimum;
    private BigDecimal maximum;

    public BigDecimal getMinimum() {
        return minimum;
    }

    public void setMinimum(BigDecimal minimum) {
        this.minimum = minimum;
    }

    public BigDecimal getMaximum() {
        return maximum;
    }

    public void setMaximum(BigDecimal maximum) {
        this.maximum = maximum;
    }
}
```

Use `BigDecimal` to represent exact decimal numbers according to business rules. `minimum=null` means there is no lower bound in this query; `minimum=0` is an actual numeric lower bound.

### 4.4. Root Bean

```java
package vn.example.order;

public class OrderSearchCriteria {
    private Long tenantId;
    private CustomerFilter customer;
    private AmountRange amount;

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public CustomerFilter getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerFilter customer) {
        this.customer = customer;
    }

    public AmountRange getAmount() {
        return amount;
    }

    public void setAmount(AmountRange amount) {
        this.amount = amount;
    }
}
```

The two child objects can default to `null`. That means the corresponding filter group was not provided, not that the bean is necessarily invalid.

By contrast, `tenantId` must have a value before calling the Mapper according to the application contract. A Java type allowing `null` does not mean every state of the object is valid for querying.

### 4.5. Result Object

```java
package vn.example.order;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private String customerName;
    private BigDecimal totalAmount;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

The parameter bean and the result bean have two different responsibilities. There is no need to cram every search condition into a single entity just because the query reads the same table.

## 5. Mapper XML with Nested Conditions

### 5.1. Interface

```java
package vn.example.order;

import java.util.List;

public interface OrderMapper {
    List<OrderSummary> search(OrderSearchCriteria criteria);
}
```

### 5.2. Corresponding XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.order.OrderMapper">
    <resultMap id="summaryResult" type="vn.example.order.OrderSummary">
        <id property="id" column="id" />
        <result property="customerName" column="customer_name" />
        <result property="totalAmount" column="total_amount" />
    </resultMap>

    <select id="search"
            parameterType="vn.example.order.OrderSearchCriteria"
            resultMap="summaryResult">
        SELECT id, customer_name, total_amount
        FROM sales_order
        WHERE tenant_id = #{tenantId,jdbcType=BIGINT}

        <if test="customer != null
                  and customer.namePattern != null
                  and customer.namePattern != ''">
            AND customer_name LIKE #{customer.namePattern,jdbcType=VARCHAR}
        </if>

        <if test="amount != null and amount.minimum != null">
            AND total_amount &gt;= #{amount.minimum,jdbcType=DECIMAL}
        </if>

        <if test="amount != null and amount.maximum != null">
            AND total_amount &lt;= #{amount.maximum,jdbcType=DECIMAL}
        </if>

        ORDER BY id
    </select>
</mapper>
```

Points to observe:

- `tenantId` is read directly from the root bean.
- `customer.namePattern` and `amount.minimum` are nested property paths.
- Each optional group checks the parent object before accessing child properties in dynamic conditions.
- Values are passed with `#{...}`, not injected directly as strings into SQL.
- The less-than comparison operator in XML is written as `&lt;` to keep the XML valid.
- The tenant condition stays fixed in the SQL, not omitted when optional filters are absent.

`parameterType` here describes the statement's input type. It can be omitted when MyBatis can infer enough information from the call and data; not every `select` is required to declare this attribute.

Declaring `parameterType` does not create a variable named `criteria`. Nor does it validate constraints such as the lower bound being less than the upper bound.

## 6. Preparing and Validating the Bean Before Calling the Mapper

### 6.1. Building a Criteria Object

```java
CustomerFilter customer = new CustomerFilter();
customer.setNamePattern("An%");

AmountRange amount = new AmountRange();
amount.setMinimum(new BigDecimal("0.00"));
amount.setMaximum(new BigDecimal("1000000.00"));

OrderSearchCriteria criteria = new OrderSearchCriteria();
criteria.setTenantId(7L);
criteria.setCustomer(customer);
criteria.setAmount(amount);
```

The types belong to the example package; `BigDecimal` is from `java.math`. The tenant value in this practice snippet is provided directly; in a real system, it must come from an authorized context.

### 6.2. Validating Required Conditions

A simple validation method placed in the service layer:

```java
private static void validate(OrderSearchCriteria criteria) {
    if (criteria == null) {
        throw new IllegalArgumentException("Missing search criteria");
    }
    if (criteria.getTenantId() == null || criteria.getTenantId() <= 0) {
        throw new IllegalArgumentException("Invalid tenant");
    }

    AmountRange range = criteria.getAmount();
    if (range == null) {
        return;
    }

    BigDecimal minimum = range.getMinimum();
    BigDecimal maximum = range.getMaximum();

    if (minimum != null && minimum.signum() < 0) {
        throw new IllegalArgumentException("Minimum amount cannot be negative");
    }
    if (maximum != null && maximum.signum() < 0) {
        throw new IllegalArgumentException("Maximum amount cannot be negative");
    }
    if (minimum != null && maximum != null
            && minimum.compareTo(maximum) > 0) {
        throw new IllegalArgumentException("Invalid amount range");
    }
}
```

The example does not assume MyBatis calls this method automatically. The calling layer must invoke it before querying. If a project uses another validation mechanism, it must still ensure that validation actually runs at the appropriate boundary.

### 6.3. Executing the Query

```java
validate(criteria);

try (SqlSession session = factory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    List<OrderSummary> orders = mapper.search(criteria);
    System.out.println(orders.size());
}
```

This snippet assumes `factory` is already connected to the DB and has loaded the Mapper, with `SqlSession` and `List` imported. It performs a read-only query and does not show bootstrapping or write transactions.

With the criteria above, the SQL sent over JDBC has the shape:

```sql
SELECT id, customer_name, total_amount
FROM sales_order
WHERE tenant_id = ?
  AND customer_name LIKE ?
  AND total_amount >= ?
  AND total_amount <= ?
ORDER BY id
```

The values are bound to the corresponding positions: `7`, `An%`, `0.00`, `1000000.00`. Nested beans only organize where data comes from; the DB still receives parameter values at specific positions.

## 7. Adding @Param Changes the Root Path

### 7.1. An Explicitly Named Bean

If the interface changes to:

```java
List<OrderSummary> search(
    @Param("criteria") OrderSearchCriteria criteria
);
```

then the parameter structure has a name `criteria`, and the XML must access properties through that name:

```xml
WHERE tenant_id = #{criteria.tenantId,jdbcType=BIGINT}

<if test="criteria != null
          and criteria.customer != null
          and criteria.customer.namePattern != null
          and criteria.customer.namePattern != ''">
    AND customer_name LIKE #{criteria.customer.namePattern,jdbcType=VARCHAR}
</if>
```

This is an alternative to the original contract. You must consistently update both `#{...}` and the `test` expressions of the other conditions, such as `criteria.amount.minimum`.

When the input is wrapped under a name via `@Param`, you can usually omit `parameterType` on the statement so you do not misdescribe the root bean as the entire parameter structure. You do not need to modify the JavaBean type just to give it a `criteria` property inside itself.

### 7.2. Combining Multiple Parameters

Example where `tenantId` is separated from the optional filter object:

```java
List<OrderSummary> searchForTenant(
    @Param("tenantId") long tenantId,
    @Param("filter") OrderSearchCriteria filter
);
```

The paths are now:

```xml
WHERE tenant_id = #{tenantId}

<if test="filter != null
          and filter.amount != null
          and filter.amount.minimum != null">
    AND total_amount &gt;= #{filter.amount.minimum}
</if>
```

This is an extended example to explain parameter structure, not something to add verbatim to the main Mapper. In a real design like this, use a filter class that no longer contains `tenantId` to avoid two competing sources for tenant.

### 7.3. Quick Comparison Table

| Mapper Signature | Tenant Path | Child Property Path |
| --- | --- | --- |
| `search(OrderSearchCriteria query)` | `#{tenantId}` | `#{customer.namePattern}` |
| `search(@Param("criteria") OrderSearchCriteria query)` | `#{criteria.tenantId}` | `#{criteria.customer.namePattern}` |
| `searchForTenant(@Param("tenantId") long id, @Param("filter") OrderSearchCriteria query)` | `#{tenantId}` | `#{filter.customer.namePattern}` |

The name inside `@Param` is the contract with SQL. Java variable names and object property names are separate things.

## 8. Null in Root Objects and Child Objects

### 8.1. Absence of Filters Is Not Always Valid

A public search method may allow optional conditions to be absent, yet still require a tenant or result limit. Do not decide that `search(null)` means "fetch every order" just because Java lets you pass `null`.

Define the contract upfront: whether the root object is required, which filter groups are optional, and which fields must always be present. Then write both Java validation and SQL to reflect that contract.

### 8.2. Guarding Parent Before Child in Dynamic SQL

With the condition:

```xml
<if test="amount != null and amount.minimum != null">
```

the expression uses `and` so it only reads the child property after confirming the parent object is present. This is the clear way to express an optional filter group.

Do not rely on assuming every nested access handles `null` identically. Property reads, method calls inside expressions, and reflection mechanisms across execution paths can differ. Explicit guards help dynamic SQL convey the exact intent.

If a `null` value genuinely needs to be written to the DB, it can be bound as `null` with an appropriate JDBC type. That is different from omitting a filter clause when a child object is not supplied.

### 8.3. Distinguishing Null from Zero

With `BigDecimal minimum`:

```xml
<if test="amount != null and amount.minimum != null">
```

keeps a lower bound of `0.00`. Do not test the lower bound with a condition that only means "truthiness" of the value, because `0` can be a valid value that needs to participate in SQL.

Similarly, wrappers like `Integer` can represent "not provided," whereas primitive `int` always has a value. Choose data types based on the contract, not only on the DB column type.

### 8.4. Distinguishing Empty Strings, Whitespace, and Wildcards

`namePattern != ''` skips empty strings but does not automatically filter out whitespace-only strings. Normalization policies should be applied in the data-preparation layer with clear rules.

Binding with `#{customer.namePattern}` keeps the string as a JDBC value, even if it contains quotes. However, `%` and `_` still carry wildcard semantics in `LIKE`. If literal string matching is required, escape them according to DB syntax and the chosen search policy.

Do not switch to `${customer.namePattern}` to make `LIKE` "easier to run." That injects text into SQL and does not solve the pattern contract.

## 9. Property Names Do Not Automatically Change to Match Column Names

Consider:

```text
JavaBean: customer.namePattern
SQL column: customer_name
```

You write:

```xml
customer_name LIKE #{customer.namePattern}
```

The left-hand side is the column name defined by SQL; the right-hand side is the Java property path. Do not change it to `#{customer.name_pattern}` just because the DB uses `snake_case`.

The `mapUnderscoreToCamelCase` setting primarily serves mapping result column names to Java properties in applicable situations. It is not a tool for fixing wrong parameter names in XML.

Likewise, an output-mapping `resultMap` does not define aliases for inputs. Declaring `<result property="customerName" column="customer_name" />` does not create a `customerName` property on the parameter bean if that bean does not have one.

## 10. A Parameter Bean Does Not Automatically Persist an Object Graph

Passing an object such as:

```text
order
    customer
    shippingAddress
    items
```

does not ask MyBatis to automatically insert customer, address, and item records. Paths like `#{customer.id}` only read data to bind to the declared SQL statement.

If a business operation requires multiple write statements, design the Mapper methods and transaction boundary accordingly. A parent insert and child inserts must actually participate in the appropriate transaction if they need to succeed or fail together.

For conditional updates, you also need to distinguish "do not send this field" from "send a request to set this field to NULL." A single JavaBean using `null` for both meanings may be insufficient to express a partial-update contract. That is an input-modeling problem, not a nested-path syntax error.

## 11. Keeping the Bean Stable During Execution

JavaBeans typically have setters and are easy to build and modify, but multiple threads must not concurrently mutate a bean while it is being used for a query.

Dynamic SQL may read properties to decide which clauses to include, and parameter binding subsequently reads the associated values. Mutating data between steps can cause the generated SQL and the executed values to no longer reflect a consistent set of conditions.

Practical guidelines:

- Prepare and validate the criteria before calling the Mapper.
- Use an object dedicated to each request rather than keeping a shared bean and mutating it repeatedly.
- Keep getters simple, without side effects or network/DB calls.
- Do not use getters to generate random values or mutate state on every invocation.
- When using batch execution and inspecting results or errors later, do not assume an object reference is an immutable snapshot of parameters at queue time.

In Spring Boot, the fact that a service is reused across requests does not mean the criteria bean should be stored as a shared field. The scopes of services, sessions, and input data are separate concerns.

## 12. Diagnosing Property Access Errors

### 12.1. Check in Order from Root to Leaf

For the path `criteria.customer.namePattern`, ask:

1. Is there a wrapper named `criteria` from `@Param` or the actual input structure?
2. Does the inner object have a `customer` property?
3. Does the customer object have a `namePattern` property of the right type and name?
4. Is the parent object or value `null` in a valid state?
5. Do dynamic SQL expressions and binding placeholders use the same root structure?

Do not fix paths by adding or removing prefixes at random. Cross-check the Mapper signature, annotations, and concrete bean model.

### 12.2. Common Symptoms

| Symptom | What to Check |
| --- | --- |
| No getter or property named `criteria` | Added the Java variable prefix to a root bean without `@Param` |
| `tenantId` not found after adding `@Param` | XML was not updated to `criteria.tenantId` |
| SQL is missing the `amount` condition | The `amount` object was not attached to the root bean or its property is `null` |
| Lower bound `0` does not appear | Dynamic condition checks truthiness instead of explicit `!= null` |
| Wrong name `name_pattern` | Confused the SQL column name with the Java `namePattern` property |
| SQL finds data, but result is missing properties | Check output mapping, which is separate from input parameter binding |
| Same filter yields inconsistent results | Concurrent mutation, getters with side effects, or no explicit result ordering |

Specific errors may be wrapped in a MyBatis exception. Read the root cause and the property/path name shown in the message, and inspect the SQL along with the necessary parameter details on test data.

Do not print the entire bean if it contains personal data or secrets. For structural diagnosis, parameter names, presence/absence of filter groups, and selected test values are usually enough.

## 13. Testing Parameter Behavior

A meaningful set of test cases for the example:

| Criteria | Expected Behavior |
| --- | --- |
| Only valid `tenantId` | Returns only orders for that tenant |
| `customer` is `null` | Omits customer condition, keeps tenant |
| `customer` has `null` or empty pattern | Handled according to the policy declared in XML |
| `amount` has only `minimum` | Adds only the lower bound |
| `amount` has only `maximum` | Adds only the upper bound |
| `minimum` equals `0` | Lower bound is still included |
| `minimum` greater than `maximum` | Rejected before calling the Mapper |
| Root bean `null` or missing tenant | Rejected according to the service contract |
| Pattern contains quotes | Remains a bound value, does not become SQL syntax |
| Adding `@Param` to the bean | Update both placeholders and tests; query remains correct |

With the two sample orders for tenant 7 and tenant 8, receiving only tenant 7's record verifies that the required condition is not dropped when optional groups are absent.

Testing against an appropriate DB/driver verifies dynamic SQL, binding, and results. Mocking the Mapper only checks the object the service passes; it does not prove MyBatis reads the XML paths correctly.

## 14. Self-Check Exercises

### Exercise 1 — Identifying the Root Path

The method is `search(OrderSearchCriteria query)` with no `@Param`. The bean has an `amount` property with a child property `maximum`. Which placeholder is appropriate?

**Suggested Answer:** `#{amount.maximum}`. The variable name `query` does not automatically create a `query.` prefix around a root bean.

### Exercise 2 — Updating After Adding an Annotation

Change the method to `search(@Param("filter") OrderSearchCriteria query)`. Which places in the XML need to be reviewed?

**Suggested Answer:** All input paths, including `#{filter.tenantId}`, `#{filter.amount.maximum}`, and conditions such as `filter != null and filter.amount != null`. Also review `parameterType` if it describes the bean as a direct root object.

### Exercise 3 — Preserving Zero

Why is checking `amount.minimum != null` clearer than a condition using just `amount.minimum` when `minimum` can be `0`?

**Suggested Answer:** You must distinguish "no lower bound" from "lower bound equal to 0." Zero is valid data, not a signal to omit the condition.

### Exercise 4 — Distinguishing Parameters from DB Relationships

The input bean has `customer.id`. Does MyBatis automatically generate a `JOIN` to the customer table when it sees `#{customer.id}`?

**Suggested Answer:** No. It reads the ID value for binding. Joins, related write statements, and transaction boundaries must still be designed separately.

## 15. Key Takeaways

For a single JavaBean input without `@Param`, properties are accessed directly from the root bean. Dots navigate through child objects; adding `@Param` creates an explicit access name and requires updating the corresponding paths.

Identify **the root object, every property along the path, and the meaning of missing data** before writing dynamic SQL. A stably prepared, properly validated bean bound via `#{...}` keeps Mappers readable, testable, and faithful to the query contract.