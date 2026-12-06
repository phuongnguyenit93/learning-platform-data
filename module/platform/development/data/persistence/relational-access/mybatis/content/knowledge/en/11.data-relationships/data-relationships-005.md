# Handling Child Tables with No Data in LEFT JOIN

A customer may not have created an extended profile yet and may have no orders yet. When reading customers with a `LEFT JOIN`, the application typically still needs to keep the customer in the result while representing missing relationships as `null` or empty collections.

In the **Data Relationships** chapter of MYBATIS, handling this properly requires coordination across two layers: SQL must preserve the right parent records, and `resultMap` must accurately detect whether child records exist. MyBatis assists in turning JDBC data into Java objects, but it does not automatically fix a `WHERE` clause that already filtered out parents or infer the intent behind every default value in SQL.

This lesson uses an example of customers with an optional profile and a list of open orders. The SQL fits PostgreSQL. The mappings use nested results from the same join result set without issuing secondary queries per relationship.

## 1. What Does LEFT JOIN Return When There Are No Child Rows?

Consider:

```sql
SELECT c.customer_id, p.profile_id
FROM customer c
LEFT JOIN customer_profile p ON p.customer_id = c.customer_id;
```

If the customer exists but no profile matches the `ON` condition, the result still contains a row for the customer, with `p.profile_id = NULL`.

```text
customer_id | profile_id
------------+-----------
1           | 201
2           | NULL
```

This is different from:

- No customer existing in the parent table.
- The customer being filtered out of the query by a filter condition.
- A real profile existing, where a descriptive field on the profile is NULL.

LEFT JOIN preserves left-side rows during the join step. Subsequent filter conditions can still cause those rows to disappear.

## 2. How Should the Result Model Represent Missing Data?

| Scenario | Desired representation |
|---|---|
| No customer with the given ID | No resulting customer object |
| Customer exists without a profile | `customer.profile == null` |
| Profile exists but bio has not been entered | Profile object exists with real ID; bio can be NULL or follow a display expression |
| Customer exists with no open orders | `customer.openOrders` is an empty list |
| Multiple open orders exist | Collection holds elements with distinct identifiers |

Do not use a child object with `id == null` as the default way to represent "no relationship". Callers may distinguish an object missing a field from a non-existent relationship, so the contract must be explicit.

For collections, an empty list differs from a list containing one element whose fields are all NULL.

## 3. Schema and Data Cases

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE customer_profile (
    profile_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL UNIQUE,
    bio VARCHAR(300),
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
);

CREATE TABLE purchase_order (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(40) NOT NULL,
    status VARCHAR(20) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
);

CREATE INDEX idx_purchase_order_customer_status
    ON purchase_order(customer_id, status);

INSERT INTO customer (customer_id, customer_name)
VALUES
    (1, 'Nguyễn An'),
    (2, 'Trần Bình'),
    (3, 'Lê Chi'),
    (4, 'Phạm Dũng');

INSERT INTO customer_profile (profile_id, customer_id, bio)
VALUES
    (201, 1, 'Individual customer'),
    (203, 3, NULL);

INSERT INTO purchase_order (order_id, customer_id, order_code, status)
VALUES
    (101, 1, 'ORD-101', 'OPEN'),
    (102, 1, 'ORD-102', 'OPEN'),
    (103, 1, 'ORD-103', 'CLOSED'),
    (301, 3, 'ORD-301', 'CLOSED'),
    (401, 4, 'ORD-401', 'OPEN');
```

The data covers four cases:

| Customer | Profile | Open orders |
|---|---|---|
| `1` | Has profile `201` | Two orders `101`, `102` |
| `2` | None | None |
| `3` | Has profile `203`, bio NULL | No open orders, but has a closed order |
| `4` | None | One order `401` |

Customer `3` helps distinguish "no child records in the filtered result" from "no child records at all in the database".

## 4. Placing Child Conditions in ON When Parents Must Be Kept

The query matching "all customers, with open orders":

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_code
FROM customer c
LEFT JOIN purchase_order o
    ON o.customer_id = c.customer_id
   AND o.status = 'OPEN';
```

The status condition determines which orders match the relationship. If there are no open orders, the customer still appears with NULL order columns.

The following version has a different meaning:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_code
FROM customer c
LEFT JOIN purchase_order o
    ON o.customer_id = c.customer_id
