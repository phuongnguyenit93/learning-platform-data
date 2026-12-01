# GRANT, REVOKE, and Object-Level Privilege Scope

## 1. Why Can a Valid Query Still Be Denied?

Suppose a system has an orders table:

```sql
SELECT order_id, total_amount
FROM sales.orders;
```

An administrative account runs it successfully, while the application account receives an error like:

```text
permission denied for schema sales
```

or:

```text
permission denied for table orders
```

This is not necessarily a syntax error. **Data access permissions** are part of secure SQL design.

A typical system has different user groups:

- **Reporting staff:** read paid orders, cannot modify orders.
- **Status update service:** change `order_status` per business logic, cannot modify `total_amount`.
- **Order creation service:** insert orders, cannot `TRUNCATE` the whole table.
- **Schema administrator:** create or alter objects.
- **Audit team:** read designated data/system tables, with no write permissions.

If every group logs in as the table owner or receives `GRANT ALL`, a single mistaken SQL statement can cause severe damage.

This lesson explains how to use **`GRANT` and `REVOKE`** to model those privileges, focusing on **object-level privilege scope**.

The primary runnable examples use **PostgreSQL**. The later sections compare MySQL, SQL Server, Oracle, and SQLite, because their syntax, role models, and privilege mechanics are not identical.

**First key takeaway:** Having privileges on one table does not mean having privileges across the entire database; having access to a schema does not mean being able to read every table; and `REVOKE` on one grant path does not necessarily remove access if another path remains.

---

## 2. What Questions Do GRANT and REVOKE Answer?

### 2.1. GRANT: Granting a Specific Privilege

General form:

```sql
GRANT privilege
ON object
TO principal;
```

PostgreSQL example:

```sql
GRANT SELECT
ON TABLE sales.orders
TO report_reader;
```

This statement grants the `report_reader` role the `SELECT` privilege on the `sales.orders` table object.

### 2.2. REVOKE: Withdrawing a Granted Privilege

General form:

```sql
REVOKE privilege
ON object
FROM principal;
```

Example:

```sql
REVOKE SELECT
ON TABLE sales.orders
FROM report_reader;
```

This statement revokes a grant within the specified scope. It **does not guarantee** the user loses read access if privileges remain via another role, `PUBLIC`, ownership, or special DBMS mechanisms.

### 2.3. Three Components of a Privilege

| Component | Question | Example |
| --- | --- | --- |
| **Principal** | Who is allowed? | Role `report_reader` |
| **Privilege** | What can they do? | `SELECT`, `UPDATE`, `EXECUTE` |
| **Securable/object** | On which object? | Table `sales.orders` |

A complete authorization policy may also involve **column scope**, **role inheritance paths**, **delegation rights**, **row-level security**, and **application conditions**.

### 2.4. A Privilege Is a Capability, Not an Obligation

`GRANT DELETE ON orders` allows performing a delete when other conditions permit. It does not automatically execute DELETE.

Conversely, once granted, a buggy program can still send a dangerous DELETE statement. Therefore, **granting true least privilege** is just as important as validating SQL in the application.

---

## 3. Distinguishing Users, Roles, Owners, and PUBLIC

These terms are related but not identical.

### 3.1. Users and Roles in PostgreSQL

PostgreSQL uses a unified **role** system.

- A role with the `LOGIN` attribute can serve as a login account if authentication is configured.
- A `NOLOGIN` role is commonly used as a permission group.
- A role can be a member of another role.
- A role can own database objects.

Example:

```sql
CREATE ROLE lesson_acl_readers NOLOGIN;
CREATE ROLE lesson_acl_status_editors NOLOGIN;
CREATE ROLE lesson_acl_demo_login LOGIN;
```

These statements require an account with **appropriate role-creation privileges**. The role `lesson_acl_demo_login` has not been given a password; real login must be securely configured using the environment's authentication mechanism.

### 3.2. Owner Is the Object Owner

The creator of a table usually becomes its owner, unless another object-creation mechanism or ownership transfer is used.

An owner has management capabilities per DBMS rules and should not be treated merely as an ordinary grantee.

For example, altering a table definition, dropping a table, or managing grants is generally a matter of **ownership/administrative privilege**, not just `SELECT`.

### 3.3. PUBLIC in PostgreSQL

`PUBLIC` is an implicit group representing **all roles** within PostgreSQL's scope. It is **not** a user you create for logging in.

Example:

```sql
GRANT SELECT
ON TABLE sales.public_catalog
TO PUBLIC;
```

allows any role meeting the remaining access conditions to read that table, including roles created later.

**Do not use `PUBLIC` to mean "the reporting group."** If only the reporting group should read it, create a dedicated role.

### 3.4. NOLOGIN Roles Can Still Receive Privileges

```sql
GRANT SELECT
ON TABLE sales.orders
TO lesson_acl_readers;
```

The `lesson_acl_readers` role does not need to log in directly. An application account can receive the privileges through membership according to PostgreSQL rules.

---

## 4. Object Scope: A Privilege Applies Where It Is Granted

In PostgreSQL, different object types have their own privileges.

| Object | Common privileges | Illustrative meaning |
| --- | --- | --- |
| **Database** | `CONNECT`, `CREATE`, `TEMPORARY` | Connect to database, create schemas, or create temporary objects under conditions |
| **Schema** | `USAGE`, `CREATE` | Look up/access objects via schema, create objects in schema |
| **Table** | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER` | Read/write/use table per privilege |
| **View** | Usually `SELECT`, plus DML privileges if supported by view | Read view results; does not automatically allow reading base tables |
| **Sequence** | `USAGE`, `SELECT`, `UPDATE` | Use/read/modify sequence state per PostgreSQL rules |
| **Function** | `EXECUTE` | Call function |
| **Procedure** | `EXECUTE` | Call procedure |
| **Type/domain** | `USAGE` | Use type per DBMS rules |
| **Another schema/table** | Privileges on that specific object | Not automatically granted merely by being in the same database |

The list above shows representative privileges, not an exhaustive table for all PostgreSQL versions.

### 4.1. Database Privilege Does Not Mean Table Privilege

```sql
GRANT CONNECT
ON DATABASE shop_db
TO report_reader;
```

only satisfies part of the database connection requirement. It **does not automatically grant** `SELECT` on table `sales.orders`.

### 4.2. Schema Privilege Does Not Mean Table Privilege

```sql
GRANT USAGE
ON SCHEMA sales
TO report_reader;
```

allows the role to access object names in the schema per privilege rules, but **does not automatically grant SELECT on every table in sales**.

### 4.3. Having Table Privilege Without Schema USAGE

```sql
GRANT SELECT
ON TABLE sales.orders
TO report_reader;
```

if the role does not yet have `USAGE` on `sales`, the query:

```sql
SELECT * FROM sales.orders;
```

can still be denied at the schema access step.

**Both privilege layers must be evaluated together**, alongside database connection privileges and any remaining conditions.

---

## 5. Chain of Conditions to Read a PostgreSQL Table

An application reading `sales.orders` typically requires these layers:

```text
Can the account connect to the database?
             │
             ▼
Does it have CONNECT or an equivalent path?
             │
             ▼
Does it have USAGE on schema sales?
             │
             ▼
Does it have SELECT on the table/columns to read?
             │
             ▼
Are any RLS policies or security mechanisms filtering rows?
             │
             ▼
Query runs in the current transaction and context
```

### 5.1. Do Not Confuse Privileges With Authentication

- **Authentication:** who is the user, did login succeed?
- **Authorization:** is the authenticated principal allowed to perform this operation?

`GRANT CONNECT` does not create a password, issue a token, or alter PostgreSQL's authentication configuration.

### 5.2. Not All of These Layers Fit in One GRANT

A real-world question:

> "I already ran GRANT SELECT, why does the application still report permission denied?"

Possible reasons:

- Missing schema `USAGE`.
- Granted privilege to the wrong role.
- Login role does not inherit/activate membership under the version and configuration.
- Application connected to a different database.
- Same-named object in a different schema.
- Referenced function, sequence, or auxiliary object has its own privileges.
- RLS hides the rows the application expects.
- The error actually occurs inside a dependent function, trigger, or view.

Read **the exact error message and connection context** before widening privileges arbitrarily.

---

## 6. PostgreSQL Practice Dataset

All primary examples use schema `lesson_acl` to avoid colliding with real application tables.

> Run only on a **learning database**. Creating roles, changing grants, and testing privileges may require an owner or administrative account. Do not deploy demo roles to production without an approval process.

### 6.1. Create a Dedicated Schema

```sql
CREATE SCHEMA lesson_acl;
```

The schema creator needs appropriate privileges; typically the executing account becomes the owner.

### 6.2. Customers Table

```sql
CREATE TABLE lesson_acl.customers (
    customer_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);
```

`email` is an example of data that should not automatically be exposed to every reporting group.

### 6.3. Orders Table

```sql
CREATE TABLE lesson_acl.orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lesson_acl.customers(customer_id),
    order_status TEXT NOT NULL
        CHECK (order_status IN ('NEW','PAID','CANCELLED')),
    total_amount NUMERIC(12,2) NOT NULL
        CHECK (total_amount >= 0)
);
```

### 6.4. Load Sample Data

```sql
INSERT INTO lesson_acl.customers
    (customer_id, full_name, email)
VALUES
    (1, 'An',   'an@example.invalid'),
    (2, 'Binh', 'binh@example.invalid'),
    (3, 'Chi',  'chi@example.invalid');

INSERT INTO lesson_acl.orders
    (order_id, customer_id, order_status, total_amount)
VALUES
    (101, 1, 'PAID',      200.00),
    (102, 1, 'NEW',       100.00),
    (103, 2, 'PAID',      300.00),
    (104, 2, 'CANCELLED',  50.00),
    (105, 3, 'PAID',       90.00);
```

Orders table:

| order_id | customer_id | order_status | total_amount |
| ---: | ---: | --- | ---: |
| 101 | 1 | PAID | 200 |
| 102 | 1 | NEW | 100 |
| 103 | 2 | PAID | 300 |
| 104 | 2 | CANCELLED | 50 |
| 105 | 3 | PAID | 90 |

There are **5 orders**, of which **3 are PAID orders**. The total amount of PAID orders is **590**.

### 6.5. Create a Reporting View

```sql
CREATE VIEW lesson_acl.v_paid_orders AS
SELECT
    o.order_id,
    o.customer_id,
    o.total_amount
FROM lesson_acl.orders AS o
WHERE o.order_status = 'PAID';
```

The view exposes **three columns**, omits `order_status`, and does not read `customers`. It returns only PAID orders:

| order_id | customer_id | total_amount |
| ---: | ---: | ---: |
| 101 | 1 | 200 |
| 103 | 2 | 300 |
| 105 | 3 | 90 |

Views help build a **restricted read interface**. However, column/row hiding still depends on the DBMS's view security configuration, ownership, and RLS; do not treat every view as an absolute security boundary in all scenarios.

---

## 7. Create Permission Groups and Demo Accounts

In an environment with appropriate role-creation privileges:

```sql
CREATE ROLE lesson_acl_readers NOLOGIN;

