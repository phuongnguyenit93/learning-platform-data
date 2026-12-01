# Ownership, Delegation, and Role Inheritance Across DBMSs

An account may be able to read a table without modifying it, edit data without dropping the table, or use read privileges **through a role** without ever receiving a direct `GRANT SELECT`. Someone with read access also does not necessarily have permission to **re-grant** that read access to others.

The topic **"Ownership, Delegation, and Role Inheritance Across DBMSs"** in the chapter **Permissions and Secure SQL** of the **Database SQL** module focuses on three questions:

1. **Ownership:** Who is the *owner* of a database object, and how does ownership differ from a privilege such as `SELECT` or `UPDATE`?
2. **Delegation:** Who can re-grant privileges on a table or grant membership in a role to others?
3. **Inheritance:** Does a user granted a role automatically inherit that role's privileges, or must they activate or switch to the role first?

~~~text
                               Table owner
                              lab375_owner
                                     │
                  GRANT SELECT ON lab375.orders
                                     ▼
                              lab375_reader
                                     │
                    GRANT lab375_reader TO Alice
                             INHERIT TRUE
                                     ▼
                               Alice can read

              Delegation, however, is a separate path:
   owner -- SELECT WITH GRANT OPTION --> delegator
   delegator -------- SELECT ----------> Carol
~~~

Primary examples use **PostgreSQL 16 and later**, where each membership has distinct `INHERIT`, `SET`, and `ADMIN` options. Later sections compare older PostgreSQL versions, SQL Server, MySQL/MariaDB, Oracle, and SQLite. This lesson covers permission modeling: all role/schema creation examples require an **authorized lab environment** and must never be run directly in production.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **owner**, **grantor**, **grantee**, **member role**, and **login role**.
- Explain clearly why `GRANT ALL PRIVILEGES` does not transfer ownership.
- Use `GRANT`/`REVOKE` for tables, schemas, sequences, functions, and roles.
- Distinguish `WITH GRANT OPTION` (re-granting object privileges) from `WITH ADMIN OPTION` (administering role membership).
- Understand the effects of `INHERIT TRUE/FALSE`, `SET TRUE/FALSE`, and `ADMIN TRUE/FALSE` in PostgreSQL 16+.
- Know why `SET ROLE` is not simply "adding all privileges together."
- Analyze multi-level role graphs, parallel privilege paths, and the effects of `CASCADE`/`RESTRICT`.
- Understand why PostgreSQL `REVOKE` is not equivalent to SQL Server `DENY`.
- Design non-login owner roles, reader/writer group roles, and least-privilege service accounts.
- Grant permissions for current tables and future tables using `GRANT` and `ALTER DEFAULT PRIVILEGES`.
- Verify effective permissions using `has_table_privilege`, `has_schema_privilege`, `pg_has_role`, and system catalogs.
- Recognize differences in role activation, ownership, sequences, views/functions, and Row-Level Security across DBMSs.
- Solve exercises on granting, revoking, inheritance, and diagnosing misconfigurations.

## 2. Five Terms to Distinguish

| Term | Meaning | Not equivalent to |
|---|---|---|
| **Owner** | Owner of a table, schema, function, or object | Someone who just INSERTed a row |
| **Grantee** | User/role that receives a privilege | Having permission to re-grant the privilege |
| **Grantor** | Role recorded as the source of a privilege or membership grant | Always the current login user's display name |
| **Member** | A role assigned membership in another role | Automatically holding all that role's privileges in every DBMS |
| **Role administrator** | Principal authorized to grant/revoke membership in a role | Owner of every table the role can SELECT |

Example:

~~~sql
GRANT SELECT ON TABLE sales.orders TO report_reader;
~~~

This grants **SELECT privilege** to `report_reader` on a table; it does not create a login user and does not grant re-granting rights.

~~~sql
GRANT report_reader TO analyst_01;
~~~

This assigns **membership** in role `report_reader` to `analyst_01`. Whether the recipient can immediately use SELECT depends on the DBMS's inheritance and role-activation model.

### 2.1. Objects and Privileges

A DBMS has more than just SELECT on tables. It also has:

- Privileges to connect to the database.
- Privileges to use or create objects in a schema.
- Privileges to read/write tables or columns.
- Privileges to use sequences.
- Privileges to invoke functions/procedures.
- Privileges to administer roles and ownership.
- Privileges to create, alter structure, or maintain objects under certain conditions.

**Permission checks must inspect the exact operation and exact object**, not merely whether a role has the word "admin" in its name.

## 3. PostgreSQL: Users and Groups Are Both ROLEs

PostgreSQL unifies users and groups into a single concept: **role**. A role can have the `LOGIN` or `NOLOGIN` attribute.

~~~sql
CREATE ROLE example_owner NOLOGIN;
CREATE ROLE example_reader NOLOGIN;
CREATE ROLE example_user LOGIN;
~~~

- **NOLOGIN** roles are well suited as object owners or privilege groups.
- **LOGIN** roles can be used to log in when authentication requirements are met.
- A NOLOGIN role can still be the target of `SET ROLE` if the current principal is allowed to switch to it.
- Roles and memberships exist at the PostgreSQL cluster level, whereas table/schema grants belong to specific objects inside a database.

Special attributes such as `SUPERUSER`, `CREATEROLE`, `CREATEDB`, and `BYPASSRLS` also exist. **Do not** assume these administrative attributes behave like ordinary table SELECT grants inherited identically in all cases; PostgreSQL applies dedicated rules to special role attributes.

### 3.1. A Role Can Act as Both User and Group

There is no rigid boundary saying "a user cannot act as a group" in PostgreSQL's structure. For maintainable operations, a typical design is:

~~~text
owner role:       owns schema/tables     NOLOGIN
reader role:      SELECT                NOLOGIN
writer role:      INSERT/UPDATE         NOLOGIN
application user: LOGIN, receives memberships
migration user:   LOGIN, has controlled SET ROLE path to owner
~~~

**Separation of responsibilities** matters more than role names.

## 4. Ownership Differs From GRANTed Privileges

When creating a table, the role executing `CREATE TABLE` typically becomes its **owner**.

~~~sql
CREATE TABLE sales.orders (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL
);
~~~

Assuming `current_user = sales_owner` when executed, the table is owned by `sales_owner`.

### 4.1. Owners Have Special Capabilities

In PostgreSQL, an owner can manage an object's definition, including operations like `ALTER TABLE`, `DROP TABLE`, and granting privileges to others. **DROP/ALTER of definitions are not ordinary privileges like SELECT/UPDATE that can simply be GRANTed**.

There is no simple equivalent for:

~~~sql
GRANT DROP ON TABLE sales.orders TO app_user;
~~~

This is **not** valid PostgreSQL syntax for granting DROP. To perform ownership-level actions, you must own the object or hold access via appropriate membership or administrative privileges.

### 4.2. GRANT ALL Does Not Turn the Recipient Into the Owner

~~~sql
GRANT ALL PRIVILEGES
ON TABLE sales.orders
TO app_writer;
~~~

This grants all grantable privileges for the TABLE object type; it **does not transfer ownership** and does not mean `app_writer` can `DROP TABLE`.

### 4.3. Owners Have Default Privileges, With Important Details

PostgreSQL grants owners default privileges on their objects. An owner can explicitly REVOKE some normal operational privileges from themselves. However, ownership rights to alter/drop definitions and re-grant privileges remain special properties of the owner.

Moreover, privileges of an owning role can propagate through membership in applicable contexts. Therefore, **never casually grant membership in an owner role** to application accounts.

### 4.4. Schema Owner Is Not Automatically the Owner of Every Table

A schema and a table inside it can have **two different owners**. Schema ownership governs managing the schema, not ownership of tables created by other roles. This is a foundational distinction when designing multi-team applications.

## 5. Object Privileges in PostgreSQL

