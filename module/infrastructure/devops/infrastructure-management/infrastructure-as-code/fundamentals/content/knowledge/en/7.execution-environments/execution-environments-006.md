# Initializing State Storage and Prerequisites Before the First Run

Before an Infrastructure as Code (IaC) project can create or modify infrastructure, the tool must know where to store managed state, which providers and modules to use, and whether prerequisites for accessing related systems are met. If these components are not prepared, the first run may fail before the tool ever creates a resource. If backend or dependency configurations change without control, the team can also lose the link to existing state or generate unexpected plans.

**Initializing an execution environment is the process of preparing the state storage backend, installing the right providers and modules, establishing identities and access permissions, and verifying network and tooling prerequisites before running plan or apply.** In Terraform, `terraform init` is the primary initialization command. It prepares the working directory, configures the backend, and downloads required dependencies; it does not create servers, networks, or infrastructure resources described in the configuration.

In the DEVOPS_IAC_FUNDAMENTALS module, first-run preparation must align with consistent state and dependency management goals. Each environment needs an appropriate state location, clear access permissions, reproducible tool versions, and a reviewable initialization workflow. Subsequent runs must follow these same conventions to prevent divergence between personal workstations and CI/CD.

## What Must Be Ready Before the First Run

An IaC project typically depends on multiple components, which can be grouped as follows:

| Component | Role | Examples to prepare |
|---|---|---|
| Configuration code | Describes desired infrastructure state | Root module, child modules, variable files, and environment conventions |
| Backend and state | Stores mapping between declarations and managed resources | Storage backend, read/write permissions, encryption, state locking, and backups |
| Providers | Communicates with target platform APIs | Provider source, version constraints, credentials, and endpoints |
| Modules | Packages reusable configuration | Registry modules, Git sources, or local modules with versions |
| Toolchain | Runs and validates IaC code | Terraform/OpenTofu CLI, runtimes, and supporting utilities |
| Identity and permissions | Authorizes backend initialization and resource operations | Workload identity, roles, service accounts, or short-lived credentials |
| Network and certificates | Connects to backends, registries, and APIs | DNS, routes, firewalls, proxies, CAs, and TLS |
| Pipeline and runner | Enforces a unified workflow | Standardized runner, environment variables, secret manager, and approval gates |

Not every project uses the same backend or providers. However, determine beforehand who owns each component, where it is configured, and how to verify it works.

## What Are Backend and State?

State is the data an IaC tool uses to associate declarations in code with real-world resources under management. State may contain resource identifiers, known attributes, dependency relationships, and certain sensitive values. It tells the tool which resources already exist, which need updates, and which may need creation or deletion.

The backend defines where and how the tool stores state. In Terraform, if no remote backend is declared, state is typically stored locally in a `terraform.tfstate` file inside the working directory. While suitable for personal experimentation, this becomes problematic when multiple people or pipelines manage the same environment.

In team workflows, remote backends are commonly used to:

- Allow team members and pipelines to access the same state according to granted permissions.
- Support state locking when the backend provides locking capabilities, reducing the risk of two processes writing state concurrently.
- Encrypt data at rest and in transit per backend capabilities.
- Integrate backups, versioning, or retention policies.
- Separate state by environment, account, system, or ownership boundary.

A backend does not automatically guarantee safety. Teams must still configure least-privilege permissions, encryption, backups, logging, and proper locking. Not all backends support locking; check the capabilities and configuration requirements of the backend in use.

## Distinguishing Backend, Provider, and Module

These three components are typically prepared during the same `terraform init` run, yet they serve distinct roles:

| Component | Purpose | When required |
|---|---|---|
| Backend | Read, write, and optionally lock state | When initializing the working directory and performing operations needing state |
| Provider | Call APIs to read or modify platform resources | When validating certain provider configurations, planning, or applying changes requiring the provider |
| Module | Reuse groups of resources and configuration logic | When configuration references external or local modules |

The backend is usually initialized before the tool can manage the root module's state. Providers handle communication with target systems, while modules supply configuration structure. Credentials for the backend and credentials for providers may differ. For instance, a pipeline needs read/write permissions on the state bucket and permissions to create VMs in the cloud; these two permission sets should be granted and controlled separately whenever possible.

