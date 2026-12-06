# Passing Multiple Arguments with @Param

## 1. Why Do Multiple Arguments Need a Clear Naming Contract?

In the MYBATIS module, applications write SQL directly and use MyBatis to map parameters and results to Java objects. When a Mapper method accepts multiple arguments, the SQL needs to know which value corresponds to the customer, status, result limit, or a criteria object.

Java distinguishes arguments by position and type in the method signature. MyBatis SQL typically accesses them by names such as `#{customerId}` or `#{filter.status}`. The `@Param` annotation establishes an explicit naming contract between the two sides.

```java
import org.apache.ibatis.annotations.Param;

List<OrderSummary> findByCustomer(
        @Param("customerId") long customerId,
        @Param("status") String status);
```

The corresponding XML can use:

```xml
WHERE customer_id = #{customerId}
  AND status = #{status}
```

This lesson belongs to the **Parameters** chapter and focuses on naming, parameter object shapes, nested parameters, collections, and common binding errors. `TypeHandler`, dynamic SQL, transactions, and batching are referenced only as needed to understand the parameter contract properly.

After this lesson, you will be able to:

- Use `org.apache.ibatis.annotations.Param` properly on Mapper arguments.
- Write placeholders and dynamic SQL expressions matching the declared names.
- Pass a JavaBean and a list in the same method.
- Define clear semantics for `null` and empty lists.
- Diagnose parameter-name errors without confusing them with SQL or JDBC type errors.

## 2. How Does @Param Name Arguments?

Consider the signature:

```java
int changeStatus(
        @Param("orderId") long orderId,
        @Param("expectedStatus") String expectedStatus,
        @Param("newStatus") String newStatus);
```

When calling:

```java
mapper.changeStatus(101L, "NEW", "PAID");
```

MyBatis normalizes the arguments into a parameter object accessible by name. Conceptually:

```text
orderId        → 101L
expectedStatus → "NEW"
newStatus      → "PAID"
```

This is a conceptual model of binding, not a requirement for the application to construct a `Map` manually before every Mapper call. The Mapper proxy performs that normalization step.

```mermaid
flowchart LR
    A[Java method arguments] --> B[Names from Param annotation]
    B --> C[Call parameter object]
    C --> D[Dynamic SQL and parameter paths]
    D --> E[ParameterHandler and TypeHandler]
    E --> F[Values bound to JDBC]
```

In XML:

```xml
<update id="changeStatus">
  UPDATE purchase_order
  SET status = #{newStatus,jdbcType=VARCHAR}
  WHERE id = #{orderId,jdbcType=BIGINT}
    AND status = #{expectedStatus,jdbcType=VARCHAR}
</update>
```

Java variable names can differ from annotation names:

```java
int changeStatus(
        @Param("orderId") long id,
        @Param("expectedStatus") String before,
        @Param("newStatus") String after);
```

XML still uses `orderId`, `expectedStatus`, and `newStatus`. If you change an annotation value without updating the XML, the contract breaks even though the Java code still compiles.

### Use the Right Annotation

`@Param` must be imported from MyBatis:

```java
import org.apache.ibatis.annotations.Param;
```

Spring MVC annotations for reading query parameters or request bodies do not replace this functionality. The HTTP layer and SQL binding layer operate at different boundaries.

## 3. Why Not Rely Solely on Java Parameter Names?

MyBatis has a mechanism to use actual parameter names depending on configuration and compiler metadata. Whether Java names are retained in bytecode depends on how the code is built, such as the Java compiler's `-parameters` option.

Without an explicit contract, SQL might have to rely on generic names like `param1`, `param2`, or whatever reflection provides. Code running in an IDE does not guarantee reflection names will be identical when built in another environment.

With multiple business arguments, `@Param` helps by:

- Keeping XML names stable and readable.
- Avoiding guesswork over positional names when reading errors.
- Ensuring refactoring Java variable names does not accidentally break the SQL contract.
- Reducing dependence on compiler parameter-retention flags.

MyBatis may still expose generic aliases such as `param1` and `param2`, but do not use them instead of domain-meaningful names. Nor should you choose those names as annotation names without a special reason, as doing so creates confusing overlap.

### Avoid Partial Naming

```java
// Hard to maintain: only one argument has an explicit name.
List<OrderSummary> find(
        @Param("customerId") long customerId,
        String status,
        int limit);
```

