# Avoiding Inferring All Security Policies Solely from terraform.workspace

## 1. What does terraform.workspace tell you?

Terraform provides the `terraform.workspace` expression to read the name of the current workspace. With CLI workspaces, this value is typically `default` or the workspace name an operator selected using `terraform workspace select`.

Example:

```hcl
locals {
  environment_label = terraform.workspace
  resource_prefix   = "catalog-${terraform.workspace}"
}
```

This value is useful for labeling, naming resources, or choosing certain configuration parameters per workspace. However, it only reflects the workspace name Terraform is currently using. It does not authenticate the caller's identity, prove which cloud account is targeted, verify which environment the backend belongs to, or grant and revoke access permissions.

Therefore, `terraform.workspace == "prod"` cannot be treated as a security barrier. If someone has permission to select another workspace, alter input variables, or run Terraform with different credentials, a condition based on workspace name may no longer reflect the actual environment.

## 2. Workspaces are not a security boundary

CLI workspaces allow a single Terraform configuration to use multiple independent states in the same backend. This is convenient for deployments with similar structure, yet workspaces in the same root module typically share:

- HCL code and configuration logic.
- Backend configuration and backend access mechanisms.
- Provider configurations in the root module.
- Terraform/provider constraints and deployment workflows.
- Permissions of users or pipelines able to access the configuration directory and backend.

Workspaces separate state by name, but do not automatically create separate cloud accounts, separate credentials, separate IAM policies, or separate approval permissions. Someone who can access the same configuration and select workspaces can attempt to switch workspaces before running plan/apply.

For example, selecting the `dev` workspace does not automatically force the provider to use the dev AWS account. If the provider is configured with credentials that hold production permissions, a configuration with `dev` selected can still call APIs in the production account.

Thus, workspaces are useful for organizing state and certain parameters, while security must be enforced across identity, cloud permissions, backend, CI/CD, and policy layers.

## 3. Distinguishing workspace, environment, and cloud account

These three concepts are related but not synonymous:

| Concept | Meaning | Examples |
| --- | --- | --- |
| Terraform CLI workspace | A separate state selected within the same configuration/backend | `default`, `dev`, `staging`, `prod` |
| Environment | An operational environment with its own goals, configuration, and workflow | Development, staging, production |
| Cloud account/project/subscription | Resource and permission boundary managed by the cloud provider | AWS account, GCP project, Azure subscription |

A team can name workspaces after environments for readability, but identical names do not create an automatic security binding. Real configuration and permissions are required to ensure the `prod` workspace only deploys to the production cloud account using an authorized identity.

For environments with strict isolation requirements, consider separate root modules, backends/states, and cloud accounts/projects/subscriptions. This helps limit state read access, resource access, and the impact of configuration errors.

## 4. Anti-pattern: using workspace as the sole security condition

A configuration might use the workspace to toggle features on or off:

```hcl
locals {
  is_production = terraform.workspace == "prod"
}

resource "aws_security_group_rule" "debug_ssh" {
  count = local.is_production ? 0 : 1

  type              = "ingress"
  security_group_id = aws_security_group.app.id
  protocol          = "tcp"
  from_port         = 22
  to_port           = 22
  cidr_blocks       = ["10.0.0.0/8"]
}
```

This snippet illustrates a rule dependent on workspace name. It can be useful for per-environment configuration, but it should not be relied upon as a production safeguard. If an operator selects the `dev` workspace while the provider still holds production permissions, the condition above allows creating the debug rule in the production account.

Similarly, do not use workspace as the sole condition to:

- Permit or prohibit deleting critical resources.
- Enable/disable encryption, logging, or network controls.
- Grant administrative privileges or data access permissions.
- Decide whether a plan requires approval.
- Select credentials or broadly privileged secrets.

These policies must be enforced by systems capable of verifying real identity and permissions, not merely a string name in configuration.

## 5. Using workspaces for naming and non-sensitive configuration

Workspaces remain useful for organizational values, provided they are not mistaken for an access-control mechanism.

Resource naming example:

```hcl
variable "project" {
  type    = string
  default = "catalog"
}

locals {
  resource_name = "${var.project}-${terraform.workspace}"
  common_tags = {
    Project     = var.project
    Environment = terraform.workspace
    ManagedBy   = "Terraform"
  }
}
```

`local.resource_name` and `local.common_tags` can standardize names and tags. These values assist resource discovery, cost governance, and observability.

If using workspaces to select parameters such as server size or instance count, publish the configuration table clearly and inspect plans. Never let workspace-derived values silently decide security privileges or target accounts.

## 6. Defining environment explicitly

A variable such as `var.environment` helps the module interface express deployment intent clearly:

```hcl
variable "environment" {
  description = "Deployment environment name"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}
```

This variable can then select appropriate parameters:

```hcl
locals {
  instance_types = {
    dev     = "t3.small"
    staging = "t3.medium"
    prod    = "m6i.large"
  }

  instance_type = local.instance_types[var.environment]
}
```

Explicit variables avoid inferring all behavior implicitly from the workspace. However, validation only checks whether the input belongs to the allowed list. If a user can modify variables, they could still pass `dev` while selecting production credentials.

Therefore, `var.environment` is part of the configuration contract and consistency checks; it is still not independent proof of identity or permissions. CI/CD should supply values from protected environment configurations, and policies must cross-check against the actual account/project.

## 7. Binding environments to cloud identities

An essential security measure is issuing a dedicated deployment identity for each environment. For example:

- The dev pipeline receives an identity permitted only in the dev account/project.
- The staging pipeline receives an identity permitted only in the staging account/project.
- The production pipeline receives a dedicated, least-privilege identity usable only through a protected CI/CD environment.

On AWS, the provider can use role assumption:

```hcl
variable "aws_region" {
  type = string
}

variable "deployment_role_arn" {
  description = "Role ARN provided by the environment pipeline"
  type        = string
}

variable "expected_account_id" {
  description = "AWS account ID authorized for deployment"
  type        = string
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_account_id]

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

`allowed_account_ids` helps the provider verify that the authenticated account matches the declared account. This is a useful guardrail for catching account misconfigurations. Still, if an operator can arbitrarily change `expected_account_id`, `deployment_role_arn`, or credentials, those variables do not form a security boundary on their own.

The real boundary lies in the role's trust policy and IAM policy, pipeline identity issuance, permissions to edit deployment configuration, and controls over who can trigger the production pipeline. A production role must never allow a dev identity to assume it simply by changing an HCL variable.

## 8. Separating accounts, projects, or subscriptions by risk level

For production or systems handling sensitive data, separating cloud accounts/projects/subscriptions usually establishes a stronger boundary than merely creating differently named workspaces.

Benefits of separation:

- IAM and resource policies can be scoped independently per environment.
- Quotas, billing, and audit logs are cleaner and better separated.
- Lower-environment credentials do not need permissions in production.
- Workspace or variable selection mistakes are less likely to cause cross-environment impact.
- Dedicated organization policies or service control policies can be applied.

Example structure:

```text
organization/
  account-dev/
    Terraform state: dev
    Deploy identity: terraform-dev
  account-staging/
    Terraform state: staging
    Deploy identity: terraform-staging
  account-prod/
    Terraform state: production
    Deploy identity: terraform-production
```

This is a logical model, not a mandatory requirement for every system. The degree of separation should reflect data classification, risk, operational overhead, and organizational policy.

## 9. Protecting backends and state independently per environment

State can contain sensitive data, internal addresses, resource attributes, and certain secrets. State read permissions can therefore be equivalent to viewing critical infrastructure details.

Each environment needs appropriate backend access permissions:

- The dev pipeline identity reads/writes only dev state.
- The staging pipeline identity reads/writes only staging state.
- The production identity has dedicated production state permissions protected by approvals and logging.
- Users receive state read access only when required by their role; restrict write and backup download permissions.
- Enable encryption, state locking, and versioning/backups per backend capabilities.

Do not use workspaces as the sole way to restrict who can read state. If multiple workspaces share a backend and backend permissions, anyone with backend access may have broader reach than intended.

For critical environments, use separate backends or storage containers/buckets, separate keys/paths, and separate access roles. Verify backend permissions independently from cloud provider permissions: a pipeline may lack permission to create servers yet still hold permission to read state containing sensitive information.

## 10. Separating deployment configuration and CI/CD permissions

CI/CD should coordinate identities, approvals, and deployment artifacts. A common pattern:

1. Pull requests run static checks and generate a plan using required read permissions.
2. Plan artifacts are bound to a specific commit, environment, workspace, and backend.
3. Reviewers inspect changes; production requires authorized approvers.
4. The apply job runs only after approval and uses a dedicated production identity.
5. The pipeline applies the exact approved saved plan and records audit logs.

For production, use protected environments, branch protection, required reviewers, and workload identity/OIDC where supported by the platform. Do not store long-lived access keys in repositories or share credentials across environments.

Plan permissions and apply permissions can be separated. Plan typically needs read access to providers and state; apply additionally needs permissions to modify resources. Grant least-privilege permissions per stage and per environment.

## 11. Using policy-as-code to inspect plans

Policies should evaluate plan contents and deployment context, for example:

- Does the target account/project/subscription match the approved environment?
- Are public resources permitted?
- Are encryption, logging, and backups enabled per standard?
- Are there destroy/replacement actions on protected resources?
- Are there overly broad IAM permissions or sensitive network changes?
- Do the plan author, commit, and approval satisfy the workflow?

Terraform can export plan JSON for policy engine evaluation:

```bash
terraform show -json tfplan > tfplan.json
```

Tools such as Sentinel or OPA/Conftest can enforce rules aligned with organizational policy. Additionally, cloud organization guardrails like AWS Organizations SCPs, Azure Policy, or Google Cloud Organization Policy can constrain actions at the platform level.

Policies should not check only `terraform.workspace == "prod"`. Cross-check more trustworthy attributes such as account ID, project ID, subscription, resource scope, pipeline identity, and approval status. If plan JSON or artifacts contain sensitive data, restrict read access and avoid printing full contents to public logs.

## 12. Protecting secrets per environment

Do not put secrets directly in HCL, committed `*.tfvars`, or easily logged outputs. Each environment should use its own secret manager and identity:

- Dev secrets are accessible only by dev identities.
- Staging secrets are accessible only by staging identities.
- Production secrets are restricted to production workloads/pipelines and approval-gated workflows.
- Prefer short-lived credentials and workload identity over long-lived access keys.
- Never pass secrets through workspace names or derive them from `terraform.workspace`.

Marking variables/outputs `sensitive` causes Terraform to redact certain values in displayed output, but it does not encrypt state or saved plans. Backends, artifact stores, logs, and user permissions must all be protected separately.

## 13. Constraining security changes with defense in depth

No single HCL condition can replace access controls. A secure design typically combines:

| Layer | Control | Goal |
| --- | --- | --- |
| Source control | Branch protection, code review, CODEOWNERS | Restrict who can modify deployment configuration |
| CI/CD | Protected environment, required approval, separate identity | Restrict who can deploy each environment |
| Cloud IAM | Least-privilege roles/policies, trust policies, short-lived identity | Limit APIs and resources the pipeline can change |
| Account/project | Separate environments and apply organization guardrails | Reduce cross-environment blast radius |
| Backend | Separate state access, locking, encryption, versioning | Protect state and prevent concurrent writes |
| Policy-as-code | Validate plans and target environments | Block non-compliant configurations |
| Runtime controls | Audit logs, monitoring, alerts, and drift detection | Detect out-of-band changes |

These layers complement one another. For instance, branch protection does not replace IAM; IAM does not replace state locking; policy checks do not replace approval from authorized people.

## 14. Distinguishing CLI workspaces from HCP Terraform workspaces

The term "workspace" also appears in HCP Terraform/Terraform Enterprise. Do not assume all workspaces share the same security model.

| Type | Characteristics | Security notes |
| --- | --- | --- |
| CLI workspace | Multiple states in one backend and one working configuration | Does not automatically separate credentials or cloud permissions |
| HCP Terraform workspace | Unit managing runs, variables, state, permissions, and platform settings | Can configure workspace permissions, team access, and run permissions separately; still needs cloud IAM and policies |

HCP Terraform workspaces can provide additional platform-level access control and run governance. Even so, `terraform.workspace` in HCL still only reads the workspace name for that run; do not replace identity, cloud permission, or policy checks with a string comparison.

When using HCP Terraform, configure team permissions, variable sets, run permissions, project/workspace access, and policy enforcement per platform documentation. When using CLI workspaces, design the backend and CI/CD so access to each state is controlled independently.

## 15. Example environment-based deployment architecture

A simple design can use shared reusable modules while separating root modules and pipelines per environment:

```text
live/
  dev/
    main.tf
    backend.tf
    terraform.tfvars
  staging/
    main.tf
    backend.tf
    terraform.tfvars
  prod/
    main.tf
    backend.tf
    terraform.tfvars

modules/
  application/
    main.tf
    variables.tf
    outputs.tf
```

Each root module can declare its own backend and invoke the same shared modules. Dev/staging/prod pipelines use different cloud identities, backend permissions, and approvals. `terraform.workspace` can still be used inside each root module for naming or tagging, while the security boundary comes from accounts, IAM, backend, and CI/CD.

Example module invocation:

```hcl
module "application" {
  source = "../../modules/application"

  environment = "prod"
  name        = "catalog"
}
```

The value `environment = "prod"` conveys configuration intent to the module. The pipeline and cloud identity must still ensure this run actually targets the production account with an appropriate role. If a user changes it to `dev`, IAM and policies must continue preventing that identity from accessing the wrong account.

## 16. Review checklist when workspace-based conditions appear

When a reviewer encounters a `terraform.workspace` expression, ask:

1. Is the workspace value used for naming/tagging or for deciding permissions and security policies?
2. Can an operator freely select a different workspace?
3. Are backend/state permissions separated by environment?
4. Which identity is the provider authenticating with, and which accounts can that identity access?
5. Is the actual account/project/subscription verified independently?
6. Who can modify environment variables, provider configs, and pipeline definitions?
7. Does production have a protected environment and dedicated approval?
8. Do policies check resource scope, account ID, public exposure, encryption, and destroy actions?
9. Are secrets and saved plans protected per environment?
10. Are audit logs present to trace who generated the plan, who approved, and which actor applied?

If the answer to questions about identity, cloud permissions, or backend access is merely "because the workspace is prod," the design lacks sufficient protective layers.

## 17. Common mistakes

| Misconception or mistake | Risk | Remediation |
| --- | --- | --- |
| Treating `terraform.workspace == "prod"` as authorization | Operator can select another workspace while credentials still reach production | Enforce with cloud IAM and CI/CD identity |
| Assuming workspaces separate credentials | CLI workspaces do not provision separate credentials | Use dedicated roles/service identities per environment |
| Sharing a broad-permission backend across all environments | Users with backend access can read or modify multiple states | Separate backends/paths and appropriate access permissions |
| Using the `environment` variable as identity proof | Users who can edit variables can spoof another environment | Cross-check account/project and identity in CI/policies |
| Reviewing plans only by workspace name | Plan may target the wrong account or contain dangerous actions | Verify resource scope, cloud identity, and policies |
| Putting secrets in tfvars or outputs | Secrets may end up in the repository, state, or artifacts | Use a secret manager and protect state/plans |
| Thinking `sensitive` encrypts state | Values may still remain in state and saved plans | Protect backend, artifacts, and read access |
| Confusing CLI workspaces with HCP Terraform workspaces | Applying wrong assumptions about permissions and run controls | Identify the workspace type and configure permissions accordingly |

## 18. Environment security design checklist

- [ ] Clearly distinguish CLI workspaces from HCP Terraform workspaces.
- [ ] Do not use workspace names as the sole authorization mechanism.
- [ ] Distinguish environment labels from actual accounts/projects/subscriptions.
- [ ] Issue separate, least-privilege cloud identities per environment.
- [ ] Trust policies prevent lower-environment identities from assuming production roles.
- [ ] Verify the target account/project/subscription before modifying resources.
- [ ] Separate backend/state permissions and enable locking, encryption, and backup/versioning.
- [ ] Use protected branches, protected environments, and approvals for production.
- [ ] Validate plans with policy-as-code and cloud-level guardrails.
- [ ] Store secrets per environment, preferring short-lived credentials.
- [ ] Protect saved plans, state, logs, and audit artifacts.
- [ ] Record the identities of plan author, approver, and apply actor.
- [ ] Check drift and audit logs after deployment.

## 19. Conclusion

`terraform.workspace` only reports the name of the active workspace. It can assist with naming, tagging, and selecting certain configuration parameters, but it does not authenticate the operator, prove the target cloud account, or grant access permissions. CLI workspaces primarily separate state within the same configuration/backend; they do not establish credential or IAM boundaries.

Use dedicated cloud identities and IAM per environment, separate accounts/projects/subscriptions when isolation is needed, restrict backend/state permissions, protect secrets, and coordinate applies through approval-gated CI/CD. Combine policy-as-code with cloud-level guardrails to verify accounts, resource scope, and security properties. When workspace is treated as just one configuration signal among multiple layers of control, Terraform deployments become safer and easier to audit.
