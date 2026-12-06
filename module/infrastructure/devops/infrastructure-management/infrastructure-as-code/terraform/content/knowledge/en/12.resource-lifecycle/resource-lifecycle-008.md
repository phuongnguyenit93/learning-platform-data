# Requesting Controlled Replacement with the -replace Option

## When Should You Proactively Replace a Resource?

Terraform normally decides to create, update, or replace resources based on differences between configuration, state, and data read by the provider. There are cases where configuration has not changed and the plan does not propose replacement on its own, yet operators still need to recreate a specific resource. Examples include replacing a virtual machine after an incident, rebuilding an instance from a clean baseline state, or recreating a resource under an approved maintenance request.

The **`-replace=ADDRESS`** CLI option instructs Terraform to replace a specific resource instance in the current plan. Terraform includes the replacement action in the plan so operators can review it before applying. This expresses replacement intent directly inside the planning step, allowing it to be reviewed and saved like any other infrastructure change.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, controlled replacement goes hand in hand with reading exact resource addresses, understanding create/delete ordering, checking `lifecycle` rules, and evaluating effects on dependent resources. `-replace` is an intentional change request; it does not replace plan review, state management, state locking, or post-deployment testing.

## Syntax and Meaning of -replace

The `-replace` option takes the address of the resource instance you want to replace. The standard usage is passing it to `terraform plan`:

```bash
terraform plan -replace='aws_instance.web'
```

Terraform plans to replace the `aws_instance.web` instance even when no configuration change forces replacement. The plan will show destroy and create operations for the specified address. If the plan is acceptable, operators can apply directly or save the plan for review and later execution.

In approval-gated workflows, generate a plan file:

```bash
terraform plan -replace='aws_instance.web' -out=tfplan
```

After reviewing and approving the plan, apply the exact saved plan:

```bash
terraform apply tfplan
```

When applying a saved plan, do not pass `-replace` again; the replacement request is already recorded in the plan. Using a plan file ensures the apply step executes the specific plan that was reviewed. If state or platform conditions change and invalidate the plan, Terraform may refuse to apply it, requiring a new plan and review.

`-replace` is a plan/apply command option, not an attribute added to a `resource` block. Nor does it edit HCL, rename resources, or change resource addresses in state.

## Specifying the Exact Address to Replace

The argument to `-replace` is a Terraform address, not a cloud-assigned ID, ARN, or display name in a provider console.

For a single resource:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

The address to pass is `aws_instance.web`:

```bash
terraform plan -replace='aws_instance.web'
```

If the resource uses `count`, the instance address includes an index:

```hcl
resource "aws_instance" "worker" {
  count         = 3
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

To replace only the second instance, use index `1`:

```bash
terraform plan -replace='aws_instance.worker[1]'
```

If the resource uses `for_each`, the address includes the map or set key:

```hcl
resource "aws_instance" "service" {
  for_each = {
    api    = "t3.small"
    worker = "t3.micro"
  }

  ami           = var.ami_id
  instance_type = each.value
}
```

To replace only the `api` instance:

```bash
terraform plan -replace='aws_instance.service["api"]'
```

For a resource inside a child module, prepend the module path to the address:

```bash
terraform plan -replace='module.application.aws_instance.web'
```

If modules or resources use `count`/`for_each`, include the full index or key in the right positions, for example:

```bash
terraform plan -replace='module.application["blue"].aws_instance.web[0]'
```

When an address contains brackets or double quotes, wrap the full address in quotes appropriate for your shell so Terraform receives it as one argument. The single-quoted examples above work in both Bash and PowerShell. Before running plan, you can run `terraform state list` to confirm the exact addresses present in state:

```bash
terraform state list
```

Do not pass cloud IDs such as `i-0123456789abcdef0` as the `-replace` argument. That ID is a resource attribute value; Terraform needs an address like `aws_instance.web` to locate the binding in state.

## Reading the Replacement Action in a Plan

When requesting replacement of a resource, Terraform displays destroy and create actions for the same address. Depending on the selected ordering, the plan symbol indicates:

| Symbol in Plan | Meaning |
|---|---|
| `-/+` | Destroy the old instance first, then create the new instance |
| `+/-` | Create the new instance first, then destroy the old instance |

Simplified destroy-then-create illustration:

```text
# aws_instance.web must be replaced
-/+ resource "aws_instance" "web" {
      ~ id            = "i-0123456789abcdef0" -> (known after apply)
      ~ private_ip    = "10.20.1.10" -> (known after apply)
        ami           = "ami-0123456789abcdef0"
        instance_type = "t3.micro"
    }
