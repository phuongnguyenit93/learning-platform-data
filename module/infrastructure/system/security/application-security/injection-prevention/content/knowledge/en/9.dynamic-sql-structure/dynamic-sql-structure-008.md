# Dynamic Schema: Building Safe SQL When Schema Names Vary by Context

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **dynamic schema** in SQL as the scenario where an application selects a schema/namespace name at runtime, such as a multi-tenant architecture with one schema per tenant.
2. Distinguish **identifiers** like schema, table, and column names from **data values** in a query; explain why standard placeholders cannot replace schema names.
3. Design a path from an authenticated and authorized tenant to a system-provisioned schema, rather than trusting a client-sent `schema` string.
4. Construct SQL object names using appropriate identifier-quoting APIs while binding values separately via parameterized queries.
5. Recognize risks involving `search_path`, connection pooling, `USAGE`/`CREATE` privileges, dynamic DDL, migrations, and cross-tenant confusion.
6. Build test suites proving SQL syntax cannot be injected and unauthorized schemas cannot be accessed, even when schema names contain special characters or requests are modified directly.

## 1. What Is Dynamic Schema?

In relational databases, a **schema** is a namespace containing objects such as tables, views, functions, and sequences. For example, in PostgreSQL:

```sql
SELECT id, total_cents
FROM tenant_alpha.orders
WHERE id = 42;
```

Here, `tenant_alpha` is the **schema name**, `orders` is the **table name**, `id` is the **column name**, and `42` is the **value** used to filter data. When an application allows the schema to be chosen at execution time, it is creating **dynamic SQL structure**, unlike merely changing values in `WHERE`.

A common case is multi-tenant SaaS:

```text
Database: rental_platform
├── app_control
│   └── tenant_registry        # Maps authorized tenant -> schema
├── tenant_a1
│   ├── orders
│   └── invoices
├── tenant_b2
│   ├── orders
│   └── invoices
└── tenant_c3
    ├── orders
    └── invoices
```

The application wants to execute the same kind of query against tables residing in different schemas per tenant. Schema switching can occur in normal queries, reporting tasks, background jobs, provisioning, and migrations.

**Terminology note:** *dynamic schema* in this lesson means **selecting or managing database schema names in dynamic SQL**. It does not mean JSON Schema for request validation, nor does it mean altering column definitions arbitrarily on every request. JSON and migration topics are related yet serve different purposes.

## 2. Why Does Dynamic Schema Easily Lead to SQL Injection?

Suppose an API reads `X-Tenant-Schema` and interpolates it directly into the table reference:

```python
# UNSAFE: schema_name comes from an HTTP header.
schema_name = request.headers["X-Tenant-Schema"]
order_id = request.args["orderId"]

query = (
    f"SELECT id, total_cents FROM {schema_name}.orders "
    f"WHERE id = {order_id}"
)
cur.execute(query)
```

The code above breaks **two boundaries**:

- `schema_name` is treated as a client-decided **SQL identifier/syntax**.
- `order_id` is interpolated as a **SQL expression** rather than a value parameter.

An attacker can try putting quotes, dots, spaces, or SQL syntax into the schema position to alter the statement. Yet even if `schema_name` contains only letters and digits, the application still has an **authorization** flaw if a tenant A user can freely pick tenant B's schema. Injection and cross-tenant access are two distinct risks that must be addressed simultaneously.

A half-fix is still insufficient:

```python
# STILL UNSAFE FOR SCHEMA if this value is client-controlled:
cur.execute(
    f"SELECT id FROM {schema_name}.orders WHERE id = %s",
    (validated_order_id,),
)
```

`order_id` is bound, yet **the schema name is still interpolated into syntax**. This is why the dynamic syntax part requires dedicated design.

## 3. Separating Four Roles: Tenant, Schema, Identifier, and Value

These roles must never be collapsed into a single string:

| Concept | Example | Authoritative Source | How It Is Used |
| --- | --- | --- | --- |
| **Principal** | Logged-in user/application | Verified session/token | Identifies who is calling |
| **Tenant ID** | `ten_7f...` | Tenant registry and membership check | Selects permitted data scope |
| **Schema name** | `tenant_7f...` | System-provisioned metadata | Inserted into SQL as a quoted identifier |
| **Value** | Order ID, status, date | Request after type/range checks | Bound via driver placeholder |

Processing flow model:

```mermaid
flowchart TD
    A["Client sends tenantId / orderId"] --> B["Authenticate principal"]
    B --> C["Verify principal is authorized for tenantId"]
    C --> D["Lookup registry: tenantId -> schema_name"]
    D --> E["Quote schema/table as SQL identifier"]
    A --> F["Parse and validate orderId"]
    E --> G["Build SQL template"]
    F --> H["Bind value separately"]
    G --> I["DB driver executes"]
    H --> I
    I --> J["Least-privilege DB + returns scoped data"]
```

In this design, `tenantId` may be a valid client-submitted selection **if** the system supports users belonging to multiple tenants. Even then, the server always verifies membership or operation permissions, and then uses a **trusted registry record** to derive the schema. Never take `schema_name` from a client-declared header, path, cookie, or JSON as an authoritative source.

Storing `schema_name` in the database does not automatically make it trustworthy: metadata could be altered through a flawed admin path, import, or compromised account. Provisioning must preserve registry integrity and restrict who can modify mappings.

## 4. Placeholders Represent Values, Not Schemas

In PostgreSQL/Psycopg, a value can be bound with `%s`:

```python
cur.execute(
    "SELECT id FROM app_control.tenant_registry WHERE tenant_id = %s",
    (authorized_tenant_id,),
)
```

However, the statement below cannot use a placeholder as a **schema name**:

```python
# WRONG in both syntax and intent:
cur.execute(
    "SELECT id FROM %s.orders WHERE id = %s",
    (schema_name, order_id),
)
```

A placeholder is **a value expression**, not a token representing an identifier, a dot separator, a table name, or arbitrary SQL syntax. The database must resolve object names when planning the query; a string value does not become a valid schema name merely by binding it.

The solution is to use **a dialect/driver-appropriate safe SQL construction API** and draw identifiers from authorized metadata. In Psycopg 3, `psycopg.sql.Identifier` handles identifier quoting per PostgreSQL rules:

```python
from psycopg import sql

statement = sql.SQL(
    "SELECT id, total_cents FROM {} WHERE id = %s"
).format(sql.Identifier(schema_name, "orders"))

with conn.cursor() as cur:
    cur.execute(statement, (validated_order_id,))
    row = cur.fetchone()
```

`sql.Identifier(schema_name, "orders")` produces a **qualified identifier** with two separately quoted components, such as `"tenant_a1"."orders"`. Never write `sql.Identifier(schema_name + ".orders")`, as that treats the entire dotted string as **a single identifier**.

### Identifier Quoting Differs From Literal Quoting

```text
Identifier:  "tenant_a1"."orders"
String data: 'tenant_a1'
```

Double quotes protect object names under PostgreSQL rules; single quotes typically delimit string literals. Never manually add double quotes with `'"' + userInput + '"'` or write your own quote-escaping regex: it is easy to get wrong across dialects, multi-part names, and format edge cases. Prefer proven driver/SQL-builder APIs.

**Identifier quoting only stops strings from becoming unintended SQL syntax. It does not grant authorization.** If a user can select a valid schema name that does not belong to their tenant, the API still has an access vulnerability.

## 5. Practical Example: Querying Within an Authorized Tenant's Schema

Python example using Psycopg 3. `require_tenant_access` represents a service that verifies the principal, tenant, membership, and operation permission, not a function blindly accepting an ID from the client:

```python
from psycopg import sql

def list_orders_for_tenant(
    conn,
    principal,
    requested_tenant_id: str,
    requested_status: str,
) -> list[tuple]:
    allowed_statuses = {"new", "paid", "cancelled"}
    if requested_status not in allowed_statuses:
        raise ValueError("Invalid order status")

    # Authorization service: raises if principal cannot access the tenant.
    tenant_id = require_tenant_access(
        principal, requested_tenant_id, action="orders.read"
    )

    # Registry is managed by the application, not the request.
    with conn.cursor() as cur:
        cur.execute(
            "SELECT schema_name FROM app_control.tenant_registry "
            "WHERE tenant_id = %s AND is_active = TRUE",
            (tenant_id,),
        )
        registry_row = cur.fetchone()

    if registry_row is None:
        raise LookupError("Tenant not provisioned")

    schema_name = registry_row[0]
    # Registry and mapping write access must be protected at the provisioning layer.
    # An extra naming-policy check can be added here to catch corrupted metadata.
    if not isinstance(schema_name, str) or not schema_name.startswith("tenant_"):
        raise RuntimeError("Invalid schema metadata")

    query = sql.SQL(
        "SELECT id, total_cents, created_at "
        "FROM {} WHERE status = %s ORDER BY created_at DESC LIMIT %s"
    ).format(sql.Identifier(schema_name, "orders"))

    with conn.cursor() as cur:
        cur.execute(query, (requested_status, 50))
        return cur.fetchall()
```

`require_tenant_access`, `conn`, and the registry layout are illustrative and must be implemented to match the real system. In particular, `startswith("tenant_")` is only a **metadata sanity check**; it **does not** verify permissions and is insufficient to prove a schema name conforms to internal formatting rules. In production, define a stricter naming policy (e.g., mapping internal UUIDs to provisioning-generated names), enforce uniqueness, and lock down registry update privileges.

There are three primary barriers here:

1. **Authorization**: only authorized tenants reach the registry lookup step.
2. **Identifier API**: all schema/table names are quoted per SQL rules and cannot be interpreted as extra statements.
3. **Value binding**: `status` and `LIMIT` are data parameters, never interpolated into syntax.

If a single user can view multiple tenants, the API must also clearly decide whether active tenant switching is supported and re-verify permissions on every sensitive action. Never rely on a stale `tenantId` or an unrefreshed permission cache as a blanket guarantee for all requests.

## 6. Generating Schema Names at Provisioning Time, Not Per Request

Schema-per-tenant architectures require **provisioning**. Instead of letting clients supply free-form schema names, the server can generate names from a normalized internal identifier or a unique random ID:

```python
import uuid

def new_schema_name() -> str:
    return "tenant_" + uuid.uuid4().hex
```

This returns a lowercase string containing only a fixed prefix and 32 hex digits, free of dots or control characters. Even so, end-to-end safety still depends on **atomically registering the mapping**, checking collisions, and managing the tenant lifecycle.

Illustrative DDL fragment for an authorized provisioning task:

```python
from psycopg import sql

schema_name = new_schema_name()

with conn.cursor() as cur:
    cur.execute(
        sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name))
    )
    cur.execute(
        sql.SQL(
            "CREATE TABLE {} ("
            "id BIGINT PRIMARY KEY, "
            "status TEXT NOT NULL, "
            "total_cents BIGINT NOT NULL, "
            "created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP"
            ")"
        ).format(sql.Identifier(schema_name, "orders"))
    )
```

This is only a **minimal DDL illustration**. Real implementations need transactional/provisioning workflows, migration versioning, schema-creation permissions, error handling and rollback, runtime role grants, auditing, and updating the tenant registry upon successful provisioning. Never run `CREATE SCHEMA` directly from ordinary user requests or grant DB admin privileges to the runtime API.

If a schema name is supplied by an operator in a migration tool, still use `Identifier` and validate the command source; being an "internal tool" does not guarantee every variable is trusted data.

## 7. `search_path`: Avoiding Reliance on Implicit Namespaces

PostgreSQL uses `search_path` to choose the resolution order for objects written without an explicit schema. For example:

```sql
SELECT id FROM orders;
```

`orders` can resolve to different tables depending on the session's `search_path`. If a schema where a low-trust role can create objects appears earlier in `search_path`, table names, functions, or other objects can suffer **shadowing**: the system resolves an unintended object.

Risky scenario:

```text
Expected: app_control.audit_events
Actual:   search_path points to tenant_untrusted, app_control
=> Unqualified audit_events can resolve to the wrong object.
```

