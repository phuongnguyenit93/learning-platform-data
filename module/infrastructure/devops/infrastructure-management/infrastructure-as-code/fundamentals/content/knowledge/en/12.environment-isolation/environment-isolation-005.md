# Valid Differences Between Environments and the Risk of Design Drift

A system typically has multiple environments such as development (dev), test, staging, and production (prod). Because environments serve different purposes, they do not necessarily need the same machine sizes, replica counts, data, access permissions, or backup policies. However, if each environment is configured and evolved independently, they can gradually become completely different systems. When that happens, staging test results no longer reliably reflect what will happen in production.

Infrastructure as Code (IaC) helps manage differences using structured code and input data. The goal is to allow justified, documented, and controlled differences while keeping architectural, security, and operational principles consistent. This lesson explains how to distinguish valid variations from design drift, how to organize shared code, and how to detect unintended differences.

## 1. Why Multiple Environments Are Needed

Each environment provides a space to carry out a specific set of activities in the software lifecycle:

| Environment | Primary Purpose | Common Characteristics |
|---|---|---|
| Development (dev) | Feature development, early experimentation, and debugging | Low cost, easy to create/delete, test data, frequent changes |
| Test / QA | Functional, integration, and regression testing | Stable enough for repeatable test runs, managed test data |
| Staging / pre-production | Verifying releases in production-like conditions | Architecture and service versions close to production, controlled load and data |
| Production (prod) | Serving users and processing real data | High requirements for security, availability, backups, monitoring, and change control |

Not every organization needs all four environments or uses the same names. A small team may only have dev, staging, and production; a large organization may have specialized testing environments or ephemeral environments per pull request.

Environment segmentation should stem from testing needs, risk, and release lifecycles. Creating too many environments increases cost and management burden; having too few can force teams to test directly on systems serving real users.

## 2. Which Differences Are Valid?

A valid difference has a clear purpose, an owner, and is described in configuration or policy. Several differences commonly have sound justifications:

### Scale and capacity

Dev may run a single small application machine; staging uses replica counts close to production; production has multiple replicas and scaling mechanisms to handle load. Values such as machine types, replica counts, storage capacities, and autoscaling thresholds can vary by environment.

### Availability and recovery

Production typically requires multi-region or multi-availability-zone deployments, frequent backups, longer retention, and tested recovery procedures. Dev can use a single zone and easily recreated data. Staging should simulate critical recovery mechanisms if they affect release behavior.

### Security and access control

Production requires stricter permissions, strong authentication, private networking, encryption, and change approvals. Dev may allow more experimentation, but still requires least privilege and access restrictions. Dev should never become a repository for production credentials or unprotected copies of sensitive data.

### Data and integrations

Dev and test usually use synthetic or anonymized data. Staging may use a realistic structured test dataset. Production uses real operational data and must comply with data access, retention, and protection policies.

### Features and observability

Some experimental features may be enabled only in dev or test. Verbose logging levels may also be higher in development environments. However, production still requires sufficient logs, metrics, traces, and alerts to operate; observability should never be reduced to the point where incidents cannot be investigated.

Valid differences should be expressed as clearly named parameters, data structures, and verification policies. If they are kept only in personal notes or manual cloud console changes, they will be hard to review and reproduce.

## 3. Distinguishing Intentional Variation from Design Drift

Not every difference between two environments is drift. Three cases must be distinguished:

1. **Designed variation:** differences described in code or environment data, with a clear reason and review. For example, production has three replicas while dev has one.
2. **Unintended deviation (configuration drift):** actual infrastructure differs from the declared state or approved policy. For example, a security rule was opened manually and does not exist in IaC.
3. **Accumulated architectural divergence:** environments whose source code or modules have branched for a long time, causing the same component to deploy with different behaviors. This is a design and maintenance risk, even if each environment has no drift relative to its own code.

For example, dev using a smaller machine and one replica due to low load can be a valid difference. If dev uses an old module missing encryption settings and no longer receives security fixes from the production module, that is a sign of design drift. If production has a port opened directly in the cloud while code remains unchanged, that is drift.

To distinguish them, the team needs a shared baseline: which attributes must be identical, which are allowed to differ, who approves exceptions, and where exceptions are recorded. You cannot detect drift without first defining the baseline state or policy to compare against.

## 4. Sharing Modules, Separating Environment Data

A common pattern is using the same modules across multiple environments and passing different values via input variables. Code describes how to create resources; environment data specifies values suited to dev, staging, or production.

Example repository structure:

```text
infrastructure/
  modules/
    application/
    network/
    database/
  environments/
    dev/
      main.tf
      terraform.tfvars
      backend.hcl
    staging/
      main.tf
      terraform.tfvars
      backend.hcl
    production/
      main.tf
      terraform.tfvars
      backend.hcl
```

Each environment directory is a separate root module, calling shared modules while maintaining its own backend, input values, and access permissions. This structure clarifies which environment is being operated on and separates state lifecycles.

