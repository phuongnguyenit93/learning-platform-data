# Separating Read, Write, DDL, and Routine Execution Privileges

In a SQL system, report viewers need to **read data**, an order-processing service needs to **write data**, a deployment tool needs to **alter structure**, and a specialized application may only need to **invoke a controlled function or procedure**. If all of them log in with one all-powerful account, a software bug, a mistaken SQL statement, or a leaked credential can affect the entire database.

The topic **"Separating Read, Write, DDL, and Routine Execution Privileges"** belongs to the **Permissions and Secure SQL** chapter of the Database SQL module. The goal is not merely knowing `GRANT` and `REVOKE` syntax, but designing a practical permission model:

- Readers cannot modify data.
- Writers can only change the required tables and operation types.
- Structural-change (DDL) privileges are reserved for owners/migrations, never granted to the day-to-day running application.
- Routine callers can execute **a defined business operation** without receiving full privileges on the underlying tables.
- Privileges are verified against **actual execution roles**, including default privileges, group privileges, and indirect access paths.

Primary examples use **PostgreSQL**. Role, schema, and table names are isolated for this lesson so you can practice safely on a test database. The end of the lesson compares MySQL, SQL Server, Oracle, and SQLite because **privilege names and routine execution mechanics differ across DBMSs**.

## 1. Four Privilege Categories to Distinguish

These are four categories by **business purpose**, not four literal SQL GRANT keywords.

| Privilege category | Typical task | Common PostgreSQL mechanism | Should not automatically include |
| --- | --- | --- | --- |
| **Read** | Reporting `SELECT`, status checks | `GRANT SELECT ON TABLE ...` | `INSERT`, `UPDATE`, `DELETE`, DDL |
| **Write** | Insert/update/delete business rows | `INSERT`, `UPDATE`, `DELETE` with proper scope | `DROP TABLE`, `ALTER TABLE`, `CREATE FUNCTION` |
| **Structural change (DDL)** | Create/alter/drop tables, indexes, views, routines | Object ownership, schema `CREATE`, deployment role | Regular application runtime privileges |
| **Routine execution** | Invoke a function or procedure with fixed logic | `GRANT EXECUTE ON FUNCTION/PROCEDURE ...` | Direct access to every table the routine touches |

Two key distinctions:

1. **Write privilege does not imply structural-change privilege.** In PostgreSQL, `GRANT ALL PRIVILEGES ON TABLE` does not make the grantee the table **owner** free to run `ALTER`/`DROP`.
2. **EXECUTE privilege is not SELECT/UPDATE on source tables.** With a routine running under the **definer's** privileges (*security definer*), a caller can complete a narrow business operation without holding direct DML privileges on the table.

For example, a payment service may only transfer money between two accounts via a routine. If the app holds direct `UPDATE` on the `balance` column, it could bypass transfer validation rules. If it only holds `EXECUTE` on a thoroughly checked routine, the risk surface is much smaller.

### 1.1. The Principle of Least Privilege

**Least privilege:** grant only the permissions required for the current job, on the required object scope, for the required duration.

This does not mean "every account only gets SELECT." An order-writing program still needs write privileges, though it may only need `INSERT` on orders and `SELECT` on a few lookup columns—**never DROP schema or superuser**.

### 1.2. One Identity May Perform Multiple Tasks, Yet Needs Clear Privilege Paths

An application may need both reading and writing. Even so, separate:

- A `report_reader` role group for reporting workloads.
- An `order_writer` group for order-writing operations.
- A `migration` account granted DDL privileges during deployments.
- A `routine_executor` group permitted only to call approved routines.

This separation makes it clear **who can do what**, simplifies revoking access, and limits damage if a credential leaks.

## 2. Principals, Roles, Logins, and Inheritance

In PostgreSQL, a **role** is the unit of privilege management. A role can:

- Have `LOGIN`: used to authenticate and connect to the database.
- Have `NOLOGIN`: commonly used as a **permission group** or object-owning role.
- Be a member of another role via `GRANT some_role TO another_role`.
- Switch to another role with `SET ROLE` when membership and grant options permit.
- Own schemas, tables, views, functions, and other objects.

A typical structure:

```text
                  Database
                     │
         ┌───────────┴────────────┐
         │                        │
 Application roles         Deployment role
         │                        │
  ┌──────┼────────┐          Owner/DDL
  │      │        │
Reader Writer  Routine Executor
  │      │        │
SELECT  DML     EXECUTE routine
         │        │
         └────┐   └──► function executes
              │        scoped privileges
          No permission
          to ALTER/DROP tables
```

### 2.1. Group Roles Differ From Login Accounts

**Structural illustration**:

```sql
CREATE ROLE app_reader NOLOGIN;
CREATE ROLE reporting_service LOGIN;
GRANT app_reader TO reporting_service;
```

`app_reader` is a permission group; `reporting_service` is a login account that can receive the group's privileges depending on membership configuration. In production, a LOGIN account requires proper authentication, secret storage, and lifecycle policies; the example above sets no password, certificate, token, or specific auth provider.

**Modern PostgreSQL note:** membership options like `INHERIT`, `SET`, and `ADMIN` have version-specific semantics. Never assume every child role can automatically `SET ROLE` to a parent role or inherit all privileges identically if membership options restrict it.

### 2.2. Role Privileges, Membership Privileges, and PUBLIC

An account can hold `SELECT` because it was:

- Granted `GRANT SELECT` directly.
- Inheriting privileges from a group.
- Granted access via `PUBLIC`.
- The object owner or holding appropriate administrative privileges.

Therefore, `REVOKE SELECT ON t FROM alice` may **fail to block alice** if alice still receives SELECT through another role or `PUBLIC`.

You must check **effective privilege paths**, not just one GRANT statement.

### 2.3. Owner Is Not the Same as Grantee

In PostgreSQL, an owner holds key object-management capabilities such as altering definitions or dropping objects per ownership and membership rules. Someone who only receives `GRANT SELECT` or `GRANT UPDATE` does not become an owner.

Ownership is also not merely a role "with a big set of GRANTs." Ownership is a distinct relationship extending beyond the DML privileges grantable on a table.

## 3. Database, Schema, and Object Privileges Are Separate Layers

PostgreSQL organizes objects in layers:

```text
database
└── schema
    ├── table
    ├── view / materialized view
    ├── sequence
    ├── function
    └── procedure
```

Someone reading `lab_acl_376.tickets` typically needs all of:

1. Ability to connect to the database via authentication and `CONNECT` privilege.
2. `USAGE` on schema `lab_acl_376` to access objects in that schema.
3. `SELECT` on table `tickets`, or an equivalent effective privilege.

**One privilege does not automatically imply the others.**

### 3.1. Database-Level Privileges

PostgreSQL has database-level privileges such as:

- `CONNECT`: allows connecting to the database when other authentication checks pass.
- `CREATE`: ability to create schemas or supported database-level objects per DBMS rules.
- `TEMPORARY`/`TEMP`: create temporary tables in the database per rules.

Syntax example—**do not run verbatim** since the database and role have not been created:

```sql
GRANT CONNECT ON DATABASE application_db TO report_login;
```

`CONNECT` does not automatically grant SELECT on every table in the database. By default some database privileges may be granted to `PUBLIC`; check the actual configuration.

### 3.2. Schema-Level Privileges

Two critical privileges:

```sql
GRANT USAGE ON SCHEMA some_schema TO some_reader;

GRANT CREATE ON SCHEMA some_schema TO some_builder;
```

- `USAGE` allows locating/accessing objects in the schema **when paired with privileges on the corresponding object**.
- `CREATE` allows creating objects in the schema subject to supported object types and limits.

`CREATE ON SCHEMA` **does not make a role the owner of existing tables**; the role can create and own its own new objects while still unable to `ALTER TABLE` on a table owned by someone else.

### 3.3. Table-Level Privileges

PostgreSQL supports table privileges such as:

| Privilege | Example usage | Notes |
| --- | --- | --- |
| `SELECT` | Read columns from table | Grantable on whole table or per column |
| `INSERT` | Insert rows | Restrictable by column; `RETURNING` has separate read requirements |
| `UPDATE` | Modify rows | Grantable by column; columns read in conditions may need SELECT |
| `DELETE` | Delete rows | Should be tightly restricted |
| `TRUNCATE` | Fast removal of all rows | Separate privilege, not equivalent to DELETE |
| `REFERENCES` | Create FK references under applicable conditions | Distinct from reading data |
| `TRIGGER` | Create triggers on the table when other conditions allow | Not the privilege to execute the trigger function |
| Version-specific maintenance privileges | Specific maintenance operations | Check PostgreSQL version |

`GRANT ALL PRIVILEGES ON TABLE` grants many table privileges, yet **does not confer table ownership to ALTER/DROP**.

### 3.4. Routine-Level Privileges

Routines in this lesson include:

- **Functions:** callable in SQL expressions like `SELECT schema.function_name(...)`.
- **Procedures:** typically called via `CALL schema.procedure_name(...)`.

`EXECUTE` is the dedicated privilege for calling routines:

```sql
GRANT EXECUTE
ON FUNCTION some_schema.compute_value(integer)
TO some_role;

GRANT EXECUTE
ON PROCEDURE some_schema.perform_action(integer)
TO some_role;
```

The examples here show conceptual syntax for uncreated objects. When routines are **overloaded**, the name plus **input parameter type list** identifies the target signature. Never read just the name and assume EXECUTE was granted for every overload.

## 4. Setting Up the PostgreSQL Practice Lab

We will create a test lab with these roles:

| Role | Type | Responsibility |
| --- | --- | --- |
| `lab376_owner` | `NOLOGIN` | Owns schema, tables, and routines; represents the DDL deployment path |
| `lab376_reader` | `NOLOGIN` | Read-only access to permitted tables |
| `lab376_writer` | `NOLOGIN` | Read/insert/update `tickets` table, cannot edit `balances` |
| `lab376_executor` | `NOLOGIN` | Calls two granted routines, no direct read/write on source tables |

