# Temporary database role

An engineer is granted permission to read production data to handle an incident for 30 minutes. When time expires, the PAM system marks the request closed, yet the membership inside the database remains. In another scenario, the password expires on time, yet an already-open connection continues to be used.

Both systems had an "expiration" in the record, yet neither proved that privileges ended.

A temporary database role is a way of structuring database access capability around a task and a finite lifecycle. What is temporary may be a principal's membership, a login created per request, or a session passing through a governance mechanism. There is no universal SQL keyword guaranteeing every type of privilege and session vanishes after a time interval.

In Privileged Access Management (PAM), the goal is clarifying who may perform what work, on which data, until when, and which component enforces termination. This lesson uses a neutral model, SQL examples for PostgreSQL 18, and an illustrative section on Vault dynamic credentials.

## 1. Learning objectives

After this lesson, you can:

- Distinguish stable privilege roles from memberships or logins with temporary lifecycles.
- Design task-based privilege scope before setting an expiration.
- Separate approval, privilege, credential, and session expirations.
- Build workflows for granting, renewing, revoking, and reconciling actual privileges.
- Identify revocation failures, orphaned roles, ownership, and connection pools.
- Prove privileges ended through checks at the database and real usage paths.

## 2. What designs can "temporary role" refer to?

| Design | Stable part | Temporary part |
| --- | --- | --- |
| JIT membership | Functional role such as support-reader | Login's permission to use that role |
| Per-request login | Governed privilege template | Principal and credential created for a single use |
| Session via PAM gateway | Backend principal or managed privilege group | Session and ability to send requests via gateway |
| Dynamic credentials for workloads | Credential issuance policy | Credential and usually principal created per lease |

Designs can be combined. For example, a login created specifically for one request is then assigned membership in a stable data-reading role.

A role name like temp_admin creates no expiration mechanism. A role marked NOLOGIN also does not mean nobody can exercise its privileges via membership.

### 2.1. Privilege role and login identity

A privilege role can group a set of capabilities, such as reading a group of objects. A login identity binds to a specific human or workload.

Separating these two layers avoids repeating the entire policy when granting privileges per request. However, privilege inheritance, role switching, and further delegation must be checked per engine semantics.

A stable role that cannot log in directly can still be very powerful. Know who can become a member and who can edit the privilege set inside the role.

### 2.2. Do not confuse with temporary tables

Temporary role in the PAM sense is not a temporary table, temporary schema, or an SQL object existing only within a session.

A login created by an automated workflow can still exist long-term if no cleanup or revocation mechanism runs. Session termination does not make that login disappear by default.

## 3. Set scope before setting TTL

A short duration reduces the usage window, but does not fix an overly broad privilege set.

An instance-wide administrative credential valid for a few minutes can still make major changes or create persistent access capabilities.

A request description should include:

```text
Subject and task
  + database / environment
  + objects or data
  + actions
  + timing and conditions
  + renewal / termination authority
```

Example:

> The person assigned to handle the incident is permitted only to read order ID and status from the allowed source, in the specified database, during the approved investigation period; may not modify data, create objects, or grant further privileges.

### 3.1. Data scope must have an enforcement point

A case_id field in PAM does not automatically filter which database rows are readable.

If privileges must be restricted by tenant, column, or case dataset, an appropriate enforcement mechanism is required: supported-level privileges, controlled views, data policies, or a tested narrow query interface.

Do not grant SELECT on an entire table and claim the user can see only the ticket's data simply because a ticket ID appears in the record.

### 3.2. Read privilege is still sensitive privilege

A read-only user can download large volumes of data or retain copies after the role expires.

Scope must examine export, download, direct-tool usage, and where results are stored. Revoking source privileges does not recall an already-downloaded file.

### 3.3. Avoid privileges that create long-lived capabilities

For routine read tasks, do not grant by default:

- Privileges to create or manage logins.
- Privileges to grant roles or privileges to others.
- Ownership of application objects.
- Ability to alter privileged routines or administrative tools.
- Privileges to bypass data control mechanisms.
- Database-wide or instance-wide administrative privileges.