Defenses:

- **Prefer fully qualified names** for critical tables: `"schema"."table"` via identifier APIs, rather than changing `search_path` per request and querying unqualified tables.
- Restrict `CREATE` privileges on schemas appearing in the runtime account's search path. Never put a schema where low-trust parties can create objects ahead of high-privilege operations' resolution path.
- Audit privileges of roles, `SECURITY DEFINER` functions, extensions, and temporary objects; prevent unqualified object names from depending on a manipulable search path.
- If `search_path` must be used, set it from trusted code, scope it to the transaction, and reset it properly; never trust strings from clients.

**Note:** do not attempt to solve this by putting a schema name directly into a `SET search_path = ` string with input concatenation. That is still placing data into SQL syntax. When changing search paths is needed, use protocol-appropriate SQL parameters or identifier APIs, enforce privileges, and test real connection-pool behavior.

## 8. Connection Pooling and Tenant Context Leakage

Web applications typically reuse database connections via a pool. If request A sets `search_path` or a session variable and returns the connection to the pool without resetting it, request B can accidentally execute against **A's schema**. This risk exists even when schema names are properly quoted and users cannot inject SQL characters.

```mermaid
sequenceDiagram
    participant A as Tenant A Request
    participant P as Connection pool
    participant DB as PostgreSQL
    participant B as Tenant B Request
    A->>P: Borrow connection #7
    A->>DB: Set search_path to tenant A
    A->>P: Return connection un-reset
    B->>P: Borrow connection #7
    B->>DB: Query unqualified orders table
    DB-->>B: Risk of mistakenly reading tenant A schema
```

Recommended practices:

1. Ideally, include the schema in **a fully qualified identifier on every query** and minimize request-dependent session state.
2. If transaction-scoped configuration is needed, use the appropriate statements and APIs, manage `commit`/`rollback` consistently, and verify behavior on exceptions and pool return.
3. Never rely on default pool reset mechanisms without testing your exact pool/driver version; ensure `search_path`, temporary tables, roles, and sensitive session variables cannot leak.
4. In background jobs and async systems, pass the **verified tenant context** explicitly; never rely on global mutable variables or misused thread-locals.
5. Run tests interleaving tenant A/B on the same pool, including after failed requests or rolled-back transactions.

In PostgreSQL, `SET LOCAL` inside a transaction differs in scope from session-level `SET`. Still, the right mechanism depends on your exact infrastructure/driver; using fully qualified names is usually simpler for keeping query boundaries explicit.

## 9. Database Privileges: Defense Outside the Application

A schema is a namespace—it **is not automatically an absolute authorization boundary**. Access privileges must be configured on database roles.

In PostgreSQL, `USAGE` on a schema lets a role resolve object names within that schema, yet reading a table still requires privileges like `SELECT` on that table. `CREATE` on a schema allows creating objects in that schema and must be tightly restricted.

| Privilege / Setting | Risk When Over-Granted | Defense Direction |
| --- | --- | --- |
| `USAGE` on schema | Enables resolving object names alongside unintended table grants | Grant only to runtime roles requiring access |
| `SELECT/INSERT/UPDATE/DELETE` on table | Reading/modifying another tenant's data during app bugs | Least privilege; consider per-tenant or tier-scoped roles |
| `CREATE` on schema | Creating shadowing or unintended objects | Grant only to trusted provisioning/migration roles |
| DDL/owner/superuser rights | Altering schemas, policies, or objects arbitrarily | Never use admin roles in standard API handlers |
| `search_path` containing untrusted schema | Unqualified objects resolve to wrong target | Fully qualified names and strict `CREATE` control |

A single shared runtime role granted read access to all schemas can still operate the system, yet expands the **blast radius** if the application suffers a logic flaw or compromise. Systems requiring stronger isolation can use per-tenant roles/credentials, separate databases, or deeper infrastructure isolation. Schema-per-tenant is merely **one architectural choice**, not a substitute for authorization and data-protection policies.

