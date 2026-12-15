# Least privilege

## Lesson Objectives

The **principle of least privilege** requires each principal to hold only the permissions needed to perform authorized tasks, on the right resources, within the right scope, and for the required duration. A principal can be a human, an application, a worker, a deployment pipeline, or a recovery job.

In the Security Objectives chapter, least privilege is an outcome to achieve rather than merely creating many roles. A system with `USER` and `ADMIN` roles can still grant overly broad permissions if every administrator can read all data, or if a worker uses an account capable of deleting the entire database.

After this lesson, you can:

- Analyze required permissions from business tasks and the consequences when permissions are abused.
- Describe permissions by principal, action, resource, condition, and duration.
- Distinguish least privilege from authentication, default deny, need to know, and separation of duties.
- Write requirements for authorization, delegation, machine identities, temporary access, revocation, and auditing.
- Link requirements to risks, architectural enforcement points, and verification evidence.

The running example is a multi-tenant customer support portal. Roles, policies, and time thresholds in this lesson are illustrative assumptions; real projects require confirmation by process owners, data owners, and service owners.

## 1. The goal of least privilege

### 1.1. Sufficient permission to work and bounded consequences

Least privilege does not mean making every account nearly unusable. The goal is granting **sufficient permissions for legitimate tasks** while limiting the blast radius when mistakes occur, accounts are compromised, or users intentionally abuse access.

Suppose a report-generation worker needs to read a subset of data fields and write output files. If it is also granted permissions to change user roles, delete primary data, and read the entire secret store, those extra permissions increase impact without serving report generation.

A useful objective statement is:

> The report worker may only read data within the scope of authorized jobs and write outputs to the designated area; it must not modify business data, manage permissions, or access secrets outside its task.

From this objective, the team can decide how to separate identities, restrict data permissions, and test each task. Writing only "workers must use least privilege" is insufficient for implementation or testing.

### 1.2. Distinguishing related concepts

| Concept | Key question | Relationship with least privilege |
|---|---|---|
| Authentication | Who is the acting principal? | Establishes identity basis; does not yet prove the principal may perform a specific action |
| Authorization | What may this principal do under current conditions? | The mechanism enforcing many least-privilege requirements |
| Default deny | If no basis to allow exists, how to handle? | Prevents accidentally opening access when rules are missing, though allow rules themselves can still be overly broad |
| Need to know | What information does the principal need to know to work? | Helps restrict read permissions and returned data fields |
| Separation of duties | Which steps should not be performed by the same principal? | Adds constraints between tasks, such as requesters not self-approving their own permissions |
| Defense in depth | When one control fails, what layer still limits impact? | Permissions can be constrained across API, data, infrastructure, and OS layers per corresponding tasks |

Multi-factor authentication can increase identity assurance yet does not make an excessively granted permission necessary. Similarly, being inside an internal network is not evidence that an account should read all data.

## 2. Viewing permissions across multiple dimensions

### 2.1. Roles are only part of the decision

A specific permission must describe at least:

| Dimension | Question | Example |
|---|---|---|
| Principal | Who or which service uses the permission? | Agent U2, report worker |
| Action | Which operation is permitted? | Read ticket, edit state, generate export |
| Resource | Which object is acted upon? | Ticket T-100, files attached to that ticket |
| Scope | What is the customer or work-group boundary? | Tenant A, assigned tickets |
| Data fields | Which attributes may be read or modified? | May edit state, may not edit creator or tenant |
| Conditions | When is the permission effective? | Account active, ticket in a permitted state |
| Duration | When does the permission start and end? | Special support access for 30 minutes |
| Granting source | Who is authorized to grant or approve? | Tenant owner approving within delegated scope |

A rule checking only `role == AGENT` can miss tenant, assigned object, data fields, and revocation time. Overly broad permissions in any dimension can create an abuse path.

### 2.2. Examining effective permissions, including indirect paths

