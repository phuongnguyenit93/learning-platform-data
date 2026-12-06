# Organizing Shared Resources and Environment-Specific Resources

A system typically has multiple environments such as development, staging, and production. These environments need to share certain foundational elements: DNS zones, core networks, image registries, logging platforms, identity services, or organization-wide security policies. At the same time, each environment must have its own dedicated resources such as application servers, databases, queues, load balancers, and network configurations serving that environment's workloads.

If everything is bundled into one root module and one state, a minor change in a test environment can make the production plan difficult to review; multiple teams also end up competing for the same state lock. If all code is duplicated for each environment, configurations easily drift over time and security updates become tedious. Good design clearly identifies which resources have a shared lifecycle, which belong exclusively to each environment, who owns them, and how the parts exchange data.

This lesson covers how to organize root modules, child modules, backends, states, providers, and pipelines to reuse code while maintaining operational boundaries. The goal is Terraform infrastructure delivery that is scalable, reviewable, and limits cascading impact across environments.

## Learning Objectives

After this lesson, learners will be able to:

- Classify shared resources and environment-specific resources based on ownership and lifecycle.
- Design a directory structure consisting of root modules per stack and reusable child modules.
- Choose appropriate state boundaries to limit blast radius, state locking contention, and access permissions.
- Exchange information between states via outputs, remote state, or a published service interface.
- Manage providers, credentials, regions, environment variables, and naming conventions consistently.
- Distinguish modules from workspaces and explain the limitations of workspaces for isolating production.
- Organize pipelines by dependency order, generate separate plans per environment, and verify changes before applying.
- Recognize common mistakes such as duplicate resource management, overly broad shared states, and excessive environment branching.

## 1. Distinguishing shared resources from environment-specific resources

Boundaries should not be decided solely by whether a resource can be accessed by multiple environments. The more important questions are who is responsible for changes, whether the resource lifecycle is independent, and which systems are affected if the resource is replaced.

### Shared resources

Shared resources typically have a longer lifecycle than a single application release and are used by multiple environments or teams. Examples include:

- Core networks, transit gateways, hub-and-spoke topologies, VPN connections, or links to internal networks.
- Shared DNS zones, domains, certificates, or name resolution services.
- Artifact registries, image repositories, and internal module registries.
- Centralized logging, metrics, tracing, audit, and alerting platforms.
- Workload identities, foundational roles, and organization-level security policies.
- Shared platform services such as secrets managers, key management, or routing services.

Shared resources are typically owned by a platform or infrastructure team. This team is responsible for changes, access permissions, backups, monitoring, and notifying consumers when changes affect them.

### Environment-specific resources

Environment-specific resources belong to a single environment and can be created, modified, or destroyed according to that environment's lifecycle. Examples include:

- Virtual machines, container clusters, load balancers, and autoscaling groups for the application.
- Databases, caches, queues, or buckets containing environment data.
- Security groups, application subnets, and dedicated routes when the network model requires them.
- Service accounts, policies, and secrets serving only that environment's workloads.
- Replica counts, machine sizes, retention settings, and capacity tailored to dev, staging, or production.

Production usually requires stronger protections, approval gates, and data policies than dev. Therefore, even when the module source code is identical, credentials, backends, input variables, and deployment workflows may differ.

### Example classification table

| Resource | Common classification | Deciding question |
|---|---|---|
| Organization-level DNS zone | Shared | Do multiple applications or environments manage records in one zone? |
| Application DNS record | Environment-specific or application-specific | Who owns the domain name and record lifecycle? |
| Central hub network | Shared | Do multiple VPCs/VNets or environments connect to this hub? |
| Production workload subnet | Production-specific | Are independent route policies, CIDRs, and change permissions required? |
| Platform image registry | Shared | Do multiple environments pull images from the same registry? |
| Production database | Production-specific | Are data, backups, access permissions, and availability requirements independent? |
| Centralized logging system | Shared | Can write permissions per environment and read permissions per team be separated? |
| Staging database connection secret | Staging-specific | Does the secret serve only one environment and one workload? |

A service can be shared at the platform layer while having dedicated configurations or objects at the consumer layer. For example, the logging platform is shared, while each application's log group or observability workspace may belong to its specific environment. Assign ownership for each concrete object rather than labeling the entire service broadly.

## 2. Choosing management boundaries and state boundaries

