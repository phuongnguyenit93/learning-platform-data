# Avoiding Overuse of `-target`, `-auto-approve`, and `ignore_changes`

## Objectives

Terraform is designed to compare desired configuration against state and real-world infrastructure, then generate a plan showing all changes required within the scope of the root module. Certain flags and arguments alter how Terraform plans, prompts for confirmation, or handles differences between configuration and runtime values. Using them without proper controls easily hides related changes, bypasses review, or lets drift persist unchecked.

Three mechanisms must be clearly understood:

- **`-target`:** restricts a plan or apply run to specified resources or modules and their required dependencies. It is an exceptional tool for special situations, not a routine way to split deployments.
- **`-auto-approve`:** skips the interactive confirmation prompt before `apply`. It does not verify that the plan is safe, does not replace organizational approval, and does not automatically add a policy gate.
- **`lifecycle.ignore_changes`:** instructs Terraform to ignore differences in specified attributes during update planning. It transfers control over those attributes to another mechanism and can mask drift.

This lesson belongs to the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module. The module teaches practical infrastructure management with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and the dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. In the **Patterns and Pitfalls** chapter, this lesson focuses on avoiding overuse of these three mechanisms and understanding their impact on the dependency graph, reviews, drift, and deployment workflows.

After completing this lesson, you will be able to:

- Explain why a targeted plan does not represent all changes in the root module.
- Recognize the rare cases where `-target` may be warranted and how to return to a full plan.
- Distinguish `-auto-approve` from approval gates in CI/CD or HCP Terraform.
- Use saved plans to review and apply the exact approved artifact.
- Understand precisely which attributes are ignored by `ignore_changes` and its effect on drift.
- Identify owners of attributes managed by external autoscalers or controllers.
- Choose alternatives such as `-replace`, module/state boundaries, or ownership adjustments.
- Design exceptions with clear justification, scope, expiration, and verification evidence.

## The three mechanisms and their primary risks

| Mechanism | What behavior does it change? | Risk when overused |
|---|---|---|
| `-target` | Limits considered resources/modules plus required dependencies | Incomplete plans; related changes deferred; state and outputs may lag behind full configuration |
| `-auto-approve` | Skips the Terraform CLI interactive confirmation prompt | Applies may run without human plan review; trigger/credential mistakes can cause unintended changes |
| `ignore_changes` | Ignores update diffs on specified attributes | Drift or security changes on those attributes are no longer flagged for correction by Terraform |

These three mechanisms solve three different problems. Never use one mechanism to compensate for deficiencies in another. For instance, `-target` does not replace module boundaries; `-auto-approve` does not replace approvals; `ignore_changes` does not replace clear ownership design.

## Why shouldn't `-target` be used as a routine deployment workflow?

The `-target` option directs Terraform to focus on a specific resource or module address and the dependencies needed to process that target. It is useful in certain recovery situations or when Terraform guides you through a special dependency graph issue. However, it is not a general-purpose mechanism for cherry-picking partial changes and treating the result as complete.

Example:

~~~bash
terraform plan -target=aws_instance.api
~~~

Terraform will include the instance and its required dependencies, such as the subnet or security group referenced by the instance. Other resources in the same configuration may be excluded from that plan, even if they need updates to reach the desired state.

### What a targeted plan can miss

- Changes to other resources not on the target's dependency path.
- Configuration changes related in business logic that are not represented via graph references.
- Drift in untargeted resources.
- Outputs or downstream values not yet updated across the full configuration.
- Required changes in other modules that are not dependencies of the target.
- Issues that only surface when evaluating the complete graph and full resource set.

Terraform warns when targeting is used because the resulting plan may not fully represent the configuration. After a targeted apply, the overall system state may still not have converged.

### Including dependencies does not mean including all consumers

If resource A references resource B, targeting A generally includes B so A can be created or updated. However, targeting B does not automatically bring every resource consuming B into the plan. That is why a targeted plan can yield partial results.

