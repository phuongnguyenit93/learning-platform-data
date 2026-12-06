# Creating Your First Configuration with a Cleanable Test Resource

## Objectives

In this lesson, you create a small Terraform configuration, initialize the working directory, preview the changes, apply the configuration, and then delete the test resource. The example uses the `local` provider to create a file on the machine running Terraform. This resource requires no cloud account, incurs no infrastructure cost, and can be cleaned up with `terraform destroy`.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and dependency graph; it also introduces how to protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled deployments. This first lesson focuses on the basic cycle with a local resource so you understand how Terraform turns configuration into observable and reversible changes.

Upon completion, you will be able to:

- Verify Terraform CLI and prepare an isolated working directory.
- Declare Terraform version, provider, resource, and output using HCL.
- Explain the roles of `terraform init`, `fmt`, `validate`, `plan`, and `apply`.
- Read proposed changes, inspect state, and clean up test resources.
- Identify which files need protection when adding configurations to Git or working in a team.

## How does Terraform manage resources?

Terraform is an Infrastructure as Code (IaC) tool. Instead of creating resources through manual UI actions, you describe the desired state in HCL configuration files. Terraform reads the configuration, compares it against state and actual state, and then generates a change plan to bring the system to the declared state.

Several concepts appear right away in this example:

| Concept | Role | In This Lab |
|---|---|---|
| Provider | A plugin that connects Terraform to a platform or API and supplies manageable resource types | `hashicorp/local` operates on files on the local machine |
| Resource | An object that Terraform creates, updates, or deletes | `local_file.demo` represents the test file |
| Output | A value Terraform displays after applying the configuration | `demo_file_path` displays the file path |
| State | Data Terraform uses to map resources in the configuration to managed objects | `terraform.tfstate` records `local_file.demo` |
| Module | A reusable collection of Terraform configuration | This lesson uses the current root module; later lessons can split configuration into child modules |

Terraform infers dependency relationships from references between resources and outputs. In this example, the output reads the `filename` attribute of `local_file.demo`, so Terraform knows the output depends on that resource. In larger configurations, these relationships form a dependency graph that Terraform uses to determine execution order. You can view the DOT representation of the graph using the `terraform graph` command.

## Preparing the environment

You need:

- Terraform CLI installed and callable from the terminal.
- A terminal such as PowerShell, Windows Terminal, Bash, or Zsh.
- Permission to create and delete files in the practice directory.

Check the version:

```shell
terraform version
```

The command should display the installed Terraform version. If the terminal reports the command is not found, complete the Terraform CLI installation or configure `PATH` according to your OS installation instructions, then open a new terminal and run the command again.

Create a dedicated directory for the lab and change into it:

```shell
mkdir terraform-first-resource
cd terraform-first-resource
```

Keeping the example in its own directory makes it easier to observe the files Terraform creates and avoids overwriting another project's data. Do not use paths pointing to important files or shared directories.

## Writing the first HCL configuration

Create a `main.tf` file with the following content:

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

resource "local_file" "demo" {
  filename = "${path.module}/terraform-demo.txt"
  content  = <<-EOT
    Hello Terraform!
    This file is managed by an HCL configuration.
  EOT
}

