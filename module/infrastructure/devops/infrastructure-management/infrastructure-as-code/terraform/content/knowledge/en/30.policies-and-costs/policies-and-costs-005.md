# Managing Exceptions, Expiration, and Approval Accountability

**Chapter: Policies and Costs**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and dependency graph. In enterprise environments, policy as code and cost controls help prevent configurations that fail security, compliance, or budget requirements from reaching production. However, exceptions are sometimes necessary: a legacy service may not yet support a new encryption standard, a migration may temporarily require opening a network port, or a workload may need capacity above normal thresholds for a short period.

Exceptions must never become a way to bypass policies indefinitely. Every exception needs a narrow scope, justification and evidence, an accountable owner, an appropriate approver, risk mitigation measures, and an expiration timestamp. Upon expiration, the organization must re-evaluate and bring the resource back into compliance or issue a new justified decision.

This lesson presents how to design the exception lifecycle, distinguish owners from approvers, set enforceable expirations, store audit evidence, integrate decisions into CI/CD, and manage cost-related exceptions.

## 1. Why Is an Exception Process Needed?

Policies typically express organization-wide standards. Examples:

- Production resources must have owner and environment tags.
- Databases must enable encryption and backups.
- Security groups must not open administrative ports to the entire Internet.
- Workloads must deploy into approved regions.
- IAM policies must not grant broad permissions beyond need.
- Estimated cost of a change must not exceed thresholds without approval.

Shared standards reduce risk, but cannot anticipate every circumstance. A controlled exception allows the organization to address special needs while preserving accountability and traceability.

For example, a legacy system needs temporary access from a vendor IP range during a cutover. Denying all exceptions can stall legitimate operations; allowing open-ended access can create a long-lived vulnerability. An appropriate process specifies the exact CIDR, port, resource, justification, owner, approver, monitoring measures, and closing time for the exception.

An exception is a bounded risk-acceptance decision. It does not prove the configuration meets policy and does not make the risk disappear.

## 2. Distinguishing Policy, Waiver, Exception, and Remediation

Terminology may vary across organizations, but operational meanings should be standardized:

| Concept | Meaning |
|---|---|
| Policy | Mandatory or recommended rule or standard |
| Violation | A configuration or change that does not satisfy a policy |
| Exception / waiver | A time-bound decision permitting non-compliance for a specific scope |
| Compensating control | Measures that mitigate risk during the exception period |
| Remediation | Work to bring the system back into a compliant state |
| Expiry | The time when the exemption ceases to be valid |
| Renewal | A new extension decision after re-evaluation |

Do not use "approved" as the sole status. An approved exception might not yet be effective, might have expired, might be suspended, or might already be closed after remediation completed.

## 3. Principles for Designing Exceptions

A sound exception process should meet the following principles:

1. **Specific justification:** describes the business need and why the current policy cannot yet be met.
2. **Least scope:** restricted by policy ID, resource, account/project, environment, region, and relevant attributes.
3. **Assigned owner:** an individual or role responsible for monitoring and completing remediation.
4. **Authorized approver:** someone with authority to accept that category of risk.
5. **Time-bound:** clear start date and expiration date.
6. **Compensating controls:** reduces risk during the exemption window.
7. **Evidence:** stores tickets, plans, risk assessments, and decisions.
8. **Revocation mechanism:** the exception can be suspended or closed early if conditions change.
9. **Post-approval checks:** the actual change must still pass plan review and deployment procedures.

If a request cannot clearly state scope, owner, or expiration, the organization lacks sufficient information to approve an exception.

## 4. Distinguishing Owner, Requester, and Approver

These three roles can be three different people:

- **Requester:** the person proposing the exception and providing initial information.
- **Owner:** the person accountable for managing the exception throughout its duration, tracking mitigations, and completing remediation.
- **Approver:** the person with authority to decide whether to accept the risk.

One person may act as both requester and owner in small teams, but the approver should have appropriate authority and the necessary independence relative to the risk being accepted.

