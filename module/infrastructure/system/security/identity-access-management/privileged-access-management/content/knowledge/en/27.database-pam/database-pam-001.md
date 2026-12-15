# Database superuser

A database superuser is an identity or privilege state with very broad administrative capabilities within a database management system. This is a privilege that must be inventoried and controlled separately in Privileged Access Management (PAM), because the user can simultaneously affect data, accounts, configuration, and protection mechanisms.

This concept does not have an identical implementation across all products. One system uses a SUPERUSER attribute, another uses an administrative server role, while a managed database service may only provide a provider-limited set of administrative privileges. Actual capabilities must be determined rather than inferred from account names such as postgres, root, admin, or sa.

This lesson uses PostgreSQL 18 as the primary technical example and briefly compares it with SQL Server and Amazon RDS for PostgreSQL. The illustrative queries are solely for inventory or verification in an authorized environment; do not perform grant, disconnect, or credential change operations on a real system.

## 1. Learning objectives

After this lesson, you can:

- Explain why a superuser differs from a role granted many standard privileges.
- Distinguish between login, role, object owner, operating system administration, and cloud administration.
- Identify paths to obtain high privileges beyond direct login.
- Separate routine DBA tasks from tasks that truly require superuser.
- Design JIT, approval, vault, session monitoring, and revocation flows.
- Understand the limitations of RLS, table privileges, and internal logs with respect to a superuser.
- Build evidence, tests, and runbooks for a compromised credential scenario.

## 2. Superuser is a special privilege boundary

### 2.1. Not just more GRANTs

