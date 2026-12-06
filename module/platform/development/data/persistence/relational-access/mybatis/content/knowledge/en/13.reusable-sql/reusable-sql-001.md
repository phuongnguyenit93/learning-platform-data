# Extracting Shared SQL Segments with sql

When multiple queries read the same set of columns or apply the same scope conditions, copying SQL manually easily leads to inconsistent versions. One query gets a soft-delete condition added while another misses it; a column name is updated in one place but left unchanged in another.

MyBatis provides the `<sql>` element to give a name to a shared SQL segment. Statements use that segment through `<include>`.

In the **Reusable SQL** chapter of the **MYBATIS** module, the goal is to reduce duplication that shares the same meaning while keeping the final SQL statement clear. Reuse is not just grouping text: each fragment needs a contract for aliases, parameters, delimiters, and result mapping.

## 1. Declaring a fragment with sql

For example, two queries both need the order columns:

```xml
<sql id="orderSummaryColumns">
    o.id AS order_id,
    o.order_number AS order_number,
    o.customer_id AS customer_id,
    o.total AS total
</sql>
```

`id="orderSummaryColumns"` names the SQL segment within the mapper's namespace.

This fragment is not yet a query:

- It has no `SELECT`.
- It has no `FROM`.
- It is not executed independently.
- It does not automatically map results into objects.
- It does not require a corresponding Java method in the Mapper interface.

It only provides a structural part for another statement to use.

### Composing a fragment with include

```xml
<select id="findById"
        resultMap="orderSummaryResult">
    SELECT
        <include refid="orderSummaryColumns"/>
    FROM orders o
    WHERE o.id = #{id}
</select>
```

In terms of SQL shape, the composed statement is equivalent to:

```sql
SELECT
    o.id AS order_id,
    o.order_number AS order_number,
    o.customer_id AS customer_id,
    o.total AS total
FROM orders o
WHERE o.id = ?
```

`<include>` does not create an extra database round-trip. It inserts the fragment's content into the statement that MyBatis is building.

## 2. Complete example: sharing columns and scope predicates

Suppose orders have a tenant and a soft-delete flag. Two read operations must both:

- Read only data for the current tenant.
- Exclude soft-deleted orders.
- Return the same summary structure.

### Result object

```java
public class OrderSummary {
    private Long id;
    private String orderNumber;
    private Long customerId;
    private BigDecimal total;

    // Standard getters and setters.
}
```

### Mapper Interface

```java
public interface OrderMapper {
    OrderSummary findVisibleById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );

    List<OrderSummary> findVisibleByCustomer(
        @Param("tenantId") long tenantId,
        @Param("customerId") long customerId
    );

    long countVisibleByCustomer(
        @Param("tenantId") long tenantId,
        @Param("customerId") long customerId
    );
}
```

### Mapper XML

```xml
<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderSummaryResult"
               type="com.example.order.OrderSummary">
        <id property="id" column="order_id"/>
        <result property="orderNumber" column="order_number"/>
        <result property="customerId" column="customer_id"/>
        <result property="total" column="total"/>
    </resultMap>

    <sql id="orderSummaryColumns">
        o.id AS order_id,
        o.order_number AS order_number,
        o.customer_id AS customer_id,
        o.total AS total
    </sql>

    <sql id="visibleOrderPredicates">
        o.tenant_id = #{tenantId}
        AND o.deleted = FALSE
    </sql>

    <select id="findVisibleById"
            resultMap="orderSummaryResult">
        SELECT
            <include refid="orderSummaryColumns"/>
        FROM orders o
        WHERE
            <include refid="visibleOrderPredicates"/>
            AND o.id = #{id}
    </select>

    <select id="findVisibleByCustomer"
            resultMap="orderSummaryResult">
        SELECT
            <include refid="orderSummaryColumns"/>
        FROM orders o
        WHERE
            <include refid="visibleOrderPredicates"/>
            AND o.customer_id = #{customerId}
        ORDER BY o.id
    </select>

    <select id="countVisibleByCustomer"
            resultType="long">
        SELECT COUNT(*)
        FROM orders o
        WHERE
            <include refid="visibleOrderPredicates"/>
            AND o.customer_id = #{customerId}
    </select>

</mapper>
```

The example uses the Boolean literal `FALSE`. If the schema or dialect represents the soft-delete flag with a different value, adjust the SQL to match the actual database.

There are two independent kinds of reuse here:

| Fragment | Where used | Key contract |
| --- | --- | --- |
| `orderSummaryColumns` | Two queries returning column lists | Must have table alias `o`; column labels must match the resultMap. |
| `visibleOrderPredicates` | Both read queries and the count query | Must have alias `o` and parameter `tenantId`; does not contain the WHERE keyword itself. |

The count query does not need the summary column list, but still needs the same scope predicates.

## 3. Distinguishing fragment, statement, and resultMap

Three elements often sit close together in a mapper but solve different problems:

| Element | Responsibility |
| --- | --- |
| `<sql>` | Defines a SQL segment that can be composed. |
| `<select>`, `<insert>`, `<update>`, `<delete>` | Defines an executable statement. |
| `<resultMap>` | Specifies how result columns map to object properties. |

Reusing a column list does not automatically create the corresponding result mapping. The statement still needs to choose an appropriate `resultMap` or `resultType`.

For example, if you change:

```sql
o.id AS order_id
```

to:

```sql
o.id AS id
```

while the resultMap still reads `order_id`, the SQL may run while the mapped result is no longer as expected.

Conversely, the same resultMap can be used by multiple statements as long as they return matching column labels. It does not require every one of those statements to use the same fragment.

Separating responsibilities this way helps pinpoint where changes are needed when the schema, dataset, or object shape changes.

## 4. Namespace and fragment naming

Inside a mapper:

```xml
<mapper namespace="com.example.order.OrderMapper">
    <sql id="orderSummaryColumns">
        ...
    </sql>
</mapper>
```

the full name of the fragment is tied to the namespace:

```text
com.example.order.OrderMapper.orderSummaryColumns
```

Within the same namespace, you can use the short name:

```xml
<include refid="orderSummaryColumns"/>
```

When referencing across namespaces, use the full name:

```xml
<include refid="com.example.persistence.OrderSql.orderSummaryColumns"/>
```

The Mapper XML containing the referenced fragment must be loaded into the same MyBatis configuration. Having a file exist in the repository does not automatically guarantee that the application has scanned or registered it.

### Names should express content

Names such as:

```text
orderSummaryColumns
visibleOrderPredicates
customerSearchPredicates
orderCustomerJoin
```

indicate what part the fragment provides.

Names like `commonSql` or `base` are usually insufficient for readers to predict whether `WHERE`, `JOIN`, `ORDER BY`, or only a column list is inside.

If a fragment contains a mandatory tenant condition, the name and usage should help readers recognize that. An important scope rule should not be hidden behind an overly generic name.

## 5. A fragment's contract

Before sharing a fragment, answer the following questions:

| Aspect | What must be agreed upon |
| --- | --- |
| Insertion point | Does it go after SELECT, after WHERE, inside ON, or elsewhere? |
| Keywords | Does the fragment contain SELECT, WHERE, AND, or ORDER BY? |
| Aliases | Does it require a fixed table alias? |
| Parameters | Which Java parameter names are required? |
| Delimiters | Are there leading or trailing commas or operators? |
| Results | Which column labels are produced? |
| Scope | Which conditions are mandatory for tenant, soft delete, or business rules? |
| Dialect | Is there database-dependent syntax or functions? |

You do not need to write a long document for every fragment. Clear names, consistent structure, and a short comment where special conditions apply are usually enough.

### Column lists should not have a trailing comma

```xml
<sql id="orderIdentityColumns">
    o.id AS order_id,
    o.order_number AS order_number
</sql>
```

If a caller needs to add columns:

```xml
SELECT
    <include refid="orderIdentityColumns"/>,
    o.total AS total
FROM orders o
```

The caller owns the comma joining the two parts.

If a fragment itself has a trailing comma and a caller uses it as the entire projection, the SQL can become:

```sql
SELECT o.id, o.order_number,
FROM orders o
```

Do not build a fragment that is only valid if the caller knows to clean up leftover punctuation.

### Predicates need a convention for leading operators

The fragment in the main example starts directly with an expression:

```xml
<sql id="visibleOrderPredicates">
    o.tenant_id = #{tenantId}
    AND o.deleted = FALSE
</sql>
```

The caller uses:

```xml
WHERE
    <include refid="visibleOrderPredicates"/>
    AND o.id = #{id}
```

Another convention is for fragments to contain predicates starting with `AND` and then be composed inside `<where>`. Both can work, but do not mix them without inspecting the final SQL.

`<include>` does not automatically add or remove joining operators.

