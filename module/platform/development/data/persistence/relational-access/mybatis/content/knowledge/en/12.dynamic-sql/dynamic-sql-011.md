# Conditions for Nullable Nested Properties

In MYBATIS, the application deliberately writes SQL and declares how parameters and results map to Java. A query's input is often a multi-layered structure: an order filter containing a buyer, the buyer containing an address filter, or a time-range object containing two bounds. Any layer may be omitted and hold `null`.

This lesson belongs to the **Dynamic SQL** chapter, focusing on writing conditions for property paths like `filter.buyer.address.city`. The goal is to generate accurate SQL for each input state, preserve optional filter semantics, and avoid letting missing mandatory data turn into an unexpectedly broad query.

The content connects Mappers, named parameters, result mapping, and testing in Java or Spring Boot applications. The nested structures here belong to **query input**; they do not automatically create `association` or `collection` mappings on the output.

## 1. Objectives

After this lesson, you will be able to:

- Check intermediate objects before reading deeper properties.
- Use short-circuiting of OGNL expressions inside `test`.
- Keep paths consistent across `test`, `#{...}`, and `@Param`.
- Distinguish an absent object, an empty object, and an SQL `NULL` value.
- Separate optional filters from mandatory conditions.
- Choose input models and test cases covering all nullable layers.

## 2. Nested Paths Have Multiple Points That May Be Absent

Consider the structure:

```text
filter
    buyer
        id
        address
            city
    createdRange
        fromInclusive
        toExclusive
```

To read `filter.buyer.address.city`, different states can occur:

| State | What Can Be Deliberately Read? |
| --- | --- |
| `filter == null` | No filter provided |
| `filter.buyer == null` | Filter present, but no buyer group |
| `filter.buyer.address == null` | Buyer group present, but no address group |
| `city == null` | Intermediate objects present, but no city filter |
| `city` is a non-empty string | City condition can be added per contract |

A test that only inspects the leaf property:

```xml
<if test="filter.buyer.address.city != null">
```

does not account for all points along the path that could be null. Do not rely on an assumption that every property-access mechanism automatically propagates null in the same way.

Clear approach:

```xml
<if test="filter != null
          and filter.buyer != null
          and filter.buyer.address != null
          and filter.buyer.address.city != null">
    AND a.city = #{filter.buyer.address.city}
</if>
```

Read from outer to inner: `filter` exists, `buyer` exists, `address` exists, and only then check `city`.

## 3. Short-Circuiting in test Differs from SQL Row-Filtering Order

`test` expressions use OGNL to evaluate Java parameters. With `and`, when the left operand is false, the right operand does not need to be evaluated to conclude the whole expression is false.

Example:

```text
filter != null and filter.buyer != null
```

If `filter` is null, evaluation stops at the first check. Therefore, guard order matters:

```xml
<!-- Guard precedes the access that depends on it -->
<if test="filter != null and filter.buyer != null">
    ...
</if>
```

Do not invert this to read `filter.buyer` first and check `filter != null` afterward.

Nor should you replace `and` with `or` in a null-guard chain. The expression `filter != null or filter.buyer != null` does not express that both the outer object and child object must be present.

This happens during SQL generation from parameters, before JDBC executes the statement. It differs from assuming evaluation order of `AND` expressions in a database. Do not infer that textual order of SQL conditions is a short-circuit mechanism usable identically to guard arbitrary calculations inside a query.

## 4. Input Model for the Order Search Example

Example contract:

```text
tenantId is mandatory.
null filter means no optional filters added.
Any null sub-group means do not filter by that group.
Any null leaf property means do not apply that condition.
Empty/whitespace strings are normalized or handled before the Mapper.
Time range uses inclusive start and exclusive end.
```

### 4.1. Address Filter

```java
package com.example.order;

public class AddressFilter {
    private String city;

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }
}
```

### 4.2. Buyer Filter

