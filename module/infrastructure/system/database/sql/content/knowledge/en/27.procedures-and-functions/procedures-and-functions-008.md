# Call Privileges, Execution Principal, and Object Access Scope in SQL Procedures and Functions

An application often needs employees to view balances, update order statuses, or compute a metric without **directly granting read or write access to entire sensitive tables**. Stored procedures and stored functions can provide a controlled data-access interface:

- Users are permitted to **invoke** a specific routine.
- The routine executes a predefined set of `SELECT`, `INSERT`, `UPDATE`, or `DELETE` statements.
- The DBMS determines **whose privileges are checked when the routine accesses objects inside its body**.
- The returned results can be far narrower than full table read access.

However, a single `GRANT EXECUTE` is not enough to conclude whether a caller can read underlying tables, and a routine running under its creator's privileges can become a **privilege-escalation vulnerability** if parameters, dynamic SQL, and tenant boundaries are left unchecked.

This lesson belongs to the **Procedures and Functions** chapter of the **Database SQL** module, focusing on three questions:

1. **Call privilege:** who is allowed to invoke a procedure/function via `CALL`, `EXEC`, or `SELECT function(...)`?
2. **Execution principal:** while the routine runs, does the DBMS check privileges against the **caller** (*invoker/caller*) or the **definer/owner** (*definer/owner*)?
3. **Object access scope:** how does the routine resolve and access tables, views, schemas, nested routines, rows, and cross-database objects?

This topic spans both security and architecture: **a syntactically valid routine is not automatically permission-safe**. We use PostgreSQL for detailed examples, then compare MySQL/MariaDB, SQL Server, Oracle, and SQLite.

> Examples involving role management, schemas, and GRANTs require an administrative or suitably privileged account. Run them only on a **test database**; never create roles, grant privileges, or deploy `SECURITY DEFINER`/`EXECUTE AS OWNER` in production without authorization policies and security review.

## 1. Four Concepts That Must Be Kept Separate

### 1.1. A Routine Is a Callable Object

A **stored function** typically returns a value or a set of rows, for example:

```sql
-- PostgreSQL: function returning a single value.
SELECT api.calculate_fee(1000.00);
```

A **stored procedure** is typically invoked as an action:

```sql
-- PostgreSQL: procedure invoked via CALL.
CALL api.close_order(101);
```

Syntax varies by system:

- PostgreSQL: `SELECT schema.function(args)` or `CALL schema.procedure(args)`.
- MySQL/MariaDB: `CALL schema.procedure(args)`; functions typically appear in expressions like `SELECT schema.function(args)`.
- SQL Server: `EXEC schema.procedure @param = ...`, `EXECUTE ...`; scalar functions typically appear in `SELECT schema.function(args)`.
- Oracle: procedures via PL/SQL or `CALL` depending on context; functions via SQL/PLSQL when eligible.
- SQLite: no server-managed SQL stored procedures like the DBMSs above; application-registered functions follow a different API model.

Placing a routine in a schema does not mean everyone can call it. Conversely, someone allowed to call a routine does not necessarily have permission to alter its definition.

### 1.2. Routine Call Privileges

**Call privilege** is the check at the routine's entry gate. Common examples:

```sql
-- PostgreSQL syntax example:
GRANT EXECUTE ON FUNCTION api.get_balance(bigint) TO app_reader;

-- PostgreSQL:
GRANT EXECUTE ON PROCEDURE api.close_order(bigint) TO app_operator;
```

In SQL Server, procedures and scalar functions normally use `EXECUTE`. For **table-valued functions**, `SELECT` permission is a key distinction to watch.

### 1.3. Execution Principal and Internal Permission Checks

A routine may contain:

```sql
SELECT balance
FROM private.accounts
WHERE account_id = ...;
```

The DBMS must decide **whose `SELECT` privilege** on `private.accounts` is checked.

Two primary models:

- **Invoker/caller rights:** uses the privileges of the principal calling the routine.
- **Definer/owner rights:** uses the privileges of the principal who defined or owns the routine per DBMS rules.

SQL Server also has **ownership chaining**: when a module and underlying table share the same owner, table permissions may not be checked separately even when the module runs under the default caller context.

### 1.4. Object Access Scope

It is not just `SELECT` on one table. A statement inside a routine can traverse multiple layers:

```text
Session / DB principal
             |
             v
Resolve database + schema + routine
             |
             v
Routine call privilege: EXECUTE / SELECT as applicable
             |
             v
Establish execution context (caller / owner / definer)
             |
             v
Resolve object names inside routine
             |
             v
Schema, table, column, view, and nested-routine privileges
             |
             v
RLS, row policies, triggers, constraints, and business logic
             |
             v
Result or error
```

This is a **mental model**, not a strict universal physical check order across every DBMS. Certain checks can be bypassed via ownership chaining or specialized privilege mechanisms.

## 2. Why GRANT EXECUTE Alone Is Not Enough

Suppose table `private.accounts` exists:

| account_id | owner_name | balance |
|---:|---|---:|
| 101 | An | 3500.00 |
| 102 | Bình | 7200.00 |
| 103 | Chi | 1400.00 |

A function:

```sql
-- Conceptual description, not tied to a specific DBMS yet.
get_balance(account_id) =
    SELECT balance FROM private.accounts
    WHERE account_id = account_id_input;
```

Grant call access:

```sql
GRANT EXECUTE ON FUNCTION api.get_balance(bigint) TO report_reader;
```

At least three outcomes are possible:

1. **Invoker-rights routine:** `report_reader` can enter the function, yet if it lacks privileges on `private.accounts`, the internal SELECT fails.
2. **Definer-rights routine:** `report_reader` can call it, while the internal SELECT runs using the routine owner's table privileges; the call succeeds.
3. **SQL Server with a valid ownership chain:** caller has `EXECUTE` on the procedure and no `SELECT` on the table, yet static queries inside the procedure succeed because table permissions are skipped along an unbroken ownership chain.

Hence, there is no universal rule like “GRANT EXECUTE grants table SELECT” or “callers must always have direct table SELECT”.

## 3. Three Identities: Login, Effective Role, and Routine Owner

Systems represent identity at multiple levels:

| Identity Type | Meaning |
|---|---|
| **Session/login principal** | Account used to log in or connect to the DB |
| **Effective execution principal** | Principal whose privileges apply while executing a statement or routine |
| **Routine owner/definer** | Principal associated with the routine, potentially used as its execution context |

Features such as role activation, `SET ROLE`, or `EXECUTE AS` can cause the **effective identity** to differ from the initial login session identity.

### 3.1. PostgreSQL CURRENT_USER and SESSION_USER

In PostgreSQL:

```sql
SELECT
    session_user AS login_identity,
    current_user AS effective_identity;
```

- `session_user` is normally the initial login identity of the session (changeable in certain privileged contexts).
- `current_user` is the effective role checked for permissions at call time.
- `SET ROLE another_role` makes `current_user` differ from `session_user`.
- Inside a `SECURITY DEFINER` function, `current_user` temporarily switches to the **function owner** for the duration of execution.

In applications using connection pools, both values may simply be a **shared service account**, not the web/app end user. Never use `SESSION_USER` as an end-customer ID when multiple users share one DB login.

### 3.2. MySQL USER() and CURRENT_USER()

MySQL distinguishes the connecting client identity from the effective privilege account. Inside a `SQL SECURITY DEFINER` routine, `CURRENT_USER()` reflects the definer account per execution rules, while `USER()` reflects the client login/connection info. Neither replaces application-tier end-user authentication.

### 3.3. SQL Server and Oracle

SQL Server has functions like `ORIGINAL_LOGIN()`, `SUSER_SNAME()`, `USER_NAME()`, and `EXECUTE AS` contexts. Their server vs. database scopes differ; do not treat them as synonyms.

Oracle has `SYS_CONTEXT('USERENV', 'SESSION_USER')`, `CURRENT_USER`, and `CURRENT_SCHEMA`, which are affected by definer/invoker context. In PL/SQL units, current user and schema resolution can shift according to `AUTHID`.

## 4. PostgreSQL: Default SECURITY INVOKER

PostgreSQL runs functions and procedures by default under the **caller's** privileges:

```sql
CREATE FUNCTION api.example()
RETURNS integer
LANGUAGE sql
SECURITY INVOKER
AS $$
    SELECT 1;
$$;
```

You can omit `SECURITY INVOKER` since it is the default, though writing it explicitly signals that the routine **does not elevate privileges**.

With an invoker function containing SQL:

```sql
SELECT amount FROM private.payments WHERE payment_id = p_id;
```

the caller needs the required privileges for that SQL to run. Without schema `USAGE` or table `SELECT`, the call fails even if the caller holds `EXECUTE` on the function.

### 4.1. SECURITY DEFINER

PostgreSQL supports:

```sql
CREATE FUNCTION api.example()
RETURNS integer
LANGUAGE sql
SECURITY DEFINER
AS $$
    SELECT 1;
$$;
```

The routine runs with the privileges of the **function owner**, not the caller's arbitrary privileges.

This allows **encapsulating restricted access** to sensitive tables. It also means callers can indirectly trigger actions they lack direct permissions for.

**Security question:** Should a caller be allowed to pass any arbitrary `account_id` to retrieve its balance? If a function accepts an ID without checking ownership/tenant scope, a definer routine can unintentionally leak other tenants' or users' accounts.

