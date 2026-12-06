# Controlling State Access and Outputs Between Root Modules

Terraform state is high-value operational data: it binds resource addresses to real infrastructure and stores many attributes read by providers. Some attributes may contain sensitive information. Consequently, state read access must be treated as sensitive data access, while state write access can directly impact how Terraform manages infrastructure.

When multiple root modules share data, `terraform_remote_state` is a convenient way to read root outputs from another state. However, the backend permissions required to read state can grant access to the entire state snapshot, not just the outputs a consumer uses. A secure design separates state storage from the public module contract, applies least-privilege permissions, and publishes needed values through an appropriately scoped channel.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain why Terraform state must be protected as sensitive data.
- Distinguish state read, state write, locking, and cloud provider operation permissions.
- Design backend access by root module, environment, and owning team.
- Understand the security limits of `sensitive` for state, outputs, and plan files.
- Explain that `terraform_remote_state` exposes root outputs while backend access may allow reading the entire state snapshot.
- Design root outputs as small, stable, secret-free contracts.
- Choose among remote state, data sources, Parameter Store, secret managers, DNS, or service registries.
- Separate producer and consumer permissions between root modules.
- Design appropriate CI identities, plan/apply roles, and audit trails.
- Manage output contract changes without breaking consumers.

## 2. Why Must Terraform State Be Protected?

### 2.1. State Contains More Than Resource IDs

State stores bindings between resource addresses and remote objects, along with attributes Terraform needs to plan and manage resources. Depending on the provider and resource, state may contain:

- Resource IDs, ARNs, endpoints, IP addresses, and metadata.
- Network, IAM, database, and storage configurations.
- Attributes returned by APIs, including attributes not visible in HCL.
- Potentially sensitive values from input variables or provider attributes.
- Published root outputs from the module.

Never assume state holds only public values. Some resources can store passwords, tokens, connection strings, or other sensitive data in state depending on the provider schema and configuration.

### 2.2. State Can Contain Secrets Even When Variables Are Marked `sensitive`

`sensitive = true` instructs Terraform to mask values in many CLI and UI outputs. It does not encrypt, strip, or prevent Terraform from storing the value in state and plan files.

For example, a database password passed via a sensitive variable can still appear in the resource's state if the provider persists that attribute. Therefore, you must protect the backend, backups, saved plans, logs, and systems capable of reading state.

### 2.3. Reading State Is Also a Sensitive Permission

Anyone authorized to read state may obtain far more data than needed for a specific change. If state contains credentials, internal configurations, or infrastructure topology, read access can help an actor gather information to access systems.

State read permissions must be restricted by owner, root module, and environment, just like access to a secret store.

### 2.4. Writing State Is a High-Impact Permission

Anyone authorized to write state can alter bindings, metadata, or values Terraform uses to reconcile infrastructure. An improper state operation can cause Terraform to propose creating new resources, abandoning management, or replacing live resources.

Backend write permissions should be granted only to pipelines or operators responsible for apply and state migrations. Do not grant broad state write access to every contributor merely because they need to view plans.

## 3. Distinguishing Permission Layers

Terraform typically interacts with the backend and providers via two independent authentication flows, alongside CI and artifact access permissions.

| Permission Layer | Grants | What to Control |
|---|---|---|
| Backend read | Read state and metadata per backend | State contents may include sensitive data |
| Backend write | Write state snapshots and metadata | Can alter Terraform-managed bindings |
| Backend lock | Create, check, and release locks if supported by backend | Prevent concurrent write operations |
| Provider read | Read resources and data sources from cloud APIs | Can reveal topology and metadata |
| Provider write | Create, update, or delete resources | Directly affects live infrastructure |
| CI artifact access | Download plans, logs, or test outputs | Artifacts may contain secrets or state data |

### 3.1. Backend Credentials Differ from Provider Credentials

