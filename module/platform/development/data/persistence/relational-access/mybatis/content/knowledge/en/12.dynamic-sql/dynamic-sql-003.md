# Selecting One Branch with choose, when, and otherwise

A product search feature might allow entering an ID, SKU, or name prefix. If the rule is to prioritize ID, then SKU, and then name, the application needs to pick one search strategy rather than combining every populated condition into the same SQL statement.

In the **Dynamic SQL** chapter of MYBATIS, the `choose`, `when`, and `otherwise` tags express that selection directly in the XML mapper. MyBatis evaluates conditions against Java parameters, builds the SQL statement, and binds values for execution via JDBC; the resulting data is still mapped back to objects according to the mapper contract.

This lesson uses a prioritized search query, combining independent filters and selecting sorting strategies via fixed SQL fragments. SQL examples use PostgreSQL with `LIMIT`, `OFFSET`, and the `BOOLEAN` type.

## 1. Core Rule: The First True Branch Is Selected

Basic structure:

```xml
<choose>
    <when test="criteria.id != null">
        AND product_id = #{criteria.id}
    </when>
    <when test="criteria.sku != null and criteria.sku != ''">
        AND sku = #{criteria.sku}
    </when>
    <otherwise>
        AND active = TRUE
    </otherwise>
</choose>
```

MyBatis processes `when` branches in declaration order:

1. Evaluate the condition of the first `when`.
2. If true, apply that branch's content and finish selection for this `choose`.
3. If false, evaluate the next branch.
4. If no `when` is true, apply `otherwise` if present.

```text
Does id have a value?
    yes → select condition by ID → end choose
    no
        Does sku have data?
            yes → select condition by SKU → end choose
            no  → select default branch if present
```

There is no fall-through mechanism like a `switch` missing `break`. When both ID and SKU are passed, the ID branch wins in this example.

`otherwise` has no `test` attribute. A `choose` may omit `otherwise`, or have one default branch. Place the default branch after the `when` branches so the structure reflects the intent clearly.

## 2. How Does choose Differ from Multiple Independent if Elements?

With two `if` elements:

```xml
<if test="criteria.id != null">
    AND product_id = #{criteria.id}
</if>
<if test="criteria.sku != null and criteria.sku != ''">
    AND sku = #{criteria.sku}
</if>
```

if both conditions are true, the SQL receives both filters:

```sql
AND product_id = ?
AND sku = ?
```

With `choose`, only one search strategy is chosen:

```sql
AND product_id = ?
```

Both approaches can be right, depending on business requirements:

| Intent | Suitable Construct |
|---|---|
| Every entered condition narrows the results | Multiple independent `if` elements |
| Use only one condition in priority order | `choose` with multiple `when` elements |
| Pick one search mode and also apply a price cap | `choose` combined with an outer `if` |
| Pick one of several sorting strategies | `choose` returning appropriate `ORDER BY` fragments |

Do not switch multiple `if` elements to `choose` just to make the XML shorter. That change can cause some user-supplied conditions to stop being applied.

## 3. Conditions Are Evaluated in Java, Before SQL Runs

`test` expressions are OGNL evaluated by MyBatis on the parameter context. They are not SQL conditions evaluated by the database for each row.

For example:

```xml
<when test="criteria.id != null">
```

asks whether the Java property has a value. Meanwhile:

```sql
product_id = ?
```

is the condition applied by the database when the query executes.

Two important consequences:

- `choose` picks one SQL fragment per mapper invocation, not a separate branch per result row.
- If you need to compute a value based on each row's data, you may need an SQL `CASE` expression, not a direct replacement with the XML `choose` tag.

A `test` does not automatically reference table columns just because their names appear in the SQL. Names in the expression must belong to the parameter context or objects that OGNL can actually access.

## 4. Search Rules for the Example

The product search feature is defined as follows:

1. Always scope data to the tenant determined by the service.
2. If an ID is present, search by ID.
3. If there is no ID but SKU is present, search by SKU.
4. If neither of the above is present but a name prefix is given, search by name prefix.
5. If no search criterion is given, list active products.
6. Minimum price, if provided, applies additionally to whichever strategy is chosen.
7. Sort order may only be chosen from fixed SQL fragments.
8. All results are paginated with a deterministic order.

