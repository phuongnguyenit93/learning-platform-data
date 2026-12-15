# Access Request

## 1. Access requests in identity governance

An **access request** is a structured request for an identity to use a resource with specified permissions, scope, and duration. This process turns a business need into an auditable decision: who needs what permission, why they need it, who has the authority to approve it, and whether provisioning actually occurred.

For example, Minh on the analytics team needs to read revenue reports for project A for two weeks. An appropriate request is not "give Minh access to the finance system," but "grant read permission for project A revenue reports, in the designated environment, from start time to end time, for a specific task."

In Identity Governance, access requests connect three components:

- **Business need:** the reason the identity needs to perform the work.
- **Governance rules:** eligibility conditions, authorized decision-makers, scope limits, and time limits.
- **Execution:** creating or updating accounts, assigning permissions, verifying outcomes, and revoking according to the decision.

The form or approval button is merely the interface of the process. The value of an access request lies in translating the decision into the appropriate permissions on the target system while preserving evidence throughout the lifecycle.

## 2. How do access requests differ from authentication and authorization?

The three activities below address different questions:

| Activity | Primary question | Example |
| --- | --- | --- |
| Authentication | Who is accessing, and how did they prove their identity? | User logs in with MFA |
| Access request | Should the subject be granted a permission to perform a job? | Manager and data owner review a report-viewing request |
| Authorization | At the time of execution, is the subject allowed to perform this action on this resource? | API checks whether the caller has permission to read project A reports |

A user who has logged in successfully does not automatically have the right to request any permission or self-approve their own request. Similarly, an approved request does not mean the application has provisioned the permission, and a granted permission does not mean every future access attempt is permitted.

If policy requires reading data only from managed devices, approving a permission group does not replace the device check when accessing the data. In an ABAC model, relevant attributes must still be managed and evaluated according to policy.

## 3. Participating roles and responsibilities

One person may hold multiple roles in an organization, but the workflow must clearly distinguish the responsibilities of each role for each request.

| Role | Primary responsibility |
| --- | --- |
| Requester | Declare the need, select the correct target, and provide justification |
| Beneficiary — recipient person or identity | The entity that will receive permissions if the request is executed |
| Manager or sponsor | Confirm business need and appropriate working relationship |
| Resource/data owner | Decide on usage of resources under their responsibility |
| Application/role owner | Explain permission meaning, maintain mappings, and grant conditions |
| Policy engine or controller | Evaluate conditions, risks, and permission conflicts per policy |
| Provisioning executor | Perform granting or removing permissions on target systems |
| Monitor/auditor | Review evidence and adherence to published processes |

The requester may ask for access for themselves or on behalf of someone else if permitted. The two cases must be recorded differently; the beneficiary's name must not be substituted in a way that makes the audit trail appear as if that person requested it themselves.

Managers typically know what tasks personnel are performing, while data owners know whether permitting data use is appropriate. One approval does not automatically substitute for the other if policy requires both.

For workload identities, the requester is usually the application owner or service owner. The process should link permissions to a managed workload identity and an accountable owner, rather than granting permissions to a personal account and sharing credentials with the application.

## 4. Accurately describing requested permissions

### 4.1. Requestable access catalog

An access catalog is a directory of permissions, roles, or access packages that users can request within policy scope. A catalog entry needs enough information for requesters and approvers to understand the impact of a decision.

For example, the display name "Finance Access" is too broad. "View project A revenue reports on the analytics system" tells more, but still needs to specify the permission ID, environment, data, and operation limits.

An entry can describe:

- Stable ID and clear business name.
- Target application, resource, and environment.
- Permitted actions and significant excluded actions.
- Eligible population allowed to request.
- Owners and approvers.
- Prerequisites, such as training or an active project relationship.
- Default duration, maximum duration, and renewal method.
- Sensitivity level, permission conflicts, and additional control requirements.
- Mapping to groups, roles, permissions, or attributes on the target system.

Business names need to link to versioned mappings. If a role is expanded from "read-only" to "read and modify," an old approval for the read-only version must not automatically become consent for the new scope.

### 4.2. Required information fields

A request typically requires the following data groups:

| Group | Example | Purpose |
| --- | --- | --- |
| Identity | Requester ID, beneficiary ID, working relationship | Identify who requests and who receives permissions |
| Resource | Resource ID, application ID, environment | Avoid mistaking resources or environments |
| Permission and scope | Entitlement ID, project A, read action | Express the minimum scope to grant |
| Timing | Start time, end time, time zone | Prevent temporary permissions from becoming indefinite |
| Need | Justification, task or project code | Support need evaluation and traceability |
| Conditions | Eligibility attributes, policy version | Evaluate the request in the right context |
| Decision and execution | Approver, timestamp, provisioning outcome | Prove the decision and actual result |

The justification should indicate the work to be completed, not just "urgent" or "per manager request." Do not put passwords, private keys, access tokens, or unnecessary customer data into the justification field.

The identities of the requester and beneficiary must be matched using managed IDs. Display names and email addresses can change, collide, or be reassigned.

## 5. Lifecycle of an access request

A common flow can be represented as follows:

```mermaid
flowchart TD
    A["Submit request with scope and duration"] --> B["Validate data, identity, and prerequisites"]
    B --> C{"Does policy allow continuing?"}
    C -- No --> D["Reject or request additional info"]
    C -- Yes --> E["Route decision according to policy"]
    E --> F{"Validly approved?"}
    F -- No --> G["Denied, approval expired, or canceled"]
    F -- Yes --> H["Re-validate before execution"]
    H --> I["Provision permission on target system"]
    I --> J["Read back and verify result"]
    J --> K["Monitor active permission"]
    K --> L["Expired, lost eligibility, or revoked"]
    L --> M["Remove permission and verify revocation"]
```

This is a conceptual flow. Not every request requires the same number of approval steps, but decisions must follow published policy and have evidence.

### 5.1. Intake and input validation

The system checks that the permission exists in the catalog, the recipient is still valid, the duration is within limits, and the requester has authority to request for that recipient.

A request missing information can be returned for completion. Unknown data must not be turned into default approval. If a valid permission owner or approver cannot be found, the request must be held in an appropriate state and escalated for handling, not auto-provisioned.

### 5.2. Policy evaluation

Checks may include:

- Whether the recipient still has an appropriate employment or project relationship.
- Whether the permission already exists and from which source it was granted.
- Whether the requested permission conflicts with existing permissions.
- Whether scope, duration, and environment align with sensitivity level.
- Whether prerequisites are met.
- Whether the request falls under special review or is prohibited.

Policy may allow auto-granting low-risk permissions when clear conditions are met. This is still a policy-based decision requiring recorded justification and version; it is not bypassing governance.

### 5.3. Approval

The workflow routes the request to the appropriate authorized person with details on the business need, existing permissions, impact of new permissions, duration, and relevant warnings.

Approvers can approve, deny, or request more information per workflow. To reduce scope or shorten duration, the decision must be recorded as an explicit final scope. Do not provision a different permission variant that neither the request record nor the recipient can identify.

### 5.4. Provisioning and verification

After approval, the system executes the change on the target system. A "request received" response from a connector is not enough to prove the permission exists.

The final state must be read back or equivalent evidence collected according to integration capabilities. If the permission spans multiple systems, each part needs its own execution state.

### 5.5. Expiration, revocation, and renewal

When the expiration arrives or the recipient loses eligibility, the permission must be handled per policy. Marking expired on the request portal does not prove the application removed the permission.

Renewal is a new decision or an explicitly managed extension. Do not silently extend access just because the user is still using the system or because the connector has not run.

## 6. Risk-based approval and segregation of duties

The number of approvers does not by itself measure security. What matters is whether approvers have the right authority, sufficient information, and independence as required by policy.

Example of classification in a hypothetical organization:

| Request type | Decision approach that may apply |
| --- | --- |
| Basic access for eligible project members | Automatic per approved policy or approved by project owner |
| Read access to restricted data | Business need confirmation and data owner decision |
| Write access to critical business data | Additional impact scope and permission conflict evaluation |
| Production administrative access | Privileged workflow, short duration, and appropriate additional controls |
| Access creating a policy-prohibited conflict | Reject; do not let a routine approval override a prohibition |

This is a design example, not a mandatory rule for all organizations.

**Segregation of Duties (SoD)** separates duties to prevent a single subject from holding a combination of permissions capable of executing and concealing a transaction or improper action. For example, policy may forbid one person from both creating a vendor and approving payments to that vendor.

SoD checks must consider the effective permission combination, not just the requested role name. A person can receive permission components from multiple applications or different groups.