| Role | Responsibility | Should Not Default To |
|---|---|---|
| Requester | Describes need, scope, duration, and evidence | Having self-approval rights |
| Owner | Tracks status, compensating controls, deadlines, and remediation | Being accountable only when creating the ticket |
| Approver | Evaluates risk and approves/rejects | Rubber-stamping because the requester asked |
| Policy owner | Defines standards, explains policies and exception criteria | Automatically becoming owner of every exception |
| Platform/security/finance reviewer | Provides domain review by risk category | Replacing the approver without authority |

Organizations should publish an authority matrix so requesters know which exceptions require approval from security, platform, compliance, finance, data owners, or service managers.

## 5. Classifying Exceptions by Risk Type

Not all policy violations carry the same severity. Some exceptions affect only metadata; others directly impact access, data, or cost.

| Category | Example | Assessment Required |
|---|---|---|
| Security | Temporarily opening ingress, relaxing IAM permissions | Threat model, access scope, logging, duration |
| Data protection | Temporarily deferring encryption or backups | Data classification, exposure, protected copies |
| Network | Using non-standard region/VPC routes | Data flows, trust boundaries, isolation capability |
| Reliability | Temporarily reducing redundancy or retention | RTO/RPO, outage impact, recovery plan |
| Cost | Exceeding normal cost thresholds or quotas | Cost estimate, duration, budget owner |
| Compliance | Deviating from audit or retention requirements | Applicable clauses, legal/compliance review |
| Operational | Using legacy versions or configurations | Support status, upgrade roadmap, end date |

An exception can span multiple categories. For example, increasing retention may increase cost while satisfying a compliance requirement. Record all impacts so approvers do not evaluate one-sidedly.

## 6. Minimum Exception Record

Every exception should have a unique record, linkable to a ticket or change management system.

Fields to include:

| Field | Purpose |
|---|---|
| Exception ID | Unique identifier |
| Policy ID and version | Identifies the exempted rule |
| Resource scope | Permitted resource address/ID or set of resources |
| Environment and account | Defines environment and permission boundaries |
| Requester | Person creating the request |
| Owner | Person accountable for tracking |
| Approver and role | Approver and basis of authority |
| Justification | Business reason |
| Risk assessment | Risks and impacts |
| Compensating controls | Mitigation measures |
| Start time / expiry | Effective start and expiration timestamps |
| Remediation plan | Work to bring the system back to standard |
| Evidence | Tickets, plans, reviews, logs, and related documents |
| Status | Current state of the exception |

Never store secrets, tokens, or credentials in an exception record. Store only references to secure locations if needed.

## 7. Example of an Exception Record

The JSON example below illustrates the data to manage; it is not a default Terraform schema or a native resource.

~~~json
{
  "exception_id": "EXC-2026-0142",
  "policy_id": "NET-INGRESS-004",
  "policy_version": "3",
  "scope": {
    "workspace": "legacy-app-production",
    "resource_address": "aws_security_group.legacy",
    "attribute": "ingress",
    "port": 8443,
    "source_cidr": "198.51.100.24/32"
  },
  "requester": "application-team",
  "owner": "service-owner",
  "approver": "security-duty-manager",
  "justification": "Temporary vendor migration access",
  "compensating_controls": [
    "Source restricted to one vendor IP",
    "Access logged and reviewed daily"
  ],
  "starts_at": "2026-12-01T00:00:00Z",
  "expires_at": "2026-12-08T00:00:00Z",
  "remediation_ticket": "CHANGE-4821",
  "status": "approved"
}
~~~

The IP range in the example belongs to a documentation range for illustration. When creating real records, use verified addresses and store only the required scope.

The record should link to a specific plan or commit when the exception is used to permit a Terraform change. If the configuration changes significantly after approval, re-evaluate because the original risk scope may no longer hold.

## 8. Scoping Exceptions by Least Privilege

The broader an exception, the harder the risk is to control. Instead of exempting an entire organization or workspace from a policy, narrow the scope in order:

1. A specific policy ID.
2. A defined resource address or list of resources.
3. A specific attribute or action.
4. A specific environment/account/region.
5. A defined time window.
6. A specific commit, run, or change request if supported by the workflow.