Terraform state records the resources managed by a root module. State boundaries should reflect ownership and operational lifecycles. There is no fixed number of states for every system; an overly large state increases blast radius, while too many tiny states create excessive dependency contracts and operational overhead.

A commonly effective split:

- One state for a shared foundation with an independent lifecycle, such as the core network.
- One state per environment or per workload that has independent change permissions and release schedules.
- Further state splits when there are clear reasons regarding access permissions, lifecycle, rate of change, or blast radius.

For example, the platform team owns the `shared/network` state; the application team owns `dev/app`, `staging/app`, and `prod/app`. The application team can read published outputs from the shared network state, but cannot recreate or delete the hub network.

### Why shouldn't everything be put into one state?

When the shared network and all dev, staging, and production workloads reside in a single state:

- Every plan may contain many unrelated changes.
- Teams compete for the same state lock even when modifying different environments.
- A destroy or replacement operation can affect multiple environments.
- Backend permissions are hard to scope per environment; someone managing only dev might need read/write access to a state containing production details.
- Partial apply failures make recovery more complex because multiple lifecycles are mixed together.

A large state can still make sense if resources must change as an atomic unit and share the same owner. However, it should not be chosen merely to have fewer configuration files.

### Why shouldn't state be split per individual resource?

Each independent state breaks the cross-state dependency graph. Pipelines must orchestrate apply order, pass data between states, and handle cases where one update succeeds while another fails. Splitting an application cluster into dozens of states without clear ownership boundaries forces the team to manage more contracts and release workflows than the benefits justify.

Split by units with independent owners, lifecycles, and change processes—not per individual resource simply because Terraform allows it.

## 3. Directory structure for multiple environments

A common structure places reusable child modules in `modules/`, while live deployment root modules reside in `live/`. Each root directory has its own backend, provider, variable, and output configurations.

~~~text
terraform/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── application/
│   └── database/
└── live/
    ├── shared/
    │   └── network/
    │       ├── backend.tf
    │       ├── providers.tf
    │       ├── main.tf
    │       ├── variables.tf
    │       └── outputs.tf
    ├── dev/
    │   └── application/
    │       ├── backend.tf
    │       ├── providers.tf
    │       ├── main.tf
    │       ├── variables.tf
    │       └── dev.tfvars
    ├── staging/
    │   └── application/
    └── prod/
        └── application/
~~~

`modules/network` describes how to create a network in a reusable way. `live/shared/network` is the root module that calls that child module to create the shared network. `live/dev/application`, `live/staging/application`, and `live/prod/application` are independent root modules sharing the application child module while maintaining separate backends and inputs.

Each root module is a unit where `terraform init`, `plan`, and `apply` can run independently. A child module directory should not be executed directly as a deployment stack if it is designed solely to be called from root modules.

### Root modules and child modules have different responsibilities

The root module decides:

- Backend and state key.
- Providers, regions, accounts/projects, and deployment identity.
- Environment-specific input variables.
- Which modules or resources are composed into a stack.
- Which outputs are published for other consumers.

A child module should focus on a single infrastructure capability with a stable interface. It accepts inputs via variables, creates resources, and publishes necessary outputs. A module should not pick workspaces, backends, or production credentials itself.

A module called from multiple root modules still belongs to the state of whichever root module is calling it. A module does not create its own state, nor is it a security boundary.

## 4. Reusing code while keeping environment configs clear

Module reuse gives environments a consistent infrastructure structure. Each environment supplies values appropriate to its needs and protection level.

For example, the dev environment's root module calls the application module:

~~~hcl
module "application" {
  source = "../../../modules/application"

  name          = "orders"
  environment   = "dev"
  instance_type = "small"
  min_size      = 1
  max_size      = 2
  network_id    = data.terraform_remote_state.shared_network.outputs.network_contract.network_id
  subnet_ids    = data.terraform_remote_state.shared_network.outputs.network_contract.private_subnet_ids
}
~~~

The staging root module can use the same source while passing larger sizes, different replica counts, or dedicated testing policies. Production can apply stricter capacity, backup, encryption, and availability zone settings.

Environment-specific values should be placed in separate variable files or pipeline configuration sources:

~~~hcl
# dev.tfvars
environment   = "dev"
instance_type = "small"
min_size      = 1
max_size      = 2
~~~

~~~hcl
# prod.tfvars
environment   = "prod"
instance_type = "large"
min_size      = 3
max_size      = 12
~~~

These are examples of configuration data, not a place to store credentials. Do not commit passwords, tokens, private keys, or production secrets into `.tfvars` files in a repository. Use a secret manager, workload identity, or CI credential injection mechanisms.

### Use data types to define input contracts

Modules should declare data types and validations to catch misconfigurations before making API calls:

~~~hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "capacity" {
  description = "Minimum and maximum instance counts"
  type = object({
    min = number
    max = number
  })

  validation {
    condition     = var.capacity.min >= 1 && var.capacity.max >= var.capacity.min
    error_message = "capacity.max must be greater than or equal to capacity.min and min must be at least 1."
  }
}
~~~

A strongly typed interface helps consumers understand what the module requires. Avoid passing an unstructured object with dozens of boolean flags such as `is_prod`, `enable_special_mode`, or `use_new_network` if those flags do not reflect a coherent contract.

### Avoid environment branching in every resource

A module may accept `environment` for naming, tagging, or selecting appropriate settings. However, if nearly every resource uses complex conditionals comparing `environment` to pick wildly different topologies, the module is likely carrying too many architectural differences.

Keep minor differences in configuration variables. When production has significantly different architecture, permissions, data handling, or lifecycle, consider a specialized module or a separate root module. Do not force every environment into a single monolithic module just to reduce directory count.

## 5. Dedicated backends and states per stack

Each root module needs a stable state identifier that does not collide with any other root module. With a remote backend, the state key or path should reflect the stack and environment.

Example S3 backend configuration:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "terraform/shared/network.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

In the production root module, the key might be `terraform/prod/application.tfstate`; staging and dev use different keys. Each root module can use its own backend config file or partial backend configuration supplied to `terraform init`.

Backend configuration is processed during `init` and has specific constraints. It cannot reference input variables, locals, or data sources the way regular resources do. Do not put access keys or secrets inside the `backend` block; use credential chains, role assumption, or authentication mechanisms supported by the backend.

The example above illustrates an S3 backend with a native lock file. Verify the Terraform version and backend features used by your project; locking configuration may differ in older versions or other backends. The backend must be protected with encryption, appropriate versioning/backups, least-privilege access, and locking when multiple processes may operate concurrently.

### State protection principles

- Each root module has a unique, stable key documented in operational procedures.
- Never allow two independent root modules to manage the same state key.
- Restrict backend read/write permissions by team and environment.
- Enable encryption and access controls at the storage layer; state can contain sensitive data.
- Enable locking if the backend supports it and avoid disabling locks to run in parallel.
- Maintain versioning or backups to recover from corrupted state or accidental operations.
- Audit who read, wrote, or modified state when the backend provides audit logs.

Separating keys does not automatically create security if every pipeline still uses the same credential with access to the entire bucket. Pair state boundaries with IAM, roles, or policies at the backend level.

## 6. Workspaces, environment directories, and isolation boundaries

Terraform workspaces allow a single root module configuration to maintain multiple independent states. This is useful for ephemeral environments or multiple deployments with identical structure and access models.

However, workspaces do not create a complete security boundary. Workspaces typically share the same configuration code, provider configuration, and deployment mechanism. If an operator has access to the production workspace, selecting the wrong workspace or wrong input variables can cause changes to production.

### When are workspaces appropriate?

- Creating short-lived environments for branches or testing.
- Deploying multiple replicas with nearly identical structure.
- Using the same workflow and access permissions, differing only in state and a few input variables.

### When should separate root modules and backends be used?

- Production requires different credentials or approvals from dev.
- Environments live in different accounts, subscriptions, projects, or regions.
- Different operations teams own the environments.
- Data, backup, network, or compliance policies differ.
- You want pipelines and backend permissions to allow a team to deploy only to a specific environment.

For those requirements, separate root directories and separate states typically provide clearer boundaries. You can still use the same child modules for code reuse while keeping backends, providers, and permissions independent per environment.

Do not rely on workspaces as the sole mechanism protecting production. Nor should you create one workspace per resource; a workspace is the state unit of an entire root module.

## 7. Connecting shared resources to environments

When a shared state creates resources that environment states need to reference, a stable data contract is required. There are three common approaches:

1. Publish outputs from the shared state and read them via `terraform_remote_state`.
2. Register required values in a discovery service or parameter store with separate access controls.
3. Use provider data sources to look up resources managed by another system, provided stable lookup criteria exist.

### Publishing clear outputs

The shared network root module can publish a contract object:

~~~hcl
output "network_contract" {
  description = "Network details published for consuming environments"
  value = {
    network_id         = module.network.network_id
    private_subnet_ids = module.network.private_subnet_ids
    region             = var.region
  }
}
~~~

The dev root module reads the output:

~~~hcl
data "terraform_remote_state" "shared_network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "terraform/shared/network.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  shared_network = data.terraform_remote_state.shared_network.outputs.network_contract
}
~~~

The application module can then accept `local.shared_network.network_id` and `local.shared_network.private_subnet_ids`. Outputs should have stable names, types, and semantics; treat them as an API between stacks. When changing output structures, coordinate between producer and consumers to avoid breaking environment pipelines.

### Security limitations of remote state

`terraform_remote_state` only exposes root outputs to the configuration interface, but to read them, the consumer still needs access to the state snapshot in the backend. State can contain sensitive data beyond the published outputs. Therefore, backend read access must be treated as sensitive permission.

If consumers only need a few IDs or configuration values and should not have read access to the state, publish those values through a dedicated service such as a parameter store, service discovery, or an internal API with restricted read access. Do not treat `sensitive` outputs as a security boundary between states.

### Data sources and ownership

If a resource is managed by another system, a provider data source can look it up by ID or controlled attributes. This lets consumers read status via API without accessing the producer's state. However, lookups by name or tag must be sufficiently unique and follow clear naming rules.

Do not declare the same object as a `resource` in two states. A data source is read-only; a `resource` asserts ownership and mutation rights. If two states both believe they own a VPC, bucket, or security policy, an apply or destroy can break infrastructure that the other state relies on.

### Cross-state dependencies

Terraform's dependency graph only manages dependencies within a single root module run. Reading remote state does not create a shared dependency graph between producer and consumer.

The pipeline or orchestration system must ensure:

- The shared foundation is deployed and verified before consumers rely on it.
- Output contract changes are reviewed before deploying consumers.
- Consumers are upgraded or migrated before the producer removes legacy outputs.
- Dependent environments are stopped or redirected before destroying shared resources.

You cannot rely on `depends_on` in one root module to orchestrate another root module. Express ordering in the pipeline or release process.

## 8. Managing providers and deployment identities

Providers determine how Terraform connects to APIs and which account/region receives the resources. The same module can be called across multiple environments, but the deployment identity and provider configuration must target the right scope.

Example of a root module using the AWS provider:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}
~~~

Version constraints should match providers tested by the project; for instance, `~> 5.0` allows compatible versions within the 5.x line according to Terraform's constraint rules. The lock file records the exact selected versions. Do not alter constraints or lock files outside of a reviewed change.

### Using provider aliases when one root module spans multiple scopes

Some stacks need to create resources across different accounts or regions. You can use provider aliases and pass specific providers into modules:

~~~hcl
provider "aws" {
  region = var.application_region
}

provider "aws" {
  alias  = "shared"
  region = var.shared_region
  assume_role {
    role_arn = var.shared_role_arn
  }
}

module "shared_dns_record" {
  source = "../../../modules/dns-record"

  providers = {
    aws = aws.shared
  }

  zone_id = var.shared_zone_id
  name    = var.application_domain
}
~~~

This is an illustrative example; child modules must declare appropriate provider requirements and avoid configuring credentials internally. Name aliases clearly by purpose or account, avoiding vague names like `aws2` or `other`.

If production and dev require distinct identities, the safer pattern is usually running each root module in a separate job with separate credentials. Do not rely solely on an `environment` variable to switch accounts if the runner retains broad permissions across all accounts.

### Credentials and least privilege

- Prefer workload identity, OIDC, or short-lived role assumption.
- Grant backend permissions and provider permissions separately; reading state and creating resources are distinct permissions.
- Never store access keys or passwords in HCL, tfvars, backend configs, or repositories.
- Use roles scoped strictly to the target environment and restricted by resource/scope.
- Log account, subscription, project, and region details during deployment without logging credentials.
- Require separate approvals for production and re-verify identity before applying.

## 9. Naming, tagging, and configuration differences across environments

Resource names should help operators identify the environment and owner. A simple convention can combine organization, application, environment, and component:

~~~hcl
locals {
  name_prefix = "${var.organization}-${var.application}-${var.environment}"

  common_tags = {
    Application = var.application
    Environment = var.environment
    ManagedBy   = "Terraform"
    Owner       = var.owner
  }
}
~~~

Apply the same convention across modules to aid searching and categorization. Do not name resources based solely on sequence numbers or the deployer's name; those do not help determine long-term ownership.

Tags support cost allocation, inventory, policy, and change tracing. However, tags do not create security boundaries on their own. Access controls must be enforced via IAM, network policies, and backend permissions.

### Using `for_each` with stable keys

When creating multiple similar resources, using `for_each` with meaningful keys is usually easier to manage than position-based `count`:

~~~hcl
variable "environments" {
  type = map(object({
    cidr = string
  }))
}

resource "aws_vpc" "environment" {
  for_each   = var.environments
  cidr_block = each.value.cidr

  tags = {
    Name        = "${var.application}-${each.key}"
    Environment = each.key
  }
}
~~~

When list ordering changes, stable keys prevent resource addresses from shifting merely because element positions changed. Note that this example creates multiple VPCs in a single state; if each environment needs independent permissions, lifecycles, or backends, deploy separate root modules instead of placing all environments into one map in one state.

## 10. Change control and pipelines per environment

A multi-environment pipeline must maintain consistent check quality while applying different permissions and approvals. Do not let a single job holding production credentials perform both dev plans and production plans without a clear justification.

A typical sequence:

1. Check formatting, validate, and verify module interfaces.
2. Initialize the root module with the correct environment backend.
3. Run `plan` with that environment's variables and credentials.
4. Store the plan in a protected location and review create/update/replace/destroy actions.
5. Require additional approval for production.
6. Apply the exact reviewed plan with the same configuration and context.
7. Verify resources and services; record the results.

Illustrative commands run from the repository root:

~~~bash
terraform -chdir=live/dev/application init
terraform -chdir=live/dev/application plan -var-file=dev.tfvars -out=dev.tfplan
terraform -chdir=live/dev/application show dev.tfplan
~~~

For production, run inside a production job and identity, use production variable files or variable sources, store the plan in a protected area, and require approval per policy. Do not copy a dev plan to production; a plan is tied to a specific root module, backend, state, and set of inputs.

### Sequencing between shared and environment stages

A pipeline can organize stages as:

- `shared-foundation`: deploys core networking, DNS, or platform services.
- `environment-foundation`: creates necessary environment-specific foundations.
- `application`: deploys the workload.
- `verification`: checks connectivity, health, and logs.

Not every application release needs to apply the shared foundation. Run the shared stage only when relevant changes occur or on the platform team's governance schedule. This reduces the risk of unnecessary changes to resources with many consumers.

### Preventing two pipelines from applying to the same state simultaneously

State locking prevents concurrent state writes when supported by the backend, but pipelines should still enforce concurrency controls to avoid long queues and competing applies. Do not disable locking to speed up runs. If one job is running, others should wait or be canceled per policy; do not force-unlock simply because a job is waiting.

Environments with separate states can deploy in parallel if they do not share changing resources and the backend/provider allows it. If multiple environments depend on a shared resource currently being modified, the pipeline must coordinate so consumers do not read a contract in an intermediate state.

## 11. Managing changes to shared resources

Shared resources can affect multiple environments. Changing a core network CIDR, DNS, foundational role, or logging endpoint can disrupt many consumers even though the plan belongs to only one state.

Before modifying a shared resource:

- Identify all consumers and owners.
- Check backward compatibility of output contracts.
- Determine whether the resource requires replacement or only an in-place attribute update.
- Assess downtime, routes, DNS TTLs, policies, and rollback feasibility.
- Notify consumer teams of the change window and verification steps.
- Generate a dedicated plan for the shared state and carefully review any replace/destroy actions.
- Roll out in phases if the platform permits, then verify each consumer.

### Safely changing output contracts

Suppose the output `private_subnet_ids` is changed to an object with a different name. Existing consumers may reference the old output directly. Removing the old output before updating consumers will break consumer plans.

A safe transition path:

1. Producer publishes the new output while retaining the old output.
2. Consumers are updated to use the new output and deployed.
3. Confirm no consumers still rely on the old output.
4. Producer removes the old output in a separate change.

