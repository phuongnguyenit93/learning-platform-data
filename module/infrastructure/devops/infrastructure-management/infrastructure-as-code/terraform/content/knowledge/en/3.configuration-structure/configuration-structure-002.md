# Organizing .tf Files and Understanding How Terraform Loads Configurations in a Directory

Terraform lets you split infrastructure configurations into multiple files so operators can easily locate, read, and review them. However, this file splitting follows clear rules: **configuration files in the same working directory are combined by Terraform into a single module**, whereas subdirectories are separate modules and are only used when explicitly referenced.

Understanding how Terraform selects a directory, recognizes files, and merges blocks helps prevent duplicate declaration errors, avoid placing configurations in directories that are not loaded, and establish a solid foundation for organizing providers, resources, modules, variables, and outputs in a maintainable infrastructure project.

## 1. Working directory and root module

A **module** is a collection of Terraform configuration files processed together. When you run a Terraform command, the selected configuration directory becomes the module for that run. In the common case, the terminal's current directory is where Terraform looks for the root module configuration.

For example, a project might be organized as follows:

```text
terraform-project/
├── versions.tf
├── providers.tf
├── variables.tf
├── locals.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars
├── .terraform.lock.hcl
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

If you run `terraform plan` inside `terraform-project/`, Terraform loads the root module configuration from the matching files located directly in that directory. It does not automatically descend into `modules/network/` to merge those files into the root module.

To use the network module, the root module must declare a module call, for example:

```hcl
module "network" {
  source = "./modules/network"

  name       = var.project_name
  cidr_block = var.network_cidr
}
```

When evaluating the module call, Terraform loads the configuration in the directory specified by `source` as a separate child module. The child module has its own scope for variables, resources, and outputs; the root module passes inputs via the module call arguments and receives results through outputs.

You can select a different working directory using the global `-chdir` option:

```bash
terraform -chdir=./environments/dev init
terraform -chdir=./environments/dev plan
```

Here `environments/dev/` is the root module for those commands. Therefore, before running any command, you should verify which directory is selected and which state/backend is associated with that module.

## 2. Which files does Terraform recognize?

Within a module directory, Terraform automatically loads configuration files with the following extensions:

- `.tf`: configuration written in HCL syntax.
- `.tf.json`: configuration written in JSON format corresponding to the Terraform configuration model.

For example, `main.tf`, `network.tf`, `variables.tf`, and `outputs.tf` in the same directory are all treated as parts of the same module. Filenames do not determine the order in which Terraform creates resources. `.tf` files are not executed sequentially line by line; Terraform merges and evaluates the declarations as one unified configuration.

Files such as `README.md`, `notes.txt`, `diagram.png`, or script files are not Terraform configuration files and are not merged into the module simply because they reside in the same directory. A `.tfvars` file also serves a distinct role: it supplies values for input variables and does not declare resources, providers, or module calls.

Terraform can use both HCL and JSON within the same module, but a project should generally standardize on one primary style for readability and reviewability. HCL is the common choice because it expresses nested structures and expressions clearly.

## 3. How are .tf files in the same directory combined?

Terraform processes `.tf` and `.tf.json` files in the same directory as parts of a single module. For example, the declarations below can be split across multiple files while still belonging to the same root module:

**`versions.tf`** — Terraform and provider version requirements:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

**`providers.tf`** — provider configuration:

```hcl
provider "aws" {
  region = var.aws_region
}
```

**`variables.tf`** — input variable declarations:

```hcl
variable "aws_region" {
  description = "AWS region where resources are deployed"
  type        = string
  default     = "ap-southeast-1"
}

variable "project_name" {
  description = "Short name of the project"
  type        = string
}
```

**`main.tf`** — primary resource declarations:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"

  tags = {
    Name = "${var.project_name}-vpc"
  }
}
```

**`outputs.tf`** — exposes results needed from the module:

```hcl
output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.main.id
}
```

Terraform evaluates `aws_vpc.main` even though the resource is declared in `main.tf` and the output is in `outputs.tf`. The output can reference the resource because both belong to the same module. Similarly, the provider in `providers.tf` can use the variable declared in `variables.tf`.

File order does not create dependency order. Terraform builds a dependency graph from references between blocks. For example, the expression `aws_vpc.main.id` creates a dependency relationship between the output and the resource. When you need to express a dependency without a direct data reference, you can use `depends_on` in locations where Terraform supports it.

## 4. Filenames are organizational conventions, not mandatory syntax

Terraform does not require files named `main.tf`, `variables.tf`, or `outputs.tf`. These names are common conventions that help readers locate the right type of declaration.