We use **one administrative connection in a sandbox database** with enough privileges to create roles and schemas, then use `SET ROLE` to simulate each group's permissions. To keep all examples simple and consistent, assume the operating account is a **PostgreSQL superuser solely inside a test environment** or an equivalently privileged admin role. Never use production superuser for applications.

The `NOLOGIN` roles here **cannot log in directly**; use `SET ROLE` from the admin account to verify behavior. In real deployments, create dedicated `LOGIN` roles and grant appropriate memberships—never grant superuser to applications.

### 4.1. Create the Roles

Run under the **sandbox database** admin account:

```sql
CREATE ROLE lab376_owner NOLOGIN;
CREATE ROLE lab376_reader NOLOGIN;
CREATE ROLE lab376_writer NOLOGIN;
CREATE ROLE lab376_executor NOLOGIN;
```

These names are strictly for this lesson. If they already exist, `CREATE ROLE` will fail; use a fresh sandbox or check ownership before making changes—never drop someone else's existing roles.

### 4.2. Create a Schema With an Explicit Owner

```sql
CREATE SCHEMA lab_acl_376 AUTHORIZATION lab376_owner;
```

Then switch roles so tables and routines are created **by the dedicated owner**, not owned by the superuser login itself:

```sql
SET ROLE lab376_owner;
```

Check the effective identity:

```sql
SELECT
    current_user AS effective_role,
    session_user AS login_role;
```

`current_user` is the role active when processing SQL statements; `session_user` is the session's original login identity. With `SET ROLE`, the two values can differ.

### 4.3. Create the Accounts Table With Balances

```sql
CREATE TABLE lab_acl_376.accounts (
    account_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_label TEXT NOT NULL,
    balance NUMERIC(14,2) NOT NULL
        CHECK (balance >= 0)
);
```

Practice data:

```sql
INSERT INTO lab_acl_376.accounts (account_label, balance)
VALUES
    ('Lan', 200.00),
    ('Minh', 80.00);
```

Because the schema is newly created and the table is empty, identity IDs are generated in insertion order, typically **1** and **2** in a fresh environment. The transfer examples below rely on this state; if run multiple times, check the actual IDs rather than assuming gapless sequences.

### 4.4. Create the Tickets Table for Application Writes

```sql
CREATE TABLE lab_acl_376.tickets (
    ticket_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'done'))
);

INSERT INTO lab_acl_376.tickets (title, status)
VALUES
    ('Need access support', 'open'),
    ('Update documentation', 'open');
```

We intentionally separate:

- `accounts` table: holds sensitive balances; a routine handles fund transfers.
- `tickets` table: the writer role is allowed to manipulate it directly within a defined scope.

If we granted direct `UPDATE` on `accounts` to writer as well, writer could bypass the transfer routine, failing to illustrate this key boundary.

### 4.5. Verify Table Ownership

```sql
SELECT
    n.nspname AS schema_name,
    c.relname AS object_name,
    pg_get_userbyid(c.relowner) AS owner_name
FROM pg_class AS c
JOIN pg_namespace AS n
  ON n.oid = c.relnamespace
WHERE n.nspname = 'lab_acl_376'
  AND c.relname IN ('accounts', 'tickets')
ORDER BY c.relname;
```

Both tables must belong to `lab376_owner` when created after `SET ROLE lab376_owner`.

## 5. Granting Properly Scoped Read and Write Privileges

While acting as `lab376_owner`, execute:

### 5.1. Allow Resolving Object Names in the Schema

```sql
GRANT USAGE ON SCHEMA lab_acl_376
TO lab376_reader, lab376_writer, lab376_executor;
```

Do not grant `CREATE ON SCHEMA` to the three runtime roles. Thus runtime roles cannot arbitrarily create objects in this schema based on the lesson's GRANTs alone.

### 5.2. Grant Only SELECT to Reader

```sql
GRANT SELECT
ON lab_acl_376.accounts,
   lab_acl_376.tickets
TO lab376_reader;
```

Reader can read both tables. It is **not granted** `INSERT`, `UPDATE`, `DELETE`, or `TRUNCATE` by these statements.

### 5.3. Grant Only Needed DML on Tickets to Writer

```sql
GRANT SELECT, INSERT, UPDATE
ON lab_acl_376.tickets
TO lab376_writer;
```

Writer can:

- View tickets.
- Insert tickets.
- Update tickets.

Writer **is not granted**:

- `DELETE` on tickets.
- `SELECT` or `UPDATE` on accounts.
- `CREATE` on the schema.
- Ownership of tables or routines.

**Why include SELECT alongside UPDATE?** An `UPDATE ... WHERE ticket_id = ...` reads column values in the filter condition; `RETURNING ticket_id, status` also reads output columns. PostgreSQL can require corresponding `SELECT` for those parts. Granting SELECT on `tickets` here keeps practice queries simple.

In production, consider **column-level** privileges, restricting writes to routines, and Row-Level Security if row-level isolation is required.

### 5.4. Grant No Direct Table Privileges to Executor

We have not granted `SELECT`/`UPDATE` on `accounts` or `tickets` to `lab376_executor`. Executor currently only holds schema `USAGE`, **with no permission to read or write tables**.

In the next section, we grant routine execution separately to executor to see the contrast.

## 6. Creating a Controlled Fund-Transfer Function

Suppose an application is only allowed to transfer balances through a function:

```text
transfer_funds(sender_id, receiver_id, amount)
```

Requirements:

1. Sender and receiver must differ.
2. Both accounts must exist.
3. Amount must be positive, valid up to two decimal places.
4. Sender's balance must never go negative.
5. Debit and credit happen in the **same transaction**.
6. Executor role holds only `EXECUTE`, with no direct `UPDATE` on `accounts`.
7. The function runs with a controlled owner's privileges, not superuser.

### 6.1. SECURITY INVOKER vs. SECURITY DEFINER

PostgreSQL distinguishes:

- `SECURITY INVOKER` (**default**): the function checks internal table access against the **caller's** privileges.
- `SECURITY DEFINER`: the function runs with the **function owner's** privileges when executing internal statements.

`SECURITY DEFINER` enables a caller to perform **a specific business operation** even without direct write privileges on the table.

However, elevating to owner privileges is a sensitive point: the function must validate inputs, avoid unsafe dynamic SQL, prevent `search_path` manipulation by untrusted users, and avoid unnecessary superuser ownership.

### 6.2. Creating a Safe Function Within Lesson Scope

As `lab376_owner`, use a single transaction to create the function and immediately revoke default EXECUTE from `PUBLIC` before granting to executor:

```sql
BEGIN;

CREATE FUNCTION lab_acl_376.transfer_funds(
    p_sender_id BIGINT,
    p_receiver_id BIGINT,
    p_amount NUMERIC
)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, lab_acl_376, pg_temp
AS $func$
DECLARE
    v_found_accounts INTEGER;
BEGIN
    IF p_sender_id IS NULL
       OR p_receiver_id IS NULL
       OR p_sender_id = p_receiver_id
    THEN
        RAISE EXCEPTION 'Invalid sender or receiver';
    END IF;

    IF p_amount IS NULL
       OR p_amount <= 0
       OR p_amount <> ROUND(p_amount, 2)
    THEN
        RAISE EXCEPTION 'Amount must be positive with at most two decimals';
    END IF;

    -- Lock both accounts in a deterministic lock order.
    PERFORM 1
    FROM lab_acl_376.accounts AS a
    WHERE a.account_id IN (p_sender_id, p_receiver_id)
    ORDER BY a.account_id
    FOR UPDATE;

    SELECT COUNT(*)
    INTO v_found_accounts
    FROM lab_acl_376.accounts AS a
    WHERE a.account_id IN (p_sender_id, p_receiver_id);

    IF v_found_accounts <> 2 THEN
        RAISE EXCEPTION 'One or both accounts do not exist';
    END IF;

    UPDATE lab_acl_376.accounts
    SET balance = balance - p_amount
    WHERE account_id = p_sender_id
      AND balance >= p_amount;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Insufficient funds';
    END IF;

    UPDATE lab_acl_376.accounts
    SET balance = balance + p_amount
    WHERE account_id = p_receiver_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Receiver account not found';
    END IF;
END;
$func$;

REVOKE ALL
ON FUNCTION lab_acl_376.transfer_funds(BIGINT, BIGINT, NUMERIC)
FROM PUBLIC;

GRANT EXECUTE
ON FUNCTION lab_acl_376.transfer_funds(BIGINT, BIGINT, NUMERIC)
TO lab376_executor;

COMMIT;
```

**Key privilege takeaways:**

- The function was created while `current_user = lab376_owner`, making that role the routine's owner.
- The function can update `accounts` using the owner's privileges.
- `lab376_executor` can call the routine but **is not granted** `UPDATE` on `accounts`.
- `REVOKE ... FROM PUBLIC` prevents every role from calling the function via PostgreSQL's default EXECUTE grant.
- Putting **create → REVOKE → GRANT in the same transaction** avoids any committed window where the sensitive routine is callable by `PUBLIC` before revocation.

### 6.3. Why Pin search_path?

`SECURITY DEFINER` runs with higher privileges than the caller. If it resolves table, function, or operator names through a schema where the caller can create shadowing objects, an attacker could trick the routine into running unintended code with definer privileges.

In the sample function:

```sql
SET search_path = pg_catalog, lab_acl_376, pg_temp
```

- `pg_catalog` contains trusted system objects.
- `lab_acl_376` is owned by a controlled owner; runtime roles **lack CREATE**.
- `pg_temp` is placed last for temporary-relation resolution per PostgreSQL guidance.
- Critical tables are also **schema-qualified**: `lab_acl_376.accounts`.

A production SECURITY DEFINER routine needs even deeper auditing of every object it invokes, parameters, RLS, extensions, ownership, and any schemas writable by less-trusted roles.

### 6.4. Why Not Put COMMIT Inside the Function?

The transfer function does not call `COMMIT` itself. It runs both `UPDATE`s inside the **caller's transaction**.

If an unhandled error occurs mid-way, the statement's transactional changes roll back. If the caller manages a multi-statement transaction, the caller handles errors and decides whether to commit or roll back the entire unit of work.

