# Local State, Remote State, and Managed Storage Models

State is the data an Infrastructure as Code (IaC) tool uses to link resource addresses in code to real infrastructure objects. State tells the tool which resources are being managed, stores observed attributes, and computes change plans for subsequent runs. Because state plays a central role in the infrastructure lifecycle, how it is stored and how access to it is controlled directly affect collaboration, safety, and recoverability of an IaC system.

An individual can start with local state on a workstation. When multiple engineers or pipelines manage a system together, state usually needs to be stored in a remote backend with access controls and operation locking. Some organizations choose a managed storage service for additional capabilities such as authorization, history, approvals, backups, and remote execution.

In the `DEVOPS_IAC_FUNDAMENTALS` module, choosing a state model must support consistent infrastructure reproduction, dependency management, drift detection, and safe deployment through CI/CD. This article uses Terraform for examples; the concepts of backends, locking, and managed state may be implemented differently in other IaC tools.

## 1. What information does state store?

When an IaC tool manages resources, it needs a way to know which logical declaration in code corresponds to which object on the platform. State preserves that relationship along with data needed for subsequent planning runs.

State typically contains:

- **Resource addresses in configuration:** for example, `example_network.main` or `example_server.app["api"]`.
- **Provider identifiers:** IDs or identifiers of real objects on the cloud or target platform.
- **Observed attributes:** configured values and provider-returned values such as IP addresses, endpoints, status, or metadata.
- **Management information:** state format version, lineage, serial, or internal metadata depending on the tool.
- **Sensitive information:** certain secret values or secret-derived data may be stored in state.

For instance, a configuration may declare a network with a desired CIDR. After creation, the provider returns the network ID. State stores the binding between `example_network.main` and the actual ID so that next time the tool can read, update, or destroy the right object.

### State does not replace configuration code

IaC code describes the desired state; state records the resources the tool manages and known attributes. State is neither a replacement for the repository nor the sole document describing design intent.

If state is lost, cloud resources do not automatically disappear, but the tool may lose track of which objects fall under the configuration's management. If code is lost while state remains, state alone also does not fully describe the desired configuration for safe ongoing maintenance.

Therefore, code and state must be managed as two related components with separate lifecycles, access controls, and backup methods.

## 2. Local State

With Terraform's default backend, state is typically stored in a `terraform.tfstate` file in the working directory. This file is created or updated after operations that write state. Terraform may create a local backup before certain state changes; exact behavior and filenames depend on the version and operation.

The local state model is suitable for:

- personal learning and experimentation on a local machine;
- small examples with a single operator;
- testing configurations in disposable sandboxes;
- developing modules before placing them into a shared backend.

### Advantages

- Quick to start without provisioning a separate backend service.
- Easy to inspect the file and understand the link between configuration and state.
- Does not rely on connectivity to a remote state service during local operations.
- Suitable for short exercises and temporary environments.

### Limitations

- Hard to share a canonical state across multiple engineers and pipelines.
- State may exist on only one machine; losing the machine or accidentally deleting the file can break management bindings.
- Does not natively provide shared locking to prevent concurrent updates by multiple people.
- Hard to enforce centralized access control, auditing, and backups.
- Easy to commit accidentally into Git if the repository lacks proper ignore rules.

Local state should not be treated as the default choice for production systems managed jointly by multiple people or pipelines. When collaboration is required, move to a remote backend with appropriate controls.

### Protecting local state files

If local state is still used:

- Do not commit `terraform.tfstate`, state backup files, or state data into repositories.
- Add appropriate ignore rules, keeping in mind that `.gitignore` does not automatically remove files committed previously.
- Restrict read permissions on the workstation and working directory.
- Use disk encryption and managed devices per organizational policy.
- Back up state securely if the resources need to be maintained.
- Never send state via chat, email, or uncontrolled shared storage.

A state file can contain sensitive values even when variables or outputs have been marked `sensitive`.

## 3. Remote State

Remote state stores state in a backend or service outside an engineer's working directory. Common examples include cloud object storage, dedicated state management services, or IaC platforms with workspaces.

A remote backend generally needs to address:

- **Durable storage:** state does not depend on a specific personal machine or runner.
- **Controlled sharing:** multiple authorized people and pipelines can share the same state.
- **Operation locking:** limits concurrent state writes that cause conflicts.
- **Security:** encryption in transit and at rest, read/write authorization, and identity control.
- **Recoverability:** versioning or backups to restore when state is modified erroneously.
- **Auditing:** logging who or which pipeline accessed or modified state and when, if supported by the backend.

### Example remote backend configuration

