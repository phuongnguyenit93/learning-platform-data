# Distinguishing Automated Actions from Actions Requiring Approval

An Internal Developer Platform (IDP) empowers developers to perform many tasks themselves that previously required filing tickets with platform or operations teams: creating repositories, requesting databases, provisioning namespaces, configuring pipelines, deploying services, and adjusting resources. Automation reduces wait times and repetitive work, but it does not mean every action should execute the moment a user clicks a button.

Some operations have a small blast radius, are easily reversible, and fall within pre-approved limits. The platform can verify permissions, check policies, and execute automatically. Other operations can affect production, sensitive data, administrative privileges, major costs, or multiple teams. They require an additional decision from an authorized approver before execution.

In `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, good design clearly separates which operations are automated, which conditions must be verified, and which cases require approval. The goal is to process routine requests quickly while ensuring high-risk changes have an accountable decision maker and decision evidence.

## 1. Automation and Approval Solve Two Different Problems

Automation answers the question: **"Can the system execute this operation consistently and safely according to predefined rules?"** Approval answers the question: **"Has an authorized person or role accepted this specific change in the current context?"**

An operation can be executed automatically once it meets conditions pre-approved by the organization. For example, a team is allowed to create development databases within quota and standard configurations. The system verifies identity, permissions, quota, region, and policy, then provisions the database without needing someone to approve each request.

Another operation may require a case-by-case decision. For example, exposing an Internet-facing connection to a production endpoint can increase the attack surface. The platform needs to check the configuration, evaluate policy, and require sign-off from an authorized person before applying it.

Crucially, automation and approval are not opposites. A workflow can automatically gather information, validate conditions, prepare the change, send an approval request, and execute automatically once approved. Humans decide where judgment is needed; the system handles the steps that can be standardized.

## 2. Distinguishing Authentication, Authorization, Policy Evaluation, and Approval

These four concepts are often lumped into a single "permission check" step, yet they serve distinct purposes.

| Mechanism | Question | Example |
|---|---|---|
| Authentication | Who is sending the request? | User signs in through the identity provider and holds a valid session |
| Authorization | What actions is this identity allowed to perform on which resources? | A member of `team-finance` may create databases in the team's project |
| Policy evaluation | Does the request satisfy rules, limits, and mandatory conditions? | Database must be in an allowed region, have backups, and stay within quota |
| Approval | Has an authorized person signed off on this specific change? | Production environment owner approves a quota increase above threshold |

A valid request typically must pass the appropriate checks in sequence. Being authenticated does not mean a user has permission to modify every resource. Having permission to act does not mean the request complies with policy. A request that complies with policy may still require approval if policy mandates that an accountable person accept the specific risk or cost.

Nor does approval replace policy. Approvers should not be able to arbitrarily bypass mandatory controls with a single "Approve" click. If policy allows exceptions, that must be a separate process with explicit scope, authority, expiration, and evidence.

## 3. Criteria for Classifying Operations

Do not classify operations solely by resource name or the screen where the user acts. The same action type can carry different risk levels depending on environment, blast radius, data, privileges, and reversibility.

For example, creating an empty development database within quota can be automated. Creating a production database containing sensitive data, requiring connectivity across multiple networks, or incurring major cost may require additional approval. Therefore, the decision should be based on the attributes of the specific request.

### 3.1. Blast Radius

Ask whether the change affects one user, one service, one team, one environment, or the entire platform. Changing a private namespace configuration usually has a smaller scope than modifying a cluster-wide network policy. Operations capable of disrupting multiple tenants require stricter controls.

### 3.2. Data Sensitivity

Operations involving public or test data carry different risks from personal, financial, authentication, or retention-regulated data. Reading, exporting, sharing, deleting, or altering access to sensitive data must be evaluated against applicable data policies.

### 3.3. Permissions and Privilege Level

Operations using the service's or team's own permissions typically carry lower risk than granting cluster admin rights, creating broad-privilege service accounts, or modifying identities that can reach multiple systems. Privilege-escalation actions require tight controls, time bounds, and traceability.

### 3.4. Reversibility

A change is easily reversible if the old configuration is saved and rolling back causes no data loss. Deleting data, revoking encryption keys, making incompatible schema changes, or exposing endpoints to the Internet may be difficult to fully reverse. Recovery difficulty is a key factor in deciding whether approval is needed.

### 3.5. Financial and Capacity Impact

Creating small resources within quota can be automatic. Significantly increasing node counts, provisioning GPUs, scaling up large databases, or enabling high-cost services can exceed planned budgets. Consider upfront cost, recurring cost, lifetime, and the cost-bearing unit.

### 3.6. Obligations and Policies

Some operations must comply with audit, data protection, change management, or separation-of-duties requirements. If policy requires prior approval, the workflow must enforce that condition even when the operation appears technically simple.

### 3.7. Degree of Standardization

Operations with clear templates, limits, and automated testing are good candidates for automation. Novel changes lacking standard processes or requests stepping outside the golden path may require review to understand their impact beforehand.

## 4. Reference Classification Matrix

The table below serves as a starting point for policy design. Organizations should adjust it according to actual risk, obligations, and operating models.

| Request Characteristics | Typically Suitable Handling | Examples |
|---|---|---|
| Small scope, in sandbox or development, easily reversible, within quota | Automatic after permission and policy checks | Create development namespace, create repository from template |
| Standard operation, tested, low or medium risk, clear limits | Automatic and audited; optionally notify owner | Create staging database with standard config, provision queue within quota |
| Impacts production but follows a controlled release pipeline | Automatic when mandatory gates pass; policy-based approval if required | Deploy to production through an approved pipeline |
| Large impact, hard to reverse, exceeds cost threshold, or affects multiple teams | Requires approval before execution | Major capacity expansion, shared network change, deleting a production database |
| Changes to privileged access or sensitive data access | Approval with separation of duties or heightened controls | Grant admin rights, export sensitive data, alter access policies |
| Non-standard request or requiring risk acceptance | Exception review via a dedicated process | Use a deployment region not yet on the supported catalog list |

Do not assume every production action requires someone clicking approve. A production deployment can be automated if the change passes tests, policy gates, and the organization's accepted release controls. Conversely, an action in a test environment may still require approval if it accesses production data or grants broad permissions.

## 5. Examples of Automated Operations

Operations suited for automation usually have a clear purpose, validated inputs, published limits, safely repeatable execution, and observability.

### 5.1. Creating a Repository from a Template

The user selects a supported template and enters the service name and owning team. The IDP authenticates the user, verifies permission to create repositories in the target namespace, checks that the name is unused, and validates metadata. If valid, the workflow creates the repository, applies team permissions, registers it in the service catalog, and returns the link.

This can usually be automated because conditions are standardized and outcomes are verifiable. If the user wants to create a repository in an organization or team they do not manage, the request must be rejected or routed to the appropriate access-request process.

### 5.2. Creating Development Resources Within Quota

A team requests a development database using a standard configuration. The IDP verifies the owner, environment, quota, allowed region, backup policy, and cost limit. When all conditions pass, the system provisions the database, creates a secret reference, and records the resource relationship in the catalog.

Users do not need to wait for individual database approvals if the organization permits teams to self-manage development resources within defined limits. If the request exceeds quota or selects a disallowed region, the workflow stops and explains which condition failed.

### 5.3. Deploying via the Golden Path

A pipeline can automatically run linting, tests, dependency scanning, artifact builds, policy checks, and staging deployments. For production, the pipeline can proceed automatically if the change meets release criteria and the organization's control model allows it. Automation reduces manual effort and maintains the same process across all deployments.

### 5.4. Scaling Within Allocated Limits

A service can automatically increase replicas or storage within approved quota and autoscaling policies. The system monitors usage and adjusts capacity to meet load. When crossing allowed thresholds or incurring substantial cost, the workflow can require review or additional approval.

## 6. Examples of Operations Requiring Approval

Approval is appropriate when an authorized person must review context, accept the impact, or confirm separation of responsibilities.

### 6.1. Changing Shared Networking

A team requests opening an Internet port on a shared load balancer or adding rules allowing traffic across multiple namespaces. The change can affect multiple services and introduce new attack surfaces. The workflow should collect source, destination, port, protocol, business justification, duration, and affected services. After policy checks pass, the network owner or security role reviews before execution.

### 6.2. Granting Privileged Access

Requests for cluster admin rights, production secret read access, or sensitive data access require heightened controls. Approval should be scoped to a specific task, least privilege, and time-bound. Where appropriate, use temporary access (just-in-time access) instead of permanent grants.

### 6.3. Deleting Production Data

Deleting a database, bucket, or business dataset may not be fully recoverable. The workflow must verify owner, dependencies, backups, retention, legal hold requirements, and service decommissioning plans. An authorized person must confirm scope and timing before deletion executes.

### 6.4. Exceeding Quota or Significantly Increasing Cost

A team requests multiplying database capacity or provisioning high-cost nodes. The system can estimate expected cost, check budgets, and route the information to the cost owner or authorized manager. Approval should capture duration and recurring cost, not just initial creation cost.

### 6.5. Policy Exceptions

If a service needs a region, data class, or configuration outside standard guidelines, the request must state justification, scope, risk, and mitigating controls. An authorized policy or risk owner decides on the exception. Exception approval should not be treated as permanent immunity; it needs an expiration date and review plan.

## 7. Attribute-Based Approval Decisions

A good policy model does not hardcode "resource type = approval" for every case. It evaluates attributes of the request and its context.

For instance, two requests to create a database:

| Attribute | Case A | Case B |
|---|---|---|
| Environment | Development | Production |
| Data classification | Test data | Sensitive financial data |
| Size | Small, within quota | Large, exceeds quota |
| Network access | Internal to namespace | Multiple networks and external partners |
| Backup / retention | Development default | Specific retention and recovery requirements |
| Handling | Automatic after policy checks | Requires data owner and cost owner approvals per policy |

To make decisions, a policy engine can inspect:

- `environment`: development, staging, or production.
- `data_classification`: type of data the resource handles.
- `resource_scope`: resource scope and number of affected consumers.
- `requested_privileges`: permissions the operation uses or newly grants.
- `estimated_cost`: one-time and recurring costs.
- `reversibility`: ability to roll back and recover.
- `policy_exception`: whether the request falls outside standard baselines.
- `change_window`: deployment timing and conditions.
- `owner` and `approver_role`: accountable roles.

There is no need to invent a complex risk score. A clear, explainable, and tested set of rules is usually easier to govern than a composite score where nobody understands why a request was routed for approval. If a risk score is used, publish its factors, thresholds, handling for missing data, and model owner.

## 8. Request and Approval Workflow Architecture

A workflow typically includes intake, validation, policy evaluation, an automatic or approval decision branch, execution, and result recording.

```mermaid
flowchart TD
    A[User submits request] --> B[Authenticate identity]
    B --> C[Check permissions and inputs]
    C --> D[Evaluate policy and risk]
    D -->|Invalid| E[Reject and explain]
    D -->|Auto-allowed| F[Execute automatically]
    D -->|Approval required| G[Create approval request]
    G --> H[Authorized approver reviews]
    H -->|Deny| I[Notify reason]
    H -->|Approve| J[Re-check conditions]
    J --> K[Execute change]
    F --> L[Verify result]
    K --> L
    E --> M[Record audit]
    I --> M
    L --> M
    M --> N[Notify status]
