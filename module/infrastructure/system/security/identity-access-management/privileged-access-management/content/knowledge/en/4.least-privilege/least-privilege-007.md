# Action-Based Permissions

## 1. What Are Action-Based Permissions?

**Action-based permission** is the approach of describing and checking authorization based on the specific action an identity wants to perform. Rather than merely asking whether a user is an "administrator," the system determines whether the user is allowed to perform an operation on a resource under specific conditions.

For example, an engineer is allowed to view status and restart the payment service on an assigned server. That permission does not implicitly include editing service config, reading credentials, creating users, or restarting all other services.

In Privileged Access Management (PAM), action is a critical unit for applying least privilege. It helps translate administrative needs into capabilities that can be granted, enforced, observed, and revoked.

This lesson in the Least privilege chapter helps learners:

- Distinguish actions from roles, endpoints, commands, and HTTP methods.
- Design permissions by identity, action, resource, and condition.
- Manage parameters, dependent permissions, and indirect impact paths.
- Combine actions with JIT, JEA, vault, and session monitoring.
- Verify permission boundaries and manage action catalog changes.

Action names in this lesson are illustrative conventions, not permission names directly applicable to every OS, cloud, or PAM product.

## 2. A Permission Needs More Than an Action Name

An action describes **what is performed**. A complete permission must also specify **who**, **on which resource**, and **under what conditions**.

Use the following conceptual model:

```text
Access decision =
    evaluate_policy(
        identity,
        action,
        resource,
        relevant_parameters,
        context
    )
```

This model does not dictate a specific product's policy-combining algorithm. On implementation, understand how the target system processes direct permissions, inherited permissions, conditions, and other constraints.

| Component | Question | Example |
| --- | --- | --- |
| Identity | Who executes or requests the task? | Personal admin account of on-call engineer |
| Action | Which action is requested? | `service.restart` |
| Resource | Which object is impacted? | `payment-api` service on `prod-app-03` |
| Parameters | How far can the action vary? | Only that exact service; no arbitrary program selection |
| Context | Which conditions must be met? | Active ticket, activation window, compliant device |
| Evidence | What must be recorded? | Requester, decision, target, result, and revocation |

Two permissions sharing action `service.restart` still differ if one applies only to a single service while the other applies to all production machines.

A narrow-sounding action name is also insufficient. If an action takes a parameter allowing selection of any script, it can create capability far broader than its name suggests.

## 3. Distinguishing Actions from Easily Confused Concepts

### 3.1. Action and Role

Roles typically group multiple permissions serving a set of tasks. An action describes one specific capability inside that permission set.

For example, role `PaymentOperator` might contain:

- `service.readStatus`.
- `service.readOperationalLogs`.
- `service.restart`.

However, the role name does not prove it contains only these three actions, nor does it identify the target resources. Inspect the role's actual contents and scope.

Organizations can use RBAC to assign permissions by role and use conditions to further restrict them. Action-based permissions do not require discarding role models.

### 3.2. Action and API Endpoint

One endpoint can serve one or multiple operations. Conversely, multiple endpoints or API versions can execute the same business behavior.

Maintain clear mapping from real requests to checked actions. If legacy and new APIs both modify configuration, both must obey corresponding limits. Protecting only one UI path leaves another access path open.

HTTP methods are insufficient for authorization decisions. A request named "view" could call a component that mutates state; operations using the same HTTP method can have vastly different impact levels.

### 3.3. Action and Administrative Command

One command can enable many behaviors depending on arguments, configs, paths, and invoked components. Permitting a program name does not guarantee the business action is bounded.

For instance, "restart the designated service" differs from permitting execution of a system admin tool with arbitrary arguments. If the caller can also edit scripts or configs used by the task, permission scope can exceed expectations.

### 3.4. Action and Authentication

Authentication answers who the caller is or which auth factor they control. Action-based authorization decides what that person can do in a specific request.

MFA, tickets, and approvals can serve as grant conditions. They do not themselves constrain actions once a full-privilege session has been opened.

### 3.5. Action and Business Outcome

A task like "recover service" may require several actions. Break it down into steps and identify which steps are mandatory versus mere tool conveniences.

If a tool automatically loads metadata before applying a change, determine the minimum data it needs to read. Do not grant read access to the entire environment just to make a tool work.

## 4. Designing an Action Catalog

### 4.1. Naming by Object and Behavior

A convention like `object.action` helps approvers understand intent, such as `service.restart` or `identity.grantRole`. More important than naming conventions is describing actual behavior.

An action needs:

- Purpose and allowed impact.
- Resource type and how scope is determined.
- Accepted parameters and their bounds.
- Dependent permissions or operations.
- Data that may be returned.
- Collectibles for evidence.
- An owner accountable when behavior changes.

### 4.2. Illustrative Catalog for Service Operations

| Action | Intended behavior | Limits to watch |
| --- | --- | --- |
| `service.readStatus` | View operational status | Do not return secrets or out-of-need sensitive config |
| `service.readOperationalLogs` | Read task-relevant logs | Restrict service, content, and time window |
| `service.restart` | Restart exact service | Do not allow picking out-of-scope services or programs |
| `service.updateApprovedConfig` | Change defined config | Constrain fields, values, and pre-change state |
| `service.deployVersion` | Deploy version per process | Control source, version, and workload permissions |
| `identity.grantRole` | Modify identity permissions | Separate from routine operational tasks |
| `secret.read` | Fetch or view a secret | May open paths to another identity's privileges |
| `audit.changeRetention` | Modify evidence retention policy | Do not bundle into application operations roles |

Actions in the table do not carry equal risk. Reading secrets can yield very high privilege; deploying code can lead to using application privileges; altering audit policies can impair investigation capabilities.

### 4.3. Choosing Operable Granularity

Overly broad actions like `system.manage` make scope hard to explain. An overly fragmented catalog, splitting distinctions irrelevant to policy, increases management overhead without increasing control.

An action should be clear enough for resource owners to grasp impact, approvers to judge need, and enforcement points to distinguish from other behaviors. Controlled parameters can be used instead of creating new action names for every host.

Do not invent narrow-named actions if the target mechanism still grants a full-privilege shell. When enforcement is not yet achieved, document the gap and remaining broad permissions clearly.

## 5. Binding Actions to Exact Resources

### 5.1. Identifying Resources from Trustworthy Data

Requests may carry hostnames, service codes, or resource IDs. The system must match them against real resources before authorizing and executing.

Do not rely solely on a caller-declared field like "test environment." The actual resource might reside in production or resolve to another object.

If names can be renamed or reused, consider stable identifiers and resource lifecycle handling. Approval for an old service must not become approval for any new object reusing that name.

### 5.2. Scoping by Labels and Attributes

A policy can permit actions on resources carrying matching application or environment labels. Then, permission to edit labels is part of the security model.

If users can edit scope-determining attributes themselves, they can bring other resources into the allowed set. Identify who manages attributes and how changes are checked.

### 5.3. Parent Resources and Inherited Permissions

A narrow resource-level permission can coexist with broad permissions at project, group, or organization levels. Effective permissions must be computed from relevant sources per platform mechanics.

Do not infer that adding a narrow role removes pre-existing broad permissions. Narrowing usually requires handling legacy grants and paths to assume other identities.

### 5.4. Actions on Non-Existent Resources

For creation operations, control where objects are created, object types, configs, and permissions new objects may receive. Checking only "may create resource" is insufficient if the caller can attach a very strong identity or set arbitrary trust relationships.

Consider post-creation management rights and whether that object can affect other resources.

## 6. Controlling Parameters, Dependencies, and Indirect Effects

### 6.1. Parameters Are Part of the Permission Boundary

Sensitive parameters can include service names, paths, target resources, execution identities, config fields, and data ranges. Validate them by structure and permitted value sets.

For example, `service.restart` should not let callers pick an arbitrary script to run with admin rights. A config-change task should not allow altering authentication config if the task only permits changing concurrency limits.

### 6.2. Dependent Permissions Must Be Justified Separately

An operation may need to read metadata, lock objects, or check versions prior to change. Dependent permissions must be bounded to need and documented in design.

When permissions are lacking, identify the failing step and root cause. Granting `*` to bypass errors can open unrelated capabilities, including identity and evidence administration.

### 6.3. Config and Code Changes Can Lead to Privileged Execution

Permissions to edit scripts, pipelines, or app code can enable acting under the identity of the component executing that code. Thus, "update config" or "deploy" actions must be assessed by actual impact.

Similarly, secret-reading permissions can lead to actions of the credential-owning account. Action-based permissions must account for these paths, not just the API a user calls directly.

### 6.4. Invoking Tasks via an Intermediary Service

A service may run under a stronger identity than the requester. Before using its privileges to process, the service must verify the requester is allowed to invoke that action on that resource.

The system must also bind the approved request to the exact resource and parameters at execution. Checking one resource while executing on a caller-altered target breaks the permission boundary.

Evidence should retain both requester identity and execution identity. Logging only the service account name loses visibility into who initiated the privileged task.

## 7. Enforcing Permissions Where Actions Can Be Blocked

