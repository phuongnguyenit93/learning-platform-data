# Validate procedure argument: validating stored procedure arguments to prevent injection

Stored procedures and database functions are commonly used to centralize business logic, reuse queries, and control data access privileges. An API may call a procedure to search orders, create purchase orders, update inventory, export reports, or run administrative tasks. Values passed into a procedure can originate from JSON requests, forms, CSV files, partner webhooks, message queues, or previously stored database tables.

**Validate procedure argument** is the process of verifying each parameter has the right **data type, value domain, structure, semantics, and permitted scope** before use. However, input validation alone is not enough to prevent SQL injection: if a procedure concatenates a parameter into a dynamic SQL string and executes it, untrusted data can still become **query syntax**.

This lesson belongs to the **Stored procedure** chapter of the injection prevention module. The focus is on designing parameter contracts, distinguishing static SQL from dynamic SQL, passing values via binding, allowlisting identifiers/operators, enforcing database privileges, and testing both the application call path and the procedure code.

## 1. Learning objectives

After studying this lesson, you can:

- Explain why **stored procedures do not automatically prevent SQL injection**, even when the application invokes them through a parameterized API.
- Classify parameters into **business values**, **query structure choices**, and **privilege context**.
- Validate types, NULLs, lengths, precision/scale, ranges, enums, dates/times, JSON, and parameter lists.
- Write safe static SQL and dynamic SQL logic in PostgreSQL PL/pgSQL, understanding how to use **EXECUTE ... USING**.
- Apply **sp_executesql** with typed parameters and column-name allowlists when using SQL Server.
- Identify risks from **SECURITY DEFINER/INVOKER**, `EXECUTE` privileges, `search_path`, dynamic identifiers, and check-then-update patterns in transactions.
- Design tests for injection flaws, type mismatches, precision loss, privilege escalation, pre-stored data, and concurrency scenarios.

## 2. Where does a stored procedure sit on the trust boundary?

Suppose a client sends a product search request:

~~~json
{
  "category": "books",
  "sort": "newest",
  "maxRows": 20
}
~~~

The application parses the JSON and invokes a stored procedure or database function. At invocation time, the database receives **parameter values**; they do not automatically gain authority to decide table names, column names, SQL commands, or the caller's identity.

~~~mermaid
flowchart TD
    A["Client, partner, CSV, queue<br/>untrusted input"] --> B["API parser / schema<br/>byte limit, type, range"]
    B --> C["Authentication and authorization<br/>tenant, owner, operation"]
    C --> D["Driver calls procedure<br/>parameters bound"]
    D --> E["Procedure validation<br/>NULL, enum, range, field relationships"]
    E --> F{"What kind of query does the procedure use?"}
    F --> G["Static SQL: values are variables/parameters"]
    F --> H["Dynamic SQL: allowlisted structure<br/>and value binding"]
    G --> I["DB permissions, constraints,<br/>transaction, resource limits"]
    H --> I
~~~

There are **two data → syntax boundaries** to inspect separately:

1. **Application → procedure call:** The application must invoke the procedure via a parameterized API, without concatenating untrusted values into a **CALL/EXEC** string.
2. **Inside procedure → SQL engine:** The procedure must not place parameters into dynamic SQL via string concatenation. If dynamic SQL is required, separate allowed identifiers/structure from **bound values**.

There is also an **identity → data privilege** boundary. A procedure may run with definer privileges or under an altered execution context; choosing the wrong privileges can cause leaks or out-of-scope updates even without injection.

## 3. Four distinct validation layers

| Layer | Question | Example |
| --- | --- | --- |
| **Type and structure** | Does the parameter match its declared type? | `quantity` is an integer, not a JSON object |
| **Value and relationships** | Is the parameter within the business domain? | `1 ≤ quantity ≤ 1000`; `from` before `to` |
| **Query structure** | Can input dictate identifiers, operators, or SQL text? | `sort` is only an enum mapped to fixed columns |
| **Authorization** | Which objects may the subject operate on? | Order belongs to a tenant the caller is authorized for |

A valid value **does not by itself prove authorization**. A parameterized query structure **does not by itself ensure valid business conditions**. A procedure can have a strict schema and still suffer injection if it uses SQL text concatenation.

### Distinguishing three argument categories

1. **Business values:** `email`, `orderId`, `amount`, `maxRows`, `category`. These values should be bound into SQL and domain-validated.
2. **Structural choices:** `sortKey`, `reportType`, `filterOperator`, `groupBy`. These parameters must only select **code-defined query templates or identifiers**, never be used directly as SQL fragments.
3. **Privilege context:** `tenant`, `principal`, `role`, or data target. Must be established/verified on the server or database; never treat a client-declared **actorId** or **tenantId** parameter as proof of authorization.