A function is not an "independent transaction" merely because it has `SECURITY DEFINER`.

### 6.5. Limitations of the Transfer Example

This is a permission-learning model, not a complete core banking solution. Real financial systems also require immutable ledgers, idempotency keys, currency/unit handling, transaction auditing, complex concurrency handling, lock testing, and failure operations.

Specifically, `NUMERIC` is used to avoid binary rounding issues of `FLOAT`, while choosing scale, rounding, and currency rules remains a business decision.

## 7. Creating a Procedure With Separate EXECUTE Privileges

Besides functions, PostgreSQL supports `PROCEDURE` invoked with `CALL`. Let's create a narrow procedure: closing an existing ticket.

### 7.1. Create a SECURITY DEFINER Procedure

Still acting as `lab376_owner`:

```sql
BEGIN;

CREATE PROCEDURE lab_acl_376.close_ticket(
    p_ticket_id BIGINT
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, lab_acl_376, pg_temp
AS $proc$
BEGIN
    UPDATE lab_acl_376.tickets
    SET status = 'done'
    WHERE ticket_id = p_ticket_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Ticket % does not exist', p_ticket_id;
    END IF;
END;
$proc$;

REVOKE ALL
ON PROCEDURE lab_acl_376.close_ticket(BIGINT)
FROM PUBLIC;

GRANT EXECUTE
ON PROCEDURE lab_acl_376.close_ticket(BIGINT)
TO lab376_executor;

COMMIT;
```

`lab376_executor` can run:

```sql
CALL lab_acl_376.close_ticket(1);
```

without needing direct `UPDATE` on `tickets`, because the procedure runs with `lab376_owner`'s privileges.

However, it **can only close a ticket as permitted by procedure logic**—it cannot arbitrarily set `status` to other values or edit `title` via a direct `UPDATE`.

### 7.2. Procedures and Transaction Control

PostgreSQL allows procedures to perform transaction control in certain situations, yet **procedures with `SECURITY DEFINER` cannot execute transaction control statements like `COMMIT` and `ROLLBACK`**. The sample procedure omits them.

Do not assume `CALL` means a procedure automatically starts an independent transaction or auto-commits. The call still follows DBMS transaction semantics and the caller's context.

### 7.3. Function and Procedure Signatures

These two statements target two distinct routines:

```sql
GRANT EXECUTE
ON FUNCTION lab_acl_376.transfer_funds(BIGINT, BIGINT, NUMERIC)
TO lab376_executor;

GRANT EXECUTE
ON PROCEDURE lab_acl_376.close_ticket(BIGINT)
TO lab376_executor;
```

Do not replace them with:

```sql
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA lab_acl_376 TO lab376_executor;
```

if the role should only call **an approved function**. Granting across all functions in the schema could include future admin or debug routines, violating least privilege.

## 8. Testing Privileges With SET ROLE

From here, return to the sandbox admin login:

```sql
RESET ROLE;
```

The admin account has sufficient permissions to `SET ROLE` to the lesson roles. In real deployments, test with **actual application accounts** using real logins, memberships, and pool settings. Temporarily running `SET ROLE` as a superuser is a helpful simulation, not a substitute for full authentication-path testing.

### 8.1. Test Reader

```sql
SET ROLE lab376_reader;

SELECT ticket_id, title, status
FROM lab_acl_376.tickets
ORDER BY ticket_id;

SELECT account_id, account_label, balance
FROM lab_acl_376.accounts
ORDER BY account_id;

RESET ROLE;
```

Both `SELECT` queries succeed.

Test an **intentionally failing statement**, executed separately while acting as reader:

```sql
-- INTENTIONAL ERROR: lab376_reader lacks UPDATE on tickets.
SET ROLE lab376_reader;

UPDATE lab_acl_376.tickets
SET status = 'done'
WHERE ticket_id = 1;

RESET ROLE;
```

PostgreSQL reports insufficient privileges on the table. If running inside an explicit transaction and an error occurs, roll back/recover before continuing; if running statement-by-statement in autocommit mode, you can issue `RESET ROLE` after the rejected statement.

### 8.2. Test Writer

```sql
SET ROLE lab376_writer;

INSERT INTO lab_acl_376.tickets (title, status)
VALUES ('Test write privileges', 'open')
RETURNING ticket_id, title, status;

UPDATE lab_acl_376.tickets
SET status = 'done'
WHERE title = 'Test write privileges';

SELECT ticket_id, title, status
FROM lab_acl_376.tickets
ORDER BY ticket_id;

RESET ROLE;
```

Because writer holds `SELECT, INSERT, UPDATE` on `tickets`, all three operations succeed.

**Intentionally failing** tests (run separately):

```sql
SET ROLE lab376_writer;

-- INTENTIONAL ERROR: DELETE was not granted.
DELETE FROM lab_acl_376.tickets
WHERE ticket_id = 1;

-- INTENTIONAL ERROR: no privileges on accounts.
UPDATE lab_acl_376.accounts
SET balance = 9999
WHERE account_id = 1;

-- INTENTIONAL ERROR: not the owner of tickets.
ALTER TABLE lab_acl_376.tickets
ADD COLUMN secret_flag BOOLEAN;

RESET ROLE;
```

These statements trigger different permission errors depending on the check: missing `DELETE`, missing `UPDATE`/`SELECT` on `accounts`, or not owning the table. Never run all three inside **an unrecovered transaction** expecting each error independently; PostgreSQL rejects subsequent statements once a transaction enters the failed state.

### 8.3. Test Executor

```sql
SET ROLE lab376_executor;

SELECT lab_acl_376.transfer_funds(
    1::BIGINT, 2::BIGINT, 25::NUMERIC
);

CALL lab_acl_376.close_ticket(1);

RESET ROLE;
```

Starting from initial balances of 200 and 80, after a successful function call:

| Account | Before | After |
| --- | ---: | ---: |
| 1 — Lan | 200.00 | 175.00 |
| 2 — Minh | 80.00 | 105.00 |
| **Total** | **280.00** | **280.00** |

The procedure closes ticket 1 to `status = 'done'`.

Note: `SELECT lab_acl_376.transfer_funds(...)` uses `SELECT` syntax to **invoke a function**, which **does not** mean executor can `SELECT` the underlying tables. EXECUTE and table SELECT are two distinct privileges.

Intentionally failing tests:

```sql
SET ROLE lab376_executor;

-- INTENTIONAL ERROR: executor lacks direct SELECT on accounts.
SELECT account_id, balance
FROM lab_acl_376.accounts;

-- INTENTIONAL ERROR: executor lacks direct UPDATE.
UPDATE lab_acl_376.accounts
SET balance = balance + 100
WHERE account_id = 1;

RESET ROLE;
```

Both direct operations must be denied under the lesson's privilege model.

### 8.4. Test Business-Logic Rejection

With account 1's balance at 175 after the first transfer, try transferring more than the balance:

```sql
SET ROLE lab376_executor;

-- INTENTIONAL ERROR: sender has insufficient funds.
SELECT lab_acl_376.transfer_funds(
    1::BIGINT, 2::BIGINT, 10000::NUMERIC
);

RESET ROLE;
```

The function raises `Insufficient funds`. Account 2 is never credited 10,000 while account 1 fails to be debited: both updates occur within the same statement/transaction.

If called inside an explicit transaction and an error occurs, PostgreSQL generally requires `ROLLBACK` or a savepoint before continuing.

### 8.5. Structural Administrator

Role `lab376_owner` owns both tables and routines. An administrative session permitted to `SET ROLE lab376_owner` can run:

```sql
SET ROLE lab376_owner;

-- Illustrates DDL privilege only; optional to run.
ALTER TABLE lab_acl_376.tickets
ADD COLUMN internal_note TEXT;

RESET ROLE;
```

If executed, `ALTER TABLE` alters the real `tickets` definition. Only run it if you want to extend the demo schema. Never leave regular applications with membership allowing them to switch to this owning role, or separating DDL privileges becomes pointless.

## 9. Expected Matrix of the Permission Model

| Operation | Reader | Writer | Executor | Owner |
| --- | --- | --- | --- | --- |
| `SELECT tickets` | Yes | Yes | No | Yes |
| `INSERT tickets` | No | Yes | Not directly | Yes |
| `UPDATE tickets` | No | Yes | Not directly | Yes |
| `DELETE tickets` | No | No | No | Yes |
| `SELECT accounts` | Yes | No | No | Yes |
| `UPDATE accounts` | No | No | Not directly | Yes |
| `EXECUTE transfer_funds` | No | No | Yes | Yes |
| `CALL close_ticket` | No | No | Yes | Yes |
| `ALTER TABLE tickets` | No | No | No | Yes |
| `CREATE object in schema` | No | No | No | Yes |

Yes indicates privileges **expected from the lesson's GRANTs**, not a universal guarantee if a role also receives privileges via `PUBLIC` or other memberships. For a clean database, this is the target design matrix.

Notably, executor can **indirectly** modify `accounts` or `tickets` through approved routines, even though it cannot run arbitrary DML on the tables. That is the essence of separating **business execution privileges** from **direct data-manipulation privileges**.

## 10. GRANT, REVOKE, and Effective Privilege Paths

`GRANT` and `REVOKE` manage object privileges, but they do not form an absolute per-user "ALLOW/DENY" model.

### 10.1. Granting on the Exact Objects

```sql
-- These statements were used in the lesson:
GRANT SELECT ON lab_acl_376.accounts TO lab376_reader;
GRANT SELECT, INSERT, UPDATE
ON lab_acl_376.tickets TO lab376_writer;
```

Using fully qualified `schema.object` names reduces the risk of targeting the wrong table across multiple schemas and varying `search_path` settings.

Example of revoking UPDATE—**do not run if you want to keep the practice matrix intact**:

```sql
REVOKE UPDATE
ON lab_acl_376.tickets
FROM lab376_writer;
```

If executed, writer loses the UPDATE privilege granted directly in the example. However, if writer receives UPDATE via another role or `PUBLIC`, the effective privilege can persist. `REVOKE` does not create a **DENY** rule overriding all other paths.

