# Database administrator identity

## Lesson objectives

In the **Privileged Identities** chapter, a database administrator identity is an identity granted the capability to administer part or all of a database environment. This identity may belong to a DBA, an authorized operator, or an automated task performing administrative work.

Within **Privileged Access Management (PAM)**, controls must cover the administrative identity, granted permissions, credentials, connection paths, sessions, and operational evidence. The objective is ensuring the right person or task executes the right work on the right database, with only the needed privileges and duration.

After this lesson, you will be able to:

- Distinguish DBA identities from application identities and related administrative identities.
- Identify direct permissions, indirect permissions, and impact scope of a DBA.
- Design least privilege, JIT/JEA, vault, and credential rotation controls suited to database operations.
- Explain why changing a password or expiring a permission grant does not necessarily terminate an active session.
- Identify evidence needed for auditing, investigation, and post-incident recovery.

## 1. What is a DBA identity?

An identity falls within database administration scope when it can perform actions such as:

- Creating, modifying, or dropping databases, schemas, objects, or configurations.
- Managing accounts, roles, permissions, and group/role memberships.
- Performing maintenance or controlling sessions, queries, and jobs.
- Managing backups, restores, or data replication.
- Changing audit configurations, executable code inside the database, or other protection mechanisms.

Not every DBA needs all of the permissions above. Someone responsible for performance may need to view operational metrics and run certain maintenance tasks, without needing permissions to grant admin roles or export all customer data.

Conversely, an account not named DBA can still carry administrative rights. Examples:

- A migration account owning schemas and allowed to alter data structures.
- A deployment account allowed to replace stored procedures running with elevated privilege.
- A platform admin identity capable of restoring a data backup into another environment.
- An account permitted to grant a powerful role to itself or someone else.

DBAs must be identified by **capability and privilege usage paths**, not merely job titles or role names.

## 2. Separating identity, credentials, roles, and sessions

These concepts are related but not interchangeable:

| Concept | Meaning | Control question |
| --- | --- | --- |
| Identity | Subject authenticated and recorded by the system | Which human or job is accessing? |
| Credential | Means of proving identity | How are passwords, keys, certificates, or tokens managed? |
| Roles and permissions | Capabilities granted to the subject | What can be done, on which objects, and in what scope? |
| Session or connection | Context actively interacting with the target system | When did it start, what permissions does it use, and how does it terminate? |

Depending on the DBMS, concepts such as login, database user, role, group, and owner may be organized differently. Do not assume identical names carry identical semantics across every product.

A person may:

1. Log into the PAM system with a personal identity.
2. Receive approval for a time-bound administrative request.
3. Open a connection to the database under an authorized principal.
4. Perform work across one or more sessions.
5. End the session and have privileges revoked per policy.

If the database side uses a shared technical account, evidence must link it to the corresponding person and session. Knowing only who once retrieved the password is insufficient to prove who executed each subsequent operation.

## 3. Distinguishing DBA from adjacent identities

| Identity | Primary duty | What to separate or inspect |
| --- | --- | --- |
| Business user | Use assigned functions and data | Does not inherently need schema edits or privilege grants |
| Application identity | Execute queries serving the application | Do not use a broad administrative account merely to simplify connectivity |
| Migration identity | Modify structure per release | Should be separated from routine application runtime rights where boundaries fit |
| Operational DBA | Maintenance, performance troubleshooting, controlling assigned operations | Bound scope, operations, and environment |
| Database security admin | Manage permissions or authentication policies | Check ability to re-grant data rights to self or expand privilege |
| Backup and recovery identity | Create and use backups | Data inside backups remains sensitive; restore rights can create data access paths |
| OS or platform admin | Manage servers, services, or surrounding resources | Can impact files, configs, processes, or privilege-granting paths depending on architecture |
| Managed database service admin | Manage resources via platform control plane | Control-plane rights and in-database rights are two layers to evaluate together |

Separating role names is insufficient to achieve separation of duties. If one role can re-assign itself all separated rights, the real control boundary may fail its objective.

In managed services, customer admin identities do not necessarily hold every privilege of self-hosted system admins. Conversely, certain control-plane operations can affect credentials, networking, configurations, or data copies. Actual capabilities of the service in use must be verified.