**Effective permissions** are the actual capabilities a principal possesses after accounting for roles, groups, policies, inherited permissions, and how the system enforces them. Do not evaluate solely by role names or one configuration screen.

For example:

- An account lacks database read permission yet has permission to retrieve the secret containing database credentials.
- A pipeline does not directly read data yet can deploy code running under an identity that has permission to read that data.
- An administrator lacks ticket-view permission yet can assign themselves the role that reads all tickets.
- A user cannot read a ticket via API yet can still retrieve exports or attachments belonging to that ticket.

These paths expand actual permission scope beyond initial descriptions. Least-privilege analysis must follow abilities to grant permissions, impersonate, swap code, read secrets, and access data copies.

If multiple roles are active simultaneously, permissions are typically combined according to the system's mechanism. Do not assume every mechanism prioritizes denials in the same way. Mandatory constraints, such as no cross-tenant access or no self-approval of permissions, require explicit combination rules and verification criteria when principals hold multiple roles.

## 3. Example: multi-tenant support portal

### 3.1. Tasks and data

Each customer business is a **tenant**, i.e., a separate data and permission boundary. Users create support tickets; agents process assigned tickets; tenant administrators manage certain member details. A worker creates report files per requested jobs.

The business owner in the example approves these policies:

1. Requesters read tickets they created within a tenant where they remain a valid member.
2. Agents only read and update tickets currently assigned to them within the right tenant.
3. Editing creator, tenant, or assignee is not part of normal content-editing operations.
4. Tenant administrators manage basic accounts within delegated scope, but do not automatically get to read all ticket contents or grant themselves that read permission.
5. Vendor technical support personnel have no standing permission to read customer content.
6. Special access must have a task, scope, approver, and expiration.

These are business choices of the example, not a role model applicable to every support portal. An organization may need a different scope, yet must clearly state the rationale and consequences of that scope.

### 3.2. Matrix of required permissions

| Principal/role | Permissions needed for task | Mandatory limits | Permissions not granted by default |
|---|---|---|---|
| Requester | Create tickets, read own tickets, add info per state | Right tenant, right principal, allowed fields | Read others' tickets, change tenant or creator |
| Agent | Read and update assigned tickets | Right tenant, current assignment, valid action/state | Self-assign any ticket, manage members, export all data |
| Tenant administrator | Manage basic accounts in tenant per delegated permission | No self-escalation, no granting beyond allowed role list | Read all business content or change other tenants' permissions |
| Special technical support | View metadata needed for diagnostics of an approved tenant | Exact task, approved field set, time-bound | Read content and attachments without separate authorization |
| Report worker | Read permitted dataset, write job outputs | Right tenant/job, data columns, output write area | Edit/delete tickets, manage permissions, read all secrets |

Metadata can still be sensitive, such as customer IDs, activity timestamps, or routing info. The word "metadata" does not automatically make data public; list the exact field set technical support may view.

### 3.3. Linking permissions to risk scenarios

| Risk ID | Scenario | Consequence to limit |
|---|---|---|
| LP-RISK-01 | User alters ticket ID to read out-of-scope data | Intra-tenant or cross-tenant data disclosure |
| LP-RISK-02 | Administrator assigns themselves privileges beyond delegated scope | Privilege escalation and out-of-task access |
| LP-RISK-03 | Worker compromised and uses overly broad data/infrastructure permissions | Mass disclosure, alteration, or deletion of assets |
| LP-RISK-04 | Permission no longer needed yet persists in tokens, caches, or jobs | Users continue accessing after role change or revocation |
| LP-RISK-05 | Unknown who granted, used, or revoked special access | Difficult to detect abuse and investigate incidents |

The goal of least privilege is reducing likelihood and blast radius of these scenarios. It does not prove every vulnerability or collusion path has been eliminated.

## 4. Process for turning tasks into least privilege

### Step 1: Finalize tasks and accountable owners