```java
package com.example.order;

public class BuyerFilter {
    private Long id;
    private AddressFilter address;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public AddressFilter getAddress() {
        return address;
    }

    public void setAddress(AddressFilter address) {
        this.address = address;
    }
}
```

### 4.3. Time Range

```java
package com.example.order;

import java.time.LocalDateTime;

public class CreatedRange {
    private LocalDateTime fromInclusive;
    private LocalDateTime toExclusive;

    public LocalDateTime getFromInclusive() {
        return fromInclusive;
    }

    public void setFromInclusive(LocalDateTime fromInclusive) {
        this.fromInclusive = fromInclusive;
    }

    public LocalDateTime getToExclusive() {
        return toExclusive;
    }

    public void setToExclusive(LocalDateTime toExclusive) {
        this.toExclusive = toExclusive;
    }
}
```

### 4.4. Outermost Filter

```java
package com.example.order;

public class OrderSearchFilter {
    private BuyerFilter buyer;
    private CreatedRange createdRange;

    public BuyerFilter getBuyer() {
        return buyer;
    }

    public void setBuyer(BuyerFilter buyer) {
        this.buyer = buyer;
    }

    public CreatedRange getCreatedRange() {
        return createdRange;
    }

    public void setCreatedRange(CreatedRange createdRange) {
        this.createdRange = createdRange;
    }
}
```

The classes do not pre-instantiate all child objects. That keeps the "group not supplied" state clear. A different initialization policy can be chosen, provided tests and validation remain consistent with that model.

## 5. Schema and Mapper for the Complete Example

### 5.1. Illustrative Schema

```sql
CREATE TABLE postal_address (
    id BIGINT PRIMARY KEY,
    city VARCHAR(120)
);

CREATE TABLE buyer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    address_id BIGINT,
    FOREIGN KEY (address_id) REFERENCES postal_address(id)
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_number VARCHAR(40) NOT NULL,
    buyer_id BIGINT,
    created_at TIMESTAMP NOT NULL,
    FOREIGN KEY (buyer_id) REFERENCES buyer(id)
);
```

This is a trimmed schema to focus on filter paths. If buyers/addresses are also tenant-partitioned, bring that scope into the schema, relationships, and join conditions per application design rather than relying solely on input IDs.

### 5.2. Flat Result DTO

```java
package com.example.order;

import java.time.LocalDateTime;

public class OrderSummary {
    private Long id;
    private String orderNumber;
    private LocalDateTime createdAt;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getOrderNumber() { return orderNumber; }
    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
```

Filters are nested, yet the result can still be a flat DTO. MyBatis does not force the two structures to share the same shape.

### 5.3. Mapper Interface

```java
package com.example.order;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderSummary> search(
        @Param("tenantId") Long tenantId,
        @Param("filter") OrderSearchFilter filter
    );
}
```

### 5.4. Mapper XML Guarding Every Used Path

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderSummaryMap"
               type="com.example.order.OrderSummary"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />
        <result property="createdAt" column="order_created_at" />
    </resultMap>

    <select id="search" resultMap="orderSummaryMap">
        SELECT
            o.id AS order_id,
            o.order_number AS order_number,
            o.created_at AS order_created_at
        FROM purchase_order o
        LEFT JOIN buyer b
            ON b.id = o.buyer_id
        LEFT JOIN postal_address a
            ON a.id = b.address_id
        <where>
            o.tenant_id = #{tenantId}

            <if test="filter != null
                      and filter.buyer != null
                      and filter.buyer.id != null">
                AND b.id = #{filter.buyer.id}
            </if>

            <if test="filter != null
                      and filter.buyer != null
                      and filter.buyer.address != null
                      and filter.buyer.address.city != null">
                AND a.city = #{filter.buyer.address.city}
            </if>

            <if test="filter != null
                      and filter.createdRange != null
                      and filter.createdRange.fromInclusive != null">
                AND o.created_at &gt;= #{filter.createdRange.fromInclusive}
            </if>

            <if test="filter != null
                      and filter.createdRange != null
                      and filter.createdRange.toExclusive != null">
                AND o.created_at &lt; #{filter.createdRange.toExclusive}
            </if>
        </where>
        ORDER BY o.created_at DESC, o.id DESC
    </select>

