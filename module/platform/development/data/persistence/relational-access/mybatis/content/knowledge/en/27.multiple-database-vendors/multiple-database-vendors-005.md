# Table and Column Quoting Rules by Database Engine

Table names, column names, schemas, and aliases are SQL identifiers. When a name collides with a keyword, contains special characters, or was created with special casing rules, SQL must use identifier quoting appropriate for the database management system.

In MyBatis, this remains the responsibility of the SQL declared in the mapper. `#{...}` binds data values, not table/column names. Quoting that works in PostgreSQL can mean something else in MySQL or depend on session settings in SQL Server.

## 1. Identifiers Differ from String Literals

Compare:

```sql
SELECT name
FROM product
WHERE status = 'PAID';
```

Here:

- `name`, `product`, `status` are identifiers.
- `'PAID'` is a string literal.

In a mapper, dynamic values should be bound:

```sql
SELECT name
FROM product
WHERE status = #{status};
```

Single quotes are not standard column-name quoting:

```sql
SELECT 'name'
FROM product;
```

This query returns a string value `name` for every row rather than reading the `name` column. It can execute without errors, so tests that only check SQL runs without failure will miss the bug.

## 2. Common Rules Table

| Database Engine | Typical Identifier Quoting | Points to Note |
|---|---|---|
| PostgreSQL | Double quotes: `"name"` | Unquoted names fold to lowercase; quoted names preserve exact casing |
| MySQL | Backticks | Double quotes mean identifiers only when `ANSI_QUOTES` mode is enabled; not identical to PostgreSQL by default |
| SQL Server | Square brackets or double quotes | Double quotes depend on `QUOTED_IDENTIFIER`; case sensitivity also depends on collation |
| Oracle | Double quotes: `"name"` | Unquoted names fold according to uppercase rules; quoted names must be referenced accurately |

Database engines also differ by configuration, version, object kind, and driver. Rules must be verified in the environments the application supports, especially when a project creates a schema in one environment and deploys to another.

## 3. PostgreSQL: Unquoted and Quoted Names Can Differ

Example unquoted table creation:

```sql
CREATE TABLE Product (
    Id BIGINT PRIMARY KEY,
    DisplayName VARCHAR(120)
);
```

In PostgreSQL, unquoted names are folded to lowercase. Matching unquoted references still resolve to the object under that rule.

If the table is created with quotes:

```sql
CREATE TABLE "Product" (
    "Id" BIGINT PRIMARY KEY,
    "DisplayName" VARCHAR(120)
);
```

then the quoted casing becomes part of the identifier. Queries must match:

```sql
SELECT "Id", "DisplayName"
FROM "Product";
```

`FROM product` and `FROM "Product"` do not default to pointing to the same table. Adding quotes in SQL can change which object is referenced, rather than merely making SQL "stricter."

For new projects, an unquoted convention like `product` and `display_name` is usually easier to work with than creating mixed-case names that must be quoted everywhere.

## 4. MySQL: Use Backticks and Check SQL Mode

Common syntax:

```sql
SELECT `Id`, `User`
FROM `Order`;
```

Backticks are for identifiers. Single quotes remain for value literals.

When `ANSI_QUOTES` is off, double quotes can mean string literals wherever strings are allowed. Thus, an expression like:

```sql
SELECT "Id"
FROM `Order`;
```

can return the literal `Id`, instead of reading the column as someone used to PostgreSQL might expect.

If the project enables `ANSI_QUOTES`, double quotes are handled according to the corresponding identifier rules. Do not change SQL mode without reviewing other SQL queries that use double quotes to express string literals. Binding values with `#{...}` helps avoid unnecessary dependence on literal quoting style.

Case sensitivity of MySQL table names is also affected by the environment and settings such as `lower_case_table_names`. Do not take the fact that a differently cased name runs on a development machine as proof it will behave identically on every server.

## 5. SQL Server: Square Brackets and QUOTED_IDENTIFIER

Square-bracket form:

```sql
SELECT [Id], [User]
FROM [Order];
```

Double-quoted form can be used when `QUOTED_IDENTIFIER` is set appropriately:

```sql
SELECT "Id", "User"
FROM "Order";
```

Square brackets are the common choice for SQL Server and do not depend on double-quote handling in the same way.

However, quoting does not automatically make all names case-sensitive like PostgreSQL's model. Collation and engine rules still govern identifier comparison.

Do not deduce that `[Customer]` and `[customer]` are always two distinct tables simply because quoting preserves casing in SQL text.

## 6. Oracle: Unquoted Names Typically Follow Uppercase Rules

Unquoted creation example:

```sql
CREATE TABLE product (
    id NUMBER PRIMARY KEY,
    display_name VARCHAR2(120)
);
```

Oracle applies normalization rules to unquoted names. Matching unquoted references continue to work under this rule.

If you intentionally create a quoted lowercase or mixed-case name:

```sql
CREATE TABLE "Product" (
    "Id" NUMBER PRIMARY KEY,
    "DisplayName" VARCHAR2(120)
);
```

then queries must use the exact quoted name:

```sql
SELECT "Id", "DisplayName"
FROM "Product";
```

SQL quoting a lowercase name is not automatically equivalent to prior unquoted DDL. When migrating a schema to Oracle, verify how migrations actually create objects, not just quote delimiters in mappers.

## 7. Quote Each Component of a Qualified Name

Schema-qualified names consist of multiple identifiers:

```sql
-- PostgreSQL
SELECT o."Id"
FROM public."Order" o;
```

```sql
-- MySQL
SELECT o.`Id`
FROM app_data.`Order` o;
```

```sql
-- SQL Server
SELECT o.[Id]
FROM [sales].[Order] o;
```

`"public.Order"` is a single identifier containing a dot, not automatically schema `public` plus table `Order`. Likewise, `[sales.Order]` differs from `[sales].[Order]`.

If you need to build qualified names from configuration, manage schema and table components separately under a controlled contract. Do not parse an arbitrary SQL string simply by splitting on dots assuming it is always a simple identifier structure.

## 8. MyBatis Example for a Legacy Schema Requiring Quotes

Suppose the application must access a legacy table named `Order` with columns `Id` and `User`. The schema has been created accordingly on each database engine; this is not a recommendation for naming new objects this way.

Model:

```java
package example.legacy;

public class LegacyOrderRow {
    private long id;
    private String ownerName;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getOwnerName() {
        return ownerName;
    }

    public void setOwnerName(String ownerName) {
        this.ownerName = ownerName;
    }
}
```

Mapper:

```java
package example.legacy;

import org.apache.ibatis.annotations.Param;

public interface LegacyOrderMapper {
    LegacyOrderRow findById(@Param("id") long id);
}
```

Mapper XML with `databaseId` variants:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.legacy.LegacyOrderMapper">
    <resultMap id="legacyOrderRow" type="example.legacy.LegacyOrderRow">
        <id property="id" column="order_id"/>
        <result property="ownerName" column="owner_name"/>
    </resultMap>

    <select id="findById"
            databaseId="postgresql"
            resultMap="legacyOrderRow">
        SELECT o."Id" AS order_id,
               o."User" AS owner_name
        FROM "Order" o
        WHERE o."Id" = #{id}
    </select>

    <select id="findById"
            databaseId="mysql"
            resultMap="legacyOrderRow">
        SELECT o.`Id` AS order_id,
               o.`User` AS owner_name
        FROM `Order` o
        WHERE o.`Id` = #{id}
    </select>

    <select id="findById"
            databaseId="sqlserver"
            resultMap="legacyOrderRow">
        SELECT o.[Id] AS order_id,
               o.[User] AS owner_name
        FROM [Order] o
        WHERE o.[Id] = #{id}
    </select>

    <select id="findById"
            databaseId="oracle"
            resultMap="legacyOrderRow">
        SELECT o."Id" AS "order_id",
               o."User" AS "owner_name"
        FROM "Order" o
        WHERE o."Id" = #{id}
    </select>
