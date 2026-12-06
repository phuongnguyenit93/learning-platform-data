# Distinguishing Configuration Checks from Mandatory Organizational Policies

Terraform provides multiple mechanisms to check configurations and deployment results, but not every mechanism has the authority to prevent a change from entering production. `terraform validate`, variable validation, preconditions, postconditions, `check` blocks, and `terraform test` primarily verify the correctness of a configuration or module. Mandatory organizational policies are managed in a separate governance layer that can be applied consistently across multiple workspaces and deployment teams.

This distinction is important in the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module. A module can validate that its own input variables are valid, but the organization still needs a shared policy to prohibit opening administrative ports to the Internet, require encryption, restrict regions, or prevent the deletion of protected resources. This lesson explains the scope, evaluation timing, and enforcement level of each mechanism, and presents how to introduce policy-as-code into HCP Terraform, Terraform Enterprise, and CI/CD.

## Objectives

After this lesson, learners can:

- Distinguish syntax checks, configuration checks, module testing, and policy governance.
- Explain the role and limitations of `terraform validate`, variable validation, preconditions, postconditions, and `check` blocks.
- Distinguish warnings from `check` blocks from blocking errors from custom conditions.
- Describe policy-as-code and the role of Sentinel or Open Policy Agent (OPA).
- Understand where policies are evaluated in the plan/apply lifecycle.
- Distinguish advisory, soft-mandatory, and hard-mandatory enforcement levels.
- Design policies for security, architecture, tagging, and cost.
- Manage time-bound exceptions, approvers, and audit trails.
- Combine in-module checks with centralized organizational policies.
- Structure pipelines so that production policy gates cannot be arbitrarily bypassed.

## 1. Four Different Layers of Control

A Terraform workflow can have multiple layers of control. Each layer answers a different question:

| Layer | Question | Example Mechanisms | Scope |
| --- | --- | --- | --- |
| Structure and semantics | Is the HCL valid and are references correct? | `terraform fmt`, `terraform init`, `terraform validate` | Configuration currently being run |
| In-configuration conditions | Do inputs or resource results meet invariants? | Variable validation, precondition, postcondition, `check` | Specific module/resource/data source |
| Testing | Does the module behave correctly for selected cases? | `terraform test`, mock provider, integration test | Project test suite |
| Organizational policy | Does this change comply with mandatory shared rules? | Sentinel, OPA policy, policy set, CI policy gate | Multiple workspaces/projects or the entire organization |

These layers complement one another. `terraform validate` cannot prove that a configuration complies with enterprise security regulations. Likewise, a policy set does not replace a test suite that verifies internal module logic.

## 2. Checking Configuration with terraform validate

`terraform validate` checks the validity of a Terraform configuration within an initialized working directory. It detects issues such as:

- Invalid HCL syntax.
- Attributes or blocks not supported by the provider schema.
- Incorrect data types or invalid expressions.
- References to nonexistent resource names, variables, or outputs.
- Certain module structure and configuration errors.

Example:

```bash
terraform init -backend=false
terraform validate
```

`-backend=false` can be useful when you only need to initialize providers/modules to check the configuration without connecting to a real backend. Specific usage depends on the project structure and providers.

`terraform validate` does not:

- Read and verify all actual infrastructure values from cloud APIs.
- Guarantee that credentials have permission to create resources.
- Fully evaluate the impact of a specific plan on the current state.
- Replace organizational policies such as mandating encryption or prohibiting public ingress.
- Prevent another pipeline from skipping the validate step if the workflow lacks external enforcement.

Therefore, validate is a necessary configuration check step, but not a policy gate.

## 3. Variable Validation: Checking Input Value Domains

Variable validation determines whether an input variable's value falls within the domain accepted by the module.

```hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment must be development, staging, or production."
  }
}

variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count must be between 1 and 10."
  }
}
```

When an input fails the condition, Terraform reports an error and stops the corresponding operation. This mechanism is well suited to protecting a module's contract, for example:

- Accepting only supported environments.
- Limiting the number of instances.
- Checking CIDR format.
- Requiring a non-empty string or list.