### 7.1. Check Before Creating Impact

Request handlers must verify identity, action, resource, and conditions prior to executing protected behavior. Logging a denied request holds no preventive value if the change already happened beforehand.

A conceptual flow:

```text
Receive request and verify identity.
Resolve canonical action from supported operations.
Match resource and validate parameters.
Evaluate effective permissions and conditions.
If not permitted: deny and log appropriate reason.
If permitted: execute exact checked operation.
Record outcome, requester identity, and execution identity.
```

This describes behavior, not implementation code. In real systems, checks and operations must avoid object or condition changes between steps in ways that bypass authorization.

### 7.2. Default Deny and Unrecognized Actions

A processing path lacking an explicit action mapping should not be allowed by default merely because the user logged in. New actions, new endpoints, and new API versions must go through permission design.

Default deny must be configured and verified at enforcement mechanisms. Omitting an action from documentation does not guarantee the platform blocks it, especially when an identity holds permissions from other sources.

### 7.3. Multiple Interfaces Must Share Boundaries

Console, CLI, SDK, and automated tasks can trigger identical behavior. Those paths must obey consistent authorization, even if the UI hides the action.

For servers, PAM proxies or agents can control part of the admin flow. The OS or application still needs target-side enforcement. If users hold credentials for direct connection paths, control those paths too.

### 7.4. Evidence Does Not Replace Preventive Controls

Logs and session recordings show who did what. They do not constrain actions if the underlying account holds full privileges without an additional enforcement layer.

Writing an action clearly in a ticket does not constrain an admin shell either. Prove where out-of-ticket actions are blocked or clearly document remaining broad permissions.

## 8. End-to-End Example: Operating the Payment Service

### 8.1. Task

Engineer Lan handles an incident on `payment-api` on `prod-app-03`, linked to ticket `INC-6284`. Lan needs to view status, read diagnostic logs, and restart that exact service if needed.

Operations previously held host-wide admin permissions. The new design decomposes the task into three clearly scoped actions.

| Action | Resource and data | Illustrative conditions |
| --- | --- | --- |
| `service.readStatus` | Status of `payment-api` on `prod-app-03` | Identity in task-assigned group |
| `service.readOperationalLogs` | Allowed logs of the same service | Content and time-range limits |
| `service.restart` | Exact service on exact host | Activated per ticket within allowed window |

Lan receives no extra rights to manage identities, read all secrets, or alter evidence retention policies merely by participating in incident response.

### 8.2. Permission Model

The JSON below expresses policy intent. This is an **illustrative model**, not configuration directly compatible with a PAM product or OS. Field and action names must be mapped to actual enforcement mechanisms.

```json
{
  "permissionId": "payment-incident-operations",
  "subject": "admin-lan",
  "resource": {
    "environment": "production",
    "host": "prod-app-03",
    "service": "payment-api"
  },
  "allowedActions": [
    "service.readStatus",
    "service.readOperationalLogs",
    "service.restart"
  ],
  "constraints": {
    "requireActiveTicket": "INC-6284",
    "requireStrongAuthentication": true,
    "requireApprovedAdminDevice": true,
    "maxLogWindowMinutes": 30
  },
  "activation": {
    "mode": "justInTime",
    "maxDurationMinutes": 20
  },
  "evidence": [
    "request",
    "decision",
    "target",
    "actionResult",
    "revocationResult"
  ]
}
```

The 20- and 30-minute durations are example assumptions. Activation duration and log-read scope must be chosen per task and organizational policy.

The action list in the model does not erase permissions Lan holds via other groups. Before considering the design sufficiently bounded, address legacy host-wide admin rights and alternative access paths.

### 8.3. How Action Execution Must Be Constrained

If the restart action is implemented via a privileged task, the system must:

- Fix or strictly validate the target resource.
- Reject arbitrary programs, paths, or commands from callers.
- Protect task code and configuration from unauthorized caller edits.
- Use an execution identity with permissions appropriate to the mechanism.
- Record initiator, execution account, and outcome.

If current technology can only open a full-host admin shell, three action names in JSON do not establish an action boundary. A constrained admin endpoint or another target-side mechanism may be needed.

### 8.4. Termination and Task Changes

When the ticket closes or permissions expire, the system blocks new grants and handles sessions or tokens per design. Confirm outcomes at the enforcement point.

If Lan finds config changes are needed, that action must be reviewed under the corresponding request. Do not silently expand `service.restart` into permission to edit any config merely because it falls under the same incident.

## 9. JIT, JEA, Vault, and Privileged Sessions

### 9.1. JIT Limits When Actions Are Available

