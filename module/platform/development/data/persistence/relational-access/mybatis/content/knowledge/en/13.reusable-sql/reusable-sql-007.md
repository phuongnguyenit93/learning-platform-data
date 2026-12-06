# Referencing SQL Segments Across Namespaces

A shared SQL segment does not have to be used only inside the mapper that declares it. MyBatis allows a statement to include a fragment belonging to another namespace using the fragment's full name.

For example:

```xml
<include refid="com.example.order.sql.OrderFragments.summaryColumns"/>
```

This mechanism is useful when multiple mappers need a projection or predicate group with the same meaning. However, namespaces only identify resources in the MyBatis configuration; they do not automatically resolve differences in table aliases, parameter names, or result mappings.

In the **Reusable SQL** chapter of the **MYBATIS** module, the goal is to organize dependencies between mappers clearly so SQL reuse does not sacrifice control over the final query.

## 1. Full name of a fragment

A mapper declares:

```xml
<mapper namespace="com.example.order.sql.OrderFragments">

    <sql id="summaryColumns">
        o.id AS order_id,
        o.order_number AS order_number,
        o.total AS total
    </sql>

</mapper>
```

The full name of the fragment is:

```text
com.example.order.sql.OrderFragments.summaryColumns
```

It is formed from:

```text
namespace + "." + sql id
```

A caller in another namespace uses:

```xml
<include refid="com.example.order.sql.OrderFragments.summaryColumns"/>
```

`refid` is not:

- A path to an XML file.
- A table or schema name in the database.
- A Java method call.
- An endpoint to another service.

MyBatis looks up the fragment registered in the configuration and composes its content into the statement.

### Short names and full names

Inside a mapper building a statement, a short reference like:

```xml
<include refid="summaryColumns"/>
```

is interpreted within that mapper's current namespace. It does not mean "find a fragment with the same name in any XML file."

When crossing namespaces, write the full name. Having only a single fragment with a short name at one point in time is not a good contract to depend on.

## 2. Example: one declaration, two consuming mappers

Suppose we have:

- `OrderFragments`: contains shared projection and predicates.
- `OrderReadMapper`: reads a single order's information.
- `OrderReportMapper`: counts orders for a customer.

Dependency relationship:

```mermaid
flowchart LR
    R[OrderReadMapper] --> F[OrderFragments]
    P[OrderReportMapper] --> F
```

The arrows represent SQL configuration dependencies, not an extra query call.

### Mapper containing fragments

Core content of the shared XML:

```xml
<mapper namespace="com.example.order.sql.OrderFragments">

    <sql id="summaryColumns">
        o.id AS order_id,
        o.order_number AS order_number,
        o.total AS total
    </sql>

    <sql id="tenantPredicate">
        o.tenant_id = #{tenantId}
    </sql>

    <sql id="visiblePredicates">
        <include refid="com.example.order.sql.OrderFragments.tenantPredicate"/>
        AND o.deleted = FALSE
    </sql>

</mapper>
```

The example uses fixed table alias `o` and a Boolean soft-delete flag. If the database represents the flag with numbers or characters, adjust the SQL literal to match the actual schema.

The `visiblePredicates` fragment includes another fragment using its full name. This is an important convention for fragments used across namespaces.

### Order read mapper

```java
public interface OrderReadMapper {
    OrderSummary findVisibleById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

`OrderSummary` is a JavaBean with properties `id`, `orderNumber`, and `total`.

```xml
<mapper namespace="com.example.order.OrderReadMapper">

    <resultMap id="summaryResult"
               type="com.example.order.OrderSummary">
        <id property="id" column="order_id"/>
        <result property="orderNumber" column="order_number"/>
        <result property="total" column="total"/>
    </resultMap>

    <select id="findVisibleById"
            resultMap="summaryResult">
        SELECT
            <include refid="com.example.order.sql.OrderFragments.summaryColumns"/>
        FROM orders o
        WHERE
            <include refid="com.example.order.sql.OrderFragments.visiblePredicates"/>
            AND o.id = #{id}
    </select>

