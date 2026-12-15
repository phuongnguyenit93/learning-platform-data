# Least privilege — Specifying the principle of least privilege

## 1. Least privilege must become concrete requirements

**Least privilege** requires each subject to hold only the permissions necessary to accomplish their assigned duty, on the right resources, under the right conditions, and for the required duration. The subject may be a user, administrator, service, background task, or deployment system.

In the **Authorization requirements** chapter, the goal does not stop at advice to “grant minimal permissions.” The specifier must identify which actions are permitted, which data may be accessed, who has authority to grant and revoke, when permissions expire, and evidence to verify those limits.

For example, an employee needs to edit expense records they created while the record is still in draft state. Granting `expense:update` across all company records is broader than needed. An appropriate requirement must restrict owner, tenant, state, and editable fields.

A verifiable specification:

> **LP-EXP-01:** Active users may only edit permitted content fields of expense records belonging to a tenant in which they are a member, created by themselves, and currently in `DRAFT` status. Requests to modify `tenant_id`, `owner_id`, approval status, or approval outcome must be rejected across all record-writing APIs.

Least privilege means enough to do legitimate work. If permissions are cut so tightly that users must share accounts, export data externally, or routinely ask admins to operate on their behalf, the design should be reviewed alongside the business workflow.

## 2. Distinguishing related principles

| Principle | Key question | Relationship to least privilege |
|---|---|---|
| Authentication | Who is the acting subject? | Verified identity still requires evaluating permissions per action |
| Deny by default | What happens if no matching grant rule exists? | Prevents new features or resources from opening automatically |
| Least privilege | Which permissions can be narrowed while still fulfilling the duty? | Bounds actions, resources, data, conditions, and duration |
| Separation of duties | Which responsibilities must not be held by the same person? | Adds constraints, e.g., creators cannot approve their own records |
| Complete mediation | Are all resource access paths checked? | Keeps permission limits effective across APIs, background tasks, and file downloads |
| Defense in depth | If one layer is bypassed, what limits remain? | Narrow service, database, and infrastructure permissions limit blast radius |

Hiding buttons in the UI clarifies UX but does not enforce authorization. Callers can still send requests directly. Also, being logged in, knowing a resource ID, or holding a role named “manager” is not sufficient evidence for every action.

## 3. Dimensions of a permission to analyze

A permission can be described by this set of components:

```text
Permission = subject + action + resource/scope + conditions + duration
             + obligations to enforce when allowed
```

| Component | Specification question | Example |
|---|---|---|
| Subject | Which user, service, or task is permitted? | Active member of tenant A |
| Action | Read, create, edit, approve, export, or grant? | `expense:approve`, distinct from `expense:read` |
| Resource | Single object, project, or entire tenant? | Records belonging to an assigned project |
| Data | Which rows and fields can be seen or edited? | Read amount while masking bank account details |
| Conditions | Which relationships, state, and risk level must hold? | Not the creator; record pending approval |
| Duration | Until when is the permission valid? | Support permission limited to 30 minutes |
| Environment | Development, staging, or production? | Staging deployment account cannot touch production |
| Delegation | May the subject create or pass permissions to others? | Admin may only grant approved tenant roles |
| Obligations | What else must happen after an allow decision? | Mask data fields and log approval event |

Merely reducing the number of roles does not necessarily reduce privilege. A single role with wildcards across all resources can be broader than many small, well-scoped roles. Row count in a permissions table is not an independent metric for least privilege.

### Evaluate effective permissions, not just direct grants

Effective permissions can come from direct roles, nested groups, ownership relationships, object ACLs, share permissions, delegation tokens, file download links, or a service acting on a user's behalf. Inventory all these paths when evaluating a subject.

Someone lacking export permission in the UI could still download all data if given a broad API key or allowed to call an unscoped reporting task. Specifications must cover those indirect paths.

## 4. From threat model to control objectives

The running example is a multi-company expense record management system. Each tenant has employees, approvers, and admins; the system has report export workers and operations support staff.