If two requests are approved concurrently, each request might not see the permission the other is about to grant. To prevent the final result from violating policy, the system must consider relevant pending changes and re-check immediately before provisioning. Depending on design, sequential coordination by identity or conflicting permission group may be needed.

SoD exceptions, if permitted by policy, must have separate decision authority, justification, scope, duration, and compensating controls. One approver clicking "approve" does not automatically grant an exemption from all policies.

## 7. Preventing approval paths from becoming self-grant paths

Several controls must be explicitly reflected in the workflow:

### 7.1. Separating requester, beneficiary, and approver

If policy prohibits self-approval, the system must check both the requester and the beneficiary against the decision-maker under policy conditions. Comparing names on a form is not enough.

When a manager requests access for subordinates, do not assume submitting the request substitutes for all required approvals. The workflow must specify which role is satisfied and which role still requires an independent decision.

### 7.2. Managing delegation and approver substitution

Delegation must have a scope and validity period. Delegates must not exceed the delegated authority; substituting an approver must also not eliminate independence requirements.

If an approver leaves, loses their role, or no longer owns the resource, pending requests must be rerouted based on current data. Timeouts may trigger reminders, escalation, or expiration, but must never turn into approval merely because no one responded.

### 7.3. Protecting decision integrity

Approval must bind to a specific version of the request: beneficiary, resource, permission, scope, and duration. Significant content changes after approval must be re-evaluated.

For example, read permission in a test environment cannot be approved and then edited into admin permission in production while keeping the approval signature. The same applies when the permission ID stays the same while the underlying mapping or permission meaning changes significantly.

## 8. Approved does not mean provisioned

Separating decision state from execution state helps prevent inaccurate reporting.

| State dimension | Example | Meaning |
| --- | --- | --- |
| Decision | PENDING, APPROVED, DENIED, CANCELED | Where the request stands in review |
| Provisioning execution | NOT_STARTED, IN_PROGRESS, PARTIAL, VERIFIED, FAILED | To what extent permissions were actually applied |
| Permission lifecycle | SCHEDULED, ACTIVE, EXPIRED, REVOKING, REVOKED | Whether the permission is active or being revoked |

These names are only examples, but avoid a single "DONE" status that obscures different meanings.

If a request is approved but the target account has not been created yet, the outcome may be awaiting provisioning. If two of three permissions are granted, the outcome is partial, not full success.

Immediately before execution, confirm the decision remains valid:

- The request has not been canceled or superseded.
- Start and end times are still appropriate.
- The recipient remains eligible.
- The permission version and scope match the decision.
- No blocking policy conflict has arisen.
- The approval has not expired per organizational rules.

The interval between approval and provisioning can be long enough for context to change. Re-validation reduces errors where a decision was valid at review time but is no longer valid at application time.

## 9. Example of a scoped, time-bound request

The data below illustrates a logical record, not a product schema or configuration:

```yaml
requestId: AR-1042
revision: 1
requesterId: person-073
beneficiaryId: person-073
relationshipId: employment-073-a
access:
  catalogItemId: finance-project-report-reader
  catalogVersion: 3
  resourceId: revenue-reporting
  environment: production
  scope:
    projectIds:
      - project-a
  operations:
    - read
validity:
  startsAt: "2027-01-11T09:00:00+07:00"
  endsAt: "2027-01-25T09:00:00+07:00"
businessReason: "Reconcile project A revenue figures for task ANALYTICS-208"
decision:
  status: PENDING
fulfillment:
  status: NOT_STARTED
```

This model highlights important limits: one project only, read-only, exact environment, and specific timeframe.

If the target system only has a "read all projects" group, the connector must not silently use that group to fulfill the above request. The workflow must either provision the exact scope or return that the request cannot be fulfilled with current mappings. Granting broader permissions requires a corresponding request and decision.

If Minh already has read access to project A from a valid job role, the system must distinguish "no change needed to effective access" from "created a new time-bound grant." Without grant-source management, the expiration step could mistakenly remove permissions still validly held from another source.

## 10. Resilient execution and grant-source management

### 10.1. Idempotency and retries

Connectors can time out even though the target system already granted the permission. When retrying, avoid creating duplicate grants, sending unnecessary repeated notifications, or extending validity beyond the decision.

A stable operation ID tied to request ID, revision, beneficiary ID, and target action can be used. Before and after sending commands, the system compares actual state to determine what work remains.

