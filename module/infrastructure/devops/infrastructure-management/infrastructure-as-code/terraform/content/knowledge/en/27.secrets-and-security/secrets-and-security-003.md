# Providing Credentials Through Workload Identity or an Appropriate Secret Store

Terraform needs to authenticate with target platforms to read and modify infrastructure. Applications running on that infrastructure also need credentials to access databases, APIs, or other services. These two needs occur at different times and belong to different identities: the **Terraform execution identity** used during plan/apply, and the **workload identity** used while the application is running. Application secrets can be stored in a secret manager and read by the workload only when needed.

A secure design favors workload identities and short-lived credentials, scopes permissions to the task, and uses an appropriate secret store for values that cannot be replaced by identity alone. Terraform should create or configure permission boundaries, policies, and secret references; it should not turn state, plans, or HCL into long-term storage for passwords and access keys.

Within the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, providers, resources, and modules may all require credentials at different stages. This lesson belongs to the **Secrets and Security** chapter and covers issuing credentials for Terraform runners and workloads, integrating workload identity/OIDC, accessing secret managers, limiting sensitive data flowing through state, and organizing rotation alongside CI/CD.

## 1. Distinguishing Terraform Identity and Workload Identity

A system typically has at least two groups of identities:

- **Terraform execution identity:** the identity used by a runner, developer workstation, or Terraform execution service to call cloud APIs, read backends, and create/update resources.
- **Workload identity:** the identity used by an application, container, VM, or job to call APIs and read data during operation.

Never share a single credential for both purposes. If an application is compromised, infrastructure deployment credentials could allow modifying networks, IAM, or deleting resources. Conversely, a credential that only reads an application secret should not have permission to alter the entire infrastructure.

| Attribute | Terraform execution identity | Workload identity |
|---|---|---|
| Principal | CI runner, Terraform Cloud/Enterprise agent, or operator | VM, container, pod, function, or application |
| Timing | init, plan, refresh, apply, reading/writing backend | While the application or job executes |
| Typical permissions | Read and modify resources within deployment scope | Read only the secrets/APIs the workload requires |
| Lifecycle | Per job or deployment session | Per workload instance or runtime session |
| Preferred credential source | OIDC federation, runner workload identity, short-lived credentials | Managed identity, service account identity, role attached to workload |
| What to avoid | Long-lived access keys in HCL or repositories | Sharing infrastructure admin credentials |

Additional identities may exist for backend state, secret rotation jobs, monitoring agents, or deployment controllers. Define each identity by task and grant separate permissions.

### 1.1. Two Authentication Paths

High-level diagram:

```mermaid
flowchart TD
    A["CI runner or Terraform agent"]
    B["OIDC identity provider"]
    C["Cloud IAM: exchange token for short-lived credentials"]
    D["Terraform provider"]
    E["Cloud control plane and backend"]
    F["Workload: VM, pod, or service"]
    G["Workload identity endpoint"]
    H["Cloud IAM: issue token for role"]
    I["Secret manager or target API"]
    A --> B --> C --> D --> E
    F --> G --> H --> I
```

Terraform's path serves infrastructure management operations. The workload's path serves the application at runtime. A workload can use its identity directly to access the secret manager without Terraform needing to read the secret value.

## 2. Preferring Workload Identity and Short-Lived Credentials

Workload identity enables a workload to prove its identity via a platform-issued mechanism and receive time-limited tokens or credentials. Teams do not have to create and distribute a static access key for each instance or pod.

Common models:

- **AWS:** IAM roles for EC2 instance profiles, EKS Pod Identity, or IAM Roles for Service Accounts (IRSA).
- **Azure:** Managed Identity for VMs, App Service, Functions, or supported workloads; Workload Identity for Kubernetes.
- **Google Cloud:** service accounts attached to workloads, Workload Identity Federation for workloads outside Google Cloud.
- **Kubernetes and other platforms:** service account tokens bound to an identity provider or controlled secret broker.

Short-lived credentials are usually issued automatically, have a bounded lifetime, and are refreshed by the SDK or runtime. If a token is exposed, the window of misuse is shorter than with a long-lived access key, though permissions must still be revoked or disabled during an incident.

### 2.1. Benefits of Identity Federation

