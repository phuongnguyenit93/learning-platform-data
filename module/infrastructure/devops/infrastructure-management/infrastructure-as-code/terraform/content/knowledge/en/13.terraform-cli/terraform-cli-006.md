# Inspecting Outputs, Providers, and Workspaces with the Right Commands

The Terraform CLI provides several commands to observe deployment results and the current working state. When you need to check an output, determine which resources are in state, see which providers are configured, or confirm the active workspace, you should use the command suited to the type of information you need to read.

These commands generally only read configuration, state, or installation metadata, though some can print sensitive data. Therefore, beyond knowing the syntax, operators must understand where a command reads from, whether the result reflects the latest apply, and which terminals, logs, or artifacts might capture the output.

This lesson focuses on three inspection groups: outputs and state; providers, versions, and schemas; and workspaces and their corresponding state. Examples assume you are running commands inside the root module directory of a Terraform project.

## 1. Preparing Before Running Inspection Commands

The Terraform CLI operates on the configuration in the current directory and the backend/workspace initialized for that root module. Before reading data, verify that you are in the correct project directory.

Commands commonly used at the start of a workflow:

~~~bash
terraform version
terraform init
terraform validate
~~~

- **terraform version** displays the Terraform CLI version and provider information installed in the working directory.
- **terraform init** initializes the working directory, configures the backend, and installs required providers per the configuration.
- **terraform validate** checks the syntax and internal validity of the configuration.

**terraform init** may contact the backend and registries to initialize or install providers. Only run it when you are in the correct root module and intend to refresh initialization state. If your goal is simply to inspect existing outputs, you do not necessarily need to re-run init when the directory is already properly initialized.

### 1.1. Verifying the Correct Root Module

Commands such as **terraform output**, **terraform state list**, and **terraform workspace show** operate against the current root module's state. Running them in the wrong directory may read a different state or report that the directory is uninitialized.

Before proceeding, verify:

- The current directory contains the Terraform configuration of the root module you want to inspect.
- The backend is configured for the target environment.
- The active workspace matches your target.
- The cloud identity or profile uses the right account and permissions.
- Selected variable files match the environment, if the command requires those inputs.

Workspaces only separate state within the same configuration/backend according to backend support. They do not replace verifying accounts, roles, regions, or access permissions.

## 2. Inspecting Root Module Outputs

Outputs are the interface for a root module to publish values needed after deployment, such as resource IDs, ARNs, endpoints, or connection details. Terraform stores root module output values in state after apply.

Basic command:

~~~bash
terraform output
~~~

This command displays outputs of the current root module. Outputs marked **sensitive** are redacted in normal output.

To inspect a specific output:

~~~bash
terraform output application_endpoint
~~~

This command is useful when you only need one value, such as an endpoint to test an application or an ID to pass to the next deployment step.

### 2.1. Outputs Reflect Only What Is Currently in State

**terraform output** reads outputs stored in the current workspace's state. It does not re-evaluate HCL expressions, query every resource again, or replace **terraform plan**.

If you just edited an output block or changed inputs without applying, values read from state may still be from the previous apply. To see what the current configuration intends to produce, run a plan and review the results before deciding to apply.

Child module outputs do not automatically appear as root-level outputs. To expose a value from a child module, the root module must reference the child module's output in its own output block.

Example:

~~~hcl
module "network" {
  source = "./modules/network"
}

output "vpc_id" {
  description = "VPC ID published for root module consumers"
  value       = module.network.vpc_id
}
~~~

After apply, it can be read with:

~~~bash
terraform output vpc_id
~~~

### 2.2. Using -raw for Simple Values

The **-raw** option prints a simple value such as a string, number, or boolean without JSON framing:

~~~bash
terraform output -raw application_endpoint
~~~

This output is convenient when another command needs to consume the endpoint string directly. However, **-raw** can print sensitive values in plaintext. Do not use it in shared terminals, public CI logs, or commands whose stdout is automatically archived if the output may contain secrets.

### 2.3. Using -json for Structured Output Processing

The **-json** option exports all root outputs as JSON, including values and metadata such as type and sensitive flag:

~~~bash
terraform output -json
~~~

JSON output is useful when an automated tool needs to read multiple outputs or process objects, lists, and maps. Example output structure:

~~~json
{
  "application_endpoint": {
    "sensitive": false,
    "type": "string",
    "value": "app.example.internal"
  },
  "database_password": {
    "sensitive": true,
    "type": "string",
    "value": "example-secret"
  }
}
~~~