| Common filename | Typical contents |
| --- | --- |
| `versions.tf` | `terraform` block, Terraform version, and provider requirements |
| `providers.tf` | Provider configurations and provider aliases |
| `variables.tf` | Input variable declarations |
| `locals.tf` | Local values reused within the module |
| `main.tf` | Primary resources and module calls |
| `network.tf`, `compute.tf`, `storage.tf` | Resources grouped by functional domain |
| `data.tf` | Data sources used to read information from platforms or other modules |
| `outputs.tf` | Module outputs |

For small modules, a single `main.tf` file may be clear enough. As the number of resources grows, you can split files by resource type or business domain. The goal is to help reviewers understand the scope of changes and relationships between components, not to hit a fixed file count.

Avoid splitting every single resource into its own file if doing so makes searching and reviewing harder. Conversely, an overly long file containing many loosely related components also increases maintenance cost. Choose file boundaries that allow the team to understand and update configurations consistently.

## 5. Declaration names and scopes must be unique within a module

Because multiple files are merged into one module, declarations of the same type must have distinct addresses or names. For example, two files in the same directory cannot both declare two resources with the same type and local name:

```hcl
# main.tf
resource "aws_s3_bucket" "logs" {
  bucket = "example-project-logs"
}
```

```hcl
# storage.tf
resource "aws_s3_bucket" "logs" {
  bucket = "example-project-archive"
}
```

Both blocks create the address `aws_s3_bucket.logs` within one module, causing a duplicate declaration error. If you need two buckets, use different local names:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "example-project-logs"
}

resource "aws_s3_bucket" "archive" {
  bucket = "example-project-archive"
}
```

Splitting blocks across different files does not create a new namespace. A separate namespace only exists when declarations are placed in another module, such as a child module called with `module "network"`.

## 6. Distinguishing .tf configuration files and .tfvars value files

A `.tf` file declares the module structure: resources, data sources, providers, variables, locals, outputs, and module calls. A `.tfvars` file assigns values to input variables already declared in the configuration.

For example, `variables.tf` declares:

```hcl
variable "project_name" {
  type = string
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}
```

Meanwhile, `terraform.tfvars` can supply:

```hcl
project_name = "payments-dev"
aws_region   = "ap-southeast-1"
```

Terraform automatically loads value files according to these common rules:

- `terraform.tfvars` and `terraform.tfvars.json` are automatically loaded if present.
- Files ending in `.auto.tfvars` or `.auto.tfvars.json` are also automatically loaded; if multiple files exist, Terraform processes them in lexical order of their filenames.
- Another file can be specified with `-var-file=filename.tfvars` when running commands that support input variables.
- Values can be passed directly via `-var`, or using environment variables following the `TF_VAR_<variable_name>` convention.

When multiple sources assign the same variable, Terraform's precedence rules determine the final value. In increasing order of precedence: the `default` value in the variable declaration, `TF_VAR_...` environment variables, `terraform.tfvars`/`terraform.tfvars.json`, `*.auto.tfvars`/`*.auto.tfvars.json` files, and then `-var` and `-var-file` command-line flags. When multiple auto files or multiple CLI arguments are used, the last value processed takes higher precedence. When debugging an unexpected value, inspect all input sources and this precedence order.

`.tfvars` files do not declare variables themselves. If you assign a name without a corresponding input variable, Terraform will warn about a value for an undeclared variable. Therefore, declare variables in `.tf` first, then assign values in `.tfvars`. Values in a root module's variable files do not automatically become values for child modules; the root module must pass them via arguments in the module call.

Variable files can contain sensitive information. Use environment variables or an appropriate secrets store for confidential data, restrict read permissions, and avoid committing files containing passwords, tokens, or keys to the source repository. `.gitignore` can be used to exclude local variable files from Git; the team should still provide a secret-free example file such as `terraform.tfvars.example` to document the required inputs.

## 7. Common auxiliary files and directories

Not every file appearing in a project directory is part of the module configuration.

| File or directory | Role | How to manage |
| --- | --- | --- |
| `.terraform/` | Local working data, backend metadata, and downloaded providers/modules | Usually not committed; can be recreated with `terraform init` |
| `.terraform.lock.hcl` | Records selected provider versions and associated checksums | Usually should be committed so initializations have consistent provider selections |
| `terraform.tfstate` | State when using the default local backend | May contain sensitive data; protect and back up, never commit publicly |
| `terraform.tfstate.backup` | Local state backup created during certain operations | Protect like the primary state |
| `*.tfplan` or `tfplan` | Saved plan for review and apply | May contain sensitive data; restrict access permissions and retention time |
| `*.tfvars` | Environment-specific input values | Manage carefully, do not put secrets into Git |
| `README.md` | Usage guide for the module or project | Documentation for humans, not Terraform configuration |

Although `.terraform.lock.hcl` contains `.hcl` in its name, it is a dependency lock file managed by Terraform, not a place to write resources or variables. Similarly, state and plan files are operational lifecycle data; they do not replace source HCL files.

## 8. Organizing root modules and child modules by environment

A project can choose among several directory layouts. For example, each environment has its own root module and calls shared modules:

```text
infrastructure/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── application/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── environments/
    ├── dev/
    │   ├── versions.tf
    │   ├── providers.tf
    │   ├── main.tf
    │   └── dev.tfvars
    └── prod/
        ├── versions.tf
        ├── providers.tf
        ├── main.tf
        └── prod.tfvars
