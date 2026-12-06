# Least Privilege for Database Accounts

A MyBatis mapper can only execute operations that the JDBC account has privileges to perform. If the datasource uses an account owning the entire schema or an administrative account, a SQL bug, an unchecked call path, or a compromised component can have a far wider blast radius than the application actually needs.

The principle of least privilege grants each account strictly the capabilities required for its role, on the exact objects and scope needed. In MyBatis applications, this requires reviewing mappers, SQL, datasources, migrations, and operational tasks rather than granting broad privileges simply so every statement runs.

## 1. Database privileges are a separate defense layer

There are at least three distinct layers:

```text
Application authorization
    → Which use cases on which data may the user perform?

SQL and mapping
    → Are tenant, owner, state, and binding conditions correct?

Database account privileges
    → Which operations is the technical connection permitted to perform?
```

Database accounts are typically shared across many requests via a connection pool. The database does not automatically know which business user an HTTP request belongs to merely because the mapper has `#{userId}`.

Therefore:

- An account with only `SELECT` does not guarantee every selected row belongs to the right user.
- Tenant conditions in SQL do not replace restricting DDL privileges on the account.
- `#{...}` provides value binding, not reduced privileges on the connection.
- Least privilege limits blast radius; it does not replace authorization checks and query design.

## 2. Separate accounts by actual operational role

| Role | Typical needs | Privileges usually unnecessary |
|---|---|---|
| Transactional application | `SELECT` and required write operations on owned data | Creating/dropping tables, managing roles, granting privileges to others |
| Read-only reporting | `SELECT` on permitted tables/views | `INSERT`, `UPDATE`, `DELETE`, unneeded sequence privileges |
| Migration | Creating/altering objects and migrating data as planned | Server-wide admin privileges if schema scope suffices |
| Specialized operational task | A defined set of operations such as archiving or purging | Full privileges across the entire database merely for running in the background |
| System monitoring | Defined observability capabilities | Reading all business data or altering schemas |

Not every mapper method needs its own account. Separating by operational boundaries and required capabilities is usually more practical.

An application instance handling only order workflows must not by default be able to edit payroll data, manage database accounts, or drop the entire schema.

### Separate migration from runtime

Runtime generally needs DML, whereas migrations need some DDL. If both share one account, the application retains schema-altering privileges throughout request serving.

You can run migrations in a dedicated deployment step with separate credentials, then start the application with the runtime account. For applications running migrations at startup, clearly recognize which process holds elevated connection info and capabilities and during which phase.

Merely renaming a variable from `adminUser` to `appUser` does not reduce privileges. Verify effective privileges inside the database.

## 3. Inventory privileges from actually used statements

Example of an order module:

| Component | SQL operation | Privileges to review |
|---|---|---|
| `OrderQueryMapper.findById` | `SELECT` from `shop.orders` | Schema usage and `SELECT` on needed data |
| `OrderCommandMapper.insert` | `INSERT` and key retrieval | `INSERT`, returned column or sequence privileges depending on key generation |
| `OrderCommandMapper.changeStatus` | Conditional `UPDATE` of status/version | `UPDATE` on those columns and `SELECT` for conditions/`RETURNING` per database |
| `OrderExportMapper` | `SELECT` from reporting view | `SELECT` on the view and the view's privilege semantics |
| Migration | `ALTER TABLE`, `CREATE INDEX` | Ownership or corresponding DDL privileges |

MyBatis `useGeneratedKeys`, `selectKey`, or a SQL provider can introduce needs not obvious from the method name alone. Stored procedures can also execute internal operations differing from what a mapper call appears to do.

Inspect:

- Actual tables, views, sequences, and routines used.
- Read/written columns if restricting at column level.
- Statements executed at startup, health checks, or background processing.
- Mapper resources loaded into each `SqlSessionFactory`.
- Hand-written SQL paths outside primary mappers.

If there is no `DELETE` use case, do not grant `DELETE` simply because a config template routinely grants all four CRUD privileges.

