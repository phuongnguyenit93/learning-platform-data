# Least privilege architecture

## 1. What is least privilege architecture?

**Least privilege architecture** is the practice of organizing identities, permissions, and execution boundaries so that each subject holds only the capabilities needed for its assigned task, on the exact resources, within the exact scope and timeframe required.

Subjects are not only users. APIs, workers, backup jobs, deployment tools, support accounts, and integrators can all read data or alter the system. If a subject is compromised or makes an error, its actual permissions determine the blast radius.

For example, an inventory-reporting worker needs to read an authorized dataset and write the result file. It does not inherently need permission to change user roles, delete replicas, alter key policies, or access other environments. Separating these capabilities limits impact if the worker's credentials are exposed.

This principle must be reflected in architecture, policies, and operational lifecycles. A statement like "services use least privilege" is insufficient if every service still shares an all-powerful account or an admin path allows re-granting those permissions to oneself.

In building security requirements, the goal is to answer:

- Which subject needs to perform which actions to complete the task?
- To which resources, tenants, environments, and timeframes do permissions apply?
- Where are limits enforced, and are there bypass paths?
- Who can grant, expand, delegate, and revoke permissions?
- What evidence shows the subject can perform required work yet cannot act outside its task?

## 2. Distinguishing identity, roles, and effective permissions

### 2.1. Core concepts

| Concept | Meaning in architecture |
|---|---|
| Subject or principal | Identity that the system authenticates and evaluates for permissions, such as a user or service identity |
| Credentials | Proof or means to use an identity, such as keys, certificates, or tokens per design |
| Action | Impacting operation, such as read, modify, export, grant permission, decrypt, or delete |
| Resource | Target object acted upon, such as a record, store, queue, key, or policy |
| Scope | Boundaries such as tenant, project, environment, object set, or purpose |
| Condition | Additional factors for allowance, such as state, expiration, verification level, or approval |
| Role | Group of permissions serving a function; does not guarantee all included permissions are needed |
| Effective permissions | Capabilities a subject can actually use after accounting for granting mechanisms and privilege-transition paths |

Authentication tells which identity is accepted. Authorization decides what that identity may do. Having a separate identity does not by itself make permissions narrower; a dedicated account can still be granted full permissions.

### 2.2. Effective permissions can exceed a single policy file

When evaluating, examine direct permissions, groups, inherited roles, resource permissions, role-assumption permissions, accessible credentials, and the ability to alter policies. How allows, denies, and conditions combine depends on the specific enforcement mechanism; do not assume every platform shares the same rules.

A subject unable to read data directly can still read indirectly if it can self-grant permissions, alter policies, assume a broader role, or deploy code under an identity with read rights. Thus, evaluate **privilege-expansion capabilities** alongside **resource-usage permissions**.

For example:

```text
Deployment account
    → can replace service code
    → service runs with identity reading production data
    → deployment account has an influence path to that data
```

This chain does not mean every deployment account directly grabs all data in every design. It indicates a trust relationship requiring analysis and control via permissions, approvals, environment boundaries, and appropriate evidence.

### 2.3. Read-only permissions can still have major impact

Reading all customer data is a sensitive capability even without modifying anything. A read-only role can expose bulk data, read credentials, or retrieve configurations used to open other paths.

Therefore, minimal does not just mean removing write rights. Dataset scope, fields, scale, purpose, and export paths must also be restricted when those dimensions relate to risk.

## 3. Determining needed permissions by task

### 3.1. Describe needs before picking roles

Start from the task and completion conditions. For example: "generate an inventory report for the authorized tenant in this job", rather than "worker needs database read permission".

From the task, determine the actions and resources actually needed. Do not pick an existing broad role and treat every permission inside it as a business need.

| Constraint dimension | Questions to answer | Example |
|---|---|---|
| Subject | Who actually executes and who initiates? | Worker has its own identity; requester has separate authorization context |
| Action | What needs reading, modifying, creating, or deleting? | Read report data and write results, not administer roles |
| Resource | Exactly which store, table, key, queue, or object? | Only the result store of the reporting flow |
| Data scope | Which tenant, project, and field set? | Only data of the approved job |
| Environment | Can permissions be used elsewhere? | Test identities do not access production resources |
| Time | When does it start, expire, or require revocation? | Temporary operational rights end after maintenance session |
| Condition | What state, verification level, or approval is required? | High-privilege grants require step-up verification and proper-authority decisions |
| Scale | Single object or bulk; are there resource limits? | Export has defined scope and processing budget |

