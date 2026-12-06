# Reading Configuration, State, and Plans with terraform show

Terraform stores information about managed resources in state and generates a plan when comparing configuration against current state. When reviewing or diagnosing issues, operators need to read this information without editing state directly. The `terraform show` command provides a way to inspect current state or a saved plan in either human-readable form or JSON for integration with other tools.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, the Terraform CLI is the interface to initialize, validate, plan, and manage infrastructure. This lesson focuses on using `terraform show` to view state and plans, understanding key parts of the output, distinguishing it from other query commands, and protecting sensitive data that can appear in its output.

## Objectives

After this lesson, learners will be able to:

- Use `terraform show` to inspect current state and saved plan files.
- Distinguish human-readable output from JSON output.
- Recognize the main sections of state and a saved plan.
- Read create, update, delete, replacement actions, and unknown values in a plan.
- Choose the right command among `terraform show`, `terraform state show`, and `terraform output`.
- Protect state, plan files, and JSON outputs because they can contain sensitive data.

## 1. What Is terraform show Used For?

`terraform show` displays information from the current state or the contents of a saved plan. This command only reads data for presentation; it does not apply a plan, edit HCL configuration, or modify resources on the target system.

Basic syntax:

```bash
terraform show [options] [path]
```

- Without `path`: displays the current state of the configured working directory and backend.
- Passing a path to a saved plan: displays the contents of that plan file.
- Using `-json`: outputs data in JSON format instead of human-readable presentation.
- Using `-no-color`: omits ANSI color codes in human-readable output, convenient for saving logs or reading in CI.

Examples:

```bash
# View current state
terraform show

# View current state without color codes
terraform show -no-color

# View a saved plan
terraform show review.tfplan

# View a saved plan as JSON
terraform show -json review.tfplan
```

`terraform show` is a local query command scoped to the active working directory and backend. Before reading state, verify the correct root module directory, workspace, and backend to avoid inspecting the wrong environment.

## 2. Viewing Current State with terraform show

After initializing and applying a configuration, Terraform has state recording the resources it manages. Run:

```bash
terraform show
```

Human-readable output typically groups information by resource and module. Condensed example:

```text
# terraform_data.service:
resource "terraform_data" "service" {
    id = "a1b2c3d4-..."
    input = {
        name = "orders-api"
        port = 8080
    }
    output = {
        name = "orders-api"
        port = 8080
    }
}

Outputs:

service_name = "orders-api"
```

The example shows that state records the resource address, ID, and known attributes. Actual output depends on the resource, provider, module, and Terraform version.

State is the data Terraform uses to map configuration addresses to real-world objects. It can contain sensitive attributes, account IDs, internal endpoints, or data returned by providers. Therefore, do not treat state like an ordinary log file.

### Local and Remote State

With the default local backend, state is typically stored in `terraform.tfstate` inside the root module. With a remote backend, state resides in a remote storage service according to the backend configuration. `terraform show` still displays current state through the active backend; do not assume a local `terraform.tfstate` file always exists.

Before running the command, verify the workspace:

```bash
terraform workspace show
terraform workspace list
```

Different workspaces can point to different state. Running `terraform show` in the wrong workspace may display resources different from what you are looking for.

## 3. Viewing a Saved Plan with terraform show

When you need to review a plan before applying, save the plan to a file:

```bash
terraform plan -out=review.tfplan
```

Then read its contents with:

```bash
terraform show review.tfplan
```

The output shows the actions Terraform intends to take. Condensed example:

```text
  # terraform_data.service will be updated in-place
  ~ resource "terraform_data" "service" {
        id = "a1b2c3d4-..."
      ~ input = {
          ~ port = 8080 -> 8081
        }
    }

Plan: 0 to add, 1 to change, 0 to destroy.
```

The output indicates the resource is planned for an in-place update. The saved plan can then be used in the apply step:

```bash
terraform apply review.tfplan
```

When a workflow requires plan review, apply the exact approved plan file. If state or configuration changes such that the plan is no longer valid, Terraform may refuse to apply it; in that case, generate a new plan and review it again.

`terraform show` only displays the contents of a saved plan. It does not verify reviewer approval, does not guarantee the plan is still fresh, and does not perform infrastructure changes.

## 4. Reading Change Symbols in a Plan

When viewing a saved plan, recognize the action Terraform intends to take:

| Symbol | Meaning | Review Questions |
| --- | --- | --- |
| `+` | Create resource | Does the new resource have the right environment, name, permissions, and cost? |
| `~` | Update in-place | Which attributes change? Could the API cause downtime? |
| `-` | Delete resource | Will data be lost or service disrupted? |
| `-/+` | Destroy old resource then create new resource | Will there be a service gap or risk of data loss? |
| `+/-` | Create new resource then destroy old resource | Are there sufficient quotas and any name/identifier conflicts? |
| `<=` | Read data source | Does the queried data affect other resources? |