### 10.2. PUBLIC Is Not the public Schema

In PostgreSQL:

- `PUBLIC` (capitalized in docs for clarity) is the **pseudo-group representing every role**.
- `public` is the **name of a schema** commonly present in a database.

Two completely different statements:

```sql
REVOKE EXECUTE
ON FUNCTION lab_acl_376.transfer_funds(BIGINT, BIGINT, NUMERIC)
FROM PUBLIC;

-- Broad administrative example; DO NOT run blindly in production:
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

The first stops the function from being broadly executable. The second alters object-creation permissions in the schema named `public`, which can impact many applications, especially when upgrading from older PostgreSQL versions with different defaults.

### 10.3. Membership and Indirect Privileges

Suppose an account receives SELECT through two paths:

```text
report_login
  ├── direct GRANT SELECT
  └── member of report_group
        └── GRANT SELECT on table
```

`REVOKE SELECT FROM report_login` may not remove the path through `report_group`. Checking effective privileges requires examining:

- Direct grants.
- Privileges of inherited or `SET`-eligible roles.
- Privileges granted to `PUBLIC`.
- Ownership or administrative attributes.
- Granted views/routines, which can create **indirect** access paths.

A `REVOKE` statement also does not delete data a user already exported or roll back previously committed transactions.

## 11. Column-Level SELECT and UPDATE Privileges

Readers do not always need to see every column of a table. A contacts table may contain public display info alongside notes meant only for internal staff.

### 11.1. Add a Contacts Table to the Practice Schema

```sql
SET ROLE lab376_owner;

CREATE TABLE lab_acl_376.customer_contacts (
    contact_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name TEXT NOT NULL,
    email TEXT NOT NULL,
    internal_note TEXT
);

INSERT INTO lab_acl_376.customer_contacts
    (display_name, email, internal_note)
VALUES
    ('An', 'an@example.test', 'Operations only'),
    ('Binh', 'binh@example.test', 'Internal information');

GRANT SELECT (contact_id, display_name)
ON lab_acl_376.customer_contacts
TO lab376_reader;

RESET ROLE;
```

Reader only has permission to read two columns:

```sql
SET ROLE lab376_reader;

SELECT contact_id, display_name
FROM lab_acl_376.customer_contacts
ORDER BY contact_id;

RESET ROLE;
```

This query succeeds. The following queries are **intentionally denied**:

```sql
SET ROLE lab376_reader;

SELECT email FROM lab_acl_376.customer_contacts;
SELECT * FROM lab_acl_376.customer_contacts;

RESET ROLE;
```

`SELECT *` references `email` and `internal_note`, which were not granted. You also cannot bypass the restriction by returning only `display_name` while filtering `WHERE email LIKE ...`: columns read in conditions also require appropriate privileges.

### 11.2. Column-Level UPDATE

A role that edits ticket statuses can be granted:

```sql
-- Syntax example: limited_editor is a hypothetical role,
-- not part of the roles created in section 4.
GRANT UPDATE (status)
ON lab_acl_376.tickets
TO limited_editor;
```

This privilege only permits updating the `status` column within applicable scope. However:

- `WHERE ticket_id = ...` requires read privileges on referenced columns per PostgreSQL rules.
- `RETURNING ticket_id, status` may also require corresponding `SELECT`.
- Column privileges do not automatically limit **which rows** can be modified.

If the goal is solely to allow the action "close ticket," a `close_ticket` routine with restricted `EXECUTE` is often cleaner than column-level UPDATE paired with app-assembled filters.

## 12. Sequences Have Separate Privileges, Especially With SERIAL

A common error: a user has `INSERT` on a table yet receives `permission denied for sequence`.

### 12.1. Create a Table Using BIGSERIAL

Additional example:

```sql
SET ROLE lab376_owner;

CREATE TABLE lab_acl_376.legacy_jobs (
    job_id BIGSERIAL PRIMARY KEY,
    job_title TEXT NOT NULL
);

GRANT SELECT, INSERT
ON lab_acl_376.legacy_jobs
TO lab376_writer;

RESET ROLE;
```

PostgreSQL's `BIGSERIAL` is shorthand that creates a sequence and a default expression calling `nextval(...)`. The sequence is typically named `lab_acl_376.legacy_jobs_job_id_seq`. You can look it up precisely:

```sql
SELECT pg_get_serial_sequence(
    'lab_acl_376.legacy_jobs', 'job_id'
);
```

If writer attempts:

```sql
SET ROLE lab376_writer;

-- May fail with sequence permission error under default configuration.
INSERT INTO lab_acl_376.legacy_jobs (job_title)
VALUES ('Generate report')
RETURNING job_id;

RESET ROLE;
```

the default `nextval` requires appropriate privileges on the sequence, **separate** from INSERT on the table.

### 12.2. Grant USAGE on the Exact Sequence

```sql
SET ROLE lab376_owner;

GRANT USAGE
ON SEQUENCE lab_acl_376.legacy_jobs_job_id_seq
TO lab376_writer;

RESET ROLE;
```

After this, INSERT relying on the default ID generator succeeds under the granted table privileges.

Sequences have privileges such as `USAGE`, `SELECT`, and `UPDATE` corresponding to `nextval`, `currval`, and `setval` per PostgreSQL rules. `UPDATE ON SEQUENCE` is not equivalent to `UPDATE ON TABLE`.

### 12.3. Identity and SERIAL Are Not Identical

The `tickets` and `accounts` tables use `GENERATED ALWAYS AS IDENTITY`. Identity-column ID generation does not share the exact same sequence-privilege requirements as `SERIAL`'s default `nextval`. Therefore, never broadly grant `USAGE ON ALL SEQUENCES` just because an application hit an error on one `SERIAL` table.

Gaps in sequences/identities do not necessarily mean lost data: rollbacks and pre-allocation can leave non-contiguous IDs.

## 13. REFERENCES, TRIGGER, and TRUNCATE Are Distinct Capabilities

| Privilege | Scope in PostgreSQL | Why keep separate |
| --- | --- | --- |
| `REFERENCES` | Use table/column as an FK target under eligible conditions | Does not mean SELECT |
| `TRIGGER` | Create triggers on the table when other conditions are met | Does not mean routine EXECUTE |
| `TRUNCATE` | Run TRUNCATE on the table | Differs from DELETE and has high impact |
| `DELETE` | Delete matching rows | Does not grant TRUNCATE by default |
| `EXECUTE` | Invoke a granted function/procedure | Does not allow creating triggers or reading internal tables |

A role that only calls `close_ticket` **does not need** `TRIGGER ON tickets`. A role that only `DELETE`s specific rows **should not receive TRUNCATE by default**, since TRUNCATE clears data in bulk.

Creating triggers or foreign keys often requires privileges on related objects as well. Do not treat this table as a promise that one GRANT enables every structural action.

## 14. DDL Privileges: CREATE Does Not Grant Ownership of Existing Tables

In PostgreSQL, owners can manage object definitions, whereas users receiving `GRANT` table privileges primarily perform data operations and related actions.

### 14.1. GRANT ALL ON TABLE Still Does Not Make You Owner

```sql
-- Very broad example; do not apply to the lesson matrix.
GRANT ALL PRIVILEGES
ON lab_acl_376.tickets
TO lab376_writer;
```

Even with broad table privileges, writer **does not become the owner** of `tickets` able to `ALTER TABLE` or `DROP TABLE` at will. Ownership and membership-based admin powers are separate concepts.

### 14.2. CREATE ON SCHEMA Only Allows Creating Objects

```sql
-- Structural example; limited_builder does not exist yet:
GRANT CREATE ON SCHEMA lab_acl_376 TO limited_builder;
```

When validly granted, the role can create eligible objects in the schema. This does not grant permission to ALTER or DROP the `tickets` table owned by `lab376_owner`.

Never grant `CREATE` on a schema holding objects referenced unqualified by `SECURITY DEFINER` routines, as creating objects on the lookup path can open `search_path` vulnerabilities.

### 14.3. Migrations Have a Separate Privilege Path

A commonly suitable layout:

```text
App runtime        → reader / writer / routine_executor
CI/CD migration    → controlled owner/DDL role
Ops support        → task-scoped roles, temporarily granted when needed
```

A `NOLOGIN` owner role can be assumed via `SET ROLE` by a deployment account with proper membership. Never give owner membership to an application account merely to avoid permission errors.

Migrations must be governed by reviews, backup/migration plans, secret management, and logging; broad DDL privileges should not exist in every daily service instance.

## 15. Default Privileges for Future Objects

Granting privileges on existing tables **does not mean** new tables automatically inherit those privileges.

### 15.1. ON ALL TABLES IN SCHEMA Applies Only to Existing Tables

```sql
-- Broad privilege example; DO NOT run if preserving
-- email/internal_note column protection from section 11:
GRANT SELECT
ON ALL TABLES IN SCHEMA lab_acl_376
TO lab376_reader;
```

This grants privileges on tables existing at runtime. It would unintentionally expose all columns of `customer_contacts`, breaking this lesson's column-level security model.

### 15.2. ALTER DEFAULT PRIVILEGES Applies Going Forward

```sql
-- Policy example; not run in the main model.
ALTER DEFAULT PRIVILEGES
FOR ROLE lab376_owner
IN SCHEMA lab_acl_376
GRANT SELECT ON TABLES TO lab376_reader;
```

This configures default privileges for tables **created in the future** inside the schema by the **specified creator role** per PostgreSQL rules. It:

- Is not retroactive for existing tables.
- Does not apply by default to objects created by a different role even if that role is a member of owner, if the creating `current_user` differs.
- Risks exposing new sensitive tables if every table in the schema receives SELECT.

For data with mixed sensitivity levels, separating `reporting`/`finance` schemas or specifying explicit GRANTs in migrations is often better than a schema-wide default SELECT.

### 15.3. New Routines Often Grant EXECUTE to PUBLIC

By default in PostgreSQL, when a function is created, `PUBLIC` can usually EXECUTE it unless default privileges were changed. That is why sections 6 and 7 did:

```sql
BEGIN;
CREATE FUNCTION ...;
REVOKE ALL ON FUNCTION ... FROM PUBLIC;
GRANT EXECUTE ON FUNCTION ... TO approved_role;
COMMIT;
```

Lines with `...` illustrate the flow and are not runnable SQL.

When creation and revocation occur in the **same transaction**, there is never a committed window where the sensitive routine is broadly callable before being revoked.

### 15.4. Blocking Default PUBLIC Access for an Owner's Routines

A dedicated policy might be:

```sql
-- Optional example; affects future routines created
-- by lab376_owner in the current database.
ALTER DEFAULT PRIVILEGES
FOR ROLE lab376_owner
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
```

The scope of default adjustments must be understood per **object-creating role and database**, not just per schema. In PostgreSQL, per-schema defaults augment global defaults, so a `REVOKE ... IN SCHEMA ... FROM PUBLIC` does not always undo a global default PUBLIC grant.

If operating a shared owner across multiple schemas, review the impact before modifying defaults.

### 15.5. Viewing Default Privileges

In psql:

```text
\ddp
```

This is a psql meta-command, not SQL usable directly over JDBC. Query the `pg_default_acl` catalog when building automated audit checks.

## 16. SECURITY INVOKER: Holding EXECUTE Can Still Lack Read Access

`transfer_funds` used `SECURITY DEFINER`. If a function uses `SECURITY INVOKER` (the default), privileges on internal tables are checked against the caller.

### 16.1. Create an Invoker-Rights Read Function

```sql
SET ROLE lab376_owner;

