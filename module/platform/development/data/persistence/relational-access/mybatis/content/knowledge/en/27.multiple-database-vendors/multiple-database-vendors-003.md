# Using _databaseId in Dynamic SQL

`_databaseId` is a context variable MyBatis supplies to dynamic SQL once the configuration has determined a database ID. It lets a single mapped statement choose different SQL segments by database management system, such as `LIMIT` for one dialect and `FETCH` for another.

This variable does not auto-detect the database on every mapper call. The value is typically set on `SqlSessionFactory`'s `Configuration` when the factory is created, via `DatabaseIdProvider`. To use it properly, you need to understand both the engine-detection step and the dynamic SQL evaluation step.

## 1. Source of the _databaseId Value

```mermaid
flowchart LR
    DS[DataSource] --> Meta[DatabaseMetaData]
    Meta --> P[DatabaseIdProvider]
    P --> ID[Configuration.databaseId]
    ID --> D[Dynamic SQL Context: _databaseId]
    D --> C[if or choose selects SQL branch]
```

A common provider is `VendorDatabaseIdProvider`. It uses the database product name from JDBC metadata and can map that name to a short ID chosen by the application.

Example:

```text
PostgreSQL            -> postgres
MySQL                 -> mysql
Oracle                -> oracle
Microsoft SQL Server  -> sqlserver
```

The strings on the right are application conventions, not mandatory MyBatis IDs. If the provider returns `postgres`, the condition `_databaseId == 'postgresql'` will not match simply because the author thinks they refer to the same vendor.

## 2. Configuring DatabaseIdProvider in Spring Boot

With a starter that applies a provider bean to the auto-configured factory, you can declare:

```java
@org.springframework.context.annotation.Configuration
public class DatabaseVendorConfig {

    @org.springframework.context.annotation.Bean
    public org.apache.ibatis.mapping.DatabaseIdProvider databaseIdProvider() {
        var provider = new org.apache.ibatis.mapping.VendorDatabaseIdProvider();
        var mappings = new java.util.Properties();
        mappings.setProperty("PostgreSQL", "postgres");
        mappings.setProperty("MySQL", "mysql");
        mappings.setProperty("Oracle", "oracle");
        mappings.setProperty("Microsoft SQL Server", "sqlserver");
        provider.setProperties(mappings);
        return provider;
    }
}
```

The actual vendor name comes from the driver. Cross-check against the target data source rather than just looking at the driver name or JDBC URL.

When a mapping table is provided, an unmatched vendor can result in a null ID. If no mapping table is provided, the provider can return the DB product name instead of the short IDs in the example. Therefore, do not mix the two modes while keeping the same SQL conditions.

Avoid overly broad overlapping mapping keys. A short vendor-name rule and a specific rule matching together can make configuration unpredictable depending on how the provider iterates properties.

The provider may need to open a connection to obtain metadata during factory creation. If the data source is not reachable yet, errors can appear right at the infrastructure initialization step.

## 3. Configuring via MyBatis XML

When using an appropriate MyBatis config XML, you can declare:

```xml
<databaseIdProvider type="DB_VENDOR">
    <property name="PostgreSQL" value="postgres"/>
    <property name="MySQL" value="mysql"/>
    <property name="Oracle" value="oracle"/>
    <property name="Microsoft SQL Server" value="sqlserver"/>
</databaseIdProvider>
```

This belongs inside the `<configuration>` structure in the element order required by MyBatis config, not inside `<mapper>`.

Spring Boot applications using `config-location` and applications manually building factories must have one clear configuration source. If you create `SqlSessionFactoryBean` manually, you must apply the provider to that factory, such as via `setDatabaseIdProvider(...)`; do not assume every custom factory bean receives a provider bean automatically.

Do not place an arbitrary `databaseId` variable in `configuration-properties` expecting it to replace this mechanism. Dynamic SQL's `_databaseId` variable originates from the database ID in `Configuration`.

