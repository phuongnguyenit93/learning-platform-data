# What Policy as Code Adds to IaC

Infrastructure as Code (IaC) describes the required infrastructure resources and how their lifecycles are managed. However, a syntactically valid configuration can still create servers in an unapproved region, open administrative ports to the Internet, grant overly broad permissions, or provision storage that does not meet encryption requirements. IaC automates the creation and modification of infrastructure; **Policy as Code (PaC)** adds rules to evaluate and govern those changes according to organizational standards.

In the **DEVOPS_IAC_FUNDAMENTALS** module, the goal is to describe desired infrastructure state, manage dependencies, state, and configuration drift to reproduce environments consistently. PaC helps ensure that the described state and deployment plan comply with security, operational, cost, and governance requirements before changes are applied, while also supporting post-deployment state verification.

## IaC and Policy as Code Answer Two Different Questions

IaC focuses on the question: **“What resources should the infrastructure have and how should they be configured?”** For example, Terraform code declares a VPC, subnets, databases, roles, and their corresponding attributes. The provider reads the state and actual state, then generates a plan to determine the operations to perform.

PaC focuses on the question: **“Is this configuration or change permitted under the organization's rules?”** For example, a policy may require:

- Production resources may only be deployed in approved regions.
- Storage must have encryption enabled and must not be public outside approved exceptions.
- Security groups must not open administrative ports to the entire Internet.
- Workloads receive only the minimum permissions necessary.
- Critical resources must have owner, environment, and cost center tags.
- Changes that delete a production database must have additional approval.

The two approaches complement each other. IaC produces inspectable configurations and plans; PaC evaluates them against agreed-upon constraints. Policies do not replace providers to provision all resources, and using IaC does not automatically guarantee that every configuration complies with policy.

| Aspect | Infrastructure as Code | Policy as Code |
| --- | --- | --- |
| Goal | Describe and manage infrastructure state | Define and enforce rules on configurations, changes, or state |
| Inputs | Resource declarations, variables, modules, state, and providers | IaC code, plans, resource metadata, events, or queried state |
| Outputs | Plan and resource create/update/delete operations | Allow, deny, warn, approval, or violation reports |
| Question | What needs to be created or changed? | Does that change comply with the rules? |
| Example | Create a VPC and database | Block a public database or one missing encryption |
| Role in CI/CD | Validate, plan, and apply | Check guardrails before approval/apply |

## What Layers of Control Does PaC Add?

### 1. Standardize Requirements into Testable Rules

A requirement like “infrastructure must be secure” is too broad to test directly. PaC helps translate requirements into concrete conditions, for example:

- Every bucket storing production data must have encryption enabled.
- Ingress from `0.0.0.0/0` to SSH or RDP ports must not be created.
- Resources must have labels identifying the owner and environment.
- Production databases must not have public access enabled.
- Resources containing data must have appropriate backup and retention policies.

Rules should have a clear scope, conditions, severity level, exceptions, and owner. A good policy specifies which objects are checked, which values are accepted, and what action occurs on violation.

### 2. Prevent Non-Compliant Configurations Before Provisioning

PaC can run on source code or a Terraform plan in a pull request. If a policy detects an unapproved region or overly broad access permissions, the pipeline can block the change before calling APIs to create resources.

This helps catch violations early, when the cost of remediation is still low. Reviewers can also inspect the policy report alongside the plan to understand why a change was rejected.

### 3. Create Consistent Guardrails Across Teams

When multiple teams write IaC, each team may apply different conventions if relying solely on manual reviews. Shared policies help check minimum standards across multiple repositories, modules, and pipelines.

For example, a policy bundle can require `owner`, `environment`, and `cost_center` tags for resources that support tagging. Application teams still choose how to structure their modules, but they must satisfy the published common conditions.

### 4. Classify Changes by Risk

Not every violation requires the same handling. PaC can classify:

- **Deny:** critical or prohibited violations, such as a public database violating policy.
- **Warn:** risks that require reviewer attention but may be acceptable depending on context.
- **Require approval:** sensitive changes requiring approval from an owner or authorized person.
- **Audit:** record violations for tracking when immediate blocking is not yet possible or during a transition period.

Policies must clearly specify pipeline behavior for each level. A warning is only useful if someone is responsible for reviewing it; a deny rule is only effective if the pipeline actually stops before apply.

### 5. Verify Post-Deployment State

PaC is not only used before apply. Some policies can be evaluated periodically on existing resources to detect drift or out-of-band changes.