This is an illustrative contract. It intentionally allows searching by ID or SKU even for discontinued products, while by default listing only active products.

If business logic only allows reading active products in all cases, the `active = TRUE` condition must be placed outside `choose` as a common condition. You cannot infer that requirement solely from the presence of `otherwise`.

## 5. Practice Schema and Data

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    unit_price NUMERIC(15, 2) NOT NULL,
    active BOOLEAN NOT NULL,
    UNIQUE (tenant_id, sku)
);

INSERT INTO product (
    product_id, tenant_id, sku, product_name, unit_price, active
)
VALUES
    (101, 1, 'SKU-A', 'Sổ tay', 45000.00, TRUE),
    (102, 1, 'SKU-B', 'Bút máy', 120000.00, FALSE),
    (103, 1, 'SKU-C', 'Sổ kế hoạch', 80000.00, TRUE),
    (201, 2, 'SKU-A', 'Sổ tenant khác', 60000.00, TRUE);
```

SKU is unique only within a tenant. A lookup by SKU must therefore still retain the tenant condition, even though SKU is a high-priority branch.

Common conditions that must appear in every branch should not be duplicated piecemeal into each `when`; placing them outside `choose` makes that contract easier to see.

## 6. Java Criteria and Result Objects

### 6.1. ProductSearch

```java
package example.products;

import java.math.BigDecimal;

public class ProductSearch {
    private Long id;
    private String sku;
    private String namePrefix;
    private BigDecimal minPrice;
    private String sortBy;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public String getNamePrefix() {
        return namePrefix;
    }

    public void setNamePrefix(String namePrefix) {
        this.namePrefix = namePrefix;
    }

    public BigDecimal getMinPrice() {
        return minPrice;
    }

    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public String getSortBy() {
        return sortBy;
    }

    public void setSortBy(String sortBy) {
        this.sortBy = sortBy;
    }
}
```

`Long id` represents an optional criterion using NULL. Do not use a primitive `long` with default value 0 and leave the mapper to guess whether it was omitted or entered as ID 0.

Getters on the criteria object should return stable data. Do not execute queries, mutate state, or generate new values inside getters evaluated by OGNL.

### 6.2. ProductView

```java
package example.products;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;
    private Boolean active;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

## 7. Complete Mapper with Two Independent choose Elements

### 7.1. Interface

```java
package example.products;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductView> search(
        @Param("tenantId") Long tenantId,
        @Param("criteria") ProductSearch criteria,
        @Param("limit") int limit,
        @Param("offset") int offset
    );
}
```

The example requires `criteria` to be non-NULL; the service creates an empty criteria object when the caller supplies no filters. `tenantId` is determined by the service according to the permitted scope, rather than taking an arbitrary value and treating it as valid authorization.

### 7.2. XML Mapper

```xml
<mapper namespace="example.products.ProductMapper">
    <resultMap id="productViewMap"
               type="example.products.ProductView"
               autoMapping="false">
        <id property="id" column="product_id"/>
        <result property="sku" column="sku"/>
        <result property="name" column="product_name"/>
        <result property="price" column="unit_price"/>
        <result property="active" column="active"/>
    </resultMap>

    <select id="search" resultMap="productViewMap">
        SELECT product_id, sku, product_name, unit_price, active
        FROM product
        <where>
            tenant_id = #{tenantId}

            <choose>
                <when test="criteria.id != null">
                    AND product_id = #{criteria.id}
                </when>
                <when test="criteria.sku != null and criteria.sku != ''">
                    AND sku = #{criteria.sku}
                </when>
                <when test="criteria.namePrefix != null and criteria.namePrefix != ''">
                    AND product_name LIKE CONCAT(#{criteria.namePrefix}, '%')
                </when>
                <otherwise>
                    AND active = TRUE
                </otherwise>
            </choose>

            <if test="criteria.minPrice != null">
                AND unit_price &gt;= #{criteria.minPrice}
            </if>
        </where>

        ORDER BY
        <choose>
            <when test="criteria.sortBy == 'PRICE_ASC'">
                unit_price ASC, product_id ASC
            </when>
            <when test="criteria.sortBy == 'PRICE_DESC'">
                unit_price DESC, product_id ASC
            </when>
            <when test="criteria.sortBy == 'NAME_ASC'">
                product_name ASC, product_id ASC
            </when>
            <otherwise>
                product_id DESC
            </otherwise>
        </choose>

        LIMIT #{limit} OFFSET #{offset}
    </select>
</mapper>
```

