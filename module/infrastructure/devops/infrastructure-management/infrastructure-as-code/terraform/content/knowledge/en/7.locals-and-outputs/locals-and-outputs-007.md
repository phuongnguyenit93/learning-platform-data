# Marking sensitive outputs and controlling where results are recorded

Outputs in Terraform expose values that the root module or a calling module needs after configuration evaluation. Outputs are commonly used to share IDs, ARNs, endpoint addresses, resource names, or connection details between modules and across deployment steps. Some values may contain secrets such as passwords, tokens, or connection strings; therefore, authors must clearly determine which values are permitted to be displayed and where they are permitted to be stored.

Terraform provides the **sensitive** attribute to mark sensitive data in display output. This attribute masks values in certain CLI messages, but it does not encrypt values or automatically remove them from state and plans. For temporary values that must avoid being written to state and plans, Terraform also supports **ephemeral** in permitted contexts. Understanding both mechanisms helps design safe outputs and keep secrets out of logs, artifacts, and shared state.

## 1. What are Terraform outputs used for?

An **output** block exposes an expression evaluated by Terraform. An output typically has a name, a value, a description, and optional metadata such as **sensitive** or **ephemeral**.

Basic syntax:

~~~hcl
output "OUTPUT_NAME" {
  description = "Description of the exposed value"
  value       = EXPRESSION
}
~~~

Example of a root module creating an S3 bucket and exposing its name and ARN:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "example-application-logs"
}

output "bucket_name" {
  description = "Name of the application log bucket"
  value       = aws_s3_bucket.logs.bucket
}

output "bucket_arn" {
  description = "ARN of the application log bucket"
  value       = aws_s3_bucket.logs.arn
}
~~~

After apply succeeds, Terraform displays these outputs and stores root module output values in state. They can be queried again with:

~~~bash
terraform output
terraform output bucket_name
~~~

Outputs let operators or automation systems retrieve deployment results without manually searching state or making separate API calls.

### 1.1. Root module and child module outputs

Any module can declare outputs. However, their usage differs:

- **Child modules** expose values to the module that calls them.
- **Root modules** expose values for operators, the CLI, or external systems to read through Terraform.

Example of a network child module:

~~~hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID of the VPC created by the module"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "List of private subnet IDs"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
~~~

The root module consumes child module outputs via the module call name:

~~~hcl
module "network" {
  source = "./modules/network"
}

output "application_vpc_id" {
  value = module.network.vpc_id
}
~~~

The root module can re-export a value for users or pipelines to read. This is also where you must decide whether the value is sensitive and whether it should be exposed externally at all.

### 1.2. Outputs are not a dedicated secrets store

Outputs are suited for values that need to be published, such as IDs, ARNs, endpoints, or resource names. Passwords, private keys, access tokens, and connection strings containing credentials should be kept in an appropriate secrets management system.

If a consuming system needs a secret, consider direct provisioning from a secrets manager or a temporary delivery flow. Only create outputs for secrets when there is a specific need, readers are restricted, and storage locations are protected.

## 2. Marking sensitive outputs with sensitive

The **sensitive = true** attribute marks an output as containing sensitive data. Terraform masks the value in supported CLI output and displays **(sensitive value)** or an equivalent redacted placeholder.

Example:

~~~hcl
variable "database_password" {
  description = "Database password supplied by the secrets system"
  type        = string
  sensitive   = true
}

output "database_password" {
  description = "Password used to connect to the database"
  value       = var.database_password
  sensitive   = true
}
~~~

During apply, Terraform may display:

~~~text
database_password = <sensitive>
~~~

The real value is still used in expressions and can be passed to components that need it. Marking `sensitive` reduces accidental display in the CLI, but does not replace protecting state, plans, or access permissions.

### 2.1. Sensitivity propagates through expressions

If an expression uses sensitive data, Terraform generally preserves the sensitive marker on the expression result.

Example:

~~~hcl
variable "database_username" {
  type = string
}

variable "database_password" {
  type      = string
  sensitive = true
}

variable "database_endpoint" {
  type = string
}

locals {
  connection_uri = format(
    "postgresql://%s:%s@%s/app",
    var.database_username,
    var.database_password,
    var.database_endpoint
  )
}

output "database_connection_uri" {
  value     = local.connection_uri
  sensitive = true
}
~~~

The **connection_uri** local contains a password, so it must be treated as sensitive. The output sets **sensitive = true** to accurately declare the value's sensitivity.

