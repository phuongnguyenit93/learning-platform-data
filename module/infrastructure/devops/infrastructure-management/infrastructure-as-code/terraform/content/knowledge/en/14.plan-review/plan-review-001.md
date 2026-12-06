# Reading Create, Update, Destroy, and Replace Symbols in a Plan

`terraform plan` shows how Terraform expects to change infrastructure when comparing the HCL configuration against the state and the actual state read by the provider. The plan output uses short symbols to represent create, update, destroy, replace, or read operations. Reading these symbols accurately is an important step in catching unintended changes before applying.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, the plan and review workflow enables controlled infrastructure deployment, protects state, and reduces the risk of downtime or data loss. This lesson focuses on how to read each action type in a plan, interpret the summary counts, identify replacements, and assess the impact on dependent resources.

## Objectives

After this lesson, learners can:

- Identify the `+`, `~`, `-`, `-/+`, `+/-`, and `<=` symbols in plan output.
- Distinguish between in-place updates and replacements.
- Understand why replacements can occur and how the create/destroy order affects availability.
- Read the add/change/destroy summary line and output changes.
- Identify unknown values, data source reads, and drift in a plan.
- Perform a plan review following an auditable and approvable workflow.
- Use the `-detailed-exitcode` exit codes properly in CI/CD.

## 1. A Plan Is a Forecast of Changes Before Apply

Terraform does not modify infrastructure immediately when running `terraform plan`. This command reads the configuration and state, refreshes information through the provider according to the refresh workflow, and computes the actions required to bring the infrastructure to the desired state.

High-level workflow:

```mermaid
flowchart TD
    A[HCL and input variables] --> D[Terraform plan]
    B[Current state] --> D
    C[Actual state via provider] --> D
    D --> E[List of planned actions]
    E --> F[Review and impact assessment]
    F --> G{Approved?}
    G -->|Yes| H[Apply the exact approved plan]
    G -->|No| I[Adjust configuration or stop]
```

A plan helps answer:

- Which resources will be created?
- Which attributes will be updated on existing resources?
- Which resources will be destroyed?
- Which resources need to be replaced with a new instance?
- Which data sources will be read?
- Which values are only known after apply?
- Which outputs will change?

A plan is a forecast based on data at planning time. It does not guarantee that the apply operation will succeed: API permissions may change, the target service may fail, or external state may change after the plan is generated.

## 2. Basic Action Symbols

Terraform displays a symbol at the beginning of a resource block to indicate the planned action. Common symbols:

| Symbol | Action | Meaning |
| --- | --- | --- |
| `+` | Create | Create a new resource. |
| `~` | Update in-place | Update attributes of an existing resource. |
| `-` | Destroy | Delete an existing resource. |
| `-/+` | Destroy then create | Delete the old resource first, then create the new resource. |
| `+/-` | Create then destroy | Create the new resource first, then delete the old resource. |
| `<=` | Read | Read a data source from the target system. |

The symbol at the start of the resource block is the most important indicator for classifying the instance's action. Inside the block, symbols at the start of attributes describe which fields change. You need to read both levels to understand the full change.

## 3. Plus Sign (+): Creating a New Resource

The `+` sign indicates that Terraform plans to create a resource not yet in state, or a new instance of a resource using `for_each`/`count`.

Example:

```text
  # terraform_data.service will be created
  + resource "terraform_data" "service" {
      + id    = (known after apply)
      + input = {
          + name = "orders-api"
          + port = 8080
        }
    }
```

In this example, Terraform will create the `terraform_data.service` instance. The ID is determined by the provider/Terraform upon creation, so its value is not yet available at plan time.

When reviewing a new resource, check:

- Are the resource address and instance name correct?
- Does the resource belong to the right module, workspace, account, subscription, and region?
- Do network configuration, access permissions, encryption, and tags meet requirements?
- Does the resource introduce recurring costs, quota usage, or new operational obligations?
- Does the resource depend on any outputs that are unknown at plan time?

A new resource is not always harmless. A public bucket, an open network port rule, or an overly permissive role is still a risk even if it only shows a `+` sign.

## 4. Tilde (~): Updating In-Place

The `~` sign at the start of a resource indicates that Terraform plans to update an existing resource without replacing its identity.

Example:

```text
  # terraform_data.service will be updated in-place
  ~ resource "terraform_data" "service" {
        id = "service-123"
      ~ input = {
          ~ port = 8080 -> 8081
        }
    }
```