## 4. Why do DBA identities carry high impact?

### 4.1. Concentration of access to sensitive data

A database may centralize data for multiple customers, departments, or applications. Broad read permissions can allow access exceeding business need even without modifying the system.

However, administrative rights and data-read rights do not share the same relationship across every DBMS. Verify:

- Can the role read directly?
- Can it grant itself read rights or change object ownership?
- Can it restore, export, or copy data through another path?
- Are there data protection mechanisms that this admin role cannot control?

Not having directly assigned read permissions does not by itself prove the identity cannot access data.

### 4.2. Potential impact on integrity and availability

A structural change, config edit, or bulk operation can:

- Break applications due to incompatibility.
- Cause prolonged locks or resource contention.
- Delete or modify data beyond intended scope.
- Disrupt connections and business tasks.
- Increase recovery time by affecting backups or recovery settings.

These risks exist even with legitimate operators. DBA controls must reduce the consequences of human error, not only block attackers.

### 4.3. Indirect privilege through code and ownership

Object ownership or permissions to edit procedures, functions, or jobs can create impact extending beyond a single data operation.

Some mechanisms allow code to execute with privileges different from the caller's. If a lower-privileged user can edit code running with elevated rights, authorization boundaries can be broken.

Verify all of the following:

- Who can modify executable objects?
- Under what privileges does the code execute?
- Are parameters, target objects, and execution contexts constrained?
- Can a narrow admin interface be turned into arbitrary execution capability?

### 4.4. Potential degradation of evidence quality

Audit administration rights, log deletion rights, or control over evidence storage can hinder detection and investigation.

A log entry showing only a shared account, missing the real user or session ID, may also fail accountability. Thus, protect both **evidence content** and **the ability to link evidence to the actor**.

## 5. Inventorying DBA permissions by capability

A useful inventory should capture more than account names and role names.

| Capability group | Points to inspect | Notable impact |
| --- | --- | --- |
| Identity administration | Create accounts, assign roles, alter auth mechanisms | Grant onward access, maintain persistence |
| Data reading and export | Broad reads, sensitive data access, data export | Data exposure even without modifying data |
| Structure management | Schema ownership, creating or editing objects | Impacts applications and execution paths |
| Operational control | Terminate sessions, change configs, maintenance | Disruption or altered system behavior |
| Executable code | Edit procedures, functions, jobs, or extensions | Indirect privilege use depending on DBMS mechanics |
| Backup and recovery | Create, read, copy, delete, or restore backups | Data exposure, loss of recovery capability |
| Monitoring and audit | View operational telemetry, edit logging settings | Query data exposure or reduced investigability |
| Platform interaction | Manage resources, storage, keys, or external credentials | Creates impact paths absent from SQL permission lists |

For each identity, determine:

- Owner and business purpose.
- Subject type: human or automated task.
- Assigned environments, databases, schemas, and object sets.
- Direct, inherited, and ownership permissions plus onward escalation paths.
- Credentials used, distribution locations, and dependents.
- Access paths, client tools, and potential PAM bypass routes.
- Provisioning, revocation, monitoring, and incident handling procedures.

Never store credential values in inventory tables; record only appropriate reference identifiers.

## 6. Least privilege for database administration work

### 6.1. Describe the work before choosing a role

The request "need DBA to fix slowness" is too broad. Convert it into concrete needs, such as:

> During incident on application A, the operator needs to inspect connection status, wait info, and relevant statistics for database A; only specified control operations are permitted with matching justification and authority.

Different tasks should be evaluated separately:

| Work | Authorization direction |
| --- | --- |
| Performance observation | Start with permissions to view necessary operational telemetry |
| Object maintenance | Scope to assigned database, schema, or object set |
| Migration | Tie to release event, change payload, and dedicated identity where appropriate |
| User management | Separate from data-querying activity when architecture permits |
| Backup | Separate backup creation/write permissions from deletion and protection-policy changes when needed |
| Emergency recovery | Use a dedicated workflow with governed high privileges and post-use review |

