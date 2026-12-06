# Exceptions with Approvers, Expiration Dates, and Justification

Policy as Code (PaC) helps organizations apply consistent security, operational, and governance rules to IaC configurations. In practice, however, valid needs may arise that do not yet satisfy current policies: a legacy service needs to temporarily maintain a connection path, a migration requires additional permissions for a short window, or a workload cannot immediately transition to a standard configuration. If a policy blocks unconditionally without an exception mechanism, teams may be forced to bypass the pipeline or weaken shared policies in ways that undermine controls for every system.

A policy exception allows a specific case to be handled differently from the general rule within an approved scope and duration. A responsible exception must clearly record **which policy is waived, which resource it applies to, why the exception is needed, who approved it, how residual risk is controlled, and when the exception expires**. An exception is not an indefinite right to ignore policy.

In the **DEVOPS_IAC_FUNDAMENTALS** module, IaC describes desired infrastructure state; Policy as Code checks constraints against configurations, plans, and actual state. The exception mechanism balances operational needs against shared standards while preserving traceability, reviewability, and revocability.

## Why Is Exception Management Necessary?

A policy is usually designed to protect the majority of systems. Yet certain cases have specific contexts:

- A legacy application does not yet support private endpoints and needs a public endpoint during migration.
- A migration workflow needs extra read/write permissions during a deployment window.
- A service needs to open a specific port to an authenticated partner during a transition phase.
- A new resource type is not yet fully supported by scanners or the policy engine.
- An incident recovery action requires temporarily relaxing a constraint to restore service.
- An attribute is managed automatically by the platform and cannot yet meet the current check pattern.

Without an exception workflow, teams may create uncontrolled bypasses: turning off policies, adding wildcard allowlists, using personal credentials, or deploying outside pipelines. These practices destroy consistency and leave reviewers unaware of why a violation was permitted.

A controlled exception workflow provides a transparent path: recording the need, assessing risk, securing approval from the right person, applying compensating controls, bounding time, tracking, and closing the exception once no longer needed.

## What Is an Exception and What Is It Not?

A **policy exception** is a deliberate decision permitting a defined resource, change, or scope to deviate from a specific rule for a documented duration or set of conditions.

Exceptions must be distinguished from several other situations:

| Situation | Nature | Handling |
| --- | --- | --- |
| Approved exception | A specific case is allowed to deviate from policy | Record scope, reason, approver, compensating controls, and expiry |
| False positive | The tool flags a violation even though actual configuration complies with policy | Fix the rule/scanner or input data; store verification evidence |
| Policy not fit for purpose | A general rule fails to reflect valid architectural needs across many systems | Review and update the policy through governance workflow |
| Temporary waiver | A decision to waive a control for a bounded period | Manage as a time-bound exception with an owner |
| Unauthorized bypass | Disabling or circumventing checks without a valid decision | Investigate, restore enforcement, and log an incident |
| Control not applicable | The rule does not apply to that resource type or environment | Express applicability conditions in the policy; do not create fake waivers |

Do not use exceptions to mask a false positive that can be fixed in the policy. Conversely, do not alter a general policy just so a single resource is allowed to violate it. Choosing the right handling avoids accumulating unnecessary waivers.

## Principles of a Responsible Exception

### 1. Specific and Narrowly Scoped

Exceptions must be tied to a specific policy ID, resource address or resource ID, environment, and attributes. Avoid waiving an entire policy for a project, account, or repository when the need pertains to a single resource.

For example, instead of “allow public ingress in production,” an exception description can permit a specific load balancer to receive HTTPS from the Internet during a transition window while SSH/RDP remain prohibited.

### 2. Backed by Business or Technical Justification

The justification must explain why immediate compliance is infeasible or why the exception is necessary to achieve a valuable goal. “Need to deploy fast” or “the pipeline is blocking” is not sufficient justification.

A strong justification states:
- Which service, migration, or incident requires the exception.
- Why standard compliant options cannot be used immediately.
- Consequences if the exception is not granted.
- Alternatives considered and why they were unsuitable.
- Work required to retire the exception.

### 3. Accountable Owner and Approver

Every exception must have an owner responsible for reducing risk and completing remediation. The approver must hold authority over the type of risk being waived, such as a security owner, data owner, or service owner.