BEGIN;

CREATE FUNCTION lab_acl_376.count_open_tickets()
RETURNS BIGINT
LANGUAGE SQL
SECURITY INVOKER
AS $$
    SELECT COUNT(*)
    FROM lab_acl_376.tickets
    WHERE status = 'open'
$$;

REVOKE ALL
ON FUNCTION lab_acl_376.count_open_tickets()
FROM PUBLIC;

GRANT EXECUTE
ON FUNCTION lab_acl_376.count_open_tickets()
TO lab376_reader, lab376_executor;

COMMIT;

RESET ROLE;
```

### 16.2. Reader Has Both EXECUTE and SELECT

```sql
SET ROLE lab376_reader;

SELECT lab_acl_376.count_open_tickets();

RESET ROLE;
```

The call succeeds because reader holds `EXECUTE` on the function and `SELECT` on `tickets`.

### 16.3. Executor Has EXECUTE Without SELECT

```sql
SET ROLE lab376_executor;

-- INTENTIONAL ERROR: SECURITY INVOKER requires SELECT on tickets.
SELECT lab_acl_376.count_open_tickets();

RESET ROLE;
```

Executor **is permitted to call** the function, yet the SQL inside still hits the table under executor's privileges and is denied.

| Routine mode | Which privileges govern internal operations? |
| --- | --- |
| `SECURITY INVOKER` | The caller's privileges |
| `SECURITY DEFINER` | The routine owner's privileges, within DBMS rules and boundaries |

**GRANT EXECUTE only opens the right to call the routine**; it does not grant SELECT/UPDATE for internal SQL when the routine is invoker-rights.

## 17. SECURITY DEFINER Must Be Protected Like a High-Privilege API

SECURITY DEFINER lets an application execute a narrow business action, but if the routine accepts arbitrary input, it can become a bypass around security controls.

### 17.1. Avoid Superuser Ownership When Unnecessary

`transfer_funds` only needs to update `accounts`. The function owner should be a role with just enough privileges on that table—not superuser by default.

In this lesson, `lab376_owner` is `NOLOGIN` and owns the sample objects. In large systems, you can separate **routine owners** from **schema-wide DDL owners** to further narrow what a SECURITY DEFINER routine can touch.

### 17.2. search_path and Spoofed Objects

A privileged function using an unqualified name:

```sql
SELECT * FROM accounts;
```

can be hijacked via `search_path` if the caller or another role can create objects in a schema on the lookup path.

Safer pattern:

```sql
SECURITY DEFINER
SET search_path = pg_catalog, trusted_schema, pg_temp
```

paired with using only trusted schemas and fully qualifying sensitive objects as `schema.table`. In our demo, only the owner has CREATE on `lab_acl_376`.

### 17.3. Dynamic SQL Must Never Concatenate Raw Input

**Unsafe example** inside PL/pgSQL:

```sql
EXECUTE 'DELETE FROM ' || user_supplied_table_name;
```

If a caller can supply a table name to a definer-rights function, this creates a severe attack surface.

When dynamic SQL is unavoidable:

- Restrict table/schema names to an **allowlist**.
- Quote identifiers with `format('%I', ...)` or an equivalent quoting function.
- Use bind parameters for **values**, such as `EXECUTE ... USING`.
- Never treat identifier quoting as a replacement for business authorization.

Conceptual pattern:

```sql
-- Must validate schema/table names against an allowlist first.
EXECUTE format(
    'SELECT COUNT(*) FROM %I.%I WHERE status = $1',
    requested_schema,
    requested_table
)
INTO result_count
USING requested_status;
```

Even a properly quoted identifier could still name **a table the caller should not ask a privileged function to read**. Business authorization checks are still required.

### 17.4. SECURITY DEFINER Does Not Verify Account Ownership Automatically

`transfer_funds` models a system where `lab376_executor` is a **trusted service permitted to transfer between any accounts in the sample dataset**. It **does not** verify whether a specific end user owns account 1.

In real applications, add identity verification, limits, account-status checks, approvals, auditing, ledgering, idempotency, and replay protection. Never treat a client-supplied `p_sender_id` parameter as proof that the client owns the account.

### 17.5. Routines Can Expose Data Even Without Table SELECT

A SECURITY DEFINER function returning balances from `accounts` lets anyone with EXECUTE **read data via the function's output** even without direct SELECT on `accounts`.

Therefore, audit **outputs, side effects, and internal SQL of routines** when granting EXECUTE—do not look only at table GRANTs.

## 18. Views and Row-Level Security: Controlling Visible Data

`GRANT SELECT ON TABLE` answers which **tables** a role can read. Two more questions matter just as much:

- Which **columns** can the role see?
- Which **rows** can the role see?

Column privileges partially answer the first question. Views and Row-Level Security (RLS) help enforce additional data-level restrictions.

### 18.1. Views as a Narrow Read Interface

The owner role creates a view exposing only ID and account label, omitting balance:

```sql
SET ROLE lab376_owner;

CREATE VIEW lab_acl_376.v_account_labels AS
SELECT account_id, account_label
FROM lab_acl_376.accounts;

GRANT SELECT ON lab_acl_376.v_account_labels
TO lab376_executor;

RESET ROLE;
```

Executor still lacks direct `SELECT` on `accounts`, yet with SELECT on the new view it can run:

```sql
SET ROLE lab376_executor;

SELECT account_id, account_label
FROM lab_acl_376.v_account_labels
ORDER BY account_id;

RESET ROLE;
```

In PostgreSQL, regular views default to checking base-table access using the **view owner's** privileges per PostgreSQL mechanics, allowing a user with only view privileges to read view results without direct SELECT on the source table.

**This is an indirect access path that must be audited.** If someone later edits the view to expose `balance`, executor gains visibility into balances it previously could not see. Changing a view definition can effectively alter the data-exposure policy.

### 18.2. View security_invoker in PostgreSQL 15+

PostgreSQL offers the option:

```sql
SET ROLE lab376_owner;

CREATE VIEW lab_acl_376.v_account_labels_invoker
WITH (security_invoker = true) AS
SELECT account_id, account_label
FROM lab_acl_376.accounts;

GRANT SELECT
ON lab_acl_376.v_account_labels_invoker
TO lab376_executor;

RESET ROLE;
```

With `security_invoker = true`, underlying table access is checked against the **caller**. Because executor still lacks SELECT on `accounts`, querying the invoker view is denied even with SELECT on the view itself.

Do not assume from the word `VIEW` that it always runs as owner or always runs as invoker: inspect the view options, PostgreSQL version, and actual roles.

### 18.3. RLS Protects at the Row Level

A multi-tenant table must ensure tenant 1's role cannot read tenant 2's rows. `GRANT SELECT` on a table **does not filter tenants on its own**.

Illustrating RLS with an independent table in the lesson schema:

```sql
SET ROLE lab376_owner;

CREATE TABLE lab_acl_376.tenant_notes (
    note_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    note_text TEXT NOT NULL
);

INSERT INTO lab_acl_376.tenant_notes (tenant_id, note_text)
VALUES
    (1, 'Tenant 1 note'),
    (2, 'Tenant 2 note');

ALTER TABLE lab_acl_376.tenant_notes
ENABLE ROW LEVEL SECURITY;

CREATE POLICY read_tenant1_notes
ON lab_acl_376.tenant_notes
FOR SELECT
TO lab376_reader
USING (tenant_id = 1);

GRANT SELECT
ON lab_acl_376.tenant_notes
TO lab376_reader;

RESET ROLE;
```

Test as reader:

```sql
SET ROLE lab376_reader;

SELECT tenant_id, note_text
FROM lab_acl_376.tenant_notes
ORDER BY tenant_id;