~~~mermaid
flowchart TD
    B[Network resource B] --> A[Application resource A]
    B --> C[Monitoring resource C]
    B --> D[DNS resource D]
    E[Target A] --> F[Terraform evaluates A and required dependencies]
    F -. does not automatically include .-> C
    F -. does not automatically include .-> D
~~~

If B changes, A, C, and D might all need adjustments. Targeting only A can leave C and D out of date.

## When can `-target` be justified?

Consider targeting only with a specific reason and a clear understanding of blast radius. Some cases include:

1. **Recovering from a partial apply failure:** one resource succeeded while others failed; a specific dependency needs handling after reconciling remote objects against state.
2. **Resolving a special dependency graph issue:** Terraform or provider documentation directs a narrowly scoped operation to bring the system into a state where a full plan can run.
3. **Narrowly scoped emergency change:** an incident process identifies the exact resource to address, the owner approves, and a full plan is scheduled immediately afterward.

Even in these cases, targeting is not considered a complete deployment. Record the reason, resource address, approver, plan artifact, and follow-up verification steps.

### Controlled targeted operation workflow

1. Identify why a full plan/apply cannot proceed.
2. Reconcile remote resources against Terraform state; verify whether the resource already exists.
3. Determine the exact resource address and relevant dependencies.
4. Generate a targeted plan saved to a file for review.
5. Inspect create/update/delete/replace actions, inputs, and outputs.
6. Obtain approval per incident/change management procedures.
7. Apply the exact reviewed saved plan.
8. Run a full plan without `-target` to surface remaining changes.
9. Review and resolve remaining differences until the full plan reflects desired state.
10. Document the reason for targeting and verification results.

Example of generating a targeted plan:

~~~bash
terraform plan -target=aws_instance.api -out=targeted.tfplan
terraform show targeted.tfplan
~~~

After review and approval:

~~~bash
terraform apply targeted.tfplan
~~~

Follow immediately with a full plan:

~~~bash
terraform plan -out=full-after-target.tfplan
terraform show full-after-target.tfplan
~~~

The full plan is a mandatory verification step to reveal any unapplied changes. Never assume a successful targeted apply means the entire configuration is synchronized.

### Avoid using `-target` to break a module into phases

If a team routinely targets individual resources to deploy a large system, revisit the module and state structure:

- Groups of resources with independent lifecycles and owners should have appropriate module or state boundaries.
- Resources with clear dependencies should reference outputs/inputs so Terraform constructs the graph.
- When phased orchestration is needed, use conditional pipeline stages and explicit contracts.
- When multiple teams modify the same area, clarify ownership and concurrency.

Do not use `-target` as a manual orchestrator in place of the dependency graph. That forces operators to memorize ordering, risks skipping resources, and makes plans hard to review.

## Distinguishing `-target` from `-replace`

These two options serve different purposes:

| Option | Meaning |
|---|---|
| `-target=ADDRESS` | Limits the evaluated set of resources/modules plus required dependencies |
| `-replace=ADDRESS` | Instructs Terraform to replace a specific resource in the plan |

If the goal is to recreate a broken instance or perform an intentional replacement, `-replace` expresses that intent more accurately than targeting the resource. Example:

~~~bash
terraform plan -replace=aws_instance.api -out=replace.tfplan
terraform show replace.tfplan
~~~

Carefully review whether replacement causes downtime, IP changes, data loss, or dependency ripple effects. `-replace` does not mean “run only this resource”; Terraform still plans the full configuration and includes related changes.

## Why must `-auto-approve` be controlled?

In interactive mode, Terraform displays the plan and waits for user confirmation before applying. The `-auto-approve` flag skips that prompt:

~~~bash
terraform apply -auto-approve
~~~

This is useful in automation that already enforces other review and approval layers. However, if a pipeline invokes it directly from an unprotected trigger, Terraform can execute destructive changes without anyone ever reading the plan.

`-auto-approve` only suppresses the Terraform CLI confirmation prompt. It does not:

- Verify the plan matches business intent.
- Distinguish safe resources from critical production resources.
- Replace code review, change approval, or policy-as-code.
- Guarantee the pipeline's credentials follow least privilege.
- Guarantee the plan came from a reviewed commit.
- Automatically check quotas, costs, downtime, or data loss.
- Protect against triggering on the wrong branch or a stale artifact.

### Terraform's CLI prompt differs from organizational approval

A CLI prompt is a terminal interaction. Organizational approval is a decision backed by identity, authority, evidence, and an audit trail. The two are not equivalent.

A pipeline can skip the CLI prompt while still enforcing manual approval stages, protected environments, policy checks, and isolated apply permissions. Conversely, skipping the prompt with no approval gate removes a critical control layer.

### Never use auto-approve across all branches

A common design pattern:

| Event | Appropriate behavior |
|---|---|
| Pull request from an untrusted branch | Format, validate, test; plan in a safe context; no production apply permissions |
| Pull request open for review | Generate a plan artifact for reviewers to inspect |
| Merge to a protected branch | Regenerate plan from the merged commit and current state |
| Staging deployment | Apply per environment policy; can be automatic if pre-approved by design |
| Production deployment | Independent approval, protected environment, and restricted apply identity |
| Emergency incident | Break-glass procedure with an accountable operator, audit, and post-incident review |

Never grant production credentials to code or pipelines modifiable by untrusted contributors.

## Saved plans and approvals in CI/CD

A standard way to review before applying is generating a saved plan:

~~~bash
terraform plan -out=tfplan
terraform show tfplan
~~~

Once reviewers or an approval gate approve that exact plan artifact:

~~~bash
terraform apply tfplan
~~~

When passed a saved plan, `apply` executes the saved plan without prompting interactively. Thus, `-auto-approve` is not needed to apply a saved plan. Approvals must happen prior to the `apply` step in the pipeline or change management system.

### Saved plans must be protected

Plan files can contain sensitive details and infrastructure metadata. Treat them as security-sensitive artifacts:

- Allow only authorized users and jobs to read them.
- Bind artifacts to commit SHA, workspace, environment, and run ID.
- Never upload them to public locations or raw logs.
- Enforce short retention and purge per policy.
- Never allow untrusted PR jobs to overwrite plan artifacts of privileged jobs.
- Apply the exact reviewed artifact; if the plan is stale or state changed, generate and review a new plan.

A saved plan becomes invalid if state changes after plan creation. When Terraform rejects applying a stale plan, never attempt to force the old artifact; generate a fresh plan.

### Example two-step pipeline

~~~text
Pull request
    |
    v
Format / validate / tests
    |
    v
Plan with required read-only identity
    |
    v
Review plan artifact
    |
    v
Merge into protected branch
    |
    v
Generate or confirm plan tied to merged commit
    |
    v
Policy checks + cost checks
    |
    v
Manual approval / protected environment
    |
    v
Apply exact saved plan
    |
    v
Post-apply verification
~~~

If a pipeline plans on a pull request and applies after merge, ensure the commit and state remain aligned. A safer design typically regenerates the plan from the merged commit, then reviews/approves that final artifact.

## Designing controlled auto-apply

Not every environment requires manual approval. A team may auto-apply staging or ephemeral environments if scope is bounded and risk is accepted. What matters is defining automation conditions upfront.

Recommended conditions:

- Protected branches with mandatory code reviews.
- Controlled CI workflows that never expose production credentials to untrusted forks/PRs.
- Saved plans tied to commit and environment.
- Policy checks validating region, encryption, tags, resource allowlists, and cost thresholds.
- Apply roles scoped by workspace/account/project.
- State backends with locking and appropriate access controls.
- Pipeline concurrency controls preventing conflicting applies.
- Post-apply health checks and outcome notifications.
- Stop/rollback or recovery procedures when apply fails.

### Separating plan and apply identities

Plan jobs typically need permission to read state and refresh resources. Apply jobs need permission to mutate infrastructure. When supported by the platform, separate identities to reduce risk when plan jobs evaluate untrusted code.

