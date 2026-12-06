# Using Separate Directories or Root Modules for Environments

A system typically has multiple environments such as development, staging, and production. Each environment may use different cloud accounts, regions, resource sizes, networks, access permissions, and deployment lifecycles. When using Terraform, a clear organizational pattern is to create a separate directory or root module for each environment while reusing shared child modules.

Each root module is an independent entry point for a Terraform run. This organization separates configuration, backend, state, input variables, and deployment permissions across environments. Teams can keep the same deployment pattern in shared modules while independently controlling values and resource scope for each environment.

After this lesson, learners can:

- Explain what a root module is and how Terraform determines the active configuration directory.
- Organize a repository with separate directories or root modules for each environment.
- Reuse child modules without sharing state across environments.
- Configure separate backends and state keys for development, staging, and production.
- Manage variables, provider configurations, credentials, and module versions per environment.
- Design a workflow to promote the same module version across multiple environments.
- Recognize the risks of running in the wrong directory, backend, workspace, or variable set.
- Build CI/CD pipelines with controlled execution scope and permissions.

## 1. Root Modules and Terraform Environments

A root module is the set of Terraform configuration files in the working directory where the Terraform command is executed. `.tf` files in the same directory are processed as a single root module configuration. When a root module invokes another module via a `module` block, the invoked module is a child module.

Example:

```text
terraform-live/
├── modules/
│   ├── network/
│   ├── application/
│   └── database/
└── environments/
    ├── dev/
    ├── staging/
    └── production/
```

In this structure, each environment directory is an independent root module. The directories under `modules/` contain child modules called by multiple root modules.

```mermaid
flowchart TD
    M[Shared child modules]
    D[Root module: dev]
    S[Root module: staging]
    P[Root module: production]
    D --> M
    S --> M
    P --> M
    D --> DS[State: dev]
    S --> SS[State: staging]
    P --> PS[State: production]
```

The three root modules can reference the same module sources, while each root module has its own backend/state and its own set of variables. Thus, modifying a shared module can affect multiple environments on the next plan, while the environments' states are never merged into a single state.

## 2. Why Use Separate Directories for Each Environment?

Separate directories make environment boundaries visible directly in the repository layout. Operators can immediately see which root module represents dev, staging, or production.

Key benefits:

- **Configuration separation:** each environment can have appropriate backend, provider, variable, and module versions.
- **State separation:** each root module has its own state, reducing the chance of one apply accidentally impacting another environment.
- **Permission separation:** the production pipeline can use separate credentials and require stricter approvals.
- **Clearer reviews:** pull requests clearly indicate which directories and environments are affected.
- **Phased rollouts:** the same module version can be validated in dev and staging before being promoted to production.
- **Reduced operational confusion:** Terraform commands run inside a designated directory with matching variable files and backend.

However, separate directories do not guarantee safety automatically. If two directories point to the same state key, share overly broad credentials, or manage the same remote resource, environment boundaries can still be violated. Backends, providers, and access permissions must be designed alongside the directory layout.

## 3. Designing the Repository Structure

A common pattern places reusable modules in one area and environment root modules in another:

```text
infrastructure/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── application/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── database/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
├── environments/
│   ├── dev/
│   │   ├── backend.tf
│   │   ├── providers.tf
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── dev.tfvars
│   ├── staging/
│   │   ├── backend.tf
│   │   ├── providers.tf
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── staging.tfvars
│   └── production/
│       ├── backend.tf
│       ├── providers.tf
│       ├── main.tf
│       ├── variables.tf
│       └── production.tfvars
└── README.md
```

`README.md` in the diagram is just an illustrative part of the repository layout. Each environment directory is a separate root module; the `.tf` files inside that directory together form one configuration.

### Shared modules and environment root modules

Shared modules contain reusable deployment logic. Environment root modules are responsible for supplying concrete values and wiring modules together.

Example `environments/dev/main.tf`:

```hcl
module "network" {
  source = "../../modules/network"

  name       = "platform-dev"
  vpc_cidr   = var.vpc_cidr
  subnet_map = var.subnet_map
}

module "application" {
  source = "../../modules/application"

  environment = var.environment
  network_id  = module.network.network_id
  subnet_ids  = module.network.private_subnet_ids
  instance_type = var.instance_type
}
```

`environments/staging/main.tf` and `environments/production/main.tf` can invoke the same module sources while passing different values. When root modules need the same logic, place that logic in a child module instead of copying entire resource blocks into each environment.

### Avoiding configuration duplication across environments

Copying identical `main.tf` files into dev, staging, and production increases the risk of configuration drift. One environment may receive a bug fix while another is missed.

Prefer:

- Placing shared resource logic in child modules.
- Moving environment-varying values into input variables.
- Keeping intentional differences in the root module or separate variable files.
- Using version constraints or commit references to control module sources.
- Reviewing module changes as changes that can affect multiple consumers.

Do not over-abstract every difference into dozens of variables just to make three root modules look identical. If an environment genuinely has a different architecture or security requirement, express that difference clearly in configuration.

## 4. Separate Backends and State per Environment

Separating root modules while sharing one state defeats the goal of isolation. Each environment needs its own state location, such as an appropriate backend key or workspace for the design.

Example S3 backend in `environments/dev/backend.tf`:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/dev/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

In `environments/staging/backend.tf`, the key can be:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/staging/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

In `environments/production/backend.tf`, the key can be:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

These examples use the AWS S3 backend with a native lock file, supported starting in Terraform 1.10. Verify the actual Terraform version and locking mechanism of your backend; other backends have their own configurations.

### State keys must differ

If dev and production both use the key `platform/terraform.tfstate`, both root modules can read and write the same state. This is dangerous because an apply from dev could overwrite production mappings.

Define state identity based on backend, key/path, and workspace. Every environment must have its own state, appropriate read/write permissions, and proper state locking.

| Environment | Example state key | Goal |
| --- | --- | --- |
| Dev | `platform/dev/terraform.tfstate` | Experimentation and development. |
| Staging | `platform/staging/terraform.tfstate` | Pre-production verification. |
| Production | `platform/production/terraform.tfstate` | Managing production infrastructure with restricted permissions. |

### Protecting state per environment

State can contain sensitive data. Beyond separating keys, you should:

- Enable encryption at rest and TLS in transit.
- Restrict backend permissions by environment or role.
- Enable locking to prevent concurrent operations on the same state.
- Enable versioning or backups according to recovery policy.
- Enable audit logging for state access and changes where supported by the service.
- Restrict read access to raw state and plan artifacts.

Sharing a single bucket is not wrong in every case. The same storage service can be used provided keys, permissions, policies, and workflows are clearly separated. For environments with high isolation requirements, consider separate accounts or backends.

## 5. Separate Provider Configurations and Credentials

Environments may live in different cloud accounts or projects. Root modules should configure provider targets explicitly and obtain credentials from the runtime environment instead of hardcoding them in HCL.

Example `providers.tf`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}
```

Credentials are supplied via the execution environment, such as workload identity/OIDC or runner roles. Never write access keys or secret keys directly in a `provider` block or committed `.tfvars` files.

### Separating accounts or projects per environment

A common model:

| Environment | Cloud account/project | Pipeline permissions |
| --- | --- | --- |
| Dev | Development account/project | Can be granted permission to create and delete test resources within bounded scope. |
| Staging | Pre-production account/project | Change permissions subject to approval and testing policies. |
| Production | Production account/project | Dedicated executor, least-privilege permissions, and approval gate. |

If an organization shares an account, it must at minimum separate roles, networks, naming, tags, quotas, and backend permissions. Separating accounts generally provides a stronger boundary for credentials and resources.

### Provider aliases for multiple accounts

A root module occasionally needs to access multiple accounts—for instance, creating resources in an application account and reading information from a central network account. Provider aliases can be used:

```hcl
provider "aws" {
  alias  = "network"
  region = var.aws_region

  assume_role {
    role_arn = var.network_read_role_arn
  }
}

data "aws_vpc" "shared" {
  provider = aws.network
  id       = var.shared_vpc_id
}
```

Only use aliases when a root module genuinely requires multiple provider configurations. Name aliases by role, pass providers explicitly into child modules, and verify each data source/resource targets the right account. Do not infer provider targets from directory names.

## 6. Environment Variables and Configuration Differences

Root modules can use the same input variable names while receiving different values through separate `.tfvars` files.

`variables.tf`:

```hcl
variable "environment" {
  description = "Deployment environment name"
  type        = string
}

variable "aws_region" {
  description = "AWS region for the environment"
  type        = string
}

variable "vpc_cidr" {
  description = "VPC CIDR block"
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type for the workload"
  type        = string
}
```

`dev.tfvars`:

```hcl
environment   = "dev"
aws_region    = "ap-southeast-1"
vpc_cidr      = "10.10.0.0/16"
instance_type = "t3.small"
```

`staging.tfvars`:

```hcl
environment   = "staging"
aws_region    = "ap-southeast-1"
vpc_cidr      = "10.20.0.0/16"
instance_type = "t3.medium"
```

`production.tfvars`:

```hcl
environment   = "production"
aws_region    = "ap-southeast-1"
vpc_cidr      = "10.30.0.0/16"
instance_type = "m7i.large"
```

The values above are illustrative. CIDRs, instance types, and regions must fit actual architecture, quotas, and service requirements. Production variable files should be carefully reviewed since they can substantially change system cost and capacity.

### Variable files are not a default place to store secrets

`.tfvars` files can be committed if they contain only non-sensitive configuration and are reviewed. If secrets are involved, do not commit those files. Use a secret manager, workload identity, or protected environment variables. `sensitive = true` masks display in some Terraform outputs, but it does not strip values from state or saved plans.

### Do not let defaults mask the environment

Critical values such as `environment`, account ID, region, or state key should not have defaults that make it easy for operators to deploy to the wrong target unintentionally. Require explicit inputs or enforce checks with validation:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}
```

Validation checks input values, but it does not verify that credentials point to the right account. Pipelines must verify the actual identity before plan/apply.

## 7. Calling the Same Module from Different Root Modules

Root modules can call a shared module using a relative path:

```hcl
module "network" {
  source = "../../modules/network"

  name       = "platform-${var.environment}"
  vpc_cidr   = var.vpc_cidr
  subnet_map = var.subnet_map
}
```

When directory structures change, recheck `source` paths. Terraform resolves local module sources relative to the root module's configuration location. Do not assume paths are resolved from the repository root or an arbitrary shell directory.

### Using controlled module versions

When modules are published via a Registry or Git, root modules can pin a version or ref:

```hcl
module "network" {
  source  = "app.terraform.io/company/network/aws"
  version = "~> 2.4"

  name     = "platform-${var.environment}"
  vpc_cidr = var.vpc_cidr
}
```

With local shared modules in the same repository, source changes can affect all root modules referencing that path on the next init/plan. To promote specific module versions sequentially through dev, staging, and production, publish modules with immutable versions, tags, or commit SHAs and update each root module along a promotion path.

Do not allow production to automatically pick up every change on an active development module branch. Identify a tested revision and promote that same revision.

## 8. How Do Separate Directories Differ from Terraform Workspaces?

Terraform CLI workspaces let a single root module configuration use multiple independent states in a backend that supports workspaces. This is a different mechanism from creating separate directories/root modules.

| Criterion | Separate directories/root modules | CLI workspaces |
| --- | --- | --- |
| HCL configuration | Can have per-environment configuration | Typically shares a single root module configuration |
| State | Separated by each root's backend key/location and config | Separated by workspace within the same backend |
| Large environment differences | Expressed clearly in files and configurations | May require many workspace-based conditionals/variables |
| Provider/account | Can be configured separately per root module | Can vary by variable, requiring tight controls |
| Deployment permissions | Easy to bind separate pipelines and credentials per root | Must map workspaces to corresponding permissions and approvals |
| Risk of mis-execution | Running in the wrong directory or backend | Selecting the wrong workspace |

### When to choose separate directories?

Prefer separate root modules when environments have one or more major differences:

- Different cloud accounts or projects.
- Different backend/state locations or access permissions.
- Different architectures, resource sets, or provider configurations.
- Different approval, release, and executor workflows.
- Production requires clear review and operational boundaries.

### When can workspaces be suitable?

CLI workspaces can work well when environments are similar deployments of the same configuration, differing only in a few variables and sharing the same backend/operational permission model—for example, creating short-lived test environments from a single root module.

Workspaces are not a security isolation mechanism. Anyone with backend and provider access can operate across workspaces. Never use workspaces as a substitute boundary for cloud accounts, IAM, or approval policies.

### Both can be combined

A repository can use separate directories for dev, staging, and production, where each directory has its own `default` workspace. Or a test environment root module can use multiple temporary workspaces. What matters is that state identity and access permissions are clearly understood, avoiding layered state selection that makes it hard for operators to identify the deployment target.

## 9. Running Terraform in the Right Directory and Environment

With a separate-directory structure, operators must change into the right root module before running Terraform.

Example for dev:

```bash
cd environments/dev
terraform init
terraform workspace show
terraform plan -var-file="dev.tfvars"
```

Example for staging:

```bash
cd environments/staging
terraform init
terraform workspace show
terraform plan -var-file="staging.tfvars"
```

Example for production:

```bash
cd environments/production
terraform init
terraform workspace show
terraform plan -var-file="production.tfvars"
```

These commands only illustrate the operational flow. Before applying, inspect the backend, workspace, account/project, region, variables, and plan. Never reuse the same saved plan across multiple environments; a plan is bound to the state and context that produced it.

### Checks before plan/apply

A context verification step can include:

```bash
terraform version
terraform workspace show
terraform providers
```

Also verify the cloud identity using the provider's official tooling. For AWS, for example, check the current account ID and role before running a production plan or apply. Do not infer the account solely from a directory named `production`.

### Do not share working directories between uncoordinated jobs

Each CI job should have its own filesystem workspace or safe checkout mechanism. Never let two jobs overwrite `.terraform` files, saved plans, or temporary variable files in the same working directory. State locking protects backend state, not local files modified concurrently by two jobs.

## 10. Promotion Flow from Dev Through Staging to Production

Separating root modules helps teams roll out the same module version across environments in a controlled order.

```mermaid
flowchart TD
    A[Change module or root configuration] --> B[Plan and test in dev]
    B --> C{Dev passes?}
    C -- No --> A
    C -- Yes --> D[Promote same revision to staging]
    D --> E[Plan, integration test, and review staging]
    E --> F{Staging passes?}
    F -- No --> A
    F -- Yes --> G[Production approval]
    G --> H[Plan production with prod state and vars]
    H --> I[Review production impact]
    I --> J[Executor applies saved plan]
    J --> K[Post-deployment checks]
```

Promoting the same revision does not mean sharing a plan file. Each environment has its own state, variables, and provider target, so a separate plan must be generated for each environment.

### Same module version, different environment inputs

A sound process aims to run the same module version across all three environments. Differences in instance sizes, replica counts, CIDRs, or feature flags are passed through controlled inputs.

Example:

| Attribute | Dev | Staging | Production |
| --- | --- | --- | --- |
| Module version | `2.4.1` | `2.4.1` | `2.4.1` |
| Instance type | `t3.small` | `t3.medium` | `m7i.large` |
| Replicas | 1 | 2 | 4 |
| Approval | Lightweight or automated | Team review | Production approval |
| Executor | Dev identity | Staging identity | Production identity |

Values are illustrative. If production requires an emergency hotfix, record that revision and sync it back to shared branches or versions through the release process.

### Plans must be generated separately per environment

Never generate a saved plan in dev and apply it to staging or production. A plan embeds state, provider, and variable details of the environment where it was created. The pipeline must generate a fresh saved plan in the corresponding root module, store the artifact with proper permissions, and bind approval to the right environment.

## 11. CI/CD for Multiple Root Modules

Pipelines should determine target root modules based on repository changes and project policy. When a shared module changes, plans may need to run for all environments consuming that module. When only `environments/dev` changes, planning production is not necessarily required unless dependencies or policies demand it.

### Environment-scoped pipelines

A job can take an explicit environment and run inside the corresponding directory:

```yaml
jobs:
  plan-dev:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: environments/dev
    steps:
      - uses: actions/checkout@v4
      - run: terraform init -lockfile=readonly
      - run: terraform validate
      - run: terraform plan -input=false -var-file=dev.tfvars -out=dev.tfplan
```

Staging and production jobs require matching working directories, variables, credentials, backends, and approvals. This example only illustrates selecting a root module; real pipelines must protect artifacts and approvals and avoid printing state or JSON plans containing sensitive data to logs.

### Environment-based permissions

- Dev can use a role allowed to create/delete test resources in a dedicated account.
- Staging uses a role with production-like permissions scoped to the staging account/project.
- Production only uses an executor identity protected by approval gates and least privilege.

If a single role has administrative rights across all accounts, separating directories provides no matching security boundary. Credentials and backend permissions must be genuinely separated.

### Concurrency per state

Each root module/state needs a stable concurrency group. For example, two workflows applying `environments/production` must share the same group even if their workflow names differ. Backend locking must remain enabled because someone could run Terraform from a local machine or another pipeline.

If two root modules have separate states yet manage the same remote resource, separate state locks and concurrency groups will not prevent conflicts. Assign a single state owner for each resource and use outputs or data sources to share information.

## 12. Drift and Unexpected Differences Across Environments

Dev, staging, and production can diverge over time due to manual changes, hotfixes, provider version differences, or module revisions. Track drift separately for each state.

A plan in dev does not tell you whether production has drift. Run plans with the right backend, workspace, provider, and variables for each environment. If production has out-of-band changes outside Terraform, investigate the cause before applying so you do not overwrite a valid hotfix.

### Keeping module versions aligned

Record the module version or Git commit used in each environment. If dev runs a newer version while production stays on an older one, that difference may be intentional during promotion. Still, maintain release records and a clear promotion path to avoid uncontrolled environment divergence.

### Comparing environments without mixing states

Configurations, module versions, inputs, and plan summaries can be compared across environments. Never take raw state from one environment to replace or edit another environment's state. Each state is an independent data source with its own lineage and lifecycle.

## 13. Migrating from One Multi-Workspace Root Module to Separate Directories

A team may start with one root module and CLI workspaces `dev`, `staging`, and `production`, and later want to split into separate directories. This is a structural change affecting backends and states; it is not simply copying `.tf` files.

A migration process requires:

1. Inventorying resources in each workspace.
2. Documenting current backends, workspaces, provider configurations, and inputs.
3. Creating new root module directories for each environment.
4. Refactoring HCL and turning differences into explicit inputs.
5. Preserving resource addresses or preparing `moved` blocks where addresses change.
6. Determining the target state location for each root module.
7. Backing up state before migration.
8. Transferring state using an appropriate backend/Terraform procedure without allowing two root modules to manage the same remote resource.
9. Running plans in each new root module and verifying there are no unintended replacements or destroys.
10. Re-enabling pipelines only after confirming ownership, backend, and workspace.

Never run apply from a new directory against an empty state before mappings have been moved or properly imported. Terraform may propose recreating the entire existing infrastructure.

### Resource addresses changing when moving root modules

Resource addresses in state can include module paths. If a resource moves from an old root module into a child module or a new root module, its address may change. Use state move/import or a tested migration procedure to preserve mappings. `moved` blocks are useful for address changes within the configuration/state scope Terraform supports; they do not automatically move resources between two independent backend states in every case.

## 14. Common Issues and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Production plan proposes recreating all resources | Using an empty state, wrong backend/key, or wrong workspace. | Stop apply; verify backend, workspace, and state mapping. |
| Dev and staging overwrite each other's state | Two root modules share the same state key. | Separate state identities and recheck backend configuration. |
| Running commands in the wrong environment | Wrong working directory or `-var-file`. | Print/verify root path, workspace, variables, and provider identity in the pipeline. |
| Changing a local module immediately alters production | Root modules share a mutable local source path. | Pin revisions or publish module versions for controlled promotion. |
| Staging and production diverge unexpectedly | Variable files, module versions, or hotfixes were not recorded. | Compare release records, inputs, and plans per environment. |
| Dev credentials can modify production | Shared role with overly broad permissions. | Separate service identities and backend/provider permissions by environment. |
| Dev saved plan used in production | Pipeline does not bind artifacts to environments. | Generate separate plans per environment's state, variables, and providers. |
| Two pipelines modify one state concurrently | Missing concurrency group or backend locking. | Share a concurrency key per state and enable backend locking. |
| Splitting directories triggers resource replacement | Resource address or state mapping changed. | Back up state, plan migration, and review plan before apply. |

## 15. Environment Operations Workflow

1. **Select root module:** identify the directory matching the target environment.
2. **Verify backend:** confirm the state key/location and locking.
3. **Verify workspace:** confirm the workspace in the root module if workspaces are used.
4. **Verify provider identity:** verify the actual account/project, region, and role.
5. **Load variables:** use the right environment variable file and protected secret store.
6. **Initialize:** run `terraform init` with the lock file per project procedure.
7. **Validate configuration:** run fmt/validate and automated checks.
8. **Generate separate plan:** save the plan per environment and specific commit.
9. **Review:** inspect resource actions, drift, replacements, quotas, and security.
10. **Approval:** require an approval level matching the environment.
11. **Apply:** executor uses the exact saved plan and dedicated credentials.
12. **Verify:** check state, outputs, health checks, and metrics.
13. **Record:** log module version, commit, plan artifact, approval, and deployment result.

## 16. Directory and Root Module Design Checklist

**Structure**

- Does each environment have a clear root module?
- Is shared logic encapsulated in child modules?
- Is there excessive HCL duplication across environments?
- Are intentional differences expressed via inputs or dedicated configuration?

**State and backend**

- Does each environment have a distinct state identity?
- Are backend keys/paths and workspaces clear?
- Are state locking, encryption, backups, and access controls configured?
- Is any remote resource managed by multiple states?

**Providers and variables**

- Does the provider target the right account/project and region?
- Are credentials separated by environment and least privilege?
- Do variable files match the root module and contain no committed secrets?
- Are critical values verified before plan/apply?

**Release and CI/CD**

- Are module versions/revisions tracked and promoted in a controlled manner?
- Are saved plans generated separately for each environment?
- Do approval gates and executor identities vary by risk level?
- Are concurrency groups keyed by state identity?
- Are post-deployment checks and audit records in place?

## Conclusion

Separate directories or root modules make the boundaries between dev, staging, and production explicit in Terraform configurations. By combining shared modules, separate backends/states, provider identities, and per-environment variables, teams can reuse logic while independently controlling deployments. Keep state identities clear, promote the same module revision across environments, generate separate plans for each state, and protect apply permissions. Directory structure is only meaningful when backends, credentials, ownership, and pipelines are likewise separated along the right scope.