| Risk ID | Threat scenario | Least-privilege requirement direction |
|---|---|---|
| R-01 | User swaps IDs to read or edit someone else's record | Per-object and per-tenant checks on every operation |
| R-02 | Compromised account holds company-wide read or export permissions | Narrow read, export, and field scope to actual duty |
| R-03 | Creator self-approves a record using another role | Business constraints override additive role grants |
| R-04 | Worker holds an admin key allowing out-of-duty data edits | Dedicated service identity, narrow permissions, and scoped delegation |
| R-05 | User transferring departments retains old permissions | Assigned permission ownership, reviews, and event-driven revocation |
| R-06 | Tenant admin grants themselves platform admin permissions | Restrict re-delegation and separate administrative scopes |
| R-07 | Caches or tokens retain old permissions after revocation | Commit to convergence time across all enforcement points |
| R-08 | Background tasks or export files continue exposing data after permissions are lost | Check at execution time and when downloading results |
| R-09 | Policy service failure results in default allow | Specify error behavior and conditions for using cached data |
| R-10 | Backup restoration reactivates revoked permissions | Reconcile permission state before opening service |

Each requirement should have an ID, source risk, business owner, enforcement points, and acceptance criteria. Time thresholds or limits must have rationale; do not apply one set of numbers across every system without evaluation.

## 5. Building a permission matrix from duties

### 5.1. Start with business actions

Separate actions with different consequences: reading records, reading sensitive data, editing drafts, submitting for approval, approving, exporting reports, and managing permissions. Do not lump everything into `manage_expense` if protective distinctions need to be expressed.

The matrix below is an illustrative policy. Conditions in cells are mandatory parts of permissions, not optional notes.

| Subject or role | Read records | Edit and submit | Approve | Export data | Manage permissions |
|---|---|---|---|---|---|
| Employee | Own records within active tenant | Edit own drafts; submit when eligible | No | No bulk export permission | No |
| Approver | Records within assigned scope, with permitted fields | Does not edit content for creator | Assigned records, not self-created, within limit and right state | No automatic export permission | No |
| Tenant admin | No automatic right to read all business content | No | No automatic approval right | No automatic export right | Grant or revoke delegated roles within tenant |
| Report worker | Data matching an authorized export task | No | No | Generate results within valid task scope | No |
| Operations support | Metadata and masked data within granted support scope | No | No | No | No |

One person may hold multiple roles, yet configuration admin roles do not automatically create business permissions. If business needs require an admin to also view records, grant a separate scoped read permission with its own rationale.

### 5.2. Constraints are not bypassed by adding roles

Suppose someone is both an employee and an approver. They can submit their own records and approve assigned records of others. That does not permit self-approval.

> **LP-SOD-01:** Every record-approval path must reject when the approving subject is the record's creator, even if the subject simultaneously holds employee, approver, and tenant admin roles. Normal approval flows have no parameter allowing this constraint to be bypassed.

In the sample profile, permission decisions evaluate mandatory conditions first, then look for a matching grant. No matching grant means deny. This is the product's chosen semantics; other policy systems may have different combination rules that must be stated explicitly.

```text
decide(subject, action, resource, context):
    require trusted identity and current account state
    reject if tenant membership or a mandatory constraint fails
    find applicable grants for this action and resource scope
    reject if no grant satisfies all required conditions
    return permit together with mandatory field filters and audit obligations
```

The enforcement component must perform accompanying obligations. If it cannot mask sensitive fields as required, it must not ignore the obligation and return all data.

### 5.3. Choosing appropriate models

RBAC suits grouping permissions by business roles. ABAC can evaluate tenant, record state, classification level, or time conditions. Relationship models can express ownership, project membership, and approval assignments.

A product can combine these approaches: roles indicate capability to approve, relationships indicate whose records can be approved, attributes check state and limits. There is no need to create a new role for every combination of user, record, and state.

## 6. Structure of a verifiable requirement

Saying “only authorized users may read” fails to specify what that permission is. State the action, resource, conditions, check timing, and denial behavior.

| ID | Sample requirement | Enforcement points and acceptance approach |
|---|---|---|
| LP-OBJ-01 | Record read API must check caller's tenant and object scope on the server | Swapping ID to another user's or another tenant's record returns no content |
| LP-FIELD-01 | Draft edit permission allows only defined content fields; protected fields cannot be written via payload | Try submitting `owner_id`, `tenant_id`, `approved_by`, and approval status |
| LP-EXP-02 | Read permission does not imply bulk export permission; export requires a dedicated action grant and separate data scope | Users with only read permission cannot call the report generation API |
| LP-GRANT-01 | Admins may only grant roles from the delegated catalog, for the right tenant and valid targets | Cannot grant platform roles or out-of-scope delegation rights |
| LP-REV-01 | After revocation commits at T0, new requests starting at or after T0 + 60 seconds must be rejected at all in-scope enforcement points | Measure across regions, APIs, and caches holding old permissions |
| LP-FAIL-01 | Missing mandatory data or inability to determine permission must not execute the protected operation | Simulate permission store failure, missing attributes, and timeouts |