If an output references sensitive data without declaring **sensitive = true**, Terraform typically raises an error requiring the author to confirm that exposing the value is intentional. Do not suppress the warning merely to make plan or apply pass.

### 2.2. Propagating sensitivity across module layers

When a child module exposes a sensitive output, the calling module must preserve the sensitive metadata if it re-exports that value.

Child module:

~~~hcl
variable "service_token" {
  type      = string
  sensitive = true
}

output "service_token" {
  description = "Token used internally by the service"
  value       = var.service_token
  sensitive   = true
}
~~~

Root module:

~~~hcl
variable "service_token" {
  type      = string
  sensitive = true
}

module "service" {
  source = "./modules/service"

  service_token = var.service_token
}

output "service_token" {
  description = "Service token"
  value       = module.service.service_token
  sensitive   = true
}
~~~

Marking sensitivity on the root output is crucial because that is the boundary exposing the value outside the root module. If operators or external systems do not need the value, do not create a root output just to forward it.

### 2.3. Using nonsensitive() intentionally

The **nonsensitive(value)** function removes the sensitive marker from the passed value. Use this function only when that portion of data is genuinely safe to publish and has been separated from secrets.

For example, if a sensitive object contains both public and secret fields, explicitly extract the public field before exposing it:

~~~hcl
variable "database_settings" {
  type = object({
    endpoint = string
    username = string
    password = string
  })
  sensitive = true
}

output "database_endpoint" {
  description = "Public endpoint of the database"
  value       = nonsensitive(var.database_settings.endpoint)
}
~~~

Use this approach only if the endpoint truly does not require protection under system policy. Do not apply **nonsensitive()** to an entire object or connection string just to strip the sensitive marker. Removing the marker does not erase secrets from state and does not make inherently sensitive data safe.

## 3. Sensitive does not prevent Terraform from storing values

This is the most important point when designing sensitive outputs: **sensitive controls display behavior, not storage**.

When a root output has **sensitive = true**, Terraform can still store the actual value in:

- Local state or remote backend state.
- Plan files saved with **terraform plan -out=...**.
- State backups created by the backend or operational workflows.
- Structured outputs or tools invoked with flags that allow reading sensitive values.

For example, a password output marked sensitive still appears in the state data Terraform needs to manage root outputs. Anyone with permission to read state can access that data depending on permissions and backend storage.

Therefore, protect state like a sensitive data store, even when all outputs appear masked in the terminal.

### 3.1. Local state and remote backends

With a local backend, state typically resides in the **terraform.tfstate** file in the working directory. This file can contain sensitive data and must not be committed to Git.

With a remote backend, state is stored in an external service such as object storage or a Terraform management platform. Configure:

- Encryption at rest and in transit as supported by the backend.
- Least-privilege read/write permissions for users and pipelines.
- State locking if supported by the backend to prevent concurrent writes.
- Versioning or backup mechanisms for recovery during incidents.
- Audit logging to track who accessed or modified state.

Do not grant everyone who only needs to read outputs permission to download the entire state when a safer data interface can be designed. State access is usually much broader than permission to view a single output.

### 3.2. Plan files must also be protected

When running:

~~~bash
terraform plan -out=tfplan
~~~

Terraform creates a plan file that may contain input data and sensitive values required for apply. The **sensitive** attribute does not mean the plan file has stripped those values.

Do not commit plan files to a repository. If plans must be saved for review or passed between CI/CD jobs, use artifacts with access control, short retention, and appropriate encryption. Delete artifacts according to policy after the deployment workflow finishes.

## 4. Controlling commands that can display outputs

Terraform provides commands to read outputs in different formats. Operators need to know which commands mask sensitive values and which can return real values.

| Command | Purpose | Notes for sensitive data |
|---|---|---|
| **terraform output** | Displays root module outputs | Masks outputs marked sensitive |
| **terraform output NAME** | Reads a specific output | Sensitive values are masked in standard output |
| **terraform output -raw NAME** | Returns a simple value such as string or number | Can print sensitive values in plaintext |
| **terraform output -json** | Emits outputs as JSON | Can include sensitive values in plaintext alongside metadata |
| **terraform state pull** | Reads current state | Can return the entire state payload, including secrets |
| **terraform show -json** | Emits state or plan details as JSON | Treat output as sensitive data |

Example:

~~~bash
terraform output
~~~

This command is suitable for checking regular outputs because Terraform masks values marked sensitive.

The following two commands can reveal actual values:

~~~bash
terraform output -raw database_password
terraform output -json
~~~