Never share a single long-lived administrative credential across all pipelines. Prefer OIDC/federation or short-lived credentials scoped by repository, branch, environment, and audience.

## Understanding `lifecycle.ignore_changes` properly

`ignore_changes` is a `lifecycle` meta-argument inside a resource block. It directs Terraform to ignore differences on specified attributes when planning resource updates. This is useful when another system intentionally owns a runtime attribute.

For example, Terraform creates an Auto Scaling Group with an initial desired capacity, and an autoscaler subsequently adjusts instance counts based on load:

~~~hcl
resource "aws_autoscaling_group" "application" {
  name                = var.asg_name
  min_size            = 2
  max_size            = 8
  desired_capacity    = var.initial_capacity
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = var.launch_template_id
    version = "$Latest"
  }

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

Here Terraform still creates the ASG with the initial `desired_capacity`. On subsequent update plans, Terraform ignores differences on that attribute so the autoscaler can adjust capacity without Terraform pulling it back to the configured value.

### `ignore_changes` does not ignore everything

Key facts to remember:

- It applies only to the specified attributes, not automatically to every change on the resource.
- It affects diffs during update planning; configured values are still used during initial creation.
- Unlisted attributes remain managed by Terraform as usual.
- It does not suppress API errors, provider errors, or configuration validation errors.
- It does not stop Terraform from destroying the resource if removed from configuration or allowed by lifecycle.
- It does not provide monitoring, auditing, or security controls in place of the external owner.

### `ignore_changes = all`

Terraform supports `ignore_changes = all` to ignore all attribute diffs during updates. The resource is still created initially from configuration and can still be destroyed when removed from configuration. Using `all` means Terraform essentially stops reconciling the resource's attributes after creation.

This is a very broad setting. Consider it only when a resource is handed over completely to another system after bootstrap and lifecycle/ownership are explicitly designed. In most cases, ignore only specific attributes.

## When is `ignore_changes` reasonable?

Examples include:

1. **Autoscaler managing capacity:** Terraform provisions the Auto Scaling Group structure, while an autoscaler adjusts desired capacity from metrics.
2. **Controller managing an annotation or label:** a Kubernetes controller adds or updates a well-defined field while Terraform manages the rest of the config.
3. **Service managing a runtime value:** another service updates an explicitly designated external-owned attribute that Terraform should not overwrite.

Every case must have a concrete owner, authoritative source, inspection method, and change process. Without these, `ignore_changes` easily becomes a way to sweep drift under the rug.

### Do not use `ignore_changes` to mask configuration errors

Bad example:

~~~hcl
resource "aws_security_group" "application" {
  name   = var.security_group_name
  vpc_id = var.vpc_id

  lifecycle {
    ignore_changes = all
  }
}
~~~

If another team accidentally opens ingress to the Internet, Terraform may not propose reverting the ignored attributes. This can conceal severe security drift.

Fix the source of the discrepancy when:

- Someone edits a resource outside Terraform without an ownership contract.
- A provider returns a value different from configuration due to a bug or normalization.
- A module sets a bad default or unstable expression.
- Multiple states manage the same resource.
- A controller modifies a field that Terraform must still control.

Never use `ignore_changes` merely to make a plan turn “green” before understanding the root cause of a diff.

## Defining attribute ownership

Before ignoring an attribute, document who owns it:

| Attribute | Owner | Authoritative source | Control |
|---|---|---|---|
| VPC CIDR | Network Terraform state | HCL and change review | Full plan, policy |
| ASG desired capacity | Autoscaler | Scaling policy/metrics | Monitoring and autoscaler events |
| ASG min/max capacity | Platform Terraform state | HCL | Plan and approval |
| Kubernetes replica count | HPA or GitOps, by design | HPA spec or GitOps repo | Metrics, rollout, audit |
| Security group ingress | Security/network team | Policy and Terraform code | Security scan, drift detection |

Never allow two systems to co-own the same attribute. If both Terraform and an autoscaler write `desired_capacity`, one system can continuously undo the other's changes.