**Row-level security (RLS)** enforces row-level policies inside a table and helps when tenants share tables; it does not automatically control which **schema** a caller may access in a schema-per-tenant design. The two strategies have different scopes.

## 10. Safe Migrations and Dynamic DDL

Updating table structures across many schemas requires version management. A common mistake is assembling `ALTER TABLE` or `CREATE INDEX` by concatenating `schema_name` from an uncontrolled file or config table.

Principles:

1. Run migrations with a **dedicated role** holding required privileges, separate from the HTTP runtime account.
2. Source the tenant and schema list from a verified registry, never arbitrary query strings.
3. Build identifiers with the driver's builder, while binding configuration values when SQL permits. Never manually quote dotted names.
4. Record migration versions and per-tenant status; implement retries, locking, and appropriate rollbacks so tenants are not left in inconsistent states.
5. Control DDL privileges for extensions, functions, triggers, and default privileges; assess the impact when the application must support multiple schema versions simultaneously.

Illustrative DDL statement safe regarding **object-name syntax**:

```python
from psycopg import sql

def add_order_source_column(cur, trusted_schema: str):
    statement = sql.SQL(
        "ALTER TABLE {} ADD COLUMN source TEXT"
    ).format(sql.Identifier(trusted_schema, "orders"))
    cur.execute(statement)
```

This function must **never** accept `trusted_schema` directly from a public request. It should be called by an authorized migration job after selecting the tenant and target version. `Identifier` prevents the schema name from warping SQL syntax, yet does not stop a migration from hitting the wrong valid schema if the registry or authorization is flawed.

### `SECURITY DEFINER` and Function Privileges

In PostgreSQL, `SECURITY DEFINER` functions run with the privileges of the function owner. When a function references unqualified objects or uses dynamic SQL, an untrusted `search_path` can redirect which object is invoked. When authoring privileged functions, use schema qualification, set a safe `search_path` per PostgreSQL guidance, restrict `EXECUTE` privileges, and parameterize dynamic SQL. Never assume calling a function via a parameterized query is enough if the function itself concatenates SQL internally.

## 11. Dynamic Schema in ORMs and Query Builders

ORMs can provide APIs representing schemas/tables via metadata instead of manual string concatenation. For instance, a query builder often supports a `schema` or namespace option and automatically quotes identifiers when generating SQL.

```text
Pseudocode:
    approvedSchema = tenantRegistry.lookup(authorizedTenantId)
    table = QueryBuilder.table("orders", schema=approvedSchema)
    query = table.select("id", "total_cents")
                 .where("status", "=", validatedStatus)
    db.execute(query)
```

This pseudocode illustrates the idea; method names vary by ORM. Never assume an ORM enforces tenant authorization automatically or handles parameterization identically across all APIs. Check:

- Whether the `schema`/table-name API genuinely **quotes identifiers** or concatenates raw strings.
- Whether `raw`, `literal`, native SQL, or expression-fragment APIs accept strings from requests.
- Whether ORM mapping/model caches or prepared statement plans can mix schemas across tenants if cache keys omit tenant identity.
- Whether the ORM's session/connection pool retains `search_path` or tenant roles across requests.
- Whether migration tools apply the correct schema mapping and provisioned tenant list.

Some frameworks offer `schema_translate_map` or similar mechanisms. These are utilities for switching namespaces during SQL generation, **not security guarantees**: you must still protect the schema source, DB account privileges, and session lifecycle.

## 12. Other Risks: Valid Names, Wrong Decisions

Not every vulnerability in dynamic schemas stems from injection characters. Common failures include:

- **Cross-tenant access:** a tenant A user submits B's `tenantId`; if the server only checks that the schema exists, it can read B's data.
- **Registry poisoning:** an admin or import task allows editing a tenant's `schema_name`; the query quotes identifiers flawlessly yet points to the wrong data.
- **Search-path confusion:** an unqualified query resolves a different table after the session altered its search path.
- **Connection reuse leak:** a new request borrows a connection retaining the previous request's role or `search_path`.
- **Identifier collision:** transforming a tenant ID into a schema name truncates, lacks uniqueness, or alters casing rules, causing multiple tenants to map to one schema.
- **DDL privilege escalation:** an endpoint supporting custom schemas runs as a database owner/superuser.
- **Dynamic query structure:** the app quotes the schema yet still concatenates `sortBy`, `filter`, or dynamic column names directly from input.
- **Second-order injection:** a schema name or SQL fragment stored safely in the registry is later concatenated into SQL text by another job.

