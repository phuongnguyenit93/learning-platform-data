# Running init, fmt, validate, plan, and apply for the First Time

Terraform provides a repeatable workflow to turn HCL configurations into infrastructure changes. On the first run, operators must initialize the working directory, standardize and validate the configuration, preview the plan, and only then execute it. The five commands **init**, **fmt**, **validate**, **plan**, and **apply** handle distinct roles in this workflow.

This lesson guides you through preparing a small Terraform project, running each of those commands in sequence, and reading the output to understand what Terraform will do. The example uses the AWS provider and creates an S3 bucket with a unique name. Creating a bucket is a real operation on an AWS account; use a sandbox account, check costs and permissions before applying, and delete the practice resources when finished.

## 1. Preparing the working environment

Before running Terraform, prepare three components: Terraform CLI, the project configuration, and credentials for the target platform.

### 1.1. Installing and verifying Terraform CLI

Terraform CLI is the command-line program used to initialize a project, validate configurations, plan changes, and execute deployments. You can install Terraform following the official guide appropriate for your machine's operating system and software management method.

After installing, open a new terminal and check:

~~~bash
terraform -version
~~~

The output should display the installed Terraform version. If the terminal reports the command is not found, re-check the installation and the PATH environment variable, then open a new terminal.

A project configuration can declare a minimum Terraform version using the **terraform** block. This constraint lets the project specify the CLI version required by the configuration:

~~~hcl
terraform {
  required_version = ">= 1.5.0"
}
~~~

A version constraint does not install Terraform itself. It tells Terraform to refuse to run if the current CLI version does not meet the project's requirement.

### 1.2. Preparing AWS access permissions

The lab example uses the AWS provider, so Terraform needs valid credentials and permissions to operate on S3 buckets. Use an IAM role, IAM Identity Center/SSO, profile, or short-lived identity mechanism appropriate for your environment. Never write access keys, secret keys, session tokens, or passwords directly into HCL files or the repository.

If using the AWS CLI with an SSO-configured profile, you can log in with:

~~~bash
aws sso login --profile dev
~~~

Then set the profile for the current terminal session.

PowerShell:

~~~powershell
$env:AWS_PROFILE = "dev"
~~~

Linux or macOS:

~~~bash
export AWS_PROFILE=dev
~~~

The AWS provider uses the standard AWS SDK credential chain, so it can pick up a profile or role from the configured environment. If your organization uses another authentication mechanism, set it up before running plan.

The practice account must be granted least-privilege permissions sufficient to create, read, tag, and delete the bucket. If permissions are missing or credentials expire, the provider may report an error when Terraform accesses AWS during the plan or apply stage.

### 1.3. Creating the project directory

Each root module should have its own working directory. Create a directory and move into it:

~~~bash
mkdir terraform-first-run
cd terraform-first-run
~~~

Create the **main.tf** configuration file in this directory. Terraform automatically loads files with **.tf** and **.tf.json** extensions in the same working directory; you do not need to specify filenames when running standard commands.

An initial structure may look like this:

~~~text
terraform-first-run/
├── main.tf
└── .gitignore
~~~

During your first run, Terraform will create additional directories and files for initialization, along with state after applying.

## 2. Writing the first HCL configuration

The **main.tf** file below declares two providers: the AWS provider to create the bucket and the Random provider to generate a random suffix for the bucket name. S3 bucket names must be globally unique, so a random suffix helps avoid collisions with buckets in other accounts.

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  description = "AWS region used for the practice exercise"
  type        = string
  default     = "ap-southeast-1"
}

resource "random_id" "suffix" {
  byte_length = 8
}

resource "aws_s3_bucket" "practice" {
  bucket = "tf-first-run-${random_id.suffix.hex}"

  tags = {
    Name        = "terraform-first-run"
    Environment = "learning"
    ManagedBy   = "terraform"
  }
}

output "bucket_name" {
  description = "Name of the created S3 bucket"
  value       = aws_s3_bucket.practice.bucket
}
~~~

Key parts of the configuration:

- The **terraform** block declares the minimum Terraform version and the providers to install.
- **required_providers** specifies the source addresses and version constraints for the AWS and Random providers.
- The **provider "aws"** block selects the region to operate in.
- The **aws_region** variable allows changing the region without directly modifying resource logic.
- The **random_id.suffix** resource generates a stable hex string stored in state.
- The **aws_s3_bucket.practice** resource creates a bucket named from the prefix and random suffix.
- The **bucket_name** output publishes the bucket name after successful creation.

The **~> 5.0** constraint for the AWS provider allows compatible versions in the 5.x branch. The **~> 3.0** constraint applies similarly to the Random provider. Terraform selects versions matching the constraints and records the exact choices in the lock file during init.

