# Action-Based Entitlements — Granting Privileges by Action in PAM

## 1. From "Allowed Into the System" to "Allowed to Perform What"

In Privileged Access Management (PAM), allowing someone to open a session on a server does not fully answer what that person is permitted to do after connecting.

An engineer may need to check the status of and restart a single service. If there are only two choices—"no access" and "administrator"—organizations easily grant far more privilege than the task requires.

**Action-based entitlement** is a way of expressing and granting privileges based on specific actions, bound to resources and applicable conditions. Rather than simply saying "this person is an administrator," the system can state:

~~~text
Actor: engineer-17
Action: service.restart
Resource: payments-api service on a specific production instance
Time: within an approved window
Conditions: via PAM, sufficient authentication, valid approval
~~~

An entitlement can be understood as a privilege assigned to a subject or an eligibility to activate under policy. Currently active privileges must be distinguished from eligibility only to request.

In this lesson, an action-based entitlement consists of at least:

- Subject or group of subjects.
- Permitted action.
- In-scope resource.
- Activation and enforcement conditions.
- Duration or lifecycle.
- Authoritative source and related evidence.

The goal is to put least privilege into actual operations: grant the exact needed capability, for the needed duration, and verify that other capabilities are not granted unintentionally.

## 2. An Action Is Not Just a Button or Command Name

### 2.1. An Action Is a Meaningful Capability

An action needs a clear meaning within the administrative domain. For example:

| Illustrative Action | Intended Meaning |
|---|---|
| service.status.read | View status of in-scope service |
| service.restart | Restart a designated service |
| service.config.update | Modify service configuration per defined contract |
| secret.metadata.read | View permitted metadata of a secret |
| secret.value.read | Read secret value |
| credential.checkout | Retrieve credential per a request |
| session.open | Open a type of access session |
| iam.role.assign | Assign a role within administrative scope |
| audit.events.read | Read permitted activity evidence |

These names are design examples, not a standard action set across all products.

Reading secret metadata differs from reading secret values. Opening a session differs from permission to modify IAM. Being able to restart a service differs from being able to edit files the service executes.

### 2.2. HTTP Method Is Insufficient to Express Privilege

The same `POST` method can create a request, restart a service, export data, or change a policy. A rule stating "allowed to POST" is insufficient to constrain privileged operations.

Conversely, the same capability may appear through multiple paths:

- Portal button.
- API.
- CLI.
- Automated job.
- A legacy endpoint.
- Direct administrative path.

Every in-scope path must be mapped to the corresponding permission and checked at enforcement points. Hiding a button in the UI does not prevent a direct API call.

### 2.3. Overly Broad Actions Defeat Privilege Scoping

Names like `execute`, `manage`, or `admin` often hide many distinct capabilities. They may still need to exist at certain administrative tiers, but should not be used as the default answer for every need.

For example, an `execute-command` action accepting arbitrary command strings can be equivalent to a high-privilege shell. Naming it "maintenance" does not reduce actual privileges.

A good action should describe:

- Accepted inputs.
- Affected resources.
- Primary effects and significant side effects.
- Returned data.
- Backend execution identity.
- Restrictions and conditions.
- Error logging and handling.

## 3. The Subject–Action–Resource–Condition Model

A decision can be expressed conceptually as:

~~~text
May subject S perform action A
on resource R
with parameters P
within context C?
~~~

### 3.1. Subject: Who Is Actually Acting?

Subject must be derived from an authenticated identity or trusted delegation relationship. Do not take an arbitrary username from a request and use it as the basis for authorization.

Distinguish:

- Requester.
- Direct actor.
- Executing workload.
- Technical account on the target system.
- Approver.

If a service acts on behalf of a user, preserve both the initiator identity and execution identity. Do not merely check that the service has broad privileges and let it do anything per client parameters.

### 3.2. Resource: Which Specific Object?

A resource can be a host, service, account, secret, database, or administrative object.

Use stable identifiers resolved server-side. Display names or easily edited labels should not solely determine overall scope.

For example, permission to restart service A does not automatically apply to:

- Service B on the same host.
- Production instance when approved only for staging.
- All similarly named services.
- A new target group added after approval.

If using dynamic resource groups, policy must specify boundaries and change-evaluation behavior. Do not let adding a resource tag become a path to expand privileges beyond approval intent.

### 3.3. Parameters: How Is the Action Performed?

A narrow action can still become broad if parameters are unconstrained.

For example:

- Restart one service or an entire service group?
- Read one log range or export all data?
- Update an allowed config field or replace an entire file?
- Assign one fixed role or an arbitrary caller-chosen role?
- Act on a resolved object or a path that could point to another object?