Not every mechanism can enforce every dimension in a single policy. The architecture must clarify which parts are enforced by the application, data store, permission service, or other boundaries, along with limits if a component is compromised.

### 3.2. Avoiding granting permissions for convenience

Reasons such as "easy to deploy", "fewer permission errors", or "might need it later" lead to permissions lasting longer than the task. When needs are unclear, clarify operations, resources, and error paths instead of granting broadly to skip analysis.

However, splitting permissions too finely without manageability can also cause errors and create uncontrolled re-granting paths. Granularity must suffice to reduce impact, remain operable, and yield consistent evidence.

### 3.3. Separating designed permissions from existing permissions

Target permission matrices must be reconciled against actual configurations and permissions. A role labeled "report reader" on a diagram whose running account still belongs to an admin group has actual limits differing from intent.

Distinguish evidenced permissions, planned post-change permissions, and temporary exceptions. Do not use a permission-narrowing plan to present current risk as already reduced.

## 4. Placing execution boundaries in the architecture

### 4.1. Separating identities by task and environment

Separating identities for business APIs, reporting workers, notification senders, deployment, backup, and support limits permission usage paths. Production and test identities also need clear boundaries.

Separation is meaningful only when credentials, access rights, and execution controls are protected accordingly. If all processes can read all secrets or control other processes, blast radius may remain wide.

Do not use a shared personal account to represent multiple services. It hinders distinguishing subjects, individual revocation, and investigation. Conversely, a service identity must not become an arbitrary administrative login path for operators.

### 4.2. Enforcing at a layer that holds the committed limits

API checks defend against many cases where users tamper with parameters. However, if the scenario includes compromising the entire API process, checks inside that very process can be bypassed.

To contain that case as well, examine permissions at the store, data boundaries, intermediary services, or authorization mechanisms outside the compromised domain. Separating stores by domain, dataset-scoped permissions, or short-lived task-bound permissions are options to weigh by risk.

For example, an application using a single permission to read all tenants and adding a filter itself can satisfy parameter-tampering resistance when code is intact. It does not by itself prove tenant isolation holds when the entire application is controlled. Threat models and requirements must state this limit clearly.

### 4.3. Combining network, service, and data authorization

Network path limits narrow where a subject can reach. Service authentication verifies identity at connection or request level. Data authorization decides permitted objects and actions.

These layers complement each other. Reaching a database port does not imply reading data; blocking direct database access does not eliminate making a read-capable service act out of scope.

Encrypting data at rest or in transit does not by itself narrow the permissions of a component authorized to decrypt. Control both permission to invoke operations and permission to access plaintext, not just where key material resides.

## 5. Architecture example for a warehouse management platform

### 5.1. Separating tasks with different impacts

Suppose a multi-tenant system covers inventory management, reporting, notifications, support, deployment, and recovery. A target matrix might look like:

| Subject | Permissions needed for task | Permissions outside that task |
|---|---|---|
| Inventory API | Read and modify business data per user permissions and tenant scope | Grant platform admin roles, delete replicas, change key policies |
| Reporting worker | Read authorized dataset and write exact job results | Edit inventory, change roles, read data outside job or other environments |
| Notification service | Receive minimal notification content and send via configured channels | Query entire business store or self-export customer data |
| Support personnel | Look up allowed fields within approved scope and timeframe | Self-grant permissions, read all data, or edit investigative evidence |
| Schema migration job | Execute schema changes in granted environment and window | Use the same permission as the API's routine runtime identity |
| Audit writer component | Write events from allowed sources into designated scope | Allow application to edit or delete recorded history |
| Backup/recovery component | Create or restore copies per granted workflow | Simultaneously open read rights to all copies, delete history, and alter protection policies |

This matrix is an illustrative target. Permissions needed for backup or schema changes depend on the actual platform; check effective capabilities rather than assuming role names create exact boundaries.

### 5.2. Diagram of key check points

```mermaid
flowchart LR
    U[User with verified scope] --> A[Inventory API]
    A -->|Limited business permissions| D[(Business store)]
    A -->|Checked export request| P[Task authorization point]
    P --> Q[(Job queue)]
    Q --> W[Reporting worker]
    W -->|Read permissions per chosen scope mechanism| D
    W -->|Write exact assigned result| O[(Result store)]
    U -->|Download via current permission check| R[Result delivery point]
    R --> O
    A --> L[(Audit store)]
    P --> L
    W --> L
    R --> L
```