In Terraform, backend configurations cannot reference variables, locals, data sources, or resource attributes like regular provider configurations can. The backend must be resolved during initialization, before Terraform can read state and build the resource graph. Therefore, values like bucket name, state path, or backend endpoint must be supplied via static backend configuration or appropriate partial configuration mechanisms.

## Declaring Backend and Provider

The example below illustrates a root module using an S3 backend and the AWS provider:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    bucket = "company-iac-state"
    key    = "production/network/terraform.tfstate"
    region = "ap-southeast-1"
    encrypt = true
  }
}

provider "aws" {
  region = var.aws_region
}
```

This is an illustrative example; projects must select Terraform, provider versions, and backend attributes compatible with their real environment. The state bucket must be created and permissions configured before initializing the backend. The example above also does not depict the full locking, logging, versioning, and encryption policies expected of a production backend.

Key points to distinguish:

- `backend "s3"` specifies where state is stored; it is not the AWS provider.
- `provider "aws"` is used to read and manage AWS resources.
- `required_version` constrains which Terraform versions the configuration supports.
- `required_providers` declares provider sources and version constraints.
- `key` specifies the state location inside the backend; design distinct keys per environment or management scope.

Do not place access keys or secret keys directly inside backend or provider blocks. Backend configuration can be cached inside working directory metadata and plan files; embedding secrets there can expose credentials. Use workload identities, roles, or securely injected environment variables as documented by the backend.

## Partial Backend Configuration

Some backend parameters may vary by environment or should not be hardcoded in source code. Terraform supports partial backend configuration: keep a partial declaration in the backend block, then supply the remaining values in a backend config file or via `-backend-config` flags when running `terraform init`.

Example in source code:

```hcl
terraform {
  backend "s3" {}
}
```

A configuration file for production may hold non-secret values:

```hcl
bucket = "company-iac-state"
key    = "production/network/terraform.tfstate"
region = "ap-southeast-1"
encrypt = true
```

Initialize with:

```bash
terraform init -backend-config=backend-production.hcl
```

Backend config files should be version-controlled or generated from a controlled configuration source. Never place secret credentials inside this file. If each environment uses a different backend, use clearly named separate files or parameters and verify that the pipeline initializes the intended target environment.

Backend configuration does not support Terraform expressions such as `var.environment` or `data.aws_caller_identity.current.account_id`. This means a data source within the same configuration cannot dynamically look up where state lives before the backend is initialized. Backend details must already exist from a bootstrap process or external deployment configuration.

## Preparing the Remote Backend Before Use

A common scenario occurs when the IaC project itself is expected to create the bucket, storage account, or database used to store state. This creates a circular dependency: running IaC requires a backend, yet the backend is a resource IaC wants to create.

The standard solution is to separate a backend bootstrap step:

1. Create the backend using an approved platform process, a dedicated bootstrap stack, or controlled administrative action.
2. Configure encryption, versioning/snapshots, access permissions, logging, and locking if supported by the backend.
3. Verify the IaC execution identity can access the backend with the right scope.
4. Initialize the main root module against the prepared backend.
5. Once the backend is stable, its lifecycle can optionally be managed in a separate stack with independent state and ownership.

Illustrative diagram:

```mermaid
flowchart TD
    A[Controlled bootstrap process] --> B[Create storage backend and permissions]
    B --> C[Verify encryption, versioning, and locking]
    C --> D[Terraform init main root module]
    D --> E[Read state and install dependencies]
    E --> F[Plan and review]
    F --> G[Apply infrastructure resources]
```

Avoid having the stack that manages the backend depend on the very state backend it creates without a well-designed state migration procedure. Clearly define who owns the backend, how to recover it, and the sequence required when deleting or migrating an environment.

## What Does `terraform init` Do?

`terraform init` prepares the working directory for a root module. Its main tasks typically include:

- Initializing or reconfiguring the backend according to current declarations.
- Downloading required provider plugins matching constraints and the lock file.
- Downloading external modules referenced in the configuration.
- Creating or updating `.terraform.lock.hcl` when needed and permitted.
- Preparing metadata inside the `.terraform` directory for subsequent commands.

This command does not create or update cloud resources described in the module. Resource changes are previewed in `terraform plan` and executed via `terraform apply`.

Basic sequence:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
```