### 4.2. Do Not Confuse SECURITY DEFINER with Table Ownership

The function owner **does not have to own the table**. To run `SELECT` inside a definer routine, the function owner simply needs the necessary table privileges (directly or via effective inheritance).

A dedicated `routine_owner` role granted **SELECT only on the required columns** can own the function. That is far safer than letting a superuser or full-admin account own routines.

## 5. PostgreSQL: Building a Two-Role, Two-Schema Test Lab

The following lab demonstrates the entry gate, execution role, and table privileges.

**Requirement:** execute as an admin/superuser account **on a test database**. Roles and schemas use the `lab_` prefix to avoid colliding with real systems. If they already exist, pick different names or use an approved reset process. Never run `DROP ROLE/SCHEMA CASCADE` casually on shared databases.

### 5.1. Create Roles

```sql
-- PostgreSQL: account with role-management privileges.
CREATE ROLE lab_routine_owner NOLOGIN;
CREATE ROLE lab_routine_caller NOLOGIN;
```

- `lab_routine_owner`: a **non-login** role used as the routine owner with table read privileges.
- `lab_routine_caller`: a **non-login** role simulating the calling application's privileges.
- `NOLOGIN` does not prevent a role from owning objects or being activated via `SET ROLE` by an authorized account.

In real applications, a service login role can gain privileges via role membership, subject to `INHERIT`/`SET ROLE` settings and PostgreSQL version rules.

### 5.2. Create Schemas and Sensitive Table

```sql
CREATE SCHEMA lab_data;
CREATE SCHEMA lab_api;

CREATE TABLE lab_data.payments (
    payment_id BIGINT PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    internal_note TEXT NOT NULL
);

INSERT INTO lab_data.payments
    (payment_id, tenant_id, amount, internal_note)
VALUES
    (1, 10, 3500.00, 'Internal account note A'),
    (2, 10, 7200.00, 'Internal account note B'),
    (3, 20, 1400.00, 'Internal account note C');
```

The table intentionally includes a sensitive `internal_note` column. Our routine API exposes only `amount`, not the entire row.

### 5.3. Grant Least Privileges to the Routine Owner

```sql
-- Restrict the data schema if PUBLIC has unintended privileges.
REVOKE ALL ON SCHEMA lab_data FROM PUBLIC;

-- The routine owner needs to look up objects in the data schema.
GRANT USAGE ON SCHEMA lab_data TO lab_routine_owner;

-- Grant only the columns needed by the function.
GRANT SELECT (payment_id, amount)
ON lab_data.payments
TO lab_routine_owner;

-- This role must be able to own functions in the API schema.
GRANT USAGE, CREATE
ON SCHEMA lab_api
TO lab_routine_owner;

-- The caller only needs to see the API schema and receive EXECUTE next.
GRANT USAGE ON SCHEMA lab_api TO lab_routine_caller;
```

**Do not grant** `USAGE` on `lab_data` or `SELECT` on `lab_data.payments` to `lab_routine_caller`. Thus the caller cannot query the table directly under this test policy.

### 5.4. Create a SECURITY DEFINER Function and Restrict Callers

```sql
-- PostgreSQL: run as a suitably privileged admin role.
BEGIN;

CREATE FUNCTION lab_api.payment_amount(p_payment_id bigint)
RETURNS numeric
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
    SELECT p.amount
    FROM lab_data.payments AS p
    WHERE p.payment_id = p_payment_id;
$$;

-- Transfer ownership to the least-privileged owner role.
ALTER FUNCTION lab_api.payment_amount(bigint)
OWNER TO lab_routine_owner;

-- PostgreSQL grants EXECUTE to PUBLIC on newly created functions by default.
REVOKE ALL ON FUNCTION lab_api.payment_amount(bigint)
FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lab_api.payment_amount(bigint)
TO lab_routine_caller;

COMMIT;
```

Design rationale:

1. Placing the function in `lab_api` separates the **caller-facing API** from the schema holding raw tables.
2. `SECURITY DEFINER`: the internal SELECT executes with `lab_routine_owner`'s privileges.
3. `SET search_path = pg_catalog, pg_temp`: avoids depending on a caller-controlled search path; `pg_temp` is placed last so temporary objects cannot shadow trusted schemas where applicable.
4. `lab_data.payments` is explicitly **schema-qualified**, preventing name-shadowing attacks.
5. The routine owner's `SELECT` privilege covers only `payment_id` and `amount`, excluding `internal_note`.
6. `REVOKE ... FROM PUBLIC` runs in the same transaction as `CREATE FUNCTION`, avoiding any window where the function is accidentally callable before its ACL is locked down.
7. `GRANT EXECUTE` grants only the routine entry point to the caller.

**Technical note:** `ALTER FUNCTION ... OWNER TO` requires appropriate privileges and `CREATE` on the target schema for the new owner (barring superuser exceptions). This lab assumes a superuser or full admin role executes the setup.

### 5.5. Test Calling as the Restricted Role

In an admin session permitted to run `SET ROLE`:

```sql
SET ROLE lab_routine_caller;

-- Valid: caller has USAGE on API schema and EXECUTE on function.
SELECT lab_api.payment_amount(1) AS amount;
-- 3500.00

RESET ROLE;
```

Inside the function, access to `lab_data.payments` is checked against `lab_routine_owner`.

Now test reading directly as the caller:

```sql
SET ROLE lab_routine_caller;

-- RUN SEPARATELY: expected to be denied.
SELECT *
FROM lab_data.payments;

RESET ROLE;
```

Direct `SELECT` bypasses the definer function, and the caller lacks schema/table privileges.

**Testing error note:** Running an intentionally failing statement inside a PostgreSQL transaction moves that transaction into an aborted state. Run failing tests separately or use rollbacks/savepoints rather than chaining multiple error tests in one transaction and misinterpreting subsequent errors.

### 5.6. Remaining Vulnerability in This Example: Arbitrary Parameter

The function accepts any `p_payment_id` supplied by the caller. A caller can run:

```sql
SELECT lab_api.payment_amount(3);
```

and retrieve tenant 20's amount, **even if that caller is supposed to serve only tenant 10**. This intentionally demonstrates that hiding a table is not the same as enforcing row-level authorization.

In production, routines must verify **authorization for the specific payment** against server-authenticated identity/tenant context—such as a protected authorization mapping table or properly designed RLS—rather than trusting a client-supplied `tenant_id`.

## 6. PostgreSQL: Same Query Under SECURITY INVOKER

Create a function with identical read logic running under caller rights:

```sql
BEGIN;

CREATE FUNCTION lab_api.payment_amount_invoker(p_payment_id bigint)
RETURNS numeric
LANGUAGE sql
SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
AS $$
    SELECT p.amount
    FROM lab_data.payments AS p
    WHERE p.payment_id = p_payment_id;
$$;

REVOKE ALL ON FUNCTION lab_api.payment_amount_invoker(bigint)
FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lab_api.payment_amount_invoker(bigint)
TO lab_routine_caller;

COMMIT;
```

Test:

```sql
SET ROLE lab_routine_caller;

-- RUN SEPARATELY: has EXECUTE, but lacks USAGE/SELECT on underlying table.
SELECT lab_api.payment_amount_invoker(1);

RESET ROLE;
```

The call enters the function, yet when the internal SQL attempts to read `lab_data.payments`, PostgreSQL denies it because the **effective role is the caller**.

Comparison:

| Check | `payment_amount` DEFINER | `payment_amount_invoker` INVOKER |
|---|---|---|
| Caller has EXECUTE? | Yes | Yes |
| Caller has USAGE on API schema? | Yes | Yes |
| Caller has direct SELECT on data table? | No | No |
| Identity used when accessing table | `lab_routine_owner` | `lab_routine_caller` |
| Can read amount via routine? | Yes, via owner privileges | No in test setup |
| Automatically validates tenant? | **No** | **No** |

If you also grant `USAGE` on `lab_data` and `SELECT` on the columns to the caller, the invoker function succeeds—but then the caller can also query the table directly, defeating the **API-only access** goal of this scenario.

## 7. PostgreSQL: Default EXECUTE Grant to PUBLIC Is a Classic Trap

An important PostgreSQL rule: **newly created functions and procedures have EXECUTE granted to `PUBLIC` by default**.

`PUBLIC` is not an individual role you create; it is a pseudo-role representing **every role** under ACL rules.

If you create:

```sql
CREATE FUNCTION lab_api.sensitive_operation(...)
RETURNS ...
LANGUAGE ...
SECURITY DEFINER
AS ...;
```

and forget to revoke default `EXECUTE`, the routine can be called much more broadly than intended as long as callers have schema access and no other restriction blocks them.

### 7.1. Safe Pattern at Creation Time

```sql
BEGIN;

-- CREATE FUNCTION / PROCEDURE here.

REVOKE ALL ON FUNCTION lab_api.sensitive_operation(bigint)
FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lab_api.sensitive_operation(bigint)
TO trusted_role;

COMMIT;
```

This skeleton assumes a function signature `(bigint)` created inside the transaction. Placing everything in **the same transaction** closes any window where the routine is visible to other sessions before its ACL is tightened, when using transactional DDL in PostgreSQL and migration tools.

### 7.2. Granting All Routines in a Schema Is Broad

PostgreSQL supports schema-wide grants:

```sql
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA lab_api
TO some_role;
```

