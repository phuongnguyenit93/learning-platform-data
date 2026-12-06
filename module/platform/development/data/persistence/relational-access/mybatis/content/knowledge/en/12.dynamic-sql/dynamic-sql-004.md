# Handling the WHERE Prefix and Leading Operators with where

When a query has multiple optional filters, the problem is not just deciding which conditions appear. The mapper must also produce a valid `WHERE` clause for every combination: no conditions, only a middle condition, or multiple conditions at once.

MyBatis's `<where>` element solves two structural tasks:

1. Add the `WHERE` keyword only when the actually generated body content is non-empty.
2. Strip an appropriate leading `AND` or `OR` operator at the start of that content.

In the **Dynamic SQL** chapter of the **MYBATIS** module, this tool lets authors assemble SQL deliberately from Java parameters without manually tracking "the first condition". However, `<where>` does not validate the correctness of the overall SQL expression and does not decide whether omitting all filters is acceptable to business logic.

## 1. Why Using Only if Easily Produces Broken SQL

Suppose a Mapper method receives a filter:

```java
public interface OrderMapper {
    List<OrderRow> find(@Param("query") OrderSearch query);
}
```

`OrderSearch` is a JavaBean with optional properties:

```java
public class OrderSearch {
    private String status;
    private Long customerId;
    private BigDecimal minTotal;

    // Standard getters and setters.
}
```

An error-prone way to write this is placing a fixed `WHERE` and then adding conditions:

```xml
SELECT id, status, customer_id, total
FROM orders
WHERE
<if test="query != null and query.status != null">
    status = #{query.status}
</if>
<if test="query != null and query.customerId != null">
    AND customer_id = #{query.customerId}
</if>
```

This snippet is only valid for certain combinations.

| Input Filters | SQL Likely Generated | Issue |
| --- | --- | --- |
| `status` present, `customerId` present | `WHERE status = ? AND customer_id = ?` | Valid. |
| `status` present, `customerId` absent | `WHERE status = ?` | Valid. |
| `status` absent, `customerId` present | `WHERE AND customer_id = ?` | Leading operator left over. |
| Both absent | `WHERE` | Missing conditional expression. |

If you try to fix it by making the second condition decide for itself whether `AND` is needed, each new condition must know which conditions appeared before it. The mapper quickly becomes hard to read.

`<where>` lets each branch declare a condition starting with `AND`, while the enclosing element handles the leading operator.

## 2. Standard Usage with where

```xml
<select id="find" resultType="com.example.order.OrderRow">
    SELECT id,
           status,
           customer_id AS customerId,
           total
    FROM orders
    <where>
        <if test="query != null and query.status != null">
            AND status = #{query.status}
        </if>
        <if test="query != null and query.customerId != null">
            AND customer_id = #{query.customerId}
        </if>
        <if test="query != null and query.minTotal != null">
            AND total >= #{query.minTotal}
        </if>
    </where>
    ORDER BY id
</select>
```

Each independent branch answers two questions:

- Should the condition be included?
- If so, what is the SQL expression for the condition?

No branch needs to know whether it is the first or third condition.

For example, if only `customerId=42` is provided, the content produced by the child elements looks like:

```sql
AND customer_id = ?
```

`<where>` strips the leading `AND` and adds the prefix:

```sql
WHERE customer_id = ?
```

If all three filters are provided:

```sql
WHERE status = ?
  AND customer_id = ?
  AND total >= ?
```

If no filters are provided, `<where>` omits the `WHERE` keyword:

```sql
SELECT id, status, customer_id AS customerId, total
FROM orders
ORDER BY id
```

The final SQL is syntactically valid, though it may read all rows. That must be evaluated separately against the search method's contract.

## 3. Step-by-Step Processing Mechanism

You can picture `<where>` processing its body as follows:

```text
Child elements (if, choose, foreach...) generate content
                    |
                    v
       Concatenate content in declaration order
                    |
                    v
         Trim leading and trailing whitespace
                    |
                    v
       If empty: do not emit WHERE clause
                    |
               If non-empty
                    v
  Strip a recognized leading AND/OR prefix if present
                    |
                    v
                Prepend WHERE
```

The key point is that `<where>` processes **the final content produced by its child elements**, not how many `<if>` elements are declared in the XML.

Therefore, an `<if>` declared in XML whose condition evaluates to false does not cause `WHERE` to appear.

### Static Content Counts Too

```xml
<where>
    deleted = FALSE
    <if test="query != null and query.status != null">
        AND status = #{query.status}
    </if>
</where>
```

The condition `deleted = FALSE` is always present, so `WHERE` is always generated:

```sql
WHERE deleted = FALSE
```

When status is present:

```sql
WHERE deleted = FALSE
  AND status = ?
```

The first condition is not required to begin with `AND`. However, writing optional branches with a leading `AND` is a convenient convention because branches can be added, removed, or reordered without editing operators in other branches.

## 4. What Does where Remove and What Does It Keep?

`<where>` is a rule-based text prefix handler. It is not a full SQL grammar parser.

### 4.1. Strips Leading Operator, Keeps Middle Operators

```xml
<where>
    AND status = #{status}
    AND total >= #{minTotal}
</where>
```

Produces:

```sql
WHERE status = ?
  AND total >= ?
```

Only the leading `AND` is stripped. The `AND` between the two conditions is kept because it is a necessary part of the SQL expression.

### 4.2. Leading OR Is Also Handled

```xml
<where>
    <if test="status != null">
        OR status = #{status}
    </if>
    <if test="customerId != null">
        OR customer_id = #{customerId}
    </if>
</where>
```

This example assumes the Mapper names the parameters `status` and `customerId`. If both branches appear, the result is:

```sql
WHERE status = ?
   OR customer_id = ?
```

Use `OR` only when that is genuinely the desired logical relationship. The fact that `<where>` can strip a leading `OR` does not mean `AND` can be replaced with `OR` arbitrarily.

### 4.3. Whitespace After the Operator Matters

A readable and proper style is:

```xml
<where>
    <if test="status != null">
        AND status = #{status}
    </if>
</where>
```

`<where>` recognizes common prefix forms such as `AND `, `OR `, along with variants that have a newline or tab after the operator. Keyword matching is case-insensitive.

Avoid writing the operator directly adjacent to what follows:

```xml
<where>
    <if test="status != null">
        AND(status = #{status})
    </if>
</where>
```

The form `AND(` is not an `AND` prefix with trailing whitespace under `<where>`'s standard handling rules. It may be left intact, producing `WHERE AND(...)`.

Write:

```xml
<where>
    <if test="status != null">
        AND (status = #{status})
    </if>
</where>
```

Also place clear whitespace between SQL fragments. `<where>` does not fix every case of malformed token concatenation inside the body.

### 4.4. Does Not Handle Trailing Dangling Operators

The following remains invalid:

```xml
<where>
    <if test="status != null">
        status = #{status} AND
    </if>
</where>
```

If the branch appears, the result is still:

```sql
WHERE status = ? AND
```

`<where>` does not trim a trailing `AND`. This is why the operator should be placed at the start of each optional condition:

```xml
<if test="status != null">
    AND status = #{status}
</if>
```

### 4.5. Does Not Remove Multiple Consecutive Mistyped Operators

```xml
<where>
    AND OR status = #{status}
</where>
```

Do not expect this element to "clean it up" into a valid expression. Stripping one leading prefix can still leave another leading operator behind.

Each branch must produce a valid SQL fragment under the chosen convention. `<where>` only assists in assembling those fragments.

### 4.6. Does Not Remove a WHERE Keyword Written Inside the Body

```xml
<where>
    WHERE status = #{status}
</where>
```

This form can produce:

```sql
WHERE WHERE status = ?
```

Likewise, do not write an outer `WHERE` and then add an inner `<where>`:

```xml
FROM orders
WHERE
<where>
    AND status = #{status}
</where>
```

Choose only one place responsible for generating the `WHERE` keyword.

## 5. Comments Can Affect the Recognized Prefix

Consider an SQL comment at the start of the body:

```xml
<where>
    /* optional filters */
    <if test="status != null">
        AND status = #{status}
    </if>
</where>
```

The leading text is `/* optional filters */`, not `AND`. `<where>` does not parse SQL comments to find an operator positioned after them. When the branch appears, the result can be:

```sql
WHERE /* optional filters */ AND status = ?
```

This statement is invalid because a leading `AND` remains after the comment.

If no branches appear, the SQL comment is still non-empty text. `WHERE` may be added even though there is no actual conditional expression.

When you only want to comment the mapper without putting comments into the SQL, use XML comments:

```xml
<where>
    <!-- Optional status filter -->
    <if test="status != null">
        AND status = #{status}
    </if>
</where>
```

XML comments do not become SQL fragments like `/* ... */`. If you need to put comments or hints into SQL, place them where database syntax permits and inspect the final SQL statement rather than relying on `<where>` to skip over them.

## 6. where Does Not Fix AND and OR Precedence

A query can be syntactically valid yet have the wrong data scope:

```xml
<where>
    tenant_id = #{tenantId}
    <if test="query != null and query.keywordPattern != null">
        AND order_number LIKE #{query.keywordPattern}
        OR customer_note LIKE #{query.keywordPattern}
    </if>
</where>
```

This example assumes the filter has an additional `keywordPattern` property containing a pre-built search pattern.

Generated SQL:

```sql
WHERE tenant_id = ?
  AND order_number LIKE ?
   OR customer_note LIKE ?
```

Because `AND` has higher precedence than `OR`, the meaning is equivalent to:

```sql
WHERE (tenant_id = ? AND order_number LIKE ?)
   OR customer_note LIKE ?
```

The `customer_note LIKE ?` branch can match rows outside the intended tenant.

You must group the search conditions:

```xml
<where>
    tenant_id = #{tenantId}
    <if test="query != null and query.keywordPattern != null">
        AND (
            order_number LIKE #{query.keywordPattern}
            OR customer_note LIKE #{query.keywordPattern}
        )
    </if>
</where>
```

The result has the structure:

```sql
WHERE tenant_id = ?
  AND (
      order_number LIKE ?
      OR customer_note LIKE ?
  )
```

`<where>` only helps make the opening valid. Parentheses and expression semantics remain the responsibility of the SQL author.

Do not nest another `<where>` to group conditions in parentheses. `<where>` generates a `WHERE` clause, whereas an inner group needs a Boolean expression, not another `WHERE` keyword.

## 7. Keeping Mandatory Conditions Outside Optional Branches

In a multi-tenant system, a mapper can be declared:

```java
List<OrderRow> findForTenant(
    @Param("tenantId") long tenantId,
    @Param("query") OrderSearch query
);
```

Mapper:

```xml
<select id="findForTenant"
        resultType="com.example.order.OrderRow">
    SELECT id,
           status,
           customer_id AS customerId,
           total
    FROM orders
    <where>
        tenant_id = #{tenantId}

        <if test="query != null and query.status != null">
            AND status = #{query.status}
        </if>

        <if test="query != null and query.customerId != null">
            AND customer_id = #{query.customerId}
        </if>

        <if test="query != null and query.minTotal != null">
            AND total >= #{query.minTotal}
        </if>
    </where>
    ORDER BY id
</select>
```

Even when `query` is `null`, the `WHERE` clause still retains the tenant condition:

```sql
WHERE tenant_id = ?
```

`tenantId` must be determined and validated according to the application's access context. An arbitrary tenant value sent in a request must not be treated as sufficient proof of access permission.

Conversely, writing the following risks widening scope when a parameter is missing:

```xml
<where>
    <if test="tenantId != null">
        AND tenant_id = #{tenantId}
    </if>
</where>
```

If the contract requires a mandatory tenant, reject inputs missing a tenant and keep the tenant predicate as a mandatory part of the SQL. Do not use the absence of a mandatory filter to fall back to a broader query.

## 8. Empty Lists and the Meaning of Omitting a Condition

When using `<foreach>`, the enclosing condition often looks like:

```xml
<where>
    tenant_id = #{tenantId}

    <if test="ids != null and !ids.isEmpty()">
        AND id IN
        <foreach collection="ids"
                 item="id"
                 open="("
                 separator=","
                 close=")">
            #{id}
        </foreach>
    </if>
</where>
```

If `ids` is empty, the `IN` clause is omitted and the query still filters by tenant.

This can be right when the ID list is only an optional filter. However, if `ids` is the list of orders allowed to be accessed, an empty list must mean no rows may be returned. Dropping the condition would violate business logic.

An option that clearly expresses the mandatory contract is:

```xml
<where>
    tenant_id = #{tenantId}

    <choose>
        <when test="ids != null and !ids.isEmpty()">
            AND id IN
            <foreach collection="ids"
                     item="id"
                     open="("
                     separator=","
                     close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
</where>
```

The application can also return an empty list from the service without calling the Mapper, if that fits the workflow.

`<where>` only sees the SQL content produced by branches. It does not know whether an empty list should mean "do not filter" or "no results".

## 9. Caution with Dynamic UPDATE and DELETE

`<where>` can appear in update or delete statements, but it does not guarantee those statements always have a condition.

Problematic example:

```xml
<delete id="deleteOrders">
    DELETE FROM orders
    <where>
        <if test="customerId != null">
            AND customer_id = #{customerId}
        </if>
    </where>
</delete>
```

If `customerId` is `null`, the SQL becomes:

```sql
DELETE FROM orders
```

`<where>` did its job: it did not generate an empty clause. However, the delete scope expanded to the entire table.