MyBatis can still process this method, but the names of the remaining arguments depend on parameter-resolution settings. Give explicit names to all data arguments of a multi-argument method:

```java
List<OrderSummary> find(
        @Param("customerId") long customerId,
        @Param("status") String status,
        @Param("limit") int limit);
```

## 4. Naming Rules

### 4.1. Names Are the Contract Key with XML

With `@Param("customerId")`, use the exact spelling `customerId` in placeholders and expressions. Do not equate case-insensitive alias habits with parameter keys: keys like `customerId` and `CustomerId` are not interchangeable.

Prefer meaningful names such as `orderId`, `expectedStatus`, `newStatus`, `filter`, `ids`, and `limit`. Avoid `a`, `b`, or `x` when they obscure the role of the data.

Use simple Java-identifier-like names, and do not put dots inside the annotation name to simulate nested paths. A dot in `filter.status` should represent accessing the `status` property of the object stored under the `filter` key.

### 4.2. Each Argument Needs a Distinct Name

```java
// Poor design: two inputs share the same contract name.
int changeStatus(
        @Param("id") long orderId,
        @Param("status") String expectedStatus,
        @Param("status") String newStatus);
```

Two distinct values must not share the same key. Building the parameter map can cause one value to overwrite the other instead of always failing immediately at bootstrap.

Naming them `expectedStatus` and `newStatus` lets SQL express the old condition and new value unambiguously.

### 4.3. Avoid Internal Context Names

Do not pick names like `_parameter` or `_databaseId` for business data. Dynamic SQL reserves those context variables; using clear domain names avoids confusion or collisions.

For `<foreach>`, also distinguish the collection name from the item variable name—for example, `ids` and `id`, or `orders` and `order`.

## 5. JavaBeans with @Param and Nested Paths

Suppose an `OrderFilter` object contains `status` and `minTotal`:

```java
List<OrderSummary> findByCustomer(
        @Param("customerId") long customerId,
        @Param("filter") OrderFilter filter,
        @Param("limit") int limit);
```

XML must access them according to this structure:

```text
customerId
filter.status
filter.minTotal
limit
```

For example:

```xml
<if test="filter != null and filter.status != null">
  AND status = #{filter.status,jdbcType=VARCHAR}
</if>
```

If you write `#{status}` while the object is wrapped under `filter`, MyBatis has no reason to search across every argument for a matching property name.

### A Single JavaBean Without @Param

```java
List<OrderSummary> search(OrderFilter filter);
```

With a single ordinary JavaBean input, XML can read `#{status}` directly. The Java variable name `filter` does not automatically create a `filter` wrapper in the parameter object.

When changed to:

```java
List<OrderSummary> search(@Param("filter") OrderFilter filter);
```

XML must use the wrapped structure, such as `#{filter.status}`. Even with a single argument, adding `@Param` changes the paths that SQL sees.

### parameterType Does Not Declare Individual Argument Names

`parameterType` provides type metadata for the statement's parameter object, not a list of Java argument names. With multiple arguments wrapped by `@Param`, do not describe the entire input as if the root were simply an `OrderFilter`.

In many Mappers of this style, you can omit `parameterType` so MyBatis handles the actual input, or use an appropriate declaration when there is a clear reason. Do not write:

```xml
<!-- Invalid for describing multiple arguments. -->
<select id="find" parameterType="long,String,int">
  ...
</select>
```

Arguments already have types in the Java signature; `TypeHandler`s and parameter metadata handle conversion to JDBC. Java type aliases or `parameterType` do not generate `@Param` keys.

## 6. Null, Data Types, and SQL Conditions

### 6.1. @Param Does Not Replace Validation

The annotation assigns names; it does not ensure positive IDs, a limit within range, a valid status, or a non-null filter. Those rules must be checked in the appropriate application layer.

If `null` means ignoring a filter, express that with dynamic SQL:

```xml
<if test="filter != null and filter.minTotal != null">
  AND total_amount &gt;= #{filter.minTotal,jdbcType=DECIMAL}
</if>
```

If `null` is an invalid input, reject it before calling the Mapper instead of silently dropping the condition.

### 6.2. null Does Not Automatically Turn Equality into IS NULL

```xml
AND status = #{status,jdbcType=VARCHAR}
```