The 60-second limit is an illustrative decision, not a universal threshold. Account for synchronization latency, caches, tokens, and service call paths. Setting a TTL on a single cache does not prove the entire system meets the contract.

## 7. Enforcing across APIs, data, and background tasks

### 7.1. Checking where resources are controlled

A gateway can block coarse actions, while the service holding the data usually has full context to check objects, relationships, and state. UI or gateway checks do not replace those checks.

```mermaid
flowchart LR
    U[User or service] --> A[Request-receiving API]
    A --> C[Obtain trusted identity and context]
    C --> P[Evaluate permissions and constraints]
    P -->|Deny or indeterminate| D[Do not read or write protected data]
    P -->|Allow with obligations| E[Enforce scope and filters]
    E --> R[Data store or task]
    E --> L[Log required events]
```

Client-sent `tenant_id`, `user_id`, roles, and admin flags are not automatically trusted data. Requested tenants must be verified against actual membership and resources. When obtaining owner or state from the database, use authoritative data rather than trusting copies in the request.

### 7.2. Lists, search, and data fields

Object permissions must also apply to lists, searches, statistics, autocomplete, and export content. Never fetch all records and merely hide a few lines in the UI.

Query requirements must restrict data to the permitted scope before returning results and computing related outputs. Record totals, search facets, or error messages can also expose the existence of out-of-scope data. Define which information is permitted to be disclosed.

For writes, object edit permission does not mean editing every field. Require an allowed input field list and dedicated state-transition checks. For reads, define returned fields, masking levels, and conditions for full viewing.

### 7.3. Bulk operations

An endpoint receiving multiple IDs must check every object. In the example, the bulk approval API uses all-or-nothing semantics: if any record lacks permission or eligibility, the entire command must record no changes.

Checks and updates must maintain consistency under concurrent state changes. Never check permissions on only the first ID and apply them to the whole list. If a product chooses partial results, the API contract must specify per-item outcomes and reveal no details about objects the caller is not permitted to know.

### 7.4. Background tasks and report exports

Permissions checked at task creation are insufficient if the worker runs many minutes later. Re-check at execution time, restrict task data, and check current permissions when the user downloads results.

In the sample profile, task scope is the intersection of the valid scope requested at creation and the scope currently still permitted at runtime. A user granted additional permissions afterward does not cause an old task to expand automatically to new data. If permissions are revoked, the task must not continue reading or exporting using lost permissions.

Output files must live in private storage. The download endpoint must verify tenant, subject, current permissions, and task state. If bearer download links are used, link expiration and revocation must align with the revocation contract; do not let a multi-hour link bypass a 60-second limit committed for that data.

Revocation cannot retrieve data a user already validly downloaded earlier. Commitment scope must distinguish new requests, running jobs, and data already transferred out of the system.

## 8. Service identities and delegated permissions

### 8.1. Each workload has its own scope

A report export worker needs to read data within task scope and write output files; it does not need to approve records, grant roles, or manage identity configurations. A notification service does not need permission to read the entire business database.

> **LP-SVC-01:** Every production workload must have its own identity and permission set managed strictly by duty. Report worker credentials must not be able to call approval APIs, grant APIs, or read unrelated secret stores. Business data read permissions must be subject to tenant and task-scope limits.

Having a separate identity aids accountability, yet is insufficient if every identity receives the same broad permissions. Verify actual permissions, including access to databases, file stores, queues, and secret managers.

### 8.2. Preventing over-privileged services from performing unauthorized acts on behalf of others

A service may have technical permissions to read across many tenants to serve requests. If it processes any `resource_id` sent by a caller without checking the initiator's permissions, an attacker can borrow the service's permissions to bypass controls. This confusion of authority is commonly called a confused deputy.

For on-behalf-of-user operations, specifications must constrain both workload identity and initiator delegation scope. Service permissions and user permissions must not add together into a broader set.