</mapper>
```

Less-than and greater-than operators are escaped per XML syntax. At execution time, the database receives the corresponding SQL comparison operators.

Time types must match the driver, TypeHandler, and application conventions. The example uses `TIMESTAMP` and `LocalDateTime`, not implicitly representing an instant with a time zone.

## 6. Which test Protects Which Placeholder?

Each branch should be read as a local contract:

```xml
<if test="filter != null
          and filter.buyer != null
          and filter.buyer.id != null">
    AND b.id = #{filter.buyer.id}
</if>
```

The test verifies all objects needed for the SQL fragment to use that value. When the branch is skipped, the inner placeholder is absent from the final dynamic SQL.

Do not use a guard for one path to protect another deeper path:

```xml
<if test="filter != null and filter.buyer != null">
    AND a.city = #{filter.buyer.address.city}
</if>
```

Here `address` has not been verified and it is unclear whether `city` was supplied. The existence of a buyer filter does not imply an address filter exists.

Nor should you write one very broad outer guard and then use arbitrary child fields without checking each dependent level.

## 7. Nesting if Can Reduce Path Repetition

The buyer section in the example can be rewritten:

```xml
<if test="filter != null">
    <if test="filter.buyer != null">
        <if test="filter.buyer.id != null">
            AND b.id = #{filter.buyer.id}
        </if>

        <if test="filter.buyer.address != null">
            <if test="filter.buyer.address.city != null">
                AND a.city = #{filter.buyer.address.city}
            </if>
        </if>
    </if>
</if>
```

This is an alternative to the corresponding branches; do not duplicate both styles in the same statement.

| Organization Style | Advantage | What to Watch |
| --- | --- | --- |
| Single test with guard chain | Each branch is self-contained with full conditions | Long paths can repeat |
| Nested `if` blocks | Shares guards for a group | Increases nesting depth and makes moving branches error-prone |

When moving an `<if>` out of an outer group, it can lose prior guards. Re-evaluate the entire path rather than merely copying the small inner test.

For overly deep structures, a flat filter or a data-preparation step may be easier to maintain. There is no need to keep raw JSON shape all the way into the Mapper if it makes SQL hard to read.

## 8. Testing States to Observe SQL Changes

### 8.1. No Filter

```java
mapper.search(7L, null);
```

SQL has only the tenant condition and ordering. No buyer/city/range branches are added.

### 8.2. Filter Present, No Buyer

```java
OrderSearchFilter filter = new OrderSearchFilter();
mapper.search(7L, filter);
```

Under the example contract, the filter structure matches the no-filter case. Still, the two states can be distinguished at the API layer if business logic requires it.

### 8.3. Buyer Present, No Address

```java
BuyerFilter buyer = new BuyerFilter();
buyer.setId(20L);

OrderSearchFilter filter = new OrderSearchFilter();
filter.setBuyer(buyer);

mapper.search(7L, filter);
```

SQL adds `AND b.id = ?` and omits the city condition.

### 8.4. City Present, No Buyer ID

```java
AddressFilter address = new AddressFilter();
address.setCity("Da Nang");

BuyerFilter buyer = new BuyerFilter();
buyer.setAddress(address);

OrderSearchFilter filter = new OrderSearchFilter();
filter.setBuyer(buyer);