The example above illustrates structure, not real data. Even though metadata includes **"sensitive": true**, the sensitive value in JSON still appears in plaintext. Therefore, treat **terraform output -json** output as sensitive data whenever state contains secrets.

Only use JSON in pipelines or tools authorized to read that data. Avoid saving full JSON outputs into artifacts or logs unnecessarily.

### 2.4. Inspecting Sensitive Outputs

An output can be marked in configuration:

~~~hcl
output "database_password" {
  description = "Database password"
  value       = var.database_password
  sensitive   = true
}
~~~

The standard **terraform output** command redacts this value. However, raw or JSON export commands can expose the real value, and state can store that value as well.

| Command | How Sensitive Is Handled | Usage |
|---|---|---|
| **terraform output** | Redacts value | Normal output inspection |
| **terraform output NAME** | Redacts value | Reading a single output |
| **terraform output -raw NAME** | May print plaintext | Only when the consuming process is authorized to receive secrets |
| **terraform output -json** | May contain plaintext values | Structured processing in controlled environments |
| **terraform state pull** | May contain sensitive state data | Only when controlled state reading or backup is required |

Do not expose passwords, tokens, or private keys as outputs merely for convenience between steps. For secrets with an independent lifecycle, prefer a secret manager and grant read access directly to the runtime that needs them.

## 3. Inspecting Resources in State

State binds Terraform addresses to real-world objects managed by Terraform. When you need to verify which resources are tracked, use commands in the **terraform state** group.

### 3.1. Listing Resource Addresses

~~~bash
terraform state list
~~~

This command lists addresses currently in the active workspace's state. Example:

~~~text
aws_vpc.main
aws_subnet.private["app_a"]
aws_subnet.private["app_b"]
module.database.aws_db_instance.main
~~~