This is a **broad grant**: it can include sensitive functions never meant for that role. Similarly, `ALTER DEFAULT PRIVILEGES` sets default privileges for future routines, requiring careful attention to **global vs. schema-scoped defaults**, creator role, and `PUBLIC` grants.

Never blindly grant schema-wide EXECUTE merely to silence a single “permission denied” error. For secure APIs, group schemas by trust boundary and grant permissions per **exact routine signature**.

## 8. PostgreSQL: Schema USAGE, Table Privileges, and EXECUTE Are Separate Gates

The same call:

```sql
SELECT lab_api.payment_amount(1);
```

can fail at different gates:

| Missing Privilege | Typical Consequence |
|---|---|
| `USAGE` on `lab_api` | Cannot resolve the function in the API schema via this path |
| `EXECUTE` on function `(bigint)` | Cannot call the function even though the schema is visible |
| `USAGE` on `lab_data` in effective context | Function cannot resolve/access the source table under its running role |
| `SELECT` on source table/columns in effective context | Internal SQL is denied |
| Running role blocked by RLS | Sees 0 or subset of rows despite holding table SELECT |
| Routine rejects tenant/parameter check | Business-logic failure independent of GRANTs |

**Conclusion:** permission to invoke a routine **does not** imply permission to view internal objects, and table permissions **do not** automatically grant call access to routines in another schema.

### 8.1. Name Resolution and search_path

In PostgreSQL:

```sql
SELECT payment_amount(1);
```

works only if the engine resolves the function in the active search path and the caller holds required privileges. A clearer habit is:

```sql
SELECT lab_api.payment_amount(1);
```

Specifying the schema does not grant permissions by itself, yet prevents accidentally calling an unintended routine with the same name in another schema.

Inside `SECURITY DEFINER`, unqualified references such as:

```sql
SELECT amount FROM payments WHERE payment_id = p_payment_id;
```

pose a risk if the caller controls `search_path` or creates objects in a higher-precedence schema. Always write:

```sql
FROM lab_data.payments
```

and configure a safe `SET search_path` on the routine, paying special attention to `pg_temp`.

### 8.2. Writable Schemas and Function Shadowing

If a schema where untrusted users hold `CREATE` appears ahead of a trusted schema in `search_path`, a user could create a colliding function, operator, or object to hijack SQL name resolution inside the routine.

**Schema-qualifying tables** is important, yet sensitive routines must also consider unqualified **functions and operators**, type resolution, and dynamic SQL. A sound baseline pins `pg_catalog` and trusted schemas explicitly, places `pg_temp` last, and denies `CREATE` on trusted schemas to callers.

### 8.3. Never Trust a Table-Name Parameter

Dangerous design example:

```text
SECURITY DEFINER function:
    input = arbitrary table name
    executes SELECT * FROM that table
```

If callers pick arbitrary table names, the function becomes a **universal reader for every table the owner can access**. Parameter binding and identifier quoting prevent SQL injection, yet **they do not solve authorization**.

If dynamic SQL is truly required, enforce an **explicit allowlist of permitted objects**, schema qualification, role/tenant authorization checks, and minimal owner privileges. Never execute arbitrary SQL strings passed from callers inside a definer routine.

## 9. PostgreSQL: Calling Privileges on Overloaded Functions by Signature

PostgreSQL supports **function overloading**: multiple functions sharing a name with different parameter type lists.

```sql
CREATE FUNCTION lab_api.format_id(p_id integer)
RETURNS text
LANGUAGE sql
AS $$ SELECT p_id::text; $$;

CREATE FUNCTION lab_api.format_id(p_id bigint)
RETURNS text
LANGUAGE sql
AS $$ SELECT p_id::text; $$;
```

These are two **distinct signatures**. Granting:

```sql
GRANT EXECUTE ON FUNCTION lab_api.format_id(integer)
TO lab_routine_caller;
```

does not mean you granted the same privilege on `lab_api.format_id(bigint)`.

Calls with explicit literals or casts pick the matching overload:

```sql
SELECT lab_api.format_id(42::integer);
SELECT lab_api.format_id(42::bigint);
```

For sensitive routines, always include the **full schema and parameter types in GRANT/REVOKE**. Adding a new overload later can introduce an alternate entry point with its own ACL or default privileges.

### 9.1. Procedure Grants Use PROCEDURE, Not FUNCTION

PostgreSQL:

```sql
-- Function
GRANT EXECUTE ON FUNCTION lab_api.format_id(integer)
TO lab_routine_caller;

-- Hypothetical existing procedure
GRANT EXECUTE ON PROCEDURE lab_api.process_batch(integer)
TO lab_routine_caller;
```

Corresponding calls:

```sql
SELECT lab_api.format_id(42);
CALL lab_api.process_batch(42);
```

Signatures and return shapes differ by routine kind. When auditing GRANT scripts, check default argument counts, `IN`/`OUT` modes, and overload names carefully.

## 10. PostgreSQL: SECURITY DEFINER Procedures and Transactions

PostgreSQL distinguishes **functions** and **procedures** in invocation syntax and transaction-management limits.

Normal SQL/PLpgSQL functions cannot arbitrarily `COMMIT`/`ROLLBACK` the caller's transaction.

Procedures invoked via `CALL` can control transactions under **specific conditions**, such as top-level calls subject to PostgreSQL's rules. However, PostgreSQL enforces an important restriction:

> **A procedure declared `SECURITY DEFINER` cannot execute transaction-control statements such as `COMMIT`/`ROLLBACK`.**

Additionally, procedures with routine-level `SET configuration_parameter` clauses are likewise restricted from executing transaction control.

Therefore, never write:

```sql
-- Illustrative disallowed pattern:
-- CREATE PROCEDURE api.do_everything()
-- SECURITY DEFINER
-- AS ... COMMIT ...;
```

expecting it to both elevate privileges and self-commit steps internally. Separate **business privileges** from **transaction boundaries**: let the caller or orchestrator manage commit/rollback per PostgreSQL rules.

## 11. RLS: Holding Table SELECT Still May Hide Rows

PostgreSQL **Row-Level Security (RLS)** restricts which rows a role can read or modify according to policies.

Conceptual multi-tenant table example:

```sql
ALTER TABLE app_data.orders ENABLE ROW LEVEL SECURITY;
```

Policies must then be defined for each role, operation, and tenant context. A user with table `SELECT` who lacks a matching policy for certain rows may see only a subset (or zero rows).

### 11.1. SECURITY DEFINER Changes Which Role RLS Evaluates Against

A `SECURITY DEFINER` function runs with the **function owner's** privileges. Consequently, RLS policies are evaluated against that owner's execution context rather than the caller's.

Special details:

- **Table owners** in PostgreSQL normally **bypass RLS** unless `FORCE ROW LEVEL SECURITY` is enabled on the table where applicable.
- Roles with `BYPASSRLS` or superusers bypass RLS per PostgreSQL rules.
- A definer routine owned by an overly privileged role can accidentally expose rows outside the caller's scope.

If your system relies on RLS for tenant isolation, verify **table owner**, **routine owner**, **FORCE RLS**, **BYPASSRLS**, and how the routine establishes identity. Never assume enabling RLS automatically applies caller policies inside every `SECURITY DEFINER` routine.

### 11.2. Do Not Trust Client-Chosen Custom Settings

A common pattern:

```sql
SELECT current_setting('app.tenant_id', true);
```

If an application lets clients freely send `SET app.tenant_id = ...`, that value **is not authenticated proof of tenant identity**. A custom GUC is safe as tenant context only when the path setting it is strictly controlled by trusted server/pooler code and callers cannot override it arbitrarily.

With connection pooling, reset context on every request/transaction to prevent tenant leakage across pooled connections.

### 11.3. RLS and WITH CHECK OPTION Are Not the Same Thing

`WITH CHECK OPTION` on a view checks whether a row inserted/updated through that view still satisfies the view's predicate. RLS `USING`/`WITH CHECK` enforces row access policies on the **table** per role.

A `SECURITY DEFINER` function can interact with views, tables, and RLS across multiple layers. Analyze **each layer** rather than lumping everything under “permission check”.

## 12. MySQL: SQL SECURITY DEFINER and INVOKER

MySQL supports stored routines with:

```sql
SQL SECURITY DEFINER
```

or:

```sql
SQL SECURITY INVOKER
```

**MySQL's default is `DEFINER`** if omitted—the opposite of PostgreSQL's `INVOKER` default.

### 12.1. DEFINER Accounts Are user@host

MySQL identifies accounts in the form:

```text
'api_owner'@'localhost'
'app_caller'@'%'
```

The host component is meaningful in MySQL's account model. Never assume `'api_owner'@'localhost'` and `'api_owner'@'%'` are the same account.

When creating a stored routine:

```sql
CREATE DEFINER = 'api_owner'@'localhost'
PROCEDURE demo_app.read_payment(IN p_payment_id BIGINT)
SQL SECURITY DEFINER
BEGIN
    SELECT amount
    FROM demo_app.payments
    WHERE payment_id = p_payment_id;
END;
```

This is a **logical MySQL SQL example**; in the `mysql` command-line client, routine bodies containing semicolons require temporarily changing the client delimiter:

```sql
-- Run in mysql CLI; DELIMITER is a client command, not server SQL.
DELIMITER //

CREATE DEFINER = 'api_owner'@'localhost'
PROCEDURE demo_app.read_payment(IN p_payment_id BIGINT)
SQL SECURITY DEFINER
BEGIN
    SELECT amount
    FROM demo_app.payments
    WHERE payment_id = p_payment_id;
END//

DELIMITER ;
```

