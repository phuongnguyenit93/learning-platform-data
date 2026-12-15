# SQL injection surface

The SQL injection surface is the set of paths through which data controllable by users or external systems is passed into SQL statements in a way that alters the structure or meaning of the query. Risk can appear in web applications, APIs, background jobs, reporting tools, data import pipelines, and services integrated with relational databases.

SQL injection occurs when an application concatenates untrusted data into a SQL statement as part of its syntax instead of passing it as a data value. Depending on the permissions of the database connection account and the system architecture, the flaw can lead to out-of-scope data reads, record modification or deletion, authentication bypass, business data exposure, or availability impact. Actual impact depends on the database type, driver, how queries are executed, and the privileges held by the application.

In attack surface management, SQL injection should be viewed as a data flow from an input source to a query execution point. Checking only login forms or URL parameters is insufficient. Data can originate from headers, cookies, JSON, GraphQL, imported files, message queues, previously stored data, or internal systems. The goal is to identify every path that can affect query structure, apply parameterized queries, and restrict database privileges.

## 1. How does SQL injection form?

An application typically receives data from a client, validates it, and passes it through business layers before accessing the database. If data is concatenated directly into a SQL string, the input value can become part of the statement's syntax.

Illustrative example of unsafe query construction:

~~~python
sql = "SELECT id, email FROM users WHERE email = '" + email + "'"
cursor.execute(sql)
~~~

Here, the `email` variable is concatenated directly into the SQL statement. The application fails to maintain a clear boundary between query syntax and caller-supplied values.

The safe approach is to use a parameterized query:

~~~python
sql = "SELECT id, email FROM users WHERE email = ?"
cursor.execute(sql, (email,))
~~~

The specific placeholder and parameter syntax depend on the driver. What matters is that the driver passes the value separately from the query structure so that the contents of `email` are treated strictly as data.

This rule must be applied to all SQL operations: `SELECT`, `INSERT`, `UPDATE`, `DELETE`, search queries, filters, reports, and queries inside stored procedures. A query is safe only when all untrusted data is handled properly, including query fragments assembled across multiple layers.

## 2. Identifying data sources in the SQL injection surface

A source is where data enters the application or processing system. Not all sources reside on a web UI.

| Data source | Example | Review questions |
|---|---|---|
| Query parameter | Search keywords, filters, sort, page | Is it used to construct SQL conditions or structure? |
| Path parameter | Account, order, or document ID | Is it passed directly into a query? |
| Request body | JSON, form, XML | Which fields affect the query? |
| HTTP header | Tenant ID, locale, custom filter | Are headers used to select a schema, tenant, or SQL condition? |
| Cookie and session | User ID, saved filter selections | Are session values verified before use? |
| GraphQL | Arguments, filter object, sort field | Does the resolver concatenate arguments into dynamic queries? |
| Imported files | CSV, spreadsheet, export files | Is row-by-row data used in queries or import jobs? |
| Message queue | Event, command, integration payload | Does the consumer trust producer data without validation? |
| Background jobs | Scheduled job, batch processing | Can job parameters be controlled by users or other systems? |
| Stored data | Previously saved names, descriptions, configs, or content | Is the data reused in another query without parameterization? |
| External integrations | CRM, ERP, partners, SaaS | Is data received from external systems treated as untrusted? |

Internal data is not inherently safe. A value stored in the database may have originally come from a user, a partner, or an import file. When another job reads and concatenates that value into a SQL statement, a vulnerability can arise at the later time of use.

## 3. Identifying query execution points (sinks)

A sink is where data is passed into an operation that can execute SQL. Reviews must look for both direct queries and abstraction layers that may generate SQL under the hood.

Common sinks:

- Database driver `execute` or `query` calls.
- Raw SQL in an ORM or query builder.
- Stored procedures containing dynamic SQL.
- Filters and search engines that translate expressions into SQL.
- Reports, exports, dashboards, and administrative tools.
- Migrations, maintenance scripts, and batch jobs.
- Shared utility functions for building `WHERE`, `ORDER BY`, or table names.
- Queries built from templates or configuration.
- Multi-tenant or per-schema query builders.

You must trace the relationship between sources and sinks. A parameter may pass through multiple functions before reaching the database; conversely, a sink may receive data from multiple sources. A source-to-sink diagram helps identify where parameterization, allowlisting, or removing a data transmission path is needed.