For example, if only port 8443 needs to be opened for one vendor, do not exempt the entire network ingress policy. If only one database needs longer retention, do not exempt the backup policy for every database in the workspace.

Avoid wildcard scopes such as all resources, all workspaces, or all policies unless specially justified with higher-level approval. Every wildcard must be explained and given an appropriately short duration.

## 9. Designing Duration and Expiry

Expiration is mandatory to prevent temporary exceptions from becoming permanent configurations.

A record should contain:

- **starts_at:** when the exception takes effect.
- **expires_at:** when the exemption ends.
- **review_at:** when the owner must review progress before expiration.
- **renewal_requested_at:** when to initiate the renewal request process if needed.

Duration should be based on actual remediation work. Do not pick a far-off expiration date merely to reduce tracking work. High-risk exceptions generally require shorter TTLs and more frequent reviews.

| Risk Level | Reference Duration | Review |
|---|---|---|
| Low, metadata or naming | 30–90 days | Before expiry |
| Medium, operational setting | 14–30 days | Weekly |
| High, network/security | 1–7 days | Daily or per shift |
| Emergency/break-glass | Hours up to 24 hours | After the event and before expiration |

These are internal policy examples, not universal mandatory durations. Organizations must determine TTLs based on data classification, exposure, compliance, and remediation capability.

## 10. Expiration Does Not Automatically Fix Infrastructure

Expiry revokes the waiver in the governance workflow. It does not automatically revert resources to a safe configuration and should not automatically destroy resources.

When an exception expires, the workflow should:

1. Mark the exception as expired or transition it to remediation required.
2. Reject new runs relying on the old waiver.
3. Notify the owner and approver.
4. Create or update a remediation task.
5. Run policy evaluation and plan to determine the necessary changes.
6. Review and apply remediation per procedure.
7. Close the record once compliance evidence is verified.

If expiry only changes a ticket status while CI continues accepting the policy violation, the expiration has no enforcement effect. Policy enforcement systems must check both status and expiration time at run evaluation.

Never use expiration automation to automatically delete resources that may hold data or serve production. Remediation must be a change with its own plan, review, and approval.

## 11. Exception Renewal Is a New Decision

Renewal should never be merely changing an expiration date. The owner must provide:

- Remediation progress compared to the initial plan.
- Reasons why completion was not possible.
- Remaining risk and any changes in exposure.
- Evidence that compensating controls remain active.
- The shortest possible new duration.
- Plan and milestones to close the exception.

The approver re-evaluates based on current risk. If scope, resources, policy version, or environmental conditions have changed, create a new record or require a full re-assessment.

Do not allow auto-renewal of security or cost exceptions simply because the owner has not finished the work. If an organization allows automatic renewal for low-risk categories, define clear rules and record audit events.

## 12. Risk Mitigation During the Exception Period

Compensating controls are measures that reduce risk while policy standards cannot yet be met.

| Exception | Applicable Mitigation Measures |
|---|---|
| Temporarily opening ingress | Restrict source CIDR, port, duration, and enable flow logs |
| Temporarily using broad IAM permissions | Limit principals, session duration, CloudTrail alerts, and reviews |
| Standard backups not yet enabled | Manual snapshots, independent copies, and restore verification |
| Unable to upgrade provider/service version yet | Network isolation, version pinning, CVE monitoring, and scheduled upgrade |
| Exceeding cost threshold | Budget alerts, quotas, daily spend review, and workload time limits |
| Temporarily reducing redundancy | Health monitoring, failover plan, and clear recovery time |

Controls must have owners and operational evidence. A line stating "monitoring enabled" is insufficient without specifying which logs/metrics are monitored, who receives alerts, and the response SLA.

## 13. Distinguishing Normal Exceptions from Break-Glass

Normal exceptions are requested and approved before making a change. Break-glass is emergency access or action needed to handle an incident when normal approval workflows cannot respond in time.

Break-glass requires:

- Restriction to a defined group of people and scenarios.
- Strong authentication and logging.
- Short duration or automatic revocation of privileges.
- Recording an incident/change ID.
- Notification to accountable parties.
- Post-incident review.
- Remediation to return the system to standard.