However, variable validation resides inside the module's configuration. The module author can modify or delete it. If the organization requires all workloads to use approved regions, a policy in the governance layer is needed so it applies independently of individual modules.

## 4. Preconditions and Postconditions: Checking Assumptions and Results

A precondition verifies an assumption before Terraform performs the associated operation. A postcondition verifies attributes after the provider reads or creates a resource/data source.

Precondition example:

```hcl
resource "terraform_data" "deployment_guard" {
  input = var.region

  lifecycle {
    precondition {
      condition     = contains(["ap-southeast-1", "ap-northeast-1"], var.region)
      error_message = "This module only deploys into configured regions."
    }
  }
}
```

Postcondition example:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = [var.expected_ami_owner]

  filter {
    name   = "name"
    values = ["al2023-ami-*"]
  }

  lifecycle {
    postcondition {
      condition     = self.owner_id == var.expected_ami_owner
      error_message = "The read AMI must belong to an approved owner."
    }
  }
}
```

These custom conditions raise an error when the condition is not met and can prevent downstream dependencies from continuing. They are useful for protecting module contracts and invariants.

The limitation remains configuration scope: another resource or another module might not declare the same condition. An organizational policy can inspect the entire plan to apply the same requirement across every resource in its managed scope.

## 5. The check Block: Advisory Warning Checks

The `check` block is used to verify broader assumptions. A check can contain `assert` blocks:

```hcl
data "aws_region" "current" {}

check "deployment_region" {
  assert {
    condition     = data.aws_region.current.name == var.expected_region
    error_message = "Provider is using a different region than expected."
  }
}
```

When an assertion in a `check` block fails, Terraform emits a warning and can still continue with other operations. Therefore, `check` is suitable for warnings or monitoring assumptions, not as a mandatory blocking mechanism.

If a regulation states "this resource must not be deployed when encryption is disabled," you should not rely solely on a check warning. Use a blocking custom condition in the configuration if it is a module contract, and also use an organizational policy gate if the rule must apply across multiple modules.

## 6. terraform test: Verifying Module Behavior

The Terraform test framework lets you test configurations using `.tftest.hcl` or `.tftest.json` test files. Tests can verify that:

- Valid inputs produce the expected plan.
- Invalid inputs are rejected by validation.
- Preconditions or postconditions fail in the right cases.
- The module returns the expected outputs.
- Edge cases and logic branches behave as designed.

Negative test example:

```hcl
run "reject_unknown_environment" {
  command = plan

  variables {
    environment    = "prodution"
    instance_count = 2
  }

  expect_failures = [var.environment]
}
```

A test suite proves that a module behaves correctly for the scenarios covered by tests. It does not by itself create enforcement across all workspaces in an organization. A pipeline could skip `terraform test` if there is no branch protection or mandatory CI gate.

## 7. What Is an Organizational Policy?

An organizational policy is a rule managed at the platform/governance level and applied across multiple teams or workspaces. Policies typically reflect security, architecture, operational, legal, or financial standards that every workload must follow.

Examples:

- Deploy only into approved cloud regions.
- Do not create storage or databases if encryption is not enabled.
- Do not open SSH/RDP directly to the Internet.
- Every resource in scope must have `Owner`, `Environment`, and `CostCenter` tags.
- Production must use instance types from an allowlist.
- Do not delete protected databases or networks without a dedicated approval process.
- Cost estimates exceeding a threshold must have additional approval.

Unlike local conditions inside a module, organizational policies are maintained by governance/platform/security teams and apply regardless of whether a module declares the rule itself.

## 8. Policy-as-Code

Policy-as-code expresses governance rules in code that can be evaluated automatically. Instead of manually reviewing every line of HCL, a policy engine evaluates configurations, plans, or run metadata to decide whether a change is allowed to proceed.

A policy-as-code workflow typically includes:

1. **Policy source:** rules defined in Sentinel, Rego/OPA, or a platform-supported language.
2. **Policy set:** a managed, version-controlled group of policies.
3. **Scope:** determines which organization, projects, or workspaces must comply.
4. **Input:** plan, configuration, state, or run context data.
5. **Evaluation:** the policy engine runs the rules once a suitable plan is available.
6. **Enforcement:** advisory, soft-mandatory, or hard-mandatory outcome depending on the platform.
7. **Audit:** stores results, policy version, run, and override/exception information.

Policy-as-code ensures standards are applied consistently and can be reviewed like source code. It does not by itself guarantee that a policy is correct; policies still need tests, owners, and a change process.

## 9. Sentinel and Open Policy Agent

HCP Terraform and Terraform Enterprise support policy-as-code models depending on product, version, and license. Sentinel is HashiCorp's policy framework. Some setups/platforms can also integrate the Open Policy Agent (OPA) policy framework or allow organizations to run OPA in their own CI.

| Criterion | Sentinel | OPA |
| --- | --- | --- |
| Language | Sentinel | Rego |
| Common usage | Policy sets in HashiCorp's Terraform ecosystem | General-purpose policy engine used in CI/CD and across platforms |
| Input data | Terraform imports such as plan/config/state and run context depending on policy runtime | JSON input; for Terraform, typically plan JSON or normalized input |
| Scope | Tightly integrated with the HCP Terraform/Terraform Enterprise policy workflow | Can run standalone or via platform integrations |
| Items to verify | Runtime version, imports, and enforcement level | JSON schema, OPA version, how CI turns results into a gate |

Do not assume every organization has the same policy framework enabled. Before designing, check available features and licenses, the configured policy runtime, and the documentation for the deployed version.

## 10. Policy Evaluation in the Plan/Apply Lifecycle

In a workflow with policy sets, policies are usually evaluated after Terraform generates a plan and before apply is allowed to proceed.

```mermaid
flowchart TD
    A[Commit HCL and variables] --> B[Terraform init and plan]
    B --> C[Plan artifact and metadata]
    C --> D[Policy evaluation]
    D --> E{Policy result}
    E -->|Pass| F[Review and approval]
    E -->|Advisory failure| G[Warning and review]
    E -->|Soft-mandatory failure| H[Authorized override or remediation]
    E -->|Hard-mandatory failure| I[Block apply]
    G --> F
    H --> F
    F --> J[Apply approved plan]
