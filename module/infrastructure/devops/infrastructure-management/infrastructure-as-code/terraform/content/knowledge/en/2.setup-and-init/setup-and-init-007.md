# Modifying an Attribute and Comparing the Next Plan Output

## Objectives

In this lesson, you create a test resource with Terraform, apply the initial configuration, change exactly one attribute, and run `terraform plan` again to observe the difference. You will read the changes section in the plan, determine whether Terraform intends to update or replace the resource, and verify the result after applying.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and dependency graph; it also helps you understand how to protect state, use backends and locking, detect drift, test changes, and integrate CI/CD to deploy infrastructure in a controlled manner. In this lesson, you focus on reading change plans to know precisely what action a configuration edit will trigger.

Upon completion, you will be able to:

- Distinguish desired configuration, state, and actual resource state.
- Create a test resource and record the initial plan.
- Change one HCL attribute, then compare the two `terraform plan` outputs.
- Recognize indicators for creation, in-place update, and resource replacement.
- Use a saved plan to review and apply the exact verified plan.
- Confirm Terraform no longer proposes changes once configuration and state are synchronized.

## Why compare plan runs?

Terraform manages infrastructure based on declarative configuration. When you edit a value in a `.tf` file, Terraform must determine which resources are affected and what actions will bring the environment to the desired state. `terraform plan` performs that comparison and presents proposed changes before any write operation occurs.

When reading results, distinguish three sources of truth:

| Source | Description | Example in This Lesson |
|---|---|---|
| Configuration | The state described by HCL files | `content` is set to `Test report - version 1` |
| State | Information Terraform stores about managed resources | State records `local_file.report` and its attributes |
| Actual state | The existing object on the system observed by the provider | The `plan-comparison.txt` file exists on disk |

Before generating changes, Terraform refreshes queryable information from the provider and compares these sources. Therefore, a plan may reflect both HCL edits and changes made outside Terraform. If there are unexpected differences, investigate the cause before applying.

## Preparing the practice directory

You need Terraform CLI installed and runnable in the terminal. Check the version:

```shell
terraform version
```

Create a dedicated directory so test files do not affect other projects:

```shell
mkdir terraform-plan-comparison
cd terraform-plan-comparison
```

The example uses the `local` provider, so no cloud account or provider credentials are required. This provider creates and manages a file on the machine running Terraform. The file is solely for practice and will be deleted at the end of the lesson.

## Creating the initial configuration

Create `main.tf` with the following content:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }
}

resource "local_file" "report" {
  filename = "${path.module}/plan-comparison.txt"
  content  = "Test report - version 1"
}

output "report_path" {
  description = "Path of the file managed by Terraform."
  value       = local_file.report.filename
}
```

In this configuration:

- `required_version` restricts the Terraform CLI versions supported by the project.
- `required_providers` declares the `hashicorp/local` provider and accepted version range.
- `resource "local_file" "report"` creates a resource with the address `local_file.report`.
- `filename` specifies the file located in the current module directory. `path.module` keeps the path independent of the terminal's working directory.
- `content` is the attribute that will be modified in the lab.
- `output` displays the resource path after applying.

On the first run, the `content` value is `Test report - version 1`. Keep this value in mind to compare against the configuration after editing.

## Initializing and validating the configuration

Run sequentially:

```shell
terraform init
terraform fmt
terraform validate
```

`terraform init` downloads the provider and prepares the working directory. `terraform fmt` standardizes HCL formatting. `terraform validate` checks the internal validity of the configuration. After init, Terraform creates `.terraform.lock.hcl` to record the selected provider version. Commit this lock file to Git so future runs use a consistent provider set.

## Generating the initial plan

Run:

```shell
terraform plan
```

Because this is a new directory with no resources in state yet, Terraform plans to create `local_file.report`. The output typically looks like:

```text
# local_file.report will be created
+ resource "local_file" "report" {
    + content  = "Test report - version 1"
    + filename = ".../plan-comparison.txt"
    + id       = (known after apply)
  }

Plan: 1 to add, 0 to change, 0 to destroy.
```

This is a condensed example to illustrate the action. Terraform may display additional provider-computed attributes and your machine's actual path.

Read the plan and confirm the resource, file path, and content to be created. The `+` symbol indicates a new resource. The summary line `1 to add, 0 to change, 0 to destroy` indicates no resources need updating or destroying.

Apply the initial configuration:

```shell
terraform apply
```

Terraform displays the plan and waits for confirmation. Type `yes` when the content and path match your expectations. After apply succeeds, inspect the file:

```shell
cat plan-comparison.txt
```

In PowerShell:

```powershell
Get-Content .\plan-comparison.txt
```

The output should be `Test report - version 1`. The resource has been created and Terraform has recorded it in state.

You can inspect state with:

```shell
terraform state list
terraform state show local_file.report
```

The first command lists managed resources. The second displays the attributes Terraform stores for `local_file.report`.

## Changing exactly one attribute

Open `main.tf` and change only the value of the `content` attribute:

```hcl
resource "local_file" "report" {
  filename = "${path.module}/plan-comparison.txt"
  content  = "Test report - version 2"
}
```

The new value is `Test report - version 2`. Keep the resource name, `filename`, provider, and other attributes unchanged. Changing only one attribute helps you pinpoint the cause of the difference in the plan.

Do not edit `terraform.tfstate` directly to make state match the configuration. Terraform needs to observe changes through the configuration and provider; manually editing state can break mappings or cause unpredictable results on the next plan.

## Running the second plan and reading the diff

Run again:

```shell
terraform plan
```

With the `local` provider and the `content` attribute change in this example, Terraform proposes updating the resource in-place. The key part of the output typically looks like:

```text
# local_file.report will be updated in-place
~ resource "local_file" "report" {
    ~ content = "Test report - version 1" -> "Test report - version 2"
      filename = ".../plan-comparison.txt"
    # Some computed attributes may be displayed again.
  }