Break-glass is not a routine deployment mechanism. Never use emergency rationale to skip audits or turn temporary access into permanent privileges.

## 14. Role of Policy as Code in Managing Exceptions

Policy as code evaluates plans against automatically verifiable rules. Tools and platforms may include:

- Sentinel in the Terraform Cloud/HCP Terraform and Terraform Enterprise ecosystem per tier/version capabilities.
- OPA/Rego and Conftest.
- Checkov, Trivy, or infrastructure scanners.
- Internal policy engines or governance systems.

Policies can inspect resource attributes, tags, regions, network exposure, encryption, cost metadata, or other conditions present in input data.

A policy enforcement workflow can classify outcomes:

| Outcome | Behavior |
|---|---|
| Pass | Run satisfies policy |
| Advisory / warning | Logs violation while allowing continuation per configuration |
| Soft mandatory | Can be overridden by authorized users with proper justification |
| Hard mandatory | Blocks the run on violation |
| Approved exception | Permits a validated and active violation scope |

Mode names and override capabilities depend on the policy engine. Clearly identify which policies block runs, who can override, and which data source validates exceptions.

Do not hard-code waiver lists in a policy file and forget them indefinitely. Exception sources must have owners, expirations, audits, and a controlled update workflow.

## 15. Binding Exceptions to Terraform Plans and Runs

An exception decision is meaningful only when tied to a specific change.

Binding information may include:

- Commit SHA or pull request.
- Workspace, project, and environment.
- Terraform run ID.
- Evaluated plan artifact or plan JSON.
- Violated resource address and attribute.
- Exception ID, approver, and expiry.

If a plan is regenerated after HCL or input variables change, the old result may no longer represent the new change. The policy engine must re-evaluate the new plan and verify that the waiver still applies to the exact scope.

Do not treat an approved ticket as unconditional permission to apply any plan in a workspace. Every run must be verified against exception status and current plan contents.

## 16. Pre-Apply Approval Workflow

A typical workflow:

1. Developer makes a Terraform change.
2. CI runs format, validate, tests, and creates a plan.
3. Policy engine detects one or more violations.
4. Developer/requester submits an exception request citing policy ID and resource scope.
5. Owner evaluates remediation, controls, and duration.
6. Domain reviewers assess security, platform, compliance, or finance impact.
7. Authorized approver makes a decision.
8. Exception registry records status and expiration.
9. CI verifies the waiver is active and matches the plan.
10. Reviewer inspects the final plan and approves apply.
11. System logs run ID, commit, approver, and exception ID to the audit trail.

~~~mermaid
flowchart TD
    A[Terraform change] --> B[Plan and policy evaluation]
    B --> C{Policy pass?}
    C -->|Yes| D[Normal plan review]
    C -->|No| E[Exception request]
    E --> F[Owner evaluates scope, risk, controls, expiry]
    F --> G[Security / platform / finance review]
    G --> H{Approver approves?}
    H -->|No| I[Reject or require remediation]
    H -->|Yes| J[Register time-bound exception]
    J --> K[CI verifies scope and expiry against plan]
    K --> D
    D --> L[Apply approval]
    L --> M[Run and audit record]
    M --> N[Track expiry and remediation]
~~~

If an exception does not match the resource address, policy ID, workspace, or commit/run scope, CI must reject the waiver and require re-evaluation.

## 17. Cost Exceptions and Cost Approval

Cost policies can restrict:

- Cost increase of a single plan.
- Total estimated cost of a workload.
- Instance types or service tiers.
- Regions or storage classes.
- Resource counts.
- Lifetime of experimental workloads.
- Percentage cost increase relative to baseline.

A cost exception should state:

1. Estimated cost delta and total cost.
2. Period during which the cost will occur.
3. Accountable budget or cost center.
4. Workload owner.
5. Business justification and impact if capacity is not increased.
6. Approver with budget authority.
7. Expiration date and scale-down criteria.