### What should an ownership contract record?

- Exact attribute name and resource address.
- System responsible for modifying the attribute.
- Reason the attribute must be managed outside Terraform.
- Scope and effective duration.
- How runtime values are monitored and abnormal changes detected.
- Who is authorized to change ownership or remove `ignore_changes`.
- Contingency plan if the external controller stops working.

If the external owner is retired, decide how to return control to Terraform and remove `ignore_changes` via a reviewed change.

## `ignore_changes` and drift detection

Drift is the difference between desired configuration/state and actual infrastructure. When an attribute is listed in `ignore_changes`, Terraform intentionally stops proposing adjustments for it during update plans. Consequently, a normal plan is no longer sufficient proof that the runtime attribute complies with policy.

To keep externally owned attributes under control:

- Use monitoring/API inventories to observe actual runtime values.
- Configure thresholds and alerts for out-of-bounds values.
- Verify the controller is healthy and emitting audit events.
- Enforce independent policies checking security invariants.
- Periodically review the list of `ignore_changes` entries and their owners.

For example, an autoscaler may adjust `desired_capacity`, while `min_size` and `max_size` remain managed by Terraform. Policies or monitoring should alert if capacity breaches business bounds or if the autoscaler stalls.

### Removing `ignore_changes` safely

When returning ownership to Terraform:

1. Confirm the external controller has stopped writing to the attribute.
2. Read the current runtime value.
3. Decide on the desired value and update HCL.
4. Remove the exact attribute from `ignore_changes`.
5. Run `plan` and confirm Terraform proposes only the intended change.
6. Apply following approval.
7. Monitor both controller and resource afterward to verify there are no dual writers.

Do not remove `ignore_changes` before stopping the controller if the controller will continue mutating the value. Two systems can enter an update loop.

## Common anti-patterns

| Anti-pattern | Consequence | Better design direction |
|---|---|---|
| Targeting individual resources on every deploy | Plans miss related changes; manual ordering required | Dependency graph, module boundaries, and pipeline stages |
| Targeting to avoid seeing a `destroy` action | Hides destructive changes that need review | Understand the destroy cause, fix config/lifecycle, and review full plan |
| Auto-approving directly on PRs from forks | Untrusted code can trigger applies | Separate PR validation from privileged applies |
| Auto-approving production with no gate | No independent approval for risky changes | Saved plans, policies, protected environments, and approvals |
| Applying a stale plan after state changed | Plan is stale or no longer matches current state | Generate a fresh plan and re-review |
| `ignore_changes = all` to silence diffs | Terraform stops reconciling almost the entire resource | Identify externally owned fields and ignore narrowly |
| Ignoring security group rules to avoid conflicts | Permissive drift may go undetected | Partition resource ownership and enforce security policies |
| Ignoring fields for a provider bug without tracking | Bugs/unexpected behavior remain hidden long-term | Pin versions/time-bound workarounds, file issues, and add tests |
| Targeting a timed-out resource without checking state | Risk of creating duplicates or deleting wrong objects | Reconcile remote inventory against state and import/recover |
| Treating `-auto-approve` as proof CI checked the plan | Confuses skipping a prompt with approval | Add a separate approval stage tied to the exact artifact |

## Decision examples

### Scenario 1: a resource fails mid-way through a partial apply

An apply creates networking successfully, but an instance times out. Do not target the instance immediately. First verify whether the cloud created the instance and whether state recorded its ID. If the resource exists remotely but is missing from state, perform import/reconciliation per procedure. If a targeted plan is needed for recovery, document the reason, review dependencies, and run a full plan afterward.

### Scenario 2: an autoscaler modifies `desired_capacity`

If the autoscaler is the official owner, you can put `ignore_changes` solely on `desired_capacity`. Terraform continues managing min/max, subnets, and launch templates. Monitoring tracks actual `desired_capacity`; policies constrain min/max and alert if autoscaling behaves abnormally.

### Scenario 3: a pipeline needs automated staging deployments