For example, after a bucket is created with the proper configuration, an operator might change public access through the console. A policy checking actual state or a configuration compliance service can detect the violation and generate an alert or trigger a remediation workflow.

Pre-apply plan checks and post-deployment state checks answer two different questions: whether the upcoming change is allowed, and whether the running infrastructure remains compliant.

## Points Where Policy Can Be Enforced

PaC can be applied at multiple points in the infrastructure lifecycle:

| Stage | Target Checked | Purpose |
| --- | --- | --- |
| When writing code or opening a pull request | HCL, YAML, modules, and source configuration | Detect convention or configuration errors early |
| After plan generation | Actions and before/after attributes in the plan | Block unapproved changes before apply |
| Before apply | Plan artifact, approval, and deployment context | Confirm the right person, right environment, and right plan |
| When the platform receives the resource | API request or admission object | Prevent non-compliant objects from being created |
| After deployment | Actual resource configuration and state | Detect drift and existing violations |
| On a schedule or on events | Inventory, configuration change, or audit event | Maintain continuous compliance and traceability |

No single control point covers all risks. A policy on a plan can prevent a proposed change, but it will not detect subsequent manual changes without continuous state checks. Admission control can block non-compliant Kubernetes objects, but it does not automatically verify all behavior inside the application.

## Example: Checking a Terraform Plan with OPA and Conftest

Terraform can export a saved plan to JSON for analysis by a policy engine:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
conftest test tfplan.json --policy policy/
```

In this example, Terraform generates a plan; `terraform show -json` converts the plan into a JSON structure; Conftest runs Rego policies against that data. If a policy returns a violation according to the gate configuration, the pipeline can halt before apply.

A simple Rego policy example checking the `block_public_acls` attribute of an `aws_s3_bucket_public_access_block` resource:

```rego
package terraform.guardrails

import rego.v1

deny contains msg if {
    some rc in input.resource_changes
    rc.type == "aws_s3_bucket_public_access_block"
    rc.change.after.block_public_acls == false
    msg := sprintf(
        "%s must block public ACLs",
        [rc.address],
    )
}
```

This illustrative policy only checks a single attribute on resource blocks present in the plan. A production policy suite must check all public access flags, identify which buckets are required to have protection resources, and handle delete operations, `after_unknown` values, imported resources, and approved exceptions. If it only checks resource blocks that are present, the policy may miss buckets that have no block declared at all.

Plan JSON may contain sensitive values. `tfplan`, `tfplan.json`, and policy reports must be protected with appropriate access controls, encryption, and retention periods. Do not store these artifacts in public locations or print secret values in logs.

## Example: Blocking Administrative Ingress Open to the Internet

Suppose an organization prohibits SSH (22) or RDP (3389) access from the entire Internet. IaC can declare security groups, while a policy inspects the plan to find violating rules.

A conceptual rule:

```text
For each security group rule in the plan:
    If protocol/port includes an administrative port
    And source CIDR is 0.0.0.0/0 or ::/0
        Deny the plan
        Report the resource address and violating rule
