# Sharing Infrastructure Models While Changing Parameters Under Control

A system typically needs multiple environments such as development, staging, and production. These environments should have a consistent infrastructure structure to reduce discrepancies from manual operations, while still needing distinct values such as CIDRs, machine sizes, replica counts, domain names, backup policies, and protection levels.

Infrastructure as Code (IaC) solves this problem by sharing a model or module and then passing an appropriate set of parameters for each environment. The goal is to preserve tested logic and code versions while explicitly controlling permitted differences. Copying all code for each environment leads to configuration drift over time; sharing every value can give an environment the wrong permissions, networking, or resource levels.

## 1. Distinguishing Shared Models from Per-Environment Parameters

An infrastructure model describes the required components and how they connect. For example, an application may always need:

- A private network with application subnets.
- A server group or compute cluster.
- A database inside the private network.
- Access rules and workload identities.
- Logging, monitoring, and backups.

These core components and relationships can be described using shared modules. Environment parameters determine the specific configuration for each deployment.

| Information Group | Example | How to Manage |
|---|---|---|
| Shared model | Network, compute, database components and dependencies | Shared, versioned IaC modules or code |
| Per-environment parameters | CIDR, region, machine type, replica count, retention | Reviewed variable files or environment configurations |
| Criticality-based policies | Mandatory encryption, deletion protection, backups, public access | Policies and validation; production usually has stricter requirements |
| Secrets and identities | Passwords, tokens, roles, workload identities | Secret managers and separate IAM per environment |
| Deployment state | Actual managed resources | Separate state backends or permission-scoped state regions per environment |

Not every difference should become a variable. If an environment needs a completely different architecture—for instance, production requiring multi-region redundancy while dev uses a single region—explicitly model that variant or extract a dedicated module. A good parameter represents a valid option within the same model, rather than hiding two different architectures behind a confusing boolean.

## 2. Organizing Shared Code and Separate Configurations

A simple structure separates modules from each environment's root module:

```text
infra/
  modules/
    application-stack/
      main.tf
      variables.tf
      outputs.tf
    network/
    database/
  environments/
    dev/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars
    staging/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars
    production/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars
```

Each root module calls the same source module while supplying its own parameters and backend. Thus, a logic change is made once in the shared module, while each environment is configured with its own data. The directory structure can vary by team size, but you should preserve the principle of separating shared code from per-environment configuration and state.

For example, all three root modules call:

```hcl
module "application" {
  source = "../../modules/application-stack"

  environment = var.environment
  network     = var.network
  compute     = var.compute
  database    = var.database
}
```

Module code defines how resources are created. Root modules supply the approved set of values for that environment. The local module path in the example should be adjusted to match the root module's actual location; when using a registry or Git source, pin a version or immutable ref.

## 3. Defining Which Parameters Are Allowed to Differ

Before creating variable files, the team should catalog which values are permitted to change and which must remain consistent.

| Parameter | Dev | Staging | Production | Control Rule |
|---|---|---|---|---|
| `environment` | `dev` | `staging` | `production` | Must match target environment and backend |
| Network CIDR | Separate non-overlapping range | Separate non-overlapping range | Planned range, non-overlapping with connected networks | Do not change without routing evaluation |
| Machine type | Small for cost savings | Close to production | Sized for load and availability | Select only from allowed types |
| Replica count | Can be low | Close to production | Sized for capacity and SLA | Enforce min/max via validation or policy |
| Backup retention | Short for testing needs | Matches testing duration | Matches data policy | Production cannot accidentally lower retention |
| Public access | Only when truly needed | Restricted to testing | Closed by default, opened per approved architecture | Policies check source and access scope |
| Encryption | Enabled to standard | Mandatory | Mandatory with key controls | Do not allow overriding to a weaker level |
| Module version | Version under development | Tested candidate version | Approved version | Promote by specific version/commit |

Illustrative values must be replaced with the organization's actual plans and policies. This table should be treated as a configuration contract: which values may change, who may change them, and what conditions must be met.

A useful classification:

- **Operational parameters:** machine size, replica count, deployment region, or retention.
- **Identity parameters:** environment name, project, account, region, and CIDR.
- **Security parameters:** public access, encryption, IAM permissions, and key policies.
- **Release parameters:** module version, image ID, or container digest.
- **Secrets:** passwords, tokens, private keys, and auth values; these must come from a secret manager.

Do not allow every parameter to change freely just because Terraform can accept it as a variable. Parameters affecting security, data, or routing require appropriate validation and policies.