CREATE ROLE lesson_acl_status_editors NOLOGIN;

CREATE ROLE lesson_acl_demo_login LOGIN;
```

Never create passwords by embedding production secrets into a script committed to Git.

### 7.1. Group Roles and Login Roles Have Different Responsibilities

`lesson_acl_readers` represents the **report-reading permission set**.

`lesson_acl_status_editors` represents the **order-status-updating permission set**.

`lesson_acl_demo_login` represents an account that can log in once authentication is configured. It does not need direct business privileges yet.

### 7.2. Assign the Account to a Group

```sql
GRANT lesson_acl_readers
TO lesson_acl_demo_login;
```

This is a **GRANT role membership**, not a GRANT SELECT on a table.

Whether the member role automatically uses privileges or can `SET ROLE` depends on membership options like `INHERIT` and `SET` in supported PostgreSQL versions, along with role attributes and configuration.

### 7.3. Why Use Permission Groups?

When there are 200 reporting accounts, we can:

1. Grant privileges to the `lesson_acl_readers` group.
2. Assign all 200 accounts as members of the group.
3. Update the group policy centrally.

There is no need to repeat every `GRANT SELECT` for each individual account.

### 7.4. Membership Does Not Automatically Grant Group Management

Being allowed to use another role's privileges does not necessarily allow **granting that role to others**. Membership management is a separate capability, typically involving `ADMIN OPTION` or administrative privileges.

---

## 8. Grant USAGE on Schema Before Accessing Objects

```sql
GRANT USAGE
ON SCHEMA lesson_acl
TO lesson_acl_readers;

GRANT USAGE
ON SCHEMA lesson_acl
TO lesson_acl_status_editors;
```

This step is required for the examples below when groups access objects using qualified names like `lesson_acl.object`.

### 8.1. USAGE Is Not CREATE

```sql
GRANT USAGE ON SCHEMA lesson_acl
TO lesson_acl_readers;
```

does not allow the group to run:

```sql
CREATE TABLE lesson_acl.new_table (...);
```

To create objects in the schema, the role needs `CREATE` privilege, or corresponding owner/administrative privileges.

### 8.2. Why Restricting CREATE on Schemas Matters

The ability to create objects in a schema can affect:

- How object names resolve through `search_path`.
- Risks of shadowing/hijacking function or object names.
- Unintended object creation in a shared namespace.
- Migration workflows and ownership control.

For important application schemas, do not broadly grant `CREATE` just so accounts can run SELECT.

### 8.3. Preventing Overly Permissive Defaults

You might consider:

```sql
REVOKE ALL
ON SCHEMA lesson_acl
FROM PUBLIC;
```

before granting selectively. However, inspect existing systems first, because if valid users already rely on `PUBLIC`, revoking it could break applications.

---

## 9. GRANT SELECT on a View Without GRANT SELECT on the Base Table

For a group that should only view paid orders:

```sql
GRANT SELECT
ON TABLE lesson_acl.v_paid_orders
TO lesson_acl_readers;
```

Because `lesson_acl_demo_login` is a member of the readers group, in a context where role membership is properly active, the query:

```sql
SELECT
    order_id,
    customer_id,
    total_amount
FROM lesson_acl.v_paid_orders
ORDER BY order_id;
```

can be allowed.

### 9.1. The Reader Group Was Not Directly Granted Privileges on orders

We **do not** run:

```sql
GRANT SELECT
ON TABLE lesson_acl.orders
TO lesson_acl_readers;
```

In PostgreSQL, a standard view under default privilege behavior lets users read view results using the **view owner's** privileges on the underlying tables. Users need privileges on the view and schema to access that interface, without necessarily needing direct SELECT on the base table.

### 9.2. Base Table Access Must Be Checked Independently

```sql
SELECT *
FROM lesson_acl.orders;
```

does not thereby become valid for `lesson_acl_readers`.

This is why the **reporting view + GRANT SELECT on view** pattern is often useful for user groups needing a restricted set of columns/rows.

### 9.3. Views Do Not Automatically Solve Every Security Problem

Newer PostgreSQL versions have a `security_invoker` option that changes base-table privilege checks to use the invoker; RLS, owners, and called functions also affect results. These will be analyzed in later sections.

**Do not assume GRANT on a view always behaves identically across every database or view mode.**

---

## 10. GRANT SELECT on a Table: How Broad Is the Privilege?

If a role needs to read an entire table:

```sql
GRANT SELECT
ON TABLE lesson_acl.orders
TO lesson_acl_readers;
```

The role holds `SELECT` on **the table's columns** within the grant scope, subject to other barriers like RLS and schema privileges.

This permits:

```sql
SELECT
    order_id,
    customer_id,
    order_status,
    total_amount
FROM lesson_acl.orders;
```

### 10.1. Be Careful With Sensitive Data

If the `customers` table contains `email`, granting:

```sql
GRANT SELECT
ON TABLE lesson_acl.customers
TO lesson_acl_readers;
```

allows reading email subject to other access conditions. If the group only needs name and ID, a **column-restricted view** or column-level `GRANT SELECT` may be more appropriate.

### 10.2. SELECT Does Not Include UPDATE

`GRANT SELECT` does not automatically permit:

```sql
UPDATE lesson_acl.orders
SET total_amount = 0
WHERE order_id = 101;
```

Writing requires the corresponding privilege to be granted.

### 10.3. SELECT Also Does Not Imply CONNECT or Schema USAGE

A role with SELECT on a table that lacks required schema or database privileges may still be unable to access it.

---

## 11. Column-Level GRANT: SELECT(column_name)

PostgreSQL supports read privileges on **only specific columns**.

For example, to let the status-updating group read exactly two columns:

```sql
GRANT SELECT (
    order_id,
    order_status
)
ON TABLE lesson_acl.orders
TO lesson_acl_status_editors;
```

When the role has schema `USAGE`, it can execute:

```sql
SELECT order_id, order_status
FROM lesson_acl.orders;
```

But do not assume it has permission to read `total_amount`.

### 11.1. SELECT * Can Be Denied

```sql
SELECT *
FROM lesson_acl.orders;
```

requires read privilege on all selected columns. If the role was only granted two columns and has no broader grant path, querying all columns will fail.

### 11.2. Column-Level GRANT Does Not Restrict an Existing Table-Level GRANT

If you previously granted:

```sql
GRANT SELECT
ON TABLE lesson_acl.orders
TO lesson_acl_status_editors;
```

then subsequently adding:

```sql
GRANT SELECT (order_id, order_status)
ON TABLE lesson_acl.orders
TO lesson_acl_status_editors;
```

**does not narrow** read access down to two columns. Grants are generally **additive**.

To restrict it again, you must inspect and revoke the broad table-level privilege (if permitted), as well as any privileges coming from other roles or `PUBLIC`.

### 11.3. Column Scope Is Not Row Scope

`SELECT(order_id, order_status)` allows reading those columns for accessible rows; it **does not automatically restrict** access to "only view orders belonging to this customer."

Other mechanisms are required for row-level authorization.

---

## 12. Column-Level GRANT UPDATE

A role allowed only to change `order_status` can receive:

```sql
GRANT UPDATE (order_status)
ON TABLE lesson_acl.orders
TO lesson_acl_status_editors;
```

Combined with the already-granted `SELECT(order_id, order_status)`, the role can run:

```sql
UPDATE lesson_acl.orders
SET order_status = 'PAID'
WHERE order_id = 102
  AND order_status = 'NEW'
RETURNING order_id, order_status;
```

When run against the initial data with proper role context, order 102 can transition from `NEW` to `PAID`.

### 12.1. Why Is SELECT Needed for WHERE/RETURNING?

To reference columns in filter conditions and output lists, PostgreSQL generally requires `SELECT` privilege on the columns being read.

It is not enough to only grant:

```sql
GRANT UPDATE (order_status)
ON lesson_acl.orders
TO lesson_acl_status_editors;
```

and expect arbitrary `WHERE`/`RETURNING` clauses to succeed.

### 12.2. Cannot Modify total_amount

```sql
UPDATE lesson_acl.orders
SET total_amount = 1
WHERE order_id = 102;
```

should be denied if the role only holds `UPDATE(order_status)` and has no broader UPDATE privilege via another path.

### 12.3. Limitations of Column-Level UPDATE

It controls **which columns can be modified**, not complex state-transition rules such as:

- Only allow `NEW → PAID`.
- Disallow `PAID → NEW`.
- Only update orders belonging to the current tenant.
- Only auditors can approve amounts above a threshold.

Those requirements may require `CHECK` constraints, RLS, triggers, procedures, transactions, or additional business controls.

**Permission to UPDATE a column does not mean every value or state of that column is allowed.**

---

## 13. Key DML and DDL Privileges on Tables

PostgreSQL has these common table privileges:

| Privilege | Primarily permits | What not to assume |
| --- | --- | --- |
| `SELECT` | Reading granted columns/objects | Does not imply UPDATE |
| `INSERT` | Inserting rows/columns within grant scope | Does not imply SELECT on all columns |
| `UPDATE` | Modifying columns/rows per privileges and other conditions | Does not imply DELETE |
| `DELETE` | Deleting rows | Does not imply TRUNCATE |
| `TRUNCATE` | Fast bulk table clearing via TRUNCATE | Not a variant of DELETE |
| `REFERENCES` | Creating foreign key references where applicable | Does not automatically read all data |
| `TRIGGER` | Creating triggers on the table per privilege rules | Not the same as EXECUTE on a function |
| `MAINTAIN` | Certain maintenance operations in supported PostgreSQL versions | Not SELECT/UPDATE on application data |

### 13.1. DELETE Differs From TRUNCATE in Privileges

```sql
GRANT DELETE ON lesson_acl.orders
TO lesson_acl_status_editors;
```

does not automatically grant `TRUNCATE`.

In production systems, `TRUNCATE` is especially sensitive because it wipes data in bulk and behaves differently from `DELETE` regarding triggers, locks, and constraints.

### 13.2. Column-Level INSERT

Suppose a table is designed so clients only insert certain columns:

```sql
GRANT INSERT (
    order_id,
    customer_id,
    order_status,
    total_amount
)
ON TABLE lesson_acl.orders
TO some_writer_role;
```

The role must exist; this illustrates column scope, not a statement you must run immediately in the demo setup.

If the table has auto-generated columns, defaults, or constraints, privileges and operations must be reviewed alongside the actual schema.

### 13.3. TRIGGER Is Not Admin Privilege Over All Objects

Granting `TRIGGER` on a table does not grant permission to create new schemas or call arbitrary functions. Function execution privileges, ownership, and related checks still have their own rules.

### 13.4. Do Not Grant ALL to Bypass Errors

An application that only needs `SELECT` and `UPDATE(order_status)` should never receive `ALL PRIVILEGES` just to make a SQL query pass quickly.

---

## 14. Sequence Privileges Differ From Table Privileges

PostgreSQL has **sequence** objects used to generate sequential values.

Example:

```sql
CREATE SEQUENCE lesson_acl.job_number_seq
START WITH 1000;
```

A role with `SELECT` on a table that uses a sequence **does not automatically have permission to use that sequence**.

### 14.1. USAGE on a Sequence

```sql
GRANT USAGE
ON SEQUENCE lesson_acl.job_number_seq
TO lesson_acl_status_editors;
```

The `USAGE` privilege allows sequence operations such as `nextval` and `currval` per PostgreSQL rules.

Example:

```sql
SELECT nextval('lesson_acl.job_number_seq');
```

### 14.2. SELECT and UPDATE on a Sequence Have Distinct Meanings

In PostgreSQL, sequence privileges are not copies of table privileges:

- `SELECT` allows sequence-reading operations such as `currval` per rules.
- `USAGE` allows `currval`/`nextval` per rules.
- `UPDATE` allows sequence-modifying operations such as `nextval`/`setval` per rules.

Do not translate `UPDATE ON SEQUENCE` as "updating a row in a sequence table" in the ordinary sense.

### 14.3. Sequences Can Produce Gaps

Values fetched from `nextval` are consumed immediately and are not rolled back just because a transaction rolls back. This is **sequence semantics**, not a privilege error.

### 14.4. SERIAL and IDENTITY

When using legacy `SERIAL` / default `nextval`, an INSERT account may require privileges on the associated sequence. PostgreSQL `GENERATED ... AS IDENTITY` handles sequence/INSERT permissions differently.

Do not mechanically apply "every INSERT into an auto-increment column requires GRANT USAGE on the sequence" to every auto-generation type or every DBMS.

---

## 15. Function and Procedure Execution Privilege: EXECUTE

Suppose we need a function returning the number of paid orders:

```sql
CREATE OR REPLACE FUNCTION lesson_acl.paid_order_count()
RETURNS BIGINT
LANGUAGE sql
STABLE
AS $$
    SELECT COUNT(*)
    FROM lesson_acl.orders
    WHERE order_status = 'PAID';
