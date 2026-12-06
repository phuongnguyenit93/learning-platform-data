# How Previews Represent Create, Update, Replace, and Destroy

Before applying an Infrastructure as Code (IaC) change, operators need to know which resources the tool expects to affect. A small edit in code might only update a tag, or it might cause a server to be replaced, a volume to be deleted, or a network rule to be widened. Reading only the modified code lines without inspecting the comparison against current infrastructure can cause teams to miss critical impacts.

**A change preview (plan or preview) is an analysis output showing which resources an IaC tool intends to create, update, replace, delete, or read to bring infrastructure to the desired state.** With Terraform, the `terraform plan` command reads configuration, state, and provider information to build the plan. Operators can inspect the plan before using `terraform apply` to execute it.

A plan helps answer three questions: which resources are affected, which actions will be performed, and why the tool considers those actions necessary. It is a vital basis for reviewing and approving changes. However, a plan reflects what the tool knows at the time it is generated; live state or inputs can change before apply.

## Where Does Plan Sit in the Change Lifecycle?

An IaC tool typically compares three sources of information:

- **Desired configuration:** IaC code describing the resources and attributes the team wants.
- **State:** data recording resources already managed by the tool and the mapping between code addresses and live resources.
- **Live infrastructure:** attributes readable by providers or APIs from the running platform.

Terraform uses this information to identify differences and plan actions. In a standard plan run, Terraform also refreshes object information from providers before computing changes, unless the user alters refresh behavior with relevant options.

```mermaid
flowchart TD
    A[IaC code and input variables] --> D[Terraform plan]
    B[Current state] --> D
    C[Live infrastructure via provider] --> D
    D --> E[List of planned actions]
    E --> F[Review impact and dependencies]
    F --> G{Approved?}
    G -- No --> H[Modify code or stop]
    H --> A
    G -- Yes --> I[Terraform apply]
    I --> J[Update infrastructure and state]
    J --> K[Post-deployment verification]
```

Plan does not directly modify remote resources. It describes proposed operations and helps operators catch unexpected actions before execution. Once approved, teams can apply the exact saved plan to maintain the link between what was reviewed and what gets deployed.

## Types of Actions in a Terraform Plan

Terraform represents actions per resource. Common symbols in text output:

| Symbol | Action | Meaning |
|---|---|---|
| `+` | Create | Create a new resource |
| `~` | Update in-place | Update attributes of an existing resource without replacing the resource |
| `-` | Destroy | Delete an existing resource |
| `-/+` | Destroy then create | Delete the old resource and then create a new resource to replace it |
| `+/-` | Create then destroy | Create the replacement resource first, then delete the old resource; typically associated with `create_before_destroy` |
| `<=` | Read during apply | Read data during the apply phase because required values cannot yet be determined during plan |
| ` ` or no change symbol | No-op | No modification action for that resource |

The symbols in the table reflect standard Terraform CLI formatting. Exact display details can vary across versions or IaC tools, yet the review goal remains identifying resources to be created, updated, replaced, deleted, or read.

### Creating a New Resource (`+`)

When code declares a new resource and state has no corresponding resource, the plan typically shows a create action.

Example:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "example-production-logs-2026"
}
```

A condensed plan might display:

```text
# aws_s3_bucket.logs will be created
+ resource "aws_s3_bucket" "logs" {
    + bucket = "example-production-logs-2026"
    + id     = (known after apply)
  }
