# Determining When Child Objects Should Be Created with notNullColumn

A `LEFT JOIN` still returns the parent record when the child side has no matching data. In the JDBC result, child-side columns are then typically NULL. However, aliases, default expressions, and mapping settings can cause the application to receive a child object that looks like it exists even though no corresponding child record exists.

In the **resultMap** chapter of MYBATIS, `notNullColumn` explicitly declares which columns must have at least one non-NULL value for a child mapping to be considered for instantiation from the result row. This mechanism helps Java applications write SQL explicitly while accurately representing the existence of optional relationships.

This lesson focuses on nested result mapping from a join query: an order with or without a shipping address. SQL examples use PostgreSQL and standard JavaBeans.

## 1. The problem lies in relationship existence

Suppose the application needs the structure:

```text
OrderView {
    id,
    code,
    shippingAddress: ShippingAddress or null
}
```

If an order has no shipping address, the desired result is:

```text
shippingAddress = null
```

An object like this carries a different meaning:

```text
shippingAddress = {
    id: null,
    recipientName: null,
    line1: null,
    city: "Chưa cập nhật"
}
```

The second object can lead callers to believe an address relationship exists with missing details. It can also send UI rendering, business validation, or API payloads down a different branch.

Separate two questions:

1. Does a corresponding address record exist?
2. If so, are the descriptive details of that address complete?

A descriptive field like `city` is not always a reliable signal for answering the first question.

## 2. Default behavior and the effect of SQL expressions

Under typical usage, MyBatis may instantiate a child object when at least one mapped value is non-NULL. If all relevant values are NULL, the relationship may be represented as `null`, depending on configuration and mapping structure.

Yet SQL can alter this condition:

```sql
COALESCE(a.city, 'Chưa cập nhật') AS address_city
```

When there is no address row on the right side of the `LEFT JOIN`, `a.city` is NULL, yet the expression still returns `'Chưa cập nhật'`. One field on the child object therefore has non-NULL data.

If the application lets child instantiation depend on such values, it may receive an address with no ID simply because of a display fallback.

`notNullColumn` decouples the existence decision from display values or other defaults.

## 3. Exact syntax and meaning

Form without prefix:

```xml
<association property="shippingAddress"
             resultMap="shippingAddressMap"
             notNullColumn="address_id"/>
```

Form with prefix:

```xml
<association property="shippingAddress"
             resultMap="shippingAddressMap"
             columnPrefix="address_"
             notNullColumn="id"/>
```

In the second form, the effective name checked after applying the prefix is `address_id`.

`notNullColumn` checks column data in the current result row. It does not:

- Create a `NOT NULL` constraint in the database.
- Exclude the parent record from the result.
- Check whether the value is `true`, greater than `0`, or non-empty.
- Replace full validation rules on the child object.
- Run a separate query to verify the child record.

When the condition fails, MyBatis does not proceed with instantiating and linking the child object of that nested result mapping from the current row. When the condition passes, the child mapping still needs compatible target types, mappings, and data.

## 4. Schema illustrating an optional one-to-one relationship

```sql
CREATE TABLE purchase_order (
    order_id BIGINT PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL
);

CREATE TABLE shipping_address (
    address_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE,
    recipient_name VARCHAR(100),
    line1 VARCHAR(200),
    city VARCHAR(100),
    FOREIGN KEY (order_id) REFERENCES purchase_order(order_id)
);

INSERT INTO purchase_order (order_id, order_code)
VALUES
    (1001, 'ORD-1001'),
    (1002, 'ORD-1002'),
    (1003, 'ORD-1003');

INSERT INTO shipping_address (
    address_id, order_id, recipient_name, line1, city
)
VALUES
    (5001, 1001, 'Nguyễn An', '12 Nguyễn Huệ', 'TP. Hồ Chí Minh'),
    (5003, 1003, NULL, NULL, NULL);
```

The three cases have distinct meanings:

| Order | Address-side data | Expected result |
|---|---|---|
| `1001` | Address exists with descriptive details | Address object present |
| `1002` | No address row | `shippingAddress == null` |
| `1003` | Address row exists, but descriptive fields are NULL | Address object present, because the record genuinely exists |

`address_id` is the stable signal in this example: whenever an address row exists, it is non-NULL per the primary key. Recipient name or city can be NULL even when an address row exists.

## 5. Java model

### 5.1. ShippingAddress

```java
package example.orders;

public class ShippingAddress {
    private Long id;
    private String recipientName;
    private String line1;
    private String city;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getRecipientName() {
        return recipientName;
    }

    public void setRecipientName(String recipientName) {
        this.recipientName = recipientName;
    }

    public String getLine1() {
        return line1;
    }

    public void setLine1(String line1) {
        this.line1 = line1;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }
}
```

### 5.2. OrderView

```java
package example.orders;

public class OrderView {
    private Long id;
    private String code;
    private ShippingAddress shippingAddress;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public ShippingAddress getShippingAddress() {
        return shippingAddress;
    }

    public void setShippingAddress(ShippingAddress shippingAddress) {
        this.shippingAddress = shippingAddress;
    }
}
```

An optional relationship starts as `null`. Do not pre-initialize `new ShippingAddress()` if the contract uses `null` to represent the absence of an address.

If the class pre-creates a child object before mapping, the fact that MyBatis does not create or link a new object does not mean it will clear the object already initialized by the class. `notNullColumn` is not a mechanism for resetting arbitrary bean state.

## 6. resultMap with columnPrefix and notNullColumn

Interface:

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderView findById(@Param("id") Long id);

    List<OrderView> findAll();
}
```

Mappings:

```xml
<resultMap id="shippingAddressMap"
           type="example.orders.ShippingAddress"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="recipientName" column="recipient_name"/>
    <result property="line1" column="line1"/>
    <result property="city" column="city"/>
</resultMap>

<resultMap id="orderMap"
           type="example.orders.OrderView"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="code" column="order_code"/>

    <association property="shippingAddress"
                 resultMap="shippingAddressMap"
                 columnPrefix="address_"
                 notNullColumn="id"/>
</resultMap>
```

With `columnPrefix="address_"`, names resolve as follows:

| Declaration in child mapping | Actual result column |
|---|---|
| `column="id"` | `address_id` |
| `column="recipient_name"` | `address_recipient_name` |
| `column="line1"` | `address_line1` |
| `column="city"` | `address_city` |
| `notNullColumn="id"` | Checks `address_id` |

Do not write `notNullColumn="address_id"` inside this prefixed configuration assuming the name is already full. Once the prefix is prepended, it can become a nonexistent name like `address_address_id`.

When not using a prefix, declare full labels consistently across both the child mapping and the presence check.

## 7. Queries supplying the corresponding column labels

The example XML belongs inside:

```xml
<mapper namespace="example.orders.OrderMapper">
    <!-- Place resultMaps and statements inside this element. -->
</mapper>
```

A SQL fragment can be used for the join:

```xml
<sql id="orderAddressColumnsAndJoin">
    SELECT
        o.order_id AS order_id,
        o.order_code AS order_code,
        a.address_id AS address_id,
        a.recipient_name AS address_recipient_name,
        a.line1 AS address_line1,
        COALESCE(a.city, 'Chưa cập nhật') AS address_city
    FROM purchase_order o
    LEFT JOIN shipping_address a ON a.order_id = o.order_id
</sql>

<select id="findById" resultMap="orderMap">
    <include refid="orderAddressColumnsAndJoin"/>
    WHERE o.order_id = #{id}
</select>

<select id="findAll" resultMap="orderMap">
    <include refid="orderAddressColumnsAndJoin"/>
    ORDER BY o.order_id
