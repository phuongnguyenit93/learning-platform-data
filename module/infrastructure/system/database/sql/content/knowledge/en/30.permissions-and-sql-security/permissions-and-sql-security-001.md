# Users, Roles, and the Principle of Least Privilege

A sales application needs to read a list of orders, create new orders, and update processing statuses. That **does not mean** the application's database connection account needs permission to delete all data, modify the customers table, create high-privilege procedures, or manage other accounts. If the application has a bug or an attacker exploits a SQL injection vulnerability, excessive privileges make the **blast radius much larger**.

The **principle of least privilege** requires each user, application, or process to receive only **the permissions actually needed to complete its task**, on the **exact objects**, and for the **necessary duration**. Access rights must be reviewed when job roles change.

The lesson **Database SQL → Permissions and Secure SQL** focuses on:

- Distinguishing **users/identities**, **roles**, and **privileges**: who logs in, who owns objects, and who is allowed to do what.
- Using `CREATE ROLE`, `LOGIN`/`NOLOGIN`, `GRANT`, `REVOKE`, and **role membership** in PostgreSQL.
- Granting permissions by **database → schema → table/view → column → sequence → function**, rather than granting database-wide permissions.
- Understanding `PUBLIC`, inherited privileges, `SET ROLE`, `WITH GRANT OPTION`, default privileges, and owner privileges.
- Verifying effective permissions using PostgreSQL functions/catalogs; testing both allowed and denied behaviors.
- Protecting multi-tenant data with **row-level security (RLS)** when needed, and avoiding vulnerabilities from `SECURITY DEFINER`, `search_path`, or default function privileges.
- Comparing PostgreSQL, MySQL, SQL Server, Oracle, and SQLite; practicing with exercises and solutions.

**Primary SQL dialect for this lesson: PostgreSQL.** Statements that create roles and grant permissions must be executed using an **authorized administrator/owner account** on a **sandbox database**. Do not run privilege administration examples directly on production, do not modify permissions of real accounts, and do not store real passwords in the lesson or repository.

## 1. Authentication vs. Authorization

Two related but distinct questions:

1. **Authentication:** **who** is this connection? Do they have valid credentials?
2. **Authorization:** what operations is the authenticated identity **allowed to perform** on which objects?

Example:

~~~text
             Sales application
                     |
        Connect and authenticate
                     |
                     v
              app_order_user
                     |
               Role membership
                     |
                     v
               order_writer
                     |
                     v
          USAGE schema sales
          SELECT id, status
          INSERT required columns
          UPDATE status
                     |
                     x
          DROP TABLE / DELETE all
          SELECT confidential info
~~~

Being able to **log in** is not enough for an application to `SELECT` a table. Conversely, a role with `SELECT` privilege but **without `LOGIN`** does not automatically become an account that can log in directly.

### 1.1. Common Components

| Concept | Purpose |
| --- | --- |
| **Identity / account** | Identity of an authenticated person or service |
| **Role** | Collection of attributes and privileges; can be used as a permission group |
| **Privilege** | Allowed action: `SELECT`, `INSERT`, `UPDATE`, `EXECUTE`... |
| **Membership** | This role is a member of another role and may inherit/use privileges according to DBMS rules |
| **Object owner** | Role that owns a table, schema, or routine, holding special management privileges |
| **Grantor** | Role performing the grant |
| **Grantee** | Role receiving the privilege |
| **PUBLIC** | Pseudo-role representing every role in PostgreSQL |
| **Security policy** | Additional condition such as RLS, restricting which rows a role is allowed to view/modify |

**Accounts, role groups, and data objects must be designed together.** If a connection runs with an overly broad account, the entire program can exercise those privileges, even if the user interface only exposes a few buttons.

## 2. PostgreSQL: Users and Roles Are One System

In PostgreSQL, `CREATE ROLE` is the mechanism for creating identities and permission groups. A role with the `LOGIN` attribute can log in when allowed by the authentication system; a `NOLOGIN` role is suitable as a **permission group**.

~~~sql
-- PostgreSQL: a role acting as a permission group, cannot log in directly.
CREATE ROLE lab_r373_report_reader NOLOGIN;

-- PostgreSQL: a role capable of logging in.
-- No password in the example; an administrator must provision
-- secure authentication if real login is desired.
CREATE ROLE lab_r373_report_account LOGIN;
~~~

An equivalent PostgreSQL phrasing for login intent is:

~~~sql
-- CREATE USER is a shorthand for CREATE ROLE ... LOGIN.
-- For illustration only; do not create extra accounts unnecessarily.
-- CREATE USER lab_r373_another_account;
~~~

**`LOGIN` does not mean the account already has a password.** The example creates an account without embedding a password to avoid putting secrets in scripts; it can only connect if authentication is appropriately configured. In a real system, service accounts need credentials provisioned via a **secret manager, identity management mechanism, or security workflow**.

### 2.1. One Person Can Hold Multiple Roles

For example, a reporting staff member has the account `lab_r373_report_account`, while the reporting permission set is defined on `lab_r373_report_reader`. We can run:

~~~sql
GRANT lab_r373_report_reader TO lab_r373_report_account;
~~~

This is **granting role membership to a role**, not a `GRANT SELECT ON table` statement. The privileges granted to `lab_r373_report_reader` can be used/inherited according to PostgreSQL's **role attributes and membership options**.

### 2.2. PostgreSQL Does Not Separate "User Objects" and "Role Objects" Into Two Separate Account Tables

There is no need to create a `USER` and then create another `ROLE` identity object for the same account to hold permissions. In PostgreSQL, a user is essentially **a role with the LOGIN capability**. Other DBMSs (especially SQL Server) have separate user/login models.

### 2.3. Dangerous Attributes to Restrict

| PostgreSQL Attribute | Meaning | Used for regular applications? |
| --- | --- | --- |
| `LOGIN` | Can log in when authentication accepts | Yes, for accounts that need to connect |
| `NOLOGIN` | Cannot log in directly | Yes, permission groups |
| `SUPERUSER` | Very powerful administrative privilege, bypasses many checks | **No** |
| `CREATEDB` | Can create databases | Usually **no** |
| `CREATEROLE` | Can create/manage roles according to version rules | Usually **no** |
| `BYPASSRLS` | Bypasses row-level security | **No** for accounts governed by RLS |
| `REPLICATION` | Replication-related privileges | No unless performing replication |
| `INHERIT` / `NOINHERIT` | Affects inheritance of privileges from member roles | Must be designed intentionally |

Do not create a `SUPERUSER` just to make `permission denied` errors go away. An error usually indicates **a specific privilege that needs to be identified and granted in the right place**.

## 3. Design a Permission Matrix Before Writing GRANT

Suppose a system has the tables `customers`, `orders`, and `audit_events`.

| Job Function | What needs to be read? | What needs to be written? | Strictly not needed |
| --- | --- | --- | --- |
| **Report viewer** | Customer ID, customer code, name; order reporting columns | None | Private emails, editing/deleting orders, managing roles |
| **Order intake service** | Order ID, status for confirmation | Insert orders, change status | Viewing entire customer table, dropping tables |
| **Auditor** | Audit events | None | Modifying/deleting audit records, modifying customer info |
| **Schema deployer** | Metadata and objects to deploy | DDL per workflow | Application runtime accounts do not need deploy privileges |

**A permission matrix is a business contract.** If an app only needs to update `order_status`, do not grant `UPDATE` on the whole table because that also allows changing `total_amount` or `customer_id` under the corresponding PostgreSQL privilege.

### 3.1. Permissions Are the Intersection of Multiple Layers

To read a column in a PostgreSQL table, a user typically needs:

~~~text
Can connect to the database?
          |
          v
Has USAGE on the schema?
          |
          v
Has SELECT on the table or column?
          |
          v
Are rows filtered by RLS?
          |
          v
Is the query valid under other constraints and policies?
          |
          v
Result
~~~

A `GRANT SELECT` on a table does not automatically grant `USAGE` on the schema. Conversely, `GRANT USAGE ON SCHEMA` also **does not** automatically grant `SELECT` on every table in the schema.

## 4. Initialize a Sandbox for Practice

The statements in this section must be run as an **owner/administrator** with privileges to create schemas and tables. For `CREATE ROLE` in the next section, the account needs appropriate role-management privileges. If you do not have administrative privileges, learn by reading the scripts and ask an administrator to create **test roles**—never ask for superuser on a shared environment.

### 4.1. Create a Dedicated Schema

~~~sql
CREATE SCHEMA lab_r373;
~~~

A schema groups the lesson's objects and isolates their names from production tables. We will explicitly qualify schema names in SQL, such as `lab_r373.orders`, to avoid relying on an unclear `search_path`.

### 4.2. Create Three Tables

~~~sql
CREATE TABLE lab_r373.customers (
    customer_id INTEGER PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL
);