Assumptions:

- Account `api_owner` exists and holds `SELECT` on `demo_app.payments`.
- The routine creator has privileges to create the routine and specify that DEFINER per MySQL version rules.
- Definer/caller privileges satisfy engine requirements; MySQL may auto-grant certain routine privileges upon creation depending on configuration.

### 12.2. GRANT EXECUTE to Callers

```sql
-- MySQL: administrator grants privilege on PROCEDURE.
GRANT EXECUTE
ON PROCEDURE demo_app.read_payment
TO 'app_caller'@'%';
```

Then the caller can run:

```sql
CALL demo_app.read_payment(1);
```

Because the procedure uses `SQL SECURITY DEFINER`, the internal SELECT is checked against the definer's privileges. The caller does not necessarily need direct `SELECT` on the source table.

**However**, this sample procedure shares the same flaw as the PostgreSQL example: the caller can supply any ID. Record/tenant authorization must still be enforced inside the routine.

### 12.3. SQL SECURITY INVOKER

```sql
-- MySQL structural illustration.
CREATE PROCEDURE demo_app.read_payment_as_caller(IN p_payment_id BIGINT)
SQL SECURITY INVOKER
BEGIN
    SELECT amount
    FROM demo_app.payments
    WHERE payment_id = p_payment_id;
END;
```

The caller needs:

- `EXECUTE` on the procedure.
- Appropriate privileges on the tables/objects accessed at runtime per MySQL rules.

Without table read access, `CALL` fails inside the routine body even though `EXECUTE` was granted.

### 12.4. When the DEFINER Account No Longer Exists

A `SQL SECURITY DEFINER` routine depends on its defined definer account. If that account is dropped or renamed during a migration or dump/restore to another environment, the routine becomes an **orphan stored object** and fails at runtime because the definer no longer exists or is invalid.

Therefore, schema backup/restore plans require explicit service-account and definer policies; never import routines carrying `DEFINER='root'@'old-host'` from old production expecting them to work safely in a new environment.

### 12.5. Specifying Another DEFINER Requires Privileges

Not every user is allowed to create routines with `DEFINER` set to another account or a privileged account. MySQL 8.x enforces privileges such as `SET_USER_ID` (and version-specific privileges) along with `SYSTEM_USER` checks.

For learners, the principle is clear: **specifying an execution principal is not a free privilege-escalation trick**; the DBMS verifies the creator is authorized to assign that definer.

### 12.6. Triggers and Events Differ from Routines

MySQL supports `SQL SECURITY DEFINER/INVOKER` for procedures, functions, and eligible views. Triggers and events **do not share the same `SQL SECURITY` clause**; they normally execute in a definer context per MySQL rules.

Do not extrapolate stored procedure syntax blindly to every other stored object type.

## 13. MariaDB: Also Has DEFINER/INVOKER, Do Not Assume Version Parity

MariaDB supports similar clauses:

```sql
SQL SECURITY DEFINER
SQL SECURITY INVOKER
```

and uses the definer account concept for routines. In many setups, definer context is the default when omitted.

Example:

```sql
-- MariaDB: illustrative structure; adapt schema and accounts.
CREATE PROCEDURE demo_app.read_payment(IN p_payment_id BIGINT)
SQL SECURITY INVOKER
BEGIN
    SELECT amount
    FROM demo_app.payments
    WHERE payment_id = p_payment_id;
END;
```

You can also use `GRANT EXECUTE ON PROCEDURE ...` / `ON FUNCTION ...` per MariaDB syntax.

When migrating from MySQL to MariaDB, verify:

- Privileges to set/change definer.
- Whether the definer account exists in the target environment.
- Behavior of **active roles** and object privileges.
- Version-specific stored routine syntax.
- Metadata privileges such as viewing routine definitions.
- Impact of restoring dumps carrying source-environment definers.

Even when both DBMSs accept identical `SQL SECURITY DEFINER` syntax, versions and account/role models differ. Check the exact documentation for the engine you run instead of treating MariaDB as a mere alias for MySQL.

## 14. SQL Server: GRANT EXECUTE, EXECUTE AS, and Ownership Chaining

The SQL Server Database Engine has an important interplay between **module permissions**, **execution context**, and **ownership chaining**.

### 14.1. Granting Stored Procedure Call Privileges

Suppose a procedure exists:

```sql
EXEC app.usp_GetPayment @payment_id = 1;
```

Grant permission:

```sql
GRANT EXECUTE ON OBJECT::app.usp_GetPayment
TO app_reader;
```

`OBJECT::app.usp_GetPayment` targets the specific routine in the schema. Broader schema-level grants are possible:

```sql
-- SQL Server: very broad permission; use only intentionally.
GRANT EXECUTE ON SCHEMA::app
TO app_reader;
```

A schema-level grant permits calling **all current and future procedures/functions** in that schema, so never use it as a shortcut for one sensitive routine.

### 14.2. Default EXECUTE AS CALLER

For regular procedures, SQL Server uses the caller context unless another execution context is specified.

Example:

```sql
-- SQL Server: assuming app and data schemas already exist.
CREATE OR ALTER PROCEDURE app.usp_GetPayment
    @payment_id BIGINT
WITH EXECUTE AS CALLER
AS
BEGIN
    SET NOCOUNT ON;

    SELECT p.amount
    FROM data.payments AS p
    WHERE p.payment_id = @payment_id;
END;
```

However, **do not conclude** that the caller always needs `SELECT` on `data.payments` for that static SQL to run: SQL Server uses **ownership chaining**.

### 14.3. Ownership Chaining: Why Can a Caller Succeed Without Table SELECT?

Suppose:

- Procedure `app.usp_GetPayment` has the same owner as table `data.payments` (even across different schemas).
- The caller has `EXECUTE` on the procedure.
- The procedure uses a valid static `SELECT` against the table.
- The ownership chain between module and table **is unbroken**.

In that case, SQL Server **skips separate permission checks on the underlying table** for that static DML statement. The caller can run the module's logic without direct `SELECT` on the table.

This mechanism is *ownership chaining*—**not** the same concept as PostgreSQL's `SECURITY DEFINER` or MySQL's `SQL SECURITY DEFINER`.

Key limitations:

- The ownership chain requires matching **object owners**.
- It primarily applies to static DML access through a module chain.
- **Dynamic SQL** inside a module **is not automatically covered by ownership chaining** in the same way.
- Operations or objects outside the chain require explicit permissions under the active execution context.

Changing the owner or schema of a table can **break the ownership chain**, causing previously working procedures to fail with permission errors.

### 14.4. EXECUTE AS OWNER

SQL Server allows declaring:

```sql
CREATE OR ALTER PROCEDURE app.usp_GetPaymentAsOwner
    @payment_id BIGINT
WITH EXECUTE AS OWNER
AS
BEGIN
    SET NOCOUNT ON;

    SELECT p.amount
    FROM data.payments AS p
    WHERE p.payment_id = @payment_id;
END;
```

The caller still needs `EXECUTE` on the procedure, while code inside executes under the **owner's** execution context.

SQL Server context options include `CALLER`, `SELF`, `OWNER`, or a specified database user depending on module type. Not every SQL Server object supports every option; inline table-valued functions notably restrict `EXECUTE AS`.

**Risk:** if the owner holds broad privileges and the procedure lets callers control arbitrary SQL, schemas, or table names, callers can escape business boundaries.

### 14.5. Dynamic SQL Changes Permission Checking

```sql
-- SQL Server: anti-pattern if used with untrusted input.
DECLARE @sql nvarchar(max) = N'SELECT * FROM ' + @table_name;
EXEC(@sql);
```

Dynamic SQL does not inherit the static `SELECT`'s ownership chain. At execution time, SQL Server checks permissions against the effective execution context (`EXECUTE AS` if specified) and other rules.

To stay safe:

- Never accept arbitrary SQL fragments from callers.
- Use `sp_executesql` with parameters for **values**.
- Use `QUOTENAME` plus an explicit allowlist for **table/column identifiers**, remembering quoting is not authorization.
- Grant minimal privileges to the owner/context.
- Consider **certificate-based module signing** when narrow extra privileges are needed without changing the entire module's execution context.

### 14.6. Cross-Database Access Is a Separate Layer

A procedure in database A reading a table in database B encounters execution-context boundaries, trust boundaries, and cross-database permissions. Never enable `TRUSTWORTHY ON` or broad cross-database ownership chaining just to silence permission errors.

Certificate-based module signing, tightly scoped grants, or API/staging designs are usually cleaner and should be evaluated by DBAs for your SQL Server topology.

### 14.7. Scalar Functions vs. Table-Valued Functions Differ in Call Privileges

In SQL Server:

| Object | Typical Privilege |
|---|---|
| Stored procedure | `EXECUTE` |
| Scalar user-defined function | `EXECUTE` |
| Table-valued function queried as a relation | `SELECT` on the object |
| Table / view | `SELECT`, `INSERT`, `UPDATE`, `DELETE` as needed |

Example:

```sql
-- Scalar function: EXECUTE privilege.
GRANT EXECUTE ON OBJECT::app.fn_CalculateTax
TO app_reader;

-- Table-valued function: SELECT privilege.
GRANT SELECT ON OBJECT::app.fn_VisibleOrders
TO app_reader;
```

