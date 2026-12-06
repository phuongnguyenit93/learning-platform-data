# Managing Access Permissions, Service Identities, and Bootstrap Data

## Objectives

A virtual machine or workload needs an identity to call cloud APIs, read secrets, write logs, access object storage, or connect to internal services. At the same time, when a machine is created, it typically requires initialization steps such as installing agents, creating directories, configuring services, and registering health checks. If long-lived access keys, passwords, or private keys are embedded directly into Terraform or user data, that information can appear in state, plans, metadata, logs, or backups.

Terraform can create service identities, attach policies, and bind those identities to compute resources. Infrastructure should assign an identity to the workload so the workload obtains temporary credentials from the metadata service or platform federation mechanism. Initialization data should describe non-secret installation and configuration; secrets should be fetched at runtime from a secret manager using least-privilege permissions.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and dependency graph, while helping you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. Within the `Compute and Storage` chapter, this lesson focuses on managing access permissions, service identities, and bootstrap data so compute resources start safely and are only permitted to access the exact resources required.

After completing this lesson, you can:

- Distinguish human identities, pipeline identities, and workload identities.
- Explain roles, policies, service accounts, managed identities, and instance profiles.
- Grant permissions following least privilege and scope by resource/action.
- Attach a service identity to a virtual machine or workload using Terraform.
- Allow applications to obtain short-lived credentials instead of storing long-lived access keys.
- Design user data/cloud-init to initialize machines without embedding secrets.
- Separate bootstrap configuration from secrets and sensitive data.
- Understand risks of SSH keys, provisioners, metadata, and initialization logs.
- Manage rotation, revocation, and permission changes for service identities.
- Verify access permissions, bootstrap status, and state before production apply.

## Three Identity Types in Infrastructure Workflows

A system typically involves multiple distinct identities. Do not share a single credential among operators, CI pipelines, and running applications.

| Identity | Who or What Uses It? | Example | Typical Permissions |
|---|---|---|---|
| Human identity | Developer, operator, administrator | SSO user, federated role | Login, review, role-based operations |
| CI/CD identity | Pipeline running plan/apply or deploying images | OIDC federated role, service principal | Read state, call Terraform APIs, or deploy per environment |
| Workload identity | Application running on VM/container/function | Instance role, managed identity, service account | Read a secret, write logs, or access a bucket |

A workload identity is the identity an application uses at runtime. Terraform creates and attaches that identity to the compute resource, and the cloud platform issues temporary credentials to the workload when it calls APIs. The application does not need to know or store long-lived access keys.

### Separating Permissions by Role

- Developers need permissions to read configurations and view plans; they do not automatically need permission to read production secrets.
- CI plan identity needs read access to state and resources within workspace scope; it does not necessarily need write access to infrastructure.
- CI apply identity needs write access to the right approved account/project and state.
- Workload identity needs only runtime permissions required by the app, such as reading one secret or writing to one log group.
- Security/platform administrators manage policies, trust relationships, keys, and audits.

If an application is compromised, the blast radius depends on the workload identity's permissions. A role with account-wide admin permissions turns an application incident into an environment-wide incident. Therefore, scope every identity to specific services, environments, and resources.

## Service Identities, Roles, and Policies

Naming differs across clouds, though components generally map to similar concepts:

| Concept | AWS | Azure | Google Cloud |
|---|---|---|---|
| Workload identity | IAM role attached to compute | Managed identity | Service account or Workload Identity |
| Access permissions | IAM policy | Azure RBAC role assignment | IAM role binding |
| Runtime credentials | Temporary STS credentials via instance metadata | Token from managed identity endpoint | Short-lived credentials via metadata server or federation |
| Attachment to compute | Instance profile | System-assigned/user-assigned identity | Service account attached to VM/workload |

A service identity typically has two parts to distinguish:

1. **Trust relationship:** defines who or which service is allowed to assume/impersonate the identity.
2. **Permission policy:** defines what that identity is allowed to do on which resources.

A tight trust policy does not make an overly broad permission policy safe. Conversely, a well-scoped permission policy is ineffective if the trust relationship lets an unintended principal assume the role.

