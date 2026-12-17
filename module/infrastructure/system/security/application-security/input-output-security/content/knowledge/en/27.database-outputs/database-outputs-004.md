# Validating Dynamic Identifiers with Allowlists

Applications often need to build queries where a portion changes based on user selection, such as sorting by a column, choosing a report, or accessing a table belonging to a system-determined shard. Prepared statements and bind parameters protect data values, yet they generally cannot replace table names, column names, schemas, or SQL keywords. If client-supplied identifiers are spliced directly into a statement, input can alter the SQL structure and cause SQL injection.

Within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson belongs to the **Database Outputs** chapter and focuses on handling dynamic identifiers. The principle is to accept a logical key from a finite set of values, map that key to a fixed SQL identifier or expression managed by the application, reject invalid keys, and continue binding all data values. Selected identifiers must reside in an allowlist matching the use case and the actor's permissions.

## 1. Distinguishing SQL Values from SQL Identifiers

SQL contains elements with distinct roles:

- **Value:** data such as an email, name, monetary amount, date, or ID compared in conditions.
- **Identifier:** the name of a database object such as a schema, table, column, view, or alias.
- **Keyword/operator:** keywords or operators such as `ASC`, `DESC`, `AND`, `LIKE`, or `COUNT`.
- **Expression:** an SQL expression understood by the parser, potentially combining identifiers, functions, operators, and literals.

Bind parameters are designed to transmit values. Database drivers send values separately from the SQL structure so data strings do not become SQL syntax. However, a placeholder does not represent a column name or table name in most prepared statements:

~~~sql
SELECT id, title
FROM app.records
WHERE tenant_id = $1
ORDER BY $2;
~~~

In this example, `$1` can be a `tenant_id` value. `$2` is typically interpreted as a value expression, not a column name substituted into the `ORDER BY` structure. The result may be sorting by the same constant value for every row or an error depending on the database/driver; it does not mean the placeholder bound an identifier.

If the application replaces `$2` via string concatenation from the request, the identifier becomes part of the SQL source and requires a dedicated policy. Do not confuse parameterization with allowing clients to choose arbitrary SQL syntax.

## 2. Where Do Dynamic Identifiers Commonly Appear?

Common scenarios:

| Dynamic component | Use case | Risk if input is used directly |
|---|---|---|
| Column name | Sorting, filtering, or selecting report fields | Injecting expressions, subqueries, or out-of-scope columns. |
| Table name | Selecting tables by report type or shard | Accessing other tables, metadata, or another tenant's data. |
| Schema name | Selecting schemas by tenant or environment | Escaping the intended schema or accessing other objects. |
| Sort direction | `ASC` or `DESC` | Altering SQL grammar or appending expressions. |
| Aggregate/function | `COUNT`, `SUM`, `AVG`, or statistical functions | Selecting functions outside the allowlist or unwanted expressions. |
| Grouping field | `GROUP BY` or partition keys | Querying unauthorized data or increasing execution cost. |
| Conflict target | Columns/constraints in `ON CONFLICT` | Altering update logic or which constraint is enforced. |
| Index/partition hint | Index or partition name | Forcing the database to use out-of-policy objects or access paths. |

Not everything resembling an identifier requires dynamic SQL. For example, sort directions can be mapped from an enum; filter values should always be bound; export column lists can be mapped from API keys to fixed projections. Before allowing dynamic identifiers, consider whether a static query or a small set of static queries can be used instead.

## 3. Allowlists Must Map Logical Keys to Fixed Identifiers

Clients should only send a logical key defined by the API contract, such as `createdAt`, `title`, or `priority`. The server looks up that key in a mapping table defined by the application. The right-hand value of the mapping is a fixed, reviewed SQL identifier suited to the database dialect.

Do not accept column names directly from the client and validate them with a regex such as allowing only letters, digits, and underscores. A syntactically valid string can still point to a sensitive column or an unauthorized object. An allowlist must control both syntax and business meaning.

### 3.1. Node.js Example with PostgreSQL

~~~js
const SORT_COLUMNS = Object.freeze({
  createdAt: '"created_at"',
  title: '"title"',
  priority: '"priority"'
});

const SORT_DIRECTIONS = Object.freeze({
  ascending: "ASC",
  descending: "DESC"
});

async function listRecords(pool, tenantId, sortKey, directionKey, limit) {
  const columnSql = SORT_COLUMNS[sortKey];
  const directionSql = SORT_DIRECTIONS[directionKey];

  if (!columnSql || !directionSql) {
    throw new TypeError("Unsupported sort criteria");
  }

  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new RangeError("Limit is out of allowed range");
  }

  const sql = [
    "SELECT id, title, created_at, priority",
    "FROM app.records",
    "WHERE tenant_id = $1",
    "ORDER BY " + columnSql + " " + directionSql,
    "LIMIT $2"
  ].join("\n");

  return pool.query(sql, [tenantId, limit]);
}
~~~