| Object type | Common privileges | Example meaning |
|---|---|---|
| DATABASE | `CONNECT`, `CREATE`, `TEMPORARY` | Connect, create schemas, use temporary tables |
| SCHEMA | `USAGE`, `CREATE` | Access object names, create objects |
| TABLE | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER` | Read/write, foreign-key references, create triggers |
| TABLE COLUMN | `SELECT`, `INSERT`, `UPDATE`, `REFERENCES` | Privileges per column |
| SEQUENCE | `USAGE`, `SELECT`, `UPDATE` | Corresponding sequence operations |
| FUNCTION/PROCEDURE | `EXECUTE` | Call routines |
| TYPE/DOMAIN | `USAGE` | Use types per rules |
| TABLESPACE | `CREATE` | Create objects in tablespace when eligible |

Current PostgreSQL also includes `MAINTAIN` on relations for certain maintenance tasks; capabilities and syntax vary across versions. Never copy this privilege list verbatim to SQL Server or MySQL.

### 5.1. Schema USAGE and Table SELECT Must Be Evaluated Separately

~~~sql
GRANT SELECT ON TABLE sales.orders TO report_reader;
~~~

This statement alone may not suffice for a role to access objects in schema `sales`. Typically you also need:

~~~sql
GRANT USAGE ON SCHEMA sales TO report_reader;
~~~

Conversely, `USAGE ON SCHEMA` **does not** grant SELECT on all tables in the schema.

### 5.2. Database CONNECT and Real Connections

To log in, a principal also needs valid authentication, `CONNECT` privilege, and server-level access conditions. A query with full SELECT privileges still cannot run if the user cannot connect to the database.

### 5.3. Sequences Have Separate Privileges

INSERT privilege on a table with a `SERIAL` column does not automatically grant the privileges needed on the sequence used by `nextval`. You may need:

~~~sql
GRANT USAGE ON SEQUENCE sales.orders_id_seq
TO app_writer;
~~~

`GENERATED ... AS IDENTITY` has some permission semantics and checks that differ from `SERIAL`; inspect the column type and PostgreSQL version instead of treating all ID generation methods identically.

## 6. Setting Up a Safe Practice Model

Ownership and membership topics require real roles and schemas, so examples use a **sandbox schema** instead of temporary tables. You must use a test database and a lab admin account permitted to create roles, schemas, and run `SET ROLE`. **Never run these statements in production.**

### 6.1. Create Owner, Group, and Simulated Principals

~~~sql
CREATE ROLE lab375_owner NOLOGIN;
CREATE ROLE lab375_reader NOLOGIN;
CREATE ROLE lab375_writer NOLOGIN;
CREATE ROLE lab375_delegator NOLOGIN;

CREATE ROLE lab375_alice NOLOGIN;
CREATE ROLE lab375_bob NOLOGIN;
CREATE ROLE lab375_carol NOLOGIN;
~~~

In the lab, the Alice/Bob/Carol principals are NOLOGIN so an administrator can test using `SET ROLE` or privilege-inspection functions. For real logins, create LOGIN roles and configure authentication securely without hardcoded passwords in documentation.

### 6.2. Schema Owned by the Owner Role

~~~sql
CREATE SCHEMA lab375 AUTHORIZATION lab375_owner;
~~~

To specify a schema owner other than yourself, the executor needs corresponding privileges. Use an adequately privileged sandbox admin account.

### 6.3. Create Table Under the Owner's Identity

When the admin account is permitted to `SET ROLE` to the owner:

~~~sql
SET ROLE lab375_owner;

CREATE TABLE lab375.orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0)
);

INSERT INTO lab375.orders
    (id, customer_id, status, amount)
VALUES
    (101, 10, 'NEW', 100000),
    (102, 20, 'PAID', 250000),
    (103, 10, 'PAID', 180000);

RESET ROLE;
~~~

Table `lab375.orders` is now owned by `lab375_owner`, not Alice, Bob, or reader/writer.

**Execution condition:** if the admin account cannot `SET ROLE` to `lab375_owner`, `SET ROLE` fails. Have the lab administrator configure the permission—do not ignore the error and assume `CREATE TABLE` ran under the intended owner.

### 6.4. Grant Reader Privileges

~~~sql
GRANT USAGE ON SCHEMA lab375
TO lab375_reader;

GRANT SELECT ON TABLE lab375.orders
TO lab375_reader;
~~~

### 6.5. Grant Restricted Writer Privileges

~~~sql
GRANT USAGE ON SCHEMA lab375
TO lab375_writer;

GRANT SELECT (id, status)
ON TABLE lab375.orders
TO lab375_writer;

GRANT INSERT
ON TABLE lab375.orders
TO lab375_writer;

GRANT UPDATE (status)
ON TABLE lab375.orders
TO lab375_writer;
~~~

The writer in this example is not granted `DELETE`, `TRUNCATE`, or UPDATE on `amount`.

`SELECT (id, status)` is useful for UPDATE queries with `WHERE id = ?` and status checks. A real service may need additional privileges matching the exact SQL expressions it executes.

## 7. GRANT role TO role: Assigning Membership

PostgreSQL 16+ lets you declare membership options directly:

~~~sql
GRANT lab375_reader TO lab375_alice
WITH INHERIT TRUE, SET FALSE, ADMIN FALSE;

GRANT lab375_writer TO lab375_bob
WITH INHERIT FALSE, SET TRUE, ADMIN FALSE;
~~~

Meaning:

- **Alice** automatically exercises privileges granted by reader (via inheritance), cannot `SET ROLE` to reader via this edge, and cannot grant reader membership to others.
- **Bob** is a member of writer but does not automatically inherit writer's privileges. Bob can `SET ROLE` to writer via this edge; Bob cannot manage writer memberships.
- **Carol** has received no membership yet.

### 7.1. Expected Matrix

| Principal | Privileges from membership before SET ROLE | Ability to SET ROLE |
|---|---|---|
| Alice | SELECT via reader, including schema USAGE | Cannot SET reader via this `SET FALSE` edge |
| Bob | Cannot automatically use writer due to `INHERIT FALSE` | Can SET writer |
| Carol | No privileges via lab groups | No corresponding membership |
| lab375_owner | Owner privileges on table/schema | Does not need membership to manage its own objects |

Actual results may differ if the principal holds other grants, other memberships, PUBLIC grants, or admin privileges.

### 7.2. Alice Reads Through the Role

In a lab admin session allowed to `SET ROLE` to Alice:

~~~sql
SET ROLE lab375_alice;

SELECT id, customer_id, status, amount
FROM lab375.orders
ORDER BY id;

RESET ROLE;
~~~

Expected output includes the three orders 101, 102, 103.

### 7.3. Bob Before SET ROLE

If Bob has no other grants, running `SELECT` as Bob while `INHERIT FALSE` will report missing privileges even though writer has `SELECT(id, status)`. Bob must use `SET ROLE lab375_writer` in an eligible session or have the membership changed to `INHERIT TRUE`.

### 7.4. Do Not Test Bob's SET ROLE From an Admin Session and Misread the Result

In PostgreSQL, `SET ROLE` eligibility depends on the **original session user** and valid `SET` option paths. If a superuser logs in and switches sequentially to Bob and then Writer, succeeding does not prove that a session **actually logged in as Bob** can make that switch.

To test Bob's SET capability without creating a separate login account, run:

~~~sql
SELECT pg_has_role(
    'lab375_bob',
    'lab375_writer',
    'SET'
) AS bob_can_set_writer;
~~~

## 8. WITH GRANT OPTION: Re-Granting Object Privileges

Suppose a reporting manager should be allowed to delegate table read access to others:

~~~sql
GRANT USAGE ON SCHEMA lab375
TO lab375_delegator;

GRANT SELECT ON TABLE lab375.orders
TO lab375_delegator
WITH GRANT OPTION;
~~~

`WITH GRANT OPTION` allows the delegator to re-grant **SELECT on that exact object** per PostgreSQL rules.

In a session permitted to `SET ROLE` to delegator:

~~~sql
SET ROLE lab375_delegator;

GRANT SELECT ON TABLE lab375.orders
TO lab375_carol;

RESET ROLE;
~~~

For Carol to use SELECT via the table name, schema USAGE is also needed:

~~~sql
GRANT USAGE ON SCHEMA lab375 TO lab375_carol;
~~~

### 8.1. Do Not Confuse GRANT OPTION With Owner

The delegator can re-grant SELECT, but cannot `DROP TABLE`, `ALTER TABLE`, or `GRANT DELETE` without holding those separate capabilities.

### 8.2. Regular GRANT SELECT Cannot Be Re-Granted

If Alice only has:

~~~sql
GRANT SELECT ON TABLE lab375.orders
TO lab375_alice;
~~~

without grant option or an appropriate ownership path, Alice cannot re-grant SELECT merely because she can read the table.

### 8.3. One Privilege Does Not Allow Granting All Privileges

`WITH GRANT OPTION` applies only to the granted privileges on that object type. Holding grant option on SELECT does not permit re-granting UPDATE, TRIGGER, TRUNCATE, or ownership.

### 8.4. Never Grant GRANT OPTION to PUBLIC in PostgreSQL

PostgreSQL permits `GRANT SELECT ON table TO PUBLIC`, but **does not support granting grant option to the `PUBLIC` pseudo-role** in the same way as specific roles.

## 9. WITH ADMIN OPTION: Managing Role Membership

This is a **different kind of delegation**:

~~~sql
GRANT lab375_reader TO lab375_delegator
WITH ADMIN TRUE, INHERIT FALSE, SET FALSE;
~~~

When PostgreSQL conditions are met, the delegator can grant or revoke membership in `lab375_reader` for other principals. However:

- `INHERIT FALSE` means no automatic inheritance of reader privileges through this edge.
- `SET FALSE` means no switching to reader through this edge.
- `ADMIN TRUE` means membership management capability is granted.

### 9.1. Comparing the Two Options

| Syntax | Capability |
|---|---|
| `GRANT SELECT ON orders TO a` | Read table |
| `GRANT SELECT ON orders TO a WITH GRANT OPTION` | Read and re-grant SELECT |
| `GRANT reader TO a` | Receive reader membership; usage depends on INHERIT/SET |
| `GRANT reader TO a WITH ADMIN OPTION` | Can manage reader membership |
| `ALTER TABLE orders OWNER TO a` | Transfers owner when eligible |

Someone holding ADMIN OPTION on reader can expand who uses reader by granting membership, even without holding `SELECT WITH GRANT OPTION` directly. This is a sensitive capability that must be monitored.

### 9.2. ADMIN OPTION Is Not Another Name for CREATEROLE

`CREATEROLE` is a PostgreSQL administrative attribute with version-specific rules, limits, and changes. `ADMIN OPTION` is a privilege on a specific role membership. Never conflate the two concepts.

## 10. PostgreSQL 16+: Three Options — INHERIT, SET, ADMIN

A role membership can be written as:

~~~sql
GRANT granted_role TO member_role
WITH INHERIT TRUE, SET FALSE, ADMIN FALSE;
~~~

### 10.1. Interpretation

| Option | TRUE | FALSE |
|---|---|---|
| `INHERIT` | Privileges from the granted role automatically apply via this membership path | Privileges are not automatically inherited via this edge |
| `SET` | Allows switching to the granted role via a valid path | Cannot switch role via this edge |
| `ADMIN` | Allows granting/revoking membership of the granted role | Cannot manage membership via this edge |

**The three options are semantically independent.** Having INHERIT does not imply SET; having SET does not imply ADMIN.

### 10.2. Common Combinations

| INHERIT | SET | ADMIN | Typical semantics |
|---|---|---|---|
| TRUE | FALSE | FALSE | Automatically use privileges, cannot switch identity or manage members |
| FALSE | TRUE | FALSE | Must run `SET ROLE` to use privileges |
| TRUE | TRUE | FALSE | Automatically use and can switch role, cannot manage membership |
| FALSE | FALSE | TRUE | Manage membership without automatically using privileges via edge |
| FALSE | FALSE | FALSE | Structural membership only; no privileges exercised via this edge |
| TRUE | TRUE | TRUE | Use, switch identity, and manage membership |

### 10.3. Default Values

In PostgreSQL 16+:

- `ADMIN` defaults to FALSE.
- `SET` defaults to TRUE.
- `INHERIT` at edge creation usually comes from the `INHERIT`/`NOINHERIT` attribute of the **recipient role**, unless explicitly specified.

For sensitive applications, **specify the options explicitly** to avoid guessing defaults wrongly.

### 10.4. Differences From PostgreSQL 15 and Earlier

In PostgreSQL versions prior to 16, role inheritance mechanics and dependency tracking when revoking ADMIN OPTION **differ from the new membership-options model**. Do not run `WITH INHERIT FALSE, SET TRUE` on PostgreSQL 15 expecting identical support.

### 10.5. ALTER ROLE NOINHERIT Differs From Modifying an Edge

~~~sql
ALTER ROLE lab375_bob NOINHERIT;
~~~

sets a role attribute that affects how future default memberships are created per PostgreSQL rules. It **does not automatically rewrite already-stored membership options**. To change the option on the Bob → writer edge:

~~~sql
GRANT lab375_writer TO lab375_bob
WITH INHERIT FALSE;
~~~

You can also modify membership using `REVOKE INHERIT OPTION FOR` in PostgreSQL 16+, achieving the goal of setting it to FALSE.

## 11. Multi-Level Role Graphs

Suppose:

~~~text
alice
  │  INHERIT TRUE
  ▼
reporting
  │  INHERIT TRUE
  ▼
reader
  │
  └── SELECT orders
~~~

If both edges have `INHERIT TRUE`, Alice automatically inherits reader's privileges.

Example:

~~~sql
CREATE ROLE lab375_reporting NOLOGIN;

GRANT lab375_reader TO lab375_reporting
WITH INHERIT TRUE, SET TRUE, ADMIN FALSE;

GRANT lab375_reporting TO lab375_alice
WITH INHERIT TRUE, SET TRUE, ADMIN FALSE;
~~~

Changing the reporting → reader edge to `INHERIT FALSE` breaks the automatic inheritance path through reporting. However, if Alice still holds a **direct membership** in reader from section 7, read privileges remain active via the direct path.

### 11.1. Multi-Hop SET ROLE

A session can `SET ROLE` to an indirect role along a membership path where **every edge has SET TRUE**. A `SET FALSE` edge blocks that path, unless another permitted path exists.

### 11.2. Multiple Parallel Paths

~~~text
                  ┌── direct reader ────────┐
alice ────────────┤                         ├── SELECT
                  └── reporting → reader ───┘
~~~

Revoking one edge **does not mean** all paths are severed. That is why you must inspect the entire role graph when investigating permissions.

### 11.3. PostgreSQL Prevents Circular Memberships

PostgreSQL forbids circular role memberships. Other DBMSs have their own rules; never assume every DBMS behaves the same way.

## 12. SET ROLE Changes the Effective Identity

~~~sql
SELECT session_user, current_user, current_role;

SET ROLE lab375_writer;

SELECT session_user, current_user, current_role;

RESET ROLE;
~~~

In PostgreSQL:

- `session_user` typically represents the initial login role.
- `current_user` and `current_role` change after `SET ROLE`.
- SQL statement privileges are normally checked against the current role and its inheritance paths.
- Privileges held only by the original login role may **no longer apply** after switching identity to another role.
- `RESET ROLE` restores the role configuration per session semantics.

**Do not interpret SET ROLE as an unbounded privilege-addition operator.** It changes the identity used for privilege checks.

### 12.1. When Using Connection Pools

If an application request runs `SET ROLE` and returns the connection to the pool without safely restoring state, the next request may inherit an unintended context. You need mechanisms that reliably reset/close connections or manage session state explicitly.

### 12.2. Checking SET Capability of Real Roles

Do not simulate Alice's or Bob's `SET` behavior solely as superuser and assume it reflects policy for those principals. Use an actual login connection for the principal, or run:

~~~sql
SELECT pg_has_role(
    'lab375_bob',
    'lab375_writer',
    'SET'
);
~~~

## 13. Critical Warning: INHERIT TRUE, SET FALSE With an Owning Role

A grant like:

~~~sql
GRANT sensitive_owner TO employee
WITH INHERIT TRUE, SET FALSE;
~~~

may **fail to provide a security boundary** if `sensitive_owner` owns SQL objects that the employee can manipulate via inherited privileges. PostgreSQL warns about situations where a role inheriting owner rights can operate on objects or functions to achieve unintended effects.

Recommendations:

- Keep **NOLOGIN owning roles** separate from group roles holding SELECT/UPDATE.
- Do not let an inherited group role with `SET FALSE` own sensitive functions or tables unnecessarily.
- Never grant owner membership to an application role just to "fix permission denied."
- Check both schema CREATE privileges and `SECURITY DEFINER`/`search_path` when assessing risk.

## 14. REVOKE Is Not an Absolute Prohibition in PostgreSQL

If Alice receives SELECT from two sources:

~~~text
owner ── direct GRANT SELECT ───────────► Alice
      └─ GRANT SELECT to reader ────────► Alice (membership)
~~~

and the owner runs:

~~~sql
REVOKE SELECT ON TABLE lab375.orders
FROM lab375_alice;
~~~

Alice **can still read** via reader.

### 14.1. Privileges From Multiple Sources

A principal may receive privileges from:

- Direct GRANTs.
- `INHERIT` role memberships.
- Privileges active after `SET ROLE`.
- The `PUBLIC` pseudo-role.
- Column-level grants.
- Ownership or superuser status.
- Indirect paths via granted views or functions.

Therefore, when a REVOKE fails to remove effective access, investigate **all sources** instead of repeating the same REVOKE command.

### 14.2. Revoking a Table Privilege Differs From Revoking One Column

If Alice already holds SELECT on the entire table, running:

~~~sql
REVOKE SELECT (amount) ON TABLE lab375.orders
FROM lab375_alice;
~~~

does not automatically forbid her from reading `amount`: the table-level SELECT remains active. To allow only a few columns, design column grants or views properly from the start.

### 14.3. Difference From SQL Server DENY

PostgreSQL has no mechanism like T-SQL's `DENY SELECT ON ...` to independently override any GRANT. `REVOKE` simply removes the specified grant path.

## 15. REVOKE GRANT OPTION FOR SELECT

Suppose delegator has:

~~~sql
GRANT SELECT ON TABLE lab375.orders
TO lab375_delegator
WITH GRANT OPTION;
~~~

To remove only the **re-granting capability**, without necessarily removing read access:

~~~sql
REVOKE GRANT OPTION FOR SELECT
ON TABLE lab375.orders
FROM lab375_delegator;
~~~

After this succeeds, delegator can still SELECT but no longer holds grant option along this path.

### 15.1. Two Forms of REVOKE

| Statement | Primary effect |
|---|---|
| `REVOKE SELECT ... FROM role` | Revokes the granted SELECT privilege within scope |
| `REVOKE GRANT OPTION FOR SELECT ... FROM role` | Revokes the ability to re-grant SELECT, potentially keeping read access |

If dependent grants exist, `CASCADE` and `RESTRICT` become important.

## 16. CASCADE and RESTRICT When Privileges Are Granted in a Chain

~~~text
owner -- SELECT WITH GRANT OPTION --> Alice
Alice ---------- SELECT ----------> Bob
~~~

To practice separately without affecting `lab375.orders`, create a table:

~~~sql
SET ROLE lab375_owner;

CREATE TABLE lab375.grant_chain (
    id INTEGER PRIMARY KEY,
    note TEXT
);

INSERT INTO lab375.grant_chain
VALUES (1, 'grant delegation test data');

GRANT SELECT ON TABLE lab375.grant_chain
TO lab375_alice WITH GRANT OPTION;

GRANT USAGE ON SCHEMA lab375
TO lab375_alice, lab375_bob;

RESET ROLE;
~~~

From a session allowed to `SET ROLE lab375_alice`:

~~~sql
SET ROLE lab375_alice;

GRANT SELECT ON TABLE lab375.grant_chain
TO lab375_bob;

RESET ROLE;
~~~

### 16.1. RESTRICT

~~~sql
REVOKE GRANT OPTION FOR SELECT
ON TABLE lab375.grant_chain
FROM lab375_alice
RESTRICT;
~~~

Because Bob holds a dependent grant, PostgreSQL rejects the revocation since dependent privileges cannot be dropped under RESTRICT mode.

### 16.2. CASCADE

~~~sql
REVOKE GRANT OPTION FOR SELECT
ON TABLE lab375.grant_chain
FROM lab375_alice
CASCADE;
~~~

The DBMS revokes the dependent grants belonging to that chain. Bob loses SELECT **granted through Alice**, while Alice retains SELECT if only the grant option was revoked.

### 16.3. What If Bob Has Two Sources of SELECT?

If Bob was also granted SELECT directly by the owner, revoking Alice's chain with CASCADE will not strip Bob's read access. Other independent grants keep the privilege active.

**Never run CASCADE in production without inspecting dependent grants**; it can break downstream consumers relying on indirect grants.

## 17. REVOKE ADMIN OPTION and Membership Options

For a role:

~~~sql
GRANT lab375_reader TO lab375_delegator
WITH ADMIN TRUE, INHERIT FALSE, SET FALSE;
~~~

Revoke only the membership management capability:

~~~sql
REVOKE ADMIN OPTION FOR lab375_reader
FROM lab375_delegator;
~~~

Delegator may remain a member, but can no longer grant membership via this edge.

Revoke the entire membership:

~~~sql
REVOKE lab375_reader
FROM lab375_delegator;
~~~

These two operations are not equivalent.

### 17.1. Remaining Options Can Be Revoked Individually

PostgreSQL 16+ supports syntax like:

~~~sql
REVOKE SET OPTION FOR lab375_writer
FROM lab375_bob;

REVOKE INHERIT OPTION FOR lab375_reader
FROM lab375_alice;
~~~

These change the `SET`/`INHERIT` capability of the membership edge without necessarily deleting the membership.

### 17.2. CASCADE for Role Membership Starting in PostgreSQL 16

PostgreSQL 16+ tracks membership grants that depend on ADMIN OPTION. When revoking ADMIN OPTION, `CASCADE`/`RESTRICT` may be needed for dependent membership grants. PostgreSQL 15 and earlier do not have the same tracking model.

## 18. PUBLIC Differs From Regular Group Roles

`PUBLIC` in PostgreSQL denotes the set of **all current and future roles**.

~~~sql
GRANT SELECT ON TABLE lab375.orders
TO PUBLIC;
~~~

If granted this way, any role satisfying other schema/database conditions can receive SELECT via PUBLIC.

Revoke:

~~~sql
REVOKE SELECT ON TABLE lab375.orders
FROM PUBLIC;
~~~

only revokes the PUBLIC path. It does not remove direct privileges, privileges via reader, or ownership.

### 18.1. Default Grants to PUBLIC

PostgreSQL has certain default PUBLIC privileges depending on object type, such as:

- `CONNECT` and `TEMPORARY` on databases.
- `EXECUTE` on functions/procedures.
- `USAGE` on certain types/languages.

New tables normally **do not automatically grant SELECT to PUBLIC**. Defaults can be changed by object owners or `ALTER DEFAULT PRIVILEGES`.

### 18.2. Do Not Grant Role Membership to PUBLIC

Do not write:

~~~sql
GRANT lab375_reader TO PUBLIC;
~~~

In PostgreSQL, membership in an ordinary role **cannot be granted to PUBLIC**.

## 19. Function EXECUTE Privileges and Default Windows

Because some PostgreSQL functions/procedures receive EXECUTE for PUBLIC by default, functions reading sensitive data require strict call-permission review.

Example when allowed to create functions in the lab schema:

~~~sql
BEGIN;

SET ROLE lab375_owner;

CREATE FUNCTION lab375.example_value()
RETURNS INTEGER
LANGUAGE SQL
AS $fn$
    SELECT 42;
$fn$;

REVOKE ALL ON FUNCTION lab375.example_value()
FROM PUBLIC;

GRANT EXECUTE ON FUNCTION lab375.example_value()
TO lab375_reader;

RESET ROLE;

COMMIT;
~~~

Creating and running REVOKE inside the same transaction avoids a window where the function exists with PUBLIC EXECUTE before being revoked.

**Note:** schema USAGE and function EXECUTE remain two separate layers. A `SECURITY DEFINER` function also has different semantics regarding internal table access.

## 20. Current GRANT vs. Future ALTER DEFAULT PRIVILEGES

~~~sql
GRANT SELECT ON ALL TABLES IN SCHEMA lab375
TO lab375_reader;
~~~

This applies to **existing tables** at execution time; it does not ensure tables created later receive this privilege.

For tables that `lab375_owner` will create:

~~~sql
SET ROLE lab375_owner;

ALTER DEFAULT PRIVILEGES IN SCHEMA lab375
GRANT SELECT ON TABLES TO lab375_reader;

CREATE TABLE lab375.future_orders (
    id INTEGER PRIMARY KEY,
    total NUMERIC
);

RESET ROLE;
~~~

The new table `future_orders` receives SELECT per the configured default privilege policy.

### 20.1. Default Privileges Bind to the Object-Creating Role

Key point: when an object is created, PostgreSQL applies defaults of the **current role actually creating the object**, rather than merging defaults from all roles that the current role belongs to.

If a migration service creates a table while `current_user` is `deploy_user`, defaults configured for `lab375_owner` will not automatically apply even if `deploy_user` holds owner membership. Good designs use controlled `SET ROLE` before migrations or configure defaults explicitly for each creator role.

### 20.2. Default Privileges Do Not Modify Old Tables

Changing default privileges today does not retroactively grant permissions on `lab375.orders` created yesterday. Existing objects require direct GRANT statements.

### 20.3. Global vs. Per-Schema Defaults

Default privileges exist at both database-wide global scope per creator and per-schema scope. Per-schema defaults generally **augment** global defaults; a per-schema REVOKE cannot arbitrarily undo a privilege granted globally by default.

### 20.4. Tables and Sequences Differ

If a creator builds tables with `SERIAL` sequences, sequence permissions must be handled separately when needed. You can use:

~~~sql
ALTER DEFAULT PRIVILEGES IN SCHEMA lab375
GRANT USAGE ON SEQUENCES TO lab375_writer;
~~~

This must run while acting as the exact creator role. It affects **future** sequences and does not alter ACLs on existing sequences.

## 21. Transferring Ownership With ALTER OWNER

In PostgreSQL, you can change a table's owner:

~~~sql
ALTER TABLE lab375.orders OWNER TO lab375_new_owner;
~~~

However, **not just any role can run this** merely by knowing the new owner's name.

For non-superusers, PostgreSQL typically requires:

- Appropriate ownership rights on the table.
- Ability to `SET ROLE` to the new owner.
- New owner holds `CREATE` on the schema containing the table.
- Any additional conditions specific to the object type.

### 21.1. Changing Schema Owner Does Not Change Table Owners

~~~sql
ALTER SCHEMA lab375 OWNER TO lab375_new_owner;
~~~

transfers ownership of the schema; it does not transfer ownership of every table, function, or sequence inside it.

### 21.2. NOLOGIN Owner Roles

A sound pattern uses `lab375_owner NOLOGIN` to own schemas and tables; the application receives only reader/writer roles; and the migration account has tightly controlled `SET ROLE` access to the owner. If the service account is compromised, it does not automatically hold full ALTER/DROP rights unless given overly broad owner/membership paths.

`NOLOGIN` by itself offers no protection if the app is permitted to `SET ROLE` to or inherit privileges from the owner.

## 22. Checking Effective Privileges With SQL

### 22.1. Check SELECT/UPDATE

~~~sql
SELECT
    has_table_privilege(
        'lab375_alice',
        'lab375.orders',
        'SELECT'
    ) AS alice_select,

    has_table_privilege(
        'lab375_alice',
        'lab375.orders',
        'UPDATE'
    ) AS alice_update,

    has_table_privilege(
        'lab375_bob',
        'lab375.orders',
        'INSERT'
    ) AS bob_insert_without_set;
~~~

Given the initial role graph (before extra grants): Alice has SELECT, lacks UPDATE; Bob does not automatically have INSERT because of `INHERIT FALSE`.

### 22.2. Check Schema

~~~sql
SELECT
    has_schema_privilege(
        'lab375_alice',
        'lab375',
        'USAGE'
    ) AS alice_schema_usage;
~~~

`has_table_privilege(..., 'SELECT') = TRUE` is not enough to prove a full SELECT query will run if the role lacks schema USAGE, is blocked by RLS, lacks function rights, or faces other restrictions.

### 22.3. Check MEMBER/USAGE/SET

~~~sql
SELECT
    pg_has_role(
        'lab375_bob',
        'lab375_writer',
        'MEMBER'
    ) AS bob_member,

    pg_has_role(
        'lab375_bob',
        'lab375_writer',
        'USAGE'
    ) AS bob_inherits,

    pg_has_role(
        'lab375_bob',
        'lab375_writer',
        'SET'
    ) AS bob_can_set;
~~~

With membership `INHERIT FALSE, SET TRUE`, the respective results are typically TRUE, FALSE, TRUE.

### 22.4. PostgreSQL 16+ Membership Catalog

~~~sql
SELECT
    member_role.rolname AS member_name,
    granted_role.rolname AS granted_role_name,
    m.admin_option,
    m.inherit_option,
    m.set_option
FROM pg_auth_members AS m
JOIN pg_roles AS member_role
    ON member_role.oid = m.member
JOIN pg_roles AS granted_role
    ON granted_role.oid = m.roleid
WHERE member_role.rolname LIKE 'lab375_%'
ORDER BY member_role.rolname, granted_role.rolname;
~~~

`inherit_option` and `set_option` belong to the newer mechanism; older PostgreSQL versions may not have them.

### 22.5. Owner and ACL Catalog

~~~sql
SELECT
    n.nspname AS schema_name,
    c.relname AS object_name,
    pg_get_userbyid(c.relowner) AS owner_name,
    c.relacl AS acl_raw
FROM pg_class AS c
JOIN pg_namespace AS n
    ON n.oid = c.relnamespace
WHERE n.nspname = 'lab375'
  AND c.relkind IN ('r', 'p', 'v', 'm', 'S')
ORDER BY c.relname;
~~~

A NULL `relacl` does not mean nobody has privileges: defaults, owner rights, PUBLIC, and role memberships must still be interpreted under PostgreSQL semantics.

### 22.6. psql Metacommands

When using psql:

~~~text
\du+             view roles/attributes
\drg             view role grants if supported by psql
\dn+             schemas/ACLs
\dp lab375.*      table/sequence privileges
\ddp             default privileges
~~~

Statements beginning with a backslash are **psql commands**, not SQL sent directly over JDBC.

## 23. Column-Level vs. Table-Level Privileges

An administrator wants a user to view only `id` and `status` without seeing `amount`.

You can run:

~~~sql
GRANT SELECT (id, status)
ON TABLE lab375.orders
TO lab375_reader;
~~~

However, if that role **already holds table-wide SELECT**, granting SELECT on a few columns does not narrow existing privileges. You must review/revoke the table-level grant and any grants from other sources.

### 23.1. Column-Restricting Views

A view exposing only `id, status` is another option:

~~~sql
CREATE VIEW lab375.order_status_view AS
SELECT id, status
FROM lab375.orders;
~~~

Then grant SELECT on the view to the appropriate role. Note that underlying table checks still depend on the view's **owner/`security_invoker` semantics** per PostgreSQL version. Ensure the view does not inadvertently become a data-leak path.

### 23.2. When to Use Row-Level Security

If the requirement is "see only orders belonging to one's own tenant," column grants are not enough. PostgreSQL **Row-Level Security** can filter rows once a role holds appropriate table privileges per policy. RLS, table privileges, and view/function privileges are distinct layers.

## 24. SECURITY DEFINER and Indirect Privileges

A `SECURITY DEFINER` function runs with the privileges of the **function owner** instead of the caller within execution scope. A user lacking direct SELECT on a base table can still obtain data by calling a function on which they hold EXECUTE.

### 24.1. Risk of an Unsafe search_path

If a function executes with elevated privileges and resolves objects via a `search_path` containing a schema where untrusted users have CREATE privileges, object-spoofing risks arise.

Countermeasures:

- Use `SECURITY DEFINER` only when necessary.
- Schema-qualify sensitive table and function names.
- Pin a trusted `search_path`, placing `pg_temp` safely per policy.
- Restrict `CREATE` on schemas used by privileged code.
- Never build dynamic SQL by concatenating raw input; validate/quote identifiers properly.
- Limit `EXECUTE` grants and the function's owner privileges.

### 24.2. SET ROLE Restrictions Inside SECURITY DEFINER

In PostgreSQL, `SET ROLE` cannot be freely used in every `SECURITY DEFINER` function context. Never build an authorization scheme where a high-privilege function switches roles arbitrarily based on user-supplied names.

### 24.3. Indirect Privilege Paths

Revoking direct SELECT on a table may not stop a user from reading data if they still hold EXECUTE on a function or SELECT on a view that accesses the table under appropriate rights. Always evaluate **effective access**, not just direct grants.

## 25. SQL Server: Ownership, Database Roles, and DENY

SQL Server has server- and database-level principals, **login**, **database user**, **database role**, and `securable`. Key differences:

- T-SQL supports `GRANT`, `DENY`, `REVOKE`.
- `DENY` explicitly blocks permissions in SQL Server's security model, generally overriding role grants subject to exceptions and ownership chains.
- Schemas have owners, and objects can have an explicit owner different from the schema owner.
- Database role membership typically uses `ALTER ROLE ... ADD MEMBER`.
- Ownership transfer uses `ALTER AUTHORIZATION`, not PostgreSQL's `ALTER TABLE ... OWNER TO`.

### 25.1. T-SQL Example

~~~sql
GRANT SELECT ON OBJECT::Sales.Orders
TO ReportReader;

ALTER ROLE ReportReader
ADD MEMBER AnalystUser;

GRANT SELECT ON OBJECT::Sales.Orders
TO ReportDelegator
WITH GRANT OPTION;

ALTER AUTHORIZATION
ON OBJECT::Sales.Orders
TO NewOwnerUser;
~~~

Principals and objects must exist and the executor needs sufficient permissions. Specifically, changing ownership in SQL Server can affect explicit permissions on the object per `ALTER AUTHORIZATION` rules; never assume changing owner leaves ACLs untouched.

### 25.2. DENY Is Not PostgreSQL REVOKE

In PostgreSQL, revoking a direct grant does not block privileges inherited from another role. In SQL Server, `DENY` is an active permission-system component that can block role grants, though you must not claim absolutely that "DENY always beats every privilege" because exceptions such as ownership and ownership chaining exist.

## 26. MySQL 8.4: Roles Must Be Activated

MySQL 8.4 privilege syntax:

~~~sql
GRANT SELECT ON sales.orders
TO 'reporter'@'localhost'
WITH GRANT OPTION;
~~~

And roles:

~~~sql
CREATE ROLE 'sales_reader';

GRANT SELECT ON sales.orders
TO 'sales_reader';

GRANT 'sales_reader'
TO 'alice'@'localhost'
WITH ADMIN OPTION;
~~~

**Accounts and tables must exist.** `WITH GRANT OPTION` in the first statement grants privilege delegation; `WITH ADMIN OPTION` in the final statement governs role membership administration.

### 26.1. MySQL Active/Default Roles

Granting a role does not ensure the role is active in a session. MySQL uses **active roles**, **default roles**, and `SET ROLE`:

~~~sql
SET ROLE 'sales_reader';
~~~

To use role-based privileges, you must know which roles are active under the session configuration. Do not copy PostgreSQL's `WITH INHERIT FALSE, SET TRUE` syntax to MySQL.

### 26.2. User@host Matters

`'alice'@'localhost'` and `'alice'@'%'` can be completely separate accounts. When auditing MySQL permissions, never read only the username portion.

### 26.3. MySQL/MariaDB Do Not Share PostgreSQL's Owner Model

Managing tables, schemas, and definers of stored objects in MySQL/MariaDB follows different rules. Never apply `ALTER TABLE ... OWNER TO ...` directly or assume PostgreSQL schema owners map 1:1 to MySQL database-owning accounts.

MariaDB supports roles as well, though syntax and behavior can differ from MySQL across versions; always check the documentation for your exact product.

## 27. Oracle: System/Object Privileges, Roles, and PL/SQL

Oracle distinguishes system privileges, object privileges, and role grants.

Conceptual example:

~~~sql
GRANT SELECT ON sales.orders TO report_role;

GRANT report_role TO app_user;

GRANT SELECT ON sales.orders
TO report_delegator
WITH GRANT OPTION;
~~~

Oracle supports `WITH ADMIN OPTION` under appropriate role/system privilege granting rules.

### 27.1. Role Activation

Oracle has default roles and `SET ROLE`. Even if a user holds a role, stored code does not necessarily exercise role privileges the same way direct SQL statements do.

### 27.2. Privileges Inside Definer-Rights PL/SQL

Particularly in definer-rights PL/SQL, role privileges follow different rules; a stored procedure may require direct grants to the definer rather than relying on grants through roles. Distinguish definer-rights and invoker-rights per Oracle documentation and how routines are created.

### 27.3. Ownership and Schemas

In Oracle, a schema is tied to a user; object creation and ownership differ from PostgreSQL's model separating roles and schemas. Do not copy PostgreSQL `ALTER OWNER` commands to Oracle.

## 28. SQLite: No Server-Model SQL Roles and GRANTs

SQLite is an embedded engine, typically relying on OS/file permissions and application-level authorization. It has no `GRANT SELECT ON ... TO role`, `SET ROLE`, or server-level role membership system like PostgreSQL.

~~~sql
GRANT SELECT ON orders TO report_reader;
~~~

**Not a valid statement in SQLite's permission model.**

Applications using SQLite typically must:

- Authenticate users at the service/UI layer.
- Protect the database file at the OS level.
- Restrict operations via APIs and data-access-layer design.
- Consider library authorization callbacks when appropriate.

Do not use SQL server ownership concepts to reason about OS file permissions.

## 29. Quick Cross-DBMS Comparison Table

| Topic | PostgreSQL 16+ | SQL Server | MySQL 8.4 | Oracle | SQLite |
|---|---|---|---|---|---|
| Object grants | `GRANT` on object | `GRANT` | `GRANT ON` | `GRANT ON` | No server-role GRANT engine |
| Privilege delegation | `WITH GRANT OPTION` | `WITH GRANT OPTION` | `WITH GRANT OPTION` | With appropriate rights | Not applicable |
| Role membership delegation | `ADMIN` option | Role management per T-SQL security model | `WITH ADMIN OPTION` | `WITH ADMIN OPTION` per rules | Not applicable |
| Inheritance/activation | Per-membership `INHERIT`/`SET` | Role membership, `DENY`, ownership chains | Active/default roles, `SET ROLE` | Active/default roles, PL/SQL context | Application-managed |
| Transfer ownership | `ALTER ... OWNER TO` | `ALTER AUTHORIZATION` | Different mechanism | Different schema/user ownership | File ownership/application |
| Independent DENY | No T-SQL-style DENY | Yes | Different model | Different model | No |
| Special note | PostgreSQL 16+ membership options | Server vs. database principals | `User@host` | Definer-rights PL/SQL | No role catalog |

This table compares models and does not cover every privilege or version. Always check your specific DBMS release when deploying.

## 30. Permission Pattern: Safe Reader Group

Requirement: multiple analysts may only read necessary data, cannot re-grant membership, and cannot modify tables.

PostgreSQL concept:

~~~sql
CREATE ROLE analytics_reader NOLOGIN;

GRANT USAGE ON SCHEMA sales
TO analytics_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA sales
TO analytics_reader;

-- Assuming analyst_01 already exists:
GRANT analytics_reader TO analyst_01
WITH INHERIT TRUE, SET FALSE, ADMIN FALSE;
~~~

### 30.1. Why Not GRANT ALL?

Readers only need SELECT. `GRANT ALL PRIVILEGES` could grant unnecessary write or management capabilities, violating least privilege.

### 30.2. Why ADMIN FALSE?

If an analyst holds ADMIN OPTION on reader, they can add new members and expand who reads the data. For a reader group, membership management should remain restricted to an administrative role.

### 30.3. New Tables

`GRANT ... ON ALL TABLES IN SCHEMA` applies to current tables. `ALTER DEFAULT PRIVILEGES` on the table-creating role is needed for future tables to receive SELECT automatically.

### 30.4. Sensitive Columns

If a table stores tokens or private data, never grant table-wide SELECT when only a few columns are needed. Use views or audited column grants/separate roles.

## 31. Permission Pattern: Updating Only a Status Column

An application only reads id/status and updates status:

~~~sql
CREATE ROLE order_status_writer NOLOGIN;

GRANT USAGE ON SCHEMA sales
TO order_status_writer;

GRANT SELECT (id, status)
ON sales.orders
TO order_status_writer;

GRANT UPDATE (status)
ON sales.orders
TO order_status_writer;

GRANT order_status_writer TO app_service
WITH INHERIT TRUE, SET FALSE, ADMIN FALSE;
~~~

The application can run a prepared statement:

~~~sql
UPDATE sales.orders
SET status = 'PAID'
WHERE id = 101
  AND status = 'NEW';
~~~

The role is not granted `DELETE`, `TRUNCATE`, or ownership. However, privilege limits do not prevent invalid business state transitions on their own; transaction validation, authorization, and constraints/RLS are also needed where appropriate.

**Defense in depth:** least privilege limits the impact of SQL injection bugs, but does not replace parameterized queries and end-user authorization checks.

## 32. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Having SELECT means you can re-grant SELECT" | Requires grant option or an eligible grant path |
| "ADMIN OPTION means table owner" | Only manages membership of that role |
| "GRANT ALL means owner" | ALL covers only grantable object privileges |
| "Schema owner owns every table" | Schemas and tables have separate owners |
| "Having SELECT guarantees the query runs" | Also depends on schema USAGE, CONNECT, RLS, functions/sequences |
| "REVOKE is an absolute ban" | PostgreSQL REVOKE only withdraws the specified grant/option |
| "Revoking a member removes all access" | Direct grants, PUBLIC, or other memberships may remain |
| "INHERIT FALSE blocks role use forever" | `SET TRUE` still allows switching to the role |
| "SET FALSE protects an owner role even with INHERIT TRUE" | Inheriting ownership privileges can still create risks |
| "NOLOGIN cannot be used via SET ROLE" | NOLOGIN only prevents direct login |
| "PG16+ membership options work on PG15" | Syntax and semantics differ |
| "GRANT role TO PUBLIC" | Not supported in PostgreSQL |
| "Table INSERT grant automatically grants sequence" | Sequences have separate privileges |
| "ALL TABLES covers future tables" | Requires `ALTER DEFAULT PRIVILEGES` |
| "Defaults inherit from all role memberships" | Defaults follow the actual object-creating role |
| "Testing as superuser proves app privileges" | Superusers bypass privilege checks |
| "has_table_privilege TRUE means all rows are visible" | RLS and other layers still apply |
| "SET ROLE only adds privileges" | Can switch/lose privileges of the initial login role |
| "SQL Server DENY works like PG REVOKE" | Different models |
| "MySQL GRANT role activates automatically" | Must check active/default roles |
| "Oracle stored PL/SQL always uses role privileges" | Definer/invoker contexts differ |
| "SQLite has GRANT ROLE like PostgreSQL" | SQLite has no such model |

## 33. Practice Exercises With Solutions

Exercises use the `lab375` model when SQL is needed. Exercises that grant or revoke privileges are **conceptual or sandbox-only**—never execute them in operational environments. Each change to the role graph can affect later exercises.

### Exercise 1. Distinguish Owner and Reader

**Prompt:** `lab375_owner` owns `lab375.orders`, and `lab375_reader` has SELECT. Who can ALTER TABLE based solely on the described privileges?

**Solution:** The owner can manage the table definition per PostgreSQL rules; the reader cannot ALTER merely from holding SELECT.

### Exercise 2. Does GRANT ALL Allow DROP TABLE?

**Solution:** No. `GRANT ALL PRIVILEGES` on a table does not transfer ownership and does not grant a separate DROP privilege.

### Exercise 3. Missing Schema USAGE

**Prompt:** Alice has SELECT on the table but lacks schema USAGE. Is `SELECT * FROM lab375.orders` guaranteed to succeed?

**Solution:** No. Both schema access and table privileges are required, along with other conditions.

### Exercise 4. INHERIT TRUE, SET FALSE

**Prompt:** Alice receives reader with `INHERIT TRUE, SET FALSE`. Can Alice automatically read the table?

**Solution:** Yes, provided reader has SELECT and schema USAGE and no other constraints block it. `SET FALSE` does not block inheritance when `INHERIT TRUE` is set.

### Exercise 5. INHERIT FALSE, SET TRUE

**Prompt:** Bob receives writer with `INHERIT FALSE, SET TRUE`. Before `SET ROLE`, does Bob automatically have writer privileges?

**Solution:** Not via that edge. However, Bob can `SET ROLE` to writer if the session and membership path are valid.

### Exercise 6. INHERIT FALSE, SET FALSE

**Prompt:** Only one writer membership exists with both options FALSE. Can Bob use privileges through that membership?

**Solution:** Bob neither inherits them automatically nor can `SET` via that edge; if direct grants or other paths exist, the outcome could differ.

### Exercise 7. ADMIN TRUE With INHERIT FALSE

**Prompt:** Delegator has `ADMIN TRUE, INHERIT FALSE, SET FALSE` on reader. Can Delegator add Carol to reader, and can Delegator automatically SELECT through reader?

**Solution:** Delegator can manage membership when ADMIN rules are satisfied, and cannot automatically inherit SELECT via that edge because `INHERIT FALSE` is set.

### Exercise 8. Grant Option on a Table

**Prompt:** Delegator holds `SELECT WITH GRANT OPTION`. Can Delegator `GRANT DELETE`?

**Solution:** Not solely from SELECT grant option. Re-granting rights are tied to the specific privilege and object.

### Exercise 9. Alice Has SELECT Without Grant Option

**Solution:** Alice cannot grant SELECT to Carol merely from having read access; she needs grant option, ownership, or another permitted path.

### Exercise 10. CASCADE and RESTRICT

**Prompt:** Owner grants `SELECT WITH GRANT OPTION` to Alice, and Alice grants SELECT to Bob. What happens if Alice's grant option is revoked with RESTRICT?

**Solution:** It is rejected because Bob holds a dependent privilege. CASCADE can revoke dependent grants along that chain.

### Exercise 11. Two Privilege Sources

**Prompt:** Bob holds SELECT via Alice and directly from the owner. Does revoking Alice's chain with CASCADE strip Bob's SELECT?

**Solution:** No. The direct grant from the owner remains effective.

### Exercise 12. Revoking Only GRANT OPTION

**Prompt:** Does `REVOKE GRANT OPTION FOR SELECT` from Alice necessarily remove SELECT as well?

**Solution:** No; the intent is to withdraw re-granting ability while preserving read access.

### Exercise 13. REVOKE Membership vs. REVOKE ADMIN OPTION

**Solution:** Revoking membership removes the specified membership itself; revoking ADMIN OPTION only removes membership-management authority for that role, potentially keeping the membership intact.

### Exercise 14. Defaults for Future Tables

**Prompt:** You run `GRANT SELECT ON ALL TABLES IN SCHEMA` today, and create another table tomorrow. Will the new table automatically receive SELECT?

**Solution:** Not from that GRANT alone. You need `ALTER DEFAULT PRIVILEGES` for the table-creating role or an explicit GRANT after creation.

### Exercise 15. Object-Creating Role

**Prompt:** Default privileges are configured for owner, but migrations create tables under a different deploy role. Will new tables automatically receive owner's defaults?

**Solution:** Not necessarily. Default privileges apply based on the role actually creating the object, rather than aggregating across all role memberships.

### Exercise 16. SERIAL Sequence

**Prompt:** A service has INSERT on a table but lacks privileges on the sequence used by SERIAL. Can an error occur?

**Solution:** Yes; sequences have their own ACLs and may require `USAGE` depending on the operation.

### Exercise 17. Transferring Ownership

**Prompt:** Having SELECT on a table and knowing the new owner role's name—is that enough to run `ALTER TABLE OWNER TO`?

**Solution:** No. PostgreSQL requires current ownership rights, ability to `SET ROLE` to the new owner, the new owner holding `CREATE` on the schema, and related conditions.

### Exercise 18. Schema Owner vs. Object Owner

**Prompt:** Role A owns a schema, and B owns a table in that schema. Is A automatically the owner of the table?

**Solution:** No; the two ownerships are distinct. A manages the schema, which does not automatically make A the owner of every object inside it.

### Exercise 19. SET ROLE and Connection Pools

**Prompt:** A request runs `SET ROLE writer` and fails to RESET before returning the connection to the pool. What is the risk?

**Solution:** Subsequent requests may execute under an unintended role. Session state must be safely restored.

### Exercise 20. Checking Bob's Privileges

~~~sql
SELECT
    pg_has_role('lab375_bob', 'lab375_writer', 'MEMBER')
        AS is_member,
    pg_has_role('lab375_bob', 'lab375_writer', 'USAGE')
        AS can_inherit,
    pg_has_role('lab375_bob', 'lab375_writer', 'SET')
        AS can_set;
~~~

**Solution:** With the lab's `INHERIT FALSE, SET TRUE` edge, the output is typically TRUE, FALSE, TRUE.

### Exercise 21. SQL Server DENY

**Prompt:** Why can't you emulate SQL Server DENY with a single PostgreSQL REVOKE and expect all other roles to lose access too?

**Solution:** PostgreSQL REVOKE only removes the corresponding grant; other grant sources can remain. SQL Server has DENY with its own precedence and exception rules.

### Exercise 22. MySQL Role Activation

**Prompt:** A user is granted a MySQL role, but the role is not active or default. Will the user definitely exercise the role's privileges immediately?

**Solution:** No. Active/default roles and `SET ROLE` must be considered.

### Exercise 23. Oracle Definer-Rights PL/SQL

**Prompt:** A user can SELECT via a role directly, yet definer-rights stored PL/SQL lacks the expected privileges. Why?

**Solution:** Oracle has special rules for role privileges inside stored PL/SQL; direct grants to the definer or an appropriate invoker-rights design may be required.

### Exercise 24. Checking Table and Schema Privileges

~~~sql
SELECT
    has_table_privilege(
        'lab375_alice', 'lab375.orders', 'SELECT'
    ) AS table_select,
    has_schema_privilege(
        'lab375_alice', 'lab375', 'USAGE'
    ) AS schema_usage;
~~~

**Solution:** Two booleans for two privilege layers. They do not verify full Row-Level Security or view/function contexts on their own.

### Exercise 25. Least-Privilege Design

**Prompt:** A service only reads id/status and UPDATEs status, with no DELETE/ALTER/GRANT allowed. Propose a model.

**Solution:** A separate `NOLOGIN` owner role, a `NOLOGIN` writer group role with schema `USAGE`, `SELECT(id, status)`, `UPDATE(status)`, and no `DELETE`/`TRUNCATE`/`CREATE`/`GRANT OPTION`; the service receives membership with `INHERIT TRUE, SET FALSE, ADMIN FALSE` as appropriate; also verify transaction logic, authorization, and prepared statements.

## 34. Checklist When Investigating "permission denied"

1. Which database is the session connected to? What are `session_user` and `current_user`?
2. Which columns and objects does the actual SQL statement read or modify?
3. Are database `CONNECT` and schema `USAGE` granted?
4. Are table/column privileges granted directly or through which roles?
5. What `INHERIT`/`SET`/`ADMIN` edges exist in the role graph?
6. Are there grants from `PUBLIC` or another membership path?
7. Which role owns the object? Does the application accidentally hold owner privileges?
8. Does any sequence `nextval`, function `EXECUTE`, or type `USAGE` require separate privileges?
9. Is a `SECURITY DEFINER` or `security_invoker` view/function changing execution context?
10. Is RLS or a tenant policy filtering data?
11. Did a `REVOKE`/`CASCADE` affect another unchecked delegation chain?
12. Are `ALTER DEFAULT PRIVILEGES` configured for the exact creator role for new tables?
13. Are you testing permissions as superuser, skewing the results?
14. Is a leftover `SET ROLE` from a prior request lingering on a pooled connection?
15. Was PostgreSQL syntax confused with SQL Server/MySQL/Oracle?
16. Can **exact least privilege** be granted instead of `GRANT ALL`?

## 35. Official References

Always verify against your exact DBMS version because permission models are not completely uniform:

- [PostgreSQL — GRANT](https://www.postgresql.org/docs/current/sql-grant.html).
- [PostgreSQL — REVOKE](https://www.postgresql.org/docs/current/sql-revoke.html).
- [PostgreSQL — Role Membership](https://www.postgresql.org/docs/current/role-membership.html).
- [PostgreSQL — Role Attributes](https://www.postgresql.org/docs/current/role-attributes.html).
- [PostgreSQL — Privileges](https://www.postgresql.org/docs/current/ddl-priv.html).
- [PostgreSQL — Schemas](https://www.postgresql.org/docs/current/ddl-schemas.html).
- [PostgreSQL — SET ROLE](https://www.postgresql.org/docs/current/sql-set-role.html).
- [PostgreSQL — ALTER DEFAULT PRIVILEGES](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html).
- [PostgreSQL — System Information Functions](https://www.postgresql.org/docs/current/functions-info.html).
- [MySQL 8.4 — GRANT](https://dev.mysql.com/doc/refman/8.4/en/grant.html).
- [SQL Server — ALTER AUTHORIZATION](https://learn.microsoft.com/en-us/sql/t-sql/statements/alter-authorization-transact-sql).

## 36. Summary

- **Owners** manage objects and hold special capabilities distinct from ordinary `SELECT`/`UPDATE` privileges. `GRANT ALL PRIVILEGES` does not transfer ownership.
- **`WITH GRANT OPTION`** enables re-granting an object privilege; **`WITH ADMIN OPTION`** enables administering role membership. They are two separate mechanisms.
- PostgreSQL 16+ stores **`INHERIT`**, **`SET`**, and **`ADMIN`** individually per membership. Holding membership does not guarantee automatic access; `INHERIT FALSE` can still exercise privileges after `SET ROLE` if `SET TRUE` is enabled.
- Effective privileges can stem from multiple paths: **direct GRANTs, memberships, PUBLIC, ownership, and intermediary objects**. Revoking one path does not eliminate all paths.
- `REVOKE ... CASCADE` handles dependent grants, but does not remove access granted independently from another source.
- **Schema USAGE, table privileges, sequence/function privileges, RLS, and SECURITY DEFINER** must be treated as distinct layers when evaluating a SQL statement.
- **ALTER DEFAULT PRIVILEGES** sets default privileges for future objects created by a creator role, without changing existing tables' ACLs.
- **PostgreSQL, SQL Server, MySQL/MariaDB, Oracle, and SQLite** differ in ownership, role activation, and privilege administration; never copy syntax or assume identical behavior across systems.

Design SQL security with **isolated owner roles, least-privilege group roles, controlled memberships, restricted delegation, dependency-aware revocation, and real-account verification**, rather than relying on `GRANT ALL` as a default fix for access errors.