The two `choose` elements have two separate responsibilities:

- One selects the search strategy.
- One selects the sort fragment.

The ID branch being selected does not prevent the sorting `choose` from running. The "pick only one branch" rule applies within each `choose`, not across the whole statement.

Minimum price is an outer `if`, so it is still applied regardless of which search branch wins. These conditions are combined with AND according to the written SQL.

## 8. Inspecting Generated SQL for Input Combinations

Assume `tenantId = 1`, limit equals 20, and offset equals 0.

### 8.1. Both ID and SKU Have Values

```text
id = 101
sku = SKU-B
namePrefix = null
minPrice = null
sortBy = null
```

Equivalent normalized SQL:

```sql
SELECT product_id, sku, product_name, unit_price, active
FROM product
WHERE tenant_id = ?
  AND product_id = ?
ORDER BY product_id DESC
LIMIT ? OFFSET ?;
```

Parameters in order are `1`, `101`, `20`, `0`. The condition `sku = ?` is absent from the SQL because the ID branch won.

Per the contract, the returned data is product `101`, not a simultaneous match for ID 101 and SKU-B.

### 8.2. SKU Only

```text
id = null
sku = SKU-B
```

SQL used:

```sql
WHERE tenant_id = ?
  AND sku = ?
```

Product `102` can be returned even though `active = FALSE`, because the example rule permits looking up identifiers of discontinued products. `otherwise` is not a condition appended to every branch.

### 8.3. Name Prefix and Minimum Price

```text
id = null
sku = null
namePrefix = Sổ
minPrice = 50000.00
sortBy = PRICE_ASC
```

SQL used:

```sql
WHERE tenant_id = ?
  AND product_name LIKE CONCAT(?, '%')
  AND unit_price >= ?
ORDER BY unit_price ASC, product_id ASC
```

Minimum price still applies after the name-prefix strategy is chosen. With the sample data, product `103` satisfies the condition, while `101` is below the minimum price.

### 8.4. No Search Criteria

When ID, SKU, and name prefix all have no data, the default branch produces:

```sql
WHERE tenant_id = ?
  AND active = TRUE
```

This is a defined default listing, not a behavior inferred automatically from missing parameters.

## 9. otherwise Does Not Run When a Query Finds No Rows

This is the most common misunderstanding of branch selection.

Suppose:

```text
id = 9999
sku = SKU-A
```

`id != null` is true, so MyBatis chooses the query by ID. If the database has no ID 9999, the result is an empty list. MyBatis does not fall back to try SKU-A, nor does it run the default active branch.

```text
choose based on parameters
    → build one SQL statement
    → execute the SQL statement
    → receive results, possibly with zero rows
```

If business logic truly requires "look up ID; only if not found, look up SKU", that is a workflow dependent on read results. It may require steps in the service layer and an appropriate transaction boundary; it is not the semantics of `choose` considered here.

Similarly, an ID that is valid in type but belongs to another tenant does not cause MyBatis to drop the tenant condition or switch to another branch. Common conditions remain in the chosen SQL statement.

## 10. where Fixes Clause Form, Not Selection Semantics

`choose` only applies branch content. It does not automatically add `WHERE`, insert `AND` between SQL fragments, or wrap `OR` expressions in parentheses.

The `where` element helps emit the `WHERE` keyword when there is content and strips leading `AND`/`OR` per its mechanism. The example has a fixed tenant condition, so the `WHERE` clause always has explicit content.

If a branch contains `OR`, you must group it according to the intended meaning:

```xml
<when test="criteria.namePrefix != null and criteria.namePrefix != ''">
    AND (
        product_name LIKE CONCAT(#{criteria.namePrefix}, '%')
        OR sku LIKE CONCAT(#{criteria.namePrefix}, '%')
    )
</when>
```

Without parentheses, SQL operator precedence can let an `OR` branch escape the `AND` conditions that the author intended to apply globally.

If `otherwise` is omitted and no `when` is true, `choose` adds no SQL. When there are no other fixed conditions, a `<where>` may emit no `WHERE`. That behavior must fit the query contract; it does not turn into a validation error on its own.