Passing `null` does not make MyBatis rewrite the SQL to `status IS NULL`. Under SQL semantics, comparing with `NULL` via `=` is not equivalent to `IS NULL`. If you need to match null rows, design an explicit SQL branch or parameter contract.

### 6.3. jdbcType and TypeHandler Have Separate Roles

For example:

```xml
#{newStatus,jdbcType=VARCHAR}
#{filter.minTotal,jdbcType=DECIMAL}
```

`jdbcType` describes the JDBC type during binding, which is especially useful when a value may be `null` and the driver requires an explicit type. `@Param` only provides a name; it does not select conversion strategies for custom domain types.

If an argument is an enum or custom type, provide an appropriate conversion via a `TypeHandler` or mapping design. Giving the annotation the same name as a column does not substitute for that.

### 6.4. Boolean false and Numeric Zero Are Still Values

With a `Boolean active` filter, `<if test="active">` is only true when the value is `true`. If `false` must also be used as a filter, check `active != null` and then bind the value.

Likewise, do not treat zero as absent if business rules permit zero. The parameter contract must distinguish real data from a signal to skip a condition.

## 7. Example: Customer, Filter, and Result Limit

The following example uses PostgreSQL. The code snippets form a Mapper contract and matching XML; to run them in a practice application, you need MyBatis, a JDBC driver, and a factory with an appropriate `DataSource`.

### 7.1. Schema and Data

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL
);

INSERT INTO purchase_order (id, customer_id, status, total_amount)
VALUES
    (101, 7, 'NEW', 120000.00),
    (102, 7, 'PAID', 350000.00),
    (103, 9, 'PAID', 500000.00);
```

### 7.2. Criteria Object

```java
package example.mybatis;

import java.math.BigDecimal;

public class OrderFilter {
    private String status;
    private BigDecimal minTotal;

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public BigDecimal getMinTotal() {
        return minTotal;
    }

    public void setMinTotal(BigDecimal minTotal) {
        this.minTotal = minTotal;
    }
}
```

In this example's contract, `filter=null` or a `null` filter property means that optional filter is not applied. The `customerId` condition is always required.

### 7.3. Result Object

```java
package example.mybatis;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private Long customerId;
    private String status;
    private BigDecimal totalAmount;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 7.4. Mapper Interface

```java
package example.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderSummary> findByCustomer(
            @Param("customerId") long customerId,
            @Param("filter") OrderFilter filter,
            @Param("limit") int limit);

    List<OrderSummary> findByIdsForCustomer(
            @Param("customerId") long customerId,
            @Param("ids") List<Long> ids);

    int changeStatus(
            @Param("orderId") long orderId,
            @Param("expectedStatus") String expectedStatus,
            @Param("newStatus") String newStatus);
}
```

The three methods illustrate three situations: scalars with a JavaBean, a scalar with a collection, and multiple scalars of the same Java type with different roles. The annotation names clarify each role instead of letting SQL depend on position.

### 7.5. Complete Mapper XML

Place the file at `mapper/OrderMapper.xml` on the classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.OrderMapper">
  <resultMap id="orderSummaryMap" type="example.mybatis.OrderSummary">
    <id property="id" column="id"/>
    <result property="customerId" column="customer_id"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <sql id="summaryColumns">
    id, customer_id, status, total_amount
  </sql>

  <select id="findByCustomer" resultMap="orderSummaryMap">
    SELECT <include refid="summaryColumns"/>
    FROM purchase_order
    WHERE customer_id = #{customerId,jdbcType=BIGINT}
    <if test="filter != null and filter.status != null">
      AND status = #{filter.status,jdbcType=VARCHAR}
    </if>
    <if test="filter != null and filter.minTotal != null">
      AND total_amount &gt;= #{filter.minTotal,jdbcType=DECIMAL}
    </if>
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
  </select>

  <select id="findByIdsForCustomer" resultMap="orderSummaryMap">
    SELECT <include refid="summaryColumns"/>
    FROM purchase_order
    WHERE customer_id = #{customerId,jdbcType=BIGINT}
    <choose>
      <when test="ids != null and ids.size() > 0">
        AND id IN
        <foreach collection="ids" item="id"
                 open="(" separator="," close=")">
          #{id,jdbcType=BIGINT}
        </foreach>
      </when>
      <otherwise>
        AND 1 = 0
      </otherwise>
    </choose>
    ORDER BY id
  </select>

  <update id="changeStatus">
    UPDATE purchase_order
    SET status = #{newStatus,jdbcType=VARCHAR}
    WHERE id = #{orderId,jdbcType=BIGINT}
      AND status = #{expectedStatus,jdbcType=VARCHAR}
  </update>