Run them only in controlled contexts where the calling user or process is authorized to read secrets. Avoid running them in recorded terminals, screen-sharing sessions, public CI logs, or command-history aggregation systems.

### 4.1. Never write sensitive outputs to logs

A common mistake is fetching a sensitive output and printing it for debugging:

~~~bash
terraform output -raw database_password
~~~

If the shell, terminal, or pipeline captures stdout, the password may be written to logs. Likewise, debug commands, intermediate scripts, or data serialization steps can leak values.

Best practices:

- Do not print secrets to stdout or stderr.
- Do not enable shell tracing for sections handling secrets.
- Do not include secrets in artifact names, job names, or error messages.
- Avoid enabling Terraform/provider debug logs in environments containing secrets.
- Do not download state or plan files to personal machines unless necessary.
- Treat CI secret masking as a supporting layer, not the sole security boundary.

CI platform masking may fail to detect encoded, concatenated, or transformed forms of a secret. Controlling where data is written remains the responsibility of pipeline design.

## 5. Designing safe outputs for CI/CD

Pipelines often need results such as resource IDs, endpoints, or ARNs to pass to subsequent steps. These values are usually not secrets, yet still require access control and retention management.

Example of outputs exposing non-sensitive infrastructure details:

~~~hcl
output "application_endpoint" {
  description = "Application endpoint for post-deployment pipeline checks"
  value       = aws_lb.application.dns_name
}

output "application_security_group_id" {
  description = "Security group ID of the application"
  value       = aws_security_group.application.id
}
~~~

Pipelines can read these outputs to run smoke tests or update deployment metadata. Do not bundle private keys, passwords, or tokens alongside those convenience outputs.

A secure CI/CD workflow should clearly separate:

1. **Plan job:** reads configuration, generates a plan, and stores the artifact under access controls.
2. **Review/approval:** displays required changes while keeping secret values out of review UIs.
3. **Apply job:** uses an identity authorized to modify infrastructure to apply the approved plan.
4. **Post-deploy job:** reads only non-sensitive outputs needed for testing or application deployment.
5. **Secret retrieval:** fetches secrets directly from a secrets manager using an appropriately authorized runtime identity.

Do not use root outputs as a channel to transfer passwords from Terraform to every job. If an application needs a password, let the application or runtime retrieve the secret from a secrets manager with its own permissions and lifecycle.

### 5.1. Outputs and terraform_remote_state

The **terraform_remote_state** data source allows one configuration to read outputs from another state:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "organization-terraform-state"
    key    = "network/dev/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

output "network_vpc_id" {
  value = data.terraform_remote_state.network.outputs.vpc_id
}
~~~

This pattern works well for sharing values like VPC IDs or subnet IDs across root modules. Do not expose secrets via remote state outputs for other modules to read. Consumers of remote state usually require access to the underlying state object, which may grant read access to far more data than just the consumed outputs.

When multiple systems need to share sensitive information, an access-controlled secrets manager is usually a better choice than remote state.

## 6. Using ephemeral outputs for values that must not be written to state and plans

Starting in Terraform **1.10.0**, an output block in a child module can declare **ephemeral = true**. Ephemeral outputs are designed for temporary values that should not be persisted in state or plan files.

Example of a child module receiving a temporary token and passing it to another module in a context supporting ephemeral values:

~~~hcl
# modules/temporary-credential/variables.tf
variable "session_token" {
  description = "Temporary session token"
  type        = string
  sensitive   = true
  ephemeral   = true
}

# modules/temporary-credential/outputs.tf
output "session_token" {
  description = "Session token forwarded in memory"
  value       = var.session_token
  sensitive   = true
  ephemeral   = true
}
~~~

There are two distinct attributes in the example:

- **sensitive = true** marks the value as sensitive when displayed.
- **ephemeral = true** instructs Terraform not to write this output value to state and plans.

Ephemeral outputs can only be declared in child modules, not as root module outputs read with **terraform output**. Ephemeral values can also only be used in contexts where Terraform permits ephemeral values, such as forwarding to an ephemeral input of another module or passing to supported write-only arguments.

### 6.1. How do sensitive and ephemeral differ?

| Criterion | sensitive | ephemeral |
|---|---|---|
| Purpose | Masks values in supported display outputs | Prevents storing values in state and plans |
| Value can exist in state | Yes | No for ephemeral values |
| Readable via root output | Yes, if exposed and authorized | Cannot declare an ephemeral root output |
| Minimum version | Widely supported in Terraform | Terraform 1.10.0 |
| Use case | Passwords that must remain in state to manage resources | Session tokens, temporary data that must not be persisted |