For operations intended to target a single order, the contract should require an explicit ID and tenant scope:

```java
int deleteById(
    @Param("tenantId") long tenantId,
    @Param("id") long id
);
```

```xml
<delete id="deleteById">
    DELETE FROM orders
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</delete>
```

When all conditions are mandatory, a static `WHERE` can be clearer. For `UPDATE`, using `<set>` to assemble columns does not replace the need to control the `WHERE` clause.

The affected row count can be used to verify the operation's business expectation—for example, a delete by ID is expected to affect at most one row.

## 10. Comparison with WHERE 1 = 1 and trim

### WHERE 1 = 1

Another option is:

```xml
WHERE 1 = 1
<if test="status != null">
    AND status = #{status}
</if>
```

This keeps the `WHERE` clause valid when appending conditions with `AND`. It is not wrong just for having `1 = 1`, though the author accepts a baseline predicate that carries no filtering information.

`<where>` directly expresses that the clause exists only when there is content:

```xml
<where>
    <if test="status != null">
        AND status = #{status}
    </if>
</where>
```

Neither approach prevents a broad query on its own when filters are missing. Pick one consistent convention; do not combine an outer `WHERE 1 = 1` with an inner `<where>` that emits another `WHERE`.

### trim

`<where>` is a specialized element in MyBatis's prefix and suffix handling family. When different rules are needed, `<trim>` can be used.

A common example expressing a similar idea:

```xml
<trim prefix="WHERE" prefixOverrides="AND |OR ">
    <if test="status != null">
        AND status = #{status}
    </if>
</trim>
```

In `prefixOverrides`, `|` separates prefixes and whitespace is a significant part of the rule. The custom snippet above lists prefixes with a space; do not assume it covers every whitespace variant that `<where>` already handles out of the box.

For the standard need of adding `WHERE` and stripping a leading operator, preferring `<where>` helps readers recognize the intent faster. Use `<trim>` when you genuinely need to customize the behavior.

## 11. Verifying Generated SQL Across Parameter Combinations

Do not test only the case with all filters populated. Leading-operator errors typically show up when the first condition is omitted.

For the order search mapper, the important cases are:

| Parameters | What to Verify |
| --- | --- |
| No filters | No empty `WHERE`; broad query behavior fits contract. |
| `status` only | No `WHERE AND`. |
| `customerId` only | Middle branch still becomes a valid first condition. |
| `minTotal=0` only | Zero-value condition is preserved when it is a valid filter. |
| All three filters | Conditions joined by `AND`, parameters in right order. |
| Tenant present, no optional filters | Tenant condition remains. |
| Group using `OR` | Parentheses preserve scope with mandatory conditions. |
| Empty ID list | Results match the defined semantics. |

You can observe SQL and parameters via MyBatis logging or a JDBC recording tool in the test environment. When you need to inspect generated dynamic SQL before execution, you can use `BoundSql`:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

MappedStatement statement = configuration.getMappedStatement(
    "com.example.order.OrderMapper.find"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("query", query);

BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();
List<ParameterMapping> mappings =
    boundSql.getParameterMappings();
```

The Map in the example reflects the `query` name referenced in XML. If inspecting a mapper with multiple parameters, supply all names used by the statement.

`BoundSql` helps inspect SQL shape and placeholder mappings; it does not prove the statement is accepted by the database or returns accurate data. Key cases still need to be verified against the application's database.

When comparing SQL strings in tests, you can normalize insignificant whitespace to avoid depending on line breaks. Do not strip or alter SQL tokens to the extent of hiding a structural error.

## 12. Limitations to Keep in Mind When Reading Mappers

`<where>` does not do the following:

- Validate that the SQL expression inside each branch is valid.
- Add parentheses for `AND` and `OR` groups.
- Move a condition from `WHERE` to `JOIN ... ON` or `HAVING`.
- Protect data scope when mandatory filters are omitted.
- Prevent SQL injection if the author injects untrusted data with `${...}`.
- Fix wrong property names or invalid OGNL expressions automatically.

Search values should still be passed through `#{...}` so MyBatis maps and binds JDBC parameters. Table structures, columns, and SQL fragments must remain controlled by the mapper.

When a query is wrong, separate three layers of responsibility:

1. OGNL expressions decide which branches appear.
2. `<where>` handles the opening clause and an appropriate leading operator.
3. SQL and business design determine the final dataset and meaning.

Keeping these three layers distinct makes mappers shorter: each branch produces a deliberate predicate, `<where>` manages the opening, and the service plus mandatory conditions preserve the scope of the use case.
