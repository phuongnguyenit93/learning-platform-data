# Understanding That Workspaces Separate State Without Automatically Separating Credentials

The word "workspace" in Terraform often leads users to think of a completely independent environment. In reality, Terraform CLI workspaces create a separate state for each workspace within the same root module configuration and backend. The workspaces still share HCL code, provider configurations, and the authentication method used by the Terraform process.

This means `dev` and `prod` can have different states while still using the same credentials as the user running the command. Selecting the `prod` workspace does not grant production permissions, does not switch to a different cloud account, and does not establish a security boundary. To isolate access, you must configure separate identities, roles, backend permissions, and pipelines appropriately.

This lesson helps distinguish state isolation from credential isolation, use workspaces for their intended purpose, and choose a safe way to organize environments.

## 1. Learning Objectives

After this lesson, learners can:

- Explain how Terraform CLI workspaces create separate states.
- Distinguish a workspace from a root module, backend, cloud account, and deployment environment.
- Identify which components are shared across workspaces in the same root module.
- Distinguish backend access credentials from provider credentials.
- Explain why selecting a workspace does not automatically change cloud identity or permissions.
- Create, list, select, and delete workspaces with the Terraform CLI.
- Use `terraform.workspace` within an appropriate scope.
- Provision provider identities and backend access following the principle of least privilege.
- Choose between workspaces, separate root module directories, or separate backends for each environment.
- Design CI to verify workspace, identity, and state before plan/apply.

## 2. What Is a Terraform CLI Workspace?

### 2.1. One configuration, multiple states

From the same root module, the Terraform CLI can maintain multiple workspaces. Each workspace has its own state, so Terraform tracks a separate set of resource instances for that workspace.

Example of a configuration using `dev`, `staging`, and `prod` workspaces:

```text
Root module: infrastructure/application

Configuration (HCL):
  main.tf
  variables.tf
  outputs.tf

Workspaces:
  default  -> state A
  dev      -> state B
  staging  -> state C
  prod     -> state D
```

Workspaces use the same source configuration. When a different workspace is selected, Terraform reads the corresponding state and computes a plan for the current configuration against that state.

A workspace does not create a separate copy of the `.tf` directory, does not create a separate provider configuration, and does not generate a separate set of credentials.

### 2.2. State is separated, configuration is shared

| Component | Across CLI workspaces in the same root module |
|---|---|
| State bindings and tracked resource instances | Separate per workspace |
| `.tf` files and module sources | Shared |
| `required_providers` and provider version selection | Shared within the root module |
| Provider blocks and aliases | Shared |
| Backend configuration | Shared backend configuration; backend stores state per workspace |
| Credentials from process environment/profile | Usually shared unless actively changed |
| Input variables | Same declarations; values can differ if caller supplies different inputs |
| Cloud access permissions | Not automatically separated by workspace |

Separate state keeps Terraform from mixing bindings across workspaces. However, state separation is not synonymous with a security boundary.

### 2.3. A workspace is not a cloud account

The `prod` workspace is merely the name of a state context. It does not automatically:

- Create an AWS account, Azure subscription, or Google Cloud project.
- Switch `AWS_PROFILE`, workload identity, or service principal.
- Grant an IAM role or permission to access production resources.
- Change a provider alias or region unless the configuration explicitly does so.
- Separate backend credentials or state read/write permissions.
- Prevent someone with backend and cloud access from operating on another workspace.

If a contributor holds credentials with production permissions, selecting the `dev` workspace does not weaken those credentials. Likewise, selecting the `prod` workspace cannot help an identity lacking production permissions deploy successfully.

## 3. Authentication Layers to Distinguish

Terraform typically needs to authenticate with at least two independent systems: the backend storing state and the providers managing infrastructure.

### 3.1. Backend credentials

The backend is where Terraform stores state and may provide locking. For example, a backend can be object storage, a remote Terraform service, or another storage system.

Backend credentials determine whether the Terraform process can:

- Read the required state.
- Write state after an apply or state operation.
- Acquire and release state locks if the backend supports locking.
- Access the right bucket, container, workspace, or key.

These credentials are configured through the corresponding backend mechanism, environment, workload identity, or authentication method supported by the backend.

### 3.2. Provider credentials

Provider credentials are used to call platform APIs, such as AWS, Azure, Google Cloud, or SaaS services.

Provider credentials determine whether Terraform can:

- Read resources and data sources.
- Create, update, or delete resources.
- Assume a role or impersonate another identity if configured on the provider and permitted for the source identity.
- Read account, project, subscription, and region information.

Provider credentials typically come from environment variables, profiles, workload identity, service principals, instance identity, or another authentication mechanism supported by the provider.

### 3.3. The two credentials do not automatically sync

A backend and a provider may use the same identity platform, but that is due to how their authentication is configured, not because of the workspace.

For example, a process can use identity A to read state in storage and identity B (or a role assumed from A) to modify cloud resources. State read/write permissions and resource management permissions should be granted separately according to operational requirements.

Do not put secrets directly into the backend block or provider block in committed `.tf` files. Use secure credential mechanisms supported by the backend, provider, and CI.

## 4. Example: Workspaces Separate State While Using the Same Provider Identity

Suppose a root module deploys an application across multiple workspaces:

```hcl
variable "aws_region" {
  description = "Deployment AWS region"
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
}

variable "ami_id" {
  description = "Tested AMI for the application"
  type        = string
}

provider "aws" {
  region = var.aws_region
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "application-${terraform.workspace}"
    Environment = terraform.workspace
  }
}
```

The example includes the `ami_id` input declaration to make the root module complete. When selecting the `dev` or `prod` workspace, `terraform.workspace` can produce different names/tags, yet the provider still uses whatever credentials the Terraform process has loaded.

Suppose a user runs:

```bash
terraform workspace select prod
terraform plan
```

Terraform selects the `prod` state and uses the root module's provider configuration. If the environment currently provides dev account credentials, Terraform still authenticates with dev credentials. The workspace name does not automatically switch accounts.

### 4.1. Using a workspace to vary names or parameters

`terraform.workspace` can be used in expressions to name resources or choose non-sensitive configuration values:

```hcl
locals {
  environment = terraform.workspace

  instance_sizes = {
    dev     = "t3.small"
    staging = "t3.medium"
    prod    = "m6i.large"
  }
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = lookup(local.instance_sizes, local.environment, "t3.small")

  tags = {
    Environment = local.environment
  }
}
```

This is a way to vary configuration inputs based on the workspace name. It does not change credentials, roles, or access permissions. For attributes affecting cost or availability, review the default fallback and the plan for each workspace.

### 4.2. Avoid using workspace names as a security mechanism

Do not write security policies assuming the `prod` workspace can only be accessed by people with production permissions. A workspace name is a context chosen by a user or pipeline; it is not an authentication mechanism.

Access control must be enforced at the backend, cloud IAM, CI environments, and approval systems. If those layers allow an identity to access production, Terraform workspaces cannot stop that identity on their own.

## 5. Creating and Managing Workspaces with the CLI

### 5.1. Viewing the current workspace

```bash
terraform workspace show
```

This command displays the currently selected workspace in the initialized root module and backend. Before running plan/apply, check this output rather than assuming Terraform is in the right environment.

### 5.2. Listing workspaces

```bash
terraform workspace list
```

The currently selected workspace is marked with `*`. For example:

```text
  default
  dev
* staging
  prod
```

The list depends on the backend and workspace context currently in use. A workspace with the same name in another backend or root module is not necessarily the same state.

### 5.3. Creating a workspace

```bash
terraform workspace new dev
```

This command creates a new workspace and switches to it. If the name already exists, the command returns an error; to use an existing workspace, use `terraform workspace select`.

### 5.4. Selecting an existing workspace

```bash
terraform workspace select prod
```

This command switches to an existing workspace. It does not create a new workspace and does not change credentials.

### 5.5. Deleting a workspace

```bash
terraform workspace delete dev
```

Terraform normally refuses to delete a workspace that still has resources in its state. The `-force` option can bypass this check and delete the workspace/state without destroying real infrastructure. When that happens, resources may continue to exist while Terraform loses the bindings to manage them.

Do not use `workspace delete -force` as a way to clean up an environment. If the goal is to delete infrastructure, review and apply a destroy plan following your process; if the goal is to transfer ownership, perform a controlled state migration.

### 5.6. The `default` workspace

Every root module starts with the `default` workspace. This workspace cannot be deleted. If a team uses named workspaces, clearly define whether `default` is allowed for deployments or must remain empty.

In CI, check the current workspace and halt if it does not match the intended value. This helps prevent commands from accidentally running in `default`.

## 6. Providing Separate Values per Workspace

Workspaces separate state, but input variables are still declared in the same configuration. Actual values can be supplied via variable files, environment variables, or CLI arguments.

### 6.1. Using variable files

Example structure:

```text
infrastructure/application/
  main.tf
  variables.tf
  environments/
    dev.tfvars
    staging.tfvars
    prod.tfvars
```

`dev.tfvars`:

```hcl
aws_region    = "ap-southeast-1"
ami_id        = "ami-0123456789abcdef0"
instance_type = "t3.small"
```

`prod.tfvars` can contain different configuration values. The Terraform CLI does not automatically pick a file based on the workspace name; the pipeline or operator must pass the right `-var-file`.

```bash
terraform workspace select dev
terraform plan -var-file=environments/dev.tfvars
```

For production, ensure the selected file matches the workspace, backend, cloud identity, and deployment environment. A file named `prod.tfvars` does not verify that the operator is targeting production.

### 6.2. Using TF_VAR_ environment variables

Terraform can accept input variables from environment variables prefixed with `TF_VAR_`. For example:

```bash
export TF_VAR_aws_region="ap-southeast-1"
export TF_VAR_instance_type="t3.small"
```

Environment variables can be supplied by the CI environment or a secret manager. These values are inputs to the configuration; they do not automatically change cloud identity unless used by the provider configuration for that purpose.

Do not print the entire environment to CI logs, as doing so can expose tokens, passwords, or secrets.

### 6.3. Controlling input precedence and sources

Terraform has multiple variable sources, including defaults in variable declarations, `TF_VAR_` environment variables, auto-loaded tfvars, and CLI `-var`/`-var-file` flags. When multiple sources set the same variable, Terraform's precedence rules determine the final value.

For reproducible plans, CI should explicitly specify variable files and special inputs. When a plan differs from expectations, inspect the actual command, working directory, and loaded variable sources.

### 6.4. Do not place secrets in committed tfvars

Tfvars files can hold non-sensitive configuration, but passwords, API tokens, private keys, or credentials should not be committed. Supply secrets from a secret manager, protected CI variables, or authentication mechanisms that do not require long-lived secrets.

Marking a variable `sensitive = true` causes Terraform to redact the value in many outputs, but it does not remove the value from state or plan files. Protect the backend and artifacts separately.

## 7. Provider Credentials Are Not Separated Automatically by Workspaces

### 7.1. AWS example

The AWS provider can receive credentials from the environment, profiles, workload identity, or role assumption. Example using an explicitly passed role:

```hcl
variable "aws_region" {
  type = string
}

variable "deployment_role_arn" {
  description = "Role that the provider will assume"
  type        = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

The role ARN is a provider configuration; a workspace does not automatically create the role or grant permission to assume it. The source identity used by the runner must still be authorized to assume that role.

A pipeline can select `deployment_role_arn` by environment after verifying the workspace. This mapping must be explicit in CI or input configuration, and policies must prevent a dev job from unintentionally using a production role.

### 7.2. Source credentials and target role

When a provider assumes a role, distinguish:

- Source identity: the credentials the Terraform process initially uses.
- Target role: the role the provider requests to assume.
- Trust policy: determines whether the source identity is allowed to assume the role.
- Permission policy: determines which resources the target role is allowed to act upon.

Simply changing the `deployment_role_arn` variable does not create permissions. If the trust policy or source identity does not permit it, provider authentication will fail.

### 7.3. Other cloud providers

The same principle applies to other platforms:

- The Azure provider uses a service principal, managed identity, or workload identity as configured.
- The Google provider uses Application Default Credentials, service account impersonation, or workload identity federation.
- SaaS providers use dedicated tokens or credentials according to each service's mechanism.

In every case, selecting a workspace does not switch identity automatically. Configure the identity in the runtime environment or provider block and verify permissions on the target system.

## 8. Backend Credentials and State Access

### 8.1. The backend has its own configuration

Example of a root module using an S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket               = "company-terraform-state"
    key                  = "application/terraform.tfstate"
    region               = "ap-southeast-1"
    workspace_key_prefix = "workspaces"
  }
}
```

This backend stores workspace states according to the S3 backend's key mechanism. The workspace name helps the backend locate the corresponding state, while the credentials used to access the bucket still come from the backend's AWS authentication mechanism.

The `aws` provider block in the configuration does not automatically configure credentials for the S3 backend. The backend is initialized before providers perform resource operations and may use the same or a different identity depending on configuration.

### 8.2. Backend access is not provider access

An identity may be granted permission to read/write state without having permission to create cloud resources. Another identity may have provider permissions without being allowed to access the backend state.

Least-privilege design should consider these separately:

| Permission | Scope |
|---|---|
| Backend read | Read state for the right root module/workspace |
| Backend write | Write state during apply or state operations |
| State lock | Acquire/release locks if supported by the backend |
| Provider read | Read resources/data sources from cloud APIs |
| Provider write | Create/update/delete resources according to the approved plan |

If the backend only grants broad bucket/container-level permissions, the workspace name does not restrict a user to a single state. Backend policies or separate backend/storage boundaries are needed if stronger isolation is required.

### 8.3. Workspace permissions depend on the backend

Some remote Terraform services can provide RBAC or per-workspace permissions. That is a capability of the configured service/backend, not an automatic security property of CLI workspace names.

When using a backend with workspace-level permissions, explicitly check who is allowed to read, write, plan, and apply each workspace. Do not infer permissions from workspace names or from state files having different keys.

## 9. When Are Workspaces Appropriate?

### 9.1. Appropriate cases

Workspaces are generally useful when:

- The same configuration deploys multiple similar replicas.
- The replicas share the same access model and the same operations team.
- Differences are primarily input values and state instances.
- Separate states are needed quickly for sandboxes or preview environments.
- Operators clearly verify the current workspace before plan/apply.

For example: a team creates multiple test environments for feature branches with identical network structure and identical permission scope.

### 9.2. When to separate root modules or backends

Workspaces are generally not the right boundary when:

- Production requires markedly different identities or approvals from dev.
- Environments are managed by different teams.
- Backend access must be restricted per environment.
- Environments have substantially different provider configurations, module graphs, or lifecycles.
- State read permissions and apply permissions must be separated at a security level.
- Compliance or audit requirements demand independent administrative boundaries.

In those cases, consider separate root modules by directory and separate backend/state boundaries, along with separate pipelines/identities. Separating structures increases the number of configurations to maintain, but makes permissions and change scope clearer.

### 9.3. Comparing organizational approaches

| Criterion | CLI workspaces | Separate root modules | Separate backends |
|---|---|---|---|
| HCL configuration | Shared | Can share modules with separate root configs | Can be shared or separate |
| State | Separate per workspace | Usually separate per root/backend | Separate per backend boundary |
| Provider configuration | Shared in root module | Can differ per root module | Can differ |
| Credentials | Not separated automatically | Can be supplied separately via pipeline/provider | Can be supplied separately for backend and provider |
| Access permissions | Does not create a boundary by itself | Easy to bind to pipeline and root module | Allows clearer separation of backend permissions |
| Best suited for | Replicas with the same operational model | Environments with different configs/lifecycles | Environments requiring state access isolation |

These approaches can be combined. For example, a dev root module uses one backend, a prod root module uses another backend, and each root module can still use workspaces for similar replicas within its own scope.

## 10. Do Not Confuse CLI Workspaces with Remote Terraform Service Workspaces

A Terraform CLI workspace is a state context selected with `terraform workspace` inside a root module. A service such as HCP Terraform also has a workspace concept, but a workspace on that service can represent an administrative unit with its own variables, runs, permissions, and policies.

Do not infer that the two concepts share the same capabilities just because they share a name. When using remote execution or a remote backend, read the workspace model, permissions, and state mapping of the specific service in use.

If the service provides workspace-level RBAC, configure those permissions directly and test them with actual identities. CLI workspace selection by itself still does not grant or revoke cloud permissions.

## 11. Safe Workflow When Running Plan/Apply

### 11.1. Verify four contexts

Before running plan or apply, verify at minimum:

1. Root module: you are in the right configuration directory.
2. Workspace: the active state context selected.
3. Backend: state is read/written in the right location.
4. Provider identity: the cloud account/project/subscription, role, and region are correct.

Do not rely solely on the workspace name. Print or check the account identity with an appropriate tool/provider before deploying to production.

### 11.2. Local workflow example

```bash
terraform init
terraform workspace list
terraform workspace select dev
terraform workspace show
terraform plan -var-file=environments/dev.tfvars
```

Before applying, review the full plan and verify the provider identity. In production, execute through a pipeline with approvals and an audit trail.

### 11.3. Do not let an old workspace affect a new job

A shell or runner may retain a workspace context from a previous command. The `TF_WORKSPACE` environment variable can also affect which workspace Terraform uses in automation.

CI should explicitly set the workspace for each job, check it with `terraform workspace show`, and fail if it does not match the target. Do not rely on a workspace selected interactively in a previous terminal session.

### 11.4. Guardrails for production

Additional checks can be added in the pipeline:

- Only the production workflow is allowed to run with the protected production environment.
- Only the production identity is allowed to assume the production role.
- Verify workspace and backend before plan.
- Verify cloud account/project/subscription using the provider's identity command.
- Require approval before apply.
- Store the plan artifact securely and apply the exact approved plan if the workflow uses saved plans.
- Record audit logs for approver, commit, workspace, identity, and apply result.

Guardrails should be enforced by CI, IAM, and backend policies. An HCL condition based on `terraform.workspace` can help warn about misconfiguration, but it does not replace authorization in external systems.

## 12. CI Example: Explicit Workspace and Identity Selection

The following example illustrates a pipeline pattern for the dev environment. An actual workflow should obtain credentials from a protected environment or workload identity rather than hardcoding secrets in YAML:

```yaml
jobs:
  plan-dev:
    environment: dev
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.9.8

      - name: Configure cloud identity
        run: |
          # Configure OIDC/workload identity according to platform and organization
          echo "Identity is provided via the protected environment"

      - name: Initialize backend
        run: terraform init

      - name: Select and verify workspace
        run: |
          terraform workspace select dev
          test "$(terraform workspace show)" = "dev"

      - name: Verify provider identity
        run: |
          # Run the identity command for the cloud provider
          echo "Verify account/project before plan"

      - name: Plan
        run: terraform plan -var-file=environments/dev.tfvars
```

The `echo` commands in the identity steps are only illustrative placeholders. An actual pipeline must invoke the platform's real identity verification command and fail the job if the account/project is incorrect.

The `dev` workspace must already be created or provisioned in a controlled step; `terraform workspace select` only selects an existing workspace and does not create one automatically.

For production, use a separate protected environment, identity, and approval. Do not simply change `workspace select dev` to `workspace select prod` while keeping dev credentials or shared overly broad credentials.

## 13. Common Operational Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Thinking the `prod` workspace switches to the prod account | Workspaces only select state | Supply production provider identity/role explicitly |
| Thinking separate state means separate permissions | Backend credentials can read multiple workspaces | Configure backend RBAC or separate backend/storage boundaries |
| Using the same full-access credentials for dev and prod | Same identity can modify both environments | Use separate identities and protected pipelines |
| Running plan in an old workspace | Runner retains workspace from a previous run | Select and verify the workspace in every job |
| Not passing the right tfvars | Terraform uses defaults or different inputs | Explicitly specify `-var-file` and verify inputs |
| Confusing backend credentials with provider credentials | One step succeeds while the other is denied | Check state permissions and cloud API permissions separately |
| Using `terraform.workspace` as authorization | Workspace name is not a security control | Enforce permissions via IAM, backend, and CI |
| Deleting a workspace with `-force` | State is deleted while infrastructure remains | Verify ownership and migration before deleting |
| Using workspaces for environments with completely different permissions | Configuration and provider context are shared | Separate root modules, backends, and pipelines along security boundaries |
| Assuming HCP Terraform workspaces and CLI workspaces are identical | The two concepts have different governance models | Read documentation and configure RBAC for the specific service |

## 14. Process for Selecting an Environment Model

1. List the environments to deploy and identify who owns each environment.
2. Determine requirements for state separation, backend read/write permissions, and cloud API permissions.
3. Compare provider configurations, module graphs, and lifecycles across environments.
4. If environments share configuration and permission models, consider CLI workspaces.
5. If distinct identities, approvals, or backend access are needed, consider separate root modules/backends/pipelines.
6. Supply credentials through workload identity, roles, or an appropriate secret manager.
7. Test actual permissions using each pipeline's identity.
8. Document workspaces, backends, accounts/projects, and input selection in the README.
9. Generate test plans in each environment and confirm no state or identity mix-ups.
10. Make workspace/identity verification steps mandatory guardrails in CI.

## 15. Pre-Plan/Apply Checklist

- [ ] Correct root module and backend have been initialized.
- [ ] `terraform workspace show` returns the expected workspace.
- [ ] No stale `TF_WORKSPACE` or unexpected runner context is present.
- [ ] Correct variable file and environment inputs are used.
- [ ] Backend identity has least-privilege permissions to read/write the right state and lock.
- [ ] Provider identity/role matches the expected account/project/subscription.
- [ ] Source identity is permitted to assume the target role per the trust policy.
- [ ] Workspaces are not mistakenly treated as a security boundary.
- [ ] Plan has been thoroughly reviewed, including replacements and destroys.
- [ ] Production has a protected environment and approval before apply.
- [ ] Plan artifacts, state, and logs are protected.
- [ ] Backend and provider permissions have been tested separately.

## 16. Self-Assessment Questions

1. Which components do Terraform CLI workspaces separate, and which do they share?
2. Why does the `prod` workspace not automatically switch the provider to the production cloud account?
3. How do backend credentials differ from provider credentials in purpose?
4. Can an identity read state without having permission to create resources? Explain.
5. For what kinds of expressions is `terraform.workspace` appropriate?
6. When are CLI workspaces suitable for multiple environments?
7. When should separate root modules or backends be used instead of workspaces?
8. Why must CI select and verify the workspace in every job?
9. What can happen when deleting a workspace that has state using `-force`?
10. What needs to be verified before applying to production?

Learners are ready to operate multiple environments when they can clearly explain state context, backend access, and provider identity, select the right workspace or root module boundary, and verify actual permissions before every plan/apply.