The diagram does not by itself prove the worker is scoped per task. Mechanisms at the authorization point, data permissions, and message protection must be specified. If all permissions reside inside the very worker assumed to be compromisable, actual protection differs from the commitment.

Each arrow also needs its own identity and permissions. Permission to send one message type does not inherently include receiving all messages, modifying queue permissions, or changing worker identity.

### 5.3. Reducing granted data, not just operations

A report might only need item ID, quantity, and stock status. If cost price or negotiation notes are unnecessary, do not carry those fields to the worker only to strip them at the last step.

Output limits remain necessary, but narrowing data at the source or an appropriate enforceable boundary reduces what the component holds. Evaluate whether narrowing still holds if the data-requesting component is compromised.

## 6. Authorization and asynchronous work

### 6.1. Service permissions and delegated permissions are two layers

An export job typically has at least three questions:

1. Is the initiator allowed to request this action on this dataset?
2. Is the executing service allowed to use the resources needed for the action?
3. What scope, expiration, and authorization state does the specific job hold?

Checking only one layer can leave gaps. A worker with a valid identity accepting arbitrary tenants can still act beyond permissions. An authorized creator with a service using an all-powerful account still leaves risk when the service is compromised.

Establish scope from a trusted source, protect message origin and integrity, verify object relationships, and handle permission changes. Do not copy broad user credentials into every queue by default to pass permissions.

### 6.2. Conceptual permission description example

The following example describes design intent, not a specific product's policy syntax:

```yaml
principal: report-worker-production
task: generate_scoped_inventory_report
allowed_actions:
  - read_approved_inventory_projection
  - create_assigned_report_result
resource_scope:
  tenant: from_validated_delegation
  dataset: from_authorized_job
  output: assigned_result_location
conditions:
  delegation_is_authentic: required
  delegation_is_current: required
  job_state_allows_execution: required
administrative_capabilities:
  role_management: excluded_from_this_grant
  key_policy_change: excluded_from_this_grant
  backup_deletion: excluded_from_this_grant
```

Lacking a permission in this grant sample does not prove the subject is blocked across the entire system. Check whether the subject receives those capabilities from groups, resource policies, other roles, or other credentials.

Task-scoped permissions also have limits. A worker processing multiple valid jobs can access data across those jobs. If impact must be reduced further, separate execution domains or narrow grants per moment in time may be needed, with corresponding costs and recovery plans.

### 6.3. Permission state changing during waiting time

Permissions at job creation are not necessarily still valid when the worker runs or the user downloads the result. Specifications must state check points and handling for queued, running, and completed jobs when permissions change.

For example, a project might require re-checking before running and on each download, blocking delivery when permissions are revoked. If internal processing is still allowed to finish, define data retention rights and result expiration per policy.

Hard-to-guess references or time-limited download links do not replace authorization. If a link independently carries permissions, evaluate what a link holder can do and whether revocability meets requirements.

## 7. Privilege lifecycle for humans and tools

### 7.1. Limiting standing privileges

Frequently used permissions can persist by job relationship if narrowly scoped and reviewed. Not every permission needs re-granting per request.

For high-impact permissions, apply **just-in-time**—granting when needed for a defined duration—and **just-enough access**—granting only the exact capabilities needed for the task. For example, a support session is allowed to view a field set of one tenant rather than opening read access to all production data.

Requests must record requester, purpose, resource, action, approver if needed, expiration time, and revocation mechanism. Writing an expiration date in a ticket while actual permissions stay indefinite does not satisfy the condition.

### 7.2. Protecting privilege-granting capabilities

Permissions to edit roles, add members, create credentials, assume another identity, change policies, and deploy code can all create indirect impact. These capabilities must be in the privilege model, not only final data read or write actions.

For major decisions, independent approval and binding approval to specific content may be needed. Two different accounts do not prove two independent people if one party controls both. State related assumptions and risks.

Someone permitted to create backups does not necessarily need to open backup-read rights, alter retention policies, or delete evidence at the same time. Separation of duties limits one subject from completing the entire harm chain alone.

### 7.3. Bootstrapping, emergencies, and recovery

Architecture must account for initial permission provisioning, service identity rotation, credential replacement, and handling when the permission-management system is interrupted. These flows easily become bypass paths around routine limits.

