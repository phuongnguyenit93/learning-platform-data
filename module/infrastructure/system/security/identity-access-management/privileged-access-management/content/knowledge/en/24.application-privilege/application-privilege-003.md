# Privileged function

## Lesson objectives

In the Application privilege chapter of the Privileged Access Management (PAM) module, a **privileged function** is an application function that can create sensitive impact or use permissions beyond normal operations. Examples include granting administrative permissions, changing trust relationships, exporting data at scale, disabling a protective mechanism, or controlling service account credentials.

Controlling login accounts is insufficient to control these functions. Users can log in with valid accounts yet invoke an operation outside their authority. Conversely, an API running under a service account with broad technical permissions can be abused to execute requests the caller is not permitted to perform.

After this lesson, you will be able to:

- Identify privileged functions by actual impact rather than screen names.
- Model caller, action, resource, scope, and conditions.
- Design server-side authorization checks and execution-time checks.
- Bind JIT, operation limits, approvals, and evidence to a specific request.
- Handle API call paths, background tasks, retries, and execution errors.
- Build test cases for allow, deny, and out-of-scope scenarios.

This lesson uses examples and pseudocode to explain design. Function names, attributes, and policies are not APIs or configurations of a specific product.

## 1. What is a privileged function?

A function is considered privileged when misuse can significantly alter access permissions, protective posture, sensitive data, or system operability.

Examples:

| Function | Impact needing control |
|---|---|
| Grant administrative role | Creates the ability to perform subsequent privileged actions |
| Modify access policy | Expands or narrows permissions on resources |
| Export data across many users or tenants | Increases the scope of data aggregated and sent outside |
| Change credential issuance destination | Transfers ability to receive or use secrets to another principal |
| Disable auditing or alerts | Reduces detection and investigation capability |
| Run maintenance tasks on production | Changes system state with a large blast radius |
| Use support feature under another's identity | Creates actions that may be misattributed as to origin |
| Modify identity configuration or trust relationships | Changes who can authenticate or receive permissions |

Not every privileged function carries the name "admin." An "Export all" button, a support API, or a data-repair job can also be privileged even when located in an ordinary application.

### 1.1. Privilege is determined by impact and scope

The same type of operation can carry different sensitivity levels:

- Viewing a user's own report differs from viewing an organization-wide report.
- Updating personal preferences differs from updating system-wide authentication configuration.
- Re-running a test job differs from re-running a task that modifies production.
- Locking a single account within authority differs from disabling the entire login mechanism.

Therefore, do not ask only "is this a write operation?" Ask who it affects, which resources, at what scale, and whether it opens additional access capabilities.

### 1.2. Privileged function does not equate to internal endpoint

An endpoint on an internal network still requires authorization checks. A function hidden from the UI is not yet protected if callers can send requests directly.

Similarly, requiring users to go through a PAM portal or obtain an administrative session does not replace the application's own permission checks. The application must verify which functions that session is allowed to perform on which resources.

## 2. Distinguishing privileged accounts, permissions, and privileged functions

These three concepts are related but not identical.

| Concept | Question answered | Example |
|---|---|---|
| Account or identity | Who is acting? | Operator, service account |
| Permission | Which action is permitted? | Permitted to propose role changes within a scope |
| Privileged function | Which sensitive business operation does the app perform? | Assigning a role to a target account |

Someone with an operations role is not necessarily allowed to run every function across every tenant. An application service account with database write permissions does not mean every user calling the application may ask it to write arbitrarily.

### 2.1. The backend's technical permission is not the caller's authority

Suppose the backend has permission to update the role-assignment table. The API receives a role-assignment request from a user.

If the backend only checks that it can write to the database and proceeds, it skips the critical question: is the caller allowed to grant that role to that target?

The backend is acting on behalf of another principal. It must verify the caller's authority before using its own technical permissions.

### 2.2. Separating initial identity and execution identity

A privileged flow may involve:

- Original requester.
- Approver.
- Executing workload or service.
- Technical account at the target system.

Evidence must preserve the relationships among these identities. If every event only logs "service-admin updated," investigations will not know who requested, who approved, and how far that person was permitted to go.

Do not forge logs to make backend actions appear as direct user actions. Clearly record that the action was performed by the service, on behalf of which requester, through which decision and workflow.

## 3. Inventorying privileged functions