```

The policy engine needs to know the intended changes to evaluate resources that will be created, modified, replaced, or deleted. Therefore, the policy gate usually runs after plan, when sufficient data is available for analysis.

Passing policy does not replace operational impact review. A plan can still cause downtime or affect dependencies even if it violates no policies.

## 11. Enforcement Levels

In the HCP Terraform/Terraform Enterprise policy workflow, common enforcement levels include:

| Enforcement | When policy fails | Purpose |
| --- | --- | --- |
| Advisory | Records a warning; the run can continue | Guidance and initial assessment |
| Soft-mandatory | Blocks by default, but users with appropriate permissions can override | Mandatory rules with an exception process |
| Hard-mandatory | Blocks; normal override is not allowed in the workflow | Rules that must never be violated |

Names and override capabilities depend on the policy framework and version. In HCP Terraform/Terraform Enterprise, check the runtime documentation and policy override permissions before relying on specific enforcement behavior.

A policy labeled "mandatory" that is not applied to the production workspace does not protect that workspace. Both the enforcement level and the policy set's scope must be verified.

## 12. Example: Configuration Check vs. Mandatory Policy

Suppose an application team wants to use `t3.small` or `t3.medium`.

In the module, developers can declare variable validation:

```hcl
variable "instance_type" {
  type = string

  validation {
    condition = contains(
      ["t3.small", "t3.medium"],
      var.instance_type
    )
    error_message = "Module only supports t3.small or t3.medium."
  }
}
```

This protects module consumers. However, another module might declare its own `instance_type` without similar validation.

The organization can place a policy on the plan to check every `aws_instance` in workspaces within scope:

```text
Policy intent (pseudocode):

for each planned aws_instance:
    if instance is being created or updated:
        require instance_type in approved_instance_types
        otherwise deny the run