## Least Privilege Principle

Least privilege means granting only the exact permissions needed, on the exact resources needed, for the duration needed. When designing policies, inspect at least four dimensions:

- **Principal:** which identity is used?
- **Action:** which API actions are allowed?
- **Resource:** which resource ARNs/IDs do permissions apply to?
- **Condition:** can access be constrained by account, region, tags, network, encryption context, or time?

Example of an application needing only to read a single secret:

```hcl
resource "aws_iam_role_policy" "read_database_secret" {
  name = "read-orders-database-secret"
  role = aws_iam_role.application.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = var.database_secret_arn
    }]
  })
}
```

The policy allows reading only the secret whose ARN is passed in. If the secret is encrypted with a customer-managed KMS key, the workload may also need `kms:Decrypt` on that specific key, and the key policy must allow that principal. Do not grant `secretsmanager:*`, `kms:*`, or `Resource = "*"` if the application only needs a specific secret.

### Read vs. Write Permissions

Separate read and write permissions whenever possible. An app that only reads configuration does not need permission to delete secrets; an agent that only writes logs does not need permission to read databases. In CI/CD, separate plan roles and apply roles so plan jobs cannot alter infrastructure.

### Environment Isolation

Never share a production service identity with development or staging. Separating accounts/projects, roles, secrets, and resource scopes prevents workloads in lower environments from accessing production data.

### Avoid Habitual Wildcards

Wildcards in `Action` or `Resource` broaden permission scope. If wildcards are needed due to dynamic resource counts, constrain them by path, prefix, tag condition, or account boundary. Review policies whenever permissions are added and remove unused permissions.

## Attaching an IAM Role to EC2 with Terraform

On AWS, an EC2 instance typically receives an IAM role via an instance profile. Applications inside the instance use the AWS SDK credential provider chain to obtain temporary credentials from the instance metadata service (IMDS), rather than reading access keys from config files.

### Creating a Trust Policy for EC2

```hcl
data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "application" {
  name               = "orders-application-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

resource "aws_iam_instance_profile" "application" {
  name = "orders-application-profile"
  role = aws_iam_role.application.name
}
```

The trust policy allows the EC2 service to assume the role. The instance profile is the mechanism attaching the role to the EC2 instance. Do not place access keys in `aws_instance`, user data, or application config files.

### Attaching the Role to a Compute Resource

```hcl
resource "aws_instance" "application" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.private_subnet_id
  iam_instance_profile        = aws_iam_instance_profile.application.name
  associate_public_ip_address = false

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  user_data = templatefile("${path.module}/cloud-init.yaml.tftpl", {
    application_name = "orders-api"
    log_level        = var.log_level
  })
}
```

The example requires token-based IMDSv2 and restricts the hop limit for the metadata endpoint. The hop limit value should be verified against the workload's network/container architecture; do not increase it arbitrarily. `user_data` passes only non-secret configuration.

### Application Credential Retrieval at Runtime

Applications should use default AWS SDKs or credential provider chains. The SDK fetches temporary credentials from the instance profile and refreshes them according to the credential lifecycle. Do not manually read metadata tokens and log them, store credentials in `.env` files, or copy temporary credentials to other machines.

If a workload needs to read a secret:

1. Terraform creates the role and policy allowing reads on the exact secret ARN.
2. EC2 receives the role via the instance profile.
3. The application uses the SDK to call Secrets Manager at startup or when needed.
4. The secret is kept in memory for the minimum necessary time and never logged.
5. Secret manager/credential rotation updates the value; the application implements appropriate refresh or restart behavior.

Terraform manages permissions and secret references; the application retrieves the secret value at runtime. This avoids placing secret values into Terraform variables, data sources, or state unnecessarily.

## Managed Identities on Azure

Azure Managed Identity lets workloads receive tokens from the platform without storing client secrets in configuration. Two common types exist:

- **System-assigned:** identity lifecycle is tied to the resource; deleting the resource deletes the identity.
- **User-assigned:** identity exists independently and can be assigned to multiple resources per design.