A cost estimate from a plan is an approximation based on pricing data and assumptions. It is neither a future invoice nor a hard spending cap. Combine it with cloud budgets, billing alerts, quotas, and monitoring of actual spend.

## 18. Distinguishing Cost Estimates, Budgets, Quotas, and Spending Limits

| Mechanism | Goal | Limitation |
|---|---|---|
| Cost estimate | Approximate cost of a change or workload | Depends on pricing, usage, and assumptions |
| Budget | Set cost target/threshold per period | Typically alerts; does not block provisioning by default |
| Billing alert | Notify when spend reaches thresholds | Detects spend after it has accrued |
| Service quota | Limit API or resource counts/capacity | Not equivalent to a monetary cap |
| Spending control | Mechanism to block or cap spending if supported by the platform | Scope depends on service and configuration |

Do not claim that a Terraform plan or cost estimate prevents over-budget bills on its own. To enforce preventive spending actions, configure appropriate controls in the cloud/platform and test behavior when thresholds are exceeded.

## 19. Example of a Time-Bound Cost Exception

Suppose a workload needs increased capacity for seven days to run a migration. The record might include:

| Field | Illustrative Value |
|---|---|
| Exception ID | COST-2026-0031 |
| Workspace | data-migration-production |
| Owner | data-platform lead |
| Budget owner | finance business partner |
| Requested period | 7 days |
| Cost delta estimate | Estimated from current plan and pricing |
| Compensating controls | Daily spend alerts and instance count caps |
| Expiry action | Scale-down plan reviewed before expiration date |
| Approver | Person with budget authority |

The plan must specify who confirms migration completion, who runs the scale-down plan, and actual cost evidence afterward. Do not treat exception expiration as a sufficient signal to auto-terminate all resources, which could disrupt an unfinished workload.

## 20. Automating Expiry Checks in CI/CD

CI can inspect exception records on every run:

- Does the Exception ID exist?
- Is the status approved/active?
- Is the current timestamp within the valid window?
- Does the Policy ID match the violation?
- Does the resource scope match the plan?
- Are workspace/account/environment correct?
- Does the approver hold authority for the risk category?
- Are compensating controls and a remediation ticket recorded?

General logic example:

~~~text
for each policy violation in plan:
    find exception matching policy_id and resource_scope
    require exception.status == "approved"
    require exception.starts_at <= now < exception.expires_at
    require exception.workspace == current_workspace
    require exception.owner is assigned
    require exception.approver has required authority
    require compensating_controls are recorded
    if any check fails:
        block apply and request remediation or new approval
~~~

This is pseudocode describing the rules, not specific Terraform or policy engine syntax. Real implementations must use a trusted time source, identity verification, and decision logging.

Do not check expiry only when creating a ticket. The waiver must be re-checked right before the run is permitted to apply because it could expire between plan and apply.

## 21. Audit Trails and Evidence

An exception needs enough history to answer:

- Who requested it?
- Who owns it?
- Who approved it and under what authority?
- Which policy was violated?
- Which resources are in scope?
- Which plan/commit/run was permitted?
- When did the exception start and expire?
- What mitigation controls were deployed?
- Has remediation been completed?
- Who closed the record and based on what evidence?

Audit records should be immutable or versioned, with clear edit permissions and links to the change management system. Modifying scope or expiry should create a new audit event rather than overwriting the original approval history.

Handle plans, state, and logs under security policies. They may contain sensitive data; auditability does not mean everyone is allowed to read full artifacts.

## 22. Tracking the Exception Portfolio

Platform/security/finance teams should maintain dashboards or summary reports to spot overdue exceptions and risk concentration.

Useful metrics:

- Active exceptions by policy and risk level.
- Exceptions expiring within 7/14/30 days.
- Overdue exceptions awaiting remediation.
- Renewal rate as a percentage of total exceptions.
- Average age of exceptions.
- Exceptions by owner/team/workspace.
- On-time remediation completion rate.
- Total approved cost delta.
- Security exceptions with unverified compensating controls.

Dashboards do not replace underlying records. Every metric must drill down to Exception ID, owner, approver, and evidence.