In team environments, invoke init from pipelines using a locked CLI version, the right backend config, permissions, and lock file. Do not treat a successful init as proof that the configuration is safe to deploy; it only confirms required preparation completed.

## Locking Provider Versions and Managing Lock Files

Providers are plugins downloaded by Terraform to communicate with APIs. Without version management, an initial init on one machine might download a different version than a subsequent init on another runner, causing schema, behavior, or plan discrepancies.

To prevent this issue:

- Declare the exact source for every provider.
- Set version constraints matching tested versions.
- Commit `.terraform.lock.hcl` to Git to pin selected provider versions and checksums.
- In CI, use `terraform init -lockfile=readonly` to prevent unintended lock file modifications.
- Upgrade providers only in intentional changes, after reviewing changelogs and running tests.

For example, the lock file records the `hashicorp/aws` provider at a specific version alongside its checksums. Authors should not manually edit lock file contents; use Terraform commands to update it.

If a team runs runners across multiple operating systems or architectures, checksums for target platforms can be pre-populated using `terraform providers lock -platform=...`. This allows runners to verify providers without generating divergent lock entries outside the review process.

### When to Use `-upgrade`?

`terraform init -upgrade` instructs Terraform to look for newer provider and module versions within allowed constraints and potentially update the lock file. This is a dependency upgrade operation and should not run automatically in every production pipeline.

An upgrade workflow should include:

1. Creating a dedicated pull request for constraint or dependency changes.
2. Running `terraform init -upgrade` in a development environment.
3. Reviewing changes to `.terraform.lock.hcl` and module versions.
4. Running format, validate, module tests, and plans in a test environment.
5. Evaluating behavioral or resource attribute changes before merging.

When normal deployment pipelines run `terraform init`, they should rely on the already reviewed lock file. Dependency upgrades happen on a separate release cadence.

## Managing Modules and Dependency Sources

Modules can come from local directories, the Terraform Registry, or Git. Shared modules standardize how networks, servers, permissions, storage, and other components are built. However, if a module source changes without a pinned version, the same root module code can fetch different contents across init runs.

