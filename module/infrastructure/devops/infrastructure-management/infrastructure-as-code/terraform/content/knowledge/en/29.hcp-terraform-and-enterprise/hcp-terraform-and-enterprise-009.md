# Integrating Policy Checks, Run Tasks, and Cost Estimation When Supported

HCP Terraform can add control steps into the plan/apply workflow: policy checks evaluate changes against organizational policies, Run Tasks call external systems to inspect or update workflows, and cost estimation estimates the cost of the planned configuration. These mechanisms complement rather than replace one another.

Policy checks usually evaluate plans before apply. Run Tasks can execute at different stages of a run and connect with security, change management, or CMDB tools. Cost estimation provides financial signals based on supported resources and attributes. Integration must be designed around risk, access permissions, and the capabilities of each workspace/service plan.

## 1. Learning objectives

After this lesson, learners can:

- Explain the roles of policy checks, Run Tasks, and cost estimation in HCP Terraform.
- Distinguish policy as code from in-module validation and external system checks.
- Understand policy sets, application scopes, and enforcement levels.
- Distinguish advisory, soft-mandatory, and hard-mandatory in workflows supporting these levels.
- Identify the stages Run Tasks can participate in and the meaning of each stage.
- Distinguish mandatory and advisory Run Tasks, while understanding the limits of post-apply tasks.
- Design external integrations with authentication, least privilege, timeouts, and auditing.
- Explain how cost estimation generates estimates from plans and which factors can skew numbers.
- Combine cost, policy, and Run Tasks into the pre-apply review workflow.
- Design CI/CD that traces decisions, warnings, and exceptions.

## 2. Three control mechanisms in a run

### 2.1. Policy checks

Policy checks evaluate configurations or plans against organizational rules. For example:

- Deploy only into approved regions.
- Storage must enable encryption and public access blocks.
- Security groups cannot open management ports to the entire Internet.
- Production databases must enable backups or deletion protection.
- Use only instance types or images on an allowlist.
- Every resource must include owner, environment, and cost-center tags.

Policies enforce the same standard across multiple workspaces and repositories. They do not need to be copied into every module, yet still work alongside validations/preconditions so modules protect their own contracts.

### 2.2. Run Tasks

Run Tasks connect HCP Terraform to an external service. That service receives information about a run at a designated stage, performs a check or task, and returns the result to the platform.

Common scenarios:

- Send plans to a security/compliance tool for analysis.
- Verify a ticket or change request before apply.
- Verify CMDB records, ownership, or approval status.
- Send planned resource information to a FinOps tool.
- Record post-apply results in an inventory system.

Run Tasks do not replace a policy engine on their own. They fit when rules or workflows reside inside another integrated system.

### 2.3. Cost estimation

Cost estimation estimates the cost of resources in a plan using pricing data and attributes supported by HCP Terraform. Results can show projected monthly cost, total cost, and the delta compared to the previous configuration.

Estimates are useful so reviewers spot significant financial changes before apply. They are not an invoice, do not guarantee coverage for every resource, and do not replace cloud provider billing/FinOps systems.

### 2.4. Comparison table

| Mechanism | Primary question | Data source | Typical impact |
|---|---|---|---|
| Policy checks | Does the change comply with organizational rules? | Plan/configuration and data supported by the policy engine | Pass, warn, or block the run per enforcement |
| Run Tasks | Does an external system approve or complete its check? | Run metadata and data supplied to the integration | Advisory or blocks the run depending on config/stage |
| Cost estimation | How much might the change increase/decrease cost? | Resource plan and supported pricing data | Surfaces information for review; separate policies decide blocking |

## 3. Placement in the run lifecycle

A workflow typically includes these steps:

```text
Configuration / commit / variables
             |
             v
      Terraform init + plan
             |
             v
   +--------------------------+
   | Cost estimation          |
   | Policy checks            |
   | Post-plan Run Tasks       |
   +--------------------------+
             |
             v
     Review / approval
             |
             v
       Pre-apply tasks
             |
             v
           Apply
             |
             v
       Post-apply tasks
             |
             v
     State version + audit
```

The diagram shows common step groupings, not a guarantee of absolute ordering across every integration. Exact ordering depends on run type, execution mode, workspace settings, policies, and enabled features.

### 3.1. Before plan