</mapper>
```

In a MyBatis core configuration that already has an environment/`DataSource`, register the resource with:

```xml
<mappers>
  <mapper resource="mapper/OrderMapper.xml"/>
</mappers>
```

The example uses the fully qualified class name for the result map so no extra type-alias configuration is needed. `@Param` is unrelated to whether result class names use aliases.

### 7.6. Calling the Mapper

```java
OrderFilter filter = new OrderFilter();
filter.setStatus("PAID");
filter.setMinTotal(new java.math.BigDecimal("200000.00"));

try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    java.util.List<OrderSummary> orders = mapper.findByCustomer(7L, filter, 20);

    for (OrderSummary order : orders) {
        System.out.println(order.getId() + ": " + order.getTotalAmount());
    }
}
```

`factory` is a `SqlSessionFactory` initialized by the application. With the sample data and no other changes, this query returns order `102`, and does not return order `103` because it belongs to a different customer.

Logically, the SQL and value order are:

```sql
SELECT id, customer_id, status, total_amount
FROM purchase_order
WHERE customer_id = ?
  AND status = ?
  AND total_amount >= ?
ORDER BY id
LIMIT ?
```

```text
1 → 7L
2 → "PAID"
3 → BigDecimal("200000.00")
4 → 20
```

JDBC order is determined by the SQL after dynamic processing, not a rule that Java argument position always equals placeholder position. Moreover, the `filter` argument supplies multiple properties, so one argument cannot always map to a single JDBC position.

If `filter=null` is passed, the two optional conditions are omitted while the customer condition remains. The calling layer must validate that `customerId` is valid and check the result limit—for instance, `limit` between 1 and 100 per the example contract.

## 8. Collections with @Param and foreach

In `findByIdsForCustomer`, `@Param("ids")` names the collection for XML:

```xml
<foreach collection="ids" item="id"
         open="(" separator="," close=")">
  #{id,jdbcType=BIGINT}
</foreach>
```

- `ids`: name of the input containing the list.
- `id`: name of a single element on each iteration.
- `#{id}`: value bound for that element.

Example call:

```java
List<OrderSummary> orders = mapper.findByIdsForCustomer(
        7L, java.util.Arrays.asList(101L, 103L));
```

With the sample data, only order `101` is returned because `103` does not belong to customer `7`. Scope conditions stay in the SQL; an ID list does not remove other required conditions.

### Do Not Assume the Name list When You Already Named It ids

A single unannotated collection may be wrapped by MyBatis under conventional names such as `collection` or `list`, depending on the input type and execution path. Once you annotate with `@Param("ids")`, use that explicit name in `collection`.

Do not assume an annotated collection is still guaranteed to be accessible by the name `list`. The annotation declares the contract that XML should use.

### Define Empty Lists Explicitly

In this example, a `null` or empty list produces `AND 1 = 0`, returning zero rows. That avoids both invalid `IN ()` SQL and accidentally dropping the ID condition to return all orders for the customer.

If business logic prefers rejecting `null`/empty inputs, validate before calling the Mapper. What matters is choosing an intentional meaning rather than letting behavior fall out accidentally from an `<if>` branch.

You must also decide whether to allow `null` elements, duplicate IDs, and very large lists. `@Param` checks none of those and does not bypass database parameter-count limits. Large lists may need chunking or another suitable query strategy.

### Additional Parameters in Dynamic SQL

When processing `<foreach>`, MyBatis may create additional parameters and internal names for elements. When inspecting parameter mappings on `BoundSql`, do not depend on a particular internal naming format.

`ParameterHandler` knows how to coordinate additional parameters with the root parameter object. Do not conclude there is a bug simply because an internal name is not a getter on `OrderFilter` or a key you added yourself.

## 9. Special Parameters and Annotation Limits

### 9.1. RowBounds and ResultHandler

`RowBounds` and `ResultHandler` are special MyBatis parameter types that are not treated like ordinary data arguments in the SQL naming mechanism.