Backend credentials allow Terraform to access where state is stored. Provider credentials allow Terraform to call platform APIs to manage resources.

For example, an S3 backend might use one identity to read/write state objects, while the AWS provider uses a different role to create EC2 or VPC resources. The same Terraform process may require both sets of permissions; they are not automatically identical.

Never place access keys, secret keys, tokens, or passwords directly in committed backend or provider blocks. Use workload identity, role assumption, protected environments, or the platform's short-lived authentication mechanisms.

### 3.2. Plan Role and Apply Role

A plan-only job generally needs to read state, query providers, and possibly perform backend lock operations. It does not necessarily need permission to create or delete cloud resources.

An apply job needs backend permissions to read/write state and provider permissions to execute actions in the plan. Grant these rights to a protected deployment environment or dedicated identity.

Exact permission details depend on the backend. For example, a backend may require write permission for lock object metadata even when a job does not write a state snapshot. Read the backend documentation to grant accurate permissions rather than inferring them solely from command names.

### 3.3. Workspaces Do Not Automatically Create a Security Boundary

Terraform CLI workspaces separate state instances within the same root module, yet workspaces share the same HCL and provider configuration. Selecting a `prod` workspace neither grants a production identity automatically nor restricts who can read state in that workspace.

When strong access isolation is needed, separate backend keys/storage boundaries, root modules, or managed workspaces with remote service RBAC. Then enforce those boundaries with IAM/backend policies.

## 4. Protecting Backend State

### 4.1. Use a Managed Remote Backend

For teams, use a remote backend with authentication, locking, and appropriate backup/versioning instead of sharing local `terraform.tfstate` via Git or chat.

A remote backend centralizes access control and state history. However, simply moving state to a remote backend does not make it secure on its own; configure encryption, IAM, locking, logging, and recovery.

### 4.2. Encrypt at Rest and in Transit

Backends should encrypt state at rest and use TLS connections in transit. For object storage, configure encryption at rest and policies requiring HTTPS/TLS per service capabilities.

If using customer-managed encryption keys, restrict key usage permissions to identities that genuinely need to read/write state. Object read permissions and decryption permissions can be two distinct policy layers.

### 4.3. Restrict Permissions by State Key

If a backend stores multiple root modules in one bucket/container, organize key prefixes or storage boundaries by domain and environment:

```text
terraform-state/
  platform/network/terraform.tfstate
  platform/identity/terraform.tfstate
  applications/orders/dev/terraform.tfstate
  applications/orders/prod/terraform.tfstate
```

Backend policies should restrict the orders team's identity to reading/writing only the state owned by that team. The network team can publish selected outputs for consumers without granting write access to the network state.

### 4.4. Enable Versioning and Backups

Backends should provide version history or controlled state backups. Backups support recovery after erroneous state operations, yet backups also contain sensitive data and require matching access controls, encryption, and retention.

Never store state backups in repositories, public shared folders, or unrestricted artifacts. Document who is authorized to restore and the procedure for verifying the backend/workspace before restoring.

### 4.5. Use State Locking

Locking helps prevent multiple processes from writing to the same state concurrently when supported by the backend. Keep locking enabled by default during plan/apply and state operations.

Do not disable locking as a quick fix for a lock error. Identify the process holding the lock, check whether the session is still active, and force-unlock via runbook only when certain the lock is stale.

A lock protects only its corresponding state; it does not lock other states or cloud operations performed outside Terraform.

### 4.6. Audit Access

Enable appropriate audit or access logs to trace:

- Which identity read or wrote state.
- Access timestamps and accessed backend keys.
- Lock/unlock or state migration operations.
- Who downloaded plan artifacts or backups if tracking is supported.
- Changes to related IAM/backend policies.

Logs should avoid recording secrets or full state contents. Retain audit evidence per organizational retention and access rules.

## 5. Example of a Protected Backend Configuration

S3 backend example illustrating bucket, key, region, encryption, and locking:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

