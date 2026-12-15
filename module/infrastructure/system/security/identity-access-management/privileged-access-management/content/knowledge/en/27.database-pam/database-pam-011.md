# Review query privilege

## 1. Reviewing query privilege is reviewing data accessibility

Reviewing query privilege is the process of reconciling an identity's query-execution privileges against its approved task, data scope, and usage conditions.

In Database PAM, this work is not merely listing GRANT statements. Determine which paths an identity can actually use to read, alter, or impact data, then decide whether to keep, narrow, revoke, or time-bound them.

For example, an application only needs to view order status through a view that restricts fields. Yet the application account also belongs to a role with read privilege on the entire underlying table. Granting privilege on the view does not make the path to read the underlying table disappear.

A useful review must answer:

- Which identity is being evaluated?
- Where do privileges originate and how can they be activated?
- Which data, rows, columns, and operations are actually reachable?
- Do the privileges serve a current task?
- Are there indirect privileges via views, functions, procedures, or ownership?
- Is evidence sufficient to conclude, or does observation remain incomplete?
- Which workflows will privilege changes impact?
- How is post-change state proven to match the decision?

The goal is privileges fitting the job, not a report with fewer GRANT lines.

### Learning objectives

After this lesson, you can:

1. Distinguish declared privileges, usable privileges, and observed queries.
2. Map direct privileges, roles, PUBLIC, ownership, and indirect execution paths.
3. Inspect table-level, column-level, and row-level policies.
4. Design low-impact verification without spreading real data.
5. Record decisions and verify privilege remediation per PAM workflows.

## 2. Define scope before reading privileges

### 2.1. Principal, endpoint, and database

Identify at minimum:

| Component | What to verify |
|---|---|
| Principal | Stable identifier, user or workload type |
| Authentication source | Password, federation, certificate, or other mechanism |
| Endpoint | Exact instance, cluster, tenant, and environment |
| Database | Exact database containing objects |
| Session | Login identity and current execution identity |
| Tooling | Client, pool, proxy, or intermediary service |
| Owner | Business and technical accountable party |
| Purpose | Specific workflow needing privileges |

Display names like reporting or app-user are insufficient. Two environments can share the same name yet differ in data and roles.

### 2.2. Login identity differs from execution identity

A session can switch roles or execute modules under another context.

When inspecting via a reviewer account, results in the reviewer's session do not automatically describe the application's privileges. When checking inside a function with a special context, understand how that context affects results.

Every piece of evidence must record which identity was active when collected.

### 2.3. Humans and workloads have different needs

An engineer needs temporary privileges to handle an incident. An application may need a recurring set of operations.

Do not use human administrative privileges as a runtime account. Nor use application credentials for manual support sessions, because accountability and lifecycles become hard to separate.

## 3. Three types of information to keep separate

### 3.1. Declared privileges

These are configured grants, memberships, attributes, or policies.

They show inputs to the privilege model, yet do not always answer full usability.

### 3.2. Effective privileges in context

This is the ability to perform operations considering relevant context: active roles, ownership, conditions, rows, columns, and execution paths.

A principal may lack direct SELECT on a table yet still read part of its data via a granted view or routine.

### 3.3. Observed activity

Audit or telemetry shows queries captured within the observation scope.

Seeing no usage can occur because:

- Privileges are genuinely no longer needed.
- Workflows run monthly, quarterly, or seasonally.
- A fallback path was not used during the period.
- It was used, yet log sources did not record or retain it.
- Queries ran through intermediary modules or principals.
- Query grouping fails to map back to objects.

These three types of information complement rather than replace one another.

## 4. Mapping paths that grant privileges

```mermaid
flowchart TD
    P["Principal under review"] --> G["Direct grants"]
    P --> R["Roles or memberships"]
    P --> U["Privileges to PUBLIC or broad groups"]
    P --> O["Ownership or special attributes"]
    P --> M["Views, functions, or procedures"]
    R --> D["Actual data and operations"]
    G --> D
    U --> D
    O --> D
    M --> D
```

The diagram structures the analysis. Concrete privilege evaluation mechanisms must follow the exact engine and version.

### 4.1. Direct grants

Read exact objects, permission types, grantors, and delegation capabilities.