## 4. Using choose to Select One Dialect Branch

Example method retrieving the most recent products:

```java
public interface ProductMapper {
    List<ProductRow> findRecent(
        @org.apache.ibatis.annotations.Param("limit") int limit
    );
}
```

XML:

```xml
<mapper namespace="com.example.catalog.ProductMapper">
    <select id="findRecent"
            resultType="com.example.catalog.ProductRow">
        SELECT id, name, created_at
        FROM product
        ORDER BY created_at DESC, id DESC
        <choose>
            <when test="_databaseId == 'postgres' or _databaseId == 'mysql'">
                LIMIT #{limit}
            </when>
            <when test="_databaseId == 'oracle'">
                FETCH FIRST #{limit} ROWS ONLY
            </when>
            <when test="_databaseId == 'sqlserver'">
                OFFSET 0 ROWS FETCH NEXT #{limit} ROWS ONLY
            </when>
        </choose>
    </select>
</mapper>
```

The example assumes the project's supported DB/driver versions support the respective syntax and allow binding the limit as shown. The database ID identifies the vendor; it does not confirm every feature of every version of that vendor.

`ProductRow` needs to map the returned columns; you can use an explicit result map or verified auto-mapping settings. The service still must validate that `limit` is positive and has a reasonable upper bound.

`<choose>` fits better than multiple independent `<if>` tags when exactly one query-ending clause must be selected.

## 5. Do Not Let Unsupported Vendors Silently Drop Limits

The example above has no `<otherwise>`. If `_databaseId` is null or an unhandled ID, the pagination clause may be omitted, causing the SQL to return the entire result set.

Therefore, with this organization, validate the supported ID at startup, for example for a single-factory application:

```java
@org.springframework.stereotype.Component
public class SupportedDatabaseValidation {
    private static final java.util.Set<String> SUPPORTED = java.util.Set.of(
        "postgres", "mysql", "oracle", "sqlserver"
    );

    public SupportedDatabaseValidation(
            org.apache.ibatis.session.SqlSessionFactory factory) {
        String id = factory.getConfiguration().getDatabaseId();
        if (id == null || !SUPPORTED.contains(id)) {
            throw new IllegalStateException(
                "Database ID is not configured or not supported: " + id
            );
        }
    }
}
```

If there are multiple factories, check each factory using appropriate bean references/qualifiers. The supported list must also reflect the branches and features the application actually verifies.

An `<otherwise>` should only be a fallback with accepted semantics. Do not assume a "near-standard" syntax will run on every unknown DB. In particular, dropping a limit or business condition altogether in a fallback can alter the query contract.

## 6. Using if for Small Composable Differences

For an SQL snippet that is genuinely independently additive, you can use `<if>`:

```xml
<select id="findById" resultType="com.example.catalog.ProductRow">
    SELECT id, name
    FROM product
    WHERE id = #{id}
    <if test="_databaseId == 'postgres'">
        FOR UPDATE
    </if>
</select>
```

The snippet above only illustrates condition evaluation, not a complete multi-DB locking mapper. If the method contract requires locking on every DB, adding locking only for PostgreSQL while other DBs perform plain reads is a design flaw.

For differences affecting correctness, provide an equivalent branch for each supported DB or split methods by contract. Valid SQL syntax is not enough if branches deliver different semantics.

Locking reads also require an active transaction and appropriate cache settings so SQL actually reaches the DB. `_databaseId` does not provide those conditions by itself.

## 7. Condition Syntax Is OGNL, Not Direct Java

In dynamic XML:

```xml
<when test="_databaseId == 'postgres'">
    ...
</when>
```

`test` is an expression evaluated by MyBatis according to its dynamic SQL engine. The name `_databaseId` is taken from the supplied context.

Some readability guidelines:

- Use short and consistent IDs.
- Write combined conditions clearly, such as `or` or `and` when needed.
- Handle null or reject unsupported configurations before use.
- Do not use vendor names with arbitrary variations across different mappers.