Example application module accepting values that can vary by environment:

```hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "instance_count" {
  type = number
}

variable "subnet_id" {
  type = string
}

module "application" {
  source         = "../../modules/application"
  environment    = var.environment
  instance_type  = var.instance_type
  instance_count = var.instance_count
  subnet_id      = var.subnet_id
}
```

The dev `terraform.tfvars` file might contain:

```hcl
environment    = "dev"
instance_type  = "t3.small"
instance_count = 1
subnet_id      = "subnet-dev-example"
```

The production file might contain:

```hcl
environment    = "prod"
instance_type  = "m6i.large"
instance_count = 3
subnet_id      = "subnet-prod-example"
```

IDs in the example are illustrative values; actual configurations must retrieve valid IDs from the corresponding environment or network module. Variable files should only contain non-sensitive data if committed to Git. Credentials and secrets must be supplied via a secret manager or pipeline protection mechanisms.

## 5. Establishing Isolation Boundaries Between Environments

Separating configurations into directories does not automatically isolate infrastructure. To reduce the risk of running against the wrong environment or abusing a credential, design boundaries at the platform and access-control levels.

Boundaries commonly considered:

- **Separate account, subscription, or project:** limits resource scope and administrative permissions.
- **Separate state:** prevents a dev run from modifying or deleting production resources.
- **Separate deployment identities:** the dev pipeline only has permissions on dev; the production pipeline uses dedicated roles and approvals.
- **Separate secrets:** each environment has its own set of secrets and appropriate read permissions.
- **Separate networks and data:** limits access paths between environments and avoids using real data where protection is insufficient.
- **Separate policies and logs:** tracks who changed which environment and enforces appropriate control requirements.

Terraform CLI workspaces can create multiple separate states within the same configuration and backend. They are useful when deployments share the same structure, permissions, and operational model. However, workspaces do not automatically create security boundaries across accounts, roles, secrets, or access permissions. For high-risk production environments, consider separate root modules, backends, accounts, and deployment identities.

A run should simultaneously identify the source code, workspace or root module, state backend, target account, and execution identity. Relying solely on a workspace name like `prod` is not enough to prove the runner is using the actual production account.

## 6. Keeping Staging Close Enough to Production

Staging is valuable when it helps predict release outcomes. If staging differs too much from production, certain bugs will only surface after release.

Elements that should generally stay close:

- Application versions, runtimes, operating systems, and service providers.
- Network structure, DNS, load balancing, and service connectivity.
- Authentication, authorization, and critical encryption mechanisms.
- Deployment methods, health checks, logging, and monitoring.
- Service limits or characteristics that affect application behavior.

Elements that may differ:

- Machine scale and replica counts to reduce cost.
- Data size and test load.
- Integration service endpoints, if a corresponding sandbox environment exists.
- Test data retention periods, if they do not alter required test outcomes.

If a difference can alter release behavior, staging must simulate it or have a supplemental test. For example, if production uses multiple availability zones while staging uses only one, the team should run separate tests or drills for zone-loss scenarios; otherwise, staging results do not prove that resilience capability.

## 7. Risks of Copying and Branching Configurations

An easy way to get started is copying the entire dev configuration to staging, then copying staging to production. Over time, each copy gets edited independently. Bug fixes, provider updates, policies, or module improvements are no longer applied uniformly.

Common consequences:

- One environment has a new security setting while another remains on an old setup.
- Copies of modules behave differently despite similar resource names.
- A bug fixed in staging still exists in production because code was not synchronized.
- Operators cannot tell which changes are intentional differences and which are omissions.
- Tests become hard to compare because each environment uses different configurations or workflows.

Not every configuration must be identical. What to avoid is copying all code and letting branches evolve independently without a synchronization policy. Use shared modules and separate input data, splitting modules only when there is a real difference in lifecycle, ownership, or platform.

## 8. Modeling Differences with Structured Data

Instead of scattering `if` conditions throughout individual resources, valid differences can be centralized in a per-environment structure. This allows reviewers to see policy differences in one place.

Example:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