Emergency mechanisms may require broader permissions, but must have justification, authorized subjects, scope, expiration, credential protection, and usage evidence. Post-session, revoke, reconcile, and handle made changes per plan.

Do not resolve authorization incidents with a shared standing all-powerful account lacking dedicated management. If a special capability must exist for recovery, include it in the risk model and verify it as part of the architecture.

## 8. Turning principles into verifiable requirements

The following timeframes are **illustrative values of a hypothetical project**, to be selected based on impact, enforcement mechanisms, and operational capability.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| LP-01 | Business API, worker, deployment, and backup must have identities separated by task and environment; test identities must not access production resources. | Inspect role assignments and credential-retrieval paths; use each identity to attempt actions in other tasks or environments. |
| LP-02 | Every business action must check permissions by subject, action, object, and tenant at designed server-side points; caller-supplied values do not self-grant permissions. | Test valid-identity accounts with wrong action, resource, or tenant via API and alternative paths. |
| LP-03 | Reporting jobs must preserve trusted authorization scope; data-read and result-write rights are restricted per chosen boundary mechanism, not solely via worker- or client-asserted parameters. | Swap jobs, references, and scopes; check both actual permissions and out-of-scope access capability under the defined compromise model. |
| LP-04 | Routine runtime identities of API and worker must not hold role-management, self-escalation, key-policy change, or backup-deletion capabilities unless required by the task. | Inspect direct, inherited, role-assumption, credential-creation, and deployment-path permissions; test out-of-task operations. |
| LP-05 | Data provided to reports must be limited to approved field and object sets; do not pass other internal data to components merely for processing convenience. | Add internal fields to source, test multiple scopes and export paths; receiving component obtains no data outside the grant decision. |
| LP-06 | Credentials must be issued and accessed by identity, task, and environment; do not store all secrets in a common readable area for all processes. | Inspect configs and secret-store read permissions; each process cannot obtain other subjects' credentials outside approved delegation. |
| LP-07 | Special operational privileges in the illustrative flow are granted for at most 30 minutes; after expiration, no new actions open under that privilege. High-privilege grants require approved step-up verification fresh within at most 5 minutes. | Test before, at, and after expiration, insufficient-level sessions, and stale verifications; actual permissions do not exist outside conditions. |
| LP-08 | Granting, modifying, assuming, and revoking privileges must emit audit events with identity, scope, action, outcome, timestamp, and decision reference; events reach the audit store within 5 minutes. | Reconcile actions against events, test denial and collection-interruption paths; verify actors cannot self-edit/delete evidence beyond permissions. |
| LP-09 | If valid permissions or grant conditions cannot be determined, actions must be denied or queued per failure contract; cached data is used only under approved validity conditions. | Induce dependency errors, missing context, stale data, and cache expiration; no default-allow mechanism exists. |
| LP-10 | Early revocation of managed permissions or credentials must take effect at dependent points within 60 seconds, including caches and related jobs per policy. | Use old permissions across multiple sessions, services, and workers; measure actual enforcement, not just UI state. |
| LP-11 | Recovery must preserve environment boundaries and reapply revocations, privilege expirations, and delegation terminations effective after the backup before serving related resources. | Restore an old backup containing formerly valid rights; do not reopen revoked rights or expose production data to test subjects outside authorized decisions. |
| LP-12 | Every new permission-granting path or resource expansion must undergo effective-permission, risk, and evidence review before opening the relevant scope; exceptions have an owner, authority, and expiration date. | Inspect change records, deployment rights, and expired exceptions; do not use target configs or old approvals to legitimize new scope. |

LP-03 must match architectural commitments. If only user parameter-tampering resistance is proven, do not conclude all capabilities of a fully controlled worker are contained.

LP-06 requires isolating access permissions, not just giving secrets different names. If the same identity can read all names or the same execution environment exposes all secrets, scope is still not as narrow as described.

LP-10 must list which permissions and credentials are revoked. Ending a user session does not automatically invalidate all integration keys, jobs, or issued links. Those mechanisms need separate enforcement and verification paths.

## 9. Linking architecture to the threat model

### 9.1. Choosing limits by compromise scenario