mapper.search(7L, filter);
```

SQL adds `AND a.city = ?`. Buyer ID does not need to be populated in order to filter by buyer city, because in this contract the two criteria can be supplied independently.

If business logic requires `city` to be valid only when `buyer.id` is present, that is a validation rule or different query option that must be declared explicitly. Do not introduce an unintended dependent guard merely because fields sit in the same object.

## 9. Null in Filter Differs from NULL in Data

There are three easily confused states:

| State | Meaning in Example |
| --- | --- |
| `filter.buyer == null` | No optional buyer condition |
| `filter.buyer.address.city == null`, while outer layers exist | Do not add city condition |
| Column `a.city` in an SQL row is NULL | Database row or relation lacks a city value |

Omitting a condition does not mean fetching only `IS NULL` rows. If the goal is "orders without a buyer", express it directly:

```sql
o.buyer_id IS NULL
```

If the goal is "buyer has an address, but city is unfilled", the condition must distinguish existence of the buyer/address from the city value:

```sql
b.id IS NOT NULL
AND a.id IS NOT NULL
AND a.city IS NULL
```

These requirements need explicit input options rather than inferring from any null path.

Similarly, adding `AND a.city = #{...}` with a null value does not substitute for `IS NULL`; equality comparison against SQL NULL does not share the same semantics.

## 10. Optional JOIN Does Not Preserve Parent Rows When Filtered

The example query uses `LEFT JOIN` so that when no buyer/city filter is applied, orders lacking those relations are still returned.

When the user requests `city = 'Da Nang'`, the condition in `WHERE` filters out rows where `a.city` is null. That is the right behavior for the contract "select only orders with a matching city".

Do not move every condition into `ON` just to keep order counts unchanged. Placing the city condition in `ON` without a corresponding parent filter can still return non-matching orders with null address columns, altering search semantics.

Java null guards decide whether a condition appears. `JOIN`, `ON`, and `WHERE` decide how that condition affects SQL rows. Inspect both layers.

## 11. Normalization and Validation at the Application Boundary

### 11.1. Empty Strings Do Not Become null Automatically

A test using only `city != null` still adds the condition if `city` is `""` or `"   "`.

You can normalize before the Mapper:

```java
if (filter != null
        && filter.getBuyer() != null
        && filter.getBuyer().getAddress() != null) {
    AddressFilter address = filter.getBuyer().getAddress();
    String city = address.getCity();

    if (city != null) {
        String normalized = city.trim();
        address.setCity(normalized.isEmpty() ? null : normalized);
    }
}
```

Or the application may reject blank strings instead of dropping the filter. Pick one policy and keep the meaning consistent across API, validation, and XML.

Do not add string-method calls inside `test` before verifying both the enclosing object and the string itself are non-null.

### 11.2. Time Ranges Need Validity Rules

Guards only check whether bounds were supplied, not whether the range makes sense:

```java
if (filter != null && filter.getCreatedRange() != null) {
    CreatedRange range = filter.getCreatedRange();

    if (range.getFromInclusive() != null
            && range.getToExclusive() != null
            && !range.getFromInclusive().isBefore(range.getToExclusive())) {
        throw new IllegalArgumentException("Invalid time range");
    }
}
```

The example contract rejects ranges where start is equal to or after end. If an API wants to allow empty ranges, make that an explicit decision.

The inclusive-start / exclusive-end convention expresses contiguous intervals cleanly, though it does not convert time zones or interpret calendar dates for the application.

### 11.3. Mandatory Conditions Must Not Become Optional

Before the Mapper call:

```java
if (tenantId == null) {
    throw new IllegalArgumentException("Missing tenantId");
}
```

Do not place tenant inside `<if test="tenantId != null">` if missing tenant is a request error. Dropping a mandatory condition to avoid null can widen query scope; null guards are not a reason to tolerate missing mandatory input.

## 12. Leaf Value Types Must Be Checked Properly

### 12.1. Nullable Boolean

Suppose another model has `filter.owner.enabled` of type `Boolean`:

```xml
<if test="filter != null
          and filter.owner != null
          and filter.owner.enabled != null">
    AND owner.enabled = #{filter.owner.enabled}
</if>
```

The example assumes the parameter and schema contain those components. The value `false` must still be bound; do not use the flag's own truthiness as the test when `null` means do not filter.

### 12.2. Numeric Value 0

For nullable numeric properties, use presence checks such as `!= null` alongside domain validation. Do not check `!= ''` as with strings, or treat a number as a boolean flag when `0` has valid meaning.