This example requires Terraform and backend versions supporting `use_lockfile`. Verify the pinned CLI version and separately configure bucket versioning, encryption keys, public access blocks, TLS policies, and IAM in the platform.

Do not add access keys or secrets to the backend block. Authentication must come from the environment/role or a backend-supported method.

## 6. Root Outputs as Public Contracts Between Root Modules

### 6.1. Child Module Outputs vs. Root Module Outputs

A child module's output can only be used directly by its calling module via `module.<name>.<output>`. To expose values outside a root module via state, the root module must declare its own output.

```hcl
module "network" {
  source = "./modules/network"
}

output "vpc_id" {
  description = "Shared VPC ID for applications"
  value       = module.network.vpc_id
}
```

Root outputs become part of the state snapshot and can be read by consumers via remote state or another publication mechanism.

### 6.2. Publish Only Values Consumers Need

An output contract should be small, clearly named, and stable. Examples:

- VPC ID or subnet IDs.
- Internal DNS names or service endpoints.
- ARNs/IDs of roles consumers are permitted to assume.
- Secret IDs or paths in a secret manager.
- Non-sensitive configuration results consumers need to connect.

Avoid outputting entire resource objects or full provider configurations. Consumers should receive only the attributes needed for integration.

### 6.3. Never Publish Secret Values

Do not place passwords, private keys, API tokens, database connection secrets, or credentials into root outputs for consumers to read via remote state.

If a consumer needs a secret, publish a secret reference such as an ARN, resource ID, or path. The consumer uses its own identity to read the secret value from the secret manager under least privilege.

### 6.4. Sensitive Outputs Do Not Make State Safer

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

`sensitive = true` masks the value in certain CLI/UI outputs. The value is still stored in the state snapshot and can be read by any principal with access to state. Never use sensitive outputs as a secret-sharing channel between root modules.

### 6.5. Designing Outputs with Schemas and Versioning

When many consumers depend on outputs, related values can be grouped into an object with a clear schema:

```hcl
output "network_contract" {
  description = "Network identifiers published for consumers"
  value = {
    schema_version     = 1
    vpc_id             = module.network.vpc_id
    private_subnet_ids = module.network.private_subnet_ids
  }
}
```

`schema_version` is a team-designed contract convention. When renaming keys or changing semantics, announce changes and provide a migration path for consumers.

Never put secret values inside this object. If a field is not needed by every consumer, consider a separate output or a different publication channel.

## 7. Using `terraform_remote_state` and Understanding Its Risks

### 7.1. How `remote_state` Works

`terraform_remote_state` is a data source that allows one root module to read root outputs from another root module's state.

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "company-terraform-state"
    key    = "platform/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

resource "aws_security_group" "application" {
  name        = "orders-application"
  description = "Security group for orders service"
  vpc_id      = data.terraform_remote_state.network.outputs.network_contract.vpc_id
}
```

The consumer references only the root output `network_contract.vpc_id`. The backend is configured by the data source to read the producer's state.

### 7.2. A Narrow Output Interface Does Not Mean Narrow Backend Permissions

The data source exposes root outputs to Terraform expressions, but to fetch those outputs, the consumer must access the state snapshot in the backend. Read permission on the state object can allow reading the entire state contents, including attributes not published in outputs.

Therefore, never grant state read access just because a consumer needs a VPC ID if that state also contains unrelated sensitive data.

### 7.3. Consumer State Can Persist Read Values

Data source values used in a consumer configuration can be written into the consumer's state per how Terraform manages data sources. Thus, an output read from a producer can persist inside the consumer's state.

Do not pass secrets through remote state assuming they exist only during a single read. Protect producer state, consumer state, and related plans/artifacts.

### 7.4. Remote State Does Not Create Automatic Deployment Dependencies

Terraform does not build a transaction or dependency graph across two independent root modules. The consumer reads existing outputs; it does not automatically apply the producer first.

Pipelines must define deployment order and handle contract changes. A state lock on the producer does not lock consumer state.

### 7.5. When Is `remote_state` Appropriate?

It can be suitable when:

- Consumers need a small set of non-sensitive outputs.
- Producer state is protected and consumers are permitted to read the state snapshot.
- The number of consumers is small or access permissions are clearly governed.
- The output contract is stable and follows a versioning process.

If consumers need only a few values and should not have read access to the entire state, use a publication channel with narrower permission scope.

## 8. Alternatives to `remote_state` for Publishing Data

### 8.1. Parameter Store or Configuration Registry

The producer can publish non-sensitive metadata such as VPC IDs, subnet IDs, or internal endpoints to Parameter Store/a configuration registry. Consumers need read access only to that exact path.

AWS SSM Parameter Store example:

```hcl
resource "aws_ssm_parameter" "network_contract_vpc_id" {
  name  = "/platform/network/v1/vpc-id"
  type  = "String"
  value = module.network.vpc_id
}
```

Consumer reading the value:

```hcl
data "aws_ssm_parameter" "network_vpc_id" {
  name = "/platform/network/v1/vpc-id"
}