locals {
  environment_settings = {
    dev = {
      instance_type  = "t3.small"
      instance_count = 1
      backup_enabled = false
    }
    staging = {
      instance_type  = "t3.medium"
      instance_count = 2
      backup_enabled = true
    }
    prod = {
      instance_type  = "m6i.large"
      instance_count = 3
      backup_enabled = true
    }
  }

  selected_settings = local.environment_settings[var.environment]
}
```

Resources or modules can use `local.selected_settings.instance_count` and corresponding values. In real deployments, ensure production backup configurations meet retention and recovery policies; a `backup_enabled = true` flag alone does not prove backups have been tested.

As the number of differences grows, separate variable files can be used per environment instead of keeping a large map in the same module. Either way, ensure there is only one authoritative source for each value so environment variables, auto-loaded files, and CLI flags do not override one another without reviewers noticing.

## 9. Promotion: Advancing the Same Version Across Environments

A reliable release process must keep the same source code and module versions when promoting changes from dev to staging and then production. Each environment still needs its own plan because state, input values, accounts, and existing resources differ.

A workflow may include:

1. Create changes in a development branch and run automated checks.
2. Review IaC code, policies, and environment values.
3. Generate a plan for dev, apply, and verify results.
4. Use the same commit and module versions to generate a separate plan for staging.
5. Run functional, integration, security, and operational tests on staging.
6. After approval, use the same commit and module versions to generate a new production plan.
7. Review the production plan, confirm the right state, account, and impact, then apply.
8. Monitor services and record release results.

Do not reuse a dev Terraform plan file to apply to staging or production. A plan is tied to the specific configuration, state, and context at the time of planning. What gets promoted is the tested code and module version; plans must be generated separately per environment and reviewed in their proper context.

## 10. Detecting Drift and Design Divergence

Configuration drift occurs when actual infrastructure differs from the state described in IaC. Drift can arise from manual operations, changes from another tool, provider default changes, or an incomplete deployment.

To detect and handle it:

- Run plans periodically or on an appropriate schedule to reconcile state against actual infrastructure.
- Review manual changes via audit logs and platform governance systems.
- Compare environment configurations against shared standards and the approved exception list.
- When drift is detected, determine whether the change was intentional before deciding to update code or revert infrastructure to declared state.
- Record temporary exceptions, their owners, and expiration deadlines.

Do not automatically remediate every drift as soon as it is detected. A manual change might be an emergency fix or an approved adjustment not yet reflected in code. Understand the cause and impact before applying a plan that could overwrite that change.

Drift is also not just a mismatch between state and the cloud. If two environments have separate codebases that have diverged, compare module versions, configurations, policies, and pipelines to catch design drift.

## 11. Controlling Exceptions and Environment Policies

Not every difference should be allowed simply because it is configurable. An environment policy can classify them:

| Attribute | Can Differ by Environment? | Control Example |
|---|---|---|
| Machine size, replica count | Yes | Min/max bounds by load and cost |
| Region or account | Yes, per approved architecture | Environment and account allowlist |
| Data encryption | Implementation level may vary, but production must meet mandatory standards | Policy rejecting unencrypted production storage |
| Deployment permissions | Yes | Production allows only protected pipeline roles |
| Backups and retention | Yes | Production enforces backups and minimum retention |
| Real data | Restricted | Only production or approved environments may access |
| Module version | Should be managed via promotion workflow | Lock versions and run compatibility checks |

Policy as code can check these constraints in pull requests or before apply. Critical policies should be enforced at multiple layers: validation in modules, policies in pipelines, and permissions at the platform level. Do not rely on a single `environment = "prod"` variable to protect all production resources.

Exceptions need a justification, scope, approver, and expiration deadline. If an exception has no expiration, it easily becomes a permanent custom configuration that no one remembers why it exists.

## 12. Real-World Scenario

A team operates a web service across three environments. Dev uses one small machine and synthetic data; staging uses two machines, the same runtime version as production, and an anonymized test dataset; production uses three machines across multiple availability zones, scheduled backups, and deployment permissions restricted to an approved pipeline.

The team builds a shared application module. Instance counts, machine types, subnets, and backup settings are supplied from environment data. Network, application, and database modules are managed with separate responsibilities. Each environment has its own state backend, deployment identity, and secrets.

A pull request upgrading a module version is deployed to dev. After testing, the same commit is applied in staging using a new plan. Staging reveals the application is incompatible with a changed network setting. The team fixes the shared module or configuration, re-runs tests, and promotes the new version again. Once staging passes, the pipeline generates a separate production plan, requires approval, and applies using the production role.

A few days later, audit logs show a production security rule was opened manually. The team confirms this was an emergency action, checks the traffic, and updates IaC if the change needs to stay. If there is no valid reason, the team creates a plan to restore the standard policy. The exception is recorded and closed after resolution.

In this scenario, differences in scale, data, and permissions are intentional; code and modules remain shared. Promotion and drift detection workflows catch unintended deviations.

## 13. Key Takeaways

- Each environment should serve a clear purpose in the development and operations lifecycle.
- Differences in scale, data, permissions, backups, and availability can be valid if documented and controlled.
- Distinguish intentional variations, actual infrastructure drift, and accumulated divergence in source code.
- Use shared modules and separate input data to reduce configuration duplication.
- Isolate accounts/projects, state, identities, secrets, and networks according to risk level.
- Staging should stay close enough to production in factors affecting release behavior.
- Promote the same commit and module versions; generate a separate plan for each environment.
- Use policies, audit logs, and scheduled plans to detect unexpected differences.
- Exceptions need an approver, justification, scope, and expiration deadline.

Good multi-environment design does not require every value to be identical. It requires every difference to have a reason and be controlled, while critical architectural rules remain consistent. IaC helps teams turn those decisions into code that can be reviewed, tested, reproduced, and tracked throughout the deployment lifecycle.
