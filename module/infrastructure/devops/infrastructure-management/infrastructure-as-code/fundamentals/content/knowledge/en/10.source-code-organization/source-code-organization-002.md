# Organizing by Infrastructure Domain, Environment, and Change Scope

As an Infrastructure as Code (IaC) system grows, source code typically expands from a few configuration files into many modules, resources, and deployment workflows. If everything is placed in one large configuration, a small change can affect many unrelated components. If split too finely, the team ends up having to manage too many states, interfaces, and dependencies between parts.

Good code organization needs to balance three dimensions: **infrastructure domain** (which components share the same responsibility), **environment** (where dev, staging, and production differ), and **change scope** (what a single review or apply can impact). Directory structure, module boundaries, state boundaries, and code ownership should reflect these three dimensions.

## 1. Three Dimensions for Organizing IaC Code

### Infrastructure Domain: Grouping by Technical Responsibility

An infrastructure domain is a group of components that serve the same capability or share a close management lifecycle. Examples:

- **Network:** VPC/VNet, subnets, route tables, gateways, firewalls, and network connectivity.
- **Identity and access:** roles, policies, trust relationships, service accounts, and access permissions.
- **Compute:** virtual machines, node pools, autoscaling groups, and compute platform configurations.
- **Data:** databases, storage, backup policies, and storage components.
- **Platform services:** clusters, registries, logging, monitoring, and shared services.
- **Application infrastructure:** load balancers, DNS records, queues, or resources tied to a specific application.

Organizing by domain helps readers understand what a group of code is responsible for and which team needs to review changes. A domain does not necessarily correspond one-to-one to a directory or a state in every project; that decision also depends on ownership, lifecycle, and level of dependency.

### Environment: Separating Lifecycles and Protection Levels

Environments typically have different purposes and requirements:

| Environment | Purpose | Common Characteristics |
|---|---|---|
| Development | Fast development and experimentation | Low cost, frequently created/destroyed, non-critical data |
| Staging/Test | Integration verification and production-like testing | Near-production configuration, test data, and pre-release checks |
| Production | Serving real users | Strict permissions, approved changes, backups, monitoring, and high availability requirements |

Each environment should have clearly defined input configuration, access permissions, and state. Separating environments can be done via root modules, workspaces, cloud accounts, subscriptions, projects, or a combination of those. For environments with high security boundaries like production, using a separate account or project typically creates clearer permission and incident boundaries than relying solely on workspace names.

### Change Scope: Limiting the Blast Radius

Change scope is the set of resources that can be affected by a single plan/apply run. A pull request modifying a shared network module can affect multiple environments; a change modifying only a dev application configuration typically has a smaller scope.

A sensible change boundary helps:

- Focus reviews on related resources.
- Keep plans showing impacts within a scope that can be understood and approved.
- Ensure pipelines only need permissions for the exact domain and environment.
- Enable independent deployment, recovery, or investigation of each part.
- Reduce the chance of a small change accidentally replacing or deleting critical resources elsewhere.

Do not choose boundaries solely based on file count. Look at who owns the resources, how often they change together, whether they need the same permissions or deployment windows, and whether they need independent recovery when failures occur.

## 2. Distinguishing Reusable Modules from Deployment Root Modules

In Terraform, a module is a collection of configuration files called as a single unit. The **root module** is the module in the working directory where Terraform runs; modules called from it are **child modules**.

A common organizational approach is:

- `modules/` contains reusable components with clear input/output interfaces.
- `live/` or `environments/` contains root modules for each environment and deployment domain.
- Each root module represents a unit of plan/apply and typically has its own state.

Example structure:

```text
infra/
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
    compute-group/
      main.tf
      variables.tf
      outputs.tf
    workload-identity/
      main.tf
      variables.tf
      outputs.tf
  live/
    dev/
      network/
        main.tf
        providers.tf
        backend.tf
        terraform.tfvars
      application/
        main.tf
        providers.tf
        backend.tf
        terraform.tfvars
    staging/
      network/
      application/
    production/
      network/
      application/
```

