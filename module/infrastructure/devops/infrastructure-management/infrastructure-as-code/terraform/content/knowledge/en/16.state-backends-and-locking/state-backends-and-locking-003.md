# Declaring Backends and Using Partial Configuration Appropriately

## The Backend Determines Where Terraform Stores State

Terraform needs state to map resource addresses in configuration to real-world objects managed by providers. The backend determines where Terraform stores state and how Terraform accesses that state. If no backend is declared, Terraform uses the local backend and stores state in the working directory. For development teams or CI/CD pipelines, a remote backend is usually more appropriate because state can be stored centrally, access-controlled, and locked when multiple people operate concurrently.

The backend is declared in the `terraform` block of the root module. The example below uses Amazon S3 as the state storage location:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

In this example, `bucket`, `key`, and `region` identify the state location; `encrypt` requests server-side encryption for the S3 object; `use_lockfile` enables S3 lock-file-based locking (requiring Terraform support for this feature, from version 1.10). The S3 backend also needs appropriate permissions to read, write, and delete lock files when locking is used.

A backend is part of Terraform's initialization configuration, not a resource created by a provider in the same configuration. Terraform must know the backend before it can read state to build a plan. Therefore, backend configuration has constraints that differ from ordinary HCL expressions.

## Local Backend and Remote Backend

The **local backend** stores state on the filesystem of the machine running Terraform. This is the default if the root module does not declare a backend:

```hcl
terraform {
  # No backend declared: Terraform uses the local backend.
}
```

The local backend is convenient for personal testing and learning environments. However, if multiple people operate simultaneously, state can become scattered across different machines; sharing, backing up, restricting permissions, and coordinating state writes must be organized separately.

A **remote backend** stores state in a shared service or system. Depending on the backend, it can provide durable storage, encryption, access control, version history, workspaces, and state locking. Common examples include S3, Azure Blob Storage, Google Cloud Storage, Terraform Cloud, and other Terraform-supported backend services.

Not all remote backends have the exact same features. When choosing a backend, inspect the specific backend documentation regarding encryption, locking, workspaces, versioning, access permissions, and operational limits. A remote backend does not automatically guarantee safety if a bucket/container is public, permissions are overly broad, or credentials are exposed.

## Declaring a Backend in the terraform Block

A root module declares only one backend. The backend configuration belongs to the root module being executed; child modules do not select their own backend and use the state of the calling root module.

An AzureRM backend configuration example may look like:

```hcl
terraform {
  backend "azurerm" {
    resource_group_name  = "rg-terraform-state"
    storage_account_name = "companytfstate"
    container_name       = "tfstate"
    key                  = "production/network.tfstate"
  }
}
```

GCS example:

```hcl
terraform {
  backend "gcs" {
    bucket = "company-terraform-state"
    prefix = "production/network"
  }
}
```

Attributes and authentication mechanisms vary by backend. Use the exact parameter names from the documentation of the selected backend; do not copy S3 attributes over to AzureRM or GCS, as Terraform will not interpret them identically.

### Backend Configuration Must Use Static Values

Terraform initializes the backend before evaluating the rest of the configuration. Therefore, attributes in the backend block cannot reference `var.*`, `local.*`, `data.*`, resource attributes, or module outputs.

The following example is invalid:

```hcl
variable "state_bucket" {
  type = string
}

terraform {
  backend "s3" {
    bucket = var.state_bucket
    key    = "production/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

Terraform cannot read `var.state_bucket` to determine the backend, because state must be opened before Terraform can evaluate variables and normal configuration expressions. The backend block must use static values, or be left partially blank with missing values supplied via partial configuration when running `terraform init`.

## What Is Partial Configuration?

Partial configuration allows declaring the backend type in HCL while filling in only part of its attributes. Remaining values are provided at initialization time using one or more `-backend-config` options.

This approach is useful when multiple environments use the same root module but have different buckets, containers, keys, or prefixes. HCL code can hold common settings; environment-specific state routing details are supplied separately when running init.

Example of a root module declaring only shared settings:

```hcl
terraform {
  backend "s3" {
    encrypt      = true
    use_lockfile = true
  }
}
```

Create a backend configuration file for production, such as `backend/production.s3.tfbackend`:

```hcl
bucket = "company-terraform-state"
key    = "network/production/terraform.tfstate"
region = "ap-southeast-1"
```

Initialize the backend using that file:

```bash
terraform init -backend-config="backend/production.s3.tfbackend"
```

For staging, you can use a separate file with a different key:

```hcl
bucket = "company-terraform-state"
key    = "network/staging/terraform.tfstate"
region = "ap-southeast-1"
```

```bash
terraform init -backend-config="backend/staging.s3.tfbackend"
```

These two configuration files illustrate how to select a state location for each environment. Ensure every environment has an appropriate key or workspace and does not accidentally point multiple independent environments to the same state.

Files ending in `.tfbackend` are not automatically loaded by Terraform merely for being in the project directory. They must be passed explicitly via `-backend-config` when running `terraform init`. This file contains only backend configuration attributes—not an ordinary module HCL file—and must not be wrapped inside another `terraform` block.

## Providing Partial Configuration via the Command Line

In addition to configuration files, individual attributes can be passed directly:

```bash
terraform init \
  -backend-config="bucket=company-terraform-state" \
  -backend-config="key=network/production/terraform.tfstate" \
  -backend-config="region=ap-southeast-1"