Keep each control distinct: **identifier quoting** protects syntax; **registry integrity and authorization** protect object selection; **DB permissions and connection lifecycle** protect execution scope; **parameter binding** protects values.

## 13. Design Checklist for Dynamic Schema APIs

| Review Question | Target Practice |
| --- | --- |
| Does the client send schema names directly? | Never as an authoritative source; use tenant ID and registry lookup after authorization |
| Where are tenant permissions checked? | Every operation checks membership/role for the selected tenant |
| How are schema names generated? | By authorized provisioning, with uniqueness, naming policy, and mapping integrity |
| How do identifiers enter SQL? | Dialect-accurate `Identifier`/SQL builder API, quoting each component |
| How are values like order ID/status handled? | Schema validation followed by placeholder binding |
| Are there dynamic `ORDER BY`, columns, or tables? | Enums/allowlists and server-constant SQL fragments |
| Does it rely on `search_path`? | Prefer qualified names; if used, manage scope/reset/pool |
| What privileges does the database role hold? | Least privilege; DDL separated from runtime |
| Can an app bug read another tenant's schema? | Assess isolation via DB roles, network, monitoring, and cross-tenant tests |
| Do ORMs/drivers have raw escape hatches? | Audit, restrict usage, verify actual quoting/binding |
| Do background jobs/migrations run queries? | Same authorization, registry, and builder rules as API paths |
| Do errors/logs leak schemas, SQL, or secrets? | Consistent error handling, structured logs, redact sensitive data |

Using schema-per-tenant can increase migration overhead, connection management complexity, and object counts. When choosing an architecture, weigh shared tables with `tenant_id`/RLS, schema-per-tenant, and database-per-tenant against isolation, operational, and performance needs. No architecture replaces application-level authorization checks.

## 14. Security Testing for Dynamic Schemas

Run tests only in authorized environments, using two sample tenants with clearly distinguishable data. Observe **the actual schema/table queried**, database privileges, and business outcomes—not merely HTTP status codes.

| Scenario | Test Input / Action | Expectation |
| --- | --- | --- |
| Valid tenant | Principal A requests tenant A | Reads only schema A, authorized data |
| Cross-tenant access | Principal A requests tenant B | Rejected at authorization, never queries B |
| Spoofed schema header | `X-Tenant-Schema: tenant_b2` | Has zero effect on selected schema |
| Special chars in schema name | Test registry containing quotes, dots, or spaces | Cannot break out of identifier; optionally rejected by naming policy |
| Dot in schema name | Simulated registry name `tenant.a` | If accepted, treated as **one schema name**, never split into schema.table |
| SQL injection values | `status` containing quotes/operators | Remains a bound value, never alters SQL predicate |
| `ORDER BY` injection | `sortBy` containing SQL fragment | Rejected as outside allowlist |
| Nonexistent schema | Tenant with broken mapping or unprovisioned | Controlled error, never falls back to `public` or another schema |
| Disabled tenant | Registry `is_active = FALSE` | Access denied even if schema still exists |
| Pool reuse | Query A then B on the same connection | B never mistakenly reads A's data, even after errors/rollbacks |
| Wrong `CREATE` privileges | Runtime role tries creating out-of-scope objects | Denied by database; runtime lacks DDL privileges |
| Search-path shadowing | Create decoy object in low-trust schema in test DB | Critical queries still resolve the right object |
| Multi-tenant migration | Update schemas from provisioned list | Never skips a tenant or modifies out-of-registry schemas |
| Altered registry | Simulate tampered mapping in test env | Policy violation detected / no silent overwrite |
| ORM session cache | Alternate tenants on the same ORM session/pool | SQL and mappings do not retain the wrong schema |

### Automated Testing Suggestions

