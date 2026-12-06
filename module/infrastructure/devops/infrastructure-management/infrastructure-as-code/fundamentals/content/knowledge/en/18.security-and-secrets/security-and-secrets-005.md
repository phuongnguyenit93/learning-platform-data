# Fetching Secrets from a Secret Management System on a Least-Scope Basis

Infrastructure as Code (IaC) often needs to reference database passwords, API tokens, encryption keys, or credentials to provision and operate infrastructure. If these values are written directly into source code, variable files, container images, or CI/CD logs, they can be copied across repositories, build artifacts, and environments. When a secret is exposed, the organization must locate every place that received the value, revoke or rotate it, and assess past accesses.

A safer approach is storing secrets in a secret management system (secrets manager) and granting permissions strictly to the identities that need them. A workload or pipeline retrieves only the exact secrets required, in the right environment and timeframe. IaC can create secret metadata, policies, roles, and permission bindings; applications should typically read secret values at runtime using their workload identity.

The core principle is **least-scope access**: a workload may read only the exact secret, with only the required actions, in the right environment, using credentials with an appropriate lifecycle. Having access to a secrets manager does not mean being able to read every secret in an account or organization.

## What Is a Secret and Why Centralize Management?

A secret is data that users or workloads must not know broadly because disclosure could enable unauthorized access, identity spoofing, data decryption, or system changes. Common types include:

- Passwords for databases, caches, message brokers, or service accounts.
- API keys, access tokens, refresh tokens, and webhook signing secrets.
- Private keys, certificates, and signing keys.
- Third-party service credentials.
- Encryption keys or information required to access keys.
- Connection strings containing usernames/passwords.
- Pipeline or deployment tool credentials.

Not every piece of configuration data is a secret. Regions, resource names, account IDs, or internal endpoints may require protection per organizational policy without sharing the same sensitivity level as passwords or private keys. Proper classification guides appropriate permissions, storage locations, and transmission methods.

### Risks of Storing Secrets in Source Code or Regular Variables

A hardcoded secret can end up in:

- Git commits, branches, tags, pull requests, and repository history.
- `.tfvars`, YAML, JSON, shell scripts, or configuration files.
- Terraform plans and state.
- CI/CD logs, command outputs, artifacts, and caches.
- Container images, build layers, or bootstrap files.
- Terminal history, process arguments, and crash dumps.
- Backups, support systems, and investigation tickets.

Deleting a secret from a file in a new commit does not remove copies from Git history, old artifacts, or logs. If a real secret is exposed, assume it may have been used and execute a revocation/rotation procedure rather than just deleting the line containing the value.

### What Problems Does a Secrets Manager Solve?

A secrets manager is a centralized service or platform for storing, controlling, distributing, and tracking secret usage. Depending on the product, it may provide:

- Encryption at rest and in transit.
- Access control by identity, secret, action, and condition.
- Secret versioning, rotation, and change history.
- Audit logs of read, update, and delete operations.
- Temporary secrets or time-bound dynamic credentials.
- Integration with workload identity, KMS, and CI/CD.
- Replication, retention, and recovery policies.

A secrets manager does not automatically make every way of using a secret secure. If an application logs the secret, puts it into a URL, or stores it in Terraform state, storing it initially in a secure vault does not prevent leaks in subsequent steps.

## Principle of Least-Scope Access

Secret read permissions must be constrained across multiple dimensions, not just environment names.

| Constraint Dimension | Question | Example |
|---|---|---|
| Identity | Who or which workload may read? | Role of service `catalog-api` |
| Secret | Which exact secret may be read? | `prod/catalog/database` |
| Action | What may be done with the secret? | Only `GetSecretValue`, not creating or deleting secrets |
| Environment | Which environment does the secret belong to? | Production roles do not use dev secrets |
| Time | How long are permissions or credentials valid? | Short-lived tokens, time-bound role sessions |
| Version | Which version or stage may be read? | Current version `AWSCURRENT` or a pinned version |
| Network and context | From where and under what conditions is access allowed? | Private endpoints, VPC endpoints, or specific workload claims |
| Administration | Who may create, change policies, rotate, or delete? | Platform/security team with separate permissions |