These symbols appear at the top of a block or in attribute diffs. Read both the resource block and the summary line at the end of the plan; do not rely solely on add/change/destroy counts.

A single replacement typically contributes one create action and one delete action. Therefore, `Plan: 1 to add, 0 to change, 1 to destroy` may represent one replaced resource, not necessarily two independent resources.

## 5. Understanding `known after apply` Values

Some attributes are only determined by the provider during or after resource creation, such as IDs, endpoints, IP addresses, or API-assigned fields. When a value is unknown at plan time, Terraform displays:

```text
id       = (known after apply)
endpoint = (known after apply)
```

This is not necessarily an error. It indicates the value cannot be determined before apply. If another resource references that value, Terraform uses the dependency graph to order execution.

During review, check whether the unknown value makes sense and which dependent resources will receive it after apply. If an attribute critical to routing, security, or connectivity is unknown, understand how the system uses that value before approving.

## 6. Inspecting State and Plan Structure with JSON

To integrate with analysis tools or pipelines, use `-json`:

```bash
# Current state
terraform show -json

# Saved plan
terraform show -json review.tfplan
```

JSON represents structured data, convenient for filtering resources, checking actions, or generating reports. Common top-level fields include:

| Field | General Contents |
| --- | --- |
| `format_version` | Terraform JSON output format version. |
| `terraform_version` | Terraform version that produced the data. |
| `values` | Current state values structured by module/resource. |
| `planned_values` | Expected values after applying the plan. |
| `resource_changes` | List of resources and planned change actions. |
| `resource_drift` | Real-world differences detected during plan refresh, if any. |
| `prior_state` | State prior to applying the plan. |
| `configuration` | Representation of Terraform configuration related to the plan. |
| `output_changes` | Planned output changes. |
| `variables` | Input values associated with the plan, when present in the format. |
| `checks` | Results or statuses of checks represented in the plan. |

Not every field appears in both state JSON and plan JSON. Exact structure depends on the data type and format version. When building JSON consumers, check `format_version` and handle optional fields safely.

### Plan JSON Structure Example

A `resource_changes` entry may look like this condensed example:

```json
{
  "address": "terraform_data.service",
  "mode": "managed",
  "type": "terraform_data",
  "name": "service",
  "change": {
    "actions": ["update"],
    "before": {
      "input": {"port": 8080}
    },
    "after": {
      "input": {"port": 8081}
    },
    "after_unknown": {},
    "replace_paths": []
  }
}
```

Key fields:

- `address`: full address of the resource instance.
- `mode`: managed resource (`managed`) or data source (`data`).
- `change.actions`: actions such as `create`, `read`, `update`, `delete`, or a sequence of actions representing replacement.
- `change.before`: values before the change.
- `change.after`: expected values after the change.
- `change.after_unknown`: marks fields only known after apply.
- `change.replace_paths`: attribute paths that triggered replacement, if any.

Do not hard-code an assumption that `actions` always has only one element. Replacements can be represented by multiple actions; their order reflects the intended execution sequence. JSON consumers should handle all action forms specified by Terraform documentation.

## 7. Distinguishing show from state show and output

These three commands serve different purposes:

| Command | When to Use | Output Scope |
| --- | --- | --- |
| `terraform show` | Want to inspect the entire current state or a saved plan | Multiple resources, modules, and outputs in state/plan. |
| `terraform state show ADDRESS` | Want to inspect one specific resource instance in state | One specific resource address. |
| `terraform output` | Want to retrieve outputs declared in state | Only root module outputs, or a specified output. |

Examples:

```bash
# View entire state
terraform show

# View a specific resource
terraform state show 'terraform_data.service["api"]'

# View all outputs
terraform output

# View a single output
terraform output service_endpoint
```

`terraform state show` is useful when you know the resource address and want to quickly read attributes for that single instance. `terraform output` is suitable when a pipeline or user only needs published output values. `terraform show` is better suited when you need the full picture or want to read a saved plan.

## 8. Reading State After Refresh and Drift

State can change after Terraform refreshes data from providers. When running a plan, Terraform normally queries target systems to update its understanding of actual state. If differences from prior state are found, the plan can display drift and the actions Terraform proposes to reconcile infrastructure with configuration.

To see what state updates would be recorded without modifying infrastructure, run:

```bash
terraform plan -refresh-only
```

After review, you can run `terraform apply -refresh-only` to record the new state without applying configuration changes to infrastructure. This operation modifies state, so it still requires review and adherence to environment procedures.

After a refresh-only apply, you can inspect state again:

```bash
terraform show
```

`terraform show` reflects the currently selected state at the time it runs. It does not compare state with a historical copy or reveal who modified a resource. To investigate the source of drift, combine audit logs, API history, controller logs, and target system records.

## 9. Caution with Sensitive Data

State, saved plans, and JSON output can contain sensitive information such as passwords, tokens, connection strings, user data, or internal configuration. Marking a variable or output with `sensitive = true` causes Terraform to redact some values in human-readable output, but it does not strip that data from state or saved plans.