RESET ROLE;
```

In this model, reader sees only **tenant 1's row**, even though the source table contains tenant 2's row as well.

### 18.4. RLS Does Not Replace GRANT

RLS does not grant `SELECT` on its own. A user must hold appropriate object privileges, and applicable policies then decide which rows can be seen or modified.

Key caveats:

- Table owners normally bypass RLS by default unless an option like `FORCE ROW LEVEL SECURITY` is used appropriately.
- Superusers and roles with `BYPASSRLS` have special privileges regarding RLS.
- `SECURITY DEFINER` routines or owner-rights views can alter how RLS applies compared to direct caller queries.
- A session variable such as `app.tenant_id` is only safe as a policy input if the design guarantees callers **cannot spoof the tenant identity**; never blindly trust values that an arbitrary SQL client can set.

RLS fits **row scope**, GRANT fits **operation types and objects**, and routines encapsulate **business rules**. A complete security design usually coordinates all three layers.

## 19. Privileges in Transactions, Connection Pools, and Java Applications

Database privileges must be enforced through **the right connection account**. If requests from both viewers and administrators share one all-powerful DB credential, UI-level user checks do not replace database-level controls.

### 19.1. Separate DataSources by Workload

A Java application can configure distinct connection pools:

```text
reportDataSource    → login with reader privileges
commandDataSource   → login with writer privileges
routineDataSource   → login with executor privileges
migrationDataSource → deployment login (not used at runtime)
```

Not every method needs its own database user, yet different trust levels should have clear privilege boundaries. If an app has a high-privilege pool and accidentally uses it for queries built from untrusted input, the narrow SQL permissions on other pools will not save that operation.

### 19.2. PreparedStatement Protects Values, Not GRANTs

JDBC example:

```java
String sql = """
    SELECT ticket_id, title, status
    FROM lab_acl_376.tickets
    WHERE ticket_id = ?
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setLong(1, requestedTicketId);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("title"));
        }
    }
}
```

`PreparedStatement` binds **values** rather than concatenating user strings, preventing SQL injection for data parameters. It does not grant SELECT to the connection; the query still needs an authorized role.

Conversely, a SELECT-only role does not remove the need for parameterization: SQL injection can still read unintended data **within whatever privileges the connection holds**, such as altering filters or querying other permitted tables.

### 19.3. Table/Column Names Are Not Data Parameters

You cannot use a standard `?` placeholder to bind a table name like a data value:

```sql
-- Not a valid way to bind a table name:
SELECT * FROM ? WHERE ticket_id = ?;
```

When dynamic object selection is required, use an **allowlist** of permitted table/column names, format identifiers according to DBMS rules, and avoid giving broad permissions to query builders.

### 19.4. A READ ONLY Transaction Is Not a Read-Only Account

In PostgreSQL:

```sql
BEGIN READ ONLY;
SELECT * FROM lab_acl_376.tickets;
COMMIT;
```

Transaction `READ ONLY` is a guard restricting writes in the current transaction. It **does not replace a SELECT-only role**, and an application role holding UPDATE can still write in any subsequent transaction that omits `READ ONLY`.

If the goal is to guarantee a reporting credential cannot modify data, **revoke write privileges on the role** rather than relying solely on `Connection.setReadOnly(true)` or `BEGIN READ ONLY`.

### 19.5. SET ROLE and Connection Pools

If a pool reuses long-lived sessions and the application calls:

```sql
SET ROLE lab376_owner;
```

to perform a migration or privileged task, and returns the connection to the pool without resetting, the next request may inherit the elevated role depending on session configuration. This is a severe risk.

It is much safer to **separate migration credentials from runtime pools**, manage role switches tightly, and ensure state resets upon connection return. `RESET ROLE` in learning examples does not replace full production pool hygiene.

## 20. High-Privilege Role Attributes and Escalation Paths

Certain PostgreSQL role attributes unlock very broad capabilities:

| Attribute | Why sensitive |
| --- | --- |
| `SUPERUSER` | Bypasses most database privilege checks |
| `CREATEROLE` | Can administer roles within granted scope |
| `CREATEDB` | Can create databases |
| `BYPASSRLS` | Bypasses Row-Level Security |
| `REPLICATION` | Accesses replication features |
| Membership allowing `SET ROLE` to owner | Can assume object-management privileges of owner |
| `CREATE` in schemas trusted by `SECURITY DEFINER` | Can affect object lookup if routines are unprotected |

Never make an app login a `SUPERUSER` just to fix a `permission denied` error.

### 20.1. NOLOGIN Owner Is a Useful Boundary

In the demo, `lab376_owner` has no LOGIN. Operations accounts only assume owner through authorized deployment paths; runtime roles are not members of owner.

This clarifies who holds DDL authority. Still, `NOLOGIN` alone does not secure objects if owner membership is granted too broadly or a `SECURITY DEFINER` function is flawed.

### 20.2. Membership Is a Grant With Real Impact

A deployment setup might write:

```sql
-- Hypothetical login name, not part of the sandbox set:
GRANT lab376_reader TO reporting_login;
```

Account `reporting_login` can receive group privileges according to the PostgreSQL version's membership rules. When auditing, inspect parent-child role relationships, `INHERIT`, `SET`, and `ADMIN` per version—not just table GRANT statements.

## 21. Checking Effective Privileges in PostgreSQL

### 21.1. Check Table Privileges

```sql
SELECT
    r.role_name,
    has_table_privilege(
        r.role_name, 'lab_acl_376.tickets', 'SELECT'
    ) AS can_select_tickets,
    has_table_privilege(
        r.role_name, 'lab_acl_376.tickets', 'INSERT'
    ) AS can_insert_tickets,
    has_table_privilege(
        r.role_name, 'lab_acl_376.accounts', 'UPDATE'
    ) AS can_update_accounts
FROM (
    VALUES
        ('lab376_reader'),
        ('lab376_writer'),
        ('lab376_executor')
) AS r(role_name)
ORDER BY r.role_name;
```

Expected output assuming only the example grants were applied:

| Role | SELECT tickets | INSERT tickets | UPDATE accounts |
| --- | --- | --- | --- |
| Reader | true | false | false |
| Writer | true | true | false |
| Executor | false | false | false |

`has_table_privilege` checks table-level privileges, yet a SQL query can still fail due to missing schema `USAGE`, column privileges, RLS, CHECK constraints, triggers, or transaction mode.

### 21.2. Check Schema Privileges

```sql
SELECT
    has_schema_privilege(
        'lab376_reader', 'lab_acl_376', 'USAGE'
    ) AS reader_can_resolve_schema,
    has_schema_privilege(
        'lab376_writer', 'lab_acl_376', 'CREATE'
    ) AS writer_can_create_objects;
```

Expected: `true`, `false`.

### 21.3. Check Function Execution Privileges

```sql
SELECT
    has_function_privilege(
        'lab376_executor',
        'lab_acl_376.transfer_funds(bigint,bigint,numeric)',
        'EXECUTE'
    ) AS executor_can_transfer,
    has_function_privilege(
        'lab376_reader',
        'lab_acl_376.transfer_funds(bigint,bigint,numeric)',
        'EXECUTE'
    ) AS reader_can_transfer;
```

Expected: `true`, `false`.

When checking overloaded procedures or functions, identify the exact **routine and signature**. Never draw conclusions from a bare routine name if the schema holds multiple overloads with different parameter types.

### 21.4. Useful Meta-Commands in psql

```text
\du                 -- Roles and role attributes
\dp lab_acl_376.*   -- Privileges on relations
\dn+ lab_acl_376    -- Schema and privilege info
\df+ lab_acl_376.*  -- Routines
\ddp                -- Default privileges
```

These are **psql-specific commands**, not SQL you can send verbatim over JDBC. For automation, query the corresponding system catalogs such as `pg_roles`, `pg_class`, `pg_namespace`, `pg_proc`, `pg_default_acl`, or built-in privilege functions.

### 21.5. Permission Denied Differs From Constraint Violation

A role with `INSERT` on `tickets` can still be rejected due to:

- Missing `title`, violating `NOT NULL`.
- `status` outside `('open', 'done')`, violating `CHECK`.
- Duplicate key.
- RLS rejecting the new row.
- A business trigger raising an error.
- The transaction being `READ ONLY`.

Not every database error calls for another `GRANT`. Classify the exact error before expanding privileges.

## 22. Operations Workflow and Privilege Lifecycle

A secure privilege model needs clear ownership and regular audit processes.

### 22.1. Before Deploying an Application to a New Environment

Determine:

1. The application's LOGIN accounts and group roles.
2. The DDL deployment account.
3. Which tables/views each group needs to read.
4. Which tables and columns each group needs to modify.
5. Which routines are permitted to be invoked.
6. Required schema, database, and sequence privileges.
7. Default privileges for future objects.
8. Grants from PUBLIC and role memberships.
9. RLS and access paths via views/`SECURITY DEFINER`.
10. How to verify using **real credentials**.

### 22.2. When an Application Role Changes

If reporting should no longer see balances, do not just run `REVOKE SELECT ON accounts`—also check whether:

- Any other view exposes balances.
- Any definer routine exposes balances.
- Reporting still receives SELECT through another group role.
- Data is cached or exported in dashboards, files, or caches.

REVOKE protects future access within its executed scope; **it does not erase copies of data already extracted from the database**.

### 22.3. Compromised Credentials

Response typically requires rotating/disabling credentials, terminating untrusted sessions, auditing activity, assessing data read and write impacts, recovering as needed, and reviewing overly broad privileges.

Never hardcode DDL account passwords in source code or logs. The demo uses `NOLOGIN` roles and contains no real secrets; production must use proper authentication and secret management.

### 22.4. Auditing GRANT, REVOKE, and Routine Definition Changes

Do not log only DML statements. A change like:

```sql
GRANT EXECUTE
ON FUNCTION lab_acl_376.transfer_funds(BIGINT, BIGINT, NUMERIC)
TO another_role;
```

expands who can transfer funds. Likewise, altering a `SECURITY DEFINER` function's definition while leaving EXECUTE grants unchanged can **expand the capabilities** of every existing caller.

Therefore, migration reviews should inspect GRANT/REVOKE, OWNER, schema CREATE, `search_path`, and routine bodies alongside DDL, rather than treating them as non-security details.

## 23. Differences Between PostgreSQL and Other DBMSs

Least-privilege thinking applies universally, though how principals, schemas, routines, and DDL privileges are structured varies.

| DBMS | Read and write authorization | DDL and routines |
| --- | --- | --- |
| PostgreSQL | Roles, `GRANT SELECT/INSERT/UPDATE/DELETE` on tables/columns; schema `USAGE` | Owner/schema `CREATE`; `EXECUTE` on function/procedure; `SECURITY DEFINER`/`INVOKER` |
| MySQL | User/host; GRANT at database, table, column levels | DDL privileges; EXECUTE on routines; `SQL SECURITY DEFINER/INVOKER` |
| SQL Server | Login/user/role; `GRANT` on object, schema, or database | `ALTER`/`CONTROL` and ownership; `GRANT EXECUTE`; `EXECUTE AS` and ownership chaining |
| Oracle | System privileges and object privileges | Schema/system rights; EXECUTE, `AUTHID DEFINER/CURRENT_USER` |
| SQLite | No SQL role/GRANT system equivalent to PostgreSQL | File/app permissions; no equivalent server-side stored routine model |

### 23.1. MySQL

**Structural example**—accounts must exist and have authentication configured first:

```sql
-- Run on MySQL only, not PostgreSQL.
GRANT SELECT
ON appdb.tickets
TO 'app_reader'@'localhost';

GRANT INSERT, UPDATE
ON appdb.tickets
TO 'app_writer'@'localhost';

GRANT EXECUTE
ON PROCEDURE appdb.close_ticket
TO 'app_executor'@'localhost';
```

MySQL stored programs can use `SQL SECURITY DEFINER` or `INVOKER` depending on routine type. Never port PostgreSQL's owner roles, `SET ROLE`, default privileges, and `search_path` idioms verbatim to MySQL.

### 23.2. SQL Server

T-SQL example:

```sql
-- SQL Server, assuming database principals already exist.
GRANT SELECT ON OBJECT::dbo.tickets TO report_reader;
GRANT INSERT, UPDATE ON OBJECT::dbo.tickets TO ticket_writer;
GRANT EXECUTE ON OBJECT::dbo.CloseTicket TO routine_executor;
```

SQL Server has **ownership chaining**, `EXECUTE AS`, and module signing for module-scoped permission execution. DDL privileges use `ALTER`/`CONTROL` and SQL Server ownership semantics, which cannot be inferred purely from PostgreSQL owner rules.

### 23.3. Oracle Database

Example:

```sql
-- Oracle, assuming users/schemas and objects already exist.
GRANT SELECT ON app_owner.tickets TO report_reader;
GRANT INSERT, UPDATE ON app_owner.tickets TO ticket_writer;
GRANT EXECUTE ON app_owner.transfer_funds TO routine_executor;
```

Oracle PL/SQL supports `AUTHID DEFINER` and `AUTHID CURRENT_USER`. In certain definer-rights named PL/SQL contexts, privileges granted via roles do not work the same way as **direct grants** to the routine owner; test on real Oracle instances.

### 23.4. SQLite

SQLite does not support server roles or SQL `GRANT`/`REVOKE` like PostgreSQL. Access protection relies primarily on OS/file permissions, connection open modes, and application-layer authorization. `PRAGMA query_only` is not a full replacement for a server-side database ACL system.

**When migrating DBMSs, verify permission semantics—do not just translate syntax.**

## 24. Common Authorization Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Running the app as superuser | SQL injection can escalate to full DB control | Minimal runtime role |
| Using owner/migration login for normal requests | Can ALTER/DROP tables or alter routines | Separate DDL and runtime accounts |
| Running `GRANT ALL ON ALL TABLES` to fix one error | Opens DELETE/TRUNCATE and unneeded rights | Identify the exact missing object and privilege |
| Granting table SELECT while forgetting schema USAGE | Query denied due to namespace access | Grant USAGE on the exact schema |
| Granting INSERT on SERIAL while forgetting sequence | `nextval` is denied | Grant USAGE on the exact sequence |
| Granting table-wide SELECT instead of two columns | Exposes sensitive emails/notes | Column privileges or an appropriate view |
| Auditing only direct grants | Misses PUBLIC/membership privileges | Check effective privileges |
| Giving app owner membership for convenient migrations | App has a DDL escalation path | Separate deploy role |
| Granting EXECUTE on all functions | Allows calling unapproved routines | Grant by exact signature needed |
| Forgetting default EXECUTE for PUBLIC | New functions callable unexpectedly | REVOKE in transaction and configure default privileges |
| Assuming EXECUTE always grants internal table access | INVOKER functions still need base privileges | Understand routine execution mode |
| `SECURITY DEFINER` using untrusted `search_path` | Spoofed objects can run with definer rights | Trusted schema, schema-qualify names |
| `SECURITY DEFINER` concatenating input in dynamic SQL | Opens arbitrary table read/write | Allowlist, quote identifiers, bind values |
| Function accepts any `account_id` without ownership check | Caller abuses app privileges | Business authorization inside routine |
| Assuming `GRANT SELECT` isolates tenants | Users can read all granted rows | Appropriate RLS/authorization |
| Ignoring indirect reads via views/routines | Data visible despite lacking base-table SELECT | Audit data APIs and definer ownership |
| Using `BEGIN READ ONLY` instead of a read-only role | Subsequent requests can still write | Revoke DML on the credential |
| Forgetting to reset `SET ROLE` in connection pool | Next request inherits elevated role | Reset sessions, separate pools |
| Treating a CHECK failure as a missing GRANT | Expanding privileges does not fix invalid data | Classify errors accurately |
| Not reviewing default privileges alongside migrations | New tables/routines open unintended access | Review GRANTs and defaults on deploy |

### 24.1. Do Not Treat Table Privileges as the Entire Security Model

A role lacking table SELECT that holds EXECUTE on a data-returning definer routine can still read via the routine. A user with table SELECT whose RLS restricts them to one tenant will not see every row. Therefore, inspect **actual SQL statements and all access paths**, not just GRANT scripts.

### 24.2. Never Use Higher Privileges to Bypass Business Rules

`CHECK`, `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, and triggers can reject statements even when a role holds INSERT/UPDATE. Granting superuser to "fix the error" increases risk without addressing the root cause.

## 25. Practice Exercises With Solutions

Exercises use the roles and objects in schema `lab_acl_376` created in sections 4–18, unless stated as hypothetical. For intentionally failing statements, if inside an explicit PostgreSQL transaction, recover with `ROLLBACK`/savepoint before running the next statement.

### Exercise 1 — Read Privileges

A group only needs to view tickets. What primary privileges are needed?

**Solution:** Database connection and appropriate schema USAGE, plus `SELECT ON tickets`. No INSERT/UPDATE/DELETE or DDL is needed.

### Exercise 2 — Write Privileges

A group inserts tickets and updates status, without deleting. What should be granted?

**Solution:** `INSERT`, `UPDATE`, and whatever `SELECT` privileges are needed for WHERE/RETURNING on `tickets`; do not grant DELETE, TRUNCATE, or owner.

### Exercise 3 — DDL Privileges

An app only holds `GRANT ALL PRIVILEGES ON TABLE tickets`. Can it definitely ALTER/DROP the table?

**Solution:** No. PostgreSQL separates table privileges from ownership/DDL rights.

### Exercise 4 — Routine Executor

Why can `lab376_executor` transfer funds yet cannot directly UPDATE `accounts`?

**Solution:** It holds EXECUTE on the `SECURITY DEFINER` function `transfer_funds`. SQL inside executes with the owner's privileges; executor has no direct table UPDATE privilege.

### Exercise 5 — Schema Usage

What error can happen if a role has SELECT on `tickets` but lacks schema USAGE?

**Solution:** Insufficient privileges to access objects in the namespace; appropriate schema USAGE must be granted.

### Exercise 6 — Column Privileges

Write the command allowing reader to read only `contact_id` and `display_name`.

**Solution:**

```sql
GRANT SELECT (contact_id, display_name)
ON lab_acl_376.customer_contacts
TO lab376_reader;
```

### Exercise 7 — SELECT *

If reader only holds SELECT on two columns of contacts, will `SELECT *` succeed?

**Solution:** No, because `*` includes ungranted `email` and `internal_note`.

### Exercise 8 — WHERE Requires Read Access

A role only holds `UPDATE(status)`, yet its UPDATE uses `WHERE ticket_id`. What may be missing?

**Solution:** It may lack SELECT on `ticket_id` in the condition, or on columns listed in `RETURNING`.

### Exercise 9 — SERIAL

Writer has INSERT on `legacy_jobs` but hits a sequence error. What should be granted?

**Solution:**

```sql
GRANT USAGE
ON SEQUENCE lab_acl_376.legacy_jobs_job_id_seq
TO lab376_writer;
```

### Exercise 10 — Identity and SERIAL

Can you assert that every `GENERATED ALWAYS AS IDENTITY` column requires sequence `USAGE` just like `SERIAL`?

**Solution:** No. Identity columns and default `nextval` differ in privilege handling; check the actual DBMS and column type.

### Exercise 11 — DELETE and TRUNCATE

Does DELETE on a table automatically allow TRUNCATE?

**Solution:** No. PostgreSQL treats `TRUNCATE` as a separate privilege.

### Exercise 12 — CREATE and ALTER

Does `CREATE ON SCHEMA` allow altering another owner's table?

**Solution:** No. Object-creation privilege and ownership of existing objects are two separate scopes.

### Exercise 13 — Function EXECUTE

Write the exact GRANT for `transfer_funds`.

**Solution:**

```sql
GRANT EXECUTE
ON FUNCTION lab_acl_376.transfer_funds(BIGINT, BIGINT, NUMERIC)
TO lab376_executor;
```

### Exercise 14 — Procedure EXECUTE

Write the GRANT for `close_ticket`.

**Solution:**

```sql
GRANT EXECUTE
ON PROCEDURE lab_acl_376.close_ticket(BIGINT)
TO lab376_executor;
```

### Exercise 15 — Overloads

Why does the signature matter in `GRANT ... ON FUNCTION`?

**Solution:** Multiple functions can share a name with different parameter type lists; you must grant only the exact routine intended, rather than widening all overloads.

### Exercise 16 — PUBLIC

A new function might be executable by `PUBLIC`. How do you prevent that?

**Solution:** Run `REVOKE ... FROM PUBLIC` inside the same transaction that creates the function and `GRANT EXECUTE` only to approved groups; or configure default privileges for the appropriate owner/scope.

### Exercise 17 — REVOKE by Path

An account has direct SELECT revoked, yet still belongs to a group with SELECT. Can it continue reading?

**Solution:** Yes, through the inherited or `SET`-eligible membership path. Check effective privileges, not just direct GRANTs.

### Exercise 18 — Future Tables

Does `GRANT SELECT ON ALL TABLES IN SCHEMA ...` automatically grant SELECT on a table created next month?

**Solution:** No. It applies to existing tables; use `ALTER DEFAULT PRIVILEGES` for a future-object policy.

### Exercise 19 — Are Default Privileges Retroactive?

Do tables created before `ALTER DEFAULT PRIVILEGES` automatically receive the new privileges?

**Solution:** No. You must run separate GRANTs to update older tables.

### Exercise 20 — Object-Creating Role

An account is a member of `lab376_owner` yet creates a table under a different `current_role`. Will default privileges `FOR ROLE lab376_owner` definitely apply?

**Solution:** No. You must check the role **actually creating the object**, not just memberships.

### Exercise 21 — SECURITY INVOKER

Executor holds EXECUTE on `count_open_tickets` without SELECT on `tickets`. What happens when called?

**Solution:** It is denied when the invoker function attempts to read `tickets` with executor's privileges.

### Exercise 22 — SECURITY DEFINER

Can a definer function let a caller perform actions despite lacking direct table privileges?

**Solution:** Yes, if the function owner holds the privileges and the function permits it. That is why body, inputs/outputs, and owner rights must be audited.

### Exercise 23 — search_path

Why should `SECURITY DEFINER` use a trusted `search_path` and schema-qualified table names?

**Solution:** To prevent object names from being spoofed by another role on the search path, which could execute unintended SQL with definer privileges.

### Exercise 24 — Dynamic SQL

Is using `format('%I', user_table)` without an allowlist completely safe?

**Solution:** No. Proper syntax quoting does not stop a caller from requesting a valid table they should not be allowed to read through the privileged function. Allowlists and authorization are still needed.

### Exercise 25 — Per-Account Business Authorization

Executor holds EXECUTE on `transfer_funds`; does this prove the end user owns the source account?

**Solution:** No. The sample function treats executor as a trusted service; production requires verifying per-account ownership and caller identity.

### Exercise 26 — Regular View

Executor holds SELECT on view `v_account_labels` without SELECT on `accounts`. Can it view labels through the view?

**Solution:** Yes, under PostgreSQL's default owner-based view model when view privileges are granted and the view owner holds base-table access.

### Exercise 27 — Invoker View

A view uses `security_invoker = true`. Executor holds only SELECT on the view, not SELECT on `accounts`. Can an error occur?

**Solution:** Yes, because base-table privileges are checked against the caller.

### Exercise 28 — RLS

Reader has SELECT on `tenant_notes`, but an RLS policy enforces `tenant_id = 1`. What is the result?

**Solution:** Only tenant 1's row is visible in the example model; tenant 2 is hidden automatically.

### Exercise 29 — SET ROLE and Pools

A request runs `SET ROLE owner` and fails to reset before returning the connection to the pool. What is the risk?

**Solution:** Subsequent requests may receive unintended elevated privileges. Separate migration and runtime credentials, and reset roles/sessions reliably.

### Exercise 30 — READ ONLY Transaction

An account has UPDATE privileges but currently runs `BEGIN READ ONLY`. Has it become a permanently read-only user?

**Solution:** No. `READ ONLY` is a transaction mode and does not change the role's GRANTs.

### Exercise 31 — Constraint or Permission?

Writer has INSERT on `tickets` yet submits `status = 'deleted'`, while CHECK allows only `'open'`/`'done'`. Should you add another GRANT?

**Solution:** No. That is a CHECK constraint violation requiring valid input or a business-policy change.

### Exercise 32 — MySQL/SQL Server/Oracle/SQLite

Can you copy PostgreSQL's `GRANT EXECUTE ON FUNCTION ...` verbatim to every DBMS?

**Solution:** No. Each engine has different syntax, principal/ownership models, and routine security; SQLite has no server-side GRANT system at all.

## 26. Checklist for Implementing Secure SQL Privileges

Before granting permissions to a service or deploying a new schema, answer the questions below.

### 26.1. Identity and Connection Scope

1. **Which role actually logs in?** Distinguish LOGIN accounts from NOLOGIN groups/owners.
2. **Who creates tables and functions?** Check `current_user` during migrations, not just the login name.
3. **Does the application run as owner or superuser?** If so, redesign runtime privilege paths.
4. **Does the role have required database `CONNECT` and schema `USAGE`?** Both differ from table SELECT.
5. **Does any role membership allow `SET ROLE` to owner?** Check `INHERIT`/`SET`/`ADMIN` per version.
6. **Are there grants to `PUBLIC`?** Especially routine EXECUTE and public schemas.
7. **Are credentials stored, rotated, and controlled per environment?** Never hardcode secrets.

### 26.2. Read and Write Privileges

8. **Does reader only SELECT approved tables/views?**
9. **Should any columns be hidden?** Consider column privileges or properly designed views.
10. **Is row-level tenant isolation needed?** Check Row-Level Security and bypass paths.
11. **Which of INSERT, UPDATE, DELETE, or TRUNCATE does writer truly need?** Never bundle all four just because it is a "writer."
12. **Do UPDATE/INSERT RETURNING require SELECT on referenced columns?**
13. **Do SERIAL tables need USAGE on their sequences?** Check the ID-generation mechanism.
14. **Are there unneeded REFERENCES/TRIGGER privileges?**
15. **Was a role rejected due to missing privilege or CHECK/FK/UNIQUE/RLS/trigger?** Classify the error before adding GRANTs.

### 26.3. DDL and Routines

16. **Are DDL privileges separated from app runtime?** Owner/migration roles must not serve regular requests.
17. **Is `GRANT CREATE ON SCHEMA` genuinely needed?** Never open schemas trusted by `SECURITY DEFINER` to less-trusted roles.
18. **Which functions/procedures have EXECUTE?** Grant by signature; avoid `ALL FUNCTIONS` unless justified.
19. **Does the routine run INVOKER or DEFINER?** Audit underlying table privileges.
20. **Does `SECURITY DEFINER` use a narrowly scoped owner?** Avoid superuser if one table suffices.
21. **Is `search_path` pinned and are schemas trusted?**
22. **Does the routine use dynamic SQL or return sensitive output?** Use identifier allowlists, bind values, and business authorization.
23. **Can the routine act on accounts/tenants the caller does not own?** Build dedicated checks.
24. **Do new functions default to PUBLIC EXECUTE?** Put REVOKE/GRANT in the same transaction.
25. **Is a `SECURITY DEFINER` procedure trying to COMMIT/ROLLBACK?** Understand PostgreSQL's transaction-control limits.

### 26.4. Operations and Verification

26. **Do default privileges match the object-creating role?** Do not assume they apply across all group members.
27. **Did a broad `ALL TABLES` grant accidentally expose new tables/columns?**
28. **Do views use owner or `security_invoker` rights?** Consider interactions with RLS.
29. **Have tests run under the real role or credential?** Do not rely solely on reading migration scripts.
30. **Have expected-to-fail operations been tested?** E.g., UPDATE `accounts` from executor, ALTER `tickets` from writer.
31. **Does the pool reset transaction state, `SET ROLE`, and session settings?**
32. **Are GRANT/REVOKE changes and routine bodies reviewed/audited?**
33. **Is there a plan to revoke privileges and disable credentials when personnel or services change?**
34. **Did you verify against the exact DBMS and version?** Identically named privilege concepts can have different semantics.

A solid permission model does more than let valid statements succeed; it must **prove unauthorized operations are rejected**, even when sent directly over a SQL connection rather than merely hidden in the application UI.

## 27. Cleaning Up the Practice Lab

Sample objects live in schema `lab_acl_376`, and roles start with `lab376_`. **Only clean up in a dedicated sandbox database** after confirming no other data or application uses these names.

### 27.1. Return to Admin Role

```sql
RESET ROLE;
```

If inside a failed transaction, issue `ROLLBACK` or recover the transaction first.

### 27.2. Drop the Sample Schema

```sql
DROP SCHEMA lab_acl_376 CASCADE;
```

**WARNING:** `CASCADE` deletes all dependent objects in the schema. Only run when the schema was created strictly for this lesson and holds no data outside learning scope.

### 27.3. Drop Sample Roles If No Dependencies Remain

After dropping the schema and confirming no other grants, default privileges, or dependencies from the lab remain, the admin role can drop the lesson roles:

```sql
DROP ROLE lab376_executor;
DROP ROLE lab376_writer;
DROP ROLE lab376_reader;
DROP ROLE lab376_owner;
```

If you tested `ALTER DEFAULT PRIVILEGES`, created objects in other schemas, granted memberships, or issued extra grants, dropping roles may be blocked by remaining dependencies. **Never run `REASSIGN OWNED`/`DROP OWNED` broadly on a real database just to force dropping a role**; inspect dependencies and object scopes deliberately.

In multi-database instances, PostgreSQL roles are cluster-wide, so check objects and privileges in other databases before dropping a role. These examples target a fresh sandbox to avoid that risk.

## 28. Summary

**SQL privilege separation** is more than dividing users into "read" and "write." A secure system clearly separates four access paths:

- **Read:** `SELECT` on exact tables/views/columns, paired with schema `USAGE` and RLS policies where applicable.
- **Write:** `INSERT`/`UPDATE`/`DELETE` on exact objects, without bulk-wipe or structural-change rights unless required.
- **Structural change:** creation/ownership rights and migration roles dedicated to deployments, never mixed with runtime app credentials.
- **Routine execution:** `EXECUTE` on approved functions/procedures, distinguishing `SECURITY INVOKER` from `SECURITY DEFINER` and hardening every elevated privilege path.

In PostgreSQL, `GRANT`/`REVOKE` on tables, schemas, sequences, and routines are distinct layers; owners, PUBLIC, memberships, and default privileges can open access paths not immediately obvious from direct grants alone.

Designing with **least privilege** means granting just enough for the business workload to run while testing statements that **must fail**. That boundary is only trustworthy when DDL is separated from runtime, privileged routines expose narrow audited APIs, tenant/column isolation is enforced, connections are managed cleanly, and every permission change goes through verification.