## 11. A Matched Branch Does Not Have to Produce a Useful Filter

Consider the hard-to-read configuration:

```xml
<choose>
    <when test="criteria.id != null">
        <if test="criteria.id &gt; 0">
            AND product_id = #{criteria.id}
        </if>
    </when>
    <otherwise>
        AND active = TRUE
    </otherwise>
</choose>
```

If `id = 0`, the `when` condition is still true. The inner `if` produces no filter, yet MyBatis does not switch to `otherwise` because of that.

A branch is chosen based on the `test` condition of `when`, not on whether the inner SQL fragment selects rows or produces a condition the author considers sufficient.

There are two ways to make this clear depending on the contract:

- Invalid ID input is rejected by the service before calling the mapper.
- The branch selection condition expresses the full applicability rule, if business logic genuinely wants to ignore an invalid ID.

Do not use deeply nested `if` structures to hide an undecided input policy.

## 12. Normalizing Input and Writing Context-Aware OGNL

### 12.1. Whitespace-Only Strings Differ from Empty Strings

The condition:

```xml
criteria.sku != null and criteria.sku != ''
```

does not exclude strings containing only whitespace. The service can normalize beforehand:

```java
private static String normalizeTerm(String value) {
    if (value == null) {
        return null;
    }
    String normalized = value.trim();
    return normalized.isEmpty() ? null : normalized;
}
```

Then apply it to SKU and name prefix per business rules. Do not arbitrarily alter meaningful whitespace in a code format if business rules disallow it.

The `LIKE` example uses `%` and `_` with SQL pattern semantics. If a "literal text prefix" is required even when users enter those symbols, an appropriate escape rule is needed; `#{...}` ensures value binding but does not disable `LIKE` wildcards on its own.

### 12.2. Parameter Names per @Param

The mapper names the object `criteria`, so expressions use `criteria.id`, `criteria.sku`. If the interface changes to `@Param("filter")`, corresponding OGNL expressions and placeholders must use `filter`.

Do not update `#{...}` alone while forgetting `test`, or vice versa. Both sides access the parameter data of the same mapper call.

### 12.3. Guarding Before Accessing Nullable Objects

The main example requires `criteria` to be non-NULL. If another mapper allows it to be NULL, conditions must guard the object before reading properties, for instance:

```xml
<when test="criteria != null and criteria.id != null">
    AND product_id = #{criteria.id}
</when>
```

Each branch and any outer `if` elements must also follow the chosen nullability contract. Guarding only one `when` does not protect other expressions.

### 12.4. Single-Character Strings and Special XML Characters

For single-character codes, note that OGNL can distinguish character literals from strings. You can write expressions using explicit strings:

```xml
<when test='"A".equals(criteria.sortBy)'>
    product_name ASC, product_id ASC
</when>
```

XML symbols must be represented validly. For example, `&lt;` for `<`; you can use `and` rather than writing raw `&&` inside an attribute and forgetting to escape it.

Keep types consistent in conditions: compare numeric IDs to NULL or numeric values, not to an empty string to test whether input was provided.

## 13. Choosing ORDER BY via Fixed SQL Fragments

Column names and sort keywords are not ordinary values that can be bound with a JDBC question mark. Writing:

```sql
ORDER BY ?
```

does not mean the driver will substitute the value as a column name to sort by as intended.

In the example, `sortBy` is only used to pick one pre-defined SQL fragment:

```text
PRICE_ASC  → unit_price ASC, product_id ASC
PRICE_DESC → unit_price DESC, product_id ASC
NAME_ASC   → product_name ASC, product_id ASC
other      → product_id DESC
```

There is no need to inject caller data directly into syntax with `${...}`. Search and pagination values remain bound with `#{...}`.

The default branch of `sortBy` is an API policy: unrecognized codes fall back to the default order. If the application wants to reject invalid codes, the service must check and fail before the mapper; `otherwise` on its own is not an invalid-input reporting mechanism.

The `product_id` column adds tie-breaking order when prices or names are equal, making pagination deterministic. `choose` does not invent a tie-breaker when primary sort values collide.

## 14. Calling the Mapper with a Clear Input Contract

The snippet below assumes `SqlSessionFactory sqlSessionFactory` is configured and the mapper is registered:

```java
ProductSearch criteria = new ProductSearch();
criteria.setId(null);
criteria.setSku(normalizeTerm("  SKU-B  "));
criteria.setNamePrefix(null);
criteria.setMinPrice(null);
criteria.setSortBy("PRICE_ASC");

int limit = 20;
int offset = 0;
if (limit < 1 || limit > 100 || offset < 0) {
    throw new IllegalArgumentException("Invalid pagination");
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    java.util.List<ProductView> products =
        mapper.search(1L, criteria, limit, offset);

    for (ProductView product : products) {
        System.out.println(product.getId() + ": " + product.getName());
    }
}
```

The `normalizeTerm` method from earlier sits in the same service class or an appropriate utility class when assembling the example. Tenant scope `1L` is practice data; in a real application it must come from an access context determined by the service.

The page limit of `100` is an illustrative choice, not a MyBatis default setting. Validation, branch selection, and result mapping are three separate responsibilities.

## 15. Scenario Matrix for Observing Behavior

| Notable Input | Search Branch | What to Observe |
|---|---|---|
| ID and SKU present | ID | SKU is not added as a second condition |
| Non-existent ID, valid SKU | ID | Does not automatically retry by SKU |
| No ID, SKU present | SKU | Tenant condition remains present |
| Name prefix only | Name | SQL `LIKE` generated with bound value |
| No search criteria | Default | Active products only, per example contract |
| ID and minPrice present | ID plus price filter | Independent `if` still applies |
| Whitespace-only SKU string | Per normalized data | Not confused with empty string before normalization |
| Unrecognized sortBy | Default order | Behavior differs from rejecting input |
| Two products with equal price | Matching sort branch | ID provides tie-breaking order |
| When otherwise omitted and no when true | No condition added from choose | Remaining common conditions determine scope |

When inspecting generated SQL, check the text fragments, parameter order, and business result together. A valid SQL statement that selects the wrong branch still violates the search contract.

Do not test each `when` only when it is the sole true condition. Combinations where multiple conditions are true simultaneously are what prove priority order works as intended.

## 16. Common Mistakes

| Symptom | Cause to Examine |
|---|---|
| Multiple criteria entered but only one takes effect | `choose` is correctly picking a single branch; verify if business logic wants independent `if`s |
| Specific branch never runs | A broader `when` earlier in order always evaluates to true first |
| No results returned yet otherwise does not run | Confusing parameter conditions with query results |
| Missing condition after a true when | Inner content may be empty or eliminated by a nested `if` |
| Property not found in test | `@Param` name or property path mismatch |
| Extra AND or invalid SQL clause | `choose` does not manage `WHERE`, connectors, or commas |
| OR branch widens data scope unexpectedly | Missing parentheses grouping with common conditions |
| Correct branch picked but result property is NULL | ResultMap or column alias is wrong, a separate result-mapping issue |
| Sort does not follow expected column | Column name bound as a value or fixed SQL fragment not selected |
| Inactive product appears when searching by ID | `active` condition is only in `otherwise`; review global contract |

The order of `when` branches is part of the business rule. Swapping two branches can change the SQL and returned data without editing the content of any individual condition.

## 17. Practice Exercises

Using the lesson's schema and mapper:

1. Send both ID 101 and SKU-B; determine which placeholders appear in the SQL and why product 101 is selected.
2. Change ID to a non-existent number while keeping SKU-A; explain why an empty result does not trigger the SKU branch.
3. Search for SKU-A in tenant 1 and then tenant 2; confirm common filters do not depend on the search branch.
4. Search by prefix "Sổ" with minPrice 50000; contrast the roles of `choose` and independent `if`.
5. Omit all search criteria to observe the default branch, then design a variant where `active` must hold across every branch.
6. Test each sort code plus an unrecognized code; contrast the default policy against an input-rejecting validation approach.
7. Analyze a `when` containing a nested `if` that yields empty content; propose clearer validation or branch-selection conditions.
8. Replace the search `choose` with independent `if` elements in a separate exercise run and compare behavior when multiple criteria have values.

A clear `choose` needs intentional priority order, branches that produce SQL in the right positions, and a well-defined default behavior. Combined with parameter binding, common filters, and consistent `resultMap`s, mappers can express diverse query strategies while keeping data contracts manageable.