</mapper>
```

### Report mapper

```java
public interface OrderReportMapper {
    long countVisibleByCustomer(
        @Param("tenantId") long tenantId,
        @Param("customerId") long customerId
    );
}
```

```xml
<mapper namespace="com.example.order.report.OrderReportMapper">

    <select id="countVisibleByCustomer"
            resultType="long">
        SELECT COUNT(*)
        FROM orders o
        WHERE
            <include refid="com.example.order.sql.OrderFragments.visiblePredicates"/>
            AND o.customer_id = #{customerId}
    </select>

</mapper>
```

The two consuming mappers do not need to call each other. Both use content from the namespace containing the fragments.

## 3. The final SQL is still the caller's statement

For `findVisibleById`, the composed SQL has the form:

```sql
SELECT
    o.id AS order_id,
    o.order_number AS order_number,
    o.total AS total
FROM orders o
WHERE o.tenant_id = ?
  AND o.deleted = FALSE
  AND o.id = ?
```

For `countVisibleByCustomer`:

```sql
SELECT COUNT(*)
FROM orders o
WHERE o.tenant_id = ?
  AND o.deleted = FALSE
  AND o.customer_id = ?
```

The shared fragment does not create a separate SELECT query. `tenantId` in the fragment is read from the **calling statement's** parameters, not from a Mapper object of the namespace that declared the fragment.

Therefore:

- Execution count does not increase just from using a cross-namespace include.
- The statement retains its own ID and execution settings.
- The resultMap is still chosen by the statement.
- The transaction remains the transaction of the calling statement's flow.
- Include does not automatically share caches between the two namespaces.

If reference caching or resultMap reuse is needed, those are separate mechanisms, not automatic side effects of SQL includes.

## 4. The XMLs must exist in the same Configuration

A full reference only succeeds when the fragment is loaded into the MyBatis configuration that the statement uses.

With plain MyBatis configuration, resources can be registered:

```xml
<mappers>
    <mapper resource="mappers/sql/OrderFragments.xml"/>
    <mapper resource="mappers/OrderReadMapper.xml"/>
    <mapper resource="mappers/OrderReportMapper.xml"/>
</mappers>
```

The paths above are examples of classpath resource locations. The XML declarations and DTDs of the files must conform to valid MyBatis mapper and configuration structures for the project.

When integrating Spring or Spring Boot, ensure the mapper resource configuration actually includes the shared XML. Scanning Mapper interfaces does not mean every supporting XML in an arbitrary directory has been loaded.

### Does an XML containing only fragments need a Java interface?

A namespace is a configuration identifier. An XML containing only `<sql>` does not require an empty Java interface creating methods that are never called.

You can use a meaningful namespace such as:

```text
com.example.order.sql.OrderFragments
```

and register the XML directly via the appropriate resource-loading mechanism.

If the namespace belongs to a mapper with callable Java methods, keep the namespace and corresponding interface aligned according to the project's Mapper integration approach.

### Two SqlSessionFactories do not automatically share fragments

If an application has two `SqlSessionFactory` instances with two distinct `Configuration` objects, a fragment loaded in configuration A does not automatically appear in configuration B.

Resources must be registered in each configuration that needs them. Identical namespace names do not create a global fragment repository for the entire process.

## 5. Load order and unresolved references

When a statement is read before the fragment it references, MyBatis has a mechanism to reprocess incomplete components during configuration building.

That does not mean loading the target fragment can be skipped. All dependencies must be supplied and resolved before the statement can be considered usable.

A good verification process should:

1. Load the full expected set of mappers.
2. Require the configuration to resolve critical statements.
3. Build SQL for the paths in use.
4. Detect missing references before serving live requests.

Do not merely sort files alphabetically and assume the problem is solved. If the scan path does not pick up the shared XML, renaming files does not fix the root cause.

Similarly, an application having just started does not prove every unused statement has been thoroughly checked under the current integration setup.

## 6. Nested includes: use full names for inner dependencies too

This is an easy mistake when moving a fragment from one mapper into a shared namespace.

Suppose the shared fragment has:

```xml
<sql id="visiblePredicates">
    <include refid="tenantPredicate"/>
    AND o.deleted = FALSE