Monitoring information is not always benign. Query text, parameters, data samples, or connection details can contain sensitive data. Evaluate what data observation rights actually expose.

### 6.2. Inspect ownership and onward-grant permissions

A role lacking direct read rights that can alter policy to grant itself read rights remains a privileged path.

When validating least privilege, check also the ability to:

- Assign powerful roles to oneself or other subjects.
- Change object ownership.
- Modify code or jobs executing with high privilege.
- Alter audit mechanisms or credential-issuance mechanisms.
- Create data copies outside controlled boundaries.

### 6.3. Separate standard accounts and administrative accounts

A DBA can use a standard identity for daily tasks and receive administrative rights only through a controlled workflow.

If target systems require technical administrative accounts, restrict direct credential sharing. When multiple people must use the same target principal, clearly link requester, target account, and actual session.

Never use a DBA account as the routine runtime credential for an application just to avoid fixing missing permissions. Doing so turns an application vulnerability into a path to administrative rights.

## 7. Applying JIT and JEA to DBA identities

### JIT: bounding when privileges exist

Just-in-Time can be realized via temporary role grants, time-bound credential issuance, or opening an access flow for a defined window.

A request can specify:

- Executing person or task.
- Target database and environment.
- Needed action set.
- Reason, incident ID, or change request.
- Duration and termination conditions.
- Approving person or policy.

The critical detail is verifying what actually happens upon expiration. Request expiration inside PAM does not automatically strip capabilities from an already-open database session.

### JEA: bounding administrative capabilities

Just Enough Administration is the principle of permitting only the action set needed for the task. For databases, this can take the form of narrow roles, controlled operational interfaces, or constrained administrative tasks.

For example, a task needing only status checks and maintenance on a specific set of objects need not grant arbitrary statement execution with admin privileges.

If using high-privilege procedures or intermediary services, protect:

- Permissions to alter implementation.
- Accepted parameters and object lists.
- Name resolution and execution context per DBMS behavior.
- Paths for dynamic statement construction or arbitrary execution.
- Invocation permissions and execution evidence.

A high-privilege procedure accepting an arbitrary command string does not create a narrow action boundary.

JEA in this lesson is an administrative restriction principle. Do not assume every DBMS has a feature of that exact name or identical configuration model.

## 8. Vault, authentication, and DBA credential rotation

### 8.1. Controlling authentication artifacts

Depending on the system, DBAs may authenticate with passwords, certificates, tokens, federated identities, or platform-provided mechanisms.

For passwords or long-lived credentials:

- Store in an appropriate vault rather than shared docs or tool histories.
- Restrict who can retrieve them and for what purpose.
- Assign an owner, rotation workflow, and revocation process.
- Control copies in admin tools, connection files, and operator hosts.
- Log credential usage by safe identifier without recording secret values.

For short-lived credentials, still protect the issuance path, permission scope, renewal capability, and sessions created from those credentials.

### 8.2. MFA and connectivity paths

MFA fits many human access flows. Enforcement may sit at the identity provider, gateway, PAM, or target system depending on integration capabilities.

Check:

- Do actual tools and connection protocols pass through the control point?
- Are there direct connection paths using static credentials that bypass that flow?
- Can users export or copy credentials to open another session?
- Do automated tasks have appropriate dedicated authentication mechanisms?

Never force automated tasks to operate by sharing a DBA's MFA code. Administrative jobs need dedicated identities and governed permission lifecycles.

### 8.3. Credential rotation requires understanding dependencies

An old administrative account may be used by maintenance jobs, backup tools, health checks, or services unknown to the managing team.

Before rotating, identify and decouple unsuitable dependencies. If the system supports overlapping multiple credentials, use that mechanism on a planned schedule; otherwise, coordinate timing and an appropriate transition plan.

Successful rotation must be confirmed by using the new credential and handling the old credential per system mechanics. Updating an entry in the vault does not prove every consumer has switched over.

## 9. Session management, connection pools, and privilege revocation

### 9.1. One authentication can spawn long-lived sessions

Databases often serve long-lived connections. An admin tool can open multiple connections; a pool may hold physical connections across many tasks.

Therefore distinguish:

```text
Access request lifetime in PAM
              |
              +--> Role or credential lifetime
              |
              +--> Lifetime of each connection
              |
              +--> Duration of running transaction or task
```

These durations do not necessarily end at the same time.

### 9.2. Do not assume password changes disconnect active sessions

Revocation behavior depends on the DBMS, credential type, and permission evaluation semantics:

- Blocking new logins may not terminate current sessions.
- Changing a password may affect only the next authentication attempt.
- Revoking a role may affect in-session rights and in-flight operations differently.
- Disabling a token-issuance path may not revoke already-issued target credentials.
- Terminating a session can disrupt transactions, trigger rollbacks, or lengthen recovery time.

Designs must clarify which mechanism blocks new access, which handles existing sessions, and what happens to in-flight work.

### 9.3. Pools must not erase permission boundaries

If multiple tasks share connections opened under a powerful identity, expiring one person's external permission does not necessarily alter that connection's principal.

Inspect connection lifecycles, role state or session context, state-reset steps between uses, and how actual users are attributed.

A client-supplied user label is useful only to the extent its protection mechanism holds. If users can declare that label themselves, do not treat it as independent authentication evidence.

## 10. Example: granting access to troubleshoot a performance incident

Production application A experiences high latency. On-call staff need to diagnose database A.

### Request design

The following example is a **control-intent description**, not product configuration:

```yaml
request:
  actor: database-operator-a
  reason: incident-example-73
  target: production/database-a
  purpose: diagnose-performance

access:
  identity: database-a-diagnostic-operator
  capabilities:
    - view-approved-operational-state
  sensitive_actions:
    - require-separate-authorization
  excluded_capabilities:
    - manage-identities
    - change-audit-policy
    - unrestricted-data-export

lifecycle:
  grant: bounded-by-incident-task
  expiry: explicit
  active_sessions: handled-by-database-specific-policy

evidence:
  correlate:
    - request-id
    - personal-identity
    - target-principal
    - database-session-id
    - action-result
```

The exclusion list here expresses design intent, not syntax guaranteeing the DBMS applied an explicit deny policy. During implementation, verify effective permissions and alternate grant paths.

### Usage flow

1. On-call operator authenticates with a personal identity and requests access to database A.
2. System evaluates conditions, records the decision, and opens an appropriate access path.
3. Operator views required telemetry using the diagnostic role.
4. If a higher-impact operation is needed, the request undergoes additional evaluation rather than defaulting to system-wide administrative rights.
5. Upon completion, sessions and permissions are handled according to defined mechanisms.
6. Evidence is correlated with the incident ID and remediation outcome.

Operations like terminating a session can impact business workloads and active transactions. Do not treat them as inherently safe merely because they are routine operational tasks.

## 11. What evidence should be retained?

A useful evidence chain answers:

> Which human or job received what permissions, on which system, for what reason, what did they do, and how did permissions and sessions end?

| Evidence source | Content to correlate |
| --- | --- |
| Access request | Person or workload, reason, scope, timestamps, approval decision |
| Authentication and credential issuance | Principal, auth method, credential or session identifier |
| PAM or gateway | Actual user, target account, brokered session, timestamps, and outcomes |
| Database audit | Target principal, session, action, object, timestamp, outcome |
| Change management | Change ID, approved version or payload, deployment status |
| Platform and backup systems | Config changes, copies, restores, related permissions, and resources |
| Revocation | When granting stopped, session handling, results, and exceptions |

Not every system provides all fields above. Identify gaps and design reconciliation instead of assuming any single record suffices.

### Protecting data in audit logs

Query text can contain personal data, secret values, or business data. Logging every statement with every parameter is not always the right choice.

Determine:

- Which actions require auditing.
- Detail level needed for investigation.
- How to minimize or mask sensitive data where feasible.
- Who can view and export logs.
- Storage location, retention period, and protection against unauthorized editing or deletion.

Timestamps across sources must be consistent enough for correlation. Evidence retention policies must reflect organizational needs and applicable requirements rather than picking one fixed retention period for every database.

## 12. Boundaries to understand accurately

### Encryption at rest does not stop a DBA from reading data