Promptless automation is viable if branches are protected, plans tie to commits, policy and cost checks pass, apply identities are narrowly scoped, state uses locking, and post-apply verification runs. Production can still require separate approval.

### Scenario 4: a provider causes a perpetual diff

Do not add `ignore_changes` across the whole resource. Compare HCL, plan, state, and API responses to pinpoint which field is normalized or hitting a provider bug. If an external controller owns it, ignore just that field and record a contract. Otherwise, upgrade/fix the provider or adjust source configuration.

### Scenario 5: replacing a specific resource intentionally

Use `-replace` to state replacement intent and review the plan and impact. Never use `-target` just because you want Terraform to “touch” that resource; targeting narrows the graph and can omit other needed changes.

## Checklists before using each mechanism

### Before using `-target`

- [ ] A specific exception rationale exists and is recorded.
- [ ] The exact resource address is identified.
- [ ] Remote object and state have been inspected.
- [ ] Included dependencies and potentially omitted consumers are understood.
- [ ] The targeted plan is saved and reviewed.
- [ ] Approval matches the risk level.
- [ ] Only the approved saved plan is applied.
- [ ] A full plan follows the targeted apply and remaining diffs are handled.
- [ ] Targeting is not turned into a routine deployment workflow.

### Before using `-auto-approve`

- [ ] An approval/policy gate exists independently of the CLI prompt.
- [ ] Branches, workflows, and artifacts are protected.
- [ ] Plans are reviewed and bound to commit/environment.
- [ ] Apply identity follows least privilege.
- [ ] State backend enforces locking and auditing.
- [ ] Concurrency controls and post-apply checks are active.
- [ ] Untrusted PRs/forks never receive production apply privileges.
- [ ] Runbooks exist for failed applies and destructive changes.

### Before using `ignore_changes`

- [ ] The exact attribute to ignore is identified.
- [ ] An external owner and authoritative data source exist.
- [ ] No two systems write to the same attribute.
- [ ] Runtime values remain checked by monitoring/policy.
- [ ] Ignore scope is as narrow as possible.
- [ ] Reason, owner, review date, and removal criteria are documented.
- [ ] Security drift or unexplained provider bugs are not masked.
- [ ] Impact when the external controller stops working has been assessed.

## Self-check questions

1. Why can `-target` produce an incomplete plan even though the target's dependencies are included?
2. After a targeted apply, what must be done to verify the entire root module has converged?
3. When does `-replace` express intent more accurately than `-target`?
4. Which step does `-auto-approve` skip, and which approvals does it not replace?
5. Why must a saved plan be protected as an artifact that may contain sensitive data?
6. When applying a saved plan, what happens if state has already changed?
7. How does `ignore_changes` affect resource creation versus updates differently?
8. How does `ignore_changes = all` reduce reconciliation capability?
9. Why should security group attributes not be ignored merely to silence a diff?
10. What elements belong in an ownership contract for an attribute managed by an autoscaler?

You have mastered this lesson when you can review a Terraform pipeline, explain why a given targeting run is an exception, design approvals independent of CLI prompts, and prove that every ignored attribute still has a clear owner and observability. Every exception must carry a scope, rationale, evidence, and a plan to return to full reconciliation.

Terraform works safest when the dependency graph captures full relationships, plans are reviewed before apply, and every attribute has one clear owner. Reserve `-target` for recovery or special exceptions followed by a full plan; bypass CLI prompts with `-auto-approve` only when the pipeline already enforces equivalent approval and policy gates; use `ignore_changes` solely for attributes managed and monitored by another system. Never let these three mechanisms obscure actual state or replace change governance.

## References

- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: apply](https://developer.hashicorp.com/terraform/cli/commands/apply)
- [Terraform: Resource lifecycle meta-arguments](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle)
- [Terraform: Target resources](https://developer.hashicorp.com/terraform/cli/commands/plan#resource-targeting)
- [Terraform: Automation](https://developer.hashicorp.com/terraform/tutorials/automation/automate-terraform)