$$;
```

With the sample data, this function returns `3` when run by a role with sufficient privileges and proper context.

Grant privilege:

```sql
GRANT EXECUTE
ON FUNCTION lesson_acl.paid_order_count()
TO lesson_acl_readers;
```

### 15.1. EXECUTE Is Not Table SELECT

`GRANT EXECUTE ON FUNCTION` allows calling the routine; it does not grant direct SELECT on the tables the routine accesses.

If the routine runs with the caller's privileges, underlying table read access may still be required; if it runs with the definer's privileges, different rules apply.

### 15.2. Specify the Exact Function Signature

PostgreSQL supports **function overloading**. Two functions can share the same name with different parameter types.

Example:

```sql
calculate_tax(NUMERIC)
calculate_tax(NUMERIC, NUMERIC)
```

can be two distinct objects by signature. Use the full name and parameter types when running GRANT/REVOKE on a specific function.

### 15.3. Procedures Also Have EXECUTE

In PostgreSQL, procedures are invoked via `CALL`, while functions are invoked via `SELECT` or expressions. Routine EXECUTE privileges must still match the right kind and signature.

### 15.4. A Function With Broad EXECUTE Can Become a Data Gateway

If a function returns sensitive data and runs with owner privileges, grant EXECUTE only to roles that need it. Even a routine that writes no data can leak information if it returns data beyond the caller's scope.

---

## 16. Critical Warning: PUBLIC May Have EXECUTE on Functions by Default

In PostgreSQL, **EXECUTE privilege on newly created functions/procedures may be granted to PUBLIC by default** under the default policy.

Therefore, when creating a sensitive function, never assume "since I haven't run GRANT yet, nobody can call it."

### 16.1. Revoke PUBLIC Before Granting to Specific Groups

```sql
REVOKE ALL
ON FUNCTION lesson_acl.paid_order_count()
FROM PUBLIC;

GRANT EXECUTE
ON FUNCTION lesson_acl.paid_order_count()
TO lesson_acl_readers;
```

For a newly created sensitive routine in production, consider creating it, revoking the default grant, and granting specific privileges inside the **same transaction**, to avoid a window of unintended wide access.

### 16.2. A FUNCTION Does Not Automatically Have Permission to Read All Tables

If the function above uses the default `SECURITY INVOKER`, when a group only has view access without SELECT on `orders`, calling the function can fail due to missing internal privileges.

If you want to build an API via routines without direct table privileges, you may consider `SECURITY DEFINER` with strict controls.

### 16.3. Do Not Open EXECUTE to PUBLIC to Fix Permission Errors

If an application reports missing permission to call a routine, identify the role and intended use; do not respond with:

```sql
GRANT EXECUTE
ON ALL FUNCTIONS IN SCHEMA lesson_acl
TO PUBLIC;
```

because that can expose functions never meant for everyone.

---

## 17. SECURITY INVOKER and SECURITY DEFINER Affect Effective Scope

In PostgreSQL:

- **SECURITY INVOKER**: the routine executes with the caller's privileges (default).
- **SECURITY DEFINER**: the routine executes with the function owner's privileges within the supported mechanism.

### 17.1. Example of a Function Returning Only a Count

For a group that only views statistics, you can build a narrow API:

```sql
CREATE OR REPLACE FUNCTION lesson_acl.paid_order_count()
RETURNS BIGINT
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, lesson_acl, pg_temp
AS $$
    SELECT COUNT(*)
    FROM lesson_acl.orders
    WHERE order_status = 'PAID';
$$;

REVOKE ALL
ON FUNCTION lesson_acl.paid_order_count()
FROM PUBLIC;

GRANT EXECUTE
ON FUNCTION lesson_acl.paid_order_count()
TO lesson_acl_readers;
```

The function returns only **a single count**, not a list of all orders.

### 17.2. Only an Appropriately Privileged Owner Can Deploy It

To operate safely, the function must belong to a trusted owner, hold proper privileges on underlying data, and control all internal references.

`SECURITY DEFINER` does not make a function safe on its own if:

- Dynamic SQL concatenates input into commands.
- `search_path` lets callers create shadowing objects.
- The function returns unrestricted sensitive data.
- A calling role can manipulate parameters to read/modify out of scope.
- The owner owns too many unrelated objects.

### 17.3. Safe search_path Configuration

The example used:

```sql
SET search_path = pg_catalog, lesson_acl, pg_temp
```

and the fully qualified table name `lesson_acl.orders`.

This approach reduces the risk of name resolution to untrusted schemas. You still need to audit against your **exact PostgreSQL version** and CREATE privileges on every schema in the path.

### 17.4. Definer Functions Do Not Replace System-Wide Security Policies

A function returning COUNT can still reveal order counts; a function returning lists can expose far more data.

**Granting EXECUTE must be tied to the routine's output contract**, not merely whether the routine "runs without error."

---

## 18. GRANT OPTION: Recipients Can Re-Grant Privileges

PostgreSQL allows granting a privilege along with the ability to delegate it:

```sql
GRANT SELECT
ON TABLE lesson_acl.orders
TO lesson_acl_readers
WITH GRANT OPTION;
```

This behaves differently from a regular `GRANT SELECT`.

| Grant form | Can the role SELECT? | Can it re-grant SELECT via this privilege? |
| --- | --- | --- |
| `GRANT SELECT ... TO role` | Yes | Generally not from this grant alone |
| `GRANT SELECT ... TO role WITH GRANT OPTION` | Yes | Yes, per DBMS rules |

### 18.1. Why Is GRANT OPTION Sensitive?

A standard business reporting role usually **does not need** the ability to pass read privileges to other groups.

When `WITH GRANT OPTION` is granted, the privilege administration boundary expands: the grantee can become the source of dependent grants.

### 18.2. Do Not Confuse Re-Granting With Ownership

`WITH GRANT OPTION` does not allow a role to:

- Change the table owner on its own.
- DROP the table on its own.
- Arbitrary ALTER the schema.
- Gain all other privileges just because it holds SELECT.

It is specifically the ability to re-grant **that specific privilege**.

### 18.3. Never Grant to PUBLIC

In PostgreSQL, never use `WITH GRANT OPTION` when granting to `PUBLIC` as though PUBLIC were a collective administrator.

### 18.4. Column Scope and GRANT OPTION

Re-granting rights must also be understood within the granted scope. A role holding SELECT on only a few columns does not thereby gain the right to grant SELECT on all columns without a broader privilege.

---

## 19. ADMIN OPTION: Managing Role Membership

Another PostgreSQL syntax:

```sql
GRANT lesson_acl_readers
TO some_role
WITH ADMIN OPTION;
```

refers to **role membership**, not granting SELECT on a table.

### 19.1. Where Is the Difference?

- `GRANT SELECT ON TABLE ... WITH GRANT OPTION`: ability to re-grant SELECT on an object.
- `GRANT group_role TO member_role WITH ADMIN OPTION`: ability to manage membership of that role per PostgreSQL rules.

### 19.2. Do Not Grant ADMIN OPTION to Regular Reporting Accounts

If an account only needs to read reports, it does not need to add new accounts into `lesson_acl_readers`.

### 19.3. Membership Has Multiple Attributes in Newer PostgreSQL Versions

Modern PostgreSQL distinguishes privilege inheritance, `SET ROLE`, and membership management through corresponding options. Always check your **specific version and configuration** before explaining why a user granted membership cannot automatically exercise every expected privilege.

---

## 20. Revoking Direct Privileges With REVOKE

If you granted:

```sql
GRANT SELECT
ON TABLE lesson_acl.orders
TO lesson_acl_readers;
```

you can revoke it:

```sql
REVOKE SELECT
ON TABLE lesson_acl.orders
FROM lesson_acl_readers;
```

But what happens to the user?

### 20.1. Revoking a Grant Does Not Revoke Independent Paths

Suppose `lesson_acl_demo_login` is a member of two roles:

```text
lesson_acl_demo_login
    ├── lesson_acl_readers
    └── some_other_readers
```

If both roles have SELECT on the table and you only REVOKE from `lesson_acl_readers`, the account can still read via `some_other_readers`.

### 20.2. REVOKE FROM PUBLIC Is Not Enough in Every Case

```sql
REVOKE SELECT
ON TABLE lesson_acl.orders
FROM PUBLIC;
```

does not remove existing direct grants held by other roles.

### 20.3. REVOKE ALL Does Not Mean Deleting the Role

```sql
REVOKE ALL PRIVILEGES
ON TABLE lesson_acl.orders
FROM lesson_acl_readers;
```

revokes the stated privileges on that table. It **does not drop the role**, does not revoke memberships, and does not automatically remove the group's privileges on other tables.

### 20.4. Owners Have a Special Position

Owners possess management privileges tied to ownership. Never treat `REVOKE SELECT FROM owner` as a reliable measure to prevent the owner from controlling or accessing the object through other capabilities the DBMS reserves for owners.

---

## 21. REVOKE GRANT OPTION FOR and Grant Chains

Suppose there is a chain:

```text
Owner
  └─ GRANT SELECT WITH GRANT OPTION → TeamLead
         └─ GRANT SELECT → Analyst
