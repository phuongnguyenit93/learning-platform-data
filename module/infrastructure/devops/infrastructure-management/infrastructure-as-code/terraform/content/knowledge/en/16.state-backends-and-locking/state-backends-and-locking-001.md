# Distinguishing Local Backends from Remote Backends

Terraform needs a place to store state to remember the resources that the configuration is managing and to bind Terraform addresses to real-world objects. The backend determines where Terraform stores state and what mechanisms it provides to read, write, and lock state. Choosing a backend directly affects collaboration, backup, recovery, and infrastructure data protection.

A local backend stores state on the filesystem of the machine running Terraform. A remote backend stores state in an external service or storage repository, such as Amazon S3, Azure Blob Storage, Google Cloud Storage, or HCP Terraform. Each type has its own operational and security characteristics; remote backends are generally better suited when multiple people or pipelines jointly manage the same infrastructure.

This lesson explains how both types of backends work, when to use each, locking and state protection requirements, and the workflow for migrating state from a local backend to a remote backend.

## 1. What Role Does a Backend Play in Terraform?

Terraform uses state to track resources that have been created or brought under management. State contains resource addresses, provider identifiers, attributes, and metadata needed for subsequent plan/apply runs.

The backend determines where and how state is stored. High-level processing flow:

~~~mermaid
flowchart TD
    A["Terraform CLI"] --> B["Read HCL configuration"]
    A --> C["Connect to backend"]
    C --> D["Read state"]
    B --> E["Terraform Core builds plan"]
    D --> E
    E --> F["Provider reads or modifies infrastructure"]
    F --> G["Backend writes new state"]
~~~

A backend does not replace a provider. The provider communicates with platforms like AWS or Azure to read and manage resources; the backend stores state and provides the mechanisms Terraform needs to work with that state.

The backend is declared in the **terraform** block of the root module. If no other backend is declared, Terraform uses the **local** backend by default.

~~~hcl
terraform {
  required_version = ">= 1.5.0"
}
~~~

The configuration above uses the default local backend. State is typically stored in the **terraform.tfstate** file in the working directory of the root module.

### 1.1. Backends Are Tied to the Root Module

The backend is declared in the root module and initialized with **terraform init**. Child modules do not configure their own backend; they use the state context of the root module that calls them.

A root module configures only one backend at a time. If environments require independent backends or access boundaries, you can use separate root modules or configure the appropriate backend per deployment workflow.

### 1.2. A Backend Is Not a Provider

| Component | Responsibility | Example |
|---|---|---|
| Backend | Stores state, manages state access and locking according to supported capabilities | local, s3, azurerm, gcs, remote |
| Provider | Calls platform APIs to manage resources and read data sources | hashicorp/aws, hashicorp/azurerm |
| Terraform Core | Reads HCL, builds the dependency graph, computes the plan, and orchestrates providers/backends | Terraform CLI/Core |

For example, a project might use the AWS provider to create a VPC on AWS while using the S3 backend to store state. Both the backend and provider may access AWS, but they serve two separate purposes.

## 2. Local Backend

The local backend stores state on the filesystem of the machine running Terraform. This is the default backend when the configuration does not declare another backend.

It can be declared explicitly:

~~~hcl
terraform {
  backend "local" {
    path = "terraform.tfstate"
  }
}
~~~

The **path** attribute specifies the location of the state file. If no backend block is declared, Terraform still uses the local backend with the default location.

### 2.1. How the Local Backend Works

When running **terraform plan** or **terraform apply**, Terraform reads state from the local file. If the operation modifies state, Terraform writes the new state to the configured path and may create a backup according to the local backend's mechanism.

Example directory structure:

~~~text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
├── .terraform/
├── .terraform.lock.hcl
├── terraform.tfstate
└── terraform.tfstate.backup
~~~