### 12.3. Collection Inside a Nullable Object

An extended example:

```xml
<if test="filter != null
          and filter.buyer != null
          and filter.buyer.ids != null
          and filter.buyer.ids.size() > 0">
    AND b.id IN
    <foreach collection="filter.buyer.ids"
             item="buyerId"
             open="("
             separator=","
             close=")">
        #{buyerId}
    </foreach>
</if>
```

An `ids` property would need to be added to use this example. This structure means null/empty omits the filter; if this is a list of selected buyers where empty must return empty, use a different policy such as blocking early or an always-false branch.

Checking enough null levels does not automatically choose the right semantics for an empty list.

## 13. Parameter Names and Input Object Stability

### 13.1. Paths Must Match @Param

With:

```java
search(@Param("filter") OrderSearchFilter filter, ...)
```

`filter.buyer.id` starts from the declared name. If the annotation changes to `criteria`, update both `test` and `#{criteria.buyer.id}` accordingly.

If the method directly takes a single JavaBean without `@Param`, paths typically start from the JavaBean's properties, such as `buyer.id`. Do not inject a Java variable name into XML without confirming how MyBatis receives the parameter object.

### 13.2. Do Not Treat All Expression Languages as Identical

`test` uses OGNL per MyBatis's mechanism, not Java, JavaScript, or Spring EL. Do not assume optional-chaining syntax from another language works in the Mapper and expect it to be supported.

A `!= null and ...` guard chain is readable and makes every dependency point explicit.

### 13.3. Getters Should Be Stable Read Operations

MyBatis may access properties while generating SQL and binding parameters. Getters should not mutate filter structure while returning values, call external services, or cause unpredictable changes.

Do not let another thread mutate `filter.buyer` or child objects while the same request is building or executing the statement. A guard that passes at evaluation time is not a synchronization mechanism for a concurrently mutated parameter graph.

Preparing a valid, immutable-in-use filter before calling the Mapper makes the relationship between `test` and bound values easier to verify.

## 14. Reducing Depth When Models Become Hard to Read

You can choose a flat input type for the Mapper:

```text
OrderSearchCriteria
    buyerId
    buyerCity
    createdFromInclusive
    createdToExclusive
```

The service layer maps nested requests to this type after validation. XML then has fewer paths and fewer nullable points.

Another option is adding a small check method on the filter:

```java
public boolean hasBuyerCity() {
    return buyer != null
        && buyer.getAddress() != null
        && buyer.getAddress().getCity() != null;
}
```

If this method resides on `OrderSearchFilter`, a test can be:

```xml
<if test="filter != null and filter.hasBuyerCity()">
    AND a.city = #{filter.buyer.address.city}
</if>
```

This is an alternative to a long guard chain, not something MyBatis generates automatically. The method must be pure read-only, clearly named, and aligned with the SQL policy. If it also checks blank strings or hidden permissions, readers need to know rather than seeing an overly generic name.

You do not need to create new classes or helper methods for every short path. Pick what keeps contracts understandable and avoids duplicating rules.

## 15. Testing Nullable Layers

The tests below are practical guidance assuming a testing framework, Mapper, and data are prepared.

A representative dataset might be:

| Order | Tenant | Buyer | Address/city | created_at |
| --- | --- | --- | --- | --- |
| 100 | 7 | 20 | Da Nang | 2026-01-01 09:00 |
| 101 | 7 | 21 | Ha Noi | 2026-01-02 09:00 |
| 102 | 7 | NULL | None | 2026-01-03 09:00 |
| 200 | 8 | 20 | Da Nang | 2026-01-01 09:00 |

Also prepare a buyer without an address or an address with a null city if the contract uses those states.

### 15.1. null Filter Still Preserves Tenant

```java
List<OrderSummary> orders = mapper.search(7L, null);
assertEquals(3, orders.size());
```

No tenant 8 orders appear. The count of three here depends on the loaded fixture shown in the table.