```

If the owner revokes TeamLead's ability to re-grant, Analyst's grant may be a **dependent grant** that must be handled by the DBMS mechanism.

### 21.1. Revoking Only the Re-Grant Capability

PostgreSQL syntax example:

```sql
REVOKE GRANT OPTION FOR SELECT
ON TABLE lesson_acl.orders
FROM lesson_acl_readers;
```

The goal is to revoke the **grant option** for SELECT, without necessarily revoking the role's SELECT privilege itself.

### 21.2. CASCADE and RESTRICT

When dependent grants exist, PostgreSQL offers options:

```sql
REVOKE GRANT OPTION FOR SELECT
ON TABLE lesson_acl.orders
FROM lesson_acl_readers
RESTRICT;
```

or:

```sql
REVOKE GRANT OPTION FOR SELECT
ON TABLE lesson_acl.orders
FROM lesson_acl_readers
CASCADE;
```

- `RESTRICT`: rejects if unignorable dependencies exist per rules.
- `CASCADE`: can revoke downstream privileges **that depend on the grant being revoked**.

### 21.3. Warning About CASCADE

`CASCADE` in `REVOKE` is **not** a command that drops tables like `DROP ... CASCADE`, yet it can still affect many downstream roles.

Before using it, inventory the grant chain and consumers. Never use `CASCADE` merely to force a privilege migration to succeed.

### 21.4. When Another Independent Grant Path Exists

A downstream role may still retain privileges via an unrevoked independent path. Always check **effective privileges after changes**, rather than relying solely on inference from a single REVOKE statement.

---

## 22. Revoking Role Membership

If an account should no longer belong to the readers group:

```sql
REVOKE lesson_acl_readers
FROM lesson_acl_demo_login;
```

This revokes a **membership-based privilege path**, unlike:

```sql
REVOKE SELECT
ON TABLE lesson_acl.v_paid_orders
FROM lesson_acl_readers;
```

### 22.1. Two Actions With Very Different Impacts

| Action | Who can be affected? |
| --- | --- |
| REVOKE role from one user | That user loses one membership path; other members keep theirs |
| REVOKE SELECT from group role | Every principal using privileges via the group may be affected |
| REVOKE SELECT FROM PUBLIC | Any role relying on the PUBLIC grant may be affected |
| DROP ROLE | Deletes the principal; subject to ownership/dependency handling |

### 22.2. Do Not Hastily Use DROP ROLE to "Block SELECT"

A role may own objects, hold grants, and have other memberships. Dropping a role requires its own procedure and can fail due to dependencies.

Revoking the exact membership or privilege usually has a much more controllable blast radius.

---

## 23. A Core Rule: Privileges Are Additive Across Multiple Paths

Suppose account `app_reader` has:

- Direct `SELECT` on `lesson_acl.orders`.
- Membership in `lesson_acl_readers` which has table SELECT.
- Membership in another reporting role which has view SELECT.
- Privileges from `PUBLIC` if granted.

We can visualize it as:

```mermaid
flowchart TD
    A["app_reader"] --> B["Direct GRANT"]
    A --> C["Member: lesson_acl_readers"]
    A --> D["Member: report_role"]
    A --> E["PUBLIC"]
    B --> F["Effective SELECT per object"]
    C --> F
    D --> F
    E --> F
```

Effective privileges must account for all applicable paths, not just one entry in an ACL table.

### 23.1. PostgreSQL Generally Has No Global DENY Like SQL Server

In PostgreSQL's core object-privilege model, there is no general `DENY SELECT ON TABLE` command like T-SQL that overrides a role holding access from another path.

To restrict access, you typically need to **remove the relevant grant paths**, change roles/memberships, or use mechanisms like RLS/views/procedures as appropriate.

### 23.2. Check Using the Actual Principal

A technical role may have different privileges than the login account the application uses. Check:

```sql
SELECT
    current_user,
    session_user,
    current_database();
```

- `session_user` is the session's identity in context.
- `current_user` can change with `SET ROLE` or under certain privilege mechanisms.
- Database/schema/`search_path` must be clearly identified.

**Testing as the exact principal the application uses** is far more reliable than testing only as owner or superuser.

---

## 24. DEFAULT PRIVILEGES: Permissions for Objects Created in the Future

A common operational mistake:

1. An administrator runs `GRANT SELECT ON ALL TABLES IN SCHEMA ...`.
2. Next week a migration creates a new table.
3. The reporting group cannot read the new table.

Because **granting privileges on current tables** differs from **configuring default grants for future tables**.

### 24.1. GRANT ON ALL TABLES: Existing Objects

```sql
GRANT SELECT
ON ALL TABLES IN SCHEMA lesson_acl
TO lesson_acl_readers;
```

This statement grants SELECT on eligible objects within `ALL TABLES` existing at execution time, per PostgreSQL rules.

This approach is **broad**: it may include tables with sensitive data that the role does not need. It is not the default choice for every system.

### 24.2. ALTER DEFAULT PRIVILEGES: Objects Created Later

```sql
ALTER DEFAULT PRIVILEGES
IN SCHEMA lesson_acl
GRANT SELECT ON TABLES
TO lesson_acl_readers;
```

This sets a default grant for tables **created in the future** by the matching creator role in the specified schema.

### 24.3. Effect Depends on the Object-Creating Role

If migrations run as `migration_owner` while `ALTER DEFAULT PRIVILEGES` was configured for another role, new tables **may not receive the privileges you expected**.

You can specify the creator role if permitted:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE migration_owner
IN SCHEMA lesson_acl
GRANT SELECT ON TABLES
TO lesson_acl_readers;
```

The `migration_owner` role in the example must exist, and the caller must hold appropriate privileges to manage default privileges.

### 24.4. Default Privileges Are Not Retroactive

The configuration above **does not modify grants** on previously created tables.

To maintain a consistent privilege set across both old and new tables, handle **both steps separately** and verify the scope of exposed data.

### 24.5. Why Can Schema-Wide Default SELECT Be Dangerous?

Tomorrow a developer creates a `salary_records` table in the same schema. If default privileges grant SELECT to the reporting group, the new table may automatically become readable.

Consider instead:

- A dedicated schema for reporting data.
- Privileges on public views rather than all source tables.
- Well-defined owner/schema roles with clear responsibilities.
- Explicit per-object grants in migrations.

---

## 25. Revoking Default Privileges and PUBLIC Characteristics

A default setting can be adjusted:

```sql
ALTER DEFAULT PRIVILEGES
IN SCHEMA lesson_acl
REVOKE SELECT ON TABLES
FROM lesson_acl_readers;
```

This changes **default grants for future objects** within the applicable policy scope; it does not automatically revoke privileges on already-created tables.

### 25.1. Global vs. Per-Schema Levels Differ

PostgreSQL stores default privileges per creator role, with global or per-schema options.

An important point: **revoking a default grant at the per-schema level does not necessarily override an existing global default grant**. Check at which level the policy was declared before drawing conclusions.

### 25.2. Default PUBLIC EXECUTE on Functions

To prevent new functions from automatically granting EXECUTE to PUBLIC by default, configure it for the appropriate creator role:

```sql
ALTER DEFAULT PRIVILEGES
REVOKE EXECUTE ON FUNCTIONS
FROM PUBLIC;
```

In PostgreSQL, revoking PUBLIC's default EXECUTE should be managed at the **creator role's global default level** per default-privilege semantics; do not rely solely on a per-schema REVOKE to undo a globally defined default privilege.

### 25.3. Additional Items to Consider

- Default grants for sequences.
- Default grants for schemas or types depending on goals.
- Privileges of the migration runner.
- Owner role of newly created objects.
- New functions/procedures and default EXECUTE settings.

### 25.4. DEFAULT PRIVILEGES Is a Generative Policy, Not Each Table's ACL

Looking only at default privileges is not enough to answer whether a role **can currently read a specific table**. Inspect the effective grants on the existing object itself.

---

## 26. Checking Effective Privileges With PostgreSQL Functions

PostgreSQL provides useful privilege-inspection functions.

### 26.1. Check Database Privilege

```sql
SELECT has_database_privilege(
    'lesson_acl_demo_login',
    current_database(),
    'CONNECT'
) AS can_connect;
```

### 26.2. Check Schema Privilege

```sql
SELECT has_schema_privilege(
    'lesson_acl_demo_login',
    'lesson_acl',
    'USAGE'
) AS can_use_schema;
```

### 26.3. Check SELECT on a View

```sql
SELECT has_table_privilege(
    'lesson_acl_demo_login',
    'lesson_acl.v_paid_orders',
    'SELECT'
) AS can_select_view;
```

If the account uses privileges via membership under proper configuration, this check reflects that privilege.

### 26.4. Check Column-Level Privilege

```sql
SELECT has_column_privilege(
    'lesson_acl_status_editors',
    'lesson_acl.orders',
    'order_status',
    'UPDATE'
) AS can_update_status;
```

### 26.5. Check Function Privilege

```sql
SELECT has_function_privilege(
    'lesson_acl_demo_login',
    'lesson_acl.paid_order_count()',
    'EXECUTE'
) AS can_call_function;
```

### 26.6. Check Sequence Privilege

```sql
SELECT has_sequence_privilege(
    'lesson_acl_status_editors',
    'lesson_acl.job_number_seq',
    'USAGE'
) AS can_use_sequence;
```

### 26.7. Distinguish Single-Object Checks From Full-Query Executability

`has_table_privilege(..., 'SELECT')` checks privilege at the object level. A real query may also require:

- Schema USAGE.
- Privileges on auxiliary objects.
- Privileges on referenced columns.
- RLS policies.
- Privileges to execute specialized functions/operators.
- Connection capability and transaction context.

**Do not conclude an entire query is guaranteed to succeed solely because one `has_*_privilege` function returned TRUE.**

---

## 27. Viewing Grants With information_schema and psql

### 27.1. information_schema.role_table_grants

```sql
SELECT
    table_schema,
    table_name,
    grantee,
    privilege_type,
    is_grantable
FROM information_schema.role_table_grants
WHERE table_schema = 'lesson_acl'
ORDER BY
    table_name,
    grantee,
    privilege_type;
```

This helps identify table grants visible for roles within the metadata scope the querying account is permitted to see.

### 27.2. information_schema.column_privileges

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    grantee,
    privilege_type
FROM information_schema.column_privileges
WHERE table_schema = 'lesson_acl'
ORDER BY
    table_name,
    column_name,
    grantee;