</mapper>
```

The example requires the provider to map database IDs to exact strings `postgresql`, `mysql`, `sqlserver`, `oracle`. There is no generic fallback because legacy identifier referencing is declared per vendor here.

The same Java method takes an ID and returns `LegacyOrderRow`; quoting differences live in SQL. The result map uses stable aliases to avoid directly depending on legacy column names.

## 9. Aliases Are Also Identifiers

Column aliases affect the labels JDBC returns and the labels MyBatis uses during mapping.

Example:

```sql
SELECT display_name AS owner_name
FROM customer;
```

With a result map:

```xml
<result property="ownerName" column="owner_name"/>
```

Simple alias conventions keep mapping clear. If you intentionally use quoted aliases with special casing, check the actual labels returned by the driver.

MyBatis includes case-insensitive name matching steps in normal bean mapping, so you should not conclude every normalized alias breaks bean mapping. However, for map results, code reading labels directly, or logic depending on exact key names, label differences show up immediately.

`mapUnderscoreToCamelCase` only relates to mapping result names to properties in applicable cases. It does not change table names in the database, fix quoting, or turn a `"Product"` table into `product`.

## 10. #{...} Is Not for Table or Column Names

Example that will not work as intended:

```xml
<select id="findDynamic" resultType="map">
    SELECT #{columnName}
    FROM #{tableName}
</select>
```

JDBC placeholders represent values. They do not become identifiers accepted by the SQL parser as dynamic table or column names.

Switching to `${tableName}` performs plain text substitution. Taking names directly from requests opens an unintended SQL-splicing path.

If dynamic names are genuinely necessary, map a business choice to a controlled set of names. For example, key `daily` selects a single allowed reporting table rather than accepting an arbitrary SQL string as a table name.

Quoting does not replace access checks or allowlists. A syntactically valid quoted identifier can still refer to a table the caller is not permitted to read.

## 11. For Dynamic Sorting, Prefer Known SQL Branches

Do not pass client sort strings directly into:

```sql
ORDER BY ${sortExpression}
```

Use constrained selection:

```xml
ORDER BY
<choose>
    <when test="sortKey == 'ID'">
        id
    </when>
    <when test="sortKey == 'CREATED_AT'">
        created_at
    </when>
    <otherwise>
        id
    </otherwise>
</choose>
<choose>
    <when test="descending">
        DESC
    </when>
    <otherwise>
        ASC
    </otherwise>
</choose>
```

This is a dynamic SQL snippet for a table with corresponding standard columns. Parameters must be received by the mapper under the expected names; the request-handling layer should handle invalid selections per the API contract.

If column names need vendor-specific quoting, branches must use static dialect-appropriate names or be organized in statements by `databaseId`. Do not use data values via `#{...}` to substitute `ASC`/`DESC` keywords.

## 12. Escaping Identifier Closing Delimiters

An identifier containing the quote character itself must be escaped per database engine. Illustrative examples:

```sql
-- PostgreSQL/Oracle: column name containing double quote a"b.
SELECT "a""b" FROM example_table;

-- MySQL: column name containing backtick a`b.
SELECT `a``b` FROM example_table;

-- SQL Server: column name containing closing bracket a]b.
SELECT [a]]b] FROM example_table;
```

This explains why a generic helper like "wrap the string in quotes on both ends" is insufficient for arbitrary identifiers. Nor may string-literal escaping rules replace identifier escaping rules.

In new projects, avoid creating names with such characters without a special reason. For legacy schemas that must be supported, keep names in controlled configuration/metadata and test them explicitly.

## 13. JDBC Metadata Helps with Diagnostics

You can inspect information supplied by the driver:

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData metadata = connection.getMetaData();

    String productName = metadata.getDatabaseProductName();
    String quoteString = metadata.getIdentifierQuoteString();

    boolean lowerCase = metadata.storesLowerCaseIdentifiers();
    boolean upperCase = metadata.storesUpperCaseIdentifiers();

    System.out.println(productName);
    System.out.println("Identifier quote: [" + quoteString + "]");
    System.out.println("Stores lower case: " + lowerCase);
    System.out.println("Stores upper case: " + upperCase);
}
```