Do not grant `EXECUTE` to every function just because other DBMSs use `EXECUTE` more broadly; check the **routine type** and how it is invoked in SQL Server.

## 15. Oracle Database: AUTHID DEFINER and AUTHID CURRENT_USER

Oracle PL/SQL uses:

```sql
AUTHID DEFINER
```

or:

```sql
AUTHID CURRENT_USER
```

- **`AUTHID DEFINER`:** definer's rights; common default for stored PL/SQL routines.
- **`AUTHID CURRENT_USER`:** invoker's rights; execution context follows the caller along with corresponding role and name-resolution rules.

### 15.1. A Definer's-Rights Function

Assuming table `API_OWNER.PAYMENTS` exists, logged in as schema owner or appropriately privileged user:

```sql
-- Oracle Database
CREATE OR REPLACE FUNCTION api_owner.payment_amount (
    p_payment_id IN NUMBER
)
RETURN NUMBER
AUTHID DEFINER
IS
    v_amount NUMBER;
BEGIN
    SELECT amount
      INTO v_amount
      FROM api_owner.payments
     WHERE payment_id = p_payment_id;

    RETURN v_amount;
END;
/
```

In SQL*Plus/SQLcl, the trailing `/` is a client command to submit the PL/SQL block, not routine syntax to embed inside arbitrary JDBC statements.

Grant call access:

```sql
GRANT EXECUTE ON api_owner.payment_amount
TO app_caller;
```

Caller can invoke:

```sql
SELECT api_owner.payment_amount(1) AS amount
FROM dual;
```

With appropriate privileges and validation, `app_caller` does not necessarily need direct `SELECT` on `api_owner.payments`.

### 15.2. Role-Granted Privileges Are Often Insufficient in Definer's-Rights PL/SQL

Oracle enforces an important security rule: inside a **named PL/SQL unit** running under **definer's rights**, regular roles are **disabled** within the unit body. Privileges needed to read tables in another schema must normally be **granted directly to the routine owner**, not solely via a role.

Example:

```sql
-- Oracle: executed by table owner data_owner.
GRANT SELECT ON data_owner.payments
TO api_owner;
```

If instead you only run:

```sql
GRANT SELECT ON data_owner.payments
TO reporting_role;

GRANT reporting_role TO api_owner;
```

then `api_owner` can `SELECT` interactively in a session where the role is enabled, yet `api_owner`'s definer-rights PL/SQL unit may **fail to compile or run** for static access due to the missing **direct object grant**.

This differs from systems with role inheritance or ownership chaining; never assume one permission rule applies universally across all stored-program engines.

### 15.3. AUTHID CURRENT_USER: Using Invoker's Rights

```sql
-- Oracle: invoker's-rights function example.
CREATE OR REPLACE FUNCTION api_owner.payment_amount_as_caller (
    p_payment_id IN NUMBER
)
RETURN NUMBER
AUTHID CURRENT_USER
IS
    v_amount NUMBER;
BEGIN
    SELECT amount
      INTO v_amount
      FROM api_owner.payments
     WHERE payment_id = p_payment_id;

    RETURN v_amount;
END;
/
```

When `app_caller` calls this, table access requires **privileges held by `app_caller`**, not privileges held only by `api_owner`.

Name resolution in Oracle also depends on `CURRENT_SCHEMA` and programming context. Here `api_owner.payments` is qualified explicitly to avoid confusion between caller-schema and definer-schema tables.

**Note:** `AUTHID` governs privileges and name resolution **at runtime**; PL/SQL **compilation** still enforces template/metadata object resolution and direct grants for the routine owner.

### 15.4. INHERIT PRIVILEGES in Oracle 12c+

Oracle 12c and later provide **`INHERIT PRIVILEGES`** and `INHERIT ANY PRIVILEGES` to guard against an invoker-rights unit abusing the privileges of a higher-privileged caller.

Example granting inheritance from one user to the routine owner:

```sql
-- Oracle: conceptual syntax, run by a suitably privileged user.
GRANT INHERIT PRIVILEGES ON USER app_caller
TO api_owner;
```

If an invoker-rights unit's owner is not permitted to inherit the caller's privileges under active rules, the call fails with errors such as `ORA-06598`. This prevents code written by a lower-privileged owner from **silently running under non-inheritable caller privileges**.

Never grant `INHERIT ANY PRIVILEGES` broadly just to make one function work; grant narrowly per user/requirement.

### 15.5. Packages: Grants Typically Apply at Package Level

Oracle **packages** group multiple public procedures and functions:

```text
api_owner.billing_api
    .get_summary(...)
    .refund_payment(...)
    .export_history(...)
```

`GRANT EXECUTE ON api_owner.billing_api TO app_caller` grants execution on all public members of the package—**there is no built-in per-procedure GRANT EXECUTE inside a package like standalone objects**.

If reporting users should call `get_summary` without being able to call `refund_payment`, split responsibilities across **separate packages/APIs** or place thin wrappers with separate roles/privileges. Never bundle sensitive actions with read-only reporting in one package and grant EXECUTE broadly.

### 15.6. Oracle: Definer Definitions Are an Operational Contract

If a schema owner changes, direct grants are revoked, or dependent objects are altered, routines can become invalid or fail at runtime. Keeping `GRANT EXECUTE` on the function name alone does not prevent that.

Verify dependencies, object invalidation/recompilation, compile-time privileges, and runtime privileges during deployments.

## 16. SQLite: No Server-Style GRANT EXECUTE for SQL Stored Procedures

SQLite is an embedded database library; it **has no SQL-server account/role system or server-managed stored procedures like PostgreSQL, MySQL, Oracle, or SQL Server**.

SQLite supports:

- Standard SQL queries, views, and triggers.
- **Application-defined SQL functions** registered on a connection via its API, such as `sqlite3_create_function()`.
- Hooks/authorizers such as `sqlite3_set_authorizer()` allowing the application to restrict behaviors per connection.
- File/database access permissions managed by the OS, sandbox, and application.

Therefore, never write:

```sql
-- Not valid SQLite SQL syntax:
GRANT EXECUTE ON FUNCTION calculate_fee TO app_reader;
```

An application opening an SQLite file generally accesses data according to filesystem permissions and application-enforced rules, rather than engine-enforced per-user SQL roles.

### 16.1. Application-Defined Functions Lack SQL ACLs

Suppose a C/Python/Java application registers `calculate_fee(amount)` with SQLite. When the connection runs:

```sql
SELECT calculate_fee(100);
```

the function executes inside the **process and environment of the host application** that registered it, using the OS permissions and resources available to that process. There is no direct equivalent to `AUTHID CURRENT_USER` or `SQL SECURITY DEFINER`.

### 16.2. Evaluating Risks of Side-Effecting Functions

If an app-defined function can read files, make network requests, or mutate external state, users permitted to run arbitrary SQL might invoke it via expressions, views, or triggers in unexpected ways.

SQLite offers flags/settings such as `SQLITE_DIRECTONLY`, `SQLITE_INNOCUOUS`, and `trusted_schema` in supported versions to restrict where functions may run. Those controls do not substitute for **never letting untrusted users submit arbitrary SQL**, nor do they create per-user engine ACLs.

### 16.3. Enforce Authorization in the Application Layer for SQLite

A standard architecture:

```text
User -> Auth API -> role/tenant check
     -> Business service -> parameterized SQL
     -> App-managed SQLite file
```

Never let end users directly open an SQLite file containing other users' data if tenant isolation is required. Views and triggers alone cannot enforce per-user access control when users can open the file and run arbitrary SQL directly.

## 17. Comparison Table of Defaults by DBMS

| DBMS | Typical Call Privilege | Default Stored Routine Execution Context | Special Mechanisms |
|---|---|---|---|
| **PostgreSQL** | `EXECUTE` on function/procedure, plus schema `USAGE` | **`SECURITY INVOKER`** | `SECURITY DEFINER`, `PUBLIC` ACL, `search_path`, RLS |
| **MySQL** | `EXECUTE` on procedure/function | **`SQL SECURITY DEFINER`** | `user@host` accounts, runtime definer existence, roles |
| **MariaDB** | `EXECUTE` | Typically **`SQL SECURITY DEFINER`** | Version-specific privileges/definers |
| **SQL Server** | `EXECUTE` on procedure/scalar function; `SELECT` on TVF | Typically **`EXECUTE AS CALLER`** | **Ownership chaining**, `EXECUTE AS OWNER/SELF/user`, module signing |
| **Oracle** | `EXECUTE` on function/procedure/package | **`AUTHID DEFINER`** | Direct grants (roles disabled in definer PL/SQL), `INHERIT PRIVILEGES` |
| **SQLite** | No equivalent server-side GRANT EXECUTE | N/A | Application-registered functions, OS/app controls |

This table covers **stored routines within each engine's scope**. Views, triggers, events, DDL, linked servers, external functions, and extension languages may use different mechanisms.

## 18. Call Privilege Is Not Permission to Edit the Routine Definition

A role holding `EXECUTE` can **call** the routine per its contract, which does not imply permission to:

- `CREATE OR REPLACE FUNCTION/PROCEDURE`.
- `ALTER` the owner, security context, or settings.
- `DROP` the routine.
- `GRANT EXECUTE` to others.
- `CREATE` a new routine in a trusted schema.
- Read raw underlying tables or inspect full source code where metadata privileges are restricted.

