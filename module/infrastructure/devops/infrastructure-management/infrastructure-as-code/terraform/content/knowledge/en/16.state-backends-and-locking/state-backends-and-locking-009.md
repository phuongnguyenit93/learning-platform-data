# Managing Backend Credentials Separately from Providers

## 1. Why Separate Credentials?

Terraform uses two types of connections with different purposes while managing infrastructure:

- **Backend** stores and accesses Terraform state, and can also provide a state locking mechanism when multiple processes operate concurrently.
- **Provider** communicates with the target platform or service to read, create, update, and delete resources such as virtual machines, networks, databases, or buckets.

Both components may connect to the same cloud provider yet require different permissions. The backend only needs permission to access the state storage location and related locking mechanisms. The provider needs permission to manage infrastructure resources within the module's scope.

For example, an AWS deployment team might use one IAM role to read/write state in S3 and a different IAM role to create VPCs, subnets, EC2 instances, or databases. Sharing a single broad-privilege credential for both purposes means an incident in one flow can compromise both state data and infrastructure.

Separating credentials helps:

- Enforce the principle of least privilege for each task.
- Limit blast radius if a credential is compromised.
- Easily audit who or which process accessed state versus who changed infrastructure.
- Rotate credentials independently.
- Diagnose authentication failures faster because it is clear whether the error occurred at the backend or provider.
- Design CI/CD with distinct identities for accessing state and deploying resources.

In Terraform, backends and providers are declared in different places and have different initialization lifecycles. Understanding this boundary makes configuration safer, especially when using remote backends and automated runners.

## 2. Backends and Providers Serve Two Distinct Roles

A backend is the component Terraform uses to store state. A backend can be a local backend on the host machine or a remote backend such as S3, Azure Blob Storage, Google Cloud Storage, Terraform Cloud, or another supported backend service.

A provider is a plugin that connects to a platform's API to manage resources. A configuration can use multiple providers, including multiple configurations of the same provider via aliases.

| Aspect | Backend | Provider |
|---|---|---|
| Purpose | Stores, reads, and writes Terraform state; supports locking if available | Manages infrastructure resources and reads data from APIs |
| Declaration | `backend` block inside the `terraform` block | `provider` and `required_providers` blocks |
| Timing | Configured during `terraform init` and used by state-requiring commands | Installed/initialized during `terraform init`, then used during plan/apply |
| Required credentials | Permissions to access the backend and lock operations if needed | API permissions to read or modify resources |
| Scope | One backend per root module at a time | Can have multiple providers and provider aliases |
| Example | Read/write state object in a bucket | Create VPCs, EC2 instances, IAM roles, or databases |

A backend is not a provider. Declaring an AWS provider does not automatically configure credentials for an S3 backend. Conversely, credentials accessing an S3 backend do not implicitly grant the AWS provider permission to create EC2 instances or VPCs.

Even when both use the AWS SDK and read profiles on the machine, they remain two independent authentication configurations. Explicitly specify the intended identity for each role.

## 3. When Does Terraform Need Backend Authentication?

Terraform needs to access the backend to read state, write state, or perform lock-related operations. Some backend operations occur right during `terraform init`, while state read/write operations continue during `plan`, `apply`, and state commands.

General flow:

1. Terraform reads the backend configuration in the `terraform` block.
2. `terraform init` configures or initializes the backend.
3. Terraform authenticates with the backend using a mechanism supported by that backend.
4. During plan/apply, Terraform accesses state and locks state if supported by the backend.
5. Terraform initializes providers and uses provider credentials to call resource management APIs.
6. Upon apply completion, Terraform writes the new state via the backend.

You can visualize the two flows:

```mermaid
flowchart TD
    A["Terraform CLI"] --> B["Backend authentication"]
    B --> C["Remote state storage / lock"]
    A --> D["Provider authentication"]
    D --> E["Cloud or service API"]
    C --> F["State read/write"]
    E --> G["Read / create / update / delete resources"]
```

The backend usually must be configured and accessible before Terraform can work normally with state. Provider credentials are used when Terraform needs to communicate with the target service. A backend authentication failure can break `init` or state operations; provider errors usually surface when the provider needs to read or modify resources.

Do not diagnose every credential error as a provider error. Check which command failed and whether the error message indicates the backend endpoint or resource API denied access.

## 4. Declaring Backends and Providers in HCL

Example of a root module using the S3 backend and AWS provider:

```hcl
terraform {
  required_version = ">= 1.5.0"

  backend "s3" {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
    profile = "terraform-state"
  }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

provider "aws" {
  region  = "ap-southeast-1"
  profile = "infrastructure-deployer"
}
```

In this example:

- The S3 backend uses the `terraform-state` profile to access the state bucket.
- The AWS provider uses the `infrastructure-deployer` profile to call infrastructure management APIs.
- The two profiles can map to two different IAM roles or identities.
- Bucket, key, and region are backend routing information; `profile` is a credential configuration name, not a raw secret.

This configuration illustrates identity separation at the profile level. The execution account must have both profiles available, and each profile should be granted permissions scoped to its task. If the runtime environment sets global credential variables, check how the SDK resolves credential sources to avoid accidentally using the same identity for both flows.

Do not place access keys, secret keys, or session tokens directly in HCL. Configuration files are usually committed to source control and may be stored in artifacts or logs.

## 5. Backends Cannot Use Terraform Variables Like Providers

The backend block has its own limitations. The backend is initialized before Terraform fully evaluates input variables, locals, data sources, and resource expressions. Therefore, you cannot reference Terraform values such as `var.*`, `local.*`, data sources, or resource attributes inside backend configuration.

Invalid example:

```hcl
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
```

The backend cannot use `var.state_bucket` as shown above because Terraform needs to know the backend before processing input variables.

You can use partial backend configuration and supply non-secret parameters during init:

```hcl
terraform {
  backend "s3" {}
}
```

Then:

```bash
terraform init \
  -backend-config="bucket=company-terraform-state" \
  -backend-config="key=network/production.tfstate" \
  -backend-config="region=ap-southeast-1"
```

You can use a separate backend configuration file:

```bash
terraform init -backend-config="production.backend.hcl"
```

The backend config file typically holds routing parameters and non-secret options. Do not put passwords, access keys, secrets, or tokens in this file because the merged backend configuration can be stored in the Terraform data directory and saved plans.

## 6. Credential Sources for Backends

Authentication mechanisms depend on the specific backend. Terraform does not have a single universal credential used across all backends. Backends typically integrate with standard platform authentication mechanisms.

Common sources:

- Environment variables supported by the platform SDK.
- Cloud CLI profiles or credentials files.
- IAM roles attached to virtual machines or runners.
- Workload identity or OIDC federation.
- Cloud platform managed identities.
- Application default credentials.
- Tokens managed in the Terraform CLI configuration for Terraform Cloud or Terraform Enterprise.
- Custom authentication mechanisms supported by the backend.

Prefer short-lived identities such as roles or workload identity when supported by the platform. This reduces the need to store long-lived access keys on runners.

For example, a runner on AWS can assume a role via an instance profile or CI/CD OIDC mechanism. The S3 backend and AWS provider can be configured to use appropriate identities or profiles per organizational policy.

With the AzureRM backend, authentication can use Azure CLI, service principal, managed identity, or workload identity depending on the environment and supported version. With the GCS backend, Application Default Credentials or appropriate impersonation can be used. Read the corresponding backend documentation rather than assuming all backends accept the same environment variable names.

## 7. Separating AWS Profiles for S3 Backend and AWS Provider

An approachable way to separate credentials is to use two distinct profiles in AWS shared config/credentials.

Example in the AWS shared config file (typically `~/.aws/config`):

```ini
[profile terraform-state]
role_arn = arn:aws:iam::111122223333:role/TerraformStateAccess
source_profile = developer

[profile infrastructure-deployer]
role_arn = arn:aws:iam::444455556666:role/InfrastructureDeployment
source_profile = developer
```

This is an example of assume-role profiles. The source profile `developer` must have valid authentication and permission to assume the specified roles. In CI/CD, the source profile can be replaced by a runner identity or appropriate credential federation.

If using a shared credentials file, the source profile can be declared separately in `~/.aws/credentials` under the `[developer]` section; if the runner uses a credential process, instance role, or web identity, configure the source according to AWS-supported mechanisms.

Backend:

```hcl
terraform {
  backend "s3" {
    bucket  = "company-terraform-state"
    key     = "application/production.tfstate"
    region  = "ap-southeast-1"
    profile = "terraform-state"
  }
}
```

Provider:

```hcl
provider "aws" {
  region  = "ap-southeast-1"
  profile = "infrastructure-deployer"
}
```

The two profiles map to two different roles. The backend role can be restricted to accessing only the designated bucket/prefix and locking mechanism. The provider role has permissions to manage the resources needed by the module.

### Note on AWS Environment Variables

The AWS SDK follows a credential provider chain precedence order. Environment variables such as `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, or `AWS_SESSION_TOKEN` set in the environment can affect which identity the SDK uses, depending on configuration and SDK version.

When aiming to use two separate profiles, verify the runner environment does not inadvertently provide global credentials that force both backend and provider to use the same identity. Do not just set two `profile` values in HCL while ignoring injected environment variables.

If two completely independent identities are needed within one process, use credential mechanisms supported by the backend and provider to explicitly configure each flow. Verify actual identities with cloud verification tools and audit logs rather than inferring solely from profile names.

## 8. Provider Credentials Are Configured Separately

Providers typically offer multiple ways to receive credentials. With the AWS provider, for example, you can use a profile:

```hcl
provider "aws" {
  region  = "ap-southeast-1"
  profile = "infrastructure-deployer"
}
```

Or let the SDK obtain identity from the runner's role, environment variables, or web identity per platform configuration. There is no need to embed access keys in the provider block.

If a root module needs multiple accounts or roles, provider aliases can express different provider configurations:

```hcl
provider "aws" {
  region  = "ap-southeast-1"
  profile = "infrastructure-deployer"
}

provider "aws" {
  alias   = "security"
  region  = "ap-southeast-1"
  profile = "security-auditor"
}
```

Resources can choose the appropriate provider alias:

```hcl
resource "aws_security_group" "audit" {
  provider = aws.security

  name   = "audit-access"
  vpc_id = var.audit_vpc_id
}
```

Provider aliases do not configure backends. Backends do not have aliases like providers; a root module has one backend configured at a time. If separate state is needed for different parts of infrastructure, design appropriate root modules/workspaces/backend keys instead of trying to use provider aliases to select state stores.

## 9. Terraform Cloud and Terraform Enterprise Credentials

When using a remote backend with Terraform Cloud or Terraform Enterprise, Terraform CLI needs a token to connect to the corresponding hostname. This token is the credential for the state storage and workspace execution service, not the cloud provider credential.

You can log in with:

```bash
terraform login
```

This command initiates a workflow to generate or enter a token and stores authentication details in the Terraform CLI credentials file per user environment. For automation, you can provide the token via an environment variable keyed by hostname, for example:

```bash
export TF_TOKEN_app_terraform_io="..."
```

The environment variable name must match the Terraform Cloud/Enterprise hostname per Terraform CLI conventions. On Windows PowerShell, the way to set an environment variable in the current session is:

```powershell
$env:TF_TOKEN_app_terraform_io = "..."
```

Do not commit tokens to repositories or pass them in command-line arguments recorded in shell history. Tokens should be stored in a CI/CD secret manager and granted only to jobs needing workspace/state access.

If providers also need credentials for AWS, Azure, or GCP, supply those credentials separately. A Terraform Cloud token only authenticates with Terraform Cloud/Enterprise; it does not replace a provider's IAM role, service principal, or cloud identity.

## 10. Do Not Put Secrets in Backend Config or Command Lines

Terraform may store merged backend configuration inside the root module's data directory, typically under `.terraform`. Saved plans can also contain backend-related configuration and data. If secrets are passed directly in the backend block or via `-backend-config`, they may be saved inside those files.

Example of what not to do:

```hcl
terraform {
  backend "http" {
    address  = "https://state.example.internal"
    username = "terraform"
    password = "plain-text-password"
  }
}
```

Nor should secrets be passed via the command line:

```bash
terraform init \
  -backend-config="access_key=AKIA..." \
  -backend-config="secret_key=..."
```

Command arguments can appear in shell history, process listings, logs, or runner command recorders. Backend config can also be stored in `.terraform` or saved plans.

Instead:

- Use environment variables per backend documentation.
- Use protected profiles/credentials files.
- Use short-lived roles or workload identities.
- Use Terraform CLI credentials for Terraform Cloud/Enterprise.
- Keep non-secret parameters such as bucket, key, region, and hostname in backend config.
- Protect `.terraform`, saved plans, and logs as data that may contain sensitive information.

Not every backend supports the exact same way of passing credentials. Use the authentication mechanism specified by that backend's documentation.

## 11. Least Privilege for Backend and Provider

Backend and provider should be granted separate permissions by function.

### Backend Permissions

Depending on the backend, the backend identity may need to:

- Read current state.
- Write state after apply.
- Read object metadata or versions.
- Create, read, and delete lock records if the backend uses a separate locking mechanism.
- Access the exact designated bucket/container/key or workspace.

Do not grant full cloud administrative permissions merely to read/write one state object. Restrict resources and actions according to the specific backend.

### Provider Permissions

The provider identity needs API permissions corresponding to the resources/data sources in the module. For example, a module creating a VPC and EC2 needs permissions to read and modify networking objects, virtual machines, security groups, and related services.

Do not grant broad backend permissions to the provider if the provider does not need to manipulate state. Likewise, do not use the backend role to manage resources merely because that role has cloud access.

### Separation of Responsibilities Table

| Identity | Responsibility | Recommended Permissions |
|---|---|---|
| Backend identity | Read/write state and locks | Only the state storage location and related locking mechanism |
| Provider identity | Read/write cloud resources | Only the APIs and resources requiring management |
| CI/CD orchestration identity | Trigger jobs, fetch secrets, or assume roles | Only the permissions needed to issue required identities |
| Human reviewer | Review plans and approve | Read access to artifacts and approval rights per workflow |

Separating identities does not necessarily require four static users. Federation and short-lived roles can issue distinct permissions per job or stage.

## 12. Integrating Backend and Provider Credentials in CI/CD

In pipelines, backend credentials and provider credentials are usually supplied from a secret manager or workload identity. Clearly separate variables, profiles, or roles by purpose.

Conceptual pipeline:

```mermaid
flowchart TD
    A["CI job starts"] --> B["Obtain backend identity"]
    B --> C["terraform init / access state"]
    C --> D["Obtain provider identity"]
    D --> E["terraform plan"]
    E --> F["Review and approval"]
    F --> G["terraform apply"]
    G --> H["Backend writes updated state"]
```

Some environments may issue both identities when the job starts, while keeping permission scopes and usage separated. If a pipeline uses a single role for both, confirm that this is an intentional choice and the role's permissions do not exceed what is needed.

Practical principles:

- Use secret variables or workload identity; never store credentials in the repository.
- Grant credentials only to the jobs and durations that need them.
- Use short-lived roles instead of long-lived access keys whenever possible.
- Restrict backend permissions by state key/workspace.
- Restrict provider permissions by resource and environment.
- Do not print environment variables or authentication configs to logs.
- Protect `.terraform`, state snapshots, and saved plans.
- Ensure plan and apply use the intended backend, workspace, and identity.
- Audit role assumptions and state accesses.
- Revoke credentials when the job finishes if the issuance mechanism requires it.

If plan and apply run in two separate jobs, design secure transfer of saved plans and credentials. The apply job must have appropriate backend and provider access to apply the exact plan, without receiving more secrets than necessary.

## 13. Diagnosing Backend and Provider Authentication Errors

When Terraform reports a credential error, first identify which command and component failed.

| Symptom | Area to Inspect | Questions |
|---|---|---|
| `terraform init` cannot access state bucket | Backend | Are profile, role, bucket policy, endpoint, and network correct? |
| Init reports Terraform Cloud token or permission error | Backend/CLI credentials | Does the token match the hostname and remain valid? |
| Init fails to configure backend | Backend config | Are backend block, partial config, and CLI files valid? |
| Plan fails to read resources from cloud API | Provider | Which profile/role is the provider using? |
| Apply gets AccessDenied creating resources | Provider | Does the role have the required API permissions? |
| Backend lock operation denied | Backend locking | Does the backend identity have permission for lock operations? |
| Works locally but CI fails | Execution environment | Does CI have the right profile, token, OIDC trust, and permissions? |

### Verification Workflow

1. Confirm the exact root module, backend, and workspace.
2. Determine whether the error occurred during `init`, when reading/locking state, during plan, or when the provider called an API.
3. Inspect the credential source the backend is configured to use.
4. Verify the actual backend identity using the platform's official verification tools.
5. Inspect provider profiles/roles independently of the backend.
6. Check policies, bucket/container permissions, network, and token scope.
7. Re-run the appropriate read/plan operation after fixing credentials.
8. Do not disable locking or broaden admin permissions just to make the error disappear.

Avoid pasting tokens, access keys, or full environment dumps into incident reports. Record only profile/role names, error types, and request IDs needed under security policy.

## 14. Migrating Backends and Changing Credentials

Changing backend credentials does not mean migrating state. If the backend location does not change and only the accessing identity changes, you typically only need to update the credential supply mechanism and verify Terraform still accesses the right state.

If backend configuration changes, Terraform may require reinitialization:

```bash
terraform init -reconfigure
```

Depending on the situation, `-reconfigure` tells Terraform to reconfigure the current backend without attempting to move state. If you need to move state from an old backend to a new backend, follow an appropriate migration workflow and consider:

```bash
terraform init -migrate-state
```

Do not use these two options interchangeably. Before migrating:

- Verify source and target backends.
- Verify credentials can read source state and write target state.
- Back up state using the backend's mechanism.
- Check workspaces and state keys.
- Stop other pipelines or users operating on the same state.
- Read Terraform prompts and confirm the right destination.
- After migration, verify the new state and run a plan to check resource bindings.

If only rotating tokens/roles, avoid unnecessary state migrations. If changing backend location or workspace mappings, follow a controlled migration workflow.

## 15. Common Misconceptions

- **"Declaring the AWS provider makes the S3 backend automatically use those credentials."** Incorrect. Backends are configured and authenticated separately.
- **"Backend credentials have permission to manage EC2."** Not necessarily. Backend permissions only need access to state and locks; provider permissions manage resources.
- **"Provider aliases select different backends."** Incorrect. Provider aliases select provider configurations; a root module has one backend configured at a time.
- **"You can use var or data sources in the backend block."** Incorrect. The backend is initialized before Terraform evaluates ordinary input expressions.
- **"Putting secrets in -backend-config is safe because they aren't in HCL."** Incorrect. Secrets can appear in command history, process lists, logs, the `.terraform` directory, or saved plans.
- **"A Terraform Cloud token replaces AWS/Azure/GCP credentials."** Incorrect. The token authenticates with Terraform Cloud/Enterprise; providers need separate identities to call cloud APIs.
- **"Init succeeding means the provider has sufficient permissions."** Incorrect. Backends and providers can authenticate at different times with different permissions.
- **"On AccessDenied errors, grant AdministratorAccess."** Do not do this. Identify the required APIs and resources and grant least privilege.
- **"Changing credentials requires migrating state."** Incorrect. Changing credentials and changing backend location are two distinct changes.

## 16. Secure Implementation Checklist

Before running Terraform:

- Identify the backend in use and where state is stored.
- Identify the backend identity and its read/write/lock permissions.
- Identify the provider identity and its resource management permissions.
- Check profiles, roles, tokens, and credential sources on the runner.
- Ensure backend config contains no secrets.
- Protect the `.terraform` directory, state, saved plans, and logs.
- Confirm the exact workspace and state key.
- Use state locking if supported by the backend.

In CI/CD:

- Supply credentials via secret manager or workload identity.
- Separate backend and provider permissions by task.
- Avoid long-lived credentials and overly broad permissions.
- Never log tokens, access keys, or environment dumps.
- Audit state access permissions and cloud operations.
- Use the exact reviewed saved plan when applying.

When changing credentials or backends:

- Distinguish credential changes from state migration.
- Verify permissions on both old and new backends.
- Back up and pause concurrent operations before migration.
- Choose `-reconfigure` or `-migrate-state` according to the exact goal.
- Inspect state and run a plan after changes.

## 17. Key Takeaways

The backend stores and protects Terraform state; providers manage resources on the target platform. The two components have separate configurations and credentials, even when both connect to the same cloud. Backends require read/write state and lock permissions; providers require API permissions suited to the resources/data sources the module uses.

Do not embed secrets in backend blocks, backend config files, or command-line arguments because this information can be stored in the Terraform directory, saved plans, shell history, or logs. Use profiles, credential chains, roles, workload identity, managed identity, or CLI tokens as supported by the backend. Separating identities, enforcing least privilege, and verifying the right authentication flows help Terraform operate more safely on both developer workstations and CI/CD.