## 4. Example PostgreSQL roles with clear scope

The SQL below illustrates a PostgreSQL database named `shopdb`. It must be executed by an administrator or provisioning process with appropriate authority, following the environment's privilege plan. Do not copy this exact list blindly for every database or module.

### Create owner role and runtime roles

```sql
CREATE ROLE shop_owner NOLOGIN;
CREATE ROLE order_runtime NOLOGIN;
CREATE ROLE order_reader NOLOGIN;

CREATE ROLE order_api_login
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

CREATE ROLE order_report_login
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

CREATE ROLE shop_migration_login
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

GRANT order_runtime TO order_api_login;
GRANT order_reader TO order_report_login;
GRANT shop_owner TO shop_migration_login;
```

This covers roles/privileges only, not full configuration of authentication mechanisms, passwords, certificates, or connection limits. Credentials must be provisioned through a proper secrets management workflow, never placing a shared password inside committed SQL files.

`order_api_login` and `order_report_login` must not be members of `shop_owner`. If runtime owns tables or can switch to the owner role, looking only at DML `GRANT` statements will not reflect effective privileges.

### Create schema with a separate owner

```sql
CREATE SCHEMA shop AUTHORIZATION shop_owner;

GRANT CONNECT ON DATABASE shopdb
    TO order_api_login, order_report_login, shop_migration_login;
```

Explicitly granting `CONNECT` does not revoke existing grants via `PUBLIC` or other roles. Audit those privilege paths in the real environment.

Migrations can create objects under an explicitly chosen owner role:

```sql
SET ROLE shop_owner;

CREATE TABLE shop.orders (
    id BIGSERIAL PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

RESET ROLE;
```

`SET ROLE` here runs in a migration session with appropriate membership. Runtime must not retain permission to switch to `shop_owner`.

Creating objects under a consistent owner also matters for default privileges. Objects created by a different role may not inherit the default policies the team assumed were configured.

## 5. Grant just enough DML and sequence privileges

```sql
GRANT USAGE ON SCHEMA shop
    TO order_runtime, order_reader;

GRANT SELECT ON TABLE shop.orders
    TO order_runtime, order_reader;

GRANT INSERT ON TABLE shop.orders
    TO order_runtime;

GRANT UPDATE (status, version) ON TABLE shop.orders
    TO order_runtime;

GRANT USAGE ON SEQUENCE shop.orders_id_seq
    TO order_runtime;
```

In this example:

- Runtime can read orders, create orders, and change status/version.
- Runtime cannot modify `total_amount` via `UPDATE` under these grants alone.
- Runtime cannot `DELETE` or `TRUNCATE` the table simply because it has `INSERT`/`UPDATE`.
- Reader only has the stated read privileges and does not need to fetch new values from the sequence.

`BIGSERIAL` uses a sequence. Table privileges and sequence usage privileges are separate objects in PostgreSQL. If `INSERT` invokes a sequence without the corresponding privilege, the application may fail even with `INSERT` on the table.

Other ID generation methods, such as identity columns, explicit sequence calls, `selectKey`, or application-side ID generators, must be evaluated for their specific mechanism. Do not reflexively grant all privileges on all sequences when encountering a generated-key error.

### Column-level privileges carry maintenance cost

Generated SQL might `UPDATE` more columns than the use case needs. With grants limited to `status, version`, it will be rejected if it writes extra columns. That can be a useful signal that the mapper does not match the contract, rather than a reason to automatically broaden all privileges.

If the application genuinely has an approved use case to modify the amount, design the operation and matching grant. The goal is supporting approved functionality, not breaking the application.

The `INSERT` privilege in the example is table-level. If restricting insertable columns is needed, column-level privileges can be used while considering defaults, generated keys, and exact `INSERT` statements.

## 6. Effective privileges come from multiple sources

An account can acquire privileges via:

- Direct `GRANT`.
- Roles it belongs to and role-switching capabilities.
- `PUBLIC` privileges.
- Object ownership.
- Special attributes such as superuser or bypass RLS.
- Routines/views with execution semantics under another role's privileges.