resource "aws_security_group" "application" {
  name   = "orders-application"
  vpc_id = data.aws_ssm_parameter.network_vpc_id.value
}
```

Consumers can be granted read access to the exact parameter path without permission to read producer state. Published values require an owner, naming convention, and update process.

### 8.2. Secret Manager or Vault for Secrets

Secret values belong in a secret manager or dedicated secrets management system. The producer can publish the secret ARN, name, or path; the consumer retrieves the value using an authorized identity.

Never export secret values through Terraform root outputs, remote state, committed tfvars, or plan artifacts. Secret managers still require policies, rotation, auditing, and least privilege.

### 8.3. DNS and Service Discovery

For service endpoints, DNS or a service registry can be a better fit than remote state. Consumers resolve a stable service name instead of reading producer state.

For example, applications use `orders.internal.example` rather than reading instance or load balancer IPs from state. This reduces coupling to resource addresses and lets the producer replace underlying infrastructure without breaking the consumer contract.

### 8.4. Pipeline Variables or Artifact Contracts

CI can extract vetted outputs from a producer and pass non-sensitive values to consumers as pipeline variables or controlled artifacts.

Artifacts must carry provenance, commit/version, access controls, and retention limits. Never put state JSON or secret values into an artifact just to share an ID.

### 8.5. Choosing a Channel by Data Type

| Data | Typically Suitable Channel |
|---|---|
| VPC ID, subnet IDs, account metadata | Parameter Store/config registry, or `remote_state` when permissions align |
| Service endpoint | DNS/service discovery or registry |
| Secret value | Secret Manager/Vault and runtime identity |
| Secret reference | Access-controlled output/registry |
| Complex, versioned contract | API/config registry or versioned artifact contract |

## 9. Separating Producer and Consumer Permissions

### 9.1. Producer Owns State

The producer root module owns its resources and corresponding state. The producer team is responsible for:

- Granting backend read/write permissions to its own operators/pipelines.
- Reviewing and applying state changes.
- Publishing outputs or shareable metadata.
- Maintaining contract versions and announcing breaking changes.
- Managing backups, locking, and recovery.

Consumers should never hold write permissions to producer state or modify producer-owned resources.

### 9.2. Consumers Receive Only Required Information

Consumers need specific values to configure their resources. Prefer passing them via input variables from pipelines or reading from a publication channel.

If using `remote_state`, grant read access intentionally and recognize that permission may expose the entire state snapshot. Never grant producer state write access to consumers.

### 9.3. Read and Write Permissions Differ

Example permission matrix:

| Identity | Producer State | Consumer State | Cloud Producer Resources | Cloud Consumer Resources |
|---|---|---|---|---|
| Network plan job | Read + lock permissions | Not needed | Read-only if refresh needed | Not needed |
| Network apply job | Read/write + lock | Not needed | Network modification rights | Not needed |
| Application plan job using Parameter Store | Not needed | Read + lock permissions | Read required metadata paths | Read-only if refresh needed |
| Application apply job | Not needed | Read/write + lock | Read required metadata paths | Application modification rights |
| Security auditor | Approved read-only or audit API | Scoped read-only | Task-scoped read-only | Task-scoped read-only |

Actual matrices must follow the backend, cloud IAM, and workflow. A plan job may require write permission for lock metadata even when barred from modifying resources or state snapshots.

### 9.4. Separating Permissions by Environment

Production should have distinct backend paths, identities, and approvals from dev when security/lifecycle requirements differ. Never use one full-privilege credential across all environments.

CLI workspaces only separate state; backend policies or remote services must enforce access control. For strong isolation, use separate root modules/backend boundaries.

## 10. Secure CI/CD for State and Outputs

### 10.1. Pull Request Plan

A plan job should:

1. Use short-lived or workload identities.
2. Have read permission for the exact state and required lock permissions.
3. Have provider read permissions needed for refresh/plan.
4. Have no cloud write permissions if the job only computes plans.
5. Save plan artifacts in a download-restricted store.
6. Display a filtered summary without printing secrets or state.

### 10.2. Protected Apply

An apply job should:

- Run from a reviewed commit.
- Use a protected environment and risk-appropriate approvals.
- Use a dedicated identity with required backend/provider permissions.
- Apply the plan artifact matching the commit if the workflow uses saved plans.
- Record an audit trail of approver, identity, backend/workspace, and result.
- Restrict state write permissions to the responsible pipeline.

### 10.3. Protecting Plan Files

Saved plans can contain sensitive values even when the CLI masks certain outputs. Plan JSON can reveal even more data than text format.

Never commit `.tfplan`, plan JSON, or state files to Git. Restrict artifact downloads, encrypt storage, set short retention, and expire artifacts per policy.

### 10.4. Never Use Outputs to Pass Secrets Across Jobs

Do not run `terraform output -json` and pipe all outputs into public logs or artifacts. Output JSON can include sensitive values in plaintext for any process with access.

If a job needs a secret, fetch the secret directly from the secret manager using the job's identity. Pass secrets via secure environment/secret channels, not Terraform outputs.

### 10.5. Auditing Cross-Root Dependencies

When a consumer depends on a producer, CI should record:

- Producer root module and contract version/commit.
- Consumed output or parameter path.
- Consumer root module and commit.
- Identity that read the contract.
- Deployment order and approval status.

This establishes traceability when a producer changes a subnet, endpoint, or role and consumers are affected.

## 11. Versioning Outputs Between Root Modules

### 11.1. Outputs Are a Public Interface

When a root module publishes outputs to multiple consumers, output names, types, and semantics form a contract. Renaming keys, changing a map to a list, or changing value semantics can break consumers.

### 11.2. Adding Outputs in a Compatible Way

Adding a new output is usually less breaking than removing or altering an existing one. Still, review whether the new output exposes sensitive data or expands access scope.

### 11.3. Deprecate Before Removing

When removing an old output:

1. Identify all consumers using the output.
2. Publish the new output while keeping the old output during the transition window.
3. Update consumers in deployment order.
4. Confirm no consumers still depend on the old output.
5. Remove the old output in a reviewed and announced change.

### 11.4. Explicit Contract Versioning

For complex contracts, use a schema version or path version such as `/platform/network/v1/...`. Never alter semantics within the same version without notice.

Versioning does not replace access control. A `v1` parameter path still requires IAM policies and auditing.

## 12. Cross-Root Data Sharing Design Process

1. Identify the producer and resource owner of the data.
2. List the exact values consumers need, rather than exposing entire resource objects.
3. Classify each value as public metadata, sensitive metadata, or secret.
4. Choose a publication channel: `remote_state`, Parameter Store, secret manager, DNS, service registry, or pipeline contract.
5. If using `remote_state`, evaluate full-state read permissions and sensitive state contents.
6. Design small, stable, documented root outputs.
7. Grant producer read/write and consumer read permissions under least privilege.
8. Separate backend/provider identities and plan/apply roles.
9. Define contract version, owner, and migration path.
10. Configure CI identities, approvals, artifact protection, and auditing.
11. Test consumers against published contract data.
12. Monitor access logs and review permissions periodically.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking state only contains IDs | Overlooks secrets/sensitive metadata stored in state | Protect state as sensitive data |
| Treating `sensitive` as encryption | Secrets remain in state/plans | Encrypt backend and restrict access |
| Granting consumers full state read access just for one ID | Consumers can read the entire state snapshot | Use parameter/config registry or a narrower channel |
| Putting passwords in root outputs | Secrets spread into state and consumers | Publish only secret references |
| Using `remote_state` as a secret manager | Expands who can read secrets | Use a secret manager with dedicated identities |
| Granting consumers write access to producer state | Can corrupt producer bindings | Grant read access only to published data |
| Sharing credentials across dev/prod | One identity can affect multiple environments | Separate identities, backend policies, and approvals |
| Committing plans/state/backups | Leaks information and widens access | Store artifacts in protected storage with limited retention |
| Printing output JSON to logs | Sensitive outputs can appear in plaintext | Never dump all outputs; filter public fields |
| Not versioning output contracts | Producer changes break consumers | Add new outputs, deprecate, and migrate cleanly |
| Confusing state locking with access control | Locks do not restrict who reads state | Use dedicated IAM/backend RBAC |

## 14. State and Outputs Security Checklist

- [ ] State stored in a managed remote backend.
- [ ] Backend encryption at rest and TLS in transit enabled per requirements.
- [ ] IAM restricts permissions by root module, environment, and owner.
- [ ] State read permission treated as sensitive data access.
- [ ] State write permission granted only to responsible operators/pipelines.
- [ ] Backend locking enabled and never disabled during routine operations.
- [ ] Versioning/backups have clear retention and restore permissions.
- [ ] Audit logs capture state access and policy changes.
- [ ] Backend credentials and provider credentials managed separately.
- [ ] Plan role has no cloud write permissions unless required.
- [ ] Apply role uses protected environments and appropriate approvals.
- [ ] Root outputs publish only data consumers need.
- [ ] No secret values in root outputs or `remote_state` contracts.
- [ ] `sensitive` is not mistaken for encryption or non-storage in state.
- [ ] `terraform_remote_state` evaluated against full-state read permissions.
- [ ] Consumers hold read access only to required publication paths.
- [ ] Secret values fetched from secret manager via separate identities.
- [ ] Output contracts have owners, schema/version, and migration paths.
- [ ] Plan/state/JSON/log artifacts protected with retention policies.
- [ ] State, backups, and saved plans never committed to Git.

## 15. Self-Assessment Questions

1. Why must Terraform state be protected as sensitive data?
2. Where does `sensitive = true` mask values, and what does it fail to protect?
3. How do backend credentials differ from provider credentials?
4. Why does state read permission carry high security risk?
5. How do plan job permissions differ from apply job permissions?
6. What data does `terraform_remote_state` provide to a consumer?
7. Why can remote state read permissions be broader than the root outputs a consumer actually uses?
8. Why should secret values not be passed via root outputs?
9. When is Parameter Store or a service registry preferable to `remote_state`?
10. How does a secret reference differ from a secret value?
11. Why do workspaces not automatically provide backend RBAC?
12. How do you version output contracts without breaking consumers?

Learners are ready to design data sharing across root modules when they can restrict backend access by owner, protect state and plans as sensitive data, publish minimal outputs, and choose sharing channels matching each value's sensitivity.
