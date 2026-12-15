# What is Identity Governance?

## 1. From successful login to justified access

A user successfully logging in with MFA only proves that the person passed the required authentication mechanism. It does not answer why they have permission to view payroll data, who approved that permission, whether the permission is still needed, or when it must be revoked.

**Identity governance** is the set of policies, responsibilities, processes, and information used to decide, monitor, and account for granting, maintaining, changing, and revoking the permissions of identities.

Within the scope of IAM, identity governance focuses on these questions:

- Who currently has access to which resources?
- What task or purpose does that permission serve?
- Who has the authority to decide and be accountable for that permission?
- Does the permission align with policy, risk level, and the principle of least privilege?
- When tasks or identity status change, how should permissions be adjusted?
- What evidence shows that the decision was executed and remains valid?

Subjects can be employees, contractors, partners, customers, or non-human identities such as service accounts and workloads. The specific scope depends on the organization's model; different identity types do not necessarily share the same approval workflow.

Identity governance is not a login protocol, nor is it merely a software product. Tools can automate entitlement collection, approvals, and reconciliation, but the organization must still define who decides what and based on which criteria.

## 2. Problems that identity governance solves

### 2.1. Accumulated permissions over time

When an employee switches projects, new permissions may be granted quickly while old permissions are not revoked. After multiple task changes, that person accumulates a larger set of permissions than their current needs require. This phenomenon is commonly called permission accumulation or *privilege creep*.

An account that still operates normally and has never been compromised can still carry excessive permissions. Therefore, identity security is not only about preventing strangers from logging in, but also about controlling the permissions of legitimate identities.

### 2.2. Unclear ownership of decisions

The operations team may know how to add a user to a group, but not know whether that person is allowed to approve payments. A direct manager knows an employee's tasks, but may not understand the technical meaning of the group `FIN-AP-APPROVER`.

Identity governance bridges these perspectives: technical permissions need clear business descriptions, owners, and approval rules. The person executing an operation is not automatically the person with authority to make business decisions.

### 2.3. Reports exist without justification

An account list shows who exists in an application. A group list shows part of the technical permissions. However, without mappings and decision history, an organization still struggles to explain why a person had access at a specific point in time.

Identity governance aims to connect the identity, account, permission, justification, decision-maker, validity period, and execution outcome into an auditable chain.

## 3. Place in the IAM landscape

IAM is a broad domain encompassing identity management, authentication, authorization, sessions, identity federation, and access lifecycle. Identity governance adds policy, accountability, and oversight to those mechanisms.

| Component or activity | Primary question | Relationship to identity governance |
|---|---|---|
| Authentication, MFA | Who is attempting to access, and do they meet authentication requirements? | Provides identification mechanisms; does not by itself prove permissions have business justification |
| Authorization via RBAC, ABAC, or other policies | Is this request allowed to be performed? | Enforces rules; governance manages justification, accountability, and the review of those rules, roles, and attributes |
| SSO, identity federation | How are trust relationships used to sign in to multiple applications? | Connects access; permissions within applications still require governance |
| Provisioning and deprovisioning | How are accounts and permissions created, updated, or revoked at the target? | Executes lifecycle decisions and provides results for reconciliation |
| Privileged access management | How is the use of high-impact permissions controlled? | Receives policies, owners, approval conditions, and validity periods; adds controls for sensitive access |
| Logging and monitoring | What happened, where, and when? | Provides evidence for reviews, investigations, and accountability |

The term **Identity Governance and Administration**, abbreviated **IGA**, emphasizes combining governance with the operational administration of identities and permissions. Feature boundaries vary across solutions; product names should not replace defining actual capabilities and responsibilities.

A system with strong authentication can still have weak governance if permissions are granted arbitrarily. Conversely, a strict approval workflow is not enough to protect data if the application does not properly enforce the decided permissions.

## 4. Core entities to understand

### 4.1. Identities and accounts

An **identity** represents a subject within a management scope. An **account** is the representation that the subject uses on a specific system. An employee may be associated with an SSO account, a separate administrative account, and accounts across multiple applications.

An email address should not be treated as a stable identifier across every system. Emails can change or be reassigned. Governance needs sufficiently reliable mapping to know which account belongs to which subject, in which tenant, and under which relationship.

An account without an identified owner is a gap that must be addressed. For service accounts, the owner is typically the team or person accountable for the application, along with its purpose and corresponding lifecycle.

### 4.2. Technical permissions and business-meaningful permissions