Just-in-Time access activates a permission set when a task exists. Define start time, expiration, renewal, and early-termination conditions.

Reducing time does not turn a broad action into a narrow one. A `system.manage` permission for ten minutes can still cause major impact.

### 9.2. JEA Limits Administrative Capabilities

Just Enough Administration aims to permit only administrative tasks needed for the job. In action-based design, JEA requires mapping from tasks to behaviors the target system can enforce.

Restrictions must cover parameters and dependencies, not just command name lists. A task invoking an immutable script with validated inputs behaves differently from a task letting callers swap scripts.

### 9.3. Vault Protects Credentials Used for Execution

Vaults manage secrets and usage permissions. Access brokering can reduce users viewing credentials, depending on implementation.

However, a full-privilege account's credential still holds full privilege when used. If users can retrieve credentials and log in directly, action boundaries at the PAM gateway can be bypassed.

Restrict who can read secrets, separate workflow usage rights from viewing raw values, and handle exposed credentials per policy.

### 9.4. Revocation Must Account for Issued State

Removing permissions at the source does not always invalidate existing tokens, sessions, or running processes immediately. Depending on platform, terminate sessions, revoke tokens, rotate credentials, or enforce limits at execution points.

If a token type only invalidates at expiration, know the remaining lifetime. A "revoked" status must accurately reflect what completed and what cannot yet be confirmed.

## 10. Workloads, Async Tasks, and Batch Requests

### 10.1. Workload Identities

Pipelines and services need task-specific actions. An app deployment pipeline does not implicitly need to read all secrets or manage all identities.

Permissions to edit pipelines, deployment sources, and runtime configs must be assessed alongside granted actions. Someone without direct deploy rights can still control the job if allowed to change the source the pipeline runs.

For workloads, identity and credential mechanisms must fit automation. Do not require human MFA prompts per machine API call; issuance conditions must verify the exact workload and operational scope.

### 10.2. Queued Tasks

A request approved upon entering a queue may execute after permissions expire or resource state changes. Design must decide whether to re-evaluate at execution time and which conditions must remain valid.

The system must retain initiator, approved action, resource, parameters, and execution identity. Workers must not self-expand scope simply because they run under a stronger account.

Long-running tasks need policies for canceling, continuing, or handing off when permissions end. Abrupt termination can leave inconsistent state; unchecked continuation creates risk. Decisions should match task types and be specified upfront.

### 10.3. Multi-Resource Batch Requests

A batch action must check permissions against each involved resource. Permission on part of a list does not grant permission on the entire list.

Specify clearly whether the system rejects the whole request or processes only permitted items. Outcomes, evidence, and error handling must prevent unintended partial changes or leaking unauthorized resource info.

### 10.4. Retries and Repeated Side Effects

A request may be resent due to dropped connections or retry logic. Permission to invoke an action does not guarantee safe repetition.

For sensitive tasks, consider execution identification, work state, and pre-change conditions. Authorization and idempotency controls solve related yet distinct problems.

## 11. Managing Wildcards and Action Catalog Changes

### 11.1. Wildcards Expand Scope Over Time

A pattern like `service.*` can include current actions and may include actions added later, depending on how the platform evaluates patterns.

If `service.changeIdentity` is later added to the catalog, an older wildcard permission might gain a capability the original approver never assessed. Determine exact platform behavior and manage changes accordingly.

Explicit action lists let approvers see scope, yet still require re-review when an action's meaning changes.

### 11.2. Semantic Changes Are Permission Changes

Keeping an action name unchanged while adding capabilities like reading sensitive data, invoking new tasks, or modifying more resources can expand privileges.

Owners must assess impact on current holders, evidence, and dependent controls. A new action or policy version may be needed rather than quietly expanding behavior.

### 11.3. Managing Dependent Permissions and Deprecated Actions

When a tool or API changes, dependent permissions may shift as well. Update task mappings, verify legitimate flows, and remove unneeded permissions.

A legacy endpoint still active yet absent from the current permission map is a gap to address. The action catalog must reflect existing execution paths.

## 12. Verifying Action-Based Permissions

This section describes verification criteria for real systems, without requiring commands to be run from the lesson.

| Scenario | Outcome to confirm |
| --- | --- |
| Right identity, action, resource, and conditions | Legitimate task succeeds with evidence |
| Right action but different resource | Blocked at appropriate enforcement point |
| Right resource but action outside granted set | Blocked without unauthorized side effects |
| Changing parameters to another service or path | Cannot escape approved limits |
| Invoking same behavior via CLI, API, or other UI | Obeys identical permission boundaries |
| Broad permission exists from another group or role | Effective permissions identified and handled |
| Unrecognized action | Not permitted by default |
| Batch request containing out-of-scope resource | Whole-deny or partial behavior matches design |
| Permission expires before queued task runs | Handled per defined lifecycle policy |
| Removing permission while session or token lives | Revocation effect and remaining window recorded |
| Caller can edit execution component | Impact path blocked or documented as gap |
| New action added to catalog | Does not expand permissions unexpectedly |