The output confirms whether resources exist in state and shows their full addresses, including resources inside modules or created with **count**/**for_each**.

If a resource does not appear, it may not have been created yet, not yet imported, in another workspace, or the current state is not the one you intended to inspect.

### 3.2. Inspecting Details of a Single Resource

~~~bash
terraform state show aws_vpc.main
~~~

This command displays attributes stored in state for the specified address. For resources using **for_each**, pass the address with its key:

~~~bash
terraform state show 'aws_subnet.private["app_a"]'
~~~

In a shell, quotes preserve the square brackets and double quotes of the resource address. Quoting syntax may vary by shell; ensure Terraform receives a single complete address.

**terraform state show** reads state and may display sensitive attributes. Do not copy its output into tickets, chats, or public logs without scrubbing protected data.

### 3.3. Distinguishing State from Actual Status

**terraform state list** and **terraform state show** tell you what state currently stores. They do not verify that all attributes still match the platform at the present moment.

To check differences between configuration, state, and infrastructure, run:

~~~bash
terraform plan
~~~

Plan refreshes information via provider mechanisms and displays planned changes. If you want to update state to match actual status without telling Terraform to reconcile infrastructure back to configuration, inspect:

~~~bash
terraform plan -refresh-only
~~~

Refresh-only is useful for assessing drift. Do not apply a plan just because it was generated; read the cause, identify the source of change, and choose the right remediation.

### 3.4. Viewing State or Plans with terraform show

With no arguments, **terraform show** displays the current state in human-readable form:

~~~bash
terraform show
~~~

If a plan was saved with **terraform plan -out=tfplan**, you can inspect the plan file:

~~~bash
terraform show tfplan
~~~

To export JSON data:

~~~bash
terraform show -json
terraform show -json tfplan
~~~

JSON is useful for plan analysis tools or automated checks. However, state/plan JSON can contain sensitive values. Protect the output just as you protect the original state and plan file.

## 4. Checking the Terraform CLI Version

The **terraform version** command shows the current CLI version and platform information:

~~~bash
terraform version
~~~

Sample output:

~~~text
Terraform v1.10.5
on windows_amd64
+ provider registry.terraform.io/hashicorp/aws v5.84.0
~~~

This is an illustrative example. Actual versions depend on the Terraform binary and providers installed in the working directory.

You can export version information as JSON:

~~~bash
terraform version -json
~~~

JSON format suits automated systems that check versions or log environment details. Do not infer all provider versions required by a project from a single output line; also inspect the configuration and lock file.

### 4.1. Terraform Version Constraints in Configuration

The **terraform** block can specify a minimum version or supported version range:

~~~hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"
}
~~~

If the running CLI does not satisfy the constraint, Terraform reports an error on commands that read configuration. Use the project-supported version before running plan/apply.

### 4.2. Distinguishing CLI Version from Provider Version

- **Terraform CLI version** is the version of the Terraform Core executable.
- **Provider version** is the version of the plugin interacting with platforms like AWS, Azure, or Google Cloud.
- **Provider source** identifies where the plugin is distributed from, such as **hashicorp/aws**.
- **Version constraint** in configuration describes which provider versions are allowed.

The two version types are managed independently. Upgrading the Terraform CLI does not automatically upgrade providers, and vice versa.

## 5. Inspecting Providers Required by Configuration

Command:

~~~bash
terraform providers
~~~

This command displays providers required by the configuration and state, and indicates which module declares each requirement. Output typically looks like:

~~~text
Providers required by configuration:
.
+-- provider[registry.terraform.io/hashicorp/aws] ~> 5.0

Providers required by state:
    provider[registry.terraform.io/hashicorp/aws]
~~~

The example shows that the root module requires the AWS provider with constraint **~> 5.0**, and state currently holds resources managed by that provider.

This command helps detect situations such as:

- A child module requires a provider that the root module has not declared or passed properly.
- State still references a provider no longer used in the current configuration.
- A provider source differs from the expected source.
- The configuration has multiple providers or aliases needing review.

### 5.1. Inspecting Provider Requirements in Source Code

Provider sources and version constraints are declared in the **required_providers** block:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    random = {
      source  = "hashicorp/random"
      version = ">= 3.6.0, < 4.0.0"
    }
  }
}
~~~

**~> 5.0** allows compatible versions in the 5.x line under Terraform's pessimistic constraint rules. Specific constraints should be chosen based on compatibility and the project's upgrade policy.

A child module can declare its own provider requirements. The root module is responsible for supplying the required provider configurations, especially when modules use aliases or multiple accounts/regions.

### 5.2. Inspecting Provider Schemas

To view the schema published by installed providers to Terraform, run:

~~~bash
terraform providers schema -json
~~~

This command outputs provider schemas in JSON, including supported resource types, data sources, and attribute/nested block structures. Output can be very large; usually filter by provider or resource type using an external JSON tool when actually needed.

Schemas are helpful when verifying:

- Whether a resource type exists in the installed provider version.
- Whether an argument is required, optional, or read-only.
- Which nested blocks a resource has.
- Data types of arguments and outputs.
- Which query or returned attributes a data source supports.

Schema output is not complete documentation of a resource's operational behavior. Combine it with version-matched provider documentation to understand replacement rules, API limits, and migration notes.

## 6. Inspecting and Managing the Provider Lock File

The **.terraform.lock.hcl** file records provider version selections and checksums so initializations can install the same verified set of plugins.

After running **terraform init**, check the lock file in the repository. Commit this file alongside Terraform configuration so developer machines and pipelines use identical provider selections.

### 6.1. Initializing with an Existing Lock File

~~~bash
terraform init
~~~

If the lock file contains a selection matching constraints, Terraform uses that selection and verifies checksums. If the lock file is missing or needs updating due to configuration changes, Terraform may propose or record new selections during init.

In CI, if you want to enforce that the lock file is not modified automatically, run:

~~~bash
terraform init -lockfile=readonly
~~~

This option instructs Terraform to use the existing lock file and fail if any change to its contents is needed. It is useful for detecting when a repository has not updated its provider lock before running a pipeline.

### 6.2. Controlled Provider Upgrades

When intentionally looking for the latest provider version satisfying constraints, run:

~~~bash
terraform init -upgrade
~~~

This command may update provider selections in the lock file. Afterward, review changes to **.terraform.lock.hcl**, read changelogs/provider documentation, and run necessary checks before applying infrastructure.

Do not use **-upgrade** as a default step in every deployment pipeline. If every run picks up newer versions within bounds, results can change over time even when source code has not changed.

### 6.3. Adding Checksums for Other Platforms

When a team uses multiple operating systems or architectures, you can populate lock file checksums for supported platforms with:

~~~bash
terraform providers lock -platform=linux_amd64 -platform=windows_amd64
~~~

This command queries provider checksums for the specified platforms and updates the lock file. Only add platforms genuinely needed by developer machines or organization runners; review the diff before committing.

## 7. Inspecting the Active Workspace

Workspaces allow a single Terraform configuration and backend to manage multiple independent states. Each workspace has its own state, even though workspaces typically share the same configuration structure in the directory.

View the active workspace:

~~~bash
terraform workspace show
~~~

This returns the name of the currently selected workspace. This is an essential check before plan/apply, especially when one root module serves **dev**, **staging**, and **prod**.

List available workspaces:

~~~bash
terraform workspace list
~~~

Example output:

~~~text
  default
* dev
  staging
  production
~~~

The **\*** marks the active workspace. Always confirm the workspace before running commands that can change infrastructure.

### 7.1. Creating a New Workspace

Create a workspace named **staging**:

~~~bash
terraform workspace new staging
~~~

Terraform creates a dedicated state for the new workspace and switches to it. If the workspace already exists, the command fails; use **workspace list** to check first.

### 7.2. Switching Workspaces

~~~bash
terraform workspace select production
~~~

This switches to an existing workspace. After switching, state-reading and planning commands operate against the **production** state in the current backend.

A safe sequence of checks can be run consecutively:

~~~bash
terraform workspace show
terraform workspace list
terraform workspace select staging
terraform workspace show
~~~

The last command confirms the workspace after switching. Before plan/apply, continue verifying the cloud account, region, and corresponding input variables.

### 7.3. Deleting a Workspace

Remove a workspace that is no longer needed with:

~~~bash
terraform workspace delete staging
~~~

You cannot delete the currently selected workspace. Terraform also protects workspaces that still contain resources in state; before deleting, verify that resources have been handled and the state is no longer needed. Do not force deletion just to bypass this protection.

Deleting a workspace deletes the state stored for that workspace. It does not mean Terraform destroyed the cloud objects; resources may still exist externally and must be handled under an appropriate lifecycle process.

## 8. Are Workspaces a Security Boundary?

Workspaces separate state, but they do not create a complete security boundary on their own. Workspaces in the same configuration typically share:

- Source code and module structure.
- Provider configuration, unless configuration varies by workspace.
- Users with permission to operate in the directory and backend.
- Cloud access policies and identities if not separated explicitly.

If **dev** and **production** require different permissions, credentials, backends, or independent approval workflows, design boundaries using separate backends, cloud accounts, roles, repositories, or root modules. Do not rely on workspace names to protect production environments.

You can use **terraform.workspace** in expressions to select certain values per workspace:

~~~hcl
locals {
  environment = terraform.workspace

  instance_type = terraform.workspace == "production" ? "t3.large" : "t3.micro"
}
~~~

This is convenient when environments share the same architecture and only differ in a few parameters. However, never let workspaces become the sole mechanism controlling permissions or protecting data.

## 9. Combining Output, Provider, and Workspace Checks

When onboarding onto a root module or preparing a deployment, you can run a sequence of checks like:

~~~bash
terraform version
terraform workspace show
terraform workspace list
terraform providers
terraform output
terraform state list
terraform plan
~~~

Purpose of each step:

1. **version** confirms the running CLI.
2. **workspace show/list** confirms the state context.
3. **providers** checks provider requirements and state-referenced providers.
4. **output** reads stored root module results.
5. **state list** lists tracked resource addresses.
6. **plan** compares configuration with state and refreshed provider data to preview changes.

This is a suggested inspection sequence, not a mandatory command chain for every situation. Run only the commands relevant to your goal. For instance, when you just need an existing endpoint, **terraform output application_endpoint** may be enough.

### 9.1. Example Before a Production Deployment

Suppose an operations team is preparing a change to production. Before applying, check the workspace and providers:

~~~bash
terraform workspace show
terraform providers
terraform version
terraform plan -out=tfplan
~~~

Reviewers should confirm:

- The workspace is **production**.
- Terraform CLI and provider versions are within project-supported ranges.
- Provider sources and lock file match the repository.
- The plan contains only requested changes.
- No critical resources are unexpectedly replaced or deleted.
- The plan file is stored in a location with proper access controls.

After review and organizational approval, apply the saved plan:

~~~bash
terraform apply tfplan
~~~

Do not generate a new plan between review and apply when the goal is applying the exact approved plan. If configuration, state, or deployment conditions change, create and review a new plan.

After apply, read needed outputs:

~~~bash
terraform output application_endpoint
~~~

Only pass non-sensitive outputs to subsequent steps. If a secret must be checked, use a controlled channel and avoid printing values to logs.

## 10. Choosing the Right Command for the Question

The following table helps quickly select the appropriate command:

| Question | Command | Result |
|---|---|---|
| What version is the Terraform CLI? | **terraform version** | CLI version and installed provider info |
| Which providers does the configuration require? | **terraform providers** | Provider sources and requirements from configuration/state |
| Which resource/data source types does a provider support? | **terraform providers schema -json** | Provider schema in JSON |
| Is the lock file kept unchanged? | **terraform init -lockfile=readonly** | Initializes without modifying the lock file |
| Need to upgrade providers within constraints? | **terraform init -upgrade** | Finds newer provider selections and updates the lock file |
| What are the current root outputs? | **terraform output** | Root outputs with sensitive values redacted |
| Need to read a single output? | **terraform output NAME** | One specific output |
| Need a raw string? | **terraform output -raw NAME** | Unformatted primitive value, may expose sensitive data |
| Need outputs as JSON? | **terraform output -json** | Output values and metadata, may expose sensitive data |
| Which resources are in state? | **terraform state list** | List of resource addresses |
| What attributes does a resource have in state? | **terraform state show ADDRESS** | Detailed state attributes of the resource |
| Which workspace is selected? | **terraform workspace show** | Current workspace name |
| Which workspaces exist? | **terraform workspace list** | List of workspaces and active marker |
| Need to switch workspaces? | **terraform workspace select NAME** | Selects an existing workspace |
| Need to create a workspace? | **terraform workspace new NAME** | Creates and switches to a new workspace |
| Need to view state or a plan? | **terraform show [PLANFILE]** | Human-readable state or plan |

You do not need to run every command in the table for every task. Start from your specific question and choose the least-privileged command returning the minimum data required to answer it.

## 11. Common Mistakes When Inspecting with the CLI

### Reading Outputs from the Wrong Workspace

**terraform output** reads from the current workspace. If you switched workspaces earlier or ran in the wrong directory, values may belong to a different environment. Check **terraform workspace show** before reading outputs or plans.

### Confusing Outputs with Latest Configuration Values

Outputs reflect state from the most recent apply. Editing HCL does not update outputs immediately. Use plan to see expected changes and apply through proper workflow to update state.

### Assuming output -json Automatically Redacts Secrets

The **sensitive** metadata flag in JSON does not strip the value. Treat JSON output, `state pull`, and `show -json` as data that may contain secrets.

### Confusing Provider Local Name with Source

A provider's local name in configuration may be an alias; `source` identifies the actual plugin. Inspect **required_providers** and **terraform providers** to confirm the source rather than relying solely on resource type prefixes.

### Upgrading Providers Without Reviewing the Lock File

**terraform init -upgrade** can select newer versions allowed by constraints. Without reviewing the lock file and provider behavioral changes, subsequent plans may differ significantly.

### Assuming Workspaces Isolate Access Permissions

Workspaces primarily isolate state. Cloud permissions and backend read permissions must be designed separately. Use separate accounts, roles, and backends when environments need clear security boundaries.

### Deleting a Workspace While State Still Holds Resources

Deleting a workspace is not a way to destroy infrastructure. Verify state and actual resources before deleting; if resources still exist, handle their lifecycle via the chosen process.

### Running state show and Sharing Full Output

State may contain passwords, tokens, or sensitive attributes. Extract only needed fields and redact sensitive data before sharing.

## 12. Recommended Inspection Workflow

When inspecting a Terraform workspace, follow an appropriate sequence:

1. Verify the root module directory and backend.
2. Run **terraform version** to check the CLI.
3. Run **terraform workspace show** and **terraform workspace list** to verify state context.
4. Run **terraform providers** to inspect provider requirements.
5. Check **.terraform.lock.hcl** if you need to verify locked versions.
6. Use **terraform output** to read stored results; only use **-raw** or **-json** when data exposure risks are understood.
7. Use **terraform state list** or **terraform state show** when inspecting resources.
8. Run **terraform plan** to see differences between configuration and actual state.
9. Review changes before apply and protect saved plan files if created.
10. After apply, read non-sensitive outputs needed for downstream steps.

In CI/CD, use a pinned Terraform version, a committed lock file, explicitly defined workspaces/backends, and restricted access to state and plans. Never let sensitive outputs enter unprotected logs or artifacts.

## 13. Key Takeaways

Use **terraform output** to read root module values stored in state; use **terraform state list/show** to check resource addresses and attributes in state; use **terraform show** to inspect state or plans. Commands exporting raw, JSON, or state data can expose sensitive information even when outputs are marked sensitive.

Use **terraform version** to verify the CLI, **terraform providers** to inspect provider requirements, and **terraform providers schema -json** to inspect installed schemas. Lock files keep provider selections stable; upgrade with **terraform init -upgrade** only intentionally and review the changes.

Use **terraform workspace show/list/select/new/delete** to inspect and manage the active workspace. Always verify the workspace before plan/apply, along with cloud account, region, and access permissions. Workspaces separate state but do not establish a security boundary on their own. By choosing the right command for each question, you can inspect Terraform systematically without leaking data or operating on the wrong environment.