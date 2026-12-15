# DML privilege

## Lesson objectives

After this lesson, you can:

- Determine the data read and modification privileges needed for a task.
- Distinguish table-level, column-level, row-level, and business-level privileges.
- Grant privileges through well-scoped roles, avoiding unnecessary ownership and delegation capabilities.
- Verify effective privileges, query impact, and revocation boundaries.
- Design a PAM workflow for temporary DML access and retain appropriate evidence.

## 1. What is DML privilege?

**DML privilege** is the authority to perform operations on data inside a database. Typical operations include inserting, updating, and deleting rows; read privilege is usually reviewed alongside this group when designing data access.

Terminology and the classification of SELECT may vary across documentation, such as separating it out as data querying. In this lesson, what matters is effective privilege: who can read or alter which data, how, and under what conditions.

This lesson uses PostgreSQL 18 to illustrate syntax. PAM principles apply more broadly, but exact syntax or privilege assumptions should not be copied verbatim onto another database management system.

### 1.1. Having DML privilege does not equal structural administration privilege

Having UPDATE on a table does not grant permission to alter table definitions or administer identities. Conversely, if someone owns an object or holds another administrative role, effective scope may be much broader than the visible DML privileges.

Separate:

- Data manipulation privileges.
- Structure definition and modification privileges.
- User, role, and privilege management privileges.
- Ownership privileges.
- Privileges via functions, procedures, views, or special mechanisms.

### 1.2. Data privileges can still be very powerful privileges

A non-DBA account can still cause severe consequences if permitted to alter balances, change payment statuses, delete history, or read all customer information.

Risk assessment must be based on data and business consequences, not merely role names. A role named support or read-only does not by itself prove a safe scope.

## 2. Common privileges

| Privilege or operation | Capability to control | Typical risk |
|---|---|---|
| SELECT | Read permitted data | Data exposure or broad harvesting |
| INSERT | Add rows or assign values to permitted columns | Creating business-invalid transactions or records |
| UPDATE | Modify data within permitted scope | Changing amounts, owners, or statuses |
| DELETE | Remove rows | Data loss and dependent relation impacts |
| MERGE | Conditionally choose insert/update/delete actions | Hard to assess if looking only at a single statement name |
| TRUNCATE | Whole-table operation per engine-specific privilege | Broad impact, not equivalent to conditional DELETE |