Describe tasks by business outcomes, such as "handle assigned tickets," rather than starting with a role named `SUPER_ADMIN`. Process owners and data owners confirm which operations are genuinely required.

For rare tasks like incident recovery, permissions may be used infrequently yet remain necessary. Do not conclude a permission is excessive merely because it has not appeared in a short log window.

### Step 2: List actions and objects

Separate reading, creating, editing, deleting, exporting, sharing, granting permissions, and impersonating whenever they require different controls. Separate state editing from changing creator or tenant; "edit ticket" permission should not automatically cover every field.

Inspect APIs, UI, search, data exports, attachments, background jobs, and admin paths alike. Hiding a button in the UI does not replace server-side checks.

### Step 3: Add scope and time conditions

Define tenant, ownership/assignment relationships, object state, active identity status, and granted duration. Basis data must come from authoritative sources, not merely client-submitted fields.

If policy requires checking current assignment, a stale assignment cache may be used only when satisfying agreed freshness conditions. A token being unexpired or having a valid signature does not prove every permission inside remains valid.

### Step 4: Analyze delegation permissions and indirect paths

**Delegated permission** is permission to grant certain permissions to other principals within approved bounds. Having read permission does not automatically grant permission to grant read access. An administrator delegated to manage basic accounts also does not automatically have permission to assign special roles.

Identify the list of grantable roles/actions, tenant scope, recipients, duration, and approval conditions. Examine group changes, policy edits, token creation, or code deployments that could yield higher privileges.

### Step 5: Choose enforcement points and missing-basis behavior

Specify checks at APIs, business services, data layers, or infrastructure per corresponding permissions. Every layer need not duplicate the exact same policy, yet every critical permission must have genuine, verifiable enforcement points.

If mandatory conditions for an operation cannot be verified, deny that operation. The system may preserve independent flows that remain safely verifiable; do not automatically broaden permissions to keep success response counts high.

### Step 6: Define granting, usage, revocation, and periodic review

A permission specification stating only how to grant is incomplete. Include expiration, revocation, task transfer, role changes, account deactivation, pending job handling, and permission verification after data restores.

Every special permission must have a policy owner, executor, and evidence. Accepting residual broad permissions is a risk decision for authorized owners, never an implicit decision left to developers or service accounts.

## 5. Template for specifying a permission

```text
Permission ID: LP-PERM-ASSIGNED-TICKET-READ
Task: Read tickets to handle assigned work
Principal: Agent with authenticated and active identity
Action: Read ticket content and permitted attachments tied to ticket
Resource: A specific ticket within the active tenant
Conditions:
  - Principal remains a valid member of the tenant.
  - Ticket is currently assigned to the principal at access decision time.
  - Returned fields/files belong to the task's read policy.
Exclusions:
  - Other tickets, other tenants, bulk exports, or permission management.
  - Editing creator, tenant, or assignment metadata.
Permission data source: Server-side tenant membership and assignment
On missing basis: Deny, return no content, and create no side effects
Policy owner: Support process owner coordinating with data owner
Risk links: LP-RISK-01, LP-RISK-04
Evidence: Valid/invalid assignment tests, tenant tests, revocation timing, and file download paths
```

This template describes conditions to uphold. Choosing roles, attributes, or relationships to implement it is a design decision. Selecting an authorization model does not itself prove every condition in the template has been implemented.

## 6. Verifiable security requirements set

### LP-REQ-01 — Server-side authorization decisions by action and object

Before every data read or modification action, the server must verify identity, action, tenant, object, and mandatory task conditions. Do not use client-asserted roles or tenants as the sole basis. When no allow rule exists or mandatory conditions cannot be verified, deny the operation.

For ticket updates, the server accepts only the field set permitted for the current action. In the example, a content-edit request including extra fields changing tenant, creator, or assignment must be rejected without modifying data. Assignment management operations, if provided, must require separate permissions.