Depending on the DBMS, object owners or higher-privileged roles can alter definitions and grants. Protecting **ALTER/DROP/CREATE privileges on API schemas** is just as vital as protecting the EXECUTE gate.

### 18.1. Risk of Allowing CREATE in a Trusted Schema

In PostgreSQL, if callers can create objects in a schema listed in a definer function's `search_path`, they can create colliding objects to hijack name resolution. If they can create/replace API routines with the same name, that becomes an integrity and deployment risk as well.

Restrict `CREATE` on schemas containing privileged objects; run DDL migrations with a dedicated deployment account rather than the application's runtime request account.

## 19. Nested Routines: When One Routine Calls Another

An application can have a call chain:

```text
app_user
   |
   +--> api.get_summary()      -- called by user
              |
              +--> private.calc_balance()
                         |
                         +--> private.payments table
```

Never assume the **original login's privileges** apply uniformly at every layer.

### 19.1. PostgreSQL: Context Can Shift Across the Stack

When `api.get_summary()` is `SECURITY DEFINER`, `current_user` inside it reflects the routine owner. If it then calls a `SECURITY INVOKER` function, that invoker context is the **current effective user**—namely the outer definer function's owner—not necessarily the original session login.

Thus, an invoker function deep in a call stack does not automatically enforce the original API caller's privileges. Inspect the **entire call chain**, not just the final routine's attributes.

### 19.2. SQL Server: Ownership Chains Can Break

When procedure A calls procedure B and B queries a table, SQL Server evaluates permissions and ownership chains across the participating objects. A differing owner or dynamic SQL step alters how permissions are checked.

Never “fix” broken chains by granting `db_owner` or `sysadmin` to application accounts; find the exact missing link or privilege.

### 19.3. Oracle: AUTHID and Nested Calls

In Oracle, `AUTHID DEFINER`/`CURRENT_USER` affects `CURRENT_USER`, `CURRENT_SCHEMA`, and privileges across nested unit calls. When refactoring packages or procedures, verify each layer's contract and role behavior carefully.

## 20. Dynamic SQL: Three Distinct Risks

High-privilege routines sometimes build dynamic SQL. Three independent hazards arise:

1. **SQL injection:** user data turns into SQL syntax.
2. **Object selection abuse:** even with properly quoted table names, callers request unauthorized objects.
3. **Privilege context abuse:** SQL executes under a higher-privileged principal than the caller.

Unsafe pseudocode example:

```text
function export_table(table_name):
    sql = "SELECT * FROM " + table_name
    execute(sql)  -- inside a definer routine
```

A caller could pass `private.salary` if the routine owner can read it. That remains an **object authorization bug** even if quoting blocks SQL injection.

### 20.1. Handling Principles

- **Never accept arbitrary SQL** from callers inside a definer routine.
- **Restrict allowed objects** via an explicit allowlist and controlled mapping from business names to `schema.table`.
- Bind **values** via parameters rather than string interpolation.
- Use DBMS identifier-quoting helpers for **object names** when dynamic identifiers are truly necessary.
- Verify tenant/record authorization using authenticated identity.
- Grant the owner **least privilege**, avoiding superuser unless truly required.
- Avoid dynamic SQL altogether whenever static SQL solves the task.

### 20.2. PostgreSQL: format and USING Do Not Enforce Authorization

Safer PL/pgSQL syntax pattern:

```sql
-- Technical illustration, not a function allowing arbitrary table selection.
EXECUTE format(
    'SELECT count(*) FROM %I.%I WHERE tenant_id = $1',
    trusted_schema_name, allowlisted_table_name
)
INTO row_count
USING authorized_tenant_id;
```

`%I` quotes identifiers and `USING` binds **values**. Even so, `trusted_schema_name` and `allowlisted_table_name` **must still pass allowlist authorization**, and `authorized_tenant_id` must come from a trusted source. Safe quoting does not make querying a forbidden table legitimate.

## 21. Principle of Least Privilege in Routine Design

**Least privilege**: grant only the minimum permissions needed for a routine to fulfill its task.

A sound layout for a multi-service system:

```text
role app_login
  |
  +-- USAGE on api schema
  +-- EXECUTE on api.get_my_balance()
  +-- EXECUTE on api.submit_order()
  |
  x-- no direct SELECT on private.accounts
  x-- no direct UPDATE on private.payments
  x-- no CREATE in api/private schemas

role api_owner (NOLOGIN / routine owner)
  |
  +-- SELECT required columns from private.accounts
  +-- UPDATE specific columns in private.orders
  |
  x-- no SUPERUSER/sysadmin
  x-- no CREATE ROLE
  x-- no access outside its scoped duties
```

### 21.1. Separate Read and Write Roles

A read-only balance role must never have permission to invoke refund or account-update routines:

| Role | Callable Routine | Direct Table Privileges |
|---|---|---|
| `report_reader` | `api.get_summary` | Not needed if definer wrapper is sound |
| `order_operator` | `api.submit_order` | Not needed broadly |
| `payment_operator` | `api.refund_payment` within limits | Not granted to every role |
| `migration_owner` | Unused during normal requests | DDL privileges during deployment |

Granting `EXECUTE ON ALL ROUTINES IN SCHEMA api` to everyone undermines API-level role separation.

### 21.2. Routine Inputs Require Object-Level Authorization

A crucial lesson: **being allowed to call a function does not mean being allowed to act on any object ID passed as an argument**.

Example:

```sql
-- Logically dangerous if scope is unvalidated:
SELECT api.refund_payment(999999, 1000000);
```

Having EXECUTE on `refund_payment` must not let a caller refund arbitrary transactions or amounts.

The routine must:

- Verify authenticated identity and tenant scope.
- Confirm the target record belongs to the caller's authorized scope.
- Validate business state, limits, and replay/idempotency protection.
- Bound affected rows and check row counts.
- Audit the actor, request ID, and outcome.
- Enforce transactions/locks under concurrent writes.

Never treat a client-supplied `user_id` as proof that “the caller is that user”.

## 22. Checking Privileges and Auditing by DBMS

### 22.1. PostgreSQL: Checking Specific Privileges

```sql
-- PostgreSQL: after creating the lab roles and schemas.
SELECT has_schema_privilege(
    'lab_routine_caller',
    'lab_api',
    'USAGE'
) AS can_use_api_schema;

SELECT has_function_privilege(
    'lab_routine_caller',
    'lab_api.payment_amount(bigint)',
    'EXECUTE'
) AS can_call_function;

SELECT has_table_privilege(
    'lab_routine_caller',
    'lab_data.payments',
    'SELECT'
) AS can_read_table;
```

In the lab setup, expect **TRUE**, **TRUE**, **FALSE** (assuming no external grants or inherited roles).

Inspect owners and definer flags:

```sql
SELECT
    n.nspname AS schema_name,
    p.proname AS routine_name,
    pg_get_userbyid(p.proowner) AS routine_owner,
    p.prosecdef AS is_security_definer
FROM pg_proc AS p
JOIN pg_namespace AS n
  ON n.oid = p.pronamespace
WHERE n.nspname = 'lab_api'
ORDER BY p.proname;
```

`prosecdef = TRUE` indicates the function/procedure runs in definer security context per PostgreSQL metadata.

### 22.2. MySQL/MariaDB: Viewing Definitions and Grants

```sql
-- MySQL/MariaDB: subject to metadata privileges.
SHOW CREATE PROCEDURE demo_app.read_payment;

SHOW GRANTS FOR 'app_caller'@'%';
```

You can query fields like `DEFINER` and `SECURITY_TYPE` in `information_schema.ROUTINES` with sufficient privileges. Do not expose definer lists or sensitive privilege metadata to end users unnecessarily.

### 22.3. SQL Server: Permissions and Execution Context

```sql
-- SQL Server: inspect which EXECUTE AS principal a module specifies.
SELECT
    s.name AS schema_name,
    o.name AS object_name,
    m.execute_as_principal_id
FROM sys.sql_modules AS m
JOIN sys.objects AS o ON o.object_id = m.object_id
JOIN sys.schemas AS s ON s.schema_id = o.schema_id
WHERE s.name = 'app'
  AND o.name = 'usp_GetPayment';
```

`execute_as_principal_id` has specific metadata values (`NULL` normally indicates CALLER, specific IDs indicate designated principals, and `-2` indicates OWNER in SQL Server docs). Evaluate it together with ownership chains and actual grants rather than in isolation.

SQL Server also provides catalog views such as `sys.database_permissions`, `sys.database_principals`, and `fn_my_permissions` for per-role inspection.

### 22.4. Oracle: AUTHID and Object Privileges

In Oracle, dictionary views such as `USER_PROCEDURES`, `ALL_PROCEDURES`, and `DBA_PROCEDURES`, alongside `ALL_TAB_PRIVS`/`DBA_TAB_PRIVS`, let authorized roles inspect `AUTHID`, owners, and `EXECUTE` grants.

When a routine fails to compile, check **direct grants** to the owner and object dependencies rather than looking only at the caller's `EXECUTE` privilege.

## 23. Common Error Symptoms and Diagnostic Steps