In this example, the `port` attribute changes from `8080` to `8081`; the resource keeps its ID `service-123`.

Which attributes can be updated in-place depends on the provider's schema and API. Tags, descriptions, or certain operational settings can often be updated, though there is no universal rule for every resource. Even when a plan reports an in-place update, the API operation may still restart a service or cause a brief disruption.

When reviewing a `~` symbol, check:

- Are the old and new values correct?
- Does the change affect connectivity, security, performance, or data?
- Does the provider require a restart or take time to apply the configuration?
- Are there unexpected changes to other attributes within the same resource block?

## 5. Minus Sign (-): Destroying a Resource

The `-` sign indicates that Terraform plans to delete an existing resource without creating a replacement resource at the same address in that plan.

Example:

```text
  # terraform_data.legacy_service will be destroyed
  - resource "terraform_data" "legacy_service" {
      - id    = "legacy-123" -> null
      - input = {
          - name = "old-api"
        } -> null
    }
```

A resource can be destroyed when its block is removed from the configuration, a `for_each` key no longer exists, `count` decreases, or an operator explicitly requests a destroy.

Before approving a deletion, consider:

- Does the resource store data or hold state that cannot be recreated?
- Which services or users depend on it?
- Is there a backup, snapshot, retention policy, or data migration plan?
- Does deleting the resource release an address, name, or ID that another system is using?
- Does the deletion match the change goal and the current environment?

A plan containing only destroy operations may be expected when cleaning up lab resources, but it can also be a sign of selecting the wrong workspace or accidentally deleting a configuration block.

## 6. Symbols -/+ and +/-: Replacing a Resource

Replacement occurs when the provider determines that a change cannot be performed via an in-place update. Terraform must create a new resource and remove the old one.

### `-/+`: Destroy Then Create

```text
  # example_service.api must be replaced
-/+ resource "example_service" "api" {
      ~ network_id = "network-old" -> "network-new" # forces replacement
        name       = "orders-api"
    }
```

`-/+` means Terraform deletes the old object first, then creates the new object. During the interval between the two operations, the service may not exist. For production resources, this can cause downtime or drop connections.

### `+/-`: Create Then Destroy

When the lifecycle rule `create_before_destroy = true` is applied and the target system allows it, Terraform can create the new resource before deleting the old one:

```text
  # example_service.api must be replaced
+/- resource "example_service" "api" {
      ~ network_id = "network-old" -> "network-new" # forces replacement
        name       = "orders-api"
    }
```

`+/-` can reduce service gaps, but it requires the target system to allow both resources to coexist. If names must be unique, quotas are insufficient, or dependent resources cannot switch to the new instance, this strategy may not be feasible.

### What Triggers a Replacement?

An attribute can force a replacement when:

- The API does not support modifying the attribute after creation.
- The attribute defines the resource's identity or foundational structure.
- The provider marks that attribute as immutable/ForceNew in its model.
- A dependent change requires the resource to be recreated for consistency.

In a plan, the `# forces replacement` comment usually identifies the attribute causing the replacement. Read the entire resource block and check whether more than one attribute forces replacement.

## 7. Symbol <=: Reading a Data Source

The `<=` symbol indicates that Terraform needs to read a data source. A data source queries information from the target system for the configuration to use, rather than creating a resource whose lifecycle Terraform owns.

Example:

```text
  # data.aws_caller_identity.current will be read during apply
 <= data "aws_caller_identity" "current" {
      + account_id = (known after apply)
      + arn        = (known after apply)
      + user_id    = (known after apply)
    }
```

A data source can be read immediately during plan if the query arguments are known and do not depend on pending changes. If an argument depends on a resource being created or modified, reading may be deferred until apply. In that case, the result displays as `known after apply`.

When reviewing a data source read, determine:

- Does the data source target the right account, region, or endpoint?
- Are the query filters specific enough to select the right object?
- Are the returned values used to name resources, grant permissions, or create other resources?
- Does deferring the read until apply affect the predictability of the plan?

## 8. Understanding Symbols at the Attribute Level

A resource block can contain multiple attributes with different symbols. Example:

```text
  # example_service.api will be updated in-place
  ~ resource "example_service" "api" {
        id          = "service-123"
      ~ description = "Old description" -> "Orders API"
      ~ tags = {
          + "CostCenter" = "platform"
          - "Temporary" = "true" -> null
        }
        name = "orders-api"
    }
```