Distinguish privilege on one object from privilege on a schema, database, or broader scope.

### 4.2. Memberships and activatable roles

A principal can receive privileges via direct roles or membership chains.

In some systems, being a member, receiving privileges immediately, and switching to a role are separate capabilities. Check paths tools or applications can use, not just role state at session open.

### 4.3. PUBLIC and broad groups

Privileges granted to a wide set of identities can create paths missed by reports filtering only by username.

In PostgreSQL, PUBLIC is a pseudo-role representing all roles. Privileges along this path must be examined when evaluating access capability. [PostgreSQL — Privileges](https://www.postgresql.org/docs/18/ddl-priv.html).

Do not equate it with the schema named public; those are two different concepts.

### 4.4. Ownership and administrative privileges

Object owners or principals with high privileges may be able to bypass restrictions ordinary accounts obey.

Runtime accounts owning data must be evaluated as privileged designs, not merely accounts with a few grants.

### 4.5. Ability to create or alter privilege-granting paths

Someone able to edit roles, alter widely called routines, or administer identity sources can influence query privileges even without holding SELECT today.

PAM reviews must record those administrative paths alongside data-read privileges.

## 5. Privilege scope is not just SELECT on tables

| Dimension | Example questions |
|---|---|
| Database and schema | Can it connect and resolve needed objects? |
| Object | Which tables, views, sequences, or routines does it hold privileges on? |
| Column | Can it read sensitive fields or only permitted fields? |
| Row | Are there restrictions by tenant, unit, or business scope? |
| Operation | Read, insert, update, delete, execute, export data, or administer? |
| Context | Used directly, via role, or via module? |
| Time | Standing or only when a grant is activated? |
| Operational resources | Can queries impact load, locks, or storage? |

### 5.1. SELECT does not equal low impact

Read privileges can allow extracting sensitive data or running expensive queries.

A query returning few rows does not necessarily process little data. LIMIT also does not guarantee the entire execution plan is cheap.

Data privilege reviews and performance controls must coordinate, without using an execution timeout as a substitute for proper access privileges.

### 5.2. The first keyword is insufficient for classification

A SELECT statement can invoke functions. Functions can read additional data or cause other side effects depending on definition and privileges.

Do not classify every statement starting with SELECT as "safe read-only." Understand invoked routines and dependencies.

### 5.3. Column privileges and table privileges

A principal without table-level SELECT can still have privileges on certain columns, depending on the engine.

Conversely, broad table-level SELECT can render a narrow column-grant design ineffective at restricting access.

Test both permitted operations and forbidden sensitive fields using appropriate test data.

## 6. Views, functions, and procedures are separate privilege paths

### 6.1. Views are not just aliases

When using a view as a boundary, inspect:

- Which columns and rows are returned.
- Whether sensitive functions or dependencies exist.
- Under which context underlying data privileges are checked.
- Whether direct read paths to source tables exist.
- Who can alter the view or objects the view depends on.
- Whether the view is updatable or read-only under existing privileges.

In PostgreSQL, security_invoker affects using the caller's privileges rather than the owner's when checking underlying relations. Therefore, read actual configuration rather than assuming every view evaluates privileges identically. [PostgreSQL — CREATE VIEW](https://www.postgresql.org/docs/18/sql-createview.html).

### 6.2. Routines running with stronger privileges than the caller

A SECURITY DEFINER function in PostgreSQL executes with the privileges of its owner.

Review owner, EXECUTE privilege, parameters, body, and objects resolved by the function. Documentation emphasizes managing search_path to avoid resolving objects from untrusted schemas. [PostgreSQL — CREATE FUNCTION](https://www.postgresql.org/docs/18/sql-createfunction.html).

Do not conclude a principal cannot read data solely because it lacks direct table privileges when it can still call a routine returning that data.

### 6.3. Dynamic SQL and inputs

A high-privilege routine must control how inputs select objects or construct statements.

Parameterization protects certain syntactic boundaries when used properly, yet does not determine which tenant, table, or data scope the caller is permitted to pick.

Evaluate authorization for both input values and target objects.

### 6.4. Modules can be a valid narrow privilege path

Not every indirect access is a flaw. A properly designed routine or view can expose a narrow function without opening general table privileges.

The review objective is verifying it grants only approved capabilities and the caller has no broader alternative path.

## 7. Row policies, tenants, and session identity

### 7.1. Object privileges do not fully describe visible rows

Holding SELECT on a table does not ensure seeing all rows if an appropriate row-level security mechanism exists. Yet the existence of a policy also does not prove every principal obeys that policy.

PostgreSQL distinguishes ordinary principals from superusers, BYPASSRLS roles, and owners; owners typically have special behavior, while FORCE ROW LEVEL SECURITY plays a specific role. [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/18/ddl-rowsecurity.html).

Test under the exact context needing protection rather than using an administrative session and extrapolating to ordinary users.

### 7.2. Application filters are not automatically a database boundary

An application may always append a tenant condition to queries. This does not restrict the database account if that account can submit another query via a direct path.

If using policies based on session context, determine who sets the value, whether the source is trustworthy, and whether the client can change itself to another tenant.

A variable holding tenant_id does not become proof of authority merely because its variable name looks reasonable.

### 7.3. Connection pools can leak context

If a connection is used for tenant A and returned to the pool without properly restoring state, tenant B's request may receive the wrong context.

Design mechanisms to set, scope, and clean up context fitting the framework and transaction model.

Do not test only isolated queries. Include interleaved multi-user scenarios and connection reuse.

### 7.4. Do not record real data in row–column evidence

Use fixtures containing synthetic rows for two tenants and simulated sensitive columns.

Evidence needs only to indicate whether boundaries held or failed along with test references. Real customer data need not be exported to prove a policy works.

## 8. Metadata review example on PostgreSQL

The SQL statements below are for a PostgreSQL 18 lab or authorized compatible environment. They have not been executed against a database during lesson authoring.

Assume the lab already has:

- Principal app_runtime_demo.
- Role report_reader_demo.
- Schemas reporting and sales.
- View reporting.order_summary_demo.
- Table sales.orders_demo with columns order_id and customer_email.

If objects do not exist, prepare proper fixtures before use. Do not swap in production object names and run without defining scope.

### 8.1. Record reviewer session context

```sql
SELECT
    session_user AS login_identity,
    current_user AS effective_identity,
    current_database() AS database_name;
```

Output describes the session running the statement. It does not prove a subsequent test query executed under app_runtime_demo.

### 8.2. Check directly related privileges

```sql
SELECT
    has_schema_privilege(
        'app_runtime_demo',
        'reporting',
        'USAGE'
    ) AS can_use_reporting_schema,

    has_table_privilege(
        'app_runtime_demo',
        'reporting.order_summary_demo',
        'SELECT'
    ) AS can_select_summary,

    has_table_privilege(
        'app_runtime_demo',
        'sales.orders_demo',
        'SELECT'
    ) AS has_table_level_select_on_source;
```

This checks permissions on selected objects, not proof that every workflow query can run.

Also inspect column privileges, related schema privileges, row policies, activatable roles, and module paths.

### 8.3. Do not overlook column privileges

```sql
SELECT
    has_any_column_privilege(
        'app_runtime_demo',
        'sales.orders_demo',
        'SELECT'
    ) AS has_select_on_any_source_column,

    has_column_privilege(
        'app_runtime_demo',
        'sales.orders_demo',
        'order_id',
        'SELECT'
    ) AS can_select_order_id,

    has_column_privilege(
        'app_runtime_demo',
        'sales.orders_demo',
        'customer_email',
        'SELECT'
    ) AS can_select_customer_email;
```

Having privilege on one column does not mean SELECT on all columns. Table-level privileges are also factored into column-checking functions per PostgreSQL's model.

Do not treat a table-level false result as proof the table is completely unreadable.

### 8.4. Distinguish membership, immediate use, and role switching

```sql
SELECT
    pg_has_role(
        'app_runtime_demo',
        'report_reader_demo',
        'MEMBER'
    ) AS is_member,

    pg_has_role(
        'app_runtime_demo',
        'report_reader_demo',
        'USAGE'
    ) AS privileges_available_without_set_role,

    pg_has_role(
        'app_runtime_demo',
        'report_reader_demo',
        'SET'
    ) AS can_set_role;
```

These checks answer different questions. A review must inspect all contexts the principal can switch into, not just the initial session privilege set.

The functions are documented officially; when using another version, verify corresponding capabilities and semantics. [PostgreSQL — Access Privilege Inquiry Functions](https://www.postgresql.org/docs/18/functions-info.html).

### 8.5. List visible grants within scope

```sql
SELECT
    grantor,
    grantee,
    table_schema,
    table_name,
    privilege_type,
    is_grantable
FROM information_schema.table_privileges
WHERE table_schema IN ('sales', 'reporting')
ORDER BY
    table_schema,
    table_name,
    grantee,
    privilege_type;
```

Note metadata visibility limits of the reviewer session. An empty result does not prove absence of privileges system-wide.

In PostgreSQL, role_table_grants also omits access paths via PUBLIC compared to table_privileges in the described context. Do not treat that one view as a complete catalog of all possible privileges. [PostgreSQL — role_table_grants](https://www.postgresql.org/docs/18/infoschema-role-table-grants.html).

### 8.6. Check row policy in the right context

```sql
SELECT row_security_active('sales.orders_demo');
```

This function's result depends on the current user and environment. If run as a reviewer or administrator, do not record it as if it were the application's result.

Combine with inspecting policies, principal attributes, and row–column fixtures under authorized context.

## 9. Points to note when reviewing SQL Server

### 9.1. Catalogs do not always list all effective privileges

sys.database_permissions is useful for reading declared permissions, yet permissions of fixed database roles do not appear completely in that view. Metadata is also subject to caller visibility restrictions.

Therefore, a report reading only this view can miss principal privileges. [Microsoft Learn — sys.database_permissions](https://learn.microsoft.com/en-us/sql/relational-databases/system-catalog-views/sys-database-permissions-transact-sql?view=sql-server-ver17).

### 9.2. Use tools evaluating the right context

SQL Server provides sys.fn_my_permissions to view effective permissions on a securable within the appropriate context. When evaluating another principal, an authorized way to switch or impersonate context is needed rather than assuming the reviewer session equals the target session. [Microsoft Learn — sys.fn_my_permissions](https://learn.microsoft.com/en-us/sql/relational-databases/system-functions/sys-fn-my-permissions-transact-sql?view=sql-server-ver17).

Combine server roles, database roles, objects, modules, and product-specific execution mechanisms.

### 9.3. Do not transfer rules across engines

Do not apply PUBLIC, ownership, inheritance, or deny semantics of one engine onto another.

A multi-database review tool needs separate adapters and evidence per type, rather than dumping all grants into one table and computing privileges with one universal formula.

## 10. Current privileges and privileges on future objects

### 10.1. Narrowing existing objects does not address re-granting sources

A migration or pipeline can grant broad privileges on new objects. Fixing only an existing table leaves future tables able to create unintended access paths.

Review object-creating roles, migration templates, and automated privilege-granting mechanisms.

### 10.2. Default privileges on PostgreSQL

ALTER DEFAULT PRIVILEGES affects privileges of objects created in the future; it does not modify privileges of existing objects.

Identify the exact object-creating role and configuration scope, rather than editing a default and reporting all old privileges changed. [PostgreSQL — ALTER DEFAULT PRIVILEGES](https://www.postgresql.org/docs/18/sql-alterdefaultprivileges.html).

### 10.3. Role of owner and pipelines

Runtime roles should not accidentally own all objects merely because they were used to run migrations.

If a pipeline can create high-privilege routines or alter views called by runtime, the pipeline is also a path affecting query privileges.

Reviews must coordinate with code and change management, not only database login accounts.

## 11. Reconciling with needs and usage history

### 11.1. Build a task–privilege matrix

Example for an application displaying only order statuses:

| Task | Data needed | Potentially fitting privilege | What must be verified |
|---|---|---|---|
| View status | order_id, status | Read restricted view | No broad source-table read path |
| Look up one order | Order within exact scope | Checked view or routine | Cannot select another tenant's order |
| Create order | Input fields | Routine or DML per design | Cannot self-edit administrative fields |
| Diagnose error | Needed metadata or logs | Task-based temporary privilege | Does not open all customer data |
| Migration | Approved structural changes | Dedicated deployment identity | Privilege not retained at runtime |

This is design analysis. Concrete permission sets must be mapped to the engine and application.

### 11.2. Observation window must cover real cycles

An account not querying for a few days may still serve month-end close, reconciliation, or backup recovery.

Determine cycles, owners, and supplementary evidence. Intervals such as 30 or 90 days are illustrative operational choices, not sufficient standards for every service.

### 11.3. A successful query does not prove valid authority

Observed activity indicates capability or observed behavior. It does not by itself prove approval.

Similarly, "the application currently uses it" is not a reason to keep all privileges if a planned narrower path can replace them.

### 11.4. Do not use missing logs as proof of non-use

Know which event types audit records, whether sampling exists, whether statements are masked or normalized, and which period retention still covers.

When pooling or shared logins exist, assess ability to attribute queries back to workloads or original users. Client-set application_name or labels are not themselves authentication proof.

## 12. Testing privileges without drawing false conclusions

### 12.1. Prepare fixtures and plan

Select synthetic data, representative principals, and owner-approved cases.

Include:

- Exact permitted operation.
- Wrong operation type.
- Wrong object.
- Sensitive column.
- Wrong tenant or row.
- Activated and unactivated roles.
- Connection reuse in pools.
- After temporary privileges are revoked.

Do not use real data to execute a broad query merely to see whether it gets blocked.

### 12.2. Test under the real identity

If using impersonation or context switching, know which parts it simulates.

An object-privilege check may not fully simulate logins, identity mappings, session-based policies, or proxy configuration.

Specify which checks are metadata inspections and which are direct tests with authorized credentials.

### 12.3. Permission checks do not replace testing returned data

A helper returning true does not prove RLS, views, or masking produce the right business output.

Verify boundaries with fixtures. For example, tenant A's user receives only A's rows, sensitive columns do not appear, and callable routine paths do not widen scope.

### 12.4. Do not use EXPLAIN ANALYZE as a side-effect-free check

In PostgreSQL, EXPLAIN with ANALYZE actually executes the statement. Therefore, modifications or side effects of invoked routines can occur.

Do not treat it as a default safe privilege test for all SQL. Examine statement type, target objects, and environment before picking verification tools. [PostgreSQL — EXPLAIN](https://www.postgresql.org/docs/18/sql-explain.html).

### 12.5. Distinguish permission denied from other causes

A failing query may stem from missing objects, wrong schema, missing dependencies, timeouts, function errors, or data errors.

Do not record that privileges were blocked without identifying which control actually produced the error. A test failing due to a broken connection does not prove authorization works.

## 13. Post-review decisions

The following decision states can be used:

| Decision | When appropriate | Evidence needed |
|---|---|---|
| KEEP | Privileges fit current task | Owner, scope, and verification |
| NARROW | Real need exists yet privileges are broad | Alternative path, dependencies, plan |
| REVOKE | No longer needed or mis-granted | Scope, impact, and execution confirmation |
| TIME_BOUND | Needed only per task | Conditions, duration, and revocation method |
| INVESTIGATE | Insufficient data or conflict exists | Gaps, owner, and resolution deadline |

### 13.1. Decisions must state reasons

Do not write only "owner approved." Know which task and data the owner approved.

Example:

> Keep status view read privilege for runtime; narrow read path to source table containing email; convert special diagnostic privilege to time-bound grant.

This is a decision mappable to changes and verification.

### 13.2. Distinguish reducing privileges from fixing applications

A broad privilege may be masking an application dependency. If revoked immediately, valid workflows may break.

Prepare alternative paths, tests, and appropriate rollout schedules. Do not use disruption risk as an excuse to keep privileges indefinitely without an owner and plan.

### 13.3. Do not apply REVOKE from a blind list

Revoking one grant can impact shared roles or delegation chains.

Know the exact object, grantee, grantor, and dependencies. If the engine offers cascading options, assess before executing.

This lesson describes the review workflow; it does not execute privilege changes on a real database.

## 14. Review record and evidence

An internal record might look like:

```yaml
review_reference: QUERY-PRIVILEGE-REVIEW-DEMO-052

scope:
  engine_profile_reference: postgresql-18-demo
  instance_reference: orders-instance-demo
  database_reference: orders-db-demo
  principal_reference: app-runtime-demo

business_need:
  owner_reference: orders-platform-owner
  task_reference: show-order-status
  data_scope_reference: order-summary-only

observations:
  metadata_record_reference: METADATA-DEMO-161
  role_path_record_reference: ROLE-PATH-DEMO-29
  activity_window_reference: ACTIVITY-WINDOW-DEMO-08
  runtime_test_reference: PRIVILEGE-TEST-DEMO-36

finding:
  type: broader-source-table-access-than-approved
  affected_object_reference: sales-orders-demo
  access_path_reference: legacy-reporting-role-demo

decision:
  action: NARROW
  approved_target_reference: summary-view-access-demo
  reviewer_reference: database-security-reviewer
  owner_approval_reference: APPROVAL-DEMO-490

follow_up:
  change_reference: CHANGE-DEMO-913
  verification_state: pending
  next_review_reference: TRACKED-REVIEW-DEMO
```

Values are illustrative. This schema is not IAM configuration and does not alter privileges by itself.

### 14.1. Record provenance of conclusions

Retain:

- Metadata source and collection timestamp.
- Reviewer identity and visibility scope.
- Principal or context used in tests.
- Engine version.
- Observed log scope.
- Checks not yet performed.
- Remaining limitations or conflicts.

A report omitting limitations can be misused to conclude more broadly than evidence supports.

### 14.2. Keep only necessary data

Do not put passwords, tokens, connection strings containing secrets, or real data results into records.

If SQL statements contain sensitive literals, sanitize appropriately before storing as shared evidence. Normalization must not erase information needed to identify objects and operation types.

### 14.3. Protect those holding review privileges

Reviewers typically need metadata and narrow inspection privileges, not superuser by default.

If high privilege is required for a specific verification, use a dedicated grant, duration, approval, and closure. Do not let a review account become a standing path to read all data.

## 15. Post-remediation verification

### 15.1. Re-read privilege paths

Confirm the exact grant or membership changed, while checking alternative paths such as other roles, PUBLIC, owners, or routines.

Deleting one grant line while the principal retains the same capability through another role has not met the objective.

### 15.2. Test both allow and deny directions

Valid workflows must keep operating. Out-of-scope operations must be blocked by the exact intended control.

If an out-of-scope query fails for lack of fixture data, do not use that as proof of successful revocation.

### 15.3. Connections and caches need separate consideration

Membership or privilege changes can take effect differently depending on engine, session type, and authentication mechanism.

Verify both new sessions and pool-managed connections where relevant. Do not assume PAM grant expiration or password changes close all existing database sessions.

### 15.4. Temporary privileges can create other privileges

Someone granted brief administrative capability can create grants, routines, or principals that live longer.

Ending a review or privilege remediation session requires reconciling changes within the task scope, not merely checking that the initial account logged out.

### 15.5. Configuration sources can re-grant privileges

Migrations, configuration management, or pipelines can recreate old grants.

Fix the exact managed source, then check after a representative deployment or rebuild where appropriate. A correct temporary state does not prove privileges remain sustainably accurate.

## 16. End-to-end scenario: runtime only needs a status view

The Checkout application uses principal app_runtime_demo. The owner-approved need is displaying order ID and status via view reporting.order_summary_demo.

Review discovers:

- Principal has SELECT on the view.
- It also has a path to read table sales.orders_demo via an old role.
- The table has a customer_email column outside the need.
- A diagnostic routine can return broader data.
- Recent logs recorded only view queries.
- Runtime can switch to another role under certain conditions.

### 16.1. Insufficient conclusions

You cannot conclude privileges are correct solely because:

- Application screens display only two fields.
- No direct grant exists on the table.
- No reads of the underlying table appeared over a few weeks.
- Querying the view succeeded.
- The principal is named readonly.

Examine every reachable usage path.

### 16.2. Decision direction

A plan for owner and reviewer to evaluate:

1. Keep the view read path if it fits scope.
2. Narrow membership permitting reading the underlying table.
3. Review the diagnostic routine and call privileges.
4. Address out-of-task role-switching capability.
5. Check row policies and view contents.
6. Update automated privilege-granting sources.
7. Test workflows and prohibited paths.

It is unnecessary to revoke everything and rebuild from scratch. Choose changes with clear scope and sufficient evidence.

### 16.3. Completion evidence

Prove the application still reads the view under the right identity, cannot read out-of-scope data via identified paths, and is not re-granted old privileges by configuration sources.

If unverified paths remain, retain investigating status or scope conclusions to completed parts.

## 17. Verification matrix

The following cases use synthetic fixtures in an authorized environment.

| Check | Expectation | Evidence |
|---|---|---|
| Read approved view | Succeeds for exact data fields | Context and test output without real data |
| Read underlying source table directly out of scope | Blocked | Error from corresponding privilege control |
| Read sensitive column | Unreachable per design | Column-specific test |
| Read another tenant's rows | Returns no out-of-scope data | Two-tenant fixture and trusted context |
| Call approved routine | Provides only approved function | Check parameters, data, and side effects |
| Call out-of-task routine | Blocked | EXECUTE privilege and real context |
| Switch to stronger role | Disallowed if out of task | Check SET ROLE path or equivalent mechanism |
| Privileges via PUBLIC or broad group | Creates no unintended path | Metadata plus testing |
| New sessions and active pools | Reflects state per design | Connection lifecycle test |
| Post-migration created objects | Have baseline-compliant privileges | Check creating source and future config |
| Audit | Traces principal and relevant operations | Log scope and linkage quality |
| Revoke temporary privileges | No capability beyond expiration | Observation at database and new issuance path |

Do not mark PASS for every item merely because a privilege-calculation tool returns a high-level summary.

## 18. Common review mistakes

### 18.1. Filtering GRANT only by username

This misses roles, memberships, PUBLIC, ownership, and paths via modules.

### 18.2. Using a privileged reviewer to test data

Administrator results do not represent runtime accounts or ordinary users.

### 18.3. Treating absence of logs as non-use

Know coverage and business cycles. Missing evidence must stay marked as missing evidence.

### 18.4. Fixing grants only on current objects

Migration sources or default privileges can keep granting out-of-scope privileges to new objects.

### 18.5. Trusting the name readonly

Role names or ticket labels do not fully describe real privileges, callable routines, and reachable data.

### 18.6. Review with only a decision, no readback

A signed table while database privileges remain unchanged is unfinished work.

Separate decision, change, and verification so status accurately reflects progress.

## 19. Analysis exercise

A service shares a database account across multiple tenants. Operations asserts the account is read-only because:

- Role name is report_readonly.
- The application always appends tenant_id to SQL.
- No direct grants on sensitive tables appear in the report.
- The report pulled from one catalog using a restricted reviewer account.
- The account can call a function owned by a strong owner.
- Connection pools have no tenant-switching tests.
- Post-review, the team removed only one old grant in the database without fixing migrations.

Answer:

1. Which privilege paths could have been missed?
2. What do the role name and application tenant filter prove?
3. How must the function and ownership be inspected?
4. Is an empty catalog result enough to conclude no privileges exist?
5. Which tests are needed for pools and rows–columns?
6. How do you confirm privileges are not re-granted?

### Analysis guide

Inspect roles, role-activation capability, broad privileges, ownership, and execution paths via functions. A report lacking metadata can miss information, so reviewer limits must be stated.

Role names do not prove privileges. Tenant filtering may be application behavior yet does not bind arbitrary SQL the principal could submit.

Functions must be evaluated for owner, execution context, EXECUTE privileges, parameters, and dependencies. Lack of direct table privileges does not eliminate data access through them.

Tests must use exact identities, multi-tenant fixtures, sensitive columns, and connection reuse scenarios. Do not substitute real data or administrator sessions for these tests.

Finally, fix migrations and automated privilege sources, then read back state and verify post-deployment appropriately. Manual grant deletion alone is unlikely to stay durable.

## 20. Key takeaways

Reviewing query privilege means reconciling tasks against actual data accessibility, not merely counting GRANTs.

Distinguish privilege metadata, privileges in each context, and observed activity. Each source has limits that must be explicitly recorded.

Roles, ownership, views, functions, row policies, column privileges, and future configuration sources can all affect conclusions.

A complete review includes concrete decisions, controlled changes, verification under appropriate identities, and evidence that out-of-scope paths have been addressed.