A pre-plan Run Task can verify prerequisites before Terraform generates a plan—for example, confirming a change ticket exists or an external system permits starting the run.

At this point, no new plan exists to analyze. If an integration needs to inspect resource changes, use an appropriate post-plan stage.

### 3.2. After plan and before apply

This is a critical stage for reviewing impact:

- Cost estimation displays cost estimates when the workspace and resources are supported.
- Policy checks evaluate rules against the plan.
- Post-plan Run Tasks send plan information to external systems.
- Reviewers examine the diff, policy results, task results, and cost delta.

The run may require approval before apply. A passing result does not replace reading the plan; reviewers must still verify create, update, replace, and destroy actions.

### 3.3. Before apply

A pre-apply Run Task can check final conditions right before Terraform mutates infrastructure, such as active change windows or approval status in a change management system.

If a mandatory task fails at a blocking pre-apply stage, the run cannot proceed until the condition is resolved or a valid exception is approved.

### 3.4. After apply

A post-apply Run Task fits updating a CMDB, emitting events, syncing inventory, or recording deployment outcomes.

Because apply has already happened before this stage, a post-apply task cannot prevent changes just executed. If a post-apply integration fails, retry or reconcile; do not interpret that failure as Terraform rolling back infrastructure.

## 4. Policy as code in HCP Terraform

### 4.1. What do policies evaluate?

The policy engine can receive data about plans and configurations to check attributes such as:

- Resource types and providers.
- Region, account/project, or workspace metadata.
- Planned values and resource actions.
- Tags, encryption, network exposure, and security attributes.
- Estimated costs if cost data is exposed to the corresponding policy engine/feature.

Exact data availability depends on the engine, imports/APIs, and version. Never assume policies always see every secret, every runtime metric, or full cloud state.

### 4.2. Sentinel and Open Policy Agent

HCP Terraform supports policy-as-code implementations such as Sentinel and Open Policy Agent (OPA), depending on product, service plan, and organization setup.

Sentinel is HashiCorp's policy language and can use imports related to Terraform plans, configurations, state, or runs where supported. OPA evaluates input data using policies written in Rego.

Avoid duplicating the exact same policy across multiple engines without reason. Pick an engine the organization can version, test, review, and operate consistently.

### 4.3. Policy sets

A policy set is a managed group of policies applied to one or more workspaces. Scope can be configured by organization, project, or workspace depending on features and policy setup.

Example:

- Baseline policies applied to all production workspaces.
- Network policies applied to workspaces managing VPCs, subnets, and firewalls.
- Data policies applied to database and storage workspaces.
- Sandbox policies applied to experimental environments with distinct limits.

Policy sets avoid redefining the same rules in each workspace. When expanding scope, preview which workspaces will receive the policy and assess impact before turning on mandatory enforcement.

### 4.4. Policy sources and versioning

Policies can be managed in VCS or via platform-supported workflows/APIs. Version policies with a review process:

- Peer-reviewed pull requests.
- Policy tests run against representative plan fixtures.
- Enforcement changes separated clearly from logic changes.
- Release notes when policies impact many workspaces.
- A policy rollback procedure if false positives occur.

Never edit production policies directly without auditing and testing.

## 5. Enforcement levels

### 5.1. Advisory

An advisory policy reports violations without stopping the run from continuing. Use it when rolling out a new policy, measuring violation rates, or providing guidance.

Advisory does not mean violations are unimportant. Results still need tracking and an owner to remediate.

### 5.2. Soft-mandatory

Soft-mandatory requires a policy to pass for the run to proceed normally, yet authorized users can override it when justified and approved per process.

Overrides must record who performed them, why, related tickets/exceptions, and affected scope. Never use overrides as a routine way to ignore policies.

### 5.3. Hard-mandatory

Hard-mandatory blocks the run when a policy fails and does not permit normal overrides through the run workflow. To proceed, fix the configuration or update the policy through a governed workflow.

This level fits mandatory security or compliance invariants where exceptions at apply time are forbidden.

### 5.4. Notes by policy engine

The three levels—advisory, soft-mandatory, and hard-mandatory—are the standard Sentinel enforcement model in HCP Terraform. Other engines and features may support different sets of levels or override mechanics. Verify engine-specific capabilities before designing workflows.