```

The policy needs to examine both IPv4 and IPv6 forms, both inline ingress rules and standalone rule resources, port ranges, and how the provider represents protocols. If it only checks one schema or one resource type, other rules may slip through. Therefore, policies must be tested using sample plans representative of the declaration patterns permitted in the repository.

## Categories of Policy as Code Tools

PaC is not a single product. There are multiple categories of tools with different scopes and control points:

| Category / Tool | Common Role | Points to Note |
| --- | --- | --- |
| OPA (Open Policy Agent) | General-purpose policy engine using the Rego language to evaluate structured data | Requires designing inputs, policy bundles, tests, and enforcement integration |
| Conftest | Runs Rego policies on configurations and artifacts such as Terraform plan JSON and Kubernetes YAML | Acts as a check layer in the pipeline; requires setting up gates and managing reports separately |
| HashiCorp Sentinel | Policy as Code integrated into certain HashiCorp workflows/platforms | Feature scope depends on the product and tier used |
| Cloud-native policy | Platform-layer policies such as Azure Policy, AWS Organizations SCPs, or AWS Config rules | Scope and behavior vary: prevent, restrict, audit, or detect depending on the service |
| Kubernetes admission policy | Evaluates objects when submitted to the Kubernetes API, e.g., OPA Gatekeeper or Kyverno | Protects cluster admission; does not replace policies for cloud infrastructure outside the cluster |
| Configuration scanners | Detect insecure configuration patterns in code or artifacts | Typically produce findings; require configuring appropriate severity levels and handling workflows |

When choosing tools, consider input data, policy language, CI/CD integration, testability, auditing, exceptions, performance, and cost. An organization can use multiple layers: Conftest for pull requests, cloud platform policies for account-level control, and admission policies for Kubernetes workloads.

## Preventive, Detective, and Corrective Controls

Policies can play different roles in a control model:

- **Preventive control:** stops a violating action before it happens, such as blocking a plan that creates a public database.
- **Detective control:** discovers a violating state after a resource already exists, such as alerting on a bucket with public access enabled.
- **Corrective control:** triggers or guides remediation, such as creating a ticket, running a remediation workflow, or restoring the configuration to a compliant state.

Some cloud services support automated remediation, but its impact must be carefully evaluated before enabling. Automatically modifying firewalls, IAM, or databases can cause outages if the policy does not fully understand the application context. For high-risk changes, start with audit/detect, verify findings, and only then transition to deny or automated remediation.

## Designing High-Quality Policies

A good policy is not just syntactically valid. It must accurately express the requirement and behave predictably.

### Define Scope and Target

Clearly state what the policy applies to:

- All environments or production only.
- All accounts/projects or a specific set of scopes.
- Which resource types and which provider/schema versions.
- New resources, updated resources, or imported resources as well.
- Before-change attributes, after-change attributes, or actual state.

If the scope is unclear, the policy may mistakenly block valid workloads or miss critical resources.

### Provide Actionable Violation Messages

Messages should include the resource address or identifier, the violated rule, the reason, and remediation guidance. For example, “`module.database.aws_db_instance.primary` must not be public in production; disable public access and use a private subnet” is more useful than a generic “policy failed” message.

### Test Policies

Policies are also code and need tests:

- Valid cases must be accepted.
- Violating cases must be denied or warned at the appropriate level.
- Missing or unknown values must be handled safely.
- Resource delete, replace, import, and different declaration styles must be considered.
- Valid exceptions must have clear conditions and must not be overly broad.
- Policy changes must not silently disable critical rules.

For example, a policy test suite for an ingress rule could include: SSH from an approved internal CIDR; SSH from `0.0.0.0/0`; RDP from `::/0`; a rule for a non-sensitive port; protocol all; and an unknown port value. Tests should assert both the decision and the generated message.

### Policy Versioning and Release Management

Policy bundles must be version-controlled and released in a controlled manner like application code:

1. Change policies through pull requests.
2. Run unit tests with valid, violating, and boundary data.
3. Review by owners from security, platform, or the responsible team.
4. Release traceable policy versions.
5. Pilot in audit mode or on a narrow scope if the new rule has broad impact.
6. Transition to enforcement after resolving false positives and necessary exceptions.
7. Monitor findings, rejection rates, and pipeline impact.

Do not modify policies directly in a live environment without updating the canonical repository. If the policy engine supports bundles or version pinning, record the exact version used to evaluate each plan.

## Policy Exceptions Must Be Governed

There are cases where a resource needs a justified exception, such as a public endpoint serving an Internet-facing service or a legacy workload that cannot immediately migrate to a new encryption mechanism. An exception must not be an indefinite bypass condition.

An exception record should specify:

- Which policy is waived and which resource/scope is covered.
- Business or technical justification.
- Residual risk and compensating controls.
- Authorized approver person/team.
- Start date and expiration deadline.
- Conditions or plan to retire the exception.

Prefer exceptions with narrow scope, explicit identifiers, and concrete expiration dates. Avoid wildcards like “skip all checks for this project” if only one resource needs a waiver.

## Integrating PaC into the CI/CD Workflow

An IaC pipeline can place a policy gate after plan generation and before approval/apply:

```mermaid
flowchart TD
    A[Pull request] --> B[Format, validate, and lint]
    B --> C[Unit/module tests]
    C --> D[Terraform plan]
    D --> E[Policy evaluation]
    E --> F{Policy result}
    F -- Deny --> G[Block pipeline and return findings]
    F -- Warn/Audit --> H[Reviewer inspects warnings and exceptions]
    F -- Allow --> I[Review plan and approval]
    H --> I
    I --> J[Apply exact saved plan]
    J --> K[Post-deployment verification]
    K --> L[Continuous compliance and drift checks]