Thus, not seeing `GRANT DELETE TO order_api_login` does not prove the account cannot delete. It might inherit privileges through `order_runtime`, a legacy role, or ownership.

Never use an administrative account in development and only test runtime privileges in production. Missing-privilege failures and excess privileges are both easily missed if all tests run as owner.

### Sample PostgreSQL inspection queries

```sql
SELECT
    has_schema_privilege(
        'order_api_login', 'shop', 'USAGE'
    ) AS can_use_schema,
    has_table_privilege(
        'order_api_login', 'shop.orders', 'SELECT'
    ) AS can_select,
    has_column_privilege(
        'order_api_login', 'shop.orders', 'status', 'UPDATE'
    ) AS can_update_status,
    has_column_privilege(
        'order_api_login', 'shop.orders', 'total_amount', 'UPDATE'
    ) AS can_update_total,
    has_sequence_privilege(
        'order_api_login', 'shop.orders_id_seq', 'USAGE'
    ) AS can_use_order_sequence;
```

Privilege inspection queries are helpful but do not fully replace logging in with the real account and running the use cases. Consider current roles, `SET ROLE` capabilities, ownership, and special privilege mechanisms the application might use.

## 7. New objects and default privileges

Granting privileges on existing tables does not automatically give newly created tables the same grants. Choose a policy:

### Explicit grants in migrations

Migrations create a new table or sequence and then grant exact privileges to the needed roles. This makes it easy to keep scopes narrow when tables within the same schema vary in sensitivity.

### Default privileges for a uniform scope

Example:

```sql
ALTER DEFAULT PRIVILEGES
    FOR ROLE shop_owner
    IN SCHEMA shop
    GRANT SELECT ON TABLES TO order_reader;
```

This states the intent to grant `SELECT` on future table/view objects in that scope created by `shop_owner`. It does not retroactively grant privileges on existing objects and does not automatically apply to objects created by a different owner.

Use such a broad future grant only if `order_reader` is truly permitted to read every object in that scope. If the schema may later hold sensitive new tables, explicit per-object grants may be safer.

Similarly, default privileges for sequences must be considered separately. Never assume default privileges on `TABLES` cover sequences automatically.

When column-level privileges are part of the design, migrations altering columns or recreating objects must update corresponding grants. Privilege checks should be part of schema-change verification.

## 8. Put the right account into each datasource

Illustrative runtime configuration:

```yaml
spring:
  datasource:
    url: ${ORDER_DB_URL}
    username: ${ORDER_DB_USER}
    password: ${ORDER_DB_PASSWORD}

mybatis:
  mapper-locations: classpath*:mybatis/order/**/*.xml
```

These variables must point to the runtime account, not the migration or owner account. Never log passwords or full connection strings containing credentials.

Naming a datasource `readOnly` does not reduce privileges. `@Transactional(readOnly = true)` also does not replace provisioning a read-only account. When a connection must be unable to write at the database level, configure and verify privileges on that exact account.

With multiple datasources:

```text
Order transaction mapper
    → Transactional SqlSessionFactory
        → runtime datasource

Report mapper
    → Reporting SqlSessionFactory
        → reader datasource
```

Verify `@MapperScan` or equivalent configuration binds each mapper group to the right factory. A read mapper accidentally wired to the owner datasource will still run successfully while violating privilege design.

### Connection pools and session state

Never arbitrarily run `SET ROLE` to elevate privileges and return the connection to the pool without reliable state restoration. The next request could receive a session with unexpected capabilities.

Separating datasources by role is usually easier to observe than switching roles per request. If the architecture requires switching roles or session context, establish explicit setup, cleanup, and error-path verification contracts.

## 9. Views, functions, and RLS need separate evaluation

### Restricted views or reports

A reporting account may receive `SELECT` only on views returning required columns or aggregated data rather than full base tables. Verify view privilege semantics and execution modes for the database and configuration in use.

