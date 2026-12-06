# Directory Structure for Configurations, Reusable Components, and Documentation

An Infrastructure as Code (IaC) project often starts with a few configuration files, but it will quickly grow when managing multiple environments, accounts, deployment regions, and resource groups. If all configurations live in a single directory or one large file, the team has difficulty identifying which parts are shared, which are dedicated to production, where documentation lives, and what scope a change will affect.

Good source code organization helps readers find the right configuration, understand management boundaries, and review the impact of changes. The directory structure should reflect how the team operates infrastructure: where deployment environments are declared, where reusable components are defined, where tests and policies are stored, along with reference documentation.

This article uses Terraform for illustration, while pointing out principles that can be applied to other IaC tools.

## 1. Goals of Source Code Structure

An IaC repository needs to support frequent tasks:

- Quickly locate the configuration responsible for an environment or component.
- Distinguish actual deployment configurations from reusable modules.
- Clearly determine resource scope, state, and deployment permissions.
- Pass per-environment inputs without duplicating all the code.
- Find related examples, tests, policies, and documentation.
- Review changes in a pull request and know which pipelines need to run.
- Reproduce environments from source code along with controlled dependency versions.

A good structure does not necessarily require many directory levels. Each level should represent a meaningful boundary such as environment, account, region, component, or content type. If readers must open many directory levels just to find a single configuration file, the organization may be overly complex.

Some foundational principles:

**Separate deployment configurations from reusable components.** Deployment configurations define where, when, and with what parameters a component is created. Reusable modules describe how to create that component without hardcoding a specific environment.

**Maintain a single source of truth for each resource.** A resource needs a clear lifecycle owner. The same resource should not be declared across multiple root configurations or multiple tools without a handoff convention.

**Place documentation close to the code it explains.** Guides for using a module should sit next to the module; guides for deploying an environment should sit next to the environment configuration.

**Organize around how the team works.** The structure needs to support permissions, reviews, testing, and deployment. Do not choose a layout just because it looks neat on a directory tree.

## 2. A Reference Repository Structure

For a project with multiple environments and some shared components, you can start with a structure like this:

~~~text
infrastructure/
├── README.md
├── versions.tf
├── .gitignore
├── environments/
│   ├── dev/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── backend.hcl.example
│   │   └── dev.tfvars.example
│   ├── staging/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── backend.hcl.example
│   │   └── staging.tfvars.example
│   └── prod/
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       ├── backend.hcl.example
│       └── prod.tfvars.example
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── README.md
│   │   ├── examples/
│   │   └── tests/
│   ├── web-service/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── README.md
│   │   ├── examples/
│   │   └── tests/
│   └── database/
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       ├── README.md
│       └── tests/
├── policies/
│   ├── security/
│   └── cost/
├── tests/
│   └── integration/
├── docs/
│   ├── architecture/
│   ├── decisions/
│   └── runbooks/
└── scripts/
    ├── plan/
    └── validation/
~~~

This is a reference layout, not a mandatory rule. Small projects can combine fewer directories; large systems can split into multiple repositories or add organization, account, and region levels.

The areas have distinct roles:

| Directory | Responsibility |
|---|---|
| environments | Root configurations and deployment parameters for each environment |
| modules | IaC components with input/output interfaces for reuse |
| policies | Security, compliance, and cost rules |
| tests | Integration tests or multi-component tests |
| docs | Architecture, design decisions, and operational runbooks |
| scripts | Utility tools for checks or repeatable workflows |

A directory should only be created when it has clear content or responsibility. There is no need to pre-create dozens of empty directories for needs that have not yet appeared.

## 3. Root Configuration: Where Components Are Assembled

In Terraform, each working directory contains its own root module. The root module is the entry point for a plan or apply run. It combines modules, data sources, providers, and variables to describe a specific deployment scope.

Example root configuration for the development environment:

~~~text
environments/dev/
├── main.tf
├── variables.tf
├── outputs.tf
├── providers.tf
├── versions.tf
├── locals.tf
└── dev.tfvars.example
~~~

The `main.tf` file can focus solely on composing modules:

~~~hcl
module "network" {
  source = "../../modules/network"

  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}

module "web_service" {
  source = "../../modules/web-service"

  environment = var.environment
  subnet_ids  = module.network.application_subnet_ids
  instance_type = var.instance_type
}
~~~

The root module should express the environment's deployment decisions: which modules are called, which outputs connect to which inputs, which variables are passed, and which providers are used. Internal implementation details of the network or web service should reside in their corresponding modules if those components need to be reused or managed as independent units.

Not every resource needs to be extracted into a module. A small resource that is only used once and has no significant reusable interface can live directly in the root module. Creating a module for every single resource can make the code harder to follow because readers must jump across many directories to understand a simple change.

### Splitting Files Within a Root Module

Terraform loads all `.tf` files in the same directory as a single configuration. Splitting into `main.tf`, `variables.tf`, or `outputs.tf` primarily helps humans read and maintain the code; filenames do not create separate scopes.

A common split:

| File | Recommended Content |
|---|---|
| versions.tf | Terraform version and provider requirements |
| providers.tf | Provider declarations and aliases |
| backend.tf | Backend type declaration, without secrets or dynamic values |
| variables.tf | Input variables of the root module |
| locals.tf | Derived values shared within the root module |
| data.tf | Data sources, if the count and complexity are large enough |
| main.tf | Main resources and module calls |
| outputs.tf | Outputs published from the root module |

The split can be adjusted by scale. If a root module is only a few dozen lines long, a single `main.tf` along with `variables.tf` and `outputs.tf` may suffice. If `main.tf` contains hundreds of resources across multiple domains of responsibility, consider splitting by component such as `network.tf`, `compute.tf`, and `storage.tf`.

Do not split files just to hit a certain file count. The goal is to help readers understand the configuration and find the right place to make changes.

## 4. Reusable Modules: Clear Interfaces, Explicit Dependencies

A module should represent an operationally meaningful component, such as an application network, a web server cluster, a database, or a storage bucket. Modules receive configuration via input variables and publish results via outputs.

A module can be organized as follows:

~~~text
modules/web-service/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
├── README.md
├── examples/
│   ├── basic/
│   └── with-load-balancer/
└── tests/
    └── web-service.tftest.hcl
~~~

The module interface should make clear:

- Which components the module creates and manages.
- Which inputs are required and which inputs have defaults.
- Data types and validation constraints.
- Which providers are required or passed from the caller.
- Which attributes are published via outputs.
- Which external resources or services must already exist.

Example web service module accepting subnet IDs and instance type:

~~~hcl
variable "subnet_ids" {
  description = "List of subnets the service is allowed to use"
  type        = list(string)
}

variable "instance_type" {
  description = "Instance type for the service"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
}

output "service_name" {
  description = "Identifier name of the service"
  value       = aws_lb.application.name
}
~~~

A module should not directly read variable files from the root module or assume a specific environment directory. Environment-dependent values must be passed via inputs. That way, the same module can be called from dev, staging, and production.

A module should also not declare the root configuration's state backend itself. The backend belongs to the root module's scope and is determined by the deployment location. A child module can declare provider requirements, while authentication configuration and account scope are usually supplied by the root module or pipeline.

### When Should You Extract a Module?

Consider extracting when one or more signs appear:

- The component is used across multiple environments or projects.
- The component has a clear input/output interface.
- The component has a separate lifecycle or ownership.
- The component needs to be tested and released independently.
- The component's implementation details are making the root configuration too hard to read.

Do not extract a module just because a file has many lines. If splitting forces values to be passed through multiple layers without creating a clear boundary of responsibility, keep the configuration together.

## 5. Organizing Multiple Environments

Dev, staging, and production usually share most of their logic but differ in account, region, sizing, networking, resource counts, and access permissions. Organization should express these differences through traceable configuration.

There are two common approaches.

### Shared Modules, Separate Root Configurations per Environment

~~~text
environments/
├── dev/
│   ├── main.tf
│   ├── providers.tf
│   └── dev.tfvars
├── staging/
│   ├── main.tf
│   ├── providers.tf
│   └── staging.tfvars
└── prod/
    ├── main.tf
    ├── providers.tf
    └── prod.tfvars
~~~

Each directory is a root module and can use its own state backend, provider identity, and approval workflow. The root modules call the same shared modules while passing different values.

The advantage is a clear deployment scope. Pipelines can run separately per environment, isolate production permissions, and limit the impact of a single apply.

The drawback is potential duplication of some module composition code. Keep duplication small, or introduce a shared configuration layer if doing so genuinely reduces maintenance effort while preserving differences between environments.

### One Root Configuration, Multiple Variable Files

~~~text
environments/shared/
├── main.tf
├── variables.tf
├── outputs.tf
└── vars/
    ├── dev.tfvars
    ├── staging.tfvars
    └── prod.tfvars
~~~

This approach fits when environments share the same deployment structure and the same management boundary. The pipeline selects the corresponding variable file when running plan.

~~~bash
terraform plan -var-file="vars/dev.tfvars"
terraform plan -var-file="vars/staging.tfvars"
~~~

However, if each environment needs its own backend, account, role, approval permissions, or independent lifecycle, a single root configuration can blur operational boundaries. Variable files do not replace separate backends and execution identities.

### Do Not Use Workspaces for Every Boundary

Terraform workspaces are useful when multiple state instances are needed from the same configuration. However, workspaces do not automatically create separate security boundaries, cloud accounts, or access permissions. For production, evaluate the backend key, role, account, approval workflow, and the ability to restrict who can read state.

Choose the model based on real operational boundaries, not merely on the number of configuration files.

## 6. Splitting State by Lifecycle and Ownership

Directory structure often reflects state scope, but the two concepts do not have to map one-to-one. A repository can contain multiple root configurations; each root configuration can use its own state.

Example:

~~~text
environments/prod/
├── network/
│   ├── main.tf
│   └── outputs.tf
├── platform/
│   ├── main.tf
│   └── outputs.tf
└── applications/
    ├── payments/
    │   ├── main.tf
    │   └── outputs.tf
    └── catalog/
        ├── main.tf
        └── outputs.tf
~~~

This structure can correspond to independent state scopes: `network`, `platform`, `payments`, and `catalog`. Each scope can have a different owning team, deployment permissions, and change schedule.

When splitting state, consider:

- Do the resources share the same lifecycle or frequently change together?
- Which team is responsible for reviewing and applying changes?
- Are different access permissions or deployment schedules needed?
- How do scopes exchange IDs and endpoints?
- If an apply fails, how far does the impact reach?
- Is there a risk of two states managing the same resource?

Splitting too little creates large states, overly broad permissions, and the risk that a small change affects many components. Splitting too much makes passing outputs, managing dependencies, and coordinating deployments complex. Choose boundaries based on lifecycle and ownership responsibility.

## 7. Naming and File Arrangement Conventions

Consistent conventions make searching, reviewing, and automation easier.

Some suggestions:

| Item | Suggested Convention | Example |
|---|---|---|
| Environment directory | Lowercase, short, consistent names | dev, staging, prod |
| Module | Name describing component or responsibility | network, web-service, database |
| Terraform file | Named by content | variables.tf, outputs.tf, network.tf |
| Resource local name | snake_case, describing function | application, private_subnet |
| Input variable | snake_case, expressing meaning | instance_type, subnet_ids |
| Output | snake_case, expressing returned data | application_endpoint |
| Documentation | README or topic-based name | README.md, deployment.md |

Module names should express responsibility rather than overly specific technology if the module may support multiple implementations. For example, `application-network` may be clearer than `aws-vpc-module` if the module describes an application network at the architectural level. However, provider-specific names remain appropriate when the module is genuinely tied to one platform.

Do not name files after authors, edit dates, or temporary statuses like `final2.tf`, `new.tf`, or `old-working.tf`. Git history already stores versions; filenames should reflect current content.

## 8. Place Documentation Where Code Users Look

IaC documentation should help others answer: what does this module create, what inputs does it need, how is it deployed, where are the results, and how are errors handled?

A practical documentation set can include:

| Document | Suggested Location | Content |
|---|---|---|
| Repository guide | Root README.md | Purpose, structure, getting started, check commands |
| Module guide | README.md inside the module | Description, inputs, outputs, examples, and dependencies |
| Architecture diagrams | docs/architecture | Components, data flows, network and state boundaries |
| Architecture decisions | docs/decisions | Context, options, rationale, and consequences |
| Runbooks | docs/runbooks | Deployment, incident handling, recovery, and operational tasks |
| Environment guides | README in environments or docs/environments | Backend, roles, variables, and deployment process |
| Examples | modules/<name>/examples | How to call the module in specific scenarios |

The root README should not repeat the full documentation of every module. It should act as a table of contents and general guide, pointing readers to detailed sections.

Documentation should be updated in the same pull request that changes module interfaces, inputs, outputs, access permissions, or deployment procedures. If configurations change while guides still describe the old approach, documentation becomes a source of errors.

### Recording Architecture Decisions

Decisions such as splitting production state, choosing a shared module, or splitting repositories should be briefly recorded. An Architecture Decision Record (ADR) typically states:

- Context and problem to solve.
- Options considered.
- Chosen decision.
- Rationale and consequences.
- Conditions under which the decision should be revisited.

ADRs help new team members understand why the repository has its current structure and avoid repeating past discussions.

## 9. Organizing Tests, Policies, and Supporting Tools

Tests and policies should be placed where they are easy to find, attached to the components they protect.

Example:

~~~text
modules/network/
├── main.tf
├── variables.tf
├── outputs.tf
├── README.md
├── examples/
│   └── basic/
└── tests/
    ├── network.tftest.hcl
    └── fixtures/
~~~

Checks can be organized into layers:

- **Formatting checks:** verify code follows formatting conventions.
- **Configuration validation:** verify syntax, providers, and valid references.
- **Static analysis:** find deprecated configurations, convention violations, or risky patterns.
- **Security checks:** detect overly broad permissions, inappropriate network ports, or embedded secrets.
- **Module tests:** verify module inputs, outputs, and behavior.
- **Integration tests:** deploy in a test environment and verify actual results.
- **Policy checks:** verify organizational rules before allowing apply.

Not every module needs the same number of tests. Modules managing networking, IAM, or critical data require deeper testing than a module creating a tag or small configuration. Repository structure should help reviewers know which tests run and what they protect.

The `policies` directory can hold shared rules. For example, policies preventing public storage creation, requiring encryption, or requiring cost tags on resources. Link policies to pipelines so rules are enforced consistently, rather than existing only as documentation.

## 10. Managing Generated Files, State, and Secrets

A repository should store source code and the files required to reproduce the configuration. Temporary files, caches, actual state, plans, and secrets must be managed separately.

A `.gitignore` for Terraform can include:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
override.tf
override.tf.json
*_override.tf
*_override.tf.json
.terraformrc
terraform.rc
~~~

Do not automatically ignore all `.tfvars` files if the project has example variable files without secrets that need review. Files such as `dev.tfvars.example` or `prod.tfvars.example` can be committed to describe input structure. Actual variable files containing secrets or sensitive values must be stored in a secret manager or protected configuration store.

The `.terraform.lock.hcl` file usually needs to be committed to pin selected provider versions and checksums. Do not ignore this lock file if the goal is reproducible environments.

Key principles:

- Do not commit actual `terraform.tfstate` into the repository.
- Do not commit plan files that may contain sensitive data.
- Do not store access keys, tokens, passwords, or private keys in code.
- Use workload identities or short-lived authentication mechanisms for CI/CD.
- Protect state backends with encryption and least-privilege access.
- Keep non-secret example files so newcomers know which variables to supply.
- Check Git history if a secret was ever committed; deleting the file in a new commit does not remove the data from history.

## 11. Monorepo or Multiple Repositories?

There are two common project-level organizational approaches.

### Monorepo

A single repository contains multiple root configurations, modules, documentation, and tests.

Advantages:

- Easy to view related changes across modules and environments in the same pull request.
- Easy to share conventions, policies, workflows, and validation tools.
- Modules can be upgraded together with where they are used.
- Team members have a single entry point.

Limitations:

- The repository can grow large and pipelines need to determine the exact scope to run.
- Write permissions can be difficult to separate if multiple teams own different components.
- A shared change can affect multiple environments, requiring impact verification.

### Multiple Repositories

Split repositories by platform, owning team, product, or deployment lifecycle.

Advantages:

- More independent permission boundaries and release schedules.
- Smaller repositories with clearer pipeline scope.
- Teams can develop, review, and release components at their own pace.

Limitations:

- Requires managing module versions and compatibility across repositories.
- Cross-component changes require multiple pull requests.
- Shared documentation, policies, and tools may be duplicated without a sharing mechanism.

### Choosing by Ownership Boundaries

| Criterion | Monorepo | Multiple Repositories |
|---|---|---|
| Module sharing | Easy to reference and update simultaneously | Requires releasing module versions |
| Access control | Requires directory rules and branch protection | Easy to separate permissions at the repository level |
| Cross-component changes | Can be reviewed in a single pull request | May require coordinating multiple pull requests |
| Pipeline | Requires filtering by path or scope | Typically has a smaller scope |
| Suitable when | Teams collaborate closely and share conventions | Teams or components have independent lifecycles |

There is no single right choice for every organization. You can start with a monorepo while the team is small, then split repositories when ownership boundaries, release schedules, or scale make separation clearly beneficial.

## 12. Organizing CI/CD by Path and Deployment Scope

When a repository has multiple root configurations, pipelines should determine which parts a change affects. A change in `modules/network` may require checking environments using that module; a change solely in `docs` does not necessarily require generating a plan.

Example scope classification:

| Changed Path | Appropriate Checks |
|---|---|
| modules/network/** | Format, validate, module tests, and plan environments using the network |
| modules/web-service/** | Module tests and plan root configurations calling the module |
| environments/dev/** | Plan the dev environment |
| environments/prod/** | Plan production along with corresponding approval steps |
| policies/** | Run policy checks on relevant configurations |
| docs/** | Check links or documentation formatting |

Pipelines should ensure:

- Plans are generated from the right root configuration.
- Providers, backends, and input variables match the environment.
- Source code and module versions are pinned during the run.
- Plan files are reviewed and the exact approved plan is applied.
- Production apply permissions are restricted by environment.
- Changes to shared modules are tested against relevant consumers.
- Logs and artifacts do not expose state or secrets.

Do not run pipelines solely based on branch names while ignoring paths and resource scope. A pull request modifying a shared network module can affect multiple root configurations even if it only touches one directory.

## 13. Avoid Code Duplication and Avoid Over-Abstraction

Source code organization must balance reuse with direct understandability. Copying configurations repeatedly causes environments to gradually drift apart; yet putting everything into a generic module with dozens of optional flags also makes the module hard to use.

Extract shared parts when:

- At least a few places use the same behavior or component.
- Inputs and outputs are stable enough to form a contract.
- A change in one place needs to apply uniformly elsewhere.
- The module can be tested independently.

Keep configuration inline where it is used when:

- The component appears only once and is very small.
- Creating a module does not significantly reduce duplication.
- Use cases differ fundamentally, not just in values.
- The module would have to accept too many parameters or conditional branches to support every scenario.

A good module does not need to support every imaginable possibility. Start from actual needs, keep the interface narrow, and expand when confirmed use cases arise.

## 14. Reviewable Source Code Change Workflow

An IaC change should be easy to trace from requirement to code, plan, and deployment result.

Reference workflow:

~~~mermaid
flowchart TD
    A["Identify requirement and scope"] --> B["Locate affected root configurations and modules"]
    B --> C["Update code and documentation together"]
    C --> D["Run format, validate, lint, and tests"]
    D --> E["Create pull request"]
    E --> F["Review interface, dependencies, and impact scope"]
    F --> G["CI generates plan and runs policies"]
    G --> H{"Is the plan acceptable?"}
    H -- "Needs fixes" --> C
    H -- "Approved" --> I["Approve and apply per environment"]
    I --> J["Verify and save evidence"]
~~~

In a pull request, the author should provide:

- Goal and reason for the change.
- Affected root configurations and modules.
- Changed variables, outputs, or module interfaces.
- Resources that may be created, updated, replaced, or destroyed.
- Test and plan results.
- Impact on cost, security, availability, and dependencies.
- Documentation or runbooks needing updates.

A small change in a shared module can affect multiple environments. Therefore, reviews need to look at both where the module is defined and where the module is used.

## 15. Common Organizational Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Putting all configurations in one directory | Difficult to distinguish environments and state scopes | Split root configurations by environment or deployment unit |
| Copying all code between dev, staging, and prod | Environments gradually drift apart | Use shared modules and pass separate inputs |
| Putting every resource into one giant module | Complex interface, changes have a large impact scope | Split by responsibility and lifecycle |
| Creating a module for every small resource | Increases layers and makes dependencies hard to trace | Extract only when there is a clear reuse or ownership boundary |
| Placing documentation in unrelated places | Module users struggle to find guides | Place README next to modules and runbooks next to environments |
| Using one state for multiple unrelated scopes | Increases blast radius and complicates access control | Split state by lifecycle and ownership |
| Committing state, plans, or secrets | Can expose sensitive data | Use backends and secret managers; configure appropriate ignores |
| Not locking provider versions | Runs may use different dependency sets | Manage required_providers and commit the lock file |
| Pipeline running plan for the entire repository | Slow and noisy for small changes | Filter by path and module dependencies |
| Not checking consumers of shared modules | Changes may break other consumers | Identify consumers and verify impact scope |

## IaC Repository Checklist

- [ ] Root configurations are distinguished from reusable modules.
- [ ] Each deployment directory has a clear state scope and ownership responsibility.
- [ ] Dev, staging, and production configurations are passed via traceable inputs.
- [ ] Modules have clear inputs, outputs, provider requirements, and READMEs.
- [ ] Child modules do not depend directly on internal files or variables of the root module.
- [ ] Naming conventions for files, directories, resources, and variables are used consistently.
- [ ] Architecture docs, ADRs, and runbooks are placed in easy-to-find locations.
- [ ] Examples and tests sit next to modules or in appropriate test areas.
- [ ] Security and cost policies are integrated into pipelines.
- [ ] State, plans, caches, and secrets are not accidentally committed to Git.
- [ ] Providers and modules are version-pinned according to project policy.
- [ ] Pipelines only run necessary scopes while still checking consumers of shared modules.
- [ ] Pull requests describe scope, plan, risks, and test evidence.
- [ ] Every resource has a clear lifecycle owner.

A maintainable IaC repository is one where newcomers can find the configuration to modify, understand what a module takes in and returns, know which state belongs to which scope, and locate the corresponding deployment guide. When directory structure reflects boundaries of responsibility, documentation sits beside code, and pipelines check the right scope, the team can scale infrastructure while maintaining reviewability, reusability, and consistent operations.