Parameters affecting privileges must be checked together with the decision. Do not validate an action on one object and then execute with parameters altered afterward.

### 3.4. Conditions: Under What Circumstances?

Conditions may include:

- Approval matching scope and version.
- Open access window.
- Appropriate authentication level and freshness.
- Device or access path meeting policy.
- Principal still active.
- Risk level within allowed bounds.
- Limits on count or volume of operations.
- Mandatory recording capable of functioning.

Do not use unobservable conditions or conditions without enforcement points while claiming access is bounded by those conditions.

## 4. Do Not Mix Actions and Resources into a Broader Permission Product

A critical design flaw is merging action sets and resource sets independently and then permitting every combination between them.

Suppose someone holds:

~~~text
Grant 1: service.restart on service A
Grant 2: service.status.read on service B
~~~

The valid permissions are the two stated pairs. They do not include `service.restart` on service B.

If the system takes:

~~~text
Actions = {service.restart, service.status.read}
Resources = {A, B}
~~~

and lets every action run on every resource, it has invented extra permissions.

Full binding among action, resource, and conditions must be preserved within each grant.

A conceptual evaluation model:

~~~text
There exists at least one active grant
    matching subject
    AND matching action
    AND matching resource
    AND satisfying that grant's own conditions

Simultaneously:
    global mandatory constraints are met
    AND not blocked by an active deny rule
~~~

How allows and denies combine must be clearly defined in the system. The lesson example uses a model where applicable deny rules take precedence; do not assume all products share the same policy combining rules.

With no matching grant, deny by default. An unknown action must also never fall through into a generic allow branch.

## 5. Relationship to RBAC, ABAC, JIT, and JEA

### 5.1. RBAC Organizes Privileges; Actions Describe Capabilities

A role can be a collection of entitlements:

~~~text
Role: service-operator
    → service.status.read on assigned services
    → service.restart on maintenance-eligible services
~~~

Action-based entitlements do not require abandoning RBAC. They clarify the actual contents of a role.

Avoid lightly named roles containing overly broad privileges. Approvers should understand what a role can do rather than looking only at names like "operator" or "support."

### 5.2. ABAC Adds Conditions

Attribute-based policies can restrict actions by environment, owning unit, data type, or device state.

Attributes must come from authoritative sources. If a requester can modify a resource's `environment` or `owner` attribute, controls are needed so they cannot place resources into their own permitted scope.

A missing mandatory attribute should not be interpreted as "no restriction."

### 5.3. JIT Limits When Privileges Are Active

Someone may be eligible to request `service.restart` but only allowed to activate after approval, for an illustrative 30-minute window.

Once that interval ends, the user must not continue initiating operations using the old grant. Extensions must follow policy rather than happening automatically because a session stays active.

If an action started a long-running job, the job's lifecycle must be managed separately. Expiration of interactive access does not automatically mean every task has stopped.

### 5.4. JEA Limits Execution Capabilities

JEA aims to let users perform only the necessary administrative portion. Action-based entitlements provide a way to express that capability, but there must be a corresponding enforcement mechanism.

For example:

- Encapsulated restart tasks.
- APIs with bounded actions and parameters.
- Restricted administrative endpoints.
- Privilege control mechanisms on the target system.

If PAM simply opens a full-privilege shell and states in the UI "restart only," that is a limit of expectation, not an equivalent technical restriction.

## 6. Designing a Governable Action Catalog

### 6.1. Define a Contract for Each Action

An action specification should include:

| Component | Example for service.restart |
|---|---|
| Purpose | Restart the exact approved service |
| Resource type | Registered service instance |
| Inputs | Service identifier, options within allowed set |
| Blast radius | One instance or clearly declared scope |
| Returned data | Operation status, no credentials returned |
| Execution backend | Governed adapter or runner |
| Conditions | Permission, approval, window, and authentication |
| Evidence | Who, which grant, which target, which inputs, what outcome |
| Error handling | Distinguish denied, not run, running, and indeterminate |

An action may require multiple internal steps, such as stopping and starting a service. The contract must describe that behavior. Being allowed to call the action does not give a user arbitrary access to every internal step of the runner.

### 6.2. Do Not Treat All Read Actions as Low Risk

Reading secret values, logs containing sensitive data, or backups can have major impact even without modifying system state.

Distinguish:

- Metadata vs. content.
- Operational status vs. detailed logs.
- Aggregate data vs. identifying data.
- Single object vs. listing or bulk export operations.

Read privileges also require appropriate scope, conditions, and monitoring.