Identity federation establishes trust between an identity provider and cloud IAM. For example, a CI runner obtains an OIDC token from the CI system; the cloud verifies the issuer, audience, and claims before allowing the token to assume a role.

Benefits:

- No need to store long-lived cloud access keys in the CI secret store.
- Permissions can be bound to a specific repository, branch, environment, or workflow.
- Cloud credentials are issued short-lived for a single job.
- Audit logs can correlate activity with the role and workload identity.
- Permissions can be revoked by updating the trust policy or role assignment.

Federation does not mean every job is trustworthy. Strictly constrain which tokens are accepted and never allow pull requests from untrusted sources to assume production roles.

### 2.2. Constraining Trust Policies

Trust policies should restrict:

- The exact issuer of the identity provider.
- The audience the token was issued for.
- Permitted repositories or projects.
- Permitted branches, tags, or protected environments.
- Workflow or service account if the platform provides appropriate claims.
- Target role and cloud account/subscription/project scope.

Do not merely verify that a token is validly signed. A valid token from another repository or an unprotected branch remains a risk if the trust policy is overly broad.

### 2.3. Distinguishing Authentication and Authorization

Authentication determines who the workload or runner is. Authorization determines what that identity is permitted to do.

A valid token does not equate to permission to access every resource. Configure IAM roles, policies, role assignments, or ACLs under least privilege. Do not grant administrator permissions just to resolve an access denied error without identifying the required API actions and resource scope.

## 3. Providing Credentials to Terraform Providers via OIDC or Workload Identity

Terraform providers typically use an SDK credential chain or the provider's native authentication mechanism. Prefer having the runner obtain short-lived credentials before running Terraform, then letting the provider use the appropriate credential chain.

### 3.1. AWS Provider with Short-Lived Roles

