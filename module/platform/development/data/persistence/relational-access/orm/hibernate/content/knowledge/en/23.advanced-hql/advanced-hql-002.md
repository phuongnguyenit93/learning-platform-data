# Built-In Functions, SQL Functions, and Custom Function Registration

HQL allows calling functions in `SELECT`, `WHERE`, `ORDER BY`, `GROUP BY`, and many other clauses. Three groups need to be distinguished:

1. **Standard JPQL/Jakarta Persistence functions** such as `lower`, `upper`, `length`, `substring`, `trim`, `abs`, `sqrt`, `mod`, `coalesce`, `nullif`, `concat`, `locate`, `current_date`, `current_time`, `current_timestamp`, and aggregate functions.
2. **Additional HQL/Hibernate functions** such as functions for strings, numbers, date/time, collections, JSON, window/ordered-set functions, and functions recognized by Hibernate depending on version/dialect.
3. **Database-specific SQL functions** such as `date_trunc`, `jsonb_extract_path_text`, `regexp_replace`, `string_agg`, `array_agg`, or organization-defined stored functions.

A SQL function available in the database is not guaranteed to have its name, syntax, and return type known by Hibernate. You can invoke a function via `function('function_name', ...)` in portable JPQL syntax or via HQL `function(...)` syntax; when Hibernate needs to understand the function as a typed language construct with validation and dialect-specific translation, you can **register custom functions** via `FunctionContributor` and `FunctionRegistry`.

This lesson explains how to choose the right kind of function, write safe queries, control data types/nulls, register functions in modern Hibernate, test generated SQL, and manage differences across DBMSs.

## 1. Where Are Functions in HQL Processed?

Example:

```hql
select lower(c.email)
from Customer c
where length(c.email) > 10
```

HQL does not send this query string verbatim to the database. Hibernate parses the query into a query model, validates entities/attributes and expressions, and then translates it into dialect-appropriate SQL.

Conceptual flow:

```text
HQL/JPQL
  |
  v
Parser + Semantic Query Model
  |
  v
Validate entities, paths, functions, and data types
  |
  v
SQL AST + Dialect/function rendering
  |
  v
SQL + bind parameters
  |
  v
JDBC driver
  |
  v
Database
```

HQL example:

```hql
select lower(c.email)
from Customer c
```

may become SQL:

```sql
select lower(c.email)
from customers c;
```

However, a function whose syntax differs across databases may be translated by Hibernate into different SQL. Thus, an HQL function is not simply "concatenating a SQL function name into a query string."

### 1.1. Functions Take Entity Attributes, Not Arbitrary Column Names

In HQL:

```hql
select lower(c.email)
from Customer c
```

`c.email` is a mapped Java attribute, not necessarily matching the physical column name. Hibernate uses mapping metadata to generate SQL.

Do not write SQL column names in HQL:

```hql
-- Wrong if email_address is only a DB column name, not a Java attribute
select lower(c.email_address)
from Customer c
```

Unless the entity actually has a property named `email_address`, path expressions must use attribute names from the entity model.

### 1.2. Functions Do Not Replace Query Parameters

Input values should be bound:

```java
em.createQuery("""
    select c
    from Customer c
    where lower(c.email) = lower(:email)
    """, Customer.class)
  .setParameter("email", email)
  .getResultList();
```

Do not concatenate user input into the query string. Binding protects values against SQL injection and improves query plan reusability.

## 2. Standard JPQL Functions

Jakarta Persistence defines a portable set of functions so queries can run across providers and databases, provided data types and semantics match.

### 2.1. String Functions

| Function | Purpose | Example |
| --- | --- | --- |
| `CONCAT(a, b)` | Concatenate two strings | `concat(c.firstName, c.lastName)` |
| `SUBSTRING(s, start, length)` | Extract substring; 1-based start per JPQL semantics | `substring(c.code, 1, 3)` |
| `TRIM(s)` | Remove leading/trailing whitespace | `trim(c.name)` |
| `LOWER(s)` | Convert to lowercase | `lower(c.email)` |
| `UPPER(s)` | Convert to uppercase | `upper(c.email)` |
| `LENGTH(s)` | String length | `length(c.name)` |
| `LOCATE(pattern, s[, start])` | Position of substring | `locate('@', c.email)` |

Example:

```hql
select c.id, upper(trim(c.name))
from Customer c
where locate('@', c.email) > 0
```

`LOCATE` in JPQL returns a 1-based starting index; if not found, it returns 0. Do not confuse this with Java's `String.indexOf()`, which is 0-based.

### 2.2. Numeric Functions

| Function | Purpose |
| --- | --- |
| `ABS(x)` | Absolute value |
| `SQRT(x)` | Square root |
| `MOD(x, y)` | Remainder |
| `SIZE(collection)` | Number of elements in a collection-valued association |

Example:

```hql
select p
from Product p
where abs(p.price - :targetPrice) < :tolerance
```

```hql
select p.name, mod(p.stock, 10)
from Product p
```

`SIZE(p.reviews)` is a standard JPQL collection function on a collection association. It is not like `employees.size()` in Java; it is a query expression that the provider translates into appropriate SQL, typically involving a subquery/count.

### 2.3. Standard Date and Time Functions

```hql
select current_date, current_time, current_timestamp
from Customer c
```