| Symptom | Possible Cause | Next Step to Check |
|---|---|---|
| Function/procedure not found | Wrong schema, signature, search path, or not created | Verify object and qualified name |
| PostgreSQL `permission denied for schema` | Missing `USAGE` on relevant schema | Check `has_schema_privilege` |
| PostgreSQL `permission denied for function` | Missing `EXECUTE` on routine signature | Check ACL and `PUBLIC` |
| PostgreSQL `permission denied for relation` | Invoker or owner lacks table privileges | Check security context and table grants |
| Definer function returns another tenant's rows | Authorization logic failed to filter tenant | Check claims/roles/row ownership and RLS |
| MySQL routine references nonexistent definer | Target environment lacks definer account | Check `SHOW CREATE` and account provisioning |
| SQL Server EXECUTE succeeds yet dynamic SQL fails | Ownership chaining does not cover dynamic SQL | Check execution context and object permissions |
| SQL Server procedure works without caller SELECT | Valid ownership chain or `EXECUTE AS` | Check module and table owners |
| Oracle ORA-01031 | Missing direct/effective or compile-time privilege | Check AUTHID, direct grants, roles |
| Oracle ORA-06598 | Owner lacks privilege to inherit invoker rights | Check `INHERIT PRIVILEGES` |
| Oracle package exposes extra sensitive actions | Package-wide `GRANT EXECUTE` too broad | Split packages/APIs and grants |
| SQLite syntax error on GRANT EXECUTE | SQLite lacks PG-style server role/routine ACLs | Enforce authorization in the app |

Never “fix permission errors” by immediately granting `ALL PRIVILEGES` or admin roles. Permission errors signal **which gate is closed and whether opening it is actually safe**.

## 24. Common Mistakes

### 24.1. Equating Caller with Owner

Granting `EXECUTE` to role A does not make A the routine owner. In definer mode, the routine runs with the owner/definer's privileges, not A's.

### 24.2. Equating EXECUTE with Table SELECT

A role can call a definer wrapper without being able to read tables directly. Conversely, an invoker routine fails on internal SELECTs even when the role holds EXECUTE.

### 24.3. Assuming PostgreSQL Defaults Match MySQL/Oracle

False: PostgreSQL defaults to `SECURITY INVOKER`; MySQL and Oracle default to definer context for their stored routines.

### 24.4. Checking PUBLIC Grants Only on Tables

Newly created PostgreSQL functions grant `EXECUTE` to `PUBLIC` by default. For sensitive definer functions, revoke from `PUBLIC` and grant only to intended roles.

### 24.5. Letting Superusers Own Every Definer Routine

An SQL injection or authorization flaw inside the routine can leverage full superuser power. Use dedicated, non-login least-privilege owner roles where appropriate.

### 24.6. Relying on Caller-Controlled search_path in Definer Routines

Untrusted or temporary schemas can shadow object names. Pin a safe `SET search_path` and schema-qualify sensitive references.

### 24.7. Treating a tenant_id Parameter as Authentication

Clients can pass a different tenant ID. Derive tenant identity from authenticated server/DB context rather than trusting raw parameters.

### 24.8. Granting Schema-Wide or Package-Wide EXECUTE Indiscriminately

A role needing `get_balance` should not gain `refund_payment`. Split APIs and grant per routine or narrowly scoped package.

### 24.9. Overlooking SQL Server Ownership Chaining

Assuming “CALLER always needs table SELECT” fails when a valid same-owner ownership chain covers static DML.

### 24.10. Overlooking Direct Grants in Oracle PL/SQL

Table `SELECT` granted only via a role does not apply inside definer-rights named PL/SQL units; the owner needs direct object grants.

### 24.11. Using Oracle Invoker Rights Without Checking INHERIT PRIVILEGES

Calls may hit `ORA-06598`. Never blindly grant global `INHERIT ANY PRIVILEGES` to suppress it.

### 24.12. Believing SQLite Has Server-DBMS SQL Roles

SQLite does not support `GRANT EXECUTE` per stored procedure. Access control must live at the application, OS, and connection layers.

## 25. Architecture Scenario: Letting Users View Only Their Own Total Spend

Suppose the schema stores:

```text
accounts(account_id, tenant_id, user_id, ...)
payments(payment_id, account_id, amount, ...)
```

Requirement: users may view total spend **only for accounts they own**.

A safer API signature looks like:

```sql
-- Function name illustration, not complete code:
SELECT api.my_total_spend();
```

Instead of:

```sql
SELECT api.total_spend_for_user(p_any_user_id);
```

Why?

- The second form lets callers pass arbitrary IDs if internal logic omits checks.
- The first form encourages resolving identity from authenticated context and querying tables with explicit authorization predicates.
- Note that if multiple app users share a single pooled DB connection, the routine **cannot rely solely on `SESSION_USER`** to tell them apart; it needs authenticated context passed/configured safely by the service or dedicated RLS setup.
- In a definer routine, check the owner's row-access behavior and any dynamic SQL paths.

Security rules should be backed by verifiable relational tables—such as a service-managed `user_account_access` mapping—never a client-supplied “I am allowed” flag.

### 25.1. Minimize Attack Surface

Every elevated-privilege routine is an entry point that can be abused. Ensure:

1. Parameters have strict, well-defined types.
2. Arbitrary SQL execution is disallowed.
3. Target tables and columns are fixed.
4. Row counts and result payloads are bounded.
5. Business state and tenant scope are verified.
6. Transactions and auditing run in the right places.
7. Owners hold least privilege.
8. Permissions are tested with real low-privilege roles, not just superuser.

## 26. Deployment Checklist by Phase

### 26.1. Before Creating the Routine

- Identify **who can call it**, and on which tenants/records.
- Choose the right **execution principal**: invoker or definer.
- List all **object dependencies**: schemas, tables, columns, views, child routines, dynamic SQL.
- Define **minimal privileges** for the execution principal.
- Check RLS policies, views, triggers, and FKs.
- Design error messages that do not leak sensitive data.

### 26.2. During CREATE/GRANT

- Use explicit schema names to avoid accidental name collisions.
- Explicitly specify `SECURITY DEFINER`/`INVOKER`, `EXECUTE AS`, or `AUTHID` where significant.
- Revoke default `PUBLIC` grants when the DBMS grants broadly by default.
- Grant `EXECUTE`/`SELECT` for the **exact routine kind and signature**.
- Lock down `CREATE`/`ALTER`/`DROP` on API schemas.
- Assign an owner with no more privileges than required.
- Ensure definer accounts exist and survive backup/restore cleanly.

### 26.3. When Testing Privileges

- Test with a **non-admin** role.
- Test both an authorized call and a denied call.
- Verify no direct `SELECT` exists on source tables.
- Test IDs belonging to another tenant.
- Test NULL arguments, nonexistent IDs, negative/huge amounts, and malformed strings.
- Test nested routines, dynamic SQL, `search_path`, and metadata privileges.
- Test concurrent calls, transaction rollbacks, and audit logging on writes.

### 26.4. In Operations

- Monitor who invokes routines, frequency, and affected rows.
- Rotate permissions/definer accounts when personnel or infrastructure change.
- Audit default grants whenever adding overloads or new routines.
- Check dependencies before `ALTER`/`DROP` on tables, schemas, or roles.
- Periodically review `GRANT EXECUTE` assignments per role.
- Never expose elevated-privilege helper functions as public APIs merely because SQL lets them run.

## 27. Practice Exercises with Solutions

### Exercise 1. Distinguishing Call Privilege and Table Privilege

**Scenario:** PostgreSQL role `reporter` holds `EXECUTE` on `api.get_total()`, yet lacks `SELECT` on `private.sales`. The routine is `SECURITY INVOKER` and selects from that table.

**Answer:** `EXECUTE` allows entering the function, but the internal `SELECT` fails because `reporter` lacks table/schema privileges. To hide the underlying table and expose only the API, use a least-privileged definer solution with proper validation rather than merely granting `EXECUTE`.

### Exercise 2. Switching PostgreSQL to SECURITY DEFINER

**Task:** add the attribute so the function runs with the owner's privileges.

**Answer:**

```sql
CREATE FUNCTION api.get_total()
RETURNS numeric
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
    SELECT SUM(amount) FROM private.sales;
$$;
```

The table is schema-qualified; the owner must hold necessary privileges, and `EXECUTE` must be restricted to authorized roles. Note this sample has no tenant filter, so use it only if the business truly allows a global total.

### Exercise 3. PostgreSQL EXECUTE on a Specific Signature

**Task:** grant call permission on `api.get_balance(bigint)` to `report_reader`.

**Answer:**

```sql
GRANT USAGE ON SCHEMA api TO report_reader;

GRANT EXECUTE ON FUNCTION api.get_balance(bigint)
TO report_reader;
```

`USAGE` on the schema and `EXECUTE` on the function are two distinct privileges.

### Exercise 4. PostgreSQL PUBLIC Default

**Question:** you create a sensitive `SECURITY DEFINER` function; why must you inspect `PUBLIC`?

**Answer:** PostgreSQL grants `EXECUTE` on newly created functions to `PUBLIC` by default. Run `REVOKE ALL ON FUNCTION ... FROM PUBLIC` and `GRANT EXECUTE` to trusted roles **within the same transaction that creates the routine** to eliminate any public exposure window.

### Exercise 5. PostgreSQL search_path

**Scenario:** a `SECURITY DEFINER` function runs `SELECT * FROM balances` unqualified; the caller can `CREATE` a table with the same name in a schema appearing ahead of the real table.

**Answer:** this risks **object shadowing**. Fix it by schema-qualifying `private.balances`, pinning `search_path` to trusted schemas with `pg_temp` last, and revoking `CREATE` on trusted schemas from callers.

### Exercise 6. PostgreSQL current_user and session_user