output "demo_file_path" {
  description = "Path to the test file created by Terraform."
  value       = local_file.demo.filename
}
```

Read the configuration section by section:

1. The `terraform` block sets the minimum CLI version condition and declares required providers. `source` specifies the provider address on the Terraform Registry; `version` constrains the compatible version range.
2. The `resource "local_file" "demo"` block declares a resource of type `local_file`, with the configuration identifier `demo`. Terraform uses this type-and-name pair to reference the resource via the address `local_file.demo`.
3. The `filename` attribute is the path of the file to manage. `path.module` returns the path of the module containing the configuration, so the file is created right inside the practice directory.
4. The `content` attribute is the content Terraform writes to the file. The `<<-EOT` syntax creates a multiline heredoc; the closing marker `EOT` must stand alone on its own line.
5. The `output` block publishes the file path after applying. The expression `local_file.demo.filename` directly references the resource's attribute.

The `local` provider only affects the local filesystem. That makes the example suitable for learning the Terraform cycle, but it does not fully simulate creating virtual machines, networks, or cloud services. When moving to cloud providers, resources can consume quotas, incur costs, and require appropriate credentials.

## Initializing the directory with `terraform init`

Run:

```shell
terraform init
```

Terraform reads the provider declaration, downloads the `hashicorp/local` plugin matching the version constraint, and prepares the working directory. After successful initialization, you typically see:

- `.terraform/`: local working data, including downloaded providers.
- `.terraform.lock.hcl`: records the selected provider version along with integrity verification info so subsequent initializations can use the same version.

Keep `.terraform.lock.hcl` in version control so machines and CI/CD environments use a consistent set of providers. The `.terraform/` directory is local working data and generally does not need to be committed.

If you change provider declarations or backend sources, re-run `terraform init` so Terraform updates the working configuration. Only use `terraform init -upgrade` when you intentionally want to consider upgrading providers within the version constraints.

## Formatting and validating the configuration

Before creating resources, format and validate the HCL:

```shell
terraform fmt
terraform validate
```

`terraform fmt` standardizes the layout of `.tf` files, making changes easier to read and review. `terraform validate` checks the structure and internal validity of the configuration after the directory has been initialized. Validation does not prove that every operation against an external system will succeed; access permissions, service limits, and actual state still need to be checked during planning and applying.

In CI, you can use `terraform fmt -check` to check formatting without modifying files automatically. A basic pipeline typically runs `init`, `fmt -check`, `validate`, and `plan`; the `apply` step must be gated by the target environment's approval process.

## Previewing changes with `terraform plan`

Run:

```shell
terraform plan
```

Terraform reads the configuration, refreshes queryable information from the provider, compares with state, and generates a change plan. With a fresh directory and this example, the plan proposes creating one resource: `local_file.demo`.

When reading the output, pay attention to common symbols:

| Symbol in Plan | Meaning |
|---|---|
| `+` | Create resource |
| `~` | Update resource in-place |
| `-` | Destroy resource |
| `-/+` | Destroy old resource and recreate it |
| `Plan: 1 to add, 0 to change, 0 to destroy` | New example proposes creating one resource |

Planning is an important review step. Before applying, confirm the resource address, file path, and action Terraform intends to take. If Terraform plans to write to a location outside the test directory, stop and fix `filename`.

You can also save the plan to a file for review or passing to the apply step:

```shell
terraform plan -out=terraform.tfplan
terraform show terraform.tfplan
```

A plan file may contain sensitive data read from configuration or providers. Do not push this file to public repositories or share it outside authorized scope.

## Applying the configuration with `terraform apply`

If the plan is appropriate, apply directly with:

```shell
terraform apply
```

Terraform displays the plan and prompts for confirmation. Re-read the actions, then type `yes` when you are sure you want to proceed. If you created and reviewed a plan file, you can apply that exact plan with:

```shell
terraform apply terraform.tfplan
```

After apply succeeds, inspect the created file:

```shell
cat terraform-demo.txt
```

In PowerShell, you can use:

```powershell
Get-Content .\terraform-demo.txt
```

The displayed content should match the `content` value in `main.tf`. Terraform also prints the `demo_file_path` output showing the resource path.

## Observing state

Run the following commands:

```shell
terraform state list
terraform state show local_file.demo
```

`terraform state list` lists the resources currently recorded in state. For this lab, the list contains `local_file.demo`. `terraform state show` displays the attributes Terraform stores for that resource.

State is a crucial part of the IaC workflow: it lets Terraform know which resource corresponds to which declaration and stores attributes needed for subsequent planning runs. With the default backend, state is stored locally in `terraform.tfstate`. State may contain sensitive information, so restrict access permissions and do not commit state to Git.

In a team environment, a remote backend lets members share state. Backends that support locking lock state during operations to reduce the risk of two processes overwriting each other's state simultaneously. This local lab does not configure a remote backend or locking; design them before multiple people manage the same environment.

## Detecting changes outside Terraform

Try editing the content of `terraform-demo.txt` with an editor, or changing the `content` attribute in `main.tf`, then run:

```shell
terraform plan
```

Terraform inspects the resource's status through the provider and compares it against the configuration and state. If the file was modified or deleted outside Terraform, the plan may propose updating or recreating it to restore the desired state. The difference between actual state and declared state is commonly called configuration drift.

Read the plan before applying to determine the cause and impact. In real environments, drift can come from manual edits, another pipeline, or changes made by an external system. Never automatically apply a plan without understanding why the state drifted.

## Cleaning up with `terraform destroy`

When you finish experimenting, run:

```shell
terraform destroy
```

Terraform displays the resources to be destroyed and prompts for confirmation. In this example, the resource to destroy is `local_file.demo`; after confirmation, the provider deletes the `terraform-demo.txt` file managed by the resource and Terraform updates the state.

Check the result:

```shell
terraform state list
```

The list no longer contains `local_file.demo`. Configuration files such as `main.tf`, `.terraform.lock.hcl`, working data in `.terraform/`, and the local state file may still remain in the directory. `destroy` removes resources managed by the configuration, not the entire project directory.

If you run `terraform plan` immediately after `destroy` while keeping `main.tf` unchanged, Terraform will propose recreating `local_file.demo`, because the configuration still describes that resource as the desired state. At the end of the lesson, you can keep the directory for review or delete the entire test directory after confirming no needed data remains.

Do not run `terraform destroy` in a shared workspace or production environment without carefully reviewing the plan and obtaining approval per team procedure. In a real environment, a destroy command can delete many dependent resources and cause service outages.

## Protecting project files

If putting the practice directory into Git, you can add a `.gitignore` like this:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
```