```text
Permit on-behalf-of task when:
  workload is permitted to perform the task type
  AND valid delegation evidence exists for the exact workload and purpose
  AND initiator still holds permission on the resource within task scope
  AND business constraints and expiration remain valid
```

Delegation context requires a trusted source bound to recipient, purpose, scope, and expiration. Never trust an `X-User-Id` header from the Internet or an `is_admin` field in a message. If the system has user-independent tasks, declare them as distinct service permissions with owners and purposes rather than impersonating a high-privilege user.

## 9. Administrative permissions, re-delegation, and temporary access

### 9.1. Holding a permission to use does not imply authority to grant

Someone permitted to read reports is not automatically allowed to grant that read permission to others. Conversely, a role manager may be allowed to grant certain roles they do not themselves use for business duties. Grant authority requires its own contract.

> **LP-DELEGATE-01:** Permission-granting APIs must verify grantor, recipient, tenant, grantable role catalog, maximum scope, and expiration. The API must not allow tenant admins to create platform permissions, alter policies constraining their own permissions, or re-delegate beyond authorized scope.

Specifications must also protect indirect paths: editing groups, modifying policies, creating API keys, configuring service accounts, or changing resource owners. Someone forbidden from granting roles directly who can still edit the membership table can achieve the same result.

### 9.2. Just-in-time access and automatic expiration

For rare administrative operations, on-demand elevated permissions—often called just-in-time access—can be used. Sample profile choices:

| Condition | Illustrative decision |
|---|---|
| Scope | One tenant, one resource group, or one described task |
| Duration | Maximum 30 minutes, measured by server time |
| Evidence | Appropriate re-authentication, justification, and work ticket ID |
| Approval | An authorized person different from requester when policy requires two-person control |
| Termination | On expiration or revocation, permission becomes unusable even if browser tab remains open |
| Auditing | Log request, approval, usage, and termination |

Thirty minutes is an illustrative value to choose per task. Do not grant full production permissions for days just because actual work takes a few minutes.

Expiration must be checked at the decision point. A nightly cleanup job is insufficient to enforce a 30-minute limit if every API still accepts expired permission records.

### 9.3. Emergency access and exceptions

Emergency access must be designed upfront: who may use it, which permissions it carries, duration, alerting, and review process. In the example, emergency permissions have a 15-minute max duration, alert on every activation, and are reviewed within 24 hours. This is a product choice, not a threshold for every organization.

Exceptions must have an owner, reason, resource, action, accepted risk, compensating controls, approver, and expiration date. Never use a permanent `super_admin=true` flag to handle all exceptions. An operational emergency path also does not automatically bypass business constraints like forbidding self-approval in normal flows.

## 10. Permission lifecycle and revocation in distributed systems

### 10.1. Granting, modifying, and reviewing

Permissions need provisioning sources and business owners. Events like team transfers, duty changes, project completion, offboarding, or suspension must trigger re-evaluation of corresponding permissions.

Do not merely add new permissions when a user changes roles. Identify which permissions from the old role must end. Unused permissions can signal a review need, though they do not automatically prove a permission is unnecessary; some valid tasks are infrequent.

Governance profiles may require reviewing sensitive permissions every 90 days and terminating all time-bound grants at expiration. Each review requires an owner decision, evidence, and remediation of items lacking business justification.

### 10.2. Caches, tokens, and convergence time

Tokens holding old roles or unexpired decision caches can retain permissions after the permission record was revoked. The system must select an appropriate mechanism: reading current state, comparing permission versions, invalidating caches, or using sufficiently short-lived credentials paired with extra controls.

Cache keys must cover factors affecting decisions such as subject, tenant, action, resource scope, and policy or permission version. If decisions depend on record state, handle that data properly; never reuse an allow decision after the record changes state.

Do not cache only allow results: caching denials can also delay new permissions and impact business operations. Describe both with corresponding safety and usability requirements.

> **LP-CACHE-01:** Caches or tokens carrying permissions must not cause revocation times to exceed LP-REV-01. Inability to confirm state under specified conditions must lead to denial or retry request, never extending old permissions indefinitely.

### 10.3. Permissions changing between check and write

An operation can pass checks while the user still has permission yet write data after roles or record state changed. Clarify semantics for in-flight operations, not just new requests.

In the sample profile, approving records and granting permissions are sensitive operations. Checking state, business conditions, and permission version must be consistent with the write. Implementation can use transactions with control records in the same data source or an equivalent coordination mechanism with a clear decision point.