```

Each `-backend-config` adds one value to the backend configuration. This suits pipelines that generate parameters per environment, though commands can become long and hard to manage when a backend has many attributes. A `.tfbackend` file is usually easier to review for non-secret, structured values.

Do not pass passwords, access keys, or tokens directly as command-line arguments. Arguments can appear in shell history, process lists, pipeline logs, or diagnostic data. If the backend supports authenticating via environment variables, workload identity, or a credential chain, prefer those mechanisms. Specific authentication methods depend on the backend; do not assume all backends use the same environment variable names.

## How Terraform Merges Backend Configuration Sources

When using partial configuration, Terraform merges values in order from the backend block configuration to the sources passed at init. Values provided later can override values of the same name provided earlier.

Effective order:

1. Attributes statically declared in the `backend` block.
2. Files passed in order via `-backend-config=PATH`.
3. Key-value pairs passed subsequently via `-backend-config="KEY=VALUE"`.

For example, if the backend block has `encrypt = true` and a `.tfbackend` file supplies `bucket`, `key`, and `region`, Terraform combines them into a complete backend configuration. If an attribute is redeclared in a later source, the value from the later source is used.

Overriding can be useful so pipelines can reuse a base file while swapping one key or attribute per environment. However, too many configuration layers make it hard for operators to know where the final backend points. Keep the number of configuration sources small, name files clearly, and review final values before running init.

## Partial Configuration and Backend Authentication

Partial configuration only addresses how backend parameters are provided; it does not supply credentials by itself. Terraform still needs to authenticate with the state storage service to read, write, or lock state.

With S3, the backend provider can use the AWS SDK credential chain, such as a configured profile, environment variables, or an IAM role attached to the machine/runner. With AzureRM or GCS, use identity and authentication mechanisms suited to those platforms. When running in CI/CD, prefer temporary identities or workload identity over storing long-lived access keys.

Values such as bucket, region, container, or key are generally not secrets, though they can reveal account names, projects, or environment structure. Credentials must be protected separately and granted least-privilege access. Do not put secrets in committed `.tfbackend` files.

Terraform may store initialized backend configuration in metadata under the `.terraform` directory. Some values passed via `-backend-config` may also be stored in this metadata and in saved plans. Therefore:

- Do not pass secrets directly via `-backend-config` if the backend supports authenticating via the environment.
- Do not commit the `.terraform` directory or saved plans to the repository.
- Protect plan artifacts and runner working directories.
- Restrict read permissions on metadata files, logs, and artifacts that may contain backend details.
- Use a secret manager or platform identity mechanism to supply credentials to the Terraform process.

## When to Use terraform init -reconfigure vs. -migrate-state?

`terraform init` initializes the backend, installs providers, and prepares required modules. When the backend block or partial configuration parameters change, Terraform may ask you to re-run init to update the backend configuration.

### Use -reconfigure When You Want to Reselect the Backend Without Migrating State

```bash
terraform init -reconfigure \
  -backend-config="backend/staging.s3.tfbackend"
```

`-reconfigure` instructs Terraform to ignore the previously saved backend configuration in the working directory and initialize according to the current configuration. It does not copy state from the old backend to the new backend. Use it only when you intentionally want to reconfigure where Terraform reads state and have confirmed the target state is right.

If the target backend does not yet have state, Terraform may treat it as a fresh state. This is especially dangerous if the operator thinks the old state was transferred when in fact only the connection configuration changed. Before using `-reconfigure`, verify that the target backend holds the right state and workspace you intend to work on.

### Use -migrate-state When You Want to Move State to a New Backend

```bash
terraform init -migrate-state \
  -backend-config="backend/production.s3.tfbackend"