### 5.5. Choosing enforcement by risk level

| Rule | Enforcement to consider |
|---|---|
| Naming recommendations or optional tags | Advisory |
| Operational standards needing an exception workflow | Soft-mandatory |
| Prohibiting public exposure or disallowed compliance violations | Hard-mandatory |

Do not jump straight to hard-mandatory for every rule. Test for false positives, prepare remediation guides, and notify owners before broad enforcement.

## 6. Designing actionable policies

### 6.1. Write rules around invariants

Policies should describe the desired outcome rather than forcing implementations to use a specific internal resource label when that label is not part of a contract.

Example requirements:

- Every data bucket must enable encryption.
- Every production resource must carry an `Owner` tag.
- Security groups cannot open SSH to `0.0.0.0/0`.
- Production resources cannot use instance types outside an allowlist.

Invariant-based rules are more resilient than rules checking block names like `aws_s3_bucket.main`.

### 6.2. Messages must explain how to fix

Violation messages should include:

- Relevant resource address or resource type.
- Violating attribute.
- Required value/condition, without exposing secrets.
- Remediation guidance or internal documentation links.
- Owner or team available to help.

Avoid generic messages like "policy failed" without explaining why.

### 6.3. Handling unsupported resources

A plan may contain resources or attributes that policies cannot read under the current schema. Define how to handle them clearly:

- Intentionally skip if out of scope.
- Warn so the team updates the policy.
- Fail closed if the resource falls into a high-risk category that must be inspected.

Never let missing data be interpreted as passing a policy.

### 6.4. Distinguishing module validation from organization policy

Variable validations, preconditions, and postconditions protect a module's contract. Policy sets protect standards across many modules/workspaces. These two layers should complement each other.

For example, a module can validate that `environment` is valid, while an organizational policy requires all production resources to reside in approved regions.

## 7. What are Run Tasks?

### 7.1. Connecting to external systems

A Run Task is an integration between HCP Terraform and an external service. Workspaces are configured to use the task; when a run reaches the corresponding stage, the platform sends a request to the integration endpoint and waits for a result per the supported protocol.

Run Tasks are useful when checks depend on systems the policy engine does not manage directly, such as:

- Change management/ticketing.
- Security posture scanners.
- CMDB or asset inventory.
- FinOps or cost governance.
- License, ownership, or release-readiness checks.

### 7.2. Common stages

| Stage | Timing | Examples |
|---|---|---|
| Pre-plan | Before generating a plan | Verify change ticket or permission to start run |
| Post-plan | After plan exists | Scan plan, inspect resource changes, assess risk |
| Pre-apply | Before applying | Confirm final approval/change window |
| Post-apply | After apply finishes | Update CMDB, inventory, or deployment records |

Available stages and usage terms depend on platform/version capabilities. Pick the stage based on the data the task needs and when results can still influence the run.

### 7.3. Payloads and transmitted data

Run Task requests can include run metadata, workspace information, task configuration, and plan data depending on stage/integration. Plan data can reveal topology, resource names, configuration attributes, and sensitive details.

Before connecting, determine the exact payload sent, which endpoint receives it, and how long the external system retains data. Send only fields truly required.

### 7.4. Task results

Integrations return statuses per the Run Tasks protocol. Outcomes are typically surfaced as passed, advisory, or failed; the platform displays details and messages for operators to act on.

Do not treat a successful HTTP request as the task passing. Check the outcome status returned by the integration and how HCP Terraform interprets that status.

## 8. Mandatory and advisory Run Tasks

### 8.1. Advisory tasks

Advisory tasks provide information or warnings. If the task fails, the run can still proceed per configuration.

Suitable for:

- Evaluating a new external system in trial mode.
- Checking FinOps recommendations.
- Sending data to a CMDB without blocking deployments yet.
- Monitoring data quality during rollout.

### 8.2. Mandatory tasks

Mandatory tasks can block a run if the task fails or cannot complete according to platform rules. Use them when an external outcome is a required prerequisite before the next stage.

For example, a pre-apply task verifying that a change ticket is Approved before production apply.

### 8.3. Choosing the right stage and enforcement level

A mandatory task at post-apply cannot stop an apply that already completed. To gate prior to changes, place checks at pre-apply or post-plan as appropriate.