Do not ignore `.terraform.lock.hcl`: the provider lock file should be committed so the team uses the same selected versions. Before committing, inspect the diff and ensure state, plans, credentials, or sensitive data are not included in the repository. Do not write secrets directly into HCL configurations; for real infrastructure, retrieve credentials from an appropriate secret management mechanism for the runtime environment.

## Common errors and troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `terraform` is not recognized | CLI not installed or not in `PATH` | Check installation, update `PATH`, open a new terminal, and run `terraform version` |
| `terraform init` fails to download provider | Network, proxy, or Terraform Registry unreachable | Check connectivity and proxy configuration; re-run `terraform init` once connectivity is stable |
| `terraform validate` reports syntax error | Missing brace, wrong attribute name, or invalid HCL | Read the error location, fix `main.tf`, run `terraform fmt` then `terraform validate` |
| Cannot create file | Directory lacks write permission or invalid path | Check access permissions and keep `filename` inside a writable test directory |
| Plan proposes unexpected changes | Configuration, state, or actual file changed | Read plan details, verify resource and path before applying |
| Provider version changes across machines | Lock file not shared or provider intentionally upgraded | Commit `.terraform.lock.hcl` and upgrade only after reviewing changes |

## Complete practice workflow

You can use the following command sequence to self-test the lesson. The commands assume you are inside the directory containing `main.tf`:

```shell
terraform version
terraform init
terraform fmt
terraform validate
terraform plan
terraform apply
terraform state list
terraform state show local_file.demo
terraform destroy
terraform state list
```

At every `apply` or `destroy`, read the plan and confirm the action. After completing it, you should be able to explain how providers supply resource management capabilities, how state helps Terraform track resources, and why `plan` must be reviewed before changing infrastructure.

When transitioning to cloud resources, apply the same cycle while adding access controls, cost oversight, shared backends, state locking, secret management, testing, and CI/CD approvals. That forms the foundation for repeatable, observable, and controlled infrastructure deployment.