An *entitlement* is a unit of access that a system can manage, such as group membership, an application role, or a direct permission. This unit needs to be translated into concrete capabilities that decision-makers can understand.

Illustrative example:

| Entity | Technical representation | Meaning to present to approvers |
|---|---|---|
| Employee Minh | `subject-1042` | Employee responsible for expense reconciliation for team A |
| Application account | `expense:user-803` | Minh's account in the expense application |
| Permission | `expense.report.read` | View expense reports within the granted scope |
| Role | `expense-reviewer` | Set of permissions for reviewing expenses according to the role definition |
| Constraint | `department = A` | Access only data belonging to department A per policy |

A role with an understandable name does not guarantee appropriate contents. If a role also includes payment approval permissions beyond the recipient's needs, approving the role still creates excessive permissions.

### 4.3. Effective permissions can come from multiple paths

A subject's permissions can come from nested groups, roles, attributes, direct assignments, or inheritance relationships on resources. Removing one membership does not necessarily remove the permission if another grant path remains.

Governance needs to distinguish:

- **Requested access:** what the subject or requester wants to receive.
- **Approved access:** the decision specifying what is allowed to be granted, and under what conditions.
- **Actual (observed) access:** what is observed on the target system.
- **Effective access:** the resulting access capability formed when applying relevant policies and relationships at a given time and in a given context.

These datasets are related but not always identical. Discrepancies can arise from faulty connectors, out-of-band provisioning, or how permissions are aggregated at the target.

## 5. The access governance lifecycle

Identity governance is a continuous activity. Initial approval is only one part of the lifecycle.

```mermaid
flowchart TD
    A[Business need or identity change] --> B[Policy and risk evaluation]
    B --> C[Approve or deny]
    C --> D[Execute decision on target system]
    D --> E[Confirm and reconcile actual access]
    E --> F[Review ongoing need and retention conditions]
    F --> G[Retain, adjust, or revoke]
    G --> D
```

### 5.1. Identifying needs and policies

Permissions can originate from an individual request or be granted by policy to an eligible group. For example, employees in a department are granted access to basic collaboration tools when their employment relationship takes effect.

Automated provisioning does not mean governance is unnecessary. Automated policies must still have an owner, trustworthy input data, a defined scope, and revocation conditions.

### 5.2. Evaluation and decision

Decisions may consider current tasks, data sensitivity, resource scope, validity period, and other permissions the subject already holds. For high-risk permissions, an organization may require multiple authorized parties to review together.

A common control is **separation of duties**. For example, an organization may specify that the person who creates a payment order cannot approve that same payment order. This can be a control on actions or on permission combinations; the implementation must accurately reflect the business rule.

Approval is not a rubber-stamp button. Approvers need to understand the permission being granted, the reason it is needed, and the conditions they are accepting.

### 5.3. Execution and reconciliation

After approval, the provisioning system or operations team grants the permission on the target. Governance must track the result rather than treating an "approved" status as proof of "properly provisioned".

Similarly, a revocation request is not complete merely because a ticket was created. The state at the target must be verified and errors handled, even when the failure occurs outside the governance tool.

### 5.4. Review and revocation

Permissions must be re-evaluated when a subject changes jobs, a project ends, a contract expires, or a risk event occurs. Periodic reviews add the ability to detect permissions that are no longer appropriate but were not adjusted by event-driven flows.

An access review campaign typically requires accountable reviewers to decide to retain, modify, or remove permissions based on current information. Completing a review must include tracking the decisions that require execution, not merely counting responses received.

## 6. Who is accountable?

No single department can independently make the right decision for every type of permission. Accountability must be defined by resource and business scope.

| Role | Typical responsibilities |
|---|---|
| Application or data owner | Explain permissions, determine risk, and define access criteria within owned scope |
| Manager or work supervisor | Confirm business need and the recipient's relationship to the task |
| IAM or platform administration team | Manage mappings, integrations, and enforcement mechanisms; monitor sync errors |
| Information security team | Establish or co-develop control policies; monitor risks and exceptions |
| Access reviewer | Evaluate assigned permissions with appropriate information and authority |
| Independent auditor / assessor | Examine design and operational evidence of controls within assigned scope |

One person may hold multiple roles in a small organization, but responsibilities must still be clearly stated. Combinations that risk self-requesting, self-approving, and self-executing sensitive permissions must be evaluated under separation of duties policy.

Authoritative data sources must also be defined per attribute. The HR system may determine employee status, while a project owner determines project participation dates. A single source should not be assumed authoritative for every identity and every type of information.