Example registry module:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = var.network_name
  cidr = var.vpc_cidr
}
```

Example Git module with a fixed ref:

```hcl
module "network_baseline" {
  source = "git::https://git.example.com/platform/iac-modules.git//network?ref=v2.3.0"
}
```

With Git sources, `ref` should be a controlled release tag or immutable commit. Avoid mutable branches like `main` for reproducible deployments. For registry modules, declare `version` to constrain releases. After changing source or version, run init to fetch new dependencies and review the results.

Local modules are also dependencies. Ensure relative paths resolve from the calling module and all necessary files reside in the repository. Never reference a private directory existing only on a developer's machine.

## Installing Providers and Modules in Network-Restricted Environments

Runners need connectivity to the Terraform Registry, Git servers or module sources, and provider download endpoints. In corporate networks, traffic may traverse proxies, firewalls, or registry mirrors. If runners lack Internet access, teams must prepare internal dependency sources.

Common approaches:

- Configure a centrally managed provider network mirror or filesystem mirror.
- Use an internal module registry or Git server with granted read access.
- Prepare provider caches on runners to avoid repeated downloads while still verifying checksums and lock files.
- Package the toolchain in a vetted container image containing the Terraform version and needed utilities.
- Manage internal CA certificates for proxies or registries so TLS verification works properly.

Caches speed up downloads, but do not replace version constraints or lock files. A stale or untrusted cache must never dictate which dependency version a project uses. When switching to a new runner, the pipeline must still fetch the exact dependencies from configured sources.

## Identity and Access Permissions During Initialization

Initializing backends and providers may require two distinct permission sets. For example, the backend identity needs to read/write state and acquire locks; the provider identity needs to read or modify resources in the cloud account. Using one broad credential for both purposes increases the blast radius if one pipeline stage is compromised.

Prepare the following:

- Dedicated identities for pipelines or workloads instead of personal accounts.
- Backend permissions scoped strictly to the exact state bucket, container, key, or workspace.
- Provider permissions scoped by account, project, subscription, region, and managed resource groups.
- Short-lived authentication or workload identity/OIDC where supported by the platform.
- Secret managers for required credentials; never commit tokens or keys to Git.
- Separation between state read/write permissions and resource apply permissions where supported by workflow.
- Access logs on backends and APIs to trace activity.

Note that `terraform init` may require backend credentials even before providers are invoked. Conversely, a working backend configuration does not prove the provider has permissions to read or create resources. Verify each identity at its respective endpoint and scope.

## Networking, DNS, Proxies, and Certificates

Runners must reach required services during initialization and deployment. Common endpoints include:

- State backend and state locking services.
- Terraform Registry or provider mirrors.
- Git servers or module registries.
- Cloud APIs, private endpoints, or virtualization platform APIs.
- Secret managers, identity providers, and token-issuing services.

Before the first run, verify DNS resolves accurately, routes and firewalls permit traffic, proxies are configured properly, and TLS certificates are trusted. When using a corporate proxy, never disable TLS verification to bypass certificate errors; install the valid CA chain on the runner or configure the trust store per policy.

Common init failures stem from:

- Failure to resolve registry or backend hostnames.
- Runner lacking a route to private endpoints.
- Proxy blocking HTTP methods or provider download endpoints.
- Internal CA certificates not installed.
- Git server requiring credentials not provisioned to the runner.
- Backend or provider APIs experiencing rate limits or temporary unavailability.

When encountering errors, determine whether the fault lies in the backend, provider, module source, or network. Do not switch backends or delete state directories just to force init to pass.

## Changing Backends After Initialization

After initial init, backend configuration may change when teams migrate from local state to remote state, change storage regions, or split state by environment. This is a critical operation because state holds the linkage to live resources.

Terraform provides relevant init flags:

| Option | Meaning | When to use |
|---|---|---|
| `terraform init` | Initialize per current configuration | First run or when dependencies need installation |
| `terraform init -reconfigure` | Ignore saved backend config in the working directory and reinitialize using current backend without migrating state | When switching backend config intentionally without moving old state |
| `terraform init -migrate-state` | Attempt to migrate state from the old backend to the new backend | When relocating state and preserving management history |
| `terraform init -upgrade` | Update providers/modules within allowed constraints | During controlled dependency upgrades |

Do not use `-reconfigure` as a shortcut to move state. When migrating state, clearly identify source and destination, back up state, verify permissions, and execute a proper migration procedure. Afterward, verify state in the new backend and run a plan to confirm the tool still recognizes all resources accurately.

Before changing backends:

1. Halt other pipelines and sessions operating against the state.
2. Back up current state following security procedures.
3. Verify the target backend exists with required encryption, permissions, and locking.
4. Run init with the appropriate flag and review migration prompts.
5. Verify state at the new location, along with access permissions and locking.
6. Run a plan to ensure no unexpected changes appear.
7. Update pipelines and operational documentation once confirmed complete.

## First-Run Initialization Workflow

A workflow teams can adopt for Terraform projects:

1. **Confirm root module:** identify the directory holding the root configuration, target environment, and state scope managed by the module.
2. **Prepare backend:** create storage, permissions, encryption, versioning/snapshots, logging, and locking if supported.
3. **Prepare identities:** provision short-lived credentials or workload identities for backend and provider with least privilege.
4. **Prepare toolchain:** install exact Terraform/OpenTofu versions and utilities on a standardized runner.
5. **Verify dependencies:** declare provider constraints, commit the lock file, pin module versions/refs, and verify download sources.
6. **Verify networking:** confirm DNS, routes, proxies, CAs, and reachability to registries, Git, backend, and APIs.
7. **Run init:** execute `terraform init` with the right environment backend config and lock file.
8. **Check configuration:** run formatting, validation, policy checks, and generate a plan.
9. **Review plan:** confirm account, region, backend, state, and create/replace/destroy actions.
10. **Controlled apply:** apply only after plan approval and while state conditions remain valid.
11. **Post-apply verification:** verify resources, re-run plan to confirm convergence, and retain operational records.

```mermaid
flowchart TD
    A[Select root module and environment] --> B[Bootstrap backend and permissions]
    B --> C[Standardize toolchain and dependencies]
    C --> D[Check network, DNS, and TLS]
    D --> E[terraform init]
    E --> F[fmt, validate, and policy check]
    F --> G[terraform plan]
    G --> H{Review and approve?}
    H -- No --> I[Adjust configuration or inputs]
    I --> F
    H -- Yes --> J[terraform apply]
    J --> K[Verify resources and state]
    K --> L[Re-plan and store results]
