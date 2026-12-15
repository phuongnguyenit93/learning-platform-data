# DDL privilege

An application only needs to read and update orders, yet its connection account owns all tables. When the application suffers an SQL injection flaw or its credential is leaked, an actor using that credential can not only alter data but also change table structures, drop constraints, or create persistent objects.

Another scenario: a migration pipeline shares a database administrative account with the operations team. No one can tell which release a change came from, privileges do not expire after deployment, and a mis-targeted script can affect multiple schemas.

DDL privilege is the ability to define, alter, or remove database objects according to the database management system's privilege model. In Privileged Access Management (PAM), this is a privilege that alters system structure and behavior, and must be granted by task, scope, and lifecycle.

This lesson uses general principles combined with examples explicitly scoped to PostgreSQL 18. Privilege syntax and semantics differ across database management systems; do not treat one sample statement as universal policy for all databases.

## 1. Learning objectives

After this lesson, you can:

- Distinguish DDL privileges, data manipulation privileges, and identity management privileges.
- Assess privileges arising from ownership, membership, grants, and indirect execution paths.
- Separate runtime, migration, administrative, and audit principals.
- Design a temporary DDL privilege-granting workflow tied to an approved migration.
- Control locks, application compatibility, and recoverability during schema changes.
- Verify revoked privileges and any residual objects or access capabilities.

## 2. What does DDL privilege include?

DDL is typically associated with operations such as creating tables, altering column definitions, creating indexes, changing constraints, or dropping objects. Scope may also include schemas, views, routines, triggers, types, and other objects depending on the database management system.

DDL should not be viewed as a single privilege bit. Determine accurately:

```text
Which principal
  + is permitted to perform which action
  + on which object type
  + in which database / schema
  + via which ownership or grant
  + within which duration and conditions
```

Example:

> The deployment job is permitted to modify objects belonging to the billing schema in the specified production database, using an approved migration artifact, within the granted deployment window.

This description still needs to be mapped to actual engine privileges. If ownership permits more actions than the approved artifact, document that limitation and add execution-path controls.

### 2.1. Distinguish DDL, DML, and privilege management

| Action group | Example | PAM question to ask |
| --- | --- | --- |
| Object definition | Create or alter tables, indexes, views | Who is allowed to change structure and behavior? |
| Data manipulation | Read, insert, update, delete rows | Who is allowed to access and alter data? |
| Privilege management | Grant roles, grant privileges, change membership | Who can delegate or expand privileges? |
| Platform administration | Change config, extensions, or system resources | Are privileges higher than application scope needed? |

Exact statement and privilege classifications are not identical across engines. For instance, an operation that empties a table may have its own privilege and transaction semantics; do not conclude it is allowed just because an account has delete-row privilege.

For PAM, real impact matters more than classification labels: can the action cause data loss, break integrity, or create a privileged execution path?

### 2.2. Structural modification privileges can affect data

A change that does not read data outward can still:

- Drop a column containing required data.
- Change data types and cause unexpected conversions.
- Drop constraints that validate integrity.
- Alter a view definition so data is exposed to another group.
- Add triggers or routines that change transaction processing.
- Create objects that consume storage or cause overload.
- Break compatibility with older applications.

Do not rate DDL as low sensitivity merely because a script contains no SELECT statement exporting data.

## 3. Four layers to inventory

### 3.1. Directly granted privileges

Read existing grants on the database, schemas, and relevant objects. Distinguish schema usage privilege, object creation privilege, data manipulation privilege, and delegation privilege.

Do not assume database-level privileges automatically cover every object inside. Determine the engine's mechanism and actual scope.

### 3.2. Ownership

In some database management systems, the ability to alter or drop an object is tied to ownership rather than an independent privilege named ALTER or DROP.

