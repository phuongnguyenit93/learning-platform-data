# Inspecting Sensitive Attributes and Data That Can Appear in Plan Files

A Terraform plan is a detailed record of intended infrastructure changes. Beyond resource addresses and create, update, replace, or destroy operations, a plan can also contain input variable values, resource attributes, data source results, and data read from state. This can include passwords, tokens, private keys, connection strings, identity details, or internal configurations.

Marking data with `sensitive = true` instructs Terraform to restrict displaying the value in certain CLI outputs, but it does not encrypt the data and does not remove it from state or a saved plan. Reviewers need to understand where data is stored, how values are masked in interfaces, which commands can expose the data again, and how to protect artifacts in CI/CD.

In a Terraform module, providers, resources, backends, and pipelines all participate in the data lifecycle. Therefore, protecting plans requires combining data classification, proper `sensitive` markings, using ephemeral or write-only arguments where appropriate, restricting read access to state/plans, protecting logs, and controlling artifact retention.

After this lesson, learners can:

- Identify sources of sensitive data that can enter plans and state.
- Explain the difference between masking display with `sensitive` and avoiding persistence with `ephemeral` or write-only arguments.
- Recognize risks when using `terraform show -json`, state commands, and CI/CD logs.
- Design sensitive variables and outputs properly.
- Protect saved plans, state, artifacts, logs, and Terraform execution environments.
- Conduct plan reviews using a security checklist before applying.

## 1. What Data Can Appear in a Plan?

A plan can carry more types of data than the diff visible to a reviewer in the terminal. Common sources include:

- Input variable values passed via `-var`, `-var-file`, environment variables, or other sources.
- Configured resource attributes, such as database passwords, bootstrap tokens, or connection strings.
- Existing resource attributes read from state for Terraform to compare.
- Data source results, including data fetched from a secret manager or external API.
- Local values, outputs, and expressions computed from other inputs.
- Module and provider configurations and details related to resources Terraform manages.

For example, a database configuration may receive a password from a variable:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