```

This is an abbreviated example. Real plans may show many other attributes, including those preserved, changed, or known only after apply. Read the full resource block and the summary section to confirm exact create, update, destroy, and replace counts.

The resource address usually remains unchanged after replacement. Terraform updates the binding in state so that address represents the new object once apply succeeds. Cloud IDs, IP addresses, ARNs, or provider-assigned attributes may change with the new resource.

## Interaction with create_before_destroy

By default, replacement usually destroys the old object before creating the new one. You can reverse that order with the `create_before_destroy` meta-argument:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  lifecycle {
    create_before_destroy = true
  }
}
```

When the resource is replaced, Terraform tries to create the new instance first and then destroy the old one. This can reduce outage time, but only works when the platform allows two objects to coexist during transition.

Check these limitations:

- If the resource name must be unique, the new resource may fail to create while the old one still exists.
- If quotas or count limits are already reached, provisioning an extra temporary instance may fail.
- If traffic cutover, DNS updates, or target group changes are needed, define the transition mechanism to avoid outages or routing traffic to an unready instance.
- Providers and target services may impose constraints on create/delete ordering; do not assume `create_before_destroy` guarantees zero-downtime deployment.

`create_before_destroy` is a lifecycle policy in configuration, while `-replace` is a replacement request for a specific planning run. The two combine seamlessly: `-replace` requests replacement, and `create_before_destroy` governs creation and destruction order.

## Interaction with prevent_destroy and ignore_changes

### prevent_destroy

`prevent_destroy = true` causes Terraform to reject plans containing a destroy action on the resource while that lifecycle rule remains in configuration:

```hcl
resource "aws_db_instance" "primary" {
  identifier = var.database_identifier
  engine     = "postgres"

  lifecycle {
    prevent_destroy = true
  }
}
```

Because replacement includes destroying the existing instance, a `-replace` request can be blocked by `prevent_destroy`. This is an intentional guardrail for critical resources. Do not delete or disable this guardrail merely to make the replacement command succeed; first verify why replacement is necessary, backup policies, recoverability, and the proper approval workflow.

`prevent_destroy` is not a permanent protection independent of configuration. If the resource block is removed from configuration, the lifecycle rule is no longer there to block destruction. Therefore, combine it with version control, apply permissions, and approval workflows.

### ignore_changes

`ignore_changes` specifies attributes Terraform ignores when comparing certain configuration changes against actual state:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

`ignore_changes` does not replace or block resource replacement. When `-replace` is used, Terraform still honors the request to replace the specified instance; ignoring certain attributes does not cancel an explicit replacement request. Inspect the plan carefully because the new resource will be created from current configuration and provider-applied values.

## Impact on Dependent Resources

When a resource is replaced, other resources referencing its attributes may need updates to adopt the new ID or endpoint. Terraform uses the dependency graph to determine required operations. For example, if an attachment or another resource references the instance ID, the plan may include updating or replacing dependent objects depending on provider schema and behavior.

Do not assume `-replace` produces only two operations for the targeted resource. Read the entire plan, especially dependent resources, deferred data sources, and outputs that will change after the new instance is created. If the resource has `create_before_destroy`, Terraform may propagate that ordering rule across dependencies as required by the graph.

Some dependent resources can cause disruption if replaced or updated along with it. Before applying, evaluate:

- Will load balancers, target groups, or service discovery receive the new address?
- Do DNS, firewall rules, or policies need updating for the new ID?
- Does the application retain data, or is backup/restore needed before replacement?
- Are stateful resources like databases or volumes protected from accidental deletion?
- Must outputs, secret references, or application configurations be updated after replacement?

`-replace` does not automatically back up application data, guarantee traffic cutover, or verify service health after creating new resources. Those responsibilities belong to your operational procedures.

## Distinguishing -replace from taint and -target

These options serve different purposes:

| Mechanism | Purpose | Primary Impact |
|---|---|---|
| `-replace=ADDRESS` | Request replacing a resource instance in the current plan | Shows replacement in the plan for review and apply |
| `terraform taint ADDRESS` | Legacy mechanism marking a resource as tainted in state | Next plan/apply treats the resource as needing replacement; deprecated in favor of `-replace` |
| `-target=ADDRESS` | Limit planning to a subset of configuration | Focuses operations on part of the graph; may omit related changes if overused |

For example, `-target` is not equivalent to `-replace`:

```bash
terraform plan -target='aws_instance.web'
```

The command above asks Terraform to focus planning on the targeted resource and its required dependencies. It does not by default force that resource to be destroyed and recreated. Conversely, `-replace` specifically requests replacement of the specified address in the plan.