To control them, you must know where the functions exist. The inventory must cover both UI and non-UI call paths:

- Admin pages and support functions.
- Public APIs, internal APIs, and integration APIs.
- Scheduled tasks and queues.
- Command-line tools or operational scripts.
- Import, replay, fix, and recovery flows.
- Functions that manage the application's own permissions.

### 3.1. Information to record

For each function, describe:

1. Action name and purpose.
2. Which principals may request it.
3. Affected resources and scope.
4. Execution identity at the target system.
5. Authorization conditions and business constraints.
6. Enhanced authentication, approval, or JIT requirements where applicable.
7. Evidence before, during, and after execution.
8. Behavior on denial, error, or partial execution.
9. Owner accountable for the function.
10. Equivalent call paths that must be controlled together.

### 3.2. Example description of a function

~~~yaml
privileged_function:
  id: role-assignment.change
  purpose: Change an account role within an approved scope
  application_owner: identity-operations
  request_channels:
    - admin-ui
    - administrative-api
  resources:
    - target-account
    - target-role
    - tenant
  controls:
    server_side_authorization: required
    trusted_resource_lookup: required
    prevent_out_of_scope_assignment: required
    approval: Per policy for the action and risk level
    durable_audit: required
  execution:
    service_identity: role-management-service
    outcome_tracking: required
~~~

This is a document describing control intent, not a policy enforced by a server. Every requirement in it must be mapped to an actual mechanism and have a way to be verified.

## 4. Modeling an authorization decision

A decision should evaluate at least the following components:

> Principal + action + resource + scope + current conditions.

Example:

- Principal: authenticated operator.
- Action: assign approved role.
- Resource: target account and target role.
- Scope: tenant the operator is assigned to manage.
- Conditions: permission is active, approval matches request, and separation-of-duties rules are not violated.

### 4.1. Authorization at the function level and object level

Two types of checks usually need to coexist:

**Function level:** is the caller allowed to use the role-assignment operation?

**Object level:** is the caller allowed to assign this specific role to this specific account in this specific tenant?

Checking only the function level easily creates out-of-scope flaws. For example, an operator is allowed to assign roles in tenant A, but swaps the target account ID to affect tenant B.

The server must retrieve resource information from a trusted source and verify scope relationships. Do not trust that a tenant field in the request proves the object belongs to that tenant.

### 4.2. RBAC, ABAC, and business rules

Roles can determine the group of functions allowed. Attributes can restrict by environment, tenant, resource state, or session. Business rules control unacceptable combinations.

Examples:

- Role permits access to permission management functions.
- Attributes restrict the operator to the assigned tenant.
- Rule blocks self-granting roles higher than permitted scope.
- Sensitive changes require an independent approver.
- JIT permissions must still be valid at the time checking is required.

There is no single model that fits every application. What must be ensured is that conditions are clear, enforced server-side, and cannot be altered by callers to open permissions.

### 4.3. Strong authentication does not replace permissions

Enhanced authentication can reduce the risk of a session being used unauthorized. It does not by itself allow a user to execute a function outside their authority.

Someone who passes an additional authentication step may still be denied because the resource is out of scope, the role is not allowed to be granted, or the approval does not match.

## 5. Placing control points on the server side

The UI can hide or disable buttons to guide experience. Security decisions must reside in the component with control over the actual action.

~~~mermaid
flowchart TD
    A[Request from UI, API, or task] --> B[Authenticate and identify principal]
    B --> C[Load resource from trusted source]
    C --> D[Check permissions and constraints]
    D --> E{Eligible?}
    E -->|No| F[Deny and record appropriate event]
    E -->|Yes| G[Check approval and current state]
    G --> H[Execute via privileged service]
    H --> I[Record outcome and evidence]
~~~

The diagram shows logical responsibilities. In actual implementation, some steps need to reside within a transaction or be orchestrated via a workflow to avoid divergence between checking and execution.

### 5.1. Every entry point must pass through equivalent controls

If the UI checks permissions but the API does not, users can bypass the UI. If the main API checks but the task-retry endpoint does not, the risk remains.

Logic can be consolidated into a service layer or shared policy enforcement point. However, "shared middleware" does not prove every action is protected: direct call paths, legacy API versions, and background tasks still need checking.

### 5.2. Deny by default when grounds are insufficient

