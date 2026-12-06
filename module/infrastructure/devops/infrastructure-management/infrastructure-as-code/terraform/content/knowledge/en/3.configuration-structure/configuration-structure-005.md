# Distinguishing .tf Configuration Files, .tfvars Variable Files, and .tf.json Representations

**Chapter: Configuration Structure**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and the dependency graph. Clear configuration organization helps control changes, protect state, detect drift, test, and integrate with CI/CD. A key foundation of that organization is understanding the distinct roles of three common file groups: **.tf**, **.tfvars**, and **.tf.json**.

These extensions look quite similar, yet they serve different purposes. A **.tf** file contains Terraform configuration written in HCL; a **.tfvars** file supplies values for input variables; and **.tf.json** represents the Terraform configuration itself using JSON syntax. There is also **.tfvars.json**, which is the JSON form of a variable values file. Properly distinguishing these file types helps prevent misplacing declarations, loading the wrong variables, or accidentally committing sensitive data to the source repository.

## 1. The Big Picture

| File type | Main contents | Syntax | Purpose |
|---|---|---|---|
| **.tf** | terraform, provider, variable, locals, resource, data, module, output, and other configuration blocks | Native HCL | Declares configuration and desired infrastructure state |
| **.tfvars** | Assignments of variable names to values | HCL value syntax | Supplies input variables for a Terraform run |
| **.tf.json** | Terraform configuration blocks represented as JSON objects | Terraform JSON syntax | Declares the same kinds of configuration as .tf, often useful when configurations are generated automatically |
| **.tfvars.json** | A JSON object mapping variable names to values | JSON | Supplies input variables in JSON format |

The key point to remember is that both **.tf** and **.tf.json** are configuration files for a module. **.tfvars** and **.tfvars.json** are input value files. The **.json** suffix alone does not indicate purpose: you must check the full extension to distinguish **.tf.json** from **.tfvars.json**.

## 2. .tf configuration files

### 2.1. Role and contents

A **.tf** file uses Terraform's native HCL syntax to describe resources and how Terraform manages them. A module can consist of multiple **.tf** files; Terraform reads configuration files in the same directory and treats them as a single unified module configuration.

For example, a root module directory might be organized by convention as follows:

~~~text
terraform/
├── versions.tf
├── providers.tf
├── variables.tf
├── locals.tf
├── main.tf
├── outputs.tf
└── environments/
    ├── dev.tfvars
    └── prod.tfvars
~~~

Names like **versions.tf**, **providers.tf**, **variables.tf**, **locals.tf**, **main.tf**, and **outputs.tf** are conventions to help readers locate contents faster. Terraform does not require these exact names. Placing resources in main.tf or splitting resources across multiple files by function does not alter the meaning of the configuration. Module boundaries are determined by directories, not by individual **.tf** filenames.

Block types commonly found in **.tf** files:

- **terraform**: specifies Terraform and provider version requirements.
- **provider**: configures connections to platforms, such as deployment region or endpoint.
- **variable**: declares input variables, data types, descriptions, default values, validation, and sensitivity attributes.
- **locals**: defines computed expressions or values for reuse within the module.
- **resource**: declares Terraform resources to create or manage.
- **data**: reads information from existing objects or systems.
- **module**: calls a child module and passes inputs to it.
- **output**: exposes values provided by the module to callers or operators.

### 2.2. HCL configuration example

The example below illustrates part of a root module that creates a log storage bucket:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  description = "AWS region used by this environment"
  type        = string
}

variable "log_bucket_name" {
  description = "Globally unique name for the log bucket"
  type        = string
}

resource "aws_s3_bucket" "logs" {
  bucket = var.log_bucket_name
}

output "log_bucket_arn" {
  value = aws_s3_bucket.logs.arn
}
~~~

In this example, **variable** declares the names and types the module expects; **provider** and **resource** reference those variables using var.<variable_name> expressions. Concrete values can be passed from a **.tfvars** file, environment variables, or CLI flags. Separating declarations from values enables reusing the same configuration across multiple environments.

### 2.3. .tf files in the same directory are combined into one module

Terraform does not treat each **.tf** file as an independent program. Configuration files in the same directory together form a single module. Thus, a resource in main.tf can reference variables in variables.tf, locals in locals.tf, and outputs or other resources in any **.tf** file in the same module.

Filename order does not determine execution order. Terraform builds a dependency graph from references between resources and expressions. For example, if one resource uses an attribute of another resource, Terraform infers the dependency relationship from that reference. You can use **depends_on** when you need to declare a dependency that expressions do not directly express.