```

This policy inspects resources in the plan regardless of whether the module declared its own validation. When an instance type is disallowed, the policy gate blocks the apply according to the selected enforcement level.

The two layers have different roles: validation helps developers catch errors early and close to declaration; policy ensures shared standards are enforced across the entire organizational scope.

## 13. Security Policy Examples

An organizational policy may require:

- Storage/databases must have encryption enabled.
- Security groups must not allow `0.0.0.0/0` to administrative ports.
- Production resources must reside in approved regions.
- Instances must not be assigned public IPs unless the workload has an exception.
- Every resource must have owner and cost center tags.

Example policy intent for security groups:

```text
Policy intent (pseudocode):

for each planned security group ingress rule:
    if protocol is all or port is administrative:
        deny source range 0.0.0.0/0
        deny source range ::/0
```

Policies must handle both IPv4 and IPv6, and both inline rules and separate rule resources if the provider represents them across multiple resource types. Policies must understand create/update/delete actions and cases with unknown values.

Do not write a policy based solely on a resource name or a single field if the same access can be configured through multiple resource types. Identify the complete schema and network model the policy needs to protect.

## 14. Mandatory Tagging Policy Example

Tags help attach ownership, environment, and cost attribution to resources. An organization may require all managed resources to have standard tags.

Example of a module declaring its own:

```hcl
variable "owner" {
  type = string
}

variable "cost_center" {
  type = string
}

locals {
  common_tags = {
    Owner      = var.owner
    CostCenter = var.cost_center
  }
}
```

A centralized policy can inspect `tags` in planned resources and reject when `Owner` or `CostCenter` is missing. This protects even resources created from legacy modules, third-party modules, or directly written configurations.

Some resources do not support tags or use a different tag schema. Policies need a reviewed allowlist or resource-specific logic to avoid false positives on untaggable resources.

## 15. Cost Policy Examples

Cost control typically combines multiple mechanisms:

- Variable validation limiting inputs such as `instance_count`.
- Policies checking instance types, database sizes, regions, and resource classes.
- Cost estimation calculating estimated changes when a plan is generated.
- Additional approval for changes exceeding budget thresholds.
- Cloud billing budgets/alerts detecting actual costs after deployment.

Example policy intent:

```text
Policy intent (pseudocode):

if estimated monthly cost for this run exceeds team threshold:
    require additional approval
else:
    continue normal review
```

Not every policy engine automatically has cost estimate data. Verify whether the platform provides cost estimation inputs to the policy runtime. If not, a separate cost gate can be implemented in the pipeline using estimate data from an organization-approved tool.

Cost estimation is only an estimate for the resources and pricing models supported by the tool. It may omit costs such as data transfer, support, licenses, variable usage, or resources created outside Terraform. Therefore, a cost policy gate does not replace budgets and billing monitoring.

## 16. Advisory Policies Are Not Mandatory Policies

Advisory policies are very useful when an organization is piloting a new standard. They provide feedback without blocking every run. However, if a rule must be complied with before apply, advisory is insufficient.

Example rollout:

1. Phase 1: advisory to measure how many workspaces violate the rule.
2. Phase 2: fix modules and guide teams through remediation.
3. Phase 3: soft-mandatory to require approved exceptions.
4. Phase 4: hard-mandatory for invariants that must not be violated.

Do not immediately switch every policy to hard-mandatory without checking coverage, false positives, exception resources, and remediation feasibility. A faulty policy can block all production releases.

## 17. Exceptions and Policy Overrides

Some workloads have legitimate needs that differ from general standards. For example, a legacy system may temporarily need an administrative port, or a specialized workload may require an instance type outside the standard list.

An exception needs:

- An accountable owner.
- Business justification and specific resource scope.
- The policy/rule being exempted.
- An authorized approver.
- Compensating controls and risk assessment.
- An expiration time and review date.
- An audit record linked to the change request/run.

Do not use indefinite exceptions or broad wildcards such as "skip all policies for this workspace." If the platform supports per-run overrides, control override permissions and record the justification. With hard-mandatory policies, do not assume overrides are possible within the same workflow.

## 18. Who Owns Policies?

Policies need clear owners because they can affect many teams and many deployments.

| Role | Responsibility |
| --- | --- |
| Security team | Defines security requirements and enforcement severity |
| Platform team | Maintains the policy runtime, policy sets, and workspace scopes |
| Cloud architecture | Defines region, service, and architecture constraints |
| FinOps | Proposes budget thresholds, tagging, and cost guardrails |
| Application team | Updates configurations/modules to comply and requests exceptions |
| Audit/compliance | Reviews evidence of policy evaluation and exceptions |

Policy changes should be reviewed like critical source code changes: with version control, tests, reviewers, rollout, and a rollback plan.

## 19. Policy Set Scope

A policy set can be assigned to multiple workspaces or management scopes depending on platform capabilities. Scope design should reflect the standards actually enforced.

Examples:

| Policy Set | Scope | Suggested Enforcement |
| --- | --- | --- |
| `baseline-security` | All workspaces | Hard-mandatory for encryption and prohibiting public admin ingress |
| `production-region` | Production workspaces | Hard-mandatory for region allowlist |
| `cost-guardrails` | Application projects | Advisory during pilot, then soft-mandatory |
| `tagging-standard` | Workspaces with taggable resources | Soft-mandatory, then hard-mandatory after rollout |
| `legacy-exceptions` | Narrow scope on specific workspaces | Dedicated exceptions, expiry, and owner |

If a workspace is not within a policy set's scope, that policy does not protect that workspace. Verify the actual scope after assignment, especially when new workspaces are created or moved between projects.

## 20. Sentinel Policies and Terraform Data

Sentinel policies in the Terraform ecosystem can use imports to read configuration, plan, state, and run information depending on runtime/API support.

A plan policy can inspect:

- Resource type and address.
- Create, update, delete, or replace actions.
- Attribute values before and after the change.
- Tags, region, instance type, and security settings.
- Workspace/run metadata if imported.

Conceptual example of Sentinel logic:

```text
import Terraform plan data