A privileged function should not be permitted merely because the policy service fails, attributes are missing, or approval state cannot be read.

Behavior must be explicitly designed. If required conditions cannot be confirmed, the request must stop rather than deriving permission from a broad default.

For emergency operational needs, use pre-authorized exception or break-glass workflows with scope, duration, and evidence. Do not turn a control-system outage into automatic administrative permission.

### 5.3. Caller-submitted data is not proof of authority

Fields such as current role, tenant, approval status, or an "isAdmin" flag cannot be trusted merely because they appear in the request.

The server must determine the trusted source for each attribute. Session identity may come from a verified authentication mechanism; resource state from an authoritative datastore; approvals from a controlled workflow.

A user-entered justification is useful to explain a request, but does not by itself create authority to execute.

## 6. Approvals must bind to the exact action

Approval is useful when it binds a specific decision. A ticket marked "approved" without identifying the target and change is too weak.

Information to link may include:

- Requester and approver.
- Action type.
- Resource and tenant.
- Change content.
- Relevant version or state.
- Validity duration.
- Usage count rules.
- Revocation or cancellation conditions.

### 6.1. Disallow altering payload after approval

Suppose a request is approved to grant a restricted operations role to account A. If the caller can change the payload to an administrative role or account B while keeping the same approval ID, the approval loses meaning.

The system must verify executed content matches approved content. Immutable request records and version references, or an appropriately designed equivalent binding mechanism, can be used.

If using content fingerprints, data representation and bound fields must be handled consistently. Simply generating a hash string does not by itself resolve omitted fields or differing payload interpretations.

### 6.2. Separation of duties must be checked on the server

If policy requires the approver to be independent of the requester, the system must verify this from trusted identities.

Do not rely solely on the UI hiding the "Approve" button from the requester. Approval APIs, automated tasks, and replay paths must also preserve corresponding constraints.

One person having multiple accounts can also affect the meaning of separation of duties. The control model must determine the identity level used, rather than merely comparing two account-name strings when that does not meet organizational requirements.

### 6.3. Approval does not replace current-state checks

Between approval and execution, the resource may change tenants, the role may change contents, or JIT permissions may expire.

Therefore, current conditions required by policy must be re-checked. An old decision should not be reused indefinitely for a new state.

## 7. Controlling the gap between check and execution

A subtle flaw occurs when checks are valid initially, but state changes before the change is written.

Example:

1. Backend reads target account belonging to tenant A.
2. Backend confirms caller manages tenant A.
3. A concurrent change moves the object to another scope.
4. Backend proceeds with the update without detecting the changed state.

Consistency must be designed appropriately for the datastore and processing flow. Version checks, conditional operations, or transactions can be used according to platform capabilities.

### 7.1. Re-check constraints right at the point of change

For changes in the same datastore, critical constraints should be confirmed consistently with the update operation.

If state no longer matches the checked or approved version, stop and require re-evaluation. Do not automatically carry an approval for an old state forward to a new state.

Not all attributes reside within one transaction. If a decision depends on another service, clearly define timeouts, consistency levels, and residual risks instead of claiming the entire flow is atomic.

### 7.2. Pseudocode for a role-assignment function

The snippet below describes responsibilities; it is not complete implementation code:

~~~text
function changeRole(request, authenticatedContext):
    actor = resolveTrustedActor(authenticatedContext)
    intent = parseAndValidateRequest(request)

    requirePermission(
        actor,
        action = "role-assignment.change",
        requestedScope = intent.scope
    )

    approval = loadTrustedApproval(intent.approvalId)

    beginConsistentChange:
        target = loadCurrentTargetForChange(intent.targetId)
        role = loadCurrentRoleDefinition(intent.roleId)

        requireSameAuthorizedScope(actor, target, role)
        requireBusinessRules(actor, target, role)
        requireCurrentPrivilegeConditions(actor)

        requireApprovalMatches(
            approval,
            actor,
            target,
            role,
            intent.expectedVersion
        )

        requireApprovalNotExpiredOrRevoked(approval)
        requireRequestNotReplacedByAnotherPayload(intent)
        requireTargetVersion(target, intent.expectedVersion)

        result = applyRoleAssignment(target, role)
        recordApprovalUseAccordingToPolicy(approval, intent)
        persistChangeEvidence(actor, intent, result)
        commitConsistentChange

    returnSafeResult(result)