Do not simply search for the keyword `execute` in source code and conclude coverage is complete. An ORM can generate SQL automatically, a stored procedure can invoke dynamic queries inside the database, and a library can execute statements through a wrapper layer.

## 4. Types of SQL injection to recognize

SQL injection can appear in several forms. Classification helps select appropriate detection and control methods.

| Type | Characteristics | Primary risk |
|---|---|---|
| In-band / error-based | Application responses or errors expose signs that the query was altered | Exposure of query structure, schema, or data |
| Union-based | Results from multiple queries can be combined into a single response | Reading data beyond the endpoint's intended purpose |
| Boolean-based blind | Results change based on logical conditions without returning direct SQL errors | Inferring data through response differences |
| Time-based blind | Processing time varies based on query conditions | Inferring information via timing and causing load |
| Second-order | Data is stored first and causes impact when used in a subsequent query | Flaw is difficult to detect on the initial request |
| Dynamic SQL injection | Data affects a query string constructed at runtime | Altering query structure or accessed objects |

Not all database management systems or drivers support the same behaviors. Stacked queries, DBMS-specific functions, and error-reporting behavior depend on the platform and configuration. Do not infer impact solely from the injection type name; evaluate the database account privileges and actual architecture.

## 5. Code and design patterns prone to vulnerabilities

The following situations commonly increase the SQL injection surface:

- Concatenating request data directly into SQL statements.
- Using template strings or string formatting to build query conditions.
- Concatenating column, table, schema names, or sort directions from client data.
- Building `WHERE` conditions from an arbitrary expression.
- Using raw queries in an ORM without passing parameters.
- Constructing dynamic SQL inside stored procedures.
- Allowing clients to submit field names or operators without server-side allowlist validation.
- Using a single generic escape function across multiple databases or contexts.
- Assuming data validated at the UI or gateway is safe.
- Passing stored data into another SQL statement without re-parameterizing it.

A filter may restrict input to a specific character set, yet it still does not replace parameterization. Validation checks whether a value conforms to business rules; parameterization protects the boundary between data and SQL syntax. The two controls complement each other.

## 6. Parameterized queries and prepared statements

Parameterized queries are the primary defense for data values. The SQL statement is defined with placeholders, and values are passed through the driver's parameter API.

Example with a read query:

~~~python
sql = "SELECT id, email FROM users WHERE email = ?"
cursor.execute(sql, (email,))
~~~

Example with an update query:

~~~python
sql = "UPDATE orders SET status = ? WHERE id = ?"
cursor.execute(sql, (new_status, order_id))
~~~

Example with multiple conditions:

~~~python
sql = """
SELECT id, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
"""
cursor.execute(sql, (tenant_id, status, start_time))
~~~

Principles:

- Use placeholders appropriate for the driver and database.
- Pass values via separate parameters; never concatenate them into the SQL string.
- Do not manually add quotes around placeholders unless a driver API requires a different syntax.
- Do not construct placeholders by concatenating data into the query string.
- Use parameterization for queries inside stored procedures and nested queries as well.
- Verify that the driver actually binds parameters rather than performing client-side string substitution.
- Keep the query and parameter list synchronized when optional conditions exist.

A prepared statement may be pre-compiled or handled by the driver through its own mechanism. The API name matters less than ensuring values are passed separately from syntax. Understand how the library in use handles parameters to avoid confusing parameter binding with string substitution.

## 7. Table names, column names, and dynamic ORDER BY

Bind parameters typically apply only to data values and cannot be used to replace table names, column names, SQL keywords, or operators. For example, a placeholder cannot safely substitute for a column name in `ORDER BY` if the driver treats it solely as a value.

If a client needs to choose a sort field, map public choices to a fixed set of server-defined identifiers:

~~~python
sort_columns = {
    "created": "created_at",
    "total": "total_amount",
    "status": "status"
}

sort_column = sort_columns.get(sort_input)
if sort_column is None:
    raise ValueError("Unsupported sort field")

sql = "SELECT id, status FROM orders ORDER BY " + sort_column + " DESC"
cursor.execute(sql)
~~~

In this example, `sort_column` can only take one of the column names allowed by the application. Filter values must still be passed using parameterized queries.

The same approach applies to:

- Per-tenant table or schema names.
- Sort directions (`ASC`/`DESC`).
- Column names in reports.
- Comparison operators.
- Selected field groups or expressions.
- Optional SQL clauses.