If a task genuinely requires a sensitive capability, describe it separately and check for residuals after use.

## 4. Four timestamps to distinguish

| Milestone | Meaning | Who must enforce? |
| --- | --- | --- |
| Approval expiration | Task is no longer permitted per record | Request and privilege governance system |
| Privilege expiration | Principal can no longer use granted privilege set | Database or grant controller |
| Credential expiration | Authentication proof is no longer accepted | Corresponding authentication mechanism |
| Session termination | Open connections and state are no longer permitted for use | Database, proxy, or session management mechanism |

Do not assume these four timestamps naturally coincide.

### 4.1. Lifecycle example

A request is approved until 10:30. Credentials are issued at 10:05, valid until 10:25. The user opens a connection at 10:24.

Design must answer:

- After 10:25, can new connections be opened?
- How is the connection opened at 10:24 handled?
- Can replacement credentials be obtained before 10:30?
- Can a credential renewal request at 10:27 extend privileges past 10:30?
- If the incident coordinator closes the incident at 10:15, are privileges revoked early?

A policy may cap the permitted end time by:

```text
Permitted termination
  = earliest timestamp among applicable limits:
      approval, task, policy, and credential issuance capability
```

The formula only expresses intent. Each enforcement component must receive and validate the corresponding bound.

### 4.2. Timestamps in records are not controllers

An annotation, SQL comment, or expires_at column does not alter privileges by itself.

A component must detect expiration, execute revocation, verify outcomes, and report failures. If this component fails, know which privileges remain alive and who handles them.

## 5. Reference privilege-granting lifecycle

```text
Request
   |
   v
Verify subject, scope, and approval
   |
   v
Provision principal / membership / credential
   |
   v
Verify actual privileges and hand off
   |
   v
Usage, observation, and conditional renewal
   |
   v
Termination or early revocation
   |
   v
Verify privileges, sessions, and clean up residuals
```

### 5.1. Request

Collect human or workload principal, purpose, target database, privilege set, required data, desired duration, and accountable owner.

Do not let the client pick an arbitrary role from the database for the broker to assign without cross-checking policy.

### 5.2. Approval

Depending on impact, a narrow privilege template may be auto-approved or require an authorized approver.

A ticket ID is not a credential. The server must verify it remains valid, belongs to the right person, and matches scope, rather than merely checking that a reference string exists.

If the privilege set, database, or data changes after approval, determine whether the request still falls within the prior decision.

### 5.3. Provisioning and verification

The provisioning system should maintain a unique request identifier linked to created resources.

After provisioning:

- Does the principal exist on the right system?
- Are memberships or grants accurate?
- Did extra privileges come from templates, defaults, or other paths?
- Was the credential delivered through an appropriate channel?
- Can the legitimate task be performed?

Passwords need not be written into logs to prove provisioning succeeded.

### 5.4. Renewal

Renewal is a decision to continue permitting access, not merely adding time.

Verify the task remains open, the subject remains assigned, the privilege set has not changed, max duration has not been exceeded, and the current mechanism permits renewal.

If the system returns a TTL shorter than requested, the consumer must use the actual returned value. Do not infer new expiration from the submitted request value.

### 5.5. Early revocation

Privileges should end when the task finishes or becomes invalid, not only upon TTL expiration.

Reasons include user role change, closed incident, suspected credential compromise, or detected out-of-scope use.

Early revocation must pass through the same verification mechanism as automatic expiration.

## 6. Privilege model of the provisioning component

A broker creating logins or granting memberships is a privileged principal.

If compromised, it can create multiple identities, grant inappropriate roles, or alter expirations. Therefore, govern both the broker's privileges and the inputs it accepts.

### 6.1. Restrict by managed templates

A task type can map to:

- Permitted database connection.
- Fixed functional role.
- Authentication mechanism.
- Credential option set.
- Default and maximum duration.
- Revocation, cleanup, and verification workflow.