| Scenario | Permission scope to examine | Focus controls | Limits of conclusion |
|---|---|---|---|
| User A knows resource ID B | Application permissions and tenant relationships | Server-side subject, action, object checks | Does not by itself prove safety when entire host is compromised |
| Worker credential exposure | All interfaces and resources accepting that identity | Narrow permissions, job scope, expiration, and revocation | Activity still within granted rights can still be abused |
| Worker process control | Data rights, in-memory data, secrets, and process call paths | Boundaries outside compromised domain, isolation, and data minimization | Checks solely inside the process itself are insufficient as an independent boundary |
| Deployment account abuse | Ability to alter code, configs, and runtime identities | Environment limits, change process, approvals, and evidence | Cannot look only at direct data-read rights of the account |
| Support account abuse | Queries, exports, role assumption, and flow-bypass tools | Task-based rights, expiration, minimal data, and audit | Hiding in UI does not stop other query or export paths |
| Deleting or mis-restoring copies | Create, read, delete, policy change, and key usage rights | Separation of duties, history protection, and drills | Having copies does not guarantee reading them back with right permissions |

Do not assume every actor simultaneously controls all layers, yet do not restrict actors unrealistically just to prove a design right. Document capabilities, initial permissions, and the scope of each conclusion.

### 9.2. Traceability chain example

```text
Asset: tenant-scoped inventory data and user administration permissions.
Actor: party obtaining reporting worker credentials.
Weak condition: worker holds broad read rights and a path to assume admin roles.
Consequence: escalation from one reporting task to data and permissions of another domain.
Requirements: LP-03, LP-04, LP-06, LP-08, LP-10.
Design: job binding, appropriate data rights, remove self-escalation paths,
        separate secrets, log events, and establish revocation mechanism.
Evidence: effective-permission check, out-of-scope test, escalation test,
          secret-retrieval path check, and revocation timing.
Residual part: assets and actions still legitimately granted for the task.
```

Reducing permissions does not eliminate all risk. An identity reading only the exact data needed for work can still be used to read for unauthorized purposes. If impact still exceeds limits, reduce data or scale, add execution conditions, detect, and contain by risk.

## 10. Verifying allowed permissions and mandatory denials

### 10.1. Task-based testing matrix

A mechanism that denies everything fails business objectives. Test both legitimate operations and out-of-task capabilities.

| Test subject | Allowed cases | Cases that must be denied per example design |
|---|---|---|
| Warehouse A user | Authorized operations on A's data | Swapping resource to B, editing role or tenant fields |
| Reporting worker | Reading dataset and writing exact assigned result | Editing inventory, granting roles, reading out-of-scope jobs, changing key policies |
| Notification service | Receiving messages and sending per task | Querying entire business store or reading worker secrets |
| Support user with temp session | Looking up exact approved fields and scope | Querying other tenants, bulk exporting, continuing after expiration |
| Schema change job | Making changes in right window and environment | Using that permission via runtime identity or operating out-of-scope environments |
| Audit writer app | Writing events from right source and scope | Editing or deleting history outside approved permissions |
| Test identity | Using test data and resources | Retrieving secrets, reading production data, or calling production roles |

Expectations must match committed boundaries. If a layer only filters output fields, returning the right field set does not prove the database account cannot read other fields. Verify permissions at the exact layer if claims include that layer.

### 10.2. Checking indirect privilege-creation paths

Beyond final action matrices, check abilities to:

- Add oneself to a group or edit role mappings.
- Create, alter, or read another subject's credentials.
- Assume another identity or pass a high-privilege identity to a new job.
- Change policies of resources, keys, stores, queues, or backups.
- Edit code or configurations of a broader-privileged component.
- Disable, edit, or delete evidence tracking permission usage.

This list is used to review and test within defined scope. Do not search only for permissions named "admin", because many combined capabilities can produce administrative impact without bearing that label.

### 10.3. Checking states, errors, and real configurations

Test newly granted permissions, expired permissions, revocation while queued or running, changed approval states, and concurrent requests. When the permission store or verification service fails, behavior must follow the contract without opening a default permission.

Verification should include permissions on the serving environment or a sufficiently representative environment, credential issuance, caches, legacy APIs, support tools, and recovery. Evidence must clearly state version, configuration, and limits.

A request returning an error might still have created a file, modified data, or opened a permission earlier. Thus, verify returned contents, stored state, and events—not just response codes.

## 11. Narrowing permissions in an existing system

### 11.1. Inventory and task reconciliation

Start from identities, credentials, direct and indirect permissions, resources, usage sites, and owners. Compare against tasks to find unjustified permissions or ones retained after changes.