### 6.3. Actions Can Create Indirect Escalation Paths

Permission to edit a script run by a privileged service can create greater capability than the name "edit file" suggests. Permission to assign roles or edit policies can lead to self-granting additional privileges.

Design must examine combined effects, not only individual actions.

For example, someone permitted to restart a service and arbitrarily edit that service's executable code or configuration may gain the ability to execute under the service's identity. Evaluate that pair of permissions instead of assuming restart is inherently always safe.

Actions managing policies, action catalogs, and permission mappings need special controls because they determine the meaning of other entitlements.

### 6.4. Semantic Versioning

If `service.restart` initially affects one instance and is later changed to restart an entire cluster, old approvals may no longer accurately reflect impact.

Manage:

- Action or execution contract versions.
- Definition owners.
- Who can change backend mappings.
- Impact testing on policies and approvals.
- How existing grants transition.

Do not alter an action's behavior under the same name and assume everyone approved the new capability.

## 7. Example: Granting Restart Privileges for a Production Service

### 7.1. Structured Request

An illustrative request:

~~~json
{
  "request_id": "PAM-REQ-3105",
  "action": "service.restart",
  "resource_id": "svc-prod-payments-02",
  "parameters": {
    "strategy": "graceful"
  },
  "reason_reference": "INC-3105"
}
~~~

This is not a product API. `strategy` is valid only if the adapter is designed to support that value with clear behavior.

The backend must resolve `resource_id` to a governed object. The caller must not choose an alternative program path, execution account, or command string.

### 7.2. Approval Scope

The system owner agrees to:

~~~text
Actor: engineer-17
Action: service.restart
Action contract: defined version
Resource: svc-prod-payments-02
Allowed parameters: strategy = graceful
Validity period: approved window
Execution path: governed PAM runner
Excluded: editing config, reading secrets, opening admin shell
~~~

Approval must bind to the request revision. If resource or action changes, old decisions must not be reused outside defined rules.

### 7.3. Illustrative Policy

~~~yaml
action_entitlement:
  id: "grant-example-3105"
  subject: "engineer-17"
  action: "service.restart"
  action_contract_version: "1"

  resource:
    id: "svc-prod-payments-02"
    environment: "production"

  parameter_constraints:
    strategy:
      allowed_values:
        - "graceful"

  activation:
    request_reference: "PAM-REQ-3105"
    current_approval_required: true
    approved_window_required: true
    suitable_authentication_required: true

  enforcement:
    route: "managed-service-runner"
    arbitrary_shell_input: false
    arbitrary_execution_identity: false

  evidence:
    record_decision_and_execution: true
    exclude_reusable_credentials: true
~~~

Configuration expresses only intent. Each constraint must be translated into effective checks and enforcement.

### 7.4. Operations That Must Still Be Denied

Holding the grant above does not mean being permitted to:

- Restart another service.
- Restart the entire cluster.
- Change `strategy` to an unapproved value.
- Call `service.config.update`.
- Check out the runner account's password.
- Open a shell under the technical account.
- Reuse the grant after the window.
- Execute under another person's identity.

That is the difference between task-scoped privileges and broad administrative privileges with a reminder to be careful.

## 8. Backend and Target System Enforcement

### 8.1. Check Before Side Effects

Conceptual flow:

~~~mermaid
flowchart TD
    A[Receive action request] --> B[Extract authenticated identity]
    B --> C[Resolve action, contract, and resource]
    C --> D[Validate parameters against schema and scope]
    D --> E[Evaluate grant, approval, time, and conditions]
    E --> F{Permitted?}
    F -- No --> G[Deny and log decision]
    F -- Yes --> H[Bind decision to normalized operation]
    H --> I[Execute via governed adapter]
    I --> J[Record result and reconcile state]
    J --> K[End or revoke privilege per lifecycle]
~~~

Do not partially execute an operation before checking permissions on the grounds of "needing to run it to know what the resource is." Reading metadata for resolution must also be designed according to privilege level and avoid unnecessary disclosure.

### 8.2. Do Not Rely Only on Command Name Strings

An allowlist of command names may be insufficient if users control arguments, paths, environment variables, or file contents used by the command.

Prefer:

- Structured inputs.
- Constrained parameter sets and values.
- Server-side resource mappings.
- Deterministic adapter behavior.
- Never concatenating arbitrary inputs into shell commands.
- Not letting callers choose an alternative runtime or binary.
- Controlling the actual target object at operation time.

If handling paths or resources that could change between check and use, mechanisms are needed to bind to the actual object. Comparing an initial path string alone may be insufficient.