Provider configuration example:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_account_id]

  assume_role {
    role_arn = var.terraform_deploy_role_arn
  }
}
```

In a CI OIDC model, the runner receives a token from the identity provider and uses the appropriate role assumption mechanism to obtain temporary AWS credentials. The provider uses the AWS SDK credential chain or configured role assumption. Specific token setup depends on the CI system and provider version.

Do not put `aws_access_key` or `aws_secret_key` in HCL. Avoid creating long-lived IAM user keys for pipelines when the CI platform supports OIDC federation.

### 3.2. AzureRM Provider with OIDC

The AzureRM provider supports authentication methods based on service principals and OIDC. A configuration can declare:

```hcl
provider "azurerm" {
  features {}

  use_oidc        = true
  client_id       = var.deployment_client_id
  tenant_id       = var.tenant_id
  subscription_id = var.subscription_id
}
```

The runner needs an OIDC token matching the federated credential configured in Microsoft Entra ID. Environment variables and provider attributes must follow the documentation for the AzureRM version in use.

Do not embed client secrets in the provider block when federated identity is available. Verify that the federated credential binds the exact issuer, subject, and audience of the pipeline.

### 3.3. Google Provider with Application Default Credentials

The Google provider can use Application Default Credentials (ADC). For CI outside Google Cloud, configure Workload Identity Federation so the runner exchanges an OIDC token for credentials accepted by Google Cloud.

Provider example without a service account key:

```hcl
provider "google" {
  project = var.project_id
  region  = var.region
}
```

The runner sets up ADC using the external account configuration created for Workload Identity Federation. The Google provider uses ADC to authenticate.

Avoid storing JSON service account key files in repositories or runner images. If a legacy system requires a key, restrict its permissions, lifetime, storage, and rotation, and plan a migration to federation.

### 3.4. Verifying the Right Identity Before Plan/Apply

Before deploying, verify:

- Target account, tenant, subscription, or project.
- Assumed role or service principal.
- Backend state read/write permissions.
- Provider permissions for managed resources.
- Whether the job or branch is authorized to deploy to that environment.
- Whether credentials have an expiration and refresh properly.

You can run the cloud CLI's identity check command in a CI preflight step. Do not print access tokens, secrets, or credential contents to logs. If the identity does not match the expected environment, halt the pipeline before running plan/apply.

## 4. Assigning Identities to Workloads at Runtime

Terraform can create resources and assign identities to workloads. The application then uses the platform's SDK or metadata/token endpoint to obtain short-lived credentials.

### 4.1. AWS: Roles Attached to Compute or Pods

For EC2, an instance profile binds an IAM role to the instance. The application uses the AWS SDK to obtain temporary credentials through the platform-provided mechanism.

For EKS, EKS Pod Identity or IRSA attaches an IAM role to a Kubernetes service account. Pods receive only the permissions of the linked role rather than sharing a broad node role.

Principles:

- Each application or workload group has an appropriate role.
- Trust policies restrict the required service account, cluster, and namespace.
- IAM policies permit only the necessary operations on secrets/APIs.
- Do not mount static access keys into containers.
- Do not use the node role as the default permission for all pods when dedicated identity mechanisms exist.

### 4.2. Azure: Managed Identity and Workload Identity

Managed Identity allows Azure resources to receive platform-managed identities. Workloads can be granted access to Key Vault or Azure services through role assignments.

For Kubernetes on Azure, Workload Identity links a Kubernetes service account to a federated identity credential in Microsoft Entra ID. The pod obtains a token via federation, then uses the SDK to access services.

Do not store client secrets in manifests or ConfigMaps. If an application needs a secret, grant read permission for that exact secret or secret scope to the application's identity.

### 4.3. Google Cloud: Service Accounts and Workload Identity

On Google Cloud, workloads can run under a service account attached to compute resources. With GKE, Workload Identity Federation for GKE allows a Kubernetes service account to act as a Google Cloud service account or receive direct permissions under the supported model.

Applications use ADC and Google client libraries to retrieve credentials. There is no need to distribute JSON service account keys to individual pods.

### 4.4. Do Not Share Identities Across Unrelated Workloads

If multiple applications share a single identity, audit logs struggle to identify which workload performed an action, and the blast radius of an incident widens.

Separate identities by:

- Application or service.
- Development, staging, and production environments.
- Tasks such as reading secrets, writing data, or administration.
- Namespace or service account.
- Data sensitivity level.

Only share an identity when workloads genuinely share the same trust boundary and permission requirements.

## 5. Choosing an Appropriate Secret Manager

Workload identity solves identity; a secret manager stores and distributes secret values when needed. Typical values stored include database passwords, API tokens, private keys, webhook secrets, and external system credentials.

Common options:

| Platform | Service | How Workloads Access |
|---|---|---|
| AWS | AWS Secrets Manager or Systems Manager Parameter Store (SecureString) | IAM role and AWS SDK/API |
| Azure | Azure Key Vault | Managed Identity or Workload Identity |
| Google Cloud | Secret Manager | Service account/Workload Identity and API |
| Cross-platform | HashiCorp Vault or an appropriate secret broker | Workload auth method and policy |

Choose a secret store based on:

- Where workloads run and supported identity providers.
- Rotation, versioning, and audit requirements.
- Per-secret/per-path access control.
- Synchronization capabilities with the runtime or orchestrator.
- Availability, latency, quotas, and cost.
- Backup, recovery, and incident handling approaches.
- Regional residency or data compliance requirements.

Do not pick a secret manager merely because Terraform has a data source for it. What matters is that workloads can access it securely at runtime without unnecessarily copying secrets through Terraform state.

## 6. Let Terraform Manage References and Permissions; Let Workloads Read Secrets at Runtime

A commonly effective architecture pattern has Terraform create the secret container, IAM policy, and workload identity; a separate secure process writes the secret value; and the application uses its identity to read the secret at runtime.

Example of Terraform creating a secret container on AWS:

```hcl
resource "aws_secretsmanager_secret" "database" {
  name                    = "production/application/database"
  description             = "Database connection details for the application"
  recovery_window_in_days = 30
}