Do not allow requesters to submit arbitrary SQL for the broker to run under administrative credentials.

Parameters must be handled via safe tooling and engine mechanisms, especially identifiers. Do not assume ordinary value parameterization automatically applies to all role names, databases, or SQL objects.

### 6.2. Protect the broker's administrative credential

This credential must be stored, rotated, and monitored. Its privileges must suffice for real provisioning and revocation, without picking the highest privilege just to avoid error handling.

Check whether cleanup and session-termination tasks require different privileges than login creation. A broker that can grant privileges yet cannot revoke them due to missing permissions is an incomplete design.

### 6.3. Separate users from template editors

Someone allowed to request a read role is not automatically allowed to edit the role template into an administrative one.

Permissions to modify broker policies, SQL templates, vault permissions, or broker deployment pipelines must be governed according to their impact. These are indirect delegation paths into the database.

## 7. PostgreSQL 18 example: temporary membership

This example is for a lab database only. Assume:

- `pam_lab.orders` is a dummy data table belonging to a stable owner.
- The table has columns order_id, state, and customer_email.
- `analyst_login` is a securely provisioned identity permitted to connect to the lab database.
- This login has no extra privilege paths outside the test design.

### 7.1. Define a narrow functional role

An authorized administrative principal configures:

```sql
CREATE ROLE pam_lab_case_reader NOLOGIN;

GRANT USAGE ON SCHEMA pam_lab
TO pam_lab_case_reader;

GRANT SELECT (order_id, state)
ON TABLE pam_lab.orders
TO pam_lab_case_reader;
```

This role serves as a stable privilege set. It need not be recreated per case if content and scope remain appropriate.

Column-level privileges in the example do not restrict rows. Restricting data by tenant or case requires an evaluated supplementary mechanism.

### 7.2. Grant membership for the task

Inside the approved window:

```sql
GRANT pam_lab_case_reader TO analyst_login
  WITH INHERIT FALSE, SET TRUE;
```

The login is permitted to switch to the role without automatically inheriting via this membership. Role-switching ability remains a real privilege, not eliminated by INHERIT FALSE.

In analyst_login's session:

```sql
SELECT session_user, current_user, current_database();

SET ROLE pam_lab_case_reader;

SELECT order_id, state
FROM pam_lab.orders
WHERE order_id = 1001;

RESET ROLE;
```

The example does not grant whole-table SELECT, write DML, DDL, or further delegation. Privileges already held from other paths are not automatically subtracted by this narrow grant.

### 7.3. There is no TTL in the GRANT statement above

Expiration lives in the request management system and requires a component that executes revocation.

When the task ends, an authorized principal runs:

```sql
REVOKE pam_lab_case_reader FROM analyst_login;
```