### 15.2. City Populated at Deep Layer

```java
AddressFilter address = new AddressFilter();
address.setCity("Da Nang");

BuyerFilter buyer = new BuyerFilter();
buyer.setAddress(address);

OrderSearchFilter filter = new OrderSearchFilter();
filter.setBuyer(buyer);

List<OrderSummary> orders = mapper.search(7L, filter);
assertEquals(1, orders.size());
assertEquals(Long.valueOf(100L), orders.get(0).getId());
```

This case also confirms missing `buyer.id` does not drop the city condition.

### 15.3. Matrix to Cover

| Input | Expectation per Sample Contract |
| --- | --- |
| null filter | No optional conditions |
| filter present, buyer null | No buyer/city conditions |
| buyer present, id null, address null | No buyer/city conditions |
| buyer id present, address null | Only id condition added |
| address present, city null | No city condition added |
| city present, id null | Filters by city |
| both buyer id and city present | Both conditions participate |
| range null | No time conditions added |
| range present, both bounds null | No time conditions added |
| Only one bound present | Only matching bound added |
| Both valid bounds present | Filters by both bounds |
| End bound equals row's created_at | Row excluded due to exclusive end bound |
| Whitespace string or inverted range | Normalized/rejected per policy |

Verify filtered data accurately, not just "no exception thrown". An overly strict guard can avoid every null-access error by silently dropping a condition that should have been included.

If results have nested structures, testing result mapping is an additional scope. It does not replace testing these input structures and dynamic SQL.

## 16. Common Mistakes

| Symptom | Cause to Inspect |
| --- | --- |
| Fails only when a sub-group is absent | Intermediate object unguarded |
| Guard exists yet still reads unready path | Guard placed after access or protecting wrong branch |
| XML adds condition without a value | Only checked outer object, missed leaf property |
| City present yet not filtering | Guard accidentally requires `buyer.id` even though contract does not |
| Empty filter makes query too broad | Mandatory information treated as optional |
| Wanted to match null data yet got all rows | Treated input null as `IS NULL` request while XML dropped condition |
| Wrong property name | Path mismatches `@Param` or JavaBean getter |
| NULL column in `LEFT JOIN` drops rows | `WHERE` condition filters out those rows per SQL logic |
| Many hard-to-read `if`s | Input model too deep or dependent groups unclear |
| Same input produces erratic parameters | Getter has side effects or object mutated concurrently |

Do not solve path errors by switching `#{...}` to `${...}`. That removes value binding without fixing the property-access contract.

## 17. Practice Exercises

### Exercise 1: Level-by-Level Guard

Given the path `filter.owner.department.code`, list every intermediate object that can be null and write an `<if>` with an outer-to-inner guard chain.

### Exercise 2: Comparing Two Organizations

Rewrite the same condition group using one long test and nested `if`s. Pick the clearer style when there are three leaf fields inside `department` and explain which guards are lost if a branch is moved outside the group.

### Exercise 3: Input null vs. SQL NULL

An address filter has a null `city`. Design separate options for "do not filter city" and "only find addresses with NULL city". Specify the SQL conditions and how to distinguish a missing address from an address whose `city` field is null.

### Exercise 4: Optional Time Range

Given `filter.timeRange.startInclusive` and `endExclusive`, write guards, placeholders, validation, and data sitting exactly on the start/end bounds to verify the contract.

### Exercise 5: Choosing an Input Model

A request has five object levels before reaching a department code. Propose how to convert it to flat query criteria or a small helper method, and explain how to keep null semantics and mandatory scope consistent.

## 18. Summary

For nullable nested properties, check every object traversed from outer to inner. Use short-circuit guards in `test`, keep placeholder paths aligned with parameters, and define clearly when a filter counts as provided.

Input null does not mean SQL `IS NULL` automatically. Keep validation, mandatory conditions, and `JOIN`/`WHERE` logic explicit, and test each state with data capable of exposing both access errors and accidentally dropped conditions.