```

Useful when auditing column-level `SELECT/UPDATE`.

### 27.3. Viewing Default Privileges in psql

```text
\ddp
```

### 27.4. Viewing Object ACLs in psql

```text
\dp lesson_acl.*
```

Commands starting with `\` are **psql meta-commands**, not SQL passed directly through JDBC.

### 27.5. Limitations of information_schema

Metadata views follow visibility rules based on the current role's privileges and do not necessarily cover every effective privilege path, ownership rule, or PostgreSQL-version catalog detail.

When auditing production, you may need to combine `pg_class`/ACLs, `pg_roles`/memberships, and `has_*_privilege` functions—never treat a single metadata query as the complete answer.

---

## 28. Checking Role Membership

In PostgreSQL, membership relationships can be checked with:

```sql
SELECT pg_has_role(
    'lesson_acl_demo_login',
    'lesson_acl_readers',
    'MEMBER'
) AS is_member;
```

The expected result is true after `GRANT lesson_acl_readers TO lesson_acl_demo_login` if membership has not changed.

### 28.1. MEMBER Does Not Tell the Full Story About Effective Privileges

In modern PostgreSQL versions, membership also carries attributes such as `INHERIT`/`SET`/`ADMIN`.

An account belonging to a group does not necessarily use all of the group's privileges automatically in every context if membership does not allow the corresponding inheritance mode.

### 28.2. Do Not Arbitrarily Use SET ROLE in Production

An administrator may test:

```sql
SET ROLE lesson_acl_demo_login;

SELECT current_user;

RESET ROLE;
```

**Use only when the calling role is permitted to SET ROLE to the target role** per privileges and configuration. Arbitrary accounts cannot impersonate other roles for testing.

### 28.3. Test Privileges Under the Application Session

The ideal approach is for the application account to **log in for real**, run a minimal access test suite, and record the results.

Never validate an authorization policy solely by logging in as superuser, because superusers bypass many standard checks.

---

## 29. Views and Underlying Table Privileges: Boundaries to Understand

A regular view in PostgreSQL:

```sql
CREATE VIEW lesson_acl.v_paid_orders AS
SELECT
    order_id,
    customer_id,
    total_amount
FROM lesson_acl.orders
WHERE order_status = 'PAID';
```

can have SELECT granted to the reporting group:

```sql
GRANT SELECT ON lesson_acl.v_paid_orders
TO lesson_acl_readers;
```

### 29.1. Default Views Use Appropriate Owner Privilege Semantics

For a normal view not configured with security-invoker, privilege checks on underlying relations typically use the **view owner** per PostgreSQL rules.

This lets users read **the columns and rows exposed by the view** without needing direct SELECT on the source table.

### 29.2. PostgreSQL Supports security_invoker Views in Supported Versions

Example on supported PostgreSQL (PostgreSQL 15+):

```sql
CREATE VIEW lesson_acl.v_paid_orders_invoker
WITH (security_invoker = true)
AS
SELECT
    order_id,
    customer_id,
    total_amount
FROM lesson_acl.orders
WHERE order_status = 'PAID';
```

With `security_invoker`, privileges on underlying tables are checked against the caller; therefore, `GRANT SELECT` on the view alone **may not suffice** if the role lacks privileges on the source table.

### 29.3. Views Are Not Automatically a Barrier Against All Data Inference

PostgreSQL provides a `security_barrier` option for cases where you must control how the optimizer evaluates conditions on views used as filtering boundaries.

However, security_barrier alone does not eliminate every risk:

- Invoked functions.
- Side channels.
- Owner privileges.
- RLS.
- Queries routed through other objects.
- Application-level authorization policies.

### 29.4. Why Check How a View Was Created?

A migration replacing a regular view with `security_invoker` can cause the same reporting role to suddenly hit missing-privilege errors on source tables.

A migration in the opposite direction can also change the scope of visible data.

View privileges must be evaluated alongside the **view type and DBMS privilege-checking mechanism**.

---

## 30. Table-Level GRANT Does Not Replace Row-Level Security

Business requirement:

> Branch A staff may only view orders from Branch A.

```sql
GRANT SELECT
ON TABLE sales.orders
TO branch_staff;
```

only grants a table privilege; it **cannot express row-by-row conditions** in basic PostgreSQL grants.

### 30.1. Row-Level Security (RLS)

PostgreSQL supports `ROW LEVEL SECURITY` to attach policies controlling which rows a role can read or modify according to system rules.

Skeleton example (do not run, since the demo table lacks a `branch_id` column):

```sql
ALTER TABLE sales.orders
ENABLE ROW LEVEL SECURITY;

CREATE POLICY branch_orders_read
ON sales.orders
FOR SELECT
TO branch_staff
USING (branch_id = current_setting('app.branch_id')::INTEGER);
```

### 30.2. RLS and GRANT Complement Each Other

A role needs appropriate `SELECT` privileges; RLS can then restrict **which rows** that role sees.

RLS does not grant SELECT to someone who lacks table access.

### 30.3. Warning on Using Session Variables as Tenant Boundaries

The `current_setting('app.branch_id')` example only illustrates the policy concept. If the client can freely set that variable to an arbitrary `branch_id`, the policy does not prove branch identity on its own.

A production model requires a **trusted identity/tenant source** and strict controls on how values are set.

### 30.4. Owners and BYPASSRLS

PostgreSQL has cases where owners, superusers, or roles with `BYPASSRLS` may not be subject to RLS like regular roles; options like `FORCE ROW LEVEL SECURITY` exist with specific semantics.

Never test RLS only as superuser and conclude all accounts are filtered properly.

---

## 31. Schema Privileges, search_path, and Object Names

When SQL says:

```sql
SELECT *
FROM orders;
```

PostgreSQL uses `search_path` to determine which schema contains `orders`.

If multiple tables exist:

```text
public.orders
lesson_acl.orders
archive.orders
```

then a statement omitting the schema may reference a different object than intended.

### 31.1. Prefer Schema-Qualified Names in Privilege Migrations

```sql
GRANT SELECT
ON lesson_acl.orders
TO lesson_acl_readers;
```

is clearer than:

```sql
GRANT SELECT
ON orders
TO lesson_acl_readers;
```

when an environment has multiple schemas.

### 31.2. USAGE Does Not Change search_path

A role with USAGE on `lesson_acl` whose `search_path` excludes that schema will not necessarily resolve `SELECT FROM orders` to that table.

Using fully qualified names reduces ambiguity and makes deployments safer.

### 31.3. CREATE in a Schema Can Impact Security

If the application has `SECURITY DEFINER` functions and `search_path` includes a schema where untrusted users hold CREATE object privileges, object-resolution hijacking becomes a risk.

Therefore, **revoking unnecessary CREATE privileges on trusted schemas** has security value well beyond "allowing table creation."

---

## 32. Ownership and Administrative Privileges

`GRANT SELECT` is generally not equivalent to object ownership.

An owner has management capabilities per DBMS rules, such as `ALTER`, `DROP`, or managing privileges within system rules.

### 32.1. Do Not Grant Ownership to Application Accounts Just to Run Queries

A web/API account usually only needs a specific set of DML privileges. If that account owns all tables, a code bug or SQL injection can compromise the entire schema.

### 32.2. Separate Migration Owner and Runtime Roles

A common pattern:

```text
migration_owner
  ├── create/alter schemas and tables
  └── manage grants

app_reader
  └── SELECT on reporting views

app_writer
  └── INSERT/UPDATE on required objects