Usage logs help identify actively used permissions, but are not the complete set of needed permissions. Periodic activities, error paths, and recovery may not appear during observation windows. Combine design understanding, operators, and testing of those flows.

An unused permission is a candidate for revocation, not by itself proof that revoking has no impact. Conversely, frequent use of a permission does not prove it must stay broad if design can narrow resources or data.

### 11.2. Controlled rollout of changes

Separate identities by task, grant target permission sets, test positive and negative flows, then remove remaining broad grants per plan. While old and new versions coexist, effective permissions may remain broad if old paths persist.

Define when old credentials are revoked, how running workers, caches, and support tools are handled. Marking a new role "least privilege" is incomplete if the subject still receives admin roles through another group.

If permission-denial errors occur, identify missing operations and scopes. Do not restore full rights by default. Grant narrow fixes, halt partial functions, or use an authorized, time-bound, evidenced temporary workaround.

### 11.3. Recovery and rollback preserving limits

Rollback plans must examine valid code, configurations, permissions, and credentials. Reverting to an older version might require broader permissions or fail to understand new scopes; assess that beforehand.

Restoring a backup can bring back formerly valid group memberships, policies, or tokens. Reapply revocation and expiration decisions before permitting related actions. Recovery identities must also have protected scope and grant sources.

Success is not merely the service restarting. Confirm functions work properly, data is in the right environment, current permissions are accurate, and no old paths automatically reopen.

## 12. Costs, trade-offs, and residual risks

Separating many identities and scopes can increase provisioning, observability, and recovery work. Centralized permission checks can add latency or availability dependencies. Short-lived rights need re-issuance mechanisms and a trusted time source per design.

Address trade-offs through architecture and requirements, such as consistent lifecycle management, task-based permission templates, bounded caches, change controls, and drills. Do not add broad permissions just to cut complexity while still claiming scope is limited.

Not every tenant requires dedicated infrastructure. Logic or physical boundaries can vary by impact, enforceability, and resources. Decisions must state which compromise model is contained, evidence, and remaining parts.

Least privilege also does not stop mistakes within permitted actions, already-read data, or collusion among subjects. It narrows capabilities and blast radius; requirements for business integrity, logging, detection, response, and recovery still must be selected per scenario.

## 13. Common mistakes

| Mistake | Why it is insufficient | Clarification |
|---|---|---|
| Fewer roles means fewer privileges | One broad role can contain every capability | Evaluate actions, resources, and effective permissions |
| Separate accounts means isolated | Accounts can read all secrets or hold full permissions together | Check actual permissions and execution boundaries |
| Read-only has low impact | Can read bulk data or info opening other paths | Limit dataset, fields, scale, and purpose |
| API filters tenants so all layers are safe | Compromised process can use broad lower-layer rights | State threat model and enforcement points holding limits |
| No direct permission means no capability | Can assume roles, alter policies, or edit privileged code | Trace permission chains and transition paths |
| Removing right from one policy means revoked | Groups, resource policies, or other credentials may still grant it | Re-check effective permissions and dependent points |
| Emergency rights need no constraints | Recovery path can become standing admin path | Define users, scope, expiration, protection, and reconciliation |
| Denial testing is enough | Can block business flows or leave side effects | Test positive, negative, state, and actual data |
| Unused in logs means safe to delete | Misses periodic tasks, errors, or recovery | Combine tasks, observation, and testing rare flows |

## 14. Required deliverables of a least privilege design

Teams need to deliver:

1. **List of subjects and tasks:** users, services, deployment, operations, integrations, and recovery.
2. **Permission matrix:** actions, resources, data, tenants, environments, time, and conditions.
3. **Execution boundaries:** layer holding each limit, trusted context sources, and potential bypass paths.
4. **Effective-permission analysis:** direct grants, inheritance, role assumption, credential creation, and indirect escalation.
5. **Lifecycle requirements:** provisioning, usage, modification, revocation, temporary privileges, and emergencies.
6. **Verification evidence:** in-task actions, out-of-task actions, state changes, failures, and recovery.
7. **Residual risk decisions:** protected scope, assumptions, exceptions, owners, and review triggers.

Least privilege architecture has value when actual permissions align with tasks and committed boundaries. When every permission connects to assets, risk scenarios, requirements, and evidence, teams can explain why it is needed, where it stops, and how to revoke it when usage conditions no longer hold.