Do not use them to pass values that SQL needs to read via `#{...}`. If the SQL writes `LIMIT #{limit}`, declare `limit` as an ordinary data argument or a criteria property.

Nor does `RowBounds` mean MyBatis core always rewrites SQL with physical `LIMIT/OFFSET`. Distinguish the API's result-limiting mechanism from physical pagination via SQL or plugins.

### 9.2. @Param Does Not Change Namespace or Statement ID

A method `OrderMapper.findByCustomer` still needs a statement with a matching ID in the configuration. Parameter annotations do not register SQL, fix XML namespaces, or disambiguate overloaded methods that share the same statement name.

If the error is a missing statement, changing `@Param` names will not solve Mapper loading.

### 9.3. @Param Does Not Turn Data into Column Names

```xml
ORDER BY #{sortColumn}
```

This placeholder binds a value; it does not turn a string into a column identifier. Using `${sortColumn}` with an uncontrolled string introduces SQL injection risk.

If dynamic sorting is needed, design an application-controlled set of choices and pick the corresponding SQL branch. Annotation names do not validate SQL identifiers.

## 10. Updates, Generated Keys, and Transactions

### 10.1. Multiple Strings Need Distinct Names

`changeStatus` uses two `String` values with different roles: expected status and new status. With the call:

```java
int changed = mapper.changeStatus(101L, "NEW", "PAID");
```

in normal update execution mode, `1` indicates that one row matching both the ID and expected status was affected. `0` only indicates no row matched both conditions; it is not enough to conclude whether the order does not exist or its status has already changed.

Valid status transitions must be enforced by business rules. The annotation only clarifies which parameter goes into which SQL position.

### 10.2. Named DTOs and keyProperty

Suppose an insert takes a wrapped object:

```java
int insert(@Param("order") NewOrder order);
```

This is an illustrative signature; `NewOrder` is an application DTO with a property to receive the ID. If generated keys are configured, the path may need:

```xml
<insert id="insert" useGeneratedKeys="true" keyProperty="order.id">
  INSERT INTO purchase_order (customer_id, status, total_amount)
  VALUES (#{order.customerId}, #{order.status}, #{order.totalAmount})
</insert>
```

This illustrative insert assumes the database has an ID-generation mechanism, unlike the example table at the start of the lesson which only declared a primary key. To run it, you must prepare a schema with key generation.

Both placeholders and `keyProperty` must account for the `order` wrapper. Do not copy `keyProperty="id"` from an unwrapped contract into every multi-argument Mapper expecting MyBatis to always infer the target property.

The `int` return value is still the update count, not the new ID. The key is populated onto the object according to the configured mechanism.

### 10.3. Annotations Do Not Open or Commit Transactions

`@Param` does not change session lifecycle, auto-commit, or rollback rules. In plain Java, units of work need explicit commit/rollback when modifying data. In Spring Boot, let the integration and Spring transaction management handle it per configuration.

The `BATCH` executor is likewise unaffected by annotations. Row counts or generated keys may not be immediately available after each batched call; contracts that inspect results must account for flush/commit timing.

## 11. Direct Statement-ID Calls and Inspecting BoundSql

### 11.1. Direct Session Calls Require the Expected Input Shape

The Mapper proxy inspects annotations to package arguments. When calling a session by statement ID, the application must construct the parameter object expected by the XML:

```java
java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("customerId", 7L);
parameters.put("filter", filter);
parameters.put("limit", 20);

List<OrderSummary> orders = session.selectList(
        "example.mybatis.OrderMapper.findByCustomer", parameters);
```

Using `HashMap` lets you keep the `filter` key with a `null` value per the example contract. Some immutable map factories reject `null` values; that is a Java collection rule, not a new MyBatis feature.

You do not need to add generic names that the SQL does not use. You do need to ensure paths such as `customerId`, `filter.status`, `filter.minTotal`, and `limit` resolve cleanly.

### 11.2. Inspecting SQL Without Calling JDBC

With a configured factory, you can inspect metadata:

```java
org.apache.ibatis.mapping.MappedStatement statement =
        factory.getConfiguration().getMappedStatement(
                "example.mybatis.OrderMapper.findByCustomer");

org.apache.ibatis.mapping.BoundSql boundSql =
        statement.getBoundSql(parameters);

System.out.println(boundSql.getSql());
for (org.apache.ibatis.mapping.ParameterMapping mapping
        : boundSql.getParameterMappings()) {
    System.out.println(mapping.getProperty() + ": " + mapping.getJdbcType());
}
```