## 4. Structured Input Declarations and Validation

Terraform allows grouping related parameters using objects to make module interfaces clearer. For example:

```hcl
variable "environment" {
  description = "Deployment environment name"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}

variable "compute" {
  description = "Compute capacity configuration per environment"
  type = object({
    instance_type = string
    min_size      = number
    max_size      = number
  })

  validation {
    condition = (
      var.compute.min_size >= 1 &&
      var.compute.max_size >= var.compute.min_size &&
      var.compute.max_size <= 20
    )
    error_message = "Instance counts must be valid and max_size must not exceed 20."
  }
}

variable "database" {
  description = "Database configuration per environment"
  type = object({
    instance_class        = string
    backup_retention_days = number
    deletion_protection   = bool
  })
}
```

Object types allow related values to be passed as a single unit. Validation checks relationships between fields, such as `max_size` not being less than `min_size`. These conditions protect modules from nonsensical inputs, but they do not replace organization-level policies. For instance, a production policy may require `deletion_protection = true` and a minimum retention period, even though the input object allows different values in dev.

If validation needs to reference other variables or environment-specific conditions, ensure the Terraform version in use supports those expressions. Rules depending on multiple components beyond a single module can be placed in the root module or a policy engine.

## 5. Examples of Per-Environment Configuration

The root module can declare shared variables in `variables.tf`, while each environment provides its own `terraform.tfvars` file.

Example `environments/dev/terraform.tfvars`:

```hcl
environment = "dev"

compute = {
  instance_type = "t3.small"
  min_size      = 1
  max_size      = 2
}

database = {
  instance_class        = "db.t3.small"
  backup_retention_days = 1
  deletion_protection   = false
}
```

Example `environments/production/terraform.tfvars`:

```hcl
environment = "production"

compute = {
  instance_type = "m7i.large"
  min_size      = 3
  max_size      = 12
}

database = {
  instance_class        = "db.r7g.large"
  backup_retention_days = 14
  deletion_protection   = true
}
```

The two files supply different values for the same interface. The module does not need separate branches for `dev` or `production` in every resource if behavior can be controlled through valid parameters. However, mandatory production rules must be checked separately to prevent a mistaken variable file from accidentally lowering protection levels.

Run plan in the right environment directory and pass the variable file explicitly:

```bash
cd environments/production
terraform init
terraform validate
terraform plan -var-file="terraform.tfvars" -out="tfplan"
```

Real-world pipelines must verify the root module, backend, provider credentials, and target environment before generating a plan. Do not rely on a current working directory manually chosen by an operator without checks.

## 6. Isolating State, Identities, and Access Permissions

Sharing code does not mean sharing state or credentials. Each environment should have state and access permissions matching its trust boundary.

| Component | Recommended Isolation |
|---|---|
| State backend | Separate key or backend per environment; appropriate read/write permissions and locking |
| Cloud account/project | Separate account, subscription, or project when strong security boundaries are needed |
| IAM role | Separate plan/apply identities scoped by environment |
| Secrets | Separate secret paths or namespaces; access scoped by workload and environment |
| Pipeline environment | Appropriate approvals, protected variables, and runners for production |
| Deployment artifacts | Tied to commit, module version, and image digest; avoid mutable tags after approval |

An example backend can use separate keys:

```hcl
# environments/dev/backend.tf
terraform {
  backend "s3" {
    bucket = "company-iac-state"
    key    = "dev/application/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

Production uses a separately authorized key or backend, such as `production/application/terraform.tfstate`. Configure encryption, versioning, audit logging, state locking, and backups per backend capabilities. Do not put secrets in committed variable files; use a secret manager or short-lived credentials issued by CI/CD.

Terraform workspaces can be useful when multiple instances of the same configuration need separate state, but workspace names do not automatically create security boundaries. If dev and production require different accounts, permissions, backends, or approval workflows, design those boundaries explicitly rather than relying solely on `terraform.workspace`.

## 7. Keeping Model Versions Consistent During Cross-Environment Promotion

An important principle is that promotion should advance the same code version or artifact across environments. For example, a commit or module version tested in dev can be deployed to staging, then approved for deployment to production. Each environment uses its own parameters, state, and credentials, while referencing the same logic version.

```mermaid
flowchart TD
    A[Commit/module version] --> B[Validate and plan Dev]
    B --> C[Apply Dev and test]
    C --> D[Plan Staging with same version]
    D --> E[Apply Staging and integration tests]
    E --> F[Production approval]
    F --> G[Plan Production with same version]
    G --> H[Review plan and apply]
    H --> I[Health check and observability]