Merely calling a permission-check API followed by an independent update API does not create atomicity. Distributed architectures must explain how intervening changes are detected or what guarantee bounds are achievable. Never promise “revocation takes immediate effect for all in-flight operations” without a matching mechanism.

### 10.4. Data restoration

Restoring old backups can reactivate revoked roles or suspended accounts. Restoration procedures must reconcile revocation history, account status, and policy version before opening access. Temporary permissions must not restart their clocks just because data was restored.

## 11. Least privilege in databases and infrastructure

Application permissions and workload permissions must complement each other. Even a strict API check leaves a large blast radius if a compromised process has admin rights over the whole database and can read all secrets.

| Component | Illustrative narrowing requirement |
|---|---|
| Application database connection | Only necessary operations on needed schemas, tables, or views; never default to database owner or admin |
| Migration jobs | Separate identity used in deployment windows; do not run the regular application with schema-altering privileges |
| File storage | Restrict buckets or prefixes by duty; do not grant read/write/delete on all data merely to generate reports |
| Secret management system | Read only secrets for that exact workload and environment; disallow listing and reading the entire store |
| Deployment pipeline | Separate environments and restrict authority to create or alter service identities |
| Processes and containers | OS permissions, mounts, network capabilities, and privileges tailored to the job |

Tenant isolation in application code does not replace infrastructure data protection layers. When using row-level or schema-level controls, check whether the executing role can bypass them and how trusted tenant context is passed.

Restricting infrastructure permissions does not eliminate business authorization requirements. A service may be permitted to read a table while every request must still be restricted per user and resource.

## 12. Logging and metrics to prove permissions are controlled

### 12.1. Log useful events without copying sensitive data

Decision and permission-change events should include correlation ID, subject, tenant, action, resource ID per data policy, outcome, categorized reason, policy version, and relevant permission sources. Do not log tokens, secrets, or entire record contents merely to prove permissions were checked.

Granting permissions, temporary elevation, and sensitive approvals need durable trails tied to actual outcomes. Events can be written in the same transaction or via an equivalent recoverable mechanism. If mandatory audit requirements are not met, the system must not silently execute the action and drop the trail.

Public denial errors must follow resource disclosure policy. For instance, use the same response style for nonexistent resources and resources the caller may not know about, while internal logs distinguish them for investigation. Never let error messages disclose tenant names or owners of unauthorized records.

### 12.2. Metrics must tie to a contract

| Sample metric or target | Interpretation and measurement |
|---|---|
| 100% of protected APIs have declared actions and enforcement points | Reconcile endpoint, task, download path catalogs and tests; an annotation alone does not prove proper enforcement |
| Zero production wildcard permissions outside valid approved exceptions | Inventory effective permissions, including nested groups, service identities, and re-delegation |
| 100% of temporary permissions have enforced expiration times | Test requests at and after expiration across all regions |
| Revocation within at most 60 seconds per LP-REV-01 | Measure from commit to rejection of new requests at each enforcement point |
| 100% of due sensitive permissions reviewed per chosen cycle | Verify decision evidence and remediation actions, not just reminder emails |

Percentages require clear denominators. A report claiming “100% permission coverage” without a complete catalog will miss legacy APIs, background jobs, or direct download URLs.

## 13. Traceability matrix and acceptance criteria

| Risk | Requirements or control group | Enforcement point | Acceptance evidence |
|---|---|---|---|
| R-01: out-of-scope object access | LP-EXP-01, LP-OBJ-01, LP-FIELD-01 | APIs and data queries | Swapping subject, ID, tenant, and write fields still cannot bypass permissions |
| R-02: overly broad reads or exports | LP-EXP-02 and field scope | Read, search, and report APIs | Read permission cannot create export jobs; results contain only permitted rows and fields |
| R-03: self-approval | LP-SOD-01 | Approval service and all call paths | Multi-role users still cannot approve own records |
| R-04: confused deputy / service permission abuse | LP-SVC-01 and delegation constraints | Workers, internal APIs, and data stores | Workloads cannot call other functions; messages spoofing subjects are rejected |
| R-05: lingering permissions | Lifecycle, expiration, and reviews | Permission store and HR/project workflows | Role transfer or expiration leads to ending corresponding permissions |
| R-06: privilege self-escalation | LP-GRANT-01, LP-DELEGATE-01 | Role, group, and policy APIs | Tenant admins cannot grant platform permissions or widen their own grant scope |
| R-07: stale cached permissions | LP-REV-01, LP-CACHE-01 | All verifiers and caches | Measure revocation while caches and tokens still hold old permissions |
| R-08: lingering tasks and files | Execution-time and download-time checks | Queues, workers, and download endpoints | Revocation after queuing or file generation still blocks new access per contract |
| R-09: allow on error | LP-FAIL-01 | Policy service and enforcement points | Timeouts, missing attributes, and failed obligations never open permissions |
| R-10: permissions resurrecting on restore | Revocation state reconciliation | Restoration workflow | Old permissions do not work after restoring backups prior to revocation |