Enforcement scope must include direct APIs, search, data exports, attachments, and admin paths with equivalent impact capabilities. Do not return out-of-scope data via caches or pre-generated results.

**Source:** LP-RISK-01.

**Acceptance:** test valid/invalid assignment users, same/different tenants, active/inactive accounts, allowed/prohibited fields, and non-existent objects. Inspect returned data plus any side effects; error responses must follow API contracts without disclosing out-of-scope content.

### LP-REQ-02 — Bounding permission-granting and modification powers

Grantors may only assign roles, actions, scopes, and durations within their defined delegated permissions. No self-escalation or using group/policy edits to achieve the same prohibited outcome is allowed. Permission to read data does not itself grant permission to grant read access to others.

In the example, tenant administrators may only manage basic account roles within their own tenant. Granting broader content-read permissions or special administrative permissions must follow a separate workflow with a sufficiently authorized approver distinct from the recipient when policy requires independent control.

Direct assignment, group assignment, bulk import, and admin API paths must all preserve the same limits. When a principal holds multiple roles, anti-self-escalation rules and tenant boundaries must still hold per the specified combination policy.

**Source:** LP-RISK-02.

**Acceptance:** attempt granting beyond delegated lists, granting into another tenant, self-granting, and modifying groups to attain prohibited permissions. Confirm no new effective permissions arise, rather than only checking API errors. Also verify valid granting continues working.

### LP-REQ-03 — Special access is scoped and auto-expires

A special support access grant must include task ID, tenant, recipient identity, allowed action/field list, approver, start time, and expiration time. In the example, duration per grant must not exceed **30 minutes**; extensions must be decided as fresh grants per defined workflow.

The server must reject new requests using special access at or after expiration, even if the login session remains alive. A temporary support session must not turn into a standing role or expand to another tenant without an appropriate grant.

The 30-minute mark is an assumption about support needs in this lesson. Other projects may choose different durations, yet must establish rationale and approval responsibility.

**Source:** LP-RISK-02, LP-RISK-04, LP-RISK-05.

**Acceptance:** test before start time, within duration, exactly at expiration, and post-expiration. Inspect APIs, result downloads, and impersonation paths if supported by the system. Permission caches must not extend effective duration beyond the grant.

### LP-REQ-04 — Machine identities hold only task-serving permissions

APIs, report workers, pipelines, and backup/restore jobs must use identities scoped by task and environment. The report worker identity must not edit/delete tickets, grant user permissions, or read secrets not serving reporting.

Workers must obtain tenant, requester, and data scope context from authoritative server-created job records. Do not accept self-asserted flags like `isAdmin=true` inside messages as proof of allowance. Prior to executing jobs and releasing outputs, verify corresponding permission conditions per agreed freshness policies.

Result-write permissions must be restricted to the job's designated area and environment. Data-read permissions at the infrastructure layer must also be assessed: if the worker identity can still read all tenants in the database, that is a broad scope requiring justification, appropriate compensating restrictions, and an accountable residual risk owner.

**Source:** LP-RISK-03, LP-RISK-04.

**Acceptance:** use the worker's actual identity to attempt allowed and prohibited actions; attempt altering tenant/scope in job inputs; reconcile actual permissions across APIs, data stores, output stores, and secret stores. An application-level denial test does not prove all infrastructure permissions are minimal.

### LP-REQ-05 — Permission revocation has an explicit enforcement deadline

In the example, after a permission revocation change commits at the authoritative source, new access requests relying on old permissions must be denied across all relevant paths within at most **60 seconds**. Time is measured from revocation commit, not from when the last cache receives notification.

Scope includes APIs, authorization decision caches, sessions/tokens, pending jobs, and result file downloads. For temporary permissions under LP-REQ-03, the expiration timestamp remains a hard grant limit; do not add 60 seconds as a grace extension.