### 8.3. Protecting Runner Identities

A runner may require higher technical privileges than the user to perform tasks. That creates an important trust boundary.

Prevent users from:

- Reading the runner's credentials.
- Modifying runner code or configuration.
- Calling internal endpoints bypassing checks.
- Selecting arbitrary execution accounts.
- Modifying parameters after a decision is made.
- Running directly under the same account via another path.

If the runner can be abused to execute work outside the caller's scope, the system becomes a privileged intermediary misused by proxy. Authorization checks must preserve the initiator's identity and intent rather than looking only at the runner's broad privileges.

### 8.4. Gateways Do Not See Every Action

A session-forwarding gateway may know a user is connected, without necessarily understanding every action inside a protocol or application.

If operations cannot be observed and controlled, do not claim action entitlements are enforced merely because the gateway has session logs.

A management API, restricted endpoints, or target-side controls may be required. State actual assurance levels and remaining gaps accurately.

## 9. Decision Evaluation and Avoiding Unintended Privilege Expansion

### 9.1. Authorization Pseudocode

~~~text
authorize_action(connection, request):
    actor = require_authenticated_principal(connection)

    action = resolve_known_action_contract(request.action)
    resource = resolve_managed_resource(request.resource_id)
    parameters = normalize_and_validate(action.schema, request.parameters)

    require(actor.is_active)
    require(resource.belongs_to_expected_environment)

    grant = find_effective_grant_matching_complete_tuple(
        actor,
        action,
        resource,
        parameters
    )

    require(grant.exists)
    require(no_applicable_deny_rule(actor, action, resource))
    require(grant.conditions_are_satisfied)

    require(approval_matches_current_request_and_contract(request, action))
    require(access_window_is_open)
    require(authentication_assurance_is_sufficient)

    return bounded_decision(
        actor,
        grant,
        action.version,
        resource.stable_id,
        parameters,
        current_policy_version
    )
~~~

The pseudocode expresses intent, not a complete implementation. Influencing attributes must come from trusted sources; do not populate actor or approval state from client-declared data.

### 9.2. Race Windows Between Decision and Execution

After checks, resources, privileges, or requests can change. Decisions must be bound to actual operations and handle versions or state when needed.

Approaches may include:

- Short-lived decisions with clear scope.
- Re-checking at enforcement points.
- Pinning request, grant, and action versions.
- Preventing clients from altering contents after receiving a decision.
- Revoking or invalidating unused decisions when conditions change.

No single mechanism fits every system. Changes must be shown not to push operations outside authorized boundaries.

### 9.3. Decision Caches Must Preserve Complete Context

Caching by username alone easily causes privileges on one resource to be misused for another resource.

A cache, if present, must distinguish factors affecting decisions such as action, resource, environment, policy version, and conditions. Cache age and invalidation mechanisms must align with revocation requirements.

Do not turn an old allow decision into permanent privilege when the policy service is unavailable.

### 9.4. Default Deny and Dependency Errors

If an action does not exist, parameters are invalid, mandatory attributes are missing, or conditions cannot be verified, the flow generally should not grant new privileges.

If emergency access is needed, use a dedicated path with its own policy. Do not map all errors to an admin action just to "ensure the task runs."

## 10. Batches, Retries, and Long-Running Operations

### 10.1. One Action Across Multiple Resources

A request to restart ten services requires evaluating scope for all ten. Do not check only the first item and run the whole batch.

One can choose a model:

- Execute only if all are authorized.
- Execute only the permitted subset and clearly report denied items.

Whichever model is chosen must be clearly defined and surfaced. Do not silently execute partially so operators think the entire system was handled.

Besides per-resource permissions, limits on count, rate, ordering, or concurrency impact may be needed.

### 10.2. Execution Count Limits

A grant may permit a certain number of operations per request. Under concurrent requests, counters must be managed consistently; do not let each worker read the same value and simultaneously permit.

Define whether the counter applies to initiations, successes, or another criterion. Do not let changing a request ID refresh the quota of the same grant.

### 10.3. Retries Must Not Cause Unintended Duplicate Actions

A timeout may occur after a restart has already begun. Resending immediately may trigger another restart.

Use operation identifiers, state reconciliation, and appropriate idempotency mechanisms. Reusing the same idempotency key with different payloads must be handled clearly, not treated as the same operation.

Idempotency alone does not guarantee "exactly once" across all distributed failures. Indeterminate outcomes must be tracked and reconciled rather than assuming not-run and retrying endlessly.

### 10.4. Initiation Privileges Differ from Job Execution Privileges