Here, the resource is updated in-place (`~` at the start of the block). Inside, `description` changes; one tag is added (`+`) and one tag is removed (`-`). Symbols at the attribute level do not mean Terraform is creating or deleting the entire resource.

Another example with an attribute forcing replacement:

```text
  # example_service.api must be replaced
-/+ resource "example_service" "api" {
      ~ subnet_id = "subnet-a" -> "subnet-b" # forces replacement
        name      = "orders-api"
    }
```

The `-/+` symbol at the start of the block indicates the resource is being replaced. The `~` on the `subnet_id` line indicates the attribute value changes, and the comment notes that this change causes replacement. Do not classify the overall action based solely on a single attribute's symbol.

## 9. Reading the Plan Summary Line

At the end of a plan, there is usually a summary line such as:

```text
Plan: 2 to add, 1 to change, 1 to destroy.
```

The three numbers indicate the counts of create, update, and destroy operations, respectively. A single resource replacement is typically counted as one add operation and one destroy operation. Therefore, the total operation count does not necessarily equal the number of distinct resources.

Examples:

| Result | Interpretation |
| --- | --- |
| `Plan: 3 to add, 0 to change, 0 to destroy.` | Three new resources/instances are created. |
| `Plan: 0 to add, 2 to change, 0 to destroy.` | Two resources are updated in-place. |
| `Plan: 0 to add, 0 to change, 2 to destroy.` | Two resources are destroyed. |
| `Plan: 1 to add, 0 to change, 1 to destroy.` | Could be a single resource replacement. Read each block to confirm. |
| `Plan: 2 to add, 1 to change, 2 to destroy.` | Could include replacements and independent resources; must cross-check each block. |

If there are no changes, Terraform may report:

```text
No changes. Your infrastructure matches the configuration.
```

This message means the plan proposes no resource change actions based on the evaluated configuration and state. It does not prove that all operational, security, or data aspects are correct; checks outside Terraform may still be necessary.

## 10. Reading Output Changes

Outputs can also change when resources are created, updated, or replaced. A plan may display a `Changes to Outputs` section:

```text
Changes to Outputs:
  ~ service_endpoint = "https://old.example.internal" -> (known after apply)
```

The new output is not known until the provider completes the operation. When reviewing, identify which systems consume that output, such as pipelines, DNS, parent modules, or operators. If an endpoint or ID changes, external configurations may need to be updated accordingly.

Outputs marked `sensitive` may be redacted in some human-readable outputs, but sensitive data can still reside in state or a saved plan. Do not expose plans or state publicly.

## 11. Identifying Drift in a Plan

Drift is the difference between actual infrastructure state and the configuration/state that Terraform manages. A normal plan refreshes information from the provider before calculating actions. If a resource was modified directly outside Terraform, the plan may show a note about objects changed outside Terraform and propose actions to restore the configuration.

Abbreviated example message:

```text
Note: Objects have changed outside of Terraform

Terraform detected the following changes made outside of Terraform since the last "terraform apply":
  # example_service.api has changed
  ~ resource "example_service" "api" {
      ~ replicas = 2 -> 4
    }
```

After detecting drift, do not apply immediately without identifying the cause. Check:

- Was the change made by an authorized autoscaler or controller?
- Was there a manual action or another pipeline running concurrently?
- Is the attribute included in `ignore_changes`?
- Does the HCL configuration need to be updated to reflect an approved new state?
- Will restoring the value per HCL disrupt the service or affect data?

If you only want to see the impact of a refresh on state without changing infrastructure, use `terraform plan -refresh-only`. This is still a plan that requires review; only run `terraform apply -refresh-only` once you have decided to update state to match actual infrastructure.

## 12. Reading Changes Deferred Until Apply

Some data sources or attributes cannot be computed at plan time because they depend on the outcome of another operation. Terraform may display `will be read during apply` or `known after apply`.

This is not necessarily an error. However, when there are many unknown values, the reviewer needs to understand:

- Which value will the provider return after the source resource changes?
- Which resources depend on that value?
- Can security, naming, networking, and access risks be assessed before apply?
- Should changes be split into stages to make the plan more predictable?

Do not treat an unknown value as an empty or default value. It indicates that Terraform does not yet know the final value at planning time.

## 13. Creating and Reading a Saved Plan