If a user's permission is revoked before a job runs or before outputs are released, the system must not continue serving data under old scope beyond this enforcement policy. Rules for in-flight jobs must be stated separately, such as cancelling or withholding outputs when conditions no longer hold.

The requirement above applies to new access requests. It does not claim the system can retract bytes already downloaded onto a user's device; that limit must be documented when assessing data-export risks.

**Source:** LP-RISK-04.

**Acceptance:** issue tokens/sessions and create jobs before revocation, then attempt access across in-scope paths. Measure cases where caches hold stale permissions and sync messages are delayed. Valid token signatures or unexpired links must not bypass revocation targets.

A token checked strictly offline with a lifetime exceeding 60 seconds may fail this policy without additional invalidation mechanisms. Shortening token or cache lifetimes must also account for all permissible latency and clock skew; one cannot inspect a single parameter and conclude compliance.

### LP-REQ-06 — Granting and using special access are audited

The system must record trails for granting, editing, extending, revoking, and using special access. Events must identify requester, approver if any, executing principal, recipient, tenant/resource, action, scope, duration, outcome, timestamp, and task correlation ID. When policies change, store version identifiers needed for investigation.

For jobs executed by services on behalf of users, distinguish the executing machine identity from the initiating user identity and permission basis. A log line saying only `system` does not suffice to explain why an export was generated.

Business users must not edit/delete audits. Audit read and admin permissions also require restriction, since trails themselves can contain sensitive info. Do not log tokens, passwords, keys, or unnecessary full customer contents.

In the example, granting special access must not complete without a durable grant record bound to the permission change. If that condition fails, the grant operation must fail per specified behavior; do not drop trails to keep granting workflows alive.

**Source:** LP-RISK-02, LP-RISK-05.

**Acceptance:** reconcile granted permissions against events, test group/API granting paths, verify authorization on the audit store, and inject faults at trail persistence points. Distinguish a recorded attempt from an actually committed permission.

### LP-REQ-07 — Periodic permission review and no permission resurrection upon restore

In the illustrative policy, special administrative permissions in production must be reviewed at least every **90 days** and upon user role changes. Every retained permission needs an owner and task basis; unneeded permissions require revocation decisions and completion evidence.

When restoring from an older backup, prior to reopening access, reconcile account status, tenant memberships, expired grants, and revocation decisions against retained authoritative change sources. Do not treat permissions inside an old backup as valid current state.

If no source exists to verify required state, state recovery limits and keep unverified accesses closed per agreed procedure. Reconciliation sources, keys, and recovery identities are dependencies that must enter recovery design.

**Source:** LP-RISK-04, LP-RISK-05.

**Acceptance:** inspect review records containing decisions and accountable owners; restore a backup taken prior to a revocation, then test old identities/permissions after the reconciliation step. The 90-day mark is a governance example, not a substitute for timely revocation when tasks end.

## 7. Linking objectives to architecture

An authorization decision typically requires three component groups:

- Authoritative information sources for identities, tasks, tenant memberships, assignments, and grants.
- Evaluation points checking conditions against policy and current time.
- Enforcement points preventing access paths from bypassing decision results.

```mermaid
flowchart LR
    U["User or service"] --> E["Enforcement point at API or job"]
    E --> P["Evaluate permissions by action and object"]
    I["Verified identity"] --> P
    S["Tenant, assignment, grants, and revocations"] --> P
    P --> D["Scoped allow or deny"]
    D --> E
    E --> R["Protected data and resources"]
    E --> A["Audit per defined events"]
```

The diagram describes logical responsibilities, not mandating a single centralized service. If decisions occur in multiple places, ensure consistent understanding of scope, combination rules, and freshness requirements.

For data-modifying operations, checking permission and waiting too long before writing can create a gap: assignments or object states may have changed. Design must bind critical conditions to appropriate execution timing, such as conditional updates or controlled transactions. Specific mechanisms must align with consistency and revocation-deadline requirements; do not promise instant effect if the system only provides eventual synchronization.