An application role typically needs to read only a few secrets. Do not grant permission to list all secrets if the application already knows the name or ARN it needs to read. Do not grant `PutSecretValue`, `UpdateSecret`, or `DeleteSecret` to workloads whose only job is retrieving connection details.

### Separating Administrative and Consumer Permissions

Distinguish at least two responsibility groups:

- **Secret administrators/owners:** create secrets, set policies, manage KMS keys, configure rotation, handle incidents, and delete secrets per procedure.
- **Secret consumers:** applications or pipelines that only read assigned secrets, without changing policies or contents.

An infrastructure deployment pipeline may need to create secret metadata or policies without necessarily reading password values. Runtime workloads need to read values to connect to services without needing permission to delete secrets. Separating roles reduces impact if a job or workload is compromised.

### Separating Secrets by Environment and Workload

Naming or partitioning secrets by environment and application makes policies easier to apply. For example:

```text
/dev/catalog/database
/staging/catalog/database
/prod/catalog/database
/prod/billing/payment-provider
```

Structured names help operators recognize scope, but names alone do not replace IAM policies. The `catalog-api-prod` role must be restricted to catalog's production secrets; it should not read billing or staging secrets merely because they reside in the same secrets manager.

Never share the same password or API key across dev, staging, and production. Separate credentials enable revoking one environment without forcing credential changes across all other environments.

## Workload Identity and Authentication Without Static Keys

### Use Workload Identity Whenever Possible

Workload identity allows an application, VM, container, or CI job to obtain an identity from the execution platform without embedding long-lived access keys in code. That identity is used to request permission to read secrets.

For example, an application running on AWS can use an IAM role attached to the workload; a workload on Kubernetes can link a service account to a cloud identity; a pipeline can use OIDC federation to assume a role scoped by repository, branch, or protected environment.

General flow:

```text
Workload starts
       |
       v
Platform grants workload identity
       |
       v
Workload receives temporary credentials
       |
       v
Secrets manager checks identity and policy
       |
       v
Returns only authorized secrets
       |
       v
Application uses secret in memory
```

Temporary credentials still need protection. Never print tokens to logs, save them in artifacts, or pass them to unnecessary processes. When credentials expire, the workload should use platform-supported renewal mechanisms.

### Limiting Long-Lived Access Keys

If a platform does not yet support workload identity, static credentials must be stored in a dedicated CI secret store or credential management system with restricted read permissions and rotation. Never store access keys in repositories, committed `.tfvars` files, Dockerfiles, build images, or broadly readable pipeline variables.

If a secret must serve as a bootstrap credential to access the secrets manager, define its lifecycle, owner, issuance point, rotation method, and revocation procedure clearly. This is a high-risk root secret and should not be shared across multiple workloads.

## Secret Access Patterns in the Application Lifecycle

An application typically needs secrets at runtime when opening database connections or calling external APIs. Several distribution patterns exist:

### Application Fetches Secrets Directly via SDK/API

The application uses its workload identity to call the secrets manager API and receives values in memory. This lets the application control caching, retries, refreshes, and error handling. It also avoids writing secrets to config files or environment variables if designed appropriately.

Applications must handle secret version changes or expired credentials. With rotated secrets, connection pools may need to establish new connections using updated credentials; fetching a secret only once at process startup can leave the application using stale credentials after rotation.

### Agent or Sidecar Fetches Secrets

An agent/sidecar can authenticate on behalf of the application, fetch secrets, and expose them via a file in a read-only volume or a local socket. This reduces secrets manager integration code inside the application, but requires protecting the files, filesystem permissions, sockets, logs, and agent lifecycle.

If secrets are written to files, set permissions strictly for the workload's user/group, use appropriate filesystems or volumes, avoid baking them into images, and delete/overwrite securely upon lifecycle completion per platform capabilities.

### CSI Driver or External Secret Integration

In Kubernetes, a Secrets Store CSI driver or external secret controller can fetch data from a secret manager and mount it into a pod or sync it into a Kubernetes Secret. Understand the exact implementation:

- Is the secret mounted directly or copied into a Kubernetes Secret?
- Is data written to etcd and is etcd encryption at rest enabled?
- Which pods can mount the secret and which service accounts are allowed to fetch it?
- Does rotation automatically update files or require restarting the workload?
- Can pods read secrets from other namespaces?