```

## Example Repository Structure and Pipeline

A repository can be organized by environment and module as follows:

```text
infrastructure/
  modules/
    network/
    compute/
  environments/
    development/
      main.tf
      backend.hcl
      terraform.tfvars
      .terraform.lock.hcl
    production/
      main.tf
      backend.hcl
      terraform.tfvars
      .terraform.lock.hcl
```

This is an illustrative layout; lock files are typically placed in the root module they govern. If environments are independent root modules, each root module may need its own lock file to accurately reflect its provider dependencies. Choose a structure suited to your actual repository layout.

A production pipeline might execute:

```bash
terraform -chdir=environments/production init \
  -backend-config=backend.hcl \
  -lockfile=readonly

terraform -chdir=environments/production fmt -check
terraform -chdir=environments/production validate
terraform -chdir=environments/production plan -out=tfplan
terraform -chdir=environments/production show tfplan
```

Following review and approval, the pipeline applies the exact generated and inspected plan artifact. Plan artifacts may contain sensitive data or infrastructure details; restrict download permissions, retention time, and storage locations. If state or conditions change and invalidate the plan, generate a new plan and re-review.

Never share a single backend key between development and production. Each environment needs isolated state or equivalent isolation mechanisms to reduce the risk of a run accidentally impacting another environment. Check the target environment in logs and plan contents before applying.

## Common Mistakes During First Initialization

- **Backend does not exist yet:** `terraform init` does not automatically create buckets or storage backends. Bootstrap the backend first.
- **Wrong key or workspace:** two environments may accidentally point to the same state location. Verify backend config and state scope before planning.
- **Confusing backend and provider credentials:** accessing state does not imply permissions to create resources, and vice versa. Check both identities separately.
- **Not committing the lock file:** different providers may be chosen on later init runs. Commit the lock file and enforce readonly mode in standard deployment CI.
- **Running `-upgrade` on every run:** dependencies may change unexpectedly. Upgrade only in reviewed changes.
- **Referencing modules from mutable branches:** module contents can shift without changes in caller code. Pin versions or commits.
- **Putting secrets in backend config:** credentials can be cached in metadata or plans. Use secure identities and secret mechanisms.
- **Bypassing TLS errors by disabling verification:** this weakens connection security. Install valid CAs and fix trust chains.
- **Switching backends with `-reconfigure` instead of migrating state:** the tool may initialize a fresh backend without moving old state. Use the proper migration workflow and verify state.
- **Multiple runners running init/apply simultaneously:** concurrent processes can conflict over state or backend. Enable locking if supported and coordinate pipelines.
- **Committing the `.terraform` directory:** this folder holds local metadata and downloaded dependencies that vary across environments. Normally do not commit `.terraform`; manage `.terraform.lock.hcl` in Git.
- **Assuming init success means deployment readiness:** init does not verify all runtime permissions, quotas, policies, or resource conditions. Validate, plan, and test API connectivity.

## Checklist Before First Plan/Apply

Before allowing a pipeline to make infrastructure changes, confirm:

- Running against the intended root module and environment.
- Backend exists, state path/key is correct, and access permissions are restricted.
- Locking, encryption, backup/versioning, and logging are configured per backend capabilities.
- Backend and provider credentials are provisioned separately or appropriately scoped.
- CLI, provider, and module versions are controlled; lock file has been reviewed.
- Module sources specify immutable versions or commits.
- Runner reaches backend, registries, Git servers, and APIs over valid DNS, routes, proxies, and TLS.
- `terraform init` completes with no unexpected dependency changes.
- Formatting, validation, and policy checks pass.
- Plan has been reviewed, targets the right environment, and contains no unexpected create/replace/destroy actions.
- A procedure exists for handling mid-apply interruptions and state recovery.

## Conclusion

Initializing state storage and dependencies is a foundational step before the first IaC run. The backend must be ready and protected; providers, modules, and toolchains must be locked or version-managed; identities and access permissions must be clear; and runners need secure connectivity to required endpoints.

In Terraform, `terraform init` wires these pieces together inside the working directory, but does not replace backend bootstrapping, permission assignment, network checks, or change plan reviews. When initialization is standardized and documented, team members and pipelines can share dependency and state configurations consistently, establishing a solid foundation for environment reproducibility and safe IaC delivery.