WHERE o.status = 'OPEN';
```

For customers with no child rows, `o.status` is NULL. The expression `NULL = 'OPEN'` does not evaluate to TRUE, so the row is eliminated by WHERE. Customers who only have closed orders also disappear from the result.

### Adding OR IS NULL May Still Not Preserve Every Parent

The following fix is still not equivalent to placing the condition in ON:

```sql
WHERE o.status = 'OPEN' OR o.order_id IS NULL
```

Customer `2` may be kept because it has no orders at all. However, customer `3` already joined with the `CLOSED` order: `order_id` is not NULL and status is not OPEN, so the row is still eliminated.

If business logic needs to keep all customers, express the child-selection condition in `ON` accordingly. If business logic only wants customers with open orders, filtering in SQL is an intentional valid choice; you can use an appropriate join or `EXISTS`.

Conditions on the parent table, such as `WHERE c.customer_id = #{id}`, can still stay in WHERE without changing the optional semantics of children.

## 5. Choosing the Column That Identifies Child Existence

A real profile has a non-NULL `profile_id` by its primary key. However, `bio` is allowed to be NULL. Thus:

```text
profile_id is non-NULL → profile row exists
bio is non-NULL        → only proves descriptive data exists in that column
```

Do not use a nullable descriptive column as the sole indicator of existence. Customer `3`'s profile `203` would be mistaken as missing if only `bio` were checked.

Similarly, `order_id` identifies an order row. `order_code` or a display string can follow different rules; expressions computed in SQL require separate scrutiny.

The indicator must come from an actual child row in the current query shape. Do not write:

```sql
COALESCE(p.profile_id, 0) AS profile_id
```

and then check "not NULL" to determine existence, because a row with no profile also receives `0`.

## 6. Java Models for association and collection

### CustomerProfileView

```java
package example.customers;

public class CustomerProfileView {
    private Long id;
    private String bio;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getBio() {
        return bio;
    }

    public void setBio(String bio) {
        this.bio = bio;
    }
}
```

### OrderSummary

```java
package example.customers;

public class OrderSummary {
    private Long id;
    private String code;
    private String status;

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

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

### CustomerView

```java
package example.customers;

import java.util.ArrayList;
import java.util.List;

public class CustomerView {
    private Long id;
    private String name;
    private CustomerProfileView profile;
    private List<OrderSummary> openOrders = new ArrayList<>();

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

    public CustomerProfileView getProfile() {
        return profile;
    }

    public void setProfile(CustomerProfileView profile) {
        this.profile = profile;
    }

    public List<OrderSummary> getOpenOrders() {
        return openOrders;
    }

    public void setOpenOrders(List<OrderSummary> openOrders) {
        this.openOrders = openOrders;
    }
}
```

`profile` starts as NULL because the relationship is optional. `openOrders` starts as an empty list because it is a multi-element relationship.

Do not initialize `new CustomerProfileView()` inside the bean if you intend to use NULL to represent a missing profile. MyBatis skipping child creation for a row does not necessarily clear an object already instantiated by the class itself.

The name `openOrders` also makes clear that the collection only contains orders matching the filter, not the customer's entire order history.

## 7. resultMap with Identifiers and notNullColumn

Interface:

```java
package example.customers;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<CustomerView> findCustomersWithOpenOrders();

    CustomerView findByIdWithOpenOrders(@Param("id") Long id);
}
```

XML configurations placed in namespace `example.customers.CustomerMapper`:

```xml
<resultMap id="profileMap"
           type="example.customers.CustomerProfileView"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="bio" column="bio"/>
</resultMap>

<resultMap id="orderSummaryMap"
           type="example.customers.OrderSummary"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="code" column="code"/>
    <result property="status" column="status"/>
</resultMap>

<resultMap id="customerViewMap"
           type="example.customers.CustomerView"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="name" column="customer_name"/>

    <association property="profile"
                 resultMap="profileMap"
                 columnPrefix="profile_"
                 notNullColumn="id"/>

    <collection property="openOrders"
                resultMap="orderSummaryMap"
                columnPrefix="order_"
                notNullColumn="id"/>