Do not assume that using external secrets means secrets never appear in the Kubernetes API or etcd. Inspect the sync mode and policies of the controller in use.

### Environment Variables and Config Files

Some runtimes only support secrets via environment variables or files. This is convenient for distribution but carries risks:

- Environment variables can be read by child processes, diagnostic endpoints, or debug tools.
- Files can end up in images, backups, or artifacts if placed in the wrong location.
- Shell commands can write values to command history or logs.
- Crash dumps or configuration collectors can capture secret data.

If environment variables must be used, pass them only to required processes and avoid dumping the full environment. If using files, restrict permissions, place them in runtime volumes, never commit them, and never package them into images.

## Terraform and Secrets Manager: What Should Each Manage?

Terraform is well-suited for managing the infrastructure around secrets: creating secret containers, policies, roles, KMS keys, rotation schedules, endpoints, and permission bindings. Carefully consider before letting Terraform read or write secret values.

### Preferred Pattern: Terraform Creates Secret Metadata, Workload Fetches Value

The AWS example below creates a secret container and a policy allowing only the application's role to read the secret:

```hcl
resource "aws_secretsmanager_secret" "catalog_db" {
  name                    = "prod/catalog/database"
  description             = "Database credential for catalog API"
  recovery_window_in_days = 30
}

data "aws_iam_policy_document" "read_catalog_db_secret" {
  statement {
    sid       = "ReadOnlyCatalogDatabaseSecret"
    effect    = "Allow"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.catalog_db.arn]
  }
}

resource "aws_iam_policy" "read_catalog_db_secret" {
  name   = "catalog-api-read-database-secret"
  policy = data.aws_iam_policy_document.read_catalog_db_secret.json
}

resource "aws_iam_role_policy_attachment" "catalog_db_secret" {
  role       = aws_iam_role.catalog_api.name
  policy_arn = aws_iam_policy.read_catalog_db_secret.arn
}

output "catalog_db_secret_arn" {
  description = "ARN of the secret for runtime workload access"
  value       = aws_secretsmanager_secret.catalog_db.arn
}
```

This example grants only `secretsmanager:GetSecretValue` on the exact secret ARN. The role and trust relationship of `aws_iam_role.catalog_api` must be configured so only the intended workload assumes it. If the secret uses a customer-managed KMS key, the workload also needs appropriate decrypt permissions on that exact key; those permissions must also be scoped.

Terraform does not need to read the secret content to create the policy or publish the ARN. The application uses its role to fetch the secret at runtime. Outputting the ARN exposes an identifier, not a secret value; publication should still be limited to operational needs.

### Avoid Reading Secret Values into Terraform Unnecessarily

Terraform can read secrets via data sources, such as an AWS Secrets Manager secret version. This is convenient when another configuration needs the value during plan, but the read value can appear in Terraform state and saved plans. Marking outputs or variables as `sensitive` primarily masks display; it does not guarantee data will not be stored.

```hcl
# Use only when strictly necessary and state/plan risks have been evaluated.
data "aws_secretsmanager_secret_version" "database" {
  secret_id = aws_secretsmanager_secret.catalog_db.id
}

output "database_secret_value" {
  value     = data.aws_secretsmanager_secret_version.database.secret_string
  sensitive = true
}
```

The example above demonstrates the ability to read a secret, not a recommended pattern for applications. It can put the secret value into state; a `sensitive` output does not remove the value from state. If an application only needs to connect to a database, let the application read the secret directly using its workload identity.

Some Terraform and provider versions support ephemeral values/resources or write-only arguments to reduce storing sensitive data in state. Specific capabilities depend on the Terraform version, provider, and resource. Use them only when documentation for the versions in use confirms that the value is not stored in state/plans as intended; do not infer that any attribute named `sensitive` is write-only.

### Do Not Put Secrets in Outputs or Remote State

Do not publish passwords, tokens, or private keys through root outputs for other modules to consume. Outputs can be read via CLI or remote state; anyone with permission to read state can access data stored there.

Instead, publish the ARN, secret name, or identifying path. Consuming workloads receive permission to read directly from the secrets manager. This establishes a clear boundary between infrastructure management permissions and secret usage permissions.

## Example Policy Restricting Read Access by Secret

The illustrative AWS IAM policy below permits reading one specific secret:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadOneApplicationSecret",
      "Effect": "Allow",
      "Action": ["secretsmanager:GetSecretValue"],
      "Resource": "arn:aws:secretsmanager:ap-southeast-1:333333333333:secret:prod/catalog/database-AbCdEf"
    }
  ]
}
```

The ARN above is a hypothetical example. In actual configurations, reference the ARN from a resource or a controlled configuration source rather than copying dummy ARNs into real environments. If the secret uses a customer-managed KMS key, add `kms:Decrypt` scoped to the exact key resource with appropriate conditions, such as restricting by calling service if supported by the platform.

Never grant `secretsmanager:*` or `Resource: "*"` to an application that only needs to read one secret. Permissions like `ListSecrets`, `DescribeSecret`, `PutSecretValue`, `UpdateSecret`, `RotateSecret`, and `DeleteSecret` should only be granted when actually required by functionality. Many applications do not need list permissions because they already know the secret ARN.

## Secret Versions and Rotation

Secrets change over time. Passwords may be rotated periodically, tokens may be revoked, or certificates may expire. Applications need to know how to fetch the appropriate version and transition to new credentials.

### Versions and Version Labels

Secrets managers typically store multiple versions of the same secret and provide labels to indicate the current or pending version. For example, AWS Secrets Manager uses version stages such as `AWSCURRENT` and `AWSPREVIOUS`. Workloads typically fetch the current version unless a deployment process requires a specific version.

Pinning a fixed version ID can aid reproducibility in some workflows, but if the secret rotates, the workload may keep reading the old credential. Make a clear choice: automatically use the current version or use a controlled version rollout. Do not leave an application on an old version indefinitely without a transition plan.

### Automated Rotation

Rotation typically involves: generating a new credential, updating the target system, validating the new credential, shifting the current label, and disabling the old credential when safe. The exact sequence depends on the service and rotation mechanism.

Applications need a way to pick up new secrets. This can be periodic refreshes, rotation signals, or refreshing upon connection rejection. If the application caches secrets, cache TTL must align with the rotation schedule and the window during which old credentials remain accepted.

### Avoiding Downtime During Rotation

For databases or services that do not support two concurrent credentials, rotation can disrupt connections. Design a coordinated workflow between the secrets manager and target service, potentially using dual users/credentials during the transition:

1. Create a new credential with equivalent permissions and minimal scope.
2. Update the secret to the new version using a staging mechanism.
3. Verify the workload can connect using the new credential.
4. Switch the application to the current version and refresh connection pools.
5. Revoke the old credential after confirming no workloads are still using it.
6. Log the outcome and remediate if any workload still uses the old credential.

Do not revoke the old credential immediately upon creating the new version before confirming the application has switched over. Conversely, do not keep both credentials active longer than necessary.

### Dynamic Secrets and TTL

Systems like Vault can issue dynamic credentials for databases or services. Credentials are generated when requested by a client, carry a TTL, and automatically revoke upon expiration. This model reduces the need to share a static password across multiple workloads.

Workloads must handle renewing or fetching new credentials before the TTL expires. If the application fails to refresh in time, new connections can fail once credentials are revoked. Monitor TTLs, issuance errors, and rotation rates.

## Fetching Secrets on a Least-Scope Basis in CI/CD

Pipelines may need secrets to access registries, sign artifacts, or deploy. Distinguish pipeline secrets from application runtime secrets.

### Use OIDC/Workload Federation for Pipelines

If CI supports OIDC federation, pipelines can receive tokens with claims about repository, branch, workflow, or protected environment and assume a temporary role in the cloud. That role can be permitted to read a specific secret or call required APIs.

Trust policies must constrain the exact issuer, audience, and claims. Do not trust every token issued by an issuer. For production, require jobs to run from protected branches and environments with approvals.

### Fetch Secrets Only in Jobs That Need Them

Do not load all secrets into the entire pipeline. Lint or source-scan jobs typically need no cloud credentials. Plan jobs may need state read access and certain APIs; apply jobs need write permissions; artifact publishing jobs may only need a registry token. Each job should have its own identity and secret scope.

Example separation:

| Job | Required Permissions or Secrets | Should Not Be Granted |
|---|---|---|
| Format/lint/source scan | No cloud secrets needed | Production roles, database passwords |
| Terraform plan | State read and required cloud metadata read permissions | Resource deletion permissions or reading all application secrets |
| Terraform apply | Deployment role scoped to target environment, short-lived | Runtime secrets of every application |
| Build/publish image | Write token scoped to specific container registry or workload identity | Account-wide cloud admin permissions |
| Runtime application | Read application-specific secret | Permissions to manage or delete secrets |

### Keep Secrets Out of Logs and Command Lines

Do not use `echo`, `set -x`, or debug logs to display secrets. Avoid passing secrets as command-line arguments if the OS or CI can record process arguments in logs or process lists. Prefer inputs via file descriptors, stdin, SDKs, or platform-supported secret mounts.

If a job must create a temporary configuration file, place it in a protected temporary directory, restrict access permissions, and delete it upon completion. Deleting a file does not guarantee all copies are gone from disk snapshots or runner caches; ephemeral runners and cleanup policies help reduce residual risk.

## Accessing Secrets Across Accounts or Projects

Some organizations centralize their secrets manager in a dedicated security account. Workloads in application accounts need cross-account or cross-project read permissions.

Designs must control both sides:

- The secret's policy permits only the specific principal from the consuming account/project.
- The workload's identity policy permits only the exact action on the secret ARN.
- The KMS key policy permits decryption if using a customer-managed key.
- Trust relationships allow the workload to assume roles under exact conditions.
- Network paths to secrets manager endpoints are restricted and monitored.

Never use wildcard principals or organization-wide open policies when only one workload needs access. Across multiple accounts, clearly document the source account, secret-holding account, target role, and secret owner.

## Handling Errors When Fetching Secrets

Applications and pipelines must distinguish authentication failures, authorization failures, secret-not-found errors, network failures, throttling, and expired secrets.

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Access denied | Principal lacks permissions or resource policy/KMS key policy denies it | Verify caller identity, secret ARN, action, and key policy; do not broadly expand permissions |
| Secret not found | Wrong name, region, account, or secret was deleted/renamed | Verify identifier and environment; never fall back to another production secret |
| Decryption failure | Missing KMS permissions or key is unavailable | Check key ARN, policy, grants, and key state |
| Credential expired | Workload token or dynamic secret TTL expired | Fetch fresh credentials via auth mechanism; refresh connections |
| Throttling/timeout | Too many requests or network/service outage | Retry with backoff and jitter, capped attempts; use cache with reasonable TTL |
| Application still uses old password | Cache or connection pool has not refreshed | Check version in use, refresh connections, and verify rotation completed |
| Secret appears in logs | Debugging or error handling printed the value | Halt log propagation, restrict access, revoke/rotate secret, and investigate exposure scope |

Never write secret values into error messages. Logs should record the permitted secret ARN or identifier, request ID, workload identity, timestamp, and error type; avoid logging response payloads containing secrets.

### Retries and Caching

Retries handle transient network errors, but require backoff, jitter, and attempt limits. Do not continuously retry `AccessDenied` or secret-not-found errors since they rarely resolve by waiting.

Caching reduces requests and latency, but delays picking up rotations. Cache TTL should be shorter than or aligned with the rotation cycle and security requirements. For dynamic credentials, cache duration must never exceed the credential's TTL. When a secret changes, the application should close old connections and open new ones where possible.

## Auditing, Monitoring, and Detecting Anomalous Access

Secrets managers typically provide audit events or access logs. Record:

- Principal and workload identity.
- Secret ARN or identifier accessed.
- Read, update, rotate, or delete actions.
- Timestamp, access source, and request ID.
- Success/failure status.
- Requested version or stage if recorded by the service.

Monitor for anomalous indicators such as dev workloads reading production secrets, a principal reading an unusually large number of secrets, access from unfamiliar regions, repeated `AccessDenied` errors, or unscheduled delete/rotate operations.

Audit logs themselves can contain sensitive information about secret names, accounts, and architecture. Restrict readers, encrypt logs, and enforce retention. Never write secret values into audit events or observability systems.

## Procedure When a Secret Is Exposed

When secret exposure is suspected, do not merely remove the value from source code. Execute an ordered response procedure:

1. **Identify secret and scope:** credential type, secret ID, environment, workloads, and places that may have received copies.
2. **Stop further access:** revoke tokens, disable credentials, or suspend compromised principals per the response plan.
3. **Rotate:** create a new credential, update the secrets manager, and transition workloads to the new version.
4. **Revoke old version:** disable only after confirming services and workloads have switched over, unless emergency revocation is required.
5. **Investigate:** inspect audit logs, Git history, CI artifacts, logs, runners, images, and storage locations that may hold copies.
6. **Clean up and limit spread:** restrict access to copies, delete artifacts/logs per policy, and remediate repository history if needed.
7. **Verify:** confirm old credentials no longer work, workloads use new credentials, and no anomalous access continues.
8. **Improve:** identify root cause and add scanners, policies, rotation, least privilege, or pipeline controls.

If the credential can be used immediately to access critical systems, coordinate with the organization's incident response process. Do not delay revocation just to craft a cleaner code change.

## Example Application Runtime Secret Retrieval Flow

Suppose Terraform creates a secret container and grants a read role to an application. The application runs using its workload identity, obtains the ARN from non-secret configuration, and calls the SDK to read the secret.

```text
Terraform
   |
   +--> Creates secret metadata
   |
   +--> Creates IAM policy allowing only GetSecretValue on specific ARN
   |
   +--> Attaches policy to catalog-api role
                |
                v
          catalog-api runs
                |
                v
       Obtains workload identity
                |
                v
       Reads exact secret ARN
                |
                v
       Parses credential in memory
                |
                v
       Connects to database
```

In this design, Terraform does not need to receive the database password and does not need to output the password. The secret value is generated and managed through a separate security workflow; the workload receives permission to read the exact secret at runtime. During rotation, the secrets manager updates the version and the application refreshes per policy.

If Terraform must create the initial secret version, carefully evaluate the provider resource and how the value is stored in state/plans. A separate bootstrap workflow or verified write-only/ephemeral mechanisms can be used. Regardless of approach, protect state and plans as sensitive data if they could contain secrets.

## Secret Access Design Checklist

Before granting permissions to a workload or pipeline, verify:

- Has the secret been classified and assigned an owner?
- Is it stored in an organization-approved secrets manager?
- Does each environment and workload have its own secret?
- Does the workload use identity/federation and short-lived credentials?
- Does the policy constrain exact principal, secret ARN, action, and environment?
- Are list, write, rotate, or delete permissions avoided when unnecessary?
- If using a customer-managed KMS key, are decrypt permissions scoped to that exact key?
- Is the secret fetched at runtime rather than placed into Terraform state/plans?
- Is `sensitive` being mistaken for preventing state storage?
- Are secrets kept out of outputs, logs, command lines, artifacts, images, and caches?
- Does rotation have a workflow to transition workloads and revoke old versions?
- Do caches/connection pools refresh before credentials expire?
- Do audit logs record the principal and secret ID without logging the secret value?
- Are retry/backoff and explicit handling for `AccessDenied`, throttling, and timeouts implemented?
- Is there a runbook to revoke, rotate, and investigate if a secret is exposed?

## Operations and Periodic Inspection Checklist

- Review which principals have read each secret and revoke unneeded permissions.
- Check for secrets without owners or past expiration.
- Verify rotations succeed and applications use current versions.
- Verify old secrets are disabled at the right time.
- Scan repositories, images, artifacts, and logs for exposed credentials.
- Check whether state and saved plans contain secret values; restrict read access accordingly.
- Inspect cross-account policies, KMS key policies, and workload trust policies.
- Monitor anomalous access, authentication failures, and excessive request rates.
- Test recovery or restoration procedures for secret metadata per service requirements.
- Run incident response drills to confirm credentials can be revoked and reissued within target timeframes.

Fetching secrets from a secret management system on a least-scope basis reduces copies, limits permissions, and improves traceability. When Terraform manages infrastructure and access permissions while workloads fetch secrets at runtime using their own identities, organizations can keep secrets out of source code, minimize sensitive data in state/plans, and rotate credentials without sharing a single static key across components.
