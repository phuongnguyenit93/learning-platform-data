# Distinguishing Development, Test, and Production Environments

A system typically needs multiple environments so that a team can develop features, verify changes, and serve real users. Infrastructure as Code (IaC) helps describe infrastructure in code so that environments can be created to the same standard. However, sharing code does not mean sharing resources, state, credentials, or data across every environment.

Properly distinguishing environments helps reduce the risk of an experiment affecting a running service, prevents low-privilege credentials from accessing production, and allows changes to be verified before release. The level of isolation should be based on risk level, security requirements, cost, and how the system is operated.

In the `DEVOPS_IAC_FUNDAMENTALS` module, separating environments supports consistent infrastructure reproduction, state and configuration drift management, and creates a controlled path from code change to deployment. This article focuses on three main groups: development, test, and production; staging/pre-production and ephemeral environments are also covered as commonly used variants.

## 1. Purpose of Each Environment

Each environment has different goals, data, access permissions, and availability levels. You should not simply change an environment name in a configuration variable while ignoring differences in resources and operational controls.

### Development — the development environment

Development supports engineers' day-to-day work: experimenting with configurations, developing features, testing new modules, and debugging integrations. This environment typically changes frequently and can be created or destroyed on demand.

Common characteristics:

- Smaller resource scale than production to save costs.
- May use synthetic data or test data.
- Allows the development team to experiment within granted permissions.
- May use team-shared resources, provided ownership and impact boundaries are clearly defined.
- Often recreated from code to verify reproducibility.

Development should not have default permissions to modify production. Production access keys, real customer data, and production state should not be copied into the development environment.

### Test — the testing environment

Test is used to verify changes before release. Depending on the goal, there may be integration testing, acceptance testing, performance, security, or compatibility environments.

Common characteristics:

- Configuration close to production in areas that affect test results.
- Uses synthetic data, anonymized data, or approved datasets.
- Integrates with automated testing systems and observability tools.
- Can be freshly created per branch, pull request, or test run and destroyed afterward.
- Change permissions are restricted to pipelines and responsible teams.

Test needs to be similar enough to production to catch issues, but does not necessarily need the same scale or the same data. For performance testing, differences in resource sizing, traffic, and data must be documented because they affect the results.

### Staging or Pre-production — the pre-production environment

Staging simulates production as closely as possible within cost and operational constraints. This is usually where final release candidates, deployment configurations, data migrations, service integrations, and rollback procedures are verified before an actual release.

Staging should use the same code version, modules, container images, or machine images intended for production. Unavoidable differences, such as smaller scale or anonymized data, need to be documented so reviewers understand the limitations of the results.

Staging does not completely replace automated testing. It is a dedicated environment in the verification chain before production receives changes.

### Production — the production environment

Production serves users and processes real data. Every change can affect availability, security, data integrity, or operating costs.

Common characteristics:

- Strict access control following the principle of least privilege.
- State and secrets are protected by appropriate storage, encryption, authorization, and auditing mechanisms.
- Changes go through review, plan, approval, and release processes.
- Backups, monitoring, alerting, and recovery plans are in place.
- Resources are changed on schedule or through agreed operational procedures when needed.

Production should not be used to test syntax, try new modules, or verify behavior that has not been tested in lower environments.

## 2. Comparing the Environments

| Criterion | Development | Test | Staging / Pre-production | Production |
|---|---|---|---|---|
| Goal | Development and debugging | Verifying functionality, integration, performance, or security | Final release rehearsal | Serving real users |
| Change frequency | High | Per test run | Per release | Controlled |
| Scale | Usually small | Based on test type | Close to production, may be scaled down | Based on load and service requirements |
| Data | Synthetic or test data | Synthetic/anonymized/approved | Controlled representative data | Real operational data |
| Access permissions | Development team within allowed scope | Testing team and pipelines | Release and operations teams | Strictly restricted, audited |
| Infrastructure changes | Can be flexible | Per test scenarios | Through review and release checks | Through strict approval process |
| Destroy/recreate capability | Usually high | High if tests allow | Per release schedule | Only under operational and recovery plans |

This is a reference model. A small system might only have development, test, and production; a large system may further separate integration, performance, security, staging, or sandbox environments. What matters is that each environment has a clear purpose and boundary.

## 3. Layers That Need Isolation