Here, modules describe how to create a reusable component; root modules combine modules with specific values for a domain and an environment. For example, `live/dev/network` and `live/production/network` can both call `modules/network`, while using different CIDRs, regions, accounts, and policies.

### Modules Should Encapsulate a Meaningful Responsibility

A useful module has:

- A clear purpose and scope of related resources.
- Named, typed, and validated input variables.
- Outputs that publish only data needed by calling modules.
- Provider versions and dependencies managed according to project conventions.
- Brief documentation on module behavior, assumptions, and limitations.

There is no need to create a module for every single resource if doing so only adds an abstraction layer without bringing reusability or clearer ownership. Conversely, an overly large module containing networking, IAM, databases, compute, and all application configurations can cause a small change to trigger broad reviews and deployments.

### Root Modules Should Express the Environment and Deployment Target

The root module is typically where environment variables are provided, module versions are chosen, providers are configured, and components are wired together. Example:

```hcl
module "network" {
  source = "../../../modules/network"

  name        = "orders-dev"
  cidr_block  = var.vpc_cidr
  environment = "dev"
}

module "application_compute" {
  source = "../../../modules/compute-group"

  name       = "orders-dev-app"
  subnet_ids = module.network.private_subnet_ids
  min_size   = var.app_min_size
  max_size   = var.app_max_size
}
```

This example illustrates a data dependency: compute receives subnet IDs from network's output. In real deployments, verify how modules are versioned, how providers are configured, and how per-environment values are supplied. Root modules should not contain plaintext secrets.

## 3. Choosing State Boundaries by Ownership and Lifecycle

Terraform state records the mapping between resource addresses in configuration and the real-world resources Terraform manages. State boundaries determine which resources are planned and applied together, who needs read/write state permissions, and the scope of impact when a run fails.

A single state for the entire organization can lead to massive plans, overly broad access permissions, and teams waiting on one another. One state per resource creates too many handoff points, dependencies, and operational procedures. Boundaries should be chosen based on the following criteria:

| Criterion | Keep in Same State When | Split State When |
|---|---|---|
| Ownership | The same team is responsible | Different teams have separate permissions and responsibilities |
| Lifecycle | Typically created, updated, and destroyed together | Release schedules or lifecycles differ |
| Access Permissions | Same permission requirements and trust level | Permissions, accounts, or environments need separation |
| Change Frequency | Changes usually happen together | One part changes frequently while the other is stable |
| Incident Scope | Can recover together | Need to limit blast radius or recover independently |
| Dependencies | Tight coupling, rarely changing interfaces | Can hand off via stable outputs or APIs |

For example, production core networking can be managed in its own state because it changes infrequently, requires high privileges, and affects many applications. Each application has its own state to deploy compute or app-specific resources without needing permissions to modify core networking.

### Example Backend Layout by Environment and Domain

A backend can use a separate key for each root module:

```hcl
# live/dev/network/backend.tf
terraform {
  backend "s3" {
    bucket = "company-iac-state"
    key    = "dev/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

The `production/application` root module can use a different key, such as `production/application/terraform.tfstate`. In practice, buckets, access roles, encryption, versioning, and state locking must be configured according to backend requirements and organizational policies. Backend blocks cannot use regular Terraform variables to compute keys; partial backend configuration or separate backend config files per root module can be used.

Separating keys does not create complete protection on its own. Combine it with backend access controls, encryption, backups, audit logs, and state locking. Do not share state by copying state files through repositories or chat channels.

## 4. Managing Dependencies Across Domains and Environments

When splitting root modules or states, one domain may need data created by another domain. For example, an application needs private subnet IDs from network; a cluster needs a VPC ID; DNS needs a load balancer endpoint.

There are three common handoff approaches:

1. **Module outputs within the same root module:** suitable when both parts can be planned/applied together and belong to the same ownership boundary.
2. **Outputs from another state:** `terraform_remote_state` or backend output reading mechanisms can be used. State read permissions must be protected because readers may gain access to broader state data than just the referenced outputs.
3. **Independent shared interfaces:** service catalogs, parameter stores, internal APIs, or clearly schema-defined artifacts. This approach fits when multiple teams need data without being granted read access to each other's entire state.

Example reading outputs from the network state:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "dev/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

module "application_compute" {
  source = "../../../modules/compute-group"

  subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

This is an illustrative example. Verify that the output exists, has the right data type, and belongs to the right account, region, and environment. Do not pass secrets via state outputs. If the network state changes its output interface, dependent root modules must be checked and updated according to a compatibility plan.

Avoid creating circular dependencies. For example, network should not need outputs from application if application also needs network IDs to create resources. If two domains need information from each other, revisit responsibility boundaries or create a third foundational interface as the connection point.

## 5. Choosing Monorepo or Multiple Repositories

IaC code can reside in a single large repository (*monorepo*) or be split into multiple repositories by team, domain, or release lifecycle (*multi-repo*).

| Aspect | Monorepo | Multi-repo |
|---|---|---|
| Module sharing | Easy to share code and make synchronized changes | Requires versioning and releasing shared modules |
| Review | Can view cross-domain impact in a single pull request | Pull requests usually focus on a single team or component |
| Access control | May need directory rules and CODEOWNERS to restrict reviews | Easy to grant permissions per repository, though increases management points |
| CI/CD | Needs to detect changed directories and run relevant root modules | Pipelines are more independent per repository |
| Dependencies | Module interface changes can be updated simultaneously | Depends on released versions, requiring compatibility management |
| Scalability | Can face large pipelines and multiple teams working concurrently | Can increase repository management and release process overhead |

A monorepo fits when teams need synchronized changes, share many modules, and can organize permissions by directory. Multi-repo fits when teams have independent ownership, release schedules, or access requirements. There is no single right choice for every organization; weigh coordination costs, access controls, and how module versions are managed.

## 6. Designing Directory Structure to Limit Change Scope

An easy-to-understand structure typically separates reusable code from deployment configurations:

```text
infra/
  modules/
    network/
    compute-group/
    database/
    workload-identity/
  live/
    dev/
      network/
      application-a/
      application-b/
    staging/
      network/
      application-a/
    production/
      network/
      application-a/
  policies/
  tests/
  docs/
```

Conventions that can be applied:

- Directory names reflect domain and environment, not just sequence numbers or author names.
- Each root module has its own clearly managed provider, backend, and input configurations.
- Shared modules do not contain values specific to a single environment.
- Example files do not contain secrets; sensitive values are pulled from a secret manager or protected CI/CD mechanisms.
- Module documentation describes inputs/outputs, dependencies, required permissions, and change impacts.
- Auto-generated files, caches, and temporary artifacts are not committed unless there is a clear reason.

Do not create environment directories by copying all code and editing it manually. That approach easily causes environments to drift apart over time. Use shared modules and pass per-environment values through variables or appropriate backend configurations.

## 7. Tying Code Scope to Reviews and Pipelines

Code splitting only delivers value when review and CI/CD workflows understand that structure. When a pull request modifies `modules/network`, the pipeline can run module checks and identify root modules using that module. When only `live/dev/application-a` changes, the pipeline can scope plans to the `dev/application-a` root module and relevant checks.

A reference pipeline:

```mermaid
flowchart TD
    A[Pull request] --> B[Detect changed directories]
    B --> C[Run format, validate, and module tests]
    C --> D[Map affected root modules]
    D --> E[Generate plans by environment and domain]
    E --> F[Review plan and policies]
    F --> G{Approved?}
    G -- No --> H[Request changes]
    H --> A
    G -- Yes --> I[Apply with appropriate permissions]
    I --> J[Verify and record results]