Retries need limits and an escalation mechanism to an owner. Simply re-issuing commands repeatedly cannot fix a wrong mapping, a non-existent target permission, or a target account locked due to termination.

### 10.2. Effective permissions can have multiple sources

An entitlement can come from a job role, project access, and a temporary request. Revoking one source does not automatically allow deleting all remaining sources.

Therefore, grant records should link to the decision source, scope, and duration. When one source expires, the system recalculates effective permissions per policy and remaining valid sources, then applies appropriate changes.

Conversely, permissions should not be kept merely because an old record of unclear origin remains. Reconciliation must detect expired sources where the permission still persists.

### 10.3. Handling partial outcomes

When provisioning across multiple systems, partial states can occur. The workflow must know whether parts can exist independently or must be treated as a conditional bundle.

If rollback is needed, undo only changes that the request actually created and that are still allowed to be removed. Do not delete pre-existing permissions or permissions granted by another valid decision during processing.

Compensation can also fail. The status and owner of the remaining parts must be retained, rather than recording "rollback succeeded" just because a revocation command was sent.

## 11. Modifying requests, canceling requests, and emergency access

An unprovisioned request can be canceled per policy. However, if the connector has partially executed, canceling the record does not automatically undo target system effects. Actual state must be checked and corresponding revocation actions generated.

When changing scope, beneficiary, or duration, create a new revision and re-determine required decisions. Prevent tasks from old revisions from continuing to provision permissions after a new revision has superseded them.

For emergency needs, a separate approved workflow may exist with time limits, justification logging, alerting, and post-use review. "Emergency" should not be an option allowing requesters to bypass all controls on their own.

For special privileges, access requests are often part of a just-in-time provisioning workflow. Activation conditions, validity duration, additional authentication, and activity logging must align with the organization's privileged access management mechanisms.

## 12. Evidence and operational metrics

A traceable record needs to connect the chain:

```text
Business need
    -> request revision
    -> data and policy used for evaluation
    -> decision-maker or automated mechanism
    -> provisioning operations
    -> verified state at target system
    -> modifications, expiration, and revocation
```

Timestamps should express time zones or be normalized consistently. Records should indicate who acted in which role, which content the decision applied to, and which evidence confirms execution.

Request information may contain HR data or sensitive business details. Permissions to view records, edit, approve, and administer workflows must be segregated. UI administration should not implicitly allow altering approval history without an audit trail.

Several useful metrics:

| Metric | What it can reveal |
| --- | --- |
| Decision wait time by permission type | Bottlenecks at approvers or input information |
| Time from approval to verified provisioning | Connector or execution workflow issues |
| Number of partially fulfilled or failed requests | Gap between decisions and system state |
| Number of overdue unrevoked permissions | Risk of temporary permissions becoming long-lived |
| Rate of scope changes after submission | Unclear catalog items or guidance |
| Number of decisions returned due to missing info | Quality of forms and evaluation data |
| Number of permissions without valid decision source | Missing reconciliation, out-of-band grants, or bad source data |

Short processing times do not automatically prove quality. Bulk approvals without understanding permission impact can make speed metrics look better while control quality drops.

## 13. Common mistakes

| Mistake | Consequence | Appropriate approach |
| --- | --- | --- |
| Requesting technical group names without understanding inner permissions | Broad or unintended permissions granted | Use a catalog with business descriptions and managed mappings |
| Not separating requester and beneficiary | Incorrect accountability trail, unintended self-approval | Record and validate both identities separately |
| Requiring only manager approval for all permissions | Bypasses data owner authority and relevant policies | Route based on resource type and risk |
| Checking SoD on a single request in isolation | Final permission combination may violate policy | Consider effective permissions, pending changes, and pre-provisioning checks |
| Modifying content after approval while keeping old decision | Provisioned permissions differ from what was reviewed | Bind decisions to specific revisions and scopes |
| Marking complete immediately upon approval | Masks failed or unexecuted provisioning | Separate decision, execution, and permission lifecycle |
| Setting a duration on the form without removing target access | Permissions persist past expiration | Track revocation tasks and verify outcomes |
| Removing an entitlement without considering other sources | Removes permissions still validly granted | Manage grant sources and recalculate effective permissions |
| Allowing resubmission to bypass a denied/prohibited decision | Creates a policy bypass | Enforce consistent checks across all provisioning channels |

A well-managed access request does not end at approval. It must maintain the link between business need, decided scope, actual permissions, and termination of access when the basis for use no longer exists.