PostgreSQL allows granting certain privileges at the column level and distinguishes TRUNCATE from DELETE. GRANT syntax also separates object privileges from role membership. [PostgreSQL 18: GRANT](https://www.postgresql.org/docs/18/sql-grant.html).

### 2.1. One statement may require multiple privileges

In PostgreSQL, UPDATE requires privilege on the column being modified and SELECT privilege for columns read in expressions or conditions. [PostgreSQL 18: UPDATE](https://www.postgresql.org/docs/18/sql-update.html).

Example:

~~~sql
UPDATE payments.invoice
SET status = 'reviewed'
WHERE invoice_id = 1001
  AND status = 'pending';
~~~

This is a syntax example, not a command intended for a real database in the workspace. Both privilege to update status and privilege to read columns participating in the condition must be considered.

Do not resolve every privilege error by granting SELECT or UPDATE on the entire schema. Identify the actual statement and required data scope.

### 2.2. MERGE is not an authorization bypass

In PostgreSQL, there is no standalone MERGE privilege replacing constituent privileges. Required privileges depend on the actions and columns used in the statement. [PostgreSQL 18: MERGE](https://www.postgresql.org/docs/18/sql-merge.html).

When evaluating a sync or upsert tool, inspect what it can insert, update, or delete; do not look only at the UI action name.

## 3. Authorizing across four dimensions

### 3.1. Table and object

Identify specific tables, views, or objects. Avoid schema-wide privileges when a task needs only one table.

Identically named tables in two databases or two schemas can have different sensitivity levels. The plan must record full target identifiers, environment, and data owner.

### 3.2. Column

Not everyone modifying data needs to modify every column.

For example, support staff may need to edit notes without being permitted to alter amounts or a record's tenant. Column-level privileges reduce direct operational scope, but broader remaining privilege paths must still be checked.

### 3.3. Row

Table- or column-level UPDATE privilege does not automatically create a tenant condition. If row limits are required, an appropriate mechanism must exist at the database or a tightly controlled execution path.

An instruction to "remember to add WHERE tenant_id = ..." is only procedural if the user can still send arbitrary SQL.

### 3.4. Business conditions

Privilege on a status column does not automatically specify which state transitions are permitted. INSERT privilege does not prove a record has been approved.

Constraints such as monetary limits, creator/approver separation, or transaction states require dedicated business enforcement. These may be enforced via constraints, workflows, procedures, or the application layer per design, but the responsible layer must be explicitly identified.

## 4. Inventorying effective privileges

Before granting more privileges, know what an identity already has across all paths:

- Direct grants.
- Inherited roles.
- Role-switching capability.
- Administrative membership or ownership.
- Privileges granted to PUBLIC depending on object type and configuration.
- Views or routines that can access data on the caller's behalf.
- Shared credentials of applications or tools.

In PostgreSQL, role membership can grant privileges via INHERIT or SET ROLE depending on options and membership chains. [PostgreSQL 18: Role Membership](https://www.postgresql.org/docs/18/role-membership.html).

### 4.1. A narrow role does not subtract old broad privileges

If someone already has table-wide UPDATE through role A, granting role B that only updates notes does not remove the ability to update amount.

Similarly, omitting DELETE from a new role does not prove the user cannot delete data via another role or a callable routine.

### 4.2. Separate owners from DML operators

Ownership carries object-management capabilities beyond normal data needs. Support accounts or application accounts should not own all tables merely to avoid permission denied errors.

A typical design separates deployment owner, application role, and operational role. Concrete implementation depends on the database management system and deployment process.

### 4.3. Human accounts differ from application accounts

Application accounts need privileges matching service functionality and lifecycle. Operators need individual identities for accountability.

If a human logs in using a shared application credential, database audit may see only the application. Storing credentials in a vault does not recover the acting human identity.

## 5. Lab example: restricted DML role

The statements below are illustrative material for an empty lab database with dummy data. They have not been executed against any system.

Assumptions:

- The lab preparer has authority to create schemas, tables, and roles.
- The DML role is not an owner, superuser, or row-control-bypassing role.
- No other grants broaden privileges beyond the example.
- example_operator is an existing test individual login, managed separately.
- This lesson does not create or distribute passwords.

### 5.1. Prepare objects

~~~sql
CREATE SCHEMA pam_lab;

CREATE TABLE pam_lab.adjustment (
    id bigint PRIMARY KEY,
    tenant_id integer NOT NULL,
    amount numeric(12, 2) NOT NULL CHECK (amount > 0),
    status text NOT NULL CHECK (status IN ('pending', 'reviewed')),
    note text
);

INSERT INTO pam_lab.adjustment
    (id, tenant_id, amount, status, note)
VALUES
    (1001, 42, 50.00, 'pending', 'lab tenant 42'),
    (2001, 84, 75.00, 'pending', 'lab tenant 84');
~~~

The table uses caller-supplied ids so the example does not depend on sequences.

Positive-amount and status-set constraints protect only partial validity. They do not prove an adjustment was approved by an authorized person.

### 5.2. Create the privilege-holding role

~~~sql
CREATE ROLE pam_adjustment_operator NOLOGIN;

GRANT USAGE ON SCHEMA pam_lab
TO pam_adjustment_operator;

GRANT SELECT ON TABLE pam_lab.adjustment
TO pam_adjustment_operator;

GRANT INSERT (id, tenant_id, amount, status, note)
ON TABLE pam_lab.adjustment
TO pam_adjustment_operator;

GRANT UPDATE (status, note)
ON TABLE pam_lab.adjustment
TO pam_adjustment_operator;
~~~

The role is permitted to read the table, insert records, and update two columns. The example does not grant DELETE, TRUNCATE, amount updates, ownership, or WITH GRANT OPTION.

This remains a significant privilege. SELECT permits reading rows allowed by row mechanisms; INSERT permits setting the listed columns, including amount and tenant unless additional restrictions exist.

### 5.3. Attach to test login

~~~sql
GRANT pam_adjustment_operator
TO example_operator
WITH ADMIN FALSE, INHERIT FALSE, SET TRUE;
~~~

The example requires switching roles when using the privilege and does not grant administrative capability over that membership. This does not automatically bound time; the privilege management system must handle granting and revoking per the approved window.

The test account must still be checked for other privilege sources. A login holding owner privileges does not become a least-privilege identity merely by receiving this membership.

## 6. Adding tenant row restrictions

PostgreSQL supports Row-Level Security to restrict rows read or modified by policy. Table owners, superusers, and BYPASSRLS roles must be evaluated separately; TRUNCATE does not undergo RLS row filtering. [PostgreSQL 18: Row Security Policies](https://www.postgresql.org/docs/18/ddl-rowsecurity.html).

### 6.1. Simple policy for lab data

Someone with authority over the table can configure:

~~~sql
ALTER TABLE pam_lab.adjustment
ENABLE ROW LEVEL SECURITY;

CREATE POLICY adjustment_tenant_42
ON pam_lab.adjustment
FOR ALL
TO pam_adjustment_operator
USING (tenant_id = 42)
WITH CHECK (tenant_id = 42);
~~~

The policy uses a fixed tenant for illustration, not a complete multi-tenant identity design.

- USING restricts which rows can be accessed under the policy.
- WITH CHECK restricts data for new rows or rows after corresponding modifications.
- The policy does not automatically grant DELETE if the role lacks DELETE privilege.
- Must be tested with an identity that does not own the table and cannot bypass RLS.

### 6.2. Inspect combined policies

If other policies or roles exist, outcomes may differ from the example. Inventory all active policies and how they combine.

Do not test as owner and conclude a policy is broken or working while ignoring owner bypass paths. Nor treat FORCE ROW LEVEL SECURITY as a way to stop anyone with table-management privileges from changing policies.

### 6.3. Do not trust client-supplied tenants

In a real system, tenant must be bound to a verified identity and context. If a caller can set a session variable themselves to select another tenant without validation, a policy relying on that variable may not create the intended boundary.

Design must specify who sets context, when it can change, and whether connection pools clear old context when switching users.

## 7. Verifying privileges and results in the lab

### 7.1. Confirm current identity

Log in as example_operator, then:

~~~sql
SET ROLE pam_adjustment_operator;

SELECT session_user, current_user;
~~~

Know who authenticated initially and which role is the active execution context. Do not look only at the login name shown in a tool UI.

### 7.2. Check column and table privileges

~~~sql
SELECT
    has_column_privilege(
        current_user,
        'pam_lab.adjustment',
        'note',
        'UPDATE'
    ) AS can_update_note,
    has_column_privilege(
        current_user,
        'pam_lab.adjustment',
        'amount',
        'UPDATE'
    ) AS can_update_amount,
    has_table_privilege(
        current_user,
        'pam_lab.adjustment',
        'DELETE'
    ) AS can_delete;
~~~

Under clean lab assumptions, the expectation is that note is updatable, amount is not updatable, and DELETE is not granted.

PostgreSQL provides privilege-checking and session-information functions as shown in the example. [System Information Functions](https://www.postgresql.org/docs/18/functions-info.html).

These functions do not prove every row is accessible or that business logic permits the action. Object privileges and row policies must be checked separately.

### 7.3. Verify row read capability

~~~sql
SELECT id, tenant_id, amount, status
FROM pam_lab.adjustment
ORDER BY id;
~~~

With the lab policy and appropriate identity, only tenant 42 data is displayed. If tenant 84 appears, review identity, ownership, bypass attributes, policies, and related privilege sources.

Do not use real customer data to test filtering in a learning environment.

### 7.4. Test permitted modification in a lab transaction

~~~sql
BEGIN;

UPDATE pam_lab.adjustment
SET status = 'reviewed',
    note = 'checked in lab'
WHERE id = 1001
  AND tenant_id = 42
  AND status = 'pending'
RETURNING id, tenant_id, status, note;

ROLLBACK;
~~~

The example uses ROLLBACK to avoid persisting changes during the test. In real environments, commit or rollback decisions must follow an approved plan.

The status condition helps detect when data is no longer in the expected state. If zero rows are updated, diagnose the cause rather than dropping the condition and re-running.

### 7.5. Denial testing

In separate lab cases, verify:

- Cannot update amount under this role's privileges.
- Cannot DELETE rows.
- Cannot TRUNCATE the table.
- Cannot insert rows with tenant_id other than 42.
- Cannot read or modify another tenant's rows via the designed path.

Statements expected to error should be run in separate cases. If a statement fails inside a PostgreSQL transaction, handle transaction state before continuing; do not mix multiple tests and misinterpret subsequent errors.

## 8. SQL privileges do not replace business authorization

### 8.1. One column can carry multiple impact levels

If a user is permitted to UPDATE status, they may be able to change directly from pending to reviewed within SQL limits. The database does not automatically know whether that person reviewed the record or obtained independent approval.

Stricter business requirements might include:

- Only update the specific approved record.
- Only when current state is appropriate.
- Only within a specific time window.
- With an approver distinct from the executor.
- With value caps.
- With validation against related data.
- Disallowing edits on records under hold.

These conditions must be enforced by a concrete design, not merely written in ticket notes.

### 8.2. When to use a specialized operation path

For high-consequence actions, users can call a controlled task or routine rather than receiving direct UPDATE privilege.

That path must validate identity, parameters, scope, and state. If broad direct DML privileges remain simultaneously, users can bypass the workflow.

### 8.3. High-privilege routines must be protected

In PostgreSQL, SECURITY DEFINER changes the execution privilege context to the function owner. Design must examine owner, EXECUTE privilege, object names, search_path, and input handling. [CREATE FUNCTION and SECURITY DEFINER](https://www.postgresql.org/docs/18/sql-createfunction.html).

A function accepting arbitrary SQL and running it with strong privileges can defeat a narrow DML role.

Do not assert an account is system-wide read-only merely because it lacks direct UPDATE on tables. Consider the routines and other execution paths it is permitted to call.

## 9. Row limits, transactions, and concurrent changes

### 9.1. GRANT is not a row-count cap

UPDATE privilege on a column does not limit updates to one row at a time. If users can submit direct SQL, they can write broader conditions within permitted rows.

Quantity caps, approved ID sets, and business conditions must be enforced in the workflow or appropriate target mechanism.

### 9.2. Previews can go stale

Counting rows before updating and executing afterward does not guarantee the same dataset. Other transactions can insert or change rows between the two moments.

Depending on the task, use state conditions, versioning, locking, or appropriate isolation levels. Do not copy one locking approach for every case because it can cause waits and disruptions.

### 9.3. Transactions do not solve every consequence

Transactions help control database state according to engine capabilities. However, external side effects or work picked up by other systems may have independent lifecycles.

Know what triggers, routines, and related integrations do before concluding ROLLBACK will reverse all consequences.

### 9.4. Affected row count does not prove data correctness

Updating one row can still mean updating the wrong customer or wrong status. Evidence must check identifiers, conditions, and business outcomes.

A "statement executed" response also does not prove the transaction committed. When a client loses connection near commit time, state reconciliation may be required before retrying.

## 10. Dependencies outside the granted table

### 10.1. Schemas, sequences, and supporting objects

Table privileges do not automatically include all privileges on dependent objects. For instance, a default using a sequence may require inspecting sequence privileges separately depending on implementation.

When troubleshooting errors, check the actual objects needed. Avoid granting ALL on all tables and sequences just because one INSERT path fails.

USAGE on a schema allows looking up and using objects per their respective privileges; it does not mean CREATE objects or SELECT all tables.

### 10.2. Triggers and data relationships

DML on a table can fire triggers or affect related data depending on definitions, constraints, and execution privileges.

Change plans must account for those effects. Do not inspect only the first table appearing in the statement and ignore impacts on other tables.

### 10.3. Views and functions

A view or function can provide an alternative access path to data. Evaluate specific security semantics rather than assuming direct table privileges explain all effective privileges.

Objects designed to mask columns or restrict operations must also be checked for definition-modification privileges and access to underlying paths.

## 11. New privileges and future objects

A single grant on all existing tables in a schema does not explain privileges on tables created afterward. Conversely, overly broad default privileges can silently grant access to new data to old roles.

PostgreSQL ALTER DEFAULT PRIVILEGES affects objects created in the future and does not alter grants of existing objects; consider the object-creating role and configuration scope. [ALTER DEFAULT PRIVILEGES](https://www.postgresql.org/docs/18/sql-alterdefaultprivileges.html).

### 11.1. Migration is a privilege-change event

When adding a new table or altering columns, ask:

- Who owns the object?
- Which roles receive default privileges?
- Does the table have the same sensitivity as older tables?
- Have row policies and routine paths been configured?
- Is there an interval where the object exists with unintended privileges?

Do not check only that the application runs after migration. Also check intentionally disallowed accesses.

### 11.2. Avoid broad grants just to save maintenance effort

A privilege on "all current and future tables" may fit certain trusted roles, but must be an intentional decision. It should not be the default for every support or reporting account.

## 12. PAM design for temporary DML

A DML grant request should include:

| Item | Question |
|---|---|
| Identity | Who executes and who is accountable? |
| Target | Which database, schema, table, and environment? |
| Privilege | Read, insert, update, or delete what? |
| Columns and rows | Which columns, which tenant, which object set? |
| Business rules | Which state conditions, caps, and approvals? |
| Duration | When granted, renewed, and terminated? |
| Session | Which connections and transactions must be tracked? |
| Evidence | Which grant, operation, commit, and readback results? |
| Recovery | How can it be rolled back, compensated, or restored? |

### 12.1. Grant via lifecycle-managed role or identity

Temporary membership or a per-request identity can be granted according to system capabilities. When using credentials, protect them via a vault or appropriate issuance mechanism.

Do not take credential expiration as proof that all open sessions and granted privileges have automatically ended.

### 12.2. Do not grant delegation capability unnecessarily

WITH GRANT OPTION on objects and membership administration capability are privileges that require separate review. Someone making a data change normally does not need to grant privileges to others.

If a special need exists, track resulting grants and how to revoke the entire associated chain.

### 12.3. Track connection pool context

If multiple users share a pool, database audit may see only the pool's principal. A trustworthy mechanism to link identity and request is required.

Client-supplied application name or request ID fields can help correlation but are not themselves proof of user authentication.

## 13. Revocation and verifying access termination

Lab membership revocation example, executed by an authorized person:

~~~sql
REVOKE pam_adjustment_operator
FROM example_operator;
~~~

This operation removes one membership path; it is not a promise that all privileges of example_operator have disappeared.

### 13.1. Check other privilege sources

Inspect direct grants, other roles, ownership, PUBLIC, and callable routines. If delegation privilege existed, reconcile resulting grants.

In PostgreSQL, REVOKE handles specified privileges or memberships; privileges received via other sources and grant dependencies must be reviewed. Do not use CASCADE casually without evaluating impact. [PostgreSQL 18: REVOKE](https://www.postgresql.org/docs/18/sql-revoke.html).

### 13.2. Active sessions with privileges need separate inspection

Do not infer from revoking membership or changing a password that all connections have vanished. In particular, a session that has switched role context or is executing statements must be handled according to actual database behavior.

Determine when to close connections, stop statements, or handle transactions. Such measures can affect locks, running work, and consistency.

### 13.3. Revocation does not undo commits

Committed data remains after the executor's privileges are revoked. Exported copies are not automatically recalled.

Recovery requires a separate decision: revert, compensate, restore, or remediate consequences. Do not blindly restore data if other legitimate transactions modified the same objects afterward.

### 13.4. Post-revocation verification

Verify under the appropriate identity context:

- Cannot re-acquire privileges via the closed path.
- No out-of-policy DML privileges remain from other sources.
- Related sessions and transactions have clear states.
- No unhandled derived grants or credentials remain.
- Final data state has been reconciled.

## 14. DML audit and evidence

### 14.1. What must be linked

- Requester and approver.
- Database identity, effective role, and session.
- Database, schema, and object.
- Operation type and permitted scope.
- Start, response, commit, or rollback timestamps.
- Data verification results.
- Grant and revocation events.
- Open exceptions.

Do not assume every database management system logs all these fields. Audit sources must be configured and tested appropriately.

### 14.2. Protecting data in logs

SQL can contain customer details, tokens, or sensitive business values in literals and parameters. Logging full statements or results is not always appropriate.

It may be necessary to combine query templates, session metadata, job IDs, storable object identifiers, and sanitized results. Retain enough facts for investigation without creating an uncontrolled new sensitive data store.

### 14.3. Audit success differs from business verification

A log indicating UPDATE was accepted does not prove the user updated the right value or that commit was confirmed after a network incident.

The verifier or system must reconcile results against the plan. If facts are insufficient, the report should record unreconciled rather than guessing success or immediately re-running.

## 15. Scenario: updating notes while accidentally holding privilege to update money

A support account is granted a new role only for updating notes. However, the account was already a member of an old role with table-wide UPDATE.

### 15.1. Why does the design look right yet remain exposed?

The administrator inspected only the new grant manifest, not total effective privileges. A narrow role does not eliminate a broad role.

Within the same system, a callable routine can also create an unexpected data-modification path if uninventoried.

### 15.2. Remediation

1. Inventory all privilege sources for the account.
2. Verify column privileges under the real context.
3. Remove or adjust unnecessary broad paths per plan.
4. Review related routines and ownership.
5. Test allowed tasks and tasks that must be denied.
6. Monitor privilege changes after migrations or membership edits.
7. Retain evidence of final state, not just the new GRANT statement.

### 15.3. If incorrect changes already occurred

Do not stop at revoking the role. Identify affected records, which transactions committed, and business impact.

The recovery plan must account for subsequent legitimate changes rather than overwriting with an entire old data copy.

## 16. Test matrix

| Test case | Result to verify |
|---|---|
| Read permitted columns | Succeeds within expected scope |
| Read data outside tenant | Restricted by chosen enforcement mechanism |
| Update note | Permitted per plan |
| Update amount | Denied if not granted via another path |
| Insert row for right tenant | Matches privilege and policy |
| Insert row for wrong tenant | Cannot bypass row restriction |
| DELETE or TRUNCATE | Disallowed if outside need |
| Call routine | Creates no out-of-design scope bypass |
| Use another role | No overlooked broad privileges remain |
| JIT window expires | Evidence exists for remaining privileges and sessions |
| Timeout near commit | Reconcile before retry |
| Create new table | Default privileges and policies match |
| Statement logging | Does not expose data outside permitted locations |

Denial tests carry equal value to success tests. Tests must use dummy data or approved objects.

## 17. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Granting ALL for convenience | Adds privileges beyond needed DML | List exact privileges and objects |
| Treating schema USAGE as privilege on all tables | Misunderstands scope | Check each privilege layer |
| Checking only direct grants | Misses roles and ownership | Inventory effective privileges |
| Narrow column privileges while keeping broad table privileges | Column restriction fails objective | Address broad privilege source |
| Asking users to manually add WHERE tenant | Restriction exists only in instructions | Use appropriate row mechanism or workflow |
| Assuming RLS protects against all owners/superusers | Misses bypass paths | Test with right identities and administrative privileges |
| Thinking UPDATE status equals business approval | Bypasses separation of duties | Control state transitions |
| Ignoring triggers/routines | Misses indirect impact | Review execution paths |
| Only changing password to end privileges | Sessions and other privilege sources may remain | Verify privileges and connections |
| Retrying when commit is unclear | May double-write or corrupt state | Reconcile and deduplicate per business logic |
| Logging full data for audit | Creates new exposure source | Store minimum necessary evidence |
| Closing record immediately after revoke | Ignores already-committed data | Verify outcomes and consequences |

## 18. Practice

### Exercise 1: Designing a support role

A team only needs to read record IDs, statuses, and edit notes. They must not edit monetary amounts or delete data.

Build a table- and column-level privilege matrix. List other privilege sources that must be inspected for the narrow role to be effectively enforced.

### Exercise 2: Tenant restriction

A user has UPDATE on the note column but may only operate on tenant 42.

Explain why column privileges are insufficient. Design a row-policy test using a non-owner identity and state the risks if tenant is taken from client-supplied data.

### Exercise 3: Temporary DML window

An account is granted membership for 20 minutes. After revocation, an open connection and a transaction with an undetermined outcome remain.

Write a runbook to block new issuance, evaluate sessions, handle the transaction, and verify privileges. Do not assume changing the password solves everything.

### Exercise 4: Lost commit response

A tool reports a timeout immediately upon sending COMMIT for a data-adjustment task.

Identify the evidence needed before retrying, how to reconcile, and how to use business identifiers to reduce the risk of duplicate execution.

### Exercise 5: Post-migration inspection

A new sensitive table is created in a schema where a reporting role was previously granted broad privileges.

Evaluate default privileges, owner, existing grants, row policies, and accessibility via views or routines. List denial cases to test.

## 19. Key takeaways

DML privilege must be designed around data and task: right object, right column, right row, and right business conditions. SQL privileges are only one part of the control system, and do not automatically create approval workflows or caps.

PAM must manage identity, privilege sources, duration, sessions, and outcome evidence. A complete revocation must be verified via effective privileges and final data state, while addressing any accesses or consequences that have already occurred.