~~~

In a concrete system, error management, retries, idempotency, resource limits, and data protection must be added. If the action resides in an external system, it cannot be assumed that external operations roll back merely because a local transaction fails.

## 8. Idempotency, retries, and partial execution

Users may click again when they see no response. Clients may retry after timeouts. Queues may redeliver messages. Privileged functions must define how these calls are handled.

### 8.1. An idempotency key must bind to the exact request

The same key should not be treated as sufficient to pass a different payload through.

The system must define the key's scope, such as by principal, tenant, action type, and bound content. If an old key is used with different content, reject or handle according to explicit rules.

Old results must also not be returned to a caller lacking permission to view them. Duplicate-execution prevention does not replace authorization for response data.

### 8.2. When the operation occurred but the response was lost

Suppose the target system accepted the change, but the backend lost connection before saving the result.

Do not automatically record "FAILED" as if certainly no impact occurred, and then blindly retry. There must be a status representing unknown outcome, correlation references, and a reconciliation step.

If the target API supports idempotency or outcome lookup by request ID, those mechanisms can be used. Otherwise, the workflow must have a way to verify state and handle manually when needed.

### 8.3. Auditing must distinguish intent from outcome

A "requested execution" event does not prove the change succeeded. Statuses may be needed:

- Requested.
- Authorized or denied.
- Approved if required by workflow.
- Execution started.
- Succeeded.
- Failed before impact.
- Partially completed.
- Outcome unknown, reconciliation needed.
- Compensated or remediated when follow-up handling occurs.

Status names depend on the system, but their meanings must be clear. Do not collapse all connection errors into a single definitive business conclusion.

## 9. Privileged functions running via background tasks

A function requested via the UI may execute several minutes later in a worker. If checked only at enqueue time, conditions may have changed by the time the job runs.

Determine what policy requires re-checking at execution time:

- Whether the requester's permissions are still active.
- Whether the approval is still valid and matches the content.
- Whether the resource still belongs to the approved scope.
- Whether the function was canceled or moved to a disallowed state.
- Whether JIT permissions must still be active at execution time.
- Whether the execution service has exact least privilege for the task.

If the design uses an issued authorization, clearly define its scope, duration, revocation conditions, and the effect of changes to the requester's permissions. Do not implicitly treat authorization as permanent.

### 9.1. Queue messages do not self-create authority

A message stating "approved=true" is only trustworthy if its origin, content, and relationship to the approval record are appropriately protected.

Workers should not execute arbitrary payloads merely because they arrive from an internal queue. They must verify context and required constraints, and disallow payloads from arbitrarily choosing a more privileged execution account.

### 9.2. Preserve trace of the original requester

The job record must link to the original request, actor, approval decision, and target resource. The execution service is still recorded as the technical executor.

Do not place user credentials or long-lived privileged tokens inside messages merely to preserve context. Traceability data and authorization mechanisms must be designed separately.

## 10. Combining with PAM, JIT, and operation limits

PAM can support credential management, session control, or on-demand privilege elevation. Applications still need to model permissions for each function.

### 10.1. JIT limits time, not automatically actions

Someone granted a temporary role may still hold overly broad permissions during its active window. Combine:

- Which functions are allowed.
- Which resources are in scope.
- Which authentication or approval conditions must be satisfied.
- When permissions start and end.
- How already-initiated sessions or jobs are handled.

Role expiration does not always mean every issued token, session, or job is immediately stopped. Behavior must be verified against actual mechanisms.

### 10.2. Restrict functions instead of opening a full shell

If the need is "restart a designated service," consider providing that exact operation via a controlled interface instead of granting a machine-wide administrative session by default.

However, a wrapper with only a few buttons is not necessarily a real limit. If callers can alter command paths, scripts, dangerous parameters, or execution configuration, permissions can expand beyond intent.

Protect function definitions, code sources, parameters, and backend technical accounts. Operation limits are only meaningful when other impact paths are also examined.

### 10.3. Break-glass is an accountable flow

In emergencies, a special handling path may be needed. That flow must be pre-defined in authority, scope, duration, and post-review.

Do not use a client-sent flag to bypass all authorization. Nor should emergency permissions be retained as standing permissions after the situation has ended.

## 11. Evidence and monitoring

For privileged functions, auditing must help answer:

> Who requested, who approved, who executed, did what, on which resource, based on which decision, and what was the actual outcome?

### 11.1. Data fields to consider

| Group | Illustrative content |
|---|---|
| Correlation | Request ID, workflow ID, job ID |
| Principal | Initial actor, execution service, target account |
| Scope | Tenant, environment, resource |
| Action | Function ID and change type |
| Decision | Allow or deny, policy reference or version |
| Approval | Approval ID, approver, approved scope |
| Execution | Timestamp, status, target system correlation ID |
| Change | Before and after references with protected data |
| Outcome | Success, error, partial, or unknown |

Not every event needs to store the full payload. Select data sufficient for investigation and auditing while avoiding storing secrets or unnecessary sensitive content.

### 11.2. Evidence persistence must align with execution

If policy requires durable evidence before or alongside the change, do not execute the action and ignore audit write failures.

For local changes, durable event records or an outbox can be designed within the same transaction, then forwarded to centralized storage. Both forwarding and backlog alerts must be controlled.

For external systems, workflows are needed to record intent, track results, and reconcile. Do not claim atomicity between two systems without a corresponding guarantee mechanism.

### 11.3. Session recording is insufficient for all call paths

Session recording can provide context for interactive operations. APIs, automation, and background jobs may not appear in a recorded session.

Therefore, function-level and change-level evidence remains necessary. A video clip also may not clearly reveal resource IDs, applied policies, or final outcomes on the target system.

### 11.4. Signals to investigate

Some useful signals:

- Multiple invocations of functions outside scope.
- Sudden spike in the number of modified objects.
- Use of expired approvals or content mismatches.
- Permission changes immediately after receiving JIT.
- Execution via rarely used call paths or legacy endpoints.
- Data exports exceeding expected size or scope.
- Impact on the target system lacking a corresponding workflow.

Signals must be evaluated in context; an anomaly does not by itself prove malicious behavior. What matters is having sufficient data to verify and act.

## 12. End-to-end scenario: cross-tenant role assignment API

### Context

An administrative application has a role-assignment button. The UI only displays accounts within the operator's tenant. The backend uses a service account capable of updating roles across multiple tenants.

The API checks that the user has the "operator" role, but does not verify that the target account belongs to the scope they manage.

### Problem

The operator can directly send the ID of an account belonging to another tenant. If the backend obeys, its technical permissions have been used beyond the caller's authority.

Hiding other tenants' accounts in the UI does not fix the flaw. Enabling enhanced authentication also does not replace object-scope checks.

### Adjusted design

1. Identify the actor from verified authentication context.
2. Load the target account and role from authoritative data sources.
3. Check that the actor is permitted to perform this type of action.
4. Check that the account, role, and tenant all fall within permitted scope.
5. Apply rules blocking self-elevation or out-of-bounds role grants.
6. Check approvals when required by policy, bound to exact content.
7. Handle concurrent changes with an appropriate consistency mechanism.
8. Execute and store evidence of actor, executor, target, and outcome.
9. Ensure replay APIs and background jobs apply equivalent controls.

### Reducing backend permissions

Alongside application checks, evaluate whether the executing service account's permissions can be narrowed by tenant or function.

If the backend must retain broad permissions, manage that risk explicitly. Application authorization becomes a critical boundary, though not a reason to skip least privilege for technical accounts.

## 13. Testing privileged functions

Tests must go through the API or actual execution points, not just check whether a button appears in the UI.

| Scenario | Expected result |
|---|---|
| Actor with proper permission, target, and conditions | Executes exact permitted change |
| Actor lacking function permission | Denied, no impact |
| Actor with function permission, target outside tenant | Denied, no impact |
| Payload requests role higher than approved scope | Denied |
| Valid approval ID but payload altered | Denied |
| Approval expired or revoked | Denied per policy |
| Requester self-approves when prohibited | Denied |
| Object state or version changed | Stops or re-evaluates per design |
| Direct API call bypassing UI | Still subject to same controls |
| Job runs after required conditions expire | Handled per defined execution policy |
| Resend same request | Does not cause unintended duplicate impact |
| Reuse old key with different payload | Does not execute as if approved |
| Required policy or audit system unavailable | Does not automatically open permission |
| Timeout after target system may have changed | Has status and reconciliation mechanism |

### 13.1. Check impact, not just response codes