Do not use mandatory enforcement for unstable integrations without timeouts, retries, ownership, and outage procedures. If an external endpoint goes down, deployments can be blocked.

### 8.4. Retries and idempotency

Integrations may receive duplicate requests on timeouts or retries. Design endpoints to be idempotent:

- Use the run ID/task result ID as a correlation key.
- Do not open multiple change tickets for the same run on retry.
- Persist processing state to recognize already-completed requests.
- Handle delayed or duplicate requests.
- Enforce timeouts and return actionable error messages.

Never assume a request arrives only once or that events always arrive in order.

## 9. Security when integrating Run Tasks

### 9.1. Endpoint authentication

Run Task endpoints must authenticate incoming requests from HCP Terraform using the supported integration mechanism. Protect integration secrets/tokens, restrict audience/scope, and rotate per policy.

Never leave an endpoint open to arbitrary requests merely because its URL is obscure.

### 9.2. TLS and networking

Use HTTPS/TLS and valid certificates. If an endpoint is reachable only over a private network, check HCP Terraform's execution/network requirements and configure integrations/agents as supported.

Do not expose an internal endpoint broadly to the Internet just to wire up a task when private options or allowlists are available.

### 9.3. Protecting plan data

Plan data can contain sensitive values or internal metadata. Minimize transmitted data, restrict who can view task logs, encrypt storage, and set appropriate retention.

Do not log entire request payloads unnecessarily. During debugging, mask secrets and keep only relevant fields.

### 9.4. Least privilege for integrations

A Run Task should have only needed permissions in the target system. For instance, a task creating change requests does not need admin rights over the whole ticketing platform; a task updating a CMDB only needs to update records for assigned services.

### 9.5. Auditing and ownership

Record:

- Workspace and run ID.
- Task name, stage, and timestamp.
- Returned status and correlation ID.
- Identity/service account that handled it.
- Related ticket or record.
- Override reason if the workflow permits overrides.

Define the owning team for the endpoint and an SLA for handling task unavailability.

## 10. Cost estimation in HCP Terraform

### 10.1. What does cost estimation do?

Cost estimation analyzes resource changes in a plan alongside platform-supported pricing data to produce a cost estimate, typically expressed monthly. Reviewers can view total projected cost or the delta compared to the current configuration when data is available.

It helps answer: could this change significantly increase infrastructure spending?

### 10.2. Support coverage has limits

Cost estimation cannot price every provider, resource, or attribute. Some resources may be unsupported, lack pricing data, or lack sufficient input data to estimate.

Feature availability also depends on HCP Terraform edition/plan, workspace settings, and current integration capabilities. Verify entitlements and supported resource lists before relying on it as an operational gate.

### 10.3. Estimates are not invoices

Cost estimates usually rely on resource configuration and pricing assumptions. They may not fully capture:

- Actual usage over time.
- Traffic, data transfer, or request volume.
- Savings Plans, Reserved Instances, committed use discounts, or custom contracts.
- Credits, taxes, support plans, and organizational discounts.
- Autoscaling, burst capacity, or load fluctuations.
- Actual storage growth, backups, snapshots, and retention.
- Related service costs not represented in the plan.

Therefore, use estimates to compare options and catch major shifts, then reconcile with cloud billing/FinOps for real numbers.

### 10.4. Resources without estimates

If a resource is unsupported or lacks pricing data, the estimate may exclude that resource's cost. Never interpret "no cost shown" as "free resource."

During review, note coverage gaps and unpriced resources. If their cost matters, supplement with FinOps tools or provider pricing calculators.

### 10.5. Comparing cost deltas

The delta compared to baseline helps reviewers focus on a pull request's impact:

- Does the total monthly estimate go up or down?
- Which resource contributes the largest increase?
- Which change drives it: instance size, database tier, storage, region, or count?
- Are resources temporarily replaced, inflating estimates during transition?

Do not look only at the grand total. A flat overall estimate can mask one resource rising sharply while another drops.

## 11. Incorporating cost into policies and approvals

### 11.1. Estimates alone are not budget gates

Cost estimation provides data for review. Automatically blocking changes above a threshold requires configured policies or integrations supporting the corresponding cost data.

Do not assume every HCP Terraform workspace automatically blocks applies when the monthly estimate crosses a dollar amount.