```

### 8.1. Structured Request Intake

Requests should capture ID, requester, service, resource, environment, action, desired state, justification, duration, and data required for evaluation. Avoid using a single free-text box for everything, as it is hard to validate and apply policies consistently.

### 8.2. Automated Checks Before Routing for Approval

Before sending a request to an approver, the workflow should perform all automatable checks: identity, submission permissions, schema, quota, scope, policy, and impact estimation. This ensures approvers receive a standardized request instead of having to hunt down basic details themselves.

### 8.3. Selecting the Right Approver

Approvers must have authority over the change type and affected scope. A cost owner can approve costs; an environment owner can approve production changes; a security owner can approve control exceptions. Do not send every request to a generic admin group if that group lacks context or decision authority.

### 8.4. Re-Checking Before Execution

Conditions can change while waiting for approval: quota may have been consumed, resources deleted, configuration versions updated, or the requester's permissions revoked. After approval, the system must re-evaluate critical conditions and confirm the request still matches what was approved.

If the content changes significantly after approval, re-approval must be required. Never use an old approval to execute a change with a different scope or impact.

## 9. Request States

Clear states help users see where a request stands and who needs to act.

| State | Meaning | Next Action |
|---|---|---|
| Draft | User is preparing the request | Complete data and submit |
| Submitted | Request has been received | System validates and evaluates |
| Validating | Checking permissions, policy, and data | Wait for check results |
| Rejected | Conditions unmet or rejected | Review reason and revise or submit a new request |
| Auto-approved | Permitted by policy for automatic execution | Workflow begins execution |
| Pending approval | Waiting for an authorized person | Approver reviews within deadline |
| Approved | Signed off by approver | Re-check conditions and execute |
| Approval denied | Approver declined | Display reason and next options |
| Executing | Applying the change | Monitor progress |
| Succeeded | Operation finished and result verified | Return resource or change details |
| Failed | Execution failed | View error, safely retry, or escalate to support |
| Expired / Cancelled | Timed out or cancelled | Submit a new request if still needed |

State names may vary across systems, but "approved" must be distinguished from "successfully executed." Someone clicking Approve does not mean the resource has been created or the configuration applied.

## 10. Designing the Approver Experience

Approvers need enough information to decide without investigating from scratch. An approval request should present:

- Requester and owning team.
- Specific action, target resource, and affected environment.
- Current values and proposed values.
- Business justification and target completion time.
- Permission and policy check results.
- Blast radius, dependencies, and affected consumers.
- Estimated cost or capacity impact, if applicable.
- Rollback capability, backups, and recovery plan.
- Related requests or supporting evidence.
- Approval deadline and what happens on expiration.

Approvers need clear choices: approve, reject with a reason, or request more information. There should never be an "Approve" button that does not show the exact change that will be executed.

If a request is rejected, the reason must be specific enough for the requester to know how to fix it. For example, "does not comply with policy" is less helpful than "requested public access on a production database; policy only permits private endpoint connections."

## 11. Separation of Duties and Avoiding Rubber-Stamping

For high-risk operations, the requester should not approve their own request when policy requires independent oversight. This is the principle of separation of duties.

Ways to apply it:

- Requester and approver must be two distinct identities for designated change types.
- The approver must belong to an authorized role or group for the corresponding resource and environment.
- Security changes require review by security-accountable staff or control owners.
- Large cost changes require approval by the cost owner or budget holder.
- Privileged access may require two approvers or additional confirmation depending on risk level.

Do not require two approvers for every task. The number and roles of approvers should be proportional to the impact. If every minor request requires multiple approvals, wait times grow without adding meaningful control value.

Approvals must also be substantive. Approvers need adequate information, reasonable time, and the real ability to reject. If approvers routinely click approve out of habit because they do not understand the change, the workflow has become a rubber-stamp formality.

## 12. Deadlines, Reminders, and Pending Request Handling

Approval requests need reasonable deadlines. A request may expire if context changes or it is no longer needed. The workflow should remind approvers based on priority, provide escalation paths when overdue, and keep the requester informed of status.

Key principles:

- Define response SLAs by risk level and urgency.
- Remind approvers before the deadline expires.
- Escalate to backup roles if the primary approver is unavailable.
- Automatically expire requests after a published window if no decision is made.
- Never treat silence as implicit approval for high-risk changes.
- When a request expires, require the user to resubmit if conditions may have changed.

For operations permitted to run automatically, do not fabricate a fake approval record just for an audit trail. Instead, record the policy evaluation result and the executing identity. The audit record of an automated decision differs from that of a human-approved decision.

## 13. Execution Safety After Approval

An approval is only meaningful if the workflow executes the exact change that was reviewed. Protect the link between request content, decision, and final execution.

### 13.1. Freezing the Approved Content

When routing for approval, create a version or snapshot of key attributes: resource, environment, configuration, network scope, estimated cost, and accountable owner. If the user edits those fields, the prior approval no longer applies to the new content.

### 13.2. Re-Checking Conditions

Right before execution, verify current permissions, policy, quota, resource state, and approval validity. This prevents scenarios where a user loses permissions after submitting a request yet the workflow still executes under stale privileges.

### 13.3. Idempotency and Retries

If the workflow times out after the target system has already applied the change, retries must not create duplicate side effects. Use a request ID or idempotency key, persist step state, and check actual state before repeating an operation.

### 13.4. Rollback and Recovery

For reversible changes, identify the previous configuration, recovery steps, and rollback triggers. For irreversible operations such as data deletion, require backups, scope verification, waiting periods, or additional confirmation according to policy before execution.

### 13.5. Audit Logging

Audit records should capture the requester, approver, role, timestamp, approved content, policy result, workflow version, executed actions, and outcome. Do not log secrets or unnecessary sensitive data. Evidence must be sufficient to reconstruct who decided what and what the system did.

## 14. Emergency Procedures and Break-Glass

Severe incidents may require rapid action bypassing standard approval flows—for instance, revoking compromised credentials or blocking a risky network flow. A break-glass mechanism allows a designated role to perform emergency actions under bounded conditions.

Break-glass must not become a convenient shortcut for routine work. It requires:

- An allowed list of emergency actions and eligible roles.
- Strengthened authentication and mandatory justification.
- Least privilege, short duration, and a defined resource scope.
- Audit logs that cannot be deleted or altered by the actor.
- Immediate notification to accountable owners and teams.
- Post-incident review within a defined timeframe.
- Revocation of temporary privileges and verification that the system has returned to a controlled state.

If execute-first, review-later is permitted, policy must explicitly define emergency criteria and accountable roles. Do not apply this mechanism to requests simply because a user writes "urgent."

## 15. End-to-End Example: Database Scaling Request for `invoice-api`

Suppose `team-finance` operates `invoice-api` and wants to increase staging database capacity for load testing.

**Case A: Increase within quota.** The user has permissions on the service, selects staging, and enters a capacity within the team's quota. The IDP authenticates, checks policy, capacity, and estimated cost. If all pass, the workflow updates the configuration automatically, verifies database readiness, and updates the catalog. Audit records the request and policy result. No per-request human approval is needed.

**Case B: Exceeds quota and incurs significant recurring cost.** The user requests capacity beyond the limit. The IDP calculates estimated cost, identifies the cost owner, and sends an approval request. The approver sees current size, new size, testing justification, required duration, and post-test scale-down plan. Once approved, the workflow re-checks quota or executes the authorized quota adjustment before applying the change.

**Case C: Requesting production data access.** If the team wants to copy production data into staging, that is a different request from capacity scaling. Policy must evaluate data classification, masking, access permissions, and retention. It may need to be rejected if conditions are unmet, or require approval from the data owner and security owner per policy. Having approval to increase capacity does not imply approval to access production data.

This example illustrates that decisions depend on purpose, environment, data, cost, and permissions. Do not attach a single blanket approval rule to all database requests.

## 16. Measuring Workflow Quality

A good workflow reduces wait times while preserving control quality. Measure both automated and approval-gated flows.

| Metric | How Measured | Meaning |
|---|---|---|
| Auto-fulfillment rate | Share of valid requests completed automatically | Indicates how many routine tasks are genuinely self-service |
| Approval rate | Share of approval-required requests that are approved | Helps spot policies or guidance producing invalid requests |
| Approval lead time | Time from approval request sent to decision made | Measures human approval wait time |
| End-to-end fulfillment time | Time from submission to verified completion | Measures actual experience including execution time |
| Rejection rate by reason | Share of rejections grouped by reason or policy code | Identifies permission, input, or policy issues |
| Manual intervention rate | Share of workflows requiring unplanned operator intervention | Evaluates automation level and reliability |
| Approval expiry rate | Share of requests expiring without a decision | Reveals approver shortages or unrealistic SLAs |
| Change failure rate | Share of changes causing errors or needing rollback | Tests decision and execution quality |
| Policy violation / incident rate | Number of violations or incidents tied to an action type | Evaluates control effectiveness |

Analyze by action type, environment, team, and risk level. High approval lead time may point to missing approvers, incomplete requests, or unnecessary steps. Low auto-fulfillment rate may indicate unstandardized processes; do not inflate automation rates by dropping mandatory checks.

Pair guardrail metrics with speed metrics. For example, faster provisioning should be tracked alongside mis-permission rates, configuration incidents, and budget overruns. The goal is to reduce friction for valid requests, not to maximize the raw count of automated actions.

## 17. Common Pitfalls

**Requiring approval for every operation.** This creates queues, diminishes self-service value, and forces approvers to wade through low-risk requests. Automate standard tasks within defined bounds.

**Automating without checking context.** An operation allowed in development may be disallowed in production. Policies must evaluate environment, data, privileges, cost, and scope.

**Confusing authorization with approval.** Having permission to act does not mean risk has been accepted; having approval does not grant a workflow permissions beyond allowed boundaries.

**Letting requesters self-approve high-risk changes.** This defeats control independence when policy requires separation of duties. Define approver roles and check identity conflicts.

**Approvals unbound to specific content.** If configuration changes after approval, the workflow might execute something the approver never reviewed. Snapshot the request and re-check before execution.

**Not distinguishing approved from succeeded.** Users assume a change is complete while the workflow has failed. Display approval status and execution status separately.

**No deadlines or escalation.** Requests hang indefinitely. Set SLAs, reminders, escalation paths, and expiration rules.

**Using break-glass for routine work.** Emergency paths lose their meaning and become hard to control. Restrict conditions, privileges, duration, and mandate post-use review.

**Measuring speed while ignoring quality.** Increasing automation rates at the cost of incidents or overly broad permissions is a bad outcome. Track guardrail and incident metrics alongside fulfillment time.

## 18. Design Checklist

- [ ] Each action type has a clear purpose, scope, and owner.
- [ ] Authentication, authorization, policy evaluation, and approval are separated.
- [ ] Decisions to automate or require approval are based on specific risk and context.
- [ ] Criteria include blast radius, data, privileges, reversibility, cost, and obligations.
- [ ] Automated tasks have bounds, idempotency, state tracking, and audit.
- [ ] Requests requiring approval contain sufficient data for approvers to decide.
- [ ] Approvers hold proper authority and respect separation of duties where needed.
- [ ] Approved content is frozen or versioned.
- [ ] Workflows re-check permissions, policies, and state before execution.
- [ ] Approved and succeeded are distinct states.
- [ ] SLAs, reminders, escalation, and expiration exist.
- [ ] Break-glass uses least privilege, short duration, and post-use review.
- [ ] Audit captures decisions and outcomes without storing secrets.
- [ ] Metrics cover speed, quality, incidents, and manual intervention rates.

## 19. Applied Exercise

Select five actions in an IDP: create repository, create staging database, increase production quota, open shared network rule, and grant secret read access. For each action, identify the environment, owner, blast radius, data, privileges, reversibility, and cost impact. Then decide which actions can be automated, which require approval, and who holds decision authority.

Design a workflow for one approval-required action. Describe the inputs users must provide, the automated checks before routing for approval, what the approver sees, the conditions re-checked after approval, and the resulting state if execution fails. Finally, choose one speed metric and one guardrail metric to evaluate effectiveness.

## Conclusion

An IDP should automate standard operations that have clear scope and fall within permitted limits, while requiring approval when changes carry risks, impacts, costs, or obligations needing authorized sign-off. Decisions must reflect the context of each request and be enforced consistently through authentication, authorization, policy, workflow, and audit. When users understand why a request runs automatically or waits for approval, and approvers have adequate information and accountability, the platform can cut wait times while maintaining reliable controls.