Requesters should not self-approve their own exceptions when organizational policy requires separation of duties. For exceptions affecting sensitive data, public exposure, or administrative privileges, require an approver from the appropriate control function.

### 4. Time-Bound with Automatic Expiration

Every exception should have start and end timestamps. The duration must be proportionate to the required work and risk. Do not set far-future expiration dates simply to avoid renewals.

Upon expiration, the exception must automatically become inactive in policy evaluation. Pipelines should deny or require re-evaluation if the resource still violates policy. Do not rely on the owner remembering to manually delete a waiver line.

### 5. Compensating Controls

When standard controls cannot yet be applied, alternative measures must reduce risk. Examples:
- Restrict source CIDRs and ports rather than opening everything.
- Use WAF, rate limits, authentication, or mTLS for public endpoints.
- Increase logging, alerting, and access monitoring.
- Use short-lived credentials and restrict principals.
- Permit changes only during maintenance windows.
- Use network segmentation or allowlists at another layer.
- Increase review and state verification cadence.

Compensating controls require evidence and an owner. A single line stating “monitored” is insufficient without specifying metrics, alerts, recipients, and actions on anomalies.

### 6. Evidence and Auditability

Exceptions should link to the request, incident, risk assessment, approval, policy result, and remediation ticket. These artifacts help answer who authorized it, why, and under what conditions.

## Minimum Fields of an Exception Record

An exception record should be stored as structured, machine-checkable data. Example:

~~~yaml
id: EXC-2026-0042
policy_id: network.no_public_admin_ingress
status: approved

scope:
  environment: production
  account: prod-platform
  region: ap-southeast-1
  resource_address: aws_security_group.api_edge
  resource_id: sg-0123456789abcdef0
  attributes:
    protocol: tcp
    port: 443
    source_cidr: 0.0.0.0/0

reason:
  summary: Public HTTPS is required for the approved customer API endpoint.
  business_context: Migration ticket MIG-2048
  alternatives_considered:
    - Private endpoint is not yet supported by the external client.
  risk_assessment: Public exposure is limited to TLS HTTPS on the designated edge group.

ownership:
  requester: team-api-platform
  owner: service-api-owner
  approver: security-duty-approver
  approval_reference: SEC-APR-8821

validity:
  starts_at: "2026-12-02T09:00:00Z"
  expires_at: "2026-12-16T09:00:00Z"
  review_at: "2026-12-09T09:00:00Z"

compensating_controls:
  - TLS is required at the load balancer.
  - WAF managed rules and rate limits are enabled.
  - Access logs and high-risk request alerts are enabled.

remediation:
  ticket: MIG-2048
  target_state: Move the client to the private endpoint.
  due_date: "2026-12-14"
~~~

This is an illustrative organization-defined schema, not a default format of Terraform, OPA, or any cloud provider. Fields must be adapted to the actual exception management system.

Key fields:

| Field | Purpose |
| --- | --- |
| id | Unique identifier for referencing and auditing |
| policy_id | Identifies the exact rule being waived |
| status | Distinguishes draft, pending, approved, expired, revoked, or rejected |
| scope | Constrains environment, account, region, resource, and attributes |
| reason | Explains the need, context, and alternatives considered |
| requester | Person/team making the request |
| owner | Person accountable for risk handling and remediation |
| approver | Person with authority to approve |
| approval_reference | Link to the approval decision or ticket |
| starts_at / expires_at | Validity time boundaries |
| review_at | Checkpoint when re-review is required prior to expiration |
| compensating_controls | Alternative risk-reduction measures |
| remediation | Work and due date to retire the exception |

Do not store secrets, tokens, private keys, or unnecessary personal data in exception records. Store only references to a secret manager or access management system if needed.

## Lifecycle of an Exception

An exception should progress through clear states:

1. **Requested:** the user submits a request naming the policy, resource, justification, and desired duration.
2. **Under review:** the owner and relevant teams evaluate scope, impact, and compensating controls.
3. **Approved:** an authorized approver grants consent; the exception takes effect for the specified window.
4. **Active:** the policy engine recognizes the exception and waives only the permitted condition.
5. **Review due:** at the review date, the owner confirms whether it is still needed or can be retired early.
6. **Renewed or remediation:** if still needed, a renewal request is re-evaluated; otherwise, remediation executes.
7. **Expired/Revoked/Closed:** the exception expires automatically, is revoked, or is closed after compliance is restored.