```

The diagram shows sequential promotion. There may be parallel test branches or multiple approval steps, but the code version and artifacts used in each environment must be recorded.

Do not edit a module specifically when promoting to production just to make the plan "look right." If production needs a different parameter, pass that parameter via environment configuration and review the difference. If production truly requires new behavior, module changes must go through testing and a new version release like any other code change.

For images or containers, reference immutable IDs or digests rather than tags that can be overwritten. This ensures staging and production deploy the exact artifact that was tested.

## 8. Controlling Differences Between Environments

Intentional differences should be listed and verified. Unlisted differences should be investigated.

For example, a team can define:

- Dev is allowed smaller machine types, fewer replicas, and short backup retention.
- Staging stays close to production in network structure, software versions, and security policies for reliable testing.
- Production requires encryption, backups, deletion protection, least privilege, logging, and apply approvals.

Rules can be enforced across multiple layers:

1. **Terraform validation:** checks types, value domains, and relationships between parameters.
2. **Policy-as-code:** enforces mandatory requirements such as disallowing public storage, requiring encryption, or restricting regions.
3. **Plan review:** confirms resources and actual values match the target environment.
4. **CI/CD guardrails:** protects branches, environments, approvals, and apply identities.
5. **Post-deployment checks:** verifies actual configuration and that services are operating properly.

Do not copy a production variable file verbatim to dev and edit a few lines. Store each environment as an independent configuration with the same schema and reviewed values. This helps catch missing parameters or unintended default values.

## 9. Detecting and Handling Configuration Drift

Drift occurs when actual state differs from the state described in code or state files. In multi-deployment environments, manual actions in one environment can cause it to diverge from the others.

To detect drift:

- Run plans periodically or before each promotion to compare configuration against actual resources.
- Monitor changes via cloud audit logs and governance events.
- Document emergency changes, who made them, and the reason.
- Compare key parameters across environments, distinguishing approved differences from unintended drift.
- Do not automatically apply a plan containing poorly understood changes, especially if the plan includes replace or delete actions.

When drift is detected, determine whether the manual change should be kept. If yes, update the code or environment parameters through the review process. If not, generate a plan to restore resources to the desired state. For production, assess service and data impact before applying.

## 10. Common Pitfalls When Sharing Models

| Mistake | Consequence | Control |
|---|---|---|
| Copying modules for each environment | Code and behavior gradually diverge | Share versioned modules and pass separate parameters |
| Sharing the same state for dev and production | Permissions and change scopes get mixed | Separate state/backends and authorization |
| Using workspaces as the sole security boundary | Users with backend/provider access can bypass intended separation | Isolate with accounts, IAM, backends, and pipelines |
| Allowing arbitrary overrides via CLI or CI variables | Plan uses unreviewed values | Enforce input sources and validate effective values |
| Having many booleans to alter architecture | Combinations hard to test and predict | Extract dedicated modules or use explicit composition |
| Using mutable artifact tags | Environments may receive different images | Pin immutable digests or IDs |
| Using defaults for mandatory production requirements | May deploy with lower protection levels | Require explicit values and check via policy |
| Manually editing production without updating code | Persistent drift and poor reproducibility | Log exceptions and sync code afterward |

## 11. Checklist Before Deploying Multiple Environments

- [ ] Environments share identified modules or model versions.
- [ ] Parameters allowed to differ have an inventory and owners.
- [ ] Each environment has its own input configuration following the same schema.
- [ ] CIDRs, regions, accounts, counts, and critical values are validated.
- [ ] Mandatory production policies are verified via validation or policy-as-code.
- [ ] State backends, IAM roles, secrets, and pipeline environments are appropriately isolated.
- [ ] Plan/apply runs against the correct root module and target environment.
- [ ] Promotion uses the same tested commit, module version, and artifacts.
- [ ] Saved plans, state, and sensitive outputs are protected.
- [ ] Drift is detected, investigated, and handled via a review process.
- [ ] Post-apply health checks and verification evidence are recorded.

Sharing an infrastructure model reduces code duplication and keeps environments consistent. Separate parameters allow each environment to meet operational needs, while state, access permissions, and promotion workflows are isolated to control impact. When differences are clearly declared, validated, and reviewed, teams can reuse a single model while knowing exactly which configuration is applied to each environment.