This is a backward-compatible interface change. You cannot rely on Terraform's internal dependency graph to automatically discover all consumers in other states; an external inventory or contract registry is required.

### Protecting shared resources from accidental deletion

Consider `lifecycle.prevent_destroy` for critical resources:

~~~hcl
resource "aws_vpc" "shared" {
  cidr_block = var.shared_network_cidr

  lifecycle {
    prevent_destroy = true
  }
}
~~~

This is a configuration guardrail. It does not replace backups, backend permissions, plan reviews, or recovery procedures. If a resource is removed entirely from configuration, this guardrail may no longer protect it in the way operators expect; always inspect plans and enforce protection policies at the platform layer.

## 12. Safely refactoring structures or splitting state

When a project evolves from a single shared state into a shared state plus per-environment states, treat it as an ownership migration. Do not merely create a new directory and run `apply`; doing so can cause two states to attempt to manage the same object.

A migration procedure should include:

1. Listing current resources, Terraform addresses, and intended owners.
2. Determining which resources belong in the shared state and which belong in each environment state.
3. Scheduling an apply freeze and notifying relevant teams.
4. Taking a state backup and verifying readability/restorability.
5. Preparing the new configurations, backend keys, and access permissions prior to transferring ownership.
6. Performing state moves or imports following procedures tested for the backend and Terraform version in use.
7. Verifying the new state holds the exact resource IDs and the old state no longer claims the moved resources.
8. Running plans for both producer and consumers; confirming no duplicate creations, replacements, or unexpected destroys.
9. Re-enabling pipelines in dependency order and monitoring post-migration.

`moved` blocks are useful when refactoring resource addresses within the same state, such as moving a resource into a module or renaming an address. They do not automatically solve moving resources between two independent backends/states. Splitting state requires a proper ownership transfer procedure, backups, and verification on both sides.

Do not delete the old state before verifying the new state manages the resources correctly. Nor should two states both record a resource as if both hold mutation rights over it.

## 13. Common pitfalls when organizing multiple environments

| Symptom | Common cause | Remediation |
|---|---|---|
| Dev apply proposes changing production | Multiple environments share a state or wrong workspace selected | Verify workspace/backend and split roots/states by operational boundary |
| Two pipelines modify the same VPC | Shared resource declared in multiple states | Pick one state as owner; consumers use outputs or data sources |
| Module works in dev but fails in prod | Different provider, region, credentials, or input variables | Compare identities, versions, tfvars, and provider configs; pin dependencies |
| Consumer fails to read shared output | Wrong backend key, missing permissions, or changed output contract | Check backend, policies, and contract version; update consumers in order |
| Deleting a shared resource breaks multiple environments | Consumers not inventoried or destroyed in wrong order | Identify consumers, migrate workloads, and delete only when no dependencies remain |
| Frequent state lock contention | Multiple teams share an overly broad state or pipelines run concurrently | Split state by owner/lifecycle and configure concurrency controls |
| Production accidentally uses dev credentials | Pipeline lacks identity isolation or uses wrong provider alias | Scope credentials per job/environment and check account before plan/apply |
| Dev and prod code diverge over time | Copying configs and editing environments manually | Reuse child modules, keep differences in variables, and review shared changes |
| Duplicate backend keys | Copying root modules without changing backend config | Verify unique keys per root/state prior to `init` |
| Remote state used as a secret store | Consumers granted state read access just to fetch a small value | Publish needed data via parameter store or narrowly scoped API |
| Module overloaded with environment flags | One module carries substantially different architectures | Split interfaces or modules by actual capability and lifecycle |

## 14. Design review checklist

Before putting a multi-environment structure into operation, verify:

- [ ] Every resource has a clearly accountable owner.
- [ ] Shared resources are managed in a state with an appropriate lifecycle.
- [ ] Every environment has its own state key and appropriate backend permissions.
- [ ] No two states manage the same object.
- [ ] Child modules have clear interfaces, data types, and validations.
- [ ] Differences across environments are passed via controlled variables.
- [ ] Production uses separate credentials, approvals, and pipelines when needed.
- [ ] Provider versions are locked and follow an upgrade process.
- [ ] Remote state/output contracts are not used as a security boundary.
- [ ] Pipelines enforce ordering between shared foundation and consumers.
- [ ] Shared resource changes have a consumer inventory and rollback plan.
- [ ] States have appropriate backups/versioning, encryption, locking, and auditing.
- [ ] Plans are generated in the exact target root, workspace, backend, and input variables.
- [ ] Destroys are reviewed for dependency order and data impact.