Afterward, inspect other privileges, open sessions, and related state. PostgreSQL aggregates privileges from multiple paths; revoking one grant does not ensure the subject lost privilege if it is still received via another role or PUBLIC. [PostgreSQL 18 REVOKE](https://www.postgresql.org/docs/18/sql-revoke.html).

### 7.4. Verify via real usage path

Tests must prove:

- During the granted window, querying permitted columns succeeds.
- Reading customer_email is not permitted via the sample role.
- Write operations and structure modifications are disallowed.
- After termination, privileges cannot be re-acquired via the revoked membership.
- Sessions that already switched roles or opened earlier are handled per real mechanisms.

Using an administrative session to impersonate a principal can assist checks, but does not replace testing real authentication, network, and credentials during full workflow acceptance.

## 8. Dedicated login created per request

Another option is creating a dedicated principal for a single access request. This helps distinguish per-request activity and reduces credential sharing.

### 8.1. Create, verify, then activate

A workflow can:

1. Record request and provisioning identifier.
2. Create principal not yet allowed to log in.
3. Attach approved privilege set.
4. Configure credential through appropriate provisioning channel.
5. Verify scope and authentication configuration.
6. Enable login, hand off, and monitor.
7. Terminate, reconcile, and clean up principal.

Example role creation portion in a PostgreSQL lab:

```sql
CREATE ROLE pam_req_4821
  NOLOGIN
  NOSUPERUSER
  NOCREATEDB
  NOCREATEROLE
  NOREPLICATION
  NOBYPASSRLS;

GRANT pam_lab_case_reader TO pam_req_4821
  WITH INHERIT TRUE, SET FALSE;
```

Once authentication is provisioned and verified per workflow, an authorized principal can enable login:

```sql
ALTER ROLE pam_req_4821 LOGIN;
```

These are only illustrative steps, not a complete credential issuance system. No password is present in the example, and one must not infer that the role already has an appropriate authentication path solely from the LOGIN attribute.

Role names must be generated and mapped under control. Handle identifier limits, name collisions, and retries; do not use arbitrary user-submitted names as administrative objects.

### 8.2. Roles have scope broader than one connection

In PostgreSQL, roles are defined at the database cluster level, not merely as local objects inside the currently connected database. VALID UNTIL is password expiration, not an overall role TTL, and is not enforced identically for non-password logins. [PostgreSQL 18 CREATE ROLE](https://www.postgresql.org/docs/18/sql-createrole.html).

Therefore, check which databases the principal can connect to and where it may receive default privileges. Attaching a principal name to one database in PAM does not create an engine-level boundary.

### 8.3. Avoid unintended ownership

Logins created for read tasks should not own application objects.

If a temporary principal is used for migrations, design a stable owner or an ownership handling plan. Objects created by the login can outlive the task and block login cleanup.

Do not bulk-delete objects owned by a role merely to make cleanup report success. They may be data or structures that must be preserved.

### 8.4. Do not reuse identities to simplify bookkeeping

If the same username is re-issued to another request, linking historical audit becomes harder and risks inheriting stale references or uncleaned privileges.

Establish appropriate naming and inventory policies. Retain linkages across request, principal, and usage intervals, rather than recording only usernames existing at inspection time.

## 9. Dynamic credentials and leases

A secrets engine can generate database credentials per configured role. For example, Vault has a database secrets engine that issues dynamic credentials and supports leases; static roles are a different model bound to a stable database username with password rotation. [Database secrets engine](https://developer.hashicorp.com/vault/docs/secrets/databases).

### 9.1. Distinguish three role concepts

A deployment may simultaneously involve:

- Role or policy of the system authenticating into Vault.
- Role configured inside the database secrets engine.
- Real role or user at the database.

These are not automatically the same object. One role configured in the secrets engine can serve as a template creating many distinct database logins.

Connect the principal calling the issuance system all the way through the used template, real created login, and real privilege set at the database.

### 9.2. Leases manage lifecycles, but real impact must be observed

Vault issues leases for dynamic secrets with renewal and revocation mechanisms; documentation also notes cases where revocation cannot complete. Therefore, operations must monitor revocation errors and reconcile against the target system, rather than relying only on lease timers in the UI. [Lease, renew, and revoke](https://developer.hashicorp.com/vault/docs/concepts/lease).

An expired TTL does not automatically prove:

- The login was locked or dropped at the database.
- Membership was removed.
- Old connections ended.
- Dependent objects were handled.
- No duplicate credentials or other auth paths remain.

### 9.3. Plugin configuration and statements must match the engine

Database plugins have credential-creation configurations and specific capabilities. For example, Vault's PostgreSQL plugin supports dynamic credentials per configured role; check capabilities and behavior of the deployed version. [PostgreSQL plugin](https://developer.hashicorp.com/vault/docs/secrets/databases/postgresql).

Do not copy broad SQL templates and only swap the database name. Review granted privileges, target roles, expirations, session handling, and failure cleanup.

Do not treat a getting-started snippet in product documentation as a suitable least-privilege policy for every organization's data.

### 9.4. Rotating static passwords does not create temporary principals

A long-lived account whose password rotates periodically remains a long-lived identity. It may suit a workload, yet does not provide the same per-request differentiation as dedicated logins.

Choose the model by objective: reducing static secrets, job-level attribution, task-based privilege bounds, or ending access capability. Do not call every model with password rotation JIT.

## 10. Managing sessions and connection pools

### 10.1. Preventing new connections differs from stopping old sessions

One mechanism may block new authentication without closing existing connections. Another may strip privileges yet leave transactions or session state needing handling.

Test behavior of the deployed engine, authentication mechanism, and proxy. Do not infer from one administrative statement that all sessions stopped immediately.

### 10.2. Sessions that already switched roles

If a user ran SET ROLE before membership was revoked, determine the session's exact effective state and how to terminate that capability.

Design may require closing sessions allocated to the task or applying corresponding session-management mechanisms. Do not merely test a fresh connection and conclude the old session also lost privileges.

### 10.3. Connection pools retain credentials and connections

Applications or tools may:

- Cache credentials.
- Keep connections longer than TTL.
- Retry automatically with old credentials.
- Open new pools before closing old pools.
- Retain role state or settings on a connection.
- Share one backend identity across multiple people.

Workflows must manage connection lifetimes and isolate pools by privilege context. Do not allow privileged connections to return to a general-purpose pool.

If a proxy uses a shared database principal, know where accountability lives and whether direct connection paths are blocked. User identities at the gateway do not automatically appear intact in database audit.

### 10.4. Workloads using dynamic credentials

Workloads must know when credentials approach expiration, how to receive actual renewal results, and when to cycle pools.

Do not wait until all requests error out to begin handling expiring credentials. At the same time, do not silently renew privileges indefinitely for a job that has ended.

Credential retrieval, pool replacement, and connection closure operations need retry bounds to avoid spawning massive numbers of principals when provisioning slows down.

### 10.5. In-flight transactions at expiration

Define handling by impact: stop starting new work, finish at a safe point, renew with authority, or terminate when mandatory controls require.

Do not treat operational inconvenience as permission to keep privileges indefinitely. Every exception or renewal must have bounds, an owner, and evidence.

## 11. Multi-step revocation and verification

A termination workflow may include:

```text
Stop allowing new issuance / renewal
       |
       v
Lock login or end grant per design
       |
       v
Handle remaining sessions and work
       |
       v
Reconcile privileges, ownership, and dependencies
       |
       v
Clean up principal if appropriate
       |
       v
Verify at target system and close record
```

Exact ordering depends on engine and privilege type. What matters is knowing whether each step succeeded.

### 11.1. Stop re-issuance and renewal

If the controller still considers the request active, it may re-issue privileges just revoked. Terminate at the authoritative decision source.

Similarly, blocking a token that calls the provisioning system does not prove every database credential issued with that token is invalid; understand linkage and actual revocation outcomes.

### 11.2. Lock new paths

For a dedicated login in a PostgreSQL lab, there may be a step:

```sql
ALTER ROLE pam_req_4821 NOLOGIN;
```

This step must not be described as having terminated all sessions or removed all paths to use privileges. Continue handling per design.

If a principal was shared or misused, assess impact before termination. This is why sharing one login across unrelated tasks should be avoided.

### 11.3. Handle memberships and privileges

Revoke grants or memberships within exact scope. Check indirect grants, PUBLIC, role-switching capability, and delegated grants.

A new narrow role does not shrink broad privileges existing elsewhere. Nor conclude privileges are gone simply because the PAM screen no longer displays a grant.

### 11.4. Clean up roles and dependencies

PostgreSQL may reject DROP ROLE if the role is still referenced in any database of the cluster. Handle related ownership and privileges per plan before deleting. [PostgreSQL 18 DROP ROLE](https://www.postgresql.org/docs/18/sql-droprole.html).

Do not turn a dependency error into an unchecked destructive cleanup command. Identify which objects are kept, who the target owner is, and which privileges must end.

A principal may no longer have access capability yet still cannot be dropped. Record the state "access blocked, cleanup pending" rather than reporting vague failure or marking cleanup complete.

### 11.5. Prove the outcome

Termination evidence may include:

- Target grant or membership no longer exists.
- New logins are blocked per design.
- Task sessions have been handled.
- No out-of-scope indirect privilege paths remain.
- Principal was dropped or has explicit justification to remain.
- Remaining cleanup has an owner and resolution deadline.
- Targeted checks yield expected outcomes.

Do not test privileges by reading real out-of-task data or deleting production objects. Use appropriate checks and test data whenever side effects exist.

## 12. Distributed failures, retries, and reconciliation

PAM, vault, broker, and database do not always transition states simultaneously.

### 12.1. Provisioning succeeds yet response is lost

The database may have created the role while the broker hits a timeout. If retries lack request linkage, they can create extra logins.

Maintain provisioning identifiers, durable state, and lookup mechanisms for created resources. Do not rely solely on client-supplied usernames or an unguaranteed log line.

### 12.2. Revocation fails

Causes may include unreachable database, expired administrative credentials, missing permissions, dependencies, or sessions requiring handling.

Provide appropriately bounded retries, alerts, and escalation paths. Record unverified status and remediation deadlines rather than reporting "expired" as completed revocation.

### 12.3. Reference state model

The table below is a proposed management model, not state names of a specific product:

| State | Meaning |
| --- | --- |
| APPROVED | Authority to grant exists, target privilege not yet confirmed |
| PROVISIONING | Creating principal, grant, or credential |
| ACTIVE | Privileges verified and permitted for use |
| REVOKING | Terminating access capability |
| REVOCATION_FAILED | Revocation incomplete or unverified |
| CLEANUP_PENDING | Access handled per design, objects remain to clean up |
| CLOSED | Termination criteria verified |

Do not transition to CLOSED merely because the clock passed the deadline.

### 12.4. Periodic reconciliation

Compare active requests against principals, memberships, grants, and sessions at the database.

Detect:

- Privileges existing without a valid request.
- Untracked half-created principals.
- Roles matching naming templates yet outside the management system.
- Active requests whose real privileges exceed design.
- Removed grants re-applied by another source.
- Failed cleanups or revocations without an owner.

Do not automatically drop every role sharing a prefix without verifying administrative ownership and scope. Naming is only a signal, not sole proof.

## 13. Audit and lifecycle observation

The chain to connect:

```text
Person / workload
   → request and approval
   → provisioning or lease identifier
   → real principal at database
   → session and effective privileges
   → actions
   → revocation and cleanup outcome
```

### 13.1. Data fields needed

| Category | Illustrative content |
| --- | --- |
| Subject | Authenticated human or workload |
| Task | Incident, job, data scope |
| Target | Instance, database, schema, or object |
| Privileges | Role template, membership, policy version |
| Lifecycle | Grant timestamp, duration, renewals, early revocation |
| Execution | Real username, relevant sessions, effective principal |
| Outcome | Provisioning success, errors, verified revoke, remaining cleanup |

Do not store passwords or tokens as audit correlation keys. Provisioning and lease identifiers also need protection per function, rather than wide distribution.

### 13.2. Do not monitor only successful grants

Observe overdue privileges, rejected renewals, prolonged sessions, anomalous login creation spikes, and revocation failures.

Useful metrics include latency from task end to verified revocation, count of principals lacking valid requests, and count of unhandled pending cleanups.

Set thresholds by impact and operational profile. Do not use a high provisioning success rate to mask a system that routinely fails to revoke privileges.

### 13.3. Protect query data and evidence

Queries can contain personal data or business details. Choose appropriate audit granularity and protect storage locations.

Someone with permission to alter provisioning templates, administrative credentials, or audit can influence evidence. Evaluate permissions at both the provisioning system and the database, not just one side.

## 14. Practice scenario

A support team needs to investigate order status during an incident. Initially, everyone shared the support_admin account, whose password changed monthly with no session limits.

### 14.1. New design

Select a narrow read role for permitted data. Support staff log in with individual identities, get assigned to the incident, and request an access window.

The system may grant temporary membership to the personal login or a dedicated login for the request. The choice depends on attribution, session termination, and platform features.

The functional role has no DDL, delegation privilege, or ownership. If the request concerns only one tenant, a corresponding data-restriction mechanism is required; a general read role does not satisfy it by itself.

### 14.2. During usage

Support staff use approved tools and sources. The system records grants, real principals, activity, and duration.

Renewal applies only while the incident remains open and the task valid. Changing data scope or requesting write privilege is a request needing re-evaluation, not pure renewal.

### 14.3. When the incident closes

The system stops new issuance and renewals, revokes privileges or locks logins, handles sessions, and verifies at the database.

If the database is unreachable to revoke, status must reflect unverified with alerts and an assigned owner. Do not return "revoked" merely because the incident closed in the ticketing system.

The desired result is that the user can no longer exercise task privileges, audit connects all steps, and no unmanaged orphaned principals remain.

## 15. Acceptance test suite

| Scenario | What must be proven |
| --- | --- |
| Valid subject requests task-appropriate privileges | Approved workflow completes |
| User picks template outside requested authority | Denied before provisioning |
| Database, schema, or data changes post-approval | Scope is re-verified |
| Role permits reading only a few columns | Cannot read other columns via sample role path |
| Broad grant exists via another role or PUBLIC | Inventory detects supplementary effective privileges |
| Request includes case_id without row filtering | Does not falsely report data isolated by case |
| Provisioning succeeds then response times out | Retry does not spawn uncontrolled principals |
| Expires when no session exists | Privileges and credentials handled properly |
| Expires while session or SET ROLE exists | Real state and termination mechanism verified |
| Credential expires while pool holds connections | Does not conclude revocation solely from new auth errors |
| Renewal after task closes | Denied per policy |
| Renewal returns shorter TTL than requested | Consumer respects actual duration |
| Early revocation due to suspected compromise | Target impact and evidence exist |
| Broker lacks revoke permission or database unreachable | Error state, alerts, and escalation occur |
| Temporary role has dependencies | Cleanup does not destroy out-of-scope data |
| Principal can access another database | Unintended scope is detected |
| Management source re-applies grant | Privileges do not reappear outside valid decisions |
| Complete termination | No unexplained remaining privileges, sessions, or residuals |

Tests with side effects must use authorized environments and objects. Out-of-task data need not be accessed to prove a denial test.

## 16. Self-directed exercise

A system creates logins per job, sets password expiration, and records lease IDs. However:

- Jobs hold connection pools longer than the TTL.
- Temporary logins sometimes create tables for processing.
- Revocation fails during database maintenance.
- The system still marks CLOSED based on the clock.
- Some logins gain extra privileges through PUBLIC.

Redesign:

1. Identify the four lifecycles and where each is enforced.
2. Select needed functional roles and data scope.
3. Manage sessions, pools, and ownership of newly created objects.
4. Define revocation failure and cleanup states.
5. Design retries, reconciliation, and escalation.
6. List tests proving real privilege termination.
7. Define evidence enabling auditors to trace an access event.

A strong answer explains both normal paths and failures of the revocation component. Merely shortening TTL does not solve the issues above.

## 17. Completion criteria

Temporary database role design achieves its goals when it can prove:

- Task, principal, data, and actions are defined before granting.
- Privilege roles, memberships, logins, credentials, and sessions are clearly separated.
- Expirations have enforcing components and target verification.
- Renewals do not exceed authority or silently extend closed tasks.
- Brokers and provisioning templates are governed as privileged assets.
- Indirect privileges, PUBLIC, and ownership are inventoried.
- Sessions, pools, and running work have clear termination policies.
- Revocation errors and dependencies are not masked by expired status.
- Orphaned principals and remaining cleanups are detected and assigned owners.
- Audit connects request through verified termination.

A privilege is truly temporary only when the system controls both the start and the end of its usability. TTL is a necessary bound in many designs, yet evidence at the database and across real sessions is what shows that bound actually took effect.