resource "aws_db_instance" "application" {
  identifier        = "application-db"
  engine            = "postgres"
  instance_class    = "db.t3.small"
  allocated_storage = 20
  username          = "application"
  password          = var.database_password
}
```

A password is data that needs protection. Terraform may need that value to plan and send requests to the provider. Marking the variable sensitive masks the value in supported outputs, but the plan or state may still store the value so Terraform can continue managing the resource.

### Data Categories to Classify

| Data Category | Examples | Risk If Exposed |
| --- | --- | --- |
| Authentication secrets | Passwords, API tokens, private keys, client secrets | Others can access services or impersonate workloads. |
| Connection details | Connection strings, internal endpoints, database names, ports | Can reveal system architecture and access paths. |
| Identity data | Account IDs, project IDs, ARNs, usernames | Aids infrastructure mapping or targeted attacks. |
| Security configuration | CIDR allowlists, policies, role mappings, security group rules | Can reveal network boundaries and access permissions. |
| Application data | Tenant names, customer metadata, operational parameters | May contain internal data or personal information. |

Not every value in the table is a secret to the same degree. Classify according to your organization's data policies and the real consequences of exposure. A value that is not a password may still require restricted access.

## 2. `sensitive = true` Masks Display; It Does Not Encrypt Data

In Terraform, the `sensitive` attribute marks a value as sensitive. Terraform uses this marker to limit displaying the value in CLI output and certain interfaces. The value can still pass through expressions and resources, and the sensitive label generally propagates through computations that use that value.

Example:

```hcl
variable "database_password" {
  description = "Database password provided by the secret system"
  type        = string
  sensitive   = true
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

When running plan or viewing outputs normally, Terraform can display a masked value instead of printing the password to the terminal.

This does not mean:

- The value is encrypted inside the plan file.
- The value is omitted from state.
- The value is stripped from the saved plan.
- Someone with read access to state or the plan cannot recover the value.
- Providers, APIs, shells, logs, or CI tools cannot see the value.

`sensitive` is a display-control mechanism inside Terraform. Encryption at rest, read access control, artifact management, and log protection must still be implemented at their respective layers.

### Sensitivity Can Propagate Through Expressions

If an expression uses a sensitive value, the result may also be marked sensitive. Example:

```hcl
locals {
  database_url = "postgres://${var.database_user}:${var.database_password}@${var.database_host}:5432/app"
}

output "database_url" {
  value     = local.database_url
  sensitive = true
}
```

A connection string contains a password and must be treated as sensitive data. Avoid placing it in non-sensitive outputs, tags, resource names, diagnostics, or CI notifications.

Do not call `nonsensitive()` just to make a plan easier to read. This function strips the sensitive marker from a value; if the value is genuinely secret, doing so may cause Terraform to display it.

```hcl
# Do not strip the label if the value is still a secret
output "password_for_debug" {
  value = nonsensitive(var.database_password)
}
```

Only use `nonsensitive()` when you have proven the extracted value is no longer sensitive, such as an aggregated boolean status that does not reveal the underlying secret. Review the context and output data rather than relying on the output name.

## 3. Sensitive Variables and How Values Are Passed

Declaring `sensitive = true` on an input variable clearly expresses that the input value must be masked in supported Terraform outputs.

```hcl
variable "api_token" {
  description = "Token supplied by secret manager or CI"
  type        = string
  sensitive   = true
}
```

Values can be passed via `TF_VAR_api_token`, protected variable files, or a pipeline's secret manager integration. Avoid writing secrets directly into `.tf` files, committed `.tfvars` files, shell commands saved to history, or pull request comments.

### tfvars Files Containing Secrets

If a workflow requires a variable file containing secrets, you must:

- Place the file outside the repository or in access-controlled storage.
- Add appropriate ignore rules if the file might appear in the working directory.
- Never attach the file to tickets, chats, emails, or public artifacts.
- Grant minimum read permissions to people and jobs that need to run Terraform.
- Limit lifetime and delete the file according to the environment's security policy.

Example of a variable file that should contain only non-sensitive values safe to commit:

```hcl
environment = "production"
region      = "ap-southeast-1"
```

Secrets should be supplied from a secret management source at pipeline runtime. If a pipeline writes secrets to a temporary file, treat that file as a credential and exclude it from regular artifacts.

### Avoid Exposing Secrets on the Command Line

The following example risks exposing the value in shell history or process lists:

```bash
terraform plan -var="api_token=very-secret-value"
```

Prefer supplying secrets through a secret store, protected environment variables, or workload identity integrations. However, environment variables can also be read by processes or users with sufficient privileges on the runner; secure the runner and do not enable debug tracing casually.

## 4. Saved Plans Can Contain Sensitive Data in Readable Form

When using `terraform plan -out=FILE`, Terraform writes the plan to a binary file. This file is not a sanitized report. It can contain configuration, variable values, state data, and sensitive values needed to execute the plan.

Example:

```bash
terraform plan -var-file="production.tfvars" -out=production.tfplan
```

This command creates a saved plan. Anyone with read access to the file can extract information from it using appropriate tools, including values the terminal masked during planning.

Do not:

- Commit `production.tfplan` to Git.
- Attach plan files to public issues or pull requests.
- Store plans in an artifact directory readable by all employees or across projects.
- Send plans through unapproved chat or email channels.
- Retain plans longer than required for the review and apply workflow.

A saved plan should be treated as a sensitive artifact equivalent to state if it can contain the same secret data.

### `terraform show` and JSON Plans

You can inspect a saved plan with:

```bash
terraform show production.tfplan
```

Human-readable output may mask values marked sensitive. However, do not treat that as a guarantee that every display path is safe.

In particular, the command:

```bash
terraform show -json production.tfplan
```

returns a JSON structure intended for automation tools. JSON can contain the actual values of sensitive attributes alongside sensitivity metadata. Passing JSON into files, logs, analytics systems, or pull requests can expose those values.

Insecure pipeline example:

```bash
terraform show -json production.tfplan > plan.json
cat plan.json
```

Printing the entire JSON to logs can leak data. If JSON is strictly required for a policy engine, run it inside a protected runner, extract only approved fields, never print raw payloads, and delete the artifact according to policy.

## 5. State Also Contains Sensitive Data

Terraform state records resource attributes and information needed to manage infrastructure. If a provider returns a secret or sensitive configuration and the resource stores it in state, the value can exist there even when variables or outputs are marked sensitive.

The following commands can display state data:

```bash
terraform state pull
terraform state show aws_db_instance.application
terraform show
terraform output -json
```

Output may vary by command, resource schema, and Terraform version. Treat commands that retrieve state or outputs as operations requiring appropriate authorization—do not run them and paste raw output into logs or tickets.

### Securing the Backend

For remote backends, verify:

- Encryption at rest according to backend capabilities and configuration.
- TLS for data in transit.
- Least-privilege read/write permissions for state.
- State separation by environment or appropriate management boundary.
- State locking to prevent concurrent operations.
- Versioning, audit logging, and recovery capability per operational policy.
- Access revocation procedures when personnel or runners no longer need access.

Do not assume using a remote backend automatically secures state. Verify actual encryption settings, IAM or ACLs, network boundaries, and retention policies of the backend service.

### State Read Access Should Be Restricted

Users who only need to view a plan summary may not need permission to read raw state. Separate roles for reading plans, approving, and executing applies when your workflow supports it. Especially restrict permissions to download state or query sensitive outputs.

## 6. Ephemeral Values: Avoiding Storing Certain Values in Plans and State

In Terraform versions supporting ephemeral values (Terraform 1.10 and later), certain input variables, ephemeral resources, and special contexts can carry temporary data that Terraform does not write to state or saved plans. This is useful for short-lived credentials, bootstrap tokens, or data needed only while performing an operation.

Example of declaring an ephemeral input variable:

```hcl
variable "bootstrap_token" {
  description = "Temporary token used during bootstrap"
  type        = string
  sensitive   = true
  ephemeral   = true
}
```

`sensitive` and `ephemeral` solve two different problems:

- `sensitive = true` tells Terraform to restrict displaying the value in supported outputs.
- `ephemeral = true` tells Terraform not to store the value in plans or state.

An ephemeral value can only be used in contexts where Terraform permits temporary values, such as certain provider configurations, provisioner connections, or supported write-only arguments. Ephemeral values cannot be used arbitrarily in any resource attribute, because Terraform must store certain values to plan and manage lifecycles.

The example below illustrates passing a token into a supported temporary context; actual write-only attribute names must be verified against the specific resource and provider:

```hcl
resource "example_service" "application" {
  name = var.service_name

  # secret_token_wo is an example of a write-only argument;
  # use only if the actual resource/provider supports this attribute.
  secret_token_wo = var.bootstrap_token
}
```

Do not rename an attribute in an illustrative example into a real attribute unless the provider supplies it. Read the schema and provider documentation for the resource in use.

### Ephemeral Does Not Eliminate Every Secret Exposure Risk

Ephemeral only limits Terraform from saving the value in plans/state. The value still passes through the Terraform process, provider, or target API to complete the operation. It can still be exposed if:

- The pipeline prints environment variables or command lines.
- Terraform/provider debug logs record payloads.
- Provisioners or scripts write tokens to stdout/stderr.
- The target API stores secrets in its own way.
- The runner is compromised or another process can read memory.

Therefore, combine ephemeral values with short-lived credentials, least privilege, hardened runners, and log controls.

## 7. Write-Only Arguments in Providers

Some resources/providers support write-only attributes, often suffixed like `_wo` per provider schema design. Terraform can send the value to the API without persisting it in state or plans under supported write-only semantics. This capability depends on the Terraform version and whether the resource/provider implements proper write-only attributes.

Terraform supports write-only resource arguments starting in version 1.11. The provider must also declare the appropriate attribute; simply renaming a field to `_wo` does not turn an ordinary field into a write-only one.

General illustrative example:

```hcl
resource "example_database" "application" {
  name        = var.database_name
  password_wo = var.database_password

  # Some providers require a version or revision counter
  # to indicate when the write-only value is updated.
  password_wo_version = var.password_revision
}
```

The names `password_wo` and `password_wo_version` in the example depend on the hypothetical provider's schema. In real implementations, verify attribute names, update rules, and version constraints in the provider documentation. If a resource does not support a write-only argument, Terraform may need to store the regular value in state.

### Comparing the Three Mechanisms

| Mechanism | Masked in CLI Output? | Omitted from Plan/State? | Requirements |
| --- | --- | --- | --- |
| `sensitive = true` | Yes, in supported Terraform outputs | No | Mark sensitive variables/outputs/values. |
| `ephemeral = true` | Does not replace `sensitive`; combine when masking is needed | Yes, when ephemeral values are used in allowed contexts | Terraform 1.10+ and used only in allowed contexts. |
| Write-only argument | Value is not stored like a normal attribute; still protect logs and environment | Yes, per semantics of provider-supported write-only attributes | Terraform 1.11+ and provider/resource supports the argument. |

If a value must be both masked and unstored, you may need both `sensitive` and `ephemeral` depending on the case. Check provider and Terraform version constraints before designing.

## 8. Sensitive Outputs and Retrieval Commands

Outputs can be marked sensitive:

```hcl
output "database_connection_string" {
  value     = local.database_url
  sensitive = true
}
```

When running `terraform output` normally, Terraform masks sensitive values. However, someone with permissions on state can still retrieve the data through other commands or interfaces.

Examples:

```bash
# List outputs normally
terraform output

# JSON may include sensitive values in plaintext
terraform output -json

# Retrieve the raw value of a specific output
terraform output -raw database_connection_string
```

The `-json` and `-raw` flags can display actual values. Use them only when the caller has required permissions, terminals and logs are protected, and results are not sent to broadly shared channels.

Do not create sensitive outputs just for pipeline convenience if the pipeline does not need to read secrets. Where possible, let applications fetch secrets directly from a secret manager using workload identity rather than passing secrets through Terraform outputs.

## 9. Protecting Logs, Debug Output, and CI/CD Artifacts

CI/CD is often where plans, JSON, state, and logs are created and stored as artifacts. Pipeline access permissions may be broader than backend permissions, so each data type must be designed for separately.

### Risks in Logs

Sources that can leak secrets:

- Printing environment variables or entire `.tfvars` files.
- Using `set -x` in shells, causing commands with secret parameters to be printed.
- Printing `terraform show -json` or `terraform output -json` to logs.
- Enabling `TF_LOG=TRACE` or provider debugging in production jobs without controlling contents.
- Custom script error messages containing request bodies or variable values.
- Uploading a working directory containing plans, local state, secret files, or crash logs.

Do not enable broad debug logging in production pipelines unless under a controlled investigation workflow. If forced to enable it, limit readers, retention, and log scope, and purge data according to security procedures.

### Risks in Artifacts

Artifacts must be classified by content. Saved plans, JSON plans, state backups, secret variable files, and debug logs should be treated as sensitive data. Artifacts containing only sanitized summaries may have broader access if organizational policy permits.

Key principles:

- Upload only artifacts that subsequent steps genuinely need.
- Use private artifact stores encrypted at rest and in transit.
- Restrict download and sharing permissions.
- Set the shortest retention period compatible with the approval workflow.
- Do not place Terraform artifacts in public caches.
- Use ephemeral runners or clean up workspaces after jobs.
- Do not embed state or plans into container images or shared build outputs.
- Monitor access permissions and artifact download events.

### Example `.gitignore`

```gitignore
# Terraform working directory
.terraform/

# Local state and backups
*.tfstate
*.tfstate.*

# Saved plan files
*.tfplan
*.plan

# Crash logs
crash.log
crash.*.log

# Variable files that may contain secrets
*.secret.tfvars
*.private.tfvars
```

This is a starting example and should be adapted to repository conventions. Do not ignore all `*.tfvars` if the project needs to commit reviewed non-sensitive variable files. `.terraform.lock.hcl` normally needs to be committed to lock provider versions and checksums; it is not a typical place for secrets.

## 10. Protecting Plans When Using a Policy Engine or JSON

Some pipelines analyze plan JSON to enforce policies, such as blocking public admin ports or requiring tags. This practice is useful, but plan JSON can contain sensitive data.

The workflow should:

1. Generate the saved plan in a runner with appropriate permissions.
2. Convert to JSON inside a protected workspace.
3. Feed JSON into an internal policy engine with restricted access.
4. Output only policy results and necessary sanitized fields.
5. Never print the full JSON to logs.
6. Delete JSON and plan files per pipeline retention once required steps finish.

If a policy only needs to know which resources changed, do not export full attribute values. Extract addresses, actions, and minimal metadata. However, even resource addresses or internal names can be sensitive in some organizations; apply data classification before sharing.

## 11. Workflow for Reviewing Sensitive Attributes in a Plan

When receiving a plan to review, do not check only resource actions. Look for fields that could contain secrets or internal data.

### Step 1: Inventory Sensitive Inputs

Cross-check input variables, provider configurations, data sources, and resource arguments. Look for values such as passwords, tokens, secrets, private keys, certificates, connection strings, client secrets, and application-specific custom fields.

### Step 2: Verify `sensitive` Markings

Confirm variables and outputs containing secrets are marked `sensitive = true`. Check whether derived values through locals or module outputs remain marked. If `nonsensitive()` appears, require a clear rationale and verify the result no longer contains secrets.

### Step 3: Check Storage Locations

Determine whether data is written to state or saved plans. If a value does not need persistence, evaluate using ephemeral inputs/resources or provider-supported write-only arguments.

### Step 4: Inspect Data-Exporting Commands and Interfaces

Audit `terraform show -json`, `terraform output -json`, `terraform output -raw`, `terraform state pull`, `terraform state show`, and script steps that might print data to logs.

### Step 5: Check Artifact Storage

Verify the state backend, artifact store, log retention, download permissions, encryption, and deletion procedures. Never leave plans or state in public locations or shared caches.

### Step 6: Check Runners and Credentials

Ensure runners use least privilege, unnecessary debug tracing is disabled, secrets do not appear on command lines, workspaces are cleaned up, and credentials have appropriate lifetimes.

## 12. Practical Example: Supplying Secrets and Reviewing Plans Safely

Suppose a module needs to create a database. The password is supplied from the pipeline's secret system via an environment variable. Both the variable and output considerations are handled with sensitivity in mind.

**variables.tf**

```hcl
variable "database_name" {
  type = string
}

variable "database_password" {
  type      = string
  sensitive = true
}
```

**main.tf**

```hcl
resource "aws_db_instance" "application" {
  identifier        = var.database_name
  engine            = "postgres"
  instance_class    = "db.t3.small"
  allocated_storage = 20
  username          = "application"
  password          = var.database_password
}

output "database_endpoint" {
  value = aws_db_instance.application.endpoint
}
```

The pipeline retrieves the secret from the secret manager and passes it to Terraform via a protected execution environment. Example plan command without putting the secret value into command-line arguments:

```bash
terraform plan -input=false -out=production.tfplan
```

In the execution environment, `TF_VAR_database_password` is set from the secret store. Do not print that variable to logs. After planning, the pipeline stores `production.tfplan` in an artifact store with restricted permissions and appropriate retention. Reviewers inspect a sanitized summary or use a protected interface.

If the resource/provider supports a write-only password argument and the Terraform version is compatible, evaluate using that attribute to avoid storing the password in state/plans. If unsupported, accept that the value may be stored in state/plans and protect both artifacts like secrets.

The example above does not prove the password will not appear in state. `sensitive = true` only masks display. Check the provider schema, actual state in a test environment, and backend policies before deciding on production deployment.

## 13. Common Mistakes and Remediation

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Plan displays `sensitive value` yet plan file still needs protection | Sensitive only masks display; saved plans may retain actual values. | Protect plan files like secrets; restrict read access and retention. |
| `terraform show -json` exposes password | JSON for automation may contain sensitive values in plaintext. | Never print raw JSON; process in protected zones and emit only sanitized fields. |
| Sensitive output leaked in pipeline | Using `terraform output -raw` or `-json` and writing results to logs. | Restrict retrieval commands, protect logs, and avoid reading outputs unnecessarily. |
| Secret appears in Git | `.tfvars`, plan, or local state file committed. | Revoke/rotate secret, purge artifact from history per policy, add ignore rules and secret scanning. |
| State contains password despite sensitive variable | Resource/provider persists attribute in state; sensitive does not remove persistence. | Protect backend; consider ephemeral/write-only if supported. |
| Ephemeral value errors on usage location | Value referenced outside allowed ephemeral contexts. | Move value to provider config, provisioner connection, or supported write-only argument; check version. |
| Provider rejects `_wo` attribute | Current resource/provider does not support write-only argument or field name is wrong. | Check provider schema and documentation; do not invent attribute names. |
| Debug logs contain tokens | `TF_LOG`, shell tracing, or provider logging prints payloads. | Disable debug after investigation, restrict logs, rotate exposed secrets, and harden runners. |
| Plan artifact shared too broadly | Artifact store uses default permissions for entire project or repository. | Isolate storage, restrict readers, and enforce short retention. |

## 14. Plan and State Protection Checklist

Before generating a plan:

- Have inputs, data sources, and resource arguments that may contain secrets been identified?
- Are sensitive variables and outputs marked `sensitive`?
- Were any values unmarked with `nonsensitive()`? If so, was the reason verified?
- Can ephemeral or write-only arguments be used to avoid unnecessary persistence?
- Are secrets supplied from a secure source rather than hardcoded or passed on the command line?
- Does the runner have least privilege without unnecessary debug tracing enabled?

During plan review:

- Is the reviewer looking at the right environment and the right artifact?
- Do any `terraform show -json` or output commands write plaintext data to logs?
- Are sensitive fields masked in the review interface?
- Is the plan treated as sensitive data even if the terminal displays masked markers?
- Are state and plans stored with appropriate encryption, access controls, and auditing?
- Does the policy engine receive only required fields and avoid retaining raw JSON longer than needed?

After review/apply:

- Are plan artifacts and temporary files retained per policy or deleted from the workspace?
- Are logs free of tokens, passwords, or secret payloads?
- Have short-lived credentials expired or been revoked per procedure?
- If a secret was exposed, have rotation/revocation and investigation procedures been executed?
- Are state/artifact access permissions tightened once deployment finishes?

## Conclusion

Plans and state can contain sensitive data even when Terraform masks values in the terminal. `sensitive` controls display; it does not encrypt or prevent data storage. Ephemeral values and write-only arguments can reduce data written to plans/state when supported by the Terraform version and provider, though processes, APIs, runners, and logs still require protection. Treat saved plans, JSON plans, state, and CI/CD artifacts as data requiring access control, encryption, auditing, and retention limits before promoting infrastructure changes to production.