Seeing legitimate tasks succeed alone does not prove permission boundaries work. Seeing many requests blocked alone does not prove the system supports work. Confirm both sides.

When an enforcement point fails to respond, distinguish sending a request from confirming a result. Especially for revocation or sensitive changes, false success reporting corrupts management state.

## 13. Evidence and Permission Lifecycle Governance

### 13.1. Permission Records

A permission should have an owner, purpose, assigned identities or groups, actions, resource scope, conditions, duration, and review schedule. For exceptions, record clear rationale and accountable owner.

When users change tasks, workloads are replaced, or resources are retired, review related permissions. Permissions can accumulate across groups and roles even when each initial grant was valid.

Do not use "action not seen called" as sole proof for revocation. Recovery tasks or rare periodic jobs must be checked with owners.

### 13.2. Per-Decision Evidence

The chain to connect is:

**source identity → request → action and resource → decision → execution identity → outcome → permission termination**.

Useful data includes request ID, session or task ID, policy version, timestamp, and appropriate denial reason. Do not log secrets or unnecessary sensitive data merely to capture full parameters.

Permissions to edit policies, read secrets, and administer evidence must be separated. One person self-expanding actions and deleting logs defeats multiple control layers.

### 13.3. Tracking Metrics

| Metric | Question supported |
| --- | --- |
| Permissions using wildcards or overly broad resource scopes | Where can scope expand unexpectedly? |
| Actions lacking owners or impact descriptions | Where does catalog accountability lack? |
| Endpoints or tasks unmapped to actions | Are there unmanaged execution paths? |
| Permanent permissions for sensitive actions | Where should JIT or narrowing be reviewed? |
| Blocked legitimate tasks and permission expansions | Is design missing dependencies or mis-scoped? |
| Sessions and tokens active after revocation | Where do termination limits remain? |
| Events unable to link requester to executor | What gaps exist in accountability evidence? |

Having few actions does not prove least privilege: one very broad action can be riskier than a set of narrow actions. Metrics must reflect actual scope and impact potential.

## 14. Common Mistakes

| Practice | Issue | Better approach |
| --- | --- | --- |
| Checking only whether user is admin | Ignores task, resource, and impact distinctions | Check permission for specific request |
| Checking only action name | Parameters or resources can expand scope | Constrain action, resource, and inputs |
| Granting wildcards to fix permission errors | Can open unrelated actions | Identify minimal dependent permissions |
| Permitting command names with any arguments | Can create behaviors exceeding business action | Tools or endpoints with validated inputs |
| Protecting UI while letting other APIs bypass | Same behavior works via alternative paths | Enforce authorization on every processing path |
| Writing a ticket justifies a full shell | Purpose is documented while actual access stays broad | Constrain tasks or document controlled exception |
| Revoking roles while ignoring issued sessions | Actions can still execute in old sessions | Handle and verify lifecycle at targets |
| Changing action behavior without reviewing holders | Old permissions become stronger than initial decision | Manage catalog and policy changes |
| Logging only intermediary service identity | Loses who initiated the operation | Correlate requesting and executing identities |

## 15. Practice: Designing a Permission Set

Pick the task "incident response for a production application" and decompose it into viewing status, reading logs, restarting the service, and changing an approved config.

For each action, document:

1. Actual behavior and impact.
2. Permitted resources and data.
3. Accepted parameters and limits.
4. Dependent permissions and indirect impact paths.
5. Grant conditions, duration, and renewal method.
6. Enforcement points and alternative access paths.
7. Method to terminate permissions, sessions, or tasks.
8. Allow and deny evidence.

Then test three scenarios: the user switches to another resource, a new action is added to the catalog, and permissions expire while a task is still queued.

If enforcement points or remaining token lifetimes are unknown, explicitly note them as unverified. A list of action names becomes a control only when connected to actual behavior.

## 16. Takeaways

Action-based permissions convert privileges from a generic admin label into capabilities to perform specific work. A complete boundary covers identity, action, resource, parameters, and conditions.

In PAM, JIT limits time, JEA narrows tasks, vaults manage credentials, and evidence supports accountability. Effectiveness depends on actual permissions at targets, indirect impact paths, managing action changes, and the ability to terminate access.