In Terraform, the backend is declared in the `terraform` block. The following example illustrates an S3 backend; bucket name, key, and region are sample values only:

```hcl
terraform {
  backend "s3" {
    bucket = "company-iac-state"
    key    = "payments/production/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

The S3 backend supports options for encryption, state locking, and other controls depending on the Terraform version and bucket configuration. The minimal example above does not represent a complete production configuration. Encryption, bucket permissions, versioning, and a locking mechanism appropriate for the version in use must be configured.

Authentication credentials should not be hardcoded in the backend block or committed to the repository. Prefer roles/workload identities or short-lived credentials; if secrets are needed, retrieve them from the execution environment's secret management mechanism.

### Common backend options

| Backend type | Examples | Points to evaluate |
|---|---|---|
| Object storage | Amazon S3, Azure Blob Storage, Google Cloud Storage | Bucket/container permissions, encryption, versioning, locking, and recoverability |
| Dedicated state service | Consul or IaC platform state services | Availability, locking mechanism, authorization, and service operations |
| Managed IaC platform | HCP Terraform | Workspaces, state, run history, policies, member permissions, and remote execution |
| Local backend | Local filesystem | Simple, but hard to collaborate and requires manual file protection |

Not all backends provide the same feature set. In particular, locking, versioning, and auditing depend on backend type, tool version, and configuration. Verify documentation for the backend in use rather than assuming every remote backend automatically includes all of these features.

## 4. Distinguishing remote state storage and remote execution

These two concepts often appear together, yet solve two different problems.

- **Remote state storage** refers to where state is stored and how multiple runs access that state.
- **Remote execution** refers to where IaC commands actually run: on a user's machine, a CI/CD runner, or a remote worker/service.

A team can run the Terraform CLI on a personal workstation while using a remote backend to store state. In that case, state is remote while commands still execute locally.

A service like HCP Terraform can manage state while also executing plan/apply remotely in a workspace. In that case, code, variables, permissions, and the execution environment are orchestrated by the service according to organizational configuration.

| Model | Where commands run | Where state is stored |
|---|---|---|
| Local state + local execution | User workstation | Local file |
| Remote state + local execution | User workstation | Remote backend |
| Remote state + CI execution | CI runner | Remote backend |
| Managed state + remote execution | Managed service or worker | State management service |

Choosing where state is stored does not automatically determine where commands run. When designing the architecture, evaluate execution location, network connectivity, identity, state storage location, and log/artifact storage separately.

## 5. State locking and handling concurrent operations

If two runs read and write the same state close together in time, they can overwrite or lose each other's updates. **State locking** is a mechanism that allows only one operation requiring state writes to execute at a time on the same state scope.

For example, two pipelines run apply on the `production` workspace:

1. Pipeline A acquires the lock and begins changing resources.
2. Pipeline B requests the lock and must wait or is rejected depending on the backend.
3. Once A completes and releases the lock, B can proceed.

Locking helps prevent certain state update conflicts, but it does not replace pipeline orchestration. Teams still need to limit concurrency, avoid two conflicting logical changes, and ensure plans are generated from an up-to-date state.

### Not all backends support locking the same way

Locking capability depends on the backend. Some backends support built-in locking; others require additional configuration or an external mechanism. If a backend lacks locking, another mechanism to serialize apply runs must be designed and the risks of concurrent writes understood.

In Terraform, the `-lock-timeout` option allows waiting for a lock for a period instead of failing immediately:

```shell
terraform apply -lock-timeout=5m
```

This value only adjusts the lock wait duration when the backend supports locking. It does not add locking to a backend that does not support it.

### Handling stale locks

An interrupted run can leave lock information behind depending on the backend and cause of interruption. Do not reflexively delete locks or run `force-unlock`.

Before removing a lock:

1. Identify the exact workspace/backend and lock ID.
2. Verify no apply run or process operating on state is still active.
3. Determine why the job stopped and inspect actual resource state.
4. Release the lock only when certain the owning run has terminated and procedure allows it.
5. Generate a new plan to reconcile state with infrastructure before applying further.

Removing the wrong lock can allow two runs to write state concurrently and corrupt management state.

## 6. Securing state

State is generally considered sensitive data. The `sensitive` attribute can mask certain values in displayed outputs, but that does not mean those values are excluded from state. Therefore, state access permissions must be protected at least as strictly as—or more strictly than—source code access.

### Required protection layers

- **Encryption in transit:** use TLS for connections between CLI/runners and the backend.
- **Encryption at rest:** enable backend or storage-layer encryption, managing encryption keys per policy.
- **Authorization:** separate state read, state write, backend admin, and cloud resource admin permissions where possible.
- **Identity:** use dedicated service identities per pipeline/environment, preferring short-lived credentials.
- **Download restrictions:** only authorized people and jobs should read state; avoid sharing state via uncontrolled artifact files.
- **Auditing:** log state access and modification activity when supported by the backend.
- **Lifecycle management:** set retention, versioning, backup, and secure deletion policies.

### Caution with `terraform_remote_state`

Terraform provides the `terraform_remote_state` data source to read outputs from another configuration's state. While the HCL interface only exposes published outputs, backend permissions often allow reading the entire state snapshot at the storage layer.

Therefore, `terraform_remote_state` should not be treated as a security boundary for sharing only a few outputs. If consumers only need a few values, consider publishing them through a parameter system, secret manager, or configuration store with narrowly scoped permissions.

## 7. Backup, versioning, and state recovery

State is critical data for infrastructure management. Losing or corrupting state can cause the tool to lose the ability to identify managed resources. Backups and versioning enable recovery after erroneous actions, backend faults, or operational incidents.

### Backup and versioning

With remote object storage, versioning or snapshots can be used according to backend capabilities. Define:

- backup frequency;
- retention period and how old versions are purged;
- permissions to read/restore backups;
- encryption and key management;
- how recoverability is tested periodically;
- responsible parties and approval workflow for restoration.

Backups must be protected at the same level as active state. If a backup contains secrets, copying it to a less controlled bucket or account can still cause data exposure.

### Restoring state

Restoring state is a sensitive operation because an older snapshot may not reflect current real infrastructure. Before restoring:

1. Stop or serialize runs using the state.
2. Identify the backend, workspace, and state version to restore.
3. Save the current snapshot for investigation or rollback if needed.
4. Reconcile the snapshot timestamp against infrastructure changes that occurred afterward.
5. Restore following backend/tool instructions and check permissions and locking.
6. Run plan to inspect what the tool intends to do; do not apply until changes are understood.

If restored state is older than real infrastructure, a plan may propose recreating, updating, or deleting resources unexpectedly. Controlled imports or state adjustments may be necessary before continuing.

## 8. Migrating from local state to a remote backend

When a team transitions from individual work to collaboration, existing state must be migrated to a remote backend to preserve links between resource addresses and real infrastructure.

In Terraform, the workflow typically involves:

1. Selecting a backend and creating the required bucket/container/workspace.
2. Configuring permissions, encryption, locking, versioning, and access identities.
3. Adding the backend configuration to the root module.
4. Backing up the current state securely.
5. Running `terraform init` and confirming state migration when prompted.
6. Verifying the new backend, workspace, and migrated state.
7. Running plan to confirm the tool still recognizes all resources accurately.
8. Deleting the old local copy only per retention and security procedures after verifying the new backend.

Example re-initialization command after changing the backend:

```shell
terraform init -migrate-state
```

This command instructs Terraform to migrate existing state to the new backend when appropriate. Read prompts carefully and ensure a backup exists. If you only want to reconfigure the backend without migrating state, Terraform has the `-reconfigure` option; do not swap these two modes out of habit without understanding the goal.

Do not manually edit state files or copy state that is being written concurrently. Perform migration in a controlled window, ensuring no other pipeline applies against the same state during the transition.

## 9. Workspaces, backends, and environment boundaries

Workspaces are a way for a single configuration to maintain multiple independent states. With the Terraform CLI, workspaces are often useful when the same root configuration manages multiple deployments with similar structure.

However, workspaces do not automatically create a complete security boundary. Workspaces may still share:

- the same repository and code structure;
- the same provider configuration or access permissions;
- the same backend and administration mechanism;
- the same pipeline, which could select the wrong workspace if environment variables or commands are unclear.

For production, if permission boundaries, networks, deployment schedules, or policies differ significantly, consider separate root configurations and backends, or workspaces managed by a service with explicit authorization. Do not rely solely on workspace names to protect critical resources.

| Organization pattern | When appropriate | Points to watch |
|---|---|---|
| One local state | Personal learning or experimentation | Hard to share and no centralized concurrency control |
| One remote backend, multiple keys/states | Multiple root configurations or environments needing separate state | Authorization, naming, and locking per state scope |
| Multiple workspaces in one backend | Similar deployment structure, similar permissions and policies | Avoid selecting wrong workspace and do not treat workspace name as a security boundary |
| Managed workspace/service | Need centralized state, run history, policies, and authorization | Evaluate access permissions, storage location, cost, and recoverability |

## 10. Common state commands and risk levels

Terraform provides the `terraform state` command group to inspect or modify state data. These commands must be used carefully against the right backend/workspace.

| Command | Purpose | Notes |
|---|---|---|
| `terraform state list` | List resource addresses in state | Useful for checking managed resources |
| `terraform state show <address>` | Display attributes of an object in state | Output may contain sensitive data |
| `terraform state mv <source> <destination>` | Move an object's address in state | Used when refactoring addresses; coordinate with code changes and plan review |
| `terraform state rm <address>` | Remove a management binding from state | Does not delete the real resource; tool will stop managing the object at that address |
| `terraform state pull` | Read current state from backend to stdout | Can output sensitive data; do not redirect into unprotected files |
| `terraform state push` | Push local state to backend | High risk; requires understanding lineage/serial and only used in recovery or special operations |

Do not use `state rm` as a way to delete resources; it only removes the binding in state. Do not use `state push` to overwrite an active state without verifying source, version, and locking procedures. For address changes, prefer tool-supported migration mechanisms like `moved` blocks when appropriate.

## 11. Conflicts, state loss, and handling procedures

Situations that can occur:

| Situation | Impact | Initial response |
|---|---|---|
| Two concurrent applies | State contention or conflicting resource changes | Use locking, limit concurrency, and identify the running job |
| Lost local state file | Loss of management bindings on that machine | Locate a secure backup; if none exists, evaluate controlled import and recovery |
| Accidental remote state deletion | Tool no longer knows managed resources | Restore version/snapshot; halt applies and reconcile with real infrastructure |
| State older than infrastructure | Plan may propose wrong or unwanted changes | Refresh/plan and investigate discrepancies before applying |
| Stale lock | Subsequent runs cannot write state | Verify processes, backend, and lock ID before releasing |
| Exposed state or backup | Secrets and metadata may be compromised | Revoke/rotate affected secrets, restrict access, and handle copies per incident procedure |

When a state incident happens, pause related applies. Do not create a new state and apply directly over existing resources, as the tool may create duplicates or try to replace them. Identify the right backend and snapshot, inventory real resources, and then choose a recovery or import approach.

## 12. Criteria for choosing a storage model

When selecting local state, a remote backend, or a managed state service, evaluate:

1. **Number of collaborating people and pipelines:** the more actors managing together, the clearer the need for remote state and locking.
2. **Criticality of infrastructure:** production typically needs stronger backup, versioning, auditing, and authorization than sandboxes.
3. **Security and compliance:** do state storage location, data residency, encryption, access control, and retention meet policy?
4. **Locking capability:** does the backend support appropriate locking, and how does it behave if a job is interrupted?
5. **Recoverability:** are versioning, snapshots, backups, and a tested restore procedure in place?
6. **CI/CD integration:** can runners access the backend with dedicated identities and short-lived credentials?
7. **Operations:** who manages the backend, updates, monitoring, cost, and incident response?
8. **Portability:** can state be exported, imported, or migrated when changing tools or platforms?

Local state fits personal experimentation. Remote backends fit teams needing shared state with team-managed protections. Managed state services are useful when centralized workspaces, permissions, history, and execution workflows are needed, though service dependencies and data governance requirements must be evaluated.

## 13. Safe state operation workflow

A state management workflow can include:

1. Defining state boundaries by root module, environment, or resource lifecycle.
2. Selecting a backend and configuring encryption, access control, locking, and versioning.
3. Using separate identities for local, CI, and production; avoiding shared long-lived keys.
4. Never committing state, backups, plans, or secret-containing files into repositories.
5. Serializing applies on the same state and checking locks when jobs are interrupted.
6. Backing up/versioning state per policy and testing recovery periodically.
7. Performing migrations, imports, `mv`, `rm`, or `push` through reviewed procedures with evidence retained.
8. Running plan after significant state operations to confirm the tool recognizes resources accurately before applying.

## 14. Self-check

For a team with multiple engineers and pipelines jointly managing production infrastructure, answer:

- Where is state stored? What sensitive attributes or secrets might it contain?
- Is local state still suitable when multiple people collaborate?
- What features does the remote backend provide for locking, encryption, versioning, and auditing?
- Who has read access to state, who has write access, and who administers the backend?
- Does remote state storage equal remote execution?
- When migrating backends, which backups and checks must come first?
- If state is deleted, stale, or locked, in what order will the team verify and recover?
- Are workspaces sufficient to isolate production, or are separate backend, identity, and account boundaries required?

By choosing the right storage and state governance model, teams can collaborate on a reliable state source, reduce deployment conflicts, protect sensitive data, and recover in a controlled manner when incidents occur.