To save a plan that can be reviewed and applied later, use `-out`:

```bash
terraform plan -out=review.tfplan
```

Inspect the plan file with:

```bash
terraform show review.tfplan
```

When viewing without color output:

```bash
terraform show -no-color review.tfplan
```

After the plan is reviewed and approved, you can apply the exact saved file:

```bash
terraform apply review.tfplan
```

A saved plan is tied to the state and configuration at the time it was created. If state has changed or the plan is no longer valid, Terraform may reject the apply. In that case, you must generate a new plan and review it again; do not attempt to force-apply an outdated plan.

Plan files can contain sensitive information. Do not commit `.tfplan` files to Git or share them over unprotected channels. Access permissions and retention periods for this file in CI/CD must be controlled.

## 14. Plan Options That Affect Review Scope

Some common options:

| Option | Purpose | Review Notes |
| --- | --- | --- |
| `-out=FILE` | Save a plan file | Apply the exact approved plan. |
| `-refresh-only` | Plan state updates to match actual state | Does not plan infrastructure edits; still review state changes. |
| `-destroy` | Plan destruction of managed resources | Check data, downtime, and environment before apply. |
| `-replace=ADDRESS` | Explicitly request replacement of a resource | Review the replacement and related dependencies. |
| `-target=ADDRESS` | Limit plan to a subset of the graph | Use only for special situations; may miss changes outside the target. |
| `-var-file=FILE` | Select an input variable file | Confirm the correct variable file for the environment. |
| `-detailed-exitcode` | Distinguish no changes, changes present, and errors via exit code | CI must handle exit codes `0`, `1`, and `2` separately. |

Do not use `-target` as a default way to shrink a plan or hide changes that are hard to review. Planning the entire root module usually reflects the full dependency graph and impact more accurately.

## 15. Exit Codes of terraform plan in CI/CD

With `-detailed-exitcode`, Terraform uses exit codes to distinguish states:

| Exit code | Meaning |
| --- | --- |
| `0` | Plan succeeded and there are no changes to apply. |
| `1` | An error occurred while generating the plan. |
| `2` | Plan succeeded and changes are proposed. |

Command example:

```bash
terraform plan -detailed-exitcode -out=review.tfplan
```

In a pipeline, exit code `2` is not a Terraform error; it means there are changes to review. The pipeline should store the plan securely and require an appropriate approval step before apply. Exit code `1` should stop execution and trigger error investigation. Exit code `0` indicates no changes under that plan.

When running via a shell or CI runner, configure the execution step so it does not treat every non-`0` code indiscriminately as a failure. Also, logs should not print secrets or raw state/plan JSON to unprotected destinations.

## 16. Controlled Plan Review Workflow

A good review process should examine both configuration correctness and operational impact:

1. **Confirm target:** verify root module, workspace, backend, account, subscription, and region.
2. **Confirm inputs:** verify `-var-file`, environment variables, and sensitive values are supplied from the right sources.
3. **Generate plan:** run `terraform validate` then `terraform plan -out=review.tfplan`.
4. **Read summary:** note the add, change, and destroy counts or the no-changes status.
5. **Classify each block:** identify `+`, `~`, `-`, `-/+`, `+/-`, and `<=`.
6. **Inspect attributes:** read old/new values, `forces replacement` lines, unknown values, and output changes.
7. **Assess impact:** review downtime, data, quotas, cost, security, dependencies, and rollback.
8. **Investigate drift:** identify the source of external changes and decide whether to accept or revert them.
9. **Approve:** record the reviewer and rationale for accepting significant changes.
10. **Apply exact plan:** deploy the approved saved plan; if the plan is stale, regenerate and re-review.
11. **Verify:** check state, outputs, health checks, and service status after apply.

Questions reviewers should ask:

- Why does this resource need to be created, destroyed, or replaced?
- Are any resources being changed outside the scope of the ticket or deployment goal?
- Does a minor change trigger replacement of a critical resource?
- Does a new resource have broader permissions or exposure than intended?
- Do new output values or IDs need to be updated in other systems?
- Does the plan contain sensitive information requiring restricted visibility?

## 17. Example of Reading a Combined Plan

Suppose a plan displays:

```text
  # terraform_data.api will be created
  + resource "terraform_data" "api" {
      + input = {
          + name = "orders-api"
          + port = 8080
        }
    }

  # terraform_data.worker will be updated in-place
  ~ resource "terraform_data" "worker" {
        id = "worker-123"
      ~ input = {
          ~ replicas = 1 -> 2
        }
    }

  # example_service.legacy must be replaced
  -/+ resource "example_service" "legacy" {
      ~ network_id = "net-old" -> "net-new" # forces replacement
    }

  # data.example_image.current will be read during apply
 <= data "example_image" "current" {
      + id = (known after apply)
    }

Plan: 2 to add, 1 to change, 1 to destroy.
```

How to read it:

- `terraform_data.api` is newly created.
- `terraform_data.worker` is updated in-place.
- `example_service.legacy` is replaced; the add/destroy counts in the summary reflect the two operations of this replacement.
- Data source `example_image.current` will be read during apply because a value is not yet ready at plan time.
- The summary must be cross-checked against individual blocks; do not conclude there are four independent resources solely from the numbers.

The reviewer needs to investigate why `legacy` must be replaced, check the impact of changing `network_id`, identify dependent services, and see which new resources the image data source may affect.

## 18. Common Mistakes When Reading Plans

| Misconception | Correct Understanding | How to Handle |
| --- | --- | --- |
| Thinking `~` always means zero downtime | In-place updates can still trigger restarts or disruptions | Check API behavior and provider documentation. |
| Thinking `-/+` and `+/-` are the same | The destroy/create order differs and affects availability | Check lifecycle rules and whether coexistence is supported. |
| Thinking `+` is just a harmless config addition | New resources can incur cost or open access | Review security, quotas, networking, and ownership. |
| Thinking `-` only deletes an HCL block | Terraform plans to delete the actual managed object | Check data, backups, and dependencies. |
| Reading attribute symbols as resource symbols | Symbols inside a block describe field changes, not necessarily whole-resource actions | Look at the symbol at the start of the resource block. |
| Ignoring `known after apply` | Values will only be known after the operation or data source runs | Identify dependencies and how the values are used. |
| Reading only the final plan summary | The summary does not explain which resources are affected | Review every block and output change. |
| Treating exit code `2` as an error | With detailed exit code, `2` means changes are present | Handle `0`, `1`, and `2` separately in CI/CD. |
| Applying an old plan after state changed | A saved plan may no longer be valid | Generate a new plan and review it again. |
| Sharing plan files publicly | Plans may contain sensitive data | Protect the file and restrict access permissions. |

## 19. Lab Exercise

Create a lab root module using `terraform_data` to observe create, update, and destroy actions without needing a cloud account:

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "service_name" {
  type    = string
  default = "orders-api"
}

variable "service_port" {
  type    = number
  default = 8080
}

resource "terraform_data" "service" {
  input = {
    name = var.service_name
    port = var.service_port
  }
}

output "service_summary" {
  value = terraform_data.service.output
}
```

Steps:

1. Run `terraform init`, `terraform validate`, and `terraform plan`; identify the `+` sign on the new resource.
2. Apply inside the lab directory to create the initial state.
3. Change `service_port` from `8080` to `8081`, run plan, and identify the `~` sign.
4. Change `service_name` or a field in `input`, read the plan, and note the action proposed by the provider.
5. Create a saved plan using `terraform plan -out=review.tfplan`, then inspect it with `terraform show review.tfplan`.
6. Run `terraform plan -detailed-exitcode` and observe the exit codes when there are no changes and when there are changes.
7. Use `terraform plan -replace="terraform_data.service"` to observe an explicitly requested replacement.
8. Explain the difference between `-/+` and `+/-`, along with the conditions under which `create_before_destroy` can be applied.
9. Use `terraform destroy` in the lab directory to clean up the test resource.

After the exercise, write a short review note including the summary, affected resource addresses, actions, reasons, risks, and your approval or rejection decision.

## Self-Check

- Which actions do the `+`, `~`, and `-` symbols represent?
- How does `-/+` differ from `+/-` in operation order?
- When does a provider require replacement instead of an in-place update?
- Under what circumstances does the `<=` symbol appear?
- Why is a single resource replacement typically counted in both add and destroy in the summary?
- Is `known after apply` an error?
- What should be considered when a plan contains a resource marked for destruction?
- Why should you not rely solely on the summary line at the end of a plan?
- What does exit code `2` from `-detailed-exitcode` indicate?
- Why is it necessary to apply the exact saved plan that was reviewed?