resource "aws_iam_policy" "read_database_secret" {
  name = "application-read-database-secret"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = aws_secretsmanager_secret.database.arn
    }]
  })
}
```

This example illustrates only secret metadata and policy. The role must be attached to the workload identity per the platform's deployment mechanism. The secret value is written by a separate secure workflow, not passed through HCL.

Terraform can pass the ARN or resource identifier into the workload configuration:

```hcl
resource "aws_ecs_task_definition" "app" {
  family = "application"

  container_definitions = jsonencode([
    {
      name  = "app"
      image = var.application_image
      secrets = [{
        name      = "DATABASE_CREDENTIAL"
        valueFrom = aws_secretsmanager_secret.database.arn
      }]
    }
  ])
}
```

In this example, the task execution role or task role needs appropriate permissions depending on whether the platform's agent/runtime or the application itself fetches the secret. Identify clearly which component calls Secrets Manager.

### 6.1. Distinguishing Secret References and Secret Values

- **Secret reference:** ARN, resource ID, secret name, or path; usually safe to include in HCL if it contains no sensitive information.
- **Secret value:** password, token, private key, or sensitive string; avoid placing in Terraform state and plans.
- **Secret metadata:** name, description, tags, rotation policy; can be managed by Terraform as required.
- **Secret version:** version of the secret value; determine which system owns creation and rotation.

A secret reference is usually enough for the workload to know where to fetch data. Terraform does not need to read the secret value just to forward it into another configuration if the runtime can access the secret manager itself.

### 6.2. When Does Terraform Need to Read a Secret Value?

There are cases where a provider or API requires a secret value at provisioning time. Before using a data source to read a secret, determine:

- Will the value be written into Terraform state?
- Will the value appear in saved plans or plan JSON?
- Does the provider support write-only arguments or ephemeral values?
- Can the workload read the secret at runtime instead?
- Can a dedicated process outside Terraform provide the value?

Without an appropriate mechanism to prevent persistence, do not read secret values through Terraform merely for convenience.

## 7. Understanding Secret Risks in Variables, Data Sources, State, and Plans

Marking a variable `sensitive` instructs Terraform to mask the value in certain CLI outputs, but does not automatically exclude the value from state or saved plans.

Example:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}
```

When the value is passed into a standard resource argument, the provider can write that value to state. Saved plans can also contain sensitive data. Therefore:

- Do not treat `sensitive = true` as encryption.
- Do not commit state, plans, or plan JSON.
- Restrict state and artifact read permissions.
- Use a backend with encryption at rest and TLS.
- Do not print secrets via outputs, debugging, or shell traces.
- Do not store secrets in committed `.tfvars` files.
- Prefer ephemeral/write-only when Terraform and the provider support the use case.

### 7.1. Data Sources Reading Secrets Do Not Remove Secrets from State

Example of reading a secret value via a data source:

```hcl
data "aws_secretsmanager_secret_version" "database" {
  secret_id = var.database_secret_arn
}
```

The `secret_string` attribute can be used in configuration, but the read value can appear in state or plans depending on the path and provider schema. Marking an output or variable `sensitive` only masks certain displays; it does not stop Terraform from persisting the value.

If the application can read the secret directly using its IAM role, pass the secret ARN/reference and let the application retrieve the value at runtime.

### 7.2. Do Not Pass Secrets Through Outputs

Do not create outputs containing passwords or tokens just so a module caller can receive the value:

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Sensitive outputs can still be stored in state. Export only non-sensitive references if callers need to know where the secret resides.

### 7.3. State and Plans Must Be Protected as Sensitive Data

State can hold many attributes read by providers, including secret values if the resource schema stores them. Saved plans and JSON plans can also contain configuration data or sensitive values.

Apply:

- A remote backend with encryption at rest, TLS, and IAM controls.
- State read permissions separated from regular source code read permissions.
- Access auditing and state change tracking.
- Versioning/backups with appropriate retention and access controls.
- Plan artifacts shared only with authorized reviewers.
- Never post state/plans to issues, chat, or public logs.
- Treat state backups as sensitive copies; do not commit to Git.

## 8. Ephemeral Values and Write-Only Arguments

Recent Terraform releases add mechanisms to reduce storing temporary data in state and plans. Use them only when the CLI version and provider resource actually support them.

### 8.1. Ephemeral Variables and Ephemeral Resources

Terraform supports ephemeral values starting in version 1.10. Ephemeral variables can be declared so their values are not saved in state or plans:

```hcl
variable "temporary_api_token" {
  type      = string
  sensitive = true
  ephemeral = true
}
```

Ephemeral values can only be used in Terraform-permitted contexts. They are not a way to make every Terraform variable unpersisted; language reference restrictions must be followed.