- **main.tf**, **variables.tf**, **outputs.tf** contain HCL configuration.
- **.terraform/** contains working metadata and local initialization data.
- **.terraform.lock.hcl** locks provider version selections.
- **terraform.tfstate** contains the current state.
- **terraform.tfstate.backup** may contain the previous state version.

Do not commit state or backup files to Git. State can contain sensitive information, internal identifiers, network addresses, and data returned by providers.

### 2.2. State Locking Capability of the Local Backend

The local backend has a state locking mechanism to prevent multiple Terraform processes in the same working environment from writing state concurrently. When one operation holds the lock, another process may have to wait or receive an error stating it could not acquire the lock.

However, local locking is not a reliable coordination solution across multiple independent workstations. If each engineer has a copy of the repository and a separate state file, each person could generate plans from a different state. A lock on one machine does not automatically lock the state file on another machine.

Do not place local state in a file-synced folder or shared drive and assume the local locking mechanism will protect everyone. Sync mechanisms can create duplicates, overwrites, or conflicts outside Terraform's expectations.

### 2.3. Advantages of the Local Backend

The local backend is suitable in simple scenarios:

- Learning Terraform on a personal machine.
- Practicing in a single-user testing environment.
- Developing modules that do not yet need shared state.
- Quickly testing configurations that do not manage critical resources.
- Working offline with a pre-prepared local state.

The local backend does not require setting up a separate state storage service. Learners can start with a directory and run the Terraform CLI immediately.

### 2.4. Limitations of the Local Backend

When a project involves multiple people or pipelines, the local backend reveals its limitations:

- State resides on a personal machine, making consistent sharing difficult.
- Each repository copy may have its own separate state.
- There is no distributed locking mechanism across independent machines.
- Backup and recovery depend on the operator's procedures.
- State access permissions depend on filesystem and host machine permissions.
- It is difficult to centrally audit who read or updated the state.
- Pipelines need a custom way to pass or restore state if there is no shared backend.

For these reasons, the local backend is generally better suited for learning, experimentation, and personal projects than for team or production environments.

## 3. Remote Backend

A remote backend stores state in a service or storage system external to the machine running Terraform. Users and pipelines can access the same state according to granted permissions.

Some common backends:

| Backend | State Storage Location | Platform Example |
|---|---|---|
| **s3** | Object in an S3 bucket | Amazon Web Services |
| **azurerm** | Blob in Azure Storage | Microsoft Azure |
| **gcs** | Object in a Cloud Storage bucket | Google Cloud |
| **remote** | Workspace on Terraform Cloud/HCP Terraform | HCP Terraform |
| **kubernetes** | Secret in Kubernetes | Kubernetes API |

Each backend has its own configuration, access permissions, workspace capabilities, and locking mechanism. Do not assume every remote backend supports the exact same features.

### 3.1. Workflow with a Remote Backend

Once a remote backend is configured, the Terraform CLI connects to the state storage location to read and write data. When the backend supports locking, Terraform can acquire a lock before operations that need state protection and release the lock upon completion.

~~~mermaid
flowchart TD
    A["Engineer or CI/CD"] --> B["Terraform CLI"]
    B --> C["Remote backend"]
    C --> D["Shared state"]
    B --> E["Terraform Core"]
    E --> F["Provider"]
    F --> G["Cloud API"]
    G --> E
    E --> C
    C --> D
~~~

Team members can work with the same state instead of maintaining separate state copies. A properly designed backend and access controls help reduce the risk of multiple processes overwriting data simultaneously.

A remote backend does not automatically guarantee safety. You must configure authentication, access permissions, encryption, backup/versioning, and locking according to the service's capabilities.

### 3.2. Benefits of a Remote Backend

- **Shared state:** engineers and pipelines work on the same state.
- **Centralized locking:** supporting backends can coordinate concurrent operations.
- **Backup and versioning:** the storage service can retain version history or recovery copies.
- **Access control:** IAM/RBAC restricts who can read or write state.
- **Availability:** state does not depend on a single personal machine.
- **CI/CD integration:** pipelines can access state using an authorized identity.
- **Audit:** the storage service or management platform can log accesses and changes.

Actual benefits depend on how the backend is configured and operated. A bucket without versioning enabled, overly broad permissions, or missing locking can still create significant risk.

## 4. Comparing Local Backends and Remote Backends

| Criterion | Local Backend | Remote Backend |
|---|---|---|
| State location | Local filesystem | External service or storage repository |
| State sharing | Hard to share across multiple machines | Shareable according to access permissions |
| Locking | Local lock within the working environment | Depends on backend; may support shared locks |
| Team collaboration | State easily diverges if each person has their own copy | Better suited for multiple users and CI/CD |
| Backup | Organized manually by the operator | Can leverage service versioning/backups |
| Access control | Primarily via filesystem/machine permissions | Can use IAM, RBAC, or service policies |
| Audit | Limited, depends on machine and process | Can integrate with service audit logs |
| Initialization | Usually simple, minimal configuration | Requires backend and authentication setup |
| Network dependency | No remote backend connection needed | Requires connection to the state storage service |
| Suitable scenarios | Learning, testing, personal use | Teams, pipelines, and critical environments |

### 4.1. Choosing a Backend by Scale and Risk

A local backend can be a reasonable choice when an individual is learning HCL or testing temporary resources. When multiple people need to jointly manage infrastructure, a remote backend helps provide a shared source of state and a centralized locking mechanism if supported by the backend.

For production, backend selection must account for access permissions, encryption, recovery, auditing, and how pipelines authenticate. Simply moving state to a remote storage location is not enough; operations must be designed around that backend.

## 5. Configuring a Remote Backend with Amazon S3

The example below uses the S3 backend to store state. The bucket must be created and prepared before Terraform initializes the backend; you cannot use a resource in the root module currently being initialized to create the backend bucket itself, because Terraform needs the backend before it can manage those resources.

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/dev/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

In this example:

- **bucket** is the bucket storing the state.
- **key** is the path to the state object within the bucket.
- **region** is the bucket's region.
- **encrypt** requests encryption for the state object as supported by the backend.
- **use_lockfile = true** enables locking using a lock file in S3 in supported Terraform versions.

The **use_lockfile** option of the S3 backend requires Terraform 1.10.0 or later. If using a different version or backend, check the corresponding documentation to select an appropriate locking mechanism.

### 5.1. Configuring AWS Access Permissions

Terraform needs an AWS identity with appropriate permissions to access the bucket and state object. You can use:

- An IAM role attached to a runner or virtual machine.
- AWS IAM Identity Center/profile for development environments.
- Web identity or role assumption in CI/CD.
- A credential chain supported by the AWS SDK.

Do not write access keys or secret keys directly in the backend block, HCL files, or repository. Backend configuration may be stored in local metadata and plan files; credentials should be provided via the environment or a secure identity mechanism.

Minimum required permissions depend on how the backend and locking are configured. Grant permissions to read/write the state object, list required locations, and manage the lock file object as required by the S3 backend. Do not grant bucket-wide permissions if access is only needed for a single prefix.

### 5.2. Enabling Versioning and Protecting the Bucket

You should enable S3 bucket versioning so you can restore a previous state version if state is accidentally overwritten or needs investigation. You should also:

- Enable encryption at rest.
- Restrict access using IAM policies.
- Block public access.
- Enable audit logging per organizational policy.
- Use appropriate lifecycle rules for data and backups.
- Define a tested state recovery procedure.

Versioning supports recovery but does not replace backup procedures and state governance. When restoring an older version, inspect the actual infrastructure and run a plan before continuing management.

## 6. Locking Capability Depends on the Backend

State locking prevents multiple concurrent Terraform operations from writing to the same state when the backend supports locking. When a command needs to lock state, Terraform asks the backend to create a lock. If the lock is already held, the new operation typically waits or exits with an error stating it could not acquire the lock.

### 6.1. Local Backend

The local backend has a locking mechanism within the local filesystem environment. This helps prevent processes in the same working environment from modifying a state simultaneously.

It does not create a shared distributed lock for independent state copies across different machines. Therefore, you cannot use the local backend to safely coordinate a team with multiple separate state copies.

### 6.2. Remote Backend

Remote backends can provide centralized locking, but capabilities and configuration vary by backend:

- The S3 backend can use a lock file in S3 when **use_lockfile** is enabled.
- Some cloud backends have built-in locking.
- Some backends or services may use their own locking mechanisms.
- Backends that do not support locking must be operated with external coordination measures; do not assume Terraform can lock automatically.

Always check the documentation for the backend in use to know whether locking is supported, needs to be enabled, or requires specific permissions.

### 6.3. Handling Lock Acquisition Failures

When Terraform reports it cannot acquire the state lock:

1. Check whether another plan/apply or pipeline is currently running.
2. Determine whether the operation holding the lock is still active.
3. Wait for the legitimate operation to finish and retry.
4. Only consider force-unlock once you have verified the lock was abandoned and an authorized procedure permits it.

Do not use **-lock=false** as a routine workaround. Disabling locking can allow multiple processes to update state simultaneously and corrupt consistency.

**terraform force-unlock** is also not a tool for arbitrarily clearing locks. Only use it when you are certain the lock-holding operation has stopped and the lock no longer represents an active operation.

## 7. Backend Configuration and HCL Limitations

The backend is initialized before Terraform evaluates input variables, local values, or data sources. Therefore, the backend block cannot reference:

- Input variables such as **var.region**.
- Local values such as **local.state_bucket**.
- Data sources.
- Resource attributes.
- Module outputs.

The following example is invalid:

~~~hcl
variable "state_bucket" {
  type = string
}

terraform {
  backend "s3" {
    bucket = var.state_bucket
    key    = "network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
~~~

Terraform needs to know the backend before it can read state and evaluate configuration variables. Therefore, backend values must be supplied via static configuration or partial configuration.

### 7.1. Using Partial Backend Configuration

You can leave certain details blank in the backend block:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

Then pass the configuration when running init:

~~~bash
terraform init -backend-config=backend-dev.hcl
~~~

The **backend-dev.hcl** file:

~~~hcl
bucket       = "company-terraform-state"
key          = "network/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

You can use multiple backend configuration files for different environments, but you must ensure each init selects the right backend and state location. Do not put secrets in these files; backend config can be recorded in metadata or plan files.

### 7.2. Backends and Workspaces

Some backends support multiple workspaces and map each workspace to a separate state. Naming conventions or state paths may vary by backend.

For example, the S3 backend can use **workspace_key_prefix** to store state for different workspaces under separate keys. Read the S3 backend documentation to determine actual paths and avoid key collisions across root modules.

Not every backend supports workspaces in the same way. If strong isolation is needed between dev and production states, you can use separate backends or root modules with independent access permissions.

## 8. Initializing a Backend and Migrating State

When changing the backend or backend configuration, you need to run **terraform init** so Terraform reinitializes the backend.

### 8.1. Initial Setup with a Remote Backend

Basic workflow:

1. Prepare the state storage service, bucket, or storage container.
2. Configure encryption, versioning, and access permissions.
3. Declare the backend in the root module or partial config.
4. Provide credentials via a secure mechanism.
5. Run **terraform init**.
6. Verify the workspace and state after initialization.
7. Run a plan to confirm Terraform is working with the intended infrastructure.

~~~bash
terraform init -backend-config=backend-dev.hcl
terraform workspace show
terraform state list
terraform plan
~~~

If the project does not yet have state, a new backend will be initialized for that configuration. If a local state already exists, Terraform may prompt to migrate the state to the new backend.

### 8.2. Migrating from a Local Backend to a Remote Backend

Suppose a project initially uses local state in **terraform.tfstate** and wants to move to an S3 backend.

First, prepare the bucket and update the backend configuration. Then run:

~~~bash
terraform init -migrate-state
~~~

Terraform detects that the backend configuration changed and walks through migrating existing state to the new backend. Review the prompts and verify the exact source and destination before proceeding.

Do not delete local state immediately after migration. Retain a backup per policy, verify the remote state, and only clean up old data once you are certain the migration succeeded.

### 8.3. Distinguishing -migrate-state and -reconfigure

| Option | Purpose | When to Use |
|---|---|---|
| **terraform init -migrate-state** | Migrates existing state to a new backend or new backend configuration | When you want to preserve and move state |
| **terraform init -reconfigure** | Discards locally cached backend configuration and reinitializes using the current configuration without migrating state | When intentionally pointing to a different backend/state location and state has been handled separately |

Do not use **-reconfigure** instead of migration if you need to keep resources currently managed in local state. If you discard the old backend configuration without moving state, Terraform may initialize a new empty backend and plan to recreate resources.

### 8.4. Post-Migration Verification

~~~bash
terraform workspace show
terraform state list
terraform output
terraform plan
~~~

Verify:

- The new backend is properly selected.
- The corresponding workspace has been migrated.
- The resource count and addresses in state make sense.
- Critical outputs remain accurate.
- The plan does not propose recreating the entire infrastructure.
- There are no unexpected changes caused by providers or backend configuration.

If the plan proposes creating a large batch of resources that already exist, stop and check the state location, workspace, backend key/prefix, and migration result before applying.

## 9. Securing State for Each Backend Type

State can contain sensitive data such as passwords, tokens, internal endpoints, network details, or attributes returned by providers. State must be protected whether using a local or remote backend.

### 9.1. Protecting Local State

For a local backend:

- Restrict read permissions on the state file at the filesystem level.
- Encrypt the disk or storage device per policy.
- Do not commit **terraform.tfstate** and backup files to Git.
- Do not send state over email, chat, or unprotected storage.
- Back up state in a controlled manner and protect the backups.
- Remove temporary copies when no longer needed per organizational procedure.

A **.gitignore** file can exclude state files and working directories:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
crash.log
crash.*.log
tfplan
*.tfplan
~~~

Do not ignore **.terraform.lock.hcl**. The provider lock file should generally be committed to keep version selections consistent.

### 9.2. Protecting Remote State

For a remote backend:

- Enable encryption at rest and in transit according to service capabilities.
- Restrict state read/write access following the principle of least privilege.
- Enable versioning or an equivalent backup mechanism.
- Use state locking if the backend supports it.
- Enable audit logging to track access.
- Disallow public access to the state object/container.
- Manage credentials using roles, workload identity, or a secret manager.
- Define a recovery procedure and test it periodically.

A remote backend makes state more convenient for teams, but it also centralizes data in one service. Overly broad access permissions can allow many people to read the entire state, including data unrelated to their work.

### 9.3. Sensitive Does Not Replace Backend Security

Marking a variable or output **sensitive = true** hides data in certain Terraform outputs. It does not encrypt state and does not remove values from state or plan files.

Therefore, the backend must be protected even when outputs are marked sensitive. Anyone with permission to read state can access the actual data depending on its contents and storage format.

## 10. Remote Backend vs. Remote Operations

These two concepts are related but not identical:

- **Remote backend** refers to where state is stored and the mechanisms the backend provides.
- **Remote operations** refers to where Terraform operations such as plan and apply are executed.

For example, the S3 backend typically stores state remotely, while Terraform CLI still executes plan/apply on the machine or runner executing the command. A platform like HCP Terraform can both store state and execute operations in a remote environment depending on workspace configuration.

Therefore, using a remote backend does not mean Terraform code or provider operations automatically run on the backend service's servers. You must separately determine where state is stored, where execution happens, and which identity is used in each environment.

## 11. Common Mistakes When Selecting and Operating a Backend

### Using a local backend across multiple independent machines

Each machine may end up with its own state and no shared locking. Teams can easily generate plans from different states. Use a remote backend or design an appropriate shared state coordination workflow.

### Assuming a remote backend always provides locking

Locking depends on the backend and configuration. Check the backend documentation, enable locking if available, and grant the appropriate permissions.

### Assuming a remote backend automatically encrypts and backs up state

Encryption, versioning, and backup capabilities depend on the service and configuration. Verify actual settings rather than relying solely on the label "remote backend."

### Committing local state to Git

State can contain secrets and infrastructure data. Exclude state/backups from Git, protect backups, and inspect repository history if committed by mistake.

### Putting credentials in the backend block

Backend config can be stored in local metadata and plan files. Use credential chains, roles, or environment variables instead of hardcoding access keys.

### Using -reconfigure when migration is needed

**-reconfigure** does not transfer state from the old backend to the new backend. If you need to retain managed resources, perform a controlled migration with **-migrate-state**.

### Deleting old state before verifying migration

If remote state was not written properly, deleting local state can cause loss of resource management bindings. Keep backups and verify state list, outputs, and plan before cleaning up old data.

### Sharing a single state key across multiple root modules

Two root modules writing to the same state location can cause conflicts and manage the wrong resources. Each root module/environment needs a clearly designed and unique state location.

### Confusing remote state with the terraform_remote_state data source

**terraform_remote_state** is a data source that lets one configuration read outputs from another state. It is not the general term for a remote backend. Access permissions to the source state still need protection because readers may need access to the underlying state object.

## 12. Choosing a Backend by Scenario

| Scenario | Typically Suitable Choice | Reason |
|---|---|---|
| Learning Terraform on a laptop | Local backend | Simple initialization, no storage service needed |
| Single-person module testing | Local backend | Easy to create and tear down temporary environments |
| Team of engineers jointly managing infrastructure | Remote backend with locking | Shared state and coordinated updates |
| CI/CD deploying staging/production | Remote backend with clear permissions and auditing | Runners access the same state with controlled identities |
| Production with recovery requirements | Remote backend with versioning/backups | Better recovery and auditing capabilities |
| Environments with separate access boundaries | Separate backends/state locations | Limits permissions by environment and operations team |

This is a selection guide, not an absolute rule. Evaluate the backend service, cost, availability, compliance requirements, and operational scale of the system.

## 13. Secure Backend Operating Workflow

A standard workflow may include:

1. Choose a backend suited to the number of users, pipelines, and infrastructure criticality.
2. Pre-create storage and configure encryption, versioning, and access permissions.
3. Define a unique state location for each root module and environment.
4. Enable locking if supported by the backend.
5. Provide credentials using roles or workload identity.
6. Initialize the backend with **terraform init**.
7. If migrating from local, use **terraform init -migrate-state** and keep a backup.
8. Verify the workspace, state list, outputs, and plan after migration.
9. Commit backend configuration without secrets, along with the provider lock file.
10. Instruct all team members to run init with a consistent backend config.
11. Monitor auditing, backups, and lock failures.
12. Periodically test state recovery capabilities.

For production environments, assign clear ownership for managing the backend, access permissions, and recovery procedures. Changes to the backend or state location should be reviewed as significant infrastructure changes.

## 14. Key Takeaways

The local backend stores state on the filesystem of the machine running Terraform. It is easy to set up and suitable for learning or personal experimentation, but difficult to share consistently across multiple machines. The local backend has local locking, but it does not replace distributed locking for a team.

Remote backends store state in an external service, allowing multiple engineers and pipelines to share state according to granted permissions. Locking, workspace, encryption, and backup capabilities depend on the specific backend; each feature must be configured and verified.

When switching backends, use **terraform init -migrate-state** if you need to keep existing state. **-reconfigure** only reinitializes with the new backend configuration without migrating state. Always protect state, verify the backend/workspace, and run a plan after migration before continuing to apply infrastructure changes.