Do not allow requested or pending states to automatically pass policies. Only approved and currently active exceptions may be considered in enforcement. State transitions require an audit trail and appropriate permissions.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> UnderReview
    UnderReview --> Rejected
    UnderReview --> Approved
    Approved --> Active
    Active --> ReviewDue
    ReviewDue --> Renewed
    Renewed --> Active
    ReviewDue --> Remediation
    Active --> Revoked
    Active --> Expired
    Remediation --> Closed
    Revoked --> Closed
    Expired --> Closed
    Rejected --> [*]
    Closed --> [*]
~~~

The diagram illustrates the conceptual lifecycle. In real systems, Approved may transition directly to Active once the start time arrives; Expired may be recorded automatically by the policy engine or a scheduled workflow.

## Request and Approval Workflow

### Step 1: Identify Violation and Need

The requester must identify the affected finding or policy, resource address, environment, and specific action. If the finding is a false positive, open a request to fix the rule or scanner rather than requesting a policy waiver.

### Step 2: Evaluate Compliant Alternatives

Before requesting an exception, check whether policy can be met by:
- Modifying the IaC configuration.
- Using a safer alternative architecture.
- Restricting sources/destinations, permissions, or duration.
- Moving the workload to a service capable of meeting standards.
- Separating resources or environments to reduce blast radius.

Request an exception only when compliant options are infeasible in the stated context.

### Step 3: Assess Risk and Compensating Controls

The owner and reviewer determine likelihood, impact severity, detectability, and recoverability. Document compensating controls, verification methods, and who responds to alerts.

### Step 4: Obtain Authorized Approval

The approver confirms the justification, scope, duration, compensating controls, and remediation plan. Cross-domain exceptions may require multiple approvals, such as both security owner and data owner.

### Step 5: Publish the Exception Record

After approval, record the entry in a version-controlled source or dedicated governance system. The policy engine must read data only from a trusted source whose integrity can be verified.

### Step 6: Verify Enforcement

Run tests to confirm:
- Resources matching the scope are waived for the exact policy.
- Other resources remain blocked by the policy.
- Exceptions before their start time are inactive.
- Expired or revoked exceptions are no longer applied.
- Exceptions missing an approver, reason, or approval reference are rejected.

### Step 7: Monitor and Close

The owner monitors findings, compensating controls, and the remediation ticket. Once compliant with policy, remove or close the exception per workflow and re-run policies to confirm no waiver is needed anymore.

## Designing Policy Engines to Accept Only Valid Exceptions

The policy engine must never rely on a simple `exception: true` flag. Such a simple flag could be added to a configuration without an approver or expiration date.

A responsible exception check must verify at least:

- The exception record exists in a trusted data source.
- policy_id matches the exact violated policy.
- Resource address/ID and environment match the approved scope.
- Status is approved or active per the data model.
- Current timestamp falls within the validity window.
- Requester, owner, and approver are specified.
- Approval reference is valid.
- Justification and compensating controls are non-empty.
- The exception has not been revoked or superseded.
- Additional policy conditions remain satisfied.

If data is missing or approval status cannot be verified, the policy should return deny or inconclusive per mandatoriness; never assume pass.

### Conceptual Evaluation Logic

~~~text
When a resource violates a policy:
    Look up exception record by policy_id and resource scope

    If no record exists:
        DENY

    If record is not approved:
        DENY

    If record is revoked or expired:
        DENY

    If environment, account, or resource does not match:
        DENY

    If reason, approver, approval reference, or owner is missing:
        DENY

    If compensating controls fail conditions:
        DENY or require review

    If all conditions are valid:
        ALLOW only the action and attributes within the exception scope

Other resources remain subject to the baseline policy.
~~~

The key point is that an exception waives only a specific condition. It does not disable the entire policy bundle and does not alter decisions for unrelated resources.

### Illustrative Rego Example

A Rego policy can define an exception validation helper. The example below outlines validation conditions; adapt input schemas, time functions, and approval verification to the actual environment:

~~~rego
package iac.exceptions

import rego.v1

