# Building Rules for Deployment Regions, Encryption, Tags, and Allowed Resources

## Objectives

A Terraform configuration can be syntactically valid and still violate organizational standards: deploying production workloads into an unapproved region, creating storage without encryption enabled, missing owner/cost center tags, or using resource types whose cost and risk exceed limits. These requirements need to be turned into rules that can be checked automatically before changes are applied.

Policy-as-code expresses guardrails as code and enforces them consistently across multiple repositories, modules, or workspaces. Terraform still needs validation and preconditions close to the configuration for early input feedback; organizations can use Sentinel, Open Policy Agent (OPA), Conftest, or CI/CD policy gates to enforce shared standards. For costs, cost estimation and resource type/size rules help reviewers identify expensive changes before apply.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployments. Within the `Policies and Costs` chapter, this lesson focuses on building rules for regions, encryption, tagging, and resource allowlists so every change is checked before deployment.

After completing this lesson, you can:

- Distinguish module-level validation from organization-wide policies.
- Translate deployment region, encryption, tagging, and resource type requirements into testable guardrails.
- Choose where to enforce policies: Terraform configuration, HCP Terraform policy sets, or CI policy gates.
- Read plan JSON and recognize limitations caused by unknown values, provider schemas, and differing resource types.
- Design advisory and mandatory policies along with a time-bound exception process.
- Combine cost estimation, cost thresholds, and review of major changes.
- Test policies using pass, fail, and unknown-data cases.
- Organize policy versioning, rollout, and auditing in CI/CD.

## What Is a Guardrail and Where Should It Live?

A guardrail is a rule that restricts which configurations or changes are permitted for deployment. A good rule has a clear scope, is testable, has an owner, and defines behavior when there is insufficient data to conclude.

Not all rules belong in the same layer:

| Layer | Scope | Example | Role |
|---|---|---|---|
| Variable validation | Module/root module inputs | Region belongs to the module's supported list | Provide input error feedback close to declaration |
| Preconditions/postconditions | Pre/post conditions on resources or data sources | Production must enable encryption before creating resource | Protect invariants tied to specific configurations |
| Module design | Resources created by shared modules | Storage module always configures versioning and encryption | Provide safe defaults, reduce misconfiguration |
| Policy-as-code | Multiple modules/repositories/workspaces | Prohibit regions not approved by the organization | Enforce shared standards at the organizational level |
| Cost gate | Plan or cost estimate data | Require approval if monthly delta exceeds threshold | Incorporate financial impact into deployment decisions |
| Runtime governance | Actual resources after deployment | Monitor tags/encryption/drift outside Terraform | Detect changes and violations after apply |

In-module validation cannot replace organizational policies because a repository can bypass that module or declare resources directly. Conversely, organizational policies should not carry every simple input error that a module can catch early.

## Defining Policies from Organizational Requirements

Before writing Sentinel/OPA, translate natural-language requirements into a rules table. For example:

| Topic | Rule | Scope | Behavior on Violation |
|---|---|---|---|
| Region | Production workloads deploy only to `ap-southeast-1` or `ap-southeast-2` | Production workspaces and all resources in scope | Mandatory |
| Encryption | Storage holding data must enable encryption with an approved key | Encryption-capable storage resources | Mandatory |
| Tag | Resources must have `Owner`, `Environment`, `CostCenter` | Resource types supporting tags | Mandatory; exceptions require justification |
| Resource allowlist | Use only resource types and SKUs in the standard catalog | Managed resources created by Terraform | Mandatory or advisory per rollout phase |
| Public exposure | Do not open public access without an exception | Network/storage/database | Mandatory |
| Cost | Estimated cost increases above threshold require approval | Designated workspaces or environments | Approval gate |

Every policy needs to answer:

1. Who owns and approves changes to the rule?
2. Which environments, accounts, projects, or workspaces does it apply to?
3. Is inspection data taken from HCL, plan JSON, policy input, or cost estimates?
4. If an attribute is unknown or absent from the schema, how is it handled?
5. Is a violation a warning, an apply block, or an approval requirement?
6. Who grants exceptions, how long do they last, and where is the audit trail stored?

Do not write a policy before clearly answering these questions. If the scope is unclear, a policy can mistakenly block valid workloads or let important resources slip through.

## Controlling Deployment Regions

### Module-Level Validation

A module can check the region input so developers receive errors early:

```hcl
variable "deployment_region" {
  description = "Allowed region for this module."
  type        = string

  validation {
    condition = contains(
      ["ap-southeast-1", "ap-southeast-2"],
      var.deployment_region
    )
    error_message = "Only ap-southeast-1 and ap-southeast-2 are supported."
  }
}
```

The root module passes the variable to the provider:

```hcl
provider "aws" {
  region = var.deployment_region
}
```

This validation protects the module's contract. If a repository declares providers/resources outside the module or uses another provider alias, validation cannot control the entire configuration on its own. Therefore, the organization needs a centralized policy to check regions across workspaces and resources in scope.

### Distinguishing Provider Region from Resource Region

Some providers select the region in the provider configuration; some resources have their own region attribute or can reference a provider alias. Do not assume every resource has a `region` field. Policies must understand provider schemas/configurations or use normalized metadata from the pipeline.

Example multi-region configuration:

```hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

resource "aws_s3_bucket" "logs" {
  provider = aws.primary
  bucket   = var.logs_bucket_name
}
```

A policy needs to inspect which provider configuration a resource is attached to. Checking only a single `region` variable in the root module can miss aliases or child modules with different provider mappings.

### Organization-Level Region Rules

With HCP Terraform, a policy set can be attached to the appropriate workspace/project scope to apply the same standard across multiple teams. Sentinel can use configuration and plan data via supported imports; OPA/Conftest can inspect plan JSON or normalized input in CI. Choose the right data to determine provider configurations and resource locations.

Do not write a policy that simply searches for a region string across the entire JSON or source code. That approach can falsely match comments, unused variables, or an unrelated resource. A policy must check values associated with the resources/providers actually being planned.

## Enforcing Encryption

Encryption policies should be tied to data and resource types. For example, storage holding logs or backups needs encryption at rest with an approved key; databases may need encryption both at rest and in transit; object storage may need encryption, versioning, and a public access block.

Example configuration for an S3 bucket and server-side encryption using KMS:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
}

resource "aws_s3_bucket_server_side_encryption_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.logs_kms_key_arn
    }

    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "logs" {
  bucket                  = aws_s3_bucket.logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

This example illustrates AWS provider configuration; check the provider version and service requirements. A policy can require the corresponding encryption resource, allowed algorithms, and a key belonging to the organization's catalog. Do not just check `encrypted = true` generically if providers use different resources/fields.

### Encryption Is More Than a Boolean

A complete encryption policy may need to verify:

- Whether the resource has encryption at rest enabled.
- Whether the algorithm or key type is in the allowed list.
- Whether the key belongs to an approved account/project/region.
- Whether the key policy permits the required workload to use it.
- Whether key rotation and lifecycle meet standards.
- Whether public access and transport encryption are controlled separately.

Encryption at rest does not replace TLS, access control, or key management. Policies should separate those requirements rather than collapsing them into a single condition.

### Detecting Incomplete Encryption Configurations

When inspecting a plan, a resource might not have an encryption attribute in `change.after` because the resource/provider represents encryption via a separate linked resource. For example, S3 encryption can be an independent resource attached to the bucket. The policy must inspect both the related resource and the relationship between them, or check account-level settings if the service applies default encryption.

Do not conclude storage is safe simply because `encrypted = false` is absent. Missing or unknown fields must be handled according to the specific schema, and the policy must have tests proving that case.

## Enforcing Tags (Tags/Labels)

Tags help identify a resource's owner, environment, cost, and purpose. A common tag set:

| Tag | Purpose | Example |
|---|---|---|
| `Owner` | Accountable team or individual | `platform-team` |
| `Environment` | Environment | `dev`, `staging`, `prod` |
| `CostCenter` | Cost allocation code | `CC-042` |
| `Application` | Service using the resource | `orders-api` |
| `ManagedBy` | Management tool | `terraform` |
| `DataClassification` | Data classification level | `internal`, `confidential` |

Do not use tags to store passwords, tokens, personal emails, or sensitive data. Tags are commonly exposed via APIs, billing exports, inventories, and management tools.

### Applying Default Tags via the Provider

The AWS provider supports `default_tags` to add default tags to compatible resources:

```hcl
provider "aws" {
  region = var.deployment_region

  default_tags {
    tags = {
      Environment = var.environment
      Owner       = var.owner
      CostCenter  = var.cost_center
      ManagedBy   = "terraform"
    }
  }
}
```

Default tags reduce repetition in resource blocks but do not guarantee that every resource type supports tags or that every tag value is valid. Some resources/providers have exceptions, tags can be overridden, and modules may use different provider aliases. Centralized policies still need to check taggable resource types.

### Checking Tag Inputs in Modules

```hcl
variable "owner" {
  type = string

  validation {
    condition     = length(trimspace(var.owner)) > 0
    error_message = "owner must not be empty."
  }
}

variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}
```

Validation ensures module inputs have valid values. Policy-as-code can inspect actual tags in the plan to catch resources that did not receive default tags, were overridden, or were created outside standard modules.

## Resource Allowlists and Denylists

A resource allowlist defines which resource types, SKUs, instance classes, or services are permitted. For example, an organization may only allow:

- Managed databases on approved engines.
- Instance classes with appropriate size and performance.
- Storage classes with encryption and lifecycle policies.
- Network resources following a hub-and-spoke architecture.
- Services with appropriate audit logging and backup.

Denylists are typically used to explicitly forbid high-risk resource types or configurations. However, denylists easily miss new types as providers add resources. Allowlists provide better fail-closed behavior, though they require an update process when new resource types are needed.

### Allowlist Scope

| Rule Type | Example | Data to Inspect |
|---|---|---|
| Resource type | Allow only `aws_s3_bucket`, `aws_iam_role`, and select approved types | `resource_changes[].type` and `mode` |
| Instance/SKU | Allow only standardized instance families | `instance_type` or specific SKU attribute |
| Image | Use only images/AMIs from approved publishers | ID, owner, metadata, or data source result |
| Network exposure | Disallow `0.0.0.0/0` ingress on administrative ports | Rules and nested ingress attributes |
| Region | Allow only listed regions | Resolved provider configuration/resource location |
| Encryption key | Use only key ARNs in approved accounts/regions | KMS key references and resource relationships |

Allowlists must account for resource types created by third-party modules, data sources, ephemeral resources, and imported resources. Clearly define whether a policy applies to managed resources, data sources, or both.

## Policy-as-Code with OPA/Conftest

OPA can inspect Terraform plan JSON generated from a saved plan. A common workflow is to create a plan, export JSON with `terraform show -json`, and pass the JSON to the policy engine. Plan JSON can contain sensitive information; store and handle the file as a security artifact.

Example Rego policy illustrating an allowlist for newly created managed resources:

```rego
package terraform.guardrails

allowed_resource_types := {
  "aws_s3_bucket",
  "aws_s3_bucket_versioning",
  "aws_s3_bucket_server_side_encryption_configuration",
  "aws_s3_bucket_public_access_block",
  "aws_iam_role"
}

deny contains msg if {
  some rc in input.resource_changes
  rc.mode == "managed"
  rc.change.actions[_] == "create"
  not allowed_resource_types[rc.type]
  msg := sprintf("Resource type %q is not in the allowlist", [rc.type])
}
```

This policy only illustrates checking newly created resource types. In a real environment, the organization needs to decide how to handle updates, replacements, imports, module addresses, provider sources, and exception resource types. A rigid allowlist can block valid new resources; a review process is needed to update the list.

### Policy Requiring Tags

Example checking `Owner` and `CostCenter` tags for resource types supporting the `tags` attribute:

```rego
package terraform.guardrails

tagged_resource_types := {
  "aws_s3_bucket",
  "aws_instance",
  "aws_iam_role"
}

deny contains msg if {
  some rc in input.resource_changes
  rc.mode == "managed"
  rc.change.actions[_] == "create"
  rc.type in tagged_resource_types
  tags := object.get(rc.change.after, "tags", {})
  not object.get(tags, "Owner", "")
  msg := sprintf("%s is missing the Owner tag", [rc.address])
}

deny contains msg if {
  some rc in input.resource_changes
  rc.mode == "managed"
  rc.change.actions[_] == "create"
  rc.type in tagged_resource_types
  tags := object.get(rc.change.after, "tags", {})
  not object.get(tags, "CostCenter", "")
  msg := sprintf("%s is missing the CostCenter tag", [rc.address])
}
```

This is illustrative Rego v1; verify syntax against your running OPA version and actual plan JSON schema. Policies should be extended to update/replace as required. For resources with unknown tags in the plan, `after` may not provide values yet; clearly decide between fail-closed, requiring review, or permitting a controlled exception.

### Unknown Values and Safe Handling

A Terraform plan may contain attributes that remain unknown until apply. Plan JSON provides `after_unknown` information to represent undetermined fields. Never treat an unknown value as valid or pass by default.

For each policy:

- If a critical attribute must be known before apply, fail closed or require additional approval.
- If a value is only generated by the provider after apply, verify it using an appropriate postcondition/runtime policy.
- If a resource type does not have that attribute, use a schema-aware exception instead of skipping all resources.
- If the policy lacks sufficient data to conclude, return an `indeterminate`/review status per engine capability rather than faking a pass result.

Policy engines should be tested with plans containing known, unknown, null, missing fields, and nested objects. These are the cases that commonly cause simply written policies to misbehave.

## Sentinel in HCP Terraform and Terraform Enterprise

Sentinel is a policy-as-code framework that can be integrated into the run workflow of HCP Terraform/Terraform Enterprise. Policies can use data from plans, configurations, and run context via supported imports such as `tfplan/v2`, `tfconfig/v2`, and `tfrun`.

A policy set can be applied to multiple workspaces at organization/project/workspace scope depending on configuration and service tier entitlements. This helps platform teams maintain consistent region, encryption, tag, and resource type standards without duplicating logic across every repository.

Enforcement levels typically include:

- **Advisory:** reports violations so teams are aware; depending on configuration, the run may continue.
- **Soft-mandatory:** blocks by default but provides an override mechanism for authorized users.
- **Hard-mandatory:** does not allow normal overrides; the configuration or policy must be fixed through the governance process.

Enforcement level names and override capabilities depend on the platform/version. Do not rely solely on names in internal docs; verify the policies configured in your organization and check who holds override permissions.

Sentinel policies can inspect resource actions, post-plan attributes, provider configurations, and run metadata. Choose the right imports and data structures; do not assume `tfplan/v2` always contains complete values for every provider attribute.

## Controlling Costs with Cost Estimation

Region, encryption, and tag policies reduce operational risk; cost policies help catch changes that increase spend before apply. Cost estimation can provide an estimated monthly cost or expected delta based on resources in the plan and supported pricing data.

An estimate is not an actual bill. Actual costs also depend on runtime duration, traffic, I/O, data transfer, storage growth, discounts, reserved capacity, licenses, regional pricing, and how services are used. Unsupported resources or attributes may not appear fully in the estimate.

### Types of Cost Thresholds

| Threshold | Meaning | Handling |
|---|---|---|
| Absolute monthly estimate | Total estimated cost after the change exceeds the environment limit | Require reviewer/owner confirmation |
| Monthly delta | Additional cost compared to the previous state | Mandatory approval when threshold is exceeded |
| Resource-level limit | A resource type/SKU has higher cost than standard | Prohibit or require an exception |
| Environment budget | Total budget allocated to the workspace/project | Block deployment or escalate per policy |
| Cost anomaly | Estimate increases abnormally compared to history | Require root-cause analysis |

Reference policy examples:

- Development: estimated cost increase above 200 USD/month requires team owner approval.
- Staging: do not create GPU resources or large database tiers without an exception.
- Production: any change increasing cost by more than 1,000 USD/month requires finance/platform approval.
- Resources without a reliable estimate must be flagged for manual review.

These numbers are examples only. Each organization must choose thresholds based on its budget, currency, chargeback model, and risk tolerance.

### Cost Estimation and Budgets Are Not the Same

Cost estimation forecasts the impact of a plan. Budgets/actual costs track real spending in an account or billing system. A plan with a low estimate can still incur high costs if workload scale, traffic, or storage accumulation grows.

Combine the layers:

1. Plan cost estimation to detect changes before apply.
2. Policies restricting disallowed resource types/SKUs and sizes.
3. Account/project budget alerts to monitor actual spend.
4. `CostCenter`, `Application`, and `Environment` tags for cost allocation.
5. Periodic reviews and anomaly detection after deployment.

### When Estimate Data Is Missing

If cost estimation does not support a resource or lacks inputs, do not treat a 0 estimate as zero cost. Mark the resource as unestimated and require the owner to evaluate it using a pricing calculator or appropriate billing data. For major changes, document assumptions and estimate scope so reviewers understand the limitations.

## Combining Policy and Cost Gates in a Pipeline

A pipeline can be organized as follows:

```text
Pull request
    |
    v
terraform fmt / validate / module tests
    |
    v
terraform plan (trusted context)
    |
    +------> Policy-as-code
    |          - allowed regions
    |          - encryption
    |          - required tags
    |          - resource allowlist
    |
    +------> Cost estimation
               - monthly estimate
               - cost delta
               - unsupported resources
    |
    v
Advisory / mandatory / approval decision
    |
    v
Human review and apply
    |
    v
Post-deploy compliance and cost monitoring
```

Untrusted PRs should not be given production credentials or state read permissions just to generate a plan. Generate plans in a trusted context within the organization's security boundary, or use a sandbox containing no production data. Plan JSON and cost artifacts may contain sensitive metadata; protect them as internal artifacts.

### Essential Control Gates

- Static validation catches basic configuration errors.
- Policy gate checks organizational standards.
- Cost gate requires review when estimates exceed thresholds.
- Approvals are tied to a specific commit, plan, and workspace.
- Apply uses only the approved plan and still-valid state.
- Runtime compliance checks for drift or violations appearing after apply.

Do not allow the same workflow to evaluate policies, grant its own exceptions, and apply to production without separation of duties if the organization requires independent approval.

## Advisory, Mandatory, and Exception Governance

Not every policy should start in blocking mode. When an organization lacks a complete inventory, it can deploy in advisory mode to measure violation rates and identify valid exemptions. After standardizing data and testing the policy, promote critical rules to mandatory on a schedule.

| Phase | Approach | Purpose |
|---|---|---|
| Discover | Run advisory, collect violations | Understand current state and legacy resources |
| Normalize | Add tags, modules, provider defaults, and owners | Standardize data so policies can evaluate cleanly |
| Pilot | Mandatory on a pilot group of workspaces | Validate impact and exception workflow |
| Enforce | Mandatory per environment/scope | Ensure rules are enforced |
| Review | Evaluate false positives, exceptions, and policy versions | Maintain accuracy and relevance |

### Controlled Exceptions

Some workloads may need a special region, public endpoint, new resource type, or migration period before meeting encryption standards. An exception needs:

- Specific resource address or workspace scope.
- Policy being exempted and business justification.
- Assessed risk along with compensating controls.
- Accountable owner and approver.
- Linked ticket/record.
- Start time and expiration date.
- Closing criteria and post-expiry verification method.

Do not create an organization-wide exception when only one resource needs exemption. Do not use a `skip_policy = true` variable controlled by the PR itself to bypass guardrails. Exceptions must be issued from a trusted source and have an audit trail.

## Testing Policies

Policies are code and need testing before mandatory enforcement. A test suite should include:

| Case | Expected Result |
|---|---|
| Region within allowlist | Pass |
| Region outside allowlist | Deny or approval per policy |
| Resource with encryption and valid key | Pass |
| Resource missing encryption | Deny |
| Resource with complete Owner/CostCenter tags | Pass |
| Resource missing required tags | Deny |
| Resource type in allowlist | Pass |
| Unapproved resource type | Deny or review |
| Plan with unknown in critical attribute | Fail closed or indeterminate by design |
| Resource type not supporting tags/encryption | Apply schema-defined exception |
| Replaced or imported resource | Checked per policy-defined action/mode |
| Cost estimate above threshold | Require approval or deny per policy |
| Cost estimate missing data | Manual review, do not treat as zero cost |

With OPA, use Rego test files and sanitized plan JSON fixtures. With Sentinel, use the test suite compatible with the framework's imports and mock data. Never place real secrets or raw production state into policy fixtures.

### Testing False Positives and False Negatives

- False positive: policy blocks a valid resource due to a missing schema exception or misreading a provider alias.
- False negative: policy skips a resource because a field is unknown, the resource type is not in the check list, or it checks only the create action while ignoring update/replace.

Review both categories before switching to mandatory. Track policy failures by workspace, resource type, policy version, and exception reason to detect rules that are no longer appropriate.

## Managing Policies as an Internal Product

Policies need versioning and a release process similar to Terraform modules:

- Store policy sources in a protected repository.
- Pin policy bundle or policy set versions when possible.
- Require changes to be reviewed by platform/security owners.
- Maintain test fixtures and expected results for each policy.
- Release in advisory mode before enforcing if impact is broad.
- Record policy version in run metadata/audit logs.
- Have a policy version rollback procedure if severe false positives occur.
- Publish how to request an exception and who to contact.

Do not modify mandatory policies directly without notice and impact assessment. A broken policy can block multiple teams at once or let a dangerous change slip through.

## Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Out-of-list region still planned | Only validated one variable or missed provider alias | Inspect provider configuration and resource mapping in plan/config |
| Encryption policy misses unencrypted bucket | Encryption is declared as a linked resource or default account setting | Check relationships and appropriate resource schema |
| Tag is in provider defaults but policy reports missing | Resource type does not support tags, uses a different provider alias, or tag was overridden | Check schema, provider mapping, and planned tags; add a justified exception |
| Policy blocks legacy resources | Allowlist checks only create or lacks migration exception | Classify create/update/delete/replace and run advisory/pilot |
| Unknown value treated as pass | Policy checks only known values, ignoring `after_unknown` | Add indeterminate/fail-closed handling for critical attributes |
| OPA policy reads wrong field | Plan JSON schema or nested attribute differs from expectation | Use fixtures matching Terraform/provider version and test each resource type |
| Cost estimate is 0 for a paid resource | Unsupported resource or missing pricing data | Mark unsupported and require a manual estimate |
| Actual costs exceed estimate | Traffic, data transfer, runtime, or storage growth differs from assumptions | Combine billing budgets, anomaly detection, and usage reviews |
| Exceptions exist indefinitely | No expiry/owner or policy does not check ticket | Enforce owner, approval, expiry, and periodic reviews |
| Advisory policy mistaken for a gate | Reviewers do not distinguish warnings from mandatory checks | Clearly state enforcement mode in reports and pipeline status |
| Policy change breaks many runs | No rollout/pilot or version pinning | Release in cohorts, notify beforehand, and maintain policy rollback |

## Policy and Cost Review Checklist

- [ ] Every policy has a clear owner, purpose, and workspace/resource scope.
- [ ] Regions are verified against actual provider configurations/resources, including aliases.
- [ ] Encryption is checked against resource schemas and specific key requirements.
- [ ] Required tags have valid names, formats, owners, and values.
- [ ] Resource allowlists/denylists clearly specify create, update, replace, import, and data sources.
- [ ] Unknown values and attributes absent from schemas are handled explicitly.
- [ ] Policy tests cover pass, fail, unknown, null, and exceptions.
- [ ] Enforcement mode is advisory, soft-mandatory, or hard-mandatory as intended.
- [ ] Exceptions have narrow scope, owner, approval, ticket, and expiry.
- [ ] Cost estimation is understood as a forecast, not an invoice or budget actual.
- [ ] Resources without estimates are flagged for manual review.
- [ ] Cost thresholds distinguish total cost, monthly delta, and resource-level limits.
- [ ] CI artifacts/plan JSON are protected and tied to the exact commit/run.
- [ ] Policy versions are reviewed, tested, rolled out, and audited.
- [ ] Runtime compliance/billing monitoring exists after apply.

## Self-Check Exercises

1. How does variable validation differ from policy-as-code in scope and enforceability?
2. Why might checking a single `region` variable miss a provider alias?
3. What attributes beyond a boolean might an encryption policy need to inspect?
4. Why does `default_tags` not guarantee every resource has complete tags?
5. How does an allowlist differ from a denylist in handling new resource types?
6. How does `after_unknown` in Terraform plan JSON affect policy decisions?
7. How do advisory and mandatory enforcement differ?
8. Why can cost estimation not replace budget monitoring and billing actuals?
9. What information does a policy exception need for auditing?
10. What cases must be tested before promoting a policy from advisory to mandatory?

You have completed this lesson when you can translate security/cost requirements into testable rules, select the right data from HCL or plans, handle unknowns/exceptions intentionally, and explain why a change is passed, warned, sent for approval, or blocked.

In Terraform, module validation helps developers fix inputs early; policy-as-code helps organizations apply consistent region, encryption, tagging, and resource allowlist standards; and cost estimation helps review financial impact before apply. Test policies against realistic plans, handle unknowns according to risk, roll out advisory before enforcing broadly, and manage time-bound exceptions. Combine pre-apply guardrails with post-deployment billing/compliance monitoring to maintain control across the entire infrastructure lifecycle.

## References

- [HCP Terraform: Policy enforcement](https://developer.hashicorp.com/terraform/cloud-docs/policy-enforcement)
- [Sentinel: Terraform imports](https://developer.hashicorp.com/sentinel/docs/terraform)
- [Terraform: JSON output format](https://developer.hashicorp.com/terraform/internals/json-format)
- [Open Policy Agent: Policy language](https://www.openpolicyagent.org/docs/latest/policy-language/)
- [HCP Terraform: Cost estimation](https://developer.hashicorp.com/terraform/cloud-docs/cost-estimation)