### 11.2. Cost thresholds

For example, an organization wants extra review when a run raises the monthly estimate by more than $500 USD or exceeds a service budget. Thresholds should be defined by:

- Environment and service owner.
- Current baseline.
- Absolute cost and incremental delta.
- Duration and temporary costs during replacements.
- Resource coverage supported by cost estimation.

Thresholds can trigger advisory warnings, extra approvals, or mandatory gates depending on policy.

### 11.3. Avoid one-size-fits-all thresholds across workspaces

Dev, staging, and production have different purposes, loads, and budgets. A single threshold can trigger false positives for large workloads or miss dangerous jumps in small workloads.

Segment by project, service, environment, or cost center; enforce policies only when input data is reliable enough.

### 11.4. Cost estimates and FinOps Run Tasks

Run Tasks can send plan details or cost-related metadata to external FinOps systems when integrations support it. Those systems can combine budgets, contracts, usage forecasts, and ownership to make decisions.

Keep responsibilities clear: HCP Terraform generates runs/plans and estimates per supported capabilities; FinOps systems supplement billing and budget data; policies/workflows decide whether to block or require approval.

## 12. Combining policies, Run Tasks, and cost estimation

### 12.1. Each mechanism answers a distinct question

Consider a pull request upgrading a production database tier:

1. Cost estimation shows how much the monthly estimate increases under supported pricing models.
2. Policy checks verify the database tier, backups, and encryption meet organizational standards.
3. A post-plan Run Task sends the plan to change management or FinOps to check tickets and budgets.
4. Reviewers evaluate the plan, cost delta, policy results, and task results.
5. A pre-apply Run Task confirms the change window is still open.
6. Apply executes after mandatory conditions pass.
7. A post-apply task updates the CMDB or release record.

### 12.2. Do not check the same condition everywhere

Avoid duplicating the same rule:

- Variable validations check input formats/ranges.
- Policies check organizational invariants across multiple workspaces.
- Run Tasks check external systems such as ticket approvals.
- Cost estimation provides financial signals.

If the same rule exists in multiple places, establish one authoritative source and define each remaining layer's role. For example, policies can enforce encryption while module tests validate contracts and Run Tasks send results to compliance systems.

### 12.3. Classifying outcomes and responses

| Result | Meaning | Appropriate response |
|---|---|---|
| Policy pass | Plan satisfies evaluated rules | Continue remaining review steps |
| Policy advisory violation | Advisory rule violated | Record owner and remediation plan |
| Soft-mandatory violation | Violation requiring fix or permitted override | Fix plan or execute audited exception |
| Hard-mandatory violation | Mandatory violation | Fix configuration/policy per process; do not bypass standard runs |
| Run Task advisory | Integration warns or fails advisory | Surface and monitor; run may continue |
| Mandatory Run Task failed | Integration prerequisite unmet | Halt at blocking stage; investigate endpoint/condition |
| Cost estimate increased | Financial signal | Review delta, budget, and business justification |
| Cost estimate unavailable | Insufficient coverage/data | Supplement with FinOps sources; never treat as zero cost |

## 13. Designing CI/CD and exception governance

### 13.1. Pull requests

In pull requests:

- Generate a speculative plan.
- Run policy checks on the plan.
- Display cost estimates when supported.
- Run necessary post-plan Run Tasks.
- Link to the run, policy results, and task results.
- Require reviewers to inspect creates/updates/replaces/destroys and cost deltas.

### 13.2. Apply

Before apply:

- Confirm the plan belongs to the right commit and workspace.
- Confirm mandatory policies passed.
- Confirm mandatory Run Tasks completed.
- Confirm approval and change window.
- Use a least-privilege provider identity.

After apply, record the state version, run ID, and post-apply task outcomes.

### 13.3. Exception workflow

If policies or tasks support overrides:

1. Require a concrete justification.
2. Link a ticket/incident or business approval.
3. Specify the affected resources and exception expiration.
4. Record the approver and executor.
5. Track the remediation deadline.
6. Close the exception once configuration satisfies the policy.

Never use a permanent exception to mask recurring violations.

### 13.4. Do not lose control during integration outages

If a Run Task endpoint is unavailable, check whether the task is advisory or mandatory. For mandatory gates, pause applies until the endpoint recovers or a policy-compliant exception is approved. Never downgrade a task to advisory solely to push a deployment through.