Terraform also supports ephemeral resources when a provider implements the corresponding schema. They fit data needed only for a single operation, such as a short-lived token fetched during apply.

### 8.2. Write-Only Resource Arguments

Terraform 1.11 added support for write-only arguments in resource schemas. A provider can expose an argument that accepts a value on create/update without reading that value back into state.

Conceptual example:

```hcl
resource "example_database" "main" {
  name        = "application"
  password_wo = var.temporary_database_password
}
```

Here `password_wo` is an illustrative name for a write-only argument; the actual name depends on the provider and resource. Do not invent a `_wo` suffix if the provider schema does not define it.

Write-only arguments may require an additional version or trigger field so Terraform knows when to resend a new value. Read the documentation for the exact resource and verify plan behavior before using it.

### 8.3. Do Not Confuse `sensitive`, `ephemeral`, and Write-Only

| Mechanism | Effect | Automatically Prevents Storage in State/Plans? |
|---|---|---|
| `sensitive = true` | Masks certain values in CLI output | No |
| `ephemeral = true` | Marks value as temporary, usable only in permitted contexts | Yes, within ephemeral rules |
| Write-only argument | Sends value to provider without reading it back into state | Yes, if implemented properly by provider schema |
| Secret manager reference | Supplies location for workload to fetch secret | Contains no secret value if only the reference is passed |

New mechanisms do not replace access controls, encryption, auditing, or rotation. Verify Terraform CLI, provider, and resource versions before designing around these features.

## 9. Delivering Secrets to Workloads at Runtime, Not via Provisioners

Avoid passing passwords, tokens, or private keys into `user_data`, `local-exec`/`remote-exec` provisioners, template files, or command lines if the workload can fetch secrets directly using its identity.

Example of what to avoid:

```hcl
resource "aws_instance" "app" {
  user_data = var.bootstrap_script
}
```

Do not interpolate secret values into `bootstrap_script`. Values can be written to state, plans, instance metadata, cloud-init logs, or observability systems. Removing them from HCL later does not guarantee all copies are gone.

Safer pattern:

1. Terraform attaches a workload identity to the instance or service.
2. Terraform passes a non-sensitive secret reference into runtime configuration.
3. The application uses the SDK to authenticate via its identity.
4. The application fetches the secret from the secret manager when needed.
5. The secret is kept in memory only as needed and never written to logs.
6. The runtime refreshes or reloads the secret when rotation occurs.

If a workload must receive a secret at startup, use the platform's secret injection mechanism or a controlled secret volume. Avoid putting secrets into images, source repositories, environment dumps, or inspectable process arguments.

## 10. Least Privilege and Separation of Duties

Permissions for the Terraform deployer and workloads should be separated.

Example permission matrix:

| Identity | Required Permissions | Permissions to Avoid |
|---|---|---|
| Terraform CI deployer | Read backend, manage resources in assigned stack, assign roles within allowed scope | Reading all application secrets when unnecessary |
| Workload application | Read specific secrets and call required APIs | Creating/deleting networks, IAM roles, or backend state |
| Secret rotation job | Create new secret versions and update metadata/rotation state | Admin rights over the entire cloud account |
| Break-glass operator | Controlled and audited emergency access | Using these credentials in routine pipelines |

### 10.1. Restrict Secret Read Permissions

Policies should scope down to the exact secret ARN, Key Vault secret, or Secret Manager resource required. Avoid granting wildcards across an entire secret store if the application only needs a few values.

If a workload only needs to read a secret, do not grant create, modify, or delete permissions on the secret. Rotation permissions should belong to a separate identity.

### 10.2. Restrict Identity Creation and Assignment Permissions

The Terraform deployer may need to create roles or attach policies, which are sensitive permissions. Restrict `iam:PassRole`, role assignments, or service account impersonation to permitted roles.

If the deployer can attach an overly broad admin role to a workload, least-privilege boundaries collapse. Control both identity creation and identity attachment to resources.

### 10.3. Separate Environments

Development, staging, and production should use distinct identities, secret paths, and policies. Do not use production secrets in tests or pull request previews.

Secret names should reflect environment and application scope, while avoiding secret data in names or tags. Access must be enforced by policies, not merely naming conventions.