The two attributes can be combined. However, `ephemeral` does not replace a secrets manager or runtime access controls. Values still require protection during their lifetime and in the components that receive them.

If a provider or resource does not yet support the required ephemeral context, you cannot arbitrarily turn a regular value into an ephemeral one to avoid state storage. Verify support in Terraform, the provider, and the consumer location.

## 7. Reviewing outputs before publishing

Outputs are a public interface of a root or child module. Before adding a new output, consider these questions:

- Is this value genuinely needed by a calling module, operator, or pipeline?
- Does the value contain passwords, tokens, private keys, or secret connection details?
- If it must be exposed, is the output marked **sensitive**?
- Will the value be stored in state or plans?
- Who has permission to read state and plan artifacts?
- Can the value be fetched directly from a secrets manager instead of an output?
- Can an ephemeral output be used if the value is temporary and all contexts support it?
- Could the pipeline write the value to stdout, stderr, logs, or artifacts?

A well-designed output has a clear name and description, exposes only necessary values, carries accurate sensitivity metadata, and has appropriate storage controls.

### 7.1. Example review of an output set

Suppose a module deploys a database and an application. The following outputs are classified by sensitivity level:

~~~hcl
output "database_endpoint" {
  description = "Database endpoint address"
  value       = aws_db_instance.main.address
}

output "database_port" {
  description = "Database connection port"
  value       = aws_db_instance.main.port
}

output "database_password" {
  description = "Database password"
  value       = var.database_password
  sensitive   = true
}
~~~

Endpoint and port can be exposed to pipelines or application modules if system policy allows. The password is marked sensitive, yet you should still evaluate whether this root output is needed at all. If not, remove the password output and let the application fetch the secret directly from the secrets management system.

## 8. Common mistakes

### Assuming sensitive encrypts the value

**sensitive = true** only controls how Terraform displays values in supported outputs. State and plans can still contain the actual value. Protecting backends, artifacts, and data read permissions is a separate requirement.

### Using -raw or -json and saving to logs

These formats can return sensitive values in plaintext. Do not send results to logs or public artifacts; use them only in authorized processes with appropriate data handling.

### Re-exporting a child module output while forgetting sensitive

If a child module output is sensitive, any forwarding root output must also be marked sensitive. If the value is not needed outside the root module, do not create a forwarding output.

### Using nonsensitive() to bypass warnings

Stripping the sensitive marker does not change the underlying secret content. Use it only when the value is genuinely safe to publish and there is a clear reason.

### Putting secrets into remote state

Remote state is a state-sharing mechanism, not a dedicated secrets store. Exposing secrets in root outputs can broaden the scope of users or systems able to read that data.

### Confusing ephemeral with sensitive

`sensitive` masks display; `ephemeral` prevents persisting values in state and plans in supported contexts. Choose the right mechanism based on storage requirements and data lifecycle.

### Enabling debug logs in environments with secrets

Terraform or provider debug logs may contain data that must not be shared. Enable them only when needed for diagnosis, protect the logs, and turn them off afterward.

## 9. Workflow for designing and operating safe outputs

You can apply the following workflow to each module:

1. Identify which results calling modules or operators genuinely need.
2. Prefer outputting IDs, ARNs, endpoints, and non-secret metadata.
3. Remove outputs containing secrets if they do not need to be exposed outside the module.
4. If a secret must be exposed, mark **sensitive = true** on the output and every forwarding module layer.
5. Evaluate where values are stored: state, plans, artifacts, logs, and remote state systems.
6. Restrict state read permissions, encrypt data, and set artifact retention limits.
7. Use **ephemeral = true** for temporary values when using Terraform 1.10+ and supported usage contexts.
8. Audit uses of **terraform output -raw**, **terraform output -json**, **terraform state pull**, and scripts that could leak data.
9. Test plan and apply in a staging environment; confirm outputs display with the right sensitivity level.
10. Document output contracts and access permissions for consuming systems.

## 10. Key takeaways

**Outputs** are the interface for modules to expose results. **sensitive = true** masks values in supported display output, yet values can still reside in state and plans. Commands such as **terraform output -raw**, **terraform output -json**, and **terraform state pull** can reveal real values, so control callers and result storage locations.

**ephemeral = true** is intended for temporary values that must avoid being written to state and plans, but it works only in Terraform-supported contexts and applies only to child module outputs. When designing outputs, publish the minimum required, mark sensitivity accurately, restrict access permissions, and let a secrets manager handle secrets with independent lifecycles.