**Scenario:** the login is `service_login`, and a `SECURITY DEFINER` function is owned by `api_owner`.

**Answer:** inside the function, `current_user` is `api_owner`, while `session_user` remains the initial login. Neither value identifies the end web user.

### Exercise 7. PostgreSQL RLS

**Scenario:** a table enables RLS per tenant; a `SECURITY DEFINER` function is owned by the table owner.

**Answer:** PostgreSQL table owners bypass RLS by default unless `FORCE ROW LEVEL SECURITY` is enabled; roles with `BYPASSRLS` or superusers also bypass RLS. Thus the definer function may see more rows than the caller. Inspect ownership, policies, and tenant validation.

### Exercise 8. PostgreSQL Procedure Self-COMMIT

**Scenario:** a `SECURITY DEFINER` procedure tries to run `COMMIT` inside its body.

**Answer:** PostgreSQL forbids `SECURITY DEFINER` procedures from executing transaction-control statements. Let the caller or outer orchestrator manage transactions per PostgreSQL rules.

### Exercise 9. MySQL Default

**Question:** if a MySQL stored procedure omits `SQL SECURITY`, does it default to DEFINER or INVOKER?

**Answer:** it defaults to **`SQL SECURITY DEFINER`**, unlike PostgreSQL.

### Exercise 10. MySQL Call Grant

**Task:** grant call permission on `demo_app.recalculate` to `'app'@'%'`.

**Answer:**

```sql
GRANT EXECUTE
ON PROCEDURE demo_app.recalculate
TO 'app'@'%';
```

The account and routine must exist, the grantor must hold sufficient privileges, and internal SQL execution still depends on `SQL SECURITY` and the effective context's privileges.

### Exercise 11. MySQL Deleted Definer

**Scenario:** importing a dump containing a routine with `DEFINER='old_admin'@'localhost'`, yet that account no longer exists in the new DB.

**Answer:** the routine risks failing at runtime or becoming an orphan object. Manage definer accounts properly in migrations rather than switching definers carelessly to `root`.

### Exercise 12. SQL Server CALLER and Ownership Chaining

**Scenario:** caller has `EXECUTE` on a procedure but no `SELECT` on the table; the procedure and table share the same owner, and the query inside is a static `SELECT`.

**Answer:** SQL Server allows access via **ownership chaining** despite the default `CALLER` context. Verify object owners and ensure the chain stays unbroken.

### Exercise 13. SQL Server Dynamic SQL

**Scenario:** a procedure switches a static `SELECT` to `EXEC(@sql)` and begins failing with permission errors.

**Answer:** dynamic SQL does not automatically inherit ownership chaining like static queries. Inspect the effective execution context and permissions—never fix it by granting `sysadmin` or enabling `TRUSTWORTHY` recklessly.

### Exercise 14. SQL Server Table-Valued Function

**Question:** a caller runs `SELECT * FROM app.fn_orders(10)`; which object privilege is typically required?

**Answer:** SQL Server uses **`SELECT`** privilege for table-valued functions, whereas stored procedures and scalar functions typically use `EXECUTE`. Do not treat all function types identically.

### Exercise 15. Oracle Role-Granted Privileges

**Scenario:** `api_owner` holds `SELECT` on `data_owner.payments` only via a role; an `AUTHID DEFINER` function runs a static `SELECT` on that table.

**Answer:** named PL/SQL definer-rights units disable roles by default; **grant `SELECT` directly to `api_owner`** so it compiles and executes properly.

### Exercise 16. Oracle Invoker Rights

**Task:** declare a stored function running under the caller's privileges.

**Answer:**

```sql
CREATE OR REPLACE FUNCTION api_owner.example_func(
    p_id IN NUMBER
)
RETURN NUMBER
AUTHID CURRENT_USER
IS
BEGIN
    RETURN p_id;
END;
/
```

Since this example only returns its parameter, no table privileges are tested yet. Once table SQL is added, check runtime privileges and `INHERIT PRIVILEGES`.

### Exercise 17. Oracle INHERIT PRIVILEGES

**Scenario:** calling an `AUTHID CURRENT_USER` unit raises `ORA-06598`.

**Answer:** verify whether the routine owner is allowed to **inherit the invoker's privileges** per Oracle 12c+ rules. Grant `GRANT INHERIT PRIVILEGES ON USER caller TO routine_owner` narrowly if appropriate, rather than granting `INHERIT ANY PRIVILEGES`.

### Exercise 18. Oracle Packages

**Scenario:** a package contains `get_summary` and `refund_payment`; you want a reporting role to call only `get_summary`.

**Answer:** `GRANT EXECUTE` on a package grants access to all **public** package members; split APIs/packages by privilege level or add thin wrappers/authorization checks rather than granting a privileged package to reporting roles.

### Exercise 19. SQLite

**Question:** can SQLite run `GRANT EXECUTE ON PROCEDURE p TO u`?

**Answer:** no. SQLite has no server-side stored procedure ACLs. Enforce authorization in the application, OS, and connection layers; app-registered functions run in the host application's context.

### Exercise 20. Tenant Bug in a Definer Routine

**Scenario:** role A can call `api.get_balance(account_id)`, yet ownership of `account_id` is never checked.

**Answer:** even without direct table `SELECT`, role A can probe arbitrary `account_id`s to read out-of-scope data. Enforce **per-object/per-row authorization**, not just `GRANT EXECUTE`.

### Exercise 21. Access Path Across Nested Routines

**Scenario:** caller calls `SECURITY DEFINER` routine A; A calls `SECURITY INVOKER` routine B; B reads a table.

**Answer:** in PostgreSQL, B's invoker context is **A's current effective role** (A's owner), not necessarily the initial session login. Trace the entire call stack and privileges across every routine and table.

### Exercise 22. Least Privilege

**Task:** propose privileges for an API that only returns shipping fees from `private.shipping_rules`.

**Suggested Answer:**

1. Caller role gets `USAGE` on the API schema and `EXECUTE` on that exact function.
2. Definer routine owner uses a dedicated role with `SELECT` on only the required tables/columns.
3. Caller has no `SELECT` on private tables and no `CREATE` on trusted schemas.
4. The function hard-codes target tables, validates inputs, and executes no arbitrary SQL.
5. Input/tenant edge cases and access logs are tested and maintained per policy.

## 28. Official References

Permission rules and execution contexts vary by product, version, and configuration. Consult official docs when deploying:

- **PostgreSQL — CREATE FUNCTION / SECURITY DEFINER:** https://www.postgresql.org/docs/current/sql-createfunction.html
- **PostgreSQL — CREATE PROCEDURE / transaction control:** https://www.postgresql.org/docs/current/sql-createprocedure.html
- **PostgreSQL — GRANT / object privileges:** https://www.postgresql.org/docs/current/sql-grant.html
- **PostgreSQL — Row Security Policies:** https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- **MySQL — Stored Object Access Control:** https://dev.mysql.com/doc/refman/8.4/en/stored-objects-security.html
- **MySQL — CREATE PROCEDURE and CREATE FUNCTION:** https://dev.mysql.com/doc/refman/8.4/en/create-procedure.html
- **MariaDB — CREATE PROCEDURE:** https://mariadb.com/docs/server/reference/sql-statements/stored-routine-statements/create-procedure
- **SQL Server — EXECUTE AS Clause:** https://learn.microsoft.com/en-us/sql/t-sql/statements/execute-as-clause-transact-sql
- **SQL Server — GRANT Object Permissions:** https://learn.microsoft.com/en-us/sql/t-sql/statements/grant-object-permissions-transact-sql
- **Oracle — Invoker's Rights and Definer's Rights (AUTHID):** https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/invokers-rights-and-definers-rights-authid-property.html
- **Oracle — Managing Security for Definer's/Invoker's Rights:** https://docs.oracle.com/en/database/oracle/oracle-database/19/dbseg/managing-security-for-definers-rights-and-invokers-rights.html
- **SQLite — Application-Defined SQL Functions:** https://www.sqlite.org/appfunc.html
- **SQLite — Authorizer API:** https://www.sqlite.org/c3ref/set_authorizer.html

When finalizing production policies, verify your exact DBMS version and **test empirically with low-privilege roles** rather than relying solely on admin-run demos.

## Conclusion

In stored procedures and stored functions, **call privileges**, **execution principal**, and **object access scope** are three distinct dimensions:

- `GRANT EXECUTE` (or `SELECT` for SQL Server TVFs) governs who can **enter the routine**.
- `SECURITY INVOKER/DEFINER`, `SQL SECURITY`, `EXECUTE AS`, `AUTHID`, and ownership chaining govern **whose privileges apply when internal SQL runs**.
- Schema/table/column privileges, name resolution, RLS, tenant authorization, triggers, nested routines, and dynamic SQL govern **which data and objects can actually be reached**.

**Key defaults to remember:** PostgreSQL defaults to **invoker**, MySQL/MariaDB and Oracle default to **definer** for stored routines, SQL Server defaults to **caller** with **ownership chaining**, and SQLite has no server-DBMS stored-procedure ACLs.

A secure design goes far beyond getting `EXECUTE` to succeed. It requires **least-privileged owners, protected schemas, explicit object qualification, validated inputs, tenant-scoped row limits, and testing with callers lacking direct privileges on sensitive tables**. A routine can serve as a **secure gateway**, yet when elevated and left unguarded, that very gateway becomes a bypass around every data boundary the system aimed to protect.