```

This helps:

- Reduce impact if runtime credentials leak.
- Control DDL changes via a dedicated pipeline.
- Separate deployment responsibilities from runtime usage.

### 32.3. Superuser Is Not a Role for Normal Access Testing

Superusers bypass many privilege checks. A query succeeding as superuser does not prove the application's grant set is correct.

### 32.4. Owner Privileges Should Not Be Assumed Away With REVOKE

To change who can manage an object, examine ownership, memberships, DBMS privileges, and operational processes—do not simply run `REVOKE ALL` and expect the owner to become an unprivileged user.

---

## 33. Scenarios Where Overly Broad Privileges Happen Unintentionally

### 33.1. GRANT ALL PRIVILEGES on a Table

```sql
GRANT ALL PRIVILEGES
ON TABLE lesson_acl.orders
TO lesson_acl_readers;
```

grants far more capabilities than SELECT across the table.

There is no reason to grant this to report readers if they do not need to modify, delete, or maintain the table.

### 33.2. GRANT SELECT ON ALL TABLES

```sql
GRANT SELECT
ON ALL TABLES IN SCHEMA lesson_acl
TO lesson_acl_readers;
```

can expose new tables or tables never intended for reporting at execution time, depending on existing objects.

### 33.3. GRANT CREATE ON SCHEMA

```sql
GRANT CREATE
ON SCHEMA lesson_acl
TO lesson_acl_readers;
```

is unnecessary for a group that only views reports.

### 33.4. GRANT EXECUTE ON ALL FUNCTIONS

```sql
GRANT EXECUTE
ON ALL FUNCTIONS IN SCHEMA lesson_acl
TO PUBLIC;
```

is particularly sensitive if the schema contains functions that modify data or read sensitive data with definer privileges.

### 33.5. Modifying Privileges on the Wrong Database or Schema

`sales.orders` and `archive.orders` can share the same table name. An unqualified GRANT statement can easily target the wrong object when `search_path` differs.

### 33.6. Revoking Only Direct Grants While Forgetting PUBLIC and Other Roles

An account still able to read after REVOKE does not mean PostgreSQL "ignored the command"; another grant path likely remains.

### 33.7. Opening All Privileges Because the Application Hit an Error

Dangerous reaction:

```text
permission denied → GRANT ALL → app works
```

Proper approach:

```text
permission denied
→ identify principal, object, and operation
→ check schema, table, column, role
→ grant exact minimal privilege
→ run negative tests
```

---

## 34. Privileges on New Objects and the Migration Workflow

Suppose a migration pipeline creates:

```sql
CREATE TABLE lesson_acl.order_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id INTEGER NOT NULL,
    event_type TEXT NOT NULL
);
```

If the system relies on manual grants, consuming groups may lack access to the new table until explicitly granted.

### 34.1. Write GRANT as Part of the Migration

Example:

```sql
GRANT SELECT
ON TABLE lesson_acl.order_events
TO lesson_acl_readers;
```

**Do this only if the group is truly permitted to view events.** An internal audit table may require a separate role.

### 34.2. Migrate Objects and Grants Together

A production migration should include:

1. Creating/altering objects.
2. Defining ownership.
3. Granting exact privileges.
4. Revoking obsolete grants.
5. Verifying schema access.
6. Running integration tests under runtime roles.
7. Preserving rollback or privilege-restoration capability.

### 34.3. CREATE OR REPLACE Differs From DROP/CREATE for Grants

For certain object types and DBMSs, replacing a definition in place preserves ACLs/ownership; dropping and recreating can wipe grants or alter object identity.

Do not use DROP/CREATE to patch SQL while forgetting grants already issued to other roles.

### 34.4. Do Not Put Migration Secrets in SQL Files

User creation, passwords, certificates, or secrets should go through appropriate administrative workflows. Long-lived migration files should never contain production credentials.

---

## 35. Revoking Privileges During Offboarding or Role Changes

An employee leaves the reporting team. Several steps apply:

- Revoke the individual's membership from `report_reader`.
- Disable/revoke the login per identity policy.
- Revoke credentials.
- Terminate active sessions/tokens per policy.
- Review direct grants not routed through groups.
- Audit other roles and privileges.

### 35.1. One REVOKE Does Not Automatically End All Sessions

`REVOKE role FROM user` does not automatically log out all connected sessions immediately, cancel running queries, or delete previously exported data.

Dedicated session, authentication, connection-pool, token, and audit policies are required.

### 35.2. Avoid Using Personal Roles as System Owners

If hundreds of tables are owned by a personal account, offboarding becomes complicated. Using organizational owner/service roles makes lifecycle management cleaner.

### 35.3. Do Not Forget Indirect Access Paths

A user may still read data via:

- Granted views.
- `SECURITY DEFINER` functions.
- Other role groups.
- Application APIs.
- Data replicas in reporting databases.
- Previously generated export files.

Revoking one source table does not automatically close other paths.

---

## 36. Verifying Privileges With Positive and Negative Tests

A good privilege configuration does not just prove allowed queries succeed. It also proves **disallowed queries are denied**.

### 36.1. Sample Test Matrix

| Principal | Action | Expected |
| --- | --- | --- |
| `lesson_acl_readers` | SELECT `lesson_acl.v_paid_orders` | Allowed |
| `lesson_acl_readers` | Direct SELECT `lesson_acl.orders` | Denied if no other grant exists |
| `lesson_acl_readers` | SELECT `lesson_acl.customers.email` | Denied if no other grant exists |
| `lesson_acl_readers` | UPDATE `lesson_acl.orders` | Denied |
| `lesson_acl_status_editors` | SELECT `order_id, order_status` | Allowed |
| `lesson_acl_status_editors` | UPDATE `order_status` | Allowed per DML/RLS conditions |
| `lesson_acl_status_editors` | UPDATE `total_amount` | Denied if no broader grant exists |
| `lesson_acl_status_editors` | TRUNCATE `lesson_acl.orders` | Denied |
| User without schema USAGE | Read object in schema | Denied per access privileges |

This matrix assumes the environment **has not added extra broad grants** beyond the demo set. If you tested `GRANT SELECT ON TABLE orders` in section 10, revoke it before expecting the reader negative test to be denied.

### 36.2. Testing Under the Right Account

An ideal process:

1. Connect with the runtime role's credentials in a test environment.
2. Run allowed queries.
3. Run queries that must be denied.
4. Record the SQLSTATE/error message and object.
5. Verify no unintended grant path lets a negative test pass.

### 36.3. Do Not Run Destructive UPDATEs Just to Test Privileges

To verify privileges, use `has_column_privilege` or a test transaction with test data. Never test `DELETE`/`TRUNCATE` against production.

### 36.4. Do Not Store Sensitive Details in Test Logs

Permission test logs may contain schema names, query text, or sensitive sample data. Log only necessary details and follow security policies.

---

## 37. Least Privilege: Designing From Actual Behavior

**Principle of least privilege:** a principal receives only the capabilities needed to perform approved work, on the smallest reasonable object scope.

### 37.1. Design by Task

Instead of asking:

> "What privileges does this app need on the database?"

ask:

> "What exact SQL operations, on which objects and columns, does each endpoint/job actually require?"

Example:

| Task | Minimal privileges to consider |
| --- | --- |
| Paid orders list API | SELECT on reporting view |
| NEW → PAID status job | `UPDATE(order_status)`, SELECT on columns needed for WHERE/RETURNING, or EXECUTE on a narrow procedure |
| Order count report | SELECT on aggregate view or EXECUTE on a controlled function |
| Event-logging worker | INSERT on event table, sequence privilege only when truly needed |
| Migration tool | Appropriate owner/CREATE/ALTER privileges, separate from runtime |
| Auditor | SELECT on audit views/tables per policy, no unneeded DML |

### 37.2. Column-Level Grants Are Not Always the Best Solution

An application requiring a rule like "change order status only if the user owns the order" may need procedures/RLS and identity checks, rather than just `GRANT UPDATE(order_status)` allowing updates on every row.

### 37.3. Minimize Principals With Re-Grant Authority

`GRANT OPTION`/`ADMIN OPTION` should be restricted to privilege administrators and deployment workflows.

### 37.4. Review Privileges Over Time

As application features evolve, old grants can linger without justification. Schedule regular audits of roles, owners, memberships, default privileges, and sensitive permissions.

---

## 38. How Do SQL Injection and GRANT/REVOKE Relate?

SQL injection is a flaw where untrusted data is concatenated into a SQL statement and executed as unintended syntax.

An application with only `SELECT` can still be exploited to **read data beyond the intended screen** if vulnerable to injection and holding broad role privileges.

### 38.1. Least Privilege Reduces Impact

If the runtime account lacks `DROP`/`DELETE`/`UPDATE` or read access to sensitive tables, part of the damage from injection is blocked by the database privilege layer.

**However, least privilege is not a standalone defense against SQL injection.**

### 38.2. Always Parameterize Queries

Java/JDBC:

```java
String sql = """
    SELECT order_id, total_amount
    FROM lesson_acl.v_paid_orders
    WHERE customer_id = ?
    """;

try (PreparedStatement ps =
         connection.prepareStatement(sql)) {
    ps.setInt(1, customerId);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("order_id");
            BigDecimal amount =
                rs.getBigDecimal("total_amount");
        }
    }
}
```

Never build SQL by directly concatenating user-supplied IDs, table names, or conditions.

### 38.3. Object Names Cannot Be Replaced With Arbitrary ? Placeholders

Placeholders are generally for **data values**; you cannot turn a user-supplied table or schema name into a safe SQL object merely via `PreparedStatement.setString`.

For dynamic identifiers, use strict allowlists and proper identifier quoting rules.

### 38.4. REVOKE ALL Does Not Fix Application Injection Logic

Even a role that can only SELECT a single view can be abused to read the entire view if the application lacks proper filtering/authorization. You need **query parameterization + authorization + least privilege**.

---

## 39. MySQL: GRANT/REVOKE and database.table Scope

MySQL uses accounts with a **user@host** component and version-dependent role mechanisms.

Example assuming the account is properly created:

```sql
GRANT SELECT
ON shop.orders
TO 'report_app'@'10.%';
```

Revoke:

```sql
REVOKE SELECT
ON shop.orders
FROM 'report_app'@'10.%';
```

### 39.1. MySQL Scopes

Common forms:

```sql
-- Global (very broad; illustrative only):
GRANT SELECT ON *.* TO 'report_app'@'10.%';

-- Database:
GRANT SELECT ON shop.* TO 'report_app'@'10.%';

-- Table:
GRANT SELECT ON shop.orders TO 'report_app'@'10.%';
```

Broad-scope syntax can apply to many current and future objects per MySQL rules. Never use global or database-wide grants just to resolve single-table access.

### 39.2. MySQL Column-Level Privileges

```sql
GRANT SELECT (
    order_id,
    order_status
)
ON shop.orders
TO 'report_app'@'10.%';
```

Verify exact supported syntax and capabilities for column privileges in your MySQL version.

### 39.3. Routine Privileges

```sql
GRANT EXECUTE
ON PROCEDURE shop.process_order
TO 'report_app'@'10.%';
```

Routine names are illustrative and must exist at deployment time.

### 39.4. SHOW GRANTS

```sql
SHOW GRANTS FOR 'report_app'@'10.%';
```

Useful for auditing grants displayed for an account/role. You must still factor in active roles, definer/invoker context, host privileges, and other conditions.

### 39.5. Differences From PostgreSQL

MySQL does not use a PostgreSQL-style `SCHEMA USAGE` layer in table privilege policies; `shop.*` represents a database/schema scope in MySQL syntax.

Do not translate PostgreSQL's `GRANT USAGE ON SCHEMA ...` into an identical policy on MySQL without consulting DBMS documentation.

---

## 40. SQL Server: GRANT, REVOKE, and DENY

SQL Server has three distinct operations:

- `GRANT`: grants a privilege.
- `REVOKE`: withdraws an existing grant or deny per rules.
- `DENY`: explicitly denies a permission in SQL Server's authorization model, with specific precedence and exception rules.

T-SQL example:

```sql
CREATE ROLE report_reader;

GRANT SELECT
ON OBJECT::dbo.orders
TO report_reader;
```

Revoke:

```sql
REVOKE SELECT
ON OBJECT::dbo.orders
FROM report_reader;
```

### 40.1. Schema-Level Permission

```sql
GRANT SELECT
ON SCHEMA::reporting
TO report_reader;
```

Grants permission at the **schema scope**, affecting objects within the schema broadly. Do not use it if the role only needs one view.

### 40.2. DENY Is Not REVOKE

```sql
DENY SELECT
ON OBJECT::dbo.orders
TO report_reader;
```

is not the same as:

```sql
REVOKE SELECT
ON OBJECT::dbo.orders
FROM report_reader;
```

A revoked grant can still be satisfied by a grant from another role; `DENY` has a blocking effect in SQL Server's permission system subject to rules and exceptions.

**Do not generalize that DENY always wins in every case:** owner/sysadmin exceptions and object- vs. column-level interactions must be checked against SQL Server documentation.

### 40.3. Column-Level Permissions

A T-SQL form:

```sql
GRANT SELECT
ON OBJECT::dbo.orders (order_id, order_status)
TO report_reader;
```

SQL Server has specific column-privilege behaviors, including different rules between table-level and column-level DENY; verify your exact version before implementing complex policies.

### 40.4. Effective Permissions

SQL Server provides catalogs and tools such as `sys.database_permissions`, `sys.database_role_members`, and `fn_my_permissions` to inspect permissions at appropriate scopes.

Example:

```sql
SELECT *
FROM sys.fn_my_permissions(
    'dbo.orders',
    'OBJECT'
);
```

### 40.5. Do Not Copy GRANT OPTION/ADMIN OPTION Verbatim From PostgreSQL

SQL Server has its own `WITH GRANT OPTION`, ownership chaining, execution context, roles, and securables models. Always inspect ownership chains and `EXECUTE AS` when queries cross procedures or views.

---

## 41. Oracle: Table GRANTs, System Privileges, and Roles

Oracle distinguishes object privileges from **system privileges**.

Example, assuming user/schema and role already exist:

```sql
GRANT SELECT
ON shop.orders
TO reporting_readers;