PostgreSQL specifies that altering or dropping an object is tied to its owner; this capability is not an ordinary grant that can be revoked separately to turn an owner into a low-privilege account. CREATE privilege on a schema allows creating objects there, and does not grant ownership of existing tables. [PostgreSQL 18 privilege model](https://www.postgresql.org/docs/18/ddl-priv.html).

Therefore, an inventory based solely on GRANT lists can miss principals that own objects.

### 3.3. Role membership and role switching

A login without direct grants can still exercise privileges through another role.

In PostgreSQL 18, privilege inheritance and SET ROLE capability depend on the corresponding membership. A NOLOGIN role can still be used through membership; NOLOGIN does not mean that role provides no execution capability. [Role membership](https://www.postgresql.org/docs/18/role-membership.html).

Inspect the entire role chain and further delegation capabilities. Do not look only at the attributes of the final login.

### 3.4. Indirect execution paths

A person or workload can affect DDL without sending SQL directly to the database, for example:

- Modifying an artifact trusted by the migration runner.
- Modifying the runner's configuration or credentials.
- Controlling an administrative tool that has a high-privilege backend.
- Modifying routines or configuration associated with a privileged execution path.
- Changing the deployment source so another job executes DDL on their behalf.

Write permissions to the migration repository, release approval permissions, and permissions to modify runners also need corresponding governance. A well-protected database account can still be abused if anyone can alter the scripts it automatically runs.

## 4. Risks of overly broad DDL privileges

| Privilege or capability | Impact to assess |
| --- | --- |
| Creating objects in a shared schema | Name collisions, altered resolution paths, or expanded execution surface |
| Altering tables | Impact on data, application compatibility, and locks |
| Dropping objects | Loss of structure or data, impact on dependents |
| Altering views or routines | Changing data access or processing logic |
| Creating triggers | Adding side effects when data changes |
| Transferring ownership | Creating new controllers and residual privileges |
| Granting further privileges | Expanding principals able to operate |
| Instance-wide administrative privileges | Crossing boundaries of one application or database |
| Controlling migration pipeline | Executing SQL under the deployment system's identity |

### 4.1. DDL and availability

A migration valid in syntax and privileges can still slow down or halt the application.

Impact can come from lock wait times, holding locks, index builds, transaction log writes, replica synchronization, or query plan changes. Test on representative data and load.

Having permission to perform an action does not mean it should be done immediately, nor that the operation fits the current operational window.

### 4.2. DDL and ability to persist access

A user with brief high privileges can create objects or grants that persist after the session ends.

Therefore, JIT is not just credential expiration. Inspect changes to ownership, roles, routines, triggers, jobs, and other objects created while privileges were held.

Do not assert that all such objects are malicious. Reconcile them against the approved artifact and change scope.

## 5. Separating identities by function

A reference model:

```text
Runtime application
  → role performing necessary data operations

Migration pipeline
  → dedicated deployment identity
  → privileges to alter objects within application scope

Administrator
  → task-based administrative privileges, elevated when needed

Auditor
  → reads relevant metadata and evidence

Privilege-granting system
  → manages grants by record and lifecycle
```

### 5.1. Runtime does not own tables by default

Applications typically need a set of DML aligned with business logic. Having the application own tables gives the runtime credential additional capability to alter structure and administer objects.

Disabling automatic schema creation in a framework does not make database privileges disappear. Conversely, configuring a framework not to run migrations automatically does not prevent someone holding the credential from sending DDL directly.

Controls must exist at the database and relevant execution paths.

### 5.2. Migration is a privileged workload

The migration runner needs a dedicated principal, clear owner, and appropriate credential retrieval mechanism.

Do not use the runtime credential to deploy schemas and then leave that privilege with the application after release. Nor should a human administrative credential be placed into CI as an indefinite shared secret.

Short-lived credentials or vault-issued credentials reduce how long a secret exists, but do not by themselves restrict which SQL statements the principal is permitted to run.

### 5.3. Non-login owner role

A design can use a stable owner role that does not log in directly and a migration identity permitted to use that role per task.

The benefit is separating object ownership from an individual login or a specific deployment credential. However, any principal permitted to use the owner role still holds owner capabilities within that scope.

If all objects of an application share the same owner, one grant of this role may allow altering more than one table. This is a limitation that must be recorded when choosing how to split ownership.

### 5.4. Administrators and approvers

The author of a migration should not necessarily be able to self-grant production privileges or alter an artifact after approval.

Depending on impact level, separate authoring, review, approval, and execution. For small teams, appropriate compensating controls can be used while preserving evidence of who did what.

Do not turn separation-of-duties requirements into a paper formality while one person can still modify the artifact, approval, and runner credentials.

## 6. PostgreSQL 18 example: separating runtime and owner

This example is for use in an authorized lab database only. Do not run verbatim on production. Login roles for people or workloads are assumed pre-provisioned by an identity management system; the example does not create passwords.

Assume:

- `migration_login` is the login for the deployment session.
- `runtime_login` is the test login for the application.
- The logins are already permitted to connect to the right lab database.
- The sample schema and roles below do not yet exist.

### 6.1. Prepare ownership and runtime role

Executed by an authorized administrative principal:

```sql
CREATE ROLE pam_lab_owner NOLOGIN;
CREATE ROLE pam_lab_runtime NOLOGIN;

CREATE SCHEMA pam_lab AUTHORIZATION pam_lab_owner;

REVOKE CREATE ON SCHEMA pam_lab FROM PUBLIC;
GRANT USAGE ON SCHEMA pam_lab TO pam_lab_runtime;

GRANT pam_lab_runtime TO runtime_login
  WITH INHERIT TRUE, SET FALSE;
```

The runtime role is permitted to use the schema but is not granted object creation privilege there by this example.

That does not guarantee runtime_login has no privileges from elsewhere. Inspect ownership, memberships, grants to PUBLIC, and administrative privileges the login may hold.

### 6.2. Grant ability to use owner role for migration session

Within an approved scope, an authorized administrative principal can configure membership for the deployment login:

```sql
GRANT pam_lab_owner TO migration_login
  WITH INHERIT FALSE, SET TRUE;
```

In the example, the login does not automatically inherit privileges via this membership, but is permitted to switch to the target role. This is not a barrier preventing the login from actively elevating; it only makes role-switching behavior explicit.

Do not add membership delegation privilege if unnecessary. The privilege-granting system must manage expiration outside this statement; the GRANT above has no built-in TTL.

### 6.3. Create objects using the right owner

In a dedicated migration connection:

```sql
SELECT session_user, current_user, current_database();

SET ROLE pam_lab_owner;

CREATE TABLE pam_lab.orders (
    order_id bigint PRIMARY KEY,
    state text NOT NULL
);

GRANT SELECT, INSERT, UPDATE
ON TABLE pam_lab.orders
TO pam_lab_runtime;

RESET ROLE;
```

Once the session switches to a permitted role, privileges are checked against the current role. Separating `session_user` and `current_user` helps explain the connecting principal versus the effective principal in the example. [SET ROLE](https://www.postgresql.org/docs/18/sql-set-role.html).

The table uses caller-supplied keys to avoid making the example dependent on sequence privileges. If a real design uses sequences or other auxiliary objects, analyze the corresponding privileges rather than assuming table privileges cover everything.

### 6.4. Verify runtime via the real login path

Use a real connection of runtime_login to verify:

- Reads and modifies data per granted privilege set.
- Cannot create tables in the schema if no other CREATE path exists.
- Cannot alter or drop tables unless owning them or holding equivalent capability.
- Cannot switch to pam_lab_owner.
- Cannot access schemas outside its task.

Do not use only an administrative session and assume the outcome matches runtime's actual authentication and privilege path.

### 6.5. ALL PRIVILEGES is not ownership

In PostgreSQL, an object's privilege set and ownership are distinct concepts. Do not infer that GRANT ALL on a table is a way to grant a universal ALTER privilege, nor apply an imaginary GRANT ALTER syntax across all engines.

On the other hand, ALL may grant more privileges than runtime needs, such as specific table operations beyond the defined DML set. Select only the privileges genuinely required per engine semantics. [GRANT syntax and scope](https://www.postgresql.org/docs/18/sql-grant.html).

## 7. New objects and default privileges

A privilege design can be correct for existing tables yet wrong for tables created in the next release.

Determine:

- Which role actually creates objects?
- Which owner do new objects belong to?
- Is runtime granted necessary privileges?
- Are there unintended grants to broad groups or PUBLIC?
- Do routines, sequences, and auxiliary objects have separate policies?

PostgreSQL applies ALTER DEFAULT PRIVILEGES to objects created in the future, without modifying privileges of existing objects. The current role creating the object matters for which default privileges apply. [PostgreSQL 18 default privileges](https://www.postgresql.org/docs/18/sql-alterdefaultprivileges.html).

If all future tables will not share the same data sensitivity and users, automatically granting a DML set on all new tables may be too broad. You can choose explicit grants inside migrations or split schemas and owners into appropriate scopes.

Do not alter default privileges just to let one release get past an error without checking the impact on objects created afterward.

## 8. Task-based DDL privilege-granting workflow

A reference flow:

```text
Proposed change
    |
    v
Review SQL, dependencies, and impact
    |
    v
Approve artifact, target, and execution window
    |
    v
Issue privilege / credential to migration runner
    |
    v
Verify target, execute, and observe
    |
    v
Verify schema, application, and privileges
    |
    v
Revoke, close session, and store evidence
```

### 8.1. Request record

Should include at least:

| Field | Purpose |
| --- | --- |
| Database and environment | Avoid running the right SQL on the wrong target |
| Schema and objects | Define blast radius |
| Migration artifact or version | Identify exact permitted content |
| Execution principal | Link workload to the change |
| Reviewer and approver | Demonstrate authority |
| Execution window | Bound operational timing |
| Expected locks and load | Assess availability |
| Compatibility and recovery | Define stop conditions or error handling |
| Revocation conditions | End privileges and sessions |

A ticket with a valid ID does not replace approval of the exact content. If the script changes after review, re-determine whether it still falls within the authorized scope.

### 8.2. Tie approval to the artifact

Releases can be tied to version, commit, and digest of an immutable artifact according to pipeline design.

The runner must verify the artifact actually executed, rather than recording a digest in a ticket while still pulling a script that can be freely edited.

If a job accepts schema name, database, or object list from a client, cross-check against the record and trusted source. Do not let a user change one parameter to another application's schema and reuse the same broad owner credential.

### 8.3. Database privileges and approved SQL scope

In an owner model, granting privilege to add one column can simultaneously allow many other changes to objects sharing that owner.

Therefore, an approval stating "only add column external_reference" does not automatically become a database-level restriction if the engine checks only ownership.

Risk can be reduced by:

- Splitting owners or schemas into appropriate scopes.
- Allowing runners to accept only approved artifacts.
- Restricting interactive access to runner credentials.
- Reviewing destructive or privilege-management operations.
- Auditing statements and reconciling results.
- Using a narrow task interface if specific functions must be enforced.

Simple string filtering does not replace SQL parsing and the privilege model. SQL has many forms, dependencies, and indirect behaviors; do not claim DDL is restricted merely by checking statement prefixes.

## 9. Privilege, credential, and session expirations

There are three different lifecycles:

1. **Privilege:** grant or membership allowing a principal to perform actions.
2. **Credential:** means for a principal to authenticate.
3. **Session:** established connection and effective state inside.

They do not end simultaneously by default.

### 9.1. JIT needs an enforcement mechanism

An expires_at field in a record does not automatically revoke membership in the database. The system must have a component that terminates privileges, detects failures, and verifies results.

If a task is still running at expiration, a defined policy is needed: disallow starting new work, require renewal, or perform safe shutdown. Do not kill mid-way through a sensitive operation without assessing transaction state and recovery impact.

### 9.2. Password expiration is not full privilege TTL

In PostgreSQL, VALID UNTIL limits password validity, not the lifetime of the entire role, and is not applied as a login expiration mechanism across all authentication methods. [PostgreSQL 18 CREATE ROLE](https://www.postgresql.org/docs/18/sql-createrole.html).

Nor should this expiration be treated as a command terminating all open connections. JIT design must handle sessions and privilege paths via real mechanisms.

### 9.3. Separate migration pool from runtime pool

Do not share one connection pool between routine applications and elevated tasks if the design does not guarantee state isolation.

A connection that has executed SET ROLE or changed session settings may be reused unexpectedly if reset fails. Separating principals, pools, and lifecycles reduces risk and makes audit easier to explain.

Do not rely solely on the application "remembering to RESET ROLE" as a security boundary. A principal capable of switching back to a high-privilege role retains that capability while membership remains valid.

### 9.4. Runner credentials

The runner should receive credentials only when needed, within job scope and through a governed mechanism. Do not print connection strings containing secrets into logs.

When rotating credentials, verify new jobs use the new value and the old value is handled per the authentication mechanism. Changing a password must not be reported as having closed all old sessions without verification.

## 10. Controlling locks and transactions

### 10.1. Evaluate specific operation types

DDL can wait on locks or hold locks that conflict with running activities.

In PostgreSQL, many forms of ALTER TABLE and certain structural operations acquire high-impact lock levels; standard CREATE INDEX and CREATE INDEX CONCURRENTLY have different locking behaviors. Read the requirements of the exact statement form rather than inferring from the generic label "DDL". [PostgreSQL 18 explicit locking](https://www.postgresql.org/docs/18/explicit-locking.html).

Check:

- Object size and write load.
- Long-running open transactions.
- Expected lock wait and hold times.
- CPU, I/O, and resulting storage resources.
- Impact on replicas or dependent consumers.
- Stop conditions and who is authorized to decide intervention.

### 10.2. Timeouts are operational limits, not privilege replacements

A lab migration example may set timeouts at the transaction level:

```sql
BEGIN;

SET LOCAL ROLE pam_lab_owner;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '45s';

ALTER TABLE pam_lab.orders
    ADD COLUMN external_reference text;

COMMIT;
```

The duration values merely illustrate setting limits for a task; they are not recommendations to apply verbatim to production.

Verify whether the engine, statement type, and migration tool support this execution pattern. If a statement fails, the runner must handle transaction state before continuing or returning the connection.

When a principal can alter its own timeout, that timeout is not an independent security limit. Distinguish controls enforced by the runner or platform from settings that are merely script configuration.

### 10.3. Do not assume all DDL rolls back identically

Transaction semantics of DDL depend on the engine and statement.

Even within PostgreSQL, CREATE INDEX CONCURRENTLY does not run inside a transaction block; on failure, remaining index state may require cleanup. Do not wrap every migration in BEGIN/COMMIT and assume recoverability is solved. [PostgreSQL 18 CREATE INDEX](https://www.postgresql.org/docs/18/sql-createindex.html).

For other database management systems, check implicit commit behavior or corresponding restrictions. A migration tested successfully on another engine does not prove production behavior.

### 10.4. Do not retry blindly

When a connection drops, it may be unclear whether the change committed.

The runner must reconcile migration state, actual schema, and appropriate results before re-running. An object name existing does not prove its definition is correct.

Skip-if-exists options can help in some situations, but do not verify the intended structure, privileges, and contents.

## 11. Application compatibility and recovery

### 11.1. Schema changes are contract changes

An older application version may still be running while a new version deploys. Dropping or renaming a column immediately can break part of the system.

A deployment pattern can be divided into:

1. **Expand:** add structures compatible with the current version.
2. **Transition:** deploy application and process transitional data.
3. **Contract:** remove old structures after dependents have migrated.

Steps must be designed for the real situation. This is not a guarantee that every change can be zero-downtime.

### 11.2. Distinguish application rollback from data recovery

Rolling back a binary does not automatically reverse a destructive schema change. Nor does a down-migration script recreate values of a dropped column.

The plan must state:

- Can the change be reversed, or must it roll forward to a corrective state?
- Which data could be lost or need re-conversion?
- Have backups or recoverability been verified?
- Does recovery affect new transactions and dependent systems?
- Who decides to halt, roll back the application, or restore data?

Do not grant broad backup credentials to every migration runner just to make rollback convenient. Data recovery paths have separate privileges and authorities.

### 11.3. Privileges to alter constraints and logic

Adding or dropping constraints, altering views, routines, or triggers requires review not only for syntax but also for business impact.

A small change can stop new data from being validated or alter who can see information. Reconcile data policies, owners, and execution behavior after migration.

If routine execution has a separate privileged context, inspect who can call it, who can edit its contents, and what dependencies could be substituted. Do not let DDL privileges become a path to expand access beyond the task.

## 12. Auditing DDL changes

A useful evidence chain must connect:

```text
Proposer
  → reviewed artifact
  → approval decision
  → principal receiving privilege
  → session and effective role
  → statements / modified objects
  → outcome and final schema
  → revocation and residual check
```

### 12.1. Data to record

| Group | Illustrative content |
| --- | --- |
| Change source | Release, commit, artifact, digest |
| Identity | Connecting login, effective role, runner workload |
| Target | Instance, database, schema, object |
| Timing | Start, end, privilege grant and revocation timestamps |
| Activity | Operation type, reference to protected SQL statement |
| Outcome | Succeeded, failed, unknown state |
| Privileges | Modified grants, memberships, or ownership |
| Recovery | Corrective actions and reconciliation results |

If multiple jobs share a login, add a reliable link to the specific job and initiator. A client-declared application label should not be the sole evidence for accountability.

### 12.2. Protecting logs and secrets

Migrations can contain sensitive seed data, configuration values, or credential-related statements. Do not dump everything into widely readable CI logs without classification.

Know which operation types engine audit captures and whether it misses changes via other administrative paths. Combine metadata, protected artifacts, and actual results according to audit goals.

Someone with database administrative privileges can influence audit mechanisms within a certain scope. Evaluate storage locations and evidence administration domains; logs outside the database are not necessarily independent if the same principal retains permission to delete the target store.

### 12.3. Recording failures and unknown states

A line saying "migration failed" is not enough to conclude the schema did not change.

Audit and pipelines must distinguish not started, command sent, running, committed, failed, and unknown. When manual intervention is required, link those changes to the same record rather than leaving an untracked administrative session.

## 13. Revoking privileges after migration

### 13.1. Ending the privilege-granting path

In the lab example, an authorized administrative principal can end the membership granted for the deployment:

```sql
REVOKE pam_lab_owner FROM migration_login;
```

This statement describes one lifecycle step, not a guarantee that all capabilities of the login have vanished.

Check indirect memberships, other grants, direct ownership, and administrative privileges. If an automation tool has configuration that re-grants privileges, address that source directly.

### 13.2. Handling sessions and switched roles

Do not assume revoking membership terminates all open sessions or reverts all state already active inside a session.

Designs should use a dedicated migration connection, close it after the job, and have branches to handle still-live connections, running transactions, or effective roles that have not returned to expected state.

If sessions must be terminated via administrative privileges, assess impact and identify the exact session. Do not bulk-close production connections based solely on a role name that insufficiently distinguishes workloads.

### 13.3. Reconciling ownership and residual objects

Questions to answer:

- Do new objects belong to the designed owner?
- Are there objects belonging to a temporary login about to be deleted?
- Are there grants, roles, or delegation capabilities outside the artifact?
- Are there new routines, triggers, jobs, or configs out of scope?
- Did runtime gain extra DDL or data privileges beyond need?
- Were default privileges broadened unnecessarily?

A temporary login owning objects can make role cleanup harder. Do not run a command that wipes all objects of a role as a mechanical cleanup step; they may hold data or relations that must be preserved.

### 13.4. Final access verification

Re-test login paths and representative actions within permitted scope:

- Runtime still completes business functions.
- Migration login can no longer exercise owner privileges designed to have ended.
- Old credentials are handled per lifecycle.
- Remaining sessions and jobs are accounted for.
- Final schema matches intended state.

Changing a password does not replace reconciling objects and grants created while privileges were held.

## 14. Illustrative scenario: adding a reference column for orders

The billing application needs an external_reference column on the orders table. The initial design used the runtime account as owner and allowed the framework to alter the schema automatically on startup.

### 14.1. Identifying the problem

The runtime credential has structural modification capability outside business operations. Every application startup can become a migration, making review, locking, and timing hard to control.

Turning off the framework's auto-migrate option addresses only one trigger path. Owner privileges in the database remain.

### 14.2. Designing the new workflow

Objects belong to a stable owner role. Runtime holds the needed DML set. Migrations go through a dedicated job, reviewed artifacts, and the deployment login receives capability to use the owner role for the task.

The column-addition rollout is evaluated for:

- Compatibility with old and new applications.
- Locking behavior of the specific statement.
- Existing data values and backfill steps if needed.
- Access privileges on the new field.
- How results will be verified.
- Handling branch if deploying the new application fails.

If enforcing a constraint or dropping old structures is needed later, that can be a separate change step rather than bundled into the initially granted privileges.

### 14.3. Execution and closure

The runner verifies the database, effective role, and artifact, executes within the permitted window, records results, and closes the connection.

The operations team reconciles schema, runtime privileges, and audit. They then end the deployment grant, check remaining sessions, and document limitations or follow-up steps.

A good outcome is not just that the column appears. It is also that runtime no longer owns tables and the migration privilege path has been properly closed per design.

## 15. Acceptance test suite

| Scenario | What must be proven |
| --- | --- |
| Runtime executes business-valid DML | Completes assigned task |
| Runtime attempts to create or alter lab table | No DDL capability outside design |
| Login has indirect membership into owner | Inventory detects this privilege path |
| Migration targets another database or schema | Runner and actual privileges enforce correct scope |
| Artifact modified after approval | Does not silently run new content |
| Migration creates new object | Owner and default privileges match design |
| Runtime requests special action outside granted DML | Not permitted due to an unreviewed ALL grant |
| Job waits for privilege until after execution window | Approval and grant validity re-checked |
| DDL hits long lock or timeout | Runner handles state and reports appropriate evidence |
| Connection drops after sending command | State reconciled before retry |
| Statement does not support transaction block | Tool runs in tested mode |
| Grant expires while session remains live | Mechanism exists to handle and verify |
| Temporary login owns object | Plan exists to transfer or retain per design |
| User has permission to edit runner or migration source | Governed as a privileged execution path |
| Release closes | No unexplained out-of-scope privileges or objects remain |

Test in authorized environments and scopes. Do not drop real tables or read real data unnecessarily to prove authorization.

## 16. Practice exercise

You inherit a database where runtime_login owns all tables, the migration pipeline shares the same password as the DBA, and a temporary grant has an expiration noted in a ticket with no revocation mechanism.

Design a plan to:

1. Classify existing ownership, grants, and memberships.
2. Separate runtime, migration, and administrative principals.
3. Determine the DML set genuinely needed by the application.
4. Choose owner scope and remaining constraints.
5. Tie approvals to artifacts and execution targets.
6. Control locks, transactions, and unknown states.
7. Design privilege revocation, session closure, and credential handling.
8. Build evidence covering schema, privileges, and residual objects.

A good answer clearly states what the engine enforces and what the pipeline enforces. Do not merely rename accounts or place passwords in a vault and consider the DDL problem solved.

## 17. Completion criteria

DDL privilege management design meets its objectives when it can demonstrate:

- Action scope and privilege semantics are defined per specific engine.
- Ownership is inventoried alongside grants and memberships.
- Runtime does not hold structural modification privileges by default beyond its task.
- Migrations have a governed identity, artifact, and lifecycle.
- Received privileges fit scope; capabilities broader than the artifact are documented and controlled.
- Locks, transactions, compatibility, and recovery are assessed before execution.
- Audit connects proposer, job, effective role, and actual changes.
- Privileges, credentials, sessions, and residual objects are verified upon closure.

DDL privileges allow changing the foundation that data and applications depend on. Bringing this privilege into PAM means clarifying who may alter structure, with what content, across what scope, and what evidence proves the privilege ended after the task.