Standard functions:

- `CURRENT_DATE`
- `CURRENT_TIME`
- `CURRENT_TIMESTAMP`

The corresponding Java/SQL types depend on the Jakarta Persistence version and temporal mapping; use the matching result type when creating a typed query or projection. Time functions typically rely on the database clock, which does not necessarily match the JVM's `LocalDateTime.now()`.

### 2.4. Null and Value-Selection Functions

```hql
select coalesce(c.displayName, c.email, 'Unknown')
from Customer c
```

- `COALESCE(a, b, ...)`: returns the first non-null expression.
- `NULLIF(a, b)`: returns null if the two expressions are equal; otherwise returns the first value.

Example avoiding division by zero:

```hql
select o.total / nullif(o.itemCount, 0)
from OrderSummary o
```

Ensure compatible mathematical/SQL types; `NULLIF` turns a zero denominator into null, so the division result becomes null rather than failing with a division-by-zero error. How nulls in the result are handled must still follow business rules.

### 2.5. Aggregate Functions

Standard aggregate functions:

- `COUNT`
- `SUM`
- `AVG`
- `MIN`
- `MAX`

Example:

```hql
select c.status, count(c), avg(c.creditLimit)
from Customer c
group by c.status
having count(c) >= :minimum
```

Notes:

- `COUNT` typically returns a long integer type per JPQL.
- `SUM`/`AVG` return types depend on the input type and specification.
- `COUNT(expression)` ignores null values; `COUNT(*)`/`COUNT(entity)` have different semantics depending on the query.
- Aggregates usually ignore nulls, except `COUNT`/special cases.
- Do not write `select c, count(c)` without an appropriate `GROUP BY` if the database/query language requires grouping.

### 2.6. `CASE` Is Also a Useful Expression

`CASE` is not a SQL function, yet it is frequently combined with functions:

```hql
select c.id,
       case
           when c.creditLimit >= 100000 then 'PREMIUM'
           when c.creditLimit >= 10000 then 'STANDARD'
           else 'BASIC'
       end
from Customer c
```

They can be combined:

```hql
select upper(
    case when c.displayName is null then c.email
         else c.displayName
    end
)
from Customer c
```

Ensure all `CASE` branches produce compatible result types so Hibernate and the database infer the type properly.

## 3. Additional HQL/Hibernate Functions

Modern HQL supports many more functions than the basic JPQL set. The exact list depends on the Hibernate version and dialect.

Examples of categories you may encounter:

| Category | Example functions/expressions | Purpose |
| --- | --- | --- |
| String | `replace`, `left`, `right`, `repeat`, `pad`, `reverse` | Text transformation |
| Numeric | `ceiling`, `floor`, `round`, `sign`, `power`, `log`, `exp` | Numerical computation |
| Date/time | `extract`, `year`, `month`, `day`, `hour`, `minute`, `second`, `truncate` | Extracting components or truncating time |
| Collection | `element`, `index`, `key`, `value`, `entry`, `elements`, `indices` | Querying collections/maps |
| Data type | `cast`, `str` | Expression conversion |
| Null/logic | `coalesce`, `nullif`, `ifnull` (dialect/function-dependent) | Handling nulls |
| Database-specific | `json_value`, `json_query`, `array_contains` or equivalents | Querying DB-specific data types |

Not every name in this table is portable syntax across every version/dialect. When using one in a project, cross-check the HQL reference for your running Hibernate version and inspect the generated SQL.

### 3.1. `EXTRACT` and Temporal Component Functions

Modern HQL example:

```hql
select extract(year from o.createdAt)
from PurchaseOrder o
```

This can be written concisely with component functions in supporting HQL versions:

```hql
select year(o.createdAt), month(o.createdAt)
from PurchaseOrder o
```

`extract` extracts a part of a temporal value. Field names like `year`, `month`, `day`, `hour`, `minute`, `second` are not ordinary bind parameters; they are syntax elements of the expression.

If a database has `date_part` or `date_trunc`, HQL may translate the expression accordingly per dialect or require a separate function call. Do not assume every DB supports the same temporal function.

### 3.2. `CAST`

```hql
select cast(o.orderNumber as Integer)
from PurchaseOrder o
```

Use `CAST` when you need to convert an expression's type. HQL type names are not necessarily the exact SQL type names of each DBMS; Hibernate maps the target type to the SQL dialect.

Cast only when the data can genuinely be converted. If `orderNumber` contains `"PO-10"`, casting to Integer will fail at the database.

### 3.3. `STR` and Type-Conversion Expressions

In HQL, `str(x)` can be used to represent a value as a string in supporting versions. For queries requiring portability or explicit result types, prefer `cast()` with an appropriate HQL type and verify semantics.

### 3.4. Extended String Functions

Example:

```hql
select replace(lower(c.email), 'old-domain.com', 'new-domain.com')
from Customer c
```

`replace` may be supported in modern HQL/dialects, yet if the query must run across multiple DBMSs, check its SQL translation and collation/case behavior.

## 4. Calling Existing SQL Functions with `function()`

If the database has a function not defined by JPQL, you can use:

```hql
function('function_name', arg1, arg2, ...)
```

PostgreSQL example:

```hql
select function('date_trunc', 'month', o.createdAt)
from PurchaseOrder o
```

Or calling a custom database function:

```hql
select function('normalize_customer_code', c.code)
from Customer c
```

The `function()` syntax specifies the database function name and arguments. Hibernate passes the call down to SQL; the database must actually have that function and accept the corresponding argument types.

### 4.1. `function()` Does Not Create the Function in the Database

The HQL snippet:

```hql
select function('normalize_customer_code', c.code)
from Customer c
```

merely invokes a function by that name. It does not create a stored function, automatically install a PostgreSQL extension, or implement logic in the database.

If the function does not exist yet, the database throws an error during SQL execution. You must deploy the DDL/function via an appropriate migration.

### 4.2. Function Names Are Not Bind Parameters

Do not write:

```hql
select function(:functionName, c.code)
from Customer c
```

expecting to parameterize an identifier or function name. SQL parameters are for **values**, not substitutes for function names, table names, or column names. The function name must be a controlled part of the query structure.

If you need to choose among several functions, use a whitelist in code and construct the corresponding query; never concatenate a user-supplied name directly.

### 4.3. Function Return Types

When Hibernate lacks metadata for a function, return type inference can be limited. This affects:

- Typed queries like `createQuery(..., String.class)`.
- Projections into records/DTOs.
- Comparing the function result with another value.
- Arithmetic on the function result.
- Type conversion when the database returns numeric/temporal/vendor types.

When an explicit type is needed, use `cast()` or register a function descriptor with the proper return type. Do not assume every function returns `String`.

## 5. How HQL `function()` Differs from Native SQL

| Criterion | HQL `function()` | Native SQL |
| --- | --- | --- |
| FROM/entity root | Uses entity and association mappings | Uses table/view and SQL column names |
| Function call | Calls a database function | Calls a function directly in SQL |
| Path expressions | Uses `o.customer.name` | Uses SQL joins/columns |
| Portability | Query preserves most entity semantics, though function remains DB-dependent | More dependent on SQL dialect |
| Result mapping | Can return entities/scalars/tuples via HQL | Requires explicit result mapping |
| Type checking | Hibernate understands most of the query, though unknown functions may lack metadata | SQL parser/database checks more at runtime |
| When to use | Only one specific function is needed in an ORM query | Query deeply depends on DB-specific syntax/features |

HQL example:

```hql
select o.id, function('date_trunc', 'day', o.createdAt)
from PurchaseOrder o
```

PostgreSQL native SQL:

```sql
select id, date_trunc('day', created_at)
from purchase_orders;
```

Native SQL fits when a query needs CTEs/vendor syntax/JSON operators/specialized window features that HQL cannot conveniently express. However, do not switch to native queries for a single standalone function; `function()` or function registration can keep the query at the entity model level.

## 6. Registering Custom Functions in Modern Hibernate

When an application uses the same function in many places, Hibernate needs to know:

- The logical name of the function in HQL.
- How to render SQL per dialect.
- Argument count/types.
- Return type.
- Appropriate validation/formatting rules.

Hibernate provides **`FunctionContributor`** and **`FunctionRegistry`** to register function descriptors.

Example of a simple function `normalize_code()` mapped to SQL `lower(trim(?1))`.

```java
package com.example.persistence;

import org.hibernate.boot.model.FunctionContributions;
import org.hibernate.boot.model.FunctionContributor;
import org.hibernate.type.StandardBasicTypes;

public class AppFunctionContributor implements FunctionContributor {

    @Override
    public void contributeFunctions(FunctionContributions contributions) {
        var stringType = contributions
            .getTypeConfiguration()
            .getBasicTypeRegistry()
            .resolve(StandardBasicTypes.STRING);

        contributions.getFunctionRegistry().registerPattern(
            "normalize_code",
            "lower(trim(?1))",
            stringType
        );
    }
}
```

After registration, HQL can call:

```hql
select normalize_code(c.code)
from Customer c
```

The function registry recognizes `normalize_code` as a logical function; SQL is rendered using the registered pattern.

**This is a modern Hibernate API example; verify the exact Hibernate version in your project.** Some registration overloads/types may change across major versions.

### 6.1. How Does `registerPattern()` Work?

```java
registerPattern(
    "normalize_code",
    "lower(trim(?1))",
    stringType
);
```

- `"normalize_code"` is the name used in HQL.
- `"lower(trim(?1))"` is the SQL pattern.
- `?1` is the first positional argument in the function descriptor.
- `stringType` describes the return type Hibernate should use.

When HQL:

```hql
select normalize_code(c.code)
from Customer c
```

is translated, Hibernate renders SQL similar to:

```sql
select lower(trim(c.code))
from customers c;
```

Do not treat `?1` like an application-bound JDBC parameter placeholder; it is a function-pattern placeholder in the Hibernate API.

### 6.2. Registering Functions via ServiceLoader

A common way for Hibernate to discover a `FunctionContributor` is Java's `ServiceLoader`.

Create the file:

```text
src/main/resources/META-INF/services/org.hibernate.boot.model.FunctionContributor
```

The file content is the fully qualified class name:

```text
com.example.persistence.AppFunctionContributor
```

Ensure the file is packaged into the artifact and the class can be loaded. If the contributor resides in another module/JAR, verify the classpath and runtime service-loading mechanism.

Do not create the class and forget the service file; otherwise Hibernate may not invoke `contributeFunctions()` and HQL will report an unregistered function.