REVOKE SELECT
ON shop.orders
FROM reporting_readers;
```

### 41.1. Connection Privileges vs. Object Privileges

System privilege example:

```sql
GRANT CREATE SESSION
TO report_app;
```

This does not imply permission to read all tables in `shop.orders`.

### 41.2. Granting Procedure Execution Privilege

```sql
GRANT EXECUTE
ON shop.process_order
TO report_app;
```

You must understand owner/definer/invoker rights for the routine and its internal objects.

### 41.3. Direct Grants vs. Role Grants in PL/SQL

An important Oracle pitfall: in many **definer-rights stored PL/SQL** cases, object privileges required for static SQL references must be granted **directly** to the program owner; privileges held only via roles may not suffice to compile or run.

Never assume that because a user has SELECT via a role, every Oracle stored procedure owned by that user is valid.

### 41.4. Auditing Oracle Privileges

Dictionary views include:

- `USER_TAB_PRIVS`.
- `ALL_TAB_PRIVS`.
- `DBA_TAB_PRIVS` when authorized to view it.
- `SESSION_ROLES`.
- `SESSION_PRIVS`.

Each view has its own visibility scope; not every account can see every grant in the database.

### 41.5. REVOKE Can Invalidate Dependent Objects

If a view or procedure relies on a direct privilege that gets revoked, the object may become invalid or fail in that execution context. Always test dependencies before and after privilege migrations.

---

## 42. SQLite: No Server-Model SQL GRANT/REVOKE

SQLite is an embedded database engine. It **lacks a core SQL user/role/GRANT/REVOKE model like PostgreSQL, MySQL, SQL Server, or Oracle**.

Example:

```sql
-- Not supported by SQLite core syntax:
GRANT SELECT ON orders TO report_reader;
```

### 42.1. SQLite Permissions Come From Other Layers

- Operating system permissions on the database file.
- Permissions of the application/service hosting SQLite.
- Opening the database in read-only mode.
- Authorizer callback APIs and restrictions implemented by the application.
- Isolation of data, applications, and access paths.

### 42.2. Authorizer Callbacks Are Not SQL Role GRANTs

SQLite allows an application to register an authorizer callback to reject specific operations as needed. However, that does not mean the database file itself carries a role system where standalone `GRANT SELECT` commands work like a client-server RDBMS.

### 42.3. File Permissions Have Limits

File permissions alone cannot enforce "account X can only view one column" when multiple users connect through a single application process that has permission to open the file. Business-level access rules must be enforced in the service/API.

### 42.4. Switching DBMS Requires Redesigning Authorization

If a project migrates from PostgreSQL to SQLite, GRANT/REVOKE policies cannot be expected to carry over intact. You must redesign **permission boundaries** at the application/file layer or choose a DBMS whose authorization capabilities fit the requirements.

---

## 43. Cross-DBMS Privilege Comparison Table

| Concept | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Principal | Roles with/without LOGIN | `user@host` accounts, roles | Logins/users, database roles | Users, roles | No core SQL roles |
| Object grants | `GRANT ... ON object` | `GRANT ... ON db.object` | `GRANT ... ON OBJECT::...` | `GRANT ... ON owner.object` | No core support |
| Revoking grants | `REVOKE` | `REVOKE` | `REVOKE` | `REVOKE` | No core support |
| Explicit DENY | No general equivalent DENY | No SQL Server DENY model | Has `DENY` | No SQL Server DENY model | No |
| Schema/namespace privileges | `USAGE`, `CREATE` | Database privileges via `db.*` | `SCHEMA::name` and securable permissions | Schema tied to user and object privileges | File/application |
| Column-level privileges | SELECT/INSERT/UPDATE/REFERENCES per object | Supported column privileges | Supported per T-SQL rules | Specific restrictions/scopes per privilege | Application layer |
| Routine execution | `EXECUTE` | `EXECUTE` | `EXECUTE` | `EXECUTE` | No equivalent server stored routines |
| Sequence privileges | Separate object privileges | Different auto-number model | Separate sequence permissions | Separate sequence privileges | Different rowid/sequence-like model |
| View access semantics | Owner/invoker per mode | DEFINER/INVOKER per mode | Ownership chaining/execution context | Definer/invoker and role rules | Application layer |
| Row-level authorization | RLS policy | Custom/application mechanisms | Row-Level Security | VPD/FGAC features | Application/authorizer |
| Auditing privileges | `has_*_privilege`, catalogs, psql | `SHOW GRANTS` | `fn_my_permissions`, catalogs | Data dictionary views | OS/app config |

This table is for orientation. **Never use it instead of official documentation for your exact DBMS version** when configuring production permissions.

---

## 44. Scenario 1: Granting Permissions for a Revenue Dashboard

**Requirement:** The dashboard may only read paid orders, needs no customer emails, and must not modify data.

### Proposed Design

1. Create a view exposing only the required columns.
2. Grant schema `USAGE` to the dashboard group.
3. Grant `SELECT` on the view.
4. Do not grant SELECT on `customers` or UPDATE on `orders`.
5. Test both valid queries and unauthorized queries.

Example:

```sql
GRANT USAGE
ON SCHEMA lesson_acl
TO lesson_acl_readers;

GRANT SELECT
ON TABLE lesson_acl.v_paid_orders
TO lesson_acl_readers;
```

### Why Not Grant SELECT on the Entire Schema?

Because the dashboard only needs a narrow dataset. Granting `SELECT ON ALL TABLES` could expose data outside the dashboard's scope.

### What Must Be Checked?

- Does the view have an appropriate owner and underlying table privileges?
- Does the view expose the right columns/rows?
- Are any RLS policies involved?
- Does another role grant direct table SELECT to the dashboard?
- Does the view invoke functions that leak unintended data?

---

## 45. Scenario 2: Order-Status Update Service

**Requirement:** The service can change `order_status`, but must not modify monetary amounts.

### Privilege Configuration

```sql
GRANT USAGE
ON SCHEMA lesson_acl
TO lesson_acl_status_editors;

GRANT SELECT (
    order_id,
    order_status
)
ON lesson_acl.orders
TO lesson_acl_status_editors;

GRANT UPDATE (
    order_status
)
ON lesson_acl.orders
TO lesson_acl_status_editors;
```

### Business SQL Statement

```sql
UPDATE lesson_acl.orders
SET order_status = 'PAID'
WHERE order_id = 102
  AND order_status = 'NEW'
RETURNING order_id, order_status;
```

### Remaining Limitations

Privileges only control **which columns can be modified**; they do not enforce all state-transition rules, tenant ownership, idempotency, auditing, or payment event integrity.

A narrowly scoped function/procedure, RLS, and proper transactions may be a safer choice when those guarantees matter.

### Negative Test

Test in a test environment with the corresponding role:

```sql
UPDATE lesson_acl.orders
SET total_amount = 1
WHERE order_id = 102;
```

This should be denied if there is no broader UPDATE path.

---

## 46. Scenario 3: Exposing Access to a New System Without Leaking Data

**Requirement:** A partner only needs to read a list of SKUs and product names, and must not see cost prices, supplier details, or internal data.

### Option 1 — Public-Facing View

```sql
CREATE VIEW catalog.partner_products AS
SELECT
    sku,
    product_name
FROM catalog.products
WHERE is_active = TRUE;
```

Grant SELECT on the view and schema USAGE within the right scope.

### Option 2 — Column-Level SELECT

If the partner genuinely needs to read columns from the source table and row policies align:

```sql
GRANT SELECT (sku, product_name)
ON catalog.products
TO partner_reader;
```

### Which Option Is Better?

- A view can express **row filtering**, column renaming, and a public contract.
- Column GRANT controls **columns**, without filtering rows by itself.
- If a stable API schema is needed, a view is usually a cleaner boundary.
- Both still depend on schema privileges, RLS, ownership, and other grant paths.

The objects in this section are design examples and are not part of the practice dataset.

---

## 47. Guided Practice Exercises

These exercises use PostgreSQL and schema `lesson_acl` from section 6. Exercises involving `GRANT/REVOKE` may require an owner/administrative role. Never test broad grants or write operations in production.

### Exercise 1. What Does GRANT SELECT on a Table Mean?

```sql
GRANT SELECT
ON lesson_acl.orders
TO lesson_acl_readers;
```

**Solution:** Grants SELECT capability on the table to the role within object scope and subject to other conditions. It does not automatically grant UPDATE, DROP, or schema USAGE.

### Exercise 2. Grant View Read Access to the Reporting Group

```sql
GRANT USAGE
ON SCHEMA lesson_acl
TO lesson_acl_readers;