```

`-migrate-state` instructs Terraform to migrate existing state from the old backend to the new backend if migration is supported. Terraform typically prompts for confirmation before copying. Verify read permissions on the source backend, write permissions on the target backend, state backups, and the right workspace before accepting.

Do not use `-force-copy` to auto-approve migrations in routine workflows without dedicated review guardrails. For production state, plan a maintenance window, take backups, and confirm no other Terraform processes are active.

### Comparing the Two Options

| Option | Purpose | Migrates State? | When Appropriate |
|---|---|---|---|
| `terraform init -reconfigure` | Reinitializes with the new backend configuration, discarding cached backend configuration | No | When intentionally selecting an existing target backend/state or reconnecting with corrected configuration |
| `terraform init -migrate-state` | Moves state from the current backend to the new backend | Yes, if migration succeeds and is confirmed | When changing state storage location and wanting to preserve resource bindings |

Do not pick either option just to clear an init message without knowing the cause. First read the message, identify the current backend and target backend, and then choose the appropriate action.

## Workspaces and How State Is Selected

A backend may support multiple workspaces or state partitioning schemes. Workspaces allow a single root module configuration to work with independent states, though not all backends support workspaces identically or use the same storage conventions.

With the S3 backend, you can configure `workspace_key_prefix` to specify the prefix storing state for non-default workspaces. Terraform typically uses the declared key for the `default` workspace; other workspaces are placed under the prefix and workspace name according to backend rules. Check the S3 backend documentation and actual configuration values before assuming object paths.

Check the currently selected workspace:

```bash
terraform workspace show
```

List workspaces:

```bash
terraform workspace list
```

Workspaces do not completely replace environment separation. For production systems with separate permissions, lifecycles, or release schedules, separate root modules, backends, or approval workflows may be required. Choose state boundaries based on ownership and infrastructure lifecycle rather than workspace naming convenience alone.

## State Locking and the Backend's Role

State locking prevents multiple Terraform processes from writing state simultaneously when the backend supports locking. Terraform automatically requests a lock for operations that can write state; if the lock is held by another process, the new operation typically waits or fails per timeout settings.

Example waiting up to five minutes to acquire a lock:

```bash
terraform plan -lock-timeout=5m
```

Locking prevents state overwrites from concurrent operations, but it is not an access control mechanism and does not replace review. Not every backend supports locking; verify the specific backend's features and configuration.

With the S3 backend, `use_lockfile = true` enables the lock file mechanism. The Terraform identity needs appropriate permissions on both the state object and the lock object; specifically, it must be able to create, read, and delete the lock file per backend instructions. Do not manually delete a lock file simply because you see it exists: first verify whether a process is running and use Terraform's supported lock-handling procedure.

The `terraform force-unlock LOCK_ID` command should only be used once you have verified the lock belongs to an abnormally terminated operation and no legitimate process is using the state. Unlocking improperly can allow two processes to write state concurrently, causing corruption or lost updates. It is not a routine fix for lock acquisition errors.

## Workflow for Declaring a Backend with Partial Configuration

A practical workflow can follow these steps:

1. **Choose a backend:** identify storage, encryption, permissions, versioning, workspace, and locking requirements.
2. **Declare the backend block:** choose the right backend type and place shared static attributes.
3. **Create partial configuration files:** place bucket/container, key/prefix, region, or environment parameters in separate files; omit credentials.
4. **Provide authentication:** use credential chain, profile, workload identity, or secret manager per backend.
5. **Initialize:** run `terraform init -backend-config=...` and confirm Terraform connects to the right backend.
6. **Verify state:** confirm the workspace, list resources, and inspect outputs to be sure the right state is read.
7. **Review the plan:** run validate and plan; check whether Terraform unexpectedly proposes recreating all resources.
8. **Manage backend changes:** use `-migrate-state` when moving state; use `-reconfigure` when only reconnecting with a new configuration without copying state.

Example post-init verification command sequence:

```bash
terraform init -backend-config="backend/production.s3.tfbackend"
terraform workspace show
terraform state list
terraform validate
terraform plan
```

If `terraform state list` returns empty when the environment should have resources, stop and verify the backend, key, workspace, and access permissions. Do not run apply just to test; Terraform might propose creating the entire infrastructure anew because it is reading an empty state or the wrong environment.

## Common Errors and Troubleshooting

**Backend block references Terraform variables.** The backend is initialized before Terraform evaluates input variables, locals, or data sources. Move environment-varying values into partial configuration and pass them via `-backend-config`.

**`.tfbackend` file is not loaded.** Terraform does not autoload files based on file extension. Verify the init command passes `-backend-config=PATH` and that the path is valid relative to the working directory.

**Missing required attributes after using partial configuration.** Inspect the backend block, passed files, and `KEY=VALUE` pairs. Ensure the final merged configuration includes all required attributes per backend documentation.

**Backend points to the wrong state.** Check bucket/container, key/prefix, region, workspace, and `.terraform` metadata. If `state list` is empty or differs from the expected environment, stop before plan/apply and re-verify the configuration.

**Accidentally using -reconfigure instead of -migrate-state.** `-reconfigure` does not copy state. If the goal is to move state, use `-migrate-state` following a backed-up and confirmed workflow.

**Credentials saved in config files or logs.** Revoke/rotate credentials if exposed, switch to environment-based authentication or temporary identities, protect `.terraform` and saved plans, and never commit secrets to Git.

**Unable to acquire state lock.** Check other Terraform processes, lock ID, backend permissions, and timeout. Only force-unlock after verifying with certainty that no process holds a valid lock.

## Conclusion

The backend determines where Terraform stores state and how state is accessed; remote backends can add centralized sharing, access control, and locking depending on the service. The backend block must use static configuration because Terraform needs to initialize the backend before evaluating ordinary HCL variables and expressions. Partial configuration lets you omit certain attributes and supply them via `.tfbackend` files or `-backend-config` when running init, which works well when multiple environments share configuration while storing state in separate locations. Distinguish `-reconfigure` from `-migrate-state`, protect credentials and backend metadata, verify the workspace/state after init, and review the plan before applying to avoid operating on the wrong state or unintentionally recreating infrastructure.