In this example, `columnSql` and `directionSql` can only take one of the literals defined in source code. They are interpolated into SQL because identifiers and keywords are not bindable values. `tenantId` and `limit` are still passed as parameters. Never add a fallback such as `columnSql = sortKey` when the mapping fails; unknown keys must be rejected.

Column names in mappings must be verified against the actual schema and database. The example uses PostgreSQL identifier quoting syntax; do not copy these quote characters to another database with a different dialect. If a query requires null ordering, collation, or expressions, each option must likewise be a fixed, reviewed configuration.

### 3.2. Do Not Use Column Names Directly as API Keys

APIs can expose stable keys such as `createdAt` instead of internal column names like `created_at`. A mapping layer allows the database schema to evolve without exposing internal structure or forcing clients to send SQL names.

~~~js
const REPORT_FIELDS = Object.freeze({
  customerName: '"customer_name"',
  invoiceDate: '"invoice_date"',
  netAmount: '"net_amount"'
});

function resolveReportField(fieldKey) {
  const identifier = REPORT_FIELDS[fieldKey];
  if (!identifier) {
    throw new TypeError("Unsupported report field");
  }
  return identifier;
}
~~~

If an API allows the client to submit a list of fields, validate each key, cap the count, deduplicate or reject duplicates per contract, and verify the actor is permitted to view each field. A technical allowlist does not replace authorization: a column valid for the system may still be disallowed in a report for a specific role.

## 4. Identifier Quoting Is Helpful but Does Not Replace Allowlists

Databases have identifier-quoting syntax to handle reserved words, case sensitivity, or special characters. Some query builders provide APIs such as `quoteIdentifier` or composable `Identifier`. These help construct syntactically valid identifiers for a dialect, yet they do not decide whether that identifier is permitted for use.

For instance, properly quoting a client-supplied table name may cause the database to treat it as a single identifier. That does not stop a client from requesting another sensitive table the database account has privileges to read. Quoting primarily protects syntax; allowlists control selection and semantics.

The proper order should be:

1. Receive a logical key per the API contract.
2. Check that the key exists in the allowlist.
3. Map to a predefined identifier or use the driver/query builder's identifier-composition API.
4. Build the query for the correct dialect.
5. Bind all values separately.
6. Enforce authorization and query cost limits.

Do not write custom identifier-quoting functions by replacing quote characters or escaping a few symbols when the driver already provides a dedicated API. Escaping rules differ across PostgreSQL, MySQL, SQL Server, SQLite, and other databases. When using an ORM/query builder, verify which APIs bind values and which insert raw SQL/identifiers; function names containing `escape` or `safe` do not prove safety.

## 5. Allowlists for Each Identifier Type

### 5.1. Sort Columns and Sort Directions

Sorting is the most common case. Create separate mappings for columns and directions. Never let clients send strings like `created_at DESC` or a complete SQL expression. When multiple criteria are needed, accept an array of objects containing a key and direction enum; cap the number of criteria and validate every element.

~~~js
const SORTABLE = Object.freeze({
  createdAt: '"created_at"',
  title: '"title"',
  amount: '"amount"'
});

function buildOrderBy(sortOptions) {
  if (!Array.isArray(sortOptions) || sortOptions.length > 3) {
    throw new TypeError("Invalid sort list");
  }

  const clauses = sortOptions.map(({ field, direction }) => {
    const column = SORTABLE[field];
    const dir = direction === "desc"
      ? "DESC"
      : direction === "asc"
        ? "ASC"
        : null;

    if (!column || !dir) {
      throw new TypeError("Unsupported sort criteria");
    }
    return column + " " + dir;
  });

  return clauses.length > 0 ? clauses.join(", ") : '"created_at" DESC';
}
~~~

Every SQL portion interpolated in this example originates from fixed literals or mapped enums. Never substitute `field` with the raw client-sent string. In production, decide whether duplicate fields are permitted and whether a stable tie-breaker is required for pagination.

### 5.2. Tables and Schemas

Whenever possible, use a shared table with a bound `tenant_id` rather than creating per-tenant tables and selecting tables from input. If a sharding or partitioning architecture genuinely requires object selection, map a server-determined shard key to a fixed set of schemas/tables.

Never allow clients to pass arbitrary `schema.table` or table names. Never concatenate a tenant ID directly into a table name. A tenant ID is data; use a bind parameter to filter rows. If an internal system maintains shard mappings, pull mappings strictly from controlled configuration or database metadata, verify permissions, and restrict the object set.