A denial response is insufficient if the change already occurred before the error was returned. Target state, related jobs, and evidence must be verified.

Conversely, a success response is insufficient if the task was only placed in a queue. Responses and UI states must distinguish acceptance from completion.

### 13.2. Test in an appropriate environment

Use simulated accounts, tenants, and data to test boundaries. Do not run destructive actions in production merely to prove a function is blocked.

Test evidence must record the exact actor and context. If tests use system-wide administrative credentials, the results do not prove permissions of a restricted operator.

## 14. Common mistakes

### Checking only login

Valid login does not answer what that person may do on which object. Authorization is required for functions and resources.

### Checking only a general role

A role may be too broad or fail to express tenant, environment, and change type. Constraints matching the function must be added.

### Trusting tenant or admin flags from the request

That is caller-controlled data. The server must determine authority attributes from trusted sources.

### Approving a ticket yet allowing subsequent request edits

Approvals must bind to execution content and scope. If significant content changes, a re-evaluation process is required.

### Checking at the API while skipping workers

Background tasks remain privileged execution paths. Context, expiration, and conditions checked at runtime must be clearly designed.

### Running all operations under one all-privileged account

Increases impact when application logic or a call path has a bug. Evaluate separating execution identities and narrowing permissions by function.

### Logging "success" when merely sending a command

Distinguish request acceptance, command dispatch, and verified target state.

### Saving the entire request to audit

Payloads may contain secrets or sensitive data. Log only necessary fields with appropriate protection mechanisms.

## 15. Practical exercise

A support application has three functions:

- Unlock an account within assigned scope.
- Export the account list of a tenant.
- Assign an operations role to another user.

The backend uses a service account with permissions across multiple tenants. The UI hides buttons by role; the API currently only requires login.

Design on a simulated model:

1. Inventory the three functions with actor, action, resource, and scope.
2. Indicate mandatory checks that must be performed server-side.
3. Identify which functions or cases require approval under your assumed policy.
4. State how to bind approvals to payloads.
5. Design audit data to trace the requester and execution service.
6. State how to handle background exports when permissions or scope change.
7. Write three test cases for cross-tenant access and payload modification.
8. Define how to handle timeouts that leave outcomes unclear.

### Evaluation hints

A good solution does not just add an "isOperator" check. It must distinguish function type, target resource, and actor scope.

For export, control data scope, result destination, and download permissions. Someone not permitted to view data should not obtain a generated file merely by knowing the job ID.

For role assignment, check which role the actor may grant, to whom, and whether separation-of-duties rules restrict it.

For background tasks, clearly describe authority checked at request time and execution time. For unclear outcomes, provide reconciliation states instead of unlimited automatic retries.

## 16. Self-check questions

**1. Why does hiding an admin button not sufficiently protect a privileged function?**

Because callers can go directly through APIs or other paths. Decisions must be enforced server-side at the action checkpoint.

**2. Can someone who passed enhanced authentication invoke any privileged function?**

No. Function permissions, resource scope, and related conditions must still be checked.

**3. Why must both actor and executor be recorded?**

Actor explains who requested; executor explains which component performed the technical action. Keeping both enables traceability without misrepresenting origin.

**4. Can a valid approval be used for a different payload?**

It must not be treated as valid for other content without corresponding approval mechanisms. Approvals must bind to the approved action, target, and scope.

**5. Is checking permissions at enqueue time sufficient for all jobs?**

Not conclusively. Conditions that must remain true at execution time, delegation methods, and handling when conditions change must be defined.

**6. Why does a timeout not always mean the operation did not occur?**

The target system may have applied the change before the response was lost. Reconciliation or appropriate idempotency mechanisms are needed.

**7. Does session recording replace function-level auditing?**

No. API paths and automation need separate evidence; recordings also do not always reveal policies, resources, and final outcomes.

**8. If the backend has broad permissions, can the application skip checking the caller?**

No. The backend must ensure technical permissions are used within the requester's authority and function constraints.

## 17. Key takeaways

A privileged function is a point of privilege usage that must be controlled by impact, resource, and scope. Role names, admin screens, or login sessions provide only part of the context.

A reliable design preserves linkage among requester, authorization decision, approval, execution, and actual outcome. Controls must follow the function across every call path, including APIs, background tasks, retries, and emergency handling.