For performance, decisions or attributes may be cached when policy allows, yet cache keys, tenant/principal scoping, freshness, and invalidation methods must be specified. A shared cache lacking tenant or identity in its key can apply one party's data or permissions to another.

## 8. Verifying least privilege through effective behavior

### 8.1. Testing both allows and denies

If every operation is blocked, denial tests might pass yet users cannot perform their tasks. Therefore, each permission needs valid allow cases and cases altering a single critical condition to verify denial.

Example for LP-REQ-01:

```gherkin
Feature: Reading tickets by assignment and tenant

  Scenario: Agent holds role but is not assigned
    Given ticket T-100 belongs to tenant A, created by U1 and assigned to U3
      And U2 is active in tenant A
      And U2 holds both agent and tenant-admin roles
      And U2 has no special grant for T-100 content
    When U2 directly calls the API to read T-100
    Then the request is denied per the API contract
      And no content or attachments of T-100 are returned
      And ticket assignment remains unchanged

  Scenario: Validly assigned agent
    Given U3 is active in tenant A and holds agent permissions
      And T-100 is currently assigned to U3
    When U3 reads T-100
    Then only fields and files belonging to the read policy are returned
      And read permission does not grant permission to export the entire tenant
```

In this example, the tenant-admin role creates no content-read exception, so role combination must not open a path for U2 to read T-100. If a real product has different rules, reflect them explicitly in policy and expected outcomes.

### 8.2. Matrix of scenarios to cover

| Scenario | What to prove | Related requirements |
|---|---|---|
| Same role, different tenant | Permissions do not cross customer boundaries | LP-REQ-01 |
| Same tenant, different creator/assignee | Permissions bind to objects and tasks | LP-REQ-01 |
| Editing extra prohibited fields | No implicit write permission on other attributes | LP-REQ-01 |
| Combining multiple roles | Mandatory rules hold per combination policy | LP-REQ-01, 02 |
| Assigning roles via groups or bulk import | Indirect paths do not exceed delegation limits | LP-REQ-02 |
| Special access right at expiration | Permissions do not persist via sessions or caches | LP-REQ-03 |
| Worker receives message modifying tenant | Job context does not create self-asserted permissions | LP-REQ-04 |
| Worker invokes user-management operations | Machine permissions do not exceed task | LP-REQ-04 |
| Revocation while token/cache holds old permissions | Meets revocation deadline across all relevant paths | LP-REQ-05 |
| Downloading files via links issued pre-revocation | Copies and direct access paths do not bypass policy | LP-REQ-05 |
| Granting permission when audit store fails | No permission created lacking mandatory trails | LP-REQ-06 |
| Restoring backup taken prior to revocation | Old permissions do not resurrect post-restore | LP-REQ-07 |

Checking response status codes alone is insufficient for operations with side effects. Confirm effective permissions, data, groups, tokens, or tasks were not altered without authorization. For read paths, inspect contents, record counts, and related files per contract scope.

### 8.3. Evidence and limits of conclusions

An intended permission matrix does not replace inspecting active permissions. Reconcile identity configs, infrastructure policies, data permissions, and application behavior in a representative environment.

Testing one API does not prove data exports, caches, or admin tools are also right. Similarly, logs recording no abuse do not prove permissions are already minimal. Evidence must bind to tested scope and versions.

## 9. Maintaining least privilege in the development lifecycle

### When adding features

A data export, centralized search, or impersonation feature can create new permissions even without altering old roles. Define new tasks, datasets, and access paths, then add requirements and verification.

Do not fix missing-permission errors by immediately granting broad access across the whole app. First determine which operation is missing, at which layer, and what scope is truly needed; then grant the necessary portion via change processes.

### When personnel or organizations change

Department transfers, contract endings, tenant switches, or task completions must trigger permission reviews. Event sources and accountable owners must be clear; do not wait only for periodic reviews.