## 6. Table aliases are part of the contract

The fragment:

```xml
<sql id="orderSummaryColumns">
    o.id AS order_id,
    o.order_number AS order_number,
    o.total AS total
</sql>
```

requires the caller to have alias `o`:

```xml
FROM orders o
```

If a caller uses:

```xml
FROM orders ord
```

and still includes the fragment as-is, the SQL may reference a non-existent alias `o`.

Extracting a fragment does not make it independent of table context. Aliases, JOINs, and column names must still make sense at the insertion point.

### Static configuration can be passed on include

For a clear alias need, you can declare:

```xml
<sql id="qualifiedOrderIdentityColumns">
    ${tableAlias}.id AS order_id,
    ${tableAlias}.order_number AS order_number
</sql>
```

The caller provides a fixed property:

```xml
SELECT
    <include refid="qualifiedOrderIdentityColumns">
        <property name="tableAlias" value="o"/>
    </include>
FROM orders o
```

Here `tableAlias` comes from application-controlled XML configuration when resolving the include. It is not a value taken from a request to be bound by JDBC.

Do not extend this technique to allow clients to arbitrarily send table names, column names, or SQL snippets. If using static properties, each caller must supply the right value according to the contract.

For most fragments within the same mapper, a fixed alias is clear enough. Only add alias configuration when it genuinely lets queries with different needs share the same content.

## 7. Distinguishing processing phases

A fragment can contain both static configuration and runtime parameters, but they are not processed for the same purpose.

| Phase | What happens |
| --- | --- |
| Building statements from mapper XML | MyBatis resolves includes and composes fragment content into the statement. |
| Building dynamic SQL for specific parameters | Elements like if, choose, foreach, or bind are evaluated against the parameter context. |
| JDBC preparation and execution | Values referenced with `#{...}` are bound to placeholders. |

Therefore:

```xml
<sql id="tenantPredicate">
    o.tenant_id = #{tenantId}
</sql>
```

does not "capture" a request's tenant at application startup. The predicate content is composed into the statement, while the `tenantId` value is supplied for each execution.

Similarly, `<include>` is not a SQL function call at runtime and is not a subquery executed independently by the database.

The fact that a statement may wait to resolve a reference to another mapper during configuration loading does not change this model: verify that all statements build successfully before considering the configuration valid.

## 8. Fragments can contain dynamic SQL

A shared segment does not have to contain only static text.

Suppose search methods all use parameter `@Param("query") OrderSearch query`, with `status` and `minTotal` as optional properties:

```xml
<sql id="optionalOrderSearchPredicates">
    <if test="query != null and query.status != null">
        AND o.status = #{query.status}
    </if>

    <if test="query != null and query.minTotal != null">
        AND o.total >= #{query.minTotal}
    </if>
</sql>
```

Caller:

```xml
SELECT
    <include refid="orderSummaryColumns"/>
FROM orders o
<where>
    o.tenant_id = #{tenantId}
    AND o.deleted = FALSE

    <include refid="optionalOrderSearchPredicates"/>
</where>
ORDER BY o.id
```

After the include is resolved, the `<if>` elements still participate in dynamic SQL generation using the parameters of the current call.

This also creates a parameter contract:

- The caller must supply `tenantId`.
- If the fragment uses the name `query`, the caller cannot rename it to `filter` in the signature and keep the XML unchanged.
- Properties `query.status` and `query.minTotal` must match the actual object.

Do not include a fragment from another mapper merely because the text looks similar if the two sides have different parameter models.

### Keep mandatory conditions explicit

In the example, the tenant condition is not inside an `<if>` that could be skipped. Even if all optional filters are absent, the tenant scope remains.

Reusing predicates helps avoid omitting rules, but it does not protect on its own if a caller forgets to include it or uses the fragment in the wrong place. Testing the statements that use it is still necessary.

## 9. Sharing predicates between data and count queries

A paginated screen typically has two statements:

1. The data query.
2. The total record count query.

If two statements duplicate filters, they can drift apart after a change. A predicate fragment helps share the part that genuinely has the same meaning.

However, do not share `ORDER BY`, `LIMIT`, or `OFFSET` just to make the two queries look alike. The count query usually does not need those parts.

Also be careful with JOINs:

```sql
SELECT ...
FROM orders o
JOIN order_items i ON i.order_id = o.id
```

An order with multiple line items produces multiple joined rows. `COUNT(*)` does not automatically mean the number of distinct orders.