In particular, `terraform show -json` output can contain sensitive values in plaintext, even when marked sensitive in HCL. Therefore:

- Do not post JSON output or saved plans to tickets, chats, or public repositories.
- Restrict read permissions on state, plan files, and CI/CD logs.
- Use backends with encryption and proper access controls.
- Do not commit `terraform.tfstate`, state backups, or saved plans to Git.
- Delete or archive plan files per security policy after review completes.
- When sharing examples or logs, scrub secrets and sensitive environment identifiers.

Some commands can print entire JSON structures to the screen or a file. Verify storage access permissions before running them in a pipeline.

## 10. Reading Configuration in Plan JSON

When using `terraform show -json` on a saved plan, the output may include a `configuration` section describing the configuration used to build the plan. This section helps analysis tools map resources in the plan back to configuration definitions.

However, if you just want to read HCL source code, open the `.tf` files in the root module or corresponding module. `terraform show` is not a general source code formatter and does not replace configuration files.

Distinguish between:

- `.tf` files: source configuration written by users and managed in Git.
- State: information Terraform currently stores about managed objects.
- Saved plan: specific calculation comparing configuration, state, and provider data at plan time.
- JSON plan: machine-readable representation of a saved plan, including values, actions, and related configuration info.

Do not use state to reconstruct full source configuration, because state mainly stores resource state rather than a verbatim copy of HCL files.

## 11. State and Plan Review Workflow with terraform show

A basic review workflow can follow these steps:

1. Confirm the right root module, workspace, backend, and target account/region.
2. Run `terraform validate` to check configuration validity.
3. Run `terraform plan -out=review.tfplan` to create a reviewable plan.
4. Run `terraform show review.tfplan` to read planned actions.
5. Check resources with create, update, delete, or replacement actions; inspect unknown attributes and output changes.
6. Assess impacts on data, downtime, cost, access permissions, and dependent resources.
7. Only store or share JSON output if storage is properly protected.
8. Once the plan is approved, apply the exact saved plan per team procedure.
9. Use `terraform show`, `terraform state show`, or `terraform output` to verify state and outputs after deployment.

Example commands:

```bash
terraform validate
terraform plan -out=review.tfplan
terraform show -no-color review.tfplan
```

If machine-readable output is needed:

```bash
terraform show -json review.tfplan
```

JSON output must be handled as sensitive data. Do not use `terraform show -json` as a substitute for reviewing content; automated tools can help classify changes, but reviewers still need to understand the plan's actions and impact.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Saved plan not found | Wrong path or file was not created with `terraform plan -out` | Check working directory and plan filename. |
| `terraform show` shows unexpected state | Wrong root module, backend, or workspace | Verify directory, `terraform workspace show`, and backend config. |
| Plan file can no longer be applied | State or configuration changed after the plan was created | Generate a new plan, re-review, and use the new plan. |
| JSON has extra or missing fields | Structure depends on state/plan type and `format_version` | Check format version and handle optional fields safely. |
| Sensitive values appear in JSON | JSON can contain plaintext values even if HCL marks them sensitive | Restrict access and do not distribute JSON output. |
| Resource missing from state | Resource belongs to another workspace, was not imported/applied, or was deleted | Check workspace, `terraform state list`, and target system status. |
| Confusing state with a plan | The two data types have different purposes and structures | Check whether the command is reading current state or a passed plan file. |

## 13. Hands-on Exercise

Create a small root module using the built-in `terraform_data` resource, requiring no cloud account:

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

Complete these steps:

1. Run `terraform init`, `terraform validate`, and `terraform plan`.
2. Run `terraform apply` in the lab directory to create initial state.
3. Run `terraform show` and identify the resource address, ID, input, and output.
4. Run `terraform state show terraform_data.service` and compare its scope with `terraform show`.
5. Run `terraform output` and identify the root module output.
6. Change `service_port` from `8080` to `8081` and create a saved plan with `terraform plan -out=review.tfplan`.
7. Run `terraform show review.tfplan`; identify which attribute changes and whether the action is an update or replacement.
8. Run `terraform show -json review.tfplan`; locate `resource_changes`, `change.actions`, `before`, and `after`.
9. Apply the exact saved plan, then run `terraform show` to confirm the updated state.
10. Use `terraform destroy` in the lab directory to clean up the test resource.

In your report, explain the difference between current state and a saved plan, why JSON must be protected, and which command is best when you only need to inspect one resource or one output.

## Self-Check

- What data does `terraform show` display with no arguments?
- How do you inspect the contents of a saved plan?
- How does `terraform show -json` differ from human-readable output?
- Which JSON fields identify resource actions?
- What does `known after apply` mean?
- How do `terraform show`, `terraform state show`, and `terraform output` differ?
- Why must state and plan files be protected?
- Why does `sensitive = true` not make JSON output safe to share?
- When should a refresh-only plan be used, and what should you watch out for afterward?