## 23. Process for Closing an Exception

An exception should only be closed when there is evidence that the exemption is no longer needed or the risk has been addressed.

Sequence:

1. Owner confirms remediation is complete.
2. Generate a new plan and verify the policy violation has disappeared.
3. Apply the remediation change per procedure.
4. Re-run policy evaluation or compliance scan.
5. Verify actual resources.
6. Attach evidence to the record.
7. Approver or policy owner confirms closure per policy.
8. Revoke the waiver from the policy evaluation source.
9. Record audit event and close the ticket.

If an exception is revoked early, notify the owner, assess impact, and schedule remediation. If an exception expires before remediation completes, the record must move to overdue status and new runs must be handled according to policy.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| No expiration | Temporary exceptions become permanent | Enforce expiration dates |
| Unclear owner and approver | Nobody tracks or takes accountability | Assign explicit roles |
| Approver self-approves all risk types | Lack of independence and improper authority | Use an approval matrix |
| Overly broad scope | Waiver covers unrelated resources | Restrict policy/resource/attribute |
| Automatic renewals | Risk persists without re-evaluation | Require renewal reviews |
| No compensating controls | Risk increases during the exemption window | Require controls with owners and evidence |
| CI checks only ticket existence | Old tickets can still permit apply | Verify status, expiry, and scope on every run |
| Waiver not bound to plan | New plan can exceed approved scope | Bind commit/run/plan and re-evaluate |
| Expiration auto-deletes resources | Can cause downtime or data loss | Create a dedicated remediation plan |
| Cost estimate treated as budget cap | Actual spending can still exceed thresholds | Combine budgets, alerts, quotas, and monitoring |
| Change history not stored | Decisions cannot be traced | Maintain audit events and version history |
| Ticket closed without policy verification | Violation remains in infrastructure | Re-run scan/plan and verify |

## 25. Pre-Approval Checklist

- [ ] Policy ID and version are identified.
- [ ] Resource, attribute, workspace, and environment are narrowly scoped.
- [ ] Business justification and impact of denial are clear.
- [ ] Risk assessment has supporting evidence.
- [ ] Requester and owner are assigned.
- [ ] Approver has proper authority and required independence.
- [ ] Compensating controls have owners and verification methods.
- [ ] Start time, expiry, and review date are recorded.
- [ ] Remediation plan has milestones and an assignee.
- [ ] Exception ID is linked to the ticket/change record.
- [ ] Waiver matches the intended commit/run/plan.
- [ ] CI can verify status, scope, and expiry.
- [ ] Plan is still reviewed before apply.
- [ ] Saved plan, state, and evidence are protected.

## 26. In-Term Exception Management Checklist

- [ ] Owner receives reminders before expiry.
- [ ] Compensating controls are verified on schedule.
- [ ] Any scope changes are re-evaluated and re-approved.
- [ ] New runs verify the waiver is still active.
- [ ] No auto-renewal outside published policy.
- [ ] Cost delta is reconciled with actual spend where relevant.
- [ ] Remediation progresses toward committed milestones.
- [ ] Upon expiry, the waiver is disabled in policy enforcement.
- [ ] Overdue items escalate to owner and approver.
- [ ] Exception is closed after passing policy scans and actual verification.

## 27. Conclusion

Exception management is part of governance, not a way to eliminate policies. Every waiver must specify policy, resource scope, justification, risk assessment, owner, approver, compensating controls, duration, and a remediation plan. Owners are accountable for tracking; approvers are accountable for accepting risk within their authority; requesters provide details and evidence.

Expiration must be checked at every policy evaluation and before apply. Upon expiration, the exemption ends, and infrastructure must be brought back into compliance through a reviewed and approved remediation plan. Renewal is a new decision based on current risk and progress.

For cost exceptions, distinguish cost estimates, budgets, billing alerts, quotas, and spending controls. Estimates help forecast, budgets track targets, and spend-blocking mechanisms depend on specific services and configurations. Combining structured records, role-based approvals, CI scope/expiry checks, audit trails, and dashboards allows organizations to handle special needs while maintaining accountability and control.