This snippet is useful for checking dynamic conditions and parameter paths. It does not prove the database accepts the SQL or that every `TypeHandler` handles real data properly.

When `<foreach>` is present, part of the information lives in `BoundSql`'s additional parameters. Do not write a diagnostic tool that only checks the root map and flags every internal name as missing.

Do not log all parameter values by default. Statement name, SQL with placeholders, and mapping names are usually enough to narrow down issues before inspecting concrete data.

## 12. Common Binding Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Reports parameter `status` not found | JavaBean was wrapped under `filter` | Use `filter.status` matching the actual structure |
| Reports no getter for `filter` | Unwrapped single JavaBean, but XML assumes a wrapper | Align the signature and XML paths |
| A variable has an unexpected value | Two arguments share the same `@Param` name | Give distinct names based on role |
| Works in IDE, fails on names in another build | Relies on reflection names or compiler flags | Use explicit names for data arguments |
| `<foreach>` cannot find `list` | Argument was named `ids` | Use `collection="ids"` |
| Empty list breaks SQL | Produces `IN ()` or unintentionally drops condition | Define the empty branch and write matching SQL |
| Null comparison returns unexpected results | Uses `= #{value}` with `null` | Design `IS NULL` or omit the condition per contract |
| JDBC data type error | Name is right, but handler/JDBC type is incompatible | Check value, `jdbcType`, and `TypeHandler` |
| Missing statement | XML/namespace/ID mismatch | Check Mapper registration, not just annotations |
| Mapper works, string-based call fails on parameters | Direct parameter object has a different shape | Supply a map/DTO matching the actual XML |

Binding error messages usually list the available parameter names. Compare those names with the annotations and XML before changing global settings.

Do not switch from `#{...}` to `${...}` to bypass a parameter-not-found error. String substitution does not fix the naming contract and alters how SQL inputs are handled.

Do not catch exceptions and return an empty list to hide binding errors. An empty list is a valid business result, whereas an unresolved parameter is a contract bug that must be fixed.

## 13. Conventions for Maintaining Growing Mappers

When a method has a few independent values, naming them with `@Param` is clear. As the list of filters grows longer, group them into a meaningful criteria object, and name that criteria object if it sits alongside other arguments.

For example, `customerId`, `filter`, and `limit` are much easier to follow than a method with a dozen scalars. However, do not dump everything into a `Map` just to reduce annotation count at the expense of type information.

When refactoring, treat annotation values as part of the interface with XML. Renaming a Java variable is safe if you keep the annotation, but changing the annotation, DTO structure, or getters requires updating related placeholders, dynamic expressions, and `keyProperty` attributes.

If the same parameter set is used across several methods, consider a shared DTO with a stable contract. Avoid reusing an oversized write DTO for a query that only needs a few conditions, because `null` values and unused properties easily cause confusion.

Java type aliases, result maps, `TypeHandler`s, and `@Param` solve different parts of the mapping problem. Keeping each contract distinct makes configuration, testing, and SQL tuning easier to isolate.

## 14. Practice Exercises

1. Apply the example Mapper in a test application and call `findByCustomer(7L, filter, 20)` with status `PAID` and minimum total `200000.00`. Explain which value each placeholder receives.
2. Pass `filter = null`, a filter with only `status`, and a filter with only `minTotal`. Confirm that the customer condition is always present.
3. Change only the `customerId` annotation value to a different name without updating XML to observe the binding error, then align both.
4. Test `findByIdsForCustomer` with `[101, 103]`, an empty list, and `null`. Explain why orders from other customers never appear and why the empty branch does not read the whole table.
5. Convert a single unannotated JavaBean to `@Param("filter")`, update the XML paths, and identify where the parameter object changed.
6. Perform a direct call by statement ID with an equivalent map. Build `BoundSql` to inspect the SQL and parameter mappings before running against the database.
7. Explain why `@Param` does not handle validation, custom enum conversion, transactions, or batch results.

Your work is solid when you can read a Mapper signature and pinpoint the exact root names, property paths, and collections that SQL is allowed to access. That is the foundation for writing consistent parameters as you move on to dynamic SQL, `TypeHandler`s, and complex data operations.