Example creating a Linux VM with a system-assigned identity and granting read access to a secret in Key Vault:

```hcl
resource "azurerm_linux_virtual_machine" "application" {
  name                = "orders-api"
  resource_group_name = var.resource_group_name
  location            = var.location
  size                = var.vm_size
  admin_username      = var.admin_username

  network_interface_ids = [azurerm_network_interface.application.id]

  identity {
    type = "SystemAssigned"
  }

  admin_ssh_key {
    username   = var.admin_username
    public_key = var.admin_ssh_public_key
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "Premium_LRS"
  }

  source_image_reference {
    publisher = "Canonical"
    offer     = "0001-com-ubuntu-server-jammy"
    sku       = "22_04-lts"
    version   = "latest"
  }
}

resource "azurerm_role_assignment" "read_secret" {
  scope                = var.key_vault_secret_scope
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_linux_virtual_machine.application.identity[0].principal_id
}
```

This is an illustrative example; lock the AzureRM provider version and verify the appropriate role for the Key Vault permission model in use. The scope should be the required secret or vault, not the subscription by default if the workload only needs one secret.

Applications inside the VM use the Azure Identity SDK/Managed Identity credential to obtain tokens. Do not create client secrets for an application if managed identity meets the requirement.

## Service Accounts on Google Cloud

Google Cloud lets you attach a service account to a Compute Engine VM or workload. The VM uses the metadata server to obtain short-lived access tokens for the attached service account.

Example creating a service account and granting read access to a secret:

```hcl
resource "google_service_account" "application" {
  account_id   = "orders-application"
  display_name = "Orders application workload identity"
}

resource "google_secret_manager_secret_iam_member" "read_database_secret" {
  project   = var.project_id
  secret_id = var.database_secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.application.email}"
}
```

Attaching the service account to a Compute Engine VM:

```hcl
resource "google_compute_instance" "application" {
  name         = "orders-api"
  machine_type = var.machine_type
  zone         = var.zone

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
    }
  }

  network_interface {
    network = var.network_name
  }

  service_account {
    email  = google_service_account.application.email
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }
}
```

The `cloud-platform` OAuth scope allows the VM to call APIs within that scope, while actual permissions remain constrained by IAM roles attached to the service account. Grant narrow IAM roles such as `roles/secretmanager.secretAccessor` on the exact secret instead of unnecessary project-wide roles. Do not download service account JSON keys onto the VM if the workload can use the attached service account or Workload Identity Federation.

With GKE, prefer Workload Identity Federation for GKE to bind Kubernetes ServiceAccounts to Google Cloud IAM principals via managed mappings. This gives each workload its own identity without mounting JSON keys into Pods.

## Initialization Data: User Data and Cloud-Init

When a compute instance boots for the first time, the platform can supply bootstrap data such as scripts, cloud-config, hostname, package lists, or service configuration. Across clouds, this is called user data, custom data, or startup scripts.

Bootstrap should perform tasks that are safe to repeat:

- Install packages and agents from approved repositories.
- Create directories and non-secret configuration files.
- Configure file permissions, systemd units, and services.
- Register monitoring/logging agents.
- Configure the application to fetch secrets via workload identity.
- Record bootstrap status and report health checks.

Bootstrap should never contain passwords, tokens, private keys, or access keys. User data can often be read via API/console/metadata per platform permissions and can be stored in Terraform state or logs. Marking a variable as `sensitive` does not encrypt user data automatically.

### Non-Secret Cloud-Init Example

File `cloud-init.yaml.tftpl`:

```yaml
#cloud-config
package_update: true
packages:
  - curl
  - jq

write_files:
  - path: /etc/orders-api/app.env
    owner: root:root
    permissions: "0640"
    content: |
      APP_NAME=${application_name}
      LOG_LEVEL=${log_level}

runcmd:
  - [systemctl, daemon-reload]
  - [systemctl, enable, orders-api]
  - [systemctl, start, orders-api]
```

This file contains only the application name and log level. The application fetches the database password or API token from the secret manager at runtime using the identity attached to the VM. In actual deployments, the service unit and application package must be installed before enabling/starting; bootstrap must handle errors and retries appropriately.