for each planned resource change:
    if resource type is aws_instance and action creates or updates it:
        require after.instance_type in approved_types

main policy succeeds only when every applicable resource complies
```

When writing actual Sentinel policies, use the exact import version and data structure of the running runtime. Test policies with plan fixtures representing create/update/delete/replace, null/unknown values, and out-of-scope resources.

## 21. OPA Policies in CI or Supported Platforms

OPA uses the Rego language and can evaluate JSON input. With Terraform, a pipeline can export plan JSON:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

Then pass the JSON to a policy runner, such as Conftest/OPA according to organizational configuration:

```bash
conftest test tfplan.json --policy policy/
```

The commands above are examples for a custom CI policy gate. If the policy fails, the pipeline must translate the exit status into a failed step and block the apply stage.

Plan JSON may contain sensitive data. Store and handle it as a secret artifact: do not print the entire file to logs, do not send it to public services, restrict access permissions, and delete it per the retention policy.

When using OPA integrated directly with HCP Terraform/Terraform Enterprise, follow the input schema and policy set workflow of that product version. Do not assume JSON from `terraform show -json` is always the direct input for every integration.

## 22. Testing Policies Before Mandatory Enforcement

Policies are code and can have bugs. They must be tested before being assigned as hard-mandatory.

A policy test suite should cover:

- Valid plans must pass.
- Violating plans must fail.
- Out-of-scope resources are not mistakenly blocked.
- Create/update/delete/replace are handled correctly.
- Null or unknown attributes are handled intentionally.
- Resources that do not support the policy's attribute do not cause false positives.
- Valid exceptions are recognized properly and expire properly.
- The policy does not depend on the order of resources in the plan.
- Policy results provide messages clear enough for teams to remediate.

Example test matrix:

| Case | Plan Data | Policy Result |
| --- | --- | --- |
| Approved instance type | `t3.small` | Pass |
| Instance outside allowlist | `m7i.large` | Fail |
| Non-EC2 resource | `aws_s3_bucket` | Instance type rule not applied |
| Deleted resource | `after = null` | Skip `after` attributes appropriately |
| Required tag missing | No `CostCenter` | Fail |
| Untaggable resource | Resource in schema exception | No false positive |

Do not deploy hard-mandatory based on a single passing example. Use fixtures representative of the resources and modules running in the organization.

## 23. Combining Internal Checks and Centralized Policies

An effective model has multiple layers:

1. Modules use variable validation to catch invalid inputs right at declaration.
2. Preconditions/postconditions protect resource-specific invariants.
3. `check` blocks provide warnings for assumptions that do not need to block.
4. `terraform test` verifies module logic and edge cases.
5. Policy sets verify mandatory standards across plans of multiple workspaces.
6. Approvals and audits control exceptions and production changes.

```mermaid
flowchart TD
    A[HCL and input variables] --> B[fmt / validate]
    B --> C[terraform test]
    C --> D[terraform plan]
    D --> E[Policy as code]
    E --> F{Mandatory policy pass?}
    F -->|No| G[Remediate or authorized exception]
    F -->|Yes| H[Review and approval]
    G --> D
    H --> I[Apply]
    I --> J[Runtime monitoring and cost controls]