### 6.3. Do Not Arbitrarily Re-Register Built-In Function Names

Hibernate already registers many functions by dialect and HQL. If a contributor overrides an existing name, it can alter semantics or cause conflicts. Choose a distinct namespace such as `app_normalize_code`, document its purpose, and test across dialects.

## 7. Registering Functions with `register()` and Descriptors

`registerPattern()` suits functions with simple SQL rendering. If a function needs argument validation, dynamic return types, argument type resolvers, function kinds, or complex SQL rendering, register an appropriate descriptor.

Conceptual API:

```java
contributions.getFunctionRegistry().register(
    "app_function",
    functionDescriptor
);
```

`functionDescriptor` is typically built using builder/descriptor APIs in Hibernate's query function packages. Specific builder names and methods vary by version, so consult the Javadoc of your running Hibernate version instead of copying a snippet from another major version.

Advanced requirements may include:

- `StandardFunctionReturnTypeResolvers` to determine the return type.
- `StandardFunctionArgumentTypeResolvers` to infer/validate argument types.
- `ArgumentsValidator` to check parameter count and types.
- `FunctionRenderingSupport`/SQL AST rendering for vendor-specific syntax.
- Different patterns per dialect.
- Function kinds such as normal, aggregate, or ordered-set/window depending on the API.

Do not build a complex custom descriptor for a function that can be expressed with `registerPattern()`.

### 7.1. Why Does the Return Type Matter?

Suppose the function:

```sql
calculate_tax(amount, rate)
```

returns numeric. If Hibernate treats the result as String, the query:

```hql
select calculate_tax(o.total, :rate) + 1
from PurchaseOrder o
```

may fail type-checking/compilation or encounter type conversion errors.

Registering a descriptor with the right return type helps Hibernate understand the expression in the Semantic Query Model and SQL AST.

Do not pick `StandardBasicTypes.DOUBLE` just to make the query run. The return type must match the database result, precision/scale, and required domain type.

## 8. Customizing by Dialect/Database

Suppose we need a logical function `app_truncate_day(timestamp)`:

- PostgreSQL has `date_trunc('day', timestamp)`.
- SQL Server might use a date/time conversion expression.
- Another database might use `trunc(timestamp)` or proprietary syntax.

You cannot register a single SQL pattern and assume every dialect understands it.

Options include:

1. **Use standard HQL functions** such as `truncate`/`extract` if your Hibernate version supports them with equivalent semantics.
2. Register contributor/dialect-specific descriptors tailored to each DBMS.
3. Deploy a stored function with the same name across every DBMS in the application's scope.
4. Write dialect-specific native queries if the feature is genuinely non-portable.
5. Avoid a custom SQL function if the transformation can happen in Java without extra load or breaking pagination/filtering.

### 8.1. Separating Logic by Dialect

You can use the selected dialect to register the corresponding descriptor via Hibernate's appropriate bootstrap/integration mechanism. A contributor can inspect service/function contribution metadata and choose a renderer per dialect, though APIs for accessing the dialect and builders vary across versions.

Do not hardcode old dialect class names like `PostgreSQL95Dialect` into every Hibernate 6/7 project. Newer versions use different dialect detection and class naming. Check the actual runtime dialect and corresponding Javadoc.

### 8.2. One Stable Function Name, Multiple SQL Renderings

A good design lets HQL use a logical name:

```hql
select app_truncate_day(o.createdAt)
from PurchaseOrder o
```

Each DBMS has its own renderer:

```text
PostgreSQL  → date_trunc('day', ?1)
DBMS B      → <corresponding date expression>
DBMS C      → stored function app_truncate_day(?1)
```

Business queries do not need to embed vendor SQL syntax. This is one of the primary reasons function descriptor registration is valuable.

## 9. Function Registration vs. Custom Dialects

In older Hibernate versions, guides for registering SQL functions instructed subclassing `Dialect` and overriding `initializeFunctionRegistry()` or using `MetadataBuilderContributor`.

Those guides may still apply to legacy codebases, yet in modern Hibernate, **`FunctionContributor` is the dedicated extension point** for function contributions.

Do not copy `registerFunction()` examples from Hibernate 5 into Hibernate 6/7 without checking. Legacy APIs like `SQLFunction`, `StandardSQLFunction`, and `registerFunction()` have changed or are no longer the recommended registration path.

| Approach | Typically suitable for |
| --- | --- |
| `FunctionContributor` | Custom function registration in modern Hibernate |
| `FunctionRegistry.registerPattern()` | SQL functions describable via a pattern |
| Custom function descriptor | Functions needing complex validation/types/rendering |
| Custom Dialect | Deep dialect customization or vendor behavior integration |
| `MetadataBuilderContributor` | Bootstrap extension in some older codebases/versions; verify current API |
| Legacy `Dialect.registerFunction()` | Legacy Hibernate guides; do not copy verbatim to 6/7 |

## 10. Aggregate Functions and Custom Aggregates

Aggregate functions accept multiple rows and return results per group:

```hql
select c.status, count(c), sum(c.creditLimit)
from Customer c
group by c.status
```

Hibernate includes many standard aggregates and version/database extensions. Some DBMSs provide:

- `string_agg` / `listagg`
- `array_agg`
- `json_agg` / `json_arrayagg`
- `percentile_cont`
- `mode`
- `median`