```

A change to a shared module can affect multiple root modules. Pipelines need to identify affected consumers instead of only running a plan in the module directory. If automatic detection is not possible, run broader checks or require reviewers to explicitly state the impact scope.

Supporting mechanisms:

- **CODEOWNERS or review rules:** assign owners for network, identity, compute, and production domains.
- **Path-based pipelines:** run checks matching changed directories, while accounting for shared modules and reverse dependencies.
- **Policy checks:** enforce different rules per environment; for example, production requires encryption, backups, allowed regions, and approvals.
- **Separate plans per state:** do not merge independent states into a single apply command just to reduce job count.
- **Per-environment permissions:** dev and production jobs use separate identities, backends, and cloud permissions.
- **Evidence linking:** record commit SHA, module version, plan, approver, pipeline run, and verification results.

## 8. Managing Module Versions and Interface Changes

When a module is used across multiple root modules or repositories, changing its interface can affect multiple teams. Treat shared modules as versioned components:

- Clearly document inputs/outputs and their meanings.
- Avoid renaming or changing variable types without a compatibility plan.
- Test modules independently and test at least one representative root module.
- Tag or release versions when modules are shared via a registry.
- Pin module versions in environments requiring stability; upgrade via pull requests and reviewed plans.
- Document changes that may cause resource replacement or require migration.

Example referencing a released module:

```hcl
module "network" {
  source  = "app.terraform.io/example/network/aws"
  version = "2.3.1"

  name       = "orders-production"
  cidr_block = var.vpc_cidr
}
```

For local modules in the same repository, relative paths can be referenced. When modules are shared via a registry or Git source, pin versions or immutable refs appropriately to prevent future plans from automatically picking up unreviewed module code.

## 9. Security and Data by Environment

Code organization must reflect security boundaries:

- Do not put production secrets in committed variable files or dev directories just for convenience of reuse.
- Restrict state read access to necessary teams and jobs; state can contain sensitive data.
- Use separate accounts/projects, backend keys, and credentials for production when high isolation is required.
- Do not export secrets via outputs to share between root modules.
- Restrict who can modify IAM modules, core networking, and security policies.
- Protect plan artifacts, CI logs, and variable files generated in pipelines.

A shared module should not grant itself broad permissions just to work across all environments. Pass required policies or identities through explicit interfaces and validate permissions per environment. Default values should be safe; production requires explicit configuration for high-impact attributes like public access, encryption, backup, and retention.

## 10. Common Code Organization Mistakes

| Poor Organization Practice | Consequence | Improvement |
|---|---|---|
| One root module managing all domains and environments | Huge plans, broad permissions, hard-to-control blast radius | Split root modules by ownership, environment, and lifecycle |
| Copying all code for each environment | Dev, staging, and production gradually diverge | Use shared modules and separate per-environment inputs |
| Module containing too many responsibilities | Small changes affect many components | Split modules by capability and clear interfaces |
| Creating a module for every tiny resource | Excessive abstraction layers and dependencies | Encapsulate only when there is a meaningful responsibility or reuse |
| Splitting state per individual resource | Too many outputs, backends, and handoff steps | Group resources by ownership and lifecycle |
| Putting production network in the same state as dev apps | Permissions and change scopes get mixed | Separate by environment and trust level |
| Using unpinned module sources | Plans may pull unreviewed changes | Pin versions or immutable refs and upgrade with control |
| Pipeline only runs modified directories | Misses root modules depending on shared modules | Compute dependencies and affected consumers |
| Sharing state arbitrarily to exchange data | Grants overly broad state read permissions | Use controlled outputs or dedicated shared interfaces |

## 11. Pre-Finalization Structure Checklist

- [ ] Infrastructure domains and their owners are identified.
- [ ] Each environment has configurations, permissions, and state suited to its trust level.
- [ ] Root modules clearly express the unit of plan/apply and change scope.
- [ ] Shared modules have clear inputs/outputs and contain no environment-specific configuration.
- [ ] State boundaries reflect ownership, lifecycle, access permissions, and recovery needs.
- [ ] Dependencies between states are handed off via stable interfaces without creating loops.
- [ ] Pipelines also detect root modules that depend on modified shared modules.
- [ ] Reviews, CODEOWNERS, policies, and apply permissions align with domains and environments.
- [ ] Module/provider versions are managed and upgraded in a controlled manner.
- [ ] State, secrets, plans, and artifacts are protected according to sensitivity level.

A good IaC structure helps readers quickly identify which domain code belongs to, which environment it targets, and what scope a change can affect. When modules, root modules, state, and pipelines are divided by real responsibilities and lifecycles, teams can reuse code while keeping reviews focused, access restricted, and deployments controllable.