### Bootstrap Must Be Idempotent

Idempotent means re-running configuration steps does not leave the system in an invalid state or produce repeated side effects. Examples:

- Create directories using the equivalent of `mkdir -p`.
- Check whether packages are installed before reinstalling if the package manager does not guarantee idempotence.
- Use configuration management to manage file/service state.
- Avoid creating duplicate users, credentials, or resources on each script run.
- Record completion state after each step succeeds.
- Use bounded retries for network-dependent operations.

Terraform does not guarantee user data runs only once across all platforms. Behavior on reboot, user data changes, or resource replacement depends on the provider and cloud. Design scripts around actual semantics and verify bootstrap logs on the machine.

## Separating Bootstrap from Secrets

Interpolating secrets into user data is an anti-pattern:

```hcl
# Avoid: secrets can be stored in state, plans, and metadata.
resource "aws_instance" "unsafe" {
  ami           = var.ami_id
  instance_type = var.instance_type

  user_data = <<-EOF
    #!/bin/bash
    export DATABASE_PASSWORD="${var.database_password}"
    ./start-application.sh
  EOF
}
```

Even if `var.database_password` has `sensitive = true`, the value still enters the `user_data` attribute, Terraform state, plans, or metadata APIs. `sensitive` primarily masks CLI display output; it does not turn user data into a secret store.

Safer design:

1. Terraform creates the service identity and permission to read the exact secret.
2. Terraform passes the secret ARN/ID or non-secret reference name to bootstrap.
3. The instance boots and obtains short-lived credentials from the identity metadata.
4. The application calls the secret manager to retrieve the secret at runtime.
5. Secrets are never written to stdout, world-readable files, or crash reports.

If the platform supports ephemeral credentials or runtime secret injection, prefer that mechanism. If a secret must be provisioned during Terraform, check whether the provider offers appropriate write-only arguments and protect state/plans per policy.

## Securing Access to the Metadata Service

The metadata service can provide instance identity, network metadata, and temporary credentials. Because metadata credentials grant permissions to the workload, access paths must be restricted:

- Enable token-requiring metadata versions when supported by the platform (e.g., AWS IMDSv2).
- Restrict hop limits and network paths to match container architecture.
- Do not expose metadata endpoints through proxies or public application endpoints.
- Block metadata access from unauthorized workloads if supported by the platform.
- Do not log metadata tokens or returned credentials.
- Do not forward credentials to other processes/hosts outside the workload's scope.
- Use official SDKs to handle credential refresh and endpoints automatically.

When running multiple containers on the same VM, evaluate whether a compromised container could obtain shared host role credentials. When per-workload identity boundaries are required, use a platform supporting Pod/container-level workload identities instead of one shared host role.

## Server Access: SSH Keys and Keyless Alternatives

Some systems still require SSH for debugging or bootstrapping. Never place private keys in HCL, `.tfvars`, repositories, or user data. Terraform can manage public keys or identity references, while private keys must be issued and stored in protected credential systems.

Prefer:

- AWS Systems Manager Session Manager instead of inbound SSH where appropriate.
- Azure Bastion or organizationally controlled access mechanisms.
- Google Cloud OS Login or IAP TCP forwarding.
- Short-lived SSH certificates/keys issued per user identity.
- Just-in-time access with approvals and auditing.

If SSH keys must be used:

- Each person or workload has its own key.
- Public keys are placed only on required users/hosts.
- Private keys never appear in state or logs.
- Keys are revoked when users/workloads no longer require access.
- Never share a static private key across environments.
- Restrict network source, user, commands, and validity duration where possible.

## Provisioners and Bootstrap Scripts

Terraform provisioners like `local-exec`, `remote-exec`, or `file` can execute commands or copy files during the resource lifecycle. Provisioners increase dependence on the runner, SSH/WinRM connectivity, and error handling. Prefer cloud-init, image baking, configuration management, or cloud-native mechanisms before using provisioners.

If a provisioner must be used:

- Never interpolate passwords/tokens into command lines.
- Never enable shell tracing (`set -x`) around secret handling.
- Pass non-secret data via environment variables or protected config files.
- Keep stdout/stderr minimal and avoid printing the environment.
- Use short-lived, least-privilege credentials and revoke them after the task.
- Understand that cancelling a provisioner does not guarantee rollback of completed actions.

Provisioners should not be used to provision long-lived credentials for applications. Use workload identities and secret managers at runtime.

## Terraform State, Plans, and Initialization Data

The following attributes may appear in Terraform state/plans or API metadata depending on resource/provider:

- User data/custom data and cloud-init payloads.
- Service account names, role ARNs, principal IDs, and policy documents.
- SSH public keys and some connection details.
- Secret values if passed to ordinary arguments or data sources.
- Environment variables, startup scripts, or rendered templates.

Public keys, role IDs, and secret references are usually not secrets like private keys/passwords, yet they may still be internal metadata. Classify them according to organizational policy.

Protections:

1. Encrypt backend state and plan artifacts.
2. Restrict state read permissions per workspace/environment.
3. Do not output secrets or full user data unnecessarily.
4. Protect bootstrap logs and serial console output.
5. Set retention on plans, artifacts, cloud-init logs, and backups.
6. Review IAM policy changes as critical security changes.
7. Audit role assumptions, secret reads, and permission changes.

## Identity Rotation and Revocation

Identities and permissions also have lifecycles. When a workload changes ownership, is compromised, or is retired, revoke permissions appropriately:

- Detach roles/managed identities/service accounts from compute resources when no longer needed.
- Remove unused role assignments or IAM bindings.
- Rotate/revoke static access keys if ever used; prefer eliminating static keys entirely.
- Rotate secrets in the secret manager and update applications to refresh.
- Revoke SSH keys/certificates and active sessions.
- Inspect audit logs to determine which resources the identity accessed.
- Delete old service identities only after confirming no dependencies remain.

Do not delete a role just because one instance was replaced if that identity is still used by other workloads. For shared user-assigned identities or service accounts, check consumers before making changes.

### Controlled Permission Changes

When expanding permissions:

1. Identify exact API actions and resource scopes.
2. Update policies with Terraform.
3. Review the plan and policy diff.
4. Apply with appropriate approvals.
5. Verify the workload genuinely needs and uses only those new permissions.
6. Monitor audit logs and remove excess permissions.

When narrowing permissions, check dependencies and usage logs before removing permissions to avoid disruption. Do not leave broad permissions in place indefinitely just in case an old task might need them.

## Post-Initialization Verification

A VM in `running` state does not guarantee bootstrap succeeded or the identity works properly. Verify across multiple layers:

| Layer | What to Verify | Example Evidence |
|---|---|---|
| Compute | Instance created and attached to correct network/profile | Resource attributes and cloud inventory |
| Identity | Role/service account/managed identity matches expected principal | Instance profile, principal ID, attached identity |
| Permissions | Only required actions/resources allowed | IAM policy review, role assignments, and policy simulation |
| Metadata | Correct endpoint/token requirements | IMDS settings or workload identity configuration |
| Bootstrap | Scripts/cloud-init completed with no errors | Cloud-init status, startup logs, systemd status |
| Secret access | Workload reads the exact secret using its identity | Secret manager audit logs and application health |
| Logging | No secrets present in output | Log review and masking/retention settings |
| Network | Only necessary endpoints reachable | Security groups, firewalls, routes, and egress policies |

Never print credentials to prove an identity works. Use safe identity introspection APIs, audit logs, or a read-only check yielding non-sensitive results.