valid_exception(ex, violation) if {
    ex.status == "approved"
    ex.policy_id == violation.policy_id
    ex.scope.environment == violation.environment
    ex.scope.resource_address == violation.resource_address
    ex.reason.summary != ""
    ex.ownership.owner != ""
    ex.ownership.approver != ""
    ex.ownership.approval_reference != ""
    ex.compensating_controls[_] != ""
    time.parse_rfc3339_ns(ex.validity.starts_at) <= time.now_ns()
    time.now_ns() < time.parse_rfc3339_ns(ex.validity.expires_at)
}
~~~

This only illustrates validity conditions. In production systems, never trust an approver string self-declared by the PR author. Verify approval references against a workflow system or signed/controlled data; check account, region, resource ID, specific attributes, revocation status, and approver authority. Include policy tests for missing data, malformed fields, and boundary timestamps.

## Restricting Exception Scope

Overly broad scope is one of the primary reasons exceptions become long-lived vulnerabilities.

Examples of inappropriate scope:
- Waiving all policies for the production account.
- Waiving all network policies for a repository.
- Allowing all Internet ingress because one endpoint needs HTTPS.
- Granting all principals admin permissions because one migration needs data read access.
- Waiving policies for any resource carrying a temporary tag without checking an owner.

Good scope identifies the resource address or ID, environment, account/project, region, and specific attributes. If multiple resources are involved, enumerate them or use a tightly bounded selector and test that selector.

Exceptions must also restrict actions. For instance, allowing HTTPS/443 ingress from the Internet does not imply allowing SSH/22, RDP/3389, or all protocols. If a resource is replaced and its ID changes, decide whether the exception transfers to the new resource or requires re-review. Do not automatically apply an exception to a different object merely because the resource name is the same.

## Duration, Expiration, and Renewal

### Choosing an Appropriate Duration

Durations should reflect the realistic time needed to complete remediation. For example:
- An emergency mitigation might need only a few hours or days.
- A planned migration might need one to a few weeks.
- A vendor-dependent exception might need a longer duration but must include periodic reviews and a dependency-reduction plan.

These are reference examples; organizational policy must establish maximum thresholds by risk category. Exceptions impacting public exposure, sensitive data, or administrative privileges should have shorter durations and more frequent reviews.

### Expiration Must Take Effect in Enforcement

Expiration dates only matter if the policy engine or workflow checks them. Specify timezones explicitly, preferring RFC 3339/UTC timestamps. Avoid storing dates without times or timezones for decisions requiring exact cutoff enforcement.

Upon expiration:
- The exception can no longer be used to allow the violation.
- New pipelines must deny or require handling under the baseline policy.
- The system generates alerts/tickets for the owner.
- Existing resources are flagged as needing remediation.
- Do not automatically modify production resources if remediation could cause outages; fixes require proper procedures.

### Renewal Is Not Automatic

The owner must submit a renewal request before expiration, stating why remediation is incomplete, the status of compensating controls, progress, and the new expiration date. The approver must reassess the risk. Do not automatically extend expiry merely because the ticket remains open.

If the approver does not respond before the deadline, the exception expires according to policy. Keeping an exception requires a fresh documented decision, not a default extension.

## Compensating Controls and Monitoring While Active

Compensating controls should match the waived risk. Examples:

| Waived Policy | Risk | Possible Compensating Controls |
| --- | --- | --- |
| Public HTTPS endpoint | Increased Internet attack surface | WAF, TLS, authentication, rate limiting, DDoS protection, and access logs |
| Private endpoint not yet feasible | Traffic traverses public networks | TLS/mTLS, source allowlist, short-lived tokens, and access monitoring |
| Broad IAM permissions during migration | Principal could access beyond scope | Short-lived sessions, permission boundaries, CloudTrail alerts, and time limits |
| Logging not yet up to standard | Harder to detect anomalous behavior | Alternate logs, alerts, scheduled manual reviews, and on-call owner |
| Backup retention temporarily short | Lower recoverability | Extra snapshots, data exports, and restore tests before changes |

Each measure needs verification criteria. For example, “WAF enabled” requires confirming policy association, rule sets, and log delivery; “short-lived credentials” requires verifying token lifetimes and effective permissions. If compensating controls stop functioning, the exception may need to be suspended or revoked immediately.

## Managing Exceptions in Git and CI/CD

Exception records can be stored in a dedicated policy repository or a specialized governance system. If stored in Git, enforce controls:
- Only authorized individuals may change status and approval metadata.
- All changes go through pull requests and reviews.
- CODEOWNERS or branch protection requires appropriate reviewers.
- Approval references must link to an authoritative system.
- CI validates schema, scope, duration, and status.
- The policy engine reads exceptions only from trusted released branches/bundles.
- Every exception usage is recorded in policy reports.