Modern HQL supports several ordered-set aggregate/window functions with matching syntax; names and support levels depend on version/dialect.

### 10.1. Ordered-Set Aggregates

Conceptual form:

```hql
select percentile_cont(0.5)
       within group (order by p.price)
from Product p
```

The percentile function computes quantiles based on ordered values. Cross-check syntax and return types against the HQL reference and DB dialect. If the database lacks support, Hibernate cannot synthesize the equivalent semantics simply by recognizing the function name.

### 10.2. `FILTER` on Aggregates

Some HQL/database versions support filtering input rows of an aggregate:

```hql
select
    count(o),
    count(o) filter (where o.status = 'PAID')
from PurchaseOrder o
```

If the version/dialect does not support `FILTER` syntax, you can use conditional aggregation:

```hql
select
    count(o),
    sum(case when o.status = 'PAID' then 1 else 0 end)
from PurchaseOrder o
```

This form adapts more easily across multiple DBMSs. Check the return type of `SUM` and cast appropriately if needed.

## 11. Window Functions in Modern HQL

A window function computes values across a window of rows without collapsing the entire group into one row like `GROUP BY` aggregates.

SQL example:

```sql
SELECT
    order_no,
    customer_id,
    total,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY created_at DESC
    ) AS row_num
FROM purchase_orders;
```

In modern HQL, you can express several window functions using Hibernate-supported syntax:

```hql
select
    o.orderNumber,
    row_number() over (
        partition by o.customer.id
        order by o.createdAt desc
    )
from PurchaseOrder o
```

Common functions:

- `row_number()`
- `rank()`
- `dense_rank()`
- `lag(...)`
- `lead(...)`
- `first_value(...)`
- `last_value(...)`
- Aggregate functions with `over(...)`.

Window functions are very useful for ranking, top-N per group, running totals, and comparing adjacent rows. However, syntax support depends on Hibernate version/dialect; if a query must be portable across providers, consider native SQL or a separate query projection.

### 11.1. Window Functions vs. `GROUP BY`

```text
GROUP BY:
  many rows → one row per group

WINDOW:
  every input row remains
  + adds computed value over rows in the same partition/window
```

For example, ranking the most recent orders per customer keeps every order row, whereas `GROUP BY customer` returns only one row per customer.

## 12. JSON Functions and Specialized Data Types

Some DBMSs support JSON functions, such as PostgreSQL:

```sql
jsonb_extract_path_text(payload, 'customer', 'tier')
```

or databases supporting SQL/JSON:

```sql
json_value(payload, '$.customer.tier')
```

In HQL, you can call a registered function or `function()` with the database function name:

```hql
select function(
    'jsonb_extract_path_text',
    e.payload,
    'customer',
    'tier'
)
from EventLog e
```

Depending on how `payload` is mapped, Hibernate may bind/convert JSON as a vendor-specific type or an application-configured type.

Do not assume every DBMS supports the same function names or JSON path syntax. If JSON is central to the domain, consider Hibernate JSON mappings, database migrations, expression indexes, and suitable function descriptors.

### 12.1. JSON Functions and Indexes

A query:

```hql
where function('jsonb_extract_path_text', e.payload, 'tier') = :tier
```

may not use an ordinary index on the `payload` column if the DB must evaluate the function for every row. Depending on the database, an expression index, generated column, or JSON path index may be needed.

Functions in `WHERE` are not automatically "free"; inspect `EXPLAIN`/query plans on the real database.

## 13. Functions Can Prevent Index Usage

Example:

```hql
select c
from Customer c
where lower(c.email) = lower(:email)
```

If the database only has a standard B-tree index on `email`, the expression `lower(email)` may fail to use that index as desired, depending on the optimizer.

Options:

- Create a function-based/expression index on `lower(email)` if the DBMS supports it.
- Normalize emails on write and query the normalized value.
- Use an appropriate collation/case-insensitive type.
- Maintain a dedicated normalized column if the domain requires it.
- Inspect the real query plan before optimizing.

PostgreSQL example:

```sql
CREATE INDEX idx_customers_lower_email
ON customers (lower(email));
```

This is PostgreSQL-specific DDL and is not portable.

Similarly, `date(created_at) = :date` can hinder an index on a timestamp column. Often you can use a time range:

```hql
where o.createdAt >= :start
  and o.createdAt < :end
```

so the database can perform a proper range index scan, with time boundaries calculated in the correct timezone/business zone.

## 14. Null Semantics When Calling Functions

SQL functions often have specific null semantics. Many scalar functions return null if a key argument is null:

```hql
select lower(c.displayName)
from Customer c
```

If `displayName` is null, the result can be null.

Use:

```hql
select coalesce(lower(c.displayName), lower(c.email))
from Customer c
```

to provide an explicit fallback.

### 14.1. Do Not Confuse NULL with an Empty String

- `NULL`: no value.
- `''`: zero-length string.
- `'   '`: whitespace string.

`trim('   ')` may return an empty string without turning it into null. If empty strings should be treated as missing data, combine with `nullif(trim(...), '')`:

```hql
select coalesce(
    nullif(trim(c.displayName), ''),
    c.email
)
from Customer c
```

### 14.2. Databases Can Differ on Collation and Unicode