</select>
```

`address_city` intentionally has a default value to demonstrate the role of `notNullColumn`:

- Order `1002` still has `address_city = 'Chưa cập nhật'` in the SQL row.
- However, `address_id` is NULL, so the association is not instantiated from that row.
- Order `1003` has `address_id = 5003`, so the address exists even though descriptive info is missing; `city` receives the query expression value.

Do not apply `COALESCE` to the column being checked for existence:

```sql
COALESCE(a.address_id, 0) AS address_id
```

Doing so gives a row with no address a non-NULL `address_id`. The value `0` is not treated as NULL just because the application wants to use it as a sentinel value.

## 8. A multi-column list means OR

You can declare:

```xml
notNullColumn="id,recipient_name"
```

In a configuration with prefix `address_`, that means:

```text
address_id is not NULL
    OR address_recipient_name is not NULL
```

It does not require both columns to have data.

| First column | Second column | Condition allows evaluating child mapping |
|---|---|---|
| NULL | NULL | Fails |
| Non-NULL | NULL | Passes |
| NULL | Non-NULL | Passes |
| Non-NULL | Non-NULL | Passes |

Therefore, adding a descriptive column with a default to the list can make the condition broader than intended. When the goal is detecting whether an address row truly exists, the non-NULL primary key column is much clearer in this example schema.

`notNullColumn` does not check object completeness. An address with an ID but no recipient name can still be created accurately according to the data; whether that address qualifies for delivery belongs to separate business validation.

## 9. When all key components must have values

In another schema with a composite key, suppose you want to allow mapping only when both `tenant_id` and `address_no` on the child side are non-NULL.

Listing two names in `notNullColumn` does not express that AND condition. You can compute a marker column in SQL:

```sql
CASE
    WHEN a.tenant_id IS NOT NULL
     AND a.address_no IS NOT NULL
    THEN 1
    ELSE NULL
END AS address_present
```

Then, with prefix `address_`, use:

```xml
<association property="shippingAddress"
             resultMap="compositeAddressMap"
             columnPrefix="address_"
             notNullColumn="present"/>
```

This illustrates a separate composite-key schema and mapping, not directly substituting column names into the single-key table of the main example. `compositeAddressMap` must still map all required key components and data fields.

The crucial point is that the marker must evaluate to **NULL when the condition fails**. The following expression does not have the same meaning:

```sql
CASE WHEN ... THEN 1 ELSE 0 END AS address_present
```

Both `1` and `0` are non-NULL, so `notNullColumn` cannot distinguish pass/fail as intended. Likewise, a boolean `FALSE` is still a non-NULL value.

## 10. notNullColumn is also useful with collections from joins

Suppose another DTO has `List<OrderItem> items`, and the query uses a `LEFT JOIN` to order items. A mapping such as:

```xml
<collection property="items"
            ofType="example.orders.OrderItem"
            notNullColumn="item_id">
    <id property="id" column="item_id"/>
    <result property="sku" column="item_sku"/>