```

Do not put every rule into the policy engine. Data type errors and module contracts should be caught early in the module; the policy engine is for shared standards and conditions that must be enforced across the organization.

## 24. Distinguishing Policy Gates from Cloud Controls

Policies evaluate plans before apply, but they do not replace all protections in the cloud runtime.

| Mechanism | Timing | Role |
| --- | --- | --- |
| Terraform policy gate | Before apply | Blocks plans that violate rules |
| Cloud IAM | When APIs are called | Restricts what an identity is allowed to do |
| Cloud organization policy | At the cloud control plane | Prevents or limits disallowed configurations per account/project |
| Runtime monitoring | After deployment | Detects drift, actual behavior, and actual costs |
| Budget alert | When costs accrue | Alerts or triggers response workflows |

A policy gate can be bypassed if another deployment path does not run through the gate. Cloud IAM and organization policies provide an independent layer of protection at the control plane. Combine these layers to reduce the risk of a misconfigured pipeline becoming a single bypass point.

## 25. CI/CD and Ensuring Policies Cannot Be Bypassed

Pipelines must ensure that all production deployment paths go through the corresponding policy gate.

Pipeline checklist:

- Only apply through organization-approved workspaces/pipelines.
- Policy sets are assigned to the right workspaces/projects.
- Enforcement levels match the level of risk.
- No secondary apply job bypasses the policy gate.
- Production credentials are issued only to jobs after required controls pass.
- Branch protection and CODEOWNERS protect the policy source.
- Policy changes are tested and reviewed by appropriate owners.
- Plan artifacts are tied to the commit/run and protected.
- Overrides/exceptions are audited.
- Policy evaluation results are stored for traceability.

If CI runs OPA outside HCP Terraform, control access to cloud credentials so no other job can apply directly before the policy job completes.

## 26. False Positives, Remediation, and Developer Experience

Overly broad policies or policies that misunderstand resource schemas can block legitimate changes. Prolonged false positives lead developers to look for bypasses or lose trust in governance.

To reduce false positives:

- Apply rules only to meaningful resource types and attributes.
- Distinguish create/update from delete when the policy requires it.
- Handle unknown/null explicitly.
- Maintain a small allowlist with owners and expiration dates.
- Write error messages stating the resource address, attribute, and required value if non-sensitive.
- Provide remediation examples in team documentation.
- Track failure counts and time to remediate.

A policy should never just return "not compliant." A useful result indicates which rule was violated, why, which scope is affected, and how to fix it.

## 27. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `terraform validate` passes but policy fails | Validate does not check governance rules | Read the policy result and fix the plan per organizational standards. |
| `check` block warns but apply continues | Check assertions are not blocking gates | Use custom conditions or mandatory policies if blocking is required. |
| Variable validation passes but policy fails | Input is valid for the module, but the resource violates shared standards | Check the plan and the policy rules applied to the resource. |
| Policy does not run in workspace | Policy set is not assigned to the right scope or run workflow skips policy runtime | Verify the policy set, workspace/project, and run type. |
| Advisory fails but run continues | Enforcement level is advisory | Upgrade enforcement level after testing and rollout. |
| Soft-mandatory is overridden too easily | Broad override permissions or lack of audit | Restrict permissions, require justification, and set exception expiry. |
| Hard-mandatory blocks valid resources | False positive or unhandled schema | Add test fixtures, fix logic, and re-roll out the policy. |
| OPA gate fails/passes inconsistently and apply still runs | Pipeline does not connect policy exit status to the apply stage | Configure dependencies and a fail-fast gate. |
| Plan JSON exposes sensitive data | Artifact/logs are unprotected | Restrict permissions, do not log full JSON, and set retention. |
| Cost policy does not reflect the invoice | Estimate omits certain costs or uses stale data | Combine billing/budget monitoring and update the estimate model. |

## 28. Process for Promoting a New Policy to Production

1. Document the business requirement, risk, and resource types in scope.
2. Determine the right mechanism: module condition, policy-as-code, or cloud control.
3. Assign an owner and reviewer for the policy.
4. Write the policy along with pass/fail and edge-case test fixtures.
5. Run in advisory mode on a representative set of workspaces.
6. Analyze false positives and guide teams on remediation.
7. Update shared modules/templates if needed to make compliance easy.
8. Move to soft-mandatory with an audited override process if the policy needs exceptions.
9. Move to hard-mandatory for non-negotiable invariants once coverage is verified.
10. Monitor results, exceptions, and policy changes on a review cycle.

## 29. Hands-On Exercise

Design a control set for an EC2 deployment module. The goal is to classify conditions into the right layer and determine which policies must block apply at the organizational level.

Example inputs:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment is not supported."
  }
}

variable "instance_type" {
  type = string
}

variable "enable_encryption" {
  type    = bool
  default = true
}

variable "owner" {
  type = string
}
```