Data-at-rest encryption protects certain physical access paths or copies per design. If the database decrypts data to serve an authorized read session, encryption at rest does not block that session from seeing plaintext data.

To restrict DBA access to content, evaluate authorization mechanisms, encryption architecture, key-management permissions, and alternate data-retrieval paths. Do not infer protection level solely from an "encrypted" label.

### Separating administration and data requires checking bypass paths

A DBA lacking direct read rights may still reach data via privilege grants, executable code, restores, or platform administration depending on design.

A boundary holds only when those paths are also controlled. Clarify who can change policies, swap keys, restore backups, and view evidence.

### PAM does not replace correctness of changes

A strongly authenticated, properly authorized, fully audited session can still execute a wrong change.

High-impact changes still require review processes, pre-testing, rollback plans, and proportional outcome verification. PAM governs who acts and with what rights while supplying evidence; it does not prove the change payload itself is safe.

## 13. Responding when DBA identity abuse is suspected

Suppose audit records show a shared admin account granting additional permissions outside maintenance windows.

A coordinated response approach:

1. **Determine actor and scope.** Correlate requests, credential retrieval logs, PAM sessions, database sessions, and connection sources.
2. **Block new access paths appropriately.** Restrict relevant principals, credential-issuance paths, or network paths per incident assessment.
3. **Handle existing sessions.** Check which sessions hold privileges, what tasks are running, and the impact of terminating them.
4. **Inspect newly created permissions and access paths.** Look for accounts, roles, credentials, code edits, or related config changes.
5. **Assess data and recovery impact.** Inspect data reads or exports, data edits, schemas, backups, and audit mechanisms within evidence scope.
6. **Preserve evidence and recover.** Retain needed logs, remediate root cause, handle related credentials, and restore per plan.
7. **Confirm revocation and normal operations.** Check old access paths, indirect privileges, and lingering exceptions.

Data exfiltration cannot be concluded solely from a role-grant event; supplemental evidence is required. Conversely, absence of an export event in a coarse log source is insufficient to conclude data was untouched.

## 14. Self-assessment scenario

A team operates under these conditions:

- Four DBAs share one powerful administrative account.
- The password sits in a vault and rotates periodically.
- Admin tools can hold connections open for many hours.
- The account has permissions to alter schemas, grant permissions, and edit audit settings.
- The same account is also used by a migration job.
- The team assumes that once the vault checkout timer expires, all permissions have expired.

### Analysis

**Shared identity:** human operators and the migration job lack distinct revocation boundaries, accountability, and purpose.

**Overly broad scope for multiple tasks:** diagnostics or migration do not inherently require audit management and full permission-granting rights.

**Confusing credential lifecycle with sessions:** expiring a vault checkout timer does not revoke retrieved copies, close existing connections, or revoke target-side privileges.

**Evidence needing addition:** vault logs must link to individual users, brokered sessions, database sessions, and actions. Audit-modification rights also require control and logging.

### Improvement direction

- Separate human identities from the migration job.
- Use personal identities in the request flow; limit direct use of shared accounts.
- Split permissions by task, database, and environment.
- Grant time-bound access where appropriate and define handling for live sessions.
- Manage credentials in the vault alongside rotation plans, dependencies, and revocation.
- Protect audit settings and store evidence with appropriate controls.
- Maintain emergency accounts under a dedicated procedure with owners, alerts, and post-use reviews.

Improvements must be rolled out while verifying operational and recovery continuity. Do not delete or rotate an account with unknown dependencies and treat outages as an inevitable cost of least privilege.

## 15. Key takeaways

- A DBA identity is defined by actual administrative capability, including ownership, onward-granting, and indirect paths.
- In-database permissions, OS permissions, control-plane rights, backups, and protection keys must be evaluated within the same impact scope.
- Least privilege and JEA bound actions; JIT bounds time; vaults and rotation manage credentials.
- Lifetimes of permissions, credentials, connections, and transactions can differ. Revocation must address each layer properly.
- Evidence must link person or job, target principal, session, actions, and outcomes while being protected from unauthorized exposure or modification.
- A PAM design for DBAs must clearly answer: **who may administer which part, through which path, for how long, with what capabilities, and how access is revoked**.