Sharing a WHERE fragment does not prove that the count query and the data query have the same counting unit. You must consider JOIN, DISTINCT, GROUP BY, and the entity the use case actually needs to count.

A fragment should share a rule that already has the same semantics, not mask differences between the two kinds of queries.

## 10. Choosing the right fragment size

### Parts usually worth extracting

- A projection with consistent column labels for the same result shape.
- A group of predicates sharing the same scope policy.
- A JOIN used in multiple places with the same alias and the same meaning.
- A group of search filters with the same parameter model.

### Signs of splitting too small

```xml
<sql id="selectKeyword">SELECT</sql>
<sql id="fromOrders">FROM orders o</sql>
```

If you have to open multiple fragments just to read a short SQL query, the level of reuse may be hurting query readability.

A fragment should have a single, sufficiently clear responsibility. Do not create `everythingForOrder` containing projection, JOIN, WHERE, and ORDER BY, forcing every caller to take that entire structure.

### Avoid overly configurable designs

A fragment with a long list of properties to toggle columns, JOINs, statuses, and sorting can become its own hard-to-follow query language.

When statements already have different goals, writing two clear SQL queries and sharing only the small parts with identical meaning is usually easier to maintain.

Includes can be nested to compose fragments, but keep the nesting depth shallow, avoid circular references, and use full names when crossing namespaces so dependencies remain clear.

## 11. Changing a fragment affects all call sites

Suppose you add:

```sql
AND o.archived = FALSE
```

to the `visibleOrderPredicates` fragment.

Every statement including that fragment gets the additional condition. This is helpful if it is truly a shared policy change. But if an admin query needs to see archived orders as well, it no longer fits this fragment.

Before making a change, identify:

- Which statements use the fragment?
- Do they truly share the new contract?
- Are count results, returned data, and mappings affected?
- Is any query using the fragment in a different JOIN context?
- Does it add a required parameter that a caller does not yet pass?

Adding a column to a shared projection can also increase the amount of data read across all call sites. Do not assume reuse always makes queries faster.

Fragments help manage SQL code. They do not create an independent cache, do not materialize data, and do not make the database do less work on their own. Performance still depends on the final SQL, indexes, data size, and execution plan.

## 12. Verifying after extracting a fragment

A refactoring aimed only at organizing code usually needs to preserve statement behavior as before:

1. The projection still has all required columns and column labels.
2. Mandatory and optional conditions still appear as expected.
3. Bound values and placeholder order are correct.
4. Mapped results are unchanged.
5. The SQL executes on the target database.

You can inspect the final SQL through logs or `BoundSql`:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

MappedStatement statement = configuration.getMappedStatement(
    "com.example.order.OrderMapper.findVisibleById"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 7L);
parameters.put("id", 100L);

BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();
List<ParameterMapping> mappings =
    boundSql.getParameterMappings();
```

The observed SQL no longer has `<include>` boundaries; it is the composed statement ready for further processing. When troubleshooting, trace back from the calling statement to the fragment and its contracts.

`BoundSql` does not prove that the SQL is accepted by the database or that the resultMap reads the right column labels. Integration tests still need to cover critical statements.

For fragments containing dynamic SQL, test the no-filter case, each individual filter, and meaningful combinations. For tenant or soft-delete predicates, include out-of-scope data to confirm it is not returned.

## 13. Common pitfalls

| Symptom | Cause to check |
| --- | --- |
| Fragment not found | Wrong refid, wrong namespace, or the mapper containing the fragment is not loaded. |
| SQL references a non-existent alias | Caller uses an alias different from the fragment's contract. |
| SQL has an extra comma | Both fragment and caller manage the joining comma. |
| SQL has WHERE WHERE or WHERE AND | Inconsistency over whether the fragment includes a leading keyword or operator. |
| Parameter not found | Caller uses a different `@Param` name than the fragment requires. |
| SQL runs but result properties are wrong | Column labels changed or do not match the resultMap. |
| Count query diverges from data | Filters, JOINs, or counting units are not actually equivalent. |
| One change alters results across multiple endpoints | Fragment is used across contracts that are not fully identical. |
| Final SQL is hard to understand | Fragment is too small, too deeply nested, or overly configurable. |

`<sql>` works best when a repeated segment has stable content and meaning. Clear naming, consistent alias and parameter contracts, and verifying the composed SQL enable reuse while maintaining full control over SQL in MyBatis.