</sql>
```

When this fragment is composed into a statement in another namespace, do not rely on the assumption that every short inner refid will always automatically fall back to the namespace of the file declaring the fragment.

A clearer and more stable approach:

```xml
<sql id="visiblePredicates">
    <include refid="com.example.order.sql.OrderFragments.tenantPredicate"/>
    AND o.deleted = FALSE
</sql>
```

Practical rules:

- Internal includes within a single simple mapper can use short names.
- Fragments exported for multi-namespace use should use full names for nested dependencies.
- When moving a fragment, review both direct includes and includes inside it.
- Do not create circular references between fragments.

A one-way dependency structure is usually easier to read:

```text
Business mapper
      |
      v
Domain-level fragment
      |
      v
Small base fragment, if truly needed
```

Avoid having shared mappers depend back on business mappers to pull in extra SQL pieces. Circular relationships make loading, editing, and impact analysis harder.

## 7. Namespaces do not resolve alias contracts

The fragment:

```xml
<sql id="summaryColumns">
    o.id AS order_id,
    o.order_number AS order_number
</sql>
```

requires the caller to have alias `o`.

The following caller does not match:

```xml
SELECT
    <include refid="com.example.order.sql.OrderFragments.summaryColumns"/>
FROM orders ord
```

The refid may be completely right, yet the final SQL still uses `o.id` while the table is aliased `ord`.

Two common options:

1. Standardize the alias for the fragment group and its callers.
2. Use a static include property when alias configuration is genuinely needed.

Example of the second option:

```xml
<sql id="qualifiedIdentityColumns">
    ${tableAlias}.id AS order_id,
    ${tableAlias}.order_number AS order_number
</sql>
```

```xml
SELECT
    <include refid="com.example.order.sql.OrderFragments.qualifiedIdentityColumns">
        <property name="tableAlias" value="ord"/>
    </include>
FROM orders ord
```

The `tableAlias` property here comes from application-controlled XML during include resolution. It is not an arbitrary table name or alias taken from a request.

Do not use structural parameterization to try to turn a fragment with multiple distinct semantics into an "anywhere-usable" SQL snippet.

## 8. Runtime parameters remain the caller's responsibility

If a fragment has:

```xml
o.tenant_id = #{tenantId}
```

then every consuming statement must provide a parameter named `tenantId`.

If a mapper declares:

```java
OrderSummary findVisibleById(
    @Param("tenant") long tenantId,
    @Param("id") long id
);
```

while the fragment requires `#{tenantId}`, the contract is mismatched. The Java variable name `tenantId` does not compensate for the name set via `@Param("tenant")`.

Similarly, a dynamic SQL fragment using:

```xml
<if test="query != null and query.status != null">
    AND o.status = #{query.status}
</if>
```

requires the caller to have a parameter structure containing `query` and a matching `status` property.

If another mapper uses `@Param("filter")`, you cannot include the fragment and expect MyBatis to automatically translate `query` into `filter`.

For shared fragments, standardize on a small, clear parameter model. If two callers have semantically different inputs, duplicating a short predicate can make more sense than building an overly complex name-translation mechanism.

### Include properties do not replace JDBC values

Declaring:

```xml
<property name="tenantId" value="7"/>
```

is not how to supply a runtime parameter for `#{tenantId}`. Properties serve configuration substitution during fragment composition; query data must still be passed via the statement's parameter mechanism.

Data values should continue to be bound with `#{...}`, not inserted directly with `${...}`.

## 9. ResultMaps are not imported along with fragments

A column fragment may produce labels:

```text
order_id
order_number
total
```

Consuming statements need a resultMap matching those labels. Including a fragment does not automatically bring along the target namespace's resultMap.

You can place the resultMap at the call site or reference a shared resultMap through its own mechanism. Either way, keep clear that:

- The fragment determines the SQL segment composed.
- The statement determines the query configuration.
- The resultMap determines how result columns map into objects.

Changing a column alias inside the fragment can break mapping across many mappers even though all refids still resolve cleanly.

Therefore, column labels are part of a shared projection's public contract, much like property names on an output object.

## 10. Share by meaning, not merely by text

Two SQL statements may both contain:

```sql
deleted = FALSE
```

yet belong to different policies:

- Business screens view only visible data.
- Audit reports need soft-deleted data as well.
- Admin tasks need to classify by deletion status.

Do not force every caller to use `visiblePredicates` merely to avoid repeating a single line. That fragment represents a specific policy, not every way of querying the table.

Similarly, a JOIN used in a list query and a JOIN used for counting can produce different row counts when the relationship is one-to-many. Sharing a fragment does not automatically guarantee two statements have the same data unit.

Parts typically well-suited for cross-namespace sharing are:

- Stable projections for the same result shape.
- Predicate groups with the same policy and parameter names.
- JOINs with the same alias, cardinality, and purpose.
- Small domain-level components that multiple mappers genuinely depend on.

Avoid creating a `CommonSql` namespace holding every piece of every table if doing so strips mappers of clear ownership boundaries.

## 11. Managing impact when editing a shared fragment

When adding a predicate to `visiblePredicates`, every statement including it changes.

Before editing, identify:

1. Which direct callers use the fragment?
2. Are there intermediate fragments that include it and are then used elsewhere?
3. Do callers supply any new parameter if the fragment requires one?
4. Do query results, counts, or mappings change?
5. Is the change right for all consuming contracts?

If one group of callers needs the new policy while another still needs the old behavior, create a fragment with its own name and meaning. Do not quietly add many flags to a shared fragment to customize every difference.

Full refids also make renaming a namespace an impactful change. Moving a file while keeping the namespace unchanged differs from renaming the namespace: the latter requires updating all corresponding references.

## 12. Verifying configuration and final SQL

You can check for a fragment's presence in the configuration:

```java
String fragmentId =
    "com.example.order.sql.OrderFragments.visiblePredicates";

boolean registered = configuration
    .getSqlFragments()
    .containsKey(fragmentId);
```

Having the fragment key does not prove all nested includes and consuming statements are valid. You must also retrieve the statement and build its SQL:

```java
MappedStatement statement = configuration.getMappedStatement(
    "com.example.order.OrderReadMapper.findVisibleById"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 7L);
parameters.put("id", 100L);

BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();
List<ParameterMapping> mappings =
    boundSql.getParameterMappings();
```

Check both the read mapper and the report mapper, because one caller might use a different alias or parameter even though both reference the same fragment.

Important verification areas:

| Area | What to confirm |
| --- | --- |
| Resource registration | Shared XML belongs to the right Configuration. |
| References | Full refids are accurate and nested includes resolve. |
| SQL | Aliases, commas, WHERE, and joining operators are valid. |
| Parameters | Names and types match all callers. |
| Results | Column labels match the resultMap. |
| Scope | Tenant and soft-delete conditions appear properly. |
| Shared changes | All critical callers still adhere to their contracts. |

`BoundSql` lets you inspect the constructed SQL; integration tests against a real database are still required to verify syntax, bind types, and returned data.

For scope conditions, include out-of-tenant or soft-deleted rows in the test dataset. Creating only a single in-scope row makes it hard to detect a dropped predicate.

## 13. Diagnosing common errors

| Symptom | Where to check |
| --- | --- |
| Fragment with full name not found | Namespace, id, casing, and whether the XML has been loaded. |
| Refid uses filename and fails | Refid must be namespace plus id, not a resource path. |
| Works in original mapper, fails across namespaces | Check for nested includes still using short names. |
| Works in one SqlSessionFactory, fails in another | Confirm whether the resource is registered in each Configuration. |
| Fragment found but SQL reports non-existent alias | Alias contracts of fragment and caller do not match. |
| Missing parameter reported | Caller's `@Param` name differs from what the fragment requires. |
| Mapped result is missing properties | Column labels changed or do not match resultMap. |
| Identifier conflict on load | Unintended duplicate namespace and id declaration. |
| Editing one fragment alters behavior of many queries | Review caller list and the contract actually being shared. |

Referencing fragments across namespaces works well when dependencies are written explicitly: full names to locate the right fragment, the same Configuration so resources exist, and a small contract covering aliases, parameters, column labels, and business meaning.

When those things are clear, MyBatis can compose shared SQL while each statement retains its own purpose, mapping, and query scope.