CREATE TABLE lab_r373.orders (
    order_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lab_r373.customers(customer_id),
    order_status TEXT NOT NULL
        CHECK (order_status IN ('NEW', 'PAID', 'CANCELLED')),
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE lab_r373.audit_events (
    event_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    event_name TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

`email` is illustrative private data: the reporting persona in this lesson **does not need permission to view** that column. The `audit_events` table is kept separate so only the auditing role reads it.

### 4.3. Load Sample Data

~~~sql
INSERT INTO lab_r373.customers
    (customer_id, customer_code, full_name, email)
VALUES
    (1, 'C001', 'An Nguyen',  'an.example@invalid.test'),
    (2, 'C002', 'Binh Tran',  'binh.example@invalid.test'),
    (3, 'C003', 'Chi Le',     'chi.example@invalid.test');

INSERT INTO lab_r373.orders
    (customer_id, order_status, total_amount)
VALUES
    (1, 'PAID', 120000.00),
    (1, 'NEW',   50000.00),
    (2, 'PAID', 220000.00),
    (3, 'CANCELLED', 80000.00);

INSERT INTO lab_r373.audit_events
    (event_id, order_id, event_name)
VALUES
    (1, 1, 'ORDER_CREATED'),
    (2, 1, 'PAYMENT_CONFIRMED'),
    (3, 2, 'ORDER_CREATED');
~~~

Addresses with the `invalid.test` domain are strictly **dummy data** and do not represent real people. `order_id` is auto-generated; on a fresh table, the sample orders typically receive IDs 1 through 4.

Verify as the owner:

~~~sql
SELECT
    o.order_id,
    c.customer_code,
    o.order_status,
    o.total_amount
FROM lab_r373.orders AS o
JOIN lab_r373.customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
~~~

| order_id | customer_code | order_status | total_amount |
| ---: | --- | --- | ---: |
| 1 | C001 | PAID | 120000.00 |
| 2 | C001 | NEW | 50000.00 |
| 3 | C002 | PAID | 220000.00 |
| 4 | C003 | CANCELLED | 80000.00 |

## 5. Create Permission Groups and Test Accounts

Run this when you have role-management privileges in the sandbox:

~~~sql
-- Permission groups, do not log in directly.
CREATE ROLE lab_r373_order_reader NOLOGIN;
CREATE ROLE lab_r373_order_writer NOLOGIN;
CREATE ROLE lab_r373_audit_reader NOLOGIN;

-- Accounts capable of logging in if authentication
-- is provisioned according to security policy.
CREATE ROLE lab_r373_app_login LOGIN;
CREATE ROLE lab_r373_report_login LOGIN;
CREATE ROLE lab_r373_audit_login LOGIN;

-- Accounts receive privileges via membership.
GRANT lab_r373_order_writer TO lab_r373_app_login;
GRANT lab_r373_order_reader TO lab_r373_report_login;
GRANT lab_r373_audit_reader TO lab_r373_audit_login;
~~~

**There is no `PASSWORD '...'` clause in this lesson.** A new LOGIN account cannot automatically connect with a password; administrators must configure appropriate authentication/secrets for real usage. The account creation examples illustrate **authorization**, not how to distribute passwords.

### 5.1. Why Not Grant Permissions Directly to Each Individual?

Suppose there are 100 reporting staff members. If `SELECT` is granted individually to each person across 20 tables, auditing permissions and handling job transfers becomes error-prone. With group roles:

~~~text
report_login_1 ----\
report_login_2 -----+--> order_reader --> SELECT reporting columns
report_login_3 ----/
~~~

When a new reporting table needs to be added, permissions can be updated **for the group**, instead of repeating 100 GRANT statements. When an employee leaves the group, revoking **membership** removes that permission path, unless they still have access via another branch.

### 5.2. A Role Can Belong to Multiple Groups

An account can be a member of two or more group roles. Consequently, the **effective combined permissions may be broader than any single group alone**. When auditing permissions, you must check **direct membership, indirect membership, PUBLIC, direct privileges, and owner privileges**.

## 6. GRANT USAGE on Schema Before Granting Object Privileges

To let roles access objects placed in `lab_r373`:

~~~sql
GRANT USAGE ON SCHEMA lab_r373
TO
    lab_r373_order_reader,
    lab_r373_order_writer,
    lab_r373_audit_reader;
~~~

`USAGE` allows referencing objects inside the schema when the role holds the corresponding privilege on the object. It **does not grant `CREATE` in the schema**.

### 6.1. USAGE vs. CREATE

| Schema privilege | Basic meaning |
| --- | --- |
| `USAGE` | Allows looking up/referencing object names in the schema, subject to object privileges |
| `CREATE` | Can create objects in the schema, subject to related controls |

An account that only reads reports **does not need `CREATE ON SCHEMA`**. If `CREATE` is held on a schema trusted by high-privilege routines, an attacker might try creating shadowing objects with matching names to abuse `search_path`.

### 6.2. CONNECT Is a Database-Level Privilege, Not a Schema Privilege

In PostgreSQL you can grant:

~~~sql
-- ILLUSTRATIVE, replace training_db with the actual SANDBOX database name.
-- GRANT CONNECT ON DATABASE training_db TO lab_r373_app_login;
~~~

The `CONNECT` privilege controls the ability to connect to **the corresponding database**, distinct from schema `USAGE`. In many PostgreSQL configurations, `PUBLIC` has `CONNECT` by default on databases; do not assume a role can only connect after an explicit GRANT CONNECT.

**Do not arbitrarily run `REVOKE CONNECT ... FROM PUBLIC` on a shared database**: that change could cut off other service connections. Design database privileges with an administrator and verify the impact before making changes.

## 7. GRANT SELECT at Table and Column Levels

### 7.1. The Reporting Role Only Views Needed Columns

~~~sql
GRANT SELECT (
    order_id,
    customer_id,
    order_status,
    total_amount,
    created_at
)
ON lab_r373.orders
TO lab_r373_order_reader;

GRANT SELECT (
    customer_id,
    customer_code,
    full_name
)
ON lab_r373.customers
TO lab_r373_order_reader;
~~~

The reporting role can read the granted columns:

~~~sql
SELECT
    o.order_id,
    c.customer_code,
    c.full_name,
    o.total_amount
FROM lab_r373.orders AS o
JOIN lab_r373.customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID'
ORDER BY o.order_id;
~~~

Sample data result:

| order_id | customer_code | full_name | total_amount |
| ---: | --- | --- | ---: |
| 1 | C001 | An Nguyen | 120000.00 |
| 3 | C002 | Binh Tran | 220000.00 |

### 7.2. Why Not Grant SELECT on All of customers?

~~~sql
-- DO NOT USE THIS for a group needing only non-PII reports:
-- GRANT SELECT ON lab_r373.customers TO lab_r373_order_reader;
~~~

`GRANT SELECT ON table` grants read access to **the table as an object**, covering existing columns and columns added later under table-privilege semantics. If a column like `identity_number` or `bank_account` is added in the future, a role with table-wide SELECT could read unintended data.

In contrast, with the **column-level grant** in this lesson, the reporting role **is not granted permission to read `email`**:

~~~sql
-- EXPECTED TO BE DENIED if run under the report role,
-- assuming the role has no privilege via another path.
-- SELECT email FROM lab_r373.customers;
~~~

In PostgreSQL, `SELECT * FROM lab_r373.customers` will also fail under a role granted only a few columns, because `*` expands to include **email**. List columns intentionally instead of using `SELECT *` in APIs that restrict data.

### 7.3. Column Privileges Do Not Replace Row Filtering

Column-level privileges control **which columns can be read**. They do not automatically restrict **which customers** can be seen. If staff should only see orders from their own branch, you need an appropriate data model and a mechanism such as **RLS**, or a controlled view/API.

## 8. GRANT INSERT and UPDATE at the Column Level

The order intake service needs to:

- Insert orders with `customer_id`, `order_status`, `total_amount`.
- Read `order_id` and `order_status` to confirm/verify.
- Change `order_status` when business rules allow.
- **Not** modify `total_amount` or delete orders using the role's privileges.

~~~sql
GRANT INSERT (
    customer_id,
    order_status,
    total_amount
)
ON lab_r373.orders
TO lab_r373_order_writer;

GRANT SELECT (
    order_id,
    order_status
)
ON lab_r373.orders
TO lab_r373_order_writer;

GRANT UPDATE (
    order_status
)
ON lab_r373.orders
TO lab_r373_order_writer;
~~~

### 8.1. INSERT Only Inserts Allowed Columns

~~~sql
-- Run as the order_writer role inside a sandbox transaction.
BEGIN;

INSERT INTO lab_r373.orders (
    customer_id,
    order_status,
    total_amount
)
VALUES (2, 'NEW', 75000.00);

ROLLBACK;
~~~

`order_id` is generated from the identity column, and `created_at` uses DEFAULT. The statement omits those two columns from the INSERT list.

In PostgreSQL, an **identity column** has different privilege semantics than calling `nextval` directly on a `SERIAL` sequence. Do not assume from the identity example that tables using sequences never require sequence privileges.

### 8.2. UPDATE Allowed Columns, Requiring Read Access for Columns Used in Conditions

~~~sql
BEGIN;

UPDATE lab_r373.orders
SET order_status = 'PAID'
WHERE order_id = 2
  AND order_status = 'NEW'
RETURNING order_id, order_status;

ROLLBACK;
~~~

To read `order_id` and `order_status` in `WHERE`/`RETURNING`, the role must have corresponding SELECT privileges; the GRANT statements above provided them.

### 8.3. Updating the Amount Must Be Denied

~~~sql
-- EXPECTED PERMISSION DENIED for order_writer if there is no
-- UPDATE privilege on total_amount via a role, PUBLIC, or another path.
-- UPDATE lab_r373.orders
-- SET total_amount = 1
-- WHERE order_id = 1;
~~~

This is **column-level privilege enforcement**. Even if the application has a bug and tries to update the monetary amount, the database provides a layer of defense if the connection only holds the designed role.

### 8.4. INSERT Privilege Does Not Imply SELECT Privilege

A role can **insert data** without being allowed to view the entire contents of the table. However, if an `INSERT ... RETURNING` statement returns columns, the role needs appropriate SELECT privileges on the returned columns.

Additionally, a foreign key on `customer_id` is checked by PostgreSQL via internal constraint mechanisms; a role that only inserts into `orders` **does not necessarily need `SELECT` on `customers`** just to reference a valid ID. However, if the application wants to display the customer's name itself, it needs the corresponding read privilege.

## 9. Auditor Role: Read Audit Logs Without Modifying Them

~~~sql
GRANT SELECT ON lab_r373.audit_events
TO lab_r373_audit_reader;
~~~

An account in the audit group can run:

~~~sql
SELECT event_id, order_id, event_name, event_at
FROM lab_r373.audit_events
ORDER BY event_id;
~~~

But is not granted:

~~~sql
-- DO NOT GRANT if the purpose is read-only:
-- GRANT INSERT, UPDATE, DELETE
-- ON lab_r373.audit_events TO lab_r373_audit_reader;
~~~

**Trustworthy auditing is not just forbidding UPDATE for auditors.** Applications that write audit logs, object owners, DBAs, and privileged routines must have separate permissions, monitoring, and change controls. In systems with strong tamper-resistance requirements, append-only mechanisms, off-system storage, or an independent audit service may be needed.

## 10. Testing Effective Permissions in a Session

To test with SQL, you must actually execute under the **restricted identity**, not an owner account that inherently holds elevated privileges.

In PostgreSQL:

~~~sql
SELECT
    session_user,
    current_user,
    current_role;
~~~

- `session_user` usually reflects the identity that initially opened the session.
- `current_user`/`current_role` reflects the current effective role, which can be changed with `SET ROLE` when permitted.

### 10.1. SET ROLE Is Not Available to Just Anyone

~~~sql
-- Only run if the session has permission to SET to this role.
SET ROLE lab_r373_report_login;

SELECT current_user, session_user;

SELECT
    o.order_id,
    o.total_amount
FROM lab_r373.orders AS o
ORDER BY o.order_id;

RESET ROLE;
~~~

**Condition:** the session must have permission to switch to that role according to membership/`SET` options and the PostgreSQL version, or be an authorized administrative session. `SET ROLE` **does not** allow an arbitrary user to impersonate another role.

To test as a real account, it is best to **connect using a securely provisioned test account**. `SET ROLE` is useful for administrators or members allowed to assume a role's permissions, but it is not a complete substitute for authentication testing.

### 10.2. Testing Denied Operations

In the report role session, the following statement is expected to be denied:

~~~sql
-- DO NOT RUN inside a transaction you still wish to continue:
-- SELECT email FROM lab_r373.customers;
~~~

If a `permission denied` error occurs inside a PostgreSQL transaction, the transaction enters an **aborted** state; you must `ROLLBACK` before running further commands. When learning, test **one failing statement at a time** rather than running a long script and being surprised when subsequent statements also fail.

### 10.3. Do Not Conclude a Role Lacks a Privilege From a Single Failed Test

The error could come from **schema USAGE**, column privileges, table privileges, RLS, function EXECUTE, or an already aborted transaction. Inspect each layer and check the effective role rather than guessing that `SELECT` on the table is missing.

## 11. Group Roles, Membership, and INHERIT

In PostgreSQL:

~~~sql
GRANT lab_r373_order_reader TO lab_r373_report_login;
~~~

is a **membership assignment**.

Typically, privileges from a group role can be used according to `INHERIT`/membership settings; however, having role membership **does not mean every privilege is inherited in every context**. Starting in PostgreSQL 16, membership options like `INHERIT`, `SET`, and `ADMIN` are expressed more explicitly per membership; older versions have inheritance rules tied to role attributes.

### 11.1. SET ROLE Switches the Effective Role

~~~sql
-- Only run if allowed to SET this role.
SET ROLE lab_r373_order_reader;
SELECT current_user, session_user;
RESET ROLE;
~~~

`SET ROLE` switches the **permission context and current_user**; it is not a `GRANT` statement and does not add new membership. When the session lacks permission to SET to that role, PostgreSQL denies it.

### 11.2. Privileges Can Come From Multiple Paths

~~~text
report_login
    |
    +--> order_reader --SELECT--> orders
    |
    +--> another_group --SELECT--> customers.email
    |
    +--> PUBLIC -------EXECUTE--> some_function
~~~

Revoking a privilege from `order_reader` **does not remove** privileges still held via `another_group` or `PUBLIC`. To know what a user can actually do, you must inspect all grant paths.

### 11.3. Administrative Roles Should Not Be Application Accounts

A deploy/migration account may need `CREATE`/`ALTER` in a schema when releasing a new version, but the day-to-day running application **does not need** those privileges. Separate the roles:

~~~text
deployment_role -> DDL in permitted schemas
app_runtime     -> restricted DML
report_reader   -> restricted SELECT
audit_reader    -> SELECT audit logs
~~~

Separating identities reduces the chance that a runtime bug alters database structure.

## 12. REVOKE: Revoking the Right Privilege and Understanding Its Effect

Example of revoking a granted column read privilege:

~~~sql
REVOKE SELECT (full_name)
ON lab_r373.customers
FROM lab_r373_order_reader;
~~~

After this statement, `lab_r373_order_reader` no longer has SELECT on `full_name` **from that column-level grant**. However, the role might still be able to read it if another privilege exists via another role or a table-level `GRANT SELECT`.

To continue with the lesson examples that need the customer name:

~~~sql
GRANT SELECT (full_name)
ON lab_r373.customers
TO lab_r373_order_reader;
~~~

### 12.1. REVOKE Is Not DENY

PostgreSQL does not have a general `DENY` command equivalent to SQL Server for object privileges. `REVOKE` **withdraws a grant path**; it does not create an overriding prohibition if the user still holds the privilege via another path.

Example:

~~~sql
-- If a role was granted SELECT directly and via a group,
-- a direct REVOKE does not necessarily remove the group privilege.
~~~

To truly reduce privileges, you must adjust **all relevant privilege sources**.

### 12.2. REVOKE ALL Does Not Necessarily Remove Owner Privileges

The role that owns an object has special management capabilities, including altering or dropping the object according to PostgreSQL rules. **You cannot turn an owner into a role completely stripped of management capabilities merely by running REVOKE ALL PRIVILEGES on their own object.**

Therefore, do not make the runtime account the **owner** of all schemas/tables if the goal is to restrict structural changes.

### 12.3. When Narrowing an Application's Privileges

Suppose the application previously had DELETE, but the workload no longer needs it:

~~~sql
REVOKE DELETE ON lab_r373.orders
FROM lab_r373_order_writer;
~~~

This statement only removes DELETE **if it was granted through this role**. It does not automatically revoke equivalent privileges from `PUBLIC`, another group role, or owner privileges.

## 13. PUBLIC: The Role Representing Everyone

In PostgreSQL, `PUBLIC` is not a login account; it is a **pseudo-role** representing **every role**, including roles created in the future.

Example:

~~~sql
GRANT SELECT ON lab_r373.orders TO PUBLIC;
~~~

If this statement is used in a sandbox, **any role eligible to access the schema** can receive read access to the table via PUBLIC. This is usually **far too broad** for an orders table.

To withdraw that privilege:

~~~sql
-- Only run when you know the exact grant exists and
-- have assessed the impact on the practice database.
REVOKE SELECT ON lab_r373.orders FROM PUBLIC;
~~~

### 13.1. Not All Object Types Have the Same Defaults

In PostgreSQL, default privileges differ across object types; notably, **functions/procedures often have EXECUTE granted to PUBLIC by default**, whereas tables are generally not automatically granted SELECT to PUBLIC in the same way.

Privileges on the `public` schema also depend on the PostgreSQL version and how the database was initialized; starting in PostgreSQL 15, `CREATE` for PUBLIC on the `public` schema was changed for newly initialized databases under the new defaults. **Do not assume from the schema name `public` that everyone definitely has CREATE or definitely lacks CREATE on a running database.** You must check the actual state.

### 13.2. Use GRANT PUBLIC Only When Data Is Truly Public

PUBLIC has legitimate uses for **objects genuinely intended for every role**, such as a harmless calculation function per organizational policy. But for personal data, balances, and routines with side effects, grant to **specific roles**.

## 14. GRANT OPTION: The Privilege to Grant Privileges to Others

Beyond holding `SELECT` itself, a role can be granted the ability to **delegate SELECT** to other roles:

~~~sql
-- ILLUSTRATIVE, only grant when you truly intend delegation:
-- GRANT SELECT ON lab_r373.orders
-- TO lab_r373_reporting_manager WITH GRANT OPTION;
~~~

`WITH GRANT OPTION` allows the grantee to **re-grant an object privilege** within the permitted scope. It **does not simply mean allowing SELECT on more rows**.

For role membership, PostgreSQL has membership management mechanisms such as `WITH ADMIN OPTION`; newer versions add finer-grained membership options. **GRANT OPTION for object privileges** and **ADMIN OPTION for membership management** are two different capabilities.

### 14.1. Why Restrict Delegation?

If an application has SELECT with GRANT OPTION, a compromised application account could attempt to **extend privileges to other accounts**. A normal runtime app only needs to **use** privileges, not **distribute** them.

### 14.2. Revoking Delegated Privileges

PostgreSQL provides `REVOKE GRANT OPTION FOR ...` with `RESTRICT`/`CASCADE` behavior following grant dependencies. You must know who re-granted privileges to whom before revoking, because CASCADE can cause dependent grants to be revoked as well.

~~~sql
-- Illustrative, requires the manager role and the initial grant:
-- REVOKE GRANT OPTION FOR SELECT
-- ON lab_r373.orders
-- FROM lab_r373_reporting_manager CASCADE;
~~~

Do not use CASCADE on production privileges without reviewing the impact on dependent grantees.

## 15. Sequence Privileges: Easy to Forget During INSERT

A table using `SERIAL` may call `nextval(...)` on an associated sequence. A role with `INSERT` on the table might not automatically have the appropriate `USAGE` privilege on that sequence.

### 15.1. Dedicated Sequence Example

~~~sql
CREATE SEQUENCE lab_r373.ticket_counter START WITH 100;
~~~

An administrator grants privileges to the group that needs to draw ticket numbers:

~~~sql
GRANT USAGE ON SEQUENCE lab_r373.ticket_counter
TO lab_r373_order_writer;
~~~

When executed under a role with the privilege:

~~~sql
SELECT nextval('lab_r373.ticket_counter') AS ticket_number;
~~~

`nextval` may require `USAGE` or `UPDATE` on the sequence; `USAGE` is appropriate when you only want to fetch sequential numbers without granting unnecessary sequence privileges.

### 15.2. Do Not Confuse Sequence Privileges With Table Privileges

| Object | Typical privileges |
| --- | --- |
| Table | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER` |
| Sequence | `USAGE`, `SELECT`, `UPDATE` depending on operation semantics |
| Schema | `USAGE`, `CREATE` |
| Database | `CONNECT`, `CREATE`, `TEMPORARY` |
| Function/procedure | `EXECUTE` |

Identity columns in PostgreSQL have a different value-generation mechanism than an application directly calling `nextval`; do not blindly grant `ALL ON ALL SEQUENCES` just because a table has an auto-generated column.

### 15.3. Granting ALL SEQUENCES Can Be Overly Broad

~~~sql
-- DO NOT GRANT BY DEFAULT:
-- GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA lab_r373
-- TO lab_r373_order_writer;
~~~

If the application only uses one sequence, granting on **that exact sequence** is much more restrictive.

## 16. EXECUTE Privileges on Functions and Procedures

A routine is an object with execution privileges:

~~~sql
GRANT EXECUTE
ON FUNCTION lab_r373.some_function(INTEGER)
TO lab_r373_order_reader;
~~~

The snippet above only illustrates syntax; `some_function` must be created before executing it.

### 16.1. Create a Read-Only Function

~~~sql
CREATE OR REPLACE FUNCTION lab_r373.paid_order_count()
RETURNS BIGINT
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $fn$
    SELECT COUNT(*)
    FROM lab_r373.orders
    WHERE order_status = 'PAID';
$fn$;
~~~

`SECURITY INVOKER` means the routine executes in the caller's privilege context, according to PostgreSQL rules. A role with EXECUTE privilege that **lacks read access to the columns referenced in the function body** can still hit `permission denied` when the function runs. **EXECUTE is not a pass that bypasses table privileges** for SECURITY INVOKER functions.

### 16.2. Functions Can Grant EXECUTE to PUBLIC by Default

In PostgreSQL, EXECUTE on newly created functions is typically granted to PUBLIC by default, unless the creator role's default privileges have been changed.

To restrict this function to only the reporting group:

~~~sql
REVOKE ALL PRIVILEGES
ON FUNCTION lab_r373.paid_order_count()
FROM PUBLIC;

GRANT EXECUTE
ON FUNCTION lab_r373.paid_order_count()
TO lab_r373_order_reader;
~~~

In real deployments, **create the function and REVOKE PUBLIC privileges inside the same transaction**, to avoid a window where the new function exists before its access is locked down.

### 16.3. CREATE FUNCTION Can Create Privilege Paths

If a function reads sensitive tables with owner privileges and is granted EXECUTE too broadly, users without direct table SELECT can still extract data through the function's output. Therefore, review **function bodies and outputs**, not just direct table SELECT grants.

## 17. SECURITY DEFINER: Powerful Tool, Carries Risk

PostgreSQL provides:

- `SECURITY INVOKER`: executes with the privileges of the caller (common default).
- `SECURITY DEFINER`: executes with the privileges of the **routine's owner** according to PostgreSQL rules.

### 17.1. Controlled Example: Returning Only the Total Customer Count

If an application is not allowed to see email addresses but needs the **number of customers**, the routine owner can expose an API returning **an aggregate count**:

~~~sql
BEGIN;

CREATE OR REPLACE FUNCTION lab_r373.customer_count()
RETURNS BIGINT
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, lab_r373, pg_temp
AS $fn$
    SELECT COUNT(*)
    FROM lab_r373.customers;
$fn$;

REVOKE ALL PRIVILEGES
ON FUNCTION lab_r373.customer_count()
FROM PUBLIC;

GRANT EXECUTE
ON FUNCTION lab_r373.customer_count()
TO lab_r373_order_reader;

COMMIT;
~~~

When the reporting role calls:

~~~sql
SELECT lab_r373.customer_count() AS number_of_customers;
~~~

on the initial data, the result is **3**. The function does not return customer emails or names.

### 17.2. Why Pin search_path?

A high-privilege `SECURITY DEFINER` function can be abused if table or function names are not resolved in trusted schemas, or if an untrusted user can create a same-named object in a schema appearing earlier in `search_path`.

In the example above:

1. **Schema-qualify** the source table as `lab_r373.customers`.
2. Pin `search_path` to trusted schemas, placing `pg_temp` last as a safe strategy.
3. Do not grant `CREATE ON SCHEMA lab_r373` to untrusted accounts.
4. Do not use dynamic SQL concatenating untrusted input directly.

**SECURITY DEFINER is not a casual way to "fix permission denied errors."** It expands the privileges exercisable through the routine; you must audit **inputs, outputs, call paths, side effects, and owner privileges**.

### 17.3. RLS and SECURITY DEFINER Must Be Considered Together

If the function owner can bypass RLS policies on the source table (for example, as the table owner under certain conditions, a superuser, or `BYPASSRLS`), a SECURITY DEFINER function may return different data than the caller querying the same table directly. **Do not assume the caller's RLS automatically applies unchanged inside every SECURITY DEFINER function.**

## 18. Regular View Privileges: Creating a Narrow Interface

A view can expose only **the columns needed for reading**:

~~~sql
CREATE VIEW lab_r373.customer_directory AS
SELECT
    customer_id,
    customer_code,
    full_name
FROM lab_r373.customers;

GRANT SELECT
ON lab_r373.customer_directory
TO lab_r373_order_reader;
~~~

The reporting role can query:

~~~sql
SELECT customer_code, full_name
FROM lab_r373.customer_directory
ORDER BY customer_code;
~~~

### 18.1. View Privileges and Underlying Table Privileges Differ

Under traditional PostgreSQL default behavior, access to source tables inside a view generally relies on the privileges of the **view owner**, unless a mode like `security_invoker` in PostgreSQL 15+ is used in a supported context.

Thus, a role **not allowed to SELECT the email column directly** can still use a granted view, and the view only returns the columns the creator exposed. Conversely, if a view accidentally does `SELECT *` including email, granting SELECT on the view can leak data even when the role cannot read the base table directly.

### 18.2. Views Do Not Replace All Security Policies

A filtering view can be part of an access layer, but to guarantee tenant isolation across various queries, you must evaluate **RLS, security_invoker, underlying table privileges, owner privileges, and other access paths**. Do not assume adding `WHERE tenant_id = ...` inside an arbitrary view is sufficient against every threat model.

## 19. Default Privileges: ALTER DEFAULT PRIVILEGES

Problem: you granted SELECT on all reporting tables today, but **tomorrow a new table is deployed**. Privileges granted on existing tables **do not automatically apply** to new tables unless a default policy is configured.

In PostgreSQL:

~~~sql
-- Grants on tables ALREADY existing in the schema:
GRANT SELECT ON ALL TABLES IN SCHEMA lab_r373
TO lab_r373_order_reader;
~~~

**This statement is too broad for this lesson's example**, because it also grants table-wide SELECT on `customers` including email, `audit_events`, and unrelated future tables. **Do not run** the statement above in the sandbox if your goal is to maintain a minimum column-level policy.

### 19.1. Current Privileges vs. Future Object Privileges Are Two Separate Problems

To illustrate granting defaults only on a reporting area:

~~~sql
CREATE SCHEMA lab_r373_reporting;

GRANT USAGE ON SCHEMA lab_r373_reporting
TO lab_r373_order_reader;

ALTER DEFAULT PRIVILEGES
IN SCHEMA lab_r373_reporting
GRANT SELECT ON TABLES
TO lab_r373_order_reader;
~~~

`ALTER DEFAULT PRIVILEGES` here applies to **future objects created by the role running the command** in the specified schema; it does not automatically apply to every other creator role. If a deployment pipeline uses a different role, default privileges must be configured **for that exact creator role**, with appropriate administrative permissions.

### 19.2. Test With a New Table

~~~sql
CREATE TABLE lab_r373_reporting.monthly_totals (
    month_start DATE NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
);
~~~

If the table is created by the **same role that set the default privileges**, the `lab_r373_order_reader` group can receive SELECT on the new table through default privileges.

Not every table in a business-data schema should be open to SELECT for a reporting role. Using a **dedicated reporting schema, audited views, or explicit grants** reduces the risk of exposing sensitive columns.

### 19.3. ALTER DEFAULT PRIVILEGES Is Not Retroactive

Existing tables **do not automatically change privileges** just because you configure default privileges later. You must run separate GRANT/REVOKE statements for older objects. PostgreSQL also has different rules for **global per-creator** default privileges versus **schema-specific additions**, especially when revoking default privileges on functions.

### 19.4. Default EXECUTE Privileges on Functions Must Be Scoped Properly

If you want new functions created by the **current creator role** not to automatically grant EXECUTE to PUBLIC, one pattern is:

~~~sql
-- Run as the role that will CREATE functions in the future, after evaluating
-- the privilege policy for that role.
ALTER DEFAULT PRIVILEGES
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
~~~

This adjusts **default privileges at the appropriate scope of the creator role**, which is different from `REVOKE EXECUTE` on an existing function. In PostgreSQL, a schema-scoped `REVOKE` **cannot remove a global default privilege** simply by adding `IN SCHEMA ...` if the PUBLIC privilege comes from the global default.

**Do not change default privileges of an owner/deploy role in production** without auditing which functions and applications rely on EXECUTE.

## 20. Row-Level Security: Restricting Rows, Not Just Columns

Granting SELECT on a multi-tenant table may still be unsafe: a role might see rows belonging to **every tenant**. PostgreSQL supports **row-level security (RLS)**, adding policies that determine **which rows can be read or modified** based on role and conditions.

### 20.1. Multi-Tenant Sample Data

~~~sql
CREATE TABLE lab_r373.tenant_documents (
    doc_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_role TEXT NOT NULL,
    title TEXT NOT NULL
);

INSERT INTO lab_r373.tenant_documents (tenant_role, title)
VALUES
    ('lab_r373_tenant_a', 'Contract for A'),
    ('lab_r373_tenant_a', 'Report for A'),
    ('lab_r373_tenant_b', 'Contract for B');
~~~

Create two test tenant accounts:

~~~sql
CREATE ROLE lab_r373_tenant_a LOGIN;
CREATE ROLE lab_r373_tenant_b LOGIN;

GRANT USAGE ON SCHEMA lab_r373
TO lab_r373_tenant_a, lab_r373_tenant_b;

GRANT SELECT
ON lab_r373.tenant_documents
TO lab_r373_tenant_a, lab_r373_tenant_b;

GRANT INSERT (tenant_role, title)
ON lab_r373.tenant_documents
TO lab_r373_tenant_a, lab_r373_tenant_b;

GRANT UPDATE (title)
ON lab_r373.tenant_documents
TO lab_r373_tenant_a, lab_r373_tenant_b;
~~~

Without RLS, both roles have been granted SELECT on the **entire table**. We will constrain them by the effective role.

### 20.2. Enable RLS

~~~sql
ALTER TABLE lab_r373.tenant_documents
ENABLE ROW LEVEL SECURITY;
~~~

When RLS is enabled without a policy covering an operation for a normal role, PostgreSQL applies **default-deny** to rows under RLS rules, except for bypass cases.

### 20.3. SELECT Policy

~~~sql
CREATE POLICY lab_r373_tenant_select
ON lab_r373.tenant_documents
FOR SELECT
TO lab_r373_tenant_a, lab_r373_tenant_b
USING (tenant_role = CURRENT_USER);
~~~

`USING` specifies that a row **is visible** when `tenant_role` equals the effective role name. On account `lab_r373_tenant_a`:

~~~sql
-- Execute using a tenant_a connection or SET ROLE when permitted.
SELECT doc_id, tenant_role, title
FROM lab_r373.tenant_documents
ORDER BY doc_id;
~~~

Under this policy, role A sees only **A's two documents**, and role B sees only **B's one document**, assuming no other policies, bypasses, or extra privileges alter the outcome.

### 20.4. INSERT and UPDATE Policies

~~~sql
CREATE POLICY lab_r373_tenant_insert
ON lab_r373.tenant_documents
FOR INSERT
TO lab_r373_tenant_a, lab_r373_tenant_b
WITH CHECK (tenant_role = CURRENT_USER);

CREATE POLICY lab_r373_tenant_update
ON lab_r373.tenant_documents
FOR UPDATE
TO lab_r373_tenant_a, lab_r373_tenant_b
USING (tenant_role = CURRENT_USER)
WITH CHECK (tenant_role = CURRENT_USER);
~~~

- `USING` on UPDATE checks **existing rows allowed to be targeted**.
- `WITH CHECK` checks that **the resulting new row after the operation** still satisfies the policy.
- These complement **GRANT UPDATE** on the `title` column; a role cannot change `tenant_role` to another tenant simply because the policy exists.

There is no GRANT DELETE and no DELETE policy in this lesson, so tenant roles **cannot delete documents** with the granted privileges alone.

### 20.5. Owners and BYPASSRLS

In PostgreSQL, **superusers and roles with `BYPASSRLS`** can bypass RLS. Normal **table owners** also bypass RLS by default; `ALTER TABLE ... FORCE ROW LEVEL SECURITY` subjects the owner to policies in applicable cases, though it does not restrict a superuser with RLS.

Therefore, **never test RLS as the owner and conclude the application will see the same thing**. Always test under an actual restricted role.

### 20.6. Conditions Based on current_user Require Tight Membership Design

The illustrative policy relies on `CURRENT_USER`. In a real system:

- If one account is allowed to `SET ROLE` to **both tenants**, it can switch context and view data for whichever role it picks; that is a **membership authorization flaw**, not tenant protection.
- If an account only inherits a tenant role without `SET ROLE`, `CURRENT_USER` may still be the base account name, not matching `tenant_role`; clear identity mapping is required.
- Do not write a policy relying on a session variable like `current_setting('app.tenant_id')` and assume it is safe if the same account can freely run `SET app.tenant_id` to another tenant without control.
- For real multi-tenant systems, tenant identity must be **bound by a trusted component**, with strict role controls, standardized privileges, and testing across all view/function access paths.

**RLS does not replace table privileges, input validation, key constraints, or authentication policies.**

## 21. Privileges and SQL Injection Vulnerabilities

The principle of least privilege **reduces the impact** when a program is exploited, but **does not prevent SQL injection**.

### 21.1. Wrong: Concatenating User Input Into SQL

~~~java
// INCORRECT:
String sql = "SELECT order_id FROM lab_r373.orders "
           + "WHERE order_status = '" + userInput + "'";
~~~

If input is concatenated directly into a SQL statement, a malicious user can alter the expression's structure. Even if the DB account only has SELECT, injection can still read **more data than intended** within the remaining privilege scope.

### 21.2. Right: Using Bind Parameters

~~~java
String sql =
    "SELECT order_id FROM lab_r373.orders WHERE order_status = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, userInput);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("order_id"));
        }
    }
}
~~~

This is an **illustrative Java/JDBC snippet** assuming a valid `connection` and imports, not a complete Java program. A prepared statement passes `userInput` as **data**, never concatenating it into SQL syntax.

### 21.3. Combining Two Layers of Defense

~~~text
Prepared statement
   -> prevents input from turning into arbitrary SQL

Least privilege
   -> if a flaw remains, the account still only holds
      its permitted set of privileges
~~~

The two layers **complement each other** and do not replace one another. You also need endpoint controls, business-level authorization, RLS where appropriate, logging, and error handling that does not leak sensitive details.

## 22. Passwords, Service Accounts, and Privilege Lifecycle

The principle of least privilege also applies to **lifetime and degree of sharing**:

1. **Do not share** a single powerful database account across web apps, ETL, dashboards, and deployment tools.
2. **Do not store real passwords** in source code, documentation, CI logs, or unprotected config files.
3. Use secret managers, dedicated service accounts, or organization-approved authentication methods.
4. Maintain processes for **rotating, revoking, and disabling credentials** upon incidents or when staff leave a team.
5. Do not grant permanent privileges when the need is temporary; use time-bound or approval-based privilege workflows.
6. Periodically audit orphaned roles, redundant grants, overly broad memberships, and privileged functions.

### 22.1. CREATEROLE Is Not for Applications

An order-taking app **does not need to create new roles**, **re-grant privileges**, or **create databases**. If the application creates customer accounts in a web UI, those are typically **application-layer identities**, not necessarily a separate PostgreSQL role per customer.

### 22.2. Migrations Should Run Under a Separate Identity

A deployment tool may need to create indexes, add columns, or update views. Separate the **migration principal** from the **runtime principal**:

~~~text
CI/CD migration account -> controlled DDL
Application runtime     -> restricted DML
Reporting service       -> restricted SELECT
Audit service           -> INSERT audit / or read audit per role
~~~

Schema changes should undergo dependency checks, version control, and proper rollback mechanisms—not simply "GRANT ALL to the app to make migrations convenient."

## 23. Checking Privileges Using PostgreSQL System Catalogs and Functions

### 23.1. List Role Attributes

~~~sql
SELECT
    rolname,
    rolcanlogin,
    rolsuper,
    rolcreatedb,
    rolcreaterole,
    rolbypassrls
FROM pg_roles
WHERE rolname LIKE 'lab_r373_%'
ORDER BY rolname;
~~~

This query reveals which roles have LOGIN, SUPERUSER, CREATEDB, CREATEROLE, or BYPASSRLS. `pg_roles` is a **PostgreSQL** catalog and has no identically named equivalent in MySQL/SQL Server/Oracle.

### 23.2. Check Schema Privileges

~~~sql
SELECT
    has_schema_privilege(
        'lab_r373_report_login',
        'lab_r373',
        'USAGE'
    ) AS report_can_use_schema;
~~~

Returns a BOOLEAN reflecting effective privileges at check time, factoring in relevant grant mechanisms rather than just reading a single GRANT row.

### 23.3. Check Column Privileges

~~~sql
SELECT
    has_column_privilege(
        'lab_r373_report_login',
        'lab_r373.customers',
        'customer_code',
        'SELECT'
    ) AS can_read_code,
    has_column_privilege(
        'lab_r373_report_login',
        'lab_r373.customers',
        'email',
        'SELECT'
    ) AS can_read_email;
~~~

Based on the lesson's GRANTs and assuming no other grant paths, we expect:

| can_read_code | can_read_email |
| --- | --- |
| true | false |

This checks **column privileges**; it does not tell you whether row data is filtered by RLS.

### 23.4. Check Table and Function Privileges

~~~sql
SELECT
    has_table_privilege(
        'lab_r373_audit_login',
        'lab_r373.audit_events',
        'SELECT'
    ) AS auditor_can_read_events,
    has_function_privilege(
        'lab_r373_report_login',
        'lab_r373.customer_count()',
        'EXECUTE'
    ) AS report_can_call_customer_count;
~~~

Both values are expected to be **true** if the grant script ran successfully and role inheritance is active as designed.

### 23.5. View Grants in information_schema

~~~sql
SELECT
    table_schema,
    table_name,
    grantee,
    privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'lab_r373'
ORDER BY table_name, grantee, privilege_type;
~~~

Metadata in `information_schema` is often filtered by **the querying user's privileges**. Do not conclude a system has no grants just because a restricted account cannot see all metadata rows.

### 23.6. \du and \dp Are psql Commands, Not Standard SQL

When using **psql**, you can run:

~~~text
\du
\dp lab_r373.*
~~~

These are **psql meta-commands**, not SQL statements you can send verbatim through every JDBC driver or SQL editor. In other tools, use the corresponding catalog views and functions.

## 24. How to Investigate a permission denied Error

Suppose an application reports:

~~~text
ERROR: permission denied for schema lab_r373
~~~

Check step by step:

1. **Who is the connection?** Check `current_user` and `session_user`.
2. **Does it have CONNECT on the database?** Based on the account and existing PUBLIC policy.
3. **Does it have USAGE on the schema?** Use `has_schema_privilege(...)`.
4. **Does it have privileges on the object or column?** Use `has_table_privilege`/`has_column_privilege`.
5. **Does it have read access to columns used in WHERE/RETURNING?**
6. **Does it use a sequence or function?** Check `USAGE`/`EXECUTE`.
7. **Is RLS filtering rows?** A SELECT returning 0 rows is not necessarily a permission error; it may be filtered by a policy.
8. **Are there privileges from other memberships/PUBLIC?** If so, revoking one grant may not suffice.

**Do not reflexively fix it with `GRANT ALL PRIVILEGES`.** Identify **the exact missing privilege**, then update the appropriate group role according to the business matrix.

### 24.1. Errors Can Be Caused by search_path

When an application queries `SELECT * FROM orders` while the table actually resides in `lab_r373.orders`, the error may be **relation not found** due to `search_path`, rather than a missing SELECT privilege. Use explicit schema names in diagnostic SQL.

### 24.2. Errors Inside a PostgreSQL Transaction

If a statement fails with permission denied after `BEGIN`, the transaction may enter an aborted state. Before retrying:

~~~sql
ROLLBACK;
~~~

Do not lump multiple "expected-to-fail" statements into a single transaction and treat later failures as proof about granted privileges.

## 25. Broad-Privilege Pitfalls

### 25.1. GRANT ALL on a Table Is Not Superuser, Yet Still Too Broad

~~~sql
-- DO NOT GRANT BY DEFAULT FOR RUNTIME:
-- GRANT ALL PRIVILEGES ON lab_r373.orders
-- TO lab_r373_app_login;
~~~

`ALL PRIVILEGES` is scoped **to the object type** and does not turn a role into SUPERUSER. Yet on a table, it can still grant far more actions than the app needs, such as `DELETE`, `TRUNCATE`, or `REFERENCES`/`TRIGGER` under PostgreSQL semantics.

### 25.2. GRANT ON ALL TABLES IN SCHEMA Does Not Restrict Columns

~~~sql
-- DO NOT GRANT IN EXAMPLES WITH SENSITIVE EMAILS:
-- GRANT SELECT ON ALL TABLES IN SCHEMA lab_r373
-- TO lab_r373_order_reader;
~~~

It applies table-level privileges to **all eligible existing objects** in the schema, including tables containing emails. Do not use it when a role only needs certain columns or certain tables.

### 25.3. Schema CREATE Privilege Expands Attack Surface

If a runtime role can create functions or tables in a schema referenced by a `SECURITY DEFINER` routine via `search_path`, it creates object-shadowing risks. Restrict CREATE to trusted schemas, use schema-qualified names, and set a safe `search_path`.

### 25.4. Owner Privileges Can Defeat Least-Privilege Design

Do not use the runtime account to create and own all production tables. An owner has management capabilities far beyond `GRANT SELECT/UPDATE`; REVOKE cannot strip an owner's special management rights.

### 25.5. View/Function Privileges Are Also Data-Access Privileges

An account without SELECT on the customers table that has EXECUTE on a `SECURITY DEFINER` function returning all emails can still read those emails. Evaluate **outputs and execution semantics** of views and functions, not just direct table privileges.

## 26. Differences Across SQL Dialects

The concepts of **users, roles, grant/revoke, and least privilege** apply broadly, though syntax and identity layers vary.

### 26.1. PostgreSQL

Patterns:

~~~sql
CREATE ROLE report_reader NOLOGIN;
CREATE ROLE app_user LOGIN;
GRANT report_reader TO app_user;

GRANT USAGE ON SCHEMA some_schema TO report_reader;
GRANT SELECT (id, status)
ON some_schema.orders TO report_reader;

REVOKE SELECT (status)
ON some_schema.orders FROM report_reader;
~~~

PostgreSQL uses a unified role system; it has schema `USAGE`/`CREATE`, table/column privileges, function `EXECUTE`, `PUBLIC`, `ALTER DEFAULT PRIVILEGES`, and RLS. `REVOKE` is not an explicit DENY.

### 26.2. MySQL

MySQL typically identifies accounts by a **username + host** pair. Illustrative MySQL 8.0 example:

~~~sql
-- MySQL illustration: accounts by user@host.
CREATE ROLE 'app_reader';

-- No password provisioned for this account in the lesson.
CREATE USER 'report_user'@'localhost';

GRANT SELECT
ON training_db.orders
TO 'app_reader';

GRANT 'app_reader' TO 'report_user'@'localhost';
~~~

MySQL has **active/default roles**, so being granted role membership does not necessarily mean the role is activated in every session or configuration. Schema/table/column privileges and server-wide privileges must be verified for your exact version.

MySQL **does not use PostgreSQL's `USAGE ON SCHEMA` semantics**; MySQL's `GRANT USAGE` generally relates to an account having no extra privileges, rather than a namespace privilege for schema access as in PostgreSQL.

### 26.3. SQL Server

SQL Server has a hierarchy:

~~~text
Server login
     |
     v
Database user
     |
     v
Database role
     |
     v
Object permissions
~~~

T-SQL example:

~~~sql
-- SQL Server illustration, assuming the database user is properly created.
CREATE ROLE order_reader;

ALTER ROLE order_reader ADD MEMBER report_user;

GRANT SELECT ON OBJECT::dbo.Orders TO order_reader;

-- SQL Server has DENY, unlike PostgreSQL.
DENY DELETE ON OBJECT::dbo.Orders TO order_reader;
~~~

SQL Server supports `GRANT`, `REVOKE`, and **`DENY`**, along with permissions on **securables** (server, database, schema, object, column). `DENY` has precedence and exception rules by object and membership; you cannot copy this concept directly to PostgreSQL as an equivalent command.

SQL Server provides row-level security via **security policies** and predicate functions, differing from PostgreSQL's `CREATE POLICY ... USING` syntax.

### 26.4. Oracle Database

Oracle has **database users and roles**, system privileges, and object privileges:

~~~sql
-- Oracle illustration, role/object created by an authorized account.
CREATE ROLE order_reader;
GRANT SELECT ON app_owner.orders TO order_reader;

-- Account/role receives membership per administrative workflow.
-- GRANT order_reader TO report_user;
~~~

Oracle typically associates a **schema** with a database user and has specific rules regarding **roles inside definer-rights PL/SQL**: privileges granted via roles may not be active inside certain stored PL/SQL contexts, requiring **direct grants** to the owner/routine as needed. Do not assume that granting a role to a user lets every stored procedure of that user read all tables granted to the role.

Oracle provides Virtual Private Database (VPD) and row-level policy options that differ from PostgreSQL RLS.

### 26.5. SQLite

SQLite does not have a **database server with native CREATE ROLE, GRANT, and REVOKE** like PostgreSQL. Access to the database file depends primarily on the operating system, application, connection workflow, and any added protections.

~~~sql
-- THE FOLLOWING ARE NOT NATIVE SQLITE SYNTAX:
-- CREATE ROLE app_reader;
-- GRANT SELECT ON orders TO app_reader;
~~~

If a SQLite application needs multiple user roles, authentication and authorization are usually implemented at the **application layer**, combined with file permissions, data isolation, and safe queries. Do not rely on an app account seeing only one button in the UI to protect a SQLite file if users can access the database file directly.

### 26.6. Quick Comparison Table

| Topic | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Users and roles | Unified roles, `LOGIN`/`NOLOGIN` | `user@host` accounts and roles | Login, database user, roles | Database users and roles | No native server role system |
| GRANT/REVOKE | Yes | Yes | Yes | Yes | No equivalent native syntax |
| Explicit DENY | No general object DENY | Not equivalent to PostgreSQL/SQL Server | **Yes** | Unlike SQL Server | No |
| Namespace/schema privileges | `USAGE`, `CREATE` | Granted by database/schema in MySQL style | Schema securable | System/object privileges per Oracle model | File/app permissions |
| Role membership | Yes, inheritance/SET per version rules | Active/default roles | Database/server role memberships | Role grants | Not native |
| Row filtering in DB | RLS policy | Varies by product/design | Row-Level Security policy | VPD / security features | Usually in app |
| Can functions run with owner rights? | `SECURITY DEFINER` | `SQL SECURITY DEFINER` per MySQL rules | `EXECUTE AS` and other mechanisms | Definer/invoker rights | Defined by host application |

**The goal when porting between systems is to preserve the security boundary**, not copy GRANT keywords from one system to another without checking semantics.

## 27. Real-World Permission Design Scenarios

### 27.1. Dashboard Viewing Aggregate Metrics Only

You do not necessarily need to grant SELECT on every row of `orders`. You can provide an **aggregated reporting view** containing only counts and revenue, grant SELECT on the view, and control underlying data permissions per DBMS rules.

### 27.2. Payment Service

A service that only confirms payments may need SELECT on identifier/status columns and conditional UPDATE on specific columns. Do not grant DELETE, ALTER TABLE, CREATE ROLE, unrelated PII access, or permission to modify order totals if business rules do not require it.

### 27.3. Data Ingestion Worker

An ETL worker may need INSERT into **staging tables** and SELECT from defined sources. If data must move to core tables, permit it through a **specific role or routine** with transactions and auditing—do not default to using an account that owns the entire database.

### 27.4. Data Analytics Team

Analysts can read an **analytics schema** containing anonymized or aggregated data without necessarily accessing schemas holding raw customer data directly. When exception access is needed, use proper approvals, expiration, and logging.

### 27.5. Employee Departure or Department Transfer

Revoke membership from old groups, disable or handle the account per organizational policy, revoke tokens/credentials, and audit direct grants. Do not merely remove the person from a UI list while the database account and secrets remain active.

## 28. Common Mistakes

| Misconception or action | Problem | Remediation |
| --- | --- | --- |
| Being able to log in means being able to read all tables | Authentication differs from authorization | Check schema and object privileges |
| Creating a NOLOGIN role and trying to log in directly | NOLOGIN lacks LOGIN capability | Create a LOGIN account and grant appropriate membership |
| Granting SUPERUSER to the app to clear permission denied | Breaks all security boundaries | Identify the exact privilege needed |
| Running `GRANT ALL ON ALL TABLES` for reporting | Exposes too many tables and sensitive columns | Grant only required tables/columns/views |
| Granting SELECT on `customers` when only name is needed | Exposes email and future columns | Column-level SELECT or a narrow view |
| Granting schema USAGE and assuming it suffices to read tables | USAGE is not SELECT | Also grant appropriate object privileges |
| Granting table SELECT without schema USAGE | Cannot reference the table via that privilege path | Verify both layers |
| Granting UPDATE on all of `orders` just to change status | Allows modifying amount or `customer_id` | `GRANT UPDATE (order_status)` |
| UPDATE with WHERE using a column lacking SELECT | Can trigger permission denied | Grant SELECT on columns needed in conditions |
| INSERT into a SERIAL table fails on sequence | INSERT privilege does not imply sequence privilege | Check required sequence `USAGE` |
| Revoking one GRANT while privilege remains | Membership/PUBLIC/other grant paths | Audit effective privileges and all grants |
| Assuming PostgreSQL REVOKE is an absolute DENY | No general DENY exists | Remove all unwanted privilege sources |
| App runtime owns the tables | Owner has special management privileges | Separate deploy/owner from runtime |
| Forgetting PUBLIC privileges on functions | Functions may default to broad EXECUTE | REVOKE PUBLIC and GRANT explicitly |
| Leaving a SECURITY DEFINER function with an unsafe `search_path` | Object-name shadowing can be exploited | Pin `search_path` and schema-qualify |
| Granting `CREATE ON SCHEMA` to untrusted users | Increases object-shadowing risk | Restrict CREATE |
| Enabling RLS and testing as superuser | Superuser bypasses policies | Test under a restricted role |
| RLS relying on a user-settable tenant ID | User can change the tenant ID | Use a trusted, securely bound tenant identity |
| App holds membership in both tenant roles | Can `SET ROLE` to the other tenant | Strictly separate roles/permission sets |
| Thinking a low-privilege app role alone prevents SQL injection | Injection can still read/write within remaining privileges | Prepared statements + least privilege |
| Storing role passwords in a repository | Credential exposure | Secret manager / secure provisioning |
| Setting default privileges on a schema containing PII | New tables may be exposed automatically | Separate reporting schemas / creator roles |
| Thinking ALTER DEFAULT PRIVILEGES updates old tables | Primarily affects future objects | GRANT/REVOKE existing objects separately |
| Role membership grants immediate access in every context | INHERIT/SET/active roles vary | Check effective role per DBMS |
| Concluding SELECT is missing because 0 rows returned | RLS may be filtering rows | Distinguish permission errors from policy filtering |
| Forgetting function EXECUTE in view/routine paths | Multiple object layers involved | Check all relevant privilege layers |
| Testing a failing query inside a transaction and continuing | PostgreSQL transaction becomes aborted | `ROLLBACK` before continuing tests |
| Bringing PostgreSQL `GRANT USAGE` schema syntax to MySQL | Different SQL dialect semantics | Write privileges per the target DBMS |
| Thinking SQLite has server-side CREATE ROLE/GRANT | SQLite does not support this natively | Enforce controls via app and file permissions |

## 29. Practice Exercises With Solutions

These exercises build on schema `lab_r373` and the roles already created. Exercises that create or revoke privileges must be performed **in a sandbox by an authorized owner/administrator**. Error-producing example queries are clearly marked so you do not halt an entire transaction mid-way.

### Exercise 1 — Distinguish Authentication and Authorization

**Scenario:** An application account connects to PostgreSQL successfully but receives `permission denied for table customers`.

**Solution:** Authentication **succeeded**, but **object privileges are insufficient**. Check `current_user`, schema `USAGE`, table/column privileges, membership, RLS, and what is actually needed. Do not escalate to SUPERUSER.

### Exercise 2 — LOGIN and NOLOGIN

**Requirement:** Create a read-only group role that cannot log in directly.

**Solution:**

~~~sql
-- Only run if the name does not already exist.
CREATE ROLE lab_r373_ex_readonly NOLOGIN;
~~~

`NOLOGIN` is appropriate for permission groups. Real users log in using accounts configured with authentication and receive membership in the group.

### Exercise 3 — Grant Membership

**Requirement:** Grant the group `lab_r373_ex_readonly` to `lab_r373_report_login`.

**Solution:**

~~~sql
GRANT lab_r373_ex_readonly
TO lab_r373_report_login;
~~~

This grants membership; **it does not automatically grant SELECT to the group**. You must GRANT SELECT on appropriate objects to `lab_r373_ex_readonly` if the group is to have actual read access.

### Exercise 4 — Schema USAGE Without SELECT

**Scenario:** A role has `USAGE ON SCHEMA lab_r373` but does not yet have `SELECT` on `lab_r373.orders`.

**Solution:** The role **cannot read the table** from schema USAGE alone. It still needs `SELECT` on the table/columns, or appropriate privileges through a controlled view/function.

### Exercise 5 — Allow Reading Only Customer Code and Name

**Requirement:** Grant `lab_r373_ex_readonly` permission to view customer code and name, but not email.

**Solution:**

~~~sql
GRANT USAGE ON SCHEMA lab_r373
TO lab_r373_ex_readonly;

GRANT SELECT (
    customer_id, customer_code, full_name
)
ON lab_r373.customers
TO lab_r373_ex_readonly;
~~~

Do not grant table-wide `SELECT ON lab_r373.customers`. If the account still has access to email via another role or PUBLIC, those paths must also be revoked.

### Exercise 6 — Count PAID Orders Using Granted Columns

**Requirement:** Using the reporting account in this lesson, count PAID orders from `orders`.

**Solution:**

~~~sql
SELECT COUNT(*) AS paid_orders
FROM lab_r373.orders
WHERE order_status = 'PAID';
~~~

The result is **2** on the initial data. The account must have read access to `order_status`, schema USAGE, and any applicable policies. It does not need SELECT on `email` to compute this.

### Exercise 7 — INSERT With Column Grants

**Requirement:** Insert an order for customer 3 with status NEW and amount 45000 into `orders` using the writer role; omit identity and `created_at` columns.

**Solution:**

~~~sql
BEGIN;
INSERT INTO lab_r373.orders(
    customer_id, order_status, total_amount
) VALUES (3, 'NEW', 45000.00);
ROLLBACK;
~~~

The writer role has INSERT on those three columns; `order_id` is generated by identity and `created_at` has a DEFAULT. Rolling back avoids persisting the test order.

### Exercise 8 — Update Status Only

**Requirement:** Update order 2 from NEW to PAID if its status is still NEW.

**Solution:**

~~~sql
BEGIN;
UPDATE lab_r373.orders
SET order_status = 'PAID'
WHERE order_id = 2 AND order_status = 'NEW'
RETURNING order_id, order_status;
ROLLBACK;
~~~

The role needs UPDATE on `order_status` and SELECT on the columns used in WHERE/RETURNING. It does not need UPDATE on `total_amount`.

### Exercise 9 — Denied Operation

**Requirement:** The writer role tries to change `total_amount` of order 1; according to the permission matrix, what happens?

**Solution:** Assuming it only received the lesson's grants and has no other path, PostgreSQL **denies** it because UPDATE on `total_amount` is missing. This is the intended outcome of least privilege.

### Exercise 10 — REVOKE Membership

**Requirement:** Remove `lab_r373_report_login` from the `lab_r373_order_reader` group.

**Illustrative solution:**

~~~sql
-- Only run if you want to modify actual sandbox permissions.
REVOKE lab_r373_order_reader
FROM lab_r373_report_login;
~~~

Membership is withdrawn. If the account still has direct privileges, privileges via another group, or PUBLIC, it may still read some objects. To continue later exercises, an admin can re-grant the role per policy.

### Exercise 11 — PUBLIC

**Question:** If you run `GRANT SELECT ON lab_r373.customers TO PUBLIC`, who receives access?

**Solution:** `PUBLIC` represents **all roles** in PostgreSQL. Any role that has the other required privileges, such as schema USAGE, can use that SELECT. This is far too broad for a table containing emails, so **do not run** it on sensitive data.

### Exercise 12 — Sequence Privileges

**Requirement:** Allow the writer group to fetch numbers from `lab_r373.ticket_counter` using `nextval`, without granting all sequence privileges.

**Solution:**

~~~sql
GRANT USAGE ON SEQUENCE lab_r373.ticket_counter
TO lab_r373_order_writer;
~~~

`nextval` matches sequence `USAGE`; tables and sequences have separate privilege systems.

### Exercise 13 — Function Privileges

**Requirement:** Allow only the reporting group to call `lab_r373.customer_count()`; do not leave PUBLIC with EXECUTE from the default grant.

**Solution:**

~~~sql
REVOKE ALL PRIVILEGES
ON FUNCTION lab_r373.customer_count()
FROM PUBLIC;

GRANT EXECUTE
ON FUNCTION lab_r373.customer_count()
TO lab_r373_order_reader;
~~~

A SECURITY DEFINER function still requires reviewing inputs/outputs and `search_path` because it can run with the owner's privileges.

### Exercise 14 — ALTER DEFAULT PRIVILEGES

**Question:** Does `ALTER DEFAULT PRIVILEGES IN SCHEMA lab_r373_reporting GRANT SELECT ON TABLES TO ...` automatically grant SELECT on tables created yesterday?

**Solution:** **No.** It applies to **future objects created by the matching creator role**. Existing tables require separate `GRANT` statements. Do not set default SELECT on a schema containing PII unless every future table is meant to be exposed.

### Exercise 15 — RLS: What Does A See?

**Scenario:** `lab_r373_tenant_a` has SELECT on `tenant_documents`, with RLS policy `USING (tenant_role = CURRENT_USER)`.

**Solution:** When the effective role is actually `lab_r373_tenant_a`, on the sample data it sees **A's two documents** and does not see B's document. If tested as the table owner or superuser, results may differ due to RLS bypass; always test using the restricted account.

### Exercise 16 — RLS: INSERT Tenant B From Tenant A

**Requirement:** Tenant A tries to INSERT a row with `tenant_role = 'lab_r373_tenant_b'`. What happens?

**Solution:** The INSERT policy `WITH CHECK (tenant_role = CURRENT_USER)` must be satisfied. With `CURRENT_USER = lab_r373_tenant_a`, B's row **fails the policy** and is rejected, assuming no other policies or bypasses broaden access.

### Exercise 17 — SECURITY INVOKER and DEFINER

**Requirement:** Explain why a SECURITY DEFINER function can read source data that the caller cannot SELECT directly.

**Solution:** The function can run with the **owner's privileges**, whereas SECURITY INVOKER uses the caller's privileges. Therefore, grant EXECUTE only when the function's output and behavior are strictly controlled; schema-qualified SQL and a safe `search_path` are especially important.

### Exercise 18 — SQL Injection and Least Privilege

**Question:** An application only has SELECT on orders, yet concatenates `userInput` directly into WHERE. Does that eliminate SQL injection risk?

**Solution:** **No.** Least privilege limits the scope of data that can be abused, but the SQL injection vulnerability still exists. Use prepared statements/bind parameters, business authorization checks, and RLS when needed.

### Exercise 19 — Check Column Privileges

**Requirement:** Use PostgreSQL to check whether the reporting account has SELECT on the `email` column.

**Solution:**

~~~sql
SELECT has_column_privilege(
    'lab_r373_report_login',
    'lab_r373.customers',
    'email',
    'SELECT'
) AS can_read_email;
~~~

Under the lesson's minimal setup, the result is **false** if no other grant expands it. This function checks effective column privileges rather than just inspecting a single GRANT statement.

### Exercise 20 — Migration vs. Runtime Roles

**Requirement:** An order-processing application runs migrations to add columns on each deploy. Should `CREATE ON SCHEMA` and permanent owner rights be granted to the app runtime account?

**Solution:** **No.** Use a **separate deployment account** with scoped DDL privileges and controlled workflows. Runtime only needs minimal INSERT/UPDATE/SELECT; this separates duties and reduces the blast radius of an exploit.

### Exercise 21 — Revoking Privileges From One Path

**Scenario:** `report_user` receives SELECT on a table through both role A and role B. An admin runs REVOKE SELECT from role A.

**Solution:** `report_user` may **still be able to SELECT** via role B. PostgreSQL REVOKE is not an absolute DENY. To remove access, you must inspect all memberships, PUBLIC, direct grants, and owner rights.

### Exercise 22 — Choosing Access Control for SQLite

**Question:** To restrict each employee to reading only part of a SQLite database, can you run native `CREATE ROLE ...; GRANT SELECT ...`?

**Solution:** **No.** SQLite does not provide a server-side GRANT/ROLE system like PostgreSQL. You must design authentication/authorization at the application layer, alongside file permissions and appropriate data separation—do not rely on the UI to protect a directly accessible file.

## 30. Least-Privilege Checklist

Before granting privileges to a user or service, check:

1. **Who is connecting?** Is there a dedicated service account, rather than SUPERUSER/owner?
2. **What is the actual job?** Viewing reports, inserting orders, writing audit logs, or deploying schemas?
3. **What are the minimal objects?** Database, schema, table, view, column, sequence, function?
4. **What are the minimal actions?** SELECT, INSERT, column UPDATE, EXECUTE—is DELETE/CREATE genuinely needed?
5. **What is the data scope?** Is RLS or a row-/column-restricted view needed?
6. **Where do current privileges come from?** Direct grant, membership, inherited role, PUBLIC, owner, SECURITY DEFINER?
7. **Does the new grant allow delegation?** Avoid GRANT OPTION/ADMIN OPTION unless needed.
8. **Has it been tested under the restricted role?** Not just tested as DBA/superuser.
9. **Have denied actions also been tested?** For instance, cannot view email, cannot modify amounts, cannot delete orders.
10. **Are account passwords/secrets managed properly?** Never written to source code or logs.
11. **What privileges will future tables and functions get?** Check default privileges and creator roles.
12. **Are privileges revoked when job roles change?** Maintain auditing, review, rotation, and offboarding processes.

## 31. Summary

| Need | Recommended practice in PostgreSQL |
| --- | --- |
| Define a non-login permission group | `CREATE ROLE ... NOLOGIN` |
| Create a login-capable account | `CREATE ROLE ... LOGIN`, provision authentication securely |
| Assign a permission group to an account | `GRANT group_role TO account_role` |
| Allow referencing a schema | `GRANT USAGE ON SCHEMA ...` |
| Allow creating objects in a schema | `GRANT CREATE ON SCHEMA ...`, only when needed |
| Read only a few columns | `GRANT SELECT (col1, col2) ON table ...` |
| Insert only specific columns | `GRANT INSERT (col1, col2) ON table ...` |
| Update only status | `GRANT UPDATE (status) ON table ...` |
| Draw numbers from a sequence | `GRANT USAGE ON SEQUENCE ...` when appropriate |
| Allow calling a function | `GRANT EXECUTE ON FUNCTION ...` |
| Withdraw a grant | `REVOKE ... FROM role` |
| Control future privileges | `ALTER DEFAULT PRIVILEGES` by creator role/schema |
| Restrict rows by tenant | `ENABLE ROW LEVEL SECURITY` + appropriate policy |
| Verify effective privileges | `has_schema_privilege`, `has_column_privilege`, `has_table_privilege` |
| Avoid granting to everyone | Avoid `PUBLIC`/`ALL PRIVILEGES` unless intentionally designed |
| Prevent privilege escalation via routines | Audit `SECURITY DEFINER`, `search_path`, EXECUTE grants |
| Reduce risk from untrusted input | Prepared statements **and** least privilege |
| Separate deployment and operations | Migration role separate from runtime role |

**Core principle:** Do not ask "how do I grant enough permissions to make the SQL stop failing?", instead ask **"what exact task does this identity need to perform, on which objects, over what data scope, and for how long?"** Create roles by responsibility, issue `GRANT` on the exact objects/columns, check indirect privilege paths, test with restricted accounts, and revoke privileges that are no longer needed. Applied consistently, **least privilege** reduces the risk of data exposure, unintended data modification, and blast radius if an application or credential is compromised.