An API should not have an argument named **sqlFragment** or **whereClause** allowing clients to supply arbitrary query code, unless the product explicitly provides a controlled DSL with dedicated authorization.

## 4. What should a parameter contract describe?

Before implementing a procedure, specify each parameter clearly:

| Attribute | Question to specify | Example |
| --- | --- | --- |
| Name and position | Passed by name or by position? | `p_category`, `p_max_rows` |
| Type | What are the SQL type and API type? | `text`, `integer`, `uuid`, `numeric` |
| NULL/default | Is NULL valid? What does omitting the field mean? | `p_status` may be NULL to skip filtering |
| Length | Measured in bytes or characters? Could it truncate before validation? | `category` max 40 characters |
| Range | Are min/max bounds inclusive? | `maxRows` from 1 to 100 |
| Enum | What values/branches are permitted? | `newest`, `price_low` |
| Precision/scale | How are decimals, currency, and fractions checked? | `numeric(12,2)`, money in cents |
| Relationships | Must parameters be consistent with one another? | `start_at` earlier than `end_at` |
| Authorization | Who may call it, on which objects? | account authorized on the tenant |
| Side effects | Does the procedure read, write, delete, or call external systems? | modify inventory, delete data |
| Resource budget | Does the query cap rows, time, or ID count? | max 100 results |

**All thresholds in this lesson are illustrative examples**, not mandatory standards. Production systems must base limits on business requirements, data characteristics, capacity, and the rules of the database in use.

### 4.1. Checking NULL and empty values

SQL uses three-valued logic: **TRUE**, **FALSE**, and **UNKNOWN**. A condition such as:

~~~sql
-- If p_max_rows is NULL, this comparison does not return TRUE:
p_max_rows < 1
~~~

does not catch NULL via ordinary range checks. Therefore, for required parameters, check explicitly:

~~~sql
IF p_max_rows IS NULL
   OR p_max_rows < 1
   OR p_max_rows > 100
THEN
    RAISE EXCEPTION 'invalid max rows';
END IF;
~~~

For optional parameters, explicitly define whether **NULL** means "apply no filter," "use default," or "invalid." Never silently treat an empty string as NULL unless the contract specifies so.

### 4.2. SQL types do not replace domain validation

An **integer** parameter can still hold negative values, 0, or huge numbers. **text** can still hold millions of characters or special syntax. A **uuid** may be well-formed yet belong to someone else's resource. **numeric** can be type-valid yet exceed business quotas.

Data types are a necessary condition, not the complete contract.

### 4.3. Pitfalls before the procedure even runs validation

Some drivers/databases coerce, round, or truncate data **before the procedure body runs**. For example:

- A value received into a fixed-length string parameter may already be truncated according to DB/driver semantics.
- A decimal string may be converted to a numeric type before the procedure sees the original representation.
- A timestamp may have had its timezone or precision altered.
- A large ID passed through a JavaScript `Number` can lose precision before reaching the database.

Therefore, validate **both at the API and inside the procedure**, and ensure parameter binding types/lengths match the contract. Validation inside the procedure cannot inspect the original data if information was lost beforehand.

## 5. PostgreSQL: safe static SQL function example

In PostgreSQL, a **stored procedure** is called with **CALL**; a **function** is typically called with **SELECT** and fits returning row sets. Argument validation and dynamic SQL injection prevention apply to both object types. The first example uses a **table-returning function** to illustrate a read query, followed by dynamic SQL and procedures with side effects.

Suppose table **app.products** has columns **id**, **name**, **category**, **created_at**, and **price_cents**. Catalog lookup supports only **books**, **home**, **tools**, and at most 100 rows:

~~~sql
CREATE OR REPLACE FUNCTION app.find_catalog(
    p_category text,
    p_max_rows integer
)
RETURNS TABLE (
    product_id bigint,
    product_name text
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $fn$
BEGIN
    IF p_category IS NULL
       OR p_category NOT IN ('books', 'home', 'tools') THEN
        RAISE EXCEPTION 'invalid category'
            USING ERRCODE = '22023';
    END IF;

    IF p_max_rows IS NULL
       OR p_max_rows < 1
       OR p_max_rows > 100 THEN
        RAISE EXCEPTION 'invalid max_rows'
            USING ERRCODE = '22023';
    END IF;

    RETURN QUERY
    SELECT p.id, p.name
    FROM app.products AS p
    WHERE p.category = p_category
    ORDER BY p.id
    LIMIT p_max_rows;
END;
$fn$;
~~~

**Why is there no SQL injection in the static query?** The **SELECT ... WHERE ... LIMIT ...** statement is static SQL; **p_category** and **p_max_rows** are used as **value variables** in PL/pgSQL, not concatenated into SQL text. Quotes inside a category cannot change the query structure.

**Why is validation still needed?** The function supports only three categories, limits rows to 1–100, and rejects NULL. The `text`/`integer` types alone do not express those rules. Validation protects semantics and cost, while static SQL protects the syntax boundary.

**Illustration limits:** Database, schema, table, and `SELECT` privileges must be configured separately. **SECURITY INVOKER** uses the calling role's privileges; an account lacking table read access cannot run it, which should be designed intentionally. For tenant-scoped data, add appropriate owner/tenant controls.

### 5.1. Calling the function with parameter binding in the application

Node.js example with **pg**:

~~~typescript
const result = await pool.query(
  "SELECT product_id, product_name FROM app.find_catalog($1, $2)",
  [validatedCategory, validatedMaxRows]
);
~~~

Never call the function by concatenating:

~~~typescript
// UNSAFE: still builds SQL text from user data.
const sql =
  "SELECT * FROM app.find_catalog('" +
  req.body.category +
  "', " +
  req.body.maxRows +
  ")";

await pool.query(sql);
~~~

A properly written procedure can still be exposed at the **call layer** if the application concatenates SQL text. Inspect both ends: the driver API and the database logic.

### 5.2. Static SQL is usually the preferred choice

If only three optional filters are needed, dynamic SQL is often unnecessary. You can write static SQL branches or parameterized predicates, provided every path preserves authorization. Dynamic SQL should appear only when structure genuinely varies, such as a selectable set of sort columns or predefined report variants.

## 6. PostgreSQL: dynamic SQL and EXECUTE ... USING

Many procedures need to pick a sort column or part of the query structure based on input. This is where bugs frequently appear:

~~~sql
-- UNSAFE: p_category is concatenated into SQL text.
-- This example only illustrates the anti-pattern.
EXECUTE
    'SELECT id FROM app.products WHERE category = '''
    || p_category
    || '''';
~~~

Even though the procedure declares **p_category text**, concatenating data into SQL text forces the database to re-parse the entire string as a new statement. This creates SQL injection risk.

### 6.1. Keep values in USING, structure in allowlists

Example function allowing **newest** or **price_low**. Column names and sort direction are mapped from predefined options, while category and limit remain bound via **USING**.

~~~sql
CREATE OR REPLACE FUNCTION app.find_catalog_sorted(
    p_category text,
    p_sort text,
    p_max_rows integer
)
RETURNS TABLE (
    product_id bigint,
    product_name text,
    price_cents bigint
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $fn$
DECLARE
    v_sort_column text;
    v_sort_direction text;
BEGIN
    IF p_category IS NULL
       OR p_category NOT IN ('books', 'home', 'tools') THEN
        RAISE EXCEPTION 'invalid category'
            USING ERRCODE = '22023';
    END IF;

    IF p_max_rows IS NULL
       OR p_max_rows NOT BETWEEN 1 AND 100 THEN
        RAISE EXCEPTION 'invalid max_rows'
            USING ERRCODE = '22023';
    END IF;

    IF p_sort = 'newest' THEN
        v_sort_column := 'created_at';
        v_sort_direction := 'DESC';
    ELSIF p_sort = 'price_low' THEN
        v_sort_column := 'price_cents';
        v_sort_direction := 'ASC';
    ELSE
        -- This branch also rejects p_sort = NULL.
        RAISE EXCEPTION 'invalid sort'
            USING ERRCODE = '22023';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT p.id, p.name, p.price_cents
         FROM app.products AS p
         WHERE p.category = $1
         ORDER BY p.%I %s, p.id ASC
         LIMIT $2',
        v_sort_column,
        v_sort_direction
    )
    USING p_category, p_max_rows;
END;
$fn$;
~~~

Analysis:

- **p_sort** is checked with an **IF/ELSIF** branch permitting only two valid options.
- **v_sort_column** and **v_sort_direction** are **code-determined** strings, never taken verbatim from input.
- **format(..., %I, ...)** quotes the column name as a SQL identifier rather than treating it as a text value.
- **%s** inserts the sort direction; safe here because it receives strictly **ASC/DESC** from fixed code branches. Never pass raw `p_sort` into **%s**.
- **$1** and **$2** in the dynamic SQL are placeholders for **USING p_category, p_max_rows**. Values are not concatenated into the SQL statement.
- **ORDER BY p.id ASC** ensures deterministic ordering when multiple rows share the same creation date or price.

**Subtle point:** **format('%L', value)** can quote a SQL literal per PostgreSQL grammar, yet when passing dynamic data into a SQL statement, **EXECUTE ... USING** is usually clearer and less error-prone. **%I** is for identifiers, **%L** is for literals, **%s** inserts raw text; never interchange them and never treat identifier quoting as an authorization mechanism.

### 6.2. What must be allowlisted besides sort?

| Dynamic component | Why not bind like an ordinary value? | Proper design |
| --- | --- | --- |
| Table/schema names | SQL placeholders do not represent identifiers | Map use case to fixed identifiers |
| Column names | Identifiers belong to SQL grammar | Map enum to column name, quote with appropriate API |
| ASC/DESC | SQL keywords | Select constant `ASC` or `DESC` in code |
| JOIN/aggregates | SQL expressions/structure | Use vetted query templates |
| Comparison operators | `>=`, `<`, `=` are syntax | Map enum per field type |
| Comparison values | These are data | Pass via `USING`/binding |
| LIMIT | Numeric value | Range limit and binding |
| JSONPath expression | Separate expression language | Fixed paths or controlled DSL |

**Properly quoted** does not mean **authorized to choose**. Even if a column name is quoted without breaking SQL syntax, the user may not be authorized to sort or group by a sensitive column.

## 7. SQL Server: argument validation and sp_executesql

In SQL Server, stored procedures typically accept parameters declared with **@ParamName**. When dynamic SQL is needed, **sp_executesql** allows binding typed values separately from the executed T-SQL string.

The example below supports only two sort options and at most 100 rows from **dbo.Products**. Dynamic SQL text contains only procedure-mapped column/direction names, while **@Category** and **@MaxRows** are bound separately.

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindCatalog
    @Category nvarchar(40),
    @Sort nvarchar(20),
    @MaxRows int
AS
BEGIN
    SET NOCOUNT ON;

    IF @Category IS NULL
       OR @Category NOT IN (N'books', N'home', N'tools')
    BEGIN
        THROW 50001, 'Invalid category', 1;
    END;

    IF @Sort IS NULL
       OR @Sort NOT IN (N'newest', N'price_low')
    BEGIN
        THROW 50002, 'Invalid sort', 1;
    END;

    IF @MaxRows IS NULL
       OR @MaxRows NOT BETWEEN 1 AND 100
    BEGIN
        THROW 50003, 'Invalid max rows', 1;
    END;

    DECLARE @Column sysname;
    DECLARE @Direction nvarchar(4);

    IF @Sort = N'newest'
    BEGIN
        SET @Column = N'created_at';
        SET @Direction = N'DESC';
    END
    ELSE
    BEGIN
        SET @Column = N'price_cents';
        SET @Direction = N'ASC';
    END;

    DECLARE @Sql nvarchar(max) =
        N'SELECT TOP (@Take) id, name, price_cents
          FROM dbo.Products
          WHERE category = @Cat
          ORDER BY ' + QUOTENAME(@Column)
          + N' ' + @Direction + N', id ASC;';

    EXEC sys.sp_executesql
        @Sql,
        N'@Take int, @Cat nvarchar(40)',
        @Take = @MaxRows,
        @Cat = @Category;
END;
~~~

**Why use QUOTENAME?** It quotes an identifier for SQL Server syntax. However, `QUOTENAME` **does not verify authorization to pick a column name** and has input limits for identifier names. In this example, **@Column** is drawn solely from two internal values, so raw column names from the request are never accepted.

**Why is sp_executesql not an automatic shield?** If a developer concatenated **@Category** into **@Sql** before calling **sp_executesql**, data has already become syntax. Only parts declared and passed through the parameter list of **sp_executesql** are bound separately.

**Why is validation also needed at the API?** An **nvarchar(40)** parameter does not guarantee the procedure observes exact original text longer than 40 characters after conversion steps. The application must enforce length/type limits before calling; the procedure then validates what it actually receives.

In SQL Server, design **EXECUTE** rights, table permissions, ownership chaining, **EXECUTE AS**, module signing, and transactions per policy. Procedure execution privilege does not automatically authorize every user to access every related row.

### 7.1. Anti-pattern with string EXEC

~~~sql
-- UNSAFE: @Email is concatenated directly into T-SQL text.
DECLARE @Sql nvarchar(max) =
    N'SELECT id FROM dbo.Accounts WHERE email = '''
    + @Email + N'''';

EXEC (@Sql);
~~~

Fix when SQL structure does not need to vary:

~~~sql
SELECT id
FROM dbo.Accounts
WHERE email = @Email;
~~~

If dynamic SQL is unavoidable:

~~~sql
DECLARE @Sql nvarchar(max) =
    N'SELECT id FROM dbo.Accounts WHERE email = @EmailArg';

EXEC sys.sp_executesql
    @Sql,
    N'@EmailArg nvarchar(254)',
    @EmailArg = @Email;
~~~

**Static SQL is the simpler choice** when no structural dynamism is needed. Not every stored procedure needs dynamic SQL.

## 8. Validating at API, driver, and procedure: distinct responsibilities

Multi-tier validation is not pointless duplication. Each tier protects a different moment and risk class.

| Tier | What to control | Why needed at that tier |
| --- | --- | --- |
| Edge/API ingress | Body size, timeout, rate limit | Stop resource exhaustion before parsing |
| Parser/schema | JSON types, unknown fields, element counts | Keep malformed data out of domain logic |
| Domain/application | Ranges, enums, business permissions | Has user, tenant, and operation context |
| Driver call | Bind exact types/sizes and call fixed procedure | Avoid manual `CALL`/`EXEC` strings or precision loss |
| Procedure | NULL, ranges, parameter combinations, object state | Protects when multiple callers invoke the procedure |
| Static/dynamic SQL | Binding and identifier allowlists | Prevent data from becoming SQL syntax |
| Database constraints | Final invariants | Preserve integrity if procedures are bypassed |
| Database role/transaction | Privileges, isolation, timeout | Reduce blast radius, prevent race conditions |

### 8.1. Avoid loose type coercion

On the JavaScript side:

~~~javascript
Number("")           // 0
Number("0x10")       // 16
parseInt("12extra")  // 12
~~~

If the contract requires a JSON integer from 1 to 100, those strings should be rejected at the API rather than ambiguously converted. When accepting numbers in query strings or form data, use a strict decimal parser and explicit published rules.

In the database, do not rely on accidental cast errors as your sole validation mechanism. Distinguish input errors from internal errors; log safely and return appropriate error codes.

### 8.2. Very large numbers and precision

In JavaScript, integers outside **Number.isSafeInteger** can lose precision. A large `orderId` or multi-digit monetary amount should be sent in a digit-preserving wire format, such as a validated decimal string converted to `BigInt`/decimal appropriately.

With **numeric(p,s)**, explicitly define digit count, precision, and rounding policy. Never let data be silently rounded in ways that alter money or business limits; if rounding is required, publish the algorithm and exact stage.

### 8.3. Strings and Unicode

Length may be measured in UTF-8 bytes, UTF-16 code units, Unicode code points, or graphemes. API contracts and SQL types must agree on how length is measured. An **nvarchar(40)** in SQL Server has different semantics from **text** in PostgreSQL and HTTP byte limits.

If a parameter is a **technical code**, prefer a narrow pattern/enum. If it is a person's name, address, or description, Unicode characters and quotes can be completely valid; keep them as data and bind them rather than blindly banning characters out of fear of injection.

### 8.4. Dates, times, and intervals

For **startAt/endAt**, verify:

- Both have permitted formats and timezones.
- **startAt < endAt** per contract.
- The interval does not exceed limits, e.g., maximum 90 days.
- Timestamps do not fall outside authorized data ranges.
- **timestamp/timestamptz/datetimeoffset** types match business semantics.

Do not mix milliseconds and seconds, or assume "90 calendar days" always equals 90 × 24 hours across all timezones.

## 9. Procedures accepting JSON, arrays, or table-valued parameters

Not all procedures accept only scalars. A feature may pass ID lists, JSON arrays, or table-typed parameters. Greater flexibility demands stronger control over **structure and resources**.

### 9.1. JSON arguments

A procedure may accept JSON containing filters. If code extracts a **whereSql**, **tableName**, or **jsonPath** field and concatenates it into dynamic SQL, a JSON parser will not prevent injection.

Proper design:

~~~json
{
  "statuses": ["paid", "pending"],
  "sort": "newest",
  "maxRows": 20
}
~~~

The procedure/application must verify:

1. JSON is an object, not an out-of-contract array or null.
2. Only declared fields are present with valid types.
3. The status list respects a maximum element count; each status belongs to an enum.
4. Sort selects only a mapped query template.
5. `maxRows` is an integer within range.
6. Any value used in SQL is bound or referenced as a variable.
7. Tenant/owner constraints and field-level permissions always apply.

When parsing JSON with database functions, understand how they handle duplicate keys, NULLs, type conversions, and parse errors. If duplicate keys must be forbidden, validate **raw JSON before converting to a type that discards duplicates**.

### 9.2. Arrays and ID lists

For example, a bulk-delete API receives a list of IDs. Beyond validating each ID's type, also:

- Cap ID count, total bytes, and duplicates.
- Confirm each resource lies within authorized scope.
- Never build **IN (id1,id2,...)** strings by concatenation.
- Use array parameters / table-valued parameters supported by the DB, or safely created and managed temporary tables.
- Define clear atomic vs. partial-success behavior.

In PostgreSQL, a static query can use array types and **ANY**:

~~~sql
SELECT id, status
FROM app.orders
WHERE tenant_id = p_authorized_tenant
  AND id = ANY(p_order_ids);
~~~

This illustrates only array syntax; ensure **p_order_ids** is strictly typed and element-capped, and **p_authorized_tenant** comes from a verified authentication context. Never accept an arbitrary tenant from a request as proof of permission.

### 9.3. SQL Server table-valued parameters

SQL Server allows passing record lists as a **table-valued parameter (TVP)** defined by a user-defined table type. It is cleaner than concatenating an ID list into SQL text, yet TVPs still require row-count limits, per-row validation, authorization checks, and transaction handling.

**Passing a typed table is a data representation, not access authorization.**

## 10. Authorization and procedure execution privileges

A procedure may execute with broader privileges than the application expects. Injection risk becomes much more severe if the procedure holds privileges to read or alter sensitive data.

### 10.1. PostgreSQL SECURITY INVOKER and SECURITY DEFINER

- **SECURITY INVOKER**: the function runs with the calling role's privileges; this is the PostgreSQL default for functions and fits many ordinary cases.
- **SECURITY DEFINER**: the function runs with the privileges of the owning role, so you must strictly control who can invoke it and which objects it can access.

For **SECURITY DEFINER** functions, pay close attention to **search_path**, schemas writable by untrusted roles, shadowed objects, and indirectly invoked functions. Set `search_path` to trusted schemas only with proper **pg_temp** handling, and schema-qualify critical objects.

A high-privilege function accepting arbitrary table names or SQL fragments can create far greater risk than a simple data read query.

Never use an overly broad owning role unless necessary. Revoke unnecessary `EXECUTE` privileges, grant only to the intended group, and control who can alter functions/schemas.

### 10.2. SQL Server EXECUTE AS and ownership chaining

In SQL Server, procedures may benefit from **ownership chaining**, run with **EXECUTE AS**, or be module-signed to grant scoped privileges. Whichever model you choose, understand **which principal holds read/write permissions at statement execution time**.

Dynamic SQL can change the permission-checking path compared to static SQL. Never equate `EXECUTE` permission on a procedure with authorization across every table or resource it touches.

### 10.3. Client-declared identity is not authorization

Example:

~~~json
{
  "actorId": "user-123",
  "tenantId": "tenant-A",
  "orderId": "order-789"
}
~~~

These strings are client-supplied data. If the application forwards them straight into a high-privilege procedure and the procedure treats **tenantId** as proof of authorization, callers can swap tenants to affect other data.

Establish identity from a trusted authentication mechanism; verify object ownership and roles on the server/database; and enforce predicates scoping operations to permitted data. In connection-pooled systems, session context must be set/cleared or transaction-scoped properly to prevent leakage across requests.

## 11. Validation cannot replace transactions and consistency

Procedures updating inventory, balances, quotas, or order statuses often run checks against current state. Those checks can be disrupted by concurrent transactions.

### 11.1. Check-then-act flaws

A common pattern:

~~~text
T1: Read available = 5
T2: Read available = 5
T1: Check requested 4 <= 5
T2: Check requested 4 <= 5
T1: Subtract 4
T2: Subtract 4
~~~

Without proper transaction isolation and update predicates, inventory can be over-deducted even though each request's **quantity** was within range.

### 11.2. Atomic conditional update example

An illustrative PostgreSQL pattern placing the condition inside the `UPDATE` statement:

~~~sql
UPDATE app.inventory AS i
SET available = i.available - p_quantity
WHERE i.product_id = p_product_id
  AND i.available >= p_quantity;
~~~

After the `UPDATE`, check **FOUND** or affected row count via the procedure language's API, and handle out-of-stock, missing ID, or unauthorized cases per policy. **p_quantity** must already be validated as a positive integer within bounds; the product must belong to authorized scope.

Attaching the condition to `UPDATE` reduces race risks compared to **SELECT available** followed by an **unconditional UPDATE**. However, complex workflows still need transactions, isolation, locks, or optimistic concurrency control matching the data model.

### 11.3. Database constraints as the last line of defense

~~~sql
ALTER TABLE app.inventory
ADD CONSTRAINT inventory_available_nonnegative
CHECK (available >= 0);
~~~

Constraints reject invalid states even when another write path bypasses the API. They do not govern who may adjust inventory, nor do they prevent dynamic SQL injection. Combine constraints with privileges, transactions, and binding.

## 12. Common mistakes

### Mistake 1: "Procedures are automatically immune to SQL injection"

False. Procedures containing **EXECUTE/EXEC** on strings concatenated from input are still injectable. Replacing a query in the API with a procedure call does not remove the data → syntax boundary inside the database.

### Mistake 2: "The parameter is text, so it can be concatenated into dynamic SQL"

Wrong. Type `text` only indicates data type. A text string can still contain SQL-significant characters. Use **EXECUTE ... USING** (PL/pgSQL), **sp_executesql** with parameters (SQL Server), or the DB's prepared statement mechanism.

### Mistake 3: "We used QUOTENAME / %I, so no allowlist is needed"

Identifier quoting produces **valid identifier syntax**, not proof that the column/table is authorized to query. If clients can choose any table, they can still access out-of-scope data or trigger expensive queries even with quoted identifiers.

### Mistake 4: "Values are bound, so all query branches are properly authorized"

SQL can be completely parameterized while an **OR** branch missing a tenant predicate still reads unauthorized data. Inspect `AND`/`OR` logic, `JOIN`s, owner filters, and side effects.

### Mistake 5: "The procedure validates everything, so the API doesn't need checks"

False. Oversized inputs can exhaust resources before the procedure runs; type coercion can discard original values; some fields may be truncated before entering the body. API and procedure need matching layers of limits.

### Mistake 6: "Parameters already inside the database are trusted"

A **sortExpression** or **whereSql** field may have been stored in a table by a user via a prepared statement. When a procedure reads it back and concatenates it into dynamic SQL, that is **second-order injection**. Stored data must be revalidated at the sink.

### Mistake 7: "Validation only needs length checks"

A short string can still contain SQL syntax. Length protects schemas and resources, while parameter binding protects syntax. Both solve different problems.

### Mistake 8: "One sanitizer works for SQL, LDAP, HTML, and shell"

There is no single escaping rule across all languages. When data returned from a procedure flows into HTML, templates, shells, or LLMs, it remains untrusted data in the new context. Each sink needs its own API and defense.

## 13. Testing argument validation in procedures

Test suites should verify from **the application calling the procedure** down to **database behavior**, not just HTTP status. Confirm invalid input causes no side effects, leaks no data, and cannot alter SQL grammar.

### 13.1. Boundary value matrix

Suppose parameter **p_max_rows** has domain **1–100**:

| Value | Expectation |
| --- | --- |
| NULL | Reject |
| 0 | Reject |
| 1 | Accept |
| 2 | Accept |
| 99 | Accept |
| 100 | Accept |
| 101 | Reject |
| -1 | Reject |
| 1.5 | Reject at API if contract requires integer |
| "20" | Reject at API if JSON number is mandatory |
| Very large value | Reject or fail with controlled type error |

This table illustrates **boundary value analysis**. For real procedures, test each type's boundaries as well as unexpected driver coercion cases.

### 13.2. Injection, structure, and authorization matrix

| Category | Input/scenario | Expected result |
| --- | --- | --- |
| Value with quotes | Category/name containing quote characters | Treated as a value or rejected per enum; never becomes SQL text |
| SQL fragment in value | String with SQL comments/delimiters | Does not alter query structure |
| Out-of-enum sort | **sort = arbitrary_column** | Rejected before dynamic SQL |
| Free-form table/column name | Client-supplied **tableName** argument | Never forwarded directly as an identifier |
| NULL/wrong type | **maxRows = NULL**, JSON object instead of number | Rejected per contract |
| Out-of-range | Huge `maxRows` | Does not create unbounded query |
| Unknown JSON filter | Out-of-schema field/operator | Reject |
| Oversized array | List of thousands of IDs | Blocked before SQL/TVP or per quota |
| Invalid date range | `startAt` after `endAt` | Reject |
| Large decimal/ID | Number exceeding safe integer or scale | No silent precision loss |
| Cross-tenant | `orderId` belonging to another tenant | Does not read/modify/delete unauthorized record |
| Dynamic SQL | Category with special characters | Value appears in bindings/`USING`, never in SQL fragment |
| SECURITY DEFINER | Low-privilege caller requests sensitive object | Does not expand privileges beyond policy |
| Stored value | Saved filter containing raw SQL | Revalidate; never execute fragment |
| Concurrent updates | Two requests deducting inventory simultaneously | Invariant preserved |
| Database error | Constraint failure or missing data | Handled safely without leaking secrets/SQL internals |

### 13.3. Testing execution and side effects

For every rejected case:

1. Verify no data was modified or deleted unlawfully.
2. Verify no out-of-scope rows or columns were read.
3. Verify dynamic SQL received no fragments from input.
4. Verify the procedure did not unexpectedly elevate privileges or access untrusted schemas.
5. Verify row counts and execution time did not exceed contract limits.
6. Verify errors/logs expose no sensitive SQL text, credentials, or PII.

For valid cases, verify exact returned results even when input contains quotes, Unicode, and special characters. **Blocking all unusual characters** is not evidence of proper injection defense.

### 13.4. Testing the client call path too

If the API uses JDBC, a Node.js driver, Hibernate/JPA, or another connector, tests must verify parameters are genuinely bound through the driver's API. With JDBC, prefer **CallableStatement** with placeholders and typed setters, never building **CALL** via string concatenation. With Node.js, use database driver bindings; with ORMs, inspect raw SQL call paths separately.

Inside the database, integration tests with a low-privilege role and multi-tenant data reveal authorization behavior far better than reading procedure source code alone.

## 14. Procedure review checklist

- [ ] Every argument has a contract for type, NULL, enum, range, length, precision/scale, and units.
- [ ] API validation catches malformed data before the driver coerces or truncates it.
- [ ] The procedure re-checks critical invariants across all call paths.
- [ ] Input values are never concatenated into executed SQL text.
- [ ] Static SQL is preferred when structure does not need to vary.
- [ ] Dynamic SQL uses **EXECUTE ... USING**, **sp_executesql**, or an appropriate binding mechanism.
- [ ] Column/table names, operators, sort directions, `JOIN`s, and functions come from server enums/allowlists.
- [ ] Identifier quoting is used properly without replacing authorization.
- [ ] Identity, tenant, owner, and action privileges are established from a trusted source.
- [ ] **SECURITY DEFINER/INVOKER**, `EXECUTE AS`, schema/`search_path`, and database permissions have been reviewed.
- [ ] JSON/arrays/TVPs are validated for structure, element count, fields/operators, and complexity.
- [ ] `UPDATE`/`DELETE` statements use complete `WHERE` clauses, row-count checks, and transactions.
- [ ] Database constraints, timeouts, quotas, and least-privilege roles are appropriately designed.
- [ ] Saved arguments/filters from databases or queues are revalidated at point of use.
- [ ] Tests cover boundaries, injection, cross-tenant access, concurrent updates, and execution privileges.

## 15. Self-assessment questions

**Question 1.** An application calls a stored procedure via a parameterized API. Inside, the procedure concatenates a parameter into dynamic SQL. Is the system safe from SQL injection?

**Answer:** No. Binding at the call site only protects the syntax of the procedure invocation. Inside the procedure, dynamic SQL must still use a binding mechanism such as **EXECUTE ... USING** or **sp_executesql** without concatenating values into SQL text.

**Question 2.** Parameter **maxRows** is an integer. Why must the procedure still check 1–100?

**Answer:** Type `integer` does not forbid negative numbers, 0, or huge numbers. Range limits enforce contract and resource bounds, whereas parameter binding addresses the syntax boundary.

**Question 3.** A procedure receives **sort = "price_low"**, maps it to column name **price_cents**, and quotes the identifier. Why is the allowlist mapping still necessary?

**Answer:** Identifier quoting only protects identifier syntax. The allowlist determines which columns and sort options users are permitted to select. Passing arbitrary column names directly can leak information or cause expensive queries.

**Question 4.** An **nvarchar(40)** parameter in SQL Server receives a value longer than 40 characters. Why might validating only inside the procedure be insufficient?

**Answer:** The value may already have been converted or truncated before the procedure body receives it, depending on driver and database rules. Check original length at the API and align binding types/sizes; the procedure validates what it actually receives.

**Question 5.** A procedure has accurate tenant predicates and uses prepared statements, yet runs **SECURITY DEFINER** with broad privileges. Is there no remaining risk?

**Answer:** Risk remains if `EXECUTE` grants, `search_path`, object lookup, or other operation paths allow using owner privileges outside policy. Design least privilege, trusted objects, and test with low-privilege roles.

**Question 6.** Why can a procedure checking inventory ≥ 5 and then deducting 4 fail when two requests run concurrently?

**Answer:** Both transactions can read the old value and update under unsynchronized logic. Use atomic conditional updates, proper transactions/isolation, or locking/optimistic concurrency, along with database constraints.

**Question 7.** A procedure receives JSON containing a **whereSql** field from a saved report and inserts it into dynamic SQL. The record was saved using a prepared statement. Is it safe?

**Answer:** No. This can be second-order SQL injection. Previously stored data must still be revalidated and translated into queries via a restricted enum/DSL rather than executing raw fragments.

**Question 8.** A procedure safely binds an email value, yet any user can call it to look up emails across all tenants. What is the flaw?

**Answer:** The query may have no SQL injection, yet it violates authorization. Enforce record-level access checks and tenant/owner constraints rather than inferring authorization from bound values.

## Conclusion

**Validating procedure arguments means enforcing data and privilege contracts at a critical database execution boundary.** Safe procedures validate NULL, type, range, structure, and semantics; separate values from SQL text via binding; map every identifier/operator choice through allowlists; and maintain least privilege, transactions, constraints, and resource caps. Stored procedures help encapsulate logic, yet **they are not automatically immune to injection**. Both application calls and SQL inside procedures must be designed and tested in their exact context.