A subdirectory is a separate module. **.tf** files in a subdirectory are not automatically merged into the root module. The root module must call the child module via a **module** block and pass input values through the corresponding arguments.

## 3. .tfvars variable files

### 3.1. Role

A **.tfvars** file supplies values for input variables already declared in the module. This file is not where variable blocks, resources, providers, or outputs are declared. It answers the question: "Which input values should this run use?"

For example, given the two variables aws_region and log_bucket_name declared in the configuration, a prod.tfvars file might contain:

~~~hcl
aws_region      = "ap-southeast-1"
log_bucket_name = "acme-prod-application-logs"
~~~

A variable file can also supply composite values:

~~~hcl
instance_count = 3
enable_backup  = true
availability_zones = [
  "ap-southeast-1a",
  "ap-southeast-1b",
]

tags = {
  Environment = "production"
  ManagedBy   = "Terraform"
}
~~~

The names on the left must match input variables accepted by the root module. If the file assigns an undeclared name, Terraform may warn that the value is unused. If a required variable has no value and no default, Terraform must be given a value during plan/apply; in automated environments, supply all inputs explicitly and usually pass **-input=false** to avoid waiting for interactive prompts.

### 3.2. Declaring variables and assigning values are two separate tasks

Variable declarations belong in **.tf** configuration:

~~~hcl
variable "instance_count" {
  description = "Number of application instances"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1
    error_message = "instance_count must be at least 1."
  }
}
~~~

Assigning values for a run belongs in **.tfvars**:

~~~hcl
instance_count = 4
~~~

**type**, **description**, **default**, and **validation** define the variable's contract within the module. The value **4** is merely an input for a specific run or environment. A **.tfvars** file cannot replace variable declarations and should not contain resource or provider blocks.

### 3.3. How does Terraform load .tfvars files?

Terraform follows specific rules when loading variable values:

1. Environment variables matching **TF_VAR_<variable_name>** can provide input values.
2. The **terraform.tfvars** file, if present, is automatically loaded.
3. The **terraform.tfvars.json** file, if present, is also automatically loaded.
4. **\*.auto.tfvars** and **\*.auto.tfvars.json** files are automatically loaded in lexical filename order.
5. **-var** and **-var-file** command-line flags are applied after the sources above; if a variable is assigned multiple times, the value from the higher-precedence source is used. When multiple CLI flags are passed, the order of arguments determines the final value.

Custom filenames such as **dev.tfvars**, **staging.tfvars**, or **prod.tfvars** are not automatically loaded simply because they have the **.tfvars** extension. You must specify them explicitly:

~~~bash
terraform plan -var-file="environments/prod.tfvars"
terraform apply -var-file="environments/prod.tfvars"
~~~

In CI/CD, pass the exact same variable file or controlled set of values to both the plan step and the corresponding apply step. When using a saved plan, input values are already recorded in the saved plan; pipelines must protect the plan file because it may contain sensitive information.

You can use **TF_VAR_aws_region** to pass a variable via the environment, for example:

~~~bash
TF_VAR_aws_region="ap-southeast-1"
~~~

In PowerShell, the syntax to set an environment variable for the current process is:

~~~powershell
$env:TF_VAR_aws_region = "ap-southeast-1"
~~~

Choose one consistent configuration mechanism for each pipeline. Having the same variable appear across multiple sources with different precedence levels makes it easy for operators to become confused about the actual value Terraform uses.

### 3.4. Variable files apply to the root module

Terraform automatically loads variable files in the root module's working directory. A child module does not automatically look up and load the root module's **.tfvars** files or variable files placed inside its own directory.

If a child module needs region, instance_type, or another value, the root module must explicitly pass the value in the **module** block:

~~~hcl
module "application" {
  source = "./modules/application"

  region        = var.aws_region
  instance_type = var.application_instance_type
}
~~~

This explicit passing keeps the contract between modules easy to read and verify. It also prevents child modules from implicitly depending on a variable file outside the module's own scope.

## 4. .tf.json files

### 4.1. Role and syntax

**.tf.json** is a way to represent Terraform configuration using JSON syntax. It describes configuration blocks such as terraform, provider, variable, resource, module, and output, just like a **.tf** file written in native HCL.

For example, part of the bucket configuration in JSON format:

~~~json
{
  "terraform": {
    "required_providers": {
      "aws": {
        "source": "hashicorp/aws",
        "version": "~> 5.0"
      }
    }
  },
  "provider": {
    "aws": {
      "region": "${var.aws_region}"
    }
  },
  "variable": {
    "aws_region": {
      "type": "string"
    },
    "log_bucket_name": {
      "type": "string"
    }
  },
  "resource": {
    "aws_s3_bucket": {
      "logs": {
        "bucket": "${var.log_bucket_name}"
      }
    }
  },
  "output": {
    "log_bucket_arn": {
      "value": "${aws_s3_bucket.logs.arn}"
    }
  }
}
~~~

Terraform JSON syntax has its own mapping rules to represent block types and block labels. String values in expression positions are interpreted according to Terraform's template rules; expression syntax is used to reference variables or resource attributes, such as the region or ARN values in the example. Therefore, **.tf.json** is not just an arbitrary JSON data file: its contents must conform to Terraform's JSON structure.

### 4.2. When should it be used?

**.tf.json** is useful when configurations are generated by another program, a code-generation system, or an integration pipeline that already works with JSON. Generator tools can emit valid JSON structures without having to concatenate HCL strings manually.

For configurations written and maintained regularly by humans, native HCL is usually easier to read. HCL supports expressions, nested blocks, and comments with formatting closer to configuration intent. JSON requires exact braces, commas, and quotes, does not support standard JSON comments, and can become hard to read with complex expressions.

Terraform can read both **.tf** and **.tf.json** in the same module. Even so, standardize on one primary style within a configuration set for convenient review, formatting, and maintenance. If a generator produces **.tf.json**, verify the output, version-control it appropriately, and run validate/plan steps just as with HCL configurations.

## 5. Distinguishing .tf.json and .tfvars.json

These two extensions are often confused because both end in **.json**, yet their functions differ:

| Criterion | **.tf.json** | **.tfvars.json** |
|---|---|---|
| Purpose | Declares Terraform configuration | Supplies input variable values |
| Contents | resource, provider, variable, output, and other configuration blocks | A JSON object mapping variable names to values |
| Closest equivalent | **.tf** | **.tfvars** |
| How Terraform uses it | Read as part of the module's configuration | Loaded as a source of variable values |
| Can it declare resources? | Yes | No |
| Does it assign input variable values? | Can contain declarations and expressions in configuration; does not replace variable files | Yes, this is its primary function |

Example **.tfvars.json** for the root module above:

~~~json
{
  "aws_region": "ap-southeast-1",
  "log_bucket_name": "acme-prod-application-logs"
}
~~~

This file only supplies two values. It does not declare **aws_s3_bucket**, configure the provider, or define the type of **aws_region**. Those tasks belong in **.tf** or **.tf.json** configuration.

The filename determines how Terraform interprets the contents:

- **main.tf.json**: Terraform configuration in JSON format.
- **production.tfvars.json**: variable values in JSON format; must be loaded with **-var-file** since the name is not in the auto-loaded group.
- **terraform.tfvars.json**: variable values in JSON format and automatically loaded according to default naming rules.

Do not rename a **.tf.json** file to **.tfvars.json** just to "store JSON more cleanly"; changing the extension changes the data format Terraform expects.

## 6. Organizing configurations for multiple environments

A common organization keeps shared infrastructure configuration in the root module while placing environment-specific values in variable files:

~~~text
infra/
├── versions.tf
├── providers.tf
├── variables.tf
├── main.tf
├── outputs.tf
└── environments/
    ├── dev.tfvars
    ├── staging.tfvars
    └── prod.tfvars
~~~

Example dev.tfvars:

~~~hcl
aws_region      = "ap-southeast-1"
log_bucket_name = "acme-dev-application-logs"
instance_count  = 1
~~~

Example prod.tfvars:

~~~hcl
aws_region      = "ap-southeast-1"
log_bucket_name = "acme-prod-application-logs"
instance_count  = 4
~~~

Both environments share the same **.tf** configuration while receiving different input values:

~~~bash
terraform plan -var-file="environments/dev.tfvars"
terraform plan -var-file="environments/prod.tfvars"
~~~

This is one organizational approach, not a mandatory directory layout. Larger systems may use separate root module directories per environment, workspaces, or another variable management approach. Whichever option you choose, make clear which directory is the root module, which value sources are loaded, and who has permission to modify production values.

## 7. Security and managing input values

**.tfvars** and **.tfvars.json** files can contain resource names, deployment regions, machine sizes, network IDs, and even sensitive information. Inspect the actual contents before committing files to Git or sharing them via pipelines.

Practical guidelines:

- Add variable files containing secrets or environment-specific private values to **.gitignore** if policy requires excluding them from the repository.
- You can commit an example file such as **dev.tfvars.example** with dummy values to illustrate structure, but never copy real credentials into examples.
- Prefer secret managers or short-lived credential issuance mechanisms; pass secrets through mechanisms protected by CI/CD.
- Restrict read permissions on environment variables, variable files, pipeline logs, and plan files.
- Protect backend state with encryption, least-privilege access control, state locking, and appropriate versioning.

Setting **sensitive = true** in a variable declaration causes Terraform to mask the value in certain display outputs. This attribute does not automatically encrypt or remove the value from state. Likewise, moving secrets from **.tfvars** to **.tfvars.json** does not make data safer; file format is not a security mechanism.

Avoid passing secrets via **-var** arguments if the command line can be recorded in shell history, logs, or process listings. Choose a secret delivery method suited to your CI/CD platform and backend, and verify where values might appear.

## 8. Verifying configurations and variable values

Each file type plays a distinct role in the verification workflow:

1. **terraform fmt** standardizes the formatting of Terraform configuration files.
2. **terraform init** initializes the working directory and installs required providers and modules.
3. **terraform validate** checks syntax and internal consistency of the configuration after initialization.
4. **terraform plan -var-file="..."** evaluates the configuration with a specific set of input values and reports proposed changes.
5. Review the plan before applying, paying special attention to resource replacements or deletions.

Example verification pass with a production variable file:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan -var-file="environments/prod.tfvars" -out="prod.tfplan"
~~~

Commands must be run in the right root module directory. If using **.tfvars.json**, substitute the corresponding JSON filename for the variable file path. **validate** does not replace checking a plan with real values; only the plan reflects the input values used to compute changes for that environment.

In CI/CD, retain review evidence for plans, control apply permissions, and protect plan artifacts. For configuration changes, inspect updated variable values, providers, and affected resources together. A JSON file parsing successfully only confirms valid JSON syntax; Terraform still validates configuration structure and semantics.

## 9. Common mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Placing variable blocks in **.tfvars** | Confusing variable declaration with value assignment | Move variable blocks to **.tf** or **.tf.json**; keep assignments in the variable file |
| Creating resources in **.tfvars** | Treating an input file as a configuration file | Declare resources in **.tf** or **.tf.json** |
| **prod.tfvars** is not loaded | Custom filenames are not part of the auto-loaded group | Pass **-var-file="prod.tfvars"** |
| Using **.tf.json** but Terraform reports structure errors | Valid JSON that does not conform to Terraform JSON syntax | Check block type mappings, labels, and expressions against Terraform syntax |
| Using **.tfvars.json** to declare resources | Confusing variable JSON with configuration JSON | Place resources in **.tf** or **.tf.json** |
| Variable values are unexpectedly overridden | The same variable appears in multiple sources with different precedence | Check environment variables, auto tfvars, and CLI flags |
| Child module does not receive variables from root's file | Assuming child modules automatically load root variable files | Pass values via arguments in the **module** block |
| Secrets appear in state or logs | Assuming variable files or sensitive automatically protect data | Use a secret manager, protect state, and restrict logs/access permissions |
| Two environments use the wrong values | Selecting the wrong **-var-file** or relying on unclear auto-loading | Specify variable files explicitly in pipelines and review inputs before planning |

## 10. Checklist for choosing the right file type

Before creating or editing a file, determine:

- Am I declaring infrastructure structure or only supplying values for variables?
- If declaring configuration, does the team use HCL in **.tf** or need generated JSON configuration in **.tf.json**?
- If supplying values, does **.tfvars** or **.tfvars.json** fit current tooling and workflows?
- Will Terraform load the file automatically, or does the pipeline need to pass **-var-file**?
- Are variables declared with the right types and necessary validation rules?
- Do child modules receive values through **module** blocks?
- Do the file or plan contain secrets, and is the storage location protected?
- Does the pipeline run validate and plan with the exact value set for the target environment?

## 11. Conclusion

**.tf** and **.tf.json** are two ways to write Terraform configurations; **.tfvars** and **.tfvars.json** are two ways to supply values for input variables. Native HCL is usually more convenient for humans to write and review; JSON configuration is useful when generating code or integrating with JSON-processing tools. Variable files enable reusing the same module across multiple environments by changing inputs in a controlled way.

When organizing modules, keep configuration declarations in **.tf** or **.tf.json**, place environment values in variable files, specify explicitly how pipelines load them, and protect every location where secrets might appear. Clear file structure makes plans easier to review, applies easier to control, and reduces the risk of deploying the wrong configuration between environments.