`lower()`/`upper()` are affected by database collation/locale and Unicode rules. Do not assume byte-for-byte identical results with Java's `String.toLowerCase()` in every locale.

If case-insensitive comparison is required by business rules, define normalization/collation explicitly and test with real Unicode data.

## 15. Return Types and Type Casting in Queries

When invoking functions, know the types expected by both Hibernate and the database.

Example:

```hql
select cast(o.total as BigDecimal)
from PurchaseOrder o
```

Or a custom function:

```hql
select app_tax(o.total, :rate)
from PurchaseOrder o
```

If the function registry declares the wrong return type, errors may occur during:

- Query compilation/type checking.
- JDBC extraction/conversion.
- DTO constructor projection.
- Arithmetic/comparison.
- Runtime casts in Java code.

With a typed projection:

```java
List<BigDecimal> totals = em.createQuery("""
    select cast(o.total as BigDecimal)
    from PurchaseOrder o
    """, BigDecimal.class)
  .getResultList();
```

Ensure `BigDecimal.class` matches the actual type Hibernate returns.

### 15.1. Numeric Precision and Scale

`SUM(DECIMAL)` may return a different precision/scale than the source column depending on the DBMS. Never coerce monetary values into `double`/`Double`; use `BigDecimal` and explicit rounding rules.

Custom functions may return `NUMERIC`, `DECIMAL`, `BIGINT`, `DOUBLE PRECISION`, or vendor types. Descriptors must reflect the actual database return type.

### 15.2. Temporal Return Types

Truncate/extract/date-arithmetic functions may return `DATE`, `TIMESTAMP`, `INTEGER`, or other types depending on the function. Do not map `date_trunc()` to `LocalDate` if the database actually returns a timestamp. Verify the JDBC type, Hibernate type, and DTO projection.

## 16. Parameter Binding for Functions

Safe example:

```java
List<Customer> customers = em.createQuery("""
    select c
    from Customer c
    where function('normalize_customer_code', c.code) = :code
    """, Customer.class)
  .setParameter("code", normalizedCode)
  .getResultList();
```

Do not concatenate strings:

```java
// Avoid:
String hql =
    "select c from Customer c where c.name = '" + userInput + "'";
```

For user-selected function names, columns, operators, or sort directions, parameter binding cannot substitute identifiers. Use a whitelist:

```java
String functionName = switch (requestedMode) {
    case "NORMALIZED" -> "app_normalize";
    case "RAW" -> "app_identity";
    default -> throw new IllegalArgumentException("Unsupported mode");
};
```

Then use controlled query templates or separate queries. Never let users pass arbitrary SQL function names into `function()`.

## 17. Function Registration and Multi-Dialect Testing

If an application supports both PostgreSQL and SQL Server, the same logical HQL function may require separate renderers.

A strategy:

```text
HQL: app_truncate_day(order.createdAt)
           |
           +-- PostgreSQL descriptor
           |       → date_trunc('day', ?1)
           |
           +-- SQL Server descriptor
                   → CONVERT(date, ?1)
```

What to test:

- Is the function registered at bootstrap?
- Does the query parser recognize the function name?
- Are argument count and types correct?
- Is the SQL renderer appropriate for the dialect?
- Does the database actually have the required function/extension?
- Is the JDBC/Hibernate return type accurate?
- Are null and edge-case semantics consistent?
- Does the function in `WHERE`/`ORDER BY` yield an acceptable query plan?

Do not use H2 as sole proof for PostgreSQL functions. Testcontainers with the exact DBMS/major version catches differences in functions, JSON, date arithmetic, collation, and return types.

## 18. Writing Integration Tests for Custom Functions

Suppose we registered:

```hql
app_normalize_code(c.code)
```

The test can do:

```java
@Test
void registeredFunctionCanBeUsedInHql() {
    try (EntityManager em = emf.createEntityManager()) {
        String normalized = em.createQuery("""
            select app_normalize_code(c.code)
            from Customer c
            where c.id = :id
            """, String.class)
            .setParameter("id", 10L)
            .getSingleResult();

        assertEquals("abc-123", normalized);
    }
}
```

Test fixtures must:

- Bootstrap `EntityManagerFactory` with `FunctionContributor` discovered.
- Include the service descriptor on the test runtime classpath.
- Seed `Customer#10` with the corresponding code.
- Ensure the database has the SQL function/expression rendered by the descriptor.
- Verify result types and null behavior.

If the function renders to `lower(trim(?1))`, no stored function is needed in the database. If the descriptor renders `normalize_customer_code(?1)`, the DB must contain that stored function.

### 18.1. Testing Contributor Discovery

A common bug is creating the contributor class without packaging the service file. You can verify bootstrap logs or execute an HQL query calling the function.

If the query reports an "unrecognized function" or a semantic function resolution error, check:

1. Interface name `org.hibernate.boot.model.FunctionContributor`.
2. Fully qualified class name in `META-INF/services`.
3. Artifact/JAR contains the service resource file.
4. Contributor has an accessible no-arg constructor for ServiceLoader.
5. Hibernate version has the corresponding extension point/API.
6. No errors occur inside `contributeFunctions()`.

## 19. Functions in the Criteria API

Jakarta Criteria API provides `CriteriaBuilder.function()`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<String> cq = cb.createQuery(String.class);