</resultMap>
```

Meaning at the two relationships:

| Mapping | Presence column after prefix | When column is NULL |
|---|---|---|
| `profile` | `profile_id` | Do not create a profile from that join row |
| `openOrders` | `order_id` | Do not add a phantom order from that join row |

`notNullColumn` is evaluated together with `columnPrefix`. Do not repeat the prefix in this name when the configuration already adds the prefix, avoiding names like `profile_profile_id`.

The `<id>` element identifies objects in nested results when parent data repeats across multiple rows. `notNullColumn` controls the existence signal. The two serve different roles.

If multiple comma-separated names are declared in `notNullColumn`, the condition is that at least one column is non-NULL, not that all columns must be non-NULL. In this example, the child's single primary key is already a clear signal.

## 8. SQL and Aliases Providing the Corresponding Contract

```xml
<sql id="customerWithOpenOrdersQuery">
    SELECT
        c.customer_id AS customer_id,
        c.customer_name AS customer_name,
        p.profile_id AS profile_id,
        COALESCE(p.bio, 'Not provided') AS profile_bio,
        o.order_id AS order_id,
        o.order_code AS order_code,
        o.status AS order_status
    FROM customer c
    LEFT JOIN customer_profile p
        ON p.customer_id = c.customer_id
    LEFT JOIN purchase_order o
        ON o.customer_id = c.customer_id
       AND o.status = 'OPEN'
</sql>

<select id="findCustomersWithOpenOrders" resultMap="customerViewMap">
    <include refid="customerWithOpenOrdersQuery"/>
    ORDER BY c.customer_id, o.order_id
</select>

<select id="findByIdWithOpenOrders" resultMap="customerViewMap">
    <include refid="customerWithOpenOrdersQuery"/>
    WHERE c.customer_id = #{id}
    ORDER BY c.customer_id, o.order_id
</select>
```

All resultMaps, SQL fragments, and statements are placed inside:

```xml
<mapper namespace="example.customers.CustomerMapper">
    <!-- Declarations for the example are placed in this element. -->
</mapper>
```

### Why Doesn't COALESCE on bio Create a Phantom Profile?

For customer `2`, the `profile_bio` expression still returns `Not provided`. However, `profile_id` is NULL, so the condition on the association prevents creating a profile from that row.

For customer `3`, `profile_id = 203` so the profile is created, while `bio` receives the display value `Not provided` from SQL.

Both cases share the same display string in a SQL column yet have different existence semantics. Checking by key preserves that distinction.

The display fallback is a choice made by this example. An application can keep `bio` as NULL in the DTO and handle fallback strings in the UI; the existence check should still rely on an appropriate identifier.

## 9. Expected Result in Java

```text
Customer 1
    profile.id = 201
    openOrders = [101, 102]

Customer 2
    profile = null
    openOrders = []

Customer 3
    profile.id = 203
    profile.bio = "Not provided"
    openOrders = []

Customer 4
    profile = null
    openOrders = [401]
```

SQL returns multiple rows for customer `1` because there are two open orders. ResultMap uses the parent identifier to build one customer with a collection of two orders.

If you only use a flat bean `resultType`, having aliases matching property names does not automatically describe how to group this one-to-many relationship. Appropriate collection structures and identity mappings are required.

## 10. Reading Results Without Dereferencing Missing Relationships

The following snippet assumes `SqlSessionFactory sqlSessionFactory` is configured and the mapper is registered:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);
    java.util.List<CustomerView> customers =
        mapper.findCustomersWithOpenOrders();

    for (CustomerView customer : customers) {
        String profileId = customer.getProfile() == null
            ? "no profile"
            : customer.getProfile().getId().toString();

        System.out.println(
            customer.getId() + ": " + profileId
            + ", open orders=" + customer.getOpenOrders().size()
        );
    }
}
```

When looking up by a non-existent ID, the resulting customer object is NULL in this normal query. When the ID exists but lacks a profile, the customer still has an ID and name, and only `profile` is NULL.

Do not fabricate dummy objects just to avoid a NULL check. Callers should understand which relationships are optional and which collections can always be empty.

## 11. Counting Child Records After LEFT JOIN

A common mistake is using `COUNT(*)` as the order count:

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_row_count,
    COUNT(o.order_id) AS open_order_count
FROM customer c
LEFT JOIN purchase_order o
    ON o.customer_id = c.customer_id
   AND o.status = 'OPEN'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

For a customer with no open orders:

```text
joined_row_count = 1
open_order_count = 0
```

LEFT JOIN still preserves one parent row, so `COUNT(*)` counts that row. `COUNT(o.order_id)` does not count NULLs and accurately reflects the matching orders in this query.