Conceptual example:

~~~js
const SHARD_TABLES = Object.freeze({
  regionA: '"shard_a"."records"',
  regionB: '"shard_b"."records"'
});

function tableForTrustedShard(shardKey) {
  const table = SHARD_TABLES[shardKey];
  if (!table) {
    throw new Error("Invalid shard");
  }
  return table;
}
~~~

`shardKey` must be determined by a trusted routing layer from tenant configuration, never taken verbatim from a query parameter. If the database supports transparent partitioning, prefer letting the database select partitions via bound predicates rather than dynamically constructing table names.

### 5.3. Functions, Expressions, and Grouping

Do not let clients supply arbitrary SQL function names or expressions. Map API keys to reviewed expressions:

~~~js
const METRICS = Object.freeze({
  total: "COUNT(*)",
  averageAmount: 'AVG("amount")',
  highestAmount: 'MAX("amount")'
});
~~~

These expressions are fixed SQL source in code, not input. When adding a metric, review the function, data access permissions, execution cost, and null/type semantics before adding it to the mapping. Never accept a string like `AVG(amount)` from the client and attempt to validate it with regex.

## 6. Technical Allowlists Must Be Paired with Authorization

An allowlist only states which identifiers the application supports. It does not determine whether a specific user is authorized to use that identifier or view the queried data.

Examples:

- An `internalRiskScore` column may be a valid identifier for an admin dashboard but disallowed for regular users.
- A schema may be valid for an analytics service but inaccessible from a public endpoint.
- A shard may exist even though the actor does not belong to the corresponding tenant.
- A report may include personal fields permitted only for specific roles or purposes.

Therefore, select allowlists per use case and permissions:

1. Authenticate the actor.
2. Determine the tenant, role, and resource permissions.
3. Select the permitted set of fields, tables, and functions for the use case.
4. Map logical keys to identifiers.
5. Bind the tenant/resource ID and all filter data.
6. Limit results and record appropriate audit metadata.

Never rely on hard-to-guess identifiers or unpublished column names as an authorization mechanism. Never use client-supplied column names to make authorization decisions; permissions must be verified server-side.

## 7. Dynamic Identifiers from Metadata or Databases Are Still Untrusted by Default

Some applications store report definitions, custom field names, or table mappings in the database. Such data does not automatically become safe simply because it is stored internally. If users can create or edit metadata, an attacker can place an SQL fragment inside it and trigger injection during a later report run. This is a form of second-order injection.

If identifiers must be configured in the database:

- Only administrative roles may create or modify mappings.
- On save, validate identifiers against a schema-aware allowlist and the creator's permissions.
- Store logical keys separately from SQL identifiers.
- At query execution time, re-resolve mappings from a controlled registry; never trust a raw SQL string stored in the database.
- Version configurations and audit changes.
- Do not allow metadata to hold arbitrary expressions unless it is a dedicated SQL administration feature with strict review workflows and high privilege controls.

Ideally, store an enum or logical key while managing SQL identifiers/expressions in code or a schema-validated registry. If identifiers truly are administrator-defined, privilege controls, review, and safe composition APIs remain necessary; never turn configuration into an arbitrary SQL execution channel.

## 8. Alternatives to Dynamic SQL

Before generating dynamic SQL, consider:

- **Static queries:** write a separate query for a small set of options.
- **CASE expressions:** use fixed expressions with bound values to select logic when choices are simple and the database optimizes them well.
- **Fixed projections:** return a predefined set of columns instead of letting clients pick arbitrary columns.
- **Schema-backed filter objects:** map each filter key to a fixed predicate and bound value.
- **Database views or stored procedures with fixed interfaces:** limit exposed objects and access permissions.
- **Server-side partition/shard routing:** select from trusted metadata rather than client identifiers.

Avoid building a generic query builder that accepts raw SQL fragments merely to save lines of code. An overly flexible API undermines allowlists and creates numerous call sites that are hard to audit.

## 9. ORMs and Query Builders: Distinguishing Safe APIs from Raw Fragments

ORMs often provide dedicated APIs for sorting or selecting fields. Some APIs accept object keys and quote identifiers; raw APIs accept SQL strings. Read the documentation for your exact version and verify the generated queries.

Principles:

- Use parameter-binding APIs for values.
- Use identifier/composable identifier APIs if supported by the driver.
- Before calling an identifier API, still check the logical key against an allowlist.
- Avoid `raw()`, `literal()`, `unsafe()`, `queryRaw`, or SQL templates if input can enter the string.
- Never let clients pass method, function, or expression names for the ORM to execute.
- Test query generation and execution on a test database using inputs outside the allowlist.