An integration test can set up `orders` tables for tenants A and B with distinct identifiable rows. Authenticate as a principal belonging only to A, call the API with both tenant IDs, and verify:

1. Tenant A returns A's exact rows.
2. Tenant B is rejected, even though `tenantId` is properly formatted and B genuinely exists.
3. Adding a client-forged `X-Tenant-Schema` header does not alter the outcome.
4. Sending quotes or SQL-like strings in data fields leaves the query structure unchanged.
5. After request A fails, request B still gets the right schema and permissions when borrowing a connection from the pool.

At the repository layer, verify that generated statements carry proper qualified identifiers while `status` and `orderId` are passed as separate parameters. Never log real credentials or personal data.

## 15. Case Study: Multi-Tenant Reporting API

A reporting endpoint receives:

```http
GET /reports?tenantId=tenant-b&sort=created_at%20DESC HTTP/1.1
Host: api.example.test
X-Database-Schema: tenant_b
```

Current code:

```python
# UNSAFE — illustrates flaws to identify.
schema = request.headers["X-Database-Schema"]
sort = request.args["sort"]
sql_text = f"SELECT * FROM {schema}.invoices ORDER BY {sort}"
cur.execute(sql_text)
```

The service uses a database account with read access to all schemas; earlier it also ran `SET search_path` for another feature and returned the connection to the pool.

**Questions:** Identify the main security flaws and propose a fixed design, including test cases verifying no cross-tenant access.

**Suggested answers:**

1. `X-Database-Schema` is a client-controllable header; never treat it as the schema source. The server must authenticate the principal, verify authorization for `tenantId`, and look up a protected registry.
2. Schema names are **identifiers**: construct `"schema"."invoices"` with the driver's identifier-quoting API (e.g., `sql.Identifier(schema_name, "invoices")`), never raw f-string interpolation.
3. `sort` is a **SQL syntax fragment**: accept only an enum like `newest|oldest`, mapped to code constants `created_at DESC|ASC`. Bind any additional filter values via placeholders.
4. A runtime role able to read all tenants increases impact if the app has bugs. Evaluate restricting privileges or isolating DB roles/credentials per tenant, separating DDL accounts, and adding auditing.
5. Never rely on leftover `search_path` state in the connection pool to choose schemas. Prefer qualified names and test state resets across errors, rollbacks, and connection releases.
6. Reject unauthorized tenants, inactive tenants, or missing mappings; never silently fall back to `public`.
7. Test principal A requesting schema B via headers, query parameters, and background jobs; test out-of-allowlist sorts, SQL characters in values, and A/B connection reuse.

Safe query sketch:

```python
from psycopg import sql

# schema_name is returned by the registry after authorization.
sort_map = {
    "newest": sql.SQL("created_at DESC"),
    "oldest": sql.SQL("created_at ASC"),
}

if sort_key not in sort_map:
    raise ValueError("Invalid sort")

statement = sql.SQL(
    "SELECT id, total_cents FROM {} "
    "WHERE status = %s ORDER BY {} LIMIT %s"
).format(
    sql.Identifier(schema_name, "invoices"),
    sort_map[sort_key]
)
with conn.cursor() as cur:
    cur.execute(statement, (validated_status, 100))
    rows = cur.fetchall()
```

In this example, `schema_name` must originate from an access-controlled registry, `sort_key` from a validated enum, `validated_status` as bound data, and `conn` must use an appropriate database account. Making SQL syntax immune to injection **does not automatically prove** the user is authorized to view invoices in that schema.

## Key Takeaways

**Dynamic schema is the problem of choosing part of SQL structure at runtime, not merely changing a value.** Placeholders are for data, whereas schema/table names are identifiers that must be constructed using a dialect-accurate identifier-quoting API. The schema source must be derived after **authorization** from a system-controlled registry; never trust headers or client-sent parameters. Combine **fully qualified names**, `search_path` controls, connection pool hygiene, least-privilege DB accounts, controlled migrations, validation, and cross-tenant testing to preserve both **SQL syntax boundaries** and **tenant data boundaries**.