If policy services or cost estimation are unavailable, monitor run status and follow platform behavior; never assume checks passed.

## 14. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Policy set does not run on workspace | Scope/assignment mismatch | Check policy set scope and workspace membership |
| Policy fails on unrelated resources | Rule too broad or wrong resource type handling | Filter by type/mode and test with plan fixtures |
| Soft-mandatory blocked | Runner lacks override rights or policy uses hard enforcement | Check enforcement level and permissions; do not bypass via other credentials |
| Run Task never invoked | Wrong stage/workspace association or run skipped that stage | Check task assignment and run lifecycle |
| Run Task timeout/unreachable | Endpoint, TLS, auth, or network error | Check health, auth, timeout, and masked logs |
| Mandatory task blocks run | External prerequisite unmet or integration error | Inspect task message, fix condition, or handle outage with audit |
| Post-apply task fails | Target system missed post-apply update | Perform idempotent retry and reconciliation; do not treat as rollback |
| Cost estimate blank | Workspace/plan/resource unsupported or missing data | Check coverage and supplement with FinOps sources |
| Estimate lower than billing | Usage, discounts, traffic, or out-of-coverage resources | Reconcile against cloud billing and assumptions |
| Estimate spikes unexpectedly | Region, size, count, or replacement changed | Compare per-resource breakdown and cost delta |

## 15. Implementation checklist

### Policy checks

- [ ] Policy sets have clear owners, sources, and versions.
- [ ] Policy scope targets the right organization/project/workspace.
- [ ] Rules enforce invariants without locking unnecessary internal implementations.
- [ ] Enforcement levels align with risk.
- [ ] Advisory/soft-mandatory/hard-mandatory behaviors are understood per engine.
- [ ] Policies include test fixtures and actionable error messages.
- [ ] Exceptions/overrides require approval and auditing.

### Run Tasks

- [ ] Tasks are bound to the right workspaces and stages.
- [ ] Mandatory/advisory modes reflect the impact of integration outages.
- [ ] Endpoints enforce authentication and TLS.
- [ ] Payloads are minimized and protected.
- [ ] Tasks handle retries/idempotency and timeouts.
- [ ] Owners/SLAs and outage procedures are defined.
- [ ] Post-apply tasks are treated as post-checks, not pre-apply gates.

### Cost estimation

- [ ] Feature is supported in the current plan/edition and workspace.
- [ ] Resource coverage and pricing assumptions are understood.
- [ ] Estimates are treated as approximations, not invoices.
- [ ] Unsupported resources are never assumed to be zero cost.
- [ ] Cost deltas are reviewed per resource and environment.
- [ ] Budget gates use separate policies/integrations when needed.
- [ ] Actual billing is reconciled in FinOps systems.

### Run workflow

- [ ] Plan, policy, task, and cost results link to the same run/commit.
- [ ] Apply proceeds only after approvals and mandatory checks.
- [ ] Provider identities and integration credentials hold least privilege.
- [ ] Logs, plan data, and task payloads never expose secrets.
- [ ] Exceptions have owners, expirations, and audit trails.
- [ ] Post-apply records include state versions, results, and reconciliation logs.

## 16. Self-assessment questions

1. What different questions do policy checks, Run Tasks, and cost estimation answer?
2. Why should policy sets be centrally managed and versioned?
3. How do advisory, soft-mandatory, and hard-mandatory differ?
4. Why is it necessary to verify enforcement behavior per policy engine?
5. How do pre-plan, post-plan, pre-apply, and post-apply Run Tasks differ in timing?
6. Why can a post-apply task not prevent an apply that already finished?
7. How can a mandatory Run Task affect deployment availability?
8. Why do Run Task endpoints require idempotency, TLS, and authentication?
9. What data does cost estimation rely on and what are its limitations?
10. Why does an unestimated resource not mean it is free?
11. Does cost estimation automatically block applies when a budget is exceeded?
12. How do you combine policies, Run Tasks, and cost estimation without duplicating checks?

Learners are ready to integrate control mechanisms in HCP Terraform when they can select the right layer for each requirement, place gates at the right run stage, protect data sent to integrations, and interpret cost estimates within their supported scope.
