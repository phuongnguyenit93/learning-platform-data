# Inspecting Plan Previews to Detect Unexpected Changes

In an Infrastructure as Code (IaC) workflow, a change preview (*plan preview*) shows which actions the tool intends to execute before touching live infrastructure. With Terraform, `terraform plan` compares the configuration, state, and resource status read by providers, then presents proposed operations such as creating, updating, replacing, or destroying resources.

Reading the plan is a critical control step before `apply`. A small code edit can cause Terraform to replace servers, delete a database, broaden IAM permissions, or alter network routes. Reviewers need to understand every action, verify whether changes match intent, identify side effects, and request clarification whenever a plan contains unexpected operations.

## 1. What Does a Plan Preview Show?

A Terraform plan generates a projection of changes needed to bring infrastructure in line with the declared configuration. This process typically includes:

1. Reading Terraform configurations and invoked modules.
2. Reading current state from the backend.
3. Refreshing resource state via providers, unless refresh is disabled or restricted.
4. Computing the diff between desired configuration and observed state.
5. Constructing an execution graph ordered by dependencies.
6. Displaying proposed changes for operator review.

Plans can reveal changes caused by source code edits, out-of-band manual edits, provider differences, or input changes. However, a plan reflects only what Terraform and providers know at plan time. It does not prove an application will function after deployment, nor can it detect external changes that providers do not read.

## 2. Recognizing Action Types in a Plan

In per-resource output, Terraform uses symbols to indicate proposed actions:

| Common Symbol | Action | Review Considerations |
|---|---|---|
| `+` | Create | Provisions a new resource; verify name, region, network, cost, and permissions |
| `~` | Update in-place | Modifies attributes without replacing the resource; check for downtime or runtime impact |
| `-` | Destroy | Deletes a resource; verify data, dependencies, and deletion rationale |
| `-/+` | Destroy then create | Replaces the resource; may cause downtime or data loss without protection strategies |
| `+/-` | Create then destroy | Creates the new resource first and destroys the old one when that ordering applies; verify cutover and dependencies |
| `<=` | Read / data source | Reads data; verify data source and when values are resolved |

Symbols can vary slightly by context and Terraform version, so always read both the action summary and the attributes beneath it. In particular, never look only at counts of added or modified resources; a single replace or destroy can outweigh dozens of in-place updates.

### Create

New resources can increase costs, expand the attack surface, or open new connections. Check:

- Is the resource in the right environment, account/project, and region?
- Are CIDRs, subnets, firewall rules, and public endpoints appropriate?
- Do IAM roles/policies adhere to least privilege?
- Are sizing, counts, retention, and backup settings right?
- Does the resource name or identifier conflict with an existing object?

### Update In-Place

Update in-place does not automatically mean zero downtime. Changing database parameters, listeners, certificates, firewall rules, storage policies, or server settings can disrupt connections or alter application behavior. Inspect old and new attributes, consult provider documentation for impact, and determine whether a maintenance window is needed.

### Destroy and Replace

Destroy or replace operations require elevated scrutiny. Check:

- Does the resource hold data or critical identifiers?
- Does the action affect DNS, IPs, endpoints, volumes, databases, or dependent resources?
- Is the provider forcing replacement due to an immutable attribute?
- Are backups, restores, or migrations required beforehand?
- Is a `create_before_destroy` strategy appropriate, and are quotas/names/addresses sufficient to provision concurrently?

Replacing a resource may yield a new resource with a different ID. Systems referencing the old ID, IP, or endpoint must be evaluated separately.

## 3. Reading Attribute Diffs, Not Just Headers

Beneath each resource header, the plan shows old and new attribute values. Reviewers should examine changes directly affecting security, networking, data, availability, and cost.

Illustrative example:

```text
# aws_security_group_rule.app_https will be created
+ resource "aws_security_group_rule" "app_https" {
    + type        = "ingress"
    + protocol    = "tcp"
    + from_port   = 443
    + to_port     = 443
    + cidr_blocks = ["0.0.0.0/0"]
  }
```

This plan creates an HTTPS ingress rule from all IPv4 addresses. That might be intentional for a public load balancer, but suspicious if attached to a database server or an internal-only service. Cross-check against the environment's architecture and security standards.

Another example:

```text
# aws_db_instance.primary must be replaced
-/+ resource "aws_db_instance" "primary" {
      identifier = "orders-db"
      # ...
  }
```

The `must be replaced` line indicates Terraform plans to replace the database. Expand the plan details to find which attribute forces replacement, check how the provider executes the replacement, and evaluate backups, restores, endpoints, replication, downtime, and data loss risks. Never approve simply because the resource name and overall configuration look familiar.

## 4. Finding Why a Resource Is Being Replaced