## 11. Rotation, Versioning, and Credential Revocation

Secure credentials require a clear lifecycle. Rotation is not just generating a new value; the workload must pick up the new value and the old credential must be revoked on schedule.

Reference rotation workflow:

1. Create a new secret version in the secret manager.
2. Update or shift the alias/stage to the new version per service mechanics.
3. Confirm the workload can read and use the new credential.
4. Monitor authentication errors and health checks.
5. Revoke the old credential after confirming a successful cutover.
6. Log audit events and the rotation timestamp.
7. Confirm Terraform does not attempt to overwrite versions managed by the rotation service.

For databases, a dual-credential strategy or overlap period may be needed to avoid downtime. For API tokens, verify whether the external provider allows two tokens to coexist during cutover.

### 11.1. Automated Rotation and Terraform

If the secret manager has a rotation lambda/job, determine which system owns the secret value and version. Terraform can manage the rotation schedule, policy, and secret metadata; the rotation service manages the value if that is the chosen design.

Do not let `terraform apply` continuously reset the old secret value after each rotation. Avoid placing rotated values in HCL or long-lived variables just to keep plans clean.

### 11.2. Revocation During an Incident

When credential exposure is suspected:

- Revoke or disable the credential and associated sessions.
- Create a new credential and update workloads.
- Inspect audit logs to determine usage scope.
- Check state, plans, CI logs, artifacts, and copies that may have contained the secret.
- Restrict access or delete copies per retention/incident response procedures.
- Review trust policies, IAM permissions, and pipeline access.
- Document the root cause and measures to prevent recurrence.

Deleting a secret from source code does not remove it from Git history, state versions, backups, or artifacts. Handle every storage location and rotate the exposed value.

## 12. Managing Credentials in CI/CD

CI/CD is a critical trust boundary because pipelines can read source, receive tokens, and modify infrastructure.

A pipeline should:

- Use OIDC federation or short-lived credentials whenever possible.
- Allow only protected branches/environments to deploy to production.
- Never grant production identities to pull requests from forks or untrusted sources.
- Separate source-checking jobs from jobs permitted to apply.
- Scope token permissions per job and audience.
- Use managed, up-to-date runners.
- Disable shell tracing when handling secrets.
- Never print environment variables or tokens to logs.
- Protect plan/state artifacts and limit retention.
- Record commit, workflow, actor, and cloud role in audit logs.

### 12.1. Separating Plan and Apply

Pipelines can be split:

```mermaid
flowchart TD
    A["Pull request"]
    B["fmt, validate, static scan"]
    C["Plan with read-only or minimal-privilege identity"]
    D["Review plan and policy"]
    E["Protected approval"]
    F["Apply job receives OIDC token"]
    G["Cloud IAM issues short-lived credentials"]
    H["Terraform provider executes changes"]
    A --> B --> C --> D --> E --> F --> G --> H
```

Plan permissions are not always purely read-only: providers may need to read many resources and data sources, backends need state access, and some refresh APIs have specific behaviors. Determine actual required permissions from the provider/backend rather than assuming every plan needs only simple read rights.

The apply job receives credentials only after approval and policy gates succeed. Do not reuse credentials from source-checking jobs.

### 12.2. Protecting Tokens in Logs and Artifacts

Avoid the following practices:

- `set -x` or shell debugging when environment variables contain secrets.
- `terraform output -raw` printing secrets to logs.
- Passing tokens in command-line arguments if process lists are visible.
- Including JSON credential files in artifacts.
- Writing secrets to provider debug logs.
- Posting plan JSON to locations without access controls.

CI log masking is an auxiliary safeguard, not an absolute guarantee. Encoded, sliced, or transformed secrets may evade masking patterns.