## 15. Practice exercises

### Exercise 1: Classify resources

A company has three environments: dev, staging, and production. The company uses a shared DNS zone, a shared hub network, a shared image registry, three independent databases, and three application server groups.

Classify the resources, propose owners, and assign states for each group. Explain why the production database should not share a state with the dev database if the two environments have different permissions, backups, and release schedules.

Hint: DNS, hub network, and registry can belong to a shared foundation state if they share the same owner and lifecycle. Databases and application servers should reside in separate states per environment or per independent workload. Consumers read shared details via a published contract.

### Exercise 2: Design a directory structure

Propose a Terraform directory tree for:

- A core network managed by the platform team.
- An application deployed across dev, staging, and production.
- A database module sharing code across environments with different backup policies.

Specify the backend key, provider identity, and variable files for each root module. Explain which directories are root modules and which are child modules.

### Exercise 3: Read a shared state plan

A shared network change proposes replacing the existing VPC. Four environments currently use subnets of this VPC.

List the evidence and questions that must be answered before approving the plan: which consumers are affected, whether subnets/routes can be preserved, whether migration or downtime is required, whether output contracts change, and in what order pipelines must run.

Do not approve solely because the plan completes without errors. Assess operational impact and the feasibility of migrating consumers to new resources.

### Exercise 4: Detect an ownership error

Two different root modules declare the same shared log bucket. Both states already record the same bucket. One team prepares to destroy the dev stack.

Explain the risk and propose how to identify the owning state, inspect current status, transfer ownership, and ensure the remaining consumer does not lose data. Do not use arbitrary state deletion commands as a first step.

## 16. Self-check

**Question 1.** What should determine whether a resource belongs in a shared state or an environment state?

- A. Whether the resource name contains the word `shared`.
- B. The resource's owner, lifecycle, change permissions, and blast radius.
- C. The number of HCL lines in the file.
- D. Whether the resource is created via a module or directly.

Answer: B. State boundaries should reflect ownership and operational lifecycles to limit blast radius.

**Question 2.** If a child module is called from three different root modules, how many states will it have?

- A. One state created automatically by the module.
- B. Three states, each belonging to the calling root module.
- C. No state, because modules only reuse code.
- D. One shared state across all environments.

Answer: B. Child modules do not create separate states; their resources belong to the state of whichever root module deploys them.

**Question 3.** Why shouldn't workspaces be relied on as the sole security boundary for production?

- A. Workspaces do not create independent states.
- B. Workspaces cannot be used with remote backends.
- C. Workspaces typically share configurations and access mechanisms; selecting the wrong workspace can modify the wrong environment.
- D. Workspaces do not support input variables.

Answer: C. Workspaces separate state within the same root module, but do not automatically create separate credentials, backend permissions, or approvals.

**Question 4.** What security limitation does `terraform_remote_state` have?

- A. It cannot read outputs.
- B. Consumers require access to the backend state snapshot, which may contain sensitive data beyond the outputs.
- C. It automatically builds a dependency graph across states.
- D. It automatically locks all consumer pipelines.

Answer: B. Only outputs are exposed in configuration expressions, but backend read access must still be protected as state access.

**Question 5.** When splitting a resource from a shared state into a dedicated state, which action is appropriate?

- A. Immediately run `apply` on the new config in the target state to recreate the resource.
- B. Delete the old state first, then run `apply` in the new state.
- C. Plan the ownership transfer, back up state, perform a controlled move/import, and verify both states.
- D. Leave both states managing the resource until things stabilize.

Answer: C. Splitting state is an ownership change. You must ensure the resource has only one managing state and avoid duplicate creation or broken bindings.

## Conclusion

Organizing shared resources and environment-specific resources is a decision about ownership, lifecycle, and operational permissions. Group shared resources into stacks owned by an accountable team, separate workloads by environment when permissions and change schedules are independent, and reuse child modules to keep configurations consistent. Backend keys, credentials, and pipelines must reflect those boundaries. When states exchange data, publish outputs with clear contracts and protect state read access. A sound design keeps dev changes bounded in impact, ensures production has dedicated controls, and allows shared foundations to be upgraded without unexpectedly disrupting consumers.