Never let a requester's PR add an exception record already marked approved and have the pipeline trust it immediately. Approvals must originate from an authorized system or delegated identity. If using Git as the data source, ensure approved-status changes undergo independent review and cannot be self-merged by the requester.

### An Exception-Handling Pipeline

~~~mermaid
flowchart TD
    A[Policy finding] --> B[Owner creates exception request]
    B --> C[Check scope, reason, risk, and controls]
    C --> D{Meets criteria?}
    D -- No --> E[Reject or request more info]
    D -- Yes --> F[Authorized approver decides]
    F --> G{Approved?}
    G -- No --> H[Keep policy deny]
    G -- Yes --> I[Publish exception record with expiry]
    I --> J[Policy engine checks each condition]
    J --> K{Exception active and within scope?}
    K -- No --> L[Policy deny and alert owner]
    K -- Yes --> M[Allow exact violation in scope]
    M --> N[Monitor controls and remediation]
    N --> O{Remediated?}
    O -- Yes --> P[Close exception and verify baseline policy passes]
    O -- No --> Q{Review/expiry due?}
    Q -- No --> N
    Q -- Yes --> R[Renew with review or expire]
~~~

The pipeline must keep policy results bound to the exact plan artifact. If the plan is regenerated, re-evaluate exceptions against the resource addresses, values, and environment of the new plan.

## Example: Temporary Exception for Public HTTPS

A production API requires public HTTPS while customers cannot yet migrate to a private endpoint. General policy forbids Internet ingress to workloads, yet the architecture includes an edge load balancer permitted to accept public traffic.

A valid exception might:
- Apply only to the specific edge load balancer security group.
- Allow only TCP/443.
- Not waive policy for SSH, RDP, or other ports.
- Apply only in the designated production account and region.
- Reference the migration ticket in its justification.
- Be approved by the security owner and service owner.
- Require WAF, TLS, authentication, rate limiting, and logging.
- Expire after the defined transition period.
- Assign an owner and ticket for migrating clients to the private endpoint.

The policy engine must verify resource address/ID, port, protocol, source CIDR, environment, and expiry. If a new rule opens port 22 on the same security group, the HTTPS exception must not let that rule pass. If the load balancer is replaced and the security group ID/address changes, re-evaluate the mapping before transferring the exception.

Once migration completes, the team removes the public rule or updates the architecture, runs plan and policy to prove the baseline policy passes, then closes the exception and stores evidence.

## Example: IAM Permission Exception During Migration

A migration job needs read and write access across two buckets for 48 hours. Standard policy limits the workload to read-only access on one bucket. The team must not waive the entire IAM policy or grant AdministratorAccess.

A bounded exception can specify:
- The specific principal/workload identity.
- The two specific bucket ARNs and required actions.
- Explicit start/end timestamps.
- Short-lived session credentials.
- Cloud audit logs and alerts for sensitive actions.
- Approval from the data owner and security owner.
- Migration ticket, owner, and permission revocation plan.

After migration ends, the team revokes the temporary policy/role assignment, verifies no active sessions or credentials retain access, runs a negative test, and closes the exception. If the job fails or needs a rerun, request a renewal through the workflow rather than extending the window informally.

## Monitoring Active Exceptions

Organizations need an inventory or dashboard to answer:
- How many exceptions are currently active?
- Which exceptions are expiring soon or overdue?
- Which policy has the most exceptions?
- Which teams or environments hold the most waivers?
- Which exceptions are missing an owner, approver, or remediation ticket?
- Which compensating controls are failing?
- Are any exceptions being repeatedly renewed without progress?
- Are any findings still waived even though the resource changed?

Metrics can include:
- Active exception count by severity and policy.
- Percentage of exceptions expiring/closed on time.
- Average days from request to close.
- Renewal count per exception.
- On-time remediation completion rate.
- Policy engine rejections caused by expired/revoked exceptions.
- Waived findings by resource/environment.

Do not optimize solely to drive exception counts to zero. Some exceptions have legitimate justification; what matters is that scope, risk, controls, and duration are well governed. A rapid spike or a policy accumulating excessive waivers may indicate a poorly designed policy or an architecture needing improvement.