## 13. Common Credential Provisioning Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Terraform runner needs long-lived access keys | Federation or credential chain not configured | Set up OIDC/workload identity |
| OIDC token rejected | Mismatched issuer, audience, subject, or trust policy | Compare actual claims and restrict trust |
| Terraform accesses the wrong account | Credential chain picks up another default identity | Check identity, account allow-list, and role |
| Workload reads too many secrets | IAM policy uses wildcards or shared role | Separate identities and restrict resource scope |
| Secret appears in state | Secret read via data source or passed to persisted argument | Switch to runtime retrieval, or ephemeral/write-only if supported |
| Secret masked in CLI but present in artifacts | Confused `sensitive` with non-persistence | Protect state/plans and redesign data flow |
| After rotation, plan wants to revert to old secret | Both Terraform and rotation service own the value | Assign a single owner for secret versions |
| Pod cannot obtain token | Misconfigured service account or federation mapping | Verify namespace, audience, trust, and role binding |
| CI pull request can assume production role | Trust policy overly broad | Bind branch, repository, environment, and workflow |
| App works only after restart | Runtime does not reload secrets | Design refresh/reload or rolling restarts |
| Credential exposed in `user_data` | Secret interpolated into bootstrap script | Switch to identity and runtime secret retrieval |
| Access denied after separating roles | Missing specific action or resource scope | Inspect audit/API errors and grant exact least privilege |

## 14. Secure Credential Design and Implementation Process

Follow this sequence:

1. **Inventory requirements:** identify Terraform providers, backends, workloads, and services needing access.
2. **Classify data:** distinguish identities, temporary tokens, secret values, secret references, and metadata.
3. **Select identity providers:** use OIDC federation, managed identities, or service account identities matching the platform.
4. **Design trust:** restrict issuer, audience, repository, branch, environment, namespace, or service account.
5. **Design permissions:** separate deployers, workloads, and rotation jobs; apply least privilege.
6. **Choose a secret manager:** define secret paths, owners, auditing, versioning, rotation, and recovery.
7. **Design runtime flow:** workloads fetch secrets via identity when needed; pass references through Terraform.
8. **Evaluate state/plans:** inspect provider schemas, data sources, and `sensitive`, `ephemeral`, and write-only support.
9. **Integrate CI/CD:** separate jobs, protect branches/environments, scope tokens, and protect artifacts.
10. **Test:** confirm correct identity, sufficient yet bounded permissions, and verify rotation and revocation.
11. **Monitor:** audit access, secret versions, token issuance, and authentication errors.
12. **Drill incidents:** test revocation, rotation, and locating copies of sensitive data.

## Checklist

- [ ] Terraform execution identity separated from workload identity.
- [ ] OIDC federation, managed identity, or short-lived credentials preferred.
- [ ] Trust policies restrict issuer, audience, and appropriate subject/claims.
- [ ] Pull requests from untrusted sources do not receive production credentials.
- [ ] Providers use credential chains or federation; no access keys in HCL.
- [ ] Workloads have dedicated identities aligned with trust boundaries.
- [ ] Secret read permissions scoped to the exact secret and environment.
- [ ] Terraform manages secret references/policies where appropriate; workloads fetch values at runtime.
- [ ] Evaluated whether data sources or resource arguments write secrets into state/plans.
- [ ] Did not confuse `sensitive` with a non-storage mechanism.
- [ ] Ephemeral values and write-only arguments used only when supported by Terraform/providers.
- [ ] No secrets passed via `user_data`, provisioners, outputs, or logs.
- [ ] Backends, state, plans, and backups encrypted and access-controlled.
- [ ] Rotation, versioning, auditing, and credential revocation processes established.
- [ ] CI separates source-checking jobs from jobs permitted to apply.
- [ ] Tested accurate identity, least privilege, and post-rotation behavior.
- [ ] Process defined for handling state, artifacts, and logs if a secret is exposed.

## References

- [Terraform: Manage Sensitive Data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
- [Terraform: Ephemeral Values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data/ephemeral)
- [Terraform: Provider Configuration](https://developer.hashicorp.com/terraform/language/providers/configuration)
- [AWS: IAM Identity Providers](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers.html)
- [AWS Secrets Manager](https://docs.aws.amazon.com/secretsmanager/latest/userguide/intro.html)
- [Azure Managed Identities](https://learn.microsoft.com/entra/identity/managed-identities-azure-resources/overview)
- [Azure Key Vault](https://learn.microsoft.com/azure/key-vault/general/overview)
- [Google Cloud Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation)
- [Google Cloud Secret Manager](https://cloud.google.com/secret-manager/docs/overview)
- [HashiCorp Vault: Authentication](https://developer.hashicorp.com/vault/docs/auth)