Governance requirements:

- Deploy only in `ap-southeast-1` or `ap-northeast-1`.
- Databases/storage must have encryption enabled.
- Do not allow security groups to open SSH from `0.0.0.0/0` or `::/0`.
- Every taggable resource must have `Owner` and `CostCenter`.
- Production instance types may only come from an approved allowlist.
- Changes with an estimated monthly cost exceeding a threshold must have additional approval.

Tasks:

1. Classify each requirement as validate, variable validation, pre/postcondition, `check`, test, policy gate, or cloud control.
2. Write variable validation for `environment`.
3. Write an appropriate precondition for `instance_type` or encryption input.
4. Describe a `check` block that only emits a warning and explain why it is not used as a mandatory policy.
5. Write pseudocode policy intent for the region allowlist and prohibiting public SSH.
6. Choose Sentinel or OPA for a hypothetical environment and identify the plan data to read.
7. Choose an enforcement level for each requirement and explain why.
8. Design an exception for a legacy workload with owner, justification, expiry, and reviewer.
9. Design the advisory → soft-mandatory → hard-mandatory rollout.
10. Specify how to store policy results, plan artifacts, and approval evidence.

No real cloud account is needed to complete this exercise. You may submit a workflow diagram, classification table, and policy pseudocode.

## Self-Check

- What does `terraform validate` check, and what does it not check?
- How does variable validation differ from organizational policy in scope of application?
- What are the roles of preconditions and postconditions?
- Why is a `check` block unsuitable for mandatory invariants that must block apply?
- What does `terraform test` prove, and what does it not automatically enforce across an organization?
- What data does policy-as-code evaluate, and at which stage does it typically run?
- How do Sentinel and OPA differ in language and integration?
- How do advisory, soft-mandatory, and hard-mandatory differ?
- What information and duration does an exception require?
- Why is it necessary to combine policy gates with cloud IAM and organization policies?
- How does cost estimation differ from actual billing?
- How do you reduce false positives before enabling hard-mandatory?

## References

- Terraform validate: https://developer.hashicorp.com/terraform/cli/commands/validate
- Custom conditions: https://developer.hashicorp.com/terraform/language/expressions/custom-conditions
- Terraform tests: https://developer.hashicorp.com/terraform/language/tests
- HCP Terraform policy enforcement: https://developer.hashicorp.com/terraform/cloud-docs/policy-enforcement
- Sentinel documentation: https://developer.hashicorp.com/sentinel/docs
- Open Policy Agent documentation: https://www.openpolicyagent.org/docs/latest/