Do not declare a mapper parameter or business variable named `_databaseId` to drive branches per request. This is a context name reserved for the DB-identification mechanism; business conditions should use a different name and a separate contract.

## 8. _databaseId Differs from the databaseId Attribute on a Statement

The following two approaches serve different levels of SQL separation.

One generic statement with dynamic branches:

```xml
<select id="findRecent" resultType="com.example.catalog.ProductRow">
    SELECT id, name FROM product
    ORDER BY id
    <choose>
        <when test="_databaseId == 'postgres'">LIMIT #{limit}</when>
        <when test="_databaseId == 'oracle'">
            FETCH FIRST #{limit} ROWS ONLY
        </when>
    </choose>
</select>
```

Or two vendor-specific definitions:

```xml
<select id="findRecent"
        databaseId="postgres"
        resultType="com.example.catalog.ProductRow">
    SELECT id, name FROM product ORDER BY id LIMIT #{limit}
</select>

<select id="findRecent"
        databaseId="oracle"
        resultType="com.example.catalog.ProductRow">
    SELECT id, name FROM product ORDER BY id
    FETCH FIRST #{limit} ROWS ONLY
</select>
```

| Mechanism | Primary Timing / Role |
|---|---|
| `databaseId` on mapped statement | Selects the matching definition when MyBatis loads configuration |
| `_databaseId` in dynamic SQL | Selects an SQL fragment when building BoundSql for the loaded statement |

Even though dynamic SQL is evaluated per call, the factory's database ID normally remains fixed. Do not read this table as MyBatis opening a connection to re-detect the vendor on every request.

If both a generic statement and a specific statement share the same ID, loading selection rules can cause the specific definition to be used instead of the generic one. `_databaseId` branches inside an unselected generic version will have no effect in that factory.

## 9. Choosing SQL Separation Granularity by Degree of Difference

| Scenario | Organizational Approach to Consider |
|---|---|
| A small fragment like a pagination suffix | `_databaseId` inside `<choose>` can be concise |
| Major differences in query structure | Statements with separate `databaseId` attributes are usually easier to read |
| A feature available on only one vendor | Clear support contract; do not pretend an equivalent fallback exists |
| Multiple mappers repeating the same dialect snippet | SQL fragments or controlled shared organization |
| Multiple vendors coexisting in one application | Multiple factories / clear wiring; do not change a factory's ID per request |

A mapped statement with too many vendor, version, and business branches becomes hard to verify. You can split SQL so each version has a complete structure and is easy to inspect for execution plans.

Conversely, duplicating the entire SQL just because one suffix differs easily causes filters to drift out of sync. Choose separation granularity so both shared parts and differences stay clear.

## 10. SQL Fragments Can Contain Dynamic Branches

Example suffix fragment for verified supported DBs:

```xml
<sql id="firstPageLimit">
    <choose>
        <when test="_databaseId == 'postgres' or _databaseId == 'mysql'">
            LIMIT #{limit}
        </when>
        <when test="_databaseId == 'oracle'">
            FETCH FIRST #{limit} ROWS ONLY
        </when>
        <when test="_databaseId == 'sqlserver'">
            OFFSET 0 ROWS FETCH NEXT #{limit} ROWS ONLY
        </when>
    </choose>
</sql>
```

Statement usage:

```xml
<select id="findRecent" resultType="com.example.catalog.ProductRow">
    SELECT id, name, created_at
    FROM product
    ORDER BY created_at DESC, id DESC
    <include refid="firstPageLimit"/>
</select>
```

The dynamic section inside the fragment is included into the statement and processed by the dynamic SQL engine. However, do not assume you can use `${_databaseId}` inside the `refid` attribute to select a fragment at runtime: processing includes and configuration variables in XML attributes happens at a different stage from dynamic SQL context.

If you need to select fragments by vendor, place `<choose>` in an appropriate spot or separate definitions clearly. Do not mix configuration variable substitution with runtime variables just because both use `${...}` notation in some places.

