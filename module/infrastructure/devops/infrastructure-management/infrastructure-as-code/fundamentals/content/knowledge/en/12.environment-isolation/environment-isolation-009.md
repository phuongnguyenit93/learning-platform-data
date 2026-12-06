# Promoting the Same Configuration Version Across Environments

An infrastructure change is typically tested sequentially in development, then staging, before entering production. If each environment uses a different code version or pipelines rebuild artifacts independently, the result in production can differ from what was tested. Infrastructure as Code (IaC) reduces this risk by managing configurations by version and promoting the same release across environments.

**Promotion** is the process of advancing a defined configuration version or artifact from one environment to the next after passing verification gates. The goal is to preserve the identity of the released version while supplying configuration values, permissions, and resources suited to each environment.

Promoting the same version does not mean every environment has the same input values or the same change plan. Development, staging, and production can differ in cloud accounts, networks, scale, data, and secrets. What must stay consistent are the approved code, modules, providers, images, and artifacts; environment-specific differences must be declared and controlled explicitly.

## 1. What Is Promotion and Why Perform It by Version?

Suppose a team updates configuration to deploy web service version 3.2.0. The team tests the change in development, runs integration tests in staging, and then deploys to production. If each environment pulls code from a different branch or builds a new image on its own, the team cannot be sure production is running the exact contents that were tested.

Promotion solves this by identifying a specific release, then advancing that release through environments in a controlled flow.

A release can include:

- The Git commit containing IaC code and deployment configuration.
- Shared module versions.
- Locked Terraform/OpenTofu CLI and provider versions.
- Container images or VM images referenced by immutable digest or ID.
- Tested packages, bootstrap scripts, and artifacts.
- Policies, templates, and configuration files that affect deployment.
- Metadata indicating build source, timestamp, test results, and approvers.

Promotion helps teams:

1. Know precisely what content has been tested and released.
2. Avoid rebuilding a different artifact when moving to the next environment.
3. Trace changes from commits to running resources.
4. Apply the same validation standards across multiple environments.
5. Reduce drift from manual edits or copied configurations.
6. Roll back to a known version when a new release runs into issues.

## 2. Distinguishing Configuration Version from Per-Environment Configuration

A deployment system typically has two groups of information.

**The versioned shared part** defines the release content:

- IaC source code.
- Modules and configuration libraries.
- Tool and provider versions.
- Image digests or artifact versions.
- Tested policies and scripts.
- Deployment rules and resource structure.

**The environment-specific part** supplies values appropriate to the deployment target:

- Cloud account, project, or subscription.
- Region, VPC, subnets, and network addresses.
- Machine sizes, replica counts, and resource limits.
- Domain names, endpoints, and integration configurations.
- Secret references and workload identities.
- Backup, retention, and access control policies.
- Test data or operational data.

| Content | Shared Across Environments | Can Differ by Environment |
|---|---|---|
| IaC code | Same commit or release | Typically not edited separately per environment |
| Modules | Same approved version | Can have different input configurations |
| Providers | Same lock file and tested version | Endpoint/region per environment |
| Application image | Same released digest | Same image, different runtime config |
| Scale | Same rules and modules | Replica counts, sizes, and quotas |
| Network | Same architectural model | Actual CIDRs, subnets, and routes |
| Secrets | Same referencing and provisioning method | Separate values and permissions per environment |
| State | Same management conventions | Separate state per environment |

Do not copy an entire configuration directory and edit it manually to create production. That approach causes environments to diverge over time. Use the same code structure and pass environment values through variables or controlled configuration sources.

## 3. Promotion Flow from Development to Production

A common flow has three primary environments:

- **Development:** rapid verification of configurations, integrations, and functionality during development.
- **Staging:** verification close to production conditions, including integration, performance, security, and operational testing.
- **Production:** environment serving real users, with stricter requirements for approvals, security, availability, and recovery.

~~~mermaid
flowchart TD
    A["IaC code commit"] --> B["Build and lock artifacts"]
    B --> C["Code, dependency, and policy checks"]
    C --> D["Deploy development"]
    D --> E["Test and verify"]
    E --> F{"Criteria met?"}
    F -- "No" --> X["Fix code and create new release"]
    X --> A
    F -- "Yes" --> G["Promote same release to staging"]
    G --> H["Integration / security / operational tests"]
    H --> I{"Criteria met?"}
    I -- "No" --> X
    I -- "Yes" --> J["Production approval"]
    J --> K["Promote same release to production"]
    K --> L["Health check and monitoring"]
~~~

The workflow must clearly define promotion criteria. For example, staging must complete integration tests, policy scans, and backup checks before a release is permitted into production. If a step fails, the team fixes the code or inputs and creates a new version; do not quietly patch an already approved artifact directly.

Promotion does not have to deploy immediately after the previous environment completes. Production may wait for a maintenance window, approval from an accountable person, or other operational conditions. The release preserves its identity while waiting.

## 4. Identifying a Release

To advance the same version across environments, teams need an unambiguous way to identify it.

A release manifest can record:

~~~yaml
release:
  name: web-platform
  version: "3.2.0"
  source_commit: "4d7c9a2f8b1e6c0a5d3f9e7b2c1a8d6e4f0b1234"

toolchain:
  terraform: "1.9.8"
  provider_lock_file: ".terraform.lock.hcl"

artifacts:
  application_image: "registry.example.invalid/web@sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
  infrastructure_module_release: "network-2.4.1"

validation:
  unit_tests: "passed"
  policy_checks: "passed"
  staging_integration: "passed"
~~~

This is an illustrative example of release metadata, not a mandatory schema for any specific tool. The manifest should be stored alongside the artifact or release metadata management system so pipelines can verify the release before each promotion.

A release ID is meaningful only when tied to immutable content. If a release manifest lists a mutable image tag or a module pointing to a mutable Git branch, the version name alone is insufficient to prove what is being deployed matches what was tested.

Information that should be recorded:

- Full commit of the IaC code.
- Artifact digest or checksum.
- Module and provider versions.
- Test and policy results.
- Person or pipeline that created the release.
- Environments that have received the release.
- Promotion and approval timestamps.
- Change summaries and links to each environment's corresponding plan.

## 5. Using the Same Code with Per-Environment Inputs

The same module can create infrastructure for multiple environments by accepting different variables. Code describes how resources are created; environment configuration supplies concrete values.

Terraform example:

~~~hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "application_image_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

module "application" {
  source = "../../modules/application"

  environment   = var.environment
  instance_type = var.instance_type
  image_id      = var.application_image_id
  subnet_ids    = var.subnet_ids
}
~~~

Development can use smaller machines, fewer replicas, and subnets in the development account. Production can use larger machines, more replicas, and subnets belonging to the production account. The same module and same commit are used in both places.

Environment values can live in separate variable files, configuration management systems, or controlled data sources:

~~~text
environments/
  development/
    terraform.tfvars
  staging/
    terraform.tfvars
  production/
    terraform.tfvars
modules/
  application/
    main.tf
    variables.tf
    outputs.tf
~~~

Example development variable file:

~~~hcl
environment            = "development"
instance_type          = "small"
application_image_id   = "image-approved-3.2.0"
subnet_ids             = ["subnet-dev-a", "subnet-dev-b"]
~~~

Example production variable file:

~~~hcl
environment            = "production"
instance_type          = "large"
application_image_id   = "image-approved-3.2.0"
subnet_ids             = ["subnet-prod-a", "subnet-prod-b"]
~~~

The image remains the same across both environments; scale and networking change via separate configurations. In practice, values such as subnet IDs must come from the right account and region. Do not copy a resource ID from development to production if that resource does not exist in the target environment.

Avoid creating excessive conditional branches keyed on environment names inside modules. If a module has many expressions like "if development do A, if production do B," the interface may be mixing inappropriate responsibilities or policies. Pass meaningful values and keep environment rules at the orchestration layer.

## 6. Separating State and Access Permissions Between Environments

Sharing code does not mean environments should share state. Each environment usually has its own state to isolate resource lifecycles and access permissions.

Example:

| Environment | Backend/State | Deployment Permissions |
|---|---|---|
| Development | Development state | Development team or development pipeline |
| Staging | Staging state | Staging pipeline and designated reviewers |
| Production | Production state | Production pipeline with restricted permissions and approvals |

Separating state prevents a development run from accidentally modifying production resources. It also limits state read permissions, since state can contain sensitive information.

Principles to apply:

- Use separate backends or keys for each environment.
- Enable encryption and control state read/write permissions.
- Use state locking if the backend supports it.
- Enable versioning or backups for state recovery.
- Grant pipeline permissions only for the right environment.
- Avoid giving development pipelines write access to production state.
- Verify workspace, backend, and account before plan or apply.

Terraform CLI workspaces can help manage multiple states with the same configuration, but do not assume they are a strong security boundary. If production needs separate access permissions, backends, cloud accounts, or operational policies, consider separate root modules/backends/accounts. The isolation level should fit the risk and organizational requirements.

## 7. Generating Separate Plans per Environment

Even though the same commit is promoted, plans must be generated per environment. Desired state and actual state differ across development, staging, and production; input variables, backends, accounts, quotas, and existing resources also differ.

Therefore, do not generate a saved plan in development and apply it verbatim to production. A plan is computed from a specific environment's state and inputs, can contain sensitive actions or data, and becomes stale when state changes.

A better workflow:

1. Select the same approved commit or release ID.
2. Select the target environment's backend, workspace, and cloud identity.
3. Load that environment's variable file and secret references.
4. Initialize tooling with the release's locked versions and lock file.
5. Generate a new plan from the target environment's state and actual state.
6. Inspect resources to create, update, replace, or destroy.
7. Review and approve according to risk level.
8. Apply the exact approved plan under appropriate conditions.
9. Verify results and store deployment metadata.

Example commands for an environment:

~~~bash
terraform init -lockfile=readonly
terraform plan -var-file="environments/staging/terraform.tfvars" -out=staging.tfplan
terraform show staging.tfplan
terraform apply staging.tfplan
~~~

The production pipeline follows the same cycle with the production backend, identity, and variable file. Protect saved plans since they can contain sensitive data; do not publish plans in public artifacts or share them more broadly than needed.

If state or inputs change after a plan is created, the tool may reject apply because the plan is stale. When that occurs, generate a new plan, re-review it, and apply per workflow.

## 8. Testing and Promotion Gates

A preceding environment should only be considered passed once appropriate checks have completed. Syntax checks passing alone do not prove the configuration operates properly.

Promotion gates can be layered:

| Gate | Development | Staging | Production |
|---|---|---|---|
| Format/validate | Mandatory | Mandatory | Mandatory |
| Dependencies and locks | Checked | Re-verified | Re-verified |
| Unit/module tests | Mandatory | Use release results | Use release results |
| Policy/security scans | Mandatory | Mandatory | Mandatory |
| Integration tests | Basic checks | Full business-flow coverage | Post-deployment smoke tests |
| Plan review | By risk level | Mandatory for significant changes | Review and approval per policy |
| Backup/restore readiness | Per scope | Rehearsed or verified | Confirmed before critical data changes |
| Monitoring/rollback | Basic verification | Procedure rehearsal | Monitoring and operational on-call |

Promotion criteria must be defined in advance to avoid ad-hoc decisions per release. For example, staging passes only when all critical integration tests succeed, policies have no critical errors, and application metrics remain within defined thresholds.

If staging uncovers a bug, the team fixes the source code or configuration, creates a new release, and restarts the verification cycle. Do not directly edit a resource in staging and treat that as the content to be promoted, unless the change is recorded back into code and becomes a traceable release.

## 9. Managing Secrets per Environment

Each environment may require its own credentials, tokens, certificates, and keys. Production secrets should not be copied to development or staging merely to make configurations look identical.

Keep the same secret referencing pattern while using separate values and permissions per environment. For instance, an application module receives a secret reference or secret name; development points to the dev secret, and production points to the prod secret.

Principles:

- Use a secret manager or short-lived credential issuance mechanism.
- Separate secrets by environment and restrict which identities can read them.
- Do not commit secret values to Git or `.tfvars` files.
- Do not print secrets to logs, outputs, or plan reviews.
- Maintain credential rotation and revocation workflows.
- Check pipeline permissions to ensure deployment only targets the intended environment.
- Account for sensitive data in state and saved plans.

The same code version can be deployed across every environment without containing the same secret. Reproducibility comes from controlled secret provisioning, not from storing fixed plaintext values in code.

## 10. Handling Configuration Differences and Avoiding Drift Between Environments

Environments can differ intentionally. For example, production has more replicas than development; staging uses synthetic data; production enables long-term backups. These differences must be explicitly declared and have owners.

Drift occurs when actual resources differ from the accepted configuration. If someone edits a production network rule directly, the next plan can detect the discrepancy. The team must determine whether the change was a valid emergency action or an out-of-process edit.

To reduce drift:

- Limit manual edits outside the IaC workflow.
- Record and review all configuration changes.
- Run drift checks on schedule or before promotion.
- Bring emergency changes back into source code once stabilized.
- Do not keep a separate long-lived code branch per environment without clear justification.
- Compare structure and policies across environments while permitting approved differences.

A solid promotion setup lets teams advance the same release across environments and change only intentional inputs. If production requires an exception, the exception must be expressed via configuration, policy, or a traceable decision.

## 11. Rollback and Restoring a Previous Version

When a new release causes an error, teams may need to return to a prior configuration or artifact version. This must be prepared before deployment.

Rollback may involve:

- Switching the application back to a previous image digest.
- Reverting IaC code to a known commit.
- Using compatible, tested module/provider versions.
- Generating a new plan in the environment requiring rollback.
- Reviewing replace or delete actions before applying.
- Shifting traffic back to the previous resource group if the deployment strategy supports it.
- Restoring data from backups when needed and once data-loss scope is clear.

Do not assume that re-running an old commit automatically restores the entire system. Infrastructure may have changed, state may have advanced, old resources may have been deleted, and data may have been updated to a new schema.

### Data compatibility during promotion

Database migrations are especially critical. If a new version changes the schema in a way the old version cannot understand, rolling back the application may no longer be safe.

One way to reduce risk is the expand-and-contract strategy:

1. Add the new schema in a way still compatible with the current application version.
2. Deploy application code able to work with both old and new structures.
3. Migrate data and verify results.
4. Remove the old structure only after no version needs it anymore.

Maintain separate backups and restore testing. Rolling back a binary cannot replace data recovery if a migration caused irreversible changes.

## 12. End-to-End Example: Promoting a Web Release Across Three Environments

Suppose a team releases web service version 3.2.0. IaC code, modules, and image are locked under a release ID.

### Development

1. Pipeline checks out the selected commit.
2. Installs Terraform and providers at the versions specified in the release.
3. Uses development's backend and cloud identity.
4. Generates a plan from development variables.
5. Reviews changes and applies.
6. Runs smoke tests and basic integration tests.
7. Records release ID, commit, image digest, and results.

### Staging

1. Pipeline fetches the exact release ID that passed development.
2. Uses the same IaC code, modules, providers, and image digest.
3. Uses staging's backend, cloud account, network, and secrets.
4. Generates a new plan from staging state.
5. Reviews plan and applies once approved.
6. Runs integration, security, performance, and operational tests.
7. Confirms staging gates passed.

### Production

1. Pipeline fetches the exact release ID that passed staging.
2. Uses the same code, modules, providers, and image digest.
3. Selects production backend and cloud identity.
4. Loads production variables, secret references, and policies.
5. Generates a new production plan.
6. Reviews replace/destroy actions, permission changes, and data impacts.
7. Accountable person approves.
8. Applies using the chosen rollout strategy.
9. Monitors health checks, logs, metrics, and business signals.
10. Records release ID along with promotion outcome.

In this example, release identity stays intact: commit, modules, providers, and image digest do not change across environments. State, plans, input variables, secrets, and cloud identities are selected separately for each target environment.

## 13. Common Misconceptions

**"Same version means using the same variable file."** Each environment has different resources, permissions, and scale. Keep code and artifacts the same, while providing environment inputs separately.

**"A development plan can be reused for production."** Plans are tied to specific state and inputs. Production needs a new plan from production state and separate review.

**"Rebuilding the image in each environment is still promoting the same version."** If a build produces a different digest, the artifact changed. Build once, test, and promote the same immutable artifact.

**"Just naming the release is enough."** A release ID must tie to commits, dependencies, artifact digests, and test evidence.

**"Separating tfvars files is enough to isolate environments."** You must also separate state, cloud permissions, backends, secrets, and appropriate security boundaries.

**"Production must match staging in every value."** Staging should match in critical behavior and architecture, yet can use separate scale, data, and secrets.

**"Rollback is just checking out an old commit."** Consider state, replaced resources, data, and cross-version compatibility.

**"Drift can be ignored if the application still runs."** Drift can undermine security controls, costs, or reproducibility. Record and address it through process.

## 14. Pre-Promotion Checklist

Before advancing a release to the next environment, verify:

- Is the release ID tied to an immutable commit and artifact digest?
- Are CLI, provider, module, and dependency versions locked?
- Does the target environment use the right backend/state and cloud identity?
- Are the variable file or configuration sources specific to the right environment?
- Do secret references point to environment-specific secrets with proper permissions?
- Has a new plan been generated from the target environment's current state?
- Will any resources be replaced or deleted unexpectedly?
- Have policies, security scans, and test gates passed?
- Are backups, quotas, capacity, and rollback plans ready?
- Has an accountable person reviewed and approved?
- After apply, do health checks and business signals pass?
- Has promotion metadata been saved for traceability?

Promoting the same configuration version across environments narrows the gap between what was tested and what is deployed. Identify releases with commits and immutable artifacts, supply per-environment inputs, isolate state and access permissions, generate new plans in the target environment, and enforce appropriate verification gates. When every step is traceable, teams can promote consistently and recover under control.