An action may spawn work outlasting the user's interactive access window.

Design must specify:

- Who may initiate.
- Under which identity the job runs.
- Scope and duration of the job.
- Who may view, cancel, or modify it.
- What happens when the user's grant expires.
- How job privileges or credentials are revoked.

Do not use a background job to keep a user's interactive privileges alive past the approved window.

## 11. Evidence and Change Governance

### 11.1. Record Both Decisions and Outcomes

A decision log should indicate:

| Category | Suggested Data |
|---|---|
| Identity | Initiator, authenticated principal, runner identity |
| Privileges | Grant, role or authoritative source, policy version |
| Action | Action and contract version |
| Scope | Resource identifier and environment |
| Conditions | Approval reference, window, check results |
| Execution | Operation ID, start time, outcome, and indeterminate states |
| Termination | Expiration, cancellation, revocation, and verification results |

Do not log secrets, tokens, or credentials in stored parameters. Actions carrying sensitive data need appropriate masking or separation rules.

An `ALLOW` decision does not prove the operation succeeded. A successful target restart also does not automatically prove prior authorization was valid. Link both.

### 11.2. Reconcile Approved Scope Against Reality

Checks can include:

- Was the executed action within the approved request?
- Did the actual resource match the identifier?
- Were parameters within bounds?
- Did the runner use a different account or access path?
- Were there operations after expiration?
- Did privileges or credentials persist after work ended?

Discrepancies must be handled by severity rather than merely logged as warnings and ignored.

### 11.3. Governing Privileges That Can Modify Privileges

Anyone allowed to edit action catalogs, policies, resource mappings, or runners can alter capabilities for many users.

Such changes should have:

- Clear delegation of authority.
- Segregation of duties where required.
- Impact checks.
- Versioning and history.
- Rollback capability.
- Monitoring for self-expansion of privileges.

A fine-grained action policy achieves little if users can remap an action to a full-privilege task.

## 12. Scenario: Supporting Operations Without Full Admin Privileges

A support team needs to handle unresponsive services. Previously, everyone was added to server administrator groups so they could restart services.

When moving to action-based entitlements:

1. System owners determine the team needs to view status and restart specific services.
2. The catalog separates `service.status.read`, `service.restart`, and `service.config.update`.
3. Support roles contain only appropriate grants on assigned services.
4. Production restarts require JIT activation and approval.
5. Backend accepts only defined service identifiers and parameters.
6. The runner executes bounded tasks; users do not receive runner credentials.
7. Every decision links to actual operations.
8. Activated privileges end with the window, and indeterminate results are reconciled.

During an incident, an engineer discovers configuration needs editing. They cannot use the restart action to inject another configuration change. The new request requires its own scope and decision.

If architecture still allows engineers to log in directly using full admin accounts on the same hosts, action boundaries do not yet cover that path. The organization must address related access paths or document limitations rather than only deploying a nicer portal.

The desired outcome is enabling the support team to do necessary work without holding broad administrative privileges for all situations.

## 13. Pre-Deployment Verification

Testing must cover both decisions and enforcement points.

| Scenario | Required Outcome |
|---|---|
| Subject has action but wrong resource | Denied |
| Subject has resource but wrong action | Denied |
| Has restart A and read B | Does not imply restart B |
| Role named operator contains unintended broad privileges | Detected during privilege reconciliation |
| Client changes actor identity in request | Cannot replace authenticated principal |
| Client chooses different resource after approval | Old decision does not apply automatically |
| Parameters exceed schema or scope | Blocked before side effects |
| Unknown action or unsuitable version | Does not enter allow branch |
| Calling API when UI button is hidden | Backend still checks permissions |
| Going via CLI or legacy endpoint | Corresponding controls apply, no bypass path |
| Editing resource tags to expand scope | Does not create out-of-policy privileges |
| Expired grant or approval | Does not initiate operations with stale privileges |
| Revoked while decision is unexecuted | Behavior matches published limits and mechanisms |
| Batch contains unauthorized resource | Handled per defined all-or-partial model |
| Retry after timeout | No unintended duplicate operations; reconciled |
| User attempts to pick arbitrary credential or runner | Blocked |
| Editing action definition increases impact | Change governance and related re-evaluation occur |
| Inspecting logs | Contains both decision and outcome, no secrets leaked |
| Work ends | Grants, jobs, and credentials handled per lifecycle |

Action-based entitlements help translate least-privilege intent into testable capabilities. To achieve this, privileges must maintain exact relationships among subject, action, resource, parameters, and conditions; backends must enforce those same boundaries; and PAM must track issuance, usage, and termination of access.