## 7. Example: temporary access for expense review

Minh works in department A and needs to view expense reports to reconcile a project for two weeks. The request includes only viewing reports for that project, not editing vouchers or approving payments.

A governance flow may proceed as follows:

1. Minh selects a permission with a clear description, stating the purpose, project, and duration. The system identifies the correct identity and target account.
2. Policy checks the permission scope and mandatory prerequisites. The manager confirms the business need; the data owner decides on the permission according to organizationally defined authority.
3. After approval, the connector grants read access with the exact scope. The system records execution and reconciles actual permissions in the application.
4. If Minh leaves the project before the expiration date, this change triggers evaluation and early revocation per policy. If there is no change, the permission expires according to the approved validity period.
5. The revocation outcome is verified. Evidence shows who decided, what scope was granted, when the permission took effect, and when it was removed.

An illustrative record might contain:

```yaml
requestId: req-2048
subjectId: subject-1042
targetAccountId: expense-user-803
entitlement: expense.report.read
scope: project-example
businessReason: Project expense reconciliation
approvalDecision: APPROVED
grantResult: CONFIRMED
validity: Two weeks per approved decision
revocationResult: NOT_YET_DUE
```

This is a data example to illustrate the model, not a standard schema for any protocol. In a real implementation, explicit effective and expiration timestamps, decision-maker identifiers, timestamps, and change history are required. Approval state and execution state must be stored so previous events are not overwritten or lost.

If Minh logs in with MFA but is mistakenly granted application-wide administrative permissions, authentication may still work properly while governance and permission scope enforcement have failed.

## 8. Evidence must be sufficient to reconstruct decisions

A snapshot of the current entitlement list does not always answer who had access at the time a past event occurred. For accountability, identity history, decisions, and execution outcomes must be linked over time.

Useful information includes:

- Identifiers of the subject, account, tenant, and resources within relevant scope.
- Decided permission, scope, grant source, and validity period.
- Business justification, decision-maker or policy, and attached conditions.
- Timestamps for request, approval, application, and verification.
- Subsequent changes, reviews, exceptions, and revocation decisions.
- Discrepancies between desired state and target state, along with remediation.

Logs should not contain passwords, tokens, or credential secrets. Permissions to read and modify evidence must also be controlled so those performing changes cannot arbitrarily alter history to conceal actions.

Having evidence supports inspection and accountability; it does not automatically prove every policy is correct or every external requirement has been met. First, one must identify which control needs to be proven and which evidence is genuinely relevant to that control.

## 9. Exceptions must also be governed

A special need may not fit standard roles or rules. If an organization accepts an exception, it must record the authorized approver, justification, scope, risk, compensating controls, and review or expiration date.

Exceptions must not become permanent permissions merely because no one came back to check. For emergency access, the workflow may differ from normal processes, but it still requires limits, monitoring, and post-use review under defined policy.

Service accounts are also not exceptions by default. Even without an interactive human login to approve each time, they still require an owner, purpose, permission scope, and lifecycle signals to know when changes or revocations are needed.

## 10. Measuring effectiveness and avoiding common misconceptions

A governance program provides value when actual permissions better match needs and discrepancies are detected and addressed responsibly. The volume of approval requests alone does not reflect that outcome.

Trackable metrics include the percentage of permissions with clear owners and descriptions, unmapped accounts, overdue unrevoked permissions, revocation execution latency, discrepancies found during reconciliation, and pending review decisions awaiting execution. Scope and measurement definitions must be established before comparing metrics.

| Misconception | Better perspective |
|---|---|
| Having SSO and MFA means access is fully governed | SSO and MFA address parts of access; business justification and permission lifecycle still require management |
| Approved means properly provisioned | Execution and actual permission scope at the target must be verified |
| Having RBAC removes the need for reviews | Roles, memberships, and role contents can all become inappropriate over time |
| Only taking a permission snapshot at audit time is enough | Changes and evidence must be tracked over time, not just state at a single point |
| Permissions granted directly by administrators fall outside governance | That is a grant source that must be observed, reconciled, and handled per policy |
| Identity governance is only for humans | Service identities and workloads also have permissions, owners, and lifecycles requiring governance |

Identity governance binds technical permissions to purpose, decision authority, and accountability over time. Well-governed access must be explainable as to why it exists, verifiable in the scope it is enforced, and adjusted or revoked when the basis for granting it no longer holds.