Do not use simple regexes to try to validate an arbitrary string as a valid SQL name. Functional identifier allowlists are much easier to control. If an application needs to select a schema per tenant, map the verified tenant to an internal schema rather than using a client-supplied value directly.

## 8. ORMs and query builders

ORMs reduce the need to write manual SQL, but they do not automatically eliminate SQL injection. Many ORMs provide structured query APIs that automatically bind values, while still allowing raw SQL, dynamic expressions, or query templates.

When using an ORM:

- Prefer query builders or parameterized filter APIs.
- Avoid string concatenation in raw SQL.
- Check how the ORM handles field names, sorting, filtering, and relations.
- Use allowlists for client-selected fields and operators.
- Review extensions or plugins that generate queries.
- Inspect generated SQL in tests or development environments.
- Track ORM and driver versions and update when patches are released.

For example, an ORM may be safe when calling a filter with an object or parameterized expression, yet unsafe if passed an arbitrary SQL fragment in a `raw` function. Using an ORM should not be treated as sufficient evidence to close a SQL injection finding.

## 9. Stored procedures and dynamic SQL

Stored procedures are not automatically safe. If a procedure accepts parameters and concatenates them into a dynamic SQL string, vulnerabilities can still occur inside the database.

Preferred design practices:

- Use static queries inside stored procedures whenever possible.
- Bind input parameters using the database's parameterized execution mechanism.
- Use allowlists for object names or query structure choices.
- Grant `EXECUTE` permissions on a need-to-have basis and limit procedure privileges.
- Review procedures, functions, triggers, and jobs that construct dynamic SQL.
- Validate stored data before using it in dynamic SQL.

Distinguish between parameters passed to a procedure and how the procedure uses those parameters. A client calling a procedure with safe parameters does not help if the procedure internally concatenates that data into another statement.

## 10. Validation and canonicalization

Validation confirms that data satisfies the business contract. For parameters used in queries, define:

- Data types and formats.
- Minimum and maximum lengths.
- Numeric or date/time ranges.
- Supported enum value sets.
- Number of elements in lists.
- Rules for handling empty, null, and missing values.
- Unicode, encoding, and normalization rules.
- Caller permissions on the referenced resource.

For example, `page` must be a positive integer within bounds; `status` accepts only published values; tenant ID must be obtained from verified identity or context; sort fields must map through an allowlist.

Canonicalization should be performed consistently before checking representation-dependent rules. Avoid multiple decoding passes or letting the gateway and application interpret a value differently. However, do not arbitrarily normalize valid data in ways that alter its meaning; rules must match the field's business semantics.

Validation does not replace parameterization. Even if input contains only alphanumeric characters, concatenating it into SQL still poses risk if data can alter query structure or if rules are relaxed later.

## 11. Least privilege for database accounts

Parameterization prevents input data from altering query syntax unexpectedly. Least privilege limits the damage if a flaw still exists.

Application accounts should hold only the minimum privileges needed for their function:

- Do not use DBA or database owner accounts for regular application traffic.
- Separate read, write, migration, and administrative accounts where appropriate.
- Grant permissions only on required schemas, tables, or views.
- Restrict DDL privileges if the application does not need to create or alter structures.
- Do not grant filesystem, shell, or dangerous extension access unless required.
- Separate production privileges from development and testing environments.
- Manage credentials via a secret manager, with rotation and auditing.
- Review permissions periodically and when functionality changes.

If an application only needs to read data, it should not use the same account that has privileges to delete all data. For multi-tenant systems, enforce tenant controls at both the application and database layers according to the architecture; do not rely on a client-sent tenant parameter.

## 12. Data authorization and multi-tenancy

SQL injection can expose out-of-scope user data even when a query is syntactically valid. Therefore, injection defenses must be combined with authorization and tenant isolation controls.

Principles:

- Obtain user ID, tenant ID, and permissions from a verified identity context.
- Do not trust self-asserted tenant IDs or roles from requests.
- Include tenant conditions in all read and write queries requiring data isolation.
- Enforce object-level authorization rather than checking only that the user is authenticated.
- Consider row-level security or database-level isolation mechanisms where appropriate.
- Test cross-tenant access scenarios.
- Ensure caches and reports also preserve tenant boundaries.

Row-level security is an additional defense layer and does not replace safe query construction or connection privilege management. Verify that session context or role is set properly before each transaction, especially when connection pools reuse connections across multiple requests.

## 13. Errors, logging, and monitoring

Detailed database errors can disclose table names, columns, schemas, database types, queries, or internal paths. Client responses should be consistent and free of implementation details.