This example creates an empty bucket without enabling public access settings. The bucket is still a real AWS resource and may incur charges if data is stored or requests are made. Verify the region, account, and plan before executing.

## 3. Initializing the project with terraform init

The first command to run in the root module directory is:

~~~bash
terraform init
~~~

**terraform init** prepares the working directory so Terraform can execute the configuration. In this project, the command will:

1. Read the configuration to determine required providers.
2. Download the AWS provider and Random provider matching the version constraints.
3. Prepare the working directory for the installed providers.
4. Create or update **.terraform.lock.hcl** to record the selected provider versions and corresponding checksums.
5. Initialize the backend used to store state. If no custom backend is configured, Terraform uses the local backend.

When successful, the terminal typically displays an initialization complete message and lists the installed providers. Exact message wording may vary by Terraform and provider version.

### 3.1. Files and directories created

After init, the project directory typically looks like:

~~~text
terraform-first-run/
├── .terraform/
│   └── providers/
├── .terraform.lock.hcl
├── main.tf
└── .gitignore
~~~

The **.terraform/** directory holds local working data such as installed plugins and backend metadata. There is no need to commit this directory to Git; it can be regenerated with init.

The **.terraform.lock.hcl** file records provider version selections so future init runs and other environments install the exact same locked versions. For Git-tracked projects, commit this lock file. Do not delete or manually edit checksums to work around installation errors.

If you change provider constraints or add a new provider, re-run **terraform init**. Only use the **-upgrade** option when you intentionally want Terraform to look for newer versions within the declared constraints:

~~~bash
terraform init -upgrade
~~~

Do not add **-upgrade** to every routine initialization, because upgrading provider versions can change behavior or infrastructure plans.

### 3.2. When do you need to re-run init?

Re-run **terraform init** in common situations:

- Adding, removing, or changing provider requirements.
- Changing module sources or versions.
- Changing backend configuration.
- Working on a new machine or checking out a repository copy that does not yet have a Terraform working directory.

When a backend is already configured and has changed, Terraform may ask you to choose how to reinitialize. **-reconfigure** is used when you want to reconfigure the backend without migrating the existing state; **-migrate-state** is used when you want to move state to the new backend. Clearly understand the state location and backups before choosing either option.

## 4. Standardizing HCL with terraform fmt

After initialization, run:

~~~bash
terraform fmt
~~~

The **terraform fmt** command automatically formats Terraform configuration files in the current directory according to canonical HCL conventions. It can adjust whitespace, align equals signs, line breaks, and block layout.

To format subdirectories as well, use:

~~~bash
terraform fmt -recursive
~~~

If you only want to check whether files are properly formatted without writing changes, use:

~~~bash
terraform fmt -check -recursive
~~~

When run with **-check**, Terraform returns a non-zero exit code if it finds files that need reformatting. This is the right option in CI to check formatting without modifying files on the runner.

For example, before formatting, a configuration might be written as:

~~~hcl
resource "random_id" "suffix" {
byte_length=8
}
~~~

After running **terraform fmt**, the configuration is aligned as:

~~~hcl
resource "random_id" "suffix" {
  byte_length = 8
}
~~~

Run fmt before committing so team members maintain consistent presentation. Fmt only standardizes appearance; it does not prove the configuration is correct in logic, permissions, or infrastructure impact.

## 5. Validating configuration with terraform validate

Next, run:

~~~bash
terraform validate
~~~

**terraform validate** checks the Terraform configuration for syntax and structural correctness. It can detect:

- HCL syntax errors.
- Invalid configuration blocks or missing required attributes according to the schema.
- References to nonexistent variables, resources, or outputs.
- Data types incompatible with attribute requirements.
- Module or provider declarations inconsistent with the configuration structure.

If the configuration is valid, Terraform displays a message similar to:

~~~text
Success! The configuration is valid.
~~~

Validate requires an initialized environment to have provider and module schemas. Therefore, the usual order is to run **terraform init** before **terraform validate**.

### 5.1. What does validate check and not check?

Validate focuses on configuration validity. It does not create resources, does not replace the plan step, and does not prove that credentials have permission to perform every operation.

For example, a configuration can pass validate yet still fail during plan because:

- Cannot connect to the platform API.
- Credentials have expired or lack permissions.
- A data source query finds no matching object.
- A value is valid in data type but fails a platform business constraint.

Therefore, validate and plan complement each other: validate checks configuration structure, while plan evaluates proposed changes based on state and readable state from the target system.

## 6. Previewing changes with terraform plan

Once init and validate succeed, run:

~~~bash
terraform plan
~~~

**terraform plan** evaluates the configuration and generates a change plan to bring infrastructure to the desired state. Terraform uses the configuration, current state, and data read from providers to determine which resources must be created, updated, replaced, or destroyed.

With a new project that has no state and no existing bucket, the plan proposes creating one **random_id.suffix** resource and one **aws_s3_bucket.practice** resource. In the output, the **+** symbol indicates a resource to be created. Exact output depends on the configuration, providers, and account in use.

Common symbols in the plan output:

| Symbol | Meaning |
|---|---|
| **+** | Create resource |
| **~** | Update resource in-place |
| **-** | Destroy resource |
| **-/+** | Replace resource, typically delete and recreate |
| **<=** | Read data source |

If plan reports **No changes**, Terraform found no changes needed at planning time. This can mean infrastructure already matches the configuration, or the current configuration declares no additional resources to create.

### 6.1. Reading the plan output

Before applying, check:

- **Right account and region:** whether the provider is pointing to the intended environment.
- **Right resources:** whether resource names and types match the objective.
- **Right actions:** which resources will be created, updated, replaced, or destroyed.
- **Important values:** CIDR, region, bucket name, machine size, access permissions, and cost-impacting attributes.
- **Unknown values:** which values are only known after apply and whether they affect the deployment decision.

If the plan contains unexpected deletions or replacements, stop to inspect the configuration, state, and input data. Do not apply simply because the plan command completed without errors.

### 6.2. Saving the plan to a file

In workflows with review or CI/CD, you can save the plan to a file:

~~~bash
terraform plan -out=tfplan
~~~

The **tfplan** file contains the plan generated at the time the command ran. You can inspect its contents again with:

~~~bash
terraform show tfplan
~~~

A saved plan ensures the apply step executes the exact reviewed plan rather than computing a new one. However, a plan file may contain sensitive data or important input values. Never commit plan files to a repository, and only store and transmit them through channels with appropriate access controls.

A saved plan can also become inapplicable if state changes after the plan was created. When Terraform reports the plan is stale, generate a new plan and review it again.

## 7. Executing the plan with terraform apply

After reviewing the plan and confirming the right environment, run:

~~~bash
terraform apply
~~~

Terraform generates a new plan or displays the plan to execute, then asks for confirmation. For resource creation, the terminal typically displays a confirmation prompt like:

~~~text
Do you want to perform these actions?
  Terraform will perform the actions described above.
  Only 'yes' will be accepted to approve.

  Enter a value:
~~~

Enter **yes** only after the plan has been reviewed and matches your intent. If you do not want to execute it, enter another value or press Ctrl+C to cancel.

When apply succeeds:

1. Terraform Core orchestrates operations according to the dependency graph.
2. Providers call platform APIs to create or update resources.
3. Terraform receives the results and updates state.
4. Outputs are displayed at the end of the run.

In this example, the **bucket_name** output displays the name of the created bucket. You can query it again with:

~~~bash
terraform output
terraform output -raw bucket_name
~~~

### 7.1. Applying a saved plan

If you previously ran **terraform plan -out=tfplan** and reviewed that file, execute it with:

~~~bash
terraform apply tfplan
~~~

When passing a saved plan file, Terraform applies the exact plan in the file without prompting interactively for confirmation again. Therefore, review and approval must happen before this command. The plan file must be protected as an artifact that may contain sensitive information.

### 7.2. Why not use auto-approve by default?

The **-auto-approve** option skips interactive confirmation:

~~~bash
terraform apply -auto-approve
~~~

This option can be suitable in pipelines that already have separate review, approval, and permission controls. On your first run or when running manually, keep the confirmation step so the operator reviews the plan before modifying infrastructure.

## 8. Tracking state and cleaning up practice resources

For configurations that do not declare a remote backend, Terraform uses the local backend and stores state in **terraform.tfstate** in the working directory. State records the mapping between resource addresses in the configuration and real objects, along with data needed for subsequent plan/apply runs.

You can inspect resources currently managed by state with:

~~~bash
terraform state list
~~~

For this lab, the expected list contains:

~~~text
aws_s3_bucket.practice
random_id.suffix
~~~

Names and addresses may differ if the configuration was modified.

State may contain sensitive information, even when an output is marked sensitive. Therefore:

- Do not commit **terraform.tfstate** or state backup files.
- Do not edit state with a text editor.
- Restrict read access to state and protect backups.
- For teams, use an appropriate remote backend and state locking mechanism if the backend supports it.
- Only one state-writing process should run apply at a time; state locking helps prevent accidental concurrent writes.

After finishing the lesson, delete the created resources with:

~~~bash
terraform destroy
~~~

Terraform displays the destruction plan and asks for confirmation. Confirm only if the current state and directory belong to the practice environment. Once deletion succeeds, Terraform updates state so it no longer tracks the destroyed resources.

The destroy command affects only resources Terraform currently manages in the state of the active root module and backend. Before running it, check the working directory, backend, and destruction plan. Never use a shared environment's state to practice this command.

## 9. Managing files in the repository

A Terraform project should exclude working data and state from Git while retaining configurations and the lock file. You can create a **.gitignore** like this:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
*.tfvars
!*.tfvars.example
~~~

Files typically tracked in Git:

- **.tf** configuration files.
- **.terraform.lock.hcl**.
- Variable example files without secrets, such as **terraform.tfvars.example**.
- Documentation and appropriate configuration tests.

Files typically excluded from Git:

- **.terraform/** directory.
- State and state backup files.
- Saved plan files.
- Variable files that may contain sensitive information.
- Credentials and secrets.

Do not ignore **.terraform.lock.hcl** in .gitignore. The lock file helps machines and pipelines use the same provider version selection, reducing discrepancies caused by installing providers at different times.

## 10. Standard workflow from init to apply

The basic workflow for a root module can be remembered in this order:

~~~mermaid
flowchart TD
    A["Prepare Terraform CLI, credentials, and HCL"] --> B["terraform init"]
    B --> C["terraform fmt"]
    C --> D["terraform validate"]
    D --> E["terraform plan"]
    E --> F{"Plan correct and approved?"}
    F -->|No| G["Fix configuration or input data"]
    G --> C
    F -->|Yes| H["terraform apply"]
    H --> I["Verify outputs and state"]
    I --> J["Monitor drift / next changes"]
~~~

You can use the following commands as a checklist when working in a project directory:

~~~bash
terraform init
terraform fmt -recursive
terraform validate
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
terraform output
terraform state list
~~~

In this workflow, **fmt** can modify configuration files; **validate** checks structure; **plan** forecasts impact; **apply** executes changes and writes state. This sequence catches errors early and establishes a clear review checkpoint before infrastructure is altered.

## 11. Common errors and troubleshooting

### Terraform command not recognized

The terminal reports **terraform** is not found. Check whether Terraform CLI is installed, whether the installation directory is in PATH, and whether the terminal was reopened after updating PATH.

### Init fails to download providers

The error may be caused by lost network connectivity, proxy, DNS, unreachable registry, or a plugin cache issue. Check connectivity and proxy settings first. Do not delete the lock file just to try your luck; the lock file is the project's version-locking data.

### Provider fails to authenticate

Check the active profile, SSO login session, assigned role, and credential expiration. Confirm the provider is targeting the right region and account. Never put access keys in source code to fix authentication errors.

### Validate reports reference or data type errors

Read the error message and file location, checking variable names, resource addresses, outputs, and data types. After fixing, re-run **terraform fmt** and **terraform validate**.

### Plan reports missing permissions or resource not found

Plan requires the provider to read actual state and query data sources. Check read permissions, API access, region, filters, and credentials. Passing validate does not mean the API is reachable or authorized.

### Apply fails midway

Some operations may have succeeded before another failed. Terraform normally updates state according to the results received, so do not delete state or recreate resources manually right away. Run **terraform plan** to see the current state and determine the next step. If intervention is needed, inspect the real objects and state before importing, adjusting the configuration, or performing recovery steps.

### Plan wants to replace or delete a resource unexpectedly

Check changed attributes, how the provider marks attributes requiring replacement, input variables, and state. Do not apply until you understand why. If resources changed outside Terraform, evaluate drift and decide whether to update the configuration or restore infrastructure to the desired state.

## 12. From manual workflow to CI/CD

When bringing Terraform into CI/CD, the workflow can be divided into stages:

1. **Format check:** run **terraform fmt -check -recursive** to detect unformatted files.
2. **Validate:** run **terraform init** and **terraform validate** to validate configuration in the pipeline environment.
3. **Plan:** generate a plan artifact, saving logs and change details for review.
4. **Approval:** require an authorized reviewer to examine the plan, especially for production changes or delete/replace actions.
5. **Apply:** apply only the approved plan, using credentials granted under least-privilege principles.
6. **Record:** store execution logs and results per organizational policy.

Pipelines must protect state and plan artifacts, use a remote backend with appropriate locking, restrict access permissions, and prevent multiple apply jobs from running concurrently against the same state. Never expose long-lived credentials in logs or publicly visible pipeline variables.

These steps form the foundation for a controlled infrastructure deployment workflow. As the project grows, you can add module testing, policy checks, security scanning, drift detection, and per-environment approvals.

## 13. Key takeaways

- **terraform init** prepares the working directory, backend, modules, and providers.
- **terraform fmt** standardizes HCL formatting.
- **terraform validate** checks syntax, structure, and configuration consistency.
- **terraform plan** shows what Terraform intends to change.
- **terraform apply** executes the reviewed plan and updates state.

Treat plan as a checkpoint before every infrastructure change. Carefully read the account, region, resources, and planned actions; only apply when you understand the impact and have permission to proceed. Protect state, the lock file, and plan artifacts properly so future runs remain repeatable and consistent.
