# Separation of duties

## 1. What is separation of duties?

**Separation of duties**, abbreviated **SoD**, is the principle of dividing potentially conflicting tasks or permissions so that no single subject controls an entire sensitive process alone.

In IAM, the issue is not only whether a user has permission. A person might be granted individually legitimate permissions, yet when combined, those permissions enable them to create, approve, execute, and conceal a privileged change on their own.

For example, Lan creates a request to grant production admin rights to an account. If Lan can simultaneously self-approve the request, invoke the permission-granting API, and delete the audit trail of the operation, the entire control loop rests in one person's hands. Having every endpoint check "has admin role" does not resolve that conflict.

SoD establishes constraints such as ensuring a requester cannot approve their own request, a policy editor cannot unilaterally release sensitive changes, or a permission administrator cannot arbitrarily alter their own audit trail.

NIST control AC-5 emphasizes identifying duties to be separated and designing access privileges to support that separation. [NIST SP 800-53 — AC-5, Separation of Duties](https://csrc.nist.gov/CSRC/media/Projects/risk-management/800-53%20Downloads/800-53r5/SP_800-53_v5_1-derived-OSCAL.pdf).

The goal of SoD is to reduce the likelihood of privilege abuse and create an opportunity to catch errors before a change takes effect. It does not guarantee prevention of all collusion among multiple people or every case where related accounts are compromised together.

## 2. How does SoD differ from least privilege, MFA, and audit?

| Control | Core question | Example in IAM |
|---|---|---|
| Least privilege | Which permissions does the subject actually need? | Support staff can only initiate a recovery workflow, not read all data |
| Separation of duties | Which duties should not reside in the same subject or the same decision? | The creator of a privilege request cannot approve that same request |
| MFA | Is there sufficient authentication assurance for the subject as required? | Additional authentication before approving production permissions |
| Audit | Can we know who did what, when, and on which object? | Record requester, approver, and executing workload |
| Access review | Are existing permissions still appropriate? | Review conflicting permission combinations over time |

These controls complement each other. Lan completing MFA may still be someone prohibited from approving a request Lan created. Recording an audit log after an action also does not replace a constraint that must block the action before execution.

Least privilege limits each subject's permissions based on need. SoD adds constraints on **permission combinations**, **workflow roles**, and **action history**. A set of permissions may be needed for general work yet still be disallowed from completing both conflicting steps of the same request.

## 3. Three common constraint scopes

### 3.1. Static separation of duties: constraints at role assignment

With static SoD, the system prevents the same subject from receiving a conflicting combination of roles within a defined scope.

For example, an organization's policy specifies for the production environment:

```text
policy_editor and policy_release_approver are two conflicting roles.
A person must not hold both roles simultaneously within that scope.
```

Checks must occur when assigning roles, changing groups, changing inherited roles, or updating a mapping that could yield equivalent permissions. If only directly assigned roles are checked while inherited roles are ignored, conflicts can still form.

Scope matters greatly. An organization might allow someone to be an editor in a test environment and an approver in production if their policy permits it. Do not automatically turn a resource-scoped conflict into a platform-wide ban, nor conversely ignore the scope that needs protection.

### 3.2. Dynamic separation of duties in RBAC sessions

In the RBAC model, dynamic SoD can constrain which roles may be activated within a session: a person may be assigned multiple roles, but cannot activate conflicting roles simultaneously in that session. Static SoD examines role assignment relationships; dynamic SoD examines active roles in a session. [NIST — Role Based Access Control FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs).

For example, someone is assigned both operational and review roles for different tasks, but must choose the appropriate role for the current session. The system prevents simultaneous activation of a policy-prohibited role set.

However, a session-level constraint does not automatically stop someone from creating a request in session A and signing in to session B to approve that same request. If the business requirement is for two independent people to participate, history and identity must also be checked at the workflow level.

### 3.3. Separating actors per request or transaction

At the workflow level, a common constraint is:

```text
The approver of request X must differ from the creator of request X.
```

For high-privilege changes, policy may also prohibit the beneficiary from approving or require multiple independent approvers. This condition relies on request data and participation history, not only on the active role of the current session.

Someone switching roles, opening another browser, or creating a new session is still the same person with respect to that constraint. Changing one's current role does not erase having created the request earlier.

In implementation documentation, explicitly state whether SoD is enforced on role assignment, per session, or per workflow. Loosely saying "SoD is in place" can mask that the control only covers one of these scopes.

## 4. Maker-checker and number of approvers

**Maker-checker** is an arrangement where one party prepares a change and another party reviews and approves it with proper authority. An IAM flow may add an execution step performed by a controlled workload.

```text
Requester
        ↓
Independent approver
        ↓
Workload executes the approved change
        ↓
Record outcome and audit
```

The number of people and each person's role must be clearly defined. Labels like "two-person control" or "multi-step approval" are not precise enough for implementation.

| Illustrative policy | Creator | Mandatory approvers | Minimum distinct people across these two groups |
|---|---|---|---|
| No self-approval, one independent approver | One person | One other person | Two |
| No self-approval, two independent approvers | One person | Two distinct people different from creator | Three |
| Dual specialist group approval | One person | One person from group A and one from group B, with clear independence requirements | Depends on policy; if two distinct approvers are required, minimum three |

In a policy requiring two distinct approvers, one person belonging to both groups does not count as two people. Clicking approve twice by the same person also does not produce two independent approvals.

The beneficiary may differ from the requester. If the goal is to prevent self-granting privilege, checking only `approver != requester` may still be insufficient: the beneficiary could ask someone else to submit the request and then approve it themselves. For sensitive operations, explicitly define whether the beneficiary is excluded from the approver set.

## 5. Designing a controllable access request

Suppose the system allows requesting temporary administrative permissions in a tenant. A request must capture enough target and scope detail so the approver knows exactly what they are authorizing.

```yaml
accessRequest:
  id: request-204
  version: 3
  tenantId: tenant-an-phu
  environment: production
  requesterPersonId: person-lan
  beneficiarySubjectId: user-minh
  beneficiaryPersonId: person-minh
  roleId: production_operator
  roleDefinitionVersion: 12
  resourceScope: service-document
  requestedExpiresAt: "2026-06-01T12:00:00Z"
  reason: Xu ly su co theo pham vi duoc giao
  state: SUBMITTED
```

This is illustrative data, not a standard schema. The timestamp, role, and scope are invented for the example.

Attributes such as requester, beneficiary, tenant, role, role definition version, resource, and expiration must come from verified sources or be validated with proper authority. Do not accept a client-asserted `requesterPersonId` to bypass a non-self-approval condition.

### Approvals must be bound to exact content

If Huy approves read access for one hour, and the request is subsequently changed to administrative access for one day, the old approval must not carry over to the new content.

One design pattern is binding approvals to the request version and security-relevant content. When tenant, beneficiary, role, scope, duration, or key parameters change, the system creates a new version and requires re-approval per policy.

Role versions must also be considered. Keeping the same `roleId` while adding more permissions to the role definition after approval can result in granted permissions differing from what was reviewed. The system must pin versions or re-evaluate that change before execution.

A content fingerprint can help detect tampering or divergence, but an arbitrary hash supplied by the caller does not prove request validity. Source data, approvals, and fingerprint computation or verification still need protection from unauthorized modification.

### Request states must be ordered

```text
DRAFT → SUBMITTED → APPROVED → EXECUTING → APPLIED
             ├── REJECTED
             ├── CANCELLED
             └── EXPIRED
```

This is an illustrative state model. Error states or result-verifying states may be needed when integrating external systems. The core point is that permissions must never be granted from a draft, an expired request, or an unapproved version.

## 6. Server-side and execution-time enforcement

Hiding the "Approve" button from the requester only improves UI ergonomics. Users can still call the API directly, so constraints must live at the server-side enforcement point.

Pseudocode example for an approval step:

```text
function approveAccessRequest(requestId, submittedVersion, authenticatedActor):
    actor = resolveTrustedActorAndPerson(authenticatedActor)

    transaction:
        accessRequest = loadRequestForUpdate(requestId)
        require accessRequest.state == SUBMITTED
        require accessRequest.version == submittedVersion
        require accessRequest.isNotExpired(serverTime)

        require actor.isActive
        require actor.canApprove(accessRequest.tenantId,
                                 accessRequest.environment,
                                 accessRequest.resourceScope)
        require actor.personId != accessRequest.requesterPersonId
        require actor.personId != accessRequest.beneficiaryPersonId
        require meetsAuthenticationConditions(actor, accessRequest)

        require noApprovalFromSamePersonForThisVersion(actor, accessRequest)
        saveApprovalBoundToRequestVersion(actor, accessRequest)

        if enoughEligibleDistinctApprovers(accessRequest):
            setState(accessRequest, APPROVED)

        persistAuditEventOrDurableOutbox()
```

This pseudocode applies an illustrative policy prohibiting both the creator and the beneficiary from approving. It is not a complete implementation and does not dictate the approver count for every request type.

At execution time, the system must re-verify that the request still matches the version, has not expired, its approvals satisfy active policy, and the intended permissions do not exceed grantable limits. In this example, the approver must still remain eligible under policy at execution time; if eligibility was revoked, the system requires re-evaluation or re-approval.

Approval does not automatically create permissions across boundaries. Two people approving a request to grant a platform-level role inside a tenant still does not make that request valid if the tenant has no authority over that role.

### Concurrency, duplicate counting, and repeated execution

Two API requests may arrive concurrently to record an approval or execute an approved request. Locking or version checks must be combined with appropriate data constraints.

For instance, a uniqueness constraint on `(requestId, requestVersion, approverPersonId)` can prevent the same person from being counted twice for the same version. Approval counts must be based on distinct eligible people, not row counts or button clicks.

Execution also needs an operation identifier so retries do not grant permissions a second time or inadvertently extend duration. A retry of the same request should preserve the approved expiration time rather than recalculating "two more hours from now".

If permissions are written to an external directory or system, a local database transaction does not automatically cover the external operation. A durable execution-intent record, idempotent handling, and result reconciliation may be needed. Do not mark `APPLIED` merely for enqueuing a command before confirming the target change.

## 7. One person, multiple accounts, and indirect grant paths

### 7.1. Two accounts are not necessarily two independent people

One person may own a standard account and an administrative account. If policy requires the approver to differ from the creator, comparing two usernames may be insufficient.

The system needs a reliable link between accounts and the underlying subject that policy intends to separate, such as a managed internal personnel identifier. Do not infer independence merely from two different email addresses or account IDs.

If impersonation or acting-on-behalf features exist, both the real actor and the represented subject must be preserved. A person must not switch display context to another account and become an "independent" approver for a request they created themselves.

Shared accounts undermine attribution and individual accountability. Having two shared credentials does not satisfy the meaning of two independent people if the same individual can use both.

### 7.2. Inherited roles, groups, and direct permissions

SoD checks must cover effective permissions, not just role names visible on one screen. Conflicts can emerge through:

- Directly assigned roles.
- Roles inherited from another role.
- Nested groups or mappings from an IdP.
- Permissions assigned directly outside the main role flow.
- ABAC attributes that users are allowed to edit themselves.
- Temporary permissions or delegations from others.

For example, Lan is not directly assigned `policy_release_approver`, but is added to a group mapped to that role. If conflict checks only run in the role-assignment API, the group-change path can bypass the constraint.

When modifying role definitions or mappings, the impact on existing subjects must be examined. A role change can create widespread conflicts without any individual role-assignment operations occurring.

### 7.3. SoD can span multiple systems

Someone might submit a request in the IAM portal, alter approval data via another admin tool, or call a directory API outside the workflow. Therefore, control scope must examine all related execution paths, not just a single isolated application.

If a requester also holds permission to modify the code or policy of the workflow itself without independent control, they can disable the non-self-approval condition. Administrative permissions over the SoD mechanism itself must also be separated and appropriately monitored.

## 8. The executing workload is not automatically a second approver

A workflow often uses a service account or workload identity to apply permissions after approval. Automating the execution step can reduce the need for humans to hold standing privileged credentials.

However, if Lan creates a request and a bot controlled by Lan automatically approves all of Lan's requests, the system does not have an independent approval step merely because the bot uses a different account ID.

If policy requires an independent approver, the bot may only execute valid approval results. If an organization allows auto-approval for a low-risk permission type, that is a separate automation policy that must be explicitly defined, not reported as having two human participants.

The executing workload needs permissions narrow enough to only apply approved requests within the permitted tenant, role catalog, scope, and duration. Do not allow callers to submit an arbitrary different permission payload while presenting an approved request ID.

Workload credentials and permissions to alter workload configuration also need protection. If any requester can obtain the execution credential to call the directory directly, the approval workflow becomes purely optional.

## 9. Emergency exceptions and accountability

SoD can slow down an operation when an approver is unavailable. For emergencies, an organization can design a dedicated procedure, but must clearly define what constitutes an exception and who is authorized to use it.

A controlled exception might include narrow permission scope, mandatory expiration, justification, alerts to monitoring teams, protected auditing, and post-incident review by an independent party. Exact conditions depend on the system; do not use a generic "emergency" button letting any requester grant themselves unbounded permissions.

Post-incident review does not turn a self-executed action into pre-action approval. Reporting must distinguish normal controlled access from exception-based access.

Auditing for an SoD workflow generally needs to link:

- Request ID, version, and security-relevant content.
- Requester, beneficiary, real approver, and represented subject if applicable.
- Basis of authority, conditions, and approval timestamp.
- Executing workload or human along with the target system outcome.
- Reasons for rejection, modification, cancellation, expiration, or exception usage.

People authorized to grant privileges should not be able to arbitrarily edit or delete the trail of that process. Audit data must be protected with separate permissions and appropriate storage mechanisms. Do not write passwords, full tokens, or execution credentials into audit events.

For sensitive changes, the design must avoid scenarios where permission is written successfully while all approval or audit evidence is lost. Transactions, outbox patterns, and external system reconciliation must be chosen according to the actual architecture.

## 10. End-to-end scenario: temporary production access

Lan submits a request to grant the production operator role to Minh in tenant An Phu. The example's policy requires two distinct approvers, including a security representative and a resource owner. Neither the requester nor the beneficiary may approve.

Huy belongs to the security group, and Mai is the resource owner. A valid flow could be:

1. Lan submits the request with the exact Minh, tenant An Phu, role, resource scope, and duration.
2. Huy reviews the current version's content and approves within their scope of authority.
3. Mai approves the same version; the system verifies Mai differs from Huy, Lan, and Minh.
4. The workload re-checks the request state, approver eligibility, and grant limits before execution.
5. The system confirms the target change, records the outcome, and revokes the permission upon expiration per the designed mechanism.

The following variations must be handled properly:

| Variation | Expected result |
|---|---|
| Lan uses a different admin account belonging to Lan to approve | Not counted as an independent person |
| Minh has approve permission but is the beneficiary | Denied per the example's policy |
| Huy belongs to both groups and clicks approve twice | Counts as only one person; insufficient for two approvers |
| Lan changes the duration or role after Huy approves | Old approval is not used for new content |
| Role keeps the same name but sensitive permissions are added | Version check or re-evaluation required before granting |
| Huy's approval eligibility is revoked before execution | Does not execute based on an approval no longer meeting example policy |
| Two workers pick up the same request concurrently | Does not create duplicate grants or extend beyond approved content |
| Caller changes tenant to Binh Minh | Does not apply An Phu's approval to another tenant |

In this flow, "having two approvals" is only part of the condition. The system also needs to confirm the right two people, the right authority, the right content, the right scope, and the right timing.

## 11. Verifying SoD effectiveness in operations

Testing should cover both allowed and prohibited paths, rather than merely checking whether the approve button appears for an approver.

Important test cases include direct and group-based role conflicts, activating conflicting roles in a session, self-approval via another session, self-approval via a linked account, modifying a request after approval, expired approvals, revoked approver eligibility, and concurrent processing of multiple requests.

Paths outside the primary UI must also be tested, such as APIs, admin CLIs, role imports, group syncs, and background tasks. A direct permission-granting path bypassing the workflow can render all UI checks insufficient.

Useful operational signals include the count of unresolved conflicting permission combinations, active exceptions, how long temporary permissions linger after expiration, and target changes lacking reconciliation with an approved request.

SoD also needs review when roles, groups, organization structures, or integrated systems change. A previously conflict-free configuration can become conflicted after a group is mapped additional permissions or a role's permissions are expanded.

## 12. Self-check questions

1. Why does successful MFA not allow someone to self-approve a request that policy prohibits them from approving?
2. How do static SoD, active-role session SoD, and workflow-level constraints differ?
3. When does `approverAccountId != requesterAccountId` still fail to meet the requirement of two independent people?
4. Which details must an approval be bound to in order to prevent granted content from differing from approved content?
5. Why must the executing service account and permissions to modify the workflow also be within SoD control scope?

Separation of duties divides permissions and responsibilities so that no single subject completes an entire sensitive chain of actions alone. Its effectiveness depends on trustworthy identities, properly scoped constraints, protected workflow history, and consistent enforcement across all relevant grant paths.