Recommended practices:

- Return business errors or generic error codes to clients.
- Keep technical details in access-controlled internal logs.
- Do not log full interpolated SQL statements if they may contain sensitive data.
- Redact passwords, tokens, personal data, and sensitive values.
- Attach a request ID or trace ID to correlate events.
- Record operation type, endpoint, outcome, and database role at an appropriate level.
- Monitor spikes in SQL syntax errors, anomalous queries, and out-of-pattern access permissions.
- Track slow queries, unusual read/write volumes, and driver errors.

A single SQL error is not sufficient to conclude injection; it could stem from an application bug or bad data. Combine source code, query shapes, request metadata, and database logs to determine the root cause. Do not place raw hazardous input values into logs if they could cause log injection or expose sensitive data.

## 14. Testing and detecting SQL injection

Multiple methods should be combined to locate source-to-sink paths and verify protective controls.

| Method | Objective | Limitations |
|---|---|---|
| Code review | Find string concatenation, raw SQL, dynamic SQL, and data paths | Requires understanding flows across layers and libraries |
| Static analysis (SAST) | Detect data flows from source to sink | May produce false positives or miss dynamically generated queries |
| Dependency review | Inspect drivers, ORMs, and query libraries | Does not catch all flaws in business code |
| Dynamic testing (DAST) | Observe endpoints in test environments | Covers only tested routes and inputs |
| Integration test | Verify parameter binding, permissions, and error handling | Requires representative test data |
| Database audit | Detect anomalous queries and access privileges | May not pinpoint the application-layer source |
| Threat modeling | Identify data paths and impact | Depends on model quality and assumptions |

Active testing should only be performed on authorized assets and environments. Prefer automated tests with mock data that check responses and assert proper parameter binding. Avoid tests that could read, modify, or delete real data.

Scenarios to test:

1. String values containing special characters are handled strictly as data.
2. Numeric, date/time, enum, and null parameters are type-checked accurately.
3. Repeated parameters or lists are processed according to the contract.
4. Sort fields, columns, tables, and operators accept only allowlisted values.
5. Raw queries and stored procedures bind parameters properly.
6. Data stored and later reused in another query remains parameterized.
7. Callers cannot access records belonging to another tenant or user.
8. Database accounts do not possess privileges beyond operational needs.
9. Returned errors do not expose SQL statements or schemas.
10. Query timeouts and resource limits prevent abnormally expensive queries.

## 15. WAF and supplementary defense layers

A Web Application Firewall can detect certain suspicious request patterns and block some SQL injection exploitation attempts. However, a WAF does not replace fixing queries.

A WAF may miss encoded payloads, alternative representations, specialized query contexts, or data flows that bypass the inspection point. It can also falsely block legitimate requests. Therefore:

- Use a WAF as a supplementary edge mitigation layer.
- Monitor false positives and false negatives through controlled testing.
- Do not use WAF rules as proof that code is secure.
- Ensure internal APIs, background jobs, and batch processes are also controlled.
- Fix source-to-sink paths with parameterization and allowlists.
- Maintain logging and response workflows when detection rules trigger.

Defense layers should complement one another: input validation, parameterized queries, authorization, least privilege, network segmentation, monitoring, and patching processes.

## 16. Review example: order search functionality

An API allows searching orders using `q`, `status`, `sort`, and `limit` parameters. Initially, the development team uses `q` and `status` as query conditions, but concatenates `sort` directly into `ORDER BY`. The API also accepts `tenantId` from the request.

A source-to-sink review reveals three groups of issues:

- `q` and `status` values must be passed via placeholders instead of string concatenation.
- `sort` is a structural identifier and must be mapped from an allowlist to fixed column names.
- `tenantId` must be obtained from the authenticated context or verified against caller permissions, rather than trusting an arbitrary request value.

After hardening:

1. The query uses a parameterized statement for `q`, `status`, and `limit`.
2. `sort` accepts only published choices.
3. The tenant is derived from verified identity and the tenant condition is enforced in the query.
4. The database account holds only the necessary permissions on the relevant tables or views.
5. Detailed SQL errors are stored only in controlled internal logs.
6. Tests cover inputs with special characters, invalid sort values, cross-tenant access, and query limits.
7. The API catalog is updated to document the parameters and security rules.

This example shows that a single endpoint can exhibit multiple input risks simultaneously. Parameterization handles the data/syntax boundary; allowlisting handles structural choices; authorization and least privilege protect data scope.