Root<Customer> customer = cq.from(Customer.class);

Expression<String> normalized = cb.function(
    "normalize_customer_code",
    String.class,
    customer.get("code")
);

cq.select(normalized);

List<String> codes = em.createQuery(cq).getResultList();
```

This invokes a function by name via the Criteria API. However, the Criteria API does not automatically guarantee the function exists in the database or that Hibernate knows its return type/special SQL rendering. Registering the function in Hibernate remains helpful when custom metadata/renderers are needed.

`String.class` is the expected result type for the Criteria query; it must match the real function.

## 20. Functions in Projections and DTOs

Functions can be used in constructor projections:

```java
public record CustomerSummary(
    Long id,
    String normalizedCode
) {}
```

HQL:

```hql
select new com.example.dto.CustomerSummary(
    c.id,
    app_normalize_code(c.code)
)
from Customer c
```

With record projections via typed/dynamic instantiation APIs, syntax support depends on the Hibernate version and constructor mapping rules. Ensure the function return type matches the constructor parameter.

If a function is solely for display formatting, doing it in Java after fetching is sometimes simpler. Yet if the function is used in `WHERE`, `ORDER BY`, `GROUP BY`, or pagination, database semantics must be considered to avoid altering results.

## 21. Functions in `WHERE`, `ORDER BY`, and `GROUP BY`

Functions are not restricted to `SELECT`.

### 21.1. WHERE

```hql
select c
from Customer c
where lower(c.email) = :normalizedEmail
```

### 21.2. ORDER BY

```hql
select c
from Customer c
order by lower(c.displayName), c.id
```

### 21.3. GROUP BY

```hql
select lower(c.status), count(c)
from Customer c
group by lower(c.status)
```

### 21.4. HAVING

```hql
select lower(c.status), count(c)
from Customer c
group by lower(c.status)
having count(c) >= :minimum
```

If the function can return null, evaluate null grouping/ordering semantics. If the query requires stable pagination, add a unique tie-breaker like `id` to `ORDER BY`.

## 22. Date/Time Functions and Timezones

Temporal functions easily introduce business bugs when applications operate across timezones.

Example:

```hql
select current_timestamp
from PurchaseOrder o
```

The timestamp may come from database/session timezone semantics. Meanwhile, Java's:

```java
Instant.now()
```

reads the JVM clock and represents an instant. The two can differ due to clock skew or timezone conversion.

When filtering orders by business date:

```hql
where o.createdAt >= :start
  and o.createdAt < :end