Some provider attributes can be updated in-place; others cannot be modified after creation. When an immutable attribute changes, Terraform plans a resource replacement.

Common causes:

- Changing subnet, availability zone, or an immutable identifier attribute.
- Changing an AMI/image or initialization configuration that forces instance recreation.
- Renaming or modifying a field treated as immutable by the API/provider.
- Modifying an upstream field whose dependency forces downstream replacement.
- Upgrading a provider that changes how schemas or attributes are managed.
- Refactoring resource addresses without declaring appropriate address moves.

In plans, Terraform typically flags the attribute causing replacement with annotations such as `forces replacement` or similar explanations. Locate that exact attribute and check the documentation for the pinned provider version.

If only a resource's code address changed while the underlying real resource should remain intact, consider using a `moved` block so Terraform recognizes an address migration. Avoid letting a module or resource rename accidentally turn into a destroy/create.

## 5. Identifying Values Unknown at Plan Time

Some values become known only after a resource is created or another operation finishes. Terraform typically displays these as `(known after apply)`.

Example:

```text
  + resource "aws_lb" "app" {
      + arn      = (known after apply)
      + dns_name = (known after apply)
      + name     = "orders-app"
    }
```

This is not automatically an error. ARNs or DNS names are typically generated by the cloud provider. However, assess whether unknown values affect critical decisions:

- Is an unknown output being fed into DNS, policies, or dependent resources?
- Can the scope of permissions, network rules, or endpoints be determined ahead of time?
- Does a data source deferred until apply prevent the plan from showing the full impact?
- Do reviewers have enough information to assess security boundaries and costs despite unknown final values?

If unknown values prevent a safe evaluation, split changes into phases, provision foundational resources first, or add post-apply checks prior to promotion.

## 6. Recognizing Drift and Out-of-Band Changes

A plan may reveal differences caused by manual edits or updates from another tool. Examples:

- A security group port opened manually via the console.
- Instance counts adjusted by an autoscaler.
- An IAM policy updated by a different pipeline.
- A Kubernetes controller modifying replica counts.
- Database parameters edited directly during incident response.

Not every difference should be reverted. Determine which attributes are owned by Terraform and which are managed by runtime controllers. If an autoscaler is authorized to adjust `desired_capacity`, the plan will reflect that diff; design clear ownership boundaries and consider `ignore_changes` strictly for handed-off attributes.

For manual changes, trace audit logs, change tickets, and the actor before deciding. If the change is valid and should be kept, update the IaC source via a pull request. If unauthorized, the plan can revert the resource to desired state after impact assessment.

Do not use `terraform plan -refresh=false` by default to shorten plan output. Disabling refresh prevents the plan from detecting new infrastructure drift. Use it only with clear justification and compensating controls.

## 7. Checking Dependencies and Cascading Impact

A change to a root resource can ripple across many dependent resources. For instance, replacing a VPC or subnet can cascade into servers, load balancers, databases, routes, and security groups. Modifying an IAM role can break access for multiple workloads.

When reviewing, check:

- Which resources are created, updated, replaced, or destroyed together?
- Does the change propagate to other modules, states, or environments?
- Which outputs change, and which consumers rely on them?
- Is any dependency removed before consumers are updated?
- Could create/destroy ordering cause outages or broken access paths?
- Could quotas, naming limits, or IP exhaustion cause parallel creation to fail?

The plan shows the projected action graph, but reviewers must still understand architectural relationships. A plan touching many resources can be reasonable during a platform-wide change; a one-line plan can be catastrophic if that line replaces a production database.

## 8. Assessing Security, Data, and Cost Impact

Conduct a focused review across these risk areas:

| Category | Changes to Watch |
|---|---|
| Network | CIDRs, public IPs, routes, ingress/egress, firewalls, endpoints, and peering |
| Identity | Principals, trust policies, IAM permissions, service accounts, and secret access |
| Data | Database replacement, disks, encryption, backups, retention, and deletion protection |
| Availability | Replica counts, autoscaling limits, health checks, zones, and load balancer targets |
| Cost | Instance sizes, counts, service tiers, storage capacity, and newly created resources |
| Compliance | Regions, tagging, encryption, public access, and mandatory policies |
| Secrets | Sensitive values, secret references, outputs, and data potentially exposed in plans |

Saved plans and JSON exports can contain sensitive data. Never post plans, state, or `terraform show -json` output to public logs or pull-request comments. Store artifacts in access-controlled storage with limited retention, and share only sanitized summaries.

## 9. Safe Plan Generation and Review Workflow

A baseline Terraform workflow:

```bash
# Initialize backend and providers per project configuration
terraform init

# Validate configuration
terraform fmt -check -recursive
terraform validate

# Create saved plan
terraform plan -var-file="env/production.tfvars" -out="tfplan"

# Inspect saved plan in an appropriately permissioned environment
terraform show tfplan
```

After review and approval, the pipeline applies the exact saved plan:

```bash
terraform apply -input=false tfplan
```

Using a saved plan ensures the exact reviewed plan is applied. However, a saved plan becomes stale if state or related conditions change, and Terraform may reject applying an outdated plan. When that happens, generate a new plan and repeat review—never attempt to force an outdated plan.

Key controls:

1. Use pinned Terraform and provider versions, such as via `.terraform.lock.hcl`.
2. Run plan against the right root module, backend, workspace/account, and environment.
3. Enforce state locking and restrict jobs allowed to write to the same state.
4. Bind the saved plan to the commit SHA, pipeline run, and target environment.
5. Review destroy/replace actions and network, IAM, and database changes first.
6. Protect saved plans and logs as sensitive data.
7. Apply only the approved artifact; if regenerated, return to review.

## 10. Using Exit Codes and Automating Checks

Terraform supports `-detailed-exitcode` so pipelines can distinguish whether changes exist:

| Exit Code | Meaning |
|---:|---|
| `0` | Plan succeeded with no changes needed |
| `1` | Error creating plan |
| `2` | Plan succeeded and changes are proposed |

Shell example:

```bash
set +e
terraform plan -detailed-exitcode -out=tfplan
plan_status=$?
set -e

case "$plan_status" in
  0)
    echo "No changes."
    ;;
  1)
    echo "Plan failed." >&2
    exit 1
    ;;
  2)
    echo "Changes detected; review and approval required."
    ;;
  *)
    echo "Unexpected exit code: $plan_status" >&2
    exit "$plan_status"
    ;;
esac
```

Pipelines must treat exit code `2` as a successful plan with changes, not an error. The snippet above illustrates shell handling; adapt syntax and state persistence for your specific runner.

Plan JSON can be analyzed automatically to enforce policies—such as blocking production database deletion, forbidding security groups from exposing SSH to the Internet, or requiring storage encryption. `terraform show -json tfplan` can expose sensitive data, so analysis must run in a trusted environment without printing full JSON to logs.

A policy check should clearly answer:

- Which actions are strictly prohibited?
- Which actions require additional approval?
- Which attributes must remain unchanged?
- Which exceptions are permitted and who can approve them?
- What evidence must be retained for audit?

Automation catches risky patterns, but it does not replace architectural review for complex changes.

## 11. Common Plan Review Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Checking only total changed resource counts | Misses a dangerous destroy/replace | Inspect critical actions and their attributes individually |
| Reading only the final `Plan: ...` summary line | Fails to understand why a resource is replaced | Locate `forces replacement` attributes and dependencies |
| Assuming update in-place means zero downtime | Services may be disrupted during config changes | Check provider/API behavior and operational requirements |
| Ignoring `(known after apply)` | Cannot assess impact of deferred values | Identify source and plan post-apply verification |
| Applying stale plans | Plan no longer matches current state | Regenerate plan if stale or rejected |
| Disabling refresh to shrink diffs | Fails to notice new drift | Keep default refresh and investigate discrepancies |
| Overusing `-target` | Sees only part of the change graph | Use full plans; target only for specific operational reasons |
| Posting plans/JSON publicly | Risks leaking state and secrets | Protect artifacts, redact content, and restrict viewers |
| Assuming policy checks replace humans | Misses context and business impact | Combine policies, human review, and acceptance criteria |

## 12. Pre-Approval Plan Checklist

- [ ] Plan was generated from the right commit, root module, backend, account, and environment.
- [ ] Terraform/provider versions are appropriate and pinned.
- [ ] No unintended resource destroy/replace actions exist.
- [ ] Every create/update is properly scoped and justified.
- [ ] Attributes forcing replacement and dependency impacts have been checked.
- [ ] `(known after apply)` values do not obscure critical security or operational decisions.
- [ ] Drift and out-of-band changes have been traced and categorized.
- [ ] Network, IAM, data protection, availability, and cost meet requirements.
- [ ] Saved plans and JSON outputs are protected as sensitive data.
- [ ] Policy checks and additional approvals are complete where required.
- [ ] Plan remains valid at apply time and the pipeline applies the exact approved artifact.
- [ ] Post-apply verification is planned for service-impacting changes.

Plan preview is the final opportunity to understand impact before changing real infrastructure. By reading individual actions, identifying replacement triggers, inspecting unknown values, checking drift, and evaluating dependencies, reviewers can catch unintended changes before they cause downtime, data loss, privilege expansion, or cost spikes. Combining human review with policy checks and protected saved plans makes IaC workflows controllable and traceable.