## 17. Change management and inventory maintenance

The SQL injection surface can change when adding new endpoints, filters, reports, import jobs, stored procedures, or dependencies. Update the inventory when:

- Adding or modifying parameters used in queries.
- Changing an ORM, driver, or database engine.
- Adding raw SQL, stored procedures, or dynamic queries.
- Introducing new data sources such as webhooks, queues, or file imports.
- Changing the tenancy model or database permissions.
- Exposing APIs or reports to partners.
- Modifying search, sort, filter, or export functionality.
- Deprecating endpoints or removing legacy query paths.

An inventory record should link endpoint, source, sink, query type, database, owner, connection privileges, parameterization controls, test coverage, and review evidence. Changes affecting query structure or data scope require review prior to deployment.

## 18. Tracking metrics

Metrics that can be used to evaluate SQL injection surface management quality:

- **Percentage of query-bearing endpoints inventoried:** number of database-accessing endpoints mapped to owners and data sources.
- **Percentage of dynamic queries reviewed:** count of raw SQL, stored procedures, and dynamic queries with review evidence.
- **Percentage of queries using parameterization:** count of queries handling untrusted data that bind parameters properly.
- **Open SQL injection findings:** categorized by risk severity and environment.
- **Source-to-sink test coverage:** critical input flows covered by security tests.
- **Percentage of database accounts following least privilege:** alignment of actual privileges with operational needs.
- **Remediation time:** from finding confirmation to verified fix evidence.
- **Anomalous query or error volume:** tracking trends and detection capability.

Do not rely on parameterization rate alone to conclude a system is safe. Also verify dynamic identifiers, authorization, database privileges, second-order paths, and test coverage.

## 19. Common mistakes

- **Filtering only dangerous characters:** validation or escaping does not replace parameterized queries.
- **Assuming ORMs are safe by default:** raw queries and dynamic expressions can still be injectable.
- **Binding column names as values:** parameter placeholders cannot substitute for SQL identifiers.
- **Overlooking stored procedures:** dynamic SQL inside procedures still carries risk.
- **Checking only HTTP input:** message queues, file imports, and stored data can also be sources.
- **Ignoring second-order injection:** data may trigger flaws only when reused in another job.
- **Using DBA accounts:** drastically amplifies impact if a query is exploited.
- **Trusting client-supplied tenant IDs:** can lead to cross-tenant access even without SQL injection.
- **Relying solely on a WAF:** does not fix the root cause in code and queries.
- **Returning detailed SQL errors:** discloses database structure and aids enumeration.
- **Failing to inspect library-generated queries:** misses sinks hidden behind abstraction layers.

## 20. Practical checklist

When designing or reviewing the SQL injection surface, verify:

- [ ] Have all data sources that can influence queries been identified?
- [ ] Have all sinks—including drivers, ORM raw queries, stored procedures, reports, and batch jobs—been identified?
- [ ] Is there a source-to-sink diagram for critical endpoints or data flows?
- [ ] Are input values passed via parameterized queries or prepared statements?
- [ ] Are dynamic table names, column names, sort fields, and operators mapped via allowlists?
- [ ] Do ORMs and query builders avoid unsafe raw SQL?
- [ ] Do stored procedures use parameter binding instead of dynamic SQL string concatenation?
- [ ] Is stored data or data from external systems treated as untrusted when reused?
- [ ] Are validation, data types, bounds, and canonicalization consistent?
- [ ] Are user, tenant, and object authorizations enforced server-side?
- [ ] Do database accounts follow least privilege and separation by function?
- [ ] Do error responses avoid disclosing SQL, schemas, and internal details?
- [ ] Do logs redact credentials and sensitive data?
- [ ] Are SAST, code review, integration tests, and authorized dynamic tests in place?
- [ ] Is the WAF used strictly as a supplementary layer with effectiveness monitoring?
- [ ] Do changes to endpoints, queries, ORMs, or databases trigger a security review?
- [ ] Do findings have owners, remediation deadlines, and post-fix verification evidence?

The SQL injection surface does not reside solely in a few web form parameters. It encompasses every data path capable of influencing query structure across applications, background jobs, and integration layers. By maintaining a source-to-sink inventory, using parameterized queries for values, allowlisting dynamic identifiers, controlling database privileges, and verifying with scoped testing, SQL injection risk is reduced at its root cause and potential impact is better contained.