Effective environment separation requires considering multiple layers. Simply naming workspaces differently or using a separate `environment` variable is not enough if all environments still share privileged identities, state, or an unsegmented network.

### Accounts, projects, or subscriptions

A strong isolation approach is placing each environment in a separate cloud account, project, subscription, or tenant. This helps separate permission scopes, quotas, billing, policies, and certain shared resources.

For example, a team might use one account for development/test and a separate account for production; or separate all three if control requirements are high. Separating accounts does not eliminate the need to control cross-environment connectivity, organization-level administrative permissions, and shared configurations.

### Network and connectivity

Development/test networks should be restricted so they cannot arbitrarily access production databases or services. If cross-environment connectivity is required, explicitly design the flow, ports, identity, and purpose.

Common measures:

- Separate VPCs/VNets, subnets, security groups, and firewall rules.
- Do not open production connections merely for testing convenience.
- Use private endpoints, VPNs, or controlled connections when internal service access is needed.
- Restrict egress so runners or workloads cannot arbitrarily send data outside.
- Document allowed connection flows and audit them periodically.

### Identity and access permissions

Each environment should have its own execution identity. A development pipeline should not use a service account with production apply permissions. An identity should only have permissions on the account/project, workspace, and resources needed for its task.

Prefer workload identity, OIDC federation, or short-lived credentials when the platform supports them. If long-lived keys are necessary, store them in a secret manager, restrict read permissions, rotate them, and revoke them when no longer needed.

### State and backend

Each environment's state must be separated so that a development run cannot accidentally update production state. You can use separate backends, separate keys/paths, or separate workspaces depending on the tool and architecture.

With Terraform, root configurations can use the same backend type, but each environment has its own backend configuration. The example below illustrates how to organize backend configuration files:

```text
environments/
  development/
    backend.hcl
    main.tf
    terraform.tfvars
  test/
    backend.hcl
    main.tf
    terraform.tfvars
  production/
    backend.hcl
    main.tf
    terraform.tfvars
```

Initialize the backend with the corresponding configuration:

```shell
terraform -chdir=environments/development init -backend-config=backend.hcl
terraform -chdir=environments/production init -backend-config=backend.hcl
```

The actual name and contents of `backend.hcl` depend on the chosen backend. Do not put sensitive credentials directly in committed backend files. Use external identity mechanisms or managed secrets.

Workspaces can help logically separate state in some workflows, but workspaces alone are not a complete security boundary. If environments require different permissions, backends, policies, or release schedules, evaluate separate root configurations, backends, and identities instead of relying solely on workspaces.

### Data and secrets

Production data often contains sensitive information or is subject to regulatory constraints. Do not copy that data verbatim to development/test without approval and appropriate safeguards.

Prefer synthetic or anonymized data. If a copy of real data must be used, restrict data fields, encrypt it, control access, enforce retention limits, and establish deletion procedures. Secrets such as passwords, tokens, and private keys must be provisioned separately per environment; do not reuse production secrets in lower environments.

## 4. Sharing Code While Separating Configuration and Permissions

An important principle is keeping IaC logic consistent across environments while passing different values through controlled inputs. Copying all the code into three separate copies easily leads to drift: one environment gets fixed while the others are not updated.

A repository can be organized with shared modules and per-environment root configurations:

```text
infrastructure/
  modules/
    network/
    compute/
    database/
  environments/
    development/
      main.tf
      variables.tf
      backend.hcl
      terraform.tfvars
    test/
      main.tf
      variables.tf
      backend.hcl
      terraform.tfvars
    staging/
      main.tf
      variables.tf
      backend.hcl
      terraform.tfvars
    production/
      main.tf
      variables.tf
      backend.hcl
      terraform.tfvars
```

The root configurations call the same modules but use different backends, variables, identities, and policies. For large systems, repositories or root modules can be split by service domain, provided state and permission boundaries are clearly defined.

Example of a shared module accepting per-environment parameters:

```hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["development", "test", "staging", "production"],
      var.environment
    )
    error_message = "environment is not in the supported list."
  }
}

variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 0 && floor(var.instance_count) == var.instance_count
    error_message = "instance_count must be a non-negative integer."
  }
}

variable "instance_type" {
  type = string
}

locals {
  common_tags = {
    environment = var.environment
    managed_by  = "terraform"
  }
}

resource "example_server" "app" {
  count = var.instance_count

  name          = "${var.environment}-app-${count.index + 1}"
  instance_type = var.instance_type
  tags          = local.common_tags
}
```

Each environment can pass different `instance_count` and `instance_type` values. These values should be managed in environment configurations or the pipeline's parameter system. Do not let a module infer the environment from the runner hostname or Git branch when explicit inputs can be passed.

## 5. Examples of Different Configurations per Environment

Per-environment values should be clearly expressed in their respective configuration files and validated before applying.

```hcl
# environments/development/terraform.tfvars
environment    = "development"
instance_count = 1
instance_type  = "small"
```

```hcl
# environments/production/terraform.tfvars
environment    = "production"
instance_count = 4
instance_type  = "large"
```

These `.tfvars` files should only contain non-sensitive configuration. Secrets should be retrieved from a secret manager or the pipeline's authentication mechanism. If a file contains private or restricted-access values, do not commit that file to the repository.

High-risk values should be validated. For example, a module can require that production cannot disable encryption or open public endpoints outside allowed policies. Variable validation can check simple conditions; policy as code and pipeline checks are better suited for organizational rules applied across multiple modules.

## 6. Promotion from Development to Production

Promotion is the process of moving the same tested change through environments in a defined order and under defined conditions. The goal is to verify a change before expanding its blast radius.

A common flow:

1. An engineer creates a branch and modifies a module or root configuration.
2. The pull request runs format, validate, lint, security, and policy checks.
3. The pipeline generates a plan for the development environment; the team reviews and applies it.
4. Functional and integration tests are run in test.
5. The same verified commit or module version is promoted to staging; migrations, observability, and release procedures are verified.
6. A production plan is generated from the same code version and production inputs; changes are reviewed and appropriate approvals are required.
7. Production is applied using a dedicated identity; service health is verified and monitored post-deployment.

```mermaid
flowchart TD
    A[IaC code change] --> B[Format, validate, lint, policy]
    B --> C[Plan and review Development]
    C --> D[Apply Development]
    D --> E[Functional and integration tests]
    E --> F[Staging: release rehearsal]
    F --> G[Plan Production]
    G --> H{Review and approval?}
    H -- No --> I[Adjust or stop]
    H -- Yes --> J[Apply Production]
    J --> K[Health check and monitoring]
```

Promotion should advance the same defined code version or artifact, but each environment still gets its own plan because state, variables, permissions, and actual resources differ. You should not take a development plan and apply it verbatim to production if that plan was generated from development state or inputs.

## 7. Independent State Management per Environment

State links IaC configuration to real resources. If multiple environments write to the same state, resource addresses can collide and an apply can affect resources in another environment.

Key principles:

- Each environment has its own state, or clear state boundaries via appropriate workspaces/root modules.
- State read/write permissions are granted separately per environment.
- The backend needs encryption, access control, backups, and locking support when multiple runs may operate concurrently.
- Do not copy production state into development for routine testing.
- Do not use a single default backend key across all environments.
- Treat backend changes and state migration operations as high-risk changes requiring review.

State can contain sensitive data even if outputs are marked `sensitive`. Protect state, plan artifacts, and logs as critical data, and restrict who can download or read them.

## 8. Permissions and Change Control by Environment

Permission levels should increase with the environment's impact level. A reference model:

| Role | Development | Test/Staging | Production |
|---|---|---|---|
| Development engineer | Can create plans and apply within assigned sandbox | Can propose changes, apply per team process | No direct apply permission by default |
| Validation CI job | Reads code, runs validate and static checks | Runs tests and plans | Runs checks and plans with required permissions |
| Deployment CI job | Applies per team policy | Applies after test/approval conditions | Applies using a dedicated identity after approval |
| Approver | May not be needed for small sandboxes | Based on impact level | Authorized person per release process |
| Operations team | Assists when needed | Monitors and handles incidents | Manages operations, recovery, and incident response |

Separating responsibilities among proposer, approver, and execution identity reduces the risk of a single person or pipeline unilaterally pushing risky changes to production. The process should be balanced with team size and service requirements, avoiding rubber-stamp approval steps that add no control value.

Production changes should have:

- a pull request or equivalent review mechanism;
- a plan generated from the exact production commit, backend, and variables;
- policy checks and detection of destroy/replace operations;
- approval commensurate with impact scope;
- a dedicated, least-privilege deployment identity;
- audit logs and post-deployment verification.

## 9. Preventing Drift Between Environments

Drift can appear when an environment is modified directly, when modules are updated unevenly, or when environment variables diverge unexpectedly.

To keep it under control:

1. Share modules and configuration conventions for components that need consistency.
2. Pin module, provider, and dependency versions.
3. Run plans periodically or on events to detect out-of-band changes.
4. Compare configurations across environments using managed input data.
5. Investigate drift before overwriting it; determine whether a manual change was an approved exception.
6. Update the code if the change is intentional and should be kept; otherwise, restore the desired state through the IaC process.

Do not force every environment to have identical configurations. Production may require higher scale, redundancy, encryption, and monitoring than development. The goal is to maintain consistency in structure, security standards, and deployment methods, while valid differences are declared explicitly.

## 10. Ephemeral Environments and Automated Lifecycles

An ephemeral environment is created for a specific branch, pull request, test run, or task and destroyed when no longer needed. This allows teams to test multiple changes in parallel and avoids leaving test resources running indefinitely.

When designing ephemeral environments, define:

- unique names and identifiers to prevent two branches from writing to the same resources;
- separate state for each run or environment;
- restricted creation and destruction permissions;
- TTL or automatic cleanup deadlines;
- how data and secrets are protected;
- how to handle pipelines canceled mid-run;
- mechanisms to prevent cleanup commands from affecting shared or production resources.

Do not automatically destroy resources based solely on name prefixes. Use controlled metadata or a state registry to accurately identify which ephemeral environment owns which resources and who the owner is.

## 11. Common Pitfalls

| Mistake | Consequence | How to Improve |
|---|---|---|
| Only changing the `environment` variable while sharing state | Can accidentally manage resources across environments | Separate backend key/state and access permissions |
| Using production credentials in development | Increases risk of accessing or destroying real resources | Separate identities, least privilege, and short-lived credentials |
| Uncontrolled copying of production data to test | May expose sensitive data | Use synthetic/anonymized data or an approved copy process |
| Copying code into multiple separate versions | Environments easily drift and receive fixes unevenly | Use shared modules and per-environment root configurations |
| Using workspaces as the sole security boundary | Permissions, backends, and pipelines may still be shared | Combine workspaces with appropriate backends, accounts, identities, and policies |
| Applying a development plan to production | Plan does not reflect production state and inputs | Generate a separate plan per environment from the same code version |
| Undocumented differences between staging and production | Tests do not represent real deployment | Explicitly document differences in scale, data, and dependent services |
| Ephemeral environments without cleanup | Lingering resources and ongoing costs | TTL, owner tags, separate state, and controlled cleanup |
| Automatically applying all drift | May overwrite valid changes or cause outages | Investigate, classify, and review before fixing |

## 12. Recommended Implementation Workflow

When designing an environment separation strategy for an IaC system, you can follow this sequence:

1. Define the purpose and risk level of each environment.
2. Decide on account/project, network, state backend, and identity boundaries.
3. Determine which data is permitted and how secrets are provisioned per environment.
4. Separate root configurations and state; reuse shared modules for infrastructure logic.
5. Explicitly declare variables and policies that differ among development, test, staging, and production.
6. Design a promotion pipeline that uses the same code version while generating a separate plan for each environment.
7. Set approval conditions and apply permissions corresponding to impact level.
8. Set up drift detection, backups, monitoring, and recovery plans.
9. If using ephemeral environments, define owners, TTLs, and safe cleanup.

## 13. Self-Check

For an application with a database, API, and private network, answer the following:

- How do development, test, staging, and production differ in purpose and data?
- Should resources be separated by account/project, network, or only configuration? Why?
- Which backend/state and identity does each environment use?
- Which modules can be shared, and which variables and policies need to differ?
- How do you ensure the same code version is tested before promotion?
- Who has permission to plan and apply production? Where is approval evidence stored?
- How do you detect drift without overwriting valid changes?
- How are ephemeral environments identified and safely cleaned up?

By clearly defining each environment's purpose, permissions, state, data, and change workflow, teams can test frequently while still protecting production, and reuse IaC code to maintain consistent configurations across the entire release lifecycle.