```

Several integration principles:

- Run policies against the exact plan artifact that will be reviewed and applied.
- Attach the policy version, source commit, workspace, and environment to the report.
- If the plan is regenerated because state or inputs changed, re-run the policy evaluation.
- Distinguish deny, warning, audit, and waiver; do not treat a warning as automatic approval.
- Protect plan JSON and reports because they may contain sensitive information.
- Use a least-privilege CI/CD identity and separate evaluation permissions from apply permissions when needed.
- Store findings and approvals to maintain decision traceability.

If the pipeline only runs policies on source code but applies a plan generated from different inputs, the policy result may not represent the actual change. Evidence must be tied to the exact artifact being executed.

## PaC and Cloud/Kubernetes Control Layers

PaC in the pipeline is a pre-deployment control layer. Cloud platforms and Kubernetes can provide additional enforcement mechanisms where APIs accept changes.

- **AWS Organizations SCPs** set maximum permission boundaries that can be granted within accounts in the organization; SCPs do not grant permissions to principals themselves.
- **Azure Policy** can audit, deny, or deploy/modify depending on the configured policy effect and scope.
- **AWS Config rules** evaluate resource configurations to detect non-compliant states; this is primarily a detective layer, and not every rule prevents creation operations.
- **Kubernetes admission control** can reject non-compliant objects before they are persisted in the API server.

These mechanisms have different scopes and timing. For example, a policy in a Terraform pipeline can inspect a plan before apply; an SCP can restrict API actions at the account level; AWS Config can detect misconfigurations after resources exist. Combining multiple layers reduces reliance on a single control point.

## Limitations and Risks of Policy as Code

PaC does not automatically make infrastructure secure. A policy can be flawed, lack scope, or rely on incomplete data. Risks to watch for:

- **False positives:** blocking valid changes because the policy does not understand exceptions or context.
- **False negatives:** allowing risky configurations because the policy checks only one resource type or misses unknown values.
- **Policy drift:** different policy versions across pipelines leading to inconsistent results.
- **Bypass:** having alternative apply paths that do not pass through the policy gate.
- **Rule sprawl:** overly complex, overlapping policies or unclear messages reducing operability.
- **Incorrect automated remediation:** modifying live serving resources can cause outages.
- **Sensitive input data:** plans and inventory may contain information that needs protection.

Test policies with representative data, pin versions, track exceptions, and ensure all critical deployment paths pass through appropriate control layers. Policies should be part of governance with owners, change processes, and periodic reviews.

## Example Governance Workflow for a Production Environment

Suppose an organization requires production to use only approved regions, have encrypted storage, keep databases non-public, and require enhanced review for any change involving a destroy operation.

The workflow may include:

1. The application team opens a pull request containing Terraform code.
2. CI runs format, validate, lint, and unit tests.
3. Terraform generates a saved plan from the proper production workspace.
4. Policies check region, encryption, public access, and destroy/replace actions.
5. On a hard violation, the pipeline denies and returns the resource address and reason.
6. On a risk warning, the pipeline requires review from the relevant owner; exceptions must have approval and an expiration date.
7. The reviewer approves the exact plan artifact; the pipeline applies that artifact.
8. After apply, APIs and actual state are verified; the compliance system continues detecting drift.

In this model, IaC manages resources and state; PaC evaluates rules; CI/CD orchestrates ordering, approvals, and evidence; cloud-native controls provide platform-level guardrails. Each layer has clear responsibilities and complements the others.

## Self-Check Exercise

A team is preparing to deploy a Terraform module that creates a database, a backup bucket, and a security group. The organization has three requirements: the database must not be public, the bucket must have encryption enabled, and the SSH port must not be open from `0.0.0.0/0` or `::/0`.

Propose how to use PaC to control the change:

1. Which attributes or resource types need to be checked in the plan?
2. Should the policy return deny, warn, or audit for each case?
3. Which valid, violating, and unknown cases need to be tested?
4. What evidence must be stored before approval and after apply?
5. How can someone changing public access via the console after the pipeline finishes be detected?
6. If a workload needs a temporary exception, what information must be included in the waiver record?

Hint: check the database's public accessibility, the bucket's encryption configuration, and all ingress rule forms for IPv4/IPv6. Use plan policies to block violations before apply; test policies with both valid and invalid configurations. After deployment, query APIs or compliance services to verify actual state and detect drift. Exceptions require resource scope, reason, approving owner, compensating controls, and an expiration date.

Policy as Code adds a testable and consistently enforceable rule layer to IaC. When policies are clearly defined, tested, version-controlled, and integrated with plans, approvals, and post-deployment checks, organizations can automate infrastructure within agreed-upon security and governance boundaries.