### Behavioral test scenarios

```gherkin
Scenario: Edit only own draft
  Given users A and B are members of the same tenant
  And each has a DRAFT record
  When A edits permitted content on B's record
  Then the request is denied
  And B's record data remains unchanged

Scenario: Cannot change owner via payload
  Given A has permission to edit their own draft record
  When A sends a payload containing B's owner_id or another tenant_id
  Then protected field changes are rejected
  And current ownership and tenant remain unchanged

Scenario: Adding roles does not allow self-approval
  Given A is both the creator and holds the approver role
  And A's record is pending approval
  When A requests to approve that record
  Then the request is denied due to the self-approval constraint

Scenario: Worker permissions do not exceed task scope
  Given a worker receives a task only to export permitted records of tenant A
  When the task attempts to read tenant B data or call role-grant APIs
  Then out-of-scope operations are rejected
  And no tenant B data appears in the output file

Scenario: Revocation takes effect despite caches
  Given permissions are cached across all regions
  When permission revocation commits at T0
  Then new requests starting at or after T0 + 60 seconds are denied
  And tokens containing the old role do not turn decisions into allow

Scenario: Temporary permission expires even if session stays open
  Given an administrative permission has expires_at equal to E
  When the user submits an operation requiring that permission at time E
  Then the operation is denied
  And without waiting for the user to close tabs or cleanup jobs to run

Scenario: Revocation after report generation
  Given a private report file was validly generated
  When the user's download permission is revoked and the convergence window passes
  Then new download requests are denied
  And knowing the file ID does not allow direct access
```

Test matrices need allowed cases to prove business functions still work, plus denied cases to prove boundaries. Vary each dimension: subject, tenant, resource, state, data field, and time. Especially test concurrent events, rarely used APIs, bulk operations, and new policy versions lacking matching rules.

## 14. Common specification mistakes

| Phrasing or decision | Problem | How to clarify |
|---|---|---|
| “Only admin can do it” | Unclear which admin, which tenant, and which actions | Define specific permissions along with scope and conditions |
| “Anyone with read permission can export” | Bulk export differs in scale and risk from reading individual records | Separate export action and data scope |
| “Having the role is enough” | Ignores ownership, state, and separation of duties | Combine roles with relationships and business constraints |
| “Use one shared service account for convenience” | Hard to narrow, revoke, and assign accountability | Separate identities by workload and duty |
| “Already checked on screen” | Clients can call APIs directly | Enforce on server and where resources live |
| “Deleting the role removes permission immediately” | Caches, tokens, and background jobs may retain old permissions | Define convergence time and check all access paths |
| “Putting an expiration date in a table is enough” | APIs might not check that timestamp | Enforce expiration at decision points |
| “Holders of a permission can grant it” | Using and re-delegating permissions serve different purposes | Maintain separate grantable catalogs and scopes |
| “Temporarily allow when policy fails” | Dependency outage becomes an authorization bypass | Specify deny or retry under approved conditions |

## 15. Outputs needed before implementation

A complete least-privilege specification must provide catalogs of subjects, actions, and resources; a permission matrix with conditions; non-bypassable constraints; and the lifecycle for granting, changing, expiring, and revoking permissions. Indirect paths via services, background tasks, exports, and infrastructure must also have clear scopes.

Developers need to know where each limit is enforced and how to handle insufficient decision data. Testers need matrices of allow cases, deny cases, and revocation measurements. Operations need to inventory effective permissions, control exceptions, and restore systems without reactivating old permissions.

The desired result is that every permission answers: who gets it, to do what, on which slice of data, for how long, who is accountable, and what evidence proves the permission stays within those bounds.