## Revoking and Closing Exceptions

An exception can terminate in several ways:
- **Remediated:** the system now satisfies the baseline policy.
- **Expired:** the duration ended without a valid renewal.
- **Revoked:** the approver or security owner revoked it due to changed risk.
- **Superseded:** a new exception replaced it with updated scope or conditions.
- **Rejected:** the request was not approved.

When closing:
1. Confirm the resource complies with policy or the exception is no longer active.
2. Remove the rule/allowlist/annotation or exception record from the enforcement source per workflow.
3. Re-run policies on the plan or current state.
4. Check whether compensating controls can be safely removed or should remain.
5. Close the remediation ticket and record the verifier.
6. Retain approvals, policy results, and final evidence per retention rules.

Do not delete closed exception history. Keep records in a terminal state for auditing and trend analysis. If exception records are completely deleted, the system loses traceability into why a past change was permitted.

## Common Mistakes

- **Using bypass flags without metadata:** impossible to tell who authorized it or why.
- **Waiving an entire policy or account:** scope far exceeds actual need.
- **No independent approver:** requester self-legitimizes their own risk.
- **Missing expiry:** exceptions become permanent configurations.
- **Expiry stored only in a ticket:** policy engine never checks it, continuing to allow access past the deadline.
- **Automatic renewals:** risk persists without fresh evaluation.
- **Generic justifications:** reviewers cannot assess the need or alternatives.
- **No compensating controls:** organization waives controls without mitigating risk elsewhere.
- **Untested policy exceptions:** rules may accidentally waive resources outside scope.
- **Trusting requester-supplied metadata:** approver fields can be spoofed if source is unverified.
- **No remediation tracking:** exceptions stay active with no progress toward removal.
- **Deleting history on close:** loses audit evidence and traceability.
- **Ignoring resource replacement:** exceptions may inadvertently apply to a brand-new resource outside the original decision.

## Exception Request Review Checklist

| Question | Required Evidence |
| --- | --- |
| Which policy is being violated? | Policy ID, version, and finding |
| Why is the exception needed? | Justification, business/incident context, and impact if denied |
| Were compliant alternatives considered? | Alternatives evaluated and reasons they do not fit |
| Is the scope narrow enough? | Environment, account, region, resource ID/address, and attributes |
| Who is accountable? | Requester, owner, and supporting team |
| Who approves? | Authorized approver and approval reference |
| Is the duration reasonable? | Start, expiry, and review date |
| What is the residual risk? | Risk assessment and impact level |
| Are compensating controls effective? | Configuration, tests, metrics, alerts, and responder |
| Is there a retirement plan? | Remediation ticket, milestones, and due date |
| Does the policy engine verify the record? | Tests for matching scope, out-of-scope, pending, expired, and revoked |
| Is an audit trail retained? | Request, approval, policy decision, and audit events |

If an essential element is missing, the request should stay pending or rejected until sufficient evidence is provided. Do not treat the mere existence of a ticket as approval.

## Self-Check Exercise

A production service needs public HTTPS open for 10 days to complete a migration. Current policy prohibits public ingress on workloads. The team proposes adding an exception record with the justification “for migration,” without listing resource ID, approver, or compensating controls.

Evaluate the request:
1. Why is the justification “for migration” insufficient for approval?
2. What details must be added to accurately define the resource and scope?
3. Who needs to approve and who is the remediation owner?
4. Which protocol, port, and source limits should constrain the exception?
5. What compensating controls fit a public endpoint?
6. What conditions must the policy engine check before permitting?
7. What must happen when day 10 ends if the migration is still incomplete?
8. What evidence confirms the exception has been closed safely?

Hint: the request must state the migration ticket, why a private endpoint cannot be used yet, resource address/ID, environment, account, region, port/protocol, requester, owner, approver, approval reference, start/expiry, controls, and remediation deadline. Approvers must hold appropriate security and service authority. Policies waive only HTTPS on the approved resource; upon expiration, the exception loses effect automatically and the baseline policy resumes. Renewals require a new assessment and approval.

A responsible exception must be **specific, justified, owned, approved, backed by compensating controls, and time-bound with automated enforcement checks**. When exceptions are managed as part of the policy lifecycle, teams can address special needs while preserving security boundaries, auditability, and the goal of returning all infrastructure to compliance.