A view named `safe` does not prove it avoids exposing sensitive columns or opening out-of-contract access paths.

### Stored routines

An account with only `EXECUTE` on a routine can still cause wide impact if the routine runs under owner privileges and allows broad actions. Review both calling privileges and the routine's body and execution semantics.

Routines running with higher privileges than the caller must control scope, name resolution, and inputs. Runtime must not be able to create objects in a schema trusted by privileged code and abuse name resolution.

### Row-level security

RLS can add row-level enforcement if roles, policies, and caller context are properly designed. Never assume enabling RLS suffices if runtime remains the table owner or holds bypass privileges.

If policies depend on tenant in session state, ensure the tenant source is trusted and never bleeds across the pool. A client-chosen value does not become authorization merely by being placed into the database session.

These are separate defense layers with their own contracts, not features MyBatis applies automatically upon seeing `tenantId` in parameters.

## 10. Test with the exact runtime account

A verification suite should cover both allowed and denied operations.

| Account | Operation | Expectation per example |
|---|---|---|
| Runtime | `SELECT` orders | Permitted at database privilege level |
| Runtime | `INSERT` using granted sequence | Permitted |
| Runtime | `UPDATE` status/version | Permitted |
| Runtime | `UPDATE` `total_amount` | Denied if no other privilege source exists |
| Runtime | `DELETE` or `TRUNCATE` orders | Denied |
| Runtime | `CREATE TABLE` in schema `shop` | Denied |
| Reader | `SELECT` granted data | Permitted |
| Reader | `INSERT`/`UPDATE`/`DELETE` | Denied |
| Runtime | Switch to owner role | Denied per design |

Each negative test must run in a controlled test context. In PostgreSQL, an error inside a transaction puts the transaction into an aborted state until rollback; never let an initial failure cause subsequent checks to report misleading results.

Tests must not merely read the `GRANT` file and declare correctness. Verify which account the connection actually uses and execute the relevant statements.

### MyBatis integration checks

Beyond isolated grants, run:

- An order-creation flow with generated keys.
- A conditional, versioned update.
- A multi-operation transaction rollback.
- Reporting mappers using the reader account.
- Runs following migrations that add new tables/columns/sequences.

If tests use database containers, separate the initialization/migration account from the account used by application tests to execute mappers.

## 11. Handle missing-privilege errors without loosening arbitrarily

| Error or symptom | What to check |
|---|---|
| Missing schema privilege | Does runtime have `USAGE` on the target schema? |
| Missing sequence privilege | Which sequence does ID generation use, and which privilege is needed? |
| Only one `UPDATE` fails | Does SQL write an out-of-contract column or miss a column grant? |
| New table fails after deploy | Did the migration grant privileges and set owner/default privileges properly? |
| Reader can still write | Is there an inherited role, ownership, or misconfigured datasource? |
| Fails only in packaged environment | Do mappers/factories/datasources differ from the test environment? |

Never fix every error with `GRANT ALL ON ALL TABLES` or reverting to an admin account. First verify whether the operation belongs to an approved feature, then fix the SQL, configuration, or minimal grant required.

When retiring a use case or changing designs, review old privileges too. Grants that only accumulate over years drift away from least privilege even if each addition had a reason at the time.

## 12. Limits of this defense layer

A read-only account can still read all data it has `SELECT` on. If the application is tricked into running an unintended query, read-only privileges do not prevent data disclosure within that scope.

An account permitted to `UPDATE` status can still modify many rows if SQL lacks predicates and database privileges do not restrict rows. Therefore, combine:

- Value binding and SQL structural allowlists where needed.
- Object, tenant, and state permission predicates.
- Bounds and verification for batch operations.
- Appropriately scoped database roles.
- Properly separated migration, secret, pool, and logging configurations.

Least privilege provides an independent technical boundary for MyBatis connections. Its value lies in ensuring runtime has enough capability to perform its defined job while holding no ownership, administrative, or data-manipulation privileges that the use cases do not require.