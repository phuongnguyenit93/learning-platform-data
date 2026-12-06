# Managing Multiple Accounts or Multiple Regions with Clear State Boundaries

When a Terraform system deploys across multiple cloud accounts or multiple geographic regions, configurations must clearly specify which resources belong to each state's management scope. Putting every environment, account, and region into a single large state causes even minor changes to produce massive plans, expands required access permissions, and forces multiple teams onto the same deployment cadence. Splitting state too finely, on the other hand, complicates dependency, output, and release management.

Good design balances three boundaries: **provider** determines which account and region Terraform calls APIs against; **state** defines the set of resources Terraform manages together; **module** encapsulates reusable configuration logic. These three concepts are related but not interchangeable. A provider alias does not create a separate state, and creating multiple workspaces does not automatically establish a security boundary across accounts.

After this lesson, learners will be able to:

- Choose state boundaries by environment, account, region, service group, and ownership.
- Configure providers for multiple accounts or regions, including aliases and role assumption.
- Design dedicated backend keys and CI/CD workflows per state.
- Share information across states without introducing circular dependencies or overly broad read permissions.
- Identify common pitfalls when deploying across multiple accounts/regions and refactoring state.

## 1. Distinguishing provider, state, and module

Terraform relies on three structural layers to deploy a large system:

| Component | Role | Example |
|---|---|---|
| Provider configuration | Selects API, authentication details, target account, and target region for resource operations | AWS account `123456789012`, region `ap-southeast-1` |
| State | Stores the mapping between Terraform addresses and real-world objects managed by that state | State of the production network in `ap-southeast-1` |
| Module | Encapsulates resources and configuration logic for reuse | Module creating VPC, subnets, and route tables |

A single configuration can declare multiple provider configurations using `alias`. A single Terraform run still uses one state backend and one workspace at a time. Therefore, two provider aliases in the same root module can manage resources in two accounts, yet those resources still live in the same state.

Conversely, two independent root modules can call the same source module, while each initializes with a different backend key and maintains a separate state. This is typically appropriate when environments or regions need independent deployment, access control, approval, and recovery.

## 2. Choosing state boundaries by lifecycle and ownership

### 2.1. Dimensions to consider

There is no single formula for every organization. Before splitting states, evaluate:

- **Environment:** development, staging, and production usually require different access permissions, release schedules, and protection levels.
- **Account:** security, logging, shared services, and workload accounts typically have distinct owning teams and permission policies.
- **Region:** each region may have its own endpoints, quotas, networks, data, and recovery procedures.
- **Service group:** core networking, identity, databases, and applications may follow different change lifecycles.
- **Ownership:** which team is permitted to read, plan, and apply changes for that set of resources?
- **Blast radius:** if a state breaks or an apply fails, how many systems are affected?

A state should contain resources that are operationally coupled, commonly changed together, and share the same trust boundary. Do not split state just to give every resource its own file; that creates excessive coordination points and multiplies inter-state data contracts.

### 2.2. Example state layout

A system with two environments, two workload accounts, and two regions can be organized as follows:

| Scope | Illustrative backend key | Purpose |
|---|---|---|
| Production, payments account, Singapore region, network | `prod/payments/ap-southeast-1/network.tfstate` | VPC and networking for the payments workload |
| Production, payments account, Singapore region, application | `prod/payments/ap-southeast-1/app.tfstate` | Compute and application resources |
| Production, payments account, Sydney region, network | `prod/payments/ap-southeast-2/network.tfstate` | Networking for the secondary or DR region |
| Production, payments account, Sydney region, application | `prod/payments/ap-southeast-2/app.tfstate` | Compute and application resources in the second region |
| Staging, staging account, Singapore region, platform | `staging/platform/ap-southeast-1/platform.tfstate` | Resources for testing |
| Shared services, shared account, Singapore region | `shared/services/ap-southeast-1/shared.tfstate` | Shared services within defined scope |

These key names are examples only. An organization may choose a single state for both network and application if they share the same owning team, lifecycle, and need to change together. If networking is managed by an independent platform team, splitting the state helps limit write permissions and blast radius.

### 2.3. Root module directory structure

A common layout separates live deployment configurations (*live configuration*) from reusable modules:

```text
terraform/
  modules/
    network/
    application/
    database/
  live/
    production/
      payments/
        ap-southeast-1/
          network/
          application/
        ap-southeast-2/
          network/
          application/
    staging/
      platform/
        ap-southeast-1/
          platform/
    shared-services/
      ap-southeast-1/
        foundation/
```

Each deployment directory is a root module that can have its own backend key, input variables, provider configurations, and pipeline. Root modules call source modules to reuse logic, without sharing state merely because they use the same module.

## 3. Separating backend keys for each state

For collaborating teams, a remote backend stores state centrally, supporting access control and locking when multiple operators work concurrently. Every independent root module must point to a distinct state location. With an S3 backend, you can use partial backend configuration in HCL:

```hcl
terraform {
  backend "s3" {}
}
```

Example backend config file for the production network state in Singapore:

```hcl
bucket  = "company-terraform-state"
key     = "prod/payments/ap-southeast-1/network.tfstate"
region  = "ap-southeast-1"
encrypt = true
```

Initialize the root module with the corresponding backend file:

```bash
terraform init -backend-config=backend-prod-payments-sg.hcl
```

Backend files for application, Sydney region, or staging must use distinct keys. Never share a single key across multiple root modules because subsequent writes can overwrite each other's state or cause pipelines to operate unexpectedly on the same set of resources.

The `region` value in the S3 backend configuration specifies the region holding the state bucket. It can differ from the region the AWS provider uses to create resources. Backend and provider are two separate configurations and may require different identities or access roles.

Do not place access keys, secret keys, or long-lived tokens in backend files committed to a repository. Use workload identity, environment variables, profiles, or authentication mechanisms approved by the organization. Enable encryption, versioning, least-privilege access, and appropriate locking on state storage.

## 4. Configuring multiple accounts and regions with provider aliases

### 4.1. One root module coordinating two scopes

When two sets of resources must be managed within a single change, the root module can declare multiple provider configurations. The following example uses the AWS provider to create resources in a primary account and a disaster recovery account:

```hcl
variable "primary_account_id" {
  type = string
}

variable "primary_role_arn" {
  type = string
}

variable "primary_region" {
  type = string
}

variable "dr_account_id" {
  type = string
}

variable "dr_role_arn" {
  type = string
}

variable "dr_region" {
  type = string
}

provider "aws" {
  region              = var.primary_region
  allowed_account_ids = [var.primary_account_id]

  assume_role {
    role_arn = var.primary_role_arn
  }
}

provider "aws" {
  alias               = "dr"
  region              = var.dr_region
  allowed_account_ids = [var.dr_account_id]

  assume_role {
    role_arn = var.dr_role_arn
  }
}

module "primary_network" {
  source = "../../../../../modules/network"

  providers = {
    aws = aws
  }

  network_name = "primary"
}

module "dr_network" {
  source = "../../../../../modules/network"

  providers = {
    aws = aws.dr
  }

  network_name = "disaster-recovery"
}
```

`allowed_account_ids` causes the provider to refuse operations if the actual identity does not belong to the declared account. This is an extra safeguard against deploying to the wrong account. The roles in the example need trust policies permitting the CI/CD or operator identity to assume them, while granting least-privilege permissions for the managed resources.

The root module passes provider configurations into child modules via the `providers` attribute. Child modules use the `aws` provider mapped from the root module; reusable child modules should not hardcode fixed account or region details.

### 4.2. Conventions in child modules

Child modules should declare the provider source and version constraints, leaving the root module to supply authentication and region settings:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}

variable "vpc_cidr" {
  type = string
}

variable "network_name" {
  type = string
}

resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = var.network_name
  }
}
```

The version constraint above simply illustrates how to declare a compatible range; real projects should select and test suitable provider versions and commit `.terraform.lock.hcl` so initializations select providers consistently. Child modules should not declare their own `provider` blocks in order to remain reusable and compatible with module `for_each` or `count`.

If a child module genuinely needs two provider configurations of the same type, it must declare accepted aliases in `configuration_aliases`, and the root module maps each alias via `providers`. Only add aliases when module logic actually needs to operate across multiple scopes simultaneously.

Example of a child module needing a second provider to configure a resource in a replica region:

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [aws.replica]
    }
  }
}

data "aws_caller_identity" "replica" {
  provider = aws.replica
}
```

In the root module, map provider configurations for both the default name and the alias required by the child module:

```hcl
module "replication" {
  source = "../../../../../modules/replication"

  providers = {
    aws         = aws
    aws.replica = aws.dr
  }
}
```

### 4.3. When to use separate root modules and states?

Provider aliases are suitable when a tightly coupled change must affect multiple accounts or regions at once, such as configuring a replication relationship between two regions. If regions have independent release schedules, ownership, or recovery procedures, use separate root modules and states per region.

Do not place hundreds of resources belonging to different teams and accounts into a single state just to reference provider aliases. Large states increase access scope, plan duration, and the consequences of a mistake. An apply can also partially succeed: resources in the first account change while an API call in the second account fails.

## 5. Managing credentials and trust boundaries

Each account should have dedicated deployment roles or a controlled identity federation mechanism. Pipelines obtain identity from workload identity/OIDC or centralized authentication, then assume a role into the target account. Avoid issuing direct long-lived access keys to individual developers.

Principles to enforce:

- Use separate roles per environment or service scope when write permissions must be isolated.
- Restrict trust policies by identity, repository, branch, CI/CD environment, or equivalent platform conditions.
- Separate state read permissions from state write and infrastructure modification permissions if the platform supports it.
- Verify account ID, subscription ID, or project ID before performing operations.
- Never use the same production identity for staging merely to simplify setup.
- Retain audit logs for role assumption and resource mutation operations.

Profile names or role names alone are not sufficient proof of targeting the right account. Verify the actual identity with provider guards such as `allowed_account_ids` and caller identity checks during verification steps. Regions must also be declared explicitly; avoid relying on default regions from developer machines or runners.

## 6. Sharing outputs across states

When the application state needs subnet IDs managed by the network state, `terraform_remote_state` can be used to read outputs from the foundational state:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "prod/payments/ap-southeast-1/network.tfstate"
    region = "ap-southeast-1"
  }
}

module "application" {
  source = "../../modules/application"

  subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

This illustrates how outputs are passed, not a recommendation to grant broad state read access. Anyone with permission to read a remote state object can typically read the entire state contents in the backend, not just the referenced outputs. State can contain sensitive data. If the application team is not permitted to read the network state, export the necessary values through a more controlled sharing channel, such as Parameter Store, a service catalog, DNS, or restricted output artifacts.

Keep contracts between states small and stable. Export only required values such as VPC IDs, subnet IDs, or endpoints. Avoid having state A read state B while state B also reads outputs from A; circular dependencies make deployment and recovery order indeterminate.

If an output structure must change, update it in a backward-compatible manner: add the new output, update consumers, observe migrated pipelines, and only then remove the old output. Never rename or delete shared outputs without identifying all consumers.

## 7. Designing CI/CD per state

Each root module and state should have a dedicated pipeline or a clearly parameterized job. Pipelines can use an environment/account/region matrix, but each job must explicitly specify:

- Root module directory and Terraform version.
- Backend configuration and state key.
- CI/CD identity permitted to access the target account.
- Region, account ID, and input variables.
- Plan file, approvers, and apply scope.
- State locking mechanism and concurrency limits for the same state.

Conceptual example of a step sequence:

```text
Select root module: live/production/payments/ap-southeast-1/network
Obtain CI/CD identity and assume role into target account
terraform init with matching backend config
Verify workspace, account ID, and region
terraform plan -out=tfplan
Store plan in protected location and require approval
terraform apply tfplan
Verify outputs and resource status
```

Never reuse the same plan file across two accounts or two regions. A plan is generated within the context of a specific configuration, provider, variables, and state; it must be regenerated if any of those change. Plan files may also contain sensitive data, so access permissions and retention must be controlled.

CI/CD should lock or serialize applies targeting the same state. Independent states can run in parallel if there are no operational dependencies or shared API rate limits. If the application state depends on the network state, the pipeline must reflect the order: deploy the foundation first, then deploy consumers. Avoid using a single monolithic job holding production permissions across every account when unnecessary.

## 8. Handling shared and global resources

Some components are used across multiple regions or accounts without needing duplication everywhere. For example, an organization might have a DNS management account, a centralized logging account, a hub network, or a shared artifact repository. Identify which resources are:

- **Regional:** VPCs, subnets, route tables, compute, databases, and many services with regional endpoints.
- **Account-level:** IAM roles, policies, account baselines, and certain security and logging configurations.
- **Shared or global:** DNS zones, central registries, service catalogs, or centrally managed platform resources.

Do not assume a resource with the same name in two regions is the same object. Nor should you assume global resources can be created repeatedly in every state. Verify the scope of the service and provider resource before selecting the owning state. Each real-world object should have only one managing Terraform address within the same operational model.

## 9. Common pitfalls in multi-account and multi-region management

| Pitfall | Cause | Prevention or remediation |
|---|---|---|
| Creating resources in the wrong account | Wrong default credentials or profile used | Explicitly assume role, set `allowed_account_ids`, verify caller identity before plan/apply |
| Creating resources in the wrong region | Relying on runner or local machine default region | Declare region in provider and verify in pipeline |
| Multiple root modules sharing a backend key | Copying backend files and forgetting to change the key | Establish key naming conventions with environment, account, region, and service; check in review |
| Assuming provider aliases create separate states | Confusing provider and state | Split root modules/backend keys when independent lifecycles and permissions are needed |
| Child module using wrong provider | Failing to pass alias via `providers` or module configuring provider itself | Declare mappings at root and keep child modules reusable |
| One overly large state | Combining multiple owners and lifecycles in one state | Split by ownership and blast radius; plan migrations with backups |
| Too many tiny states | Splitting per individual resource or attribute | Group resources that commonly change together and reduce output contracts |
| Circular dependencies between states | Root modules reading each other's outputs | Design unidirectional dependencies, separating foundation and consumer layers |
| Exposing sensitive info via remote state | Consumers granted state read access just for a few outputs | Use a narrower output sharing channel or keep secrets out of state |
| Concurrent applies causing conflicts | Multiple pipelines operating on the same state or shared resource | Use state locking, CI concurrency controls, and explicit deployment order |
| Drift across regions | Manual edits or inconsistent deployments | Run plans per region, version modules, and release systematically |
| Difficult recovery from regional failure | States and failover processes untested | Keep states isolated, back them up, and run periodic failover/recovery drills |

## 10. Changing state boundaries safely

When a state must be split by account, region, or owning team, it is a risky migration activity. Do not simply move backend files or copy state objects and let two states manage the same resource.

A migration procedure should include:

1. Inventory resource addresses, real-world IDs, dependencies, and owning teams in the current state.
2. Define target states, backend keys, provider configurations, permissions, and output contracts.
3. Take recoverable backups and freeze related state-writing pipelines.
4. Choose an appropriate binding transfer method: refactor addresses with `moved` blocks or `terraform state mv`, or import into the target state after removing bindings from the source state under a controlled process.
5. Ensure that at any point in time only one state is responsible for managing an object.
6. Run separate plans for the source state and target state; confirm no unexpected create or destroy actions.
7. Update consumers, pipelines, backend permissions, and operational documentation.
8. Re-enable applies only after independent review and confirmation of a rollback plan.

Moving resources between two remote states may involve multiple steps and mechanisms depending on the backend, Terraform version, and management tooling. Test first on a copy or staging environment. Do not manually edit state JSON as a substitute for a migration procedure.

## 11. Design exercise

A company has three accounts: `shared-services`, `production`, and `staging`. The payments application needs to run in Singapore and Sydney. Networking is managed by the platform team; the application team is only allowed to deploy compute and databases into provisioned subnets. The `shared-services` account manages shared logging and DNS. Production requires approval before apply, while staging can deploy automatically.

Propose a design addressing these questions:

1. Which root modules and states should exist? Which resources belong to states by account, region, or service?
2. Which roles must pipelines assume when deploying network, application, logging, and DNS?
3. When should provider aliases be used in a single root module, and when should separate root modules/states be created per region?
4. How should subnet IDs and endpoints be passed from the platform state to the application state without granting overly broad state read access?
5. How can staging deploy automatically while production requires approval?
6. If the Sydney region fails, how can it be recovered without impacting the Singapore state?

A reasonable design separates network states by account and region owned by the platform team; application states by environment, account, region, and service; and logging/DNS states by shared scope. Pipelines use dedicated roles, verifying account ID and region before plan/apply. Application states receive subnet IDs via a controlled output contract. Each region has its own backend key and lock; an outage in Sydney does not force changes to the Singapore state. Production has an approval gate, while staging uses the same tested modules with separate variables and permissions.

## 12. Key takeaways

Provider configurations decide where Terraform operates; state defines which set of objects Terraform manages; modules enable logic reuse. Choose state boundaries based on lifecycle, ownership, and blast radius; use dedicated backend keys for each boundary; verify accounts and regions before deploying; share outputs via small contracts; and organize independent pipelines with locking and clear dependency ordering. Provider aliases are useful for a single change coordinating multiple scopes, while environments or regions requiring independent operations should have separate root modules and states.