If you join multiple independent collections, row counts can multiply and even column counts need reconsideration. ResultMap can merge objects in Java, but it does not automatically fix a SQL count multiplied by joins.

## 12. An Empty Collection Does Not Prove the Child Table Has Zero Rows

Customer `3` has a CLOSED order yet `openOrders` is empty. The collection reflects rows matching the query's conditions, not all rows in the `purchase_order` table.

If the UI needs to distinguish "never placed an order" from "no open orders", you need separate information, such as an existence check across all orders or an appropriate reporting query.

Do not infer business state from filtered data without keeping the filter explicit. Naming methods and properties after the subset being read helps avoid this misunderstanding.

Similarly, a profile that fails an extra condition in ON may not be returned even if a row exists in the table. Describe it as "no profile matching the query" if that is what is actually proven.

## 13. NULL, Java Defaults, and Related Settings

Reference types like `Long` make missing values observable. A primitive `long` with default `0` does not prove the database holds a child record with ID `0`.

Other settings must also be kept in their proper roles:

| Setting or mechanism | Role | Does not replace |
|---|---|---|
| `notNullColumn` | Signal to evaluate child mapping on a join row | Business data completeness rules |
| `callSettersOnNulls` | Whether NULL values are passed to setters or maps | SQL conditions that preserve parents |
| `returnInstanceForEmptyRow` | How to handle a row where all columns are NULL | Specific existence signal for one relationship |
| `autoMapping` | Whether to automatically match column–property pairs | Relationship mappings and join conditions |

Do not toggle a global setting and assume every missing-child case now shares the desired behavior. For optional relationships, the existence signal should be expressed directly on that mapping.

## 14. With Large Data or Pagination

A single parent with many children produces many SQL rows. Limiting joined rows directly with LIMIT can yield incomplete children or fewer parents than the requested page size.

If the goal is a customer page, select the page's customer set first and then join children, or design an appropriate batch-loading approach. Missing-child mapping must still preserve `null` and empty collections under every approach.

A total customer count query must also count at the parent unit rather than arbitrarily counting join rows. Child conditions in ON/WHERE must be consistent with page requirements so results and totals do not describe two different datasets.

## 15. Common Pitfalls

| Symptom | What to check |
|---|---|
| Customers with no children vanish | Is a child-table condition in WHERE filtering out NULL rows? |
| Adding OR IS NULL still drops customers who only have non-matching children | Should the child selection condition be placed in ON? |
| Profile object appears even though none exists | Are COALESCE or Java initializers causing an object to appear? |
| Profile exists with NULL bio and gets skipped | Is the existence check using a nullable descriptive field? |
| Collection contains an element with NULL ID | Are `notNullColumn`, aliases, and child identity mappings right? |
| Driver reports check column not found | Is a prefix duplicated or a label missing from SELECT? |
| Child count is 1 despite having no children | Is COUNT(*) being used after LEFT JOIN? |
| Empty collection interpreted as never having data | Is the relationship filter being forgotten? |
| Page has fewer parents or missing elements | Is LIMIT applied to join rows instead of the parent set? |

When diagnosing, inspect actual SQL rows for each scenario: has children, no children, has children that fail the filter, and has children with NULL descriptive fields. A single fully populated case does not prove the mapping handles every case.

## 16. Practice Exercises

Using the lesson's schema and mapper:

1. Read the four customers and verify each profile and list of IDs in `openOrders`.
2. Move the `o.status = 'OPEN'` condition from ON to WHERE in a separate trial run; identify which customers are dropped.
3. Try adding `OR o.order_id IS NULL` and explain why customers who only have CLOSED orders remain a distinct case.
4. Remove `notNullColumn` from profile while keeping COALESCE on bio; observe the risk of receiving a profile with no ID.
5. Keep `notNullColumn` based on the key and verify profile `203` is still created even though the original bio is NULL.
6. Compare COUNT(*) and COUNT(o.order_id) for customers `2` and `3`.
7. Design an additional indicator for "has any orders" without misinterpreting the collection containing only open orders.

A correct LEFT JOIN result must preserve the right parents, accurately detect children, and properly represent absence in Java. SQL controls the row set and filters; `resultMap` controls identity and object structure; callers rely on the clearly defined `null` or empty-collection contract.