```

In this example, `environments/dev/` and `environments/prod/` are two separate root modules. Each directory can have its own backend, workspace, inputs, and state according to the deployment design. The directories under `modules/` are child modules called via `source`; they do not automatically become root modules just because they sit in the same repository.

Example `environments/dev/main.tf`:

```hcl
module "network" {
  source = "../../modules/network"

  name       = "payments-dev"
  cidr_block = "10.30.0.0/16"
}

module "application" {
  source = "../../modules/application"

  environment = "dev"
  network_id  = module.network.vpc_id
}
```

The reference `module.network.vpc_id` helps Terraform determine the dependency between the application module and the network module. Terraform can build a graph to create the network before creating application components that need that network's ID.

Separating environments into distinct root modules clarifies state boundaries and deployment permissions, though shared modules and input passing must also be standardized. Avoid copying entire configurations between environments when you can reuse modules and only change input values intentionally.

## 9. Verifying how Terraform loads configurations

You can use the following workflow to verify a configuration directory:

```bash
# Select the right root module directory
terraform -chdir=./environments/dev init

# Format HCL files in the working module
terraform -chdir=./environments/dev fmt -check

# Validate the configuration after initializing dependencies
terraform -chdir=./environments/dev validate

# Preview the plan with a specific variable file
terraform -chdir=./environments/dev plan -var-file=dev.tfvars
```

`terraform fmt` consistently formats configuration files. `terraform validate` checks syntax and internal consistency of the configuration; this command typically requires the directory to be initialized with `terraform init`. `terraform plan` evaluates the configuration in the selected root module along with any called child modules, inputs, and corresponding state information.

If a resource is placed in a subdirectory but does not appear in the plan, check whether that directory is called via a module block. If a variable receives an unexpected value, inspect `.tfvars` files, environment variables, and command-line flags. If Terraform reports a duplicate declaration, search for blocks with the same address across all `.tf` and `.tf.json` files in the module, as the error can span two different files.

## 10. Common misconceptions

**"Terraform only reads `main.tf`."** Incorrect. Terraform loads `.tf` and `.tf.json` files in the module directory; `main.tf` is just a naming convention.

**"`.tf` files are executed in alphabetical filename order."** Incorrect. Files are combined into one module and Terraform builds dependency relationships from references between blocks.

**"Terraform automatically loads every subdirectory."** Incorrect. A subdirectory is a separate module and must be referenced via a module call or selected directly as the root module directory for a run.

**"`terraform.tfvars` is where resources are declared."** Incorrect. This file assigns values to input variables; resource and variable declarations belong in `.tf` or `.tf.json` configuration files.

**"Putting two resources in two different files lets them share the same name."** Incorrect. Files in the same module share the module's namespace; resources with the same type and local name still collide in address.

## 11. Self-check questions

1. In a directory containing `main.tf`, `network.tf`, `variables.tf`, and `outputs.tf`, does Terraform treat them as one module or multiple modules? Why?
2. If you place a resource in `modules/network/main.tf`, what must be present in the root module for Terraform to use that resource?
3. Does the name `main.tf` carry special meaning for Terraform or is it merely a convention? Are configuration files processed in filename order or by dependency graph?
4. Distinguish the purposes of `variables.tf` and `terraform.tfvars`.
5. When the same variable is assigned in `terraform.tfvars`, `dev.auto.tfvars`, and via the `-var` flag, which source has the highest precedence?
6. Why should state files, plan files, or variable files containing secrets not be committed to a public repository?
7. If Terraform reports two resources with the same address even though they are in two different files, what should you check?

Once you can answer these questions, you can select the right root module, organize `.tf` files using maintainable conventions, understand the boundary between parent and child modules, and diagnose common errors related to how Terraform loads configurations.