Some ORMs automatically quote column names while still allowing access to any column. That may prevent SQL syntax injection, yet it remains a data exposure vulnerability if users select sensitive columns. Allowlists and authorization are still required.

## 10. Testing Dynamic Identifiers

Tests must verify both query structure and data access results. Do not test merely that the SQL string lacks strange characters:

| Category | Test case | Expected result |
|---|---|---|
| Allowlist | Each supported logical key | Maps to the proper fixed identifier and executes cleanly. |
| Unknown key | Column/table name absent from mapping | Rejected before SQL execution. |
| SQL fragment | Input containing spaces, commas, quotes, comments, or expressions | Not interpolated; request rejected. |
| Case variation | Keys with different casing or visually similar Unicode characters | Only exact contract keys accepted; no silent normalization into another option. |
| Sort direction | `asc`, `desc`, and other values | Only mapped enums accepted; unknown values rejected. |
| Multi-sort | Long lists, duplicate fields, wrongly typed objects | Limits and duplicate policies enforced; no arbitrary fragments built. |
| Table/schema | Non-existent shard key or another tenant | No cross-object access; tenant permissions enforced. |
| Sensitive column | Valid identifier that the actor lacks permission to access | Authorization rejects before returning data. |
| Value binding | Filter values with quotes, comment markers, or SQL-like strings | Passed as values without changing query structure. |
| Stored metadata | Report definition containing unknown keys or modified after saving | Re-resolved through allowlist; never executes raw SQL from metadata. |
| Dialect quoting | Reserved word names or case-sensitive identifiers | Driver/query builder quotes properly for the target database. |
| Regression | Upgrading ORM/driver or changing schema | Query generation and authorization tests continue to pass. |

Include tests that inspect the query plan or query log in test environments to confirm identifiers come from mappings. Do not log sensitive data or SQL with bound values interpolated. On allowlist errors, return a generic message and log only a redacted/bounded logical key if needed for investigation.

## 11. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using bind placeholders for column names | Placeholders are interpreted as values, not identifiers. | Use an allowlist mapping for identifiers and bind values separately. |
| Concatenating client-sent column names into SQL | Can alter query structure or access unintended columns. | Interpolate only literals from an allowlist. |
| Only quoting client-sent identifiers | Syntax is quoted, yet sensitive objects can still be selected. | Allowlist first, dialect-quote second. |
| Validating identifiers with regex | Syntactically valid strings can still point to unauthorized objects. | Use logical keys and finite mappings. |
| Letting clients send `ASC`/`DESC` or arbitrary expressions | Allows injecting keywords or SQL fragments. | Map direction enums and fixed expressions. |
| Building table names from tenant IDs | Can select the wrong shard or tenant object. | Bind tenant ID; if sharding is truly needed, map from trusted routing metadata. |
| Trusting metadata stored in the database | Enables second-order SQL injection. | Store logical keys, validate on write, and re-resolve at runtime. |
| Allowlisting without authorization | Users can select valid columns they are not permitted to view. | Pair per-use-case allowlists with actor/tenant permissions. |
| Skipping validation because the ORM auto-quotes | Can expose valid yet sensitive fields or tables. | Enforce mappings and permissions; quoting does not replace allowlists. |
| Falling back to raw input on invalid keys | Reintroduces SQL injection when mapping fails. | Fail closed and return a validation error. |

## 12. Design and Review Checklist

1. Is the dynamic component a value, identifier, keyword, or expression?
2. Are all values passed via bind parameters?
3. Are identifiers selected via logical keys and a finite allowlist?
4. Do mappings contain application-managed literals rather than raw input?
5. Are identifiers quoted with a dialect-appropriate API after allowlisting?
6. Are sort directions, functions, groupings, and other keywords mapped via enums?
7. Are tables, schemas, and shards determined from trusted server-side metadata?
8. Does the actor have permission to use the identifier and view the corresponding data?
9. Can metadata stored in the database be modified by users to create second-order injection?
10. Do any ORM/query builder raw APIs accept input?
11. Are unknown keys rejected without falling back to raw input?
12. Do tests cover SQL fragments, unknown keys, cross-tenant access, sensitive columns, and driver/schema changes?

Dynamic identifiers are safe only when the application controls the set of choices. Accept a logical key per the API contract, map it to a fixed identifier in an allowlist, verify actor permissions, and apply dialect-specific quoting when needed. All data values must still be bound separately. When dynamic SQL is not strictly required, prefer static queries or fixed projections; never use client-supplied or uncontrolled metadata identifier strings as SQL source.