JDBC types belong to `java.sql`; the data source must be configured beforehand. Per the JDBC contract, a quote string containing only whitespace can indicate identifier quoting is not supported that way, so do not assume every returned string is a usable delimiter.

Metadata is helpful, but it is not a complete SQL dialect translator. It does not perform allowlist checks, split schema/table names for the application, or eliminate SQL mode/collation differences.

If building an SQL construction layer driven by metadata, clearly define which databases, drivers, and identifier kinds are supported, along with component-level escaping rules. Do not turn a small quoting helper into a mechanism that accepts free-form SQL.

## 14. DDL and Mappers Must Share the Same Name Contract

When a migration creates a quoted name, every related query must know that exact name. When changing naming, check all of:

- Mapper XML and annotation SQL.
- Migration scripts and seed data.
- Background job SQL or reporting tools.
- Related triggers, views, and stored procedures.
- Schema-generation or code-generation tools.

A common mistake is a migration creating an unquoted table while the mapper quotes a mixed-case name. Another mistake is running migrations locally with a different MySQL configuration than deployment, causing table-name mismatches to surface only after packaging.

Changing names or quoting can be an actual schema change. Do not treat adding or removing quotes as a behavior-preserving text refactor.

## 15. Naming Conventions That Reduce Vendor Differences

For new schemas, you can adopt a simple convention:

- Lowercase Latin letters and underscores.
- No spaces or quote characters.
- Avoid words likely to conflict with keywords across supported vendors.
- Keep name lengths within limits of target versions.
- Keep column aliases consistent with result mapping.

Using `order_header`, `owner_name`, and `created_at` is usually easier to coordinate than names like `Order`, `User`, or names with spaces. However, no formal convention by itself guarantees a word is not a keyword in every version; adding names in migrations still needs checking against the project's supported databases.

Unquoted names may be stored in different cases between PostgreSQL and Oracle, while unquoted SQL can still resolve accurately under each side's rules. Introspection code reading raw metadata must account for this rather than comparing strings assuming one casing style.

## 16. Testing in Actually Supported Environments

A matrix should cover:

| Case | What to Verify |
|---|---|
| Unquoted names | DDL and DML reference consistently |
| Quoted mixed-case names | Correct table/column is accessed |
| Names matching vendor keywords | SQL quotes properly and returns real data |
| Aliases | Result maps and map keys receive expected labels |
| Schema/table qualified names | Each component is quoted separately |
| MySQL SQL mode | Double quotes/backticks mean what deployment expects |
| SQL Server QUOTED_IDENTIFIER/collation | Do not rely mistakenly on another engine's rules |
| Allowed dynamic identifiers | Selected strictly from valid set with proper permissions |
| Invalid input strings | Never become free-form SQL fragments |

Verify actual values, not just that queries run without error. For instance, when reading ID 10, assertions must receive the number 10, not the string literal `Id` from bad quoting.

An in-memory database in compatibility mode does not fully substitute for checking names, SQL modes, collations, and JDBC metadata on target databases. Small tests with schemas matching deployment migrations catch these discrepancies early.

## 17. Diagnosing Table/Column Name Errors

When encountering missing-object or missing-column errors, check in order:

1. Is the target data source/database/schema right?
2. Did migrations create the object?
3. What is the actual name in metadata, and was it created quoted?
4. What quotes and casing does runtime SQL use?
5. Was an entire `schema.table` mistakenly quoted as a single identifier?
6. Do aliases returned by JDBC match mappings or result-reading code?
7. Did the database ID select the right statement variant?

Do not blindly add quotes to every name before knowing the actual object name. Doing so can turn a valid normalized reference into a reference to a different, nonexistent name.

## 18. Implementation Principles

Use identifier quoting matching the dialect and the way the schema was created. Keep literals/values in `#{...}` bindings, while dynamic table/column names must be chosen from controlled structures.

In multi-vendor MyBatis setups, stable aliases and `databaseId` statements isolate necessary differences. Combining naming conventions, consistent migrations, and real-data testing reduces quoting and casing bugs without relying on assumptions from a development environment.