In PostgreSQL, a database superuser bypasses permission checks, except for the right to log in. Therefore, revoking a table privilege from a superuser cannot be treated as a way to force that identity to obey the same restrictions as an ordinary user. [Role attributes in PostgreSQL 18](https://www.postgresql.org/docs/18/role-attributes.html).

The difference has design implications:

~~~text
Ordinary role
    -> permitted to work through granted privileges and conditions

Superuser
    -> capable of bypassing many permission check boundaries in the engine
~~~

If a task only requires reading a view, the user should be granted privileges appropriate for that view. Do not grant superuser and expect the view to remain an enforced boundary against them.

### 2.2. Scope may be larger than one database

In PostgreSQL, roles are defined at the database cluster level, not merely within a single database. Here, a cluster is the collection of databases sharing one PostgreSQL installation and role catalog, not the Kubernetes cluster concept. [CREATE ROLE command](https://www.postgresql.org/docs/18/sql-createrole.html).

Someone logging into the billing database does not thereby impact only billing while holding superuser status. The inventory must accurately identify the instance or cluster and the entire scope that can be affected.

### 2.3. Superuser does not replace authentication

Having high privileges inside the engine does not mean automatically bypassing all connection layers:

- Network paths still need to be permitted.
- The client must pass through an appropriate authentication mechanism.
- The credential or authentication method must still be valid.
- Conditions at a gateway can still be enforced if that path is mandatory.

In PostgreSQL, client authentication configuration such as pg_hba.conf determines how connections are authenticated. This is a different layer from privileges on objects after connecting. [PostgreSQL client authentication configuration](https://www.postgresql.org/docs/18/auth-pg-hba-conf.html).

PAM should leverage those independent boundaries, while verifying that no direct connection path bypasses the workflow.

### 2.4. High privilege does not equal operating system root

Database superuser and operating system root are two different concepts. However, certain database capabilities can interact with files or programs on the host under the privileges of the database process.

For example, PostgreSQL distinguishes client-side COPY from server-side file or PROGRAM operations; server-side operations are subject to the corresponding checks and operating system privileges. [PostgreSQL COPY command](https://www.postgresql.org/docs/18/sql-copy.html).

When assessing blast radius, consider the database service account, mounts, host data, network connections, and managed service limits. Do not assume database superuser is always OS root, but do not treat the SQL boundary as the ultimate impact boundary either.

## 3. Commonly confused concepts

| Concept | Meaning to distinguish |
| --- | --- |
| Login | Ability to initiate a connection using an identity |
| Privileged role | Set of administrative capabilities defined by the engine or platform |
| Object owner | Owner of an object, having administrative capabilities tied to that object |
| Database owner | Owner of a database according to the product's model |
| Database superuser | Very broad privilege state within the engine scope |
| OS administrator | Administration of the underlying host and processes |
| Cloud administrator | Administration of services, networking, backups, or credentials via the control plane |
| PAM administrator | Administration of the privilege-granting system, vault, or broker |

Privileges can create cross-layer impact paths. For example, a host administrator can control database files or processes; a cloud administrator can manage snapshots or account reset mechanisms according to service permissions.

Therefore, a Database PAM inventory should not stop at the list of SQL accounts.

### 3.1. Object owner is not necessarily superuser

An object owner has administrative capabilities over their own object according to engine rules. That may be enough to modify data, structure, or policies attached to the object, but an owner should not be assumed to be an instance-wide superuser.

Conversely, removing the superuser attribute does not guarantee an identity has low privileges if it still owns many objects, holds role administration privileges, or has a path to switch to another principal.

### 3.2. Account name is not proof of privilege

An account named readonly may be granted administrative privileges. An account named postgres in a managed service may not have the true SUPERUSER attribute.

Reports must be based on:

- Role attributes.
- Membership and role-switching capabilities.
- Direct privileges.
- Ownership.
- Ability to grant further privileges.
- Permitted functions or execution mechanisms.
- Boundaries imposed by the provider.

Do not use naming conventions as a control in place of verification.

## 4. Differences across platforms

### 4.1. Self-managed PostgreSQL

PostgreSQL represents superuser privilege via a role attribute. Other attributes such as CREATEDB or CREATEROLE are separate capabilities and must not be equated with SUPERUSER.

In design, specify accurately "needs to create databases", "needs to view monitoring metrics", or "needs to manage a group of roles" before choosing privileges. The word "DBA" is not sufficient to determine that superuser must be granted.

### 4.2. SQL Server

In SQL Server, members of the fixed server role sysadmin can perform any activity on the server and are not restricted by DENY in the normal manner. This is why a data-level DENY permission should not be used as an assurance for someone who still holds sysadmin. [Server-level roles in SQL Server](https://learn.microsoft.com/en-us/sql/relational-databases/security/authentication-access/server-level-roles?view=sql-server-ver17).

Do not infer that every role with "admin" in its name has the same scope as sysadmin, or that the self-managed SQL Server model is identical across all Azure SQL services.

### 4.3. Amazon RDS for PostgreSQL

RDS for PostgreSQL provides rds_superuser for service-supported administrative tasks. The customer's administrative account does not have true PostgreSQL SUPERUSER and does not have host OS access as in a self-managed PostgreSQL. [The rds_superuser role](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Appendix.PostgreSQL.CommonDBATasks.Roles.rds_superuser.html).

Even so, managed administrative privileges can still cause major impact to data and accounts. Do not lower control rigor merely because the provider retains part of the privileges.

### 4.4. Record version and deployment model

Each design document should specify:

- Engine and version.
- Self-managed or managed service.
- Instance or cluster scope.
- Authentication mechanism.
- Administrative roles used.
- Functions restricted by the provider.
- Cloud or OS privileges that could create alternative paths.

This information must be re-evaluated when upgrading or changing platforms.

## 5. Impact of a compromised superuser credential

### 5.1. Data confidentiality

A high-privilege session can access data beyond normal application scope, export data, or create new access paths. Specific scope depends on the engine and environment.

Assess all of the following:

- Business data.
- Metadata that could lead to other systems.
- Improperly stored credentials or secrets.
- Backups and replicas.
- Data across multiple databases within the same administrative scope.

### 5.2. Integrity

Potential impacts include:

- Modifying or deleting data.
- Changing structure.
- Altering execution logic.
- Changing ownership or policies.
- Creating new principals.
- Granting privileges to another identity.
- Changing configuration affecting transaction processing.

Looking only at login events will not sufficiently detect subsequent privilege persistence paths.

### 5.3. Availability

Administrative privileges can affect connections, workloads, configuration, and resources. An operation valid in terms of privilege can still cause severe disruption if used in the wrong scope.

PAM must tie privileges to runbooks and job objectives, not merely verify that the operator is a member of the DBA group.

### 5.4. Concealment capability

If the same principal can modify audit configuration, delete local logs, or change evidence export destinations, investigative data may be weakened.

An important protective boundary is storing evidence where the user currently exercising database privileges cannot self-administer within that same scope. Higher-level OS, cloud, and organizational privileges must also be evaluated to know where the real boundary lies.

## 6. Why RLS and table privileges cannot restrict every administrator

### 6.1. PostgreSQL RLS

In PostgreSQL, superusers and roles with BYPASSRLS bypass row-level security. Regular table owners also bypass RLS, unless FORCE ROW LEVEL SECURITY is applied to the owner. FORCE RLS does not turn a superuser into a principal restricted by RLS. [Row Security Policies](https://www.postgresql.org/docs/18/ddl-rowsecurity.html).

Design consequences:

- RLS can serve as a boundary for an appropriate application role.
- RLS is not an assurance against access by a PostgreSQL superuser.
- A requirement to "only view data of one tenant" should not be implemented using an otherwise unconstrained superuser session.

### 6.2. Masking and encryption must be placed in the right model

A data-masking view or masking mechanism can serve a specific group of users. Verify whether an administrator can access the underlying source, change the definition, or bypass it.

Similarly, storage encryption protects according to the storage layer's model; it does not by itself prevent an engine already permitted to decrypt data from returning results to a high-privilege principal.

If the goal is to restrict even database administrators from accessing plaintext, an appropriate key or data separation architecture is required and all access paths must be evaluated. Do not infer that guarantee merely from enabling encryption at one layer.

### 6.3. "Read-only superuser" is a claim that requires verification

Someone holding superuser who is merely instructed to run only SELECT is not a read-only identity. Session default settings or operational conventions are also not necessarily boundaries they cannot alter.

If a gateway provides restriction functionality, the assurance exists only to the extent that the gateway genuinely enforces it and cannot be bypassed. Check protocols, statements, invoked functions, and direct connection paths.

Prefer an engine-restricted role tailored to the need whenever that satisfies the task.

## 7. Inventorying identities and privilege escalation paths

### 7.1. Minimum inventory

| Attribute | Example to record |
| --- | --- |
| Target | Specific PostgreSQL instance or cluster |
| Environment | Production, staging, or recovery |
| Principal | User login, automation, or emergency account |
| Owner | Accountable person or group |
| Authentication source | Password, certificate, federation, or other mechanism |
| Usage path | Gateway, direct, local socket, job |
| High privilege | SUPERUSER, membership, or corresponding administrative mechanism |
| Scope | Database, cluster, and related systems |
| Purpose | Which task actually requires it |
| Credential | Storage location and rotation mechanism |
| Session | Duration, refresh, and termination capability |
| Evidence | PAM, database audit, OS, or cloud audit |
| Exception | Justification, owner, and review expiration |

Accounts that do not log in directly still need to be reviewed if others can switch to that role.

### 7.2. Querying roles in PostgreSQL 18

~~~sql
SELECT
    rolname,
    rolsuper,
    rolcanlogin,
    rolcreatedb,
    rolcreaterole,
    rolreplication,
    rolbypassrls,
    rolvaliduntil
FROM pg_roles
ORDER BY rolname;
~~~

pg_roles provides role information and masks the password field. These columns assist in attribute inventory; they do not by themselves represent all effective privileges or all escalation paths. [pg_roles view](https://www.postgresql.org/docs/18/view-pg-roles.html).

There is no need to export password hashes to list superusers. The inventory itself can still contain sensitive metadata and requires restricted read access.

### 7.3. Membership and role-switching capability

In PostgreSQL 18, inherited privileges and SET ROLE capability are affected by membership options. Special role attributes are not automatically inherited like object privileges; the ability to switch to the corresponding role must be analyzed according to the version's rules. [Role membership](https://www.postgresql.org/docs/18/role-membership.html), [CREATE ROLE attribute and membership rules](https://www.postgresql.org/docs/18/sql-createrole.html).

Example inventory of direct relationships:

~~~sql
SELECT
    granted_role.rolname AS granted_role,
    member_role.rolname AS member_role,
    membership.admin_option,
    membership.inherit_option,
    membership.set_option
FROM pg_auth_members AS membership
JOIN pg_roles AS granted_role
    ON granted_role.oid = membership.roleid
JOIN pg_roles AS member_role
    ON member_role.oid = membership.member
ORDER BY granted_role.rolname, member_role.rolname;
~~~

The columns reflect membership in the PostgreSQL 18 catalog. [pg_auth_members catalog](https://www.postgresql.org/docs/18/catalog-pg-auth-members.html).

The query shows only direct edges. When evaluating a principal, multi-level membership paths and related conditions must be processed; do not treat this result as a complete effective-privilege report.

### 7.4. Privileges outside the role catalog

Additional items to inventory:

- Credentials in vaults or configuration files.
- Password reset permissions via the control plane.
- Host administration privileges and service accounts.
- Permissions to modify authentication mappings.
- Permissions to read backups or snapshots.
- Permissions to create recovery environments from copies.
- Administrative permissions on database brokers or connectors.
- Permissions to modify automation that can use high-privilege credentials.

A principal without the rolsuper flag can still control another principal that holds that privilege.

## 8. Separating routine tasks from superuser

### 8.1. List tasks before granting privileges

A DBA team may need to:

- Monitor performance.
- View connection metrics.
- Deploy schemas.
- Manage a group of objects.
- Cancel disruptive queries.
- Operate backups.
- Manage accounts within a scope.
- Recover from incidents.
- Perform special operations on the engine.

Tasks do not share the same scope, and not all of them require superuser.

### 8.2. Use specialized privileges where appropriate

PostgreSQL has predefined roles for capabilities such as monitoring and certain administrative tasks. They remain sensitive privileges, can change across versions, and must be evaluated before granting. [Predefined Roles](https://www.postgresql.org/docs/18/predefined-roles.html).

Do not automatically grant a broad role simply because its name sounds close to the task. For example, needing to view one metric does not necessarily require all system-wide monitoring privileges.

A task matrix might look like:

| Task | Privilege direction |
| --- | --- |
| View dashboard | Restricted metric source or view |
| Read reconciliation data | Required view, table, or tenant scope |
| Schema migration | Deployment role with managed ownership and scope |
| Connection diagnostics | Appropriate monitoring privilege with audit |
| Special operations | Specialized privilege or controlled runbook |
| Operations truly needing superuser | Approved and monitored exception session |

### 8.3. Applications do not use superuser to fix permission errors

If an application gets permission denied, identify the exact action, object, and role being used.

Do not fix by:

- Turning the application user into a superuser.
- Using administrative credentials to run all requests.
- Having migration and runtime share a powerful account.
- Granting system-wide privileges to avoid tracking new schemas.

Application runtime, migration, monitoring, and backup should have separate identities based on need. The exact split depends on the engine and tooling.

### 8.4. Automation also needs boundaries

A nightly job is no less risky than a human user merely because it has no interactive UI.

An owner, scope, credential expiration, refresh mechanism, and evidence are needed for each run. If automation can create new superusers itself or modify a connector to fetch other credentials, the permissions controlling that automation must also be reviewed.

## 9. Conditional superuser privilege-granting workflow

### 9.1. Reference sequence

~~~text
Business need
    |
    v
Prove narrower privileges do not suffice
    |
    v
Define target, runbook, impact, and duration
    |
    v
Policy or accountable approver approves
    |
    v
Create grant and issue controlled access path
    |
    v
Verify identity and effective privileges
    |
    v
Execute, monitor, and store evidence
    |
    v
Block further issuance, end session, revoke, and reconcile
~~~

This is a proposed PAM model. It does not mean every engine natively provides a grant object or the ability to expire all privileges via one configuration field.

### 9.2. Requests must be sufficiently specific

A request should state:

- Target instance or cluster.
- Environment.
- Task and justification for needing superuser.
- Planned runbook or change.
- Potential impact.
- Expected timing.
- Executor.
- Approver and owner.
- Recording or audit requirements.
- Recovery plan if the operation fails.

If true superuser is granted, do not document that the privilege is effective on only one table when the engine does not enforce that restriction. The approved task scope and the technical scope of the privilege must be stated separately.

### 9.3. Illustrative operational grant

~~~yaml
grantId: DB-GRANT-2841
requester: dba-017
target:
  service: billing-database
  instanceId: pg-production-01
  environment: production
requestedCapability: emergency-superuser-session
purpose: Execute reviewed recovery runbook
runbookReference: DB-RUNBOOK-42
approvalReference: CHG-2841
session:
  maximumDurationSeconds: 900
  monitoredAccessRequired: true
  renewalRequiresEvaluation: true
state: approved
~~~

This is an illustrative PAM schema, not SQL or a native PostgreSQL object.

A 900-second duration only provides assurance if the system can enforce it on the new issuance path and has a clear policy for already-established connections.

### 9.4. Separate approval from execution based on impact level

For high-privilege work, an approver independent from the executor may be required depending on organizational policy.

Determine who can modify:

- Approval conditions.
- Role catalog.
- Connectors.
- Credential issuance workflow.
- Trusted runbook versions.
- The grant data itself.

Do not let a requester modify the justification or basis and then use that basis to obtain privileges.

## 10. Vault, broker, and credentials

### 10.1. Vault protects credentials, does not automatically narrow privileges

Placing a superuser password in a vault helps manage credential storage and retrieval according to system capabilities. It does not automatically alter privileges inside the database or close open connections.

Determine:

- Who can retrieve secrets or request connections.
- Whether the secret is exposed to the user.
- Whether direct connection paths exist.
- Who rotates credentials.
- How new and old credentials are verified.
- Behavior when the vault is unavailable.
- How to avoid exposing credentials in logs and client tools.

MFA at the vault gate protects that path only if no other credential or method allows bypassing it.

### 10.2. Two access issuance patterns

| Pattern | Potential advantages | Controls required |
| --- | --- | --- |
| Issue credential to client | Compatible with many tools | Copying, caching, and use outside monitored paths |
| Broker connects on user's behalf | Can reduce secret exposure and manage sessions | Broker privileges, protocol capabilities, bypass paths, and identity evidence |

Specific products must be tested. Do not assume a database proxy fully understands every related statement, extension, or protocol.

### 10.3. Individual accounts and shared accounts

Prefer attribution to each individual or run.

If a shared database principal via a broker is unavoidable:

- The broker must authenticate users individually.
- Have a session ID and grant.
- Correlate to the corresponding backend.
- Control direct access.
- Store evidence outside the scope of the database user.
- Manage concurrent users.

A client-supplied field such as application name or SQL comment is not tamper-proof identity evidence.

### 10.4. Planned credential rotation

Rotation must check:

- Where the current credential is used.
- Impact on jobs, pools, and recovery tools.
- Distribution mechanism for the new credential.
- Ability to block new connections with the old credential.
- Existing connections.
- Recovery procedure if a connector loses access.

Changing a password should not be reported as having terminated all old sessions. Credential status and connection status must be verified separately.

## 11. JIT is not just a password expiration date

### 11.1. VALID UNTIL has a specific scope

In PostgreSQL, VALID UNTIL sets an expiration for a password, not for the role in general, and does not apply in the same way to non-password authentication. [VALID UNTIL rules](https://www.postgresql.org/docs/18/sql-createrole.html).

Therefore, do not use this field alone to claim:

- All login methods have expired.
- Membership has been revoked.
- All old connections have ended.
- All high-privilege tasks have stopped.
- Temporary roles have been cleaned up.

### 11.2. Separate the expirations

A design may have:

- PAM grant duration.
- Credential expiration.
- Window to open new connections.
- Duration for using a privileged role.
- Maximum connection lifetime.
- Renewal conditions.
- Cleanup timing.

Values must be linked but should not be treated as a single object. The system must know which component enforces each milestone.

### 11.3. Temporary role cleanup must inspect ownership

A temporary role may have owned objects or granted privileges to another principal. Do not automatically bulk-delete dependent objects merely to make cleanup succeed.

Define beforehand:

- What the role is allowed to create.
- Expected ownership.
- How resulting privileges or objects are handled.
- How incomplete cleanup is detected.
- Owner for handling exceptions.
- Evidence verifying privileges are no longer usable.

Cleanup is an administrative task with its own impact, not a blind deletion step after closing the terminal.

## 12. Verifying identity and effective privileges

### 12.1. Checking PostgreSQL session context

~~~sql
SELECT
    session_user,
    current_user,
    current_database(),
    pg_backend_pid();
~~~

session_user and current_user have different meanings. current_user reflects the execution context used for privilege checks; SET ROLE or functions executing in a different context can change it. Superusers also have the ability to change session authorization under PostgreSQL rules. [Session information functions](https://www.postgresql.org/docs/18/functions-info.html).

Therefore, query results support context verification, but do not replace authentication and session issuance evidence outside the engine.

### 12.2. Confirm the right target

Before special operations, verify:

- Real endpoint.
- Instance or cluster.
- Current database.
- Environment.
- Login principal.
- Effective role.
- PAM session ID and related backend.
- Primary, replica, or recovery status if the task depends on it.

A connection profile name in a client tool is not enough to prove the target. Do not rely on UI colors or file names to distinguish production from lab.

### 12.3. Connection pools complicate attribution

A database connection can be reused across multiple requests. If an application or tool uses pooling:

- Know which unit maps to a user.
- Understand when context is switched and reset.
- Prevent special privileges from leaking to the next user.
- Do not attribute all activity on a backend to the first user who used it.

For interactive administrative sessions, it may be necessary to separate from shared pools or have a tested mapping mechanism.

## 13. Audit independent of superuser

### 13.1. Chain of evidence

~~~text
Human or workload identity
        |
        v
Request and privilege-granting decision
        |
        v
PAM grant and credential checkout / connection open
        |
        v
Database login and backend
        |
        v
Actions, results, and state changes
        |
        v
Termination, revocation, and post-review
~~~

A successful login record is not enough to answer which data was read or modified. Conversely, an SQL statement in a log does not necessarily identify which real person stood behind a shared principal.

### 13.2. Do not assume database logs record all activities you need to know

Logging configuration determines what information is recorded. In PostgreSQL, options for logging statements, connection information, and log destination have distinct meanings; overly broad logging can also record sensitive data from statements. [Logging in PostgreSQL 18](https://www.postgresql.org/docs/18/runtime-config-logging.html).

Test coverage for:

- Logins and authentication failures.
- Role context switches.
- Granting and revoking privileges.
- Principal creation.
- Audit configuration changes.
- Important data access.
- DDL and administrative operations.
- Transaction results or states when needed.

Audit does not guarantee capturing entire result sets or every completed side effect. Observation limitations must be explicitly stated.

### 13.3. Protect log sources and destinations

You can combine:

- Engine logs.
- Platform-specific dedicated audit.
- Gateway logs.
- Client or session recording where appropriate.
- OS logs.
- Cloud audit.
- Configuration and privilege history.

Evidence storage destinations need appropriate privilege separation. Monitor filter changes, collector shutdowns, retention shortening, and encryption key changes as well.

Do not use an audit table that a superuser can modify inside the same database as the sole independent evidence.

### 13.4. Metadata to retain

A session record should include:

- Requester and direct principal.
- Grant, purpose, and approval.
- Target and system version.
- Start time, end time, and time zone.
- Session ID and relevant backend information.
- Actual audit scope.
- Important actions and verifiable outcomes.
- Relevant privilege configuration before and after.
- Revocation status.
- Exceptions and missing data.

Do not put passwords, tokens, or unnecessary business data into the record.

## 14. Session termination and incident response

### 14.1. Three different tasks

| Task | Objective |
| --- | --- |
| Block new access | Prevent further issuance or opening new connections |
| Handle existing connections | Stop privilege usage in already-open sessions per runbook |
| Handle created impact | Assess resulting data, privileges, configuration, and tasks |

Do not report all three complete merely because the PAM gate was locked or a password was changed.

### 14.2. Identify the session before intervening

If a query needs to be canceled or a backend terminated, verify:

- Correct instance.
- Correct principal.
- Correct backend and start time.
- Relationship to the grant.
- Impact on transactions and applications.
- Ability of the client to automatically reconnect.

PostgreSQL has administrative functions to cancel a query or terminate a backend subject to corresponding privilege conditions. These are distinct capabilities and must be used per runbook. [PostgreSQL administration functions](https://www.postgresql.org/docs/18/functions-admin.html).

Do not apply a broad filter across all sessions to resolve a single user's incident.

### 14.3. Closing a connection does not undo everything

A committed change, exported data, or copied credential does not disappear when a session ends.

Check:

- Newly created principals.
- New memberships or privileges.
- Modified objects or logic.
- Authentication and audit configuration.
- Background jobs.
- Backups or exports.
- Other systems accessed using related credentials.

Recovery must be based on the scope of impact. Do not assume rolling back one transaction can address all administrative activities.

### 14.4. Compromised credential

Reference sequence:

1. Identify the credential, principal, and scope.
2. Preserve appropriate evidence.
3. Block further credential issuance or retrieval if needed.
4. Prevent new connections using permitted mechanisms.
5. Handle identified old connections.
6. Rotate credentials and verify connectors.
7. Assess resulting privileges and changes.
8. Investigate data access using available audit sources.
9. Restore legitimate service.
10. Remediate the exposure source and conduct post-review.

If audit is incomplete, record the degree of unknown. Do not conclude "no data read" merely because only login logs were found.

## 15. Break-glass and recoverability

### 15.1. A controlled recovery path must exist

Privilege reduction should not leave the system without any legitimate recovery capability. Before changing the primary administrative path, an emergency plan tested for the deployment model must exist.

Break-glass should have:

- Owner.
- Activation conditions.
- Access method when the primary PAM system is disrupted.
- Scope limits where possible.
- Appropriate independent evidence.
- Privilege closure and rotation mechanism after use.
- Post-event review.

Do not use an emergency account for routine work simply because it is faster than the standard workflow.

### 15.2. Backups may carry old privileges

Restoring from a copy can reintroduce old data, roles, or configuration depending on the backup and restore method.

The recovery procedure must assess:

- Which principals appear after recovery.
- Which credentials remain usable.
- Whether privileges and memberships are appropriate.
- Whether authentication and audit are correct.
- Whether the new endpoint is in inventory and monitoring.
- Whether sensitive data is exposed in a less protected environment.

Do not treat a temporary restore environment as out of PAM scope if it contains production data or valuable credentials.

### 15.3. Brokers that grant superuser also need control

A connector capable of granting or using high privileges is a privileged asset. Manage:

- Bootstrap credentials.
- Instance scope.
- Permissions to edit account-provisioning templates.
- Plugins or scripts executed by the connector.
- Who can administer configuration.
- Evidence for each privilege creation.
- Possibility of self-escalation or creating persistent paths.

Do not let an operational user arbitrarily submit privilege-granting SQL for a connector to run under an administrative account.

## 16. Lab exercise: removing superuser from the Billing application

### 16.1. Context

The Billing API uses a PostgreSQL account with SUPERUSER because migration and runtime previously shared a credential. The credential is known to multiple pipelines and operators.

A report proposes "putting the password in a vault" while keeping all privileges unchanged.

### 16.2. Analysis requirements

Identify at least four categories of work:

- Request-handling runtime.
- Migration.
- Monitoring.
- Emergency administration.

For each category, document:

- Required actions.
- Objects and environments.
- Separate principal.
- Authentication mechanism.
- Privileges to grant.
- Duration.
- Owner.
- Evidence.
- Revocation method.

### 16.3. Plan to produce

1. Inventory of accounts and all places currently using the shared credential.
2. List of privileges the application actually needs.
3. Separation of the runtime principal from migration and administrative tools.
4. Plan for handling ownership and membership.
5. Approved exception superuser workflow.
6. Vault and rotation plan.
7. Approach for managing pools and old connections.
8. Audit plan outside the database operator's scope.
9. Break-glass and recovery plan.
10. Testing both permitted and prohibited actions.

Putting the password into a vault is part of credential protection. It does not replace reducing privileges or removing old sharing paths.

### 16.4. Reference test matrix

| Scenario | Expected result |
| --- | --- |
| Runtime reads and writes the right business tables | Operates within designed scope |
| Runtime attempts to create a role or change privileges | Denied |
| Runtime attempts to read data out of scope | Restricted by appropriate privilege or policy |
| Migration runs approved change | Correct principal and evidence present |
| Monitoring performs required diagnostics | Does not need true superuser if design satisfies need |
| User without grant requests administrative session | Denied |
| Staging grant used for production | Denied |
| Lab superuser accesses table with RLS | Accurately demonstrates RLS limitation, does not infer it blocks superuser |
| Old credential after rotation | Cannot open new connection per design |
| Connection opened before rotation | Identified and handled separately |
| Grant expires | Prevents further issuance and handles session per policy |
| A principal retains another strong membership | Effective remaining privilege detected |
| Audit configuration modified | Signal appears in appropriate independent evidence source |
| Restore lab environment from copy | Re-review roles, credentials, and audit |

High-privilege tests only use authorized lab data and resources. Do not perform destructive changes on production to prove how powerful an account is.

## 17. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| Every DBA needs superuser | Privileges must be assigned by specific task |
| An account named admin must be superuser | Verify attributes and effective privileges |
| Granting superuser while revoking one table is enough restriction | Superuser can bypass corresponding permission checks |
| FORCE RLS blocks PostgreSQL superuser | Does not create such a boundary |
| Vault turns a powerful account into a least-privilege account | Vault manages credentials; the engine retains its privilege model |
| VALID UNTIL is a TTL for all privileges | In PostgreSQL, it only scopes the password |
| Changing password closes all sessions | Existing connections must be handled separately |
| No LOGIN means no path to use the role | Must check membership and role-switching capability |
| Internal log is absolute independent evidence | Must consider who can modify log sources and destinations |
| No SELECT in logs means no access | Must verify coverage and audit configuration |
| Session end means all impacts end | Committed changes and newly created privileges still need handling |

## 18. Control maintenance metrics

Useful metrics:

- Number of principals with superuser or equivalent privileges.
- Percentage of high-privilege principals with an owner and purpose.
- Number of applications still using administrative privileges.
- Number of shared high-privilege credentials.
- Percentage of sessions linked to human or workload, grant, and backend.
- Number of temporary privileges not cleaned up on time.
- Time to block new connections after a revocation decision.
- Percentage of old connections identified and handled per policy.
- Percentage of routine tasks migrated to narrower privileges.
- Break-glass and recovery test results.
- Number of audit gaps without an assigned remediation owner.
- Number of privilege changes outside confirmed workflows.

Specify engine, instance, and scope in the denominator. Reducing the count of accounts with the superuser flag is insufficient if the one remaining account is shared across all applications and users.

## 19. Self-check questions

**Why is a superuser different from a role granted many privileges?**

Because this state can bypass permission checks within the engine, rather than operating solely through the set of granted object privileges.

**Can RLS be used as a boundary against a PostgreSQL superuser?**

No. Superusers and BYPASSRLS can bypass RLS under the PostgreSQL model.

**Is an account without SUPERUSER guaranteed to have low privileges?**

Not yet. You must consider membership, ownership, administrative privileges, execution mechanisms, and related OS or cloud paths.

**Does a vault automatically enforce least privilege?**

No. Privileges inside the database must be designed and credential usage paths controlled.

**Does VALID UNTIL close connections when it expires?**

It should not be relied upon as a session lifecycle guarantee. It sets a password expiration within the corresponding authentication scope, not a limit on the role and all connections.

**Why must evidence be stored outside the scope of the active superuser?**

To reduce the possibility that a high-privilege incident compromises both operations and the source of evidence about those operations.

**Does changing a password address new privileges granted in an old session?**

No. Principals, memberships, or resulting changes must be inspected and handled separately.

**Does a managed database need PAM for administrative accounts?**

Yes. The provider may retain a portion of privileges, but the portion available to the customer can still cause major impact.

Effective database superuser management starts with reducing the need to use that privilege in routine operations. When truly needed, the privilege must be tied to a clear task, an attributable identity, protected credentials, managed sessions, and evidence independent enough to reconcile after the privilege has ended.