</collection>
```

prevents treating a join row with `item_id = NULL` as an actual element in the collection.

This illustrates a structure for a DTO with a matching collection; `OrderView` in the main example has only an address association.

Distinguish clearly:

- An optional association with no child row usually needs `null`.
- A collection with no elements usually needs an empty list, not a list containing an object whose fields are all NULL.

`<id>` in the child mapping identifies elements when join rows repeat. `notNullColumn` determines the existence condition from the result row. Both declarations serve different roles and may both be needed.

## 11. Other settings do not replace the existence condition

### 11.1. returnInstanceForEmptyRow

This setting governs whether to return an empty object when all row values are NULL. Its scope is broader than a single relationship.

In the example with `COALESCE(city, ...)`, address-side data is no longer entirely NULL across mapped values. Relying solely on an empty-row policy cannot express "must have `address_id`."

`notNullColumn` makes that condition explicit right on the association being controlled. When the condition passes, the child mapping still needs to function properly; a non-NULL marker column does not guarantee all child properties were populated.

### 11.2. callSettersOnNulls

The setting to invoke setters on NULL values does not decide whether a relationship should be instantiated. It does not fix a marker column whose NULL was replaced with `0`, nor does it remove a child object pre-instantiated by the bean.

### 11.3. autoMapping

Disabling automatic mapping helps control which properties are populated, yet an explicit mapping can still populate a `COALESCE` value into an unwanted child object if the existence condition is unclear.

Each mechanism should be understood in its own role instead of using a global setting to patch a relationship missing its contract.

## 12. Do not fix mapping issues by accidentally filtering out parents

If you add:

```sql
WHERE a.address_id IS NOT NULL
```

to the list query, orders without addresses are excluded from the result set. That is not the same behavior as keeping the order and setting `shippingAddress = null`.

| Approach | Effect |
|---|---|
| Filter condition in SQL | Alters the set of rows returned by the database |
| `notNullColumn` in association | Controls evaluating the child mapping from rows already returned |

If business logic wants all orders, including those without addresses, keep the SQL conditions aligned and declare the optional association properly.

This lesson also does not use `notNullColumn` as a guard for running an arbitrary subquery. It controls nested result mapping from columns in the same join row. For associations using `select` to invoke a nested query, understand the parameter and relationship-loading mechanics specific to that mapping style.

## 13. Observing all three cases at the call site

The following code assumes `SqlSessionFactory sqlSessionFactory` is configured and the mapper is registered:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);

    OrderView complete = mapper.findById(1001L);
    OrderView absent = mapper.findById(1002L);
    OrderView incomplete = mapper.findById(1003L);

    if (complete == null || absent == null || incomplete == null) {
        throw new IllegalStateException("Missing sample order");
    }

    System.out.println(complete.getShippingAddress().getId());
    System.out.println(absent.getShippingAddress() == null);
    System.out.println(incomplete.getShippingAddress().getId());
    System.out.println(incomplete.getShippingAddress().getCity());
}
```

Expected output based on the example's data and SQL:

```text
5001
true
5003
Chưa cập nhật
```

Callers must handle a potentially NULL association before invoking deeper getters. When an address exists but lacks details, apply the corresponding business rules rather than treating it as an absent relationship.

## 14. Diagnosing common errors

| Symptom | What to check |
|---|---|
| No child row, yet a child object is created | Does a default/`COALESCE` column supply a non-NULL value; does the bean pre-instantiate the child |
| Child row exists, yet association is NULL | Is the column in `notNullColumn` actually selected with the right alias and prefix |
| Driver reports column not found | Is a prefix duplicated like `address_address_id`, or was a physical name used instead of the result label |
| Multi-column list still passes when one component is NULL | Are you reading OR as AND |
| Marker `0` or `FALSE` still allows mapping | `notNullColumn` checks only NULL, not truthiness |
| Collection contains an element lacking an identifier | Are the existence column and element `<id>` set appropriately |
| Orders disappear after a fix | Did you alter the result set via WHERE instead of only controlling the association |
| Child mapping has data yet fails business validation | Are you confusing existence checks with data-completeness validation |

Inspect the actual column labels and values of SQL rows for both present and absent relationships. A NULL value in a table does not necessarily remain NULL after query expressions.

## 15. Practice exercises

Using the schema and mapper in this lesson:

1. Read the three orders and explain the difference between having no address vs. having an address with missing descriptive details.
2. In a separate practice configuration, remove `notNullColumn` while keeping `COALESCE(address_city)`; inspect the resulting object for order `1002`.
3. Keep `notNullColumn="id"` and trace why the prefix makes the checked column `address_id`.
4. Test a two-column list and explain the result using the OR truth table.
5. Design an AND marker for a composite key and show why the failing branch must return NULL instead of `0`.
6. Analyze the consequence if `OrderView` instantiates `new ShippingAddress()` upon construction.
7. Extend the practice model with an order-line collection and determine which ID serves as the existence signal for each element.

A good `notNullColumn` condition relies on a column representing the true existence of the child object in the active SQL shape. That column must preserve its exact label, prefix, and NULL semantics while the rest of the mapping describes the object's identity and properties.