Temporary access must auto-expire via enforcement mechanisms rather than relying on a reminder for an admin to revoke manually. Exceptions must have scope, basis, approver, and review dates.

### When architecture or recovery changes

Splitting off a worker, changing data stores, or adding observability tools changes accessible identities and resources. Update permission catalogs, secrets, environments, and relevant enforcement points.

Residual broad permissions must be recorded with rationale and limits. For example, a worker can read multiple tenants because the current architecture cannot yet isolate scope at the data layer; filtering in the app handles business logic yet does not eliminate full blast radius if the worker is compromised. Risk owners must understand that to decide further treatment.

## 10. Common mistakes when specifying least privilege

| Practice | Gap | How to improve |
|---|---|---|
| Writing only "apply least privilege" | Unclear permissions, objects, or evidence | State task, action, scope, conditions, and duration |
| Checking only roles | Misses tenant, object, fields, and state | Specify conditions on concrete resources and actions |
| Treating MFA as sufficient security | Authenticated accounts can still hold excess permissions | Evaluate effective permissions independently of authentication method |
| Hiding buttons in the UI | Direct APIs can still execute | Enforce at authoritative processing points |
| Ignoring delegation permissions | Users create self-escalation paths | Restrict role grants, groups, policies, and impersonation |
| Sharing admin service accounts | One compromised component affects many assets | Separate identities and permissions by task/environment |
| Revoking in UI while tokens remain usable | Permission state and access capability mismatch | Set revocation deadlines and verify all access paths |
| Reviewing only recently unused permissions | May accidentally drop rare recovery permissions or keep newly granted excess | Reconcile against tasks, basis, and owners |
| Restoring all permissions from old backups | Revoked permissions reappear | Reconcile current state before reopening access |

## 11. Practice exercise

A team wants to add a worker that batch-downloads attachments to assemble support data packages. For speed, the team plans to reuse an existing admin account and accept `tenantId`, ticket ID list, and an `canReadAll` flag directly from user requests.

Perform the following:

1. State the worker's genuine task and minimal read/write permissions required.
2. Identify input data that must not be treated as proof of permission.
3. Write requirements bounding ticket sets, fields/files, output write locations, and access expiration.
4. Define handling when the requester's permission is revoked before the data package is ready.
5. Propose checks ensuring the worker cannot edit data, grant permissions, or read secrets outside its task.
6. State residual risks if the worker's infrastructure permissions can still read every tenant and who must decide treatment.

**Self-check hints:** the admin account holds permissions exceeding the file-bundling task. Permission context must be established from authoritative server sources, checked per object, and bounded when generating/downloading outputs. Permission to read some tickets does not create permission to export all data, and a client-sent flag cannot expand that scope.

## 12. Least privilege requirements handoff checklist

- [ ] Every permission has a clear business task and policy owner.
- [ ] Principals, actions, resources, tenants, fields, and required conditions are defined.
- [ ] Usage permissions, delegation permissions, and policy-modification permissions are separated.
- [ ] Role combination rules preserve mandatory constraints.
- [ ] Machine identities and infrastructure permissions are evaluated alongside application permissions.
- [ ] APIs, background jobs, search, caches, data exports, and file downloads are included in relevant scope.
- [ ] Special access has approval, scope, start time, and automatic expiration.
- [ ] Revocation has measurement milestones and explicit enforcement deadlines across tokens, caches, and other paths.
- [ ] Audits suffice to distinguish initiator, approver, and executing service.
- [ ] Tests cover allows, denies, time boundaries, permission combinations, and side effects.
- [ ] Periodic reviews, task changes, and restores do not accumulate or resurrect excess permissions.
- [ ] Residual risks have basis, accountable owners, and review conditions.

Least privilege is demonstrated by the actual capabilities of each principal in each task. When permissions have clear scope and lifecycles, teams can explain why permissions were granted, prove their limits, and revoke them on time while preserving required business functionality.