## Common Issues and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| App fails to obtain credentials | Role not attached, wrong instance profile, or metadata endpoint blocked | Check attachment, trust relationship, and metadata configuration |
| `AccessDenied` reading secret | Policy missing action/resource or KMS key policy denies access | Verify ARN, actions, and decrypt permission on the specific key |
| Workload can read too many secrets | Policy uses wildcards or overly broad shared role | Narrow resource scope, separate identities per service/environment |
| Managed identity lacks permissions right after creation | Role assignment incomplete or propagation delay | Check dependencies, bounded retries, and verify principal ID |
| Cloud-init fails | Package repo/network unreachable, non-idempotent script, or format error | Inspect cloud-init logs, network dependencies, and re-run safely |
| User data changes do not update instance as expected | Provider/cloud has specific replace or update semantics | Check provider docs and plan; select appropriate lifecycle |
| Secret appears in state | Secret interpolated into user data/resource argument or data source | Rotate secret, remove from configuration, and protect/evaluate state history |
| SSH fails to connect | Network rules, wrong key/user, or access path issue | Check firewall, public key, Bastion/Session Manager, and audits |
| Container grabs host credentials unexpectedly | Shared metadata endpoint or overly broad hop limit | Isolate workloads, restrict metadata access, and use per-workload identity |
| Policy update breaks application | Permissions narrowed before checking dependencies | Review audit usage, phase rollouts, and keep a rollback plan |
| Instance runs but service is unhealthy | Bootstrap only created VM without ensuring service started | Inspect systemd/application logs, health checks, and readiness |

## Identity and Bootstrap Review Checklist

- [ ] Human, CI/CD, and workload identities are separated.
- [ ] Each workload has a role/service account/managed identity tailored to its needs.
- [ ] Trust relationships allow only required principals/services to assume the identity.
- [ ] IAM policies restrict actions, resources, and conditions.
- [ ] No long-lived access keys exist in HCL, tfvars, user data, or repositories.
- [ ] Compute resources have identities attached via instance profile/managed identity/service account.
- [ ] Metadata service is protected; token/hop limits match architecture.
- [ ] Applications use SDKs or identity libraries to obtain temporary credentials.
- [ ] Secrets are read from a secret manager at runtime and never logged.
- [ ] User data/cloud-init contains only non-secret configuration.
- [ ] Bootstrap scripts are idempotent with error checking and health signals.
- [ ] Provisioners are avoided when native mechanisms fit better.
- [ ] SSH/private keys are short-lived and covered by a revocation workflow.
- [ ] State, plans, user data, and bootstrap logs are protected.
- [ ] Rotation/revocation and auditing exist for identities, policies, and secrets.
- [ ] Actual permissions and bootstrap status are verified after creating compute resources.

## Self-Check Exercises

1. How do human identities, CI identities, and workload identities differ in purpose?
2. How does a trust policy differ from a permission policy?
3. Why should EC2 use an instance profile instead of access keys in user data?
4. What problem do Azure Managed Identities and Google Cloud service accounts solve?
5. Which dimensions of a policy must least privilege constrain?
6. Why can user data expose secrets even when the variable is marked `sensitive`?
7. In what scenarios does a bootstrap script need to be idempotent?
8. What risks can the metadata service pose when multiple containers share a VM?
9. When should Session Manager/Bastion/OS Login be used instead of static SSH keys?
10. When revoking a service identity, what must be checked to avoid disrupting other workloads?

You have completed this lesson when you can use Terraform to create a compute resource with a least-privilege service identity, design secret-free bootstrap configuration, enable applications to fetch temporary credentials and secrets from the platform, and verify identity, permissions, bootstrap status, and logs post-deployment.

In Terraform, let Terraform manage identities, policies, and associations with compute resources; let the cloud platform issue temporary credentials to workloads; and let user data/cloud-init perform only non-secret initialization. Never embed access keys or secrets in HCL, state, plans, or bootstrap payloads. Separate permissions by service and environment, restrict metadata access, verify actual bootstrap execution, and maintain audited rotation/revocation procedures.

## References

- [AWS: IAM roles for Amazon EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html)
- [AWS: Configure instance metadata options](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html)
- [Azure: Managed identities for Azure resources](https://learn.microsoft.com/azure/active-directory/managed-identities-azure-resources/overview)
- [Google Cloud: Service accounts](https://cloud.google.com/iam/docs/service-accounts)
- [Terraform: Sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
- [Terraform: Provisioners](https://developer.hashicorp.com/terraform/language/resources/provisioners/syntax)