GRANT SELECT
ON lesson_acl.v_paid_orders
TO lesson_acl_readers;
```

**Solution:** These are the two privilege layers typically needed to access the view using a schema-qualified name.

### Exercise 3. Can a Role With SELECT on the View Automatically SELECT orders?

**Solution:** It does not automatically gain SELECT on the source table. With a standard PostgreSQL view, users can read the view via the view owner's privileges on the base table without being able to read the base table directly.

### Exercise 4. On the Sample Data, How Many Rows Does the View Return?

```sql
SELECT COUNT(*)
FROM lesson_acl.v_paid_orders;
```

**Solution:** **3** PAID orders.

### Exercise 5. What Is the Total Amount in the View?

```sql
SELECT SUM(total_amount)
FROM lesson_acl.v_paid_orders;
```

**Solution:** `200 + 300 + 90 = 590`.

### Exercise 6. Does GRANT USAGE on a Schema Allow CREATE TABLE?

**Solution:** No. `USAGE` and `CREATE` are distinct schema privileges in PostgreSQL.

### Exercise 7. Does Database CONNECT Automatically Allow Table SELECT?

**Solution:** No. `CONNECT` satisfies the database connection check; it does not grant SELECT on individual tables.

### Exercise 8. Allow Reading Only Two Columns

```sql
GRANT SELECT (
    order_id,
    order_status
)
ON lesson_acl.orders
TO lesson_acl_status_editors;
```

**Solution:** This is a column-level SELECT. Assuming no broader grant exists, the role cannot automatically read `total_amount`.

### Exercise 9. UPDATE One Column

```sql
GRANT UPDATE (order_status)
ON lesson_acl.orders
TO lesson_acl_status_editors;
```

**Solution:** The role can modify `order_status` within privilege context, but cannot automatically modify `total_amount`.

### Exercise 10. Why Can an UPDATE With WHERE Still Report Missing SELECT?

**Solution:** Because columns read in `WHERE` or `RETURNING` generally require appropriate SELECT privileges, in addition to UPDATE on the target column.

### Exercise 11. Does DELETE Include TRUNCATE?

**Solution:** No in PostgreSQL's privilege model; `DELETE` and `TRUNCATE` are separate privileges.

### Exercise 12. Grant SELECT on One Table, Not All Tables

```sql
GRANT SELECT
ON TABLE lesson_acl.orders
TO lesson_acl_readers;
```

**Solution:** Targets only a single table, unlike `ON ALL TABLES IN SCHEMA lesson_acl`, which has a much broader scope.

### Exercise 13. Revoke Direct Table Read Access

```sql
REVOKE SELECT
ON TABLE lesson_acl.orders
FROM lesson_acl_readers;
```

**Solution:** Revokes the specified SELECT grant from the role. If another path remains, the role/account may still be able to read.

### Exercise 14. Revoke User Membership

```sql
REVOKE lesson_acl_readers
FROM lesson_acl_demo_login;
```

**Solution:** Revokes the membership path. Unlike revoking SELECT from the group, this does not affect other members.

### Exercise 15. What Does PUBLIC Mean?

**Solution:** In PostgreSQL, `PUBLIC` represents all roles in the grant system. It is not a login user and is unsuitable for privileges meant only for a small group.

### Exercise 16. How Does GRANT OPTION Differ From a Regular GRANT?

**Solution:** `WITH GRANT OPTION` allows the recipient to re-grant the received privilege within permitted scope. It does not grant DROP/ALTER on the object.

### Exercise 17. Is ADMIN OPTION the Same as GRANT OPTION?

**Solution:** No. `ADMIN OPTION` generally relates to managing role membership; `GRANT OPTION` relates to re-granting object privileges.

### Exercise 18. Can You Revoke Only GRANT OPTION?

```sql
REVOKE GRANT OPTION FOR SELECT
ON TABLE lesson_acl.orders
FROM lesson_acl_readers;
```

**Solution:** Yes in PostgreSQL, subject to grant dependency rules. Consider `RESTRICT/CASCADE` if the privilege was re-granted downstream.

### Exercise 19. Why Might REVOKE Not Strip an Account's Access?

**Solution:** Privileges may still remain through another membership, direct grant, `PUBLIC`, or owner/special privileges. You must audit all effective privilege paths.

### Exercise 20. Check View SELECT With SQL

```sql
SELECT has_table_privilege(
    'lesson_acl_demo_login',
    'lesson_acl.v_paid_orders',
    'SELECT'
);
```

**Solution:** Checks SELECT at the view level for the named principal. You must also check schema USAGE and policies to conclude a specific query will succeed.

### Exercise 21. Check Column UPDATE

```sql
SELECT has_column_privilege(
    'lesson_acl_status_editors',
    'lesson_acl.orders',
    'order_status',
    'UPDATE'
);
```

**Solution:** Checks column-level UPDATE privilege according to PostgreSQL mechanics.

### Exercise 22. Check Role Membership

```sql
SELECT pg_has_role(
    'lesson_acl_demo_login',
    'lesson_acl_readers',
    'MEMBER'
);
```

**Solution:** Checks membership; you must also consider `INHERIT`/`SET` to understand effective privileges.

### Exercise 23. Does GRANT on All Current Tables Cover a Table Created Next Week?

**Solution:** Never assume so. `GRANT ... ON ALL TABLES IN SCHEMA` affects existing tables within the command's scope. Use `ALTER DEFAULT PRIVILEGES` for future objects created by the right creator role.

### Exercise 24. Whose Table Creation Triggers Default Privileges?

**Solution:** It depends on the role creating the object and the corresponding role/schema default privilege settings; it does not apply automatically just because one role is a member of another.

### Exercise 25. Why Avoid GRANT ALL PRIVILEGES?

**Solution:** Broad privileges can include unneeded write or delete capabilities. Least privilege means granting only the exact actions and objects required by the workload.

### Exercise 26. Is a New Function Guaranteed to Be Callable Only by the Owner?

**Solution:** No. PostgreSQL grants EXECUTE on functions/procedures to `PUBLIC` under default policy; sensitive routines must be checked against default grants and explicitly REVOKE/GRANTed if needed.

### Exercise 27. What Risks Does a SECURITY DEFINER Function Carry?

**Solution:** It executes as the owner and can expose or modify data beyond the caller's privileges if logic, `search_path`, parameters, or EXECUTE scope are unsafe. It requires a trusted owner and minimal privileges.

### Exercise 28. Is a Sequence a Normal Table?

**Solution:** No. PostgreSQL has separate `USAGE/SELECT/UPDATE` sequence privileges with distinct semantics. Having SELECT on a table with an ID column does not automatically permit `nextval`.

### Exercise 29. Does Column-Level GRANT SELECT Filter Rows?

**Solution:** No. It restricts columns; filtering rows requires views/RLS or appropriate business-layer controls.

### Exercise 30. How Do SQL Server REVOKE and DENY Differ?

**Solution:** REVOKE withdraws an existing privilege or deny within scope; DENY is an explicit refusal in SQL Server's permission model, with precedence and exception rules. PostgreSQL has no general equivalent DENY.

### Exercise 31. How Can MySQL Grant Privileges on a Database?

```sql
GRANT SELECT ON shop.*
TO 'report_app'@'10.%';
```

**Solution:** Broader scope than a single table `shop.orders`. Do not use when only one table is needed.

### Exercise 32. Does Oracle CREATE SESSION Grant Table SELECT?

**Solution:** No. It is a system privilege to open a session under Oracle rules, not an object privilege to SELECT tables.

### Exercise 33. Can Oracle Stored PL/SQL Always Use Role Privileges?

**Solution:** No. For definer-rights stored PL/SQL, privileges required for static SQL references generally must be granted directly to the owner rather than solely through roles.

### Exercise 34. Does SQLite Have GRANT SELECT?

**Solution:** Not in SQLite core. Controls must be enforced at the file, application, API, or authorizer layer per architecture.

### Exercise 35. Does a Service Vulnerable to SQL Injection Still Need Least Privilege?

**Solution:** Yes. Prepared statements and validation prevent injection; least privilege limits the impact if an abnormal query still slips through. Both defense layers complement each other and neither replaces the other.

---

## 48. End-to-End Implementation of an Authorization Policy

### Step 1 — List Real Workloads

Create a list of queries and operations for each service:

```text
report_api:
  SELECT paid orders view

status_worker:
  SELECT order_id, order_status
  UPDATE order_status

migration_service:
  CREATE/ALTER objects
  manage grants
```

### Step 2 — Define Principals by Responsibility

Create `NOLOGIN` group roles for each capability set, then assign runtime accounts according to appropriate authentication and role membership policies.

### Step 3 — Choose Object Boundaries

- Base tables when direct manipulation is required.
- Views when exposing only a subset of columns/rows.
- Narrow function/procedure APIs when writes have conditional business logic.
- Separate schemas when a group of objects shares the same policy.
- RLS when restricting rows by trusted principal.

### Step 4 — Grant Minimal Privilege Layers

Example:

```sql
GRANT USAGE
ON SCHEMA lesson_acl
TO lesson_acl_readers;

GRANT SELECT
ON lesson_acl.v_paid_orders
TO lesson_acl_readers;
```

### Step 5 — Revoke Unneeded Broad Grants

Review:

- PUBLIC grants.
- Other memberships.
- Existing table-level grants.
- Default privileges.
- Owner and superuser status.
- Function EXECUTE.
- CREATE on trusted schemas.

Never run broad REVOKE statements before inventorying their impact.

### Step 6 — Run Positive and Negative Tests

- Allowed queries must succeed.
- Disallowed queries must be denied.
- Test using real runtime principals.
- Verify RLS/row ownership if applicable.
- Never use production data for destructive DML tests.

### Step 7 — Include Grants in Migrations

When adding new views, tables, or functions, proper privileges must be part of the deployment process, not an easily forgotten manual step.

### Step 8 — Monitor and Audit

Monitor permission denied errors, audit overly privileged roles, protect credentials, review grant/admin options, and execute offboarding workflows.

---

## 49. SQL Permission Checklist Before Handoff

| Question | How to verify |
| --- | --- |
| Who is the runtime account? | `current_user`, connection config, role membership |
| Does it have CONNECT to the right database? | `has_database_privilege` and actual authentication |
| Does it have USAGE on the schema? | `has_schema_privilege` |
| Does it have privileges on the main objects? | `has_table_privilege`, `has_function_privilege`, etc. |
| Does it have privileges on each read/written column? | `has_column_privilege` |
| Are there grants via PUBLIC or other roles? | Catalog/membership/effective privilege checks |
| Does the view use owner or invoker permissions? | Inspect view properties/definition |
| Are RLS/tenant policies present? | Test with the exact principal and sample data |
| Is any function SECURITY DEFINER? | Review owner, source, `search_path`, EXECUTE |
| Do sequences need separate privileges? | `has_sequence_privilege` |
| Does the role have GRANT OPTION/ADMIN OPTION? | Metadata and governance policy |
| Will new tables inherit default grants? | `ALTER DEFAULT PRIVILEGES` and creator role |
| Were ALL or ALL TABLES granted overly broadly? | DDL grants/migration review |
| Could REVOKE affect dependent grants? | Grant paths, CASCADE/RESTRICT |
| Are negative tests actually denied? | Integration tests using runtime roles |
| Is SQL injection mitigated? | Prepared statements, identifier allowlists |
| Is there an offboarding/rotation plan? | Memberships, logins, sessions, secrets |
| Can privilege migrations be rolled back? | DDL versioning and testing |

---

## 50. Summary: Privileges Always Have a Recipient, Action, and Scope

A single statement:

```sql
GRANT SELECT
ON TABLE lesson_acl.orders
TO lesson_acl_readers;
```

addresses **one role**, **one privilege**, and **one object**. It **does not imply** database-wide access and does not automatically satisfy every connection, namespace, column, row, or business-policy requirement.

To understand the full picture:

- **Database privileges** like `CONNECT` control the connection/database-level layer.
- **Schema privileges** like `USAGE` and `CREATE` control name lookup and object creation in a namespace.
- **Table/view privileges** govern `SELECT/INSERT/UPDATE/DELETE` and related operations.
- **Column-level grants** restrict which columns can be read or modified, without filtering rows.
- **Sequences/functions/procedures** have distinct privileges like `USAGE` and `EXECUTE`.
- **Role membership** can provide additional privilege paths; `PUBLIC` can extend access to all principals.
- **GRANT OPTION** and **ADMIN OPTION** are delegation/management rights, not ordinary data-reading privileges.
- **REVOKE** withdraws grants within the stated scope; always check other paths and grant dependencies.
- **ALTER DEFAULT PRIVILEGES** sets policy for future objects by creator role, without altering ACLs of existing objects.
- **Views, RLS, and SECURITY DEFINER** add layers of control but require precise evaluation of privileges, ownership, and parameters.
- DBMSs differ significantly: SQL Server has `DENY`, MySQL uses `user@host`, Oracle has direct-grant rules for PL/SQL, and SQLite core lacks `GRANT/REVOKE`.

**Conclusion:** To use SQL securely, start by asking **who needs to do what, on which exact objects, columns, and rows**, then grant the minimal privileges needed for that work to run. When revoking privileges, do not stop at seeing `REVOKE` succeed—verify the **effective privileges of the actual account**, including memberships, PUBLIC, views, functions, and other security layers. Design grants by responsibility, test both allowed actions and actions that must be denied, and manage authorization policies as a formal part of database migrations.