## 11. Do Not Use String Interpolation Instead of Branch Selection

Do not write SQL like:

```xml
${_databaseId}
```

hoping a vendor string will magically produce valid syntax. `_databaseId` is information for decision-making, not a valid SQL snippet.

Similarly, do not accept an arbitrary "dialect" or SQL name from a request to inject into a statement. Choose pre-written SQL branches from the supported vendor set, while business data such as IDs, search terms, and limits are bound via `#{...}` where the dialect allows.

Table/column names or sequence names that must vary by vendor must be controlled as SQL structure, not treated as ordinary JDBC value parameters.

## 12. Database ID Is Not Version/Feature Detection

Two databases from the same vendor can differ in version or feature configuration. `oracle` or `postgres` does not prove a specific syntax is available in every environment.

The application needs to define a supported version range and test within that range. If feature differences genuinely require additional information, design an intentional capability-detection mechanism or split configurations/factories appropriately.

Do not arbitrarily pack unverified meanings into an ID like `vendor-fast-mode` just to make a branch run. IDs and conditions must have a contract that maintainers can easily explain.

## 13. Limitations with DataSource Routing

A `SqlSessionFactory` using a routing data source can obtain different connections based on request context. However, the database ID is normally determined when the factory initializes, possibly based on the default route at that time.

If routes belong to multiple vendors, `_databaseId` does not automatically change with connections selected later. The factory may continue generating SQL for the initial vendor even when a request goes to a different DB.

Do not call `configuration.setDatabaseId(...)` per request on a shared factory. Configuration is shared across threads, and statements using the `databaseId` attribute were already chosen at load time; changing the value afterward does not safely rebuild configuration per request.

With different vendors, separate factories/templates and mapper wiring are usually needed by design, with business logic routing to the right infrastructure stack. Even with the same vendor across multiple tenants/schemas, other differences must still be checked; `_databaseId` does not solve every form of routing.

## 14. Testing Branches and the Provider Separately

There are two levels of checks:

1. **Dynamic SQL check:** for each supported database ID in an isolated test configuration, verify the generated SQL has the expected branch and parameters.
2. **Vendor integration testing:** use the target vendor's real data source/driver to verify metadata mapping, syntax, and results.

You can observe the actual ID:

```java
String actualId = sqlSessionFactory.getConfiguration().getDatabaseId();
```

And the BoundSql of a loaded statement:

```java
var statement = sqlSessionFactory.getConfiguration().getMappedStatement(
    "com.example.catalog.ProductMapper.findRecent"
);
var boundSql = statement.getBoundSql(java.util.Map.of("limit", 20));
String sql = boundSql.getSql();
```

Checking the SQL string helps detect missing branches or leftover invalid placeholders, but it does not prove the DB will accept the SQL. Real queries must be run against each supported environment.

Do not mutate the database ID on the same singleton factory across parallel tests. Create isolated test configurations/factories to avoid cross-test interference.

## 15. Diagnosing Issues by Source

| Symptom | Where to Check |
|---|---|
| `_databaseId` is null | Is the provider applied, and does the mapping match the product name? |
| Expected branch does not run | Actual ID differs in text/value from condition, or another statement was chosen at load time |
| SQL drops LIMIT | No matching branch and no mandatory vendor validation |
| Works on one vendor, fails on another | Syntax, version support, quoting, or binding differs |
| Provider bean exists but custom factory misses it | Factory creation code did not apply the provider |
| Routed to another DB but SQL stays unchanged | ID is tied to the factory, not re-detected per connection |
| Dynamic fragment behaves unexpectedly | Confused include/configuration-property processing phase with dynamic SQL |

Using `_databaseId` effectively means keeping dialect differences in clear SQL branches, identifying vendors consistently, and testing every supported DB/driver combination. This variable helps organize SQL, but it does not replace defining semantics, feature versions, or factory boundaries for the application.