Plan: 0 to add, 1 to change, 0 to destroy.
```

Actual output may include extra attributes such as a content hash or `id` depending on the provider version. Focus on the action Terraform announces and the `content` attribute showing its old and new values.

Compare the two plan runs:

| Item | First Plan | Plan After Changing `content` |
|---|---|---|
| Prior state | No resource in state yet | Resource already exists and is recorded |
| Primary change | Create `local_file.report` | Change file content from version 1 to version 2 |
| Proposed action | Create | Update in-place |
| Summary | `1 add, 0 change, 0 destroy` | `0 add, 1 change, 0 destroy` |

The `~` symbol indicates Terraform updates the resource in-place. In this example, the file path does not change; the provider writes the new content to the existing resource. Terraform does not need to delete the file and create a separate resource.

## Distinguishing in-place update from replacement

Not every attribute change leads to the same action. Providers define which attributes can be updated in-place and which attributes force Terraform to replace the resource. Read the action header at the start of each resource in the plan:

| Symbol | Action | Meaning |
|---|---|---|
| `+` | Create | Create a new resource |
| `~` | Update in-place | Update an existing resource |
| `-` | Destroy | Delete a resource |
| `-/+` | Replace | Delete the old resource, then create a new one |
| `+/-` | Create then destroy | Create the new resource first, then delete the old one if this order aligns with dependencies and lifecycle |

In the output, Terraform may also explicitly note `must be replaced` next to the resource. If you see a replacement indicator, check which attribute triggered the change, the impact on services, and potential downtime before applying.

For example, changing `filename` on `local_file` can require replacing the resource because the file's identifying path changes. That is a different change from editing `content` in this lab. You do not need to perform that change to complete the lesson; simply use this example to understand that the action depends on each provider's schema and rules.

Do not infer the action solely from an attribute name or a single symbol. The plan generated by Terraform for the exact provider version and current configuration is the authoritative basis for review.

## Saving a plan for review and exact application

In a team or CI/CD pipeline, you can save the generated plan:

```shell
terraform plan -out=content-update.tfplan
terraform show content-update.tfplan
```

`terraform plan -out` saves the plan as a binary file. `terraform show` reads that file so you can re-verify the actions. Once reviewed and authorized to apply, run:

```shell
terraform apply content-update.tfplan
```

Terraform executes the saved plan. If the configuration or environment changes so the plan can no longer be applied, Terraform may refuse to execute; in that case, generate a new plan and review it again.

Plan files can contain sensitive values read from configuration or providers. Do not commit `*.tfplan` to Git, do not upload them to public repositories, and share them only through authorized channels. With a remote backend, configure access permissions and state locking so team processes cannot write state simultaneously.

## Verifying after applying

After applying the update plan successfully, inspect the file content:

```shell
cat plan-comparison.txt
terraform state show local_file.report
```

In PowerShell, use `Get-Content .\plan-comparison.txt` to read the file. The content should be `Test report - version 2`. State must also reflect the updated resource's content and attributes.

Run one more time:

```shell
terraform plan
```

If there are no further changes, Terraform reports:

```text
No changes. Your infrastructure matches the configuration.
```

This output indicates that configuration, state, and the state observed by the provider are consistent at planning time. It does not guarantee the environment will not change afterward; a manual action or another process can still introduce drift.

## When plan output differs from expectations

If the second plan shows no changes, check:

- Did you save `main.tf` after editing `content`?
- Is the terminal in the right directory containing the lab's configuration and state?
- Are you using a different Terraform workspace than the one applied the first time?
- Is the `content` value actually different from the value currently managed?
- Did another file or process modify the resource while you were practicing?

If the plan proposes recreating or deleting the resource, read the replacement reason message and the changed attributes. Check the provider version in `.terraform.lock.hcl`, as resource schemas and behavior are determined by the installed provider. Do not apply until you understand why Terraform proposes that action.

If the plan reports drift, compare actual state against state and configuration. Editing the file outside Terraform can cause the provider to detect content different from what Terraform expects. Make a clear decision whether to restore state to match the configuration or update the configuration to match an approved change.

## Cleaning up test resources

When finished, delete the resource with:

```shell
terraform destroy
```

Read the destruction plan and enter `yes` once confirming it targets the test resource. The `local` provider deletes the `plan-comparison.txt` file managed by `local_file.report`. Verify again:

```shell
terraform state list
```

The list no longer contains `local_file.report`. Configuration files, the lock file, and local state may still exist in the project directory; `destroy` removes managed resources rather than deleting the working directory.

## Self-check exercises

Answer the following questions after completing the lab:

1. Why did the first plan propose creating the resource, whereas the second plan proposed updating it?
2. In plan output, what actions do the `~` and `-/+` symbols denote?
3. Why does changing only one attribute make reading a plan easier?
4. When a plan proposes replacing a resource, what details must you check before applying?
5. After a successful apply, why does a subsequent plan usually report `No changes`?

You have completed the lesson when you can explain the relationship between configuration, state, and actual state; identify the changed attribute in a plan; distinguish an in-place update from a replacement; and verify that a plan run after apply shows no unexpected changes.

In real-world workflows, integrate the `plan` step into review before `apply`. When deploying via CI/CD, store and inspect plans under appropriate access permissions, manage state with a suitable backend, enable locking if supported, and require approval for high-impact changes. This practice helps the team understand the impact of every HCL edit before altering infrastructure.