`terraform taint` modifies tainted state prior to apply, making it harder to review replacement intent within a single approved plan. `-replace` is preferred because the replacement request is captured directly in the plan. Avoid using `taint` in new workflows when `-replace` is available.

`-target` is designed for special operational situations such as recovering from failures or phased rollouts of large configurations; avoid using it routinely to bypass a full plan. For controlled replacement, prefer a full plan with `-replace` so all related impacts are reviewed.

## Safe Replacement Workflow in CI/CD

A practical workflow should be divided into verifiable steps:

1. **Document replacement rationale:** record the incident, maintenance request, or rebuild goal; verify the resource can be replaced without losing critical data.
2. **Verify the address:** run `terraform state list` and check module paths, `count` indices, or `for_each` keys.
3. **Check baseline conditions:** confirm the correct workspace, backend, and access permissions; ensure no other process is modifying state concurrently.
4. **Create the plan:** run `terraform plan -replace='<address>' -out=tfplan`.
5. **Review:** inspect destroy/create actions, replacement ordering, dependencies, outputs, data, and service impact.
6. **Approve:** an authorized person approves the exact plan before applying.
7. **Apply:** run `terraform apply tfplan` against the same workspace/backend that produced the plan.
8. **Verify post-apply:** check state, outputs, health checks, connectivity, and application logs; update dependent systems if needed.

Example command sequence:

```bash
terraform init
terraform state list
terraform plan -replace='aws_instance.web' -out=tfplan
# Review and approve tfplan per team workflow
terraform apply tfplan
terraform state show 'aws_instance.web'
```

Plan files may contain sensitive data and grant execution of planned changes. Store them in a protected artifact repository or workspace, restrict access permissions, and delete them per retention policies. Never commit `tfplan` to Git or share it over public channels.

A remote backend with state locking prevents concurrent state writes during plan/apply if the chosen backend supports locking. State locking does not replace approvals nor guarantee external resources have not changed. When applying a saved plan, Terraform still validates state freshness and may reject the plan if state changed since planning.

## Considerations Before Using -replace

**Resources containing persistent data.** Databases, disks, volumes, or buckets may hold data that must be preserved. Replacement can result in data loss or provisioning an empty resource; confirm snapshots, backups, restores, and data migration steps before requesting replacement.

**Unique name or identifier requirements.** With `create_before_destroy`, the platform may forbid creating a new object with the same name while the old one exists. Consider temporary naming strategies, cutover mechanisms, or destroy-then-create ordering aligned with an acceptable maintenance window.

**Lifecycle-protected resources.** `prevent_destroy` can block replacement plans. Follow critical resource governance processes rather than bypassing protection just to clear an error.

**Address changed or missing from state.** If a resource was renamed, moved between modules, or had its `for_each` key changed, the old address may no longer be valid. Verify current addresses with `state list` before planning.

**Provider cannot recreate the resource.** The API may reject creation due to quotas, naming limits, permissions, external dependencies, or service state. A successful plan does not guarantee apply will succeed; check platform preconditions and monitor apply output.

## Common Errors and Troubleshooting

**Terraform reports address not found.** Verify the resource type, local name, module path, and instance key. Run `terraform state list` to inspect existing addresses; do not substitute cloud IDs for Terraform addresses.

**Plan does not show the expected replacement.** Confirm `-replace` was passed to the `terraform plan` command, the address is exact, and you are reading the newly generated plan. If using a saved plan, verify the file was created after adding the option.

**Apply blocked by prevent_destroy.** This is a lifecycle guardrail. Review the reason for protection, business requirements, and approval workflow; do not remove protection arbitrarily.

**Create-before-destroy fails due to duplicate name or quota.** Revisit coexistence support for two objects, platform limits, and transition strategies. You may need destroy-then-create order or an identifier design supporting parallel creation.

**Other resources also change.** Read the entire plan and trace attributes depending on the replaced resource. Those changes may be needed to propagate the new ID or endpoint; never approve based solely on the initial replacement header.

**Plan file is no longer valid.** State may have changed after the plan was generated, or the plan no longer matches the current workspace/backend. Generate a new plan, re-review, and re-approve instead of trying to force an outdated plan.

## Conclusion

`-replace=ADDRESS` lets you ask Terraform to replace a specific resource instance directly within a plan. Use the full resource address, including module paths and instance indices or keys where applicable. Review destroy/create indicators, consider `create_before_destroy`, `prevent_destroy`, dependency impacts, and data safety, then save the plan for approval before applying. `-replace` makes replacement intent explicit in the plan and is preferred over legacy `taint`; it differs from `-target`, which only restricts planning scope. Combining state verification, backend locking, plan file protection, and post-deployment checks ensures resource replacements are intentional, auditable, and low-risk.