```

computing `start` and `end` in Java according to the business timezone and binding them as parameters is usually clearer:

```java
Instant start = businessDate.atStartOfDay(zone).toInstant();
Instant end = businessDate.plusDays(1).atStartOfDay(zone).toInstant();
```

This avoids relying on `date(created_at)` and lets the database utilize range indexes better. Ensure timestamp column mappings and database session timezones are well defined.

## 23. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| HQL reports unrecognized function | Function missing from HQL registry or wrong name/syntax | Use built-in, `function()`, or register contributor |
| SQL executes but DB reports function does not exist | Database missing stored function/extension | Deploy required migration/extension |
| Typed query conversion error | Wrong return type descriptor | Register accurate return type or cast explicitly |
| Runs on PostgreSQL but fails on SQL Server | Vendor-specific function/syntax | Dialect-specific renderer or separate native query |
| Contributor is not invoked | Missing `META-INF/services` or wrong classpath | Check service loading and artifact |
| `function()` returns unclear type | Hibernate lacks descriptor metadata | Register descriptor or cast |
| Function name injection | Concatenating function name from input | Whitelist identifiers/function names |
| Slow `lower(column)` | Ordinary index does not fit expression | Expression index/normalized column, check EXPLAIN |
| Date filter bypasses index | Applying function to timestamp column in WHERE | Use range predicate |
| `trim()` returns unexpected values | Different null/empty/Unicode whitespace rules | Define semantics and test data |
| Aggregate returns different precision | Different DBMS type derivation | Use `BigDecimal`, explicit cast/rounding |
| JSON function fails | Different DBMS/type/path syntax | Check mapping, dialect, and database function |
| Legacy HQL `registerFunction()` fails to compile | Hibernate major version API changed | Migrate to `FunctionContributor`/matching API |
| Criteria function does not work | Criteria passes name but DB lacks function/renderer | Register function or use DB-valid native function |

## 24. Workflow for Choosing How to Call a Function

Before adding a function to HQL, check:

**Step 1 — Is there a standard JPQL function?** If yes, prefer it for portability.

**Step 2 — Does your Hibernate version have a suitable built-in?** Check the HQL reference/Javadoc for your exact version.

**Step 3 — Does the function exist only in the database?** You can use `function('name', ...)` if syntax and return type are simple enough.

**Step 4 — Is it reused across many queries?** Consider `FunctionContributor` for a centralized logical name, type metadata, and SQL rendering.

**Step 5 — Are there dialect differences?** Register dialect-specific renderers or deploy stored functions with a consistent contract across DBMSs.

**Step 6 — What is the return type?** Check SQL type, Hibernate type, Java projection, and precision.

**Step 7 — Do null/collation/timezone semantics matter?** Define semantics clearly and test edge cases.

**Step 8 — Does the function affect indexes?** Check the query plan and consider expression indexes/range predicates.

**Step 9 — Is user input used in the query structure?** Bind values; whitelist function/identifier names.

**Step 10 — Test on a real DBMS.** Verify bootstrap registration, SQL, results, and performance.

## 25. Practice Exercises

### Exercise 1 — Email Normalization

Write HQL to find customers by email case-insensitively.

**Answer:**

```hql
select c
from Customer c
where lower(c.email) = lower(:email)
```

### Exercise 2 — Extracting Order Creation Year

Use a modern HQL function to extract the year from `createdAt`.

**Answer:**

```hql
select extract(year from o.createdAt)
from PurchaseOrder o
```

Check Hibernate version/dialect if running across different DBMSs.

### Exercise 3 — Fallback Value

If `displayName` is null or whitespace, use email.

**Illustrative answer:**

```hql
select coalesce(
    nullif(trim(c.displayName), ''),
    c.email
)
from Customer c
```

### Exercise 4 — Calling a Database-Specific Function

The database has `normalize_customer_code(code)`. How do you call it in HQL?

**Answer:**

```hql
select function('normalize_customer_code', c.code)
from Customer c
```

The function must exist in the database.

### Exercise 5 — Function Used in Many Places

The same `lower(trim(code))` logic appears in 50 queries. What should you consider?

**Answer:** Register a logical name via `FunctionContributor`/`FunctionRegistry` to centralize type/rendering and reuse; or use the built-in expression directly if no extension is needed.

### Exercise 6 — Contributor Not Discovered

HQL reports `app_normalize_code` is unknown even though the contributor class exists. What should you check?

**Answer:** Service descriptor `META-INF/services/org.hibernate.boot.model.FunctionContributor`, FQCN, classpath, JAR resources, and Hibernate version.

### Exercise 7 — Function Return Type

A custom function returns `NUMERIC`, yet the query declares `String.class`. What is the risk?

**Answer:** Semantic/type mismatch or JDBC extraction/DTO projection errors. Register the proper numeric type or cast explicitly.

### Exercise 8 — Date Filtering

You want to fetch orders for a business day while utilizing the timestamp index. Should you use `date(createdAt) = :date` or a range?

**Answer:** Usually `createdAt >= :start AND createdAt < :end`, with boundaries computed in the business timezone.

### Exercise 9 — User-Supplied Function Name

Should you pass a query parameter directly into `function(:name, c.code)`?

**Answer:** No. The function name is query structure, not a value parameter. Whitelist allowed functions.

### Exercise 10 — HQL Parses but SQL Fails

`function('jsonb_extract_path_text', ...)` parses, yet the database reports the function does not exist. Why?

**Answer:** HQL merely emits the call; the DBMS/schema must have the function/extension and matching argument types.

## 26. Official References

- [Hibernate ORM User Guide — HQL functions](https://docs.hibernate.org/stable/orm/querylanguage/html_single/#hql-functions): built-in functions, function invocation, aggregates, and HQL expressions.
- [Hibernate ORM User Guide — HQL](https://docs.hibernate.org/stable/orm/querylanguage/html_single/): HQL syntax, data types, functions, window/ordered-set expressions, and query semantics.
- [Hibernate ORM Javadoc — `FunctionContributor`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/boot/model/FunctionContributor.html): extension point for registering functions in Hibernate.
- [Hibernate ORM Javadoc — `FunctionContributions`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/boot/model/FunctionContributions.html): accessing function registry, type configuration, and dialect-related contributions.
- [Hibernate ORM Javadoc — `SqmFunctionRegistry`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/query/sqm/function/SqmFunctionRegistry.html): registering function descriptors/patterns and looking up functions.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): JPQL built-in functions, `FUNCTION` invocation, Criteria API, and query expressions.
- [Jakarta Persistence 3.2 — `CriteriaBuilder.function`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/criteria/CriteriaBuilder.html): invoking database functions in the Criteria API.
- [PostgreSQL Documentation — String Functions](https://www.postgresql.org/docs/current/functions-string.html): PostgreSQL string function semantics.
- [PostgreSQL Documentation — Date/Time Functions](https://www.postgresql.org/docs/current/functions-datetime.html): temporal functions, timezones, and date arithmetic.

`FunctionContributor`, `FunctionRegistry`, and many extended HQL functions are Hibernate-specific. Vendor-specific SQL functions depend on the DBMS. Always cross-check documentation for your exact Hibernate major version and database dialect; advanced descriptor registration snippets may need adjustment across API versions.

## Conclusion

HQL provides standard JPQL functions for strings, numbers, date/time, nulls, and aggregates; Hibernate adds many advanced expressions/functions; and databases offer specialized functions for JSON, date truncation, aggregation, or application stored functions. When you only need to invoke a simple database function, `function('name', ...)` may suffice. When you need a reusable logical name, explicit return types, or dialect-specific SQL rendering, register the function via `FunctionContributor` and `FunctionRegistry` in modern Hibernate.

Choose functions based on **semantics, return types, null behavior, portability, and query plans**. Bind values with parameters, whitelist function/identifier names, inspect index usage when applying functions to columns, and run integration tests against a real DBMS. A query that parses does not guarantee the database has the function, the data types match, or performance is good; generated SQL and results on your exact Hibernate version/dialect are the evidence you must verify.