```

`+` indicates Terraform expects to create the bucket. `id` is unknown beforehand because the provider assigns the value upon resource creation. Reviewers must confirm the name, account, region, encryption, access permissions, retention policies, and related security attributes. A plan showing create does not itself prove the new configuration is secure.

### Updating In-Place (`~`)

When a resource retains its identity while one or more attributes can change in-place, Terraform typically displays `~`.

Example:

```hcl
resource "aws_security_group" "application" {
  name        = "application"
  description = "Allow application traffic from approved network"

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
```

If the network range is changed to another CIDR and the provider supports updating the corresponding attribute in-place, the plan may display:

```text
# aws_security_group.application will be updated in-place
~ resource "aws_security_group" "application" {
      ~ ingress[0].cidr_blocks = [
          - "10.20.0.0/16",
          + "10.30.0.0/16",
        ]
    }
```

This is an example illustrating how to read a diff. Changing a CIDR may cause a group of clients to lose connectivity or open access to a different network. Reviewers need to understand the operational implications of the old and new values, even when Terraform only updates in-place.

### Replacing a Resource (`-/+` or `+/-`)

Some attributes cannot be modified after a resource is created. When such an attribute changes, the provider requires replacing the resource. Terraform must create a new resource or delete the old resource and recreate it.

The plan may show:

```text
# aws_instance.application must be replaced
-/+ resource "aws_instance" "application" {
      ~ ami = "ami-old" -> "ami-new" # forces replacement
      ...
    }
```

`must be replaced` and the `# forces replacement` annotation indicate that the change cannot be applied in-place per the provider schema/behavior. `-/+` denotes destroying first and then creating. If the resource has an IP address, disks, local data, or dependencies from other services, replacement can cause outages or data loss.

In some cases, the configuration can use the `create_before_destroy` lifecycle to create the new resource before deleting the old one. In that case, the plan may display the `+/-` order. This approach reduces downtime if the platform allows both resources to coexist, though it does not guarantee a zero-downtime transition: name conflicts, quotas, IP addresses, capacity limits, or dependencies needing to switch to the new resource may still occur.

### Deleting a Resource (`-`)

If a resource is removed from configuration while still managed in state, Terraform typically expects to delete the remote resource.

Example:

```text
# aws_s3_bucket.legacy_logs will be destroyed
- resource "aws_s3_bucket" "legacy_logs" {
    - bucket = "example-legacy-logs" -> null
    - id     = "example-legacy-logs" -> null
  }
```

Removing a resource from code is not just deleting a few lines of configuration. This action can delete data, endpoints, access permissions, or components used by other services. Before approving, check protection policies, backups, retention, dependencies, and recoverability.

If the goal is only to stop managing the resource in state while preserving the live resource, use an appropriate state-detachment workflow, such as a `removed` block with `destroy = false` in supporting Terraform versions or the corresponding state command under a controlled process. Do not arbitrarily delete a resource from code unless you intend for the tool to destroy the resource.

## Why Does a Change Lead to Create, Update, Replace, or Destroy?

The chosen action depends on differences among configuration, state, and live attributes, along with provider rules. Common causes include:

- Adding a new resource to the configuration.
- Modifying attributes that can be updated in-place.
- Modifying attributes for which the API/provider requires recreating the resource.
- Removing a resource from configuration while it remains managed in state.
- Changing a resource address via renaming or moving modules without declaring an appropriate migration.
- Provider detecting that live attributes differ from state or configuration.
- Changing module inputs, environment variables, or data sources in ways that alter dependent resources.

Some seemingly unrelated changes can have cascading effects. For example, changing a VPC CIDR can affect subnets, routes, firewalls, and servers; changing an image ID can force instances to be replaced; renaming a resource in code can cause Terraform to think the old resource was removed and a new one created if a state address move is not declared.

## Reading Old and New Attribute Diffs

In a plan, a `-` prefix before a value usually represents the current value being removed; a `+` represents the new value being set. A `~` at the start of a resource block usually indicates the resource is being updated. Reviewers need to read every meaningful attribute instead of looking only at summary lines.

Example:

```text
~ resource "aws_instance" "worker" {
      ~ instance_type = "t3.small" -> "t3.medium"
      ~ tags = {
          ~ "Environment" = "test" -> "production"
        }
    }
```

The plan shows the machine size and environment tag changing. Even though this example displays an in-place update, the reviewer still needs to verify cost, expected load, environment policies, and whether the resource truly belongs in production.

A diff can contain many computed or unchanged fields. Focus on attributes meaningful to security, connectivity, data, performance, cost, and resource lifecycle.

## Unknown Values Before Apply

Terraform may not know certain values until dependent resources are created or providers return results during apply. The CLI typically displays:

```text
id = (known after apply)
```

This is not necessarily an error. For example, the ID of a new VPC only exists after the API creates the VPC. A subnet resource referencing that ID can still be planned even though the exact ID is not yet known.

However, reviewers must distinguish:

- Unknown values resulting naturally from creating new resources.
- Unknown values appearing because dependencies are unresolved or a data source must be read during apply.
- Unknown values residing in sensitive attributes or affecting security decisions, preventing the reviewer from making a complete assessment.

If an important value cannot be previewed, trace its source, verify input constraints, and consider whether the change should be split into multiple stages. Do not approve a high-impact action just because critical values are shown as `known after apply`.

## No-op and Read: When Plan Does Not Modify Resources

If the configuration and managed state already align, Terraform may report no changes:

```text
No changes. Your infrastructure matches the configuration.
```

No-op means Terraform proposes no resource modification actions within the scope observable by providers and state. It does not prove the entire system has no discrepancies. An attribute unsupported for reading by a provider, a resource outside state, or a system managed outside Terraform may not appear in the output.

A plan may also need to read a data source during the apply stage, denoted by `<=`. This happens when data depends on a value only known after creating or updating a resource. Reviewers should inspect where that data is used and how it could influence subsequent resources.

## Plan Summary and Impact Scope

At the end of plan output, there is usually an action count summary, for example:

```text
Plan: 2 to add, 1 to change, 1 to destroy.
```

The summary helps quickly gauge scale, but it cannot replace reading each resource. A single destroy action could wipe a critical database far more impactful than dozens of newly created resources.

When reviewing the summary:

1. Identify all destroy and replace actions.
2. Inspect resources holding persistent data, public endpoints, or critical dependencies.
3. Verify new resources are created in the right account, project, region, and environment.
4. Check updates to IAM, firewalls, routes, encryption, backups, and retention.
5. Cross-check counts and actions against the PR objective or change request.
6. Investigate any resources outside the expected scope.

Do not assess risk solely by count. Resource criticality, reversibility, and service impact are the true basis for decisions.

## How Does Plan Detect Drift?

Configuration drift is the divergence between managed configuration and live infrastructure. For example, IaC code restricts an administrative port to the internal network, but someone opened that port directly in the cloud console.

During a standard plan, Terraform refreshes readable attributes via providers and compares them against configuration and state. If differences are detected, the plan may propose updating the resource to bring it back to the declared state.

For example:

- Code declares `ingress` allowing only `10.20.0.0/16`.
- A manual operation changes the live rule to `0.0.0.0/0`.
- The provider reads the new rule and Terraform detects the discrepancy.
- Plan may propose restoring the rule to `10.20.0.0/16`.

Do not automatically apply every drift correction without investigating the cause. Out-of-band changes may be approved incident remediation not yet committed to Git. Identify who changed it, why, and the impact scope, then decide whether to update code or revert the resource.

If the goal is only to update state to reflect live status without changing infrastructure, Terraform offers refresh-only mode:

```bash
terraform plan -refresh-only
```

This mode creates a plan to update state and output values according to information read from providers. When applied, it does not use that plan to converge infrastructure back to declared configuration. This helps evaluate and record drift, though it still requires review before updating state.

## Important Plan Options to Know

| Command or Option | Purpose | Usage Notes |
|---|---|---|
| `terraform plan` | Generate a standard plan | Reads state, config, and refreshes info from providers by default |
| `terraform plan -out=tfplan` | Save the plan to a file | Protect the file as it may contain sensitive data and infrastructure details |
| `terraform show tfplan` | View contents of a saved plan | Used to review the generated artifact |
| `terraform plan -refresh-only` | Plan state updates matching live infrastructure | Useful when investigating drift; apply updates state without converging infrastructure |
| `terraform plan -destroy` | Plan destruction of managed resources in current scope | Use only in approved teardown workflows |
| `terraform plan -target=...` | Limit plan to a resource/module address and related dependencies | Use only for exceptional cases; may omit needed changes elsewhere |
| `terraform plan -var-file=...` | Supply variables from a file | Verify the right variable file and environment; protect if containing sensitive data |

`-refresh=false` can skip refreshing information from providers before planning, but it risks missing out-of-band changes. Use only when reasons and impacts are clearly understood; do not use it as a default workaround when APIs or providers fail.

`-target` is also not a regular deployment mechanism. Scoping down can produce partially updated state and leave dependencies or other changes unhandled. After using it in an exceptional situation, run a full plan to confirm the entire configuration converges.

## Saved Plans: Keeping the Reviewed Plan Bound to Apply

In CI/CD, a reliable practice is generating a plan artifact from a specific commit and inputs, reviewing that artifact, and then applying that exact artifact if it remains valid.

Example:

```bash
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
terraform show tfplan
```

After approval:

```bash
terraform apply tfplan
```

When `terraform apply` receives a saved plan, Terraform executes the saved plan rather than interactively computing a new one. This closes the gap between the reviewed plan and actual execution.

However, a saved plan is not an indefinite license to apply. If state has changed or the plan is no longer valid, Terraform may refuse to apply it. In that case, generate a new plan and review it again. Pipelines should not attempt to apply stale plans by bypassing errors.

Plan files can contain sensitive values, including data masked by the CLI in display output. It is necessary to:

- Store plans in an artifact store with restricted access permissions.
- Tie artifacts to commit, environment, backend/state, and run metadata.
- Limit retention periods and never expose public download URLs.
- Never commit plan files to Git or print them in general logs.
- Delete artifacts per policy after deployment and auditing finish.

## Plan Review Workflow in a Pull Request

A plan review workflow can be executed as follows:

1. CI checks formatting, syntax, dependencies, and policies of the IaC code.
2. The pipeline accurately identifies the environment, backend, account/project, and input variable set.
3. Terraform generates a plan from the commit under review.
4. The pipeline saves the plan artifact and creates a safe summary for reviewers.
5. Reviewers inspect code diffs and every action in the plan, especially replace, destroy, IAM, network, and data.
6. If the plan shows unexpected actions, the author fixes code or explains and provides evidence.
7. After the PR is approved and merged, the deployment pipeline verifies the artifact still binds to the correct commit, state, and environment.
8. An authorized approver approves apply based on risk; the pipeline applies the saved plan.
9. After apply, verify resources, health checks, logs, and metrics; store deployment results.

An approved pull request does not necessarily equate to permission to apply to production. Code review, plan review, merge, and deployment approval can be kept as distinct gates.

## Limitations of Previews

Plan is very useful, but it is not a perfect mirror of the future. Several limitations must be understood:

- **Observation timing:** infrastructure can change after a plan is generated and before apply.
- **Unknown values:** providers may only return certain IDs or attributes after creating resources.
- **Provider readability:** the tool can only detect attributes that providers/APIs support reading and representing.
- **External effects:** other services, scripts, or operators may modify resources outside state scope.
- **API behavior:** quotas, eventual consistency, network errors, or provider changes can cause apply to fail despite a clean plan.
- **Business impact:** a plan cannot independently judge whether deleting a database is acceptable or whether a route change will impact customers.
- **Scripts and provisioners:** arbitrary actions can have effects that Terraform does not fully describe in resource diffs.

Therefore, plans must be evaluated alongside architecture documents, change requests, security policies, dependencies, and system owner expertise.

## Comprehensive Example: Changing Application Servers

Suppose a team needs to upgrade the image of a web server group and increase the instance size. The code might change:

```hcl
variable "application_ami_id" {
  type = string
}

variable "instance_type" {
  type = string
}

resource "aws_instance" "web" {
  ami           = var.application_ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "web-production"
    Environment = "production"
  }
}
```

The pipeline supplies the selected `application_ami_id` and `instance_type`, then runs plan. Suppose the provider indicates changing the image requires replacing the instance, whereas changing the instance type can update in-place per platform rules. The plan may show:

```text
# aws_instance.web must be replaced
-/+ resource "aws_instance" "web" {
      ~ ami           = "ami-previous" -> "ami-approved" # forces replacement
      ~ instance_type = "t3.small" -> "t3.medium"
      ...
    }

Plan: 1 to add, 0 to change, 1 to destroy.
```

This is illustrative output explaining the replace action; actual details depend on the provider and other attributes. Reviewers need to ask:

1. Has the new image been tested and approved?
2. Does the resource hold local data that must be preserved, or is data already on separate volumes/services?
3. Will replacing the instance change its IP or require re-registering with a target group?
4. Are there sufficient quotas and capacity to create the new server before deleting the old one?
5. Can rolling replacement or `create_before_destroy` be used?
6. Which health check confirms the new server is ready before shifting traffic?
7. What is the recovery plan if the new image fails to boot?

If the system uses an Auto Scaling Group or a dedicated rollout mechanism, change behavior may differ from a standalone instance. Reviewers need to evaluate the actual deployment model rather than relying solely on plan symbols.

## Common Mistakes When Reading Plans

- **Reading only the summary line:** one destroyed resource can be far riskier than many created resources. Read every action and key attribute.
- **Treating replace as update:** replacement can change IDs, IPs, endpoints, or disrupt services. Verify ordering and cutover strategy.
- **Ignoring `forces replacement`:** this note explains why the provider requires replacing a resource. Understand which attribute triggers replacement.
- **Ignoring unknown values:** an unknown value can impact security or connectivity decisions. Trace its source and check constraints.
- **Assuming no-op proves the whole system has no drift:** providers only observe supported scope. Combine with other checks and monitoring.
- **Applying a plan generated from an old commit or stale state:** the plan may be outdated or invalid. Regenerate and re-review when conditions change.
- **Committing plan files to the repository:** plans may contain sensitive data. Store them in a protected artifact store.
- **Using `-target` to regularly work around errors:** partial plans can miss dependencies. Fix the root cause and run a full plan.
- **Auto-applying every green plan:** automated checks do not replace risk judgment by accountable owners.
- **Confusing drift with approved changes:** investigate the source of changes before deciding to converge or update code.

## Checklist for Reviewers

Before approving a plan, verify:

**Correct Scope**

- Correct root module, workspace, backend/state, account/project, region, and environment.
- Correct commit and input variable set for the change request.
- Plan was generated close to deployment time and state has not changed in a way that invalidates the plan.

**Planned Actions**

- Every create, update, replace, and destroy resource has been read.
- The reason for each replace operation is understood.
- No unexpected data deletion or replacement actions exist.
- Critical `known after apply` values have been evaluated.
- Dependencies and change ordering are appropriate.

**Operational and Security Impact**

- Networking, IAM, firewalls, encryption, backups, and retention still meet requirements.
- Cost, quotas, performance, and availability have been reviewed.
- Drift has been investigated; valid manual changes are properly reflected in the source of truth.
- Recovery procedures match the reversibility of the operations.

**Apply and Evidence Retention**

- The saved plan is protected and bound to the right commit/environment.
- Apply approval has been granted according to policy.
- The pipeline uses the exact reviewed plan or generates a new plan when conditions change.
- Post-apply checks exist and deployment results are recorded.

## Conclusion

The change preview is a critical step for understanding how an IaC tool will affect infrastructure. Symbols for create, update, replace, destroy, read, and no-op identify the action type; attribute diffs explain old and new values; unknown values and dependencies indicate which parts are only determined during apply. Reviewers must inspect every action in the context of data, security, connectivity, and service lifecycle.

When plans are generated from controlled code and inputs, reviewed alongside diffs, stored securely, and applied from the exact approved artifact, teams can reduce unexpected changes and improve traceability from Git intent to live effect. Plan does not replace monitoring or expert judgment, yet it provides concrete evidence for making decisions before changing infrastructure